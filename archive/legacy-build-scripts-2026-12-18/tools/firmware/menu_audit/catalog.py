#!/usr/bin/env python3
"""Structures and addresses for the Zf C3.01 My Menu / i-menu catalogs.

Everything in this module was read from the exact candidate EG.  The model is:

My Menu
-------
``0x449D2400`` is the page registry (``0x60``-byte records: descriptor at
``+0x08``, page id at ``+0x18 >> 16``).  The Add Items pages are page ids
``0x3DD..0x3F5``; each is a 44-byte row array plus an 8-byte event-pointer
array.  ``page 0x3F6`` Remove / ``0x3F8`` Rank hold twenty runtime slot rows;
``0x3F9`` is the two-row "change this tab's function" page.

The static catalog is produced from six 10-byte-bucket tables:

* counts at ``0x42A20D20 + group*4``
* pointers at ``0x42A20D40 + group*8``
* record: ``u16 item_id, u16 catalog_id, u16 bucket_page, u16 target_page,
  u16 flags``
* a record's runtime id is ``0x1000*(group+1) | index`` and is resolved by
  ``0x4058D7F0`` (group = high nibble - 1, index = low 12 bits).

Each Add Items page is the set of records whose ``bucket_page`` equals the page
that hosts the menu row.  A row can only be enrolled directly when its host
page is one of those bucket pages.

Persistence
-----------
``0x471C`` (Data Store group ``0x47`` item ``0x1C``, size 4, NVM-persisted)
selects the tab: ``0`` = My Menu, ``1`` = "Recently set items".  ``0x471D``
and ``0x471E`` are the corresponding 40-byte (20 x u16) NVM-persisted lists.
``0x4058D660`` reads the selected list, ``0x4058D6A8`` writes it,
``0x4058D9B4`` appends an entry and ``0x4058D6E8`` sets the tab selector.

i-menu
------
Photo catalog ``0x1D5`` (54 rows) and movie catalog ``0x201`` (39 rows) are
44-byte row arrays at ``desc+0x10``.  The row array ends exactly at the
``desc+0x18`` aux array, so appending a row requires relocating both arrays and
providing a tile handler/icon object; this audit treats them as fixed-size.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

EG_BASE = 0x40160000
EG_SIZE = 79_144_343
DATA_DELTA = 0x9FE091000  # 0x0A02808000 - 0x04777000

PAGE_REGISTRY = 0x449D2400
PAGE_STRIDE = 0x60
ROW_STRIDE = 44
EVENT_STRIDE = 8

MYMENU_FIRST = 0x3DD
MYMENU_LAST = 0x3F5
REMOVE_PAGE = 0x3F6
RANK_PAGE = 0x3F8
CHOOSE_TAB_PAGE = 0x3F9

MAP_COUNTS = 0x42A20D20
MAP_POINTERS = 0x42A20D40
MAP_GROUPS = 6
MAP_RECORD = 10

LIST_STATE = 0x0A034E0560          # u16 count at +0, 20 x u16 at +2
LIST_ENTRIES = 20
LIST_PROP_SELECT = 0x471C
LIST_PROP_MY_MENU = 0x471D
LIST_PROP_RECENT = 0x471E
LIST_BYTES = 40

IMENU_PHOTO = 0x1D5
IMENU_MOVIE = 0x201
IMENU_PHOTO_COUNT = 54
IMENU_MOVIE_COUNT = 39

RELEASE_QUICK_PAGE = 0x1B0
RELEASE_FULL_DESC = 0x0A028D1C80
RELEASE_FULL_PAGE = 0x86
C20_ITEM = 0x469E
C25_ITEM = 0x469F

# Checked code sites (see docs/MENU-WIRING-AUDIT-2026-12-08.md section 3).
LIST_READ = 0x4058D660
LIST_WRITE = 0x4058D6A8
LIST_APPEND = 0x4058D9B4
LIST_TAB_SET = 0x4058D6E8
LIST_RESOLVE = 0x4058D7F0
LIST_LIMIT_SITES = (0x4058A4FC, 0x4058B4B0, 0x4058D9E4)

# Per-menu bucket pages observed in the stock image.
EXPECTED_BUCKETS = {
    0x1A, 0x2A, 0x2E, 0x34, 0x7E, 0x8F, 0x94,
    0x100, 0x110, 0x112, 0x160,
    0x17E, 0x183, 0x18E, 0x1A8,
    0x263, 0x2A0, 0x2CD, 0x2D8, 0x4ED, 0x4F7, 0x4A0, 0x4A1, 0x4AC,
}

# Item IDs that the 2026-12-08 lanes add as *child* rows.  None of these live
# on a bucket page in the stock/phase-1/mega image.  0x30A1/0x30A2 are not in
# this map: those IDs also exist as unrelated custom-settings items, so the
# video Tone rows must be identified by page context, never by item ID alone.
NEW_CHILD_ITEMS = {
    "c20": 0x469E,
    "c25": 0x469F,
    "d3_0.1": 0x4697,
    "d3_0.2": 0x4698,
    "d3_0.4": 0x4699,
    "d3_0.6": 0x469A,
    "d3_0.7": 0x469B,
    "d3_0.8": 0x469C,
    "d3_0.9": 0x469D,
    "hh_depth_parent": 0x46A0,
    "hh_14bit": 0x46A1,
    "hh_12bit": 0x46A2,
    "hh_auto": 0x46A3,
    "crop_aps_h": 0x2B17,
    "crop_239": 0x2B19,
    "crop_6524": 0x2B1B,
}


class CatalogError(RuntimeError):
    pass


def file_offset(va: int) -> int:
    if va >= 0x0A00000000:
        return va - DATA_DELTA
    return va - EG_BASE


@dataclass(frozen=True)
class MapRecord:
    group: int
    index: int
    item_id: int
    catalog_id: int
    bucket_page: int
    target_page: int
    flags: int

    @property
    def record_id(self) -> int:
        return 0x1000 * (self.group + 1) | self.index


@dataclass(frozen=True)
class Row:
    va: int
    label: int
    help: int
    long_label: int
    flags10: int
    icon: int
    item_id: int
    flags1c: int
    row_type: int


@dataclass(frozen=True)
class Page:
    page_id: int
    record: int
    descriptor: int
    rows_ptr: int
    events_ptr: int
    aux_ptr: int
    count: int
    rows: Tuple[Row, ...]


class Image:
    """Read-only view of one exact EG image."""

    def __init__(self, data: bytes, name: str = "<memory>") -> None:
        if len(data) != EG_SIZE:
            raise CatalogError(f"{name}: size {len(data)} != {EG_SIZE}")
        self.data = data
        self.name = name

    @classmethod
    def load(cls, path) -> "Image":
        path = Path(path)
        return cls(path.read_bytes(), str(path))

    # ------------------------------------------------------------- primitives
    def raw(self, va: int, size: int) -> bytes:
        off = file_offset(va)
        if off < 0 or off + size > len(self.data):
            raise CatalogError(f"{va:#x}+{size:#x} outside {self.name}")
        return self.data[off:off + size]

    def u16(self, va: int) -> int:
        return struct.unpack("<H", self.raw(va, 2))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.raw(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.raw(va, 8))[0]

    # ------------------------------------------------------------- page table
    def page_record(self, page_id: int) -> int:
        rec = PAGE_REGISTRY
        while rec < PAGE_REGISTRY + PAGE_STRIDE * 0x400:
            if (self.u64(rec + 0x18) >> 16) == page_id:
                return rec
            rec += PAGE_STRIDE
        raise KeyError(f"page {page_id:#x} not in the registry")

    def page_descriptor(self, page_id: int) -> int:
        return self.u64(self.page_record(page_id) + 0x08)

    def row(self, va: int) -> Row:
        return Row(
            va=va,
            label=self.u32(va + 0x00),
            help=self.u32(va + 0x04),
            long_label=self.u32(va + 0x08),
            flags10=self.u32(va + 0x10),
            icon=self.u32(va + 0x14),
            item_id=self.u32(va + 0x18),
            flags1c=self.u32(va + 0x1C),
            row_type=self.u32(va + 0x28),
        )

    def page(self, page_id: int) -> Page:
        rec = self.page_record(page_id)
        desc = self.u64(rec + 0x08)
        rows = self.u64(desc + 0x10)
        events = self.u64(desc + 0x18)
        aux = self.u64(desc + 0x28)
        count = self.u32(desc + 0x20) & 0xFFFF
        return Page(
            page_id=page_id,
            record=rec,
            descriptor=desc,
            rows_ptr=rows,
            events_ptr=events,
            aux_ptr=aux,
            count=count,
            rows=tuple(self.row(rows + i * ROW_STRIDE) for i in range(count)),
        )

    def row_items(self, rows_va: int, count: int) -> List[int]:
        return [self.u32(rows_va + i * ROW_STRIDE + 0x18) for i in range(count)]

    # --------------------------------------------------------- My Menu model
    def map_records(self) -> List[MapRecord]:
        records: List[MapRecord] = []
        for group in range(MAP_GROUPS):
            count = self.u32(MAP_COUNTS + group * 4)
            pointer = self.u64(MAP_POINTERS + group * 8)
            for index in range(count):
                raw = self.raw(pointer + index * MAP_RECORD, MAP_RECORD)
                item, catalog, bucket, target, flags = struct.unpack("<5H", raw)
                records.append(MapRecord(group, index, item, catalog, bucket,
                                         target, flags))
        return records

    def mymenu_pages(self) -> Dict[int, Page]:
        return {pid: self.page(pid) for pid in range(MYMENU_FIRST, MYMENU_LAST + 1)}

    def remove_page(self) -> Page:
        return self.page(REMOVE_PAGE)

    def rank_page(self) -> Page:
        return self.page(RANK_PAGE)

    def choose_tab_page(self) -> Page:
        return self.page(CHOOSE_TAB_PAGE)

    def list_state(self) -> Tuple[Optional[int], List[int]]:
        """Runtime BSS state; ``None`` when the image does not back it.

        ``0x0A034E0560`` is zero-initialised RAM, not a file-backed window, so
        a static EG cannot show the live 20-slot list.  The tests assert the
        code sites and the persisted property IDs instead.
        """
        try:
            count = self.u16(LIST_STATE)
            entries = [self.u16(LIST_STATE + 2 + i * 2) for i in range(LIST_ENTRIES)]
        except CatalogError:
            return None, []
        return count, entries

    # --------------------------------------------------------------- i-menu
    def imenu(self, page_id: int) -> Tuple[Page, int, int]:
        """Return (page, rows_end, aux_ptr) for a customized-i-menu page."""
        rec = self.page_record(page_id)
        desc = self.u64(rec + 0x08)
        rows = self.u64(desc + 0x10)
        aux = self.u64(desc + 0x18)
        count = self.u32(desc + 0x20) & 0xFFFF
        page = Page(page_id, rec, desc, rows, 0, aux, count,
                    tuple(self.row(rows + i * ROW_STRIDE) for i in range(count)))
        return page, rows + count * ROW_STRIDE, aux

    def release_quick(self) -> Page:
        return self.page(RELEASE_QUICK_PAGE)

    def release_full(self) -> Page:
        desc = RELEASE_FULL_DESC
        rows = self.u64(desc + 0x10)
        events = self.u64(desc + 0x18)
        count = self.u32(desc + 0x20) & 0xFFFF
        return Page(RELEASE_FULL_PAGE, 0, desc, rows, events, 0, count,
                    tuple(self.row(rows + i * ROW_STRIDE) for i in range(count)))

    # --------------------------------------------------------------- reports
    def bucket_pages(self) -> Dict[int, List[str]]:
        by_bucket: Dict[int, List[str]] = {}
        for record in self.map_records():
            by_bucket.setdefault(record.bucket_page, []).append(
                f"{record.item_id:04x}->{record.catalog_id:04x}")
        return {key: sorted(value) for key, value in sorted(by_bucket.items())}

    def child_item_buckets(self) -> Dict[str, Optional[int]]:
        """Return the bucket page for each new child item, or None."""
        lookup = {record.item_id: record.bucket_page for record in self.map_records()}
        return {name: lookup.get(item) for name, item in NEW_CHILD_ITEMS.items()}

    def report(self) -> dict:
        pages = {}
        for pid, page in self.mymenu_pages().items():
            pages[hex(pid)] = {
                "descriptor": hex(page.descriptor),
                "count": page.count,
                "catalog_ids": [hex(row.item_id) for row in page.rows],
                "labels": [hex(row.label) for row in page.rows],
            }
        records = self.map_records()
        imenu = {}
        for pid in (IMENU_PHOTO, IMENU_MOVIE):
            page, rows_end, aux = self.imenu(pid)
            imenu[hex(pid)] = {
                "count": page.count,
                "rows_ptr": hex(page.rows_ptr),
                "rows_end": hex(rows_end),
                "aux_ptr": hex(aux),
                "slack_bytes": aux - rows_end,
                "item_ids": [hex(row.item_id) for row in page.rows],
            }
        count, entries = self.list_state()
        quick = self.release_quick()
        full = self.release_full()
        return {
            "image": self.name,
            "mymenu_pages": pages,
            "mymenu_records": {
                "groups": MAP_GROUPS,
                "records": len(records),
                "buckets": {hex(k): v for k, v in self.bucket_pages().items()},
                "record_ids": {hex(r.record_id): {
                    "item": hex(r.item_id), "catalog": hex(r.catalog_id),
                    "bucket": hex(r.bucket_page), "target": hex(r.target_page),
                    "flags": r.flags,
                } for r in records},
            },
            "persistence": {
                "select_prop": hex(LIST_PROP_SELECT),
                "my_menu_prop": hex(LIST_PROP_MY_MENU),
                "recent_prop": hex(LIST_PROP_RECENT),
                "bytes": LIST_BYTES,
                "slots": LIST_ENTRIES,
                "state_va": hex(LIST_STATE),
                "runtime_count": count,
                "runtime_entries": [hex(v) for v in entries],
            },
            "imenu": imenu,
            "release_quick": {
                "page": hex(RELEASE_QUICK_PAGE),
                "count": quick.count,
                "rows": [{"item": hex(r.item_id), "label": hex(r.label),
                          "icon": hex(r.icon)} for r in quick.rows],
            },
            "release_full": {
                "page": hex(RELEASE_FULL_PAGE),
                "count": full.count,
                "rows": [{"item": hex(r.item_id), "label": hex(r.label),
                          "icon": hex(r.icon)} for r in full.rows],
            },
            "new_child_buckets": self.child_item_buckets(),
        }


def load(path) -> Image:
    return Image.load(path)
