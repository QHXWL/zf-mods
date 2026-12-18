"""H/H+ RAW depth policy and native submenu model (Zf C3.01).

Policy values written to the dormant Data Store item 0x0600040B:
  1 = 14-bit (stock)
  2 = 12-bit
  3 = Auto: 12-bit in H/H+/C, 14-bit in every other release mode.

The native UI is a dedicated three-row radio submenu.  Its parent row lives on
the stock RAW recording page (0x0A028D02E0), and the submenu is a verified-free
registered page (0x2D5, descriptor 0x0A028CE3F0).  Item IDs are a fresh,
otherwise-unused cluster (0x46A0 parent, 0x46A1..0x46A3 rows); the earlier
prototype IDs 0x28AC/0x28AE/0x28AF collide with stock rows on pages 0x2B/0x1B/0x3B.

This module stays free of firmware file offsets so the policy and row model can
be tested independently.
"""
from __future__ import annotations

DEPTH_14 = 0
DEPTH_12 = 1
DEPTH_AUTO = 2

# Native continuous sub-mode values: 1 = H (CH), 2 = H+ (CH extended).
# C15/C20/C25/C30 are separate release modes and already use the 12-bit sensor
# lane; the Auto policy treats them as 12-bit for the depth decision only.
RELEASE_H = 1
RELEASE_HP = 2
C_MODES = frozenset((15, 20, 25, 30))

# Stock H/H+ interval table, 3 shutter rows x 4 columns
# [H 12-bit, H 14-bit, H+ 12-bit, H+ 14-bit], milliseconds.
STOCK_TABLE = (
    (128, 144, 71, 89),
    (106, 121, 71, 89),
    (100, 152, 66, 120),
)
TWELVE_BIT_TABLE = (
    (71, 144, 62, 89),
    (71, 121, 62, 89),
    (71, 152, 62, 120),
)


def valid_selection(selection: int) -> bool:
    return selection in (DEPTH_14, DEPTH_12, DEPTH_AUTO)


def is_h_or_hplus(submode: int) -> bool:
    return submode in (RELEASE_H, RELEASE_HP)


def effective(selection: int, submode: int, c_mode: int | None = None) -> int:
    """Return DEPTH_14 or DEPTH_12 for the current release mode.

    Invalid selections and unknown modes fail closed to 14-bit.
    """
    if not valid_selection(selection):
        return DEPTH_14
    if selection == DEPTH_14:
        return DEPTH_14
    if selection == DEPTH_12:
        return DEPTH_12
    if is_h_or_hplus(submode):
        return DEPTH_12
    if c_mode in C_MODES:
        return DEPTH_12
    return DEPTH_14


def table_for(selection: int, submode: int, c_mode: int | None = None) -> tuple:
    """Return the H/H+ interval table to use for this mode.

    The table is only selected for H/H+ RAW.  Non-H/H+ paths stay stock; C
    modes do not read this table at all.
    """
    if not is_h_or_hplus(submode):
        return STOCK_TABLE
    return TWELVE_BIT_TABLE if effective(selection, submode, c_mode) == DEPTH_12 else STOCK_TABLE


def interval_ms(selection: int, submode: int, shutter: int, c_mode: int | None = None) -> tuple:
    """Return (H, H+) interval for a shutter row and the selected depth.

    `shutter` is 0 Mechanical, 1 EFCS, 2 Electronic.  The result is the value
    for the depth actually selected: 12-bit uses column 0/2, 14-bit column 1/3.
    """
    if not 0 <= shutter <= 2:
        raise ValueError("shutter must be 0..2")
    twelve = effective(selection, submode, c_mode) == DEPTH_12
    row = (TWELVE_BIT_TABLE if twelve else STOCK_TABLE)[shutter]
    return (row[0] if twelve else row[1], row[2] if twelve else row[3])


# English-first labels.  The same English technical labels resolve for all 29
# language slots until translations are reviewed; this avoids inventing
# localized technical terms.
PARENT_LABEL = "H/H+ RAW depth"
LABEL_14 = "14-bit (stock)"
LABEL_12 = "12-bit"
LABEL_AUTO = "Auto: 12-bit in H/H+/C"
HELP = "Choose RAW bit depth for H, H+, and C modes."
TEXT_TIDS = (0x6030, 0x6031, 0x6032, 0x6033, 0x6034)  # parent, 14, 12, Auto, help
# Custom text ID the page-prefix element (aux entry 2 word 0) is pointed at.  The
# stock page 0x1E3 prefix is TID 0x0F6A, which the qmenu resolver renders as the
# inherited Custom Settings group code "f3".  Our text stub returns a single
# UTF-16 space for this TID, so the title renders without the stale prefix.
PREFIX_BLANK_TID = 0x6035
PREFIX_BLANK_TEXT = " "
LANGUAGE_COUNT = 29
TEXTS = (PARENT_LABEL, LABEL_14, LABEL_12, LABEL_AUTO, HELP)


def text_pool() -> tuple[bytes, list]:
    """Return (pool_bytes, [(tid, offset, length)]) for 29 language slots.

    The pool is UTF-16LE and contains no separators; offsets are relative to
    the start of the pool.  The native text resolver adds the pool base.  Every
    language slot repeats the reviewed English label (English-first policy).
    """
    pool = bytearray()
    index = []
    for _language in range(LANGUAGE_COUNT):
        for tid, text in zip(TEXT_TIDS, TEXTS):
            encoded = text.encode("utf-16le")
            index.append((tid, len(pool), len(encoded)))
            pool += encoded
    return bytes(pool), index


# Native RAW recording page 0x0A028D02E0 has three stock compression rows.  The
# "H/H+ RAW depth" parent row is appended as a fourth row and opens page 0x2D5.
# Valid stock option icons.  0xFFFF is not a "no icon" sentinel for every
# native page class: on the reused page it renders the loading/hourglass glyph.
ICON_14 = 0xC0B       # stock Lossless icon
ICON_12 = 0xC0C       # stock HE icon
ICON_AUTO = 0x14E3    # stock HE* icon

DEPTH_ROWS = (
    {"selection": DEPTH_14, "label_tid": TEXT_TIDS[1], "item_id": 0x46A1,
     "carrier": 1, "icon": ICON_14},
    {"selection": DEPTH_12, "label_tid": TEXT_TIDS[2], "item_id": 0x46A2,
     "carrier": 2, "icon": ICON_12},
    {"selection": DEPTH_AUTO, "label_tid": TEXT_TIDS[3], "item_id": 0x46A3,
     "carrier": 3, "icon": ICON_AUTO},
)

PARENT_ROW = {"label_tid": TEXT_TIDS[0], "text_tid": TEXT_TIDS[4], "item_id": 0x46A0,
              "icon": ICON_14, "selection": None}

# Checked carrier: dormant group-4 item 0x0600040B, RAM slot 0x0A03E4AB30.
CARRIER_DSID = 0x0600040B
CARRIER_RAM = 0x0A03E4AB30
CARRIER_14 = 1
CARRIER_12 = 2
CARRIER_AUTO = 3
STOCK_RAW_ITEMS = frozenset((0x28AA, 0x28AB, 0x2BE9, 0x2BEA))
STOCK_RAW_ITEM_IDS = frozenset((0x28AB, 0x2BE9, 0x2BEA))

# Verified-free registered native page (see hh_native.unreachable_evidence()):
# page 0x1E3, three-row multi-choice page class 0x80001038, descriptor
# 0x0A028BC330.  Its stock slot 0 (0x40544A24) reads a Data Store value, maps it
# to a row item and marks it current, which is the shape this submenu needs.
# Page 0x1BB from the first attempt is NOT free: a stock parent row at
# 0x438D3728 stores field 0x1BA and opens it.
SUBMENU_PAGE = 0x1E3
SUBMENU_PAGE_FIELD = SUBMENU_PAGE - 1  # parent tab +0xB8 holds target page id - 1
SUBMENU_DESCRIPTOR = 0x0A028BC330
SUBMENU_HANDLER = 0x0A028EF098
SUBMENU_ROWS = 0x4388C78C
SUBMENU_EVENTS = 0x4388C810
SUBMENU_AUX = 0x4388C638
SUBMENU_MAGIC = 0x80001038
SUBMENU_REGISTRY = 0x449C8440 + SUBMENU_PAGE * 0x60
SUBMENU_ROW_COUNT = 3
# Stock handler block for 0x1E3: slot 0 is its current-value/checkmark handler.
SUBMENU_HANDLER_SLOTS = (
    0x40544A24, 0x40544AA4, 0x0, 0x40544AA8,
    0x40544AB0, 0x40544BBC, 0x40544C38, 0x0,
)


def carrier_for_item(item_id: int) -> int | None:
    """Map a native row item ID to the carrier value it commits."""
    for row in DEPTH_ROWS:
        if row["item_id"] == item_id:
            return row["carrier"]
    return None


def item_for_carrier(carrier: int) -> int:
    """Map a carrier value to the row item ID shown as current (fail closed)."""
    for row in DEPTH_ROWS:
        if row["carrier"] == carrier:
            return row["item_id"]
    return DEPTH_ROWS[0]["item_id"]


def parent_icon_for_carrier(carrier: int) -> int:
    """Stock option icon the parent row shows for a carrier (fail closed)."""
    for row in DEPTH_ROWS:
        if row["carrier"] == carrier:
            return row["icon"]
    return DEPTH_ROWS[0]["icon"]


def row_specs() -> tuple:
    """Return the three submenu rows in display order, with collision checks."""
    items = [row["item_id"] for row in DEPTH_ROWS]
    if len(set(items)) != len(items):
        raise ValueError("duplicate depth item IDs")
    if STOCK_RAW_ITEMS.intersection(items):
        raise ValueError("depth item ID collides with the stock RAW page")
    if PARENT_ROW["item_id"] in items:
        raise ValueError("parent row item ID collides with a depth row")
    if PARENT_ROW["item_id"] in STOCK_RAW_ITEMS:
        raise ValueError("parent row item ID collides with the stock RAW page")
    for row in DEPTH_ROWS:
        if row["selection"] not in (DEPTH_14, DEPTH_12, DEPTH_AUTO):
            raise ValueError("bad depth selection")
        if row["carrier"] not in (CARRIER_14, CARRIER_12, CARRIER_AUTO):
            raise ValueError("bad carrier value")
    carriers = [row["carrier"] for row in DEPTH_ROWS]
    if carriers != [CARRIER_14, CARRIER_12, CARRIER_AUTO]:
        raise ValueError("carrier order must be 1/2/3")
    return tuple(dict(row) for row in DEPTH_ROWS)


def parent_row_spec() -> dict:
    """Return the parent row with checked target-page linkage."""
    if SUBMENU_PAGE_FIELD != SUBMENU_PAGE - 1:
        raise ValueError("parent page field mismatch")
    if SUBMENU_PAGE <= 1:
        raise ValueError("bad submenu page id")
    return dict(PARENT_ROW, target_page=SUBMENU_PAGE, target_field=SUBMENU_PAGE_FIELD)
