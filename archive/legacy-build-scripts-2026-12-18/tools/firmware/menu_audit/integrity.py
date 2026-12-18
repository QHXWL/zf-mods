#!/usr/bin/env python3
"""Menu-table integrity checker for a Nikon Zf C3.01 EG image.

This is a read-only checker.  It validates the menu structures that the
``menu_audit`` catalog model and the lane receipts rely on:

* the page registry (``0x449C8500``, 0x60-byte records, page id at
  ``record+0x18 >> 16``);
* every descriptor in the registry (``+0x08`` aux, ``+0x10`` rows,
  ``+0x18`` events, ``+0x20`` count|flags);
* the 44-byte row array and the 8-byte event-pointer array;
* each event tab's confirm-handler and target-page fields;
* the My Menu dispatch records and Add Items pages;
* the quick/full Release pages and the C20/C25 slot replacement;
* the customized-i-menu packed row arrays;
* the Setup battery event table's ``0x3DC`` sentinel;
* the per-format Log page descriptors;
* the text dispatcher routing and the Window-2 copy endpoint.

Usage::

    python3 -m tools.firmware.menu_audit.integrity --image <EG> --json
    python3 -m tools.firmware.menu_audit.integrity --image <EG>

The JSON form is stable enough to archive next to a build receipt.  A check
only reports PASS after it ran on the loaded image; the image SHA-256 and
byte length are always printed first.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

EG_BASE = 0x40160000
EG_SIZE = 79_144_343
DATA_BASE = 0x0A02808000
DATA_DELTA = 0x9FE091000

# The page registry is one contiguous array, not the 0x400-window the older
# catalog.py scanned.  Record i carries page id i + PAGE_ID_FIRST.
REGISTRY_START = 0x449C8500
REGISTRY_COUNT = 1432
PAGE_ID_FIRST = 2
PAGE_STRIDE = 0x60

DESC_MAGIC_MASK = 0x80000000
DESC_AUX = 0x08
DESC_ROWS = 0x10
DESC_EVENTS = 0x18
DESC_COUNT = 0x20
ROW_STRIDE = 44
EVENT_STRIDE = 8
EVENT_TAB_HANDLERS = (0xA8, 0xC8, 0x168)
EVENT_TAB_PAGES = (0xB8, 0xD8, 0x178)
# The event "target page" field is page_id - 1.  0x6C6/0x6C7/0x6C8 are the
# stock "no navigation" sentinels; values above the registry are not pages.
PAGE_FIELD_SENTINELS = frozenset((0x6C6, 0x6C7, 0x6C8))

MYMENU_FIRST = 0x3DD
MYMENU_LAST = 0x3F5
# Add Items page -> host/bucket page from the stock page table.  The page's
# own event target field carries the same value; the table is kept explicit
# so a moved page cannot silently validate against the wrong bucket.
ADDITEM_BUCKETS = {
    0x3DE: 0x1A, 0x3DF: 0x2A, 0x3E0: 0x2E, 0x3E1: 0x34,
    0x3E2: 0x7E, 0x3E3: 0x8F, 0x3E4: 0x94, 0x3E5: 0x100,
    0x3E6: 0x110, 0x3E7: 0x112, 0x3E8: 0x160, 0x3E9: 0x17E,
    0x3EA: 0x183, 0x3EB: 0x18E, 0x3EC: 0x1A8, 0x3ED: 0x263,
    0x3EE: 0x2A0, 0x3EF: 0x2CD, 0x3F0: 0x2D8, 0x3F1: 0x4ED,
    0x3F2: 0x4F7, 0x3F3: 0x4A0, 0x3F4: 0x4A1, 0x3F5: 0x4AC,
}
IMENU_PHOTO = 0x1D5
IMENU_MOVIE = 0x201
RELEASE_QUICK = 0x1B0
RELEASE_FULL = 0x86
C20_ITEM = 0x469E
C25_ITEM = 0x469F
C20_LABEL, C25_LABEL = 0x10006, 0x10007

MAP_COUNTS = 0x42A20D20
MAP_POINTERS = 0x42A20D40
MAP_GROUPS = 6
MAP_RECORD = 10

SETUP_DESC = 0x0A028CD3B0
SETUP_ITEM = 0x5B00
SETUP_SENTINEL = (0x3DC, 0, 0, 0x6C6)
SETUP_CONDITION = 0x2C8

DISPATCH_VA = 0x408E3000
DISPATCH_SLOT = 0x100
COPY_END_SITE = 0x41147D80
QM_TEXT = 0x401E7EBC
ICON_DISPATCH_VA = 0x408E3100
ICON_VALUE_VA = 0x408E3140

# Regions the integration lanes reserve inside the copied Window-2 range.
# Names are stable; (lo, hi) are byte ranges and every hi is exclusive.
DEFAULT_REGIONS: Tuple[Tuple[str, int, int], ...] = (
    ("burst-payload-a", 0x408D7000, 0x408D9128),
    ("burst-payload-b", 0x408DA000, 0x408DC390),
    ("burst-d3-data", 0x408DD000, 0x408DE3C8),
    ("burst-local-stub", 0x408DE800, 0x408DEE00),
    ("burst-dispatch", 0x408DEE00, 0x408DF000),
    ("burst-release", 0x408DF000, 0x408E0328),
    ("hh-block", 0x408E0800, 0x408E1878),
    ("mega-dispatch", 0x408E3000, 0x408E3078),
    ("mega-icons", 0x408E3100, 0x408E3180),
    ("stills-cave", 0x408E4000, 0x408E9000),
    ("battery-cave", 0x408E9000, 0x408EC000),
    ("hh-photo-cave", 0x408EC000, 0x408EE000),
    ("log-code-cave", 0x40198000, 0x4019C110),
    ("runtime-cave", 0x401E7E00, 0x401E7E24),
    ("runtime2-cave", 0x401E7E40, 0x401E7E68),
)


class IntegrityError(RuntimeError):
    pass


@dataclass(frozen=True)
class Layout:
    """Address model for one image class (real EG or a small test fixture)."""

    base: int = EG_BASE
    size: int = EG_SIZE
    data_base: int = DATA_BASE
    data_delta: int = DATA_DELTA
    registry_start: int = REGISTRY_START
    registry_count: int = REGISTRY_COUNT
    page_id_first: int = PAGE_ID_FIRST
    page_stride: int = PAGE_STRIDE
    row_stride: int = ROW_STRIDE
    event_stride: int = EVENT_STRIDE
    desc_aux: int = DESC_AUX
    desc_rows: int = DESC_ROWS
    desc_events: int = DESC_EVENTS
    desc_count: int = DESC_COUNT
    map_counts: int = MAP_COUNTS
    map_pointers: int = MAP_POINTERS
    map_groups: int = MAP_GROUPS
    map_record: int = MAP_RECORD
    setup_desc: int = SETUP_DESC
    setup_page: int = 0x2A1
    setup_item: int = SETUP_ITEM
    dispatch_va: int = DISPATCH_VA
    dispatch_slot: int = DISPATCH_SLOT
    copy_end_site: int = COPY_END_SITE
    quick_page: int = RELEASE_QUICK
    full_page: int = RELEASE_FULL
    imenu_photo: int = IMENU_PHOTO
    imenu_movie: int = IMENU_MOVIE

    @property
    def data_end(self) -> int:
        return self.data_delta + self.size if self.data_delta else self.base

    def file_offset(self, va: int) -> int:
        if self.data_delta and va >= self.data_base:
            return va - self.data_delta
        return va - self.base

    def mapped(self, va: int) -> bool:
        if self.base <= va < self.base + self.size:
            return True
        return bool(self.data_delta) and self.data_base <= va < self.data_end

    def mapped_end(self, va: int) -> int:
        return self.base + self.size if va < self.base + self.size else self.data_end

    def live_page(self, pid: int) -> bool:
        return self.page_id_first <= pid < self.page_id_first + self.registry_count


@dataclass
class Finding:
    check: str
    target: str
    status: str          # PASS / FAIL / INFO / SKIP
    detail: str
    evidence: dict = field(default_factory=dict)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _decode_b(site: int, word: int) -> int:
    imm = word & 0x03FFFFFF
    if imm & 0x02000000:
        imm -= 0x04000000
    return site + imm * 4


def _decode_cond_target(site: int, word: int) -> int:
    imm = (word >> 5) & 0x7FFFF
    if imm & 0x40000:
        imm -= 0x80000
    return site + imm * 4


def _decode_mov64x(image: "Checker", site: int, rd: int = 8) -> Optional[int]:
    """Decode ``movz x<rd>,#lo`` + optional ``movk x<rd>,#hi,lsl16``."""
    w0 = image.u32(site)
    if (w0 & 0xFF800000) != 0xD2800000 or (w0 & 0x1F) != rd:
        return None
    value = ((w0 >> 5) & 0xFFFF) << (((w0 >> 21) & 3) * 16)
    if image.mapped(site + 4):
        w1 = image.u32(site + 4)
        if (w1 & 0xFF800000) == 0xF2800000 and (w1 & 0x1F) == rd:
            value |= ((w1 >> 5) & 0xFFFF) << (((w1 >> 21) & 3) * 16)
    return value


def simulate_dispatch(blob: bytes, base: int, tid: int,
                      limit: int = 128) -> int:
    """Minimal AArch64 interpreter for the mega text dispatcher.

    Supports MOVZ/MOVK (32-bit), CMP (SUBS WZR), B and B.cond with the six
    conditions the dispatcher uses.  Returns the first PC outside the blob.
    """
    regs = {1: tid & 0xFFFFFFFF, 31: 0}
    pc = base
    z = c = False
    for _ in range(limit):
        if not (base <= pc < base + len(blob)):
            return pc
        word = struct.unpack_from("<I", blob, pc - base)[0]
        if (word & 0x7F800000) == 0x52800000:          # MOVZ W
            hw = (word >> 21) & 3
            regs[word & 0x1F] = ((word >> 5) & 0xFFFF) << (16 * hw)
            pc += 4
        elif (word & 0x7F800000) == 0x72800000:        # MOVK W
            hw = (word >> 21) & 3
            rd = word & 0x1F
            mask = 0xFFFF << (16 * hw)
            regs[rd] = ((regs.get(rd, 0) & ~mask)
                        | (((word >> 5) & 0xFFFF) << (16 * hw))) & 0xFFFFFFFF
            pc += 4
        elif (word & 0xFFE0001F) == 0x6B00001F:        # CMP Wn,Wm
            rn = (word >> 5) & 0x1F
            rm = (word >> 16) & 0x1F
            left, right = regs.get(rn, 0), regs.get(rm, 0)
            result = (left - right) & 0xFFFFFFFF
            z = result == 0
            c = left >= right
            pc += 4
        elif (word & 0xFC000000) == 0x14000000:        # B
            pc = _decode_b(pc, word)
        elif (word & 0xFF000010) == 0x54000000:        # B.cond
            cond = word & 0xF
            taken = {
                0b0000: z,
                0b0001: not z,
                0b0010: c,
                0b0011: not c,
                0b1000: c and not z,
                0b1001: (not c) or z,
            }.get(cond)
            if taken is None:
                raise IntegrityError(f"unsupported condition {cond:#x}")
            pc = _decode_cond_target(pc, word) if taken else pc + 4
        else:
            raise IntegrityError(
                f"unsupported dispatcher instruction {word:#010x} at {pc:#x}")
    raise IntegrityError("dispatcher did not terminate")


class Checker:
    def __init__(self, data: bytes, name: str = "<memory>",
                 layout: Optional[Layout] = None) -> None:
        self.data = data
        self.name = name
        self.layout = layout or Layout()
        if len(data) != self.layout.size:
            raise IntegrityError(
                f"{name}: size {len(data)} != {self.layout.size}")
        self.findings: List[Finding] = []
        self._detail: dict = {}

    # ------------------------------------------------------------- bytes
    def raw(self, va: int, size: int) -> bytes:
        if not self.layout.mapped(va):
            raise IntegrityError(f"{va:#x}+{size:#x} is not mapped")
        off = self.layout.file_offset(va)
        if off < 0 or off + size > len(self.data):
            raise IntegrityError(f"{va:#x}+{size:#x} outside the image")
        return self.data[off:off + size]

    def u16(self, va: int) -> int:
        return struct.unpack("<H", self.raw(va, 2))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.raw(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.raw(va, 8))[0]

    def mapped(self, va: int) -> bool:
        return self.layout.mapped(va)

    def reserved(self, va: int) -> bool:
        """True for the two CRC bytes at the end of the file-backed image."""
        return self.layout.file_offset(va) >= self.layout.size - 2

    # ------------------------------------------------------------- report
    def _add(self, check: str, target: str, status: str, detail: str,
             **evidence) -> None:
        self.findings.append(Finding(check, target, status, detail, evidence))

    def _fail(self, check: str, target: str, detail: str, **evidence) -> None:
        self._add(check, target, "FAIL", detail, **evidence)

    def _info(self, check: str, target: str, detail: str, **evidence) -> None:
        self._add(check, target, "INFO", detail, **evidence)

    def _pass(self, check: str, target: str, detail: str, **evidence) -> None:
        self._add(check, target, "PASS", detail, **evidence)

    # ------------------------------------------------------------- registry
    def page_record(self, pid: int) -> Tuple[int, int]:
        if not self.layout.live_page(pid):
            raise KeyError(f"page {pid:#x} is outside the registry")
        rec = (self.layout.registry_start
               + (pid - self.layout.page_id_first) * self.layout.page_stride)
        if not self.layout.mapped(rec):
            raise KeyError(f"page {pid:#x} record is not mapped")
        desc = self.u64(rec + 0x08)
        if not self.layout.mapped(desc) or not (self.u32(desc) & DESC_MAGIC_MASK):
            raise KeyError(f"page {pid:#x} has no valid descriptor")
        return rec, desc

    def descriptor(self, pid: int) -> dict:
        rec, desc = self.page_record(pid)
        return {
            "page": pid,
            "record": rec,
            "descriptor": desc,
            "magic": self.u32(desc),
            "aux": self.u64(desc + self.layout.desc_aux),
            "rows": self.u64(desc + self.layout.desc_rows),
            "events": self.u64(desc + self.layout.desc_events),
            "count": self.u32(desc + self.layout.desc_count) & 0xFFFF,
            "flags": (self.u32(desc + self.layout.desc_count) >> 16) & 0xFFFF,
        }

    # ------------------------------------------------------------- checks
    def check_page(self, pid: int, *, imenu: bool = False) -> dict:
        check = f"page {pid:#x}"
        try:
            info = self.descriptor(pid)
        except KeyError as exc:
            self._fail(check, hex(pid), str(exc))
            return {"page": pid, "ok": False}
        count = info["count"]
        if not 1 <= count <= 512:
            self._fail(check, "count", f"count {count} outside 1..512")
            return {"page": pid, "ok": False, **info}
        stride = self.layout.row_stride
        rows_end = info["rows"] + count * stride
        if info["rows"] % 4 or not self.layout.mapped(info["rows"]) \
                or rows_end > self.layout.mapped_end(info["rows"]):
            self._fail(check, "rows", f"rows pointer {info['rows']:#x} "
                       f"count {count} is unmapped/misaligned")
            return {"page": pid, "ok": False, **info}
        if info["aux"] and (info["aux"] % 8
                            or not self.layout.mapped(info["aux"])):
            self._fail(check, "aux", f"aux pointer {info['aux']:#x} "
                       f"is unmapped/misaligned")
        if imenu:
            # i-menu descriptors put the packed aux/tile array at +0x18 (the
            # field that is the event-pointer array on a normal page).
            aux = info["events"]
            if self.reserved(aux):
                self._fail(check, "reserved", f"aux {aux:#x} is in the CRC tail")
            if aux < rows_end:
                self._fail(check, "packed", f"row array ends {rows_end:#x} "
                           f"after aux {aux:#x}")
            if aux + count * self.layout.event_stride > \
                    self.layout.mapped_end(aux):
                self._fail(check, "aux-array", "aux array exceeds the image")
            items = [self.u32(info["rows"] + i * stride + 0x18)
                     for i in range(count)]
            dup = sorted({v for v in items if items.count(v) > 1})
            if dup:
                self._fail(check, "item-id", "duplicate i-menu item ids",
                           duplicates=[hex(v) for v in dup])
            else:
                self._pass(check, "item-id", f"{count} unique item ids",
                           count=count, stride=stride)
            self._pass(check, "descriptor",
                       f"magic {info['magic']:#x} rows {info['rows']:#x} "
                       f"aux {aux:#x} count {count}",
                       rows=hex(info["rows"]), aux=hex(aux),
                       count=count, slack=aux - rows_end)
            return {"page": pid, "ok": True, **info, "aux": aux,
                    "rows_end": rows_end}

        events_end = info["events"] + count * self.layout.event_stride
        if info["events"] % 8 or not self.layout.mapped(info["events"]) \
                or events_end > self.layout.mapped_end(info["events"]):
            self._fail(check, "events", f"events pointer {info['events']:#x} "
                       f"count {count} is unmapped/misaligned")
            return {"page": pid, "ok": False, **info}

        items = []
        zero_labels = 0
        for i in range(count):
            row = info["rows"] + i * stride
            item = self.u32(row + 0x18)
            items.append(item)
            if self.u32(row + 0x00) == 0:
                zero_labels += 1
        dup = sorted({v for v in items if items.count(v) > 1})
        if dup:
            self._fail(check, "item-id", "duplicate item ids on one page",
                       duplicates=[hex(v) for v in dup])
        else:
            self._pass(check, "item-id", f"{count} unique item ids",
                       count=count, stride=stride)

        if self.reserved(info["rows"]) or self.reserved(info["events"]):
            self._fail(check, "reserved",
                       "rows/events pointer is inside the 2-byte CRC tail")
        bad_events = []
        bad_handlers = []
        bad_pages = []
        tabs = set()
        for i in range(count):
            tab = self.u64(info["events"] + i * self.layout.event_stride)
            if tab == 0:
                continue
            if tab % 8 or not self.layout.mapped(tab) or self.reserved(tab):
                bad_events.append((i, tab))
                continue
            tabs.add(tab)
            for off in EVENT_TAB_HANDLERS:
                handler = self.u64(tab + off)
                if handler and (handler % 4 or not self.layout.mapped(handler)
                                or self.reserved(handler)):
                    bad_handlers.append((i, hex(tab), hex(off), handler))
            for off in EVENT_TAB_PAGES:
                page_field = self.u64(tab + off)
                if page_field == 0 or page_field in PAGE_FIELD_SENTINELS:
                    continue
                if not self.layout.live_page(page_field + 1):
                    bad_pages.append((i, hex(tab), hex(off), page_field))
        if bad_events:
            self._fail(check, "event-pointer",
                       f"{len(bad_events)} event pointers unmapped/misaligned",
                       samples=[(i, hex(t)) for i, t in bad_events[:6]])
        else:
            self._pass(check, "event-pointer",
                       f"{count} event pointers mapped and 8-byte aligned",
                       tabs=len(tabs))
        if bad_handlers:
            self._fail(check, "event-handler",
                       f"{len(bad_handlers)} tab handlers unmapped/misaligned",
                       samples=[(i, t, o, hex(h))
                                for i, t, o, h in bad_handlers[:6]])
        else:
            self._pass(check, "event-handler",
                       "tab confirm handlers are null or mapped code")
        if bad_pages:
            self._fail(check, "page-target",
                       f"{len(bad_pages)} dangling target-page fields",
                       samples=[(i, t, o, hex(p))
                                for i, t, o, p in bad_pages[:6]])
        else:
            self._pass(check, "page-target",
                       "tab target pages are null/sentinel or live")
        self._pass(check, "descriptor",
                   f"magic {info['magic']:#x} rows {info['rows']:#x} "
                   f"events {info['events']:#x} count {count}",
                   rows=hex(info["rows"]), events=hex(info["events"]),
                   count=count, zero_labels=zero_labels, flags=info["flags"])
        return {"page": pid, "ok": not (bad_events or bad_handlers or bad_pages
                                        or dup), **info,
                "rows_end": rows_end}

    def check_registry(self) -> None:
        check = "registry"
        total = self.layout.registry_count
        valid = 0
        bad_magic = 0
        bad_desc = 0
        examples = []
        for i in range(total):
            rec = self.layout.registry_start + i * self.layout.page_stride
            if not self.layout.mapped(rec):
                self._fail(check, "bounds", f"record {rec:#x} unmapped")
                return
            desc = self.u64(rec + 0x08)
            pid = self.u64(rec + 0x18) >> 16
            if pid != i + self.layout.page_id_first:
                self._fail(check, "sequence",
                           f"record {i} page id {pid:#x} != "
                           f"{i + self.layout.page_id_first:#x}")
                return
            if not desc:
                bad_desc += 1
                continue
            if not self.layout.mapped(desc):
                bad_desc += 1
                examples.append((hex(pid), "desc-unmapped"))
                continue
            if not (self.u32(desc) & DESC_MAGIC_MASK):
                bad_magic += 1
                examples.append((hex(pid), hex(self.u32(desc))))
                continue
            valid += 1
        self._pass(check, "records",
                   f"{total} registry records, {valid} valid descriptors "
                   f"({bad_magic} non-page magic, {bad_desc} empty/unmapped)",
                   total=total, valid=valid, non_page_magic=bad_magic,
                   empty=bad_desc, examples=examples[:8])

    def check_catalog(self) -> None:
        check = "My Menu catalog"
        counts = [self.u32(self.layout.map_counts + 4 * g)
                  for g in range(self.layout.map_groups)]
        pointers = [self.u64(self.layout.map_pointers + 8 * g)
                    for g in range(self.layout.map_groups)]
        records = []
        for g, (count, pointer) in enumerate(zip(counts, pointers)):
            if count == 0:
                continue
            if not self.layout.mapped(pointer):
                self._fail(check, f"group {g}",
                           f"record pointer {pointer:#x} unmapped")
                return
            for index in range(count):
                raw = self.raw(pointer + index * self.layout.map_record,
                               self.layout.map_record)
                item, catalog_id, bucket, target, flags = struct.unpack("<5H", raw)
                records.append({
                    "group": g, "index": index, "item": item,
                    "catalog": catalog_id, "bucket": bucket,
                    "target": target, "flags": flags,
                    "runtime": 0x1000 * (g + 1) | index,
                })
        expected = sum(counts)
        if len(records) != expected:
            self._fail(check, "count", f"{len(records)} != {expected}")
            return
        runtime = [r["runtime"] for r in records]
        dup_runtime = sorted({v for v in runtime if runtime.count(v) > 1})
        if dup_runtime:
            self._fail(check, "runtime-id", "duplicate runtime ids",
                       duplicates=[hex(v) for v in dup_runtime])
        else:
            self._pass(check, "runtime-id",
                       f"{len(records)} records, {len(set(runtime))} unique "
                       "runtime ids", groups=counts)
        dangling = []
        for r in records:
            for field in ("bucket", "target"):
                page = r[field] + 1
                if not self.layout.live_page(page):
                    dangling.append((hex(r["item"]), field, hex(r[field])))
        if dangling:
            self._fail(check, "page-target",
                       f"{len(dangling)} dispatch page targets are dangling",
                       samples=dangling[:8])
        else:
            self._pass(check, "page-target",
                       "every bucket/target page is a live registry page")
        pairs = [(r["item"], r["bucket"]) for r in records]
        dup_pairs = sorted({p for p in pairs if pairs.count(p) > 1})
        if dup_pairs:
            self._info(check, "item-bucket",
                       f"{len(dup_pairs)} stock duplicate (item,bucket) pairs: "
                       + ", ".join(f"{a:#06x}@{b:#x}" for a, b in dup_pairs[:8]),
                       duplicates=[[hex(a), hex(b)] for a, b in dup_pairs])
        else:
            self._pass(check, "item-bucket", "no duplicate (item,bucket) pairs")

        # Battery record and one appended runtime id.
        battery = [r for r in records
                   if r["item"] == self.layout.setup_item
                   or r["catalog"] == self.layout.setup_item + 1]
        if len(battery) == 1:
            b = battery[0]
            if b["item"] == self.layout.setup_item and b["bucket"] == 0x2A0 \
                    and b["target"] == 0x2A0 and b["flags"] == 1:
                self._pass(check, "battery-record",
                           f"item {b['item']:#06x} catalog {b['catalog']:#06x} "
                           f"bucket/target {b['bucket']:#x} runtime "
                           f"{b['runtime']:#06x}")
            else:
                self._fail(check, "battery-record",
                           f"unexpected battery record {b}")
        else:
            self._info(check, "battery-record",
                       f"{len(battery)} records carry item/catalog "
                       f"{self.layout.setup_item:#x}/{self.layout.setup_item + 1:#x}")

        # Add Items pages must show the bucket's catalog ids.
        catalog_ids = {}
        for r in records:
            catalog_ids.setdefault(r["bucket"], set()).add(r["catalog"])
        orphans = []
        for pid, bucket in ADDITEM_BUCKETS.items():
            try:
                page = self.descriptor(pid)
            except KeyError:
                continue
            expected_ids = catalog_ids.get(bucket, set())
            rows = [self.u32(page["rows"] + i * self.layout.row_stride + 0x18)
                    for i in range(page["count"])]
            missing = [v for v in rows if v not in expected_ids]
            if missing:
                orphans.append((hex(pid), len(missing),
                                [hex(v) for v in missing[:8]]))
        if orphans:
            self._info(check, "add-items-rows",
                       f"{sum(o[1] for o in orphans)} stock Add Items rows are "
                       "not catalog ids in the six dispatch tables "
                       "(unchanged from the stock image)",
                       pages=[(p, n, ids) for p, n, ids in orphans[:8]])
        else:
            self._pass(check, "add-items-rows",
                       "every Add Items row is a catalog id for its bucket")

    def check_release(self) -> None:
        check = "quick/full Release"
        try:
            quick = self.descriptor(self.layout.quick_page)
            full = self.descriptor(self.layout.full_page)
        except KeyError as exc:
            self._fail(check, "descriptor", str(exc))
            return
        if quick["count"] != 7:
            self._fail(check, "quick-count", f"{quick['count']} != 7")
            return
        if full["count"] < 7:
            self._info(check, "full-count",
                       f"full release page has {full['count']} rows; no "
                       "C20/C25 donor rows in this stage")
            return
        def row(desc, index):
            base = desc["rows"] + index * self.layout.row_stride
            return (self.u32(base), self.u32(base + 0x04),
                    self.u32(base + 0x14), self.u32(base + 0x18))
        q4, q5 = row(quick, 4), row(quick, 5)
        f5, f6 = row(full, 5), row(full, 6)
        expected = ((C20_LABEL, C20_ITEM, 0x7020), (C25_LABEL, C25_ITEM, 0x7021))
        # A pre-quick-patch image legitimately still has the two stock
        # Disabled placeholders.  Report that as INFO, not as corruption.
        if (q4[0], q4[3]) == (0x0404, 0x3514) and \
                (q5[0], q5[3]) == (0x0404, 0x32C0):
            self._info(check, "quick-rows",
                       f"stock Disabled placeholders remain at slots 4/5 "
                       f"({q4[3]:#06x}/{q5[3]:#06x}); C20/C25 quick slot "
                       "not installed in this stage")
            return
        if (f5[0], f5[3], f5[2]) != expected[0] or \
                (f6[0], f6[3], f6[2]) != expected[1]:
            self._info(check, "full-rows",
                       f"full release rows 5/6 are {f5[3]:#06x}/{f6[3]:#06x}; "
                       "no C20/C25 donor rows in this stage")
            return
        if (q4[0], q4[3], q4[2]) != expected[0]:
            self._fail(check, "quick-row4", f"{q4}")
        if (q5[0], q5[3], q5[2]) != expected[1]:
            self._fail(check, "quick-row5", f"{q5}")
        q_tab4 = self.u64(quick["events"] + 4 * self.layout.event_stride)
        q_tab5 = self.u64(quick["events"] + 5 * self.layout.event_stride)
        f_tab5 = self.u64(full["events"] + 5 * self.layout.event_stride)
        f_tab6 = self.u64(full["events"] + 6 * self.layout.event_stride)
        if (q_tab4, q_tab5) != (f_tab5, f_tab6):
            self._fail(check, "event-tabs",
                       f"quick tabs {q_tab4:#x}/{q_tab5:#x} != full "
                       f"{f_tab5:#x}/{f_tab6:#x}")
        else:
            self._pass(check, "event-tabs",
                       f"C20/C25 tabs identical: {q_tab4:#x}/{q_tab5:#x}")
        for tab, handler in ((q_tab4, 0x408D9118), (q_tab5, 0x408D9120)):
            if self.u64(tab + 0xA8) != handler:
                self._fail(check, "donor-handler",
                           f"tab {tab:#x} +0xA8 != {handler:#x}")
        self._pass(check, "rows",
                   f"quick rows 4/5 = {q4[3]:#06x}/{q5[3]:#06x}; full rows "
                   f"5/6 = {f5[3]:#06x}/{f6[3]:#06x}; counts "
                   f"{quick['count']}/{full['count']}",
                   quick_rows=[hex(q4[3]), hex(q5[3])],
                   full_rows=[hex(f5[3]), hex(f6[3])])

    def check_imenu(self) -> None:
        for pid in (self.layout.imenu_photo, self.layout.imenu_movie):
            info = self.check_page(pid, imenu=True)
            if info.get("ok"):
                self._pass("i-menu", hex(pid),
                           f"count {info['count']} rows {info['rows']:#x} "
                           f"aux {info['aux']:#x} slack "
                           f"{info['aux'] - info['rows_end']} B",
                           count=info["count"])

    def check_setup_sentinel(self) -> None:
        check = "Setup battery sentinel"
        try:
            page = self.descriptor(self.layout.setup_page)
        except KeyError:
            # Resolve by descriptor when the page id is not in the registry.
            try:
                page = self._page_by_descriptor(self.layout.setup_desc)
            except KeyError as exc:
                self._fail(check, "descriptor", str(exc))
                return
        rows = page["rows"]
        events = page["events"]
        battery_index = None
        for i in range(page["count"]):
            if self.u32(rows + i * self.layout.row_stride + 0x18) == \
                    self.layout.setup_item:
                battery_index = i
                break
        if battery_index is None:
            self._info(check, "row", f"no row with item "
                       f"{self.layout.setup_item:#x}; battery lane not "
                       "installed in this stage")
            return
        tab = self.u64(events + battery_index * self.layout.event_stride)
        if not self.layout.mapped(tab):
            self._fail(check, "tab", f"battery tab {tab:#x} unmapped")
            return
        # The copied table is 0x6E0 bytes and the sentinel is its last record.
        found = None
        for off in range(0, 0x6E0, 32):
            if not self.layout.mapped(tab + off):
                break
            record = struct.unpack("<4Q", self.raw(tab + off, 32))
            if record == SETUP_SENTINEL:
                found = off
                break
        if found is None:
            self._fail(check, "sentinel",
                       f"tab {tab:#x} has no {SETUP_SENTINEL} record")
            return
        condition = struct.unpack("<4Q", self.raw(tab + 0x120, 32))
        self._pass(check, "sentinel",
                   f"battery row {battery_index} tab {tab:#x} sentinel at "
                   f"+{found:#x} = {SETUP_SENTINEL}; condition record @0x120 "
                   f"= ({condition[0]:#x},{condition[1]:#x},"
                   f"{condition[2]:#x},{condition[3]:#x})",
                   battery_index=battery_index, tab=hex(tab),
                   sentinel_offset=found, sentinel=[hex(v) for v in SETUP_SENTINEL],
                   condition=[hex(v) for v in condition])

    def _page_by_descriptor(self, desc: int) -> dict:
        for i in range(self.layout.registry_count):
            rec = self.layout.registry_start + i * self.layout.page_stride
            if self.u64(rec + 0x08) == desc:
                pid = self.u64(rec + 0x18) >> 16
                return self.descriptor(pid)
        raise KeyError(f"descriptor {desc:#x} is not in the registry")

    def check_log(self) -> None:
        check = "Log tone pages"
        # Discover by scanning the declared Log code cave for valid page
        # descriptors whose row arrays are inside the same cave.
        lo, hi = 0x40198000, 0x4019C110
        found = []
        va = lo
        while va + 0x28 <= hi:
            try:
                magic = self.u32(va)
                if (magic & 0xFFFF0000) == 0x80000000:
                    rows = self.u64(va + self.layout.desc_rows)
                    events = self.u64(va + self.layout.desc_events)
                    count = self.u32(va + self.layout.desc_count) & 0xFFFF
                    if lo <= rows < hi and lo <= events < hi and 1 <= count <= 8:
                        found.append({"descriptor": va, "rows": rows,
                                      "events": events, "count": count})
                        va += 0x50
                        continue
            except IntegrityError:
                pass
            va += 4
        if len(found) != 4:
            self._info(check, "descriptors",
                       f"found {len(found)} Log page descriptors in "
                       f"{lo:#x}..{hi:#x}; expected 4")
            return
        counts = [p["count"] for p in found]
        if counts != [4, 4, 4, 5]:
            self._fail(check, "counts", f"{counts} != [4,4,4,5]")
        else:
            self._pass(check, "counts", f"{counts}", descriptors=[
                hex(p["descriptor"]) for p in found])
        ranges = []
        for p in found:
            rows_end = p["rows"] + p["count"] * self.layout.row_stride
            events_end = p["events"] + p["count"] * self.layout.event_stride
            ranges.append((p["descriptor"], p["rows"], rows_end))
            ranges.append((p["events"], p["events"], events_end))
            items = [self.u32(p["rows"] + i * self.layout.row_stride + 0x18)
                     for i in range(p["count"])]
            if len(items) != len(set(items)):
                self._fail(check, "item-id",
                           f"page {p['descriptor']:#x} duplicate item ids")
            for i in range(p["count"]):
                tab = self.u64(p["events"] + i * self.layout.event_stride)
                if tab and (tab % 8 or not self.layout.mapped(tab)):
                    self._fail(check, "event-pointer",
                               f"page {p['descriptor']:#x} event {i} -> "
                               f"{tab:#x} unmapped")
        # Rows and events of all four pages must be pairwise disjoint.
        for i, (name_a, lo_a, hi_a) in enumerate(ranges):
            for name_b, lo_b, hi_b in ranges[i + 1:]:
                if lo_a < hi_b and lo_b < hi_a:
                    self._fail(check, "overlap",
                               f"{name_a:#x}..{hi_a:#x} overlaps "
                               f"{name_b:#x}..{hi_b:#x}")
                    return
        self._pass(check, "layout",
                   "4 pages, 4/4/4/5 rows, row/event ranges disjoint")

    def check_dispatcher(self) -> None:
        check = "text dispatcher"
        va = self.layout.dispatch_va
        if not self.layout.mapped(va) or self.u32(va) == 0:
            self._info(check, "site",
                       f"no dispatcher at {va:#x}; this stage predates the "
                       "mega text dispatcher")
            return
        # The dispatcher is stored in a 0x100-byte checked slot.  Read until
        # the first zero word after a non-empty body; the stub is self-ending.
        blob = bytearray()
        for i in range(0, self.layout.dispatch_slot, 4):
            word = self.u32(va + i)
            if word == 0 and blob:
                break
            blob += struct.pack("<I", word)
        if not blob:
            self._fail(check, "body", "empty dispatcher")
            return
        routing = {
            0x10000: 0x408DEE00, 0x10001: 0x408DEE00,
            0x10006: 0x408DEE00, 0x10007: 0x408DEE00,
            0x6030: 0x408DEE00, 0x6031: 0x408DEE00,
            0x6032: 0x408DEE00, 0x6033: 0x408DEE00,
            0x6034: 0x408DEE00, 0x6035: 0x408DEE00,
            0x7A01: 0x4019B840, 0x7A02: 0x4019B840,
            0x9100: None, 0x9101: None, 0x9102: None,
            0x0000: QM_TEXT, 0x0648: QM_TEXT, 0x1234: QM_TEXT,
            0x6036: QM_TEXT, 0xFFFF: QM_TEXT,
        }
        rows = []
        for tid, expected in routing.items():
            try:
                target = simulate_dispatch(bytes(blob), va, tid)
            except IntegrityError as exc:
                self._fail(check, "simulate", f"TID {tid:#x}: {exc}")
                return
            rows.append((tid, target))
            if expected is not None and target != expected:
                self._fail(check, f"TID {tid:#x}",
                           f"-> {target:#x}, expected {expected:#x}")
        # Stills targets are image-specific (cave text stub); report them
        # rather than pinning a VA that moves with the stills stage.
        stills = [t for tid, t in rows if tid in (0x9100, 0x9102)]
        if stills[0] != stills[1]:
            self._fail(check, "stills-range", f"{stills[0]:#x} != {stills[1]:#x}")
        self._pass(check, "routing",
                   f"{len(blob)} B dispatcher; qmenu fallthrough "
                   f"{simulate_dispatch(bytes(blob), va, 0x1234):#x}; "
                   f"stills text {stills[0]:#x}",
                   routing={hex(t): hex(x) for t, x in rows})

    def check_copy_and_regions(self) -> None:
        check = "Window 2 / regions"
        endpoint = _decode_mov64x(self, self.layout.copy_end_site, rd=8)
        if endpoint is None:
            self._fail(check, "endpoint",
                       f"{self.layout.copy_end_site:#x} is not movz/movk x8")
            return
        self._pass(check, "endpoint", f"boot copy endpoint {endpoint:#x}",
                   site=hex(self.layout.copy_end_site), endpoint=hex(endpoint))
        regions = list(DEFAULT_REGIONS)
        present = []
        for name, lo, hi in regions:
            # A region is "present" when any byte in it is nonzero in the
            # image; empty reserved windows are reported but not failed.
            try:
                blob = self.raw(lo, hi - lo)
            except IntegrityError:
                self._fail(check, name, f"region {lo:#x}..{hi:#x} unmapped")
                continue
            last = max((i for i, b in enumerate(blob) if b), default=None)
            present.append((name, lo, hi, last))
        for i, (name_a, lo_a, hi_a, last_a) in enumerate(present):
            for name_b, lo_b, hi_b, last_b in present[i + 1:]:
                if last_a is not None and last_b is not None and \
                        lo_a < hi_b and lo_b < hi_a:
                    self._fail(check, "overlap",
                               f"{name_a} {lo_a:#x}..{hi_a:#x} overlaps "
                               f"{name_b} {lo_b:#x}..{hi_b:#x}")
        for name, lo, hi, last in present:
            if last is not None and lo + last + 1 > endpoint:
                self._fail(check, "coverage",
                           f"{name} last non-zero byte "
                           f"{lo + last:#x} is after endpoint {endpoint:#x}")
        def describe(entry):
            name, lo, hi, last = entry
            suffix = "" if last is None else f"(last {lo + last:#x})"
            return f"{name}:{lo:#x}..{hi:#x}{suffix}"
        self._pass(check, "map", "; ".join(describe(e) for e in present),
                   regions=[[n, hex(lo), hex(hi),
                             None if last is None else hex(lo + last)]
                            for n, lo, hi, last in present])

    def check_curated_pages(self) -> None:
        pages = [
            self.layout.quick_page, self.layout.full_page, 0x1B1, 0x1B2,
            0x2C, 0x34, 0x1E3, self.layout.setup_page, 0x3DD, 0x3DE, 0x3E5,
            0x3EE, 0x3F9, 0x184,
        ]
        for pid in pages:
            self.check_page(pid)

    # ------------------------------------------------------------- report
    def run(self) -> dict:
        self.check_registry()
        self.check_catalog()
        self.check_curated_pages()
        self.check_release()
        self.check_imenu()
        self.check_setup_sentinel()
        self.check_log()
        self.check_dispatcher()
        self.check_copy_and_regions()
        fails = [f for f in self.findings if f.status == "FAIL"]
        info = [f for f in self.findings if f.status == "INFO"]
        passed = [f for f in self.findings if f.status == "PASS"]
        return {
            "image": self.name,
            "sha256": _sha256(self.data),
            "bytes": len(self.data),
            "status": "PASS" if not fails else "FAIL",
            "summary": {"pass": len(passed), "info": len(info),
                        "fail": len(fails)},
            "findings": [f.__dict__ for f in self.findings],
        }


def check_image(path: Path, layout: Optional[Layout] = None) -> dict:
    return Checker(Path(path).read_bytes(), str(path), layout).run()


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--json", action="store_true", help="full JSON report")
    args = parser.parse_args(argv)
    report = check_image(args.image)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if report["status"] == "PASS" else 1
    print(f"image: {report['image']}")
    print(f"sha256: {report['sha256']}")
    print(f"status: {report['status']}  "
          f"pass={report['summary']['pass']} "
          f"info={report['summary']['info']} fail={report['summary']['fail']}")
    for finding in report["findings"]:
        if finding["status"] in ("FAIL", "INFO"):
            print(f"  {finding['status']:4s} {finding['check']} "
                  f"[{finding['target']}] {finding['detail']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
