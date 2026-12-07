#!/usr/bin/env python3
"""Compile cave/anam_cave.c into Slice 5 (0x412C8000..0x412CBFFF) and emit zf_anam_payload.h."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import capstone

ROOT = Path(__file__).resolve().parent

BASE_VA = 0x40160000
CAVE_VA = 0x412C8000
CAVE_BYTES = 0x4000

FP_REG_RE = re.compile(r"\b([vqdsb]\d{1,2}|h\d{1,2}|fpcr|fpsr)\b")
FP_MNEM_PREFIXES = (
    "fmov", "fadd", "fsub", "fmul", "fdiv", "fcmp", "fcvt",
    "scvtf", "ucvtf", "dup", "movi", "ins", "umov",
)

# 20 direct BL sites + 1 BL-chained site (0x402FE308)
DIRECT_SITES: list[tuple[int, int, str, str]] = [
    (0x40EF7A64, 0x94093FC1, "dq_lv_window_hook", "dq.lv_window panel (0x40EF5048)"),
    (0x40EF9D48, 0x94093708, "dq_lv_window_hook", "dq.lv_window panel (0x40EF9C08)"),
    (0x40EF7B0C, 0x94093F97, "dq_lv_window_hook", "dq.lv_window HDMI  (0x40EF5048)"),
    (0x40EF9DC0, 0x940936EA, "dq_lv_window_hook", "dq.lv_window HDMI  (0x40EF9C08)"),
    (0x40EF699C, 0x940D1AA9, "dq_view_mask_hook", "dq.view_mask memcmp"),
    (0x41015F38, 0x94005223, "dq_canvas_spec_hook", "dq.canvas_spec site 1"),
    (0x40E5B2F4, 0x94073D34, "dq_canvas_spec_hook", "dq.canvas_spec site 2"),
    (0x4038CB70, 0x94000297, "dq_af_rect_panel_hook", "dq.af_rect main"),
    (0x4038CD20, 0x9400022B, "dq_af_rect_panel_hook", "dq.af_rect second"),
    (0x4038CDFC, 0x940001F4, "dq_af_rect_panel_hook", "dq.af_rect multi"),
    (0x4038D814, 0x97FFFF6E, "dq_af_rect_dev_entry",  "dq.af_rect per-device w19"),
    (0x4044B3B0, 0x940000DF, "dq_touch_hook", "dq.touch site 1"),
    (0x4044B47C, 0x940000AC, "dq_touch_hook", "dq.touch site 2"),
    (0x4044B494, 0x940000A6, "dq_touch_hook", "dq.touch site 3"),
    (0x4044B4A0, 0x940000A3, "dq_touch_hook", "dq.touch site 4"),
    (0x4044B5E0, 0x94000053, "dq_touch_hook", "dq.touch site 5"),
    (0x4038CBB4, 0x9401A2A1, "dq_lit_hook", "dq.lit"),
    (0x4041F060, 0x97FF846A, "dq_nav_rect_hook", "dq.nav_rect"),
    (0x40CF0F3C, 0x97FFD6B0, "mov_pasp_hook", "mov.pasp site 1"),
    (0x40CF10A0, 0x97FFD657, "mov_pasp_hook", "mov.pasp site 2"),
]

H265_PARAM_SITE = (0x402FE308, 0x940008F8, "h265_enc_param_hook")


def enc_bl(src_va: int, dst_va: int) -> int:
    delta = dst_va - src_va
    assert (delta & 3) == 0 and -(1 << 27) <= delta < (1 << 27), f"BL out of range: {src_va:#x} -> {dst_va:#x}"
    return 0x94000000 | ((delta >> 2) & 0x03FFFFFF)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--eg", type=Path, default=None, help="Optional path to decrypted Zf C 3.01 EG image for verification")
    args = ap.parse_args()

    if args.eg is not None:
        eg = args.eg.resolve(strict=True).read_bytes()
        if any(eg[CAVE_VA - BASE_VA : CAVE_VA + CAVE_BYTES - BASE_VA]):
            raise RuntimeError(f"Cave [{CAVE_VA:#x}, {CAVE_VA + CAVE_BYTES:#x}) is NOT zero in --eg!")
        for va, orig_w, _, desc in DIRECT_SITES:
            got = struct.unpack_from("<I", eg, va - BASE_VA)[0]
            if got != orig_w:
                raise RuntimeError(f"Preimage mismatch @ {va:#x} ({desc}): stock={got:#010x} != {orig_w:#010x}")
        got_h265 = struct.unpack_from("<I", eg, H265_PARAM_SITE[0] - BASE_VA)[0]
        if got_h265 != H265_PARAM_SITE[1]:
            raise RuntimeError(f"Preimage mismatch @ {H265_PARAM_SITE[0]:#x}: stock={got_h265:#010x} != {H265_PARAM_SITE[1]:#010x}")

    env = os.environ.copy()
    gcc = shutil.which("aarch64-linux-gnu-gcc", path=env.get("PATH"))
    ld = shutil.which("aarch64-linux-gnu-ld", path=env.get("PATH"))
    nm = shutil.which("aarch64-linux-gnu-nm", path=env.get("PATH"))
    objcopy = shutil.which("aarch64-linux-gnu-objcopy", path=env.get("PATH"))
    if not all((gcc, ld, nm, objcopy)):
        raise RuntimeError("Missing aarch64-linux-gnu toolchain on PATH")

    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)
        obj = tdir / "anam_cave.o"
        elf = tdir / "anam_cave.elf"
        binf = tdir / "anam_cave.bin"
        text_bin = tdir / "anam_cave.text.bin"

        subprocess.run([
            gcc, "-std=c11", "-Os", "-ffreestanding", "-fno-builtin",
            "-mgeneral-regs-only", "-mstrict-align", "-ffixed-x18",
            "-Wall", "-Wextra", "-Werror", "-Wconversion", "-Wshadow",
            "-fno-asynchronous-unwind-tables", "-fno-unwind-tables",
            "-c", str(ROOT / "cave/anam_cave.c"), "-o", str(obj),
        ], check=True, env=env)

        subprocess.run([
            ld, "-T", str(ROOT / "cave/anam_cave.ld"),
            str(obj), "-o", str(elf),
        ], check=True, env=env)

        subprocess.run([objcopy, "-O", "binary", str(elf), str(binf)], check=True, env=env)
        subprocess.run([objcopy, "-O", "binary", "-j", ".text", str(elf), str(text_bin)], check=True, env=env)

        payload = binf.read_bytes()
        text_bytes = text_bin.read_bytes()
        if len(payload) > CAVE_BYTES:
            raise RuntimeError(f"Payload {len(payload)} B exceeds {CAVE_BYTES} B Slice 5 budget!")

        syms: dict[str, int] = {}
        nm_out = subprocess.check_output([nm, "-n", str(elf)], text=True, env=env)
        for line in nm_out.splitlines():
            parts = line.split()
            if len(parts) == 3:
                addr, kind, name = parts
                if kind == "U":
                    raise RuntimeError(f"Undefined symbol in cave ELF: {name}")
                syms[name] = int(addr, 16)

        cs = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        cs.detail = False
        n_insns = 0
        for off in range(0, len(text_bytes), 4):
            insns = list(cs.disasm(text_bytes[off : off + 4], CAVE_VA + 64 + off))
            if not insns:
                w = struct.unpack_from("<I", text_bytes, off)[0]
                raise RuntimeError(f"Undisassemblable word {w:#010x} in cave .text +0x{off:x}")
            ins = insns[0]
            if FP_REG_RE.search(ins.op_str.lower()) or ins.mnemonic.lower().startswith(FP_MNEM_PREFIXES):
                raise RuntimeError(f"FP/SIMD banned in EL1 cave @ +0x{off:x}: {ins.mnemonic} {ins.op_str}")
            n_insns += 1

    pad = (-len(payload)) & 7
    payload += b"\x00" * pad

    required_syms = [
        "dq_lv_window_hook", "dq_view_mask_hook", "dq_canvas_spec_hook",
        "dq_af_rect_panel_hook", "dq_af_rect_dev_entry", "dq_touch_hook",
        "dq_lit_hook", "dq_nav_rect_hook", "dq_pb_fit_cb", "dq_pb_prev_cb",
        "mov_pasp_hook", "h265_enc_param_hook",
    ]
    for s in required_syms:
        if s not in syms:
            raise RuntimeError(f"Missing required cave symbol: {s}")

    lines: list[str] = [
        "/* GENERATED by generate_payload.py — DO NOT EDIT.",
        f" * Slice 5 EL1 cave @ 0x{CAVE_VA:08x}: {len(payload)} B ({n_insns} AArch64 insns, 0 FP/SIMD).",
        " */",
        "#ifndef ZF_ANAM_PAYLOAD_H",
        "#define ZF_ANAM_PAYLOAD_H",
        "#include <stdint.h>",
        "",
        f"#define ZF_ANAM_PAYLOAD_BYTES     {len(payload)}u",
        "#define ZF_ANAM_MAGIC             0x414e414du",
        "#define ZF_ANAM_OFF_MAGIC         0x00u",
        "#define ZF_ANAM_OFF_RATIO         0x04u",
        "#define ZF_ANAM_OFF_TAG_FILES     0x08u",
        "#define ZF_ANAM_OFF_DQ_STATE      0x0cu",
        "#define ZF_ANAM_OFF_RW_PA         0x10u",
        "#define ZF_ANAM_OFF_H265_CHAIN    0x18u",
        "",
        f"#define ZF_ANAM_CB_PB_FIT_VA      UINT64_C(0x{syms['dq_pb_fit_cb']:08x})",
        f"#define ZF_ANAM_CB_PB_PREV_VA     UINT64_C(0x{syms['dq_pb_prev_cb']:08x})",
        f"#define ZF_ANAM_H265_SITE_VA      UINT64_C(0x{H265_PARAM_SITE[0]:08x})",
        f"#define ZF_ANAM_H265_ORIG_W       0x{H265_PARAM_SITE[1]:08x}u",
        f"#define ZF_ANAM_H265_HOOK_VA      UINT64_C(0x{syms['h265_enc_param_hook']:08x})",
        f"#define ZF_ANAM_H265_NEW_W        0x{enc_bl(H265_PARAM_SITE[0], syms['h265_enc_param_hook']):08x}u",
        "",
        "typedef struct { uint32_t va; uint32_t orig_w; uint32_t new_w; } ZfAnamTextPatch;",
        "",
        f"static const ZfAnamTextPatch zf_anam_text_patches[{len(DIRECT_SITES)}] = {{",
    ]
    for va, orig_w, sym, desc in DIRECT_SITES:
        new_w = enc_bl(va, syms[sym])
        lines.append(f"    {{ 0x{va:08x}u, 0x{orig_w:08x}u, 0x{new_w:08x}u }}, /* {desc} -> {sym} */")
    lines.append("};")
    lines.append("")
    lines.append(f"static const uint8_t zf_anam_payload[{len(payload)}] = {{")
    for off in range(0, len(payload), 16):
        chunk = ", ".join(f"0x{b:02x}u" for b in payload[off : off + 16])
        lines.append(f"    {chunk},")
    lines.append("};")
    lines.append("")
    lines.append("#endif /* ZF_ANAM_PAYLOAD_H */")
    lines.append("")

    out_path = ROOT / "zf_anam_payload.h"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {out_path.name} ({len(payload)} B, {n_insns} insns, 0 FP/SIMD)")


if __name__ == "__main__":
    main()
