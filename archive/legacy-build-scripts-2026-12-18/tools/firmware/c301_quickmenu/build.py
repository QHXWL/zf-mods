#!/usr/bin/env python3
"""Builder for the Zf C3.01 quickmenu popup candidate (C20/C25 + AF Fn).

Applies, to a copy of the r10 base EG (55ad3598...):

* Release popup 7 -> 9 (resolver table/bound, commit-handler bounds and
  jump table with C20/C25 stubs, relocated icon/text/lookup/grey strips
  in the Window-2 cave -- writable DRAM after the boot copy, see
  ``COPY_END`` below -- and a cloned 9-box i-menu panel on the native
  9-box screens 0x628 (A/Info) / 0x66E (B));
* AF subject Fn-assignment pages 0x255/0x315, 5 -> 7 rows (Birds +
  Airplanes), with relocated commit/summary tables.

Every patch is (va, before, after) with an exact before-check against
the base image; cave bodies must be all-zero in the base.  Fails closed
(``BuildError``) on any mismatch and writes nothing.  On success writes
the candidate EG and a JSON receipt next to it.
"""
from __future__ import annotations

import binascii
import hashlib
import json
import struct
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools.firmware.c301_quickmenu import preimage as P  # noqa: E402
from tools.firmware.c301_quickmenu import spec  # noqa: E402

# Window-2 cave, proven free on the 55ad base (all-zero span, verified
# in build()): sits immediately above the composite H/H+ window
# (0x408EC000..0x408EE000) and below 0x408F0000; no overlap with burst
# (0x408D8000..0x408E04E4), stills (0x408E4000..0x408E9000), battery
# (0x408E9000..0x408EC000) or H/H+ (0x408EC000..0x408EE000).
CAVE_VA = 0x408EE000
CAVE_BYTES = 0x2000
COPY_END_SITE = 0x41147D80
COPY_END_VA = CAVE_VA + CAVE_BYTES

# Window-2 layout (offsets from CAVE_VA)
OFF_ICONS9 = 0x000
OFF_TEXTS9 = 0x020
OFF_LOOKUP9 = 0x080
OFF_GREY9 = 0x0D0
OFF_RESOLVER9 = 0x100
OFF_JUMP9 = 0x140
OFF_STUBS = 0x1A0
OFF_SUB_ICONS9 = 0x200
OFF_SUB_TEXTS9 = 0x320
OFF_DESCS_LCD = 0x440
OFF_DESCS_EVF = OFF_DESCS_LCD + 9 * 0x38
OFF_PAIRS_LCD = OFF_DESCS_EVF + 9 * 0x38
OFF_PAIRS_EVF = OFF_PAIRS_LCD + 9 * 0x28
OFF_SUBS_A78 = OFF_PAIRS_EVF + 9 * 0x28
OFF_SUBS_B78 = OFF_SUBS_A78 + 63 * 16
OFF_SUBS_A25 = OFF_SUBS_B78 + 63 * 16
OFF_AF_ROWS_P = OFF_SUBS_A25 + 63 * 16
OFF_AF_EV_P = OFF_AF_ROWS_P + 7 * 44
OFF_AF_ROWS_M = OFF_AF_EV_P + 0x80
OFF_AF_EV_M = OFF_AF_ROWS_M + 7 * 44
OFF_AF_TABLE = OFF_AF_EV_M + 0x80
OFF_AF_SUMMARY = OFF_AF_TABLE + 0x20
CAVE_END = OFF_AF_SUMMARY + 0x40
assert CAVE_END <= CAVE_BYTES, hex(CAVE_END)

# Stock donors for the two extra i-menu boxes (native 8/9-box settings
# sharing the Release widget family; RAM cells already established).
DONOR_LCD_7_SUBS = 0x0A02862320   # AAB subs, slot 10 -> desc widget 0x46CB
DONOR_LCD_8_SUBS = 0x0A02862710   # AAC subs, slot 11 -> desc widget 0x46CC
DONOR_EVF_7_SUBS = 0x0A0286F450   # BAB subs, slot 10 -> desc widget 0x47C0
DONOR_EVF_8_SUBS = 0x0A0286F840   # BAC subs, slot 11 -> desc widget 0x47C1
BUTTONS_LCD = 0x0A028793E8
BUTTONS_EVF = 0x0A0289D190
SUBS_SLOTS = 63
DESC_STRIDE = 0x38
PAIR_STRIDE = 0x28


class BuildError(RuntimeError):
    pass


def _movz_x(rd, imm):
    return 0xD2800000 | (imm << 5) | rd


def _movk_x(rd, imm, hw):
    return 0xF2800000 | (hw << 21) | (imm << 5) | rd


def _movz_w(rd, imm):
    return 0x52800000 | (imm << 5) | rd


def _cmp_wi(rn, imm):
    return 0x7100001F | (imm << 10) | (rn << 5)


def _enc_b(pc, target):
    delta = target - pc
    if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
        raise BuildError(f"branch out of range {pc:#x}->{target:#x}")
    return 0x14000000 | ((delta >> 2) & 0x3FFFFFF)


def _mov64_words(reg, va):
    return [_movz_x(reg, va & 0xFFFF), _movk_x(reg, (va >> 16) & 0xFFFF, 1),
            _movk_x(reg, (va >> 32) & 0xFFFF, 2), _movk_x(reg, (va >> 48) & 0xFFFF, 3)]


def _sha(b):
    return hashlib.sha256(b).hexdigest()


class Patcher:
    def __init__(self, base: bytes):
        self.buf = bytearray(base)
        self.receipt = []

    def _off(self, va):
        return P.file_offset(va)

    def get(self, va, n):
        o = self._off(va)
        return bytes(self.buf[o:o + n])

    def put(self, pid, va, before: bytes, after: bytes, desc=""):
        if len(before) != len(after) or not before:
            raise BuildError(f"[{pid}] size mismatch at {va:#x}")
        cur = self.get(va, len(before))
        if cur != before:
            raise BuildError(
                f"[{pid}] preimage mismatch at {va:#x}: "
                f"got {cur[:16].hex()}, want {before[:16].hex()}")
        o = self._off(va)
        self.buf[o:o + len(after)] = after
        self.receipt.append({
            "id": pid, "va": hex(va), "bytes": len(after),
            "before": before.hex() if len(before) <= 64 else "sha256:" + _sha(before),
            "after": after.hex() if len(after) <= 64 else "sha256:" + _sha(after),
            "desc": desc})

    def word(self, pid, va, before_word, after_word, desc=""):
        self.put(pid, va, struct.pack("<I", before_word),
                 struct.pack("<I", after_word), desc)

    def mov64_repoint(self, pid, site, reg, gaps, old_va, new_va):
        """Patch a movz/movk sequence (offsets ``gaps``) from old_va to new_va."""
        before = _mov64_words(reg, old_va)
        after = _mov64_words(reg, new_va)
        for gap, bw, aw in zip(gaps, before, after):
            if bw != aw:
                self.word(pid, site + gap, bw, aw, f"{pid} mov64 repoint")

    def insert(self, pid, va, blob, desc=""):
        self.put(pid, va, bytes(len(blob)), blob, desc)


def _free_item_ids(img: P.Image, ranges, count, exclude):
    base = 0x40160000
    used = set()
    for off in range(0x43800000 - base, 0x43C00000 - base, 4):
        used.add(struct.unpack_from("<I", img.data, off)[0])
    used |= set(exclude)
    picked = []
    for lo, hi in ranges:
        for cand in range(lo, hi):
            if cand not in used and cand not in picked:
                picked.append(cand)
                if len(picked) == count:
                    return picked
    raise BuildError(f"no free item IDs in {[hex(r[0]) for r in ranges]}")


def build(base_bytes: bytes, want_af=True, want_c20=True) -> tuple:
    if len(base_bytes) != P.EG_SIZE:
        raise BuildError(f"base size {len(base_bytes)} != {P.EG_SIZE}")
    img = P.Image(base_bytes, "<base>")
    bad = [f for f in P.check(img) if not f["ok"]]
    if bad:
        raise BuildError(f"base preimages failed: {bad[:4]}")
    # Cave must be disjoint from the composite lane windows.
    for name, lo, hi in (("burst", 0x408D8000, 0x408E04E4),
                         ("stills", 0x408E4000, 0x408E9000),
                         ("battery", 0x408E9000, 0x408EC000),
                         ("hh", 0x408EC000, 0x408EE000)):
        if CAVE_VA < hi and lo < CAVE_VA + CAVE_BYTES:
            raise BuildError(f"cave overlaps composite {name} window")
    # Cave must be all-zero in the base (proven-free span on 55ad).
    cave_before = img.raw(CAVE_VA, CAVE_BYTES)
    if any(cave_before):
        raise BuildError(f"cave {CAVE_VA:#x} not empty in base")

    pt = Patcher(base_bytes)
    layout = {}

    # ---- cave bodies ------------------------------------------------------
    def ins(pid, off, blob, desc=""):
        va = CAVE_VA + off
        pt.insert(pid, va, blob, desc)
        layout[pid] = hex(va)
        return va

    icons9_va = texts9_va = lookup9_va = grey9_va = resolver9_va = jump9_va = None
    stub_c20_va = stub_c25_va = None
    if want_c20:
        icons9_va = ins("icons9", OFF_ICONS9, struct.pack("<9H", *spec.ICONS9))
        texts9_va = ins("texts9", OFF_TEXTS9, struct.pack("<9I", *spec.TEXTS9))
        lookup9_va = ins("lookup9", OFF_LOOKUP9,
                         b"".join(struct.pack("<2I", *p) for p in spec.LOOKUP9))
        grey9_va = ins("grey9", OFF_GREY9, struct.pack("<9I", *spec.GREY9))
        resolver9_va = ins("resolver9", OFF_RESOLVER9,
                           struct.pack("<9I", *spec.RESOLVER9))
        # commit stubs: mov w9,wzr; mov w8,#1; mov w10,#7/#8; b common
        def stub(submode, va):
            return struct.pack("<4I", _movz_w(9, 0), _movz_w(8, 1),
                               _movz_w(10, submode), _enc_b(va + 12, 0x404EDB7C))
        stub_c20_va = CAVE_VA + OFF_STUBS
        stub_c25_va = stub_c20_va + 16
        ins("stub-c20", OFF_STUBS, stub(7, stub_c20_va))
        ins("stub-c25", OFF_STUBS + 16, stub(8, stub_c25_va))
        jump9 = [0x404EDB80, 0x404EDA94, 0x404EDB40, 0x404EDB50, 0x404EDB60,
                 stub_c20_va, stub_c25_va, 0x404EDB70, 0x404EDC0C]
        jump9_va = ins("jump9", OFF_JUMP9, struct.pack("<9Q", *jump9))
        # sub-strip icon/text tables (24 B entries {val, kind, value, 0, 0})
        sub_icons = b"".join(struct.pack("<IIIIQ", i, 1, spec.ICONS9[i], 0, 0)
                             for i in range(9))
        sub_icons_va = ins("sub-icons9", OFF_SUB_ICONS9, sub_icons)
        sub_texts = b"".join(struct.pack("<IIIIQ", i, 2, spec.TEXTS9[i], 0, 0)
                             for i in range(9))
        sub_texts_va = ins("sub-texts9", OFF_SUB_TEXTS9, sub_texts)

        # box descriptors + pair blocks (LCD + EVF)
        def build_boxes(tag, stock_descs, stock_pairs, buttons_base,
                        donor7_subs, donor8_subs, off_descs, off_pairs):
            descs_va = CAVE_VA + off_descs
            pairs_va = CAVE_VA + off_pairs
            donor_descs = []
            for subs_va, slot in ((donor7_subs, 10), (donor8_subs, 11)):
                pair = struct.unpack("<Q", img.raw(subs_va + 16 * slot, 8))[0]
                donor_descs.append(struct.unpack("<Q", img.raw(pair + 8, 8))[0])
            for i in range(9):
                src = stock_descs + i * DESC_STRIDE if i < 7 else donor_descs[i - 7]
                blob = bytearray(img.raw(src, DESC_STRIDE))
                struct.pack_into("<Q", blob, 0x08, sub_icons_va)
                struct.pack_into("<Q", blob, 0x10, 9)
                pt.insert(f"{tag}-desc{i}", descs_va + i * DESC_STRIDE,
                          bytes(blob), f"box desc {i} (donor {src:#x})")
            for i in range(9):
                src_pair = stock_pairs + i * PAIR_STRIDE if i < 7 else None
                if src_pair is not None:
                    blob = bytearray(img.raw(src_pair, PAIR_STRIDE))
                else:
                    subs_va, slot = (donor7_subs, 10) if i == 7 else (donor8_subs, 11)
                    pair = struct.unpack("<Q", img.raw(subs_va + 16 * slot, 8))[0]
                    blob = bytearray(img.raw(pair, PAIR_STRIDE))
                    struct.pack_into("<Q", blob, 0x20, buttons_base + i * 0x30)
                struct.pack_into("<Q", blob, 0x08, descs_va + i * DESC_STRIDE)
                pt.insert(f"{tag}-pair{i}", pairs_va + i * PAIR_STRIDE,
                          bytes(blob), f"box pair {i}")
            return pairs_va

        pairs_lcd_va = build_boxes("lcd", P.REL_SUB_WIDGET_LCD, 0x0A028850E0,
                                   BUTTONS_LCD, DONOR_LCD_7_SUBS, DONOR_LCD_8_SUBS,
                                   OFF_DESCS_LCD, OFF_PAIRS_LCD)
        pairs_evf_va = build_boxes("evf", P.REL_SUB_WIDGET_EVF, 0x0A028A4280,
                                   BUTTONS_EVF, DONOR_EVF_7_SUBS, DONOR_EVF_8_SUBS,
                                   OFF_DESCS_EVF, OFF_PAIRS_EVF)
        # subs arrays (63 slots): clone stock, replace box slots 3..11
        def build_subs(pid, stock_subs, pairs_va, off):
            blob = bytearray(img.raw(stock_subs, 16 * SUBS_SLOTS))
            for i in range(9):
                struct.pack_into("<QQ", blob, 16 * (3 + i),
                                 pairs_va + i * PAIR_STRIDE, 1)
            va = ins(pid, off, bytes(blob), f"subs clone of {stock_subs:#x}")
            return va
        subs_a78_va = build_subs("subs-a78", 0x0A0285ED10, pairs_lcd_va, OFF_SUBS_A78)
        subs_b78_va = build_subs("subs-b78", 0x0A0286C070, pairs_evf_va, OFF_SUBS_B78)
        subs_a25_va = build_subs("subs-a25", 0x0A02858E40, pairs_lcd_va, OFF_SUBS_A25)

    # ---- copy end (must cover cave; same mechanism as burst/stills) -------
    # 55ad: movz x8,#0x7000 ; movk x8,#0x408D,lsl16  (end 0x408D7000).
    # New end 0x408F0000 needs both words (low16 0x0000, page 0x408F);
    # both are patched with exact preimages.
    cur0 = img.u32(COPY_END_SITE)
    cur1 = img.u32(COPY_END_SITE + 4)
    if cur0 != _movz_x(8, 0x7000) or cur1 != _movk_x(8, 0x408D, 1):
        raise BuildError(
            f"copy-end preimage moved: {cur0:#010x} {cur1:#010x}")
    if COPY_END_VA >> 32:
        raise BuildError("copy-end VA needs a third movk word")
    pt.word("copy-end-lo", COPY_END_SITE, cur0,
            _movz_x(8, COPY_END_VA & 0xFFFF), "Window-2 copy end low16")
    pt.word("copy-end-hi", COPY_END_SITE + 4, cur1,
            _movk_x(8, (COPY_END_VA >> 16) & 0xFFFF, 1),
            "Window-2 copy end page")

    meta = {"cave": hex(CAVE_VA), "layout": layout}

    # ---- C20 in-place patches ---------------------------------------------
    if want_c20:
        # resolver bound + table
        pt.word("resolver-cmp", P.REL_RESOLVER_CMP7, P.WORD_CMP_W2_7,
                _cmp_wi(2, 9), "resolver cmp w2,#7 -> #9")
        pt.mov64_repoint("resolver-table", 0x404EDC38, 8, (0, 4, 8, 12),
                         P.REL_RESOLVER_TABLE, resolver9_va)
        # commit handler bounds
        bounds = [f for f in P.REL_COMMIT_BOUNDS]
        new_words = {
            0x404ED90C: _cmp_wi(8, 9), 0x404ED930: _cmp_wi(24, 9),
            0x404EDA14: _movz_w(25, 8), 0x404EDA48: _cmp_wi(24, 9),
            0x404EDA64: _cmp_wi(22, 8), 0x404ED998: _cmp_wi(8, 8),
            0x404EDAF0: _movz_w(23, 9), 0x404EDBA0: _movz_w(23, 9),
        }
        for va, stock_word, meaning in bounds:
            pt.word(f"commit-{va:#x}", va, stock_word, new_words[va], meaning)
        pt.mov64_repoint("jump-table", 0x404EDA6C, 10, (0, 4, 8, 16),
                         P.REL_JUMP_TABLE, jump9_va)
        # builder + lookup counts, builder bounds
        for pid, va in (("lcd-count", P.REL_LCD_COUNT7), ("evf-count", P.REL_EVF_COUNT7)):
            pt.word(pid, va, P.WORD_MOV_W1_7, _movz_w(1, 9))
        for va in P.REL_LOOKUP_COUNT_SITES:
            pt.word(f"lookup-count-{va:#x}", va, P.WORD_MOV_W1_7, _movz_w(1, 9))
        for pid, va, stock, after in (
                ("lcd-subtext-cmp", P.REL_LCD_CMP6, P.WORD_CMP_W20_6, _cmp_wi(20, 8)),
                ("evf-subtext-cmp", P.REL_EVF_CMP6, P.WORD_CMP_W20_6, _cmp_wi(20, 8)),
                ("lcd-grey-cmp", P.REL_LCD_GREYCMP6, P.WORD_CMP_W0_6, _cmp_wi(0, 8)),
                ("evf-grey-cmp", P.REL_EVF_GREYCMP6, P.WORD_CMP_W0_6, _cmp_wi(0, 8))):
            pt.word(pid, va, stock, after)
        # table repoints
        repoints = [
            ("icons", icons9_va, [
                (0x40463F8C, 26, (0, 12, 32, 56)), (0x4049CFBC, 26, (0, 12, 32, 56)),
                (0x40450FB0, 20, (0, 8, 16, 28)), (0x4046D57C, 10, (0, 12, 20, 32)),
                (0x404A0E0C, 10, (0, 12, 20, 32)), (0x404A8524, 20, (0, 8, 16, 28))],
             P.REL_ICONS),
            ("texts", texts9_va, [
                (P.REL_LCD_TEXTLOAD, 0, (0, 4, 8, 12)),
                (P.REL_EVF_TEXTLOAD, 20, (0, 4, 8, 12))], P.REL_TEXTS),
            ("lookup", lookup9_va, [
                (0x404640C0, 0, (0, 4, 8, 12)), (0x4049D0F4, 0, (0, 4, 8, 12)),
                (0x404ED950, 23, (0, 8, 12, 16)), (0x404EDD58, 19, (0, 4, 8, 12)),
                (0x404E6420, 19, (0, 4, 8, 16)), (0x404E7444, 19, (0, 4, 8, 12))],
             P.REL_LOOKUP),
            ("grey", grey9_va, [
                (0x40464290, 8, (0, 4, 8, 12)), (0x4049D2E8, 8, (0, 4, 8, 12)),
                (0x404ED8F0, 25, (0, 4, 8, 16)), (0x404EDA04, 26, (0, 4, 8, 20)),
                (0x4044EDD4, 8, (0, 4, 8, 12)), (0x404A6CF4, 8, (0, 4, 8, 12)),
                (0x404DBD44, 27, (0, 8, 16, 36))], P.REL_GREY),
        ]
        for name, new_va, sites, old_va in repoints:
            for site, reg, gaps in sites:
                pt.mov64_repoint(f"{name}-repoint-{site:#x}", site, reg, gaps,
                                 old_va, new_va)
        # lookup descriptor (0x43801A80): ptr -> cave lookup9, count 7 -> 9
        pt.put("lookup-desc-ptr", 0x43801A80, struct.pack("<Q", P.REL_LOOKUP),
               struct.pack("<Q", lookup9_va))
        pt.put("lookup-desc-count", 0x43801A88, struct.pack("<Q", 7),
               struct.pack("<Q", 9))
        # banners: ptr -> cave sub texts, count 7 -> 9
        for pid, banner in (("lcd-banner", P.REL_BANNER_LCD),
                            ("evf-banner", P.REL_BANNER_EVF)):
            pt.put(pid + "-ptr", banner + 8, struct.pack("<Q", P.REL_SUB_TEXTS),
                   struct.pack("<Q", sub_texts_va))
            pt.put(pid + "-count", banner + 0x10, struct.pack("<Q", 7),
                   struct.pack("<Q", 9))
        # entries: subs pointers -> cave clones
        for pid, entry_va, old_subs, new_subs in (
                ("entry-a78-subs", 0x0A02867F60, 0x0A0285ED10, subs_a78_va),
                ("entry-b78-subs", 0x0A02875090, 0x0A0286C070, subs_b78_va),
                ("entry-a25-subs", 0x0A028677C8, 0x0A02858E40, subs_a25_va)):
            pt.put(pid, entry_va + 8, struct.pack("<Q", old_subs),
                   struct.pack("<Q", new_subs))
        # screen tables: Release keys -> native 9-box screens 0x628/0x66E
        for pid, va, before, after in (
                ("screen-a78", 0x42A0376C, 0x625, 0x628),
                ("screen-b78", 0x42A03B1C, 0x66B, 0x66E),
                ("screen-a25", 0x42A03ECC, 0x625, 0x628)):
            pt.word(pid, va, before, after, "Release QA screen -> 9-box")
        meta["c20"] = {"resolver9": hex(resolver9_va), "jump9": hex(jump9_va),
                       "stubs": [hex(stub_c20_va), hex(stub_c25_va)]}

    # ---- AF in-place + cave patches ----------------------------------------
    if want_af:
        exclude = list(range(0x4697, 0x46A0)) + list(range(0x46A0, 0x46A4))
        ids_p = _free_item_ids(img, [(0x3396, 0x3400), (0x46A4, 0x4700)], 2, exclude)
        ids_m = _free_item_ids(img, [(0x395E, 0x3A00), (0x46A4, 0x4700)], 2,
                               exclude + ids_p)
        meta["af_items"] = {"photo": [hex(x) for x in ids_p],
                            "movie": [hex(x) for x in ids_m]}
        # cave tables first (bodies)
        af_commit_va = ins("af-commit-table", OFF_AF_TABLE,
                           struct.pack("<6I", *spec.AF_COMMIT_TABLE7))
        af_summary_va = ins("af-summary-table", OFF_AF_SUMMARY,
                            struct.pack("<7Q", *spec.AF_SUMMARY_TABLE7))
        # rows/events per page
        page_meta = []
        for pi, (pid_, desc_va, rows_va, ev_va, items, labels, icons) in enumerate(
                P.AF_FN_PAGES):
            off_rows = OFF_AF_ROWS_P if pi == 0 else OFF_AF_ROWS_M
            off_ev = OFF_AF_EV_P if pi == 0 else OFF_AF_EV_M
            new_items = ids_p if pi == 0 else ids_m
            stock_rows = [img.raw(rows_va + i * 44, 44) for i in range(5)]
            ev_ptrs = [struct.unpack("<Q", img.raw(ev_va + 8 * i, 8))[0]
                       for i in range(5)]
            tabs = {img.raw(p, 0x1E0) for p in ev_ptrs}
            if len(tabs) != 1:
                raise BuildError(f"page {pid_:#x} event tabs differ; "
                                 "pointer reuse unsafe")
            # order: Auto, People, Animal, Birds, Vehicle, Airplanes, Off
            def row(i, label=None, icon=None, item=None):
                r = bytearray(stock_rows[i])
                if label is not None:
                    struct.pack_into("<I", r, 0x00, label)
                if icon is not None:
                    struct.pack_into("<I", r, 0x14, icon)
                if item is not None:
                    struct.pack_into("<I", r, 0x18, item)
                return bytes(r)
            birds = row(3, spec.AF_NEW_ROWS[0][0], spec.AF_NEW_ROWS[0][1], new_items[0])
            planes = row(3, spec.AF_NEW_ROWS[1][0], spec.AF_NEW_ROWS[1][1], new_items[1])
            new_rows = [stock_rows[0], stock_rows[1], stock_rows[2], birds,
                        stock_rows[3], planes, stock_rows[4]]
            rows_blob = b"".join(new_rows)
            rows_cave_va = ins(f"af-rows-{pid_:#x}", off_rows, rows_blob)
            ev_order = [ev_ptrs[0], ev_ptrs[1], ev_ptrs[2], ev_ptrs[3],
                        ev_ptrs[3], ev_ptrs[3], ev_ptrs[4]]
            ev_cave_va = ins(f"af-events-{pid_:#x}", off_ev,
                             struct.pack("<7Q", *ev_order))
            pt.put(f"af-desc-{pid_:#x}-rows", desc_va + 0x10,
                   struct.pack("<Q", rows_va), struct.pack("<Q", rows_cave_va))
            pt.put(f"af-desc-{pid_:#x}-events", desc_va + 0x18,
                   struct.pack("<Q", ev_va), struct.pack("<Q", ev_cave_va))
            pt.put(f"af-desc-{pid_:#x}-count", desc_va + 0x20,
                   struct.pack("<I", 5), struct.pack("<I", 7))
            page_meta.append({"page": hex(pid_), "rows": hex(rows_cave_va),
                              "events": hex(ev_cave_va)})
        meta["af_pages"] = page_meta
        # handler + summary code sites
        pt.word("af-handler-cmp", P.AF_FN_HANDLER_CMP3, P.WORD_CMP_W9_3,
                _cmp_wi(9, 5), "AF handler cmp w9,#3 -> #5")
        pt.mov64_repoint("af-commit-repoint", 0x40521558, 9, (0, 4, 8, 12),
                         P.AF_FN_TABLE, af_commit_va)
        pt.word("af-summary-cmp", P.AF_FN_SUMMARY_CMP4, P.WORD_CMP_W0_4,
                _cmp_wi(0, 6), "AF summary cmp w0,#4 -> #6")
        pt.mov64_repoint("af-summary-repoint", 0x4051FA54, 8, (0, 4, 8, 12),
                         P.AF_FN_SUMMARY_TABLE, af_summary_va)

    # ---- finalise -----------------------------------------------------------
    crc = binascii.crc_hqx(bytes(pt.buf[:-2]), 0)
    pt.buf[-2:] = crc.to_bytes(2, "big")
    if binascii.crc_hqx(bytes(pt.buf), 0) != 0:
        raise BuildError("CRC residue nonzero")
    result = bytes(pt.buf)
    owned = []
    for r in pt.receipt:
        va = int(r["va"], 16)
        owned.append((va, va + r["bytes"]))
    meta.update({
        "eg": {"bytes": len(result), "sha256": _sha(result), "crc16": f"{crc:04x}"},
        "patches": pt.receipt,
    })
    return result, meta


def main() -> int:
    args = sys.argv[1:]
    base = Path(args[0]) if args else Path(
        "~/GitHub/zf-fw/build/zf-c301-release-20261208/"
        "stock-cli-video-r1/package/candidate.eg.bin")
    out = Path(args[1]) if len(args) > 1 else Path(
        "~/GitHub/zf-fw/build/zf-c301-release-20261208/"
        "popup-coverage-r1/quickmenu-candidate.eg.bin")
    want_af = "--af-only" not in args
    want_c20 = "--c20-only" not in args
    if "--af-only" in args:
        want_c20 = False
    if "--c20-only" in args:
        want_af = False
    data = base.read_bytes()
    result, meta = build(data, want_af=want_af, want_c20=want_c20)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(result)
    receipt_path = out.with_suffix(".receipt.json")
    receipt_path.write_text(json.dumps(
        {"base": str(base), "base_sha256": _sha(data),
         "candidate": str(out), **meta}, indent=2))
    print(f"candidate {out} sha256={meta['eg']['sha256']}")
    print(f"receipt {receipt_path} patches={len(meta['patches'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
