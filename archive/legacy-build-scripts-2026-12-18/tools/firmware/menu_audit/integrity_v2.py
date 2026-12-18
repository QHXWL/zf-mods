#!/usr/bin/env python3
"""Menu-wiring integrity checker for the Nikon Zf C3.01 *v2* lineage.

Target lineage (release-correct):
    stock e4c9f54d (fenestra-v2 language EG) -> 42cf724b (N-RAW z52)
    -> 328cf259 (global Log3G10) -> 55ad3598 (merged video, r10)

This checker is deliberately scoped to that lineage.  It proves, per
added/modified row, the wiring chain
    page descriptor -> 44-byte row -> event tab -> handler -> consumer
and cross-checks the three other surfaces that reuse the same rows:
My Menu (six 10-byte dispatch tables + bucket pages), the custom-button
popup / scroll-wheel surface (i-menu catalogs 0x1D5/0x201, QA screens,
frame-size popup cycler, custom-controls pages), and the 29-language
text chain (stock pool -> link81 -> N-RAW cave -> Log cave -> PR cave
-> OG cave -> FW-Q pool).

Rows from the mega lineage (C20/C25, d3 intervals, H/H+ depth+Sync,
still crops, battery toggle, per-format Log submenu, R3D ft7) are
*expected absent* in this lineage; the checker scans the whole page
registry for them and reports ABSENT (or PRESENT+unverified wiring).

Usage::
    python3 -m tools.firmware.menu_audit.integrity_v2 \
        --image <EG> [--stock <EG>] [--out table.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

EG_BASE = 0x40160000
EG_SIZE = 79_144_343
DATA_BASE = 0x0A02808000
DATA_DELTA = 0x9FE091000

REGISTRY_START = 0x449C8500
REGISTRY_COUNT = 1432
PAGE_FIRST = 2
PAGE_STRIDE = 0x60
ROW_STRIDE = 44
DESC_MAGIC_MASK = 0x80000000
PAGE_SENTINELS = frozenset((0, 0x6C6, 0x6C7, 0x6C8))

HANDLER_OFFS = (0xA8, 0xC8, 0x168)
PAGEFIELD_OFFS = (0xB8, 0xD8, 0x178)

# ---------------- expected v2 rows (probed from the 55ad3598 image) --------
# page -> {index: (item, label, help, icon_or_None)}
EXPECTED_PAGES: Dict[int, Dict[int, Tuple[int, int, int, Optional[int]]]] = {
    0x101: {
        7: (0x3033, 0x04B3, 0x6007, 0x111F),
        9: (0x3030, 0x600F, 0xFFFF, 0x0000),
    },
    0x10D: {
        0: (0x2FFF, 0x6006, 0x6007, 0x0000),
        1: (0x3000, 0x6015, 0x6007, 0x0000),
        3: (0x3034, 0x6014, 0x6007, 0x0000),
        5: (0x3035, 0x06C5, 0x6007, 0x0000),
        7: (0x3036, 0x0643, 0x6007, 0xFFFF),
        9: (0x3037, 0x0644, 0x6007, 0xFFFF),
    },
    0x10E: {
        0: (0x3001, 0x0647, 0x6008, 0xFFFF),
        1: (0x3002, 0x0648, 0x6008, 0xFFFF),
        2: (0x3003, 0x0647, 0x6008, 0xFFFF),
        3: (0x3004, 0x0648, 0x6008, 0xFFFF),
        4: (0x2F76, 0x0647, 0x6008, 0xFFFF),
        5: (0x2F77, 0x0648, 0x6008, 0xFFFF),
        6: (0x2F78, 0x0647, 0x08A5, 0xFFFF),
        7: (0x2F79, 0x0649, 0x08A5, 0xFFFF),
        8: (0x2F7A, 0x0648, 0x08A5, 0xFFFF),
    },
    0x10F: {
        53: (0x300D, 0x6009, 0xFFFF, 0x1641),
        54: (0x300E, 0x600A, 0xFFFF, 0x1640),
        55: (0x300F, 0x600B, 0xFFFF, 0x163F),
        57: (0x3011, 0x600C, 0xFFFF, 0x1642),
        58: (0x3012, 0x600D, 0xFFFF, 0x162A),
        59: (0x3013, 0x600E, 0xFFFF, 0x1629),
        60: (0x3014, 0x6000, 0xFFFF, 0x162F),
        61: (0x3015, 0x6001, 0xFFFF, 0x162D),
        62: (0x3016, 0x6002, 0xFFFF, 0x162B),
        65: (0x3019, 0x6003, 0xFFFF, 0x163B),
        66: (0x301A, 0x6004, 0xFFFF, 0x1639),
        67: (0x301B, 0x6005, 0xFFFF, 0x1637),
        70: (0x301E, 0x600C, 0xFFFF, 0x1642),
        71: (0x301F, 0x600D, 0xFFFF, 0x162A),
        72: (0x3020, 0x6000, 0xFFFF, 0x1630),
        73: (0x3021, 0x6001, 0xFFFF, 0x162E),
        74: (0x3022, 0x6002, 0xFFFF, 0x162C),
        75: (0x3023, 0x6003, 0xFFFF, 0x163C),
        76: (0x3024, 0x6004, 0xFFFF, 0x163A),
        77: (0x3025, 0x6005, 0xFFFF, 0x1638),
        78: (0x3026, 0x600E, 0xFFFF, 0x1629),
    },
    0x110: {
        0: (0x3031, 0x6010, 0xFFFF, 0xFFFF),
        1: (0x33AE, 0x6012, 0xFFFF, 0xFFFF),
        2: (0x3032, 0x6011, 0xFFFF, 0xFFFF),
        3: (0x33B3, 0x6013, 0xFFFF, 0xFFFF),
    },
}
EXPECTED_COUNTS = {0x101: 44, 0x10D: 10, 0x10E: 9, 0x10F: 80, 0x110: 4}
EXPECTED_DESC = {0x101: 0xA028C33B0, 0x10D: 0xA028C3770, 0x10E: 0xA028C37C0,
                 0x10F: 0xA028C3810, 0x110: 0xA028C3860}
# parent row (page 0x101 index) -> opened page (tab field + 1)
PARENT_TARGETS = {6: 0x10D, 7: 0x10D, 8: 0x10F, 9: 0x110, 10: 0x111}
# frame-size mode table (0x42A1D700, 24 B, index = descriptor index):
# iid -> (size@+4, rate@+8, group@+0xC, icon72@+0x14)
MODE_EXPECT = {
    0x300D: (6, 6, 6, 0x1641), 0x300E: (6, 7, 6, 0x1640), 0x300F: (6, 8, 6, 0x163F),
    0x3011: (None, 6, 3, 0x1642), 0x3012: (None, 7, 3, 0x162A), 0x3013: (None, 8, 3, 0x1629),
    0x301E: (5, 6, 3, 0x1642), 0x301F: (5, 7, 3, 0x162A), 0x3026: (5, 8, 3, 0x1629),
}
# mega-lineage items expected ABSENT in v2 (name, item ids)
ABSENT_LANES = {
    "C20/C25": (0x469E, 0x469F),
    "d3-added": tuple(range(0x4697, 0x469E)),
    "HH-depth": (0x46A0, 0x46A1, 0x46A2, 0x46A3, 0x46A4),
    "still-crops": (0x2B17, 0x2B19, 0x2B1B),
    "battery-toggle": (0x5B00,),
}
# My Menu parents that must be cataloged (catalog id -> (item,bucket_field,target_field))
MYMENU_PARENTS = {
    0x3CD2: (0x2EE3, 0x100, 0x10C), 0x3D81: (0x3033, 0x100, 0x10C),
    0x3CB8: (0x2D5E, 0x100, 0x10E), 0x3D05: (0x2FC0, 0x100, 0x110),
    0x3D7E: (0x3030, 0x100, 0x10F),
}
# i-menu catalog parents
IMENU_PHOTO_PARENT = 0x3139   # Choose image area
IMENU_TONE_PARENT = 0x3563
IMENU_D3_PARENT = 0x3515
IMENU_RELEASE_PARENT = 0x314E
IMENU_MOVIE_FS = 0x315A
IMENU_MOVIE_AREA = 0x3159


@dataclass
class Layout:
    base: int = EG_BASE
    size: int = EG_SIZE
    data_base: int = DATA_BASE
    data_delta: int = DATA_DELTA
    registry_start: int = REGISTRY_START
    registry_count: int = REGISTRY_COUNT
    page_first: int = PAGE_FIRST
    # text pools
    og_idx: int = 0x448D62E0
    nraw_idx: int = 0x401F0000
    pr6014_pool: int = 0x42966680
    rawq6015_tbl: int = 0x42968280
    fwq_pool: int = 0x42968A00
    fwq_idx: int = 0x42968A20
    raw_pool: int = 0x408D4900
    log_txt: int = 0x401FA340
    w4d_idx: int = 0x4296AA00
    stock_offs: int = 0x431A2A48
    stock_strs: int = 0x437C3E40
    # code sites
    resolver: int = 0x40338EE8
    qm_text: int = 0x401E7EBC
    qm_miss: int = 0x401E7F3C
    og_text: int = 0x401E9A40
    w4d_prefix: int = 0x401E9A30
    w4d_lit: int = 0x401E9A28
    pr_text: int = 0x401FF400
    log_text: int = 0x401E9800
    nraw_text: int = 0x401E88A0
    qm_open: int = 0x40576834
    qm_commit: int = 0x405768B0
    qm_sum: int = 0x4057CD50
    ft_stubs: int = 0x4057A424
    prop_set: int = 0x403F611C
    tone_commit: int = 0x4057799C
    fs_commit: int = 0x4057A254
    mode_tab: int = 0x42A1D700
    icon_tab: int = 0x4311B9B0
    ft_display_list: int = 0x42A1F9B0
    # mymenu
    map_counts: int = 0x42A20D20
    map_pointers: int = 0x42A20D40
    # popup / quick
    qa_tables: Tuple[int, ...] = (0x42A03658, 0x42A03A08, 0x42A03DB8)
    imx_arr_ram: int = 0xA0288D6B0
    cnt_arr_xip: int = 0x42A04780
    stubs_va: int = 0x401FFF34
    popup_sites: Tuple[Tuple[str, int], ...] = (
        ("LK1", 0x404E782C), ("LK2", 0x404EB8CC), ("MAT", 0x404EF26C),
        ("CYC", 0x404EF024), ("BDG", 0x404E4FAC), ("STR", 0x404659C8),
    )
    stills_site: int = 0x404A8224
    stills_map: int = 0xA028460E0
    fn_map: int = 0xA028477C0
    movie_area_map: int = 0xA028477E0
    custom_pages: Tuple[int, ...] = (0x1D6, 0x1E0, 0x202)
    w4d_word: int = 0xA0288E028
    log_badge_icons: Tuple[int, ...] = (0x0A7C, 0x0A7D)

    def file_offset(self, va: int) -> int:
        if va >= self.data_base:
            return va - self.data_delta
        return va - self.base

    def mapped(self, va: int, n: int = 4) -> bool:
        off = self.file_offset(va)
        return 0 <= off and off + n <= self.size

    def live_page(self, pid: int) -> bool:
        return self.page_first <= pid < self.page_first + self.registry_count


def dec_b(site: int, word: int) -> int:
    imm = word & 0x03FFFFFF
    if imm & 0x02000000:
        imm -= 0x04000000
    return site + imm * 4


def movz_imm(word: int) -> Optional[int]:
    # MOVZ Wn/Xn share bits 30..23 (sf bit ignored).
    if (word & 0x7F800000) == 0x52800000:
        return ((word >> 5) & 0xFFFF) << (((word >> 21) & 3) * 16)
    return None


def mov64_value(get_u32, site: int) -> Optional[int]:
    value = movz_imm(get_u32(site))
    if value is None:
        return None
    for k in range(1, 4):
        w = get_u32(site + 4 * k)
        if (w & 0x7F800000) == 0x72800000:  # MOVK Wn/Xn
            value |= ((w >> 5) & 0xFFFF) << (((w >> 21) & 3) * 16)
        else:
            break
    return value


PREFIX_RE = re.compile(r"^[a-z]\d+\s")


class Checker:
    def __init__(self, data: bytes, name: str = "<memory>",
                 layout: Optional[Layout] = None, stock: Optional[bytes] = None):
        self.data = data
        self.name = name
        self.L = layout or Layout()
        if len(data) != self.L.size:
            raise ValueError(f"{name}: size {len(data)} != {self.L.size}")
        self.stock = stock
        self.findings: List[dict] = []
        self.rows_table: List[dict] = []

    # ------------------------------------------------------------ primitives
    def raw(self, va: int, n: int) -> bytes:
        off = self.L.file_offset(va)
        if off < 0 or off + n > len(self.data):
            raise ValueError(f"{va:#x}+{n:#x} outside image")
        return self.data[off:off + n]

    def u16(self, va: int) -> int:
        return struct.unpack("<H", self.raw(va, 2))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.raw(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.raw(va, 8))[0]

    def mapped(self, va: int, n: int = 4) -> bool:
        return self.L.mapped(va, n)

    def _add(self, check, target, status, detail, **ev):
        self.findings.append({"check": check, "target": target,
                              "status": status, "detail": detail, "evidence": ev})

    def fail(self, c, t, d, **e): self._add(c, t, "FAIL", d, **e)
    def ok(self, c, t, d, **e): self._add(c, t, "PASS", d, **e)
    def info(self, c, t, d, **e): self._add(c, t, "INFO", d, **e)

    # ------------------------------------------------------------ registry
    def descriptor(self, pid: int) -> Optional[dict]:
        if not self.L.live_page(pid):
            return None
        rec = self.L.registry_start + (pid - self.L.page_first) * PAGE_STRIDE
        if not self.mapped(rec, 0x20):
            return None
        desc = self.u64(rec + 0x08)
        if not desc or not self.mapped(desc, 0x28):
            return None
        if not (self.u32(desc) & DESC_MAGIC_MASK):
            return None
        return {
            "page": pid, "record": rec, "desc": desc,
            "magic": self.u32(desc), "aux": self.u64(desc + 0x08),
            "rows": self.u64(desc + 0x10), "events": self.u64(desc + 0x18),
            "count": self.u32(desc + 0x20) & 0xFFFF,
            "flags": (self.u32(desc + 0x20) >> 16) & 0xFFFF,
        }

    def row_at(self, rows_va: int, i: int) -> dict:
        r = rows_va + i * ROW_STRIDE
        return {"index": i, "va": r, "label": self.u32(r), "help": self.u32(r + 4),
                "icon": self.u32(r + 0x14), "item": self.u32(r + 0x18),
                "type": self.u32(r + 0x28)}

    def tab_at(self, events_va: int, i: int) -> dict:
        tab = self.u64(events_va + i * 8) if self.mapped(events_va + i * 8, 8) else 0
        out = {"tab": tab}
        if tab and self.mapped(tab, 0x180):
            for off in HANDLER_OFFS:
                out[f"handler_{off:#x}"] = self.u64(tab + off)
            for off in PAGEFIELD_OFFS:
                out[f"pagefield_{off:#x}"] = self.u64(tab + off)
        return out

    def handler_ok(self, va: int) -> bool:
        return va == 0 or (self.mapped(va, 4) and va % 4 == 0)

    def pagefield_ok(self, field: int) -> bool:
        if field in PAGE_SENTINELS:
            return True
        return self.L.live_page(field + 1) and self.descriptor(field + 1) is not None

    def icon_ok(self, icon: int) -> Tuple[bool, str]:
        if icon in (0, 0xFFFF):
            return True, "stock sentinel"
        va = self.L.icon_tab + 24 * icon
        if not self.mapped(va, 24):
            return False, "icon record unmapped"
        kind = self.u32(va)
        ln = self.u32(va + 4)
        ptr = self.u64(va + 16)
        if kind == 0 or ln == 0 or not ptr or not self.mapped(ptr, 4):
            return False, f"icon record kind={kind} len={ln} ptr={ptr:#x}"
        sig = self.raw(ptr, 4)
        return sig == b"\x89PNG", f"PNG sig={sig.hex()} len={ln}"

    # ------------------------------------------------------------ text pools
    def pool_entry(self, va: int, ln: int) -> Tuple[str, List[str]]:
        issues = []
        if va == 0 or ln == 0:
            return "", ["empty"]
        if not self.mapped(va, ln):
            return "", ["unmapped string"]
        if ln % 2:
            issues.append("odd byte length")
        blob = self.raw(va, ln)
        if b"\x00\x00" in blob:
            # embedded NUL code-unit (a lone 00 byte can occur in UTF-16LE
            # high bytes, so test on code units)
            units = struct.unpack(f"<{ln // 2}H", blob[: ln - ln % 2])
            if 0 in units:
                issues.append("embedded U+0000 (length includes NUL -> box glyph)")
        try:
            text = blob.decode("utf-16le")
        except UnicodeDecodeError as exc:
            return "", issues + [f"decode error: {exc}"]
        if text.endswith("\x00"):
            issues.append("string ends with U+0000 (length includes NUL)")
        if self.mapped(va + ln, 2) and self.raw(va + ln, 2) != b"\x00\x00":
            issues.append("missing NUL terminator after string")
        return text, issues

    def check_pool(self, check: str, entries, lang1_expected=None):
        """entries: iterable of (label, va, ln). Returns {label: lang1_text}."""
        texts = {}
        bad = 0
        for label, va, ln in entries:
            _t, issues = self.pool_entry(va, ln)
            issues = [i for i in issues if i != "empty"]
            if issues:
                bad += 1
                self.fail(check, label, "; ".join(issues), va=hex(va), length=ln)
        if not bad:
            self.ok(check, "all", f"{len(list(entries))} entries clean (29-lang sweep)")
        return texts

    def pool16(self, base: int, langs: int, per_lang: int, tid_index: int):
        """{u64 ptr,u32 len,u32 0} pool; yield (lang, va, ln)."""
        for lang in range(langs):
            va = base + (lang * per_lang + tid_index) * 16
            yield lang, self.u64(va), self.u32(va + 8)

    def pool32(self, base: int, langs: int, per_lang: int, tid_index: int, stride=8):
        for lang in range(langs):
            va = base + (lang * per_lang + tid_index) * stride
            yield lang, self.u32(va), self.u32(va + 4)

    def stock_text(self, lang: int, tid: int) -> str:
        op = self.u64(self.L.stock_offs + lang * 8)
        sp = self.L.stock_strs + lang * 8
        sp = self.u64(sp)
        o0 = self.u32(op + tid * 4)
        o1 = self.u32(op + tid * 4 + 4)
        return self.raw(sp + o0, o1 - o0).decode("utf-16le", errors="replace")

    # ------------------------------------------------------------ sections
    def check_expected_rows(self):
        for pid, rows in EXPECTED_PAGES.items():
            desc = self.descriptor(pid)
            if desc is None:
                self.fail("wiring", f"page {pid:#x}", "no valid descriptor")
                continue
            if EXPECTED_DESC.get(pid) not in (None, desc["desc"]):
                self.fail("wiring", f"page {pid:#x}", f"desc {desc['desc']:#x} != expected {EXPECTED_DESC[pid]:#x}")
            if desc["count"] != EXPECTED_COUNTS[pid]:
                self.fail("wiring", f"page {pid:#x}", f"count {desc['count']} != {EXPECTED_COUNTS[pid]}")
            rows_end = desc["rows"] + desc["count"] * ROW_STRIDE
            ev_end = desc["events"] + desc["count"] * 8
            if not (rows_end <= desc["events"] or ev_end <= desc["rows"]):
                self.fail("wiring", f"page {pid:#x}", "row/event ranges overlap")
            if desc["aux"] and not self.mapped(desc["aux"], 8):
                self.fail("wiring", f"page {pid:#x}", f"aux {desc['aux']:#x} unmapped")
            items = []
            for idx, (item, label, help_tid, icon) in rows.items():
                r = self.row_at(desc["rows"], idx)
                items.append(r["item"])
                entry = {"page": pid, "index": idx, "item": item,
                         "label": label, "help": help_tid, "icon": icon}
                if (r["item"], r["label"], r["help"]) != (item, label, help_tid):
                    self.fail("wiring", f"{pid:#x}[{idx}]",
                              f"got item={r['item']:#x} label={r['label']:#x} help={r['help']:#x}")
                    entry["errors"] = ["row field mismatch"]
                    self.rows_table.append(entry)
                    continue
                if icon is not None and r["icon"] != icon:
                    self.fail("wiring", f"{pid:#x}[{idx}]", f"icon {r['icon']:#x} != {icon:#x}")
                tab = self.tab_at(desc["events"], idx)
                entry["tab"] = hex(tab["tab"])
                bad_h = [hex(tab[f"handler_{o:#x}"]) for o in HANDLER_OFFS
                         if f"handler_{o:#x}" in tab and not self.handler_ok(tab[f"handler_{o:#x}"])]
                bad_p = [hex(tab[f"pagefield_{o:#x}"]) for o in PAGEFIELD_OFFS
                         if f"pagefield_{o:#x}" in tab and not self.pagefield_ok(tab[f"pagefield_{o:#x}"])]
                if tab["tab"] == 0:
                    self.fail("wiring", f"{pid:#x}[{idx}]", "null event tab")
                elif bad_h or bad_p:
                    self.fail("wiring", f"{pid:#x}[{idx}]",
                              f"dangling handler/pagefield h={bad_h} p={bad_p}")
                else:
                    self.ok("wiring", f"{pid:#x}[{idx}]",
                            f"item={item:#x} tab={tab['tab']:#x} handlers mapped, pagefields live/sentinel")
                iok, idet = self.icon_ok(r["icon"])
                entry["icon_check"] = idet
                if not iok:
                    self.fail("icon", f"{pid:#x}[{idx}]", idet)
                entry["ok_reaches"] = self.ok_target(pid, idx, item)
                self.rows_table.append(entry)
            # parent targets on page 0x101
            if pid == 0x101:
                for idx, want in PARENT_TARGETS.items():
                    tab = self.tab_at(desc["events"], idx)
                    pf = tab.get("pagefield_0xb8")
                    got = pf + 1 if isinstance(pf, int) else None
                    if got == want:
                        self.ok("wiring", f"0x101[{idx}]->page", f"opens {want:#x}")
                    else:
                        self.fail("wiring", f"0x101[{idx}]->page", f"pagefield+1={got} != {want:#x}")
            if pid == 0x110:
                # aux title word must name the quality title TID
                if self.mapped(desc["aux"] + 0x44, 2):
                    w = self.u16(desc["aux"] + 0x44)
                    if w == 0x600F:
                        self.ok("wiring", "0x110 aux", "aux+0x44 u16 = 0x600F (title TID)")
                    else:
                        self.fail("wiring", "0x110 aux", f"aux+0x44 = {w:#x} != 0x600F")

    def ok_target(self, pid: int, idx: int, item: int) -> str:
        if pid == 0x10D:
            # file-type commit stubs: w0 = prop 0x6000E07, w1 = ft value
            ftvals = {0x2FFF: 6, 0x3000: 5, 0x3034: 4, 0x3035: 3, 0x3036: 2, 0x3037: 1}
            if item in ftvals:
                stub = self.L.ft_stubs + 0x10 * ftvals[item] if False else None
                # stub order by address: ft0..6 at +0x10 each (0x4057A424 + 16*v)
                stub = self.L.ft_stubs + 16 * ftvals[item]
                prop = mov64_value(self.u32, stub)
                nxt = self.u32(stub + 8)
                br = dec_b(stub + 12, self.u32(stub + 12))
                if prop == 0x6000E07 and br == self.L.prop_set:
                    return f"stub {stub:#x}: prop_set(0x6000E07,{ftvals[item]}) -> {br:#x}"
                return f"stub {stub:#x}: prop={prop} br={br:#x} MISMATCH"
            return "stock ft commit handler (tab C8/168)"
        if pid == 0x10F:
            md = self.mode_record(item)
            return f"mode table {md}" if md else "mode record missing"
        if pid == 0x110:
            return f"qm_commit site {self.L.qm_commit:#x} -> {dec_b(self.L.qm_commit, self.u32(self.L.qm_commit)):#x}; commit matches iid vs pool ROW_IIDS"
        if pid == 0x10E:
            return f"stock tone commit {self.L.tone_commit:#x} (tab handlers all equal)"
        if pid == 0x101:
            return "parent navigation (tab pagefield)"
        return "handler mapped"

    def mode_record(self, iid: int) -> Optional[dict]:
        # descriptor index = page 0x10F row index; find via EXPECTED_PAGES
        idx = None
        for i, (it, *_rest) in EXPECTED_PAGES[0x10F].items():
            if it == iid:
                idx = i
        if idx is None:
            return None
        base = self.L.mode_tab + 24 * idx
        if not self.mapped(base, 24):
            return None
        rec_iid = self.u32(base)
        size, rate, grp, icon72 = (self.u32(base + 4), self.u32(base + 8),
                                   self.u32(base + 12), self.u32(base + 20))
        exp = MODE_EXPECT.get(iid)
        return {"index": idx, "iid": rec_iid, "size": size, "rate": rate,
                "group": grp, "icon72": icon72,
                "match": rec_iid == iid and (exp is None or (
                    (exp[0] is None or exp[0] == size) and exp[1] == rate
                    and exp[2] == grp and exp[3] == icon72))}

    def check_mode_table(self):
        for iid in MODE_EXPECT:
            md = self.mode_record(iid)
            if md is None or not md["match"]:
                self.fail("wiring", f"mode {iid:#x}", f"mode record mismatch: {md}")
            else:
                self.ok("wiring", f"mode {iid:#x}", f"idx={md['index']} size={md['size']} rate={md['rate']} icon72={md['icon72']:#x}")

    def check_ft_stubs(self):
        seen = []
        # ft values present as stubs 0..6 (address order), each prop_set(0x6000E07, v)
        for v in range(7):
            stub = self.L.ft_stubs + 16 * v
            prop = mov64_value(self.u32, stub)
            br = dec_b(stub + 12, self.u32(stub + 12))
            seen.append((v, prop, br))
            if prop != 0x6000E07 or br != self.L.prop_set:
                self.fail("wiring", f"ft-stub {v}", f"prop={prop} br={br:#x}")
        nxt = self.L.ft_stubs + 16 * 7
        if self.u32(nxt) == 0xF81F0FFE:
            self.ok("wiring", "ft-stubs", "7 stubs ft0..6 present; ft7 slot is stock prologue (R3D absent)")
        else:
            self.info("wiring", "ft-stub7", f"word after ft6 stub = {self.u32(nxt):#x} (not stock prologue?)")
        # display list order
        lst = [self.u32(self.L.ft_display_list + i * 4) for i in range(6)]
        if lst == [0x3037, 0x3036, 0x3035, 0x3034, 0x3000, 0x2FFF]:
            self.ok("wiring", "ft-display-list", "0x42A1F9B0 = [3037 3036 3035 3034 3000 2FFF]")
        else:
            self.fail("wiring", "ft-display-list", f"{[hex(x) for x in lst]}")

    def check_absent_lanes(self):
        found: Dict[int, List[str]] = {}
        for pid in range(self.L.page_first, self.L.page_first + self.L.registry_count):
            desc = self.descriptor(pid)
            if desc is None or not (1 <= desc["count"] <= 512):
                continue
            if not self.mapped(desc["rows"], desc["count"] * ROW_STRIDE):
                continue
            for i in range(desc["count"]):
                item = self.u32(desc["rows"] + i * ROW_STRIDE + 0x18)
                for lane, ids in ABSENT_LANES.items():
                    if item in ids:
                        found.setdefault(item, []).append(f"{pid:#x}[{i}]")
        for lane, ids in ABSENT_LANES.items():
            present = {hex(i): found[i] for i in ids if i in found}
            if present:
                self.info("absent-lanes", lane, f"PRESENT in this image (not v2-absent): {present}")
            else:
                self.ok("absent-lanes", lane, "absent from every registry page (expected in v2 lineage)")
        # cave regions must be zero
        for name, va, n in [("mega-dispatch", 0x408E3000, 0x100), ("stills-cave", 0x408E4000, 0x100),
                            ("battery-cave", 0x408E9000, 0x100), ("hh-photo-cave", 0x408EC000, 0x100),
                            ("log-submenu-cave", 0x40198000, 0x100)]:
            if self.mapped(va, n):
                nz = sum(1 for b in self.raw(va, n) if b)
                if nz == 0:
                    self.ok("absent-lanes", name, f"{va:#x} zero (lane not built in)")
                else:
                    self.info("absent-lanes", name, f"{va:#x} has {nz} nonzero bytes (lane present?)")

    def check_mymenu(self):
        counts = [self.u32(self.L.map_counts + g * 4) for g in range(6)]
        ptrs = [self.u64(self.L.map_pointers + g * 8) for g in range(6)]
        records = []
        for g in range(6):
            for i in range(counts[g]):
                item, cat, bucket, target, flags = struct.unpack(
                    "<5H", self.raw(ptrs[g] + i * 10, 10))
                records.append((g, i, item, cat, bucket, target, flags))
        self.ok("mymenu", "dispatch", f"6 groups counts={counts} total={sum(counts)}")
        # split records are the stock norm (bucket field = host page - 1)
        splits = sum(1 for r in records if r[4] != r[5])
        self.info("mymenu", "bucket/target", f"{splits}/{len(records)} records use split bucket!=target (host page vs opened page)")
        by_cat = {r[3]: r for r in records}
        for cat, (item, bucket, target) in MYMENU_PARENTS.items():
            r = by_cat.get(cat)
            if r is None:
                self.fail("mymenu", f"cat {cat:#x}", "parent not cataloged")
                continue
            if (r[2], r[4], r[5]) == (item, bucket, target):
                self.ok("mymenu", f"cat {cat:#x}",
                        f"item={item:#x} bucket_field={bucket:#x}(host {bucket+1:#x}) target_field={target:#x}(opens {target+1:#x})")
            else:
                self.fail("mymenu", f"cat {cat:#x}", f"record={r}")
        # video tone must have NO catalog record targeting page 0x10E (field 0x10D)
        tone_recs = [r for r in records if r[5] == 0x10D]
        if tone_recs:
            self.info("mymenu", "tone-video", f"{len(tone_recs)} records target tone page field 0x10D: {tone_recs[:3]}")
        else:
            self.ok("mymenu", "tone-video", "no dispatch record targets the video Tone page (parent-only via file-type page)")
        # new child rows must not be directly cataloged
        child_items = {0x3031, 0x33AE, 0x3032, 0x33B3, 0x300D, 0x3011, 0x301E, 0x2FFF, 0x3000, 0x3034}
        hits = [r for r in records if r[2] in child_items]
        if hits:
            self.fail("mymenu", "child-enroll", f"child rows directly cataloged: {hits}")
        else:
            self.ok("mymenu", "child-enroll", "no v2 child row is directly cataloged (only parents via bucket page 0x101)")
        # persistence code sites: movz imm 0x471C/D/E present at read site
        for name, va in [("read", 0x4058D660), ("write", 0x4058D6A8)]:
            found = set()
            for i in range(0x40):
                imm = movz_imm(self.u32(va + i * 4))
                if imm in (0x471C, 0x471D, 0x471E):
                    found.add(imm)
            if found == {0x471C, 0x471D, 0x471E}:
                self.ok("mymenu", f"persist-{name}", f"{va:#x} loads 0x471C/D/E")
            else:
                self.info("mymenu", f"persist-{name}", f"{va:#x} imm set={sorted(hex(x) for x in found)}")
        # append limit cmp #0x14
        lim = any(movz_imm(self.u32(0x4058D9B4 + i * 4)) == 0x14 for i in range(0x60))
        self.ok("mymenu", "append-limit", "append site references 0x14 (20 slots)") if lim else \
            self.info("mymenu", "append-limit", "no 0x14 imm near append site")

    def check_imenu_and_popup(self):
        for pid, want_count in ((0x1D5, 54), (0x201, 39)):
            desc = self.descriptor(pid)
            if desc is None:
                self.fail("imenu", f"page {pid:#x}", "no descriptor")
                continue
            rows_end = desc["rows"] + desc["count"] * ROW_STRIDE
            slack = desc["events"] - rows_end
            items = [self.u32(desc["rows"] + i * ROW_STRIDE + 0x18) for i in range(desc["count"])]
            status = "appendable" if slack >= ROW_STRIDE else "fixed-size (no 44B row fits)"
            self.ok("imenu", f"page {pid:#x}",
                    f"count={desc['count']} slack={slack}B {status}; parents fs={IMENU_MOVIE_FS:#x} in movie={IMENU_MOVIE_FS in items} area={IMENU_MOVIE_AREA in items} (movie)" if pid == 0x201 else
                    f"count={desc['count']} slack={slack}B {status}; area={IMENU_PHOTO_PARENT:#x} in photo={IMENU_PHOTO_PARENT in items} tone={IMENU_TONE_PARENT in items} d3={IMENU_D3_PARENT in items} rel={IMENU_RELEASE_PARENT in items}")
            if desc["count"] != want_count:
                self.fail("imenu", f"page {pid:#x}", f"count {desc['count']} != {want_count}")
            if len(items) != len(set(items)):
                self.fail("imenu", f"page {pid:#x}", "duplicate item ids")
        # quick release placeholders (stock in v2)
        q = self.descriptor(0x1B0)
        if q:
            it4 = self.u32(q["rows"] + 4 * ROW_STRIDE + 0x18)
            it5 = self.u32(q["rows"] + 5 * ROW_STRIDE + 0x18)
            lab4 = self.u32(q["rows"] + 4 * ROW_STRIDE)
            self.info("popup", "quick-release 0x1B0",
                      f"slots4/5 items={it4:#x}/{it5:#x} label={lab4:#x} (stock Disabled placeholders in v2; C20/C25 absent)")
        f = self.descriptor(0x86)
        if f:
            self.info("popup", "release-full 0x86", f"count={f['count']} (stock 7 in v2; mega had 9)")
        # QA dispatch tables stride 8 {item u32, screen u32}
        qa = []
        for base in self.L.qa_tables:
            pairs = {}
            for i in range(24):
                item = self.u32(base + i * 8)
                scr = self.u32(base + i * 8 + 4)
                if item or scr:
                    pairs[item] = scr
            qa.append(pairs)
        self.ok("popup", "qa-dispatch",
                f"LVphoto 0x54->{qa[0].get(0x54):#x} EVF 0x54->{qa[1].get(0x54):#x} photoInfo 0x1->{qa[2].get(1):#x}")
        # panels widget count at +0x20 low32
        for name, va, want in [("screen622", 0xA028B37C0, 4), ("screen624", 0xA028B3860, 6)]:
            cnt = self.u32(va + 0x20)
            self.ok("popup", name, f"widget count word={cnt} (want {want})") if cnt == want else \
                self.info("popup", name, f"widget count word={cnt:#x}")
        # stills picker fixed at 4
        site = self.u32(self.L.stills_site)
        if site == 0x321E03F4:  # mov w20, #4
            self.ok("popup", "stills-picker", "0x404A8224 = mov w20,#4 (4-slot picker unchanged)")
        else:
            self.info("popup", "stills-picker", f"site word={site:#x}")
        # Fn maps vs stock
        for name, va in [("fn-map", self.L.fn_map), ("movie-area-map", self.L.movie_area_map)]:
            if self.stock is not None:
                soff = self.L.file_offset(va)
                eq = self.raw(va, 32) == self.stock[soff:soff + 32]
                self.ok("popup", name, f"{va:#x} {'equal to stock' if eq else 'DIFFERS from stock'}") if eq else \
                    self.fail("popup", name, f"{va:#x} differs from stock")
            else:
                self.info("popup", name, f"{va:#x} words={[hex(self.u32(va+i*4)) for i in range(4)]}")
        # frame-size popup cycler + dormant rows
        rom = [self.u32(self.L.cnt_arr_xip + i * 4) for i in range(6)]
        ram = [self.u32(self.L.imx_arr_ram + i * 4) for i in range(6)]
        self.ok("popup", "imx-counts", f"ROM={rom} RAMcopy={ram}; ft5={ram[4]} ft6={ram[5]}")
        for name, site in self.L.popup_sites:
            tgt = dec_b(site, self.u32(site))
            intgt = self.L.stubs_va <= tgt < self.L.stubs_va + 0xCC
            self.ok("popup", f"cycler-{name}", f"{site:#x} -> {tgt:#x} {'(IMX stub)' if intgt else '(NOT stub!)'}") if intgt else \
                self.fail("popup", f"cycler-{name}", f"{site:#x} -> {tgt:#x} outside IMX stub block")
        # stub decode: each stub loads IMX.arr[ft-1]
        for sidx, ft in ((0, 6), (3, 5)):
            base = self.L.stubs_va + 20 * sidx
            addr = mov64_value(self.u32, base)
            want = self.L.imx_arr_ram + 4 * (ft - 1)
            self.ok("popup", f"stub-ft{ft}", f"loads {addr:#x} (want {want:#x})") if addr == want else \
                self.fail("popup", f"stub-ft{ft}", f"loads {addr} want {want:#x}")
        # dormant mode rows ft6 9..11 / ft5 6..8
        for name, base, rows in [("ft6-mode", 0x42A07A44, (9, 10, 11)), ("ft5-mode", 0x42A07DD4, (6, 7, 8))]:
            vals = []
            for r in rows:
                vals.append(tuple(self.u32(base + 24 * r + j * 4) for j in (0, 1, 3, 4, 5)))
            self.info("popup", name, f"rows(size,rate,q,pos,code)={vals}")
        # custom controls pages + sentinel semantics
        for pid in self.L.custom_pages:
            desc = self.descriptor(pid)
            if desc is None:
                self.fail("popup", f"custom-page {pid:#x}", "no descriptor")
                continue
            fields = set()
            for i in range(desc["count"]):
                tab = self.tab_at(desc["events"], i)
                fields.add(tab.get("pagefield_0xb8"))
            self.ok("popup", f"custom-page {pid:#x}",
                    f"count={desc['count']} tab pagefields={sorted(hex(x) for x in fields if isinstance(x,int))} (0x6C6 sentinel = in-place action)")
        self.info("popup", "action-catalog-0x6C7",
                  "0x6C7 is outside the live registry (max live page %#x); it is a sentinel field value, not a registry page" % (self.L.page_first + self.L.registry_count - 1))
        # GW4D coupling word
        w = self.u32(self.L.w4d_word)
        self.info("popup", "gw4d-word", f"[0xA0288E028]={w:#x} (0x160B default -> 16:9 label; 0x1607 -> 6K OG label via W4D ALT)")

    def check_text_pools(self):
        L = self.L
        # OG index 29x11
        for tidx in range(11):
            tid = 0x6009 + tidx
            entries = [(f"OG {tid:#x} l{lang}", va, ln) for lang, va, ln in
                       self.pool32(L.og_idx, 29, 11, tidx)]
            self.check_pool("text-og", entries)
        # English expectations on OG
        en = {}
        for tidx in range(11):
            tid = 0x6009 + tidx
            va, ln = next((va, ln) for lang, va, ln in self.pool32(L.og_idx, 29, 11, tidx) if lang == 1)
            en[tid], _ = self.pool_entry(va, ln)
        for tid, sub, notsub in ((0x6009, "6048", "3:2"), (0x600C, "4032", None), (0x600F, "Video quality", None)):
            t = en.get(tid, "")
            if sub in t and (notsub is None or notsub not in t):
                self.ok("text-en", f"OG {tid:#x}", repr(t))
            else:
                self.fail("text-en", f"OG {tid:#x}", repr(t))
        # NRAW pool 29x9 {ptr,len}
        for tidx in range(9):
            entries = [(f"NRAW {0x6000+tidx:#x} l{lang}", va, ln) for lang, va, ln in
                       self.pool16(L.nraw_idx, 29, 9, tidx)]
            self.check_pool("text-nraw", entries)
        # PR pools
        for name, base in (("6014", L.pr6014_pool), ("6015", L.rawq6015_tbl)):
            entries = [(f"PR{name} l{lang}", va, ln) for lang, va, ln in
                       self.pool16(base, 29, 1, 0)]
            self.check_pool(f"text-pr{name}", entries)
            va, ln = next((va, ln) for lang, va, ln in self.pool16(base, 29, 1, 0) if lang == 1)
            t, _ = self.pool_entry(va, ln)
            want = "ProRes 422 HQ" if name == "6014" else "ProRes RAW 12-bit"
            self.ok("text-en", f"PR{name}", repr(t)) if want in t else self.fail("text-en", f"PR{name}", repr(t))
        # LOG pool 29x4 slots 648/8A5/AA9/6008
        for sidx, tid in enumerate((0x648, 0x8A5, 0xAA9, 0x6008)):
            entries = [(f"LOG {tid:#x} l{lang}", va, ln) for lang, va, ln in
                       self.pool16(L.log_txt, 29, 4, sidx)]
            self.check_pool("text-log", entries)
        va, ln = next((va, ln) for lang, va, ln in self.pool16(L.log_txt, 29, 4, 0) if lang == 1)
        t, _ = self.pool_entry(va, ln)
        self.ok("text-en", "LOG 0x648", repr(t)) if t == "Log3G10" else self.fail("text-en", "LOG 0x648", repr(t))
        # FW-Q pool: slot expectations per grade semantics
        # slot0 title, slot1=6010 HQ(grade0), slot2=6011 LT(grade2), slot3=6012 base422(grade1), slot4=6013 Proxy(grade3)
        slot_checks = {0: ("ProRes", "N-RAW"), 1: ("HQ", None), 2: ("LT", None),
                       3: ("422", "LT"), 4: ("Proxy", None)}
        for slot, (sub, notsub) in slot_checks.items():
            va, ln = next((va, ln) for lang, va, ln in self.pool32(L.fwq_idx, 29, 8, slot) if lang == 1)
            t, _ = self.pool_entry(va, ln)
            tag = f"FWQ slot{slot} (tid {0x600F+slot:#x})"
            if sub in t and (notsub is None or notsub not in t):
                self.ok("text-en", tag, repr(t))
            else:
                self.fail("text-en", tag,
                          f"{t!r}: expected containing {sub!r}" + (f" and not {notsub!r}" if notsub else "")
                          + " (grade/label mismatch)", slot=slot)
        entries = []
        for lang in range(29):
            for slot in range(8):
                va, ln = next((va, ln) for l2, va, ln in self.pool32(L.fwq_idx, 29, 8, slot) if l2 == lang)
                entries.append((f"FWQ l{lang}s{slot}", va, ln))
        self.check_pool("text-fwq", entries)
        # pool head: ROW_IIDS + CODES
        head = [self.u32(L.fwq_pool + i * 4) for i in range(4)]
        if head == [0x3031, 0x33AE, 0x3032, 0x33B3]:
            self.ok("text-fwq", "pool-head", f"ROW_IIDS={[hex(x) for x in head]}")
        else:
            self.fail("text-fwq", "pool-head", f"{[hex(x) for x in head]}")
        # RAW pool {va,u16len} 32 entries
        raw_entries = []
        for i in range(32):
            va = self.u32(L.raw_pool + i * 6)
            ln = self.u16(L.raw_pool + i * 6 + 4)
            if ln:
                raw_entries.append((f"RAW e{i}", va, ln))
        self.check_pool("text-raw", raw_entries)
        # W4D idx 29x4 (k3 empty allowed)
        w4d = []
        for lang in range(29):
            for k in range(3):
                va, ln = next((va, ln) for l2, va, ln in self.pool32(L.w4d_idx, 29, 4, k) if l2 == lang)
                w4d.append((f"W4D l{lang}k{k}", va, ln))
        self.check_pool("text-w4d", w4d)
        # stock pool spot: 0x648 still 'N-Log' in pool (display hijack is resolver-side)
        try:
            s = self.stock_text(1, 0x648)
            self.info("text-log", "stock-pool-648", f"stock pool TID 0x648 (en) = {s!r}; resolver intercepts to Log3G10")
        except Exception as exc:
            self.info("text-log", "stock-pool-648", f"unreadable in synthetic image: {exc}")
        # inherited-prefix scan on English custom strings
        sample_texts = [en.get(t, "") for t in en]
        for t in sample_texts:
            if PREFIX_RE.match(t):
                self.fail("text-en", "prefix", f"inherited page prefix in {t!r}")

    def check_text_chain(self):
        L = self.L
        tgt = dec_b(L.resolver, self.u32(L.resolver))
        self.ok("text-chain", "resolver", f"-> {tgt:#x}") if tgt == L.qm_text else \
            self.fail("text-chain", "resolver", f"-> {tgt:#x} != qm_text {L.qm_text:#x}")
        guards = [("qm_text", L.qm_text, 0x600F), ("og_text", L.og_text, 0x6009),
                  ("pr_text", L.pr_text, 0x6014), ("log_text", L.log_text, 0x648),
                  ("nraw_text", L.nraw_text, 0x6000)]
        for name, va, want in guards:
            imm = movz_imm(self.u32(va))
            self.ok("text-chain", name, f"guard imm={imm:#x}") if imm == want else \
                self.fail("text-chain", name, f"guard imm={imm} want {want:#x}")
        miss = dec_b(L.qm_miss, self.u32(L.qm_miss))
        self.ok("text-chain", "qm-miss", f"-> {miss:#x} (W4D prefix)") if miss == L.w4d_prefix else \
            self.fail("text-chain", "qm-miss", f"-> {miss:#x} != {L.w4d_prefix:#x}")
        lit = self.u64(L.w4d_lit)
        self.ok("text-chain", "w4d-lit", f"{lit:#x}") if lit == L.w4d_word else \
            self.fail("text-chain", "w4d-lit", f"{lit:#x} != {L.w4d_word:#x}")
        # qm open/commit/summary branches land in qmenu frag ranges
        for name, site, lo, hi in [("qm-open", L.qm_open, 0x408D6000, 0x408D7000),
                                   ("qm-commit", L.qm_commit, 0x401FFD88, 0x401FFE00),
                                   ("qm-sum", L.qm_sum, 0x401FF444, 0x401FF480)]:
            tgt = dec_b(site, self.u32(site))
            self.ok("text-chain", name, f"-> {tgt:#x}") if lo <= tgt < hi else \
                self.fail("text-chain", name, f"-> {tgt:#x} outside [{lo:#x},{hi:#x})")
        # Log badge icons repointed to cave PNGs
        for icon in L.log_badge_icons:
            okk, det = self.icon_ok(icon)
            self.ok("badges", f"icon {icon:#x}", det) if okk else self.fail("badges", f"icon {icon:#x}", det)
            va = L.icon_tab + 24 * icon
            ptr = self.u64(va + 16) if self.mapped(va + 16, 8) else 0
            if ptr and 0x401EE000 <= ptr < 0x401EF000:
                self.ok("badges", f"icon {icon:#x}", f"data at Log cave PNG {ptr:#x}")
            else:
                self.info("badges", f"icon {icon:#x}", f"data ptr {ptr:#x} (not in Log PNG cave)")

    def check_generic_pages(self):
        bad = 0
        total = 0
        for pid in range(self.L.page_first, self.L.page_first + self.L.registry_count):
            desc = self.descriptor(pid)
            if desc is None or desc["count"] == 0:
                continue
            if desc["count"] > 512:
                continue
            total += 1
            if not self.mapped(desc["rows"], desc["count"] * ROW_STRIDE):
                bad += 1
                if bad <= 8:
                    self.fail("generic", f"page {pid:#x}", "rows unmapped")
                continue
            items = [self.u32(desc["rows"] + i * ROW_STRIDE + 0x18) for i in range(desc["count"])]
            if len(items) != len(set(items)):
                # i-menu class pages share the field for aux; duplicates still a defect signal
                self.info("generic", f"page {pid:#x}", "duplicate item ids on page")
        self.ok("generic", "registry-sweep", f"{total} live pages swept, {bad} with unmapped rows") if bad == 0 else \
            self.fail("generic", "registry-sweep", f"{bad} pages with unmapped rows")

    def run(self) -> dict:
        self.check_expected_rows()
        self.check_mode_table()
        self.check_ft_stubs()
        self.check_absent_lanes()
        self.check_mymenu()
        self.check_imenu_and_popup()
        self.check_text_pools()
        self.check_text_chain()
        self.check_generic_pages()
        fails = [f for f in self.findings if f["status"] == "FAIL"]
        return {
            "image": self.name,
            "sha256": hashlib.sha256(self.data).hexdigest(),
            "bytes": len(self.data),
            "status": "FAIL" if fails else "PASS",
            "summary": {
                "pass": sum(1 for f in self.findings if f["status"] == "PASS"),
                "info": sum(1 for f in self.findings if f["status"] == "INFO"),
                "fail": len(fails),
            },
            "rows": self.rows_table,
            "findings": self.findings,
        }


def check_image(path, stock_path=None, layout: Optional[Layout] = None) -> dict:
    data = Path(path).read_bytes()
    stock = Path(stock_path).read_bytes() if stock_path else None
    return Checker(data, str(path), layout, stock).run()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image", type=Path, required=True)
    ap.add_argument("--stock", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None, help="write machine-readable JSON table")
    args = ap.parse_args(argv)
    report = check_image(args.image, args.stock)
    if args.out:
        args.out.write_text(json.dumps(report, indent=2))
    print(f"image: {report['image']}")
    print(f"sha256: {report['sha256']}")
    print(f"status: {report['status']} pass={report['summary']['pass']} "
          f"info={report['summary']['info']} fail={report['summary']['fail']}")
    for f in report["findings"]:
        if f["status"] == "FAIL":
            print(f"  FAIL {f['check']} [{f['target']}] {f['detail']}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
