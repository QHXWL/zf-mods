"""Host tests for tools/firmware/menu_audit/integrity_v2.py (v2 lineage).

Synthetic small images with a configurable Layout exercise the checker
without the 79 MB EG: branch/MOVZ decoding, pool-entry defects
(NUL-in-length), descriptor/row/tab wiring, ft commit stubs, the absent
mega-lane scan, and the FW-Q grade/label slot mapping (slot2 must read
LT for grade 2, slot3 must read base 422 for grade 1).
"""
from __future__ import annotations

import struct
import unittest

from tools.firmware.menu_audit import integrity_v2 as V

SIZE = 0x60000


def make_layout(**over) -> V.Layout:
    kw = dict(
        base=0, size=SIZE, data_base=0, data_delta=0,
        registry_start=0x1000, registry_count=0x120, page_first=2,
        og_idx=0x30000, nraw_idx=0x32000, pr6014_pool=0x34000,
        rawq6015_tbl=0x36000, fwq_pool=0x37F00, fwq_idx=0x38000,
        raw_pool=0x3A000, log_txt=0x3C000, w4d_idx=0x3E000,
        stock_offs=0x48000, stock_strs=0x49000,
        resolver=0x10000, qm_text=0x10100, qm_miss=0x10180, og_text=0x10200,
        w4d_prefix=0x10300, w4d_lit=0x10380, pr_text=0x10400, log_text=0x10500,
        nraw_text=0x10600, qm_open=0x10700, qm_commit=0x10704, qm_sum=0x10708,
        ft_stubs=0x10800, prop_set=0x10900, tone_commit=0x10900, fs_commit=0x10904,
        mode_tab=0x10A00, icon_tab=0x10B00, ft_display_list=0x10C00,
        map_counts=0x10D00, map_pointers=0x10D40,
        qa_tables=(0x10E00, 0x10E40, 0x10E80),
        imx_arr_ram=0x10F00, cnt_arr_xip=0x10F40, stubs_va=0x11000,
        popup_sites=(("LK1", 0x11100),),
        stills_site=0x11200, stills_map=0x11300, fn_map=0x11340,
        movie_area_map=0x11380, w4d_word=0x11400,
        log_badge_icons=(0x0A7C,),
    )
    kw.update(over)
    return V.Layout(**kw)


class Img:
    def __init__(self):
        self.buf = bytearray(SIZE)
        self.str_off = 0x40000

    def put(self, va, data):
        self.buf[va:va + len(data)] = data

    def u32p(self, va, v):
        struct.pack_into("<I", self.buf, va, v)

    def u64p(self, va, v):
        struct.pack_into("<Q", self.buf, va, v)

    def ustr(self, s):
        va = self.str_off
        enc = s.encode("utf-16le")
        self.put(va, enc + b"\x00\x00")
        self.str_off += len(enc) + 2
        if self.str_off % 4:
            self.str_off += 4 - self.str_off % 4
        return va, len(enc)

    def page(self, L: V.Layout, pid, items, labels=None, helps=None):
        """Write a registry page; return (desc, rows, events)."""
        idx = pid - L.page_first
        rec = L.registry_start + idx * 0x60
        desc = 0x5000 + idx * 0x40
        rows = 0x20000 + idx * 0x100
        evs = rows + 0x80
        self.u64p(rec + 8, desc)
        self.u64p(rec + 0x18, pid << 16)
        self.u32p(desc, 0x80001000)
        self.u64p(desc + 8, 0)          # aux
        self.u64p(desc + 0x10, rows)
        self.u64p(desc + 0x18, evs)
        self.u32p(desc + 0x20, len(items))
        for i, item in enumerate(items):
            r = rows + i * 44
            self.u32p(r, (labels or {}).get(i, 0x404))
            self.u32p(r + 4, (helps or {}).get(i, 0xFFFF))
            self.u32p(r + 0x18, item)
            tab = 0x8000 + idx * 0x200 + i * 0x200
            self.u64p(evs + i * 8, tab)
            self.u64p(tab + 0xA8, 0x9000)       # handler (mapped)
            self.u64p(tab + 0xB8, 0x6C6)        # sentinel pagefield
        return desc, rows, evs


def enc_b(frm, to):
    imm = (to - frm) // 4
    return 0x14000000 | (imm & 0x03FFFFFF)


def movz(rd, imm, sf=1):
    return (sf << 31) | 0x52800000 | (imm << 5) | rd


def movk(rd, imm, sh=16, sf=1):
    return (sf << 31) | 0x72800000 | ((sh // 16) << 21) | (imm << 5) | rd


def fill_pools(img: Img, L: V.Layout, fwq_slot2: str, fwq_slot3: str):
    # OG idx 29x11 {va,len}
    for lang in range(29):
        for k in range(11):
            tid = 0x6009 + k
            s = "x"
            if lang == 1:
                s = {0x6009: "[FX] 6048x3402;  30p", 0x600C: "[FX 3:2] 4032x2688;  30p",
                     0x600F: "Video quality (N-RAW)"}.get(tid, "x")
            va, ln = img.ustr(s)
            img.u32p(L.og_idx + (lang * 11 + k) * 8, va)
            img.u32p(L.og_idx + (lang * 11 + k) * 8 + 4, ln)
    # NRAW 29x9 {ptr,len,0}
    for lang in range(29):
        for k in range(9):
            s = "N-RAW 12-bit (NEV)" if (lang == 1 and k == 6) else "ok"
            va, ln = img.ustr(s)
            img.u64p(L.nraw_idx + (lang * 9 + k) * 16, va)
            img.u32p(L.nraw_idx + (lang * 9 + k) * 16 + 8, ln)
    # PR 6014 / 6015 {ptr,len,0} x29
    for base, good in ((L.pr6014_pool, "ProRes 422 HQ 10-bit (MOV)"),
                       (L.rawq6015_tbl, "ProRes RAW 12-bit (MOV)")):
        for lang in range(29):
            va, ln = img.ustr(good if lang == 1 else "ok")
            img.u64p(base + lang * 16, va)
            img.u32p(base + lang * 16 + 8, ln)
    # LOG 29x4
    for lang in range(29):
        for k in range(4):
            va, ln = img.ustr("Log3G10" if (lang == 1 and k == 0) else "ok")
            img.u64p(L.log_txt + (lang * 4 + k) * 16, va)
            img.u32p(L.log_txt + (lang * 4 + k) * 16 + 8, ln)
    # FWQ head + idx 29x8
    for i, iid in enumerate((0x3031, 0x33AE, 0x3032, 0x33B3)):
        img.u32p(L.fwq_pool + i * 4, iid)
    slot_texts = ["Video quality (ProRes)", "ProRes 422 HQ", fwq_slot2, fwq_slot3,
                  "ProRes 422 Proxy", "ProRes 422 10-bit (MOV)",
                  "ProRes 422 LT 10-bit (MOV)", "ProRes 422 Proxy 10-bit (MOV)"]
    for lang in range(29):
        for slot in range(8):
            va, ln = img.ustr(slot_texts[slot] if lang == 1 else "ok")
            img.u32p(L.fwq_idx + (lang * 8 + slot) * 8, va)
            img.u32p(L.fwq_idx + (lang * 8 + slot) * 8 + 4, ln)
    # RAW pool {va,u16} 32 entries; entry2 empty
    for i in range(32):
        if i == 2:
            continue
        s = {0: "ProRes RAW HQ", 1: "ProRes RAW Standard"}.get(i, "ok")
        va, ln = img.ustr(s)
        img.u32p(L.raw_pool + i * 6, va)
        struct.pack_into("<H", img.buf, L.raw_pool + i * 6 + 4, ln)
    # W4D idx 29x4, k3 zero
    for lang in range(29):
        for k in range(3):
            va, ln = img.ustr("ok")
            img.u32p(L.w4d_idx + (lang * 4 + k) * 8, va)
            img.u32p(L.w4d_idx + (lang * 4 + k) * 8 + 4, ln)


class HelperTests(unittest.TestCase):
    def test_dec_b(self):
        self.assertEqual(V.dec_b(0x1000, enc_b(0x1000, 0x2000)), 0x2000)
        self.assertEqual(V.dec_b(0x2000, enc_b(0x2000, 0x1000)), 0x1000)

    def test_movz_both_widths(self):
        self.assertEqual(V.movz_imm(movz(8, 0x600F, sf=1)), 0x600F)
        self.assertEqual(V.movz_imm(movz(8, 0x600F, sf=0)), 0x600F)
        self.assertIsNone(V.movz_imm(0x14000000))

    def test_mov64_three_parts(self):
        words = [movz(8, 0x6BC4, sf=1), movk(8, 0x5108, 16), movk(8, 0xA028, 32), 0]
        get = lambda va: words[(va - 0x1000) // 4]
        self.assertEqual(V.mov64_value(get, 0x1000), 0xA02851086BC4)


class PoolEntryTests(unittest.TestCase):
    def setUp(self):
        self.img = Img()
        self.ck = V.Checker(bytes(self.img.buf), "synth", make_layout())

    def test_clean_entry(self):
        va, ln = self.img.ustr("ProRes 422 LT")
        ck = V.Checker(bytes(self.img.buf), "synth", make_layout())
        text, issues = ck.pool_entry(va, ln)
        self.assertEqual(text, "ProRes 422 LT")
        self.assertEqual(issues, [])

    def test_length_including_nul_flagged(self):
        va, ln = self.img.ustr("ProRes")
        ck = V.Checker(bytes(self.img.buf), "synth", make_layout())
        text, issues = ck.pool_entry(va, ln + 2)  # length includes the NUL
        self.assertTrue(any("U+0000" in i for i in issues), issues)

    def test_missing_terminator_flagged(self):
        va, ln = self.img.ustr("ProRes")
        # overwrite terminator
        self.img.buf[va + ln:va + ln + 2] = b"XX"
        ck = V.Checker(bytes(self.img.buf), "synth", make_layout())
        _t, issues = ck.pool_entry(va, ln)
        self.assertTrue(any("terminator" in i for i in issues), issues)


class WiringTests(unittest.TestCase):
    def test_descriptor_and_tab(self):
        img = Img()
        L = make_layout()
        img.page(L, 0x10D, [0x2FFF, 0x3000])
        ck = V.Checker(bytes(img.buf), "synth", L)
        d = ck.descriptor(0x10D)
        self.assertIsNotNone(d)
        self.assertEqual(d["count"], 2)
        row = ck.row_at(d["rows"], 0)
        self.assertEqual(row["item"], 0x2FFF)
        tab = ck.tab_at(d["events"], 0)
        self.assertTrue(ck.handler_ok(tab["handler_0xa8"]))
        self.assertTrue(ck.pagefield_ok(tab["pagefield_0xb8"]))

    def test_dangling_pagefield(self):
        img = Img()
        L = make_layout()
        desc, rows, evs = img.page(L, 0x10D, [0x2FFF])
        tab = struct.unpack_from("<Q", img.buf, evs)[0]
        struct.pack_into("<Q", img.buf, tab + 0xB8, 0x9999)
        ck = V.Checker(bytes(img.buf), "synth", L)
        self.assertFalse(ck.pagefield_ok(0x9999))

    def test_absent_lanes_on_empty_registry(self):
        ck = V.Checker(bytes(Img().buf), "synth", make_layout())
        ck.check_absent_lanes()
        statuses = {(f["check"], f["target"]): f["status"] for f in ck.findings}
        self.assertEqual(statuses[("absent-lanes", "C20/C25")], "PASS")
        self.assertEqual(statuses[("absent-lanes", "battery-toggle")], "PASS")

    def test_ft_stubs(self):
        img = Img()
        L = make_layout()
        for v in range(7):
            stub = L.ft_stubs + 16 * v
            img.u32p(stub, movz(0, 0xE07, sf=0))
            img.u32p(stub + 4, movk(0, 0x0600, 16, sf=0))
            img.u32p(stub + 8, movz(1, v, sf=0))
            img.u32p(stub + 12, enc_b(stub + 12, L.prop_set))
        img.u32p(L.ft_stubs + 16 * 7, 0xF81F0FFE)
        for i, iid in enumerate((0x3037, 0x3036, 0x3035, 0x3034, 0x3000, 0x2FFF)):
            img.u32p(L.ft_display_list + i * 4, iid)
        ck = V.Checker(bytes(img.buf), "synth", L)
        ck.check_ft_stubs()
        fails = [f for f in ck.findings if f["status"] == "FAIL"]
        self.assertEqual(fails, [], fails)


class FwqSlotTests(unittest.TestCase):
    def _fwq_fails(self, slot2, slot3):
        img = Img()
        L = make_layout()
        fill_pools(img, L, slot2, slot3)
        ck = V.Checker(bytes(img.buf), "synth", L)
        ck.check_text_pools()
        return [f for f in ck.findings
                if f["status"] == "FAIL" and f["target"].startswith("FWQ slot")]

    def test_swapped_lt422_detected(self):
        fails = self._fwq_fails("ProRes 422", "ProRes 422 LT")
        self.assertEqual(len(fails), 2, fails)

    def test_correct_lt422_passes(self):
        fails = self._fwq_fails("ProRes 422 LT", "ProRes 422")
        self.assertEqual(fails, [])


if __name__ == "__main__":
    unittest.main()
