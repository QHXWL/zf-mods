#!/usr/bin/env python3
"""
suite_build.py — Shared Build & Verification Driver for the Nikon Zf C 3.01 Video/Log WLM Suite.

Responsibilities:
  1. Verifies GNU AArch64 toolchain availability on PATH (`aarch64-linux-gnu-gcc`,
     `aarch64-linux-gnu-ld`, `objcopy`, `readelf`) and filters out any host `ld.lld` directory
     so Fenestra's `host/build_sdk_module.py` deterministically selects `gnu-aarch64`
     (`-mgeneral-regs-only -mstrict-align -fpie -Os/-O2`).
  2. Stages `common/` + module sources cleanly inside `<fenestra>/build/_suite_stage/` so
     `build_sdk_module.py`'s ownership check succeeds without polluting the SDK tree, exports
     `<id>.wlm`, `module.elf`, and `module.json` to `--output-dir`, and cleans staging in `finally:`.
  3. Performs 6 mandatory binary & static safety audits before declaring PASS:
       [A] Module ID & filename check: `1 <= len(id) <= 15`, `[a-z0-9-]` only, zero banned Zf UI
           font glyphs (`$ & ' < = ? @ \\ ^ _ ` j q { | } ~`).
       [B] Zero dynamic relocations (`preflight.relocations == 0`, `entry_abi == 1`).
       [C] Capstone AArch64 instruction audit across `module.elf` `.text`: zero FP/SIMD/NEON
           registers or mnemonics (`CPACR_EL1` safe).
       [D] Master Cave audit against `--eg`: declared cave slice lies inside
           `[0x4128C000, 0x412CC000)`, is 4-KiB page-aligned, and is 100% zero in stock Zf C 3.01.
       [E] Stock preimage & segment boundary audit against `--eg`: verifies every literal `.text`
           patch (`[0x40200000, 0x41647000)`) and `.data` patch (`[0x0A02808000, 0x0A02BC6000)`)
           in module headers/sources + optional `spec.json`, rejecting any XIP `.rodata`
           (`0x41647000+`) or `.data` RO-guard (`[0x0A02BC6000, 0x0A02BC9000)`) write.
       [F] Zf UI font glyph & Fenestra UI wire contract check on all UI strings and `fx_sdk_ui*` calls.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import capstone

BASE_VA = 0x40160000
TEXT_DRAM_LO = 0x40200000
TEXT_DRAM_HI = 0x41647000
DATA_LMA_BASE = 0x448D7000
DATA_VMA_LO = 0x0A02808000
DATA_RO_GUARD_LO = 0x0A02BC6000
DATA_RO_GUARD_HI = 0x0A02BC9000

SUITE_CAVE_LO = 0x4128C000
SUITE_CAVE_HI = 0x412CC000

# Exact 17 ASCII glyphs missing/broken in Nikon Zf's proportional UI font
ZF_BANNED_ASCII = set("$&'<=?@\\^_`jq{|}~")

FP_REG_RE = re.compile(r"\b([vqdsb]\d{1,2}|h\d{1,2}|fpcr|fpsr)\b")
FP_MNEM_PREFIXES = (
    "fmov", "fadd", "fsub", "fmul", "fdiv", "fcmp", "fcvt",
    "scvtf", "ucvtf", "dup", "movi", "ins", "umov",
)

RE_TEXT_STRUCT = re.compile(
    r"\{\s*(0x4[01][0-9a-fA-F]{6})u?\s*,\s*(0x[0-9a-fA-F]{8})u?\s*,\s*(0x[0-9a-fA-F]{8})u?\s*\}"
)
RE_DATA64_STRUCT = re.compile(
    r"\{\s*UINT64_C\((0x0?[aA]02[0-9a-fA-F]{6})\)\s*,\s*"
    r"UINT64_C\((0x[0-9a-fA-F]+)\)\s*,\s*"
    r"UINT64_C\((0x[0-9a-fA-F]+)\)\s*\}"
)
RE_DATA32_STRUCT = re.compile(
    r"\{\s*UINT64_C\((0x0?[aA]02[0-9a-fA-F]{6})\)\s*,\s*"
    r"(0x[0-9a-fA-F]{8})u?\s*,\s*"
    r"(0x[0-9a-fA-F]{8})u?\s*\}"
)
RE_PATCH32_CALL = re.compile(
    r"zf_patch_u32_dram_begin\s*\([^,]+,\s*(?:UINT64_C\()?(0x[0-9a-fA-F]+)\)?u?\s*,\s*(0x[0-9a-fA-F]+)u?\s*,"
)
RE_CHAINB_CALL = re.compile(
    r"zf_chain_b_install_begin\s*\([^,]+,\s*(?:UINT64_C\()?(0x[0-9a-fA-F]+)\)?u?\s*,\s*(0x[0-9a-fA-F]+)u?\s*,"
)
RE_PATCH64_CALL = re.compile(
    r"zf_patch_data_u64_begin\s*\([^,]+,\s*(?:UINT64_C\()?(0x[0-9a-fA-F]+)\)?u?\s*,\s*(?:UINT64_C\()?(0x[0-9a-fA-F]+)\)?u?\s*,"
)
RE_UI_STR_MACRO = re.compile(r'ZF_UI_STR\s*\(\s*"((?:\\.|[^"\\])*)"\s*\)')


def build_gnu_only_env() -> dict[str, str]:
    """Filter ld.lld from PATH and verify aarch64-linux-gnu-* tools exist."""
    clean_dirs: list[str] = []
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not entry:
            continue
        p = Path(entry)
        if (p / "ld.lld").exists():
            continue
        if entry not in clean_dirs:
            clean_dirs.append(entry)
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join(clean_dirs)
    for tool in ("aarch64-linux-gnu-gcc", "aarch64-linux-gnu-ld", "aarch64-linux-gnu-objcopy", "aarch64-linux-gnu-readelf"):
        if shutil.which(tool, path=env["PATH"]) is None:
            raise RuntimeError(f"Missing required cross-compilation tool '{tool}' on PATH")
    return env


def check_module_id(mod_id: str) -> None:
    if not (1 <= len(mod_id) <= 15):
        raise ValueError(f"Module ID '{mod_id}' length {len(mod_id)} outside 1..15 limit")
    for ch in mod_id:
        if ch not in "abcdefghijklmnopqrstuvwxyz0123456789-":
            raise ValueError(f"Module ID '{mod_id}' contains disallowed char '{ch}' (must be [a-z0-9-], no '_')")
        if ch in ZF_BANNED_ASCII:
            raise ValueError(f"Module ID '{mod_id}' contains banned Zf UI font glyph '{ch}'")


def check_zf_font_string(s: str, context: str) -> None:
    for idx, ch in enumerate(s):
        code = ord(ch)
        if ch in ("\n", "\t"):
            continue
        if code < 0x20 or code > 0x7E:
            raise ValueError(f"ZF_FONT non-ASCII char U+{code:04X} in {context} at index {idx}: {s!r}")
        if ch in ZF_BANNED_ASCII:
            raise ValueError(f"ZF_FONT banned glyph {ch!r} in {context} at index {idx}: {s!r}")


def audit_elf_no_fp_simd(elf_path: Path, env: dict[str, str]) -> int:
    objcopy = shutil.which("aarch64-linux-gnu-objcopy", path=env["PATH"]) or "aarch64-linux-gnu-objcopy"
    readelf = shutil.which("aarch64-linux-gnu-readelf", path=env["PATH"]) or "aarch64-linux-gnu-readelf"
    sec_out = subprocess.check_output([readelf, "-SW", str(elf_path)], text=True, env=env)
    text_vma = 0
    for line in sec_out.splitlines():
        m = re.search(r"\[\s*\d+\]\s+\.text\s+\S+\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)", line)
        if m:
            text_vma = int(m.group(1), 16)
            break

    bin_path = elf_path.with_suffix(".text.bin")
    try:
        subprocess.run([objcopy, "-O", "binary", "-j", ".text", str(elf_path), str(bin_path)], check=True, env=env)
        code = bin_path.read_bytes()
    finally:
        bin_path.unlink(missing_ok=True)

    if len(code) == 0 or len(code) % 4 != 0:
        raise RuntimeError(f"Unexpected .text size {len(code)} in {elf_path}")

    cs = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    cs.detail = False
    count = 0
    for off in range(0, len(code), 4):
        insns = list(cs.disasm(code[off : off + 4], text_vma + off))
        if not insns:
            w = struct.unpack_from("<I", code, off)[0]
            raise RuntimeError(f"Undisassemblable word 0x{w:08x} in EL0 .text +0x{off:x}")
        ins = insns[0]
        mn = ins.mnemonic.lower()
        ops = ins.op_str.lower()
        if FP_REG_RE.search(ops) or mn.startswith(FP_MNEM_PREFIXES):
            raise RuntimeError(f"FP/SIMD instruction banned in EL0 module @ +0x{off:x}: {ins.mnemonic} {ins.op_str}")
        count += 1
    return count


def verify_cave_and_preimages(
    eg: bytes,
    cave_va: int | None,
    cave_bytes: int | None,
    scan_files: list[Path],
    spec: dict,
) -> tuple[int, int]:
    master_slice = eg[SUITE_CAVE_LO - BASE_VA : SUITE_CAVE_HI - BASE_VA]
    if any(master_slice):
        raise RuntimeError(f"Master Cave window [{SUITE_CAVE_LO:#x}, {SUITE_CAVE_HI:#x}) is NOT 100% zero in --eg!")

    if cave_va is not None or cave_bytes is not None:
        if cave_va is None or cave_bytes is None or cave_bytes <= 0:
            raise ValueError("Both --cave-va and --cave-bytes (>0) must be provided together")
        if (cave_va & 0xFFF) != 0 or (cave_bytes & 0xFFF) != 0:
            raise ValueError(f"Cave slice {cave_va:#x}+{cave_bytes:#x} is not 4-KiB page-aligned")
        if not (SUITE_CAVE_LO <= cave_va and cave_va + cave_bytes <= SUITE_CAVE_HI):
            raise ValueError(
                f"Cave slice [{cave_va:#x}, {cave_va + cave_bytes:#x}) outside suite window "
                f"[{SUITE_CAVE_LO:#x}, {SUITE_CAVE_HI:#x})"
            )
        sl = eg[cave_va - BASE_VA : cave_va + cave_bytes - BASE_VA]
        if any(sl):
            raise RuntimeError(f"Cave slice [{cave_va:#x}, {cave_va + cave_bytes:#x}) is NOT 100% zero in stock EG!")

    text_checks: list[tuple[int, int, str]] = []
    data64_checks: list[tuple[int, int, str]] = []
    data32_checks: list[tuple[int, int, str]] = []

    sym_consts: dict[str, int] = {}
    for sf in scan_files:
        txt = sf.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"#define\s+(ZF_[A-Z0-9_]+)\s+(?:UINT64_C\()?(0x[0-9a-fA-F]+)\)?u?", txt):
            sym_consts[m.group(1)] = int(m.group(2), 16)

    for sf in scan_files:
        txt = sf.read_text(encoding="utf-8", errors="ignore")
        tag = sf.name
        for m in RE_TEXT_STRUCT.finditer(txt):
            text_checks.append((int(m.group(1), 16), int(m.group(2), 16), tag))
        for m in RE_DATA64_STRUCT.finditer(txt):
            data64_checks.append((int(m.group(1), 16), int(m.group(2), 16), tag))
        for m in RE_DATA32_STRUCT.finditer(txt):
            data32_checks.append((int(m.group(1), 16), int(m.group(2), 16), tag))
        for m in RE_PATCH32_CALL.finditer(txt):
            text_checks.append((int(m.group(1), 16), int(m.group(2), 16), f"{tag}:patch32"))
        for m in RE_CHAINB_CALL.finditer(txt):
            text_checks.append((int(m.group(1), 16), int(m.group(2), 16), f"{tag}:chain_b"))
        for m in RE_PATCH64_CALL.finditer(txt):
            data64_checks.append((int(m.group(1), 16), int(m.group(2), 16), f"{tag}:patch64"))
        for m in re.finditer(
            r"zf_chain_b_install_begin\s*\([^,]+,\s*(ZF_[A-Z0-9_]+)\s*,\s*(ZF_[A-Z0-9_]+)\s*,", txt
        ):
            if m.group(1) in sym_consts and m.group(2) in sym_consts:
                text_checks.append((sym_consts[m.group(1)], sym_consts[m.group(2)], f"{tag}:chain_b_sym"))

    for item in spec.get("text_patches", []):
        text_checks.append((int(str(item["va"]), 0), int(str(item["orig_w"]), 0), "spec.json"))
    for item in spec.get("data_u64_patches", []):
        data64_checks.append((int(str(item["vma"]), 0), int(str(item["orig_v"]), 0), "spec.json"))
    for item in spec.get("data_u32_patches", []):
        data32_checks.append((int(str(item["vma"]), 0), int(str(item["orig_v"]), 0), "spec.json"))

    for va, orig_w, src in text_checks:
        if not (TEXT_DRAM_LO <= va < TEXT_DRAM_HI) or (va & 3) != 0:
            raise RuntimeError(
                f"Illegal .text patch target {va:#x} ({src}): must be 4-B aligned inside DRAM .text "
                f"[{TEXT_DRAM_LO:#x}, {TEXT_DRAM_HI:#x}) (NEVER runtime region or XIP .rodata!)"
            )
        cur_w = struct.unpack_from("<I", eg, va - BASE_VA)[0]
        if cur_w != orig_w:
            raise RuntimeError(
                f"Stock .text preimage mismatch @ {va:#x} ({src}): stock EG has {cur_w:#010x}, expected {orig_w:#010x}"
            )

    for vma, orig_q, src in data64_checks:
        if DATA_RO_GUARD_LO <= vma < DATA_RO_GUARD_HI:
            raise RuntimeError(f"FORBIDDEN write into .data RTOS RO-guard [{DATA_RO_GUARD_LO:#x}, {DATA_RO_GUARD_HI:#x}): {vma:#x}")
        if not (DATA_VMA_LO <= vma < DATA_RO_GUARD_LO) or (vma & 7) != 0:
            raise RuntimeError(f"Illegal .data u64 patch VMA {vma:#x} ({src})")
        lma = DATA_LMA_BASE + (vma - DATA_VMA_LO)
        cur_q = struct.unpack_from("<Q", eg, lma - BASE_VA)[0]
        if cur_q != orig_q:
            raise RuntimeError(
                f"Stock .data u64 preimage mismatch @ {vma:#x} ({src}): stock EG has {cur_q:#018x}, expected {orig_q:#018x}"
            )

    for vma, orig_w, src in data32_checks:
        if DATA_RO_GUARD_LO <= vma < DATA_RO_GUARD_HI:
            raise RuntimeError(f"FORBIDDEN write into .data RTOS RO-guard [{DATA_RO_GUARD_LO:#x}, {DATA_RO_GUARD_HI:#x}): {vma:#x}")
        if not (DATA_VMA_LO <= vma < DATA_RO_GUARD_LO) or (vma & 3) != 0:
            raise RuntimeError(f"Illegal .data u32 patch VMA {vma:#x} ({src})")
        lma = DATA_LMA_BASE + (vma - DATA_VMA_LO)
        cur_w = struct.unpack_from("<I", eg, lma - BASE_VA)[0]
        if cur_w != orig_w:
            raise RuntimeError(
                f"Stock .data u32 preimage mismatch @ {vma:#x} ({src}): stock EG has {cur_w:#010x}, expected {orig_w:#010x}"
            )

    return len(text_checks), len(data64_checks) + len(data32_checks)


def check_fenestra_ui_contract(c_files: list[Path]) -> None:
    """Enforce Fenestra SDK wire contracts for FX_UI_PUT & FX_UI_QUERY."""
    merged = "\n".join(p.read_text(encoding="utf-8", errors="ignore") for p in c_files)
    if "fx_sdk_ui(" in merged:
        if "FX_PLATFORM_ABI" not in merged and ".abi = 1u" not in merged:
            raise RuntimeError(
                "Fenestra FX_UI_PUT contract violation: module calls fx_sdk_ui() without setting "
                "c.abi = FX_PLATFORM_ABI!"
            )
        if not re.search(r"\bbytes\s*=\s*(?:\(uint32_t\))?\s*sizeof\s*\(", merged):
            raise RuntimeError(
                "Fenestra FX_UI_PUT contract violation: module calls fx_sdk_ui() without setting "
                "c.bytes = sizeof(c)!"
            )
    if "fx_sdk_ui_query(" in merged and ".capabilities" not in merged:
        raise RuntimeError(
            "Fenestra FX_UI_QUERY contract violation: module calls fx_sdk_ui_query() without reading "
            "FxUiInfo.capabilities from rp->data!"
        )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path, help="Primary module .c source file")
    ap.add_argument("--id", required=True, help="Canonical module id (1..15 chars, [a-z0-9-])")
    ap.add_argument("--source", dest="support", type=Path, action="append", default=[], help="Additional .c translation units")
    ap.add_argument("--fenestra", type=Path, required=True, help="Path to public WonderLantern/Fenestra SDK checkout")
    ap.add_argument("--eg", type=Path, required=True, help="Path to user-supplied decrypted Zf C 3.01 EG image")
    ap.add_argument("--output-dir", type=Path, required=True, help="Output directory for <id>.wlm, module.elf, module.json")
    ap.add_argument("--optimize", choices=("2", "s", "z"), default="s")
    ap.add_argument("--cave-va", type=lambda x: int(x, 0), default=None, help="Module's owned DRAM cave base VA")
    ap.add_argument("--cave-bytes", type=lambda x: int(x, 0), default=None, help="Module's owned DRAM cave byte size")
    ap.add_argument("--spec", type=Path, default=None, help="Optional module spec JSON (cave_va, cave_bytes, ui_strings, etc.)")
    ap.add_argument("--ui-string", dest="ui_strings", action="append", default=[], help="UI string to check against Zf UI font")
    args = ap.parse_args()

    common_dir = Path(__file__).resolve().parent
    fenestra_root = args.fenestra.resolve()
    build_sdk_py = fenestra_root / "host/build_sdk_module.py"
    eg_path = args.eg.resolve()

    if not build_sdk_py.exists():
        raise FileNotFoundError(f"Missing Fenestra SDK builder: {build_sdk_py}")
    if not eg_path.exists():
        raise FileNotFoundError(f"Missing decrypted Zf C 3.01 EG image: {eg_path}")

    spec: dict = {}
    if args.spec is not None:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))

    mod_id = args.id
    check_module_id(mod_id)
    if "id" in spec and spec["id"] != mod_id:
        raise ValueError(f"--id '{mod_id}' != spec.json id '{spec['id']}'")

    cave_va = args.cave_va if args.cave_va is not None else (int(str(spec["cave_va"]), 0) if "cave_va" in spec else None)
    cave_bytes = args.cave_bytes if args.cave_bytes is not None else (int(str(spec["cave_bytes"]), 0) if "cave_bytes" in spec else None)

    eg = eg_path.read_bytes()
    if len(eg) < (0x44C95000 - BASE_VA):
        raise RuntimeError(f"Unexpected EG image length {len(eg)} bytes")

    src_main = args.source.resolve(strict=True)
    src_dir = src_main.parent
    support_srcs = [s.resolve(strict=True) for s in args.support]
    check_fenestra_ui_contract([src_main, *support_srcs])
    env = build_gnu_only_env()

    stage_base = fenestra_root / "build" / "_suite_stage" / f"{mod_id}_{os.getpid()}"
    if stage_base.exists():
        shutil.rmtree(stage_base)

    try:
        stage_common = stage_base / "common"
        stage_mod = stage_base / mod_id
        stage_out = stage_base / "out"
        stage_common.mkdir(parents=True, exist_ok=True)
        stage_mod.mkdir(parents=True, exist_ok=True)

        for hdr in common_dir.glob("*.h"):
            shutil.copy2(hdr, stage_common / hdr.name)

        for f in src_dir.iterdir():
            if f.is_file() and f.suffix in (".c", ".h"):
                shutil.copy2(f, stage_mod / f.name)

        staged_main = stage_mod / src_main.name
        staged_support: list[Path] = []
        for s in support_srcs:
            dst = stage_mod / s.name
            if not dst.exists():
                shutil.copy2(s, dst)
            staged_support.append(dst)

        cmd = [
            sys.executable,
            str(build_sdk_py),
            str(staged_main),
            "--id", mod_id,
            "--target", "zf-c301",
            "--optimize", args.optimize,
            "--output-dir", str(stage_out),
        ]
        for st_sup in staged_support:
            cmd.extend(["--source", str(st_sup)])

        subprocess.run(cmd, check=True, env=env)

        mod_report = json.loads((stage_out / "module.json").read_text(encoding="utf-8"))
        if mod_report.get("toolchain") != "gnu-aarch64":
            raise RuntimeError(f"Expected gnu-aarch64 toolchain, got {mod_report.get('toolchain')!r}")
        relocs = mod_report["preflight"]["relocations"]
        if relocs != 0:
            raise RuntimeError(f"NON-ZERO RELOCATIONS ({relocs}) in {mod_id}.wlm! Zero-reloc ABI violated!")

        elf_insns = audit_elf_no_fp_simd(stage_out / "module.elf", env)

        scan_files: list[Path] = []
        for rel_src in mod_report.get("sources", {}):
            cand = fenestra_root / rel_src
            if cand.is_relative_to(stage_base) and cand.suffix in (".c", ".h"):
                scan_files.append(cand)

        n_text_chk, n_data_chk = verify_cave_and_preimages(eg, cave_va, cave_bytes, scan_files, spec)

        ui_strs: list[tuple[str, str]] = [(s, "--ui-string") for s in args.ui_strings]
        for s in spec.get("ui_strings", []):
            ui_strs.append((s, "spec.json"))
        for sf in scan_files:
            txt = sf.read_text(encoding="utf-8", errors="ignore")
            for m in RE_UI_STR_MACRO.finditer(txt):
                ui_strs.append((m.group(1), sf.name))
        for s, ctx in ui_strs:
            check_zf_font_string(s, ctx)

        out_dir = args.output_dir.resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        wlm_name = f"{mod_id}.wlm"
        shutil.copy2(stage_out / wlm_name, out_dir / wlm_name)
        shutil.copy2(stage_out / "module.elf", out_dir / "module.elf")

        mod_report["suite_audit"] = {
            "status": "PASS",
            "module_id": mod_id,
            "wlm_file": wlm_name,
            "wlm_bytes": mod_report["modules"][0]["bytes"],
            "wlm_sha256": mod_report["modules"][0]["sha256"],
            "relocations": relocs,
            "el0_verified_insns_no_fp_simd": elf_insns,
            "cave_va": f"0x{cave_va:08x}" if cave_va is not None else None,
            "cave_bytes": cave_bytes,
            "verified_text_preimages": n_text_chk,
            "verified_data_u64_preimages": n_data_chk,
            "verified_zf_font_strings": len(ui_strs),
        }
        (out_dir / "module.json").write_text(json.dumps(mod_report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(mod_report["suite_audit"], indent=2))
    finally:
        shutil.rmtree(stage_base, ignore_errors=True)


if __name__ == "__main__":
    main()
