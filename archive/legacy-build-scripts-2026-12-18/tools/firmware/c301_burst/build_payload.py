#!/usr/bin/env python3
"""Compile the checked zf-burst HSFC/NEF payload for baked Window-2 storage."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import native

HERE = Path(__file__).resolve().parent
PAYLOAD_DIR = HERE / "src" / "payload"
SOURCE_REPO = Path("~/GitHub/zf-burst")
SOURCE_COMMIT = "cf232fac62130dd2c70cbeb12198d2ff693a75cd"
# Composite cave ledger (burst-rebase-r1): burst payloads live in
# 0x408D8000..0x408E4000; stills relocates to 0x408E4000, battery
# 0x408E9000..0x408EC000, H/H+ planned 0x408EC000..0x408EE000.
# (Previously A=0x408D7000 overlapping the stills standalone cave
# 0x408D8000..0x408DD000 at its tail and the H/H+ standalone window.)
CAVE_A = 0x408D8000
CAVE_B = 0x408DA800
ASSETS = 0x408DF000
CAVE_MAX = 0x3000
ASSET_MAX = 0x4000
VERSION = 3
DEFAULTS = {
    "ZFB_PAYLOAD_VERSION": VERSION,
    "ZFB_CAVE_A": CAVE_A,
    "CONT_SUBMIT": 0x40F5AA74,
    "CONT_TEARDOWN": 0x40E68924,
    "CONT_CAP": 0x40FDB27C,
    "CONT_RATE": 0x40E51D50,
    "CONT_IMENU": 0x404F76A8,
    "CONT_LVOSD": 0x4042AD8C,
    "STOCK_FRAC8": 0x41136EA8,
    "STOCK_FRAC17": 0x41136E60,
    "TARGET_BOOT": 0x401EA530,
    "TARGET_REINIT": 0x401EA550,
    "NATIVE_RELEASE": 0x0A03E4A884,
    "STOCK_RING_FREE": 0x41018444,
    "STOCK_WRITE_ENTRY": 0x406CA9C8,
    "CONT_RELEASE_SET": 0x40FDC4BC,
}


def linker_script():
    return f"""
MEMORY {{
    CAVE_A (rx) : ORIGIN = {CAVE_A:#x}, LENGTH = {CAVE_MAX:#x}
    CAVE_B (rx) : ORIGIN = {CAVE_B:#x}, LENGTH = {CAVE_MAX:#x}
    ASSETS (r) : ORIGIN = {ASSETS:#x}, LENGTH = {ASSET_MAX:#x}
}}
SECTIONS {{
    .cave_a {CAVE_A:#x} : ALIGN(8) {{
        KEEP(*(.text.head))
        entry.o(.text .text.* .rodata .rodata.*)
        entry_native.o(.text .text.* .rodata .rodata.*)
        hsfc.o(.text .text.* .rodata .rodata.*)
        native_runtime.o(.text .text.* .rodata .rodata.*)
        . = ALIGN(8);
    }} > CAVE_A
    .cave_b {CAVE_B:#x} : ALIGN(8) {{
        nef.o(.text .text.* .rodata .rodata.*)
        *(.cave_b .cave_b.*)
        . = ALIGN(8);
    }} > CAVE_B
    .assets {ASSETS:#x} : ALIGN(8) {{ icons.o(.rodata .rodata.*) }} > ASSETS
    .bad_rw (NOLOAD) : {{
        *(.data .data.* .bss .bss.* COMMON .got .got.* .plt .plt.* .iplt .igot.plt .rela.*)
    }}
    ASSERT(SIZEOF(.bad_rw) == 0, "writable or dynamic sections forbidden")
    /DISCARD/ : {{ *(.comment .comment.* .note.* .eh_frame* .ARM.attributes) }}
}}
"""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def upstream_generator():
    path = SOURCE_REPO / "tools" / "generate_payload.py"
    spec = importlib.util.spec_from_file_location("zfb_upstream_generator", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_source() -> dict:
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SOURCE_REPO, text=True).strip()
    if head != SOURCE_COMMIT:
        raise RuntimeError(f"zf-burst HEAD {head} != {SOURCE_COMMIT}")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=SOURCE_REPO, text=True).strip():
        raise RuntimeError("zf-burst source checkout is not clean")
    files = {}
    for path in sorted(PAYLOAD_DIR.iterdir()):
        if not path.is_file():
            continue
        original = SOURCE_REPO / "src" / "payload" / path.name
        if path.name == "icons_png.h":
            original = SOURCE_REPO / "src" / "icons_png.h"
        exists = original.is_file()
        files[path.name] = {"local_sha256": sha(path.read_bytes()),
                            "upstream_sha256": sha(original.read_bytes()) if exists else None,
                            "byte_identical_to_upstream": exists and path.read_bytes() == original.read_bytes()}
    for name in ("nef.c", "nef.h", "c7d5_zf.h", "icons_png.h"):
        if not files[name]["byte_identical_to_upstream"]:
            raise RuntimeError(f"checked upstream source {name} differs from the pinned source")
    return {"repository": str(SOURCE_REPO), "commit": head, "files": files}


def compile_payload(gcc: str, prefix: str, workdir: Path) -> tuple:
    upstream = upstream_generator()
    text_hooks = [row for row in upstream.TEXT_HOOKS if row[0] not in ("d3_rule", "menu_text")]
    data_ptrs = [row for row in upstream.DATA_PTRS if row[0] != "d3_slot3"]
    cflags = [gcc, "-std=c11", "-Os", "-Wall", "-Wextra", "-Werror", "-Wconversion", "-Wshadow",
              "-ffreestanding", "-fno-builtin", "-mgeneral-regs-only", "-ffixed-x18", "-mstrict-align",
              "-mno-outline-atomics", "-fno-stack-protector", "-fno-unwind-tables",
              "-fno-asynchronous-unwind-tables", "-fno-pic", "-fno-pie", "-ffunction-sections",
              "-fdata-sections", f"-DZFB_CAVE_A_ADDR={CAVE_A:#x}", f"-DZFB_CAVE_B_ADDR={CAVE_B:#x}",
              "-I", str(PAYLOAD_DIR)]
    workdir.mkdir(parents=True, exist_ok=False)
    objects = {}
    for name in ("entry", "entry_native"):
        obj = workdir / f"{name}.o"
        objects[name] = obj
        defs = [f"--defsym={key}={DEFAULTS[key]:#x}" for key in ("ZFB_PAYLOAD_VERSION", "ZFB_CAVE_A")]
        subprocess.run([f"{prefix}as", *defs, "-o", str(obj), str(PAYLOAD_DIR / f"{name}.S")], check=True)
    for name in ("hsfc", "nef", "native_runtime", "icons"):
        obj = workdir / f"{name}.o"
        objects[name] = obj
        subprocess.run([*cflags, "-c", str(PAYLOAD_DIR / f"{name}.c"), "-o", str(obj)], check=True)
    ld_path = workdir / "payload.ld"
    elf = workdir / "payload.elf"
    ld_path.write_text(linker_script(), encoding="utf-8")
    roots = {row[-1] for row in text_hooks} | {row[-1] for row in data_ptrs}
    roots |= {"slot40_burst", "slot41_burst", "release_set_adapter", "t_burst_boot", "t_burst_reinit",
              "release_commit_c20", "release_commit_c25", "zfb_native_icons", "zfb_boot_init"}
    subprocess.run([f"{prefix}ld", "-m", "aarch64elf", "--gc-sections", "--orphan-handling=error",
                    "-T", str(ld_path), *[f"--defsym={key}={value:#x}" for key, value in DEFAULTS.items()],
                    *[f"--undefined={name}" for name in sorted(roots)], "-e", "zfb_head",
                    "entry.o", "entry_native.o", "hsfc.o", "native_runtime.o", "nef.o", "icons.o",
                    "-o", str(elf)], cwd=workdir, check=True)
    binaries = {}
    for section, name, maximum in ((".cave_a", "payload-a.bin", CAVE_MAX),
                                   (".cave_b", "payload-b.bin", CAVE_MAX),
                                   (".assets", "assets.bin", ASSET_MAX)):
        output = workdir / name
        subprocess.run([f"{prefix}objcopy", "-O", "binary", "-j", section, str(elf), str(output)], check=True)
        data = output.read_bytes()
        if name == "assets.bin":
            data += bytes(-len(data) % 8)
        if not data or len(data) > maximum or len(data) % 8:
            raise RuntimeError(f"invalid {section} size {len(data)}")
        binaries[name] = data
    nm = subprocess.check_output([f"{prefix}nm", "-n", str(elf)], text=True)
    symbols = {parts[2]: int(parts[0], 16) for line in nm.splitlines()
               if len(parts := line.split()) == 3}
    return binaries, symbols, text_hooks, data_ptrs, upstream.DATA_WORDS


def shared_collisions(text_hooks) -> list:
    sys.path.insert(0, str(HERE.parent / "c301_video"))
    from merged import slots  # noqa: E402
    owners = {}
    for slot, va, kind in slots.site_words():
        owners[va] = {"slot": slot.index, "name": slot.name, "kind": kind}
    return [{"name": name, "va": hex(va), **owners[va]} for name, va, _, _, _ in text_hooks if va in owners]


def main() -> int:
    global SOURCE_REPO, CAVE_A, CAVE_B
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--gcc", default="aarch64-linux-gnu-gcc")
    parser.add_argument("--binutils-prefix", default="aarch64-linux-gnu-")
    parser.add_argument("--source-repo", type=Path, default=SOURCE_REPO)
    parser.add_argument("--cave-a", type=lambda x: int(x, 0), default=CAVE_A)
    parser.add_argument("--cave-b", type=lambda x: int(x, 0), default=CAVE_B)
    args = parser.parse_args()
    SOURCE_REPO = args.source_repo
    CAVE_A, CAVE_B = args.cave_a, args.cave_b
    DEFAULTS["ZFB_CAVE_A"] = CAVE_A
    if args.out.exists():
        raise SystemExit(f"output directory already exists: {args.out}")
    source = check_source()
    binaries, symbols, text_hooks, data_ptrs, data_words = compile_payload(args.gcc, args.binutils_prefix, args.out)
    for name, data in binaries.items():
        (args.out / name).write_bytes(data)
    collisions = shared_collisions(text_hooks)
    manifest = {
        "schema": "zf-c301-native-burst-payload/v2", "source": source,
        "toolchain": {"gcc": subprocess.check_output([args.gcc, "--version"], text=True).splitlines()[0],
                      "ld": subprocess.check_output([f"{args.binutils_prefix}ld", "--version"], text=True).splitlines()[0]},
        "layout": {"cave_a": hex(CAVE_A), "cave_b": hex(CAVE_B), "cave_max": CAVE_MAX,
                   "assets": hex(ASSETS), "assets_max": ASSET_MAX,
                   "window2_copy_required_through": "0x408e3000",
                   "state_cell": "0x0a02bc5e20", "state_bytes": "0x38000",
                   "boot_init": "0x40fd8a68/0x40fd8ea4 through existing OG continuations"},
        "artifacts": {name: {"bytes": len(data), "sha256": sha(data)} for name, data in binaries.items()},
        "symbols": {name: hex(value) for name, value in sorted(symbols.items())},
        "text_hooks": [{"name": name, "va": hex(va), "stock": hex(stock), "kind": kind, "symbol": symbol,
                        "target": hex(symbols[symbol]), "installed_by_native_d3": False}
                       for name, va, stock, kind, symbol in text_hooks],
        "data_pointers": [{"name": name, "va": hex(va), "stock": hex(stock), "symbol": symbol,
                           "target": hex(symbols[symbol]),
                           "installed_by_native_d3": name in ("pre_c30", "pre_c15")}
                          for name, va, stock, symbol in data_ptrs],
        "data_words": [{"name": name, "va": hex(va), "stock": hex(stock), "installed_by_native_d3": False}
                       for name, va, stock in data_words],
        "shared_video_collisions": collisions,
        "shared_slot_adapters": {"40": "slot40_burst: LR=0x40e6d6cc only", "41": "slot41_burst: LR=0x40e67cb8 only"},
        "native_release": {"persistent_dsid": "0x06000205", "native_ram": "0x0a03e4a884",
                           "values": {"7": "C20 -> derived 6, 20fps", "8": "C25 -> derived 3, 25fps"},
                           "dormant_4_5_used": False, "dynamic_c15_c30_rename": False},
        "native_d3": {"dsid": "0x02001945", "code_to_tenths": list(native.D3_CODE_TO_TENTHS),
                      "formula": "(fps*tenths+9)/10", "foreign_values": 0,
                      "fenestra_steppers": False, "d3_greyout_hooks_removed": True},
        "camera_authoritative": {"raw_compression": {"1": "HE-star/index4", "3": "HE-star/index4", "4": "HE/index2"},
                                 "module_rate_override": False, "image_quality": True,
                                 "jpeg_grade_and_star": True},
        "hsfc_raw_ad_bits_zero_writes": 0,
        "nef": {"bits_per_sample": 14, "black_level_fallback": 1008, "actual_builder": "nef.c:nef_build"},
        "complete_native_burst": False,
    }
    if {row["va"] for row in collisions} != {"0x40e6d6c8", "0x40e67cb4"}:
        raise RuntimeError(f"unexpected shared-slot collision inventory: {collisions}")
    (args.out / "payload-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (args.out / "symbols.json").write_text(json.dumps(manifest["symbols"], indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"artifacts": manifest["artifacts"], "shared_video_collisions": collisions,
                      "complete_native_burst": False}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
