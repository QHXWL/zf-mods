"""Host tests for the Tone Mode catalog restoration in menu_audit/patch.py.

Synthetic full-size EG images (real VA layout, sparse pages) exercise the
fail-closed preimages: row exists with stock item/label/help/icon, tab
slots are the checked stock tuple, the per-format Log enter hook is
installed at the tone-page vector, and the touch soft-key QA entries
(LV 0x7B->screen 0x646, EVF 0x7B->0x68C, Info 0x29->0x646) are bound.
"""
from __future__ import annotations

import binascii
import struct
import unittest

from tools.firmware.menu_audit import catalog
from tools.firmware.menu_audit import patch as P


def _off(va):
    return catalog.file_offset(va)


class Synth:
    def __init__(self):
        self.buf = bytearray(catalog.EG_SIZE)

    def u32p(self, va, v):
        struct.pack_into("<I", self.buf, _off(va), v)

    def u64p(self, va, v):
        struct.pack_into("<Q", self.buf, _off(va), v)

    def u32(self, va):
        return struct.unpack_from("<I", self.buf, _off(va))[0]

    def u64(self, va):
        return struct.unpack_from("<Q", self.buf, _off(va))[0]

    def fix_crc(self):
        tail = binascii.crc_hqx(memoryview(self.buf)[:-2], 0).to_bytes(2, "big")
        self.buf[-2:] = tail

    def page(self, pid, desc, rows, events, count):
        rec = P.REGISTRY_START + (pid - P.REGISTRY_FIRST) * 0x60
        self.u64p(rec + 8, desc)
        self.u32p(desc, 0x80001000)
        self.u64p(desc + 8, 0)            # aux
        self.u64p(desc + 0x10, rows)
        self.u64p(desc + 0x18, events)
        self.u32p(desc + 0x20, count)

    def build(self, *, vector=P.LOG_ENTER_HOOK, qa_screen=None,
              row_label=P.TONE_LABEL_STOCK, parent_tab=False,
              gate_word=P.TONE_GATE_CSET_WORD, donor_fields=False):
        # Video Recording menu (page 0x101)
        self.page(P.VIDEO_MENU_PAGE, 0xA028C3380, P.VIDEO_MENU_ROWS,
                  P.VIDEO_MENU_EVENTS, P.VIDEO_MENU_COUNT)
        row = P.VIDEO_MENU_ROWS + P.TONE_ROW_INDEX * 44
        self.u32p(row, row_label)
        self.u32p(row + 4, P.TONE_HELP if donor_fields else P.TONE_HELP_STOCK)
        self.u32p(row + 8, P.TONE_W2 if donor_fields else P.TONE_W2_STOCK)
        self.u32p(row + 0x10, P.TONE_F10 if donor_fields else P.TONE_F10_STOCK)
        self.u32p(row + 0x14, P.TONE_ICON if donor_fields else P.TONE_ICON_STOCK)
        self.u32p(row + 0x18, P.TONE_ITEM)
        self.u32p(row + 0x28, 2)
        self.u64p(P.VIDEO_MENU_EVENTS + P.TONE_ROW_INDEX * 8, P.TONE_TAB)
        tab_vals = ((P.PARENT_HANDLER, P.TONE_PAGEFIELD) * 3 if parent_tab
                    else P.TONE_TAB_STOCK)
        for off, val in zip((0xA8, 0xB8, 0xC8, 0xD8, 0x168, 0x178), tab_vals):
            self.u64p(P.TONE_TAB + off, val)
        if parent_tab:
            self.u64p(P.TONE_TAB + 0xC0, P.TONE_TAB_KEY2)
            self.u64p(P.TONE_TAB + 0xD0, P.TONE_TAB_GETTER2)
            self.u64p(P.TONE_TAB + 0x160, P.TONE_TAB_KEY3)
        else:
            self.u64p(P.TONE_TAB + 0xC0, P.TONE_TAB_KEY2_STOCK)
            self.u64p(P.TONE_TAB + 0xD0, P.TONE_TAB_GETTER2_STOCK)
            self.u64p(P.TONE_TAB + 0x160, P.TONE_TAB_KEY3_STOCK)
        src_slots = P.TONE_TAB_SLOTS7_10 if parent_tab else P.TONE_TAB_SLOTS7_10_STOCK
        for si, slot in enumerate(src_slots):
            for o, v in zip((0, 8, 0x10, 0x18), slot):
                self.u64p(P.TONE_TAB + 0xE0 + si * 0x20 + o, v)
        # visibility gate words (refresh fn) + set-state call site
        self.u32p(P.TONE_GATE_CMP, P.TONE_GATE_CMP_WORD)
        self.u32p(P.TONE_GATE_CSET, gate_word)
        self.u32p(P.TONE_SETSTATE_CALL, P._enc_bl(P.TONE_SETSTATE_CALL, P.SETSTATE_FN))
        # LUT head words + 29 stock entries (dummy pf/item pairs)
        self.u32p(P.LUT_HEAD_MOVZ, P.LUT_MOVZ_STOCK)
        self.u32p(P.LUT_HEAD_MOVK, P.LUT_MOVK_STOCK)
        self.u32p(P.LUT_HEAD_COUNT, P.LUT_COUNT_STOCK_WORD)
        for i in range(P.LUT_COUNT_STOCK):
            self.u32p(P.LUT_VA + i * 8, 0x100 + i)
            self.u32p(P.LUT_VA + i * 8 + 4, 0x2000 + i)
        # Tone page (0x10E) + Log enter-hook vector
        self.page(P.TONE_PAGE, P.TONE_DESC, P.TONE_ROWS_VA, 0x439E2ED8, 9)
        self.u64p(P.TONE_VECTOR, vector)
        # Soft-key QA entries (idx37)
        for base, _idx, item, screen in P.QA_TONE_ENTRIES:
            scr = qa_screen if (qa_screen is not None and base == 0x42A03658) else screen
            self.u32p(base + 37 * 8, item)
            self.u32p(base + 37 * 8 + 4, scr)
        self.fix_crc()
        return bytes(self.buf)


class ToneCatalogTests(unittest.TestCase):
    def test_tone_row_restored(self):
        img = Synth().build()
        out, receipt = P.apply_tone(img)
        row = P.VIDEO_MENU_ROWS + P.TONE_ROW_INDEX * 44
        self.assertEqual(struct.unpack_from("<I", out, _off(row))[0], P.TONE_LABEL)
        self.assertEqual(struct.unpack_from("<I", out, _off(row + 0x18))[0], P.TONE_ITEM)
        self.assertEqual(struct.unpack_from("<I", out, _off(row + 4))[0], P.TONE_HELP)
        self.assertEqual(struct.unpack_from("<I", out, _off(row + 8))[0], P.TONE_W2)
        self.assertEqual(struct.unpack_from("<I", out, _off(row + 0x10))[0], P.TONE_F10)
        self.assertEqual(struct.unpack_from("<I", out, _off(row + 0x14))[0], P.TONE_ICON)
        slots = [struct.unpack_from("<Q", out, _off(P.TONE_TAB + o))[0]
                 for o in (0xA8, 0xB8, 0xC8, 0xD8, 0x168, 0x178)]
        self.assertEqual(slots, [P.PARENT_HANDLER, P.TONE_PAGEFIELD] * 3)
        self.assertEqual(struct.unpack_from("<Q", out, _off(P.TONE_TAB + 0xC0))[0],
                         P.TONE_TAB_KEY2)
        self.assertEqual(struct.unpack_from("<Q", out, _off(P.TONE_TAB + 0xD0))[0],
                         P.TONE_TAB_GETTER2)
        self.assertEqual(struct.unpack_from("<Q", out, _off(P.TONE_TAB + 0x160))[0],
                         P.TONE_TAB_KEY3)
        for si, slot in enumerate(P.TONE_TAB_SLOTS7_10):
            got = tuple(struct.unpack_from("<Q", out, _off(P.TONE_TAB + 0xE0 + si * 0x20 + o))[0]
                        for o in (0, 8, 0x10, 0x18))
            self.assertEqual(got, slot)
        rec = receipt["catalog_records"]
        self.assertEqual(rec["tone_row"]["item"], hex(P.TONE_ITEM))
        self.assertEqual(rec["tone_page"]["descriptor"], hex(P.TONE_DESC))
        self.assertEqual(rec["soft_key_qa"][0]["screen"], "0x646")
        self.assertEqual(binascii.crc_hqx(out, 0), 0)

    def test_verify_records_softkey_binding(self):
        info = P.verify_tone(Synth().build())
        self.assertEqual(info["tab_va"], P.TONE_TAB)
        self.assertEqual([(q["item"], q["screen"]) for q in info["qa"]],
                         [("0x7b", "0x646"), ("0x7b", "0x68c"), ("0x29", "0x646")])

    def test_stock_label_preimage_required(self):
        img = Synth().build(row_label=0x9999)
        with self.assertRaises(catalog.CatalogError):
            P.apply_tone(img)

    def test_missing_log_hook_fails_closed(self):
        img = Synth().build(vector=0x40577304)  # stock enter, no Log stage
        with self.assertRaises(catalog.CatalogError) as cm:
            P.apply_tone(img)
        self.assertIn("enter vector", str(cm.exception))

    def test_softkey_qa_mismatch_fails_closed(self):
        img = Synth().build(qa_screen=0x620)
        with self.assertRaises(catalog.CatalogError) as cm:
            P.apply_tone(img)
        self.assertIn("soft-key QA", str(cm.exception))

    def test_visibility_gate_forced_enabled(self):
        out, receipt = P.apply_tone(Synth().build())
        self.assertEqual(struct.unpack_from("<I", out, _off(P.TONE_GATE_CSET))[0],
                         P.TONE_GATE_MOV_WORD)
        self.assertEqual(struct.unpack_from("<I", out, _off(P.TONE_GATE_CMP))[0],
                         P.TONE_GATE_CMP_WORD)
        self.assertEqual(receipt["catalog_records"]["visibility_gate"]["word_after"],
                         hex(P.TONE_GATE_MOV_WORD))

    def test_gate_preimage_mismatch_fails(self):
        img = Synth().build(gate_word=0xDEADBEEF)
        with self.assertRaises(catalog.CatalogError) as cm:
            P.apply_tone(img)
        self.assertIn("gate site", str(cm.exception))

    def test_donor_fields_clone(self):
        # r24-like base: label/tab restored, donor fields still stock.
        img = Synth().build(row_label=P.TONE_LABEL, parent_tab=True)
        out, _ = P.apply_tone(img)
        row = P.VIDEO_MENU_ROWS + P.TONE_ROW_INDEX * 44
        self.assertEqual(struct.unpack_from("<I", out, _off(row + 0x10))[0], P.TONE_F10)

    def test_already_restored_base_accepted(self):
        # Fully restored base (donor fields cloned): idempotent.
        img = Synth().build(row_label=P.TONE_LABEL, parent_tab=True, donor_fields=True)
        out, receipt = P.apply_tone(img)
        self.assertEqual(struct.unpack_from("<I", out, _off(P.TONE_GATE_CSET))[0],
                         P.TONE_GATE_MOV_WORD)
        self.assertEqual(receipt["catalog_records"]["tone_row"]["label_before"],
                         hex(P.TONE_LABEL))

    def test_visibility_trampoline_installed(self):
        out, receipt = P.apply_tone(Synth().build())
        self.assertEqual(struct.unpack_from("<I", out, _off(P.TONE_SETSTATE_CALL))[0],
                         P._enc_b(P.TONE_SETSTATE_CALL, P.TONE_CAVE_VA))
        cave = out[_off(P.TONE_CAVE_VA):_off(P.TONE_CAVE_VA) + P.TONE_CAVE_SIZE]
        self.assertEqual(cave, P.tone_cave_bytes())
        # decode bl targets in cave
        def dec_b(site, w):
            imm = w & 0x03FFFFFF
            if imm & 0x02000000:
                imm -= 0x04000000
            return site + imm * 4
        words = struct.unpack("<18I", cave)
        self.assertEqual(words[1], 0xAA1503E0)   # mov x0, x21 (explicit setstate arg)
        self.assertEqual(dec_b(P.TONE_CAVE_VA + 12, words[3]), P.SETSTATE_FN)
        self.assertEqual(dec_b(P.TONE_CAVE_VA + 28, words[7]), P.VISIBILITY_SETTER)
        self.assertEqual(words[8], 0xAA0003F6)   # mov x22, x0 (save setter result)
        self.assertEqual(dec_b(P.TONE_CAVE_VA + 48, words[12]), P.VISIBLE_THUNK)
        self.assertEqual(dec_b(P.TONE_CAVE_VA + 60, words[15]), P.SET29_THUNK)
        self.assertEqual(dec_b(P.TONE_CAVE_VA + 68, words[17]), 0x4057CE04)
        self.assertEqual(receipt["catalog_records"]["visibility_trampoline"]["cave_va"],
                         hex(P.TONE_CAVE_VA))

    def test_cave_nonzero_preimage_fails(self):
        s = Synth()
        img = s.build()
        buf = bytearray(img)
        buf[_off(P.TONE_CAVE_VA) + 8] = 0xFF
        buf[-2:] = binascii.crc_hqx(memoryview(buf)[:-2], 0).to_bytes(2, "big")
        with self.assertRaises(catalog.CatalogError) as cm:
            P.apply_tone(bytes(buf))
        self.assertIn("cave", str(cm.exception))

    def test_old_r5_cave_replaced(self):
        # r26-like base: r5 trampoline installed (b cave + old 48B cave).
        s = Synth()
        img = bytearray(s.build())
        # install old cave + branch, donor fields cloned, gate already mov
        off = _off(P.TONE_CAVE_VA)
        img[off:off + P.TONE_CAVE_OLD_SIZE] = P.tone_cave_old_bytes()
        struct.pack_into("<I", img, _off(P.TONE_SETSTATE_CALL),
                         P._enc_b(P.TONE_SETSTATE_CALL, P.TONE_CAVE_VA))
        row = P.VIDEO_MENU_ROWS + P.TONE_ROW_INDEX * 44
        struct.pack_into("<I", img, _off(row), P.TONE_LABEL)
        struct.pack_into("<I", img, _off(row + 4), P.TONE_HELP)
        struct.pack_into("<I", img, _off(row + 8), P.TONE_W2)
        struct.pack_into("<I", img, _off(row + 0x10), P.TONE_F10)
        struct.pack_into("<I", img, _off(row + 0x14), P.TONE_ICON)
        struct.pack_into("<I", img, _off(P.TONE_GATE_CSET), P.TONE_GATE_MOV_WORD)
        img[-2:] = binascii.crc_hqx(memoryview(img)[:-2], 0).to_bytes(2, "big")
        out, _ = P.apply_tone(bytes(img))
        cave = out[off:off + P.TONE_CAVE_SIZE]
        self.assertEqual(cave, P.tone_cave_bytes())

    def test_lut_relocated_with_tone_entry(self):
        out, receipt = P.apply_tone(Synth().build())
        want_movz, want_movk = P.lut_head_words()
        self.assertEqual(struct.unpack_from("<I", out, _off(P.LUT_HEAD_MOVZ))[0], want_movz)
        self.assertEqual(struct.unpack_from("<I", out, _off(P.LUT_HEAD_MOVK))[0], want_movk)
        self.assertEqual(struct.unpack_from("<I", out, _off(P.LUT_HEAD_COUNT))[0],
                         P.LUT_COUNT_NEW_WORD)
        e29 = struct.unpack_from("<II", out, _off(P.LUT_CAVE_VA) + 29 * 8)
        self.assertEqual(e29, (P.TONE_PAGEFIELD, P.TONE_ITEM))
        e0 = struct.unpack_from("<II", out, _off(P.LUT_CAVE_VA))
        self.assertEqual(e0, (0x100, 0x2000))
        self.assertEqual(receipt["catalog_records"]["item_page_lut"]["new_entry"],
                         {"pagefield": hex(P.TONE_PAGEFIELD), "item": hex(P.TONE_ITEM)})

    def test_revert_restores_stock(self):
        patched, _ = P.apply_tone(Synth().build())
        out, _receipt = P.revert_tone(patched)
        row = P.VIDEO_MENU_ROWS + P.TONE_ROW_INDEX * 44
        self.assertEqual(struct.unpack_from("<I", out, _off(row))[0], P.TONE_LABEL_STOCK)
        self.assertEqual(struct.unpack_from("<I", out, _off(row + 0x10))[0], P.TONE_F10_STOCK)
        self.assertEqual(struct.unpack_from("<I", out, _off(row + 0x14))[0], P.TONE_ICON_STOCK)
        slots = [struct.unpack_from("<Q", out, _off(P.TONE_TAB + o))[0]
                 for o in (0xA8, 0xB8, 0xC8, 0xD8, 0x168, 0x178)]
        self.assertEqual(slots, list(P.TONE_TAB_STOCK))
        self.assertEqual(struct.unpack_from("<I", out, _off(P.TONE_GATE_CSET))[0],
                         P.TONE_GATE_CSET_WORD)
        self.assertEqual(struct.unpack_from("<I", out, _off(P.TONE_SETSTATE_CALL))[0],
                         P._enc_bl(P.TONE_SETSTATE_CALL, P.SETSTATE_FN))
        cave = out[_off(P.TONE_CAVE_VA):_off(P.TONE_CAVE_VA) + P.TONE_CAVE_SIZE]
        self.assertEqual(cave, bytes(P.TONE_CAVE_SIZE))
        lut_cave = out[_off(P.LUT_CAVE_VA):_off(P.LUT_CAVE_VA) + P.LUT_CAVE_SIZE]
        self.assertEqual(lut_cave, bytes(P.LUT_CAVE_SIZE))
        self.assertEqual(struct.unpack_from("<I", out, _off(P.LUT_HEAD_COUNT))[0],
                         P.LUT_COUNT_STOCK_WORD)

    def test_double_apply_is_idempotent(self):
        out, _ = P.apply_tone(Synth().build())
        out2, _ = P.apply_tone(out)
        self.assertEqual(out, out2)


def _release_synth(word):
    s = Synth()
    s.u32p(P.RELEASE_CMP_VA - 4,
           P._enc_bl(P.RELEASE_CMP_VA - 4, P.RELEASE_CMP_PROP_GET))
    s.u32p(P.RELEASE_CMP_VA, word)
    # b.hs +0x1c (cond=2), matching the stock/candidate word 0x540000E2.
    s.u32p(P.RELEASE_CMP_VA + 4, 0x540000E2)
    s.page(P.RELEASE_PAGE_ID, 0xA028D1C80, 0x408DFD68, 0x408DFEF8, 9)
    s.fix_crc()
    return bytes(s.buf)


class ReleaseCmpFixTest(unittest.TestCase):
    def test_buggy_word_is_corrected(self):
        out, receipt = P.fix_release_cmp(_release_synth(P.RELEASE_CMP_BUGGY_WORD))
        self.assertEqual(struct.unpack_from("<I", out, _off(P.RELEASE_CMP_VA))[0],
                         P.RELEASE_CMP_FIXED_WORD)
        self.assertEqual(binascii.crc_hqx(out, 0), 0)
        self.assertEqual(receipt["writes"][0]["va"], hex(P.RELEASE_CMP_VA))

    def test_stock_and_fixed_words_rejected(self):
        for word in (P.RELEASE_CMP_STOCK_WORD, P.RELEASE_CMP_FIXED_WORD, 0x0):
            with self.assertRaises(catalog.CatalogError):
                P.fix_release_cmp(_release_synth(word))


def _photo_synth(hh_index=P.PHOTO_HH_INDEX):
    s = Synth()
    rows, events = 0x408EC000, 0x408EC900
    s.page(P.PHOTO_PAGE_ID, 0xA028CFB10, rows, events, P.PHOTO_COUNT_HH)
    for i in range(P.PHOTO_COUNT_HH):
        item = 0x1000 + i
        if i == hh_index:
            item = P.PHOTO_HH_ITEM
        if i == P.PHOTO_RELEASE_INDEX_HH:
            item = P.PHOTO_RELEASE_ITEM
        s.u32p(rows + i * 44, i)                 # unique label word
        s.u32p(rows + i * 44 + 0x18, item)
        s.u64p(events + i * 8, 0x2000 + i * 8)   # unique tab pointer
    s.fix_crc()
    return bytes(s.buf)


class PhotoHhEndTest(unittest.TestCase):
    def test_hh_row_moved_to_end_release_restored(self):
        before = _photo_synth()
        out, receipt = P.photo_hh_to_end(before)
        rows, events = 0x408EC000, 0x408EC900

        def item(data, i):
            return struct.unpack_from("<I", data, _off(rows + i * 44 + 0x18))[0]

        self.assertEqual(item(out, P.PHOTO_RELEASE_INDEX_STOCK),
                         P.PHOTO_RELEASE_ITEM)
        self.assertEqual(item(out, P.PHOTO_COUNT_HH - 1), P.PHOTO_HH_ITEM)
        # Label word travels with its row; neighbours shift down by one.
        self.assertEqual(struct.unpack_from("<I", out, _off(rows + 49 * 44))[0],
                         P.PHOTO_HH_INDEX)
        self.assertEqual(struct.unpack_from("<I", out, _off(rows + 12 * 44))[0], 13)
        self.assertEqual(struct.unpack_from("<Q", out, _off(events + 49 * 8))[0],
                         0x2000 + P.PHOTO_HH_INDEX * 8)
        self.assertEqual(struct.unpack_from("<Q", out, _off(events + 33 * 8))[0],
                         0x2000 + P.PHOTO_RELEASE_INDEX_HH * 8)
        self.assertEqual(binascii.crc_hqx(out, 0), 0)
        self.assertEqual(receipt["release_index_after"],
                         P.PHOTO_RELEASE_INDEX_STOCK)

    def test_wrong_geometry_rejected(self):
        with self.assertRaises(catalog.CatalogError):
            P.photo_hh_to_end(_photo_synth(hh_index=5))


if __name__ == "__main__":
    unittest.main()
