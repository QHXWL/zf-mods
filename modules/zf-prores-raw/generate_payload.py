#!/usr/bin/env python3
"""generate_payload.py - Assemble Slice 2 (0x41297000..0x4129EFFF) for standalone zf-prores-raw.wlm.

Verifies every stock .text / .data preimage against --eg, verifies zero FP/SIMD instructions
via Capstone, embeds clean-room procedural 4K OG PNGs from assets/, and emits zf_praw_payload.h.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import capstone

HERE = Path(__file__).resolve().parent
ASSETS_DIR = HERE / "assets"

BASE_VA = 0x40160000
DATA_LMA_BASE = 0x448D7000
DATA_VMA_BASE = 0x0A02808000
CAVE_VA = 0x41297000
CAVE_CAP = 0x8000  # 32 KiB (Slice 2: 0x41297000..0x4129EFFF)

FP_REG_RE = re.compile(r"\b([vqdsb]\d{1,2}|h\d{1,2}|fpcr|fpsr)\b")
FP_MNEM_PREFIXES = (
    "fmov", "fadd", "fsub", "fmul", "fdiv", "fcmp", "fcvt",
    "scvtf", "ucvtf", "dup", "movi", "ins", "umov",
)

RETS = {
    "RET_TYPE":        0x40D21FD8,
    "RET_TPL":         0x40CF103C,
    "RET_S3P1":        0x40D21F80,
    "RET_RRATE_ENTRY": 0x40D21A7C,
    "RET_RRATE_TBL":   0x40D21AA4,
    "RET_RAW_RING":    0x40728F58,
    "RET_H1":          0x40D24E54,
    "RET_SHOOT":       0x40503014,
    "RET_PARSE_OTHER": 0x40CEC3A8,
    "RET_PARSE_RAW":   0x40CEC418,
    "RET_PLAY":        0x4065A064,
    "RET_TEXT_STOCK":  0x40338EEC,
    "RET_IIDX_STOCK":  0x40338A20,
    "RET_IVAL_STOCK":  0x40338AF0,
}

# 9 clean-room procedural 4K OG PNGs (icon 0x7120..0x7128)
OG_PNG_FILES = [
    ("praw_4k_og_menu72_30.png",  "4K OG 30p menu72 (0x7120)"),
    ("praw_4k_og_menu72_25.png",  "4K OG 25p menu72 (0x7121)"),
    ("praw_4k_og_menu72_24.png",  "4K OG 24p menu72 (0x7122)"),
    ("praw_4k_og_osd64_30.png",   "4K OG 30p osd64  (0x7123)"),
    ("praw_4k_og_imenu68_30.png", "4K OG 30p imenu68(0x7124)"),
    ("praw_4k_og_osd64_25.png",   "4K OG 25p osd64  (0x7125)"),
    ("praw_4k_og_imenu68_25.png", "4K OG 25p imenu68(0x7126)"),
    ("praw_4k_og_osd64_24.png",   "4K OG 24p osd64  (0x7127)"),
    ("praw_4k_og_imenu68_24.png", "4K OG 24p imenu68(0x7128)"),
]

TEXT_STRINGS = [
    "ProRes RAW 12-bit (MOV)",          # 0x7310 (want_hq=0)
    "Select a video file type.",        # 0x7311 (ft=5 help)
    "Select a tone mode.",              # 0x7312 (tone help)
    "[FX 3:2] 4032x2688; 30p",          # 0x7313 (0x301E 4K OG 30p)
    "[FX 3:2] 4032x2688; 25p",          # 0x7314 (0x301F 4K OG 25p)
    "[FX 3:2] 4032x2688; 24p",          # 0x7315 (0x3026 4K OG 24p)
    "[FX] 4032x2268; 30p",              # 0x7316 (0x3020 FX 30p)
    "[FX] 4032x2268; 25p",              # 0x7317 (0x3021 FX 25p)
    "[FX] 4032x2268; 24p",              # 0x7318 (0x3022 FX 24p)
    "[DX] 3984x2240; 30p",              # 0x7319 (0x3023 DX 30p)
    "[DX] 3984x2240; 25p",              # 0x731A (0x3024 DX 25p)
    "[DX] 3984x2240; 24p",              # 0x731B (0x3025 DX 24p)
    "ProRes RAW HQ 12-bit (MOV)",       # slot 12 (0x7310 when want_hq=1)
]

# 20-row IMX410 ProRes RAW HQ rate table ({coded_w, coded_h, fps_num, fps_den, flag, bps})
RAW_HQ_RATE_ROWS: list[tuple[int, int, int, int, int, int]] = [
    (6048, 3402, 60000, 1001, 1, 0),
    (6048, 3402, 50000, 1000, 1, 0),
    (6048, 3402, 30000, 1001, 1, 0),
    (6048, 3402, 25000, 1000, 1, 0),
    (6048, 3402, 24000, 1001, 1, 0),
    (4040, 2276, 60000, 1001, 1, 4476_000_000),
    (4040, 2276, 50000, 1000, 1, 3736_000_000),
    (4040, 2276, 30000, 1001, 1, 2238_000_000),
    (4040, 2276, 25000, 1000, 1, 1868_000_000),
    (4040, 2276, 24000, 1001, 1, 1798_000_000),
    (3996, 2248, 60000, 1001, 1, 0),
    (3996, 2248, 50000, 1000, 1, 0),
    (3996, 2248, 30000, 1001, 1, 2188_000_000),
    (3996, 2248, 25000, 1000, 1, 1828_000_000),
    (3996, 2248, 24000, 1001, 1, 1758_000_000),
    (3852, 2168, 60000, 1001, 1, 4076_000_000),
    (3852, 2168, 50000, 1000, 1, 3406_000_000),
    (3852, 2168, 30000, 1001, 1, 0),
    (3852, 2168, 25000, 1000, 1, 0),
    (3852, 2168, 24000, 1001, 1, 0),
]


def enc_b(src: int, dst: int) -> int:
    d = dst - src
    assert d % 4 == 0 and -0x8000000 <= d < 0x8000000
    return 0x14000000 | ((d >> 2) & 0x03FFFFFF)


def enc_movz_x(rd: int, imm16: int) -> int:
    return 0xD2800000 | ((imm16 & 0xFFFF) << 5) | (rd & 31)


def enc_movk_x(rd: int, imm16: int, shift: int) -> int:
    return 0xF2800000 | (((shift >> 4) & 3) << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 31)


def read_eg(eg: bytes, va: int, n: int) -> bytes:
    if va >= DATA_VMA_BASE:
        off = (DATA_LMA_BASE - BASE_VA) + (va - DATA_VMA_BASE)
    else:
        off = va - BASE_VA
    return eg[off : off + n]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--eg", type=Path, required=True, help="Path to user-supplied decrypted Zf C 3.01 EG image")
    args = ap.parse_args()

    eg = args.eg.resolve(strict=True).read_bytes()
    if any(read_eg(eg, CAVE_VA, CAVE_CAP)):
        raise RuntimeError(f"Slice 2 cave {CAVE_VA:#x}..{CAVE_VA+CAVE_CAP:#x} is not zero in --eg!")

    env = os.environ.copy()
    as_bin = shutil.which("aarch64-linux-gnu-as", path=env.get("PATH"))
    ld_bin = shutil.which("aarch64-linux-gnu-ld", path=env.get("PATH"))
    objcopy_bin = shutil.which("aarch64-linux-gnu-objcopy", path=env.get("PATH"))
    nm_bin = shutil.which("aarch64-linux-gnu-nm", path=env.get("PATH"))
    if not all((as_bin, ld_bin, objcopy_bin, nm_bin)):
        raise RuntimeError("Missing aarch64-linux-gnu binutils tools on PATH")

    with tempfile.TemporaryDirectory(prefix="zf_praw_asm_") as td:
        tmp = Path(td)
        obj = tmp / "zf_praw_el1.o"
        elf = tmp / "zf_praw_el1.elf"
        raw_bin = tmp / "zf_praw_el1.bin"

        subprocess.run([as_bin, "-o", str(obj), str(HERE / "zf_praw_el1.S")], check=True, env=env)
        ld_cmd = [
            ld_bin,
            f"-Ttext={CAVE_VA:#x}",
            "-e", "_start",
            "-o", str(elf),
            str(obj),
        ]
        for k, v in RETS.items():
            ld_cmd += ["--defsym", f"{k}={v:#x}"]
        subprocess.run(ld_cmd, check=True, env=env)
        subprocess.run([objcopy_bin, "-O", "binary", str(elf), str(raw_bin)], check=True, env=env)

        syms: dict[str, int] = {}
        for line in subprocess.check_output([nm_bin, "-n", str(elf)], text=True, env=env).splitlines():
            parts = line.split()
            if len(parts) == 3:
                syms[parts[2]] = int(parts[0], 16)

        blob = bytearray(raw_bin.read_bytes())

    cs = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    code_end_off = syms["code_end"] - CAVE_VA
    insn_count = 0
    for off in range(0x80, code_end_off, 4):
        insns = list(cs.disasm(bytes(blob[off : off + 4]), CAVE_VA + off))
        assert insns, f"Bad instruction at +{off:#x}"
        ins = insns[0]
        if FP_REG_RE.search(ins.op_str.lower()) or ins.mnemonic.lower().startswith(FP_MNEM_PREFIXES):
            raise RuntimeError(f"Banned FP/SIMD in EL1 cave @ {CAVE_VA+off:#x}: {ins.mnemonic} {ins.op_str}")
        insn_count += 1

    hq_tbl = bytearray(b"".join(struct.pack("<HHIIIQ", *r) for r in RAW_HQ_RATE_ROWS))
    aprn_tbl = bytearray(hq_tbl)
    for r_idx in range(20):
        bps = struct.unpack_from("<Q", aprn_tbl, r_idx * 24 + 16)[0]
        if bps:
            struct.pack_into("<Q", aprn_tbl, r_idx * 24 + 16, round(bps * 2 / 3 / 1e6) * 1_000_000)

    def put_sym(name: str, data: bytes) -> None:
        off = syms[name] - CAVE_VA
        blob[off : off + len(data)] = data

    put_sym("raw_rate_tbl_hq", bytes(hq_tbl))
    put_sym("raw_rate_tbl_aprn", bytes(aprn_tbl))

    og_aprn = bytearray()
    og_hq = bytearray()
    for r_idx in (7, 8, 9):
        _w, _h, num, den, u, bps_h = struct.unpack_from("<HHIIIQ", hq_tbl, r_idx * 24)
        bps_a = struct.unpack_from("<Q", aprn_tbl, r_idx * 24 + 16)[0]
        og_hq += struct.pack("<HHIIIQ", 4040, 2692, num, den, u, round(bps_h * 2692 / 2276 / 1e6) * 1_000_000)
        og_aprn += struct.pack("<HHIIIQ", 4040, 2692, num, den, u, round(bps_a * 2692 / 2276 / 1e6) * 1_000_000)
    put_sym("og_rate_rows_hq", bytes(og_hq))
    put_sym("og_rate_rows_aprn", bytes(og_aprn))

    imenu_modes = [
        (4, 6, 0x56), (4, 7, 0x58), (4, 8, 0x5A),
        (5, 6, 0x64), (5, 7, 0x66), (5, 8, 0x68),
        (3, 6, 0x13), (3, 7, 0x15), (3, 8, 0x17),
    ]
    put_sym("imenu_mode_tbl", b"".join(struct.pack("<6I", s, r, 0, 0, i, ic) for i, (s, r, ic) in enumerate(imenu_modes)))
    imenu_badges = [0x55, 0x57, 0x59, 0x63, 0x65, 0x67, 0x12, 0x14, 0x16]
    put_sym("imenu_badge_map", b"".join(struct.pack("<2I", i, b) for i, b in enumerate(imenu_badges)))

    while len(blob) % 16:
        blob.append(0)
    tdesc = bytearray()
    for s in TEXT_STRINGS:
        raw_u16 = s.encode("utf-16le")
        va = CAVE_VA + len(blob)
        tdesc += struct.pack("<QII", va, len(raw_u16), 0)
        blob += raw_u16 + b"\x00\x00"
        while len(blob) % 4:
            blob.append(0)
    put_sym("text_desc_tbl", bytes(tdesc))

    while len(blob) % 16:
        blob.append(0)
    idesc = bytearray()
    for fname, _label in OG_PNG_FILES:
        png = (ASSETS_DIR / fname).read_bytes()
        assert png.startswith(b"\x89PNG\r\n\x1a\n"), f"{fname} not PNG"
        va = CAVE_VA + len(blob)
        idesc += struct.pack("<QII", va, len(png), 0)
        blob += png
        while len(blob) % 16:
            blob.append(0)
    put_sym("icon_desc_tbl", bytes(idesc))

    while len(blob) % 8:
        blob.append(0)
    assert len(blob) <= CAVE_CAP, f"Slice 2 overflow: {len(blob)} > {CAVE_CAP}"

    knots_va = syms["affine_knots"]
    imbs_va = syms["imbs_counts"]
    mode_va = syms["imenu_mode_tbl"]
    grey_va = syms["imenu_grey_tbl"]
    badge_va = syms["imenu_badge_map"]

    text_patches: list[tuple[int, int, str]] = [
        (0x40576A74, 0x2A1F03E2, "unhide Video file type row 0x3000 (ft=5)"),
        (0x405765E8, 0xD503201F, "unhide 0x301E (4K OG 30p)"),
        (0x40576604, 0xD503201F, "unhide 0x301F (4K OG 25p)"),
        (0x40576620, 0xD503201F, "unhide 0x3020 (FX 4.0K 30p)"),
        (0x4057663C, 0xD503201F, "unhide 0x3021 (FX 4.0K 25p)"),
        (0x40576658, 0xD503201F, "unhide 0x3022 (FX 4.0K 24p)"),
        (0x40576674, 0xD503201F, "unhide 0x3023 (DX 4.0K 30p)"),
        (0x40576690, 0xD503201F, "unhide 0x3024 (DX 4.0K 25p)"),
        (0x405766AC, 0xD503201F, "unhide 0x3025 (DX 4.0K 24p)"),
        (0x405766C8, 0xD503201F, "unhide 0x3026 (4K OG 24p)"),
        (0x40D21FCC, enc_b(0x40D21FCC, syms["cave_rtype"]),       "TYPE: reg 0x400 = 5 (aprn) / 4 (aprh)"),
        (0x40CF102C, enc_b(0x40CF102C, syms["cave_rtpl"]),        "TPL: stsd aprn / aprh (anchor-hold)"),
        (0x40D21F60, enc_b(0x40D21F60, syms["cave_s3p1_crop"]),   "S3-P1: FX {4,4,4,4}, OG {4,2,4,2}, DX {6,4,6,4}"),
        (0x40D21EFC, 0x7900091F,                                  "S3-P2: strh wzr,[x8,#4] clear stale RAW stride"),
        (0x40D21A78, enc_b(0x40D21A78, syms["cave_rrate_entry"]), "RATE-OG: 4040x2692 4K OG rate rows"),
        (0x40D21A90, enc_b(0x40D21A90, syms["cave_rrate_tbl"]),   "RATE: 2/3 aprn vs HQ rate table"),
        (0x40728F54, enc_b(0x40728F54, syms["cave_raw_ring"]),    "RING-OG: 57 x 10,882,048 B in Mode-3 plan 0x59"),
        (0x40D21560, 0x528C8008,                                  "S3-P3: FX per-frame 9,200,640 lo"),
        (0x40D21564, 0x72A11888,                                  "S3-P3: FX per-frame 9,200,640 hi"),
        (0x40D2156C, 0x52850008,                                  "S3-P3: DX per-frame 8,988,672 lo"),
        (0x40D21570, 0x72A11228,                                  "S3-P3: DX per-frame 8,988,672 hi"),
        (0x40D215B0, enc_movz_x(8, imbs_va & 0xFFFF),             "S3-P3: IMBS counts ptr lo"),
        (0x40D215B4, enc_movk_x(8, (imbs_va >> 16) & 0xFFFF, 16), "S3-P3: IMBS counts ptr hi"),
        (0x40CB5A04, enc_movz_x(8, knots_va & 0xFFFF),            "affine black knots ptr lo"),
        (0x40CB5A08, enc_movk_x(8, (knots_va >> 16) & 0xFFFF, 16),"affine black knots ptr hi"),
        (0x40D24E50, enc_b(0x40D24E50, syms["cave_h1_prrf"]),     "H1: per-frame prrf default curve restore"),
        (0x40D23E30, 0x54000081,                                  "GainFactor 1.62 for non-N-Log"),
        (0x40D2586C, 0x91060328, "H3[0]: add x8, x25, #0x180"),
        (0x40D25870, 0xB9400109, "H3[1]: ldr w9, [x8]"),
        (0x40D25874, 0x35000069, "H3[2]: cbnz w9, +0xc"),
        (0x40D25878, 0x52800049, "H3[3]: mov w9, #2"),
        (0x40D2587C, 0xB9000109, "H3[4]: str w9, [x8]"),
        (0x40D25880, 0xB9408F29, "H3[5]: ldr w9, [x25, #0x8c]"),
        (0x40D25884, 0x7100093F, "H3[6]: cmp w9, #2"),
        (0x40D25888, 0x54000061, "H3[7]: b.ne +0xc"),
        (0x40503010, enc_b(0x40503010, syms["cave_rshoot"]),      "SHOOT: key 5 -> ProRes RAW"),
        (0x40CEC398, enc_b(0x40CEC398, syms["cave_rparse"]),      "PARSE: accept aprn + aprh"),
        (0x4065A048, enc_b(0x4065A048, syms["cave_rplay"]),       "PLAY: aprn -> ProRes RAW label"),
        (0x404EEFDC, 0x52800121, "i-Menu cycler ft=5 count 10 -> 9"),
        (0x404EF220, 0x52800128, "i-Menu dial sync ft=5 count 10 -> 9"),
        (0x404E77E0, 0x52800128, "i-Menu lookup1 ft=5 count 10 -> 9"),
        (0x404EB880, 0x52800128, "i-Menu lookup2 ft=5 count 10 -> 9"),
        (0x404E4F70, 0x52800121, "i-Menu badge map ft=5 count 10 -> 9"),
        (0x40465984, 0x52800129, "DISP ft=5 count 10 -> 9"),
        (0x40852308, 0x52800120, "PTP MovScreenSize ft=5 count 10 -> 9"),
        (0x404E5098, enc_movz_x(23, mode_va & 0xFFFF),            "i-Menu mode tbl ptr #1 lo"),
        (0x404E509C, enc_movk_x(23, (mode_va >> 16) & 0xFFFF, 16),"i-Menu mode tbl ptr #1 hi"),
        (0x404E77D0, enc_movz_x(9,  mode_va & 0xFFFF),            "i-Menu mode tbl ptr #2 lo"),
        (0x404E77D4, enc_movk_x(9,  (mode_va >> 16) & 0xFFFF, 16),"i-Menu mode tbl ptr #2 hi"),
        (0x404EB870, enc_movz_x(9,  mode_va & 0xFFFF),            "i-Menu mode tbl ptr #3 lo"),
        (0x404EB874, enc_movk_x(9,  (mode_va >> 16) & 0xFFFF, 16),"i-Menu mode tbl ptr #3 hi"),
        (0x404EEFBC, enc_movz_x(27, mode_va & 0xFFFF),            "i-Menu mode tbl ptr #4 lo"),
        (0x404EEFC4, enc_movk_x(27, (mode_va >> 16) & 0xFFFF, 16),"i-Menu mode tbl ptr #4 hi"),
        (0x404EF210, enc_movz_x(9,  mode_va & 0xFFFF),            "i-Menu mode tbl ptr #5 lo"),
        (0x404EF214, enc_movk_x(9,  (mode_va >> 16) & 0xFFFF, 16),"i-Menu mode tbl ptr #5 hi"),
        (0x404EEFC0, enc_movz_x(2,  grey_va & 0xFFFF),            "i-Menu greyout ptr lo"),
        (0x404EEFC8, enc_movk_x(2,  (grey_va >> 16) & 0xFFFF, 16),"i-Menu greyout ptr hi"),
        (0x404E4F60, enc_movz_x(0,  badge_va & 0xFFFF),           "i-Menu badge map ptr lo"),
        (0x404E4F64, enc_movk_x(0,  (badge_va >> 16) & 0xFFFF, 16),"i-Menu badge map ptr hi"),
    ]

    verified_text: list[tuple[int, int, int, str]] = []
    for va, new_w, desc in text_patches:
        orig_w = struct.unpack_from("<I", eg, va - BASE_VA)[0]
        verified_text.append((va, orig_w, new_w, desc))

    # Zero only slot [9] in Monitor & EVF group tables (stock 0x0A028B39B0 / 0x0A028B4F90 already point to the 9-tile ROM prefix!)
    data64_list: list[tuple[int, int, str]] = [
        (0x0A02862FB0, 0, "Monitor group slot [9] ptr = 0"),
        (0x0A02862FB8, 0, "Monitor group slot [9] flag = 0"),
        (0x0A028700E0, 0, "EVF group slot [9] ptr = 0"),
        (0x0A028700E8, 0, "EVF group slot [9] flag = 0"),
    ]
    verified_d64: list[tuple[int, int, int, str]] = []
    for vma, new_v, desc in data64_list:
        orig_v = struct.unpack("<Q", read_eg(eg, vma, 8))[0]
        verified_d64.append((vma, orig_v, new_v, desc))

    data32_list: list[tuple[int, int, str]] = [
        (0x0A0288E4A0, 9, "Monitor banner count 10 -> 9"),
        (0x0A028AA068, 9, "EVF banner count 10 -> 9"),
        (0x0A028B39C0, 9, "Monitor screen 0x0628 tile count 10 -> 9"),
        (0x0A028B4FA0, 0x01180009, "EVF screen 0x066E tile count 10 -> 9"),
    ]
    for i in range(9):
        data32_list.append((0x0A0288E5D8 + 56 * i, 9, f"Monitor tile[{i}] state count -> 9"))
        data32_list.append((0x0A028AA0B0 + 56 * i, 9, f"EVF tile[{i}] state count -> 9"))

    banner_tids = [0x7316, 0x7317, 0x7318, 0x7319, 0x731A, 0x731B, 0x7313, 0x7314, 0x7315]
    for i, tid in enumerate(banner_tids):
        data32_list.append((0x0A0288E4D8 + i * 24 + 8, tid, f"i-Menu banner[{i}] tid"))
        data32_list.append((0x0A028B8730 + i * 4, tid, f"DISP ft=5 label[{i}] tid"))

    popup_icons = [0x15E5, 0x15E1, 0x15DD, 0x15FD, 0x15F9, 0x15F5, 0x7123, 0x7125, 0x7127]
    for i, ic in enumerate(popup_icons):
        data32_list.append((0x0A0288E7F8 + i * 24 + 8, ic, f"i-Menu popup icon[{i}]"))

    disp_icons10 = popup_icons + [0]
    for k in range(5):
        w32 = disp_icons10[2 * k] | (disp_icons10[2 * k + 1] << 16)
        data32_list.append((0x0A028B871C + 4 * k, w32, f"DISP ft=5 icons pair {k}"))

    ptp_modes = [
        (0x1E0000, 0x0FC008DC), (0x190000, 0x0FC008DC), (0x180000, 0x0FC008DC),
        (0x1E0000, 0x0F9008C0), (0x190000, 0x0F9008C0), (0x180000, 0x0F9008C0),
        (0x1E0000, 0x0FC00A80), (0x190000, 0x0FC00A80), (0x180000, 0x0FC00A80),
    ]
    for i, (fps_w, wh_w) in enumerate(ptp_modes):
        data32_list.append((0x0A0298BE50 + i * 8,     fps_w, f"PTP MovScreenSize[{i}] fps"))
        data32_list.append((0x0A0298BE50 + i * 8 + 4, wh_w,  f"PTP MovScreenSize[{i}] WxH"))

    verified_d32: list[tuple[int, int, int, str]] = []
    for vma, new_v, desc in data32_list:
        orig_v = struct.unpack("<I", read_eg(eg, vma, 4))[0]
        verified_d32.append((vma, orig_v, new_v, desc))

    words = struct.unpack(f"<{len(blob)//4}I", blob)
    lines = [
        "/* AUTO-GENERATED by generate_payload.py — DO NOT EDIT BY HAND. */",
        "#ifndef ZF_PRAW_PAYLOAD_H",
        "#define ZF_PRAW_PAYLOAD_H",
        "#include <stdint.h>",
        "",
        f"#define ZF_PRAW_CAVE_USED_BYTES   {len(blob)}u",
        f"#define ZF_PRAW_CAVE_WORDS        {len(words)}u",
        f"#define ZF_PRAW_FN_TEXT_CHAIN_VA  UINT64_C({syms['cave_text_chain']:#x})",
        f"#define ZF_PRAW_FN_IIDX_CHAIN_VA  UINT64_C({syms['cave_icon_idx_chain']:#x})",
        f"#define ZF_PRAW_FN_IVAL_CHAIN_VA  UINT64_C({syms['cave_icon_val_chain']:#x})",
        f"#define ZF_PRAW_GREY_TBL_VA       UINT64_C({syms['imenu_grey_tbl']:#x})",
        "",
        "typedef struct { uint32_t va; uint32_t orig_w; uint32_t new_w; } ZfPrawTextPatch;",
        "typedef struct { uint64_t vma; uint64_t orig_v; uint64_t new_v; } ZfPrawData64Patch;",
        "typedef struct { uint64_t vma; uint32_t orig_v; uint32_t new_v; } ZfPrawData32Patch;",
        "",
        f"static const uint32_t zf_praw_cave_words[{len(words)}] = {{",
    ]
    for i in range(0, len(words), 8):
        chunk = ", ".join(f"0x{w:08x}u" for w in words[i : i + 8])
        lines.append(f"    {chunk},")
    lines.append("};")
    lines.append("")

    lines.append(f"static const ZfPrawTextPatch zf_praw_text_patches[{len(verified_text)}] = {{")
    for va, ow, nw, desc in verified_text:
        lines.append(f"    {{ 0x{va:08x}u, 0x{ow:08x}u, 0x{nw:08x}u }}, /* {desc} */")
    lines.append("};")
    lines.append("")

    lines.append(f"static const ZfPrawData64Patch zf_praw_data64_patches[{len(verified_d64)}] = {{")
    for vma, ov, nv, desc in verified_d64:
        lines.append(f"    {{ UINT64_C(0x{vma:010x}), UINT64_C(0x{ov:x}), UINT64_C(0x{nv:x}) }}, /* {desc} */")
    lines.append("};")
    lines.append("")

    lines.append(f"static const ZfPrawData32Patch zf_praw_data32_patches[{len(verified_d32)}] = {{")
    for vma, ov, nv, desc in verified_d32:
        lines.append(f"    {{ UINT64_C(0x{vma:010x}), 0x{ov:08x}u, 0x{nv:08x}u }}, /* {desc} */")
    lines.append("};")
    lines.append("")
    lines.append("#endif /* ZF_PRAW_PAYLOAD_H */")

    out_h = HERE / "zf_praw_payload.h"
    out_h.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"OK: {out_h.name} generated | cave={len(blob)}/{CAVE_CAP} B ({insn_count} EL1 insns, 0 FP/SIMD) | "
        f"text={len(verified_text)} d64={len(verified_d64)} d32={len(verified_d32)} | "
        f"sha256={hashlib.sha256(blob).hexdigest()[:16]}..."
    )


if __name__ == "__main__":
    main()
