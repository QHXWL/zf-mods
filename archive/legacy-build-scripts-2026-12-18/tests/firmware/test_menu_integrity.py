"""Host tests for tools/firmware/menu_audit/integrity.py.

The fixtures are small synthetic EG images with a configurable Layout.  They
exercise the checker's own invariants (descriptor/row/event shape, duplicate
item ids, dangling pointers, the C20/C25 quick-page pair, the Setup sentinel,
catalog page targets and the dispatcher interpreter) without loading a 79 MB
firmware image.
"""
from __future__ import annotations

import struct
import unittest

from tools.firmware.menu_audit import integrity as I


BASE = 0x1000
COVER = 0x8000


def make_layout(**overrides) -> I.Layout:
    layout = I.Layout(
        base=0,
        size=COVER,
        data_base=0,
        data_delta=0,
        registry_start=0x100,
        registry_count=0x20,
        page_id_first=2,
        page_stride=0x60,
        map_counts=0x400,
        map_pointers=0x420,
        map_groups=6,
        map_record=10,
        setup_desc=0x800,
        setup_page=0x1A,
        setup_item=0x5B00,
        dispatch_va=0x2000,
        dispatch_slot=0x100,
        copy_end_site=0x2100,
        quick_page=0x10,
        full_page=0x11,
        imenu_photo=0x12,
        imenu_movie=0x13,
    )
    return I.Layout(**{**layout.__dict__, **overrides})


class Fixture:
    def __init__(self, layout: I.Layout) -> None:
        self.layout = layout
        self.img = bytearray(layout.size)

    def u32(self, va: int) -> int:
        return struct.unpack_from("<I", self.img, va)[0]

    def u64(self, va: int) -> int:
        return struct.unpack_from("<Q", self.img, va)[0]

    def put(self, va: int, data: bytes) -> None:
        self.img[va:va + len(data)] = data

    def page(self, pid: int, item_ids, *, magic=0x80001000, count=None,
             events=True, aux=None, rows_va=None, events_va=None) -> dict:
        index = pid - self.layout.page_id_first
        rec = self.layout.registry_start + index * self.layout.page_stride
        desc = 0x1000 + index * 0x40
        rows = rows_va if rows_va is not None else 0x2000 + index * 0x300
        evs = events_va if events_va is not None else rows + 0x200
        count = len(item_ids) if count is None else count
        struct.pack_into("<Q", self.img, rec + 0x08, desc)
        struct.pack_into("<Q", self.img, rec + 0x18, pid << 16)
        struct.pack_into("<I", self.img, desc, magic)
        struct.pack_into("<Q", self.img, desc + 0x08, aux or 0)
        struct.pack_into("<Q", self.img, desc + 0x10, rows)
        struct.pack_into("<Q", self.img, desc + 0x18,
                         evs if events else (aux or 0))
        struct.pack_into("<I", self.img, desc + 0x20, count)
        for i, item in enumerate(item_ids):
            row = rows + i * self.layout.row_stride
            struct.pack_into("<III", self.img, row, 0x6000 + i, 0xFFFF, 0)
            struct.pack_into("<I", self.img, row + 0x14, 0)
            struct.pack_into("<I", self.img, row + 0x18, item)
            if events:
                struct.pack_into("<Q", self.img, evs + i * 8, 0)
        return {"pid": pid, "desc": desc, "rows": rows, "events": evs,
                "count": count}

    def tab(self, va: int, *, handler=0x3000, page_field=0x20) -> None:
        struct.pack_into("<Q", self.img, va + 0xA8, handler)
        struct.pack_into("<Q", self.img, va + 0xC8, handler)
        struct.pack_into("<Q", self.img, va + 0x168, handler)
        struct.pack_into("<Q", self.img, va + 0xB8, page_field)
        struct.pack_into("<Q", self.img, va + 0xD8, page_field)
        struct.pack_into("<Q", self.img, va + 0x178, page_field)

    def event(self, page: dict, index: int, tab: int) -> None:
        struct.pack_into("<Q", self.img, page["events"] + index * 8, tab)

    def checker(self) -> I.Checker:
        return I.Checker(bytes(self.img), "<fixture>", self.layout)


class PageShapeTests(unittest.TestCase):
    def test_valid_page_passes(self) -> None:
        f = Fixture(make_layout())
        page = f.page(0x18, [0x1111, 0x2222])
        f.tab(0x7000)
        for i in range(2):
            f.event(page, i, 0x7000)
        checker = f.checker()
        info = checker.check_page(0x18)
        self.assertTrue(info["ok"])
        self.assertEqual([x.status for x in checker.findings].count("FAIL"), 0)

    def test_duplicate_item_id_fails(self) -> None:
        f = Fixture(make_layout())
        page = f.page(0x18, [0x1111, 0x1111])
        f.tab(0x7000)
        f.event(page, 0, 0x7000)
        f.event(page, 1, 0x7000)
        checker = f.checker()
        checker.check_page(0x18)
        self.assertTrue(any(x.status == "FAIL" and x.target == "item-id"
                            for x in checker.findings))

    def test_unmapped_event_pointer_fails(self) -> None:
        f = Fixture(make_layout())
        page = f.page(0x18, [0x1111])
        f.event(page, 0, 0xDEAD0000)
        checker = f.checker()
        checker.check_page(0x18)
        self.assertTrue(any(x.status == "FAIL" and x.target == "event-pointer"
                            for x in checker.findings))

    def test_misaligned_event_pointer_fails(self) -> None:
        f = Fixture(make_layout())
        page = f.page(0x18, [0x1111])
        f.event(page, 0, 0x3001)
        checker = f.checker()
        checker.check_page(0x18)
        self.assertTrue(any(x.status == "FAIL" and x.target == "event-pointer"
                            for x in checker.findings))

    def test_zero_count_fails(self) -> None:
        f = Fixture(make_layout())
        f.page(0x18, [], count=0)
        checker = f.checker()
        checker.check_page(0x18)
        self.assertTrue(any(x.status == "FAIL" and x.target == "count"
                            for x in checker.findings))

    def test_dangling_page_field_fails(self) -> None:
        f = Fixture(make_layout())
        page = f.page(0x18, [0x1111])
        f.tab(0x7000, page_field=0x7FFF)
        f.event(page, 0, 0x7000)
        checker = f.checker()
        checker.check_page(0x18)
        self.assertTrue(any(x.status == "FAIL" and x.target == "page-target"
                            for x in checker.findings))

    def test_imenu_packed_rows_pass(self) -> None:
        f = Fixture(make_layout())
        rows = 0x2000 + (0x12 - 2) * 0x300
        aux = rows + 2 * 44 + 4
        f.page(0x12, [0x3139, 0x315A], magic=0x80001030, events=False,
               aux=aux)
        checker = f.checker()
        info = checker.check_page(0x12, imenu=True)
        self.assertTrue(info["ok"])
        self.assertEqual(info["aux"], info["rows_end"] + 4)


class ReleasePairTests(unittest.TestCase):
    def build(self, mismatch: bool = False) -> Fixture:
        f = Fixture(make_layout())
        quick = f.page(0x10, [0x32BC, 0x32BD, 0x32BE, 0x32BF,
                              0x469E, 0x469F, 0x32C1])
        full = f.page(0x11, [0x2C9F, 0x2CA0, 0x2CA1, 0x2CA2, 0x2D51,
                             0x469E, 0x469F, 0x2CA3, 0x2CA4])
        # Row fields the release check reads: label at +0, icon at +0x14.
        for page, slots in ((quick, (4, 5)), (full, (5, 6))):
            for slot, (label, icon) in zip(slots,
                                           ((0x10006, 0x7020),
                                            (0x10007, 0x7021))):
                row = page["rows"] + slot * f.layout.row_stride
                struct.pack_into("<I", f.img, row + 0x00, label)
                struct.pack_into("<I", f.img, row + 0x14, icon)
        f.tab(0x7000, handler=0x408D9118)
        f.tab(0x7100, handler=0x408D9120)
        f.event(quick, 4, 0x7000)
        f.event(quick, 5, 0x7100)
        f.event(full, 5, 0x7000)
        f.event(full, 6, 0x7000 if mismatch else 0x7100)
        return f

    def test_matching_pair_passes(self) -> None:
        checker = self.build().checker()
        checker.check_release()
        self.assertFalse([x for x in checker.findings if x.status == "FAIL"])

    def test_tab_mismatch_fails(self) -> None:
        checker = self.build(mismatch=True).checker()
        checker.check_release()
        self.assertTrue(any(x.status == "FAIL" and x.target == "event-tabs"
                            for x in checker.findings))


class SetupSentinelTests(unittest.TestCase):
    def build(self, sentinel: bool = True) -> Fixture:
        f = Fixture(make_layout())
        page = f.page(0x1A, [0x3771, 0x5B00])
        f.tab(0x7000, handler=0x3000)
        f.event(page, 0, 0x7000)
        f.event(page, 1, 0x7000)
        if sentinel:
            struct.pack_into("<4Q", f.img, 0x7000 + 0x6C0, *I.SETUP_SENTINEL)
        # The condition-only record the handoff says must survive.
        struct.pack_into("<4Q", f.img, 0x7000 + 0x120, 0x2C8, 0, 0, 0x6C6)
        return f

    def test_sentinel_present_passes(self) -> None:
        checker = self.build().checker()
        checker.check_setup_sentinel()
        self.assertFalse([x for x in checker.findings if x.status == "FAIL"])

    def test_sentinel_missing_fails(self) -> None:
        checker = self.build(sentinel=False).checker()
        checker.check_setup_sentinel()
        self.assertTrue(any(x.status == "FAIL" and x.target == "sentinel"
                            for x in checker.findings))


class CatalogTests(unittest.TestCase):
    def build(self, target: int = 0x1A, bucket: int = 0x1A) -> Fixture:
        f = Fixture(make_layout())
        # The Add Items schema is one 10-byte record in group 0.
        struct.pack_into("<I", f.img, f.layout.map_counts + 0, 1)
        struct.pack_into("<Q", f.img, f.layout.map_pointers + 0, 0x500)
        struct.pack_into("<5H", f.img, 0x500, 0x3771, 0x3772, bucket,
                         target, 1)
        return f

    def test_live_target_passes(self) -> None:
        checker = self.build().checker()
        checker.check_catalog()
        fails = [x for x in checker.findings if x.status == "FAIL"]
        self.assertFalse(fails)
        self.assertTrue(any(x.target == "runtime-id" for x in checker.findings))

    def test_dangling_target_fails(self) -> None:
        checker = self.build(target=0x7FFF).checker()
        checker.check_catalog()
        self.assertTrue(any(x.status == "FAIL" and x.target == "page-target"
                            for x in checker.findings))


class DispatchInterpreterTests(unittest.TestCase):
    def test_movz_cmp_b_and_bcond(self) -> None:
        # movz w16,#0x1000; cmp w1,w16; b.lo 1f; b 2f; 1: b 3f; 2: b 4f
        # Targets outside the blob are returned as the final PC.
        blob = struct.pack(
            "<6I",
            0x52820010,  # movz w16,#0x1000
            0x6B10003F,  # cmp w1,w16
            0x54000043,  # b.lo 1f (+8)
            0x14000003,  # b 2f (+12)
            0x14000002,  # 1: b 2f (+8)
            0x14000001,  # 2: b 2f (+4)
        )
        base = 0x2000
        self.assertEqual(I.simulate_dispatch(blob, base, 0x0800),
                         base + len(blob))
        self.assertEqual(I.simulate_dispatch(blob, base, 0x2000),
                         base + len(blob))


class LayoutTests(unittest.TestCase):
    def test_data_window_offset(self) -> None:
        layout = I.Layout()
        self.assertEqual(layout.file_offset(0x40160000), 0)
        self.assertEqual(layout.file_offset(0x0A02808000), 0x04777000)
        self.assertTrue(layout.mapped(0x40160000))
        self.assertTrue(layout.mapped(0x0A02808000))
        self.assertFalse(layout.mapped(0x3FFFFFFF))


if __name__ == "__main__":
    unittest.main()
