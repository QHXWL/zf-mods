#!/usr/bin/env python3
"""Host policy and row-model tests for the H/H+ RAW depth submenu."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/firmware/c301_burst"))
import hh_depth as D  # noqa: E402


class AutoPolicyTests(unittest.TestCase):
    def test_14_bit_always_stock(self):
        for sub in (0, 1, 2, 3):
            for c in (None, 15, 20, 25, 30):
                self.assertEqual(D.effective(D.DEPTH_14, sub, c), D.DEPTH_14)

    def test_12_bit_always_twelve(self):
        for sub in (0, 1, 2, 3):
            self.assertEqual(D.effective(D.DEPTH_12, sub), D.DEPTH_12)

    def test_auto_uses_twelve_in_h_hplus_and_c(self):
        for sub in (D.RELEASE_H, D.RELEASE_HP):
            self.assertEqual(D.effective(D.DEPTH_AUTO, sub), D.DEPTH_12)
        for fps in (15, 20, 25, 30):
            self.assertEqual(D.effective(D.DEPTH_AUTO, 3, fps), D.DEPTH_12)

    def test_auto_keeps_fourteen_everywhere_else(self):
        for sub in (0, 3):
            for c in (None, 10, 40):
                self.assertEqual(D.effective(D.DEPTH_AUTO, sub, c), D.DEPTH_14)

    def test_invalid_selection_fails_closed(self):
        for bad in (-1, 3, 99, 0xFFFF):
            self.assertEqual(D.effective(bad, D.RELEASE_H), D.DEPTH_14)

    def test_h_hplus_intervals(self):
        for shutter in (0, 1, 2):
            self.assertEqual(D.interval_ms(D.DEPTH_12, D.RELEASE_H, shutter), (71, 62))
            self.assertEqual(D.interval_ms(D.DEPTH_12, D.RELEASE_HP, shutter), (71, 62))
            self.assertEqual(D.interval_ms(D.DEPTH_14, D.RELEASE_H, shutter),
                             ((144, 89), (121, 89), (152, 120))[shutter])

    def test_non_hplus_is_stock(self):
        self.assertIs(D.table_for(D.DEPTH_12, 0), D.STOCK_TABLE)
        self.assertIs(D.table_for(D.DEPTH_AUTO, 0), D.STOCK_TABLE)

    def test_auto_table_selection(self):
        self.assertIs(D.table_for(D.DEPTH_AUTO, D.RELEASE_H), D.TWELVE_BIT_TABLE)
        self.assertIs(D.table_for(D.DEPTH_AUTO, D.RELEASE_HP), D.TWELVE_BIT_TABLE)
        self.assertIs(D.table_for(D.DEPTH_14, D.RELEASE_H), D.STOCK_TABLE)


class TextPoolTests(unittest.TestCase):
    def test_pool_is_utf16_and_covers_29_languages(self):
        pool, index = D.text_pool()
        self.assertEqual(len(index), 29 * 5)
        self.assertEqual(len(pool) % 2, 0)
        offsets = [row[1] for row in index]
        self.assertEqual(offsets, sorted(offsets))
        self.assertEqual(len(set(offsets)), len(offsets))
        for tid, off, length in index:
            self.assertIn(tid, D.TEXT_TIDS)
            self.assertLessEqual(off + length, len(pool))
            self.assertEqual(length % 2, 0)
            text = pool[off:off + length].decode("utf-16le")
            self.assertTrue(text)
            self.assertFalse(text.endswith("\x00"))

    def test_english_labels_are_repeated_for_every_language(self):
        pool, index = D.text_pool()
        for language in range(29):
            row = index[language * 5:(language + 1) * 5]
            self.assertEqual([r[0] for r in row], list(D.TEXT_TIDS))
            for (tid, off, length), want in zip(row, D.TEXTS):
                self.assertEqual(pool[off:off + length].decode("utf-16le"), want)

    def test_required_english_text(self):
        self.assertEqual(D.PARENT_LABEL, "H/H+ RAW depth")
        self.assertEqual(D.LABEL_14, "14-bit (stock)")
        self.assertEqual(D.LABEL_12, "12-bit")
        self.assertEqual(D.LABEL_AUTO, "Auto: 12-bit in H/H+/C")
        self.assertTrue(D.HELP)


class RowModelTests(unittest.TestCase):
    def test_rows_are_ordered_and_unique(self):
        rows = D.row_specs()
        self.assertEqual([r["selection"] for r in rows], [0, 1, 2])
        self.assertEqual([r["carrier"] for r in rows], [1, 2, 3])
        items = [r["item_id"] for r in rows]
        self.assertEqual(len(items), len(set(items)))
        self.assertFalse(D.STOCK_RAW_ITEMS.intersection(items))

    def test_rows_use_english_tids_and_no_icon(self):
        rows = D.row_specs()
        self.assertEqual([r["label_tid"] for r in rows], [0x6031, 0x6032, 0x6033])
        self.assertEqual([r["item_id"] for r in rows], [0x46A1, 0x46A2, 0x46A3])
        for row in rows:
            self.assertIn(row["icon"], (D.ICON_14, D.ICON_12, D.ICON_AUTO))
        self.assertEqual([r["icon"] for r in rows], [0xC0B, 0xC0C, 0x14E3])

    def test_carrier_is_the_dormant_group4_item(self):
        self.assertEqual(D.CARRIER_DSID, 0x0600040B)
        self.assertEqual(D.CARRIER_RAM, 0x0A03E4AB30)

    def test_parent_icon_mapping(self):
        self.assertEqual(D.parent_icon_for_carrier(1), 0xC0B)
        self.assertEqual(D.parent_icon_for_carrier(2), 0xC0C)
        self.assertEqual(D.parent_icon_for_carrier(3), 0x14E3)
        for bad in (0, 4, -1):
            self.assertEqual(D.parent_icon_for_carrier(bad), 0xC0B)

    def test_carrier_item_mapping(self):
        for row in D.DEPTH_ROWS:
            self.assertEqual(D.carrier_for_item(row["item_id"]), row["carrier"])
            self.assertEqual(D.item_for_carrier(row["carrier"]), row["item_id"])
        self.assertIsNone(D.carrier_for_item(0x28AB))
        self.assertEqual(D.item_for_carrier(0), 0x46A1)
        self.assertEqual(D.item_for_carrier(99), 0x46A1)

    def test_parent_row_targets_the_free_page(self):
        parent = D.parent_row_spec()
        self.assertEqual(parent["label_tid"], 0x6030)
        self.assertEqual(parent["item_id"], 0x46A0)
        self.assertEqual(parent["target_page"], 0x1E3)
        self.assertEqual(parent["target_field"], 0x1E2)
        self.assertEqual(D.SUBMENU_REGISTRY, 0x449C8440 + 0x1E3 * 0x60)
        self.assertEqual(D.SUBMENU_DESCRIPTOR, 0x0A028BC330)
        self.assertEqual(D.SUBMENU_HANDLER, 0x0A028EF098)
        self.assertEqual(D.SUBMENU_ROW_COUNT, 3)


if __name__ == "__main__":
    unittest.main()
