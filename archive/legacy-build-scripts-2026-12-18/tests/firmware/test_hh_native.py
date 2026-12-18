#!/usr/bin/env python3
"""Directed tests for the native H/H+ RAW depth submenu EG."""
import binascii
import hashlib
import os
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BURST = ROOT / "tools/firmware/c301_burst"
sys.path.insert(0, str(BURST))
import hh_depth as D  # noqa: E402
import hh_native as H  # noqa: E402

FWQ = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-final-merged-20261204/tools/fwq")
sys.path.insert(0, str(FWQ))
BASE_EG = Path(os.environ.get(
    "ZF_C301_HH_BASE",
    "~/GitHub/zf-fw/build/zf-c301-release-20261208/phase1-video-r2/merged/zf-final-merged.eg.bin"))
B = H.BASE
RET = 0xDEAD0000
STOCK = 0x0A02B71FD0
EXPECTED_SHA = "baf7135aecfeb643a232e30554d9af62a13360ebbc8c0e3569b1cd73a21b008e"


def _put(im: bytearray, va: int, data: bytes) -> None:
    off = va - B
    im[off:off + len(data)] = data


def _wr(ram: dict, addr: int, value: int, size: int = 8) -> None:
    for i in range(size):
        ram[addr + i] = (value >> (8 * i)) & 0xFF


class HhNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not BASE_EG.is_file():
            raise unittest.SkipTest("optional phase-1 base EG absent")
        cls.base = BASE_EG.read_bytes()
        cls.image, cls.evidence = H.apply(cls.base)

    # ---- identity / integrity -------------------------------------------
    def test_identity_crc_and_size(self):
        self.assertEqual(hashlib.sha256(self.image).hexdigest(), EXPECTED_SHA)
        self.assertEqual(len(self.image), len(self.base))
        self.assertEqual(binascii.crc_hqx(self.image, 0), 0)
        self.assertEqual(self.image[-2:], struct.pack(">H", binascii.crc_hqx(self.image[:-2], 0)))

    def test_reproducible(self):
        self.assertEqual(H.apply(self.base)[0], self.image)

    # ---- stock RAW page -------------------------------------------------
    def test_stock_page_has_four_rows(self):
        rows = H.ROWS_VA - B
        labels = [struct.unpack_from("<I", self.image, rows + i * 44)[0] for i in range(4)]
        items = [struct.unpack_from("<I", self.image, rows + i * 44 + 0x18)[0] for i in range(4)]
        self.assertEqual(labels, [0x637, 0x638, 0x639, D.PARENT_ROW["label_tid"]])
        self.assertEqual(items, [0x28AB, 0x2BE9, 0x2BEA, D.PARENT_ROW["item_id"]])
        parent_text = struct.unpack_from("<I", self.image, rows + 3 * 44 + 4)[0]
        self.assertEqual(parent_text, D.TEXT_TIDS[4])
        self.assertEqual(len(set(items)), 4)
        self.assertEqual([struct.unpack_from("<I", self.image, rows + i * 44 + 0x14)[0]
                          for i in (0, 1, 2)], [0xC0B, 0x14E3, 0xC0C])
        self.assertEqual(struct.unpack_from("<I", self.image, rows + 3 * 44 + 0x14)[0], D.PARENT_ROW["icon"])

    def test_stock_descriptor_points_at_new_tables(self):
        do = H._doff(H.STOCK_DESCRIPTOR)
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x08)[0], H.AUX_VA)
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x10)[0], H.ROWS_VA)
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x18)[0], H.EVENTS_VA)
        count = struct.unpack_from("<I", self.image, do + 0x20)[0]
        self.assertEqual(count & 0xFFFF, 4)
        self.assertEqual(count & 0xFFFF0000, 0x004C0000)
        events = [struct.unpack_from("<Q", self.image, H.EVENTS_VA - B + i * 8)[0] for i in range(4)]
        self.assertEqual(events[:3], [0x43C13CB8, 0x43C13EB8, 0x43C140B8])
        self.assertEqual(events[3], H.PARENT_TAB_VA)

    def test_parent_row_event_tab_opens_submenu(self):
        tab = H.PARENT_TAB_VA - B
        for off in (0xA8, 0xC8, 0x168):
            self.assertEqual(struct.unpack_from("<Q", self.image, tab + off)[0], H.PARENT_SELECT_HANDLER)
        for off in (0xB8, 0xD8, 0x178):
            self.assertEqual(struct.unpack_from("<I", self.image, tab + off)[0], D.SUBMENU_PAGE_FIELD)
        self.assertEqual(D.SUBMENU_PAGE_FIELD, 0x1E2)

    # ---- submenu page registration --------------------------------------
    def test_submenu_registration(self):
        reg = H.SUBMENU_REGISTRY - B
        self.assertEqual(struct.unpack_from("<Q", self.image, reg + 0x08)[0], H.SUBMENU_DESCRIPTOR)
        self.assertEqual(struct.unpack_from("<Q", self.image, reg + 0x18)[0], (H.SUBMENU_PAGE << 16) | 2)
        self.assertEqual(struct.unpack_from("<Q", self.image, reg + 0x20)[0], 0x0A028F94B8)
        self.assertEqual(struct.unpack_from("<Q", self.image, reg + 0x40)[0], H.VTABLE_VA)
        do = H._doff(H.SUBMENU_DESCRIPTOR)
        self.assertEqual(struct.unpack_from("<I", self.image, do + 0x00)[0], H.SUBMENU_MAGIC)
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x08)[0], H.SUB_AUX_VA)
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x10)[0], H.SUB_ROWS_VA)
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x18)[0], H.SUB_EVENTS_VA)
        self.assertEqual(struct.unpack_from("<I", self.image, do + 0x20)[0] & 0xFFFF, 3)

    def test_vtable_keeps_stock_slots_and_installs_summary(self):
        vt = H.VTABLE_VA - B
        slots = [struct.unpack_from("<Q", self.image, vt + i * 8)[0] for i in range(8)]
        self.assertEqual(slots[0], H.SUMMARY_VA)
        self.assertEqual(slots[1:], list(H.SUBMENU_HANDLER_SLOTS[1:]))
        self.assertEqual(H.SUBMENU_HANDLER_SLOTS[0], 0x40544A24)

    def test_submenu_rows_and_events(self):
        rows = H.SUB_ROWS_VA - B
        labels = [struct.unpack_from("<I", self.image, rows + i * 44)[0] for i in range(3)]
        items = [struct.unpack_from("<I", self.image, rows + i * 44 + 0x18)[0] for i in range(3)]
        icons = [struct.unpack_from("<I", self.image, rows + i * 44 + 0x14)[0] for i in range(3)]
        texts = [struct.unpack_from("<I", self.image, rows + i * 44 + 4)[0] for i in range(3)]
        self.assertEqual(labels, [0x6031, 0x6032, 0x6033])
        self.assertEqual(items, [0x46A1, 0x46A2, 0x46A3])
        self.assertEqual(icons, [D.ICON_14, D.ICON_12, D.ICON_AUTO])
        self.assertEqual(icons, [0xC0B, 0xC0C, 0x14E3])
        self.assertEqual(texts, [0xFFFF] * 3)
        events = [struct.unpack_from("<Q", self.image, H.SUB_EVENTS_VA - B + i * 8)[0] for i in range(3)]
        self.assertEqual(events, [H.SUB_TAB_VA] * 3)
        tab = H.SUB_TAB_VA - B
        for off in (0xA8, 0xC8, 0x168):
            self.assertEqual(struct.unpack_from("<Q", self.image, tab + off)[0], H.COMMIT_VA)

    def test_aux_covers_all_four_stock_rows(self):
        aux = H.AUX_VA - B
        stock = self.base[H._off(H.STOCK_AUX):H._off(H.STOCK_AUX) + 4 * 68]
        self.assertEqual(self.image[aux:aux + 4 * 68], stock)
        self.assertEqual(self.image[aux + 4 * 68:aux + 5 * 68], stock[68:2 * 68])

    # ---- text resolver ---------------------------------------------------
    def test_text_resolver_all_tids_and_languages(self):
        import cpu
        out = 0xA0000000
        for lang in (0, 1, 14, 28):
            for tid, want in zip(D.TEXT_TIDS, D.TEXTS):
                c = cpu.Cpu(self.image, {"x0": lang, "x1": tid, "x2": out, "x3": out + 8,
                                         "x30": RET, "sp": 0xA0F000000}, {})
                self.assertEqual(c.run(H.STUB_VA, {RET}, max_steps=100, keep_lr=True), RET)
                ptr, length = c.rd(out, 8), c.rd(out + 8, 4)
                self.assertEqual(self.image[ptr - B:ptr - B + length].decode("utf-16le"), want)

    def test_text_resolver_falls_through(self):
        import cpu
        im = bytearray(self.image)
        _put(im, 0x401E7EBC, struct.pack("<I", 0xD65F03C0))
        out = 0xA0000000
        c = cpu.Cpu(bytes(im), {"x0": 0, "x1": 0x6036, "x2": out, "x3": out + 8,
                                "x30": RET, "sp": 0xA0F000000}, {})
        self.assertEqual(c.run(H.STUB_VA, {RET}, max_steps=100, keep_lr=True), RET)
        self.assertEqual(c.x[30], RET)

    # ---- current value / checkmark --------------------------------------
    def _run_summary(self, carrier):
        import cpu
        im = bytearray(self.image)
        _put(im, 0x403F6118, struct.pack("<II", 0x52800000 | ((carrier & 0xFFFF) << 5), 0xD65F03C0))
        _put(im, 0x403B6CA4, struct.pack("<II", 0x52800000, 0xD65F03C0))
        _put(im, 0x403B8B30, struct.pack("<I", 0xD65F03C0))
        _put(im, 0x403B8BA0, struct.pack("<I", 0xD65F03C0))
        c = cpu.Cpu(bytes(im), {"x0": 0x5000, "x30": RET, "sp": 0xA0F000000}, {})
        self.assertEqual(c.run(H.SUMMARY_VA, {RET}, max_steps=100, keep_lr=True), RET)
        return c

    def test_summary_mapping(self):
        for carrier, item in ((1, 0x46A1), (2, 0x46A2), (3, 0x46A3),
                              (0, 0x46A1), (4, 0x46A1), (0xFFFFFFFF, 0x46A1)):
            c = self._run_summary(carrier)
            self.assertEqual(c.x[0], 0x5000)
            self.assertEqual(c.x[1] & 0xFFFFFFFF, item)
            self.assertEqual(c.x[2] & 0xFFFFFFFF, 1)

    # ---- commit / OK setters --------------------------------------------
    def _run_commit(self, item, cursor=0, base=0):
        import cpu
        im = bytearray(self.image)
        _put(im, 0x403F611C, struct.pack("<I", 0xD65F03C0))
        ram = {}
        _wr(ram, 0x5000, 0x6100)
        _wr(ram, 0x6100 + 0x50, 0x6200)
        _wr(ram, 0x6100 + 0x58, cursor, 2)
        _wr(ram, 0x6100 + 0x32, base, 2)
        _wr(ram, 0x6200 + 0x10, 0x7000)
        _wr(ram, 0x7000 + (base + cursor) * 44 + 0x18, item, 4)
        c = cpu.Cpu(bytes(im), {"x0": 0x5000, "x30": RET, "sp": 0xA0F000000}, ram)
        self.assertEqual(c.run(H.COMMIT_VA, {RET}, max_steps=100, keep_lr=True), RET)
        return c

    def test_commit_writes_carrier_values(self):
        for item, value in ((0x46A1, 1), (0x46A2, 2), (0x46A3, 3)):
            c = self._run_commit(item)
            self.assertEqual(c.x[0] & 0xFFFFFFFF, D.CARRIER_DSID)
            self.assertEqual(c.x[1] & 0xFFFFFFFF, value)

    def test_commit_uses_cursor_and_fails_closed(self):
        c = self._run_commit(0x46A2, cursor=1, base=4)
        self.assertEqual(c.x[0] & 0xFFFFFFFF, D.CARRIER_DSID)
        self.assertEqual(c.x[1] & 0xFFFFFFFF, 2)
        c = self._run_commit(0x1234)
        self.assertNotEqual(c.x[0] & 0xFFFFFFFF, D.CARRIER_DSID)

    # ---- H/H+ interval consumer gate ------------------------------------
    def test_consumer_gate(self):
        import cpu
        table = struct.pack("<12I", 128, 144, 71, 89, 106, 121, 71, 89, 100, 152, 66, 120)

        def rw(a, v):
            return {a + i: (v >> (8 * i)) & 0xFF for i in range(4)}

        def load(carrier, quality, submode, row, col):
            ram = {**rw(0x0A03E4AB30, carrier), **rw(0x0A03E4AB14, quality),
                   **rw(0x0A03E5C250, submode), **{STOCK + i: table[i] for i in range(48)}}
            c = cpu.Cpu(self.image, {"x8": STOCK + row * 16, "x12": STOCK, "w3": col,
                                     "x30": RET, "sp": 0xA0F000000}, ram)
            c.run(0x408D7D00, {RET}, max_steps=200, keep_lr=True)
            return c.x[19] & 0xFFFFFFFF

        self.assertEqual(load(2, 1, 1, 0, 0), 71)
        self.assertEqual(load(2, 1, 1, 0, 1), 144)
        self.assertEqual(load(3, 1, 2, 2, 2), 62)
        self.assertEqual(load(1, 1, 1, 0, 0), 128)
        self.assertEqual(load(2, 3, 1, 0, 0), 128)
        self.assertEqual(load(2, 1, 0, 0, 0), 128)

    def test_interval_load_branches_target_cave(self):
        for site in H.LOAD_SITES:
            word = struct.unpack_from("<I", self.image, site - B)[0]
            imm = word & 0x03FFFFFF
            if imm & 0x02000000:
                imm -= 0x04000000
            self.assertEqual(site + (imm << 2), H.CAVE_VA)
            self.assertEqual(word >> 26, 0b100101)

    def test_submenu_title_uses_depth_tid(self):
        aux = H.SUB_AUX_VA - B
        self.assertEqual(struct.unpack_from("<I", self.image, aux + 68)[0], 0x6030)
        # entry 2 word 0 is the group-code prefix element and is redirected to
        # our blank TID; every other aux field, including the title style words,
        # stays stock
        self.assertEqual(struct.unpack_from("<I", self.image, aux + 2 * 68)[0],
                         D.PREFIX_BLANK_TID)
        stock = self.base[H._off(H.SUBMENU_AUX):H._off(H.SUBMENU_AUX) + 5 * 68]
        self.assertEqual(self.image[aux:aux + 68], stock[:68])
        self.assertEqual(self.image[aux + 72:aux + 2 * 68], stock[72:2 * 68])
        self.assertEqual(self.image[aux + 2 * 68 + 4:aux + 5 * 68],
                         stock[2 * 68 + 4:5 * 68])

    def test_page_id_stays_0x1e3_and_stock_prefix_is_known(self):
        # The non-CSM relocation was rejected: its page category rendered a
        # black page.  The shipped page id remains the proven 0x1E3 list page.
        # The stock aux entry2 word0 (TID 0x0F6A) is the inherited "f3" group
        # code; the cloned aux redirects it to the blank TID instead.
        self.assertEqual(H.SUBMENU_PAGE, 0x1E3)
        self.assertEqual(H.SUBMENU_PAGE_FIELD, 0x1E2)
        reg = H.SUBMENU_REGISTRY - B
        self.assertEqual(struct.unpack_from("<Q", self.image, reg + 0x18)[0], 0x1E30002)
        self.assertEqual(struct.unpack_from("<I", self.base, H._off(H.SUBMENU_AUX) + 2 * 68)[0],
                         0xF6A)
        aux = H.SUB_AUX_VA - B
        self.assertEqual(struct.unpack_from("<I", self.image, aux + 2 * 68)[0],
                         D.PREFIX_BLANK_TID)
        self.assertEqual(struct.unpack_from("<I", self.image, H._doff(H.SUBMENU_DESCRIPTOR))[0],
                         H.SUBMENU_MAGIC)

    def test_blank_prefix_string_and_resolver(self):
        import cpu
        blank = D.PREFIX_BLANK_TEXT.encode("utf-16le")
        self.assertEqual(self.image[H.BLANK_TEXT_VA - B:H.BLANK_TEXT_VA - B + len(blank)], blank)
        out = 0xA0000000
        c = cpu.Cpu(self.image, {"x0": 1, "x1": D.PREFIX_BLANK_TID, "x2": out, "x3": out + 8,
                                 "x30": RET, "sp": 0xA0F000000}, {})
        self.assertEqual(c.run(H.STUB_VA, {RET}, max_steps=100, keep_lr=True), RET)
        ptr, length = c.rd(out, 8), c.rd(out + 8, 4)
        self.assertEqual((ptr, length), (H.BLANK_TEXT_VA, len(blank)))
        self.assertEqual(self.image[ptr - B:ptr - B + length].decode("utf-16le"), " ")

    def test_parent_row_summary_hook(self):
        import cpu
        self.assertEqual(struct.unpack_from("<I", self.image, H.PARENT_SUMMARY_SITE - B)[0] & 0xFC000000, 0x14000000)
        word = struct.unpack_from("<I", self.image, H.PARENT_SUMMARY_SITE - B)[0]
        imm = word & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        self.assertEqual(H.PARENT_SUMMARY_SITE + (imm << 2), H.PARENT_HOOK_VA)
        self.assertEqual(len(H.PARENT_STUB), 120)
        stop = 0x408D7FE0

        def run(carrier, found=True):
            im = bytearray(self.image)
            _put(im, 0x40514C00, struct.pack("<II", 0xD28E0000 if found else 0xD2800000, 0xD65F03C0))
            _put(im, 0x403F6118, struct.pack("<II", 0x52800000 | ((carrier & 0xFFFF) << 5), 0xD65F03C0))
            delta = stop - 0x40400458
            _put(im, 0x40400458, struct.pack("<I", 0x94000000 | ((delta >> 2) & 0x03FFFFFF)))
            _put(im, 0x405E7F9C, struct.pack("<I", 0xD65F03C0))
            c = cpu.Cpu(bytes(im), {"x0": 0x5000, "x30": RET, "sp": 0xA0F000000}, {})
            c.run(H.PARENT_HOOK_VA, {RET, stop}, max_steps=100, keep_lr=True)
            return c.x[0], c.x[1] & 0xFFFFFFFF, c.x[30]

        for carrier, icon in ((1, 0xC0B), (2, 0xC0C), (3, 0x14E3),
                              (0, 0xC0B), (4, 0xC0B), (0xFFFFFFFF, 0xC0B)):
            menu, value, _ = run(carrier)
            self.assertEqual(menu, 0x7000)
            self.assertEqual(value, icon)
        self.assertEqual(D.parent_icon_for_carrier(2), 0xC0C)
        menu, value, lr = run(2, found=False)
        self.assertEqual((menu, value, lr), (0x5000, 0, RET))

    # ---- free-page evidence and negative preimages ----------------------
    def test_chosen_page_is_unreachable(self):
        self.assertEqual(self.evidence["descriptor_refs"], 1)
        self.assertEqual(self.evidence["handler_refs"], 1)
        self.assertEqual(self.evidence["id_refs"], 1)
        self.assertEqual(self.evidence["parent_field_refs"], 0)

    def test_page_0x1bb_is_reachable_and_rejected(self):
        self.assertGreaterEqual(H._parent_field_refs(self.base, 0x1BA), 1)
        bad = bytearray(self.base)
        # Inject a parent-select entry that targets the chosen page.
        pat = struct.pack("<II", 0x2AF, 0) + struct.pack("<Q", H.PARENT_SELECT_HANDLER)
        pos = self.base.find(pat)
        self.assertGreaterEqual(pos, 0)
        struct.pack_into("<I", bad, pos + 0x18, D.SUBMENU_PAGE_FIELD)
        with self.assertRaises(ValueError):
            H.apply(bytes(bad))

    def _mutate(self, data_va: int, offset: int, value: int) -> bytes:
        bad = bytearray(self.base)
        struct.pack_into("<I", bad, H._doff(data_va) + offset, value)
        return bytes(bad)

    def test_moved_preimages_abort(self):
        cases = [
            self._mutate(H.STOCK_DESCRIPTOR, 0x24, 0x11223344),
            self._mutate(H.SUBMENU_DESCRIPTOR, 0x24, 0x11223344),
            self._mutate(H.SUBMENU_HANDLER, 0x00, 0x11223344),
        ]
        bad = bytearray(self.base)
        struct.pack_into("<Q", bad, H.SUBMENU_REGISTRY - B + 0x40, 0x11223344)
        cases.append(bytes(bad))
        bad = bytearray(self.base)
        struct.pack_into("<I", bad, H.COPY_END_SITE - B, 0x11223344)
        cases.append(bytes(bad))
        bad = bytearray(self.base)
        struct.pack_into("<I", bad, H.TEXT_HOOK - B, 0x11223344)
        cases.append(bytes(bad))
        bad = bytearray(self.base)
        struct.pack_into("<I", bad, H.LOAD_SITES[0] - B, 0x11223344)
        cases.append(bytes(bad))
        bad = bytearray(self.base)
        struct.pack_into("<I", bad, H.PARENT_ROW_SRC - B, 0x11223344)
        cases.append(bytes(bad))
        bad = bytearray(self.base)
        struct.pack_into("<I", bad, H.PARENT_SUMMARY_SITE - B, 0x11223344)
        cases.append(bytes(bad))
        for case in cases:
            with self.assertRaises(ValueError):
                H.apply(case)

    def test_dirty_base_crc_aborts(self):
        bad = bytearray(self.base)
        bad[-1] ^= 0x01
        with self.assertRaises(ValueError):
            H.apply(bytes(bad))

    def test_combined_rejects_non_burst_images(self):
        for image in (self.base, self.image):
            with self.assertRaises(ValueError):
                H.apply_combined(image, b"\x00" * 4, b"\x00" * 4)

    def test_item_ids_do_not_collide_with_stock_rows(self):
        # All descriptor row tables must not already use our item IDs.
        used = set()
        for pid in range(2, 0x3F5):
            ent = 0x449C8440 + pid * 0x60
            desc = struct.unpack_from("<Q", self.base, ent - B + 0x08)[0]
            if not desc:
                continue
            try:
                count = struct.unpack_from("<I", self.base, H._doff(desc) + 0x20)[0] & 0xFFFF
                rows = struct.unpack_from("<Q", self.base, H._doff(desc) + 0x10)[0]
                if count > 400:
                    continue
                for i in range(count):
                    used.add(struct.unpack_from("<I", self.base, rows - B + i * 44 + 0x18)[0])
            except struct.error:
                continue
        for item in [D.PARENT_ROW["item_id"]] + [r["item_id"] for r in D.DEPTH_ROWS]:
            self.assertNotIn(item, used)


class CombinedHhConstants(unittest.TestCase):
    """Pure checks on the combined layout, menu stub and rebased cave."""

    def test_layout_ranges_disjoint_and_inside_copy(self):
        ranges = H._combined_ranges()
        reserved = [row for row in H.COMBINED_RESERVED
                    if row[0] not in ("burst-local-slot", "burst-dispatch-slot")]
        H._check_ranges(ranges, reserved)
        for name, lo, hi in ranges:
            self.assertLess(lo, hi, name)
            self.assertLessEqual(hi, H.COMBINED_COPY_END, name)
        rows = dict((name, (lo, hi)) for name, lo, hi in ranges)
        self.assertLessEqual(rows["hh-raw-rows"][1], H.COMBINED["events"])
        self.assertLessEqual(rows["hh-interval-cave"][1], H.COMBINED_COPY_END)
        self.assertGreaterEqual(rows["hh-raw-rows"][0], 0x408E0328)

    def test_combined_layout_overlaps_are_rejected(self):
        bad = (("a", 0x408E0800, 0x408E0900), ("b", 0x408E08FF, 0x408E0A00))
        with self.assertRaises(ValueError):
            H._check_ranges(bad, ())
        with self.assertRaises(ValueError):
            H._check_ranges((("a", 0x408E2FFF, 0x408E3100),), ())

    def test_menu_stub_offsets_and_branch_targets(self):
        menu = H._combined_menu_code()
        self.assertEqual(len(menu), 0x274)
        self.assertEqual(menu[:0x180], bytes(0x180))
        self.assertEqual(menu[0x180:0x184], H.STUB[0x180:0x184])
        self.assertEqual(menu[0x200:0x204], H.STUB[0x200:0x204])
        self.assertEqual(H.COMBINED["commit"], H.COMBINED["menu"] + 0x180)
        self.assertEqual(H.COMBINED["summary"], H.COMBINED["menu"] + 0x200)
        for off, link, target in H._MENU_BRANCHES:
            self.assertEqual(H._blob_branch_target(menu, off, link), target)

    def test_cave_rebase_uses_the_new_shadow_table(self):
        cave = H._rebase_cave(H.COMBINED["shadow"])
        self.assertEqual(len(cave), len(H.CAVE))
        self.assertEqual(H._enc_movz_x(12, 0x7C00), H._MOVZ_X12_OLD)
        self.assertEqual(H._enc_movk_x(12, 0x408D, 16), H._MOVK_X12_OLD)
        expected = struct.pack("<II", H._enc_movz_x(12, H.COMBINED["shadow"] & 0xFFFF),
                               H._enc_movk_x(12, (H.COMBINED["shadow"] >> 16) & 0xFFFF, 16))
        self.assertEqual(cave.count(expected), 1)
        self.assertNotEqual(cave, H.CAVE)

    def test_parent_hook_rebase_keeps_stock_targets(self):
        target = H.COMBINED["parent_hook"]
        blob = H._rebase_parent_stub(target)
        self.assertEqual(len(blob), 120)
        self.assertEqual(blob[0x34:0x54], H.PARENT_STUB[0x34:0x54])
        for off, link, want in H.PARENT_HOOK_BRANCHES:
            self.assertEqual(H._blob_target(blob, target, off, link), want)
        displaced = H._rebase_parent_stub(target + 0x100)
        self.assertNotEqual(displaced, blob)
        for off, link, want in H.PARENT_HOOK_BRANCHES:
            self.assertEqual(H._blob_target(displaced, target + 0x100, off, link), want)

    def test_combined_layout_places_parent_hook_and_sub_aux(self):
        layout = H.COMBINED
        self.assertLess(layout["sub_aux"], layout["parent_hook"])
        self.assertLessEqual(layout["parent_hook"] + len(H.PARENT_STUB),
                             H.COMBINED_COPY_END)
        self.assertLessEqual(layout["sub_aux"] + H.SUB_AUX_ENTRIES * 68,
                             layout["parent_hook"])


if __name__ == "__main__":
    unittest.main()
