"""Exact preimages for the two supported badge bases.

File offset: XIP ``va - 0x40160000``; RAM ``.data`` VMA 0x0A02808000 maps to
file offset 0x04777000 + (va - 0x0A02808000).  CRC-16/XMODEM residue over the
whole EG (tail included) must be zero.
"""
from __future__ import annotations

import binascii
import hashlib
import struct

from . import model as M

BASES = {M.E4C9_SHA256: "e4c9", M.R10_SHA256: "r10"}
DATA_VMA_LO = 0x0A02808000
DATA_FILE_OFF = 0x04777000


def file_offset(va: int) -> int:
    if DATA_VMA_LO <= va < DATA_VMA_LO + (M.EG_SIZE - DATA_FILE_OFF):
        return DATA_FILE_OFF + (va - DATA_VMA_LO)
    return va - M.EG_BASE


def read(va: int, size: int, image: bytes) -> bytes:
    off = file_offset(va)
    if off < 0 or off + size > len(image):
        raise ValueError(f"{va:#x}+{size} outside EG")
    return image[off:off + size]


def u32(va: int, image: bytes) -> int:
    return struct.unpack("<I", read(va, 4, image))[0]


def descriptor(image: bytes, icon_id: int, table: int = M.PNG_TABLE):
    va = table + 24 * icon_id
    kind, length, z1, z2, ptr = struct.unpack(
        "<IIIIQ", read(va, 24, image))
    return {"va": va, "kind": kind, "len": length, "z1": z1, "z2": z2, "ptr": ptr}


def png_of(image: bytes, icon_id: int, table: int = M.PNG_TABLE) -> bytes:
    d = descriptor(image, icon_id, table)
    # Stock catalog uses kind 0x100 for most PNGs and kind 0 for a few
    # 1-bit palette badges (e.g. 0x10F0); both carry a complete PNG.
    if d["kind"] not in (0, 0x100) or d["z1"] or d["z2"] or not (0 < d["len"] < 100_000):
        raise ValueError(f"bad descriptor {icon_id:#x}: {d}")
    return read(d["ptr"], d["len"], image)


def identify(image: bytes) -> str:
    if len(image) != M.EG_SIZE:
        raise ValueError(f"EG size {len(image)} != {M.EG_SIZE}")
    sha = hashlib.sha256(image).hexdigest()
    mode = BASES.get(sha)
    if mode is None:
        raise ValueError(f"unsupported base sha256 {sha}")
    if binascii.crc_hqx(image, 0) != 0:
        raise ValueError("base CRC residue nonzero")
    return mode


def _branch_target(va: int, image: bytes) -> int:
    word = u32(va, image)
    if (word & 0xFC000000) != 0x14000000:
        raise ValueError(f"no B at {va:#x}: {word:#x}")
    imm = word & 0x03FFFFFF
    if imm & 0x02000000:
        imm -= 0x04000000
    return va + (imm << 2)


def check_ft_summary(image: bytes) -> None:
    got = tuple(u32(M.FT_ICON_TABLE + 4 * i, image) for i in range(8))
    if got != M.FT_ICON_ENTRIES + (0, 0):
        raise ValueError(f"ft icon table differs: {[hex(x) for x in got]}")
    if u32(M.FT_SUB_VA, image) != 0x51000408:
        raise ValueError("ft-1 sub differs")
    if u32(M.FT_BOUND_VA, image) != 0x7100151F:  # cmp w8,#5
        raise ValueError("ft summary bound differs (ft7 must stay falling through)")
    if u32(M.FT_FALLBACK_VA, image) != 0x528251A1:  # mov w1,#0x128D
        raise ValueError("ft summary fallback differs")
    if u32(M.FT_ENUM_COUNT if hasattr(M, "FT_ENUM_COUNT") else 0x0A0294FCF8, image) != 7:
        raise ValueError("ft enum count differs (7 must stay, ft7 unadmitted)")


def check_log_stock(image: bytes) -> None:
    """e4c9 preimage: stock N-LOG descriptors + zero PNG cave."""
    for icon_id, (length, ptr, sha) in M.LOG_STOCK.items():
        d = descriptor(image, icon_id)
        if (d["kind"], d["len"], d["z1"], d["z2"], d["ptr"]) != (0x100, length, 0, 0, ptr):
            raise ValueError(f"stock Log descriptor {icon_id:#x} differs: {d}")
        if hashlib.sha256(png_of(image, icon_id)).hexdigest() != sha:
            raise ValueError(f"stock Log PNG {icon_id:#x} hash differs")
    cave = read(M.LOG_CAVE_VA, M.LOG_CAVE_END - M.LOG_CAVE_VA, image)
    if any(cave):
        raise ValueError("Log PNG cave 0x401EE000..0x401F0000 is not zero")
    check_ft_summary(image)


def check_log_installed(image: bytes, zr_fill: bytes, zr_outline: bytes) -> None:
    """r10 preimage: ZR PNGs already installed at the stock ids."""
    expect = {M.LOG_FILL_ID: (M.LOG_CAVE_VA, zr_fill),
              M.LOG_OUTLINE_ID: None}
    outline_va = M.LOG_CAVE_VA + ((len(zr_fill) + 15) & ~15)
    expect[M.LOG_OUTLINE_ID] = (outline_va, zr_outline)
    for icon_id, (ptr, png) in expect.items():
        d = descriptor(image, icon_id)
        if (d["kind"], d["len"], d["z1"], d["z2"], d["ptr"]) != (0x100, len(png), 0, 0, ptr):
            raise ValueError(f"installed Log descriptor {icon_id:#x} differs: {d} want ptr {ptr:#x} len {len(png)}")
        if png_of(image, icon_id) != png:
            raise ValueError(f"installed Log PNG {icon_id:#x} differs from ZR donor")
    check_ft_summary(image)


def check_r10_badges(image: bytes) -> dict:
    """r10 preimage: quality remapper, pair tables, lists, copy endpoint."""
    info = {}
    for site, want in M.BADGE_HOOKS.items():
        got = _branch_target(site, image)
        if got != want:
            raise ValueError(f"badge hook {site:#x} -> {got:#x}, want {want:#x}")
    # Pair tables: u32 words (plain | starred<<16), zero-terminated.
    for name, pairs in (("praw_quality_pairs", M.PRAW_PAIRS),
                        ("pr422_quality_pairs", M.PR422_PAIRS)):
        va = M.PAIR_TABLE_VA[name]
        words = [u32(va + 4 * i, image) for i in range(len(pairs) + 1)]
        want = [p | (s << 16) for p, s in pairs] + [0]
        if words != want:
            raise ValueError(f"{name} table differs at {va:#x}")
        info[name] = va
    # praw i-Menu plain codes (badge_praw_imenu alternate table).
    va = M.PRAW_IMENU_PLAIN_VA
    got = tuple(u32(va + 4 * i, image) for i in range(12))
    if got != (0, 0x56, 1, 0x58, 2, 0x5A, 3, 0x64, 4, 0x66, 5, 0x68):
        raise ValueError("praw_imenu_plain table differs")
    # FS-menu widget->icon pairs.
    for name, want in (
        ("praw_fs_menu_pairs", [(0x3020, 0x1630), (0x3021, 0x162E), (0x3022, 0x162C),
                                (0x3023, 0x163C), (0x3024, 0x163A), (0x3025, 0x1638)]),
        ("pr422_fs_menu_pairs", [(0x2F7B, 0x1347), (0x2F7C, 0x1346), (0x2F7D, 0x10F4),
                                 (0x2F7E, 0x10F2), (0x2F7F, 0x10F0), (0x2F80, 0x114E),
                                 (0x2F81, 0x114C), (0x2F82, 0x0CEB), (0x2F83, 0x0CE9)]),
    ):
        va = M.FS_MENU_TABLE_VA[name]
        got = [(u32(va + 8 * i, image), u32(va + 8 * i + 4, image))
               for i in range(len(want))]
        if got != want:
            raise ValueError(f"{name} differs")
    # N-RAW popup lists (+8 icon field of each 24-byte record).
    for base_va, want, label in ((M.NRAW_STAR_LIST_VA, M.NRAW_STARRED, "starred"),
                                 (M.NRAW_PLAIN_LIST_VA, M.NRAW_PLAIN, "plain")):
        got = tuple(u32(base_va + 24 * i + 8, image) for i in range(6))
        if got != want:
            raise ValueError(f"N-RAW {label} list at {base_va:#x} differs: {got}")
    if u32(M.COPY_END_VA, image) != 0xD28E0008:  # mov x8,#0x7000 -> end 0x408D7000
        raise ValueError("Window-2 copy endpoint differs")
    return info
