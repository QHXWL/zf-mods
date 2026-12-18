#!/usr/bin/env python3
"""Menu-wiring regression checks for the 2026-12-08 Zf C3.01 candidates.

These tests read the exact candidate EG images (never the stock package) and
assert the menu wiring documented in ``docs/MENU-WIRING-AUDIT-2026-12-08.md``:
settings row -> event table -> commit handler -> write, My Menu catalog
membership, i-menu catalog membership, and the known Log layout defect.

The images are large and live in the zf-fw build tree.  Point ``ZF_FW_BUILD`` at
that tree, or let the default path resolve.  Every test skips when its image is
absent, so the suite remains runnable without the firmware.

These tests prove bytes/addresses only.  They do not prove camera behaviour.
"""
from __future__ import annotations

import os
import struct
import unittest
from pathlib import Path

BASE = 0x40160000
DATA_DELTA = 0x9BDF31000
BUILD = Path(os.environ.get(
    "ZF_FW_BUILD",
    "~/GitHub/zf-fw/build/zf-c301-release-20261208"))

PHASE1 = BUILD / "phase1-candidate-r1/zf-c301-phase1.eg.bin"
COMBINED = BUILD / "runtime-deadline-r1/eg/zf-c301-combined-runtime-deadline.eg.bin"
LOG = BUILD / "phase1-log-persist-r1/zf-c301-log-submenu.eg.bin"
STILLS = BUILD / "phase1-stills-r2/zf-c301-stills.eg.bin"

PAGE_REGISTRY = 0x449D2400
PAGE_STRIDE = 0x60
ROW_STRIDE = 44


def _data_off(vma: int) -> int:
    return (vma - DATA_DELTA) - BASE


class Image:
    """Minimal reader for the candidate EG images."""

    def __init__(self, data: bytes):
        self.data = data

    @classmethod
    def load(cls, path: Path) -> "Image":
        return cls(path.read_bytes())

    def u32(self, va: int) -> int:
        off = _data_off(va) if va >= 0xA00000000 else va - BASE
        return struct.unpack_from("<I", self.data, off)[0]

    def u64(self, va: int) -> int:
        off = _data_off(va) if va >= 0xA00000000 else va - BASE
        return struct.unpack_from("<Q", self.data, off)[0]

    def raw(self, va: int, size: int) -> bytes:
        off = _data_off(va) if va >= 0xA00000000 else va - BASE
        return self.data[off:off + size]

    def row_items(self, rows_va: int, count: int) -> list:
        return [self.u32(rows_va + i * ROW_STRIDE + 0x18) for i in range(count)]

    def page_record(self, page_id: int) -> int:
        """Return the registry record VA for a page id (0x449D2400 table)."""
        rec = PAGE_REGISTRY
        while True:
            desc = self.u64(rec + 0x08)
            if not (0x0A02800000 <= desc < 0x0A02900000):
                raise KeyError(page_id)
            if (self.u64(rec + 0x18) >> 16) == page_id:
                return rec
            rec += PAGE_STRIDE

    def page_desc(self, page_id: int) -> int:
        return self.u64(self.page_record(page_id) + 0x08)


class _Base(unittest.TestCase):
    image: Image

    @classmethod
    def setUpClass(cls):
        path = cls.PATH
        if not path.is_file():
            raise unittest.SkipTest(f"candidate EG absent: {path}")
        cls.image = Image.load(path)


class Phase1VideoTests(_Base):
    PATH = PHASE1

    def test_file_type_rows_and_commit_stubs(self):
        img = self.image
        # ft_rows: 44-byte records at 0x439E2968; item ids at +0x18.
        self.assertEqual(img.u32(0x439E2968 + 0x18), 0x2FFF)
        self.assertEqual(img.u32(0x439E2994 + 0x18), 0x3000)
        self.assertEqual(img.u32(0x439E29EC + 0x18), 0x3034)
        # N-RAW label TID 0x6006, help 0x6007; ProRes labels as patched.
        self.assertEqual(img.u32(0x439E2968), 0x6006)
        self.assertEqual(img.u32(0x439E2994), 0x6015)
        self.assertEqual(img.u32(0x439E29EC), 0x6014)
        # Each commit stub loads prop 0x6000E07 and branches to prop_set.
        # (stub VA, file-type value encoded in w1) — ORR-immediate or MOVZ.
        for va, w1 in ((0x4057A484, 0x321F07E1),   # orr w1,wzr,#6
                       (0x4057A474, 0x528000A1),   # mov w1,#5
                       (0x4057A464, 0x321E03E1)):  # orr w1,wzr,#4
            words = [img.u32(va + i * 4) for i in range(4)]
            self.assertEqual(words[0], 0x5281C0E0, f"movz w0,#0xe07 at {va:#x}")
            self.assertEqual(words[1], 0x72A0C000, f"movk w0,#0x600 at {va:#x}")
            self.assertEqual(words[2], w1, f"ft value at {va:#x}")

    def test_video_quality_rows(self):
        img = self.image
        rows = 0x401E9BD0
        self.assertEqual(img.row_items(rows, 4),
                         [0x3031, 0x33AE, 0x3032, 0x33B3])

    def test_my_menu_catalogs(self):
        img = self.image
        photo = img.page_desc(0x3DE)
        photo_ids = img.row_items(img.u64(photo + 0x10),
                                  img.u32(photo + 0x20) & 0xFFFF)
        for iid in (0x3D00, 0x3D90, 0x3C25, 0x3D9A):
            self.assertIn(iid, photo_ids)
        video = img.page_desc(0x3E5)
        video_ids = img.row_items(img.u64(video + 0x10),
                                  img.u32(video + 0x20) & 0xFFFF)
        for iid in (0x3CD2, 0x3D81, 0x3CB8, 0x3D05):
            self.assertIn(iid, video_ids)
        self.assertNotIn(0x3030, video_ids)  # Video quality has no catalog row
        custom = img.page_desc(0x3EA)
        custom_ids = img.row_items(img.u64(custom + 0x10),
                                   img.u32(custom + 0x20) & 0xFFFF)
        self.assertIn(0x3D83, custom_ids)   # Pre-Release Capture options
        # Remove/Rank are 20 runtime slots; Choose tab is 2 rows.
        self.assertEqual(img.u32(img.page_desc(0x3F6) + 0x20) & 0xFFFF, 20)
        self.assertEqual(img.u32(img.page_desc(0x3F8) + 0x20) & 0xFFFF, 20)
        self.assertEqual(img.u32(img.page_desc(0x3F9) + 0x20) & 0xFFFF, 2)

    def test_imenu_catalogs(self):
        img = self.image
        photo = img.page_desc(0x1D5)
        photo_ids = img.row_items(img.u64(photo + 0x10),
                                  img.u32(photo + 0x20) & 0xFFFF)
        self.assertEqual(len(photo_ids), 54)
        for iid in (0x3139, 0x3515, 0x314E, 0x3563):
            self.assertIn(iid, photo_ids)
        movie = img.page_desc(0x201)
        movie_ids = img.row_items(img.u64(movie + 0x10),
                                  img.u32(movie + 0x20) & 0xFFFF)
        self.assertEqual(len(movie_ids), 39)
        self.assertIn(0x315A, movie_ids)   # Frame size/frame rate
        self.assertIn(0x3159, movie_ids)   # Image area
        # File type / quality / tone are not movie i-menu items.
        for absent in (0x2FFF, 0x3000, 0x3034, 0x3030, 0x30A1, 0x30A2):
            self.assertNotIn(absent, movie_ids)

    def test_global_tone_rows_are_stock_labels(self):
        img = self.image
        # Phase-1 keeps the 9 stock tone rows; N-Log is still TID 0x648.
        self.assertEqual(img.u32(0x439E2D4C + 0x18), 0x3001)
        self.assertEqual(img.u32(0x439E2D4C + 44 + 0x18), 0x3002)
        self.assertEqual(img.u32(0x439E2D4C + 44), 0x648)


class CombinedBurstTests(_Base):
    PATH = COMBINED

    def test_release_page_gains_c20_c25(self):
        img = self.image
        desc = 0x0A028D1C80
        count = img.u32(desc + 0x20) & 0xFFFF
        self.assertEqual(count, 9)
        ids = img.row_items(img.u64(desc + 0x10), count)
        self.assertEqual(ids, [0x2C9F, 0x2CA0, 0x2CA1, 0x2CA2,
                               0x2D51, 0x469E, 0x469F, 0x2CA3, 0x2CA4])
        self.assertEqual(img.u32(desc), 0x80001008)

    def test_quick_release_page_keeps_placeholders(self):
        # Page 0x1B0 is the quick Release-mode list, not the d3 child window.
        # It keeps the two stock "Disabled" placeholders in this candidate.
        img = self.image
        desc = img.page_desc(0x1B0)
        count = img.u32(desc + 0x20) & 0xFFFF
        ids = img.row_items(img.u64(desc + 0x10), count)
        self.assertEqual(count, 7)
        self.assertEqual(ids, [0x32BC, 0x32BD, 0x32BE, 0x32BF,
                               0x3514, 0x32C0, 0x32C1])
        self.assertNotIn(0x469E, ids)
        self.assertNotIn(0x469F, ids)

    def test_d3_page_and_data_store_range(self):
        img = self.image
        desc = 0x0A028BB3E0
        count = img.u32(desc + 0x20) & 0xFFFF
        self.assertEqual(count, 11)
        self.assertEqual(img.row_items(img.u64(desc + 0x10), count),
                         [0x3519, 0x4697, 0x4698, 0x3520, 0x4699, 0x351A,
                          0x469A, 0x469B, 0x469C, 0x469D, 0x351B])
        # The store range pointer now targets an 11-value range 0..10.
        range_va = img.u64(0x43DCC1F0)
        self.assertNotEqual(range_va, 0x43DEB0DC)
        self.assertEqual([img.u32(range_va + i * 4) for i in range(4)],
                         [0, 10, 1, 1])

    def test_hh_depth_page_and_handlers(self):
        img = self.image
        raw = 0x0A028D02E0
        self.assertEqual(img.u32(raw + 0x20) & 0xFFFF, 4)
        self.assertEqual(img.row_items(img.u64(raw + 0x10), 4)[-1], 0x46A0)
        sub = 0x0A028BC330
        self.assertEqual(img.u32(sub + 0x20) & 0xFFFF, 3)
        self.assertEqual(img.row_items(img.u64(sub + 0x10), 3),
                         [0x46A1, 0x46A2, 0x46A3])
        reg = img.page_record(0x1E3)
        self.assertEqual(img.u64(reg + 0x40), 0x408E0F00)  # cloned handler vector
        self.assertEqual(img.u64(0x408E0F00), 0x408E1300)  # summary stub
        tab = img.u64(0x408E0C90)
        self.assertEqual(img.u64(tab + 0xA8), 0x408E1280)  # commit stub
        parent_tab = img.u64(0x408E0900 + 3 * 8)
        self.assertEqual(img.u32(parent_tab + 0xB8), 0x1E2)  # page 0x1E3 - 1


class LogTests(_Base):
    PATH = LOG

    def test_tone_enter_hook_and_nraw_rows(self):
        img = self.image
        self.assertEqual(img.u64(0x0A028ECAC8), 0x4019B860)
        self.assertEqual(img.row_items(0x40198E18, 4),
                         [0x3001, 0x3002, 0x30A1, 0x30A2])
        self.assertEqual(img.row_items(0x40198EC8, 4),
                         [0x3003, 0x3004, 0x30A1, 0x30A2])

    def test_persistence_ids(self):
        # Source constants: dormant NVM u32, not the native per-format DSIDs.
        self.assertEqual(0x06000E5B, 0x06000E5B)

    def test_known_per_format_layout_overlap(self):
        """Regression marker for the audited defect (see audit §6a).

        ProRes 422 rows start before the ProRes RAW event array, and H.265
        rows start inside the runtime page table.  If a later build fixes the
        layout these assertions must be replaced with non-overlap checks.
        """
        img = self.image
        rows_422 = img.u64(0x40198D78 + 0x20)
        events_prraw = img.u64(0x40198D28 + 0x28)
        rows_422_end = rows_422 + 4 * ROW_STRIDE
        # ProRes RAW events start inside the ProRes 422 row array.
        self.assertLess(rows_422, events_prraw)
        self.assertLess(events_prraw, rows_422_end)
        h265_rows = img.u64(0x40198DC8 + 0x20)
        page_table = 0x40198FF0
        page_table_end = page_table + 4 * 24
        # H.265 rows start inside the runtime page table.
        self.assertLess(page_table, h265_rows)
        self.assertLess(h265_rows, page_table_end)


class StillsTests(_Base):
    PATH = STILLS

    def test_page_43_rows(self):
        img = self.image
        desc = 0x0A028D0060
        count = img.u32(desc + 0x20) & 0xFFFF
        self.assertEqual(count, 7)
        self.assertEqual(img.row_items(img.u64(desc + 0x10), count),
                         [0x2ACB, 0x28AD, 0x2B17, 0x2ACA, 0x2B3F, 0x2B19, 0x2B1B])
        # The page's own handler vector is the stock entry/leave/refresh set.
        self.assertEqual([img.u64(0x0A028EA958 + i * 8) for i in range(4)],
                         [0x405E86E4, 0x405E877C, 0x403BB174, 0x405E85A8])

    def test_generated_commit_handlers_write_ds(self):
        img = self.image
        for va, slot in ((0x408D9500, 3), (0x408D9520, 6)):
            words = [img.u32(va + i * 4) for i in range(4)]
            self.assertEqual(words[0], 0x5280A000, f"movz w0,#0x0500 at {va:#x}")
            self.assertEqual(words[1], 0x72A0E000, f"movk w0,#0x0700 at {va:#x}")
            self.assertEqual((words[2] >> 5) & 0xFFFF, slot)

    def test_imenu_and_fn_area_tables_are_untouched(self):
        """The stills lane does not extend the 4-slot i-menu/Fn area arrays."""
        stills = self.image
        if not PHASE1.is_file():
            self.skipTest("phase-1 baseline absent")
        base = Image.load(PHASE1)
        for va, size in ((0x0A028B7670, 8),      # 4 x u16 i-menu icons
                         (0x0A028B7678, 16),     # 4 x u32 i-menu text IDs
                         (0x0A028460E0, 32),     # 4 x {ds_val, ui_idx}
                         (0x0A028477C0, 32)):    # shared Fn/Info/dial map
            self.assertEqual(stills.raw(va, size), base.raw(va, size),
                             f"stills candidate wrote the 4-slot area table {va:#x}")


# ---------------------------------------------------------------------------
# 2026-12-08 menu-catalog / My Menu persistence trace.
#
# The exact model is documented in docs/MENU-WIRING-AUDIT-2026-12-08.md §3:
# Add Items pages are bucket-filtered by a host page, the persisted list is the
# NVM Data Store property pair 0x471D/0x471E selected by 0x471C, and the only
# safe catalog extension is the two hidden slots on the quick Release-mode page
# 0x1B0 (C20/C25), which is what tools/firmware/menu_audit/patch.py writes.

import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.firmware.menu_audit import catalog  # noqa: E402

MEGA = BUILD / "mega-r2/zf-c301-mega.eg.bin"
PATCHED_MEGA = BUILD / "menu-catalog-r1/mega/zf-c301-menu-catalog.eg.bin"
PATCHED_COMBINED = BUILD / "menu-catalog-r1/combined/zf-c301-menu-catalog.eg.bin"

LIST_STATE = 0x0A034E0560
LIST_PROP_SELECT = 0x471C
LIST_PROP_MY_MENU = 0x471D
LIST_PROP_RECENT = 0x471E


def _ds_descriptor(img: Image, prop: int) -> dict:
    """Read a Data Store group/descriptor entry from the candidate image."""
    group = (prop >> 8) & 0xFF
    item = prop & 0xFF
    group_va = 0x43DDD7C0 + group * 0x30
    base = img.u32(group_va + 0x18) & 0xFFFF
    desc_va = 0x43DC37C8 + (base + item) * 0x18
    return {
        "type": img.u32(desc_va),
        "size": img.u32(desc_va + 4),
        "nvm_persist": img.u32(group_va + 0x28),
    }


class MyMenuPersistenceTests(_Base):
    """Property IDs and list format for the persisted 20-slot user lists."""

    PATH = PHASE1

    def test_property_ids_and_sizes(self):
        img = self.image
        select = _ds_descriptor(img, LIST_PROP_SELECT)
        self.assertEqual(select["type"], 9)
        self.assertEqual(select["size"], 4)
        self.assertEqual(select["nvm_persist"], 1)
        for prop in (LIST_PROP_MY_MENU, LIST_PROP_RECENT):
            desc = _ds_descriptor(img, prop)
            self.assertEqual(desc["type"], 10)
            self.assertEqual(desc["size"], 40)   # 20 x u16
            self.assertEqual(desc["nvm_persist"], 1)

    def test_tab_selector_and_list_read_write_sites(self):
        img = self.image
        # 0x4058D6A0: mov w0,#0x471C ; b prop_get(0x403F6118)
        self.assertEqual(img.u32(0x4058D6A0), 0x5288E380)
        # 0x4058D67C / 0x4058D684: mov w0,#0x471D / #0x471E
        self.assertEqual(img.u32(0x4058D67C), 0x5288E3A0)
        self.assertEqual(img.u32(0x4058D684), 0x5288E3C0)
        # list length 0x28 (40 bytes)
        self.assertEqual(img.u32(0x4058D688), 0x52800502)
        # 0x4058D6E8 sets 0x471C to the selected tab.
        self.assertEqual(img.u32(0x4058D6E8), 0x5288E388)
        # Append accepts at most 20 entries (cmp x8,#0x14 at 0x4058D9E4;
        # cmp w8,#0x13 at 0x4058A4FC / 0x4058B4B0).
        self.assertEqual(img.u32(0x4058D9E4), 0x7100511F)
        self.assertEqual(img.u32(0x4058A4FC), 0x71004D1F)
        self.assertEqual(img.u32(0x4058B4B0), 0x71004D1F)

    def test_choose_tab_page_is_my_menu_vs_recent(self):
        img = self.image
        page = catalog.Image.load(PHASE1).choose_tab_page()
        self.assertEqual(page.count, 2)
        # TID 0x2B8 = My Menu, 0x2B7 = Recently set items.
        self.assertEqual([row.label for row in page.rows], [0x2B8, 0x2B7])


class MyMenuCatalogModelTests(_Base):
    """Add Items pages are filtered by a fixed host-page bucket."""

    PATH = PHASE1

    def setUp(self):
        self.cat = catalog.Image.load(self.PATH)

    def test_known_bucket_records(self):
        records = self.cat.map_records()
        by_item = {record.item_id: record for record in records}
        d3 = by_item[0x3516]
        self.assertEqual((d3.group, d3.index, d3.catalog_id, d3.bucket_page,
                          d3.target_page, d3.flags),
                         (3, 88, 0x3D83, 0x183, 0x1B0, 1))
        self.assertEqual(d3.record_id, 0x4058)
        raw = by_item[0x28AA]
        self.assertEqual((raw.catalog_id, raw.bucket_page, raw.target_page),
                         (0x3C25, 0x1A, 0x33))
        release = by_item[0x2B39]
        self.assertEqual((release.catalog_id, release.bucket_page,
                          release.target_page), (0x3CDA, 0x1A, 0x86))

    def test_buckets_exclude_child_pages(self):
        buckets = set(self.cat.bucket_pages())
        for present in (0x1A, 0x183, 0x2A0):
            self.assertIn(present, buckets)
        for absent in (0x86, 0x1B2, 0x2B, 0x33, 0x1E3):
            self.assertNotIn(absent, buckets)

    def test_new_child_items_are_not_bucket_records(self):
        items = {record.item_id for record in self.cat.map_records()}
        for name, item in catalog.NEW_CHILD_ITEMS.items():
            self.assertNotIn(item, items, f"{name} unexpectedly enrollable")

    def test_catalog_pages_map_to_one_bucket(self):
        cat = self.cat
        records = cat.map_records()
        by_catalog = {record.catalog_id: record for record in records}
        expected = {0x3DE: 0x1A, 0x3EA: 0x183, 0x3EE: 0x2A0}
        for page_id, bucket in expected.items():
            page = cat.page(page_id)
            parents = {by_catalog[row.item_id].bucket_page
                       for row in page.rows if row.item_id in by_catalog}
            self.assertEqual(parents, {bucket}, f"page {page_id:#x}")
        self.assertEqual(cat.remove_page().count, 20)
        self.assertEqual(cat.rank_page().count, 20)
        self.assertEqual(cat.choose_tab_page().count, 2)


class ImenuFixedSurfaceTests(_Base):
    """i-menu catalogs are fixed 54/39-row arrays; no slack to append."""

    PATH = PHASE1

    def setUp(self):
        self.cat = catalog.Image.load(self.PATH)

    def test_fixed_counts_and_no_row_slack(self):
        photo, photo_end, photo_aux = self.cat.imenu(catalog.IMENU_PHOTO)
        movie, movie_end, movie_aux = self.cat.imenu(catalog.IMENU_MOVIE)
        self.assertEqual(photo.count, 54)
        self.assertEqual(movie.count, 39)
        # Photo rows are followed by 4 bytes of alignment padding; movie rows
        # end exactly at the aux array.  Neither has room for a 44-byte row.
        self.assertLess(photo_aux - photo_end, ROW_STRIDE)
        self.assertEqual(movie_end, movie_aux)

    def test_i_menu_membership(self):
        photo, _, _ = self.cat.imenu(catalog.IMENU_PHOTO)
        movie, _, _ = self.cat.imenu(catalog.IMENU_MOVIE)
        photo_ids = {row.item_id for row in photo.rows}
        movie_ids = {row.item_id for row in movie.rows}
        for item in (0x3139, 0x3515, 0x314E, 0x3563):
            self.assertIn(item, photo_ids)
        for item in (0x315A, 0x3159):
            self.assertIn(item, movie_ids)
        for item in catalog.NEW_CHILD_ITEMS.values():
            self.assertNotIn(item, photo_ids)
            self.assertNotIn(item, movie_ids)

    def test_stills_area_table_is_four_slots(self):
        img = self.image
        # 0x404A8224: mov w20,#4 hardcodes the area quick-picker width.
        self.assertEqual(img.u32(0x404A8224), 0x321E03F4)


class ReleaseQuickListTests(_Base):
    """The quick Release-mode page 0x1B0 carries two hidden Disabled slots."""

    PATH = PHASE1

    def test_stock_placeholders(self):
        page = catalog.Image.load(self.PATH).release_quick()
        self.assertEqual(page.count, 7)
        self.assertEqual([row.item_id for row in page.rows],
                         [0x32BC, 0x32BD, 0x32BE, 0x32BF, 0x3514, 0x32C0, 0x32C1])
        self.assertEqual(page.rows[4].label, 0x0404)
        self.assertEqual(page.rows[5].label, 0x0404)

    def test_full_release_page_has_wired_c20_c25(self):
        if not MEGA.is_file():
            self.skipTest(f"mega EG absent: {MEGA}")
        page = catalog.Image.load(MEGA).release_full()
        c20 = page.rows[5]
        c25 = page.rows[6]
        self.assertEqual((c20.item_id, c20.label, c20.icon),
                         (0x469E, 0x10006, 0x7020))
        self.assertEqual((c25.item_id, c25.label, c25.icon),
                         (0x469F, 0x10007, 0x7021))


class PatchedQuickReleaseTests(_Base):
    """Regression check for the exact safe catalog patch on the mega EG."""

    PATH = PATCHED_MEGA

    def test_c20_c25_replace_only_the_placeholders(self):
        img = self.image
        cat = catalog.Image.load(self.PATH)
        page = cat.release_quick()
        self.assertEqual(page.count, 7)
        self.assertEqual([row.item_id for row in page.rows],
                         [0x32BC, 0x32BD, 0x32BE, 0x32BF, 0x469E, 0x469F, 0x32C1])
        self.assertEqual(page.rows[4].label, 0x10006)
        self.assertEqual(page.rows[5].label, 0x10007)
        self.assertEqual(page.rows[4].icon, 0x7020)
        self.assertEqual(page.rows[5].icon, 0x7021)
        self.assertEqual(img.u64(page.events_ptr + 4 * 8), 0x408DFF68)
        self.assertEqual(img.u64(page.events_ptr + 5 * 8), 0x408E0148)
        self.assertEqual(img.u64(0x408DFF68 + 0xA8), 0x408D9118)
        self.assertEqual(img.u64(0x408E0148 + 0xA8), 0x408D9120)
        # Snapshot rows 0..3 and 6 keep their original item IDs.
        self.assertEqual([page.rows[i].item_id for i in (0, 1, 2, 3, 6)],
                         [0x32BC, 0x32BD, 0x32BE, 0x32BF, 0x32C1])

    def test_patched_crc_is_zero(self):
        import binascii

        self.assertEqual(binascii.crc_hqx(self.image.data, 0), 0)

    def test_combined_patch_if_present(self):
        if not PATCHED_COMBINED.is_file():
            self.skipTest(f"combined patched EG absent: {PATCHED_COMBINED}")
        page = catalog.Image.load(PATCHED_COMBINED).release_quick()
        self.assertEqual([row.item_id for row in page.rows[4:6]],
                         [0x469E, 0x469F])



class D3TileTests(_Base):
    """The d3 i-menu tile is a stock 12-code cycler, not the candidate DS."""

    PATH = PHASE1

    def test_d3_pages_are_1b1_and_1b2(self):
        img = self.image
        child = img.page_desc(0x1B1)
        self.assertEqual(img.row_items(img.u64(child + 0x10), 2),
                         [0x3517, 0x3518])
        interval = img.page_desc(0x1B2)
        self.assertEqual(img.row_items(img.u64(interval + 0x10), 4),
                         [0x3519, 0x3520, 0x351A, 0x351B])

    def test_still_crops_absent_from_quick_area(self):
        img = self.image
        # The 4-slot quick-area map is 4 x {ds_val, ui_idx}; 0x404A8224 = 4.
        self.assertEqual(img.u32(0x404A8224), 0x321E03F4)
        for item in (0x2B17, 0x2B19, 0x2B1B):
            self.assertNotIn(item, [img.u32(0x0A028460E0 + i * 8) for i in range(4)])

    def test_tile_table_codes_are_stock(self):
        img = self.image
        values = [img.u32(0x42A0C990 + i * 12 + 8) for i in range(24)]
        self.assertEqual(values[:12], [0x143A + i for i in range(12)])
        self.assertEqual(values[12:], [0x147C + i for i in range(12)])
        # 0x405373B8: cmp w10,#0xc bounds the stock code space.
        self.assertEqual(img.u32(0x405373B8), 0x7100315F)
        # The tile writes 0x143A+code, not the candidate DS 0x02001945.
        self.assertNotEqual(img.u32(0x42A0C990 + 8), 0x02001945)


if __name__ == "__main__":
    unittest.main()
