#!/usr/bin/env python3
"""Generate zf_prores_payload.h for standalone zf-prores.wlm (Nikon Zf C 3.01, Slice 1).

Slice 1 DRAM cave: VA 0x41294000..0x41296FFF (12 KiB, 3 pages).
Targets stock Nikon Zf C 3.01 + Fenestra SDK + shared ZfVidHub.
"""
from __future__ import annotations

import argparse
import struct
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

MOD_DIR = Path(__file__).resolve().parent

BASE = 0x40160000
CAVE_VA = 0x41294000
CAVE_MAX_BYTES = 0x3000  # 12 KiB (Slice 1)

STOCK_RATE_TABLE_VA = 0x429B48E0
RATE_ROWS = 12
RATE_ROW_BYTES = 24
STOCK_TPL_VA = 0x429B29AA
TPL_BYTES = 0x56

MOVIE_WORK_VA = 0x0A03308BF0  # u32: != 0 while movie recording active

# Header offsets inside Slice 1 (0x41294000)
OFF_RW_PA = 0x000
OFF_CHAIN_TEXT = 0x008
OFF_ACTIVE_GRADE = 0x010
OFF_LATCHED_GRADE = 0x014
OFF_PB_STASH = 0x018
OFF_ENABLED = 0x01C

# 6 Tier Hook Sites
SITE_TYPE = 0x40D21F24
EXP_TYPE = 0xB9406AE9
SITE_TYPE_RESUME = 0x40D21FDC

SITE_RATE = 0x40D219D0
EXP_RATE = 0xD2891C0A
SITE_RATE_RESUME = 0x40D219E4

SITE_TPL = 0x40CF0E2C
EXP_TPL = 0xD2853541
SITE_TPL_RESUME = 0x40CF0E3C

SITE_PARSER = 0x40CEC3F4
EXP_PARSER = 0x528C6D08
SITE_PARSER_ACCEPT = 0x40CEC404
SITE_PARSER_REJECT = 0x40CEC4E4

SITE_SHOOT = 0x4050301C
EXP_SHOOT = 0xF9400521

SITE_PLAY = 0x4065A028
EXP_PLAY = 0xD295170A
SITE_PLAY_RESUME = 0x4065A0AC

SITE_TEXT = 0x40338EE8
SITE_TEXT_CONT = 0x40338EEC
TID_PRORES_FT = 0x7300

MOV_W2_1 = 0x320003E2
MOV_W2_WZR = 0x2A1F03E2
NOP_INSN = 0xD503201F
UNHIDE_PATCHES = [
    ("UNHIDE_FT_3034",  0x40576AA0, MOV_W2_1,   MOV_W2_WZR),
    ("UNHIDE_UHD_60P",  0x405761C0, 0x97F91310, NOP_INSN),
    ("UNHIDE_UHD_50P",  0x405761DC, 0x97F91309, NOP_INSN),
    ("UNHIDE_UHD_30P",  0x405761F8, 0x97F91302, NOP_INSN),
    ("UNHIDE_UHD_25P",  0x40576214, 0x97F912FB, NOP_INSN),
    ("UNHIDE_UHD_24P",  0x40576230, 0x97F912F4, NOP_INSN),
    ("UNHIDE_FHD_120P", 0x4057624C, 0x97F912ED, NOP_INSN),
    ("UNHIDE_FHD_100P", 0x40576268, 0x97F912E6, NOP_INSN),
    ("UNHIDE_FHD_60P",  0x40576284, 0x97F912DF, NOP_INSN),
    ("UNHIDE_FHD_50P",  0x405762A0, 0x97F912D8, NOP_INSN),
]

IMBS_PATCHES = [
    ("IMBS_PLAN_4C", 0x40728EAC, 0x52800C29, 0x528007A9),
    ("IMBS_PLAN_4E", 0x40728EDC, 0x52800269, 0x528001E9),
    ("IMBS_UHD_CNT", 0x40D21588, 0x52801689, 0x52801189),
]

MIBIT = 1 << 20
STOCK_HQ_RATE_TUPLES: tuple[tuple[int, int, int, int, int, int], ...] = (
    (5376, 3024,  30000, 1001, 1,    0 * MIBIT),
    (5376, 3024,  25000, 1000, 1,    0 * MIBIT),
    (5376, 3024,  24000, 1001, 1,    0 * MIBIT),
    (3840, 2160,  60000, 1001, 1, 1960 * MIBIT),
    (3840, 2160,  50000, 1000, 1, 1640 * MIBIT),
    (3840, 2160,  30000, 1001, 1,  980 * MIBIT),
    (3840, 2160,  25000, 1000, 1,  820 * MIBIT),
    (3840, 2160,  24000, 1001, 1,  790 * MIBIT),
    (1920, 1080,  60000, 1001, 1,  490 * MIBIT),
    (1920, 1080,  50000, 1000, 1,  410 * MIBIT),
    (1920, 1080, 120000, 1001, 1,  980 * MIBIT),
    (1920, 1080, 100000, 1000, 1,  820 * MIBIT),
)

RATE_SCALE = ((220, 220), (147, 220), (102, 220), (45, 220))
FOURCCS = (b"apch", b"apcn", b"apcs", b"apco")
ENCODER_NAMES = (
    b"Apple ProRes 422 HQ",
    b"Apple ProRes 422",
    b"Apple ProRes 422 LT",
    b"Apple ProRes 422 Proxy",
)
DISPLAY_NAMES = (
    b"ProRes 422 HQ",
    b"ProRes 422",
    b"ProRes 422 LT",
    b"ProRes Proxy",
)
MENU_TIER_LABELS = (
    "ProRes 422 HQ 10-bit (MOV)",
    "ProRes 422 10-bit (MOV)",
    "ProRes 422 LT 10-bit (MOV)",
    "ProRes 422 Proxy 10-bit (MOV)",
)
GRADE_BY_DIFF = bytes([0, 0, 0, 0, 0, 0, 1, 3, 0, 0, 0, 2])


def build_hq_rate_table() -> bytes:
    return b"".join(struct.pack("<HHIIIQ", *row) for row in STOCK_HQ_RATE_TUPLES)


def build_iso_stsd_box(fourcc: bytes, encoder_name: bytes) -> bytes:
    """Construct standard 86-byte QuickTime / ISO-BMFF VisualSampleEntry box."""
    assert len(fourcc) == 4 and len(encoder_name) <= 31
    pascal32 = bytes([len(encoder_name)]) + encoder_name.ljust(31, b"\x00")
    raw = (
        struct.pack(">I4s6sH", 0x56, fourcc, b"\x00" * 6, 1)
        + struct.pack(">HH4sIIHHII", 0, 0, b"appl", 0, 0x000003FF, 0, 0, 0x00480000, 0x00480000)
        + struct.pack(">IH32sHh", 0, 1, pascal32, 24, -1)
    )
    assert len(raw) == TPL_BYTES
    return raw


def enc_b(pc: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 25) <= off < (1 << 25), f"b out of range: {pc:#x} -> {target:#x}"
    return 0x14000000 | (off & 0x03FFFFFF)


def enc_bl(pc: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 25) <= off < (1 << 25), f"bl out of range: {pc:#x} -> {target:#x}"
    return 0x94000000 | (off & 0x03FFFFFF)


def enc_b_cond(pc: int, target: int, cond: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 18) <= off < (1 << 18)
    return 0x54000000 | ((off & 0x7FFFF) << 5) | (cond & 0xF)


def enc_cbz_w(pc: int, rt: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 18) <= off < (1 << 18)
    return 0x34000000 | ((off & 0x7FFFF) << 5) | (rt & 0x1F)


def enc_cbnz_w(pc: int, rt: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 18) <= off < (1 << 18)
    return 0x35000000 | ((off & 0x7FFFF) << 5) | (rt & 0x1F)


def enc_cbz_x(pc: int, rt: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 18) <= off < (1 << 18)
    return 0xB4000000 | ((off & 0x7FFFF) << 5) | (rt & 0x1F)


def enc_tbz_w(pc: int, rt: int, bit: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 13) <= off < (1 << 13)
    return ((bit >> 5) << 31) | 0x36000000 | ((bit & 0x1F) << 19) | ((off & 0x3FFF) << 5) | (rt & 0x1F)


def enc_tbnz_w(pc: int, rt: int, bit: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 13) <= off < (1 << 13)
    return ((bit >> 5) << 31) | 0x37000000 | ((bit & 0x1F) << 19) | ((off & 0x3FFF) << 5) | (rt & 0x1F)


def enc_adr(rd: int, pc: int, target: int) -> int:
    diff = target - pc
    assert -(1 << 20) <= diff < (1 << 20)
    return ((diff & 3) << 29) | (0x10 << 24) | (((diff >> 2) & 0x7FFFF) << 5) | (rd & 0x1F)


def enc_ldr_lit_w(rt: int, pc: int, target: int) -> int:
    off = (target - pc) >> 2
    assert (target - pc) % 4 == 0 and -(1 << 18) <= off < (1 << 18)
    return 0x18000000 | ((off & 0x7FFFF) << 5) | (rt & 0x1F)


def enc_ldr_lit_x(rt: int, pc: int, target: int) -> int:
    off = (target - pc) >> 2
    assert (target - pc) % 4 == 0 and -(1 << 18) <= off < (1 << 18)
    return 0x58000000 | ((off & 0x7FFFF) << 5) | (rt & 0x1F)


def enc_movz_x(rd: int, imm16: int, shift: int = 0) -> int:
    return 0xD2800000 | ((shift // 16) << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_movk_x(rd: int, imm16: int, shift: int = 0) -> int:
    return 0xF2800000 | ((shift // 16) << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_movz_w(rd: int, imm16: int, shift: int = 0) -> int:
    return 0x52800000 | ((shift // 16) << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_movk_w(rd: int, imm16: int, shift: int = 0) -> int:
    return 0x72800000 | ((shift // 16) << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_ldrb_idx(rt: int, rn: int, rm: int) -> int:
    return 0x38604800 | ((rm & 0x1F) << 16) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_ldr_x_imm(rt: int, rn: int, byte_off: int = 0) -> int:
    assert byte_off % 8 == 0
    return 0xF9400000 | (((byte_off // 8) & 0xFFF) << 10) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_ldr_w_imm(rt: int, rn: int, byte_off: int = 0) -> int:
    assert byte_off % 4 == 0
    return 0xB9400000 | (((byte_off // 4) & 0xFFF) << 10) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_ldrh_imm(rt: int, rn: int, byte_off: int = 0) -> int:
    assert byte_off % 2 == 0
    return 0x79400000 | (((byte_off // 2) & 0xFFF) << 10) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_str_w_imm(rt: int, rn: int, byte_off: int = 0) -> int:
    assert byte_off % 4 == 0
    return 0xB9000000 | (((byte_off // 4) & 0xFFF) << 10) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_str_x_imm(rt: int, rn: int, byte_off: int = 0) -> int:
    assert byte_off % 8 == 0
    return 0xF9000000 | (((byte_off // 8) & 0xFFF) << 10) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_strh_imm(rt: int, rn: int, byte_off: int = 0) -> int:
    assert byte_off % 2 == 0
    return 0x79000000 | (((byte_off // 2) & 0xFFF) << 10) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_ldr_x_lsl3(rt: int, rn: int, rm: int) -> int:
    return 0xF8607800 | ((rm & 0x1F) << 16) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_add_x_lsl4(rd: int, rn: int, rm: int) -> int:
    return 0x8B001000 | ((rm & 0x1F) << 16) | ((rn & 0x1F) << 5) | (rd & 0x1F)


def enc_br(rn: int) -> int:
    return 0xD61F0000 | ((rn & 0x1F) << 5)


def build_scaled_rate_tables(stock_tbl: bytes | None = None) -> list[bytes]:
    if stock_tbl is None:
        stock_tbl = build_hq_rate_table()
    assert len(stock_tbl) == RATE_ROWS * RATE_ROW_BYTES
    out: list[bytes] = []
    for num, den in RATE_SCALE[1:]:
        tbl = bytearray(stock_tbl)
        for row in range(RATE_ROWS):
            rate = struct.unpack_from("<Q", stock_tbl, row * RATE_ROW_BYTES + 0x10)[0]
            if rate == 0:
                continue
            if rate % (10 * MIBIT):
                raise AssertionError(f"Row {row} rate {rate} not multiple of 10 MiB/s")
            scaled = ((rate * num + den * MIBIT // 2) // (den * MIBIT)) * MIBIT
            struct.pack_into("<Q", tbl, row * RATE_ROW_BYTES + 0x10, scaled)
        out.append(bytes(tbl))
    return out


def build_stsd_templates(stock_tpl: bytes | None = None) -> list[bytes]:
    if stock_tpl is not None:
        assert stock_tpl == build_iso_stsd_box(FOURCCS[0], ENCODER_NAMES[0])
    return [build_iso_stsd_box(fcc, nm) for fcc, nm in zip(FOURCCS[1:], ENCODER_NAMES[1:])]


def build_cave(eg: bytes | None = None) -> tuple[bytes, dict[str, int]]:
    hq_tbl = build_hq_rate_table()
    hq_tpl = build_iso_stsd_box(FOURCCS[0], ENCODER_NAMES[0])
    if eg is not None:
        assert eg[STOCK_RATE_TABLE_VA - BASE : STOCK_RATE_TABLE_VA - BASE + RATE_ROWS * RATE_ROW_BYTES] == hq_tbl
        assert eg[STOCK_TPL_VA - BASE : STOCK_TPL_VA - BASE + TPL_BYTES] == hq_tpl

    scaled_rates = build_scaled_rate_tables(hq_tbl)
    stsd_tpls = build_stsd_templates(hq_tpl)

    OFF_TYPE = 0x020
    OFF_RATE = 0x050
    OFF_TPL = 0x090
    OFF_PARSER = 0x0B0
    OFF_SHOOT = 0x100
    OFF_PLAY = 0x140
    OFF_TEXT = 0x190
    OFF_DATA = 0x220

    rate_ptrs_off = OFF_DATA
    tpl_ptrs_off = rate_ptrs_off + 32
    diff_tbl_off = tpl_ptrs_off + 32
    disp14_off = diff_tbl_off + 16
    menu_desc_off = disp14_off + 64
    rate_422_off = menu_desc_off + 64
    rate_lt_off = rate_422_off + len(scaled_rates[0])
    rate_proxy_off = rate_lt_off + len(scaled_rates[1])
    tpl_422_off = rate_proxy_off + len(scaled_rates[2])
    tpl_lt_off = tpl_422_off + TPL_BYTES
    tpl_proxy_off = tpl_lt_off + TPL_BYTES
    menu_strs_off = (tpl_proxy_off + TPL_BYTES + 15) & ~15

    menu_blob = bytearray()
    menu_entries: list[tuple[int, int]] = []
    for label in MENU_TIER_LABELS:
        raw = label.encode("utf-16le") + b"\x00\x00"
        ptr_va = CAVE_VA + menu_strs_off + len(menu_blob)
        byte_len = len(raw) - 2
        menu_entries.append((ptr_va, byte_len))
        menu_blob += raw
        if len(menu_blob) % 4:
            menu_blob += b"\x00" * (4 - (len(menu_blob) % 4))

    total_size = (menu_strs_off + len(menu_blob) + 15) & ~15
    assert total_size <= CAVE_MAX_BYTES, f"Cave {total_size} > {CAVE_MAX_BYTES}"

    buf = bytearray(total_size)

    def put_insns(start_off: int, insns: list[int], next_off: int) -> None:
        end_off = start_off + len(insns) * 4
        assert end_off <= next_off, f"Section 0x{start_off:x} overflowed 0x{next_off:x} (end=0x{end_off:x})"
        for idx, word in enumerate(insns):
            struct.pack_into("<I", buf, start_off + idx * 4, word)

    mw_lo = MOVIE_WORK_VA & 0xFFFF
    mw_mid = (MOVIE_WORK_VA >> 16) & 0xFFFF
    mw_hi = (MOVIE_WORK_VA >> 32) & 0xFFFF

    pc = CAVE_VA + OFF_TYPE
    type_done_va = pc + 9 * 4
    put_insns(OFF_TYPE, [
        enc_ldr_lit_w(9, pc + 0 * 4, CAVE_VA + OFF_ACTIVE_GRADE),
        0x12000529,
        enc_str_w_imm(10, 8, 0x10),
        enc_str_w_imm(9, 8, 0x18),
        enc_ldr_lit_x(10, pc + 4 * 4, CAVE_VA + OFF_RW_PA),
        enc_cbz_x(pc + 5 * 4, 10, type_done_va),
        enc_str_w_imm(9, 10, OFF_LATCHED_GRADE),
        0xD50B7B2A,
        0xD5033B9F,
        enc_b(pc + 9 * 4, SITE_TYPE_RESUME),
    ], OFF_RATE)

    pc = CAVE_VA + OFF_RATE
    rate_use_latch = pc + 7 * 4
    rate_have_grade = pc + 8 * 4
    put_insns(OFF_RATE, [
        enc_movz_x(10, mw_lo, 0),
        enc_movk_x(10, mw_mid, 16),
        enc_movk_x(10, mw_hi, 32),
        enc_ldr_w_imm(8, 10, 0),
        enc_cbnz_w(pc + 4 * 4, 8, rate_use_latch),
        enc_ldr_lit_w(10, pc + 5 * 4, CAVE_VA + OFF_ACTIVE_GRADE),
        enc_b(pc + 6 * 4, rate_have_grade),
        enc_ldr_lit_w(10, pc + 7 * 4, CAVE_VA + OFF_LATCHED_GRADE),
        0x1200054A,
        enc_adr(8, pc + 9 * 4, CAVE_VA + rate_ptrs_off),
        enc_ldr_x_lsl3(10, 8, 10),
        enc_movz_w(8, 0x18, 0),
        enc_b(pc + 12 * 4, SITE_RATE_RESUME),
    ], OFF_TPL)

    pc = CAVE_VA + OFF_TPL
    put_insns(OFF_TPL, [
        enc_ldr_lit_w(8, pc + 0 * 4, CAVE_VA + OFF_LATCHED_GRADE),
        0x12000508,
        enc_adr(1, pc + 2 * 4, CAVE_VA + tpl_ptrs_off),
        enc_ldr_x_lsl3(1, 1, 8),
        enc_b(pc + 4 * 4, SITE_TPL_RESUME),
    ], OFF_PARSER)

    pc = CAVE_VA + OFF_PARSER
    parser_accept = pc + 16 * 4
    parser_reject = pc + 17 * 4
    put_insns(OFF_PARSER, [
        enc_movz_w(8, 0x6368, 0),
        enc_movk_w(8, 0x6170, 16),
        0x4B080009,
        0x71002D3F,
        enc_b_cond(pc + 4 * 4, parser_reject, 8),
        enc_movz_w(10, 0x08C1, 0),
        0x1AC9254A,
        enc_tbz_w(pc + 7 * 4, 10, 0, parser_reject),
        enc_adr(11, pc + 8 * 4, CAVE_VA + diff_tbl_off),
        enc_ldrb_idx(10, 11, 9),
        0x3219014A,
        enc_ldr_lit_x(11, pc + 11 * 4, CAVE_VA + OFF_RW_PA),
        enc_cbz_x(pc + 12 * 4, 11, parser_accept),
        enc_str_w_imm(10, 11, OFF_PB_STASH),
        0xD50B7B2B,
        0xD5033B9F,
        enc_b(pc + 16 * 4, SITE_PARSER_ACCEPT),
        enc_b(pc + 17 * 4, SITE_PARSER_REJECT),
    ], OFF_SHOOT)

    pc = CAVE_VA + OFF_SHOOT
    shoot_use_latch = pc + 11 * 4
    shoot_have_grade = pc + 12 * 4
    shoot_done = pc + 15 * 4
    put_insns(OFF_SHOOT, [
        enc_ldr_x_imm(1, 9, 8),
        enc_ldr_w_imm(10, 9, 0),
        0x7100115F,
        enc_b_cond(pc + 3 * 4, shoot_done, 1),
        enc_movz_x(11, mw_lo, 0),
        enc_movk_x(11, mw_mid, 16),
        enc_movk_x(11, mw_hi, 32),
        enc_ldr_w_imm(10, 11, 0),
        enc_cbnz_w(pc + 8 * 4, 10, shoot_use_latch),
        enc_ldr_lit_w(10, pc + 9 * 4, CAVE_VA + OFF_ACTIVE_GRADE),
        enc_b(pc + 10 * 4, shoot_have_grade),
        enc_ldr_lit_w(10, pc + 11 * 4, CAVE_VA + OFF_LATCHED_GRADE),
        0x1200054A,
        enc_adr(11, pc + 13 * 4, CAVE_VA + disp14_off),
        enc_add_x_lsl4(1, 11, 10),
        0xD65F03C0,
    ], OFF_PLAY)

    pc = CAVE_VA + OFF_PLAY
    play_have_grade = pc + 3 * 4
    put_insns(OFF_PLAY, [
        enc_ldr_lit_w(9, pc + 0 * 4, CAVE_VA + OFF_PB_STASH),
        enc_tbnz_w(pc + 1 * 4, 9, 7, play_have_grade),
        enc_ldr_lit_w(9, pc + 2 * 4, CAVE_VA + OFF_ACTIVE_GRADE),
        0x12000529,
        enc_adr(11, pc + 4 * 4, CAVE_VA + disp14_off),
        enc_add_x_lsl4(10, 11, 9),
        enc_ldr_x_imm(12, 10, 0),
        enc_str_x_imm(12, 31, 0x118),
        enc_ldr_w_imm(12, 10, 8),
        enc_str_w_imm(12, 31, 0x120),
        enc_ldrh_imm(12, 10, 12),
        enc_strh_imm(12, 31, 0x124),
        enc_b(pc + 12 * 4, SITE_PLAY_RESUME),
    ], OFF_TEXT)

    pc = CAVE_VA + OFF_TEXT
    text_skip_ptr = pc + 13 * 4
    text_skip_len = pc + 15 * 4
    text_miss = pc + 16 * 4
    text_stock = pc + 19 * 4
    put_insns(OFF_TEXT, [
        enc_ldr_lit_w(8, pc + 0 * 4, CAVE_VA + OFF_ENABLED),
        enc_cbz_w(pc + 1 * 4, 8, text_miss),
        enc_movz_w(8, TID_PRORES_FT, 0),
        0x6B08003F,
        enc_b_cond(pc + 4 * 4, text_miss, 1),
        enc_ldr_lit_w(9, pc + 5 * 4, CAVE_VA + OFF_ACTIVE_GRADE),
        0x12000529,
        enc_adr(10, pc + 7 * 4, CAVE_VA + menu_desc_off),
        enc_add_x_lsl4(10, 10, 9),
        enc_ldr_x_imm(11, 10, 0),
        enc_ldr_w_imm(12, 10, 8),
        enc_cbz_x(pc + 11 * 4, 2, text_skip_ptr),
        enc_str_x_imm(11, 2, 0),
        enc_cbz_x(pc + 13 * 4, 3, text_skip_len),
        enc_str_w_imm(12, 3, 0),
        0xD65F03C0,
        enc_ldr_lit_x(9, pc + 16 * 4, CAVE_VA + OFF_CHAIN_TEXT),
        enc_cbz_x(pc + 17 * 4, 9, text_stock),
        enc_br(9),
        enc_movz_x(9, 0xF6A8, 0),
        enc_b(pc + 20 * 4, SITE_TEXT_CONT),
    ], OFF_DATA)

    struct.pack_into(
        "<4Q", buf, rate_ptrs_off,
        STOCK_RATE_TABLE_VA,
        CAVE_VA + rate_422_off,
        CAVE_VA + rate_lt_off,
        CAVE_VA + rate_proxy_off,
    )
    struct.pack_into(
        "<4Q", buf, tpl_ptrs_off,
        STOCK_TPL_VA,
        CAVE_VA + tpl_422_off,
        CAVE_VA + tpl_lt_off,
        CAVE_VA + tpl_proxy_off,
    )
    buf[diff_tbl_off : diff_tbl_off + len(GRADE_BY_DIFF)] = GRADE_BY_DIFF
    for idx, dname in enumerate(DISPLAY_NAMES):
        assert len(dname) <= 13
        buf[disp14_off + idx * 16 : disp14_off + idx * 16 + len(dname)] = dname

    for idx, (ptr_va, byte_len) in enumerate(menu_entries):
        struct.pack_into("<QII", buf, menu_desc_off + idx * 16, ptr_va, byte_len, 0)

    buf[rate_422_off : rate_422_off + len(scaled_rates[0])] = scaled_rates[0]
    buf[rate_lt_off : rate_lt_off + len(scaled_rates[1])] = scaled_rates[1]
    buf[rate_proxy_off : rate_proxy_off + len(scaled_rates[2])] = scaled_rates[2]

    buf[tpl_422_off : tpl_422_off + TPL_BYTES] = stsd_tpls[0]
    buf[tpl_lt_off : tpl_lt_off + TPL_BYTES] = stsd_tpls[1]
    buf[tpl_proxy_off : tpl_proxy_off + TPL_BYTES] = stsd_tpls[2]

    buf[menu_strs_off : menu_strs_off + len(menu_blob)] = menu_blob

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    sections = (
        ("cave_type", OFF_TYPE, OFF_TYPE + 10 * 4),
        ("cave_rate", OFF_RATE, OFF_RATE + 13 * 4),
        ("cave_tpl", OFF_TPL, OFF_TPL + 5 * 4),
        ("cave_parser", OFF_PARSER, OFF_PARSER + 18 * 4),
        ("cave_shoot", OFF_SHOOT, OFF_SHOOT + 16 * 4),
        ("cave_play", OFF_PLAY, OFF_PLAY + 13 * 4),
        ("cave_text", OFF_TEXT, OFF_TEXT + 21 * 4),
    )
    for sec_name, s_off, e_off in sections:
        dis = list(md.disasm(bytes(buf[s_off:e_off]), CAVE_VA + s_off))
        assert len(dis) == (e_off - s_off) // 4, f"Capstone failed in {sec_name}"
        for ins in dis:
            assert not ins.mnemonic.startswith(("fmov", "fadd", "fsub", "fmul", "fdiv", "dup", "movi")), (
                f"FP/SIMD in {sec_name}: {ins.mnemonic} {ins.op_str}"
            )

    offsets = {
        "type": OFF_TYPE,
        "rate": OFF_RATE,
        "tpl": OFF_TPL,
        "parser": OFF_PARSER,
        "shoot": OFF_SHOOT,
        "play": OFF_PLAY,
        "text": OFF_TEXT,
        "data": OFF_DATA,
    }
    return bytes(buf), offsets


def build_all_text_patches(offs: dict[str, int]) -> list[tuple[str, int, int, int]]:
    tier_hooks = [
        ("PRORES_PARSER", SITE_PARSER, EXP_PARSER, enc_b(SITE_PARSER, CAVE_VA + offs["parser"])),
        ("PRORES_PLAY", SITE_PLAY, EXP_PLAY, enc_b(SITE_PLAY, CAVE_VA + offs["play"])),
        ("PRORES_SHOOT", SITE_SHOOT, EXP_SHOOT, enc_bl(SITE_SHOOT, CAVE_VA + offs["shoot"])),
        ("PRORES_TPL", SITE_TPL, EXP_TPL, enc_b(SITE_TPL, CAVE_VA + offs["tpl"])),
        ("PRORES_RATE", SITE_RATE, EXP_RATE, enc_b(SITE_RATE, CAVE_VA + offs["rate"])),
        ("PRORES_TYPE", SITE_TYPE, EXP_TYPE, enc_b(SITE_TYPE, CAVE_VA + offs["type"])),
    ]
    return UNHIDE_PATCHES + IMBS_PATCHES + tier_hooks


def verify_stock_eg(eg: bytes, patches: list[tuple[str, int, int, int]]) -> None:
    if any(eg[CAVE_VA - BASE : CAVE_VA - BASE + CAVE_MAX_BYTES]):
        raise AssertionError(f"Slice 1 cave 0x{CAVE_VA:08X}..0x{CAVE_VA + CAVE_MAX_BYTES:08X} is non-zero!")
    for name, va, orig_w, _ in patches:
        got = struct.unpack_from("<I", eg, va - BASE)[0]
        if got != orig_w:
            raise AssertionError(f"{name} @ 0x{va:08X}: stock EG has 0x{got:08X} != expected 0x{orig_w:08X}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--eg", type=Path, default=None, help="Optional path to decrypted Zf C 3.01 EG image for verification")
    args = ap.parse_args()

    eg = args.eg.resolve(strict=True).read_bytes() if args.eg is not None else None
    cave_bytes, offs = build_cave(eg)
    patches = build_all_text_patches(offs)
    if eg is not None:
        verify_stock_eg(eg, patches)

    if len(cave_bytes) % 8:
        cave_bytes += b"\x00" * (8 - (len(cave_bytes) % 8))
    qwords = struct.unpack(f"<{len(cave_bytes) // 8}Q", cave_bytes)
    icache_bytes = (offs["data"] + 63) & ~63

    lines = [
        "/* Auto-generated by generate_payload.py — DO NOT EDIT MANUALLY. */",
        "#ifndef ZF_PRORES_PAYLOAD_H",
        "#define ZF_PRORES_PAYLOAD_H",
        "#include <stdint.h>",
        "",
        f"#define ZF_PRORES_OFF_RW_PA         0x{OFF_RW_PA:03x}u",
        f"#define ZF_PRORES_OFF_CHAIN_TEXT    0x{OFF_CHAIN_TEXT:03x}u",
        f"#define ZF_PRORES_OFF_ACTIVE_GRADE  0x{OFF_ACTIVE_GRADE:03x}u",
        f"#define ZF_PRORES_OFF_LATCHED_GRADE 0x{OFF_LATCHED_GRADE:03x}u",
        f"#define ZF_PRORES_OFF_PB_STASH      0x{OFF_PB_STASH:03x}u",
        f"#define ZF_PRORES_OFF_ENABLED       0x{OFF_ENABLED:03x}u",
        f"#define ZF_PRORES_OFF_TEXT_HANDLER  0x{offs['text']:03x}u",
        f"#define ZF_PRORES_PAYLOAD_BYTES     {len(cave_bytes)}u",
        f"#define ZF_PRORES_PAYLOAD_QWORDS    {len(qwords)}u",
        f"#define ZF_PRORES_ICACHE_BYTES      {icache_bytes}u",
        f"#define ZF_PRORES_PATCH_COUNT       {len(patches)}u",
        f"#define ZF_PRORES_TID_FT            0x{TID_PRORES_FT:04x}u",
        "",
        "typedef struct {",
        "    uint32_t va;",
        "    uint32_t orig_w;",
        "    uint32_t new_w;",
        "} ZfProResTextPatch;",
        "",
        "static const ZfProResTextPatch zf_prores_text_patches[ZF_PRORES_PATCH_COUNT] = {",
    ]
    for name, va, orig_w, new_w in patches:
        lines.append(f"    {{ 0x{va:08x}u, 0x{orig_w:08x}u, 0x{new_w:08x}u }}, /* {name} */")
    lines.append("};")
    lines.append("")
    lines.append("static const uint64_t zf_prores_payload_qwords[ZF_PRORES_PAYLOAD_QWORDS] = {")
    for i in range(0, len(qwords), 4):
        chunk = ", ".join(f"UINT64_C(0x{q:016x})" for q in qwords[i : i + 4])
        lines.append(f"    {chunk},")
    lines.append("};")
    lines.append("")
    lines.append("#endif /* ZF_PRORES_PAYLOAD_H */")

    out_h = MOD_DIR / "zf_prores_payload.h"
    out_h.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_h.name} ({len(cave_bytes)} B / {len(qwords)} qwords @ 0x{CAVE_VA:08X}, {len(patches)} .text patches)")


if __name__ == "__main__":
    main()
