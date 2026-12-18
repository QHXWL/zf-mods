"""Host-side contract for the intended ft7 recording path.

The recorder snapshots this information per clip once the native request
producer is available. These values are not native settings or writers.
"""
from __future__ import annotations

from dataclasses import dataclass

FT_NRAW = 6
FT_R3D = 7
# Fresh item id in the video-file-type namespace: absent from the stock EG as
# an aligned 32-bit value, so it cannot alias a stock row or map entry.
R3D_ROW_IID = 0x2FC7
R3D_LABEL_TID = 0x6020
R3D_HELP_TID = 0x6021
R3D_BPP_INDEX = 2
R3D_BPP_TIMES_TEN = 30
R3D_POOL_ALIGNMENT = 0x5FF

# Parent summary badge: the primary ft7 slot now carries the ZR 2.00 native
# donor icon number (see below).  The clean-room badge keeps its virtual
# number 0x7120 as a fallback-only accessor answer; it is disjoint from the
# stock catalogue (< 0x2000) and from the stills lane's 0x7110..0x7115 range.
R3D_ICON_NUMBER = 0x7120  # clean-room fallback only (not the ft7 slot value)
R3D_FALLBACK_ICON_NUMBER = R3D_ICON_NUMBER
R3D_BADGE_TEXT = "R3D"

# --- ZR 2.00 donor badge transplant (asset-apply-r1, adopted in-tree) ---
# ZR ft-summary table at 0x42C30AB0 = [0x1280,0x1281,0x1282,0x1283,0x1637,
# 0x1638,0x1B6D,0]; ZR ft1..ft6 PNGs byte-match Zf 0x128C..0x128F/0x1644/
# 0x1645, so only ft7 becomes donor.  Fill/outline are the ZR surfaces that
# accompany the ft7 badge in ZR contexts.
ZR_EG_SHA256 = "3816aedfb282d43a789621a7ace741ef3c2696ea318c35a29f2fdac214682978"
ZR_EG_SIZE = 89_067_221
ZR_PNG_TABLE = 0x43423BD0
ZR_EG_BASE = 0x40160000
DONOR_FT7_ID = 0x1B6D
DONOR_FILL_ID = 0x1B6B
DONOR_OUTLINE_ID = 0x1B6C
DONOR_FT7_SHA256 = "f4a089c91fb62edb906068ea19cdf838102cba8a6ffe26c29ae9cc708b01a235"
DONOR_FILL_SHA256 = "45a3175cd46ea1da14c7d303887bf65191eba99f7a709064d2550e32f5452d9a"
DONOR_OUTLINE_SHA256 = "af640ec1a0047173581717a5ca9166f5a49397b214061645e75749a70051556b"
DONOR_BADGES = (  # (id, sha256, (w,h)) for ft7/fill/outline
    (DONOR_FT7_ID, DONOR_FT7_SHA256, (72, 36)),
    (DONOR_FILL_ID, DONOR_FILL_SHA256, (64, 32)),
    (DONOR_OUTLINE_ID, DONOR_OUTLINE_SHA256, (68, 36)),
)
# Row labels: ZR tid 0x0A27.  ZR/Zf language order agrees for indices
# 0..25; at the tail ZR 26=Slovenian, 27=Bulgarian, 28=Croatian/Serbian-Latin
# while Zf 26=Bulgarian, 27=(Croatian-like "bitno" label), 28=Arabic.
# Mapping by language identity (asset-apply-r1): Zf 0..25 <- ZR 0..25
# (ZR index 10 Korean is the donor English fallback "R3D NE 12-bit(R3D)"),
# Zf26 <- ZR27, Zf27 <- ZR28, Zf28 Arabic <- lane-derived (no ZR Arabic).
ZR_R3D_TID = 0x0A27
ZR_TEXT_OFFS_VA = 0x434C5EF0
ZR_TEXT_STRS_VA = 0x43C820F0
ZR_LANG_FOR_ZF = tuple(list(range(26)) + [27, 28, None])  # len 29, Zf-indexed

# --- Audit R-2: ft -> {size, rate, third} property table at 0x42A02F80 ---
# Stock has six 16-byte entries keyed by ft; the i-menu/picker lookup
# (0x403F53A0, caller w6=0 default index 0) therefore resolved ft7 to
# entry 0 = ft1/H.264 {0x07000E02, 0x07000E04, 0x06000E06}.  The fix
# relocates a checked 7-entry copy into the cave and gives ft7 its own
# record reusing the N-RAW (ft6) property ids - picker routing only, it
# does not wire a writer (see WRITER_GAP below).  The stock table has no
# spare slot (the next table at 0x42A02FE0 is live), so in-place extension
# is impossible.
FT16_STOCK_TABLE = 0x42A02F80
FT16_STOCK_ENTRIES = (
    (1, 0x07000E02, 0x07000E04, 0x06000E06),  # ft1 H.264
    (4, 0x07000E47, 0x07000E48, 0x06000E06),  # ft4 ProRes 422
    (5, 0x05000E54, 0x05000E56, 0x06000E06),  # ft5 ProRes RAW
    (6, 0x05000E53, 0x05000E55, 0x05000E58),  # ft6 N-RAW
    (3, 0x07000E45, 0x07000E46, 0x06000E06),  # ft3 H.265 10-bit
    (2, 0x07000E43, 0x07000E44, 0x06000E06),  # ft2 H.265 8-bit
)
FT16_FT7_ENTRY = (7, 0x05000E53, 0x05000E55, 0x05000E58)
FT16_ENTRIES = FT16_STOCK_ENTRIES + (FT16_FT7_ENTRY,)
FT16_FT1_RECORD = FT16_STOCK_ENTRIES[0][1:]
FT16_FT7_RECORD = FT16_FT7_ENTRY[1:]


def ft16_lookup(ft, entries=FT16_ENTRIES, default_index=0):
    """Simulate the 0x403F53A0 key search (w6 default index 0)."""
    for index, entry in enumerate(entries):
        if entry[0] == ft:
            return index, entry
    return default_index, entries[default_index]


# Frame-size/i-menu builder 0x404E7680 list selection after the third-prop
# prop_get: ft5 -> 0x42A0773C x0x0A; ft6 (and, after the fix, ft7) -> the
# N-RAW lists 0x42A076A4/0x42A0760C x0x13 (chosen by third-prop == 1);
# everything else -> generic 0x42A073EC x0x44.
FT16_PICKER_FT5_LIST = 0x42A0773C
FT16_PICKER_NRAW_LISTS = (0x42A076A4, 0x42A0760C)
FT16_PICKER_GENERIC_LIST = 0x42A073EC


def ft16_picker_list(ft):
    """Return (name, va_or_tuple, count) for builder 0x404E7680 post-fix."""
    if ft == 5:
        return ("ft5", FT16_PICKER_FT5_LIST, 0x0A)
    if ft in (6, 7):
        return ("nraw", FT16_PICKER_NRAW_LISTS, 0x13)
    return ("generic", FT16_PICKER_GENERIC_LIST, 0x44)


# --- Audit R-1: writer-path gap (unchanged in this stage; R3D disabled) ---
# Selecting ft7 still cannot produce an NR3D/.R3D recording.  ZR is the
# only Nikon R3D NE reference: Z8 C3.12 (eg2070_031200.bi) contains zero
# "NR3D" and no "R3D" DCF token - do not cite Z8 for R3D.
Z8_R3D_REFERENCE_NOTE = (
    "Z8 C3.12 has zero NR3D and no R3D DCF token; ZR C2.00 is the only "
    "R3D reference. Do not cite Z8 for R3D.")
WRITER_GAP = {
    "codec_slot_3_rejected_at": 0x40D1ACBC,  # cmp chain 0..2, slot3 -> error
    "writer_kind_at": 0x40D1AF54,  # accepts [sp+0x58] 0/1, codec slot < 3
    "container_create_at": 0x40CF5178,  # kinds 0..2 only
    "recorder_start_at": 0x40D244A4,  # request +0x80 container <= 1
    "dcf_getter_at": 0x4087C6E4,  # kinds 0..12, NEV at 0x43F615A8
    "ft_to_codec_producer_at": 0x40EDF148,  # no ft==7 case; not patched
    "note": ("No codec slot 3, writer kind 3, container kind 3, NR3D stsd "
             "writer, DCF kind 13 'R3D', PTP 0x00310C03/0xB202 or NCTG "
             "0x27/0x1020 wiring exists in this image. The cave NR3D "
             "template and 'R3D' extension blobs (r2 VAs 0x40196628 / "
             "0x4019667E; relocated in this cave layout) are staged dead "
             "data (unreferenced by any writer). R3D remains disabled as a "
             "recorder; do not claim recording."),
}

# Row flags: visible, selectable, no tone sub-selector (ZR R3D row value).
R3D_ROW_FLAGS = 0x20101001
R3D_ROW_HELP = ("R3D NE 12-bit (R3D): Nikon file type 7, carried on the N-RAW "
                "path with NR3D sample entries and .R3D files. Recording, "
                "gain lock and EI are not yet verified on this camera.")

# Zf Sv uses 0xc0 units per EV, with ISO 3.125 at Sv 0.
SV_ISO800 = 0x600
SV_ISO6400 = 0x840
LOG3G10_SLOT = 1
RWG_PICTURE_CONTROL = 0x8003


@dataclass(frozen=True)
class Route:
    request_format: int
    request_container: int
    writer_kind: int
    fourcc: str
    extension: str
    dcf_kind: int
    mtp_file_type: int
    mtp_object_format: int
    playback_codec: int


NRAW_ROUTE = Route(2, 1, 2, "NRAW", "NEV", 6, 0x00020C02, 0xB201, 4)
# DCF kind 13 is the append-only Zf plan. Writer and reader kinds follow ZR.
R3D_ROUTE = Route(3, 2, 3, "NR3D", "R3D", 13, 0x00310C03, 0xB202, 5)
ROUTES = {FT_NRAW: NRAW_ROUTE, FT_R3D: R3D_ROUTE}


@dataclass(frozen=True)
class Exposure:
    base_iso: int
    analog_sv: int
    ei_iso: int


def exposure(base_iso: int, ei_iso: int) -> Exposure:
    """Describe the requested base lock and independent display/metadata EI."""
    base_sv = {800: SV_ISO800, 6400: SV_ISO6400}.get(base_iso)
    if base_sv is None:
        raise ValueError("R3D base ISO must be 800 or 6400")
    if not base_iso // 4 <= ei_iso <= base_iso * 4:
        raise ValueError(f"EI {ei_iso} is outside the ISO {base_iso} base range")
    return Exposure(base_iso, base_sv, ei_iso)


def nctg(file_type: int, *, r3d_exposure: Exposure | None = None) -> dict[int, int]:
    """Describe the supported 12-bit RAW NCTG fields."""
    if file_type == FT_NRAW and r3d_exposure is None:
        return {0x21: 0x31, 0x24: 1, 0x26: 2, 0x27: 1}
    if file_type == FT_R3D and r3d_exposure is not None:
        return {0x21: 0x41, 0x24: 1, 0x26: 4, 0x27: 3, 0x1020: r3d_exposure.base_iso}
    raise ValueError("NCTG requires ft6 or ft7 with a captured base/EI")
