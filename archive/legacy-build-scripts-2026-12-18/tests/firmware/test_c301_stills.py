#!/usr/bin/env python3
"""Offline tests for the Zf C3.01 still image-area stage.

These tests prove byte-level menu/table registration only.  They do not prove
that a camera records a cropped file; that requires physical clips.
"""
import binascii
import hashlib
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STILLS = ROOT / "tools/firmware/c301_stills"
sys.path.insert(0, str(STILLS))
import areas  # noqa: E402
import capture  # noqa: E402
import icons  # noqa: E402
import stage  # noqa: E402
import quick  # noqa: E402

BASE_EG = Path(os.environ.get(
    "ZF_STOCK_EG",
    "~/GitHub/zf-fw/firmware/qemu-inputs/eg2110_030100.bi"))


class StillsStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not BASE_EG.is_file():
            raise unittest.SkipTest("stock C3.01 EG absent")
        cls.base = BASE_EG.read_bytes()
        cls.image = stage.apply(cls.base)

    # -- helpers ---------------------------------------------------------
    def u16(self, va):
        return stage._read_u16(self.image, va)

    def u32(self, va):
        return stage._read_u32(self.image, va)

    def u64(self, va):
        return stage._read_u64(self.image, va)

    def cave_bytes(self, offset, size):
        return stage._get(self.image, stage.CAVE_VA + offset, size)

    def row(self, index):
        raw = self.cave_bytes(stage.CAVE_ROWS + index * areas.ROW_BYTES,
                              areas.ROW_BYTES)
        return struct.unpack("<11I", raw)

    def event_handler(self, row_index):
        events = self.u64(stage.DESCRIPTOR_VA + 0x18)
        table = self.u64(events + 8 * row_index)
        for record in range(areas.EVENT_TABLE_BYTES // 32):
            if self.u64(table + record * 32) == 0x2AF:
                return self.u64(table + record * 32 + 8)
        self.fail("OK event missing from row %d" % row_index)

    def sizing_words(self, table_va, slot, count):
        ptr = self.u64(table_va + 8 * slot)
        return struct.unpack_from("<%dI" % count, self.image, stage._off(ptr))

    # -- 1. seven-row order and item IDs ---------------------------------
    def test_seven_visible_rows_in_order(self):
        self.assertEqual(self.u16(stage.DESCRIPTOR_VA + 0x20) & 0xFFFF, 7)
        self.assertEqual(self.u32(stage.DESCRIPTOR_VA + 0x20) & 0xFFFF, 7)
        expected = [
            ("fx", 0, areas.ITEM_FX),
            ("dx", 1, areas.ITEM_DX),
            ("aps_h", 3, areas.ITEM_APS_H),
            ("1_1", 8, areas.ITEM_1_1),
            ("16_9", 4, areas.ITEM_16_9),
            ("239", 2, areas.ITEM_239),
            ("6524", 6, areas.ITEM_6524),
        ]
        for index, (key, slot, item) in enumerate(expected):
            row = self.row(index)
            self.assertEqual(row[6], item, key)
            self.assertEqual(areas.ROWS[index].key, key)
            self.assertEqual(areas.ROWS[index].slot, slot)
            self.assertEqual(row[4], areas.FLAGS_VISIBLE_RADIO, key)
        self.assertEqual([r.key for r in areas.ROWS],
                         [e[0] for e in expected])

    def test_item_ids_unique_and_hidden_disable_removed(self):
        items = [self.row(i)[6] for i in range(7)]
        self.assertEqual(len(set(items)), 7)
        self.assertNotIn(areas.ITEM_HIDDEN_DISABLE, items)
        self.assertNotIn(0x2AC9, items)
        self.assertNotIn(0xFFFF, items)
        new_items = [areas.ITEM_APS_H, areas.ITEM_239, areas.ITEM_6524]
        self.assertEqual(len(set(new_items)), 3)
        for value in new_items:
            self.assertNotIn(value, (areas.ITEM_HIDDEN_DISABLE,
                                     areas.ITEM_FX, areas.ITEM_DX,
                                     areas.ITEM_1_1, areas.ITEM_16_9))

    def test_new_rows_use_clean_room_icons(self):
        seen = set()
        for index, area in ((2, areas.AREAS["aps_h"]),
                            (5, areas.AREAS["239"]),
                            (6, areas.AREAS["6524"])):
            row = self.row(index)
            self.assertEqual(row[0], area.text_tid)
            self.assertEqual(area.label, areas.label_for(row[0]))
            self.assertEqual(row[5], area.icon_id)
            self.assertIn(row[5], icons.ICON_NUMBERS)
            self.assertEqual(row[4], areas.FLAGS_VISIBLE_RADIO)
            seen.add(row[5])
        self.assertEqual(seen, set(icons.MENU_NUMBERS))

    def test_stock_rows_preserved(self):
        stock = self.base
        for index, template in ((0, 0), (1, 1), (3, 3), (4, 4)):
            start = stage._va_off(stage.ROWS_VA) + template * areas.ROW_BYTES
            expected = stock[start:start + areas.ROW_BYTES]
            got = self.cave_bytes(stage.CAVE_ROWS + index * areas.ROW_BYTES,
                                  areas.ROW_BYTES)
            self.assertEqual(got, expected)
        # Stock aux records for the four retained rows.
        for index, template in ((0, 0), (1, 1), (3, 3), (4, 4)):
            start = stage._va_off(stage.AUX_VA) + template * areas.STOCK_AUX_BYTES
            expected = stock[start:start + areas.STOCK_AUX_BYTES]
            got = self.cave_bytes(stage.CAVE_AUX + index * areas.STOCK_AUX_BYTES,
                                  areas.STOCK_AUX_BYTES)
            self.assertEqual(got, expected)

    def test_handler_vector_is_stock(self):
        for index, expected in areas.HANDLER_VECTOR_SLOTS:
            self.assertEqual(self.u64(areas.HANDLER_VECTOR_VA + 8 * index),
                             expected)
        self.assertEqual(self.u64(areas.PAGE_RECORD_VA + 0x50),
                         areas.DESCRIPTOR_VA)

    # -- 2. commit values and reopen persistence -------------------------
    def test_commit_values_are_native_slots(self):
        for index, row in enumerate(areas.ROWS):
            handler = self.event_handler(index)
            self.assertEqual(handler, stage.handler_va(row.slot))
            ds, slot = stage.decode_handler(self.image, handler)
            self.assertEqual(ds, areas.DS_STILL_AREA)
            self.assertEqual(slot, row.slot)
            self.assertEqual(stage.handler_va(row.slot), handler)
        self.assertEqual([self.row(i)[6] for i in range(7)],
                         [r.item_id for r in areas.ROWS])

    def test_reopen_persistence_uses_native_ds(self):
        for row in areas.ROWS:
            saved, cursor = areas.reopen(row.slot)
            self.assertEqual(saved, row.slot)
            self.assertEqual(cursor, areas.row_index_for_slot(row.slot))
            self.assertEqual(areas.commit(row.slot), row.slot)
        # Unknown/foreign saved value fails closed to the FX row.
        self.assertEqual(areas.cursor_index(0xFFFF), 0)
        self.assertEqual(areas.cursor_index(99), 0)
        self.assertEqual(areas.DS_STILL_AREA, 0x07000500)

    def test_commit_handler_writes_ds_and_branches_to_setter(self):
        for row in areas.ROWS:
            handler = stage.handler_va(row.slot)
            words = struct.unpack_from("<4I", self.image, stage._va_off(handler))
            self.assertEqual(words[3] >> 26, 0b000101)  # B
            target = handler + 12 + stage.decode_b(words[3])
            self.assertEqual(target, areas.PROP_SET_BRANCH_VA)
            self.assertEqual(stage.decode_handler(self.image, handler),
                             (areas.DS_STILL_AREA, row.slot))

    # -- 3. captured-dimension tables (offline table values) -------------
    def test_captured_dimension_tables(self):
        for key, slot in (("aps_h", 3), ("239", 2), ("6524", 6)):
            area = areas.AREAS[key]
            self.assertEqual(self.sizing_words(stage.PTR_RAW, slot, 3),
                             (areas.packed(*area.raw),) * 3)
            self.assertEqual(self.sizing_words(stage.PTR_JPEG_LMS, slot, 3),
                             tuple(areas.packed(*x) for x in area.jpeg_lms))
            self.assertEqual(self.sizing_words(stage.PTR_WINDOW, slot, 3),
                             (areas.packed(*area.raw), 0, 0))
            self.assertEqual(self.sizing_words(stage.PTR_QRAW, slot, 1),
                             (areas.packed(*area.qraw),))
            self.assertEqual(self.sizing_words(stage.PTR_QJPG, slot, 1),
                             (areas.packed(*area.qjpg),))
            l_pk = areas.packed(*area.jpeg_lms[0])
            self.assertEqual(self.sizing_words(stage.PTR_JPEG_OUT, slot, 6),
                             (l_pk, l_pk, l_pk, 0, 0, 0))
            crop_pk = areas.packed(*areas.crop_border(area))
            self.assertEqual(self.sizing_words(stage.PTR_CROP0, slot, 6),
                             (crop_pk, crop_pk, crop_pk, 0, 0, 0))
            self.assertEqual(self.u32(stage.DATA_ORIGIN + 4 * slot),
                             areas.packed(*area.origin))

    def test_dimension_relationships(self):
        full = areas.FULL_JPEG
        self.assertEqual(full, (6048, 4032))
        self.assertEqual(areas.AREAS["aps_h"].jpeg_lms[0], (4656, 3104))
        for key in ("239", "6524"):
            area = areas.AREAS[key]
            l_w, l_h = area.jpeg_lms[0]
            ratio = l_w / l_h
            if key == "239":
                self.assertAlmostEqual(ratio, 2.39, delta=0.01)
            else:
                self.assertAlmostEqual(ratio, 65 / 24, delta=0.01)
            self.assertEqual(area.raw[0], areas.FULL_RAW[0])
            self.assertGreaterEqual(area.origin[0], 0)
            self.assertGreaterEqual(area.origin[1], 0)
            self.assertLessEqual(area.origin[0] + area.raw[0], areas.FULL_RAW[0])
            self.assertLessEqual(area.origin[1] + area.raw[1], areas.FULL_RAW[1])
            self.assertEqual(area.qraw, (area.raw[0] // 4, area.raw[1] // 4))
            self.assertEqual(area.qjpg, (l_w // 4, l_h // 4))

    def test_stock_sizing_slots_untouched(self):
        # FX raw stays 6064x4040 and 1:1 stays 4032x4032.
        self.assertEqual(self.sizing_words(stage.PTR_RAW, 0, 3),
                         (areas.packed(6064, 4040),) * 3)
        self.assertEqual(self.sizing_words(stage.PTR_JPEG_LMS, 8, 3),
                         (areas.packed(4032, 4032),
                          areas.packed(3024, 3024),
                          areas.packed(2016, 2016)))

    # -- 4. EXIF, playback class, preview columns ------------------------
    def test_exif_crop_factors(self):
        pairs = stage._read_exif_pairs(self.image)
        self.assertEqual(pairs[3], 13)
        self.assertEqual(pairs[2], 11)
        self.assertEqual(pairs[6], 11)
        # Untouched stock factors.
        for slot, factor in ((0, 10), (1, 15), (4, 10), (8, 13)):
            self.assertEqual(pairs[slot], factor)

    def test_playback_class_and_preview_columns(self):
        for slot, value in ((3, 0), (2, 1), (6, 1)):
            self.assertEqual(self.u32(areas.PB_CLASS_TABLE_VA + 4 * slot), value)
            self.assertEqual(areas.playback_class(slot), value)
            self.assertEqual(areas.preview_columns_id(slot), value + 5)
        for entry_id in (5, 6):
            ptrs = stage._preview_entry_offsets(self.image, entry_id)
            self.assertEqual(len(ptrs), 3)
            for ptr in ptrs:
                values = struct.unpack_from(
                    "<20H", self.image, stage._va_off(ptr))
                self.assertEqual(len(values), areas.PREVIEW_ROWS * areas.PREVIEW_COLUMNS)
                self.assertNotEqual(set(values), {0xFFFF})

    # -- 5. 29-language English-first text -------------------------------
    def test_text_hook_and_english_first_labels(self):
        branch = stage.decode_b(self.u32(0x40338EE8))
        self.assertEqual(0x40338EE8 + branch, stage.CAVE_VA + stage.CAVE_STUB)
        decoded = stage.decode_text_stub(self.image)
        self.assertEqual([tid for tid, _p, _l in decoded],
                         list(areas.CUSTOM_TEXT_TIDS))
        expected = [areas.LABEL_APS_H, areas.LABEL_239, areas.LABEL_6524]
        for (tid, ptr, length), label in zip(decoded, expected):
            raw = self.image[stage._va_off(ptr):stage._va_off(ptr) + length]
            self.assertEqual(raw, label.encode("utf-16le"))  # no NUL: the renderer draws it as a box
            for language in range(29):
                self.assertEqual(areas.label_for(tid, language), label)

    def test_text_stub_executes_in_fwq(self):
        fwq = Path("~/GitHub/zf-fw/projects/firmware-builds/"
                   "zf-final-merged-20261204/tools/fwq")
        if not (fwq / "cpu.py").is_file():
            self.skipTest("fwq CPU emulator absent")
        sys.path.insert(0, str(fwq))
        import cpu  # noqa: F401
        ret = 0xDEAD0000
        for tid, label in ((areas.TEXT_TID_APS_H, areas.LABEL_APS_H),
                           (areas.TEXT_TID_239, areas.LABEL_239),
                           (areas.TEXT_TID_6524, areas.LABEL_6524)):
            outbuf = 0xA0000000
            c = cpu.Cpu(self.image, {"x0": 1, "x1": tid, "x2": outbuf,
                                     "x3": outbuf + 8, "x30": ret,
                                     "sp": 0xA0F000000}, {})
            self.assertEqual(c.run(stage.CAVE_VA + stage.CAVE_STUB, {ret},
                                   max_steps=100, keep_lr=True), ret)
            ptr, length = c.rd(outbuf, 8), c.rd(outbuf + 8, 4)
            raw = self.image[stage._va_off(ptr):stage._va_off(ptr) + length]
            self.assertEqual(raw, label.encode("utf-16le"))  # no NUL: the renderer draws it as a box
        # A non-custom TID must fall through to the displaced stock instruction.
        c = cpu.Cpu(self.image, {"x0": 1, "x1": 0x1234, "x2": 0xA0000000,
                                 "x3": 0xA0000008, "x30": ret,
                                 "sp": 0xA0F000000}, {})
        self.assertEqual(c.run(stage.CAVE_VA + stage.CAVE_STUB,
                               {ret, stage.TEXT_HOOK_NEXT_VA},
                               max_steps=100, keep_lr=True),
                         stage.TEXT_HOOK_NEXT_VA)

    def test_crop_badges_are_framed_and_65_is_not_2_7(self):
        import icons
        self.assertEqual([text for _n, text, _s in icons.BADGES], ["HX", "2.4", "65"])
        width, height, rows = icons.decode_gray8(icons.png_bytes(icons.ICON_6524))
        self.assertEqual((width, height), (36, 36))
        self.assertTrue(rows[2][3] and rows[2][4])          # top frame
        self.assertTrue(rows[33][3] and rows[33][4])        # bottom frame
        self.assertTrue(rows[3][2] and rows[4][2])          # left frame
        self.assertTrue(rows[3][33] and rows[4][33])        # right frame

    def test_text_pool_covers_29_languages(self):
        pool, index = areas.text_pool()
        self.assertEqual(len(index), 29 * 3)
        self.assertEqual(len({entry[0] for entry in index}), 3)
        for tid, offset, length in index:
            self.assertEqual(pool[offset:offset + length].decode("utf-16le").rstrip("\x00"), areas.label_for(tid))
        self.assertGreater(len(pool), 0)

    # -- 5b. capture path ------------------------------------------------
    def stock_u64(self, va):
        return stage._read_u64(self.base, va)

    def stock_sizing(self, table_va, slot, count):
        ptr = self.stock_u64(table_va + 8 * slot)
        return struct.unpack_from("<%dI" % count, self.base, stage._off(ptr))

    def rawout(self, image, slot):
        return struct.unpack_from("<10I", image,
                                  stage._data_off(capture.RAWOUT_VA + 40 * slot))

    def t1(self, image, slot):
        return struct.unpack_from("<18I", image,
                                  stage._data_off(capture.T1_VA + 72 * slot))

    def test_rawout_formula_matches_all_stock_witnesses(self):
        for slot in (0, 1, 4, 8):
            raw = self.stock_sizing(stage.PTR_RAW, slot, 3)[0]
            w, h = raw & 0xFFFF, raw >> 16
            self.assertEqual(capture.rawout_row(w, h),
                             self.rawout(self.base, slot), "slot %d" % slot)
        # The stock slot 6 video reservation uses the 3856x2176 window.
        self.assertEqual(capture.rawout_row(3856, 2176),
                         self.rawout(self.base, 6))

    def test_t1_formula_matches_all_stock_witnesses(self):
        for slot in (0, 1, 4, 8):
            lms_pk = self.stock_sizing(stage.PTR_JPEG_LMS, slot, 3)
            lms = tuple((v & 0xFFFF, v >> 16) for v in lms_pk)
            self.assertEqual(capture.t1_row(lms), self.t1(self.base, slot),
                             "slot %d" % slot)
        self.assertEqual(capture.t1_row(((1920, 1080),) * 3),
                         self.t1(self.base, 6))

    def test_still_isp_synthesizer_reproduces_stock(self):
        for slot in (0, 1, 8):
            raw = self.stock_sizing(stage.PTR_RAW, slot, 3)[0]
            lms_pk = self.stock_sizing(stage.PTR_JPEG_LMS, slot, 3)
            origin = stage._read_u32(self.base, stage.DATA_ORIGIN + 4 * slot)
            w, h = raw & 0xFFFF, raw >> 16
            lw, lh = lms_pk[0] & 0xFFFF, lms_pk[0] >> 16
            lms = tuple((v & 0xFFFF, v >> 16) for v in lms_pk)
            k, s = capture.still_k0_s0(slot, lms, (origin & 0xFFFF, origin >> 16),
                                       ((w - lw) // 2, (h - lh) // 2))
            kptr = self.stock_u64(capture.ISP_K0_VA + 8 * slot)
            sptr = self.stock_u64(capture.ISP_S0_VA + 8 * slot)
            self.assertEqual(k, struct.unpack_from("<94I", self.base,
                                                   stage._off(kptr)),
                             "k0 slot %d" % slot)
            self.assertEqual(s, struct.unpack_from("<14I", self.base,
                                                   stage._off(sptr)),
                             "s0 slot %d" % slot)
        # 16:9 differs only in the three NNIN output words (k78/k80/k81), which
        # are aspect-class constants rather than rectangle functions.
        slot = 4
        lms_pk = self.stock_sizing(stage.PTR_JPEG_LMS, slot, 3)
        raw = self.stock_sizing(stage.PTR_RAW, slot, 3)[0]
        lms = tuple((v & 0xFFFF, v >> 16) for v in lms_pk)
        k, s = capture.still_k0_s0(slot, lms, (0, 312), (8, 8))
        kptr = self.stock_u64(capture.ISP_K0_VA + 8 * slot)
        stock_k = struct.unpack_from("<94I", self.base, stage._off(kptr))
        self.assertEqual([i for i in range(94) if k[i] != stock_k[i]],
                         [78, 80, 81])
        sptr = self.stock_u64(capture.ISP_S0_VA + 8 * slot)
        self.assertEqual(s, struct.unpack_from("<14I", self.base,
                                               stage._off(sptr)))

    def test_aps_h_isp_geometry_is_the_donor_geometry(self):
        spec = areas.AREAS["aps_h"]
        (k, s), _crop = stage._aps_h_still_isp()
        self.assertEqual((k[0] & 0xFFFF, k[0] >> 16), (4656, 704))
        self.assertEqual((k[1] & 0xFFFF, k[1] >> 16), (3104, 468))
        self.assertEqual((s[3] & 0xFFFF, s[3] >> 16), (2320, 1552))
        self.assertEqual((k[2] >> 8) & 0xFF, 1)
        # Expeed 7 grid invariants.
        self.assertLessEqual(s[5] & 0xFFFF, s[3] & 0xFFFF)
        self.assertLessEqual(s[5] >> 16, s[3] >> 16)
        # Live View: 1552x1034 @ (234,154), stats half 512.
        template = stage._get(self.base, capture.FX_K1_TEMPLATE_VA,
                              capture.K1_BYTES)
        _k1, s1 = capture.lv_k1_s1(template, capture.APS_H_LV)
        self.assertEqual((s1[26], s1[27]), (1552, 1034))
        self.assertEqual((s1[2], s1[3]), (234, 154))
        self.assertEqual((s1[4], s1[5]), (1552, 512))
        self.assertEqual((s1[8], s1[9]), (1500, 480))
        self.assertEqual((s1[12], s1[13]), (60, 40))
        # BADA still/LV invariants.
        capture.validate_badca0(capture.BADCA0_APS_H)
        capture.validate_badcf0(capture.BADCF0_APS_H)

    def test_aps_h_capture_tables_installed(self):
        spec = areas.AREAS["aps_h"]
        self.assertEqual(self.rawout(self.image, 3),
                         capture.rawout_row(*spec.raw))
        self.assertEqual(self.t1(self.image, 3), capture.t1_row(spec.jpeg_lms))
        self.assertEqual(self.u64(capture.ISP_K0_VA + 24),
                         stage.CAVE_VA + stage.CAVE_K0)
        self.assertEqual(self.u64(capture.ISP_S0_VA + 24),
                         stage.CAVE_VA + stage.CAVE_S0)
        self.assertEqual(self.u64(capture.ISP_K1_VA + 24),
                         stage.CAVE_VA + stage.CAVE_K1)
        self.assertEqual(self.u64(capture.ISP_S1_VA + 24),
                         stage.CAVE_VA + stage.CAVE_S1)
        self.assertEqual(self.u64(capture.BADCA0_VA + 24),
                         stage.CAVE_VA + stage.CAVE_BADCA0)
        self.assertEqual(self.u64(capture.BADCF0_VA + 24),
                         stage.CAVE_VA + stage.CAVE_BADCF0)
        self.assertEqual(self.u64(capture.BADA48_VA + 24),
                         stage.CAVE_VA + stage.CAVE_BADA_ST)
        self.assertEqual(self.u64(capture.MAX_JT_VA + 24),
                         stage.CAVE_VA + stage.CAVE_MAX_JT)
        self.assertEqual(self.u64(stage.CAP_CROP_ORIG_JT + 24),
                         stage.CAVE_VA + stage.CAVE_CROP_ORIG)
        # The cave structs are the synthesized donor tables.
        (k, s), _ = stage._aps_h_still_isp()
        self.assertEqual(struct.unpack_from("<94I", self.image,
                                            stage._va_off(stage.CAVE_VA + stage.CAVE_K0)),
                         k)
        self.assertEqual(self.u32(capture.SENSOR_TIMING_VA + 12), 8600)
        self.assertEqual(self.u64(capture.SAPP_MODE_JT_VA + 24),
                         capture.SAPP_MODE_7)
        self.assertEqual(self.u32(capture.LIT_AF_MAP_VA + 8), 8)

    def test_aps_h_af_grids_and_selectors(self):
        base = stage._data_off(capture.AF_MULTI_0_VA)
        rec = struct.unpack_from("<14h", self.image,
                                 base + 3 * capture.AF_AREA_BYTES)
        self.assertEqual(rec, (360, 280, 5688, 3752, 342, 374, 16, 16,
                               310, 342, 17, 0, 11, 0))
        nonzero = 0
        for set_index in range(capture.AF_MULTI_SETS):
            off = base + set_index * capture.AF_SET_BYTES + 3 * capture.AF_AREA_BYTES
            words = struct.unpack_from("<14h", self.image, off)
            nonzero += any(words)
            if words[6]:
                self.assertLessEqual(words[10], 17)
                self.assertLessEqual(words[12], 11)
        self.assertGreater(nonzero, 40)
        single = stage._data_off(capture.AF_SINGLE_0_VA) + 3 * capture.AF_AREA_BYTES
        self.assertEqual(struct.unpack_from("<14h", self.image, single),
                         (608, 384, 5440, 3648, 192, 208, 16, 16,
                          160, 176, 29, 0, 17, 0))
        self.assertEqual(self.u32(stage.CAP_AF_GUI_MAP + 12), 8)
        self.assertEqual(self.u64(stage.CAP_AF_DIMS_JT + 8),
                         capture.AF_DIMS_LMS)

    def test_wide_modes_have_consistent_isp_and_bada(self):
        for key, slot in (("239", 2), ("6524", 6)):
            area = areas.AREAS[key]
            self.assertEqual(self.rawout(self.image, slot),
                             capture.rawout_row(*area.raw))
            self.assertEqual(self.t1(self.image, slot),
                             capture.t1_row(area.jpeg_lms))
            # Derived ISP blocks are installed ...
            for table_va in (capture.ISP_K0_VA, capture.ISP_S0_VA,
                             capture.ISP_K1_VA, capture.ISP_S1_VA):
                self.assertNotEqual(self.u64(table_va + 8 * slot), 0)
            for table_va, expected in (
                    (capture.BADCA0_VA, capture.full_width_badca0(area.jpeg_lms[0][1])),
                    (capture.BADCF0_VA, capture.FULL_WIDTH_BADCF0)):
                ptr = self.u64(table_va + 8 * slot)
                self.assertEqual(struct.unpack("<7H", stage._get(self.image, ptr, 14)),
                                 expected)
            lv = capture.wide_lv_spec(slot)
            self.assertEqual(lv["lv_oy"] * 2 + lv["lv_h"], 1342)
            self.assertEqual(lv["lv_oy"] % 2, 0)
            lv_ptr = self.u64(capture.BADA00_VA + 8 * slot)
            self.assertEqual(lv_ptr, self.u64(capture.BADA90_VA + 8 * slot))
            self.assertEqual(struct.unpack("<4H", stage._get(self.image, lv_ptr + 0x60, 8)),
                             (lv["lv_ox"], lv["lv_oy"], lv["lv_w"], lv["lv_h"]))
            self.assertEqual(self.u32(capture.SENSOR_TIMING_VA + 4 * slot), 8600)
            self.assertEqual(self.u64(capture.SAPP_MODE_JT_VA + 8 * slot),
                             self.stock_u64(capture.SAPP_MODE_JT_VA + 32))
            self.assertEqual(set(capture.missing_links(slot)), {
                "lit_af_map", "ae_area_class", "roi_bounds", "af_gui_map",
                "distortion", "bayer_q16", "bayer_q32", "ae_awb_twin",
            })
            for link in ("rawout", "t1"):
                self.assertEqual(capture.link_provenance(slot, link),
                                 "STOCK_FORMULA")
            for link in ("k0", "s0", "k1", "s1", "af_multi", "af_single",
                         "max_jt", "lcd_lv"):
                self.assertEqual(capture.link_provenance(slot, link),
                                 "WITNESS_RULE")

    def test_capture_preimages_fail_closed(self):
        def set_byte(va, value=1, index=0):
            def mutate(image):
                image[stage._data_off(va) + index] = value
            return mutate

        self._assert_fails(set_byte(capture.RAWOUT_VA + 3 * 40, 1),
                           "RAWOUT slot 3")
        self._assert_fails(set_byte(capture.RAWOUT_VA + 6 * 40, 1),
                           "RAWOUT slot 6")
        self._assert_fails(set_byte(capture.T1_VA + 3 * 72, 1), "T1 slot 3")
        self._assert_fails(set_byte(capture.ISP_K0_VA + 24, 1), "K0 slot 3")
        self._assert_fails(set_byte(capture.BADA48_VA + 24, 1), "BADA48 slot 3")
        self._assert_fails(set_byte(capture.RAW_ALT_VA + 24, 1), "RAW_ALT slot 6")
        self._assert_fails(set_byte(capture.AF_MULTI_0_VA + 3 * 0x1C, 1),
                           "AF slot 3")
        self._assert_fails(set_byte(capture.AF_MULTI_0_VA, 1), "FX AF record")
        self._assert_fails(set_byte(capture.AF_DIMS_JT_VA + 8, 1),
                           "AF dims slot 2")
        self._assert_fails(set_byte(capture.SENSOR_TIMING_VA + 12, 1),
                           "sensor timing slot 3")


    def test_copy_endpoint_covers_cave(self):
        words = struct.unpack_from("<2I", self.image,
                                   stage._va_off(stage.COPY_END_SITE))
        self.assertEqual(words[0], stage.enc_movz_x(8, stage.COPY_END_VA & 0xFFFF))
        self.assertEqual(words[1], stage.enc_movk_x(8, (stage.COPY_END_VA >> 16) & 0xFFFF, 1))
        endpoint = (stage.COPY_END_VA)
        self.assertGreaterEqual(endpoint, stage.CAVE_VA + stage.CAVE_BYTES)
        self.assertGreaterEqual(endpoint, stage.CAVE_VA + stage.CAVE_STRINGS + 0x100)

    def test_output_identity_and_crc(self):
        self.assertEqual(len(self.image), len(self.base))
        self.assertEqual(binascii.crc_hqx(self.image, 0), 0)
        self.assertEqual(binascii.crc_hqx(self.image[:-2], 0),
                         struct.unpack(">H", self.image[-2:])[0])

    def test_deterministic(self):
        again = stage.apply(self.base)
        self.assertEqual(hashlib.sha256(again).hexdigest(),
                         hashlib.sha256(self.image).hexdigest())

    def test_only_expected_windows_change(self):
        allowed = [(stage._va_off(stage.CAVE_VA),
                    stage._va_off(stage.CAVE_VA) + stage.CAVE_BYTES),
                   (stage._off(areas.DESCRIPTOR_VA),
                    stage._off(areas.DESCRIPTOR_VA) + 0x50),
                   (stage._va_off(areas.EXIF_TABLE_VA),
                    stage._va_off(areas.EXIF_TABLE_VA) + 80),
                   (stage._va_off(areas.PB_CLASS_TABLE_VA),
                    stage._va_off(areas.PB_CLASS_TABLE_VA) + 36),
                   (stage._va_off(stage.TEXT_HOOK_VA),
                    stage._va_off(stage.TEXT_HOOK_VA) + 4),
                   (stage._va_off(stage.COPY_END_SITE),
                    stage._va_off(stage.COPY_END_SITE) + 8),
                   (len(self.base) - 2, len(self.base))]
        for name, table_va, count in stage.SIZING_TABLES:
            for slot in areas.NEW_SLOTS:
                ptr = self.u64(table_va + 8 * slot)
                start = stage._off(ptr)
                allowed.append((start, start + count * 4))
        for slot in areas.NEW_SLOTS:
            start = stage._off(stage.DATA_ORIGIN + 4 * slot)
            allowed.append((start, start + 4))
        allowed.extend(stage.capture_write_windows())
        for va, before, _ in quick.plan(self.base):
            start = stage._off(va)
            allowed.append((start, start + len(before)))

        def covered(offset):
            return any(a <= offset < b for a, b in allowed)

        changed = [i for i, (a, b) in enumerate(zip(self.base, self.image)) if a != b]
        outside = [i for i in changed if not covered(i)]
        self.assertEqual(outside, [])
        self.assertGreater(len(changed), 100)

    # -- 5c. wide (2.39:1 / 65:24) derived class ---------------------
    def test_wide_still_class_rule_reproduces_stock_16_9(self):
        # The same full-width rule, applied to the stock 16:9 geometry,
        # reproduces the stock 16:9 class words exactly.
        self.assertEqual(capture.full_width_still_class(6048, 3400),
                         (30, 16, (176, 100), (854, 480), (384, 216)))
        self.assertEqual(capture.full_width_still_class(6048, 4032)[:2],
                         (30, 20))
        self.assertEqual(capture.full_width_still_class(6048, 4032)[4],
                         (384, 256))
        self.assertEqual(capture.wide_still_class(2),
                         (30, 12, (176, 74), (854, 356), (384, 160)))
        self.assertEqual(capture.wide_still_class(6),
                         (30, 10, (176, 66), (854, 314), (384, 144)))

    def test_wide_still_isp_records_and_invariants(self):
        for slot in (2, 6):
            spec = areas.AREAS["239" if slot == 2 else "6524"]
            lms = spec.jpeg_lms[0]
            crop = ((spec.raw[0] - lms[0]) // 2,
                    (spec.raw[1] - lms[1]) // 2)
            k, s = capture.still_k0_s0(slot, [lms], spec.origin, crop)
            capture.validate_still_k0_s0(k, s)
            self.assertEqual((k[0] & 0xFFFF, k[0] >> 16),
                             (lms[0], spec.origin[0] + crop[0]))
            self.assertEqual((k[1] & 0xFFFF, k[1] >> 16),
                             (lms[1], spec.origin[1] + crop[1]))
            self.assertEqual((s[3] & 0xFFFF, s[3] >> 16),
                             (((lms[0] // 2) - 8) & ~7, (lms[1] // 2) & ~15))
            self.assertEqual((s[12] & 0xFFFF, s[12] >> 16),
                             (s[3] & 0xFFFF, s[3] >> 16))
            # The NNIN outputs are the class values.
            _, _, d0, d1, d2 = capture.wide_still_class(slot)
            self.assertEqual((k[63 + 4] & 0xFFFF, k[63 + 4] >> 16), d0)
            self.assertEqual((k[68 + 4] & 0xFFFF, k[68 + 4] >> 16), d1)
            self.assertEqual((k[73 + 4] & 0xFFFF, k[73 + 4] >> 16), d2)
            self.assertEqual((s[7] & 0xFFFF, s[7] >> 16), d0)
            self.assertEqual((s[8] & 0xFFFF, s[8] >> 16), d1)
            self.assertEqual((s[9] & 0xFFFF, s[9] >> 16), d2)
            # Grid counts: 30 x 12 / 30 x 10.
            nx, ny = capture.wide_still_class(slot)[:2]
            self.assertEqual((k[33] & 0xFF, (k[33] >> 8) & 0xFF), (nx, ny))

    def test_wide_lv_rule_reproduces_stock_16_9(self):
        spec = capture.full_width_lv_spec(6048, 3400)
        self.assertEqual((spec["lv_w"], spec["lv_h"],
                          spec["lv_ox"], spec["lv_oy"]),
                         (2016, 1134, 2, 104))
        self.assertEqual((spec["lv_wp"], spec["lv_hp"]), (2016, 1128))
        self.assertEqual((spec["nx0"], spec["ny0"], spec["gbw0"],
                          spec["gbh_half"], spec["gbh0"],
                          spec["gbw1"], spec["gbh1"]),
                         (30, 16, 66, 34, 70, 32, 34))
        template = stage._get(self.base, capture.FX_K1_TEMPLATE_VA,
                              capture.K1_BYTES)
        k1, s1 = capture.lv_k1_s1(template, spec)
        stock_sptr = self.stock_u64(capture.ISP_S1_VA + 8 * 4)
        stock_s1 = struct.unpack_from("<28H", self.base,
                                      stage._off(stock_sptr))
        self.assertEqual(s1, stock_s1)
        stock_kptr = self.stock_u64(capture.ISP_K1_VA + 8 * 4)
        stock_k1 = self.base[stage._off(stock_kptr):
                             stage._off(stock_kptr) + capture.K1_BYTES]
        diffs = [off for off in range(0, capture.K1_BYTES, 2)
                 if k1[off:off + 2] != stock_k1[off:off + 2]]
        # Stock 16:9 carries a +2 gy_half offset and the 16:9-only
        # 0x138/0x140 scaler word that the donor formula does not model;
        # every other word is reproduced.
        self.assertEqual(diffs, [0x14, 0x138, 0x140])

    def test_wide_lcd_rule(self):
        self.assertEqual(capture.lcd_size(2), (1296, 540))
        self.assertEqual(capture.lcd_size(6), (1296, 478))
        # The stock 16:9 LCD height follows the same even_floor(1296/R) rule.
        self.assertEqual(capture._even_floor(1296 * 3400, 6048), 728)

    def test_wide_af_rule_reproduces_stock_16_9(self):
        base = stage._data_off(capture.AF_MULTI_0_VA)
        for set_index in range(capture.AF_MULTI_SETS):
            fx = struct.unpack_from("<14h", self.base,
                                    base + set_index * capture.AF_SET_BYTES)
            if not any(fx):
                continue
            stock = struct.unpack_from(
                "<14h", self.base,
                base + set_index * capture.AF_SET_BYTES + 4 * capture.AF_AREA_BYTES)
            self.assertEqual(capture._af_cut(fx, 3400), stock,
                             "multi set %d" % set_index)
        single_base = stage._data_off(capture.AF_SINGLE_0_VA)
        for set_index in range(capture.AF_SINGLE_SETS):
            fx = struct.unpack_from(
                "<14h", self.base, single_base + set_index * capture.AF_SET_BYTES)
            if not any(fx):
                continue
            stock = struct.unpack_from(
                "<14h", self.base, single_base + set_index * capture.AF_SET_BYTES
                + 4 * capture.AF_AREA_BYTES)
            extra = 2 if set_index == 0 else 0
            rec = capture._af_cut(fx, 3400, extra)
            # The geometry fields (corners, bounding box) match the stock
            # 16:9 rows within the donor's 1-2 pixel tolerance; the count,
            # step and reserved fields are exact.  Set 8 is skipped: the FX
            # set-8 record is empty while stock 16:9 duplicates set 7.
            for i in range(6):
                self.assertLessEqual(abs(rec[i] - stock[i]), 2,
                                     "single set %d field %d" % (set_index, i))
            self.assertEqual(rec[6:], stock[6:], "single set %d" % set_index)

    def test_wide_capture_tables_installed(self):
        base_rec = stage._data_off(capture.AF_MULTI_0_VA)
        for slot in (2, 6):
            cave, s0_off, k1_off, s1_off = stage._wide_cave_offsets(slot)
            spec = areas.AREAS["239" if slot == 2 else "6524"]
            lms = spec.jpeg_lms[0]
            crop = ((spec.raw[0] - lms[0]) // 2, (spec.raw[1] - lms[1]) // 2)
            k0, s0 = capture.still_k0_s0(slot, [lms], spec.origin, crop)
            self.assertEqual(
                struct.unpack_from("<94I", self.image,
                                   stage._va_off(stage.CAVE_VA + cave)), k0)
            self.assertEqual(
                struct.unpack_from("<14I", self.image,
                                   stage._va_off(stage.CAVE_VA + s0_off)), s0)
            self.assertEqual(self.u64(capture.ISP_K0_VA + 8 * slot),
                             stage.CAVE_VA + cave)
            self.assertEqual(self.u64(capture.ISP_S0_VA + 8 * slot),
                             stage.CAVE_VA + s0_off)
            self.assertEqual(self.u64(capture.ISP_K1_VA + 8 * slot),
                             stage.CAVE_VA + k1_off)
            self.assertEqual(self.u64(capture.ISP_S1_VA + 8 * slot),
                             stage.CAVE_VA + s1_off)
            self.assertEqual(self.u64(capture.ISP_K1_ALT_VA + 8 * slot),
                             0x0A02977938)
            self.assertEqual(self.u64(capture.ISP_S1_ALT_VA + 8 * slot),
                             0x0A02978B30)
            # MAX_JT stub encodes the wide grid maximum (21 x 7).
            max_va = self.u64(capture.MAX_JT_VA + 8 * slot)
            words = struct.unpack_from("<5I", self.image,
                                       stage._va_off(max_va))
            self.assertEqual(stage.decode_movz(words[0]), (8, 21))
            self.assertEqual(stage.decode_movz(words[1]), (9, 7))
            # LCD stub encodes the derived size.
            lcd_va = self.u64(stage.CAP_LCD_LV_JT + 8 * slot)
            words = struct.unpack_from("<5I", self.image,
                                       stage._va_off(lcd_va))
            self.assertEqual(stage.decode_movz(words[0]),
                             (8, capture.lcd_size(slot)[0]))
            self.assertEqual(stage.decode_movz(words[1]),
                             (9, capture.lcd_size(slot)[1]))
            # AF rows follow the wide rule for every set.
            for set_index in range(capture.AF_MULTI_SETS):
                fx = struct.unpack_from(
                    "<14h", self.base, base_rec + set_index * capture.AF_SET_BYTES)
                if not any(fx):
                    continue
                off = base_rec + set_index * capture.AF_SET_BYTES \
                    + slot * capture.AF_AREA_BYTES
                self.assertEqual(struct.unpack_from("<14h", self.image, off),
                                 capture.af_multi_wide(slot, fx))
        # AF_DIMS_JT is indexed by slot-2 (audit F3): slot 6 -> index 4.
        self.assertEqual(self.u64(stage.CAP_AF_DIMS_JT + 8 * 4),
                         capture.AF_DIMS_LMS)
        # Index 5 (slot 7) must keep its stock reader, not the LMS reader.
        self.assertEqual(self.u64(stage.CAP_AF_DIMS_JT + 8 * 5),
                         0x40EFCC58)

    def test_aps_h_distortion_rule_matches_donor(self):
        self.assertEqual(capture.distortion_rule(capture.APS_H_LMS[0]),
                         (3153, 2272))
        self.assertEqual(capture.DIST_APS_H[:2], (2272, 3153))
        # The donor words are written to slot 3 of all five tables.
        for table_va, value in stage._APS_H_DISTORTION:
            self.assertEqual(self.u16(table_va + 2 * 3), value)
        self.assertEqual(
            [self.u16(table_va + 6) for table_va, _ in stage._APS_H_DISTORTION],
            list(capture.DIST_APS_H))

    def test_quick_area_maps_counts_and_panels(self):
        map_va = self.u64(quick.QA_MAP_DESC)
        self.assertEqual(self.u64(quick.QA_MAP_DESC + 8), 7)
        self.assertEqual(list(struct.iter_unpack("<II", stage._get(self.image, map_va, 56))),
                         [(0, 0), (1, 1), (3, 2), (8, 3), (4, 4), (2, 5), (6, 6)])
        self.assertEqual(struct.unpack("<7H", stage._get(self.image, map_va - 0x30, 14)),
                         (0x84C, 0x84B, 0x7113, 0x848, 0x84A, 0x7114, 0x7115))
        self.assertEqual(struct.unpack("<7I", stage._get(self.image, map_va - 0x20, 28)),
                         tuple(row.text_tid for row in areas.ROWS))
        count_site = 0x404A81D8
        count_hook = count_site + stage.decode_b(self.u32(count_site))
        self.assertEqual(stage.decode_movz(self.u32(count_hook)), (20, 7))
        self.assertEqual(self.u32(0x404A8224), 0x321E03F4)
        for addr, size in ((quick.STOCK_ICONS, 24), (quick.STOCK_IMENU_MAP, 32),
                           (quick.STOCK_FN_MAP, 64), (quick.QA_MAP_DESC + 16, 16)):
            self.assertEqual(stage._get(self.image, addr, size),
                             stage._get(self.base, addr, size))
        for entry, widget in ((0x0A02867468, 0x46C4), (0x0A02867C00, 0x46C4),
                              (0x0A02874D30, 0x47B9)):
            subs = self.u64(entry + 8)
            for index in range(7):
                pair = self.u64(subs + 16 * (3 + index))
                desc = self.u64(pair + 8)
                self.assertEqual(self.u32(desc), widget + index)
                self.assertEqual(self.u32(desc + 16), 7)

    def test_quick_area_uses_native_seven_box_screens(self):
        """The 7-value i-menu/Fn bar must use an actual 7-box native screen.

        0x625/0x66b instantiate six boxes; the stage previously pointed the
        seven cloned widget descriptors at them, so the sub-bar could not open.
        """
        for table, key, screen in ((0x42A03DB8, 1, 0x626),
                                   (0x42A03658, 84, 0x626),
                                   (0x42A03A08, 84, 0x66C)):
            pairs = list(struct.iter_unpack("<II", stage._get(self.image, table, 0x800)))
            self.assertEqual([pair for pair in pairs if pair == (key, screen)], [(key, screen)])
            self.assertFalse([pair for pair in pairs if pair == (key, 0x622)])
            self.assertFalse([pair for pair in pairs if pair == (key, 0x668)])
            self.assertFalse([pair for pair in pairs if pair == (key, 0x625)])
            self.assertFalse([pair for pair in pairs if pair == (key, 0x66B)])
        # Screen record -> panel; the panel's +0x20 low half is its box count.
        for record, screen, panel in ((0x0A0291E288, 0x626, 0x0A028B38B0),
                                      (0x0A0291FCC8, 0x66C, 0x0A028B4E90)):
            self.assertEqual(self.u64(record), panel)
            self.assertEqual(self.u32(record + 0x10), (screen << 16) | 5)
            self.assertEqual(self.u32(panel + 0x20) & 0xFFFF, 7)

    def test_aps_h_bayer_and_ae_awb_twins(self):
        sites = (stage.TWIN_Q16_SITE, stage.TWIN_Q32_SITE,
                 stage.TWIN_AE1_SITE, stage.TWIN_AE2_SITE)
        for site, expected in stage.TWIN_PREIMAGES.items():
            self.assertEqual(self.u32(site) >> 26, 0b000101)
            stub = site + stage.decode_b(self.u32(site))
            self.assertTrue(stage.CAVE_VA + stage.CAVE_TWINS <= stub < stage.CAVE_VA + stage.CAVE_BYTES)
        q16 = self.u32(sites[0] + stage.decode_b(self.u32(sites[0])))
        # mov w11,#0x124 / movk w11,#0xc3,lsl16 / mov w8,#0x124 / mov w9,#0xc3
        words = struct.unpack_from("<12I", self.image,
                                   stage._va_off(stage.CAVE_VA + stage.CAVE_TWINS))
        self.assertEqual(stage.decode_movz(words[5]), (11, 0x124))
        self.assertEqual(stage.decode_movk(words[6]), (11, 0xC3, 1))
        self.assertEqual(stage.decode_movz(words[7]), (8, 0x124))
        self.assertEqual(stage.decode_movz(words[8]), (9, 0xC3))
        self.assertEqual(stage.decode_b(words[9]) + stage.CAVE_VA + stage.CAVE_TWINS + 36,
                         0x41027E40)
        self.assertEqual(capture.COVERAGE[3]["bayer_q16"], "DONOR")
        self.assertEqual(capture.COVERAGE[3]["bayer_q32"], "DONOR")
        self.assertEqual(capture.COVERAGE[3]["ae_awb_twin"], "DONOR")
        self.assertNotIn("bayer_q16", capture.missing_links(3))
        self.assertNotIn("ae_awb_twin", capture.missing_links(3))
        for slot in (2, 6):
            self.assertIn("bayer_q16", capture.missing_links(slot))
            self.assertIn("bayer_q32", capture.missing_links(slot))
            self.assertIn("ae_awb_twin", capture.missing_links(slot))
        receipt = stage.build_receipt(self.base, self.image)
        self.assertEqual(receipt["capture"]["coverage"]["3"]["bayer_q16"], "DONOR")
        self.assertEqual(receipt["capture"]["twins"]["bayer_q16"]["dims"], [292, 195])
        self.assertEqual(receipt["capture"]["twins"]["bayer_q32"]["dims"], [146, 98])
        self.assertEqual(receipt["capture"]["twins"]["ae_awb"]["class"], 4)

    def test_icon_descriptors_and_hooks(self):
        rec_base = stage._va_off(stage.CAVE_VA + stage.CAVE_ICON_REC)
        png_va = stage.CAVE_VA + stage.CAVE_ICON_PNG
        for index, number in enumerate(icons.ICON_NUMBERS):
            rtype, pad, size, ptr = struct.unpack_from(
                "<HHIQ", self.image, rec_base + 16 * index)
            expected = icons.png_bytes(number)
            self.assertEqual((rtype, pad, size, ptr),
                             (icons.PNG_TYPE, 0, len(expected), png_va))
            raw = self.image[stage._va_off(ptr):stage._va_off(ptr) + size]
            self.assertEqual(raw, expected)
            dims = (36, 32 if number in icons.QUICK_NUMBERS else 36)
            self.assertEqual(icons.png_dimensions(raw), dims)
            width, height, rows = icons.decode_gray8(raw)
            self.assertEqual((width, height), dims)
            self.assertTrue(any(any(row) for row in rows))
            png_va += size
        for site, hook in (
                (stage.ICON_IDX_SITE, stage.CAVE_VA + stage.CAVE_ICON_IDX),
                (stage.ICON_VAL_SITE, stage.CAVE_VA + stage.CAVE_ICON_VAL)):
            word = self.u32(site)
            self.assertEqual(site + stage.decode_b(word), hook)

    def test_icon_hooks_execute_in_fwq(self):
        fwq = Path("~/GitHub/zf-fw/projects/firmware-builds/"
                   "zf-final-merged-20261204/tools/fwq")
        if not (fwq / "cpu.py").is_file():
            self.skipTest("fwq CPU emulator absent")
        sys.path.insert(0, str(fwq))
        import cpu  # noqa: F401
        ret = 0xDEAD0000
        out = 0xA0000000
        cell = 0xA0000100
        idx_hook = stage.CAVE_VA + stage.CAVE_ICON_IDX
        val_hook = stage.CAVE_VA + stage.CAVE_ICON_VAL
        for number in icons.ICON_NUMBERS:
            c = cpu.Cpu(self.image, {"x0": cell, "x1": out, "x30": ret,
                                     "sp": 0xA0F000000}, {})
            c.wr(cell, number, 4)
            self.assertEqual(c.run(idx_hook, {ret}, max_steps=100,
                                   keep_lr=True), ret)
            rtype, size, ptr = c.rd(out, 2), c.rd(out + 4, 4), c.rd(out + 0x10, 8)
            expected = icons.png_bytes(number)
            self.assertEqual(rtype, icons.PNG_TYPE)
            self.assertEqual(size, len(expected))
            self.assertEqual(self.image[stage._va_off(ptr):
                                        stage._va_off(ptr) + size], expected)
            c = cpu.Cpu(self.image, {"x0": number, "x1": out, "x2": out + 8,
                                     "x30": ret, "sp": 0xA0F000000}, {})
            self.assertEqual(c.run(val_hook, {ret}, max_steps=100,
                                   keep_lr=True), ret)
            self.assertEqual(c.rd(out, 4), len(expected))
            self.assertEqual(c.rd(out + 8, 8), ptr)
        # A stock icon number must replay the displaced instruction and leave
        # the hook through the stock continuation.
        c = cpu.Cpu(self.image, {"x0": cell, "x1": out, "x30": ret,
                                 "sp": 0xA0F000000}, {})
        c.wr(cell, 0x0D24, 4)
        self.assertEqual(c.run(idx_hook, {ret, stage.ICON_IDX_NEXT},
                               max_steps=100, keep_lr=True),
                         stage.ICON_IDX_NEXT)
        c = cpu.Cpu(self.image, {"x0": 0x0D24, "x1": out, "x2": out + 8,
                                 "x30": ret, "sp": 0xA0F000000}, {})
        self.assertEqual(c.run(val_hook, {ret, stage.ICON_VAL_NEXT},
                               max_steps=100, keep_lr=True),
                         stage.ICON_VAL_NEXT)

    def _assert_fails(self, mutate, label):
        image = bytearray(self.base)
        mutate(image)
        with self.assertRaises(stage.StillsError, msg=label):
            stage.check_preimages(bytes(image))

    def test_fail_closed_on_missing_preimages(self):
        def set_byte(off, value=1):
            def mutate(image):
                image[off] = value
            return mutate

        self._assert_fails(set_byte(stage._va_off(stage.ROWS_VA)), "row byte")
        self._assert_fails(set_byte(stage._va_off(stage.AUX_VA)), "aux byte")
        self._assert_fails(set_byte(stage._va_off(stage.EVENT_TABLE0_VA)),
                           "event table byte")
        self._assert_fails(set_byte(stage._va_off(stage.TEXT_HOOK_VA)), "text hook")
        self._assert_fails(set_byte(stage._off(stage.DESCRIPTOR_VA + 0x20), 6),
                           "row count")
        self._assert_fails(set_byte(stage._off(stage.DESCRIPTOR_VA + 0x10), 0),
                           "rows pointer")
        self._assert_fails(set_byte(stage._off(stage.PAGE_RECORD_VA + 0x50), 0),
                           "page record")
        self._assert_fails(set_byte(stage._va_off(areas.EXIF_TABLE_VA + 2 * 8), 12),
                           "EXIF slot 2")
        self._assert_fails(set_byte(stage._va_off(areas.PB_CLASS_TABLE_VA + 8), 0),
                           "playback class slot 2")
        self._assert_fails(set_byte(stage._va_off(stage.CAVE_VA), 1), "cave occupied")
        self._assert_fails(set_byte(stage._va_off(areas.HANDLER_FX + 8), 0),
                           "stock handler moved")
        self._assert_fails(set_byte(stage._va_off(stage.COPY_END_SITE), 0),
                           "copy endpoint moved")
        self._assert_fails(set_byte(stage._off(areas.HANDLER_VECTOR_VA + 8), 0),
                           "handler vector moved")
        raw_ptr = self.u64(stage.PTR_RAW + 8 * 2)
        self._assert_fails(set_byte(stage._off(raw_ptr), 1), "sizing slot 2")
        self._assert_fails(set_byte(stage._off(stage.DATA_ORIGIN + 12), 1),
                           "origin slot 3")

    def test_apply_rejects_already_patched(self):
        with self.assertRaises(stage.StillsError):
            stage.check_preimages(self.image)

    def test_phase1_text_hook_is_chained(self):
        phase1 = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208/"
                      "phase1-video-r2/merged/zf-final-merged.eg.bin")
        if not phase1.is_file():
            self.skipTest("phase-1 EG absent")
        base = phase1.read_bytes()
        self.assertEqual(stage.text_hook_fallback(base),
                         ("chain", stage.PHASE1_TEXT_HOOK_TARGET))
        out = stage.apply(base)
        self.assertEqual(binascii.crc_hqx(out, 0), 0)
        self.assertEqual(stage.decode_text_stub(out)[0][0], areas.TEXT_TID_APS_H)
        # The stills stub must still reach the existing phase-1 trampoline.
        words = struct.unpack_from("<96I", out, stage._va_off(stage.CAVE_VA + stage.CAVE_STUB))
        fallback = words[9]
        self.assertEqual(fallback >> 26, 0b000101)
        target = stage.CAVE_VA + stage.CAVE_STUB + 9 * 4 + stage.decode_b(fallback)
        self.assertEqual(target, stage.PHASE1_TEXT_HOOK_TARGET)

    def test_unknown_text_hook_branch_rejected(self):
        image = bytearray(self.base)
        word = stage.enc_b(stage.TEXT_HOOK_VA, 0x40100000)
        struct.pack_into("<I", image, stage._va_off(stage.TEXT_HOOK_VA), word)
        with self.assertRaises(stage.StillsError):
            stage.check_preimages(bytes(image))

    # -- 6b. bug-audit regressions (F1-F6, F10) ---------------------------
    def test_enc_strh_imm_scales_byte_offset(self):
        # F2: STRH imm12 is in 2-byte units; byte offset 2 must encode 1.
        self.assertEqual(stage.enc_strh_imm(9, 1, 2), 0x79000429)
        self.assertEqual(stage.enc_strh_imm(8, 1, 0), 0x79000028)
        # MAX_JT / LCD stubs in the output store the pair at [x1] and [x1,#2].
        for table_va, slot in ((capture.MAX_JT_VA, 3), (capture.MAX_JT_VA, 2),
                               (capture.MAX_JT_VA, 6), (stage.CAP_LCD_LV_JT, 2),
                               (stage.CAP_LCD_LV_JT, 6)):
            stub = self.u64(table_va + 8 * slot)
            words = struct.unpack_from("<5I", self.image, stage._va_off(stub))
            self.assertEqual(words[2] & 0xFFC00000, 0x79000000)
            self.assertEqual(((words[2] >> 10) & 0xFFF) * 2, 0)
            self.assertEqual(words[3] & 0xFFC00000, 0x79000000)
            self.assertEqual(((words[3] >> 10) & 0xFFF) * 2, 2)
        # LV source-size stub: the second halfword store is also [x1,#2].
        lv_words = struct.unpack_from("<32I", self.image,
                                      stage._va_off(stage.CAVE_VA + stage.CAVE_LV_SOURCE))
        strh_offsets = [((w >> 10) & 0xFFF) * 2 for w in lv_words
                        if w & 0xFFC00000 == 0x79000000]
        self.assertIn(2, strh_offsets)

    def test_entry_hide_of_missing_item_is_branched_past(self):
        # F1: entry must not call find_row/hide_item for the deleted
        # 0x2AC9 row (find would return -1; hide would index with 0xFFFF).
        word = self.u32(0x405E8730)
        self.assertEqual(word >> 26, 0b000101)  # B
        self.assertEqual(0x405E8730 + stage.decode_b(word), 0x405E874C)
        self.assertGreater(0x405E8730 + stage.decode_b(word), 0x405E8748)
        # The stock imm is gone from the executed path and no row carries it.
        self.assertNotIn(0x2AC9, [self.row(i)[6] for i in range(7)])
        # The dead sequence still decodes to the stock find/hide calls.
        words = struct.unpack_from("<7I", self.image,
                                   stage._va_off(0x405E8730))
        bl = lambda pc, w: pc + stage._sign_extend((w & 0x3FFFFFF) << 2, 28)
        self.assertEqual(bl(0x405E8738, words[2]), 0x403B8358)
        self.assertEqual(bl(0x405E8748, words[6]), 0x403BAE00)

    def test_af_dims_jt_indexed_by_slot_minus_2(self):
        # F3: indices 0/1/4 (slots 2/3/6) use the JPEG-L reader; index 5
        # (slot 7) and index 2 (16:9, slot 4) keep their stock readers.
        for index in (0, 1, 4):
            self.assertEqual(self.u64(stage.CAP_AF_DIMS_JT + 8 * index),
                             capture.AF_DIMS_LMS)
        self.assertEqual(self.u64(stage.CAP_AF_DIMS_JT + 8 * 5), 0x40EFCC58)
        self.assertEqual(self.u64(stage.CAP_AF_DIMS_JT + 8 * 2),
                         capture.AF_DIMS_LMS)  # stock value, untouched

    def test_aps_h_lv_output1_is_donor_640x426(self):
        # F4: APS-H LV scaler output #1 is the donor 640x426, not 720x480.
        self.assertEqual((capture.APS_H_LV["ow1"], capture.APS_H_LV["oh1"]),
                         (640, 426))
        s1_ptr = self.u64(capture.ISP_S1_VA + 24)
        s1 = struct.unpack_from("<28H", self.image, stage._va_off(s1_ptr))
        self.assertEqual((s1[16], s1[17]), (640, 426))
        k1_ptr = self.u64(capture.ISP_K1_VA + 24)
        k1 = stage._get(self.image, k1_ptr, capture.K1_BYTES)
        self.assertEqual(struct.unpack_from("<HH", k1, 0x120), (640, 426))

    def test_wide_crop_border_y_is_4(self):
        # F5: ((raw-L)//2) per axis; stock slots 0/1/4/8 witness the rule.
        for slot, raw, lms in ((0, (6064, 4040), (6048, 4032)),
                               (1, (4000, 2672), (3984, 2656)),
                               (4, (6064, 3416), (6048, 3400)),
                               (8, (4048, 4040), (4032, 4032))):
            expect = ((raw[0] - lms[0]) // 2, (raw[1] - lms[1]) // 2)
            self.assertEqual(self.sizing_words(stage.PTR_CROP0, slot, 1),
                             (areas.packed(*expect),))
        self.assertEqual(areas.crop_border(areas.AREAS["aps_h"]), (8, 8))
        for key in ("239", "6524"):
            self.assertEqual(areas.crop_border(areas.AREAS[key]), (8, 4))
            slot = areas.AREAS[key].slot
            self.assertEqual(self.sizing_words(stage.PTR_CROP0, slot, 3),
                             (areas.packed(8, 4),) * 3)

    def test_roi_bounds_cleared_for_wide_rows(self):
        # F6: consumer indexes by slot-2; wide indices 0/4 must be cleared.
        stock = [stage._read_u32(self.base, capture.ROI_BOUNDS_VA + 4 * i)
                 for i in range(9)]
        self.assertEqual((stock[0], stock[4]), (2, 4))
        for index in (0, 1, 4):
            self.assertEqual(
                self.u32(capture.ROI_BOUNDS_VA + 4 * index), 0)

    def test_wide_af_single_set8_derived_from_fx_set7(self):
        # F10: FX single set 8 is empty, but stock 16:9 set 8 is exactly
        # FX set 7 cut to 3400 px; wide set 8 derives from FX set 7.
        base = stage._data_off(capture.AF_SINGLE_0_VA)
        fx7 = struct.unpack_from("<14h", self.base, base + 7 * capture.AF_SET_BYTES)
        stock_s4 = struct.unpack_from(
            "<14h", self.base,
            base + 8 * capture.AF_SET_BYTES + 4 * capture.AF_AREA_BYTES)
        self.assertEqual(capture._af_cut(fx7, 3400), stock_s4)
        for slot in (2, 6):
            got = struct.unpack_from(
                "<14h", self.image,
                base + 8 * capture.AF_SET_BYTES + slot * capture.AF_AREA_BYTES)
            self.assertEqual(got, capture.af_single_wide(slot, fx7, 8))
            self.assertEqual((got[10], got[12]), (21, 7))

    def test_cave_relocated_to_408e4000_below_battery(self):
        # Composite pin: burst A/B owns 0x408D8000, battery starts at
        # 0x408E9000; the stills cave must be 0x408E4000..0x408E9000 and
        # must not touch 0x408E9000 or above.
        self.assertEqual(stage.CAVE_VA, 0x408E4000)
        self.assertEqual(stage.CAVE_VA + stage.CAVE_BYTES, 0x408E9000)
        self.assertEqual(stage.COPY_END_VA, 0x408E9000)
        # Copy-end covers the whole cave and never shrinks vs the r10 end.
        self.assertGreaterEqual(stage.COPY_END_VA,
                                stage.CAVE_VA + stage.CAVE_BYTES)
        self.assertGreater(stage.COPY_END_VA, 0x408D7000)
        # Used extent stays inside the window (receipt handlers/icons).
        self.assertEqual(stage.handler_va(3), 0x408E5500)
        self.assertEqual(stage.handler_va(6), 0x408E5520)
        seg = stage._get(self.image, stage.CAVE_VA, stage.CAVE_BYTES)
        used_end = stage.CAVE_VA + max(i for i, b in enumerate(seg) if b) + 1
        self.assertLessEqual(used_end, 0x408E9000)

    def test_text_chain_to_battery_stub_accepted(self):
        # Composite order stills -> battery (0x408EB000) -> qmenu: a base
        # whose hook already targets the battery stub must chain there.
        image = bytearray(self.base)
        word = stage.enc_b(stage.TEXT_HOOK_VA, stage.BATTERY_TEXT_STUB_VA)
        struct.pack_into("<I", image, stage._va_off(stage.TEXT_HOOK_VA), word)
        self.assertEqual(stage.text_hook_fallback(bytes(image)),
                         ("chain", stage.BATTERY_TEXT_STUB_VA))
        out = stage.apply(bytes(image))
        words = struct.unpack_from("<96I", out,
                                   stage._va_off(stage.CAVE_VA + stage.CAVE_STUB))
        self.assertEqual(words[9] >> 26, 0b000101)
        target = stage.CAVE_VA + stage.CAVE_STUB + 9 * 4 + stage.decode_b(words[9])
        self.assertEqual(target, stage.BATTERY_TEXT_STUB_VA)
        self.assertEqual(stage.decode_text_stub(out)[0][0],
                         areas.TEXT_TID_APS_H)

    # -- 7. CLI/file behaviour and evidence split ------------------------
    def test_build_file_is_non_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "stills.eg.bin"
            receipt = stage.build_file(BASE_EG, out)
            self.assertTrue(out.is_file())
            self.assertEqual(receipt["row_count"], 7)
            self.assertEqual(receipt["output"]["sha256"],
                             hashlib.sha256(out.read_bytes()).hexdigest())
            with self.assertRaises(stage.StillsError):
                stage.build_file(BASE_EG, out)

    def test_receipt_separates_evidence_classes(self):
        receipt = stage.build_receipt(self.base, self.image)
        self.assertIn("offline static", receipt["evidence"]["menu_and_saved_value"])
        self.assertIn("not proven", receipt["evidence"]["captured_file"])
        self.assertIn("APS-H", receipt["evidence"]["sensor_isp"])
        self.assertIn("unproven", receipt["evidence"]["sensor_isp"])
        self.assertTrue(any("physical clips" in item for item in receipt["blockers"]))
        self.assertTrue(any("fail-closed" in item for item in receipt["blockers"]))
        self.assertEqual(receipt["icons"]["numbers"],
                         [hex(n) for n in icons.ICON_NUMBERS])
        self.assertEqual(receipt["icons"]["sizes"],
                         [len(icons.png_bytes(n)) for n in icons.ICON_NUMBERS])
        self.assertEqual(receipt["row_count"], 7)
        capture = receipt["capture"]
        self.assertEqual(capture["aps_h"]["af"]["wide"], [17, 11])
        self.assertEqual(capture["aps_h"]["af"]["single"], [29, 17])
        self.assertEqual(capture["coverage"]["3"]["k0"], "DONOR")
        self.assertEqual(capture["coverage"]["2"]["k0"], "WITNESS_RULE")
        self.assertIn("af_gui_map", capture["missing"]["2"])
        self.assertIn("distortion", capture["missing"]["6"])


if __name__ == "__main__":
    unittest.main()
