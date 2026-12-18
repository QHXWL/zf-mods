"""imenu.py: T2d i-menu rows for N-RAW 6K 16:9 (ft6) and ProRes RAW 4K OG (ft5), hidden without a module (group "imenu").

Spec: research/T2d-imenu.md / T2d-imenu.json (design, before-values) -- ported from tools/t2d/proto.py. 0 slots, 0 cells.
  IMX            72 B in the RW .data tail of the ft6 banner rows: u32 count array [6] (copy of XIP 0x42A04780), step descriptors ft6/ft5
  6 count stubs  120 B XIP at 0x401FFF34 (`movz/movk/movk xN -> IMX.arr[ft-1]; ldr wN,[xN]; ret`, only wN touched)
  12 immediates  `mov wN,#k` -> `bl stub`; cycler array base (3 words); 2 item step-descriptor pointers
  rows           XIP mode/greyout/badge rows + .data banner/tile-icon/DISP rows past the stock counts (dormant: reached only
                 through the counts, which hold the stock values 9 / 6 until a module raises IMX.arr / the .data counts)
Every before-value is asserted against the image being built (bytes are the stock/zero values, or the ROM instruction).
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools")]
from fwlib import PatchError   # noqa: E402

GROUP = "imenu"
DD = 0x9BDF31000                      # .data VMA - LMA
RET = 0xD65F03C0

STUB_VA, STUB_END = 0x401FFF34, 0x40200000      # vetted free block after the pinned RAWQ blob (204 B), 120 B used
BANNER6 = 0xA0288D530                            # ft6 banner rows, 19 x 24 B; rows 16..18 are dormant (max count is 12)
IMX = BANNER6 + 16 * 24                          # 0xA0288D6B0 .. 0xA0288D6F8 (72 B)
ARR, DESC6, DESC5 = IMX, IMX + 0x18, IMX + 0x28
CNT_ARR_XIP = 0x42A04780
CNT_ARR_ROM = (8, 12, 12, 9, 6, 9)                # FW-W4 P1: ft 4 back to the stock 9 (tiers 9->5 reverted by group GP1)


def U(*v):
    return struct.pack("<%dI" % len(v), *v)


def Q(*v):
    return struct.pack("<%dQ" % len(v), *v)


def H(*v):
    return struct.pack("<%dH" % len(v), *v)


def lma(va):
    return va - DD if va >= 0xA00000000 else va


def movz(rd, imm, sh):
    return 0xD2800000 | ((sh // 16) << 21) | (imm << 5) | rd


def movk(rd, imm, sh):
    return 0xF2800000 | ((sh // 16) << 21) | (imm << 5) | rd


def ldr_w(rt, rn, off):
    return 0xB9400000 | ((off // 4) << 10) | (rn << 5) | rt


def bl(frm, to):
    return 0x94000000 | (((to - frm) >> 2) & 0x3FFFFFF)


def _rd(img, va, n):
    return img.cur(lma(va), n)


def stub_layout():
    """{(ft, reg): (va, words)} in image order (ft6 w8,w1,w9 then ft5 w8,w1,w9), 20 B each."""
    out, va = {}, STUB_VA
    for ft in (6, 5):
        for reg in (8, 1, 9):
            a = ARR + 4 * (ft - 1)
            words = [movz(reg, a & 0xFFFF, 0), movk(reg, (a >> 16) & 0xFFFF, 16), movk(reg, (a >> 32) & 0xFFFF, 32),
                     ldr_w(reg, reg, 0), RET]
            out[(ft, reg)] = (va, words)
            va += 4 * len(words)
    assert va - STUB_VA == 120 and va <= STUB_END
    return out


def patch_list(img):
    """[(id, va, after, before, desc)] built against `img` (before-values for the dormant data are read, then asserted zero
    by the callers' expectation below)."""
    P = []

    def add(pid, va, after, desc, before=None):
        if before is None:
            before = bytes(len(after))
        P.append((pid, va, bytes(after), bytes(before), desc))

    # ---- IMX (RW .data) ----
    arr = [struct.unpack("<I", img.cur(CNT_ARR_XIP + 4 * i, 4))[0] for i in range(6)]
    if tuple(arr) != CNT_ARR_ROM:
        raise PatchError(f"imenu: count array {CNT_ARR_XIP:#x} = {arr}, expected {list(CNT_ARR_ROM)}")
    d6 = struct.unpack("<QQ", img.cur(0x438020C0, 16))
    d5 = struct.unpack("<QQ", img.cur(0x43802168, 16))
    if d6 != (0x438020D0, 9) or d5 != (0x43802178, 6):
        raise PatchError(f"imenu: step descriptors {d6} {d5}")
    add("IMX-ARR", ARR, U(*arr), "RAM copy of the per-ft count array 0x42A04780 [ft-1] (ROM defaults)")
    add("IMX-D6", DESC6, Q(*d6), "RAM copy of ft6 step descriptor 0x438020C0 {pairs 0x438020D0, count 9}")
    add("IMX-D5", DESC5, Q(*d5), "RAM copy of ft5 step descriptor 0x43802168 {pairs 0x43802178, count 6}")

    # ---- count stubs ----
    st = stub_layout()
    add("STUBS", STUB_VA, b"".join(U(*w) for _, w in st.values()),
        "6 count stubs cnt_w{8,1,9}_ft{6,5}: wN := IMX.arr[ft-1]; touch only wN (+x30 by the bl)")

    # ---- the 12 count immediates -> bl stub ----
    IMM = {"LK1": (0x404E782C, 0x404E77E0, 8), "LK2": (0x404EB8CC, 0x404EB880, 8), "MAT": (0x404EF26C, 0x404EF220, 8),
           "CYC": (0x404EF024, 0x404EEFDC, 1), "BDG": (0x404E4FAC, 0x404E4F70, 1), "STR": (0x404659C8, 0x40465984, 9)}
    for name, (v6, v5, reg) in IMM.items():
        for ft, va, n in ((6, v6, 9), (5, v5, 6)):
            add(f"IM-{name}-ft{ft}", va, U(bl(va, st[(ft, reg)][0])), f"mov w{reg},#{n} -> bl cnt_w{reg}_ft{ft}",
                before=U(0x52800000 | (n << 5) | reg))

    # ---- cycler wrap modulus: count-array base 0x42A04780 -> IMX.arr (4th word movk #0,lsl48 unchanged) ----
    old = (movz(8, CNT_ARR_XIP & 0xFFFF, 0), movk(8, CNT_ARR_XIP >> 16, 16), movk(8, 0, 32))
    new = (movz(8, ARR & 0xFFFF, 0), movk(8, (ARR >> 16) & 0xFFFF, 16), movk(8, (ARR >> 32) & 0xFFFF, 32))
    for i, va in enumerate((0x404EF10C, 0x404EF110, 0x404EF114)):
        add(f"ARR-{i}", va, U(new[i]), "cycler count-array base 0x42A04780 -> IMX.arr", before=U(old[i]))

    # ---- item step-descriptor pointers -> RAM copies ----
    add("ITEM-173", 0x437FFAE8, Q(DESC6), "frame-size item ft6 (id 173) +8 step desc -> IMX.D6", before=Q(0x438020C0))
    add("ITEM-174", 0x437FFB20, Q(DESC5), "frame-size item ft5 (id 174) +8 step desc -> IMX.D5", before=Q(0x43802168))

    # ---- XIP rows (dormant beyond the counts) ----
    def mrow(size, rate, q, pos, code):
        return U(size, rate, 0, q, pos, code)

    add("T6-MODE-H", 0x42A07A44 + 24 * 9, mrow(6, 6, 1, 9, 0x47) + mrow(6, 7, 1, 10, 0x49) + mrow(6, 8, 1, 11, 0x4B),
        "ft6 High rows 9..11 = N-RAW 6K 16:9 30/25/24 (stock rows 2..4 values, pos 9..11)")
    add("T6-MODE-N", 0x42A07C0C + 24 * 9, mrow(6, 6, 0, 9, 0x48) + mrow(6, 7, 0, 10, 0x4A) + mrow(6, 8, 0, 11, 0x4C),
        "ft6 Normal rows 9..11")
    add("T6-GREY", 0x437FD7A4 + 4 * 9, U(0x98, 0x99, 0x9A), "ft6 greyout rows 9..11 = stock ids of (6,6..8) (cond 0x29 FX-on-DX)")
    add("T6-BDG-H", 0x42A07F9C + 8 * 9, U(9, 0x47, 10, 0x49, 11, 0x4B), "ft6 High badge map pos 9..11")
    add("T6-BDG-N", 0x42A08034 + 8 * 9, U(9, 0x48, 10, 0x4A, 11, 0x4C), "ft6 Normal badge map pos 9..11")
    add("T5-MODE", 0x42A07DD4 + 24 * 6, mrow(3, 6, 0, 6, 0x13) + mrow(3, 7, 0, 7, 0x15) + mrow(3, 8, 0, 8, 0x17),
        "ft5 rows 6..8 = ProRes RAW 4K 3:2 OG 30/25/24 (size 3, Normal OG codes)")
    add("T5-GREY", 0x437FD77C + 4 * 6, U(0xA4, 0xA5, 0xA6), "ft5 greyout rows 6..8 = FX ids of ft5 (cond 0x29)")
    add("T5-BDG", 0x42A07F4C + 8 * 6, U(6, 0x12, 7, 0x14, 8, 0x16), "ft5 badge map pos 6..8 (High OG codes)")

    # ---- .data rows (dormant beyond the counts) ----
    def brow(i, tid):
        return U(i, 2, tid, 0, 0, 0)

    def irow(i, icon):
        return U(i, 1, icon, 0, 0, 0)

    add("D6-BANNER", BANNER6 + 24 * 9, brow(9, 0x6016) + brow(10, 0x6017) + brow(11, 0x6018),
        "ft6 banner rows 9..11 (labels served by slot ui.text)")
    add("D6-TICON-H", 0xA0288DF48 + 24 * 9, irow(9, 0x15F1) + irow(10, 0x15EF) + irow(11, 0x15EB),
        "ft6 tile icons High rows 9..11 (6K 16:9 art slots, HOOKS-PLAN 4.6)")
    add("D6-TICON-N", 0xA0288E110 + 24 * 9, irow(9, 0x16CF) + irow(10, 0x16CD) + irow(11, 0x15ED), "ft6 tile icons Normal rows 9..11")
    add("D6-DISP-IH", 0xA028B8758 + 2 * 9, H(0x15F1, 0x15EF, 0x15EB), "ft6 DISP icons High [9..11]")
    add("D6-DISP-IN", 0xA028B877E + 2 * 9, H(0x16CF, 0x16CD, 0x15ED), "ft6 DISP icons Normal [9..11]")
    add("D6-DISP-L", 0xA028B87A4 + 4 * 9, U(0x6016, 0x6017, 0x6018), "ft6 DISP labels [9..11]")
    add("D5-BANNER", 0xA0288E4D8 + 24 * 6, brow(6, 0x600C) + brow(7, 0x600D) + brow(8, 0x600E), "ft5 banner rows 6..8 (OG labels 0x600C..E)")
    add("D5-TICON", 0xA0288E7F8 + 24 * 6, irow(6, 0x1619) + irow(7, 0x16D3) + irow(8, 0x16D1),
        "ft5 tile icons rows 6..8 (4K OG Normal art, R4 4.1)")
    add("D5-DISP-I", 0xA028B871C + 2 * 6, H(0x1619, 0x16D3, 0x16D1), "ft5 DISP icons [6..8]")
    add("D5-DISP-L", 0xA028B8730 + 4 * 6, U(0x600C, 0x600D, 0x600E), "ft5 DISP labels [6..8]")
    return P


def apply_imenu(img, L=None) -> dict:
    P = patch_list(img)
    assert len(P) == 39, len(P)
    for pid, va, after, before, desc in P:
        have = _rd(img, va, len(after))
        if have != before:
            raise PatchError(f"[imenu/{pid}] {va:#x}: image has {have.hex()}, T2d expects {before.hex()}")
        off = lma(va) - img.base_va
        owned = [(off + i) in img.owner for i in range(len(after))]
        if all(owned):                       # the six ft6 count immediates were widened 6 -> 9 by OG FIX3 (IM-*): amend
            img.amend(GROUP, pid, lma(va), after, before, desc)
        elif not any(owned):
            img.patch(GROUP, pid, lma(va), after, before, desc)
        else:
            raise PatchError(f"[imenu/{pid}] {va:#x}: bytes partly owned by an earlier group")
    return {"imx_arr": ARR, "imx_d6": DESC6, "imx_d5": DESC5, "imenu_stubs": STUB_VA}
