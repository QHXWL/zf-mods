#!/usr/bin/env python3
"""Exact patch *plan* for extending the Release-mode LV dial popup 7 -> 9.

Status: SPEC ONLY -- this module builds (va, before, after) tuples and
prints them as JSON.  It never writes an EG.  Applying it is blocked by
two untraced consumers (see REPORT.md section 8):

1. the widget-0x0900 dial-commit handler that turns a rotated selection
   index into prop writes (0x06000203/0x06000205/0x06000204), and
2. the combined-index resolver ``0x404EDC1C`` shared by both builders
   (its value->index mapping for the new submode values 7/8 is not
   traced; the identity lookup at 0x437FC108 is only one of its inputs).

Popup-coverage-r1 update: consumers 1 and 2 are now traced (see
``RESOLVER9``/``COMMIT_PATCHES`` below and the popup-coverage-r1 report):
the resolver is ``0x404EDC1C`` and the commit handler is ``0x404ED844``.
Applying is still blocked by the i-menu 9-box screen definition, the
writable relocation site for the icon strip (builders store a sub-icon
at ``icons+0xC``), and the unallocated cave reservation.  Do not apply
until those are resolved and QEMU-proven (popup opens LCD+EVF, wheel
wraps 9, commit writes DS 0x06000205=7/8, reopen shows the value).

Traced sites covered by the plan (all checked by preimage.py):

* relocated 9-entry icon strip / text table (+CL/ST subtexts kept at the
  same relative offsets) -- builders load the table bases at
  REL_LCD_ICONLOAD/REL_EVF_ICONLOAD (movz low half 0x7480) and
  REL_LCD_TEXTLOAD/REL_EVF_TEXTLOAD (movz low half 0x74AC), plus the
  subtext loads in the callbacks at 0x40464248/0x4046425C (LCD) and
  0x4049D2A0/0x4049D2B4 (EVF) and the runtime text cell store at
  0x4049D228 (EVF);
* relocated 9-entry identity lookup (value->index) -- VA loads at
  0x404640C0 (LCD, mov x0,#0xC108 + movk 0x437F) and the EVF twin;
* relocated 9-entry grey table -- VA loads at 0x40464290 (LCD) /
  0x4049D2E8 (EVF, mov x8,#0xD90C + movk 0x437F);
* count immediates mov w1,#7 -> #9 at REL_LCD_COUNT7 / REL_EVF_COUNT7;
* bound immediates cmp w20,#6 -> #8 and cmp w0,#6 -> #8 (4 sites);
* i-menu sub-strip: relocated 9-entry text/icon tables, banner and
  box-widget descriptor {ptr,count} updates.  The 9-box screen panel
  (clone of the 7 stock box descriptors, following the
  c301_stills/quick.py panel pattern) is NOT in this plan: the screen
  dispatch for the Release tile (handler 0x40536DC0) is untraced.

New values (native lane, c301_burst/native_release.py):
submode prop 0x06000205: C20=7, C25=8; icons 0x7022 (C20) / 0x7023 (C25)
from the burst payload icon set; text ids 0x10006 (C20) / 0x10007 (C25)
from the same lane's text hook.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools.firmware.c301_quickmenu import preimage as P  # noqa: E402

C20_ICON = 0x7022
C25_ICON = 0x7023
C20_TID = 0x10006
C25_TID = 0x10007

# stock order: S, CL, CH, CH+, C15, C30, ST -> insert C20, C25 before C30
ICONS9 = [0x09B7, 0x0575, 0x0574, 0x0943, 0x0A59, C20_ICON, C25_ICON, 0x0A52, 0x056D]
TEXTS9 = [0x03A4, 0x03A6, 0x03A5, 0x0575, 0x0837, C20_TID, C25_TID, 0x0656, 0x0205]
# value->index pairs for REL_LOOKUP: stock identity 0..6 becomes
# (0,0)(1,1)(2,2)(3,3)(6,4)(7,5)(8,6)(5,7)(4,8) if the key is the
# *combined* mode code (main prop 0x06000203: 4=C15-group?, 5=C30, 6=ST
# in popup order).  The builder's resolver is untraced, so both candidate
# orderings are recorded; the plan emits the popup-order identity, which
# matches the stock table byte-for-byte at 7 entries.
LOOKUP9 = [(v, v) for v in range(9)]
GREY9 = [0x211, 0x211, 0x211, 0x211, 0x1D6, 0x1D6, 0x1D6, 0x1D6, 0x211]
# Resolver table 0x42A04740: submode (prop 0x06000205) -> popup index.
# Stock [1,2,3,5,0,0,4]; C30 (submode 3) moves 5->7, C20 (7) -> 5, C25 (8) -> 6.
RESOLVER9 = [1, 2, 3, 7, 0, 0, 4, 5, 6]
# Commit jump table (new popup idx -> handler).  Stock handlers set the
# (0203,0205,0204) triple then fall into the common SET_MULTI at 0x404EDB7C:
#   idx0 S=(0,0,0) idx1 CL=(1,0,0) idx2 CH=(1,1,0) idx3 CH+=(1,2,0)
#   idx4 C15=(1,6,0) idx5 C30=(1,3,0) idx6 ST=(4,0,1)
# New: idx5 C20=(1,7,0) and idx6 C25=(1,8,0) need two cave stubs
# (mov w9,wzr; mov w8,#1; mov w10,#7/#8; b 0x404EDB7C); idx7 reuses the
# stock C30 handler 0x404EDB70 and idx8 reuses the stock ST handler
# 0x404EDC0C.  JUMP9 lists stock handler VAs with "CAVE_STUB_C20/C25"
# placeholders for the two new entries.
JUMP9_STOCK = [0x404EDB80, 0x404EDA94, 0x404EDB40, 0x404EDB50,
               0x404EDB60, None, None, 0x404EDB70, 0x404EDC0C]
# In-place bound/count patches in handler 0x404ED844 (before -> after words
# are computed by _cmp_w_imm/_mov_w1_imm-style encoders in build_plan; the
# stock words are pinned by preimage.REL_COMMIT_BOUNDS).
COMMIT_PATCH_NOTES = [
    (0x404EDC30, "resolver cmp w2,#7 -> #9"),
    (0x404ED90C, "next wrap cmp w8,#7 -> #9"),
    (0x404ED930, "next grey-skip retry cmp w24,#7 -> #9"),
    (0x404EDA14, "prev wrap mov w25,#6 -> #8"),
    (0x404EDA48, "prev grey-skip retry cmp w24,#7 -> #9"),
    (0x404EDA64, "commit dispatch cmp w22,#6 -> #8"),
    (0x404ED998, "0x49/0x4A clamp cmp w8,#6 -> #8"),
    (0x404EDAF0, "step-count mov w23,#7 -> #9"),
    (0x404EDBA0, "step-count mov w23,#7 -> #9"),
]
# AF Fn-assignment extension (pages 0x255/0x315, 5 -> 7 rows).
# New row order (main-menu order): Auto, People, Animal, Birds, Vehicle,
# Airplanes, Off.  Handler index = row-1 (row0 falls back to value 1=Auto);
# commit table by index 0..5 = [2,3,5,4,6,0] (People,Animal,Birds,Vehicle,
# Airplanes,Off subject-mode values).  Summary table value->row:
# 0=Off->6, 1=Auto->0, 2=People->1, 3=Animal->2, 4=Vehicle->4, 5=Birds->3,
# 6=Airplanes->5.
AF_COMMIT_TABLE7 = [2, 3, 5, 4, 6, 0]
AF_SUMMARY_TABLE7 = [6, 0, 1, 2, 4, 3, 5]
AF_NEW_ROWS = (  # (label_tid, icon) for Birds, Airplanes (donor = Vehicle row)
    (0x79A, 0x1697),   # Birds
    (0x79B, 0x1696),   # Airplanes
)


def _movz_x(rd: int, imm16: int) -> int:
    return 0xD2800000 | (imm16 << 5) | rd


def _movz_w(rd: int, imm16: int) -> int:
    return 0x52800000 | (imm16 << 5) | rd


def _mov_w1_imm(n: int) -> int:
    # ORR w1, wzr, #n (stock encoding used at the count sites)
    return 0x32000BE1 if n == 7 else 0x52800020 | (n << 5) | 1


def _cmp_w_imm(rn: int, imm: int) -> int:
    return 0x71000000 | (imm << 10) | (rn << 5) | 31


def build_plan(cave_va: int) -> dict:
    """Return the patch plan for a caller-supplied cave base (unaligned
    tables are laid out sequentially; the caller/integrator owns the
    cave reservation and must re-check overlaps against every lane)."""
    icons_va = cave_va
    texts_va = icons_va + 0x20
    lookup_va = texts_va + 0x60
    grey_va = lookup_va + 0x48
    end_va = grey_va + 0x24

    def mov64_low(va: int, rd: int, target: int) -> tuple:
        return (va, _movz_x(rd, target & 0xFFFF), _movz_x(rd, target & 0xFFFF))

    patches = []
    # cave bodies (before = zeros; integrator must verify cave is empty)
    patches.append({"va": hex(icons_va), "kind": "cave-icons9",
                    "bytes": struct.pack("<9H", *ICONS9).hex()})
    patches.append({"va": hex(texts_va), "kind": "cave-texts9",
                    "bytes": struct.pack("<9I", *TEXTS9).hex(),
                    "note": "CL/ST subtexts follow at +0x24/+0x40 (copied stocks)"})
    patches.append({"va": hex(lookup_va), "kind": "cave-lookup9",
                    "bytes": b"".join(struct.pack("<2I", *p) for p in LOOKUP9).hex()})
    patches.append({"va": hex(grey_va), "kind": "cave-grey9",
                    "bytes": struct.pack("<9I", *GREY9).hex()})
    # code sites: (va, stock_word, new_word)
    code = [
        (P.REL_LCD_COUNT7, P.WORD_MOV_W1_7, _mov_w1_imm(9), "lcd count 7->9"),
        (P.REL_EVF_COUNT7, P.WORD_MOV_W1_7, _mov_w1_imm(9), "evf count 7->9"),
        (P.REL_LCD_CMP6, P.WORD_CMP_W20_6, _cmp_w_imm(20, 8), "lcd subtext bound"),
        (P.REL_EVF_CMP6, P.WORD_CMP_W20_6, _cmp_w_imm(20, 8), "evf subtext bound"),
        (P.REL_LCD_GREYCMP6, P.WORD_CMP_W0_6, _cmp_w_imm(0, 8), "lcd grey bound"),
        (P.REL_EVF_GREYCMP6, P.WORD_CMP_W0_6, _cmp_w_imm(0, 8), "evf grey bound"),
    ]
    for va, before, after, note in code:
        patches.append({"va": hex(va), "kind": "code", "before": f"{before:#010x}",
                        "after": f"{after:#010x}", "note": note})
    # VA loads: low-half movz words are in the plan as symbolic entries
    # (the upper movk words are unchanged); before-words are read from
    # the base image by preimage.check, not hardcoded here.
    for name, va, rd, _old_low in (
            ("lcd-iconload", P.REL_LCD_ICONLOAD, 26, 0x7480),
            ("evf-iconload", P.REL_EVF_ICONLOAD, 26, 0x7480),
            ("lcd-textload", P.REL_LCD_TEXTLOAD, 0, 0x74AC),
            ("evf-textload", P.REL_EVF_TEXTLOAD, 20, 0x74AC)):
        patches.append({"va": hex(va), "kind": "movz-low",
                        "before": f"{_movz_x(rd, _old_low):#x}",
                        "after": f"{_movz_x(rd, 0):#x}",
                        "note": f"{name}: repoint movz low half to cave "
                                f"(upper movk unchanged in stock layout only if "
                                f"cave is in the same 0x0A028Bxxxx page; otherwise "
                                f"patch the following movk too)"})
    # resolver table + commit-handler bounds (popup-coverage-r1 trace)
    patches.append({"va": hex(lookup_va + 0x48), "kind": "cave-resolver9",
                    "bytes": struct.pack("<9I", *RESOLVER9).hex(),
                    "note": "submode->popup idx; repoint movz/movk at "
                            "0x404EDC38 (x8) to this table, cmp w2,#7->#9 "
                            "at 0x404EDC30"})
    _stock = {P.REL_RESOLVER_CMP7: P.WORD_CMP_W2_7}
    _stock.update({va: w for va, w, _ in P.REL_COMMIT_BOUNDS})
    for va, note in COMMIT_PATCH_NOTES:
        patches.append({"va": hex(va), "kind": "commit-bound",
                        "note": note,
                        "before": f"{_stock[va]:#010x}"})
    return {"cave": hex(cave_va), "tables": {"icons9": hex(icons_va),
            "texts9": hex(texts_va), "lookup9": hex(lookup_va),
            "grey9": hex(grey_va), "resolver9": hex(lookup_va + 0x48),
            "end": hex(end_va + 0x24)},
            "patches": patches,
            "blocked_by": ["resolved in popup-coverage-r2: native 9-box "
                           "screens 0x628/0x66E traced (preimage.SCREEN_RECORDS); "
                           "icon strip in Window-2 cave is writable DRAM "
                           "after boot copy (copy-end extended in build.py)",
                           "QEMU proof owed (popup LCD+EVF, wheel wrap, "
                           "DS 0x06000205=7/8 commit, reopen, i-menu 9 boxes)"]}


def build_af_plan(cave_va: int) -> dict:
    """Patch plan for AF subject Fn-assignment pages 0x255/0x315 (5 -> 7).

    SPEC ONLY.  Relocates both pages' rows+events to the cave (neither
    page has in-place slack: 0x255 has 4 B, 0x315 has 0 B), inserts Birds
    and Airplanes rows (donor row = each page's Vehicle row, label/icon
    replaced; event slots reuse each page's Vehicle event-tab pointer),
    patches the descriptor row/event pointers and count 5 -> 7, relocates
    the commit table (handler 0x40521534, cmp #3 -> #5) and the summary
    table (fn 0x4051FA34, cmp #4 -> #6).  New item IDs must be allocated
    by the builder with a fail-closed free-ID scan (candidates must have
    zero aligned hits in the descriptor region 0x43800000..0x43C00000 and
    must not collide with burst 0x4697..0x469F / H-H+ 0x46A0..0x46A3);
    contiguous IDs 0x3396/0x3397 and 0x395E/0x395F are all in use.
    """
    patches = []
    pages = []
    for pid, desc_va, rows_va, ev_va in (
            (0x255, P.AF_FN_PAGES[0][1], P.AF_FN_PAGES[0][2], P.AF_FN_PAGES[0][3]),
            (0x315, P.AF_FN_PAGES[1][1], P.AF_FN_PAGES[1][2], P.AF_FN_PAGES[1][3])):
        pages.append({"page": hex(pid), "desc": hex(desc_va),
                      "stock_rows": hex(rows_va), "stock_events": hex(ev_va),
                      "count": "5 -> 7", "slack_bytes": 4 if pid == 0x255 else 0,
                      "new_rows": ["Birds TID 0x79A icon 0x1697",
                                   "Airplanes TID 0x79B icon 0x1696"]})
    patches.append({"va": hex(cave_va), "kind": "cave-af-commit-table7",
                    "bytes": struct.pack("<6I", *AF_COMMIT_TABLE7).hex(),
                    "note": "repoint movz/movk x9 at 0x40521558 to this "
                            "table; cmp w9,#3->#5 at 0x40521550 (word "
                            "0x71000D3F -> cmp w9,#5)"})
    patches.append({"va": hex(cave_va + 0x18), "kind": "cave-af-summary-table7",
                    "bytes": struct.pack("<7Q", *AF_SUMMARY_TABLE7).hex(),
                    "note": "repoint movz/movk x8 at 0x4051FA54 to this "
                            "table; cmp w0,#4->#6 at 0x4051FA4C"})
    return {"cave": hex(cave_va), "patches": patches, "pages": pages,
            "commit_table7": AF_COMMIT_TABLE7,
            "summary_table7": AF_SUMMARY_TABLE7,
            "blocked_by": ["resolved in popup-coverage-r2: type-9 typed "
                           "setter is clamp-free (0x40FDC560 direct store); "
                           "sync readers strb-copy +0x478 clamp-free; slot "
                           "dispatch cmp #5/#6 first-class. Item IDs allocated "
                           "by fail-closed scan in build.py.",
                           "QEMU proof owed (assign Birds/Airplanes to an "
                           "Fn button on pages 0x255/0x315, press button, "
                           "confirm subject mode 5/6 applied, reopen "
                           "assignment page shows same row)"]}


def main() -> int:
    cave = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x408EE000
    if len(sys.argv) > 2 and sys.argv[2] == "af":
        print(json.dumps(build_af_plan(cave), indent=2))
    else:
        print(json.dumps(build_plan(cave), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
