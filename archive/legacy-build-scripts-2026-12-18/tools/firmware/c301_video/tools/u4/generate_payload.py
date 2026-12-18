#!/usr/bin/env python3
"""Generate zf_prores_payload.h for the zero-reflash zf-prores.wlm SD module (Nikon Zf C3.01).

Unlocks Apple ProRes 422 compression grades on Nikon Zf C3.01 (aligned with Z6III
NLoader `prores` and Z8 `z8prores` semantics, fixing NLoader's `+0x31` off-by-one
QuickTime CompressorName offset bug to standard ISO `+0x32` length / `+0x33` text):

  0 = ProRes 422 HQ    (`apch`, 220/220 ratio — unhooks back to 100% stock)
  1 = ProRes 422       (`apcn`, 147/220 ratio)
  2 = ProRes 422 LT    (`apcs`, 102/220 ratio)
  3 = ProRes 422 Proxy (`apco`,  45/220 ratio)

DRAM zero cave: VA 0x4127D000 (1 page = 4096 B; non-overlapping with zf-picctrl,
zf-h265, zf-log, zf-viewassist, zf-lens120, zf-nraw-z52, zf-opengate, prores422_cave).
Unused `.bss` tail:
  0x0A04D83FD0 (u8 active_grade: 0..3)
  0x0A04D83FD1 (u8 playback_stash: 0x80 | grade when demuxed, 0 otherwise)
"""
from __future__ import annotations

import struct
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

ZF_ROOT = Path("~/GitHub/zf-fw")
MOD_DIR = Path(__file__).resolve().parent

EG_STOCK = ZF_ROOT / "build/analysis/zf/eg2110_030100.bi"
EG_PRORES422 = ZF_ROOT / "build/zf-nraw-log3g10-prores422-20261203/zf-nraw-log3g10-prores422.eg.bin"

BASE = 0x40160000
CAVE_VA = 0x4127D000
BAKED_CAVE_VA = 0x401FF480
CAVE_PAGE_BYTES = 0x1000

BSS_GRADE_VA = 0x0A04D83FD0
BSS_STASH_VA = 0x0A04D83FD1

STOCK_RATE_TABLE_VA = 0x429B48E0
RATE_ROWS = 12
RATE_ROW_BYTES = 24
STOCK_TPL_VA = 0x429B29AA
TPL_BYTES = 0x56

SITE_TYPE = 0x40D21F24
EXP_TYPE = 0xB9406AE9  # ldr w9, [x23, #0x68]
SITE_TYPE_RESUME = 0x40D21FDC

SITE_RATE = 0x40D219D0
EXP_RATE = 0xD2891C0A  # mov x10, #0x48e0
SITE_RATE_RESUME = 0x40D219E4

SITE_TPL = 0x40CF0E2C
EXP_TPL = 0xD2853541   # mov x1, #0x29aa
SITE_TPL_RESUME = 0x40CF0E3C

SITE_PARSER = 0x40CEC3F4
EXP_PARSER = 0x528C6D08  # mov w8, #0x6368
SITE_PARSER_ACCEPT = 0x40CEC404
SITE_PARSER_REJECT = 0x40CEC4E4

SITE_SHOOT = 0x4050301C
EXP_SHOOT = 0xF9400521   # ldr x1, [x9, #8]

SITE_PLAY = 0x4065A028
EXP_PLAY = 0xD295170A    # mov x10, #0xa8b8
SITE_PLAY_RESUME = 0x4065A0AC

MIBIT = 1 << 20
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
GRADE_BY_DIFF = bytes([0, 0, 0, 0, 0, 0, 1, 3, 0, 0, 0, 2])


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
    assert -(1 << 18) <= off < (1 << 18), f"b.cond out of range: {pc:#x} -> {target:#x}"
    return 0x54000000 | ((off & 0x7FFFF) << 5) | (cond & 0xF)


def enc_cbz_w(pc: int, rt: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 18) <= off < (1 << 18)
    return 0x34000000 | ((off & 0x7FFFF) << 5) | (rt & 0x1F)


def enc_tbz_w(pc: int, rt: int, bit: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 13) <= off < (1 << 13)
    b5 = (bit >> 5) & 1
    b40 = bit & 0x1F
    return (b5 << 31) | 0x36000000 | (b40 << 19) | ((off & 0x3FFF) << 5) | (rt & 0x1F)


def enc_tbnz_w(pc: int, rt: int, bit: int, target: int) -> int:
    off = (target - pc) >> 2
    assert -(1 << 13) <= off < (1 << 13)
    b5 = (bit >> 5) & 1
    b40 = bit & 0x1F
    return (b5 << 31) | 0x37000000 | (b40 << 19) | ((off & 0x3FFF) << 5) | (rt & 0x1F)


def enc_adr(rd: int, pc: int, target: int) -> int:
    diff = target - pc
    assert -(1 << 20) <= diff < (1 << 20)
    immlo = diff & 0x3
    immhi = (diff >> 2) & 0x7FFFF
    return (immlo << 29) | (0x10 << 24) | (immhi << 5) | (rd & 0x1F)


def enc_movz_x(rd: int, imm16: int, shift: int = 0) -> int:
    hw = shift // 16
    return 0xD2800000 | (hw << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_movk_x(rd: int, imm16: int, shift: int = 0) -> int:
    hw = shift // 16
    return 0xF2800000 | (hw << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_movz_w(rd: int, imm16: int, shift: int = 0) -> int:
    hw = shift // 16
    return 0x52800000 | (hw << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_movk_w(rd: int, imm16: int, shift: int = 0) -> int:
    hw = shift // 16
    return 0x72800000 | (hw << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_ldrb_imm(rt: int, rn: int, off: int = 0) -> int:
    return 0x39400000 | ((off & 0xFFF) << 10) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_ldrb_idx(rt: int, rn: int, rm: int) -> int:
    # ldrb wt, [xn, w_m, uxtw] (option=010, S=0)
    return 0x38604800 | ((rm & 0x1F) << 16) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_strb_imm(rt: int, rn: int, off: int = 0) -> int:
    return 0x39000000 | ((off & 0xFFF) << 10) | ((rn & 0x1F) << 5) | (rt & 0x1F)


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
    # ldr xt, [xn, xm, lsl #3] (UXTX / LSL #3 -> option=011, S=1)
    return 0xF8607800 | ((rm & 0x1F) << 16) | ((rn & 0x1F) << 5) | (rt & 0x1F)


def enc_add_x_lsl4(rd: int, rn: int, rm: int) -> int:
    # add xd, xn, xm, lsl #4
    return 0x8B001000 | ((rm & 0x1F) << 16) | ((rn & 0x1F) << 5) | (rd & 0x1F)


def build_scaled_rate_tables(stock_tbl: bytes) -> list[bytes]:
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


def build_stsd_templates(stock_tpl: bytes) -> list[bytes]:
    assert len(stock_tpl) == TPL_BYTES
    assert stock_tpl[0x04:0x08] == b"apch"
    assert stock_tpl[0x30:0x32] == b"\x00\x01"
    assert stock_tpl[0x32] == len(ENCODER_NAMES[0])
    assert stock_tpl[0x33 : 0x33 + len(ENCODER_NAMES[0])] == ENCODER_NAMES[0]

    out: list[bytes] = []
    for fourcc, name in zip(FOURCCS[1:], ENCODER_NAMES[1:]):
        assert len(name) <= 31
        t = bytearray(stock_tpl)
        t[0x04:0x08] = fourcc
        t[0x30:0x32] = b"\x00\x01"
        t[0x32] = len(name)
        t[0x33:0x52] = b"\x00" * 31
        t[0x33 : 0x33 + len(name)] = name
        out.append(bytes(t))
    return out


def build_cave(eg: bytes, cave_va: int = CAVE_VA) -> tuple[bytes, dict[str, int]]:
    stock_rate_tbl = eg[STOCK_RATE_TABLE_VA - BASE : STOCK_RATE_TABLE_VA - BASE + RATE_ROWS * RATE_ROW_BYTES]
    stock_tpl = eg[STOCK_TPL_VA - BASE : STOCK_TPL_VA - BASE + TPL_BYTES]

    scaled_rates = build_scaled_rate_tables(stock_rate_tbl)
    stsd_tpls = build_stsd_templates(stock_tpl)

    # Fixed section layout inside cave (4 KiB max):
    #   +0x000: cave_type
    #   +0x024: cave_rate
    #   +0x050: cave_tpl
    #   +0x078: cave_parser
    #   +0x0C8: cave_shoot
    #   +0x104: cave_play
    #   +0x150: data tables
    OFF_TYPE = 0x000
    OFF_RATE = 0x024
    OFF_TPL = 0x050
    OFF_PARSER = 0x078
    OFF_SHOOT = 0x0C8
    OFF_PLAY = 0x104
    OFF_DATA = 0x150

    rate_ptrs_off = OFF_DATA
    tpl_ptrs_off = rate_ptrs_off + 32
    diff_tbl_off = tpl_ptrs_off + 32
    disp14_off = diff_tbl_off + 16
    rate_422_off = disp14_off + 64
    rate_lt_off = rate_422_off + len(scaled_rates[0])
    rate_proxy_off = rate_lt_off + len(scaled_rates[1])
    tpl_422_off = rate_proxy_off + len(scaled_rates[2])
    tpl_lt_off = tpl_422_off + TPL_BYTES
    tpl_proxy_off = tpl_lt_off + TPL_BYTES
    total_size = (tpl_proxy_off + TPL_BYTES + 15) & ~15
    assert total_size <= CAVE_PAGE_BYTES

    buf = bytearray(total_size)

    def put_insns(start_off: int, insns: list[int], next_off: int) -> None:
        end_off = start_off + len(insns) * 4
        assert end_off <= next_off, f"Section 0x{start_off:x} overflowed 0x{next_off:x} (end=0x{end_off:x})"
        for idx, word in enumerate(insns):
            struct.pack_into("<I", buf, start_off + idx * 4, word)

    # Helpers for 0x0A04D83FD0 / 0x0A04D83FD1
    g_lo = BSS_GRADE_VA & 0xFFFF
    g_mid = (BSS_GRADE_VA >> 16) & 0xFFFF
    g_hi = (BSS_GRADE_VA >> 32) & 0xFFFF
    s_lo = BSS_STASH_VA & 0xFFFF

    # 1) cave_type (+0x000): w9 = grade & 3; str w10, [x8, #0x10]; str w9, [x8, #0x18]; b 0x40d21fdc
    pc = cave_va + OFF_TYPE
    put_insns(OFF_TYPE, [
        enc_movz_x(9, g_lo, 0),
        enc_movk_x(9, g_mid, 16),
        enc_movk_x(9, g_hi, 32),
        enc_ldrb_imm(9, 9, 0),
        0x12000529,  # and w9, w9, #3
        enc_str_w_imm(10, 8, 0x10),
        enc_str_w_imm(9, 8, 0x18),
        enc_b(pc + 7 * 4, SITE_TYPE_RESUME),
    ], OFF_RATE)

    # 2) cave_rate (+0x024): w10 = grade & 3; x10 = rate_ptrs[x10]; mov w8, #0x18; b 0x40d219e4
    pc = cave_va + OFF_RATE
    put_insns(OFF_RATE, [
        enc_movz_x(10, g_lo, 0),
        enc_movk_x(10, g_mid, 16),
        enc_movk_x(10, g_hi, 32),
        enc_ldrb_imm(10, 10, 0),
        0x1200054A,  # and w10, w10, #3
        enc_adr(8, pc + 5 * 4, cave_va + rate_ptrs_off),
        enc_ldr_x_lsl3(10, 8, 10),
        enc_movz_w(8, 0x18, 0),
        enc_b(pc + 8 * 4, SITE_RATE_RESUME),
    ], OFF_TPL)

    # 3) cave_tpl (+0x050): w8 = grade & 3; x1 = tpl_ptrs[x8]; b 0x40cf0e3c
    pc = cave_va + OFF_TPL
    put_insns(OFF_TPL, [
        enc_movz_x(8, g_lo, 0),
        enc_movk_x(8, g_mid, 16),
        enc_movk_x(8, g_hi, 32),
        enc_ldrb_imm(8, 8, 0),
        0x12000508,  # and w8, w8, #3
        enc_adr(1, pc + 5 * 4, cave_va + tpl_ptrs_off),
        enc_ldr_x_lsl3(1, 1, 8),
        enc_b(pc + 7 * 4, SITE_TPL_RESUME),
    ], OFF_PARSER)

    # 4) cave_parser (+0x078): accept apch/apcn/apcs/apco, stash 0x80|grade in 0x0A04D83FD1
    pc = cave_va + OFF_PARSER
    reject_va = pc + 16 * 4
    put_insns(OFF_PARSER, [
        enc_movz_w(8, 0x6368, 0),
        enc_movk_w(8, 0x6170, 16),
        0x4B080009,                      # sub w9, w0, w8
        0x71002D3F,                      # cmp w9, #11
        enc_b_cond(pc + 4 * 4, reject_va, 8),
        enc_movz_w(10, 0x08C1, 0),
        0x1AC9254A,                      # lsr w10, w10, w9
        enc_tbz_w(pc + 7 * 4, 10, 0, reject_va),
        enc_adr(11, pc + 8 * 4, cave_va + diff_tbl_off),
        enc_ldrb_idx(10, 11, 9),
        0x3219014A,                      # orr w10, w10, #0x80
        enc_movz_x(11, s_lo, 0),
        enc_movk_x(11, g_mid, 16),
        enc_movk_x(11, g_hi, 32),
        enc_strb_imm(10, 11, 0),
        enc_b(pc + 15 * 4, SITE_PARSER_ACCEPT),
        enc_b(pc + 16 * 4, SITE_PARSER_REJECT),
    ], OFF_SHOOT)

    # 5) cave_shoot (+0x0C8): leaf BL from 0x4050301c
    pc = cave_va + OFF_SHOOT
    shoot_done_va = pc + 12 * 4
    put_insns(OFF_SHOOT, [
        enc_ldr_x_imm(1, 9, 8),
        enc_ldr_w_imm(10, 9, 0),
        0x7100115F,                      # cmp w10, #4
        enc_b_cond(pc + 3 * 4, shoot_done_va, 1),
        enc_movz_x(10, g_lo, 0),
        enc_movk_x(10, g_mid, 16),
        enc_movk_x(10, g_hi, 32),
        enc_ldrb_imm(10, 10, 0),
        0x1200054A,                      # and w10, w10, #3
        enc_cbz_w(pc + 9 * 4, 10, shoot_done_va),
        enc_adr(11, pc + 10 * 4, cave_va + disp14_off),
        enc_add_x_lsl4(1, 11, 10),
        0xD65F03C0,                      # ret
    ], OFF_PLAY)

    # 6) cave_play (+0x104): fill 14B stack buffer [sp, #0x118] -> b 0x4065a0ac
    pc = cave_va + OFF_PLAY
    have_grade_va = pc + 6 * 4
    put_insns(OFF_PLAY, [
        enc_movz_x(10, s_lo, 0),        # 0: x10 = 0x0A04D83FD1 (stash)
        enc_movk_x(10, g_mid, 16),      # 1
        enc_movk_x(10, g_hi, 32),       # 2
        enc_ldrb_imm(9, 10, 0),         # 3: w9 = *stash
        enc_tbnz_w(pc + 4 * 4, 9, 7, have_grade_va),  # 4: tbnz w9, #7, have_grade
        0x385FF149,                      # 5: ldurb w9, [x10, #-1] (active_grade)
        0x12000529,                      # 6: have_grade: and w9, w9, #3
        enc_adr(11, pc + 7 * 4, cave_va + disp14_off),  # 7
        enc_add_x_lsl4(10, 11, 9),      # 8: x10 = &display_14[w9]
        enc_ldr_x_imm(12, 10, 0),       # 9
        enc_str_x_imm(12, 31, 0x118),   # 10: str x12, [sp, #0x118]
        enc_ldr_w_imm(12, 10, 8),       # 11
        enc_str_w_imm(12, 31, 0x120),   # 12: str w12, [sp, #0x120]
        enc_ldrh_imm(12, 10, 12),       # 13
        enc_strh_imm(12, 31, 0x124),    # 14: strh w12, [sp, #0x124]
        enc_b(pc + 15 * 4, SITE_PLAY_RESUME),  # 15: b 0x4065a0ac
    ], OFF_DATA)

    # Data sections:
    struct.pack_into(
        "<4Q",
        buf,
        rate_ptrs_off,
        STOCK_RATE_TABLE_VA,
        cave_va + rate_422_off,
        cave_va + rate_lt_off,
        cave_va + rate_proxy_off,
    )
    struct.pack_into(
        "<4Q",
        buf,
        tpl_ptrs_off,
        STOCK_TPL_VA,
        cave_va + tpl_422_off,
        cave_va + tpl_lt_off,
        cave_va + tpl_proxy_off,
    )
    buf[diff_tbl_off : diff_tbl_off + len(GRADE_BY_DIFF)] = GRADE_BY_DIFF
    for idx, dname in enumerate(DISPLAY_NAMES):
        assert len(dname) <= 13
        slot = disp14_off + idx * 16
        buf[slot : slot + len(dname)] = dname

    buf[rate_422_off : rate_422_off + len(scaled_rates[0])] = scaled_rates[0]
    buf[rate_lt_off : rate_lt_off + len(scaled_rates[1])] = scaled_rates[1]
    buf[rate_proxy_off : rate_proxy_off + len(scaled_rates[2])] = scaled_rates[2]

    buf[tpl_422_off : tpl_422_off + TPL_BYTES] = stsd_tpls[0]
    buf[tpl_lt_off : tpl_lt_off + TPL_BYTES] = stsd_tpls[1]
    buf[tpl_proxy_off : tpl_proxy_off + TPL_BYTES] = stsd_tpls[2]

    # Capstone self-verification of every emitted instruction!
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for sec_name, s_off, e_off in (
        ("cave_type", OFF_TYPE, OFF_TYPE + 8 * 4),
        ("cave_rate", OFF_RATE, OFF_RATE + 9 * 4),
        ("cave_tpl", OFF_TPL, OFF_TPL + 8 * 4),
        ("cave_parser", OFF_PARSER, OFF_PARSER + 17 * 4),
        ("cave_shoot", OFF_SHOOT, OFF_SHOOT + 13 * 4),
        ("cave_play", OFF_PLAY, OFF_PLAY + 16 * 4),
    ):
        dis = list(md.disasm(bytes(buf[s_off:e_off]), cave_va + s_off))
        assert len(dis) == (e_off - s_off) // 4, f"Capstone failed in {sec_name}"

    offsets = {
        "type": OFF_TYPE,
        "rate": OFF_RATE,
        "tpl": OFF_TPL,
        "parser": OFF_PARSER,
        "shoot": OFF_SHOOT,
        "play": OFF_PLAY,
        "disp14": disp14_off,
        "rate_422": rate_422_off,
        "rate_lt": rate_lt_off,
        "rate_proxy": rate_proxy_off,
        "tpl_422": tpl_422_off,
        "tpl_lt": tpl_lt_off,
        "tpl_proxy": tpl_proxy_off,
    }
    return bytes(buf), offsets


def verify_eg(eg_path: Path) -> bytes:
    eg = eg_path.read_bytes()
    checks = (
        ("PRORES_TYPE", SITE_TYPE, EXP_TYPE),
        ("PRORES_RATE", SITE_RATE, EXP_RATE),
        ("PRORES_TPL", SITE_TPL, EXP_TPL),
        ("PRORES_PARSER", SITE_PARSER, EXP_PARSER),
        ("PRORES_SHOOT", SITE_SHOOT, EXP_SHOOT),
        ("PRORES_PLAY", SITE_PLAY, EXP_PLAY),
    )
    for name, va, exp in checks:
        got = struct.unpack_from("<I", eg, va - BASE)[0]
        if got != exp:
            raise AssertionError(f"{eg_path.name} {name} @ 0x{va:08X}: got 0x{got:08X} != 0x{exp:08X}")
    if any(eg[CAVE_VA - BASE : CAVE_VA - BASE + CAVE_PAGE_BYTES]):
        raise AssertionError(f"{eg_path.name} cave 0x{CAVE_VA:08X} page is non-zero!")
    return eg


def build_hooks(offs: dict[str, int], cave_va: int = CAVE_VA) -> list[tuple[str, int, int, int]]:
    return [
        ("PRORES_PARSER", SITE_PARSER, EXP_PARSER, enc_b(SITE_PARSER, cave_va + offs["parser"])),
        ("PRORES_PLAY",   SITE_PLAY,   EXP_PLAY,   enc_b(SITE_PLAY,   cave_va + offs["play"])),
        ("PRORES_SHOOT",  SITE_SHOOT,  EXP_SHOOT,  enc_bl(SITE_SHOOT, cave_va + offs["shoot"])),
        ("PRORES_TPL",    SITE_TPL,    EXP_TPL,    enc_b(SITE_TPL,    cave_va + offs["tpl"])),
        ("PRORES_RATE",   SITE_RATE,   EXP_RATE,   enc_b(SITE_RATE,   cave_va + offs["rate"])),
        ("PRORES_TYPE",   SITE_TYPE,   EXP_TYPE,   enc_b(SITE_TYPE,   cave_va + offs["type"])),
    ]


def main() -> None:
    eg = verify_eg(EG_STOCK)
    if EG_PRORES422.exists():
        verify_eg(EG_PRORES422)

    cave_bytes, offs = build_cave(eg, CAVE_VA)
    hooks = build_hooks(offs, CAVE_VA)
    _baked_bytes, baked_offs = build_cave(eg, BAKED_CAVE_VA)
    baked_hooks = build_hooks(baked_offs, BAKED_CAVE_VA)

    icache_bytes = (offs["disp14"] + 63) & ~63

    lines = [
        "/* Auto-generated by generate_payload.py — DO NOT EDIT MANUALLY. */",
        "#ifndef ZF_PRORES_PAYLOAD_H",
        "#define ZF_PRORES_PAYLOAD_H",
        "#include <stdint.h>",
        "",
        f"#define ZF_PRORES_CAVE_VA        UINT64_C(0x{CAVE_VA:08x})",
        f"#define ZF_PRORES_BAKED_CAVE_VA  UINT64_C(0x{BAKED_CAVE_VA:08x})",
        f"#define ZF_PRORES_PAYLOAD_BYTES  {len(cave_bytes)}u",
        "#define ZF_PRORES_CAVE_PAGES     1u",
        f"#define ZF_PRORES_ICACHE_BYTES   {icache_bytes}u",
        f"#define ZF_PRORES_HOOK_COUNT     {len(hooks)}u",
        f"#define ZF_PRORES_GRADE_ADDR     UINT64_C(0x{BSS_GRADE_VA:010x})",
        f"#define ZF_PRORES_STASH_ADDR     UINT64_C(0x{BSS_STASH_VA:010x})",
        f"#define ZF_PRORES_OFF_DISP14     {offs['disp14']}u",
        f"#define ZF_PRORES_OFF_RATE_422   {offs['rate_422']}u",
        f"#define ZF_PRORES_OFF_RATE_LT    {offs['rate_lt']}u",
        f"#define ZF_PRORES_OFF_RATE_PROXY {offs['rate_proxy']}u",
        f"#define ZF_PRORES_OFF_TPL_422    {offs['tpl_422']}u",
        f"#define ZF_PRORES_OFF_TPL_LT     {offs['tpl_lt']}u",
        f"#define ZF_PRORES_OFF_TPL_PROXY  {offs['tpl_proxy']}u",
        "",
        "static const uint64_t zf_prores_hook_vas[ZF_PRORES_HOOK_COUNT] = {",
    ]
    for name, va, _, _ in hooks:
        lines.append(f"    UINT64_C(0x{va:08x}), /* {name} */")
    lines.append("};\n\nstatic const uint32_t zf_prores_hook_orig[ZF_PRORES_HOOK_COUNT] = {")
    for name, _, old_w, _ in hooks:
        lines.append(f"    UINT32_C(0x{old_w:08x}), /* {name} */")
    lines.append("};\n\nstatic const uint32_t zf_prores_hook_new[ZF_PRORES_HOOK_COUNT] = {")
    for name, _, _, new_w in hooks:
        lines.append(f"    UINT32_C(0x{new_w:08x}), /* {name} */")
    lines.append("};\n\nstatic const uint32_t zf_prores_hook_baked[ZF_PRORES_HOOK_COUNT] = {")
    for name, _, _, baked_w in baked_hooks:
        lines.append(f"    UINT32_C(0x{baked_w:08x}), /* {name} */")
    lines.append("};\n\nstatic const uint8_t zf_prores_payload[ZF_PRORES_PAYLOAD_BYTES] = {")
    for i in range(0, len(cave_bytes), 16):
        chunk = ", ".join(f"0x{b:02x}u" for b in cave_bytes[i : i + 16])
        lines.append(f"    {chunk},")
    lines.append("};\n\n#endif\n")

    out_h = MOD_DIR / "zf_prores_payload.h"
    out_h.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_h} ({len(cave_bytes)} B @ 0x{CAVE_VA:08X}, icache={icache_bytes} B)")


if __name__ == "__main__":
    main()
