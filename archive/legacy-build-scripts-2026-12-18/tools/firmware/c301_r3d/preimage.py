"""Addresses and checked preimages for the Dec 8 C3.01 phase-1 video EG.

The base is the reviewed phase-1 video EG (N-RAW + Log3G10 + ProRes).  Every
site below is checked against the exact bytes before a build so a different
firmware image can never be patched silently.
"""
from __future__ import annotations

import binascii
import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

EG_SIZE = 79_144_343
EG_SHA256 = "6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e"
EG_BASE = 0x40160000
DATA_VMA_LO = 0x0A02808000
DATA_FILE_OFF = 0x04777000
CAVE_VA = 0x40196400
CAVE_END = 0x40197C00
# Donor-transplant extension (asset-apply-r1 proof, re-asserted in
# validate): in the pinned phase-1 base the whole span
# 0x40196400..0x401A0000 is zero and no catalog descriptor points into it.
# The combined donor+ft16 cave uses this span, capped here.
EXT_CAVE_END = 0x401A0000
PNG_TABLE_VA = 0x4311B9B0
PNG_TABLE_COUNT = 0x18FC

# ---------------------------------------------------------------------------
# Encoder / pool hooks (already present in the phase-1-gated groundwork)
# ---------------------------------------------------------------------------
BPP_TABLE = 0x0A02AECA70

# ---------------------------------------------------------------------------
# Video file type page (page id 0x10D) and its stock tables
# ---------------------------------------------------------------------------
# The page descriptor is 0x50 bytes; +0x40 is the layout/help record, so the
# descriptor start is 0x10 below the layout pointer the earlier groundwork
# used as "FT_PAGE".
FT_PAGE = 0x0A028C3760                      # descriptor + 0x40 (layout record)
FT_DESC = 0x0A028C3770                      # real descriptor start
FT_DESC_FLAGS = 0x80001008
OLD_AUX = 0x439E26C0
OLD_ROWS = 0x439E2968
OLD_EVENTS = 0x439E2B20
OLD_ROW_COUNT = 10
ROW_BYTES = 44
AUX_BYTES = 68
EVENT_TABLE_BYTES = 0x240

NRAW_ROW = OLD_ROWS
NRAW_STSD = 0x429B2AE0
STSD_BYTES = 0x56
NRAW_LABEL_POOL = 0x401F0000
LABEL_POOL_SLOTS = 9
LABEL_NRAW_SLOT = 6
LANGUAGES = 29

# Parent row->file-type map, its two users and their lookup counts.
PARENT_MAP = 0x42A1E054
PARENT_MAP_ENTRIES = 10
MAP_SITES = (0x40577250, 0x40577ABC)
MAP_ADDRESS_OFFSETS = (0x40577250, 0x40577ABC)  # see build.MAP_WORDS
MAP_COUNT_SITES = (0x4057726C, 0x40577AD0)

# Per-file-type tables (6 entries followed by two zero slots each).
FT_ROW_TABLE = 0x42A1F9B0          # ft -> row item id
FT_SIZE_TABLE = 0x42A1F9D0         # ft -> size property id
FT_RATE_TABLE = 0x42A1F9F0         # ft -> rate property id
FT_FALLBACK_TABLE = 0x42A1FA10     # ft -> fallback frame-size row
FT_MINUS2_TABLE = 0x42A1F990       # ft-2 -> fallback row

# ---------------------------------------------------------------------------
# Parent summary badge (ft -> PNG icon number) and its only consumer
# ---------------------------------------------------------------------------
# 0x4057CFA4 is the summary renderer: w21 = 0x06000E07, w0 = prop_get(w21),
# w8 = w0 - 1.  0x4057CFAC is `cmp w8, #5` and 0x4057CFB0 is `b.hi`, so only
# ft1..ft6 index the table.  0x4057CFCC is `mov w1, #0x128d`, the H.265 8-bit
# badge, and is what ft7 currently falls through to.  The table has the usual
# two spare slots after the six live entries (0x42A1FA68 / 0x42A1FA6C).
FT_ICON_TABLE = 0x42A1FA50
FT_ICON_BOUND = 0x4057CFAC         # cmp w8, #5 -> admits ft7 as `cmp w8, #6`
FT_ICON_SLOT = FT_ICON_TABLE + 24  # first spare slot, ft7
FT_ICON_FALLBACK = 0x4057CFCC      # mov w1, #0x128d
FT_ICON_ENTRIES = (0x128C,         # ft1 H.264 8-bit
                   0x128D,         # ft2 H.265 8-bit
                   0x128E,         # ft3 H.265 10-bit
                   0x128F,         # ft4 ProRes 422
                   0x1644,         # ft5 ProRes RAW
                   0x1645)         # ft6 N-RAW

# The two icon-number accessors clamp the number to the runtime table count,
# so a new badge number has to be served before the clamp.  Both sites and
# the resume PCs match the checked stills-lane hooks.
ICON_IDX_SITE = 0x40338A1C         # x0 = &number, x1 = out descriptor
ICON_IDX_NEXT = 0x40338A20
ICON_VAL_SITE = 0x40338AEC         # w0 = number, x1 = &bytes, x2 = &png ptr
ICON_VAL_NEXT = 0x40338AF0

# File-type enum definition: {id 0x06000E07, 0, count, 0, value list, ...}
FT_ENUM_COUNT = 0x0A0294FCF8

# Text resolver: the phase-1 EG already trampolines this site to its ProRes
# label hook.  The R3D stub chains to that target for every other TID.
TEXT_HOOK = 0x40338EE8
TEXT_FALLBACK = 0x401E7EBC
FT_WRITE_GATE = 0x410B02F8                  # cmp w21,#6 in the ft property writer

# ---------------------------------------------------------------------------
# Audit R-2: ft -> property-set table 0x42A02F80 and its four lookup sites
# ---------------------------------------------------------------------------
# Each site materialises the stock table with movz/movk at offsets
# 0/+4/+8/+16 (the word at +12 is an unrelated preserved instruction),
# loads count 6 into w1 at the count site, then calls the key search
# 0x403F53A0 with w6=0 (default index 0 = ft1 record when the key is
# absent).  Sites: A 0x404E4FEC (x20), B 0x404E7564 (x22, values helper),
# C 0x404E7600 (x21, ids helper), D 0x404E7680 (x20, i-menu builder).
FT16_TABLE = 0x42A02F80
FT16_STOCK_ENTRIES = (
    (1, 0x07000E02, 0x07000E04, 0x06000E06),
    (4, 0x07000E47, 0x07000E48, 0x06000E06),
    (5, 0x05000E54, 0x05000E56, 0x06000E06),
    (6, 0x05000E53, 0x05000E55, 0x05000E58),
    (3, 0x07000E45, 0x07000E46, 0x06000E06),
    (2, 0x07000E43, 0x07000E44, 0x06000E06),
)
# (materialise_site, rd, count_site, preserved_word_at_site+12)
FT16_LOOKUP_SITES = (
    (0x404E4FEC, 20, 0x404E5000, 0x2A0003F3),  # mov w19, w0
    (0x404E7570, 22, 0x404E7590, 0x2A0303E8),  # mov w8, w3
    (0x404E760C, 21, 0x404E762C, 0x2A0303E8),  # mov w8, w3
    (0x404E7694, 20, 0x404E76A8, 0x2A0003F3),  # mov w19, w0
)
FT16_COUNT_STOCK = 0x321F07E1  # mov w1, #6 (orr encoding)
FT16_DEFAULT_SITE_WORDS = 0x2A1F03E6  # mov w6, wzr (unchanged at all sites)
# Builder D list-selection words (post-fix the cmp at 0x404E76DC is
# replaced by a branch to the cave stub; the b.ne at +4 becomes dead).
FT16_PICKER_CMP5_SITE = 0x404E76D4
FT16_PICKER_CMP5_WORD = 0x7100167F  # cmp w19, #5
FT16_PICKER_BEQ_WORD = 0x540001E0   # b.eq 0x404E7714
FT16_PICKER_CMP6_SITE = 0x404E76DC
FT16_PICKER_CMP6_WORD = 0x71001A7F  # cmp w19, #6
FT16_PICKER_BNE_WORD = 0x54000261   # b.ne 0x404E772C (dead after fix)
FT16_PICKER_NRAW_VA = 0x404E76E4
FT16_PICKER_GENERIC_VA = 0x404E772C


@dataclass(frozen=True)
class Window:
    va: int
    data: bytes


def file_offset(va: int) -> int:
    if DATA_VMA_LO <= va < DATA_VMA_LO + (EG_SIZE - DATA_FILE_OFF):
        return DATA_FILE_OFF + (va - DATA_VMA_LO)
    return va - EG_BASE


def read(va: int, size: int, image: bytes) -> bytes:
    offset = file_offset(va)
    if offset < 0 or offset + size > len(image) - 2:
        raise ValueError(f"{va:#x}+{size} outside EG payload")
    return image[offset:offset + size]


def u32(va: int, image: bytes) -> int:
    return struct.unpack("<I", read(va, 4, image))[0]


def b(va: int, dst: int) -> bytes:
    delta = dst - va
    if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
        raise ValueError(f"branch out of range {va:#x}->{dst:#x}")
    return struct.pack("<I", 0x14000000 | ((delta >> 2) & 0x03FFFFFF))


def movz_x(rd: int, imm: int, hw: int = 0) -> int:
    return 0xD2800000 | (hw << 21) | ((imm & 0xFFFF) << 5) | rd


def movk_x(rd: int, imm: int, hw: int) -> int:
    return 0xF2800000 | (hw << 21) | ((imm & 0xFFFF) << 5) | rd


def movz_w(rd: int, imm: int, hw: int = 0) -> int:
    return 0x52800000 | (hw << 21) | ((imm & 0xFFFF) << 5) | rd


def movk_w(rd: int, imm: int, hw: int) -> int:
    return 0x72800000 | (hw << 21) | ((imm & 0xFFFF) << 5) | rd


def load_address(rd: int, va: int) -> bytes:
    """movz/movk sequence that materialises a 64-bit address."""
    return struct.pack(
        "<4I",
        movz_x(rd, va & 0xFFFF),
        movk_x(rd, (va >> 16) & 0xFFFF, 1),
        movk_x(rd, (va >> 32) & 0xFFFF, 2),
        movk_x(rd, (va >> 48) & 0xFFFF, 3),
    )


# ---------------------------------------------------------------------------
# Checked windows
# ---------------------------------------------------------------------------
BPP = Window(0x40E51D0C, bytes.fromhex("3f190071 a1010054 096d43b9"))
ALIGN = Window(0x4101926C, bytes.fromhex("1f190071 6b018a9a 1f150071 48018b9a"))

# Bounds that must accept file type 7.  Each preimage is the exact stock word.
CMP_2 = 0x7100091F
CMP_3 = 0x71000D1F
CMP_1 = 0x7100051F
CMP_5 = 0x7100151F
CMP_6 = 0x7100191F
CMP_4 = 0x7100111F
BOUND_WINDOWS = (
    Window(0x410262B4, struct.pack("<I", CMP_2)),   # plan class: ft 5,6 -> +7
    Window(0x401E81EC, struct.pack("<I", CMP_1)),   # sensor selector: ft 5,6 -> +7
    Window(0x405768E8, struct.pack("<I", CMP_5)),   # ft -> row id
    Window(0x4057A1E0, struct.pack("<I", CMP_5)),   # ft -> size property
    Window(0x4057A224, struct.pack("<I", CMP_5)),   # ft -> rate property
    Window(0x4057A37C, struct.pack("<I", CMP_5)),   # ft -> fallback size row
    Window(0x4057613C, struct.pack("<I", CMP_4)),   # ft-2 -> fallback row
)

MAP_COUNT_WINDOW = (Window(MAP_COUNT_SITES[0], bytes.fromhex("41018052")),
                    Window(MAP_COUNT_SITES[1], bytes.fromhex("41018052")))
TEXT_WINDOW = Window(TEXT_HOOK, bytes.fromhex("f5bbfa17"))  # b 0x401e7ebc

# Parent summary badge table and the two ft7-relevant instructions around it.
ICON_TABLE_WINDOW = Window(FT_ICON_TABLE, struct.pack("<8I", *FT_ICON_ENTRIES, 0, 0))
ICON_BOUND_WINDOW = Window(FT_ICON_BOUND, bytes.fromhex("1f150071 e8000054"))
ICON_FALLBACK_WINDOW = Window(FT_ICON_FALLBACK, bytes.fromhex("a1518252"))
# Icon-number accessors: `mov x9,#0x2678; ldr w8,[x0]; movk x9,#0x282,lsl16`
# and `mov x8,#0x2678; movk x8,#0x282,lsl16; movk x8,#0xa,lsl32; movk 0`.
ICON_IDX_WINDOW = Window(ICON_IDX_SITE, bytes.fromhex("09cf84d2080040b94950a0f2"))
ICON_VAL_WINDOW = Window(ICON_VAL_SITE,
                         bytes.fromhex("08cf84d24850a0f24801c0f20800e0f2"))

WINDOWS = (
    Window(0x40E51D04, bytes.fromhex("685645f9 097143b9")),
    BPP,
    Window(0x40E51D44, bytes.fromhex("e8070032 02000014 e8031f32")),
    Window(0x41019258, bytes.fromhex("89825df8 ea230032 687243b9 ebbf8052 290140f9")),
    ALIGN,
    Window(BPP_TABLE, struct.pack("<9I", 10, 20, 30, 40, 50, 60, 70, 15, 25)),
    Window(NRAW_STSD + 4, b"NRAW"),
    Window(FT_DESC, struct.pack("<QQQQ", FT_DESC_FLAGS, OLD_AUX, OLD_ROWS, OLD_EVENTS)),
    Window(FT_DESC + 0x20, struct.pack("<H", OLD_ROW_COUNT)),
    Window(FT_ENUM_COUNT, struct.pack("<I", 7)),
    Window(FT_WRITE_GATE, bytes.fromhex("bf1a0071")),
    TEXT_WINDOW,
    ICON_TABLE_WINDOW,
    ICON_BOUND_WINDOW,
    ICON_FALLBACK_WINDOW,
    ICON_IDX_WINDOW,
    ICON_VAL_WINDOW,
)


def validate(base: bytes) -> None:
    if len(base) != EG_SIZE or hashlib.sha256(base).hexdigest() != EG_SHA256:
        raise ValueError("expected the exact phase-1 video EG with SHA-256 " + EG_SHA256)
    if binascii.crc_hqx(base, 0):
        raise ValueError("phase-1 EG CRC residue is nonzero")
    for window in WINDOWS:
        if read(window.va, len(window.data), base) != window.data:
            raise ValueError(f"phase-1 preimage differs at {window.va:#x}")
    for window in BOUND_WINDOWS:
        if read(window.va, len(window.data), base) != window.data:
            raise ValueError(f"file-type bound preimage differs at {window.va:#x}")
    for window in MAP_COUNT_WINDOW:
        if read(window.va, len(window.data), base) != window.data:
            raise ValueError(f"map lookup count differs at {window.va:#x}")
    # Parent map: ten {row id, ft} entries.
    entries = struct.unpack("<20I", read(PARENT_MAP, 80, base))
    if entries != (0x2FFF, 6, 0x3000, 5, 0x3034, 4, 0x3035, 3,
                   0x3036, 2, 0x3037, 1, 0x2F72, 4, 0x2F73, 3,
                   0x2F74, 2, 0x2F75, 1):
        raise ValueError("parent row->ft map differs")
    # Per-ft tables: six entries then two zero slots.
    for va in (FT_ROW_TABLE, FT_SIZE_TABLE, FT_RATE_TABLE, FT_FALLBACK_TABLE):
        spare = struct.unpack("<2I", read(va + 24, 8, base))
        if spare != (0, 0):
            raise ValueError(f"spare slot at {va:#x} is occupied")
    if any(read(CAVE_VA, CAVE_END - CAVE_VA, base)):
        raise ValueError(f"proposed cave at {CAVE_VA:#x} is occupied")
    # Extended donor cave proof (asset-apply-r1): the whole span to
    # EXT_CAVE_END is zero in the base and no stock catalog descriptor
    # points into it.
    if any(read(CAVE_VA, EXT_CAVE_END - CAVE_VA, base)):
        raise ValueError("extended cave span is not all zero in the base")
    for icon_id in range(PNG_TABLE_COUNT):
        _kind, length, _z1, _z2, ptr = struct.unpack(
            "<IIIIQ", read(PNG_TABLE_VA + 24 * icon_id, 24, base))
        if ptr < EXT_CAVE_END and CAVE_VA < ptr + length:
            raise ValueError(
                f"catalog descriptor {icon_id:#x} points into extended cave")
    # R-2 ft16 table and lookup-site preimages (exact stock words).
    flat = [v for entry in FT16_STOCK_ENTRIES for v in entry]
    if list(struct.unpack("<24I", read(FT16_TABLE, 96, base))) != flat:
        raise ValueError("stock ft16 table at 0x42A02F80 differs")
    stock_words = struct.unpack("<4I", load_address(20, FT16_TABLE))
    for site, rd, count_site, preserved in FT16_LOOKUP_SITES:
        words = struct.unpack("<4I", load_address(rd, FT16_TABLE))
        # load_address words are identical here except rd in movz/movk low
        # bits; the low 5 bits are rd, the rest must match the site words.
        for off, word in zip((0, 4, 8, 16), words):
            if u32(site + off, base) != word:
                raise ValueError(f"ft16 materialisation differs at {site + off:#x}")
        if u32(site + 12, base) != preserved:
            raise ValueError(f"ft16 preserved word differs at {site + 12:#x}")
        if u32(count_site, base) != FT16_COUNT_STOCK:
            raise ValueError(f"ft16 lookup count differs at {count_site:#x}")
    del stock_words
    if u32(FT16_PICKER_CMP5_SITE, base) != FT16_PICKER_CMP5_WORD:
        raise ValueError("ft16 picker cmp #5 differs")
    if u32(FT16_PICKER_CMP5_SITE + 4, base) != FT16_PICKER_BEQ_WORD:
        raise ValueError("ft16 picker b.eq differs")
    if u32(FT16_PICKER_CMP6_SITE, base) != FT16_PICKER_CMP6_WORD:
        raise ValueError("ft16 picker cmp #6 differs")
    if u32(FT16_PICKER_CMP6_SITE + 4, base) != FT16_PICKER_BNE_WORD:
        raise ValueError("ft16 picker b.ne differs")


def load_base(path: Path) -> bytes:
    base = path.read_bytes()
    validate(base)
    return base
