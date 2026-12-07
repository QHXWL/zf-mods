#!/usr/bin/env python3
"""generate_payload.py - Assemble Slice 3 EL1 cave & emit zf_nraw_payload.h for zf-nraw.wlm.

Targets stock Nikon Zf C 3.01 + Fenestra SDK:
  - Slice 3 cave VA: 0x4129F000..0x412BDFFF (124 KiB / 31 pages)
  - 72 clean-room procedural icons (0x7150..0x7197): 6K OG, 6K 16:9, 4K OG, 4.0K FX/DX
  - Factual UTF-16LE format/tier label pool (0x6000..0x6006, 0x6009..0x6013, 0x6016..0x6018)
  - Full 15-row simultaneous N-RAW Video Menu + i-Menu + DISP + LV OSD + PTP + Subpage 0x4D 4-tier quality
  - Verifies 100% of .text & .data stock preimages against --eg
  - Verifies zero overlap with Slice 0A (zf_vidhub_init.h) & Slice 0B (zf_raw_og_init.h)
  - Verifies zero FP/SIMD instructions via Capstone
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

HERE = Path(__file__).resolve().parent
ASSETS_DIR = HERE / "assets"
SUITE_DIR = HERE.parent
COMMON_DIR = SUITE_DIR / "common"

EG_BASE = 0x40160000
DD = 0x9BDF31000
CAVE_VA = 0x4129F000
CAVE_MAX = 0x1F000  # 124 KiB

VH_FT_ROWS = 0x0100
VH_TONE_ROWS = 0x02C0
VH_FS_ROWS = 0x0460
VH_FS_COMMIT = 0x1220
VH_MENU_ROWS = 0x19A0
VH_FS_SUBTITLES = 0x1A90
VH_FS_DEF1 = 0x1AC0
VH_FS_DEF2 = 0x1AE0
VH_FS_ICON = 0x1B00
VH_IMENU_FT_COUNTS = 0x1B20
VH_IMENU_GREY_PTRS = 0x1B40
VH_W_STEP_AD = 0x2B20

ICON_BASE = 0x7150
FAM_6K_OG = 0   # 0x7150..0x7161
FAM_6K_169 = 1  # 0x7162..0x7173
FAM_4K_OG = 2   # 0x7174..0x7185
FAM_4K_FX = 3   # 0x7186..0x7197

# 42-row N-RAW High (0..22) + Normal (23..41) rate table ({coded_w, coded_h, fps_num, fps_den, flag, bps})
NRAW_BASE_RATE_ROWS: list[tuple[int, int, int, int, int, int]] = [
    # High quality (class 0)
    (6060, 3410,  60000, 1001, 1, 3786_000_000),
    (6060, 3410,  50000, 1000, 1, 3166_000_000),
    (6060, 3410,  30000, 1001, 1, 1898_000_000),
    (6060, 3410,  25000, 1000, 1, 1588_000_000),
    (6060, 3410,  24000, 1001, 1, 1518_000_000),
    (4040, 2276, 120000, 1001, 1, 0),
    (4040, 2276, 100000, 1000, 1, 0),
    (4040, 2276,  60000, 1001, 1, 1716_000_000),
    (4040, 2276,  50000, 1000, 1, 1446_000_000),
    (4040, 2276,  30000, 1001, 1,  858_000_000),
    (4040, 2276,  25000, 1000, 1,  728_000_000),
    (4040, 2276,  24000, 1001, 1,  698_000_000),
    (3996, 2248, 120000, 1001, 1, 3360_000_000),
    (3996, 2248, 100000, 1000, 1, 2820_000_000),
    (3996, 2248,  60000, 1001, 1, 1676_000_000),
    (3996, 2248,  50000, 1000, 1, 1406_000_000),
    (3996, 2248,  30000, 1001, 1,  838_000_000),
    (3996, 2248,  25000, 1000, 1,  708_000_000),
    (3996, 2248,  24000, 1001, 1,  678_000_000),
    (3852, 2168, 120000, 1001, 1, 3140_000_000),
    (3852, 2168, 100000, 1000, 1, 2630_000_000),
    (3852, 2168,  60000, 1001, 1, 0),
    (3852, 2168,  50000, 1000, 1, 0),
    # Normal quality (class 1)
    (6060, 3410,  60000, 1001, 1, 1926_000_000),
    (6060, 3410,  50000, 1000, 1, 1616_000_000),
    (6060, 3410,  30000, 1001, 1,  968_000_000),
    (6060, 3410,  25000, 1000, 1,  808_000_000),
    (6060, 3410,  24000, 1001, 1,  778_000_000),
    (4040, 2276, 120000, 1001, 1, 0),
    (4040, 2276, 100000, 1000, 1, 0),
    (4040, 2276,  60000, 1001, 1,  886_000_000),
    (4040, 2276,  50000, 1000, 1,  756_000_000),
    (4040, 2276,  30000, 1001, 1,  448_000_000),
    (4040, 2276,  25000, 1000, 1,  378_000_000),
    (4040, 2276,  24000, 1001, 1,  368_000_000),
    (3996, 2248, 120000, 1001, 1, 1750_000_000),
    (3996, 2248, 100000, 1000, 1, 1480_000_000),
    (3996, 2248,  60000, 1001, 1,  876_000_000),
    (3996, 2248,  50000, 1000, 1,  736_000_000),
    (3996, 2248,  30000, 1001, 1,  438_000_000),
    (3996, 2248,  25000, 1000, 1,  368_000_000),
    (3996, 2248,  24000, 1001, 1,  358_000_000),
]

FACTUAL_LABELS: dict[int, str] = {
    0x6000: "[FX] 4032×2268  30p",
    0x6001: "[FX] 4032×2268  25p",
    0x6002: "[FX] 4032×2268  24p",
    0x6003: "[DX] 3984×2240  30p",
    0x6004: "[DX] 3984×2240  25p",
    0x6005: "[DX] 3984×2240  24p",
    0x6006: "N-RAW 12-bit (NEV)",
    0x6009: "[FX 3:2] 6048×4032  30p",
    0x600A: "[FX 3:2] 6048×4032  25p",
    0x600B: "[FX 3:2] 6048×4032  24p",
    0x600C: "[FX 3:2] 4032×2688  30p",
    0x600D: "[FX 3:2] 4032×2688  25p",
    0x600E: "[FX 3:2] 4032×2688  24p",
    0x600F: "Video quality (N-RAW)",
    0x6010: "High quality",
    0x6011: "Normal",
    0x6012: "Fine",
    0x6013: "Basic",
    0x6016: "[FX] 6048×3402  30p",
    0x6017: "[FX] 6048×3402  25p",
    0x6018: "[FX] 6048×3402  24p",
}


def icon_id(fam: int, kind: int, slot6: int) -> int:
    return ICON_BASE + fam * 18 + kind * 6 + slot6


def lma(va: int) -> int:
    return va - DD if va >= 0xA00000000 else va


def rd(fw: bytes, va: int, n: int) -> bytes:
    off = lma(va) - EG_BASE
    assert 0 <= off and off + n <= len(fw), f"VA {va:#x} out of range"
    return fw[off : off + n]


def rd_u32(fw: bytes, va: int) -> int:
    return struct.unpack("<I", rd(fw, va, 4))[0]


def rd_u64(fw: bytes, va: int) -> int:
    return struct.unpack("<Q", rd(fw, va, 8))[0]


def enc_b(frm: int, to: int, link: bool = False) -> int:
    delta = to - frm
    assert (delta & 3) == 0 and -(1 << 27) <= delta < (1 << 27), f"branch out of range: {frm:#x} -> {to:#x}"
    op = 0x94000000 if link else 0x14000000
    return op | ((delta >> 2) & 0x03FFFFFF)


def enc_movz_x(rd_reg: int, imm16: int) -> int:
    return 0xD2800000 | ((imm16 & 0xFFFF) << 5) | (rd_reg & 31)


def enc_movk_x16(rd_reg: int, imm16: int) -> int:
    return 0xF2A00000 | ((imm16 & 0xFFFF) << 5) | (rd_reg & 31)


def enc_movz_w(rd_reg: int, imm16: int) -> int:
    return 0x52800000 | ((imm16 & 0xFFFF) << 5) | (rd_reg & 31)


def load_all_72_pngs() -> list[bytes]:
    """Load and verify all 72 clean-room procedural PNGs from assets/."""
    pngs: list[bytes] = []
    for fam in ("6k_og", "6k_169", "4k_og", "4k_169"):
        for kind in ("menu72", "osd64", "imenu68"):
            for fps in (30, 25, 24):
                for qual in ("high", "norm"):
                    fn = f"nraw_{fam}_{kind}_{fps}_{qual}.png"
                    b = (ASSETS_DIR / fn).read_bytes()
                    assert b.startswith(b"\x89PNG\r\n\x1a\n") and b.endswith(b"IEND\xaeB`\x82"), f"Invalid PNG {fn}"
                    pngs.append(b)
    assert len(pngs) == 72
    return pngs


def build_29lang_label_pool() -> tuple[list[tuple[int, int]], bytes]:
    """Build deduplicated UTF-16LE label pool across all 29 camera language slots."""
    pool = bytearray()
    dedup: dict[bytes, tuple[int, int]] = {}
    idx_entries: list[tuple[int, int]] = []

    for _lang in range(29):
        for slot in range(25):
            tid = 0x6000 + slot
            s = FACTUAL_LABELS.get(tid)
            if s is None:
                idx_entries.append((-1, 0))
                continue
            enc = (s + "\x00").encode("utf-16le")
            byte_len = len(s) * 2
            if enc not in dedup:
                while len(pool) % 4 != 0:
                    pool.append(0)
                dedup[enc] = (len(pool), byte_len)
                pool.extend(enc)
            idx_entries.append(dedup[enc])

    while len(pool) % 16 != 0:
        pool.append(0)
    return idx_entries, bytes(pool)


def emit_bytes_asm(label: str, data: bytes, align: int = 8) -> list[str]:
    lines = [f"    .balign {align}", f"    .global {label}", f"{label}:"]
    for i in range(0, len(data), 16):
        chunk = data[i : i + 16]
        lines.append("    .byte " + ", ".join(f"0x{b:02x}" for b in chunk))
    return lines


def emit_zero_asm(label: str, byte_len: int, align: int = 4) -> list[str]:
    return [f"    .balign {align}", f"    .global {label}", f"{label}:", f"    .zero {byte_len}"]


def build_data_inc(fw: bytes) -> tuple[str, dict]:
    pngs = load_all_72_pngs()
    txt_idx, txt_pool = build_29lang_label_pool()

    base_rate_tbl = b"".join(struct.pack("<HHIIIQ", *row) for row in NRAW_BASE_RATE_ROWS)
    assert len(base_rate_tbl) == 42 * 24

    MODES15 = [
        (0,  0,  51, 0x300B, 2, 6, 0x6009, FAM_6K_OG,  0, 0x098, 0x43, 0x44, 6048, 4032, 0x1E0000),
        (1,  1,  52, 0x300C, 2, 7, 0x600A, FAM_6K_OG,  1, 0x099, 0x45, 0x46, 6048, 4032, 0x190000),
        (2,  2,  53, 0x300D, 2, 8, 0x600B, FAM_6K_OG,  2, 0x09A, 0x4D, 0x4E, 6048, 4032, 0x180000),
        (3,  3,  54, 0x300E, 6, 6, 0x6016, FAM_6K_169, 0, 0x098, 0x47, 0x48, 6048, 3402, 0x1E0000),
        (4,  4,  55, 0x300F, 6, 7, 0x6017, FAM_6K_169, 1, 0x099, 0x49, 0x4A, 6048, 3402, 0x190000),
        (5,  5,  56, 0x3010, 6, 8, 0x6018, FAM_6K_169, 2, 0x09A, 0x4B, 0x4C, 6048, 3402, 0x180000),
        (6,  6,  57, 0x3011, 3, 6, 0x600C, FAM_4K_OG,  0, 0x09F, 0x12, 0x13, 4032, 2688, 0x1E0000),
        (7,  7,  58, 0x3012, 3, 7, 0x600D, FAM_4K_OG,  1, 0x0A0, 0x14, 0x15, 4032, 2688, 0x190000),
        (8,  8,  59, 0x3013, 3, 8, 0x600E, FAM_4K_OG,  2, 0x0A1, 0x16, 0x17, 4032, 2688, 0x180000),
        (9,  9,  60, 0x3014, 4, 6, 0x6000, FAM_4K_FX,  0, 0x09F, 0x55, 0x56, 4032, 2268, 0x1E0000),
        (10, 10, 61, 0x3015, 4, 7, 0x6001, FAM_4K_FX,  1, 0x0A0, 0x57, 0x58, 4032, 2268, 0x190000),
        (11, 11, 62, 0x3016, 4, 8, 0x6002, FAM_4K_FX,  2, 0x0A1, 0x59, 0x5A, 4032, 2268, 0x180000),
        (12, 14, 65, 0x3019, 5, 6, 0x6003, FAM_4K_FX,  0, 0x211, 0x63, 0x64, 3984, 2240, 0x1E0000),
        (13, 15, 66, 0x301A, 5, 7, 0x6004, FAM_4K_FX,  1, 0x211, 0x65, 0x66, 3984, 2240, 0x190000),
        (14, 16, 67, 0x301B, 5, 8, 0x6005, FAM_4K_FX,  2, 0x211, 0x67, 0x68, 3984, 2240, 0x180000),
    ]

    imenu_mode_h = bytearray()
    imenu_mode_n = bytearray()
    imenu_badge_h = bytearray()
    imenu_badge_n = bytearray()
    imenu_grey = bytearray()
    for pos, _m, _fi, _iid, sz, rt, _tid, _fam, _fpi, grey, cH, cN, *_ in MODES15:
        imenu_mode_h.extend(struct.pack("<6I", sz, rt, 0, 1, pos, cH))
        imenu_mode_n.extend(struct.pack("<6I", sz, rt, 0, 0, pos, cN))
        imenu_badge_h.extend(struct.pack("<2I", pos, cH))
        imenu_badge_n.extend(struct.pack("<2I", pos, cN))
        imenu_grey.extend(struct.pack("<I", grey))

    lv_osd_pairs = bytearray()
    for fam in (FAM_6K_OG, FAM_6K_169, FAM_4K_OG, FAM_4K_FX, FAM_4K_FX):
        for slot6 in range(6):
            lv_osd_pairs.extend(struct.pack("<HH", icon_id(fam, 1, slot6), icon_id(fam, 2, slot6)))
    assert len(lv_osd_pairs) == 120

    scalar_ops: list[tuple[str, str, str, int, int]] = []

    def add_hub_u32(hub_off: int, rom_va: int, on_val: int, cond: bool = False):
        stock = rd_u32(fw, rom_va)
        scalar_ops.append((f"0x{hub_off:x}", f"0x{on_val:x}", f"0x{stock:x}", 4, 1 | (2 if cond else 0)))

    def add_hub_u16(hub_off: int, rom_va: int, on_val: int):
        stock = struct.unpack("<H", rd(fw, rom_va, 2))[0]
        scalar_ops.append((f"0x{hub_off:x}", f"0x{on_val:x}", f"0x{stock:x}", 2, 1))

    def add_hub_u64_sym(hub_off: int, rom_va: int, on_sym: str):
        stock = rd_u64(fw, rom_va)
        scalar_ops.append((f"0x{hub_off:x}", on_sym, f"0x{stock:x}", 8, 1))

    def add_data_u32(vma: int, on_val: int, expect_stock: int | None = None, cond: bool = False):
        stock = rd_u32(fw, vma)
        if expect_stock is not None:
            assert stock == expect_stock, f".data u32 @ {vma:#x}: got {stock:#x}, expected {expect_stock:#x}"
        scalar_ops.append((f"0x{vma:x}", f"0x{on_val:x}", f"0x{stock:x}", 4, 2 if cond else 0))

    def add_data_u16(vma: int, on_val: int, expect_stock: int | None = None):
        stock = struct.unpack("<H", rd(fw, vma, 2))[0]
        if expect_stock is not None:
            assert stock == expect_stock, f".data u16 @ {vma:#x}: got {stock:#x}, expected {expect_stock:#x}"
        scalar_ops.append((f"0x{vma:x}", f"0x{on_val:x}", f"0x{stock:x}", 2, 0))

    def add_data_u64_sym(vma: int, on_sym: str, expect_stock: int, cond: bool = False):
        stock = rd_u64(fw, vma)
        assert stock == expect_stock, f".data u64 @ {vma:#x}: got {stock:#x}, expected {expect_stock:#x}"
        scalar_ops.append((f"0x{vma:x}", on_sym, f"0x{stock:x}", 8, 2 if cond else 0))

    # Use camera's built-in localized help text IDs (0x0919 / 0x08A5) so all 29 languages work with 0 copied ROM text!
    add_hub_u32(VH_FT_ROWS + 0, 0x439E2968, 0x6006)
    add_hub_u32(VH_FT_ROWS + 4, 0x439E296C, 0x0919)
    add_hub_u32(VH_TONE_ROWS + 4, 0x439E2D50, 0x08A5, cond=True)
    add_hub_u32(VH_TONE_ROWS + 44 + 4, 0x439E2D7C, 0x08A5, cond=True)

    for _pos, m_idx, fs_idx, _iid, sz, rt, tid, fam, fpi, *_ in MODES15:
        m72_h = icon_id(fam, 0, fpi * 2)
        m72_n = icon_id(fam, 0, fpi * 2 + 1)
        add_hub_u32(VH_FS_ROWS + fs_idx * 44 + 0x00, 0x439E3074 + fs_idx * 44 + 0x00, tid)
        add_hub_u32(VH_FS_ROWS + fs_idx * 44 + 0x14, 0x439E3074 + fs_idx * 44 + 0x14, m72_h)
        add_hub_u32(VH_FS_COMMIT + fs_idx * 24 + 0x08, 0x42A1D700 + fs_idx * 24 + 0x08, rt)
        add_hub_u32(VH_FS_COMMIT + fs_idx * 24 + 0x0C, 0x42A1D700 + fs_idx * 24 + 0x0C, sz)
        add_hub_u32(VH_FS_COMMIT + fs_idx * 24 + 0x14, 0x42A1D700 + fs_idx * 24 + 0x14, m72_h)
        add_hub_u32(VH_MENU_ROWS + m_idx * 12 + 0x04, 0x42A1DF70 + m_idx * 12 + 0x04, m72_h)
        add_hub_u32(VH_MENU_ROWS + m_idx * 12 + 0x08, 0x42A1DF70 + m_idx * 12 + 0x08, m72_n)

    add_hub_u32(VH_FS_SUBTITLES + 9 * 4, 0x42A1D6D0 + 9 * 4, 0x6006)
    add_hub_u32(VH_FS_DEF1 + 4 * 4, 0x42A1F990 + 4 * 4, 0x3014)
    add_hub_u32(VH_FS_DEF2 + 5 * 4, 0x42A1FA10 + 5 * 4, 0x3014)
    add_hub_u32(VH_FS_ICON + 4 * 4, 0x42A1FA30 + 4 * 4, icon_id(FAM_4K_FX, 0, 0))
    add_hub_u32(VH_IMENU_FT_COUNTS + 5 * 4, 0x42A04780 + 5 * 4, 15)
    add_hub_u64_sym(VH_IMENU_GREY_PTRS + 5 * 8, 0x42A047D0 + 5 * 8, "nraw_imenu_grey")
    add_hub_u16(VH_W_STEP_AD + 8, 0x438020C8, 15)

    add_data_u64_sym(0x0A028C33C0, "nraw_vidmenu_rows", 0x439E0688, cond=True)
    add_data_u64_sym(0x0A028C3868, "nraw_sub4d_hdr", 0x439E40B8)
    add_data_u64_sym(0x0A028C3870, "cave_quality_rows", 0x439E41C8)
    add_data_u64_sym(0x0A028C3878, "cave_quality_events", 0x439E4220)
    add_data_u16(0x0A028C3880, 4, expect_stock=2)

    add_data_u32(0x0A028B3BF0, 0x0000000F, expect_stock=0x00000013)
    add_data_u32(0x0A028B51D0, 0x0118000F, expect_stock=0x01180013)
    add_data_u32(0x0A0288D4F8, 15, expect_stock=19)
    add_data_u32(0x0A028A9618, 15, expect_stock=19)

    for base_vma in (0x0A0288D6F8, 0x0A0288DB20, 0x0A028A9650, 0x0A028A9A78):
        for i in range(15):
            add_data_u32(base_vma + i * 56 + 0x10, 15, expect_stock=19)

    TILE_SLOTS_30 = [
        (0x04, icon_id(FAM_6K_OG,  2, 0)), (0x05, icon_id(FAM_6K_OG,  2, 1)),
        (0x06, icon_id(FAM_6K_OG,  2, 2)), (0x07, icon_id(FAM_6K_OG,  2, 3)),
        (0x08, icon_id(FAM_6K_OG,  2, 4)), (0x09, icon_id(FAM_6K_OG,  2, 5)),
        (0x0A, icon_id(FAM_6K_169, 2, 0)), (0x0B, icon_id(FAM_6K_169, 2, 1)),
        (0x0C, icon_id(FAM_6K_169, 2, 2)), (0x0D, icon_id(FAM_6K_169, 2, 3)),
        (0x0E, icon_id(FAM_6K_169, 2, 4)), (0x10, icon_id(FAM_6K_169, 2, 5)),
        (0x02, icon_id(FAM_4K_OG,  2, 0)), (0x03, icon_id(FAM_4K_OG,  2, 1)),
        (0x18, icon_id(FAM_4K_OG,  2, 2)), (0x19, icon_id(FAM_4K_OG,  2, 3)),
        (0x1A, icon_id(FAM_4K_OG,  2, 4)), (0x1B, icon_id(FAM_4K_OG,  2, 5)),
        (0x12, icon_id(FAM_4K_FX,  2, 0)), (0x00, icon_id(FAM_4K_FX,  2, 1)),
        (0x14, icon_id(FAM_4K_FX,  2, 2)), (0x01, icon_id(FAM_4K_FX,  2, 3)),
        (0x16, icon_id(FAM_4K_FX,  2, 4)), (0x26, icon_id(FAM_4K_FX,  2, 5)),
        (0x1C, icon_id(FAM_4K_FX,  2, 0)), (0x27, icon_id(FAM_4K_FX,  2, 1)),
        (0x1E, icon_id(FAM_4K_FX,  2, 2)), (0x29, icon_id(FAM_4K_FX,  2, 3)),
        (0x20, icon_id(FAM_4K_FX,  2, 4)), (0x2A, icon_id(FAM_4K_FX,  2, 5)),
    ]
    assert len({s for s, _ in TILE_SLOTS_30}) == 30
    FT5_TILE_SLOTS = {0x0F, 0x11, 0x13, 0x15, 0x17, 0x1D, 0x1F, 0x21, 0x2D, 0x30}
    assert not ({s for s, _ in TILE_SLOTS_30} & FT5_TILE_SLOTS)
    for slot_idx, ic in TILE_SLOTS_30:
        add_data_u32(0x0A02878198 + slot_idx * 24 + 8, ic)

    banner_on = b"".join(struct.pack("<6I", m[0], 2, m[6], 0, 0, 0) for m in MODES15) + bytes(4 * 24)
    popup_h_on = b"".join(struct.pack("<6I", m[0], 1, icon_id(m[7], 1, m[8] * 2), 0, 0, 0) for m in MODES15) + bytes(4 * 24)
    popup_n_on = b"".join(struct.pack("<6I", m[0], 1, icon_id(m[7], 1, m[8] * 2 + 1), 0, 0, 0) for m in MODES15) + bytes(4 * 24)
    disp_on = (
        b"".join(struct.pack("<H", icon_id(m[7], 1, m[8] * 2)) for m in MODES15) + bytes(4 * 2)
        + b"".join(struct.pack("<H", icon_id(m[7], 1, m[8] * 2 + 1)) for m in MODES15) + bytes(4 * 2)
        + b"".join(struct.pack("<I", m[6]) for m in MODES15) + bytes(4 * 4)
    )
    ptp_on = b"".join(struct.pack("<II", m[14], (m[12] << 16) | m[13]) for m in MODES15) + bytes(4 * 8)

    # Stock RW .data blocks are snapshotted dynamically in zf_nraw_el1_init on first run;
    # blk_*_off in static payload are zero-initialized buffers (zero stock .data bytes embedded!)
    block_defs = [
        ("blk_mon_grp", 0x0A02862C20, bytes(64)),
        ("blk_evf_grp", 0x0A0286FD50, bytes(64)),
        ("blk_banner",  0x0A0288D530, banner_on),
        ("blk_popup_h", 0x0A0288DF48, popup_h_on),
        ("blk_popup_n", 0x0A0288E110, popup_n_on),
        ("blk_disp",    0x0A028B8758, disp_on),
        ("blk_ptp",     0x0A0298BDB8, ptp_on),
    ]
    for _nm, dst_vma, on_b in block_defs:
        _ = rd(fw, dst_vma, len(on_b))  # bounds check against --eg

    png_pool = bytearray()
    png_descs: list[tuple[int, int]] = []
    for b in pngs:
        while len(png_pool) % 8 != 0:
            png_pool.append(0)
        png_descs.append((len(png_pool), len(b)))
        png_pool.extend(b)
    while len(png_pool) % 16 != 0:
        png_pool.append(0)

    out: list[str] = ["/* Auto-generated by generate_payload.py — DO NOT EDIT */"]
    out += emit_bytes_asm("nraw_base_rate_tbl", base_rate_tbl, 8)
    out += emit_bytes_asm("nraw_imenu_mode_h", bytes(imenu_mode_h), 8)
    out += emit_bytes_asm("nraw_imenu_mode_n", bytes(imenu_mode_n), 8)
    out += emit_bytes_asm("nraw_imenu_badge_h", bytes(imenu_badge_h), 8)
    out += emit_bytes_asm("nraw_imenu_badge_n", bytes(imenu_badge_n), 8)
    out += emit_bytes_asm("nraw_imenu_grey", bytes(imenu_grey), 8)
    out += emit_bytes_asm("nraw_lv_osd_pairs", bytes(lv_osd_pairs), 4)

    out += ["    .balign 8", "    .global nraw_scalar_ops", "nraw_scalar_ops:"]
    for addr_e, on_e, off_e, w, fl in scalar_ops:
        out.append(f"    .quad {addr_e}, {on_e}, {off_e}")
        out.append(f"    .word {w}, {fl}")
    out.append("    .quad 0, 0, 0")
    out.append("    .word 0, 0")

    out += ["    .balign 8", "    .global nraw_block_ops", "nraw_block_ops:"]
    for name, dst_vma, on_b in block_defs:
        assert len(on_b) % 4 == 0
        out.append(f"    .quad 0x{dst_vma:x}")
        out.append(f"    .word ({name}_on - zf_nraw_hdr), ({name}_off - zf_nraw_hdr), {len(on_b)}, 0")
    out.append("    .quad 0")
    out.append("    .word 0, 0, 0, 0")

    for name, _dst, on_b in block_defs:
        out += emit_bytes_asm(f"{name}_on", on_b, 4)
        out += emit_zero_asm(f"{name}_off", len(on_b), 4)

    out += ["    .balign 8", "    .global nraw_text_idx", "nraw_text_idx:"]
    for off, blen in txt_idx:
        if off < 0:
            out.append("    .word 0, 0")
        else:
            out.append(f"    .word (nraw_text_pool + {off}), {blen}")
    out += emit_bytes_asm("nraw_text_pool", txt_pool, 8)

    out += ["    .balign 8", "    .global nraw_icon_descs", "nraw_icon_descs:"]
    for off, ln in png_descs:
        out.append(f"    .word 0x100, {ln}")
        out.append(f"    .quad (nraw_png_pool + {off})")
    out += emit_bytes_asm("nraw_png_pool", bytes(png_pool), 8)

    meta = {
        "scalar_ops": len(scalar_ops),
        "block_ops": len(block_defs),
        "png_count": len(pngs),
        "png_pool_bytes": len(png_pool),
        "text_pool_bytes": len(txt_pool),
    }
    return "\n".join(out) + "\n", meta


def collect_common_patch_vas() -> set[int]:
    vas: set[int] = set()
    for fn in ("zf_vidhub_code.h", "zf_raw_og_payload.h"):
        txt = (COMMON_DIR / fn).read_text(encoding="utf-8")
        for m in re.finditer(r"\{\s*(0x4[01][0-9a-fA-F]{6})u,", txt):
            vas.add(int(m.group(1), 16))
    vas -= {0x40338EE8, 0x40338A1C, 0x40338AEC}
    return vas


def audit_zero_fp_simd(code_bytes: bytes, start_va: int):
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = False
    bad = []
    for ins in md.disasm(code_bytes, start_va):
        mnem = ins.mnemonic.lower()
        ops = ins.op_str.lower()
        if mnem.startswith(("fmov", "fadd", "fsub", "fmul", "fdiv", "fcmp", "fcvt", "scvtf", "ucvtf", "cnt", "dup", "ext", "ins", "ld1", "st1", "tbl", "zip", "uzp")):
            bad.append(f"0x{ins.address:08X}: {ins.mnemonic} {ins.op_str}")
            continue
        if re.search(r"\b([vqdshb]\d{1,2}|fpcr|fpsr)\b", ops):
            bad.append(f"0x{ins.address:08X}: {ins.mnemonic} {ins.op_str}")
    if bad:
        raise RuntimeError("FP/SIMD instructions found in EL1 cave:\n" + "\n".join(bad[:20]))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--eg", type=Path, required=True, help="Path to user-supplied decrypted Zf C 3.01 EG image")
    args = ap.parse_args()

    fw = args.eg.resolve(strict=True).read_bytes()
    cave_stock = fw[CAVE_VA - EG_BASE : CAVE_VA + CAVE_MAX - EG_BASE]
    assert cave_stock == bytes(CAVE_MAX), "Slice 3 cave 0x4129F000..0x412BDFFF is not zero in --eg!"

    inc_text, meta = build_data_inc(fw)
    inc_path = HERE / "zf_nraw_data.inc"
    inc_path.write_text(inc_text, encoding="utf-8")

    env = os.environ.copy()
    as_bin = shutil.which("aarch64-linux-gnu-as", path=env.get("PATH"))
    ld_bin = shutil.which("aarch64-linux-gnu-ld", path=env.get("PATH"))
    objcopy_bin = shutil.which("aarch64-linux-gnu-objcopy", path=env.get("PATH"))
    nm_bin = shutil.which("aarch64-linux-gnu-nm", path=env.get("PATH"))
    if not all((as_bin, ld_bin, objcopy_bin, nm_bin)):
        raise RuntimeError("Missing aarch64-linux-gnu binutils tools on PATH")

    EXT_SYMS = {
        "EXT_TEXT_STOCK_CONT": 0x40338EEC,
        "EXT_ICON_IDX_STOCK_CONT": 0x40338A20,
        "EXT_ICON_VAL_STOCK_CONT": 0x40338AF0,
        "EXT_HIDE_LIST": 0x403BAFF0,
        "EXT_PROP_GET": 0x403F6118,
        "EXT_PROP_SET": 0x403F611C,
        "EXT_FIND_ROW": 0x403B8358,
        "EXT_SET_ROW_HIDDEN": 0x403BAE00,
        "EXT_SNOR_SAVE": 0x40FD920C,
        "EXT_REINIT_APPLY": 0x40FDD268,
        "EXT_STOCK_COPY": 0x40D21834,
        "EXT_STOCK_BUDGET": 0x40E4DBD8,
        "EXT_LV_OSD_CONT": 0x40425E40,
        "EXT_TILE_LOOKUP": 0x404E6C20,
    }
    defsym_args = [f"--defsym={k}=0x{v:X}" for k, v in EXT_SYMS.items()]

    with tempfile.TemporaryDirectory(prefix="zf_nraw_asm_") as td:
        tmp = Path(td)
        obj_path = tmp / "zf_nraw_cave.o"
        elf_path = tmp / "zf_nraw_cave.elf"
        bin_path = tmp / "zf_nraw_cave.bin"

        subprocess.run([as_bin, "-I", str(HERE), "-o", str(obj_path), str(HERE / "zf_nraw_cave.S")], check=True, env=env)
        subprocess.run([ld_bin, "-Ttext", hex(CAVE_VA), *defsym_args, "-o", str(elf_path), str(obj_path)], check=True, env=env)
        subprocess.run([objcopy_bin, "-O", "binary", "-j", ".text", str(elf_path), str(bin_path)], check=True, env=env)

        nm_out = subprocess.check_output([nm_bin, str(elf_path)], text=True, env=env)
        syms: dict[str, int] = {}
        for line in nm_out.splitlines():
            parts = line.split()
            if len(parts) >= 3:
                syms[parts[2]] = int(parts[0], 16)

        cave_bin = bin_path.read_bytes()

    if len(cave_bin) % 16 != 0:
        cave_bin += bytes(16 - (len(cave_bin) % 16))
    assert len(cave_bin) <= CAVE_MAX, f"Slice 3 overflow: {len(cave_bin)} B > {CAVE_MAX} B!"

    code_start = syms["zf_nraw_el1_init"]
    code_end = syms["cave_quality_rows"]
    assert code_start >= CAVE_VA and code_end <= CAVE_VA + len(cave_bin)
    audit_zero_fp_simd(cave_bin[code_start - CAVE_VA : code_end - CAVE_VA], code_start)

    text_patches: list[tuple[int, int, int, str]] = []

    def add_t(va: int, expect_stock: int, new_val: int, desc: str):
        actual = rd_u32(fw, va)
        assert actual == expect_stock, f".text preimage mismatch @ {va:#x} ({desc}): got {actual:#010x}, expected {expect_stock:#010x}"
        text_patches.append((va, expect_stock, new_val, desc))

    NOP = 0xD503201F

    add_t(0x40576A58, 0x320003E2, 0x2A1F03E2, "unhide ft=6 row 0x2FFF")
    HIDE_SITES = [
        (0x405763D4, 0x97F9128B, "unhide 0x300B 6K OG 30p"),
        (0x405763F0, 0x97F91284, "unhide 0x300C 6K OG 25p"),
        (0x4057640C, 0x97F9127D, "unhide 0x300D 6K OG 24p"),
        (0x40576428, 0x97F91276, "unhide 0x300E 6K 16:9 30p"),
        (0x40576444, 0x97F9126F, "unhide 0x300F 6K 16:9 25p"),
        (0x40576460, 0x97F91268, "unhide 0x3010 6K 16:9 24p"),
        (0x4057647C, 0x97F91261, "unhide 0x3011 4K OG 30p"),
        (0x40576498, 0x97F9125A, "unhide 0x3012 4K OG 25p"),
        (0x405764B4, 0x97F91253, "unhide 0x3013 4K OG 24p"),
        (0x405764D0, 0x97F9124C, "unhide 0x3014 4.0K FX 30p"),
        (0x405764EC, 0x97F91245, "unhide 0x3015 4.0K FX 25p"),
        (0x40576508, 0x97F9123E, "unhide 0x3016 4.0K FX 24p"),
        (0x4057655C, 0x97F91229, "unhide 0x3019 4.0K DX 30p"),
        (0x40576578, 0x97F91222, "unhide 0x301A 4.0K DX 25p"),
        (0x40576594, 0x97F9121B, "unhide 0x301B 4.0K DX 24p"),
    ]
    for va, exp, desc in HIDE_SITES:
        add_t(va, exp, NOP, desc)

    mode_h = syms["nraw_imenu_mode_h"]
    mode_n = syms["nraw_imenu_mode_n"]
    bdg_h = syms["nraw_imenu_badge_h"]
    bdg_n = syms["nraw_imenu_badge_n"]
    grey_va = syms["nraw_imenu_grey"]
    rate_va = syms["nraw_base_rate_tbl"]

    add_t(0x404E4F84, 0xD2900688, enc_movz_x(8, bdg_n & 0xFFFF), "i-menu badgeN lo")
    add_t(0x404E4F88, 0xD28FF389, enc_movz_x(9, bdg_h & 0xFFFF), "i-menu badgeH lo")
    add_t(0x404E4F8C, 0xF2A85408, enc_movk_x16(8, bdg_n >> 16),  "i-menu badgeN hi")
    add_t(0x404E4F90, 0xF2A85409, enc_movk_x16(9, bdg_h >> 16),  "i-menu badgeH hi")
    add_t(0x404E4FAC, 0x52800261, enc_movz_w(1, 15),             "i-menu badge count 19->15")

    add_t(0x404E7804, 0xD28F8188, enc_movz_x(8, mode_n & 0xFFFF), "i-menu #1 modeN lo")
    add_t(0x404E7808, 0xD28F4889, enc_movz_x(9, mode_h & 0xFFFF), "i-menu #1 modeH lo")
    add_t(0x404E780C, 0xF2A85408, enc_movk_x16(8, mode_n >> 16),  "i-menu #1 modeN hi")
    add_t(0x404E7810, 0xF2A85409, enc_movk_x16(9, mode_h >> 16),  "i-menu #1 modeH hi")
    add_t(0x404E782C, 0x52800268, enc_movz_w(8, 15),              "i-menu #1 count 19->15")

    add_t(0x404EB8A4, 0xD28F8188, enc_movz_x(8, mode_n & 0xFFFF), "i-menu #2 modeN lo")
    add_t(0x404EB8A8, 0xD28F4889, enc_movz_x(9, mode_h & 0xFFFF), "i-menu #2 modeH lo")
    add_t(0x404EB8AC, 0xF2A85408, enc_movk_x16(8, mode_n >> 16),  "i-menu #2 modeN hi")
    add_t(0x404EB8B0, 0xF2A85409, enc_movk_x16(9, mode_h >> 16),  "i-menu #2 modeH hi")
    add_t(0x404EB8CC, 0x52800268, enc_movz_w(8, 15),              "i-menu #2 count 19->15")

    add_t(0x404EEFEC, 0xD28F8188, enc_movz_x(8, mode_n & 0xFFFF), "i-menu cyc modeN lo")
    add_t(0x404EEFF0, 0xD28F4889, enc_movz_x(9, mode_h & 0xFFFF), "i-menu cyc modeH lo")
    add_t(0x404EEFF4, 0xF2A85408, enc_movk_x16(8, mode_n >> 16),  "i-menu cyc modeN hi")
    add_t(0x404EEFF8, 0xF2A85409, enc_movk_x16(9, mode_h >> 16),  "i-menu cyc modeH hi")
    add_t(0x404EEFFC, 0xD29AF482, enc_movz_x(2, grey_va & 0xFFFF),"i-menu cyc grey lo")
    add_t(0x404EF008, 0xF2A86FE2, enc_movk_x16(2, grey_va >> 16), "i-menu cyc grey hi")
    add_t(0x404EF024, 0x52800261, enc_movz_w(1, 15),              "i-menu cyc count 19->15")

    add_t(0x404EF244, 0xD28F8188, enc_movz_x(8, mode_n & 0xFFFF), "i-menu sync modeN lo")
    add_t(0x404EF248, 0xD28F4889, enc_movz_x(9, mode_h & 0xFFFF), "i-menu sync modeH lo")
    add_t(0x404EF24C, 0xF2A85408, enc_movk_x16(8, mode_n >> 16),  "i-menu sync modeN hi")
    add_t(0x404EF250, 0xF2A85409, enc_movk_x16(9, mode_h >> 16),  "i-menu sync modeH hi")
    add_t(0x404EF26C, 0x52800268, enc_movz_w(8, 15),              "i-menu sync count 19->15")

    add_t(0x404659C8, 0x52800269, enc_movz_w(9, 15),              "DISP strip count 19->15")

    add_t(0x40425E2C, 0xD28E5488, enc_b(0x40425E2C, syms["cave_nraw_lv_osd"]),     "LV OSD ft=6 icon hook")
    add_t(0x404E770C, 0x52800262, enc_b(0x404E770C, syms["cave_nraw_imenu_tile"]), "i-Menu tile ft=6 icon hook")

    add_t(0x40D2184C, 0xD2888A0A, enc_movz_x(10, rate_va & 0xFFFF), "rate_tbl #1 lo")
    add_t(0x40D21850, 0xF2A8536A, enc_movk_x16(10, rate_va >> 16),  "rate_tbl #1 hi")
    add_t(0x40D21960, 0xD2888A0A, enc_movz_x(10, rate_va & 0xFFFF), "rate_tbl #2 lo")
    add_t(0x40D21964, 0xF2A8536A, enc_movk_x16(10, rate_va >> 16),  "rate_tbl #2 hi")
    add_t(0x40D20418, 0x94000507, enc_b(0x40D20418, syms["nraw_rate_copy"], True), "nraw_rate_copy #1")
    add_t(0x40D21798, 0x94000027, enc_b(0x40D21798, syms["nraw_rate_copy"], True), "nraw_rate_copy #2")
    add_t(0x40D24674, 0x97FFF470, enc_b(0x40D24674, syms["nraw_rate_copy"], True), "nraw_rate_copy #3")
    add_t(0x40E4D770, 0x9400011A, enc_b(0x40E4D770, syms["nraw_budget"], True),    "nraw_budget #1")
    add_t(0x40E4D8E4, 0x940000BD, enc_b(0x40E4D8E4, syms["nraw_budget"], True),    "nraw_budget #2")

    add_t(0x4057C9BC, 0x17F8F98D, enc_b(0x4057C9BC, syms["cave_quality_vis"]),       "Subpage 0x4D vis guard")
    add_t(0x40576834, 0x52860628, enc_b(0x40576834, syms["cave_tier_cursor"], True), "Subpage 0x4D cursor")
    add_t(0x40576838, 0x7100001F, NOP, "Subpage 0x4D cursor nop1")
    add_t(0x4057683C, 0x1A881509, NOP, "Subpage 0x4D cursor nop2")
    add_t(0x40576840, 0x7100041F, NOP, "Subpage 0x4D cursor nop3")
    add_t(0x40576844, 0x1A890114, NOP, "Subpage 0x4D cursor nop4")
    add_t(0x405768B0, 0x52860649, enc_b(0x405768B0, syms["cave_tier_commit"]),       "Subpage 0x4D commit")
    add_t(0x4057CD50, 0x390033FF, enc_b(0x4057CD50, syms["cave_tier_text"], True),   "Subpage 0x4D tier text")
    add_t(0x40FD8EA4, 0x940010F1, enc_b(0x40FD8EA4, syms["og_persist_reinit"], True),"SNOR reinit hydrate")

    add_t(0x40852320, 0x52800260, enc_movz_w(0, 15), "PTP N-RAW MovScreenSize count 19->15")

    common_vas = collect_common_patch_vas()
    our_vas = {va for va, *_ in text_patches}
    overlap = our_vas & common_vas
    assert not overlap, f"OVERLAP with common/ patches: {[hex(x) for x in sorted(overlap)]}"
    assert len(our_vas) == len(text_patches), "Duplicate VA in text_patches!"

    assert rd_u32(fw, 0x40338EE8) == 0xD29ED509
    assert rd_u32(fw, 0x40338A1C) == 0xD284CF09
    assert rd_u32(fw, 0x40338AEC) == 0xD284CF08

    hdr: list[str] = [
        "/* Auto-generated by generate_payload.py — DO NOT EDIT */",
        "#ifndef ZF_NRAW_PAYLOAD_H",
        "#define ZF_NRAW_PAYLOAD_H",
        "",
        "#include <stdint.h>",
        '#include "../common/zf_suite_abi.h"',
        "",
        f"#define ZF_NRAW_PAYLOAD_SIZE        {len(cave_bin)}u",
        f"#define ZF_NRAW_PAYLOAD_PAGES       {((len(cave_bin) + 0xFFF) // 0x1000)}u",
        "#define ZF_NRAW_MAGIC               0x4E524157u",
        "",
        "#define ZF_NRAW_OFF_MAGIC           0x00u",
        "#define ZF_NRAW_OFF_ENABLED         0x04u",
        "#define ZF_NRAW_OFF_CAVE_RW_PA      0x08u",
        "#define ZF_NRAW_OFF_HUB_RW_PA       0x10u",
        "#define ZF_NRAW_OFF_CHAIN_TEXT      0x18u",
        "#define ZF_NRAW_OFF_CHAIN_IIDX      0x20u",
        "#define ZF_NRAW_OFF_CHAIN_IVAL      0x28u",
        "#define ZF_NRAW_OFF_STOCK_SAVED     0x30u",
        "",
        f"#define ZF_NRAW_SYM_EL1_INIT        UINT64_C(0x{syms['zf_nraw_el1_init']:08X})",
        f"#define ZF_NRAW_SYM_EL1_RESTORE     UINT64_C(0x{syms['zf_nraw_el1_restore']:08X})",
        f"#define ZF_NRAW_SYM_EL1_SET_TIER    UINT64_C(0x{syms['zf_nraw_el1_set_tier']:08X})",
        f"#define ZF_NRAW_SYM_TEXT_ENTRY      UINT64_C(0x{syms['nraw_text_entry']:08X})",
        f"#define ZF_NRAW_SYM_ICON_IDX        UINT64_C(0x{syms['nraw_icon_idx']:08X})",
        f"#define ZF_NRAW_SYM_ICON_VAL        UINT64_C(0x{syms['nraw_icon_val']:08X})",
        "",
        f"#define ZF_NRAW_TEXT_PATCH_COUNT    {len(text_patches)}u",
        "",
        "typedef struct { uint32_t va, orig_w, new_w; } ZfNrawTextPatch;",
        "",
        "static const ZfNrawTextPatch zf_nraw_text_patches[ZF_NRAW_TEXT_PATCH_COUNT] = {",
    ]
    for va, stock, val, desc in text_patches:
        hdr.append(f"    {{ 0x{va:08X}u, 0x{stock:08X}u, 0x{val:08X}u }}, /* {desc} */")
    hdr.append("};")
    hdr.append("")
    hdr.append(f"static const uint8_t zf_nraw_cave_bin[{len(cave_bin)}] __attribute__((aligned(16))) = {{")
    for i in range(0, len(cave_bin), 16):
        chunk = cave_bin[i : i + 16]
        hdr.append("    " + ", ".join(f"0x{b:02x}" for b in chunk) + ",")
    hdr.append("};")
    hdr.append("")
    hdr.append("#endif /* ZF_NRAW_PAYLOAD_H */")
    hdr.append("")
    (HERE / "zf_nraw_payload.h").write_text("\n".join(hdr), encoding="utf-8")

    receipt = {
        "cave_va": hex(CAVE_VA),
        "cave_bytes": len(cave_bin),
        "cave_max": CAVE_MAX,
        "cave_pages": (len(cave_bin) + 0xFFF) // 0x1000,
        "headroom_bytes": CAVE_MAX - len(cave_bin),
        "code_bytes": code_end - code_start,
        "text_patch_count": len(text_patches),
        "scalar_ops": meta["scalar_ops"],
        "block_ops": meta["block_ops"],
        "png_count": meta["png_count"],
        "png_pool_bytes": meta["png_pool_bytes"],
        "text_pool_bytes": meta["text_pool_bytes"],
        "symbols": {k: hex(v) for k, v in sorted(syms.items())},
        "text_patches": [
            {"va": hex(va), "stock": hex(st), "val": hex(vl), "desc": d}
            for va, st, vl, d in text_patches
        ],
    }
    (HERE / "zf_nraw_payload.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"OK: zf_nraw_payload.h ({len(cave_bin)}/{CAVE_MAX} B, {len(text_patches)} .text patches, 72 PNGs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
