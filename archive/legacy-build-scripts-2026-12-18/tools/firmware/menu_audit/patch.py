#!/usr/bin/env python3
"""Apply the only catalog extension the stock Zf structures make safe.

The quick Release-mode list (page ``0x1B0``) has seven rows.  Rows 4 and 5 are
the stock ``Disabled`` placeholders (item IDs ``0x3514`` / ``0x32C0``, label
``0x0404``).  The full Release-mode page ``0x86`` carries the wired C20/C25
rows (item IDs ``0x469E`` / ``0x469F``, labels ``0x10006`` / ``0x10007``,
icons ``0x7020`` / ``0x7021``) and their event tabs.

This tool copies those two rows and their event tabs into the two placeholder
slots.  The row count stays seven, every surviving item ID is unchanged, and
the C20/C25 IDs are the lane's existing IDs.  It is therefore a catalog-slot
replacement, not a menu-model change.

It deliberately does **not** add My Menu Add Items entries: every Add Items
page is filtered by a fixed host-page bucket, and none of the new child rows
live on a bucket page.  See ``docs/MENU-WIRING-AUDIT-2026-12-08.md``.

The tool fails closed on any moved preimage, absent C20/C25 donor, non-zero CRC
residue, or an existing output directory.
"""
from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools.firmware.menu_audit import catalog  # noqa: E402

QUICK_ROWS = 0x4388136C
QUICK_EVENTS = 0x438814A0
QUICK_COUNT = 7

# ---------------------------------------------------------------------------
# Tone Mode row restoration (``--tone`` mode, v2/composite lineage)
#
# The per-format Log stage (c301_log) replaces the *contents* of the global
# Tone page (registry page 0x10E, descriptor 0xA028C37C0, rows 0x439E2D4C,
# 9 rows) at enter time via the page handler-vector entry at 0x0A028ECAC8
# (stock 0x40577304 -> c301log_enter_hook 0x4019AEC0).  Nothing in that stage
# exposes the page from the Video Recording menu (page 0x101): the stock
# managed row at index 11 (item 0x3028) carries the hidden-template label
# 0x0404 and an event tab whose page fields are all the 0x6C6 sentinel, so a
# catalog rebuilt from static records drops it (the final-composite QEMU
# 36-row scan).  This mode restores that existing stock row in place:
# label 0x0646 ("Tone mode") and a parent-pattern event tab opening page
# 0x10E (pagefield 0x10D).
#
# Visibility gate (traced on the composite, r23): the Video Recording menu
# refresh at 0x4057CDCC finds row 0x3028, reads prop 0x04000E57 (effective
# tone), computes w1 = (value == 1) at 0x4057CDF8 (word 0x1A9F17E1) and
# calls the row-state setter 0x4051C5A8 -> 0x4051C4AC.  w1=1 selects the
# warm enabled widget template (icon 0x125C, pair at 0x42A2EA60); w1=0
# selects the grey disabled template (icon 0x125E, pair at 0x42A2EA50).
# With the effective tone in SDR(0)/Log(2) states the row is drawn greyed
# and is not selectable, so QEMU OCR/scans see no Tone row on any file
# type.  The minimal checked override replaces the single ``cset w1,eq``
# at 0x4057CDF8 with ``mov w1,#1`` (0x52800021), forcing the enabled
# template for every file type that has a Tone page.  The prop itself,
# the tone values and all other rows' gates are untouched.  Bases that
# already carry the label/tab restoration (composite successors) are
# accepted by verify_tone so the override can be applied on top.
#
# Soft-key binding (proved, stock-intact on the merged root): the QA
# dispatch tables map item 0x7B -> screen 0x646 (LV Photo A 0x42A03658
# idx37, EVF/Info B 0x42A03A08 idx37 -> screen 0x68C) and Info-A item 0x29
# -> screen 0x646 (0x42A03DB8 idx37).  The builder fails closed unless all
# three entries and the Tone enter-hook vector are exactly as checked.
# ---------------------------------------------------------------------------
REGISTRY_START = 0x449C8500
REGISTRY_FIRST = 2
VIDEO_MENU_PAGE = 0x101
VIDEO_MENU_ROWS = 0x439E0688
VIDEO_MENU_EVENTS = 0x439E0E18
VIDEO_MENU_COUNT = 44
TONE_ROW_INDEX = 11
TONE_ITEM = 0x3028
TONE_LABEL_STOCK = 0x0404
TONE_LABEL = 0x0646
TONE_HELP_STOCK = 0x0404
TONE_ICON_STOCK = 0x133B
# Donor fields cloned from the stock photo Tone Mode parent row
# (page 0x1B idx8, item 0x2CA5: label 0x0646, help/w2 0xFFFF,
# f10 0x10104D, icon 0x0000).  The stock video row carries the hidden
# toggle-class template (help/w2 0x0404, f10 0x20901005, icon 0x133B);
# the list builder enumerates only parent-class records, so the row was
# dropped even with label/tab restored (r23/r24/r25 QEMU).  Full donor
# clone except item id and tab target page.
TONE_HELP = 0xFFFF
TONE_W2_STOCK = 0x0404
TONE_W2 = 0xFFFF
TONE_F10_STOCK = 0x20901005
TONE_F10 = 0x10104D
TONE_ICON = 0x0000
TONE_TAB = 0x43A06C28
TONE_TAB_STOCK = (0x4051C630, 0x6C6, 0x403BAAA4, 0x6C6, 0x4057C7A4, 0x6C6)
# Tab slot keys/getter (event codes 0x2AF/0x2B4/0x2D7 on stock parents;
# stock toggle row carries 0x2C6/getter 0x403BAB94/0xAC).  Framework
# dispatch matches the incoming event code against slot keys and calls
# the slot getter as a gate; donor-cloning keys+getter is required for
# OK/RIGHT to enter the tone page.
TONE_TAB_KEY2_STOCK = 0x2C6
TONE_TAB_KEY2 = 0x2B4
TONE_TAB_GETTER2_STOCK = 0x403BAB94
TONE_TAB_GETTER2 = 0x0
TONE_TAB_KEY3_STOCK = 0xAC
TONE_TAB_KEY3 = 0x2D7
# Slots 7-10 (tab+0xE0..): stock toggle tab carries keys 2C7/2C9/2D7/295
# with the toggle lookup handler in slot9, hijacking RIGHT (key 0x2D7
# matches slot9 first) and leaving OK's slot (key 0x2C8) absent.  Donor
# parent pattern (all stock parents + photo Tone parent):
#   slot7  {0x2C6, 0x403BAAA4, 0x403BAB94, 0x6C6}
#   slot8  {0x2C7, 0x403BAABC, 0x403BAB94, 0x6C6}
#   slot9  {0x2C8, 0x403BAAD8, 0x403BAB94, TONE_PAGEFIELD}
#   slot10 {0x2C9, 0x403BAAD4, 0x403BAB94, 0x6C7}
TONE_TAB_SLOTS7_10_STOCK = (
    (0x2C7, 0x403BAABC, 0x403BAB94, 0x6C6),
    (0x2C9, 0x403BAAD4, 0x403BAB94, 0x6C7),
    (0x2D7, 0x4051C630, 0x0, 0x6C6),
    (0x295, 0x4057C7A4, 0x0, 0x6C6),
)
TONE_TAB_SLOTS7_10 = (
    (0x2C6, 0x403BAAA4, 0x403BAB94, 0x6C6),
    (0x2C7, 0x403BAABC, 0x403BAB94, 0x6C6),
    (0x2C8, 0x403BAAD8, 0x403BAB94, 0x10D),
    (0x2C9, 0x403BAAD4, 0x403BAB94, 0x6C7),
)
PARENT_HANDLER = 0x403BAAD8
TONE_PAGE = 0x10E
TONE_PAGEFIELD = 0x10D
TONE_DESC = 0x0A028C37C0
TONE_ROWS_VA = 0x439E2D4C
TONE_VECTOR = 0x0A028ECAC8
LOG_ENTER_HOOK = 0x4019AEC0
QA_TONE_ENTRIES = (
    (0x42A03658, 37, 0x7B, 0x646),   # LV Photo A
    (0x42A03A08, 37, 0x7B, 0x68C),   # EVF/Info B
    (0x42A03DB8, 37, 0x29, 0x646),   # Photo Info A
)
# Visibility-gate override site (menu refresh, row 0x3028 state setter):
TONE_GATE_CMP = 0x4057CDF4        # cmp w0, #1   (0x7100041F, checked, kept)
TONE_GATE_CSET = 0x4057CDF8       # cset w1, eq  (0x1A9F17E1 -> mov w1, #1)
TONE_GATE_CMP_WORD = 0x7100041F
TONE_GATE_CSET_WORD = 0x1A9F17E1
TONE_GATE_MOV_WORD = 0x52800021    # mov w1, #1
# Visibility trampoline: the stock refresh never calls the visibility
# setter 0x403BA948 for item 0x3028 (its bitmask series covers other
# rows), so the built widget stays hidden (widget+0x28/+0x29 and RAM
# byte 0x0A033FB430[item-0x2829] never set).  At the row's set-state call
# site (0x4057CE00, bl 0x4051C5A8) we branch to a checked cave that
# (1) calls the original icon-template setter, (2) calls the real
# visibility setter 0x403BA948(ctx, 0x3028, bit=0) -- bit 0 writes RAM
# byte 0 and widget+0x29=1 (setter inverts into +0x29) -- and (3) calls
# the visible thunk 0x403FB8C0(widget,1) writing widget+0x28=1.
TONE_SETSTATE_CALL = 0x4057CE00
SETSTATE_FN = 0x4051C5A8
VISIBILITY_SETTER = 0x403BA948
VISIBLE_THUNK = 0x403FB8C0
SET29_THUNK = 0x4040022C      # -> impl 0x40330CD4 writes widget+0x29
TONE_CAVE_VA = 0x4019C23C  # 4-aligned; zero run starts at 0x4019C23A
TONE_CAVE_SIZE = 72
TONE_CAVE_OLD_SIZE = 48       # tone-fix-r5 trampoline adopted in r26
# Item->page LUT for page 0x101 nav rows (refresh head 0x4057C9CC loads
# 0x42A1EE08, count 29 at 0x4057C9DC; loop 0x403BA8D4 sets each listed
# row's visibility from target-desc validity).  Item 0x3028 has no entry
# (stock pf was sentinel), so no registration exists for it.  Relocate the
# 29-entry table (240 B with the new entry) into the zero run after the
# trampoline cave and repoint the single reference; count 29 -> 30.
LUT_VA = 0x42A1EE08
LUT_COUNT_STOCK = 29
LUT_CAVE_VA = 0x4019C284
LUT_CAVE_SIZE = 240
LUT_HEAD_MOVZ = 0x4057C9CC
LUT_HEAD_MOVK = 0x4057C9D0
LUT_HEAD_COUNT = 0x4057C9DC
LUT_MOVZ_STOCK = 0xD29DC101
LUT_MOVK_STOCK = 0xF2A85421
LUT_COUNT_STOCK_WORD = 0x528003A2   # mov w2, #0x1d
LUT_COUNT_NEW_WORD = 0x528003C2     # mov w2, #0x1e
# Release-mode submode bound (burst lane ITEM-BOUND site in the page
# 0x86 current-value resolver 0x405FD668): stock is cmp w0,#7
# (0x71001C1F) guarding map[v] loads from the 7-entry item map.  The
# burst builder widened the map to 9 entries but wrote 0x7100251F,
# which decodes as cmp w8,#9 -- comparing a caller-clobbered register
# instead of the prop_get return in w0.  When w8>=9 the resolver falls
# through to the sentinel item 0x2829 (absent from page 0x86 rows),
# and the downstream select helper 0x403B8BA0 then scans the rows
# array unboundedly for that item, hanging the UI on Release-row
# highlight.  The correct encoding for cmp w0,#9 is 0x7100241F.
RELEASE_CMP_VA = 0x405FD6B0
RELEASE_CMP_STOCK_WORD = 0x71001C1F   # cmp w0, #7
RELEASE_CMP_BUGGY_WORD = 0x7100251F   # cmp w8, #9 (burst builder defect)
RELEASE_CMP_FIXED_WORD = 0x7100241F   # cmp w0, #9
RELEASE_PAGE_ID = 0x86
RELEASE_CMP_PROP_GET = 0x403F6118
# Photo Shooting page (0x1B) H/H+ depth row relocation.  Stock geometry:
# 49 rows, Release mode (item 0x2C9E) at idx33.  The HH lane inserts the
# depth row (item 0x46A0) at idx12 and widens the descriptor count to
# 50, shifting Release to idx34 -- past the list framework's effective
# 34-widget build/scroll window in emulator sessions (no literal 34
# exists in the EG: every builder/nav bound reads desc+0x20; the clamp
# is an index-window effect).  Moving the depth row to the last slot
# (idx49) restores every stock row to its stock index, Release at 33.
PHOTO_PAGE_ID = 0x1B
PHOTO_HH_INDEX = 12
PHOTO_HH_ITEM = 0x46A0
PHOTO_RELEASE_ITEM = 0x2C9E
PHOTO_RELEASE_INDEX_STOCK = 33
PHOTO_RELEASE_INDEX_HH = 34
PHOTO_COUNT_HH = 50


def lut_head_words() -> Tuple[int, int]:
    lo = LUT_CAVE_VA & 0xFFFF
    hi = (LUT_CAVE_VA >> 16) & 0xFFFF
    return (0xD2800000 | (lo << 5) | 1, 0xF2800000 | (1 << 21) | (hi << 5) | 1)


def _enc_b(frm: int, to: int) -> int:
    return 0x14000000 | (((to - frm) // 4) & 0x03FFFFFF)


def _enc_bl(frm: int, to: int) -> int:
    return 0x94000000 | (((to - frm) // 4) & 0x03FFFFFF)


def tone_cave_bytes() -> bytes:
    """Assemble the visibility trampoline (72 B) placed at TONE_CAVE_VA.

    Register contract at cave entry (from the displaced refresh block):
    x19 = page ctx, x21 = refresh row object (0x4917 child from find_row),
    w1 = 1 (gate override), x0 = x21 (mov at 0x4057CDFC).  Emulator
    readback on the r5 trampoline showed the setter's own widget lookup
    result in x0 was discarded (x21 clobbered to 0xD by callees) and the
    icon setter inherited stale x0/x1.  This sequence therefore:
    (1) calls the icon-template setter with explicit x0=x21, w1=1;
    (2) calls the real visibility setter (ctx, item, bit=0) writing the
        RAM byte and the found top widget's +0x29;
    (3) SAVES the setter result (x0) into x22 and passes exactly that
        object to the visible thunk (+0x28=1) and set29 thunk (+0x29=1).
    """
    c = TONE_CAVE_VA
    cbz_skip = 0xB40000F6  # cbz x22, +28 (to the ldr x30 below)
    words = [
        0xF81F0FFE,                                   # str x30,[sp,#-16]!
        0xAA1503E0,                                   # mov x0, x21
        0x52800021,                                   # mov w1, #1
        _enc_bl(c + 12, SETSTATE_FN),                 # bl icon-template setter
        0xAA1303E0,                                   # mov x0, x19 (ctx)
        0x52800000 | (TONE_ITEM << 5) | 1,            # mov w1, #0x3028
        0x2A1F03E2,                                   # mov w2, wzr (bit=0)
        _enc_bl(c + 28, VISIBILITY_SETTER),           # bl visibility setter
        0xAA0003F6,                                   # mov x22, x0 (save result)
        cbz_skip,                                     # cbz x22, done
        0xAA1603E0,                                   # mov x0, x22
        0x52800021,                                   # mov w1, #1
        _enc_bl(c + 48, VISIBLE_THUNK),               # bl visible thunk (+0x28=1)
        0xAA1603E0,                                   # mov x0, x22
        0x52800021,                                   # mov w1, #1
        _enc_bl(c + 60, SET29_THUNK),                 # bl set29 thunk (+0x29=1)
        0xF84107FE,                                   # ldr x30,[sp],#16
        _enc_b(c + 68, 0x4057CE04),                   # b back to next row block
    ]
    return b"".join(struct.pack("<I", w) for w in words)


def tone_cave_old_bytes() -> bytes:
    """The tone-fix-r5 trampoline (48 B) adopted into r26, for preimages."""
    c = TONE_CAVE_VA
    words = [
        0xF81F0FFE,
        _enc_bl(c + 4, SETSTATE_FN),
        0xAA1303E0,
        0x52800000 | (TONE_ITEM << 5) | 1,
        0x2A1F03E2,
        _enc_bl(c + 20, VISIBILITY_SETTER),
        0xAA1503E0,
        0x52800021,
        _enc_bl(c + 32, VISIBLE_THUNK),
        0xF84107FE,
        _enc_b(c + 40, 0x4057CE04),
        0xD503201F,
    ]
    return b"".join(struct.pack("<I", w) for w in words)


PLACEHOLDER_ITEMS = (0x3514, 0x32C0)
PLACEHOLDER_LABEL = 0x0404
C20 = 0x469E
C25 = 0x469F
C20_LABEL = 0x10006
C25_LABEL = 0x10007
C20_ICON = 0x7020
C25_ICON = 0x7021


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _changed_windows(before: bytes, after: bytes) -> List[dict]:
    windows: List[dict] = []
    start = None
    for index, (a, b) in enumerate(zip(before, after)):
        if a != b and start is None:
            start = index
        elif a == b and start is not None:
            windows.append({"offset": start, "bytes": index - start})
            start = None
    if start is not None:
        windows.append({"offset": start, "bytes": len(before) - start})
    return windows


def _verify(image: catalog.Image) -> Tuple[catalog.Page, catalog.Page]:
    quick = image.release_quick()
    full = image.release_full()
    if quick.count != QUICK_COUNT:
        raise catalog.CatalogError(f"quick release count {quick.count} != {QUICK_COUNT}")
    for slot, expected in ((4, PLACEHOLDER_ITEMS[0]), (5, PLACEHOLDER_ITEMS[1])):
        row = quick.rows[slot]
        if row.item_id != expected or row.label != PLACEHOLDER_LABEL:
            raise catalog.CatalogError(
                f"quick release row {slot} is not the stock placeholder: "
                f"item {row.item_id:#x} label {row.label:#x}")
    if full.count < 7:
        raise catalog.CatalogError("full release page has no C20/C25 rows")
    c20 = full.rows[5]
    c25 = full.rows[6]
    if (c20.item_id, c20.label, c20.icon) != (C20, C20_LABEL, C20_ICON):
        raise catalog.CatalogError("full release C20 donor mismatch")
    if (c25.item_id, c25.label, c25.icon) != (C25, C25_LABEL, C25_ICON):
        raise catalog.CatalogError("full release C25 donor mismatch")
    return quick, full


def apply(image_bytes: bytes) -> Tuple[bytes, dict]:
    image = catalog.Image(image_bytes, "<candidate>")
    if binascii.crc_hqx(image_bytes, 0) != 0:
        raise catalog.CatalogError("input EG CRC residue is nonzero")
    quick, full = _verify(image)

    c20_row = image.raw(full.rows[5].va, catalog.ROW_STRIDE)
    c25_row = image.raw(full.rows[6].va, catalog.ROW_STRIDE)
    c20_tab = image.u64(full.events_ptr + 5 * catalog.EVENT_STRIDE)
    c25_tab = image.u64(full.events_ptr + 6 * catalog.EVENT_STRIDE)
    # Donor handlers: phase-1/mega layout (payload A at 0x408D7000) or the
    # r10 composite layout (payload A at 0x408D8000, burst-rebase-r1).
    for tab, handlers in ((c20_tab, (0x408D9118, 0x408DA118)),
                          (c25_tab, (0x408D9120, 0x408DA120))):
        if image.u64(tab + 0xA8) not in handlers:
            raise catalog.CatalogError(
                f"donor event tab {tab:#x} does not carry any of "
                f"{[hex(h) for h in handlers]}")

    result = bytearray(image_bytes)
    writes = []
    for slot, row, tab in ((4, c20_row, c20_tab), (5, c25_row, c25_tab)):
        row_va = QUICK_ROWS + slot * catalog.ROW_STRIDE
        event_va = QUICK_EVENTS + slot * catalog.EVENT_STRIDE
        for va, data, label in (
            (row_va, row, f"quick release row {slot}"),
            (event_va, struct.pack("<Q", tab), f"quick release event {slot}"),
        ):
            off = catalog.file_offset(va)
            before = image_bytes[off:off + len(data)]
            result[off:off + len(data)] = data
            writes.append({
                "va": hex(va),
                "offset": off,
                "bytes": len(data),
                "label": label,
                "before_sha256": sha256(before),
                "after_sha256": sha256(data),
            })

    result[-2:] = binascii.crc_hqx(memoryview(result)[:-2], 0).to_bytes(2, "big")
    final = bytes(result)
    if binascii.crc_hqx(final, 0) != 0:
        raise catalog.CatalogError("output EG CRC residue is nonzero")

    patched = catalog.Image(final, "<patched>")
    q = patched.release_quick()
    if [(r.item_id, r.label, r.icon) for r in q.rows[4:6]] != [
            (C20, C20_LABEL, C20_ICON), (C25, C25_LABEL, C25_ICON)]:
        raise catalog.CatalogError("post-write quick release rows do not verify")
    if q.count != QUICK_COUNT:
        raise catalog.CatalogError("post-write quick release count changed")
    for slot in (0, 1, 2, 3, 6):
        if patched.u32(QUICK_ROWS + slot * catalog.ROW_STRIDE + 0x18) != \
                image.u32(QUICK_ROWS + slot * catalog.ROW_STRIDE + 0x18):
            raise catalog.CatalogError(f"quick release row {slot} item ID changed")

    receipt = {
        "tool": "tools/firmware/menu_audit/patch.py",
        "kind": "catalog-slot replacement (quick Release-mode list)",
        "input": {"bytes": len(image_bytes), "sha256": sha256(image_bytes)},
        "output": {"bytes": len(final), "sha256": sha256(final),
                   "crc16_residue": binascii.crc_hqx(final, 0)},
        "rows": {
            "4": {"before_item": hex(PLACEHOLDER_ITEMS[0]),
                  "after_item": hex(C20), "label": hex(C20_LABEL),
                  "icon": hex(C20_ICON), "event_tab": hex(c20_tab)},
            "5": {"before_item": hex(PLACEHOLDER_ITEMS[1]),
                  "after_item": hex(C25), "label": hex(C25_LABEL),
                  "icon": hex(C25_ICON), "event_tab": hex(c25_tab)},
        },
        "count": {"before": quick.count, "after": q.count},
        "preserved_item_ids": [hex(q.rows[i].item_id) for i in (0, 1, 2, 3, 6)],
        "writes": writes,
        "changed_windows": _changed_windows(image_bytes, final),
        "mymenu_add_items_patch": None,
        "mymenu_reason": (
            "no new child row lives on one of the fixed Add Items bucket pages; "
            "direct enrollment would require a new bucket page"
        ),
    }
    return final, receipt


def _page_desc(image_bytes: bytes, pid: int):
    def u64(va):
        off = catalog.file_offset(va)
        return struct.unpack_from("<Q", image_bytes, off)[0]

    def u32(va):
        off = catalog.file_offset(va)
        return struct.unpack_from("<I", image_bytes, off)[0]

    rec = REGISTRY_START + (pid - REGISTRY_FIRST) * catalog.PAGE_STRIDE
    desc = u64(rec + 0x08)
    if not desc or not (u32(desc) & 0x80000000):
        raise catalog.CatalogError(f"page {pid:#x} has no valid descriptor")
    return {
        "record": rec, "desc": desc, "aux": u64(desc + 0x08),
        "rows": u64(desc + 0x10), "events": u64(desc + 0x18),
        "count": u32(desc + 0x20) & 0xFFFF,
    }, u32, u64


def verify_tone(image_bytes: bytes) -> dict:
    """Fail-closed preimage checks for the Tone restoration (``--tone``)."""
    if binascii.crc_hqx(image_bytes, 0) != 0:
        raise catalog.CatalogError("input EG CRC residue is nonzero")
    menu, u32, u64 = _page_desc(image_bytes, VIDEO_MENU_PAGE)
    if (menu["rows"], menu["events"], menu["count"]) != (
            VIDEO_MENU_ROWS, VIDEO_MENU_EVENTS, VIDEO_MENU_COUNT):
        raise catalog.CatalogError(
            f"video menu page shape mismatch: rows={menu['rows']:#x} "
            f"events={menu['events']:#x} count={menu['count']}")
    row_va = menu["rows"] + TONE_ROW_INDEX * catalog.ROW_STRIDE
    row = (u32(row_va), u32(row_va + 4), u32(row_va + 8), u32(row_va + 0x10),
           u32(row_va + 0x14), u32(row_va + 0x18), u32(row_va + 0x28))
    # Accept any mixture of stock-template and already-restored fields
    # (successive candidates/composites carry label, then tab, then gate).
    if not (row[0] in (TONE_LABEL_STOCK, TONE_LABEL)
            and row[1] in (TONE_HELP_STOCK, TONE_HELP)
            and row[2] in (TONE_W2_STOCK, TONE_W2)
            and row[3] in (TONE_F10_STOCK, TONE_F10)
            and row[4] in (TONE_ICON_STOCK, TONE_ICON)
            and row[5] == TONE_ITEM and row[6] == 2):
        raise catalog.CatalogError(
            f"tone row preimage mismatch (label,help,w2,f10,icon,item,type)="
            f"{[hex(x) for x in row]}")
    label_before = row[0]
    tab_va = u64(menu["events"] + TONE_ROW_INDEX * catalog.EVENT_STRIDE)
    if tab_va != TONE_TAB:
        raise catalog.CatalogError(f"tone event tab {tab_va:#x} != {TONE_TAB:#x}")
    slots = tuple(u64(tab_va + off) for off in (0xA8, 0xB8, 0xC8, 0xD8, 0x168, 0x178))
    parent_slots = (PARENT_HANDLER, TONE_PAGEFIELD, PARENT_HANDLER,
                    TONE_PAGEFIELD, PARENT_HANDLER, TONE_PAGEFIELD)
    if slots not in (TONE_TAB_STOCK, parent_slots):
        raise catalog.CatalogError(
            f"tone tab slots {[hex(x) for x in slots]} != stock "
            f"{[hex(x) for x in TONE_TAB_STOCK]} nor parent pattern")
    key2 = u64(tab_va + 0xC0)
    getter2 = u64(tab_va + 0xD0)
    key3 = u64(tab_va + 0x160)
    if not (key2 in (TONE_TAB_KEY2_STOCK, TONE_TAB_KEY2)
            and getter2 in (TONE_TAB_GETTER2_STOCK, TONE_TAB_GETTER2)
            and key3 in (TONE_TAB_KEY3_STOCK, TONE_TAB_KEY3)):
        raise catalog.CatalogError(
            f"tone tab key/getter preimage mismatch: key2={key2:#x} "
            f"getter2={getter2:#x} key3={key3:#x}")
    for si in range(4):
        base = tab_va + 0xE0 + si * 0x20
        got = tuple(u64(base + o) for o in (0, 8, 0x10, 0x18))
        if got not in (TONE_TAB_SLOTS7_10_STOCK[si], TONE_TAB_SLOTS7_10[si]):
            raise catalog.CatalogError(
                f"tone tab slot{7 + si} preimage mismatch: "
                f"{[hex(x) for x in got]} != stock {[hex(x) for x in TONE_TAB_SLOTS7_10_STOCK[si]]} "
                f"nor donor {[hex(x) for x in TONE_TAB_SLOTS7_10[si]]}")
    # Visibility gate preimages (refresh fn, row 0x3028 state setter input).
    if u32(TONE_GATE_CMP) != TONE_GATE_CMP_WORD:
        raise catalog.CatalogError(
            f"gate cmp word at {TONE_GATE_CMP:#x} = {u32(TONE_GATE_CMP):#x} "
            f"!= {TONE_GATE_CMP_WORD:#x} (cmp w0,#1)")
    gate_word = u32(TONE_GATE_CSET)
    if gate_word not in (TONE_GATE_CSET_WORD, TONE_GATE_MOV_WORD):
        raise catalog.CatalogError(
            f"gate site word at {TONE_GATE_CSET:#x} = {gate_word:#x} "
            f"!= cset {TONE_GATE_CSET_WORD:#x} (nor already mov {TONE_GATE_MOV_WORD:#x})")
    # Trampoline site + cave preimages (stock bl, or already-installed b+cave).
    call_word = u32(TONE_SETSTATE_CALL)
    want_bl = _enc_bl(TONE_SETSTATE_CALL, SETSTATE_FN)
    want_b = _enc_b(TONE_SETSTATE_CALL, TONE_CAVE_VA)
    if call_word not in (want_bl, want_b):
        raise catalog.CatalogError(
            f"set-state call site word at {TONE_SETSTATE_CALL:#x} = {call_word:#x} "
            f"!= bl {want_bl:#x} (nor trampoline b {want_b:#x})")
    cave_now = image_bytes[catalog.file_offset(TONE_CAVE_VA):
                           catalog.file_offset(TONE_CAVE_VA) + TONE_CAVE_SIZE]
    old_padded = tone_cave_old_bytes() + bytes(TONE_CAVE_SIZE - TONE_CAVE_OLD_SIZE)
    if cave_now not in (bytes(TONE_CAVE_SIZE), tone_cave_bytes(), old_padded):
        raise catalog.CatalogError(
            f"cave at {TONE_CAVE_VA:#x} is neither zero nor a checked trampoline")
    # LUT relocation preimages: stock head words + zero cave, or installed.
    want_movz, want_movk = lut_head_words()
    head = (u32(LUT_HEAD_MOVZ), u32(LUT_HEAD_MOVK), u32(LUT_HEAD_COUNT))
    lut_stock = image_bytes[catalog.file_offset(LUT_VA):
                            catalog.file_offset(LUT_VA) + LUT_COUNT_STOCK * 8]
    lut_installed = lut_stock + struct.pack("<II", TONE_PAGEFIELD, TONE_ITEM)
    lut_cave_now = image_bytes[catalog.file_offset(LUT_CAVE_VA):
                               catalog.file_offset(LUT_CAVE_VA) + LUT_CAVE_SIZE]
    if head == (LUT_MOVZ_STOCK, LUT_MOVK_STOCK, LUT_COUNT_STOCK_WORD):
        if lut_cave_now != bytes(LUT_CAVE_SIZE):
            raise catalog.CatalogError("LUT cave is not zero on stock-head base")
    elif head == (want_movz, want_movk, LUT_COUNT_NEW_WORD):
        if lut_cave_now != lut_installed:
            raise catalog.CatalogError("LUT cave contents do not verify (already relocated)")
    else:
        raise catalog.CatalogError(
            f"LUT head words {[hex(x) for x in head]} match neither stock nor relocated")
    tone, _, _ = _page_desc(image_bytes, TONE_PAGE)
    if tone["desc"] != TONE_DESC or tone["rows"] != TONE_ROWS_VA or tone["count"] != 9:
        raise catalog.CatalogError(
            f"tone page shape mismatch: desc={tone['desc']:#x} "
            f"rows={tone['rows']:#x} count={tone['count']}")
    vector = u64(TONE_VECTOR)
    if vector != LOG_ENTER_HOOK:
        raise catalog.CatalogError(
            f"tone enter vector {vector:#x} != Log hook {LOG_ENTER_HOOK:#x} "
            "(per-format Log stage not installed on this base)")
    qa = []
    for base, idx, want_item, want_screen in QA_TONE_ENTRIES:
        item = u32(base + idx * 8)
        screen = u32(base + idx * 8 + 4)
        if (item, screen) != (want_item, want_screen):
            raise catalog.CatalogError(
                f"soft-key QA entry {base:#x}[{idx}] = ({item:#x},{screen:#x}) "
                f"!= ({want_item:#x},{want_screen:#x})")
        qa.append({"table": hex(base), "index": idx,
                   "item": hex(item), "screen": hex(screen)})
    return {"menu": menu, "row_va": row_va, "tab_va": tab_va,
            "tone_page": tone, "qa": qa, "label_before": label_before,
            "tab_slots_before": slots, "gate_word_before": gate_word}


def apply_tone(image_bytes: bytes) -> Tuple[bytes, dict]:
    """Restore the Tone Mode row on the Video Recording menu (page 0x101)."""
    info = verify_tone(image_bytes)
    result = bytearray(image_bytes)
    writes = []
    tab_va = info["tab_va"]
    plan = [(info["row_va"], struct.pack("<I", TONE_LABEL), "tone row label ->0x0646"),
            (info["row_va"] + 4, struct.pack("<I", TONE_HELP), "tone row help ->0xFFFF"),
            (info["row_va"] + 8, struct.pack("<I", TONE_W2), "tone row long-label ->0xFFFF"),
            (info["row_va"] + 0x10, struct.pack("<I", TONE_F10),
             "tone row class f10 ->0x10104D (parent-class donor)"),
            (info["row_va"] + 0x14, struct.pack("<I", TONE_ICON),
             "tone row icon ->0x0000 (donor parent)")]
    for off, val in ((0xA8, PARENT_HANDLER), (0xB8, TONE_PAGEFIELD),
                     (0xC0, TONE_TAB_KEY2), (0xC8, PARENT_HANDLER),
                     (0xD0, TONE_TAB_GETTER2), (0xD8, TONE_PAGEFIELD),
                     (0x160, TONE_TAB_KEY3),
                     (0x168, PARENT_HANDLER), (0x178, TONE_PAGEFIELD)):
        plan.append((tab_va + off, struct.pack("<Q", val), f"tone tab +{off:#x}"))
    for si, slot in enumerate(TONE_TAB_SLOTS7_10):
        base = 0xE0 + si * 0x20
        for o, val in zip((0, 8, 0x10, 0x18), slot):
            plan.append((tab_va + base + o, struct.pack("<Q", val),
                         f"tone tab slot{7 + si} +{o:#x}"))
    # Visibility override: force the enabled widget template (w1=1).
    plan.append((TONE_GATE_CSET, struct.pack("<I", TONE_GATE_MOV_WORD),
                 "tone visibility gate: cset w1,eq -> mov w1,#1"))
    # Visibility trampoline: branch set-state call to cave (real setter path).
    plan.append((TONE_SETSTATE_CALL,
                 struct.pack("<I", _enc_b(TONE_SETSTATE_CALL, TONE_CAVE_VA)),
                 "tone set-state call -> b cave"))
    plan.append((TONE_CAVE_VA, tone_cave_bytes(), "tone visibility trampoline cave"))
    # LUT relocation: copy 29 stock entries + append {0x10D, 0x3028}.
    lut_stock = image_bytes[catalog.file_offset(LUT_VA):
                            catalog.file_offset(LUT_VA) + LUT_COUNT_STOCK * 8]
    plan.append((LUT_CAVE_VA, lut_stock + struct.pack("<II", TONE_PAGEFIELD, TONE_ITEM),
                 "relocated page-0x101 LUT (30 entries)"))
    want_movz, want_movk = lut_head_words()
    plan.append((LUT_HEAD_MOVZ, struct.pack("<I", want_movz), "LUT ref movz -> cave"))
    plan.append((LUT_HEAD_MOVK, struct.pack("<I", want_movk), "LUT ref movk -> cave"))
    plan.append((LUT_HEAD_COUNT, struct.pack("<I", LUT_COUNT_NEW_WORD),
                 "LUT count 29->30"))
    for va, data, label in plan:
        off = catalog.file_offset(va)
        before = image_bytes[off:off + len(data)]
        result[off:off + len(data)] = data
        writes.append({"va": hex(va), "offset": off, "bytes": len(data),
                       "label": label, "before_sha256": sha256(before),
                       "after_sha256": sha256(data)})
    result[-2:] = binascii.crc_hqx(memoryview(result)[:-2], 0).to_bytes(2, "big")
    final = bytes(result)
    if binascii.crc_hqx(final, 0) != 0:
        raise catalog.CatalogError("output EG CRC residue is nonzero")

    def ru32(va):
        return struct.unpack_from("<I", final, catalog.file_offset(va))[0]

    def ru64(va):
        return struct.unpack_from("<Q", final, catalog.file_offset(va))[0]

    if (ru32(info["row_va"]) != TONE_LABEL or ru32(info["row_va"] + 4) != TONE_HELP
            or ru32(info["row_va"] + 8) != TONE_W2
            or ru32(info["row_va"] + 0x10) != TONE_F10
            or ru32(info["row_va"] + 0x14) != TONE_ICON
            or ru32(info["row_va"] + 0x18) != TONE_ITEM):
        raise catalog.CatalogError("post-write tone row does not verify")
    new_slots = tuple(ru64(tab_va + off) for off in (0xA8, 0xB8, 0xC8, 0xD8, 0x168, 0x178))
    if new_slots != (PARENT_HANDLER, TONE_PAGEFIELD, PARENT_HANDLER,
                     TONE_PAGEFIELD, PARENT_HANDLER, TONE_PAGEFIELD):
        raise catalog.CatalogError("post-write tone tab does not verify")
    if (ru64(tab_va + 0xC0) != TONE_TAB_KEY2 or ru64(tab_va + 0xD0) != TONE_TAB_GETTER2
            or ru64(tab_va + 0x160) != TONE_TAB_KEY3):
        raise catalog.CatalogError("post-write tone tab keys/getter do not verify")
    for si, slot in enumerate(TONE_TAB_SLOTS7_10):
        base = tab_va + 0xE0 + si * 0x20
        if tuple(ru64(base + o) for o in (0, 8, 0x10, 0x18)) != slot:
            raise catalog.CatalogError(f"post-write tone tab slot{7 + si} does not verify")
    if ru32(TONE_GATE_CSET) != TONE_GATE_MOV_WORD or ru32(TONE_GATE_CMP) != TONE_GATE_CMP_WORD:
        raise catalog.CatalogError("post-write visibility gate does not verify")
    if ru32(TONE_SETSTATE_CALL) != _enc_b(TONE_SETSTATE_CALL, TONE_CAVE_VA):
        raise catalog.CatalogError("post-write trampoline branch does not verify")
    cave_off = catalog.file_offset(TONE_CAVE_VA)
    if final[cave_off:cave_off + TONE_CAVE_SIZE] != tone_cave_bytes():
        raise catalog.CatalogError("post-write cave bytes do not verify")
    if ru32(LUT_HEAD_MOVZ) != want_movz or ru32(LUT_HEAD_MOVK) != want_movk \
            or ru32(LUT_HEAD_COUNT) != LUT_COUNT_NEW_WORD:
        raise catalog.CatalogError("post-write LUT head does not verify")
    lut_off = catalog.file_offset(LUT_CAVE_VA)
    if final[lut_off:lut_off + LUT_CAVE_SIZE] != lut_stock + struct.pack(
            "<II", TONE_PAGEFIELD, TONE_ITEM):
        raise catalog.CatalogError("post-write relocated LUT does not verify")
    # every other row word on the video menu page must be unchanged
    rows_va = info["menu"]["rows"]
    for i in range(VIDEO_MENU_COUNT):
        r = rows_va + i * catalog.ROW_STRIDE
        for off in (0, 4, 0x10, 0x14, 0x18, 0x28):
            if i == TONE_ROW_INDEX and off in (0, 4, 0x10, 0x14):
                continue
            if ru32(r + off) != struct.unpack_from(
                    "<I", image_bytes, catalog.file_offset(r + off))[0]:
                raise catalog.CatalogError(f"video menu row {i} byte changed unexpectedly")

    receipt = {
        "tool": "tools/firmware/menu_audit/patch.py --tone",
        "kind": "Tone Mode row restoration (Video Recording menu page 0x101)",
        "input": {"bytes": len(image_bytes), "sha256": sha256(image_bytes)},
        "output": {"bytes": len(final), "sha256": sha256(final),
                   "crc16_residue": binascii.crc_hqx(final, 0)},
        "catalog_records": {
            "video_menu_page": hex(VIDEO_MENU_PAGE),
            "video_menu_descriptor": hex(info["menu"]["desc"]),
            "video_menu_rows": hex(info["menu"]["rows"]),
            "video_menu_count": VIDEO_MENU_COUNT,
            "tone_row": {
                "index": TONE_ROW_INDEX, "va": hex(info["row_va"]),
                "item": hex(TONE_ITEM), "label_before": hex(info["label_before"]),
                "label_after": hex(TONE_LABEL),
                "help_after": hex(TONE_HELP), "long_label_after": hex(TONE_W2),
                "class_f10_after": hex(TONE_F10),
                "donor": "photo Tone parent page 0x1B idx8 item 0x2CA5 "
                         "(label 0x0646, help/w2 0xFFFF, f10 0x10104D, icon 0)",
                "icon_after": hex(TONE_ICON), "icon_before": hex(TONE_ICON_STOCK),
                "type": 2,
            },
            "tone_event_tab": {
                "va": hex(tab_va),
                "before_slots": [hex(x) for x in info["tab_slots_before"]],
                "after_slots": [hex(x) for x in new_slots],
                "slot_offsets": ["+0xa8", "+0xb8", "+0xc8", "+0xd8", "+0x168", "+0x178"],
                "slot_keys_after": {"+0xa0": "0x2af", "+0xc0": hex(TONE_TAB_KEY2),
                                    "+0x160": hex(TONE_TAB_KEY3)},
                "slot2_getter_after": hex(TONE_TAB_GETTER2),
                "note": "slot = {key, handler, getter, pagefield} at "
                        "+0xA0/+0xC0/+0x160; donor keys/getter cloned from "
                        "stock parent rows (0x2AF/0x2B4/0x2D7, getter 0)",
            },
            "visibility_gate": {
                "refresh_site": hex(TONE_GATE_CSET),
                "cmp_site": hex(TONE_GATE_CMP),
                "cmp_word": hex(TONE_GATE_CMP_WORD),
                "word_before": hex(info["gate_word_before"]),
                "word_after": hex(TONE_GATE_MOV_WORD),
                "effect": "row 0x3028 state setter input forced to 1 "
                          "(enabled widget template 0x125C) for every file type",
            },
            "visibility_trampoline": {
                "call_site": hex(TONE_SETSTATE_CALL),
                "branch_word": hex(_enc_b(TONE_SETSTATE_CALL, TONE_CAVE_VA)),
                "cave_va": hex(TONE_CAVE_VA),
                "cave_size": TONE_CAVE_SIZE,
                "sequence": [
                    "str x30,[sp,#-16]!",
                    "mov x0,x21; mov w1,#1",
                    f"bl {SETSTATE_FN:#x} (icon-template setter, explicit args)",
                    "mov x0,x19; mov w1,#0x3028; mov w2,wzr",
                    f"bl {VISIBILITY_SETTER:#x} (RAM byte=0; result saved to x22)",
                    "mov x22,x0; cbz x22, done",
                    "mov x0,x22; mov w1,#1",
                    f"bl {VISIBLE_THUNK:#x} (setter-found widget+0x28=1)",
                    "mov x0,x22; mov w1,#1",
                    f"bl {SET29_THUNK:#x} (setter-found widget+0x29=1)",
                    "done: ldr x30,[sp],#16; b 0x4057CE04",
                ],
            },
            "item_page_lut": {
                "stock_va": hex(LUT_VA), "stock_count": LUT_COUNT_STOCK,
                "relocated_va": hex(LUT_CAVE_VA), "new_count": LUT_COUNT_STOCK + 1,
                "new_entry": {"pagefield": hex(TONE_PAGEFIELD), "item": hex(TONE_ITEM)},
                "head_sites": [hex(LUT_HEAD_MOVZ), hex(LUT_HEAD_MOVK), hex(LUT_HEAD_COUNT)],
                "note": "refresh-head loop 0x403BA8D4 registers each LUT row's "
                        "visibility from target-desc validity; entry added for 0x3028",
            },
            "tone_page": {
                "page": hex(TONE_PAGE), "descriptor": hex(info["tone_page"]["desc"]),
                "rows": hex(info["tone_page"]["rows"]), "count": 9,
                "pagefield": hex(TONE_PAGEFIELD),
                "enter_vector_va": hex(TONE_VECTOR),
                "enter_hook": hex(LOG_ENTER_HOOK),
                "note": "descriptor VA is 0xA028C37C0 (registry-proven); "
                        "0xA028C37B0 in the log-lane spec is desc-0x10 fields",
            },
            "soft_key_qa": info["qa"],
        },
        "writes": writes,
        "changed_windows": _changed_windows(image_bytes, final),
    }
    return final, receipt


def revert_tone(image_bytes: bytes) -> Tuple[bytes, dict]:
    """Undo every Tone-row exposure write, restoring stock records.

    Stock design (traced): the video Tone row is a hidden toggle-class
    template (item 0x3028, label 0x0404); tone is reached via the
    file-type page RIGHT (slot5 pf 0x10D, stock-intact) and the QA
    touch soft key (screen 0x646, stock-intact).  The exposed row cannot
    pass the global submenu gate (0x403B54CC predicate / classifier
    globals), so it is reverted rather than left as a non-functional row.
    Preimages reuse verify_tone (accepts stock or any patched mixture).
    """
    info = verify_tone(image_bytes)

    def ru32(data, va):
        return struct.unpack_from("<I", data, catalog.file_offset(va))[0]

    def ru64(data, va):
        return struct.unpack_from("<Q", data, catalog.file_offset(va))[0]

    tab_va = info["tab_va"]
    plan = [
        (info["row_va"], struct.pack("<I", TONE_LABEL_STOCK), "tone row label ->stock"),
        (info["row_va"] + 4, struct.pack("<I", TONE_HELP_STOCK), "tone row help ->stock"),
        (info["row_va"] + 8, struct.pack("<I", TONE_W2_STOCK), "tone row long-label ->stock"),
        (info["row_va"] + 0x10, struct.pack("<I", TONE_F10_STOCK), "tone row class ->stock"),
        (info["row_va"] + 0x14, struct.pack("<I", TONE_ICON_STOCK), "tone row icon ->stock"),
    ]
    for off, val in zip((0xA8, 0xB8, 0xC8, 0xD8, 0x168, 0x178), TONE_TAB_STOCK):
        plan.append((tab_va + off, struct.pack("<Q", val), f"tone tab +{off:#x} ->stock"))
    plan.append((tab_va + 0xC0, struct.pack("<Q", TONE_TAB_KEY2_STOCK), "tone tab key2 ->stock"))
    plan.append((tab_va + 0xD0, struct.pack("<Q", TONE_TAB_GETTER2_STOCK), "tone tab getter2 ->stock"))
    plan.append((tab_va + 0x160, struct.pack("<Q", TONE_TAB_KEY3_STOCK), "tone tab key3 ->stock"))
    for si, slot in enumerate(TONE_TAB_SLOTS7_10_STOCK):
        base = tab_va + 0xE0 + si * 0x20
        for o, val in zip((0, 8, 0x10, 0x18), slot):
            plan.append((base + o, struct.pack("<Q", val), f"tone tab slot{7 + si} +{o:#x} ->stock"))
    plan.append((TONE_GATE_CSET, struct.pack("<I", TONE_GATE_CSET_WORD),
                 "tone visibility gate ->stock cset"))
    plan.append((TONE_SETSTATE_CALL,
                 struct.pack("<I", _enc_bl(TONE_SETSTATE_CALL, SETSTATE_FN)),
                 "tone set-state call ->stock bl"))
    plan.append((TONE_CAVE_VA, bytes(TONE_CAVE_SIZE), "tone trampoline cave ->zero"))
    plan.append((LUT_CAVE_VA, bytes(LUT_CAVE_SIZE), "relocated LUT cave ->zero"))
    plan.append((LUT_HEAD_MOVZ, struct.pack("<I", LUT_MOVZ_STOCK), "LUT ref movz ->stock"))
    plan.append((LUT_HEAD_MOVK, struct.pack("<I", LUT_MOVK_STOCK), "LUT ref movk ->stock"))
    plan.append((LUT_HEAD_COUNT, struct.pack("<I", LUT_COUNT_STOCK_WORD), "LUT count ->29"))

    result = bytearray(image_bytes)
    writes = []
    for va, data_b, label in plan:
        off = catalog.file_offset(va)
        before = image_bytes[off:off + len(data_b)]
        result[off:off + len(data_b)] = data_b
        writes.append({"va": hex(va), "offset": off, "bytes": len(data_b),
                       "label": label, "before_sha256": sha256(before),
                       "after_sha256": sha256(data_b)})
    result[-2:] = binascii.crc_hqx(memoryview(result)[:-2], 0).to_bytes(2, "big")
    final = bytes(result)
    if binascii.crc_hqx(final, 0) != 0:
        raise catalog.CatalogError("output EG CRC residue is nonzero")
    # Post-verify stock state (verify_tone accepts stock everywhere).
    verify_tone(final)
    if ru32(final, info["row_va"]) != TONE_LABEL_STOCK:
        raise catalog.CatalogError("post-revert tone row does not verify")
    if ru32(final, TONE_GATE_CSET) != TONE_GATE_CSET_WORD:
        raise catalog.CatalogError("post-revert gate word does not verify")

    receipt = {
        "tool": "tools/firmware/menu_audit/patch.py --tone-revert",
        "kind": "Tone row exposure revert (stock hidden template restored)",
        "input": {"bytes": len(image_bytes), "sha256": sha256(image_bytes)},
        "output": {"bytes": len(final), "sha256": sha256(final),
                   "crc16_residue": binascii.crc_hqx(final, 0)},
        "stock_paths_asserted_intact": {
            "soft_key_qa": info["qa"],
            "note": "QA idx37 entries verified stock; file-type page RIGHT "
                    "(slot5 pf 0x10D) untouched by design and by this patch",
        },
        "writes": writes,
        "changed_windows": _changed_windows(image_bytes, final),
    }
    return final, receipt


def fix_release_cmp(image_bytes: bytes) -> Tuple[bytes, dict]:
    """Correct the burst lane's ITEM-BOUND compare encoding.

    Site 0x405FD6B0 in the page 0x86 current-value resolver
    (0x405FD668): the prop_get(0x6000205) return in w0 is the release
    submode index v; stock guards the item-map load with cmp w0,#7.
    The burst builder's widened word 0x7100251F decodes as cmp w8,#9
    (wrong Rn), so v is effectively unbounded and the sentinel
    default item 0x2829 can reach the unbounded row scan in
    0x403B8BA0.  This stage rewrites the single word to the correct
    cmp w0,#9 (0x7100241F), fail-closed on any other preimage.
    """
    def ru32(data, va):
        return struct.unpack_from("<I", data, catalog.file_offset(va))[0]

    def ru64(data, va):
        return struct.unpack_from("<Q", data, catalog.file_offset(va))[0]

    word = ru32(image_bytes, RELEASE_CMP_VA)
    if word == RELEASE_CMP_FIXED_WORD:
        raise catalog.CatalogError("release cmp already fixed (cmp w0,#9)")
    if word == RELEASE_CMP_STOCK_WORD:
        raise catalog.CatalogError(
            "release cmp is stock cmp w0,#7; burst release stage absent")
    if word != RELEASE_CMP_BUGGY_WORD:
        raise catalog.CatalogError(
            f"release cmp preimage mismatch at {RELEASE_CMP_VA:#x}: "
            f"{word:#010x} != buggy {RELEASE_CMP_BUGGY_WORD:#010x}")
    # Context: preceding bl prop_get, following b.hs to the default.
    if ru32(image_bytes, RELEASE_CMP_VA - 4) != _enc_bl(
            RELEASE_CMP_VA - 4, RELEASE_CMP_PROP_GET):
        raise catalog.CatalogError("release cmp context: preceding bl mismatch")
    b_hs = ru32(image_bytes, RELEASE_CMP_VA + 4)
    if (b_hs >> 24) != 0x54 or (b_hs & 0xF) != 0x2:  # B.hs (cond=2)
        raise catalog.CatalogError("release cmp context: following b.hs mismatch")
    # Context: burst release stage present (page 0x86 count widened to 9).
    desc = ru64(image_bytes,
                REGISTRY_START + (RELEASE_PAGE_ID - REGISTRY_FIRST) * 0x60 + 8)
    if (ru32(image_bytes, desc + 0x20) & 0xFFFF) != 9:
        raise catalog.CatalogError("release cmp context: page 0x86 count != 9")

    result = bytearray(image_bytes)
    off = catalog.file_offset(RELEASE_CMP_VA)
    before = bytes(result[off:off + 4])
    data_b = struct.pack("<I", RELEASE_CMP_FIXED_WORD)
    result[off:off + 4] = data_b
    result[-2:] = binascii.crc_hqx(memoryview(result)[:-2], 0).to_bytes(2, "big")
    final = bytes(result)
    if binascii.crc_hqx(final, 0) != 0:
        raise catalog.CatalogError("output EG CRC residue is nonzero")
    if ru32(final, RELEASE_CMP_VA) != RELEASE_CMP_FIXED_WORD:
        raise catalog.CatalogError("post-fix release cmp word does not verify")

    receipt = {
        "tool": "tools/firmware/menu_audit/patch.py --release-cmp-fix",
        "kind": "Release submode bound correction (cmp w8,#9 -> cmp w0,#9)",
        "site": hex(RELEASE_CMP_VA),
        "input": {"bytes": len(image_bytes), "sha256": sha256(image_bytes)},
        "output": {"bytes": len(final), "sha256": sha256(final),
                   "crc16_residue": binascii.crc_hqx(final, 0)},
        "writes": [{"va": hex(RELEASE_CMP_VA), "offset": off, "bytes": 4,
                    "label": "release submode bound cmp w8,#9 -> cmp w0,#9",
                    "before_sha256": sha256(before),
                    "after_sha256": sha256(data_b)}],
        "changed_windows": _changed_windows(image_bytes, final),
    }
    return final, receipt


def _check_photo_hh(image_bytes: bytes):
    """Resolve the Photo page and verify the HH-inserted geometry."""
    menu, u32, u64 = _page_desc(image_bytes, PHOTO_PAGE_ID)
    if menu["count"] != PHOTO_COUNT_HH:
        raise catalog.CatalogError(
            f"photo page count {menu['count']} != {PHOTO_COUNT_HH} "
            "(HH insertion absent or already reverted)")
    rows_va, events_va = menu["rows"], menu["events"]

    def item(idx):
        return u32(rows_va + idx * catalog.ROW_STRIDE + 0x18)

    if item(PHOTO_HH_INDEX) != PHOTO_HH_ITEM:
        raise catalog.CatalogError(
            f"photo row {PHOTO_HH_INDEX} item {item(PHOTO_HH_INDEX):#x} "
            f"!= HH item {PHOTO_HH_ITEM:#x}")
    if item(PHOTO_RELEASE_INDEX_HH) != PHOTO_RELEASE_ITEM:
        raise catalog.CatalogError(
            f"photo row {PHOTO_RELEASE_INDEX_HH} item "
            f"{item(PHOTO_RELEASE_INDEX_HH):#x} != Release item "
            f"{PHOTO_RELEASE_ITEM:#x} (already reverted?)")
    items = [item(i) for i in range(PHOTO_COUNT_HH)]
    return menu, rows_va, events_va, items


def photo_hh_to_end(image_bytes: bytes) -> Tuple[bytes, dict]:
    """Move the H/H+ depth row from idx12 to the last slot (idx49).

    Restores every stock Photo row to its stock index (Release mode
    back to idx33) in both the rows and events arrays; the descriptor
    (rows/events pointers, count 50) is unchanged.  Fail-closed on
    any geometry mismatch.
    """
    _menu, rows_va, events_va, items = _check_photo_hh(image_bytes)
    stride = catalog.ROW_STRIDE
    estride = catalog.EVENT_STRIDE
    rows_off = catalog.file_offset(rows_va)
    ev_off = catalog.file_offset(events_va)
    rows = image_bytes[rows_off:rows_off + PHOTO_COUNT_HH * stride]
    events = image_bytes[ev_off:ev_off + PHOTO_COUNT_HH * estride]
    cut = PHOTO_HH_INDEX * stride
    new_rows = rows[:cut] + rows[cut + stride:] + rows[cut:cut + stride]
    ecut = PHOTO_HH_INDEX * estride
    new_events = events[:ecut] + events[ecut + estride:] + events[ecut:ecut + estride]

    result = bytearray(image_bytes)
    result[rows_off:rows_off + len(new_rows)] = new_rows
    result[ev_off:ev_off + len(new_events)] = new_events
    result[-2:] = binascii.crc_hqx(memoryview(result)[:-2], 0).to_bytes(2, "big")
    final = bytes(result)
    if binascii.crc_hqx(final, 0) != 0:
        raise catalog.CatalogError("output EG CRC residue is nonzero")
    rows_va2 = rows_va
    menu2, u322, _u642 = _page_desc(final, PHOTO_PAGE_ID)
    items2 = [u322(rows_va2 + i * stride + 0x18) for i in range(PHOTO_COUNT_HH)]
    want = items[:PHOTO_HH_INDEX] + items[PHOTO_HH_INDEX + 1:] + \
        [PHOTO_HH_ITEM]
    if items2 != want or items2[PHOTO_RELEASE_INDEX_STOCK] != PHOTO_RELEASE_ITEM \
            or items2[-1] != PHOTO_HH_ITEM or menu2["count"] != PHOTO_COUNT_HH:
        raise catalog.CatalogError("post-move photo geometry does not verify")

    receipt = {
        "tool": "tools/firmware/menu_audit/patch.py --photo-hh-end",
        "kind": "Photo H/H+ row moved idx12 -> idx49 (stock indices restored)",
        "input": {"bytes": len(image_bytes), "sha256": sha256(image_bytes)},
        "output": {"bytes": len(final), "sha256": sha256(final),
                   "crc16_residue": binascii.crc_hqx(final, 0)},
        "photo_page": hex(PHOTO_PAGE_ID),
        "rows_va": hex(rows_va), "events_va": hex(events_va),
        "release_index_before": PHOTO_RELEASE_INDEX_HH,
        "release_index_after": PHOTO_RELEASE_INDEX_STOCK,
        "hh_index_before": PHOTO_HH_INDEX,
        "hh_index_after": PHOTO_COUNT_HH - 1,
        "writes": [
            {"va": hex(rows_va), "offset": rows_off,
             "bytes": len(new_rows), "label": "photo rows: HH row idx12 -> end",
             "before_sha256": sha256(rows), "after_sha256": sha256(new_rows)},
            {"va": hex(events_va), "offset": ev_off,
             "bytes": len(new_events),
             "label": "photo events: HH tab idx12 -> end",
             "before_sha256": sha256(events),
             "after_sha256": sha256(new_events)},
        ],
        "changed_windows": _changed_windows(image_bytes, final),
    }
    return final, receipt


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True,
                        help="exact candidate EG (mega/combined, not phase-1)")
    parser.add_argument("--out-dir", type=Path,
                        help="new non-overwriting output directory")
    parser.add_argument("--check", action="store_true",
                        help="verify applicability without writing an EG")
    parser.add_argument("--tone", action="store_true",
                        help="restore the Tone Mode row on the Video Recording "
                             "menu (page 0x101) instead of the C20/C25 slot swap")
    parser.add_argument("--tone-revert", action="store_true",
                        help="undo every Tone row exposure write (stock hidden "
                             "template; soft-key/file-type RIGHT paths intact)")
    parser.add_argument("--release-cmp-fix", action="store_true",
                        help="correct the burst ITEM-BOUND compare at "
                             "0x405FD6B0 (cmp w8,#9 -> cmp w0,#9); apply to "
                             "an image that already carries the burst "
                             "release stage (page 0x86 count 9)")
    parser.add_argument("--photo-hh-end", action="store_true",
                        help="move the Photo page H/H+ row (idx12) to the "
                             "last slot (idx49), restoring stock row "
                             "indices (Release mode idx34 -> idx33)")
    args = parser.parse_args(argv)

    data = args.image.read_bytes()
    if args.photo_hh_end:
        try:
            if args.check:
                _menu, rows_va, events_va, items = _check_photo_hh(data)
                print(json.dumps({
                    "image": str(args.image),
                    "photo_page": hex(PHOTO_PAGE_ID),
                    "count": PHOTO_COUNT_HH,
                    "rows_va": hex(rows_va), "events_va": hex(events_va),
                    "hh_index_before": PHOTO_HH_INDEX,
                    "release_index_before": PHOTO_RELEASE_INDEX_HH,
                    "release_index_after": PHOTO_RELEASE_INDEX_STOCK,
                    "applicable": True,
                }, indent=2))
                return 0
            if args.out_dir is None:
                parser.error("--out-dir is required unless --check is used")
            if args.out_dir.exists():
                parser.error(f"output already exists: {args.out_dir}")
            final, receipt = photo_hh_to_end(data)
        except catalog.CatalogError as exc:
            print(f"not applicable: {exc}", file=sys.stderr)
            return 2
        args.out_dir.mkdir(parents=True)
        target = args.out_dir / "zf-c301-photo-hh-end.eg.bin"
        target.write_bytes(final)
        receipt["output"]["path"] = str(target)
        (args.out_dir / "photo-hh-end.receipt.json").write_text(
            json.dumps(receipt, indent=2) + "\n")
        print(json.dumps({"eg": str(target), "sha256": receipt["output"]["sha256"]},
                         indent=2))
        return 0
    if args.release_cmp_fix:
        try:
            word = struct.unpack_from(
                "<I", data, catalog.file_offset(RELEASE_CMP_VA))[0]
            if args.check:
                print(json.dumps({
                    "image": str(args.image),
                    "release_cmp_va": hex(RELEASE_CMP_VA),
                    "word_before": hex(word),
                    "word_after": hex(RELEASE_CMP_FIXED_WORD),
                    "applicable": word == RELEASE_CMP_BUGGY_WORD,
                }, indent=2))
                return 0 if word == RELEASE_CMP_BUGGY_WORD else 2
            if args.out_dir is None:
                parser.error("--out-dir is required unless --check is used")
            if args.out_dir.exists():
                parser.error(f"output already exists: {args.out_dir}")
            final, receipt = fix_release_cmp(data)
        except catalog.CatalogError as exc:
            print(f"not applicable: {exc}", file=sys.stderr)
            return 2
        args.out_dir.mkdir(parents=True)
        target = args.out_dir / "zf-c301-release-cmp-fix.eg.bin"
        target.write_bytes(final)
        receipt["output"]["path"] = str(target)
        (args.out_dir / "release-cmp-fix.receipt.json").write_text(
            json.dumps(receipt, indent=2) + "\n")
        print(json.dumps({"eg": str(target), "sha256": receipt["output"]["sha256"]},
                         indent=2))
        return 0
    if args.tone_revert:
        try:
            if args.check:
                info = verify_tone(data)
                print(json.dumps({
                    "image": str(args.image),
                    "tone_row_va": hex(info["row_va"]),
                    "tone_item": hex(TONE_ITEM),
                    "label_before": hex(info["label_before"]),
                    "gate_word_before": hex(info["gate_word_before"]),
                    "soft_key_qa": info["qa"],
                    "applicable": True,
                }, indent=2))
                return 0
            if args.out_dir is None:
                parser.error("--out-dir is required unless --check is used")
            if args.out_dir.exists():
                parser.error(f"output already exists: {args.out_dir}")
            final, receipt = revert_tone(data)
        except catalog.CatalogError as exc:
            print(f"not applicable: {exc}", file=sys.stderr)
            return 2
        args.out_dir.mkdir(parents=True)
        target = args.out_dir / "zf-c301-tone-reverted.eg.bin"
        target.write_bytes(final)
        receipt["output"]["path"] = str(target)
        (args.out_dir / "tone-revert.receipt.json").write_text(
            json.dumps(receipt, indent=2) + "\n")
        print(json.dumps({"eg": str(target), "sha256": receipt["output"]["sha256"]},
                         indent=2))
        return 0
    if args.tone:
        try:
            if args.check:
                info = verify_tone(data)
                print(json.dumps({
                    "image": str(args.image),
                    "tone_row_va": hex(info["row_va"]),
                    "tone_item": hex(TONE_ITEM),
                    "tone_label_before": hex(info["label_before"]),
                    "tone_label_after": hex(TONE_LABEL),
                    "gate_word_before": hex(info["gate_word_before"]),
                    "gate_site": hex(TONE_GATE_CSET),
                    "tone_tab_va": hex(info["tab_va"]),
                    "tone_page": hex(TONE_PAGE),
                    "descriptor": hex(info["tone_page"]["desc"]),
                    "pagefield": hex(TONE_PAGEFIELD),
                    "soft_key_qa": info["qa"],
                    "applicable": True,
                }, indent=2))
                return 0
            if args.out_dir is None:
                parser.error("--out-dir is required unless --check is used")
            if args.out_dir.exists():
                parser.error(f"output already exists: {args.out_dir}")
            final, receipt = apply_tone(data)
        except catalog.CatalogError as exc:
            print(f"not applicable: {exc}", file=sys.stderr)
            return 2
        args.out_dir.mkdir(parents=True)
        target = args.out_dir / "zf-c301-tone-catalog.eg.bin"
        target.write_bytes(final)
        receipt["output"]["path"] = str(target)
        (args.out_dir / "tone-catalog.receipt.json").write_text(
            json.dumps(receipt, indent=2) + "\n")
        print(json.dumps({"eg": str(target), "sha256": receipt["output"]["sha256"]},
                         indent=2))
        return 0
    try:
        if args.check:
            image = catalog.Image(data, str(args.image))
            quick, full = _verify(image)
            print(json.dumps({
                "image": str(args.image),
                "quick_release_page": hex(catalog.RELEASE_QUICK_PAGE),
                "quick_count": quick.count,
                "placeholders": [hex(quick.rows[4].item_id), hex(quick.rows[5].item_id)],
                "full_release_page": hex(catalog.RELEASE_FULL_PAGE),
                "c20": hex(full.rows[5].item_id),
                "c25": hex(full.rows[6].item_id),
                "applicable": True,
            }, indent=2))
            return 0

        if args.out_dir is None:
            parser.error("--out-dir is required unless --check is used")
        if args.out_dir.exists():
            parser.error(f"output already exists: {args.out_dir}")
        final, receipt = apply(data)
    except catalog.CatalogError as exc:
        print(f"not applicable: {exc}", file=sys.stderr)
        return 2
    args.out_dir.mkdir(parents=True)
    target = args.out_dir / "zf-c301-menu-catalog.eg.bin"
    target.write_bytes(final)
    receipt["output"]["path"] = str(target)
    (args.out_dir / "menu-catalog.receipt.json").write_text(
        json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"eg": str(target), "sha256": receipt["output"]["sha256"]},
                     indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
