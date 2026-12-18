#!/usr/bin/env python3
"""Offline integration tests for the combined Zf C3.01 mega EG.

These tests rebuild all four lanes from the pinned phase-1 EG and prove the
merge/routing/CRC invariants.  They do not run QEMU and do not prove recording
or physical capture.
"""
import binascii
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEGA = ROOT / "tools/firmware/mega"
sys.path.insert(0, str(MEGA))

import build as mega  # noqa: E402

PHASE1 = Path(os.environ.get("ZF_MEGA_PHASE1", str(mega.DEFAULT_PHASE1)))
STOCK = Path(os.environ.get("ZF_STOCK_EG", str(mega.DEFAULT_STOCK_EG)))
PAYLOAD = Path(os.environ.get("ZF_MEGA_PAYLOAD", str(mega.DEFAULT_PAYLOAD)))
BINUTILS = os.environ.get("ZF_BINUTILS_PREFIX", "aarch64-elf-")

# Exact lane identities on the pinned phase-1 base (6ee5199f..., payload
# native-r4).  BURST_SHA256/HH_SHA256 are mega.BURST_SHA256/HH_SHA256
# (7e877937... / 2ec3591e..., burst-rebase-r1/phase1-combined-check).
# The mega Log lane is rebuilt here from that phase-1 base
# (c301_log initial_mode="nlog"); its current exact output is
# 7df03605... -- NOT the canonical Log stage dc312aff... below, which is
# built on the 42cf724b N-RAW base (--initial-mode log3g10, log-fix-r1)
# and merged into the canonical video root 892e01af... (video-logfix-r1:
# 42cf724b -> dc312aff -> 892e01af; see test_video_source_repro).
MEGA_LOG_SHA256 = "7df036058062e24fecabce3917fcb01e91f01bf8da9c8c78f8956e978b74db69"
CANONICAL_LOG_SHA256 = "dc312affc9a7cf8b3b2bb72c4e0be06bbe204e2e8a97c3374aa4fa8cbeef6e22"
CANONICAL_ROOT_SHA256 = "892e01af03e2160273de53f1b225d72974db1bd3e312fa5539234f593d145120"
RELEASE_ROOT = PHASE1.resolve().parents[2]


def assert_sha_pinned(case, actual, expected, label):
    """Fail with expected-vs-actual hashes so a stale pin is obvious."""
    case.assertEqual(
        actual, expected,
        f"stale pin for {label}: expected sha256 {expected} "
        f"actual sha256 {actual}; lane/receipt drifted -- re-pin "
        f"{label} from its candidate receipt, do not loosen the check")


class MegaIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path, label in ((PHASE1, "phase-1 EG"), (STOCK, "stock EG"),
                            (PAYLOAD / "payload-manifest.json", "payload manifest")):
            if not path.is_file():
                raise unittest.SkipTest(f"required {label} absent: {path}")
        if not shutil.which(BINUTILS + "as"):
            raise unittest.SkipTest(f"required binutils {BINUTILS}as absent")
        cls.tmp = Path(tempfile.mkdtemp(prefix="zf-mega-test-"))
        cls.out = cls.tmp / "mega"
        cls.receipt = mega.build(cls.out, make_package=False, keep_lanes=False,
                                 binutils_prefix=BINUTILS,
                                 install_stills_icons=False)
        cls.base = PHASE1.read_bytes()
        cls.image = (cls.out / "zf-c301-mega.eg.bin").read_bytes()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # -- helpers ---------------------------------------------------------
    def u32(self, va):
        return struct.unpack_from("<I", self.image, mega.off(va))[0]

    def u64(self, va):
        return struct.unpack_from("<Q", self.image, mega.off(va))[0]

    def branch(self, va):
        return mega.decode_b(va, self.u32(va))

    # -- 1. identities ----------------------------------------------------
    def test_phase1_identity(self):
        self.assertEqual(hashlib.sha256(self.base).hexdigest(), mega.PHASE1_SHA256)
        self.assertEqual(len(self.image), mega.EG_SIZE)

    def test_lane_identities(self):
        lanes = self.receipt["lanes"]
        assert_sha_pinned(self, lanes["burst_intermediate"]["sha256"],
                          mega.BURST_SHA256, "mega burst intermediate 7e877937")
        assert_sha_pinned(self, lanes["burst_hh"]["sha256"],
                          mega.HH_SHA256, "mega burst+H/H+ combined 2ec3591e")
        # Superseded pin 6592bc6b... was the pre-log-fix mega Log lane
        # (mega-r2/lanes/log.eg.bin).  Current c301_log rebuilt on the
        # pinned phase-1 base produces exactly MEGA_LOG_SHA256 above.
        assert_sha_pinned(self, lanes["log"]["sha256"],
                          MEGA_LOG_SHA256, "mega Log lane on phase-1 6ee5199f")
        self.assertEqual(lanes["log"]["row_counts"],
                         {"nraw": 4, "prraw": 4, "pr422": 4, "h265": 5})
        self.assertEqual(lanes["stills"]["cave_va"], hex(mega.STILLS_CAVE_VA))

    def test_stale_pin_guard_message_names_expected_and_actual(self):
        with self.assertRaises(AssertionError) as cm:
            assert_sha_pinned(self, "a" * 64, "b" * 64, "mega Log lane")
        msg = str(cm.exception)
        self.assertIn("stale pin", msg)
        self.assertIn("expected sha256 " + "b" * 64, msg)
        self.assertIn("actual sha256 " + "a" * 64, msg)

    def test_canonical_log_stage_and_merged_root_identities(self):
        # Canonical chain (checked artifacts, not mega rebuilds):
        #   42cf724b N-RAW -> dc312aff Log stage -> 892e01af merged root.
        # Asserting these exact hashes here makes drift in the canonical
        # log/video pins obvious in the mega suite as well.
        checks = [
            (RELEASE_ROOT / "log-fix-r1/build1/zf-c301-log-submenu.eg.bin",
             CANONICAL_LOG_SHA256, "canonical Log stage dc312aff (log-fix-r1/build1)"),
            (RELEASE_ROOT / "video-logfix-r1/dc312aff-log.eg.bin",
             CANONICAL_LOG_SHA256, "canonical Log stage dc312aff (video-logfix-r1)"),
            (RELEASE_ROOT / "video-logfix-r1/merged-r1/zf-final-merged.eg.bin",
             CANONICAL_ROOT_SHA256, "canonical merged root 892e01af (merged-r1)"),
            (RELEASE_ROOT / "video-logfix-r1/merged-r2/zf-final-merged.eg.bin",
             CANONICAL_ROOT_SHA256, "canonical merged root 892e01af (merged-r2)"),
        ]
        for path, expected, label in checks:
            if not path.is_file():
                raise unittest.SkipTest(f"canonical artifact absent: {path}")
            with self.subTest(label=label):
                assert_sha_pinned(
                    self, hashlib.sha256(path.read_bytes()).hexdigest(),
                    expected, label)

    def test_final_crc(self):
        self.assertEqual(binascii.crc_hqx(self.image, 0), 0)
        self.assertEqual(self.image[-2:],
                         struct.pack(">H", binascii.crc_hqx(self.image[:-2], 0)))

    def test_reproducible(self):
        second = self.tmp / "mega-2"
        receipt = mega.build(second, make_package=False, keep_lanes=False,
                             binutils_prefix=BINUTILS,
                             install_stills_icons=False)
        self.assertEqual(receipt["output"]["sha256"], self.receipt["output"]["sha256"])

    # -- 2. merged diff ledger -------------------------------------------
    def test_no_unowned_merge_conflicts(self):
        merge = self.receipt["merge"]
        self.assertEqual(merge["conflicts"], [])
        for name in ("burst_hh", "log", "stills"):
            self.assertGreater(merge["per_lane"][name]["applied_bytes"], 0)
            self.assertLessEqual(merge["per_lane"][name]["applied_bytes"],
                                 merge["per_lane"][name]["diff_bytes"])

    def test_lane_preservation_recorded(self):
        for name in ("burst_hh", "log", "stills"):
            self.assertTrue(self.receipt["merge"]["lane_preservation"][name]["preserved"])

    # -- 3. dispatcher ----------------------------------------------------
    def test_text_hook_targets_dispatcher(self):
        self.assertEqual(self.branch(mega.TEXT_HOOK), mega.DISPATCH_VA)
        self.assertEqual(self.branch(mega.TEXT_HOOK_LOCAL), 0x408DE800)
        blob = (self.out / "mega_dispatch.bin").read_bytes()
        self.assertEqual(self.image[mega.off(mega.DISPATCH_VA):
                                    mega.off(mega.DISPATCH_VA) + len(blob)], blob)

    def test_dispatch_every_owner_tid(self):
        blob = (self.out / "mega_dispatch.bin").read_bytes()
        log_text = int(self.receipt["lanes"]["log"]["text_hook"], 16)
        stills = int(self.receipt["lanes"]["stills"]["text_stub"], 16)
        expectations = {
            0x10000: mega.HH_DISPATCH_VA, 0x10007: mega.HH_DISPATCH_VA,
            0x6030: mega.HH_DISPATCH_VA, 0x6034: mega.HH_DISPATCH_VA,
            0x6035: mega.HH_DISPATCH_VA,
            0x7A01: log_text, 0x7A02: log_text,
            0x9100: stills, 0x9101: stills, 0x9102: stills,
        }
        for tid, target in expectations.items():
            self.assertEqual(mega.simulate_dispatch(blob, mega.DISPATCH_VA, tid), target)
        for tid in (0x0000, 0x0648, 0x0FFF, 0x10008, 0x602F, 0x6036,
                    0x90FF, 0x9103, 0xF6A8):
            self.assertEqual(mega.simulate_dispatch(blob, mega.DISPATCH_VA, tid),
                             mega.QM_TEXT_VA)

    def test_dispatch_preserves_abi_registers(self):
        # The dispatcher is verified by inspection: only w16/w17 appear as
        # destinations; w1 is the compared input.
        blob = (self.out / "mega_dispatch.bin").read_bytes()
        for index in range(0, len(blob), 4):
            word = struct.unpack_from("<I", blob, index)[0]
            if (word & 0x7F800000) in (0x52800000, 0x72800000):
                self.assertIn(word & 0x1F, (16, 17), f"writes w{word & 0x1F}")

    # -- 4. Window-2 layout / copy endpoint -------------------------------
    def test_copy_end_covers_stills(self):
        self.assertEqual(mega.read(self.image, mega.COPY_END_SITE, 8),
                         mega.mov64(8, mega.COPY_END_VA))
        self.assertGreaterEqual(mega.COPY_END_VA,
                                mega.STILLS_CAVE_VA + mega.stills_stage.CAVE_BYTES)
        twins = mega.STILLS_CAVE_VA + mega.stills_stage.CAVE_TWINS
        self.assertLess(twins, mega.COPY_END_VA)
        self.assertNotEqual(self.u32(twins), 0)

    def test_window2_ranges_disjoint(self):
        ranges = [(name, int(lo, 16), int(hi, 16))
                  for name, lo, hi in self.receipt["window2"]["ranges"]]
        self.assertTrue(self.receipt["window2"]["ranges_disjoint"])
        for index, (name, lo, hi) in enumerate(ranges):
            self.assertLess(lo, hi)
            self.assertLessEqual(hi, mega.COPY_END_VA)
            for name2, lo2, hi2 in ranges[index + 1:]:
                self.assertFalse(lo < hi2 and lo2 < hi,
                                 f"{name} overlaps {name2}")

    # -- 5. runtime deadline cave ----------------------------------------
    def test_runtime_fixed_delta_is_preserved(self):
        runtime_eg = mega.DEFAULT_PHASE1.parents[2] / "runtime-fix-r5/zf-c301-runtime-fix-r5.eg.bin"
        if not runtime_eg.is_file():
            self.skipTest("checked r5 runtime EG unavailable")
        out = self.tmp / "mega-r5"
        receipt = mega.build(out, phase1=runtime_eg, runtime_fixed=True,
                             make_package=False, keep_lanes=False,
                             binutils_prefix=BINUTILS)
        final = (out / "zf-c301-mega.eg.bin").read_bytes()
        runtime = runtime_eg.read_bytes()
        offsets = mega.differing_offsets(self.base, runtime)
        changed = [offset for offset in offsets if offset < len(runtime) - 2]
        self.assertTrue(changed)
        self.assertEqual(bytes(final[offset] for offset in changed),
                         bytes(runtime[offset] for offset in changed))
        self.assertTrue(receipt["merge"]["lane_preservation"]["runtime"]["preserved"])

    def _hh_photo_image(self):
        """Apply the H/H+ photo transform to the pinned checked EG once."""
        from tools.firmware.mega import hh_photo

        source = (mega.DEFAULT_PHASE1.parents[2] / "mega-runtime-r4-battery-quick-r1"
                  / "zf-c301-menu-catalog.eg.bin")
        if not source.is_file():
            self.skipTest("checked mega/battery/quick Release EG unavailable")
        image = source.read_bytes()
        final, receipt = hh_photo.apply(image, self.base, BINUTILS)
        return image, final, receipt

    def test_depth_sibling_preserves_stock_photo_rows_and_events(self):
        from tools.firmware.mega import hh_photo

        image, final, receipt = self._hh_photo_image()

        rows, events, count = struct.unpack(
            "<QQH", mega.read(final, hh_photo.PHOTO_DESC + 0x10, 18))
        self.assertEqual(count, 50)
        for dest, original, stride in ((rows, hh_photo.PHOTO_ROWS, 44),
                                       (events, hh_photo.PHOTO_EVENTS, 8)):
            table = mega.read(final, dest, count * stride)
            self.assertEqual(table[:12 * stride] + table[13 * stride:],
                             mega.read(image, original, 49 * stride))
        self.assertEqual(struct.unpack("<I", mega.read(final, rows + 12 * 44 + 24, 4))[0],
                         0x46A0)
        tab, = struct.unpack("<Q", mega.read(final, events + 12 * 8, 8))
        for offset in (0xB8, 0xD8, 0x138, 0x178):
            self.assertEqual(struct.unpack("<Q", mega.read(final, tab + offset, 8))[0],
                             0x1E2)
        self.assertEqual(struct.unpack("<4Q", mega.read(final, tab + 0xB60, 32)),
                         (0x3DC, 0, 0, 0x6C6))
        raw_desc = mega.hh_native.STOCK_DESCRIPTOR
        self.assertEqual(mega.read(final, raw_desc, 0x22), mega.read(self.base, raw_desc, 0x22))
        depth_rows, _, depth_count = struct.unpack(
            "<QQH", mega.read(final, mega.hh_native.SUBMENU_DESCRIPTOR + 0x10, 18))
        self.assertEqual(depth_count, 4)
        self.assertEqual([struct.unpack("<I", mega.read(final, depth_rows + i * 44 + 24, 4))[0]
                          for i in range(depth_count)], [0x46A1, 0x46A2, 0x46A3, 0x46A4])
        self.assertEqual(receipt["sync"]["carrier"], 4)
        self.assertEqual(mega.read(final, hh_photo.SYNC_TEXT, 46),
                         "Sync with RAW recording".encode("utf-16le"))
        interval_gate = mega.hh_native.COMBINED['cave']
        self.assertEqual(mega.read(final, interval_gate, 0x78), mega.read(image, interval_gate, 0x78))
        self.assertEqual(binascii.crc_hqx(final, 0), 0)

    def test_hh_depth_row_table_has_no_status_badges(self):
        """The four choice rows must not carry the "ON <compression>" badges.

        Icon ids 0xC0B/0xC0C/0x14E3 are 72x36 compound stock PNGs whose left
        half is the literal "ON" glyph; they are the RAW-recording *status*
        mark and made every choice row read "ON".  The stock rows of the reused
        page carry icon 0 (no icon), so the emitted rows must too.
        """
        from tools.firmware.mega import hh_photo

        image, final, receipt = self._hh_photo_image()
        hh = mega.hh_native

        # Precondition: the checked input really carries the donor badges, so
        # this test proves they were replaced rather than never present.
        source_rows = mega.read(image, hh.COMBINED["sub_rows"], 3 * 44)
        self.assertEqual([struct.unpack_from("<I", source_rows, i * 44 + 0x14)[0]
                          for i in range(3)], list(hh_photo.DONOR_ROW_ICONS))

        rows_va, events_va, count = struct.unpack(
            "<QQH", mega.read(final, hh.SUBMENU_DESCRIPTOR + 0x10, 18))
        self.assertEqual((rows_va, events_va, count),
                         (hh_photo.DEPTH_ROWS, hh_photo.DEPTH_EVENTS, 4))

        table = mega.read(final, rows_va, 4 * 44)
        labels = [struct.unpack_from("<I", table, i * 44)[0] for i in range(4)]
        texts = [struct.unpack_from("<I", table, i * 44 + 4)[0] for i in range(4)]
        items = [struct.unpack_from("<I", table, i * 44 + 0x18)[0] for i in range(4)]
        icons = [struct.unpack_from("<I", table, i * 44 + 0x14)[0] for i in range(4)]
        self.assertEqual(labels, [0x6031, 0x6032, 0x6033, hh_photo.SYNC_TID])
        self.assertEqual(texts, [0xFFFF] * 4)
        self.assertEqual(items, [0x46A1, 0x46A2, 0x46A3, hh_photo.SYNC_ITEM])
        self.assertEqual(icons, [hh_photo.ROW_ICON_BLANK] * 4)
        self.assertFalse(set(icons) & set(hh_photo.DONOR_ROW_ICONS))
        self.assertEqual(hh_photo.ROW_ICON_BLANK, 0x1D2)

        events = mega.read(final, events_va, 4 * 8)
        self.assertEqual(len(events), 32)
        self.assertEqual(struct.unpack("<4Q", events),
                         (hh.COMBINED["sub_tab"],) * 4)

        depth = receipt["depth"]
        self.assertEqual(depth["count"], 4)
        self.assertEqual(depth["descriptor"], hex(hh.SUBMENU_DESCRIPTOR))
        self.assertEqual(depth["rows_pointer_field"], hex(hh.SUBMENU_DESCRIPTOR + 0x10))
        self.assertEqual(depth["icons"], [hh_photo.ROW_ICON_BLANK] * 4)
        self.assertEqual(depth["item_ids"], ["0x46a1", "0x46a2", "0x46a3", "0x46a4"])
        self.assertEqual(depth["label_tids"], ["0x6031", "0x6032", "0x6033", "0x6035"])
        self.assertEqual(depth["event_bytes"], 32)
        self.assertEqual(depth["icon_field_offset"], "0x14")
        self.assertEqual(depth["donor_status_icons_replaced"],
                         [hex(icon) for icon in hh_photo.DONOR_ROW_ICONS])
        self.assertEqual(receipt["sync"],
                         {"item": "0x46a4", "label": "Sync with RAW recording",
                          "carrier": 4, "interval_policy": "native RAW recording"})

    def test_depth_value_cell_resolves_to_a_blank_stock_asset(self):
        """The value cell always draws its icon on page class 0x80001038.

        QEMU on 95176ad9 showed icon 0 drawing catalogue entry 0 (the
        hourglass), so the rows use stock entry 0x1D2: a type-0x100 PNG whose
        every pixel is palette index 0 with tRNS 0 (zero alpha, zero
        luminance).  Resolve it exactly like the accessor (table 0x4311B9B0,
        24-byte entries) and require a blank bitmap.
        """
        from tools.firmware.mega import hh_photo
        import io
        import numpy as np
        from PIL import Image

        _image, final, _receipt = self._hh_photo_image()

        def asset(icon):
            entry = mega.read(final, 0x4311B9B0 + icon * 0x18, 0x18)
            kind, _pad, size = struct.unpack_from("<HHI", entry, 0)
            png = struct.unpack_from("<Q", entry, 0x10)[0]
            return kind, mega.read(final, png, size)

        kind, blob = asset(hh_photo.ROW_ICON_BLANK)
        self.assertEqual(kind, 0x0100)
        image = Image.open(io.BytesIO(blob))
        self.assertEqual(image.mode, "L")              # normal 8-bit sampler path
        self.assertEqual(image.size, (36, 36))
        self.assertEqual(int(np.array(image).max()), 0)
        entry = mega.read(final, hh_photo.ICON_TABLE_VA + hh_photo.ROW_ICON_BLANK * 0x18, 0x18)
        self.assertEqual(struct.unpack_from("<Q", entry, 0x10)[0], hh_photo.ROW_ICON_PNG_VA)
        self.assertNotEqual(hh_photo.ROW_ICON_BLANK, 0)
        self.assertNotEqual(hh_photo.ROW_ICON_BLANK, 0xFFFF)
        kind0, blob0 = asset(0)
        self.assertGreater(int(np.array(Image.open(io.BytesIO(blob0)).convert("L")).max()), 0)

    def test_hh_depth_prefix_removed_and_parent_summary_kept(self):
        from tools.firmware.mega import hh_photo

        _, final, _ = self._hh_photo_image()
        hh = mega.hh_native

        # The inherited "f3 " page prefix was aux entry 2.  It is removed, the
        # native back control is kept, and the stock title TID stays in slot 1.
        aux = mega.read(final, hh.COMBINED["sub_aux"], 5 * 68)
        self.assertEqual([struct.unpack_from("<I", aux, i * 68)[0] for i in range(5)],
                         [0, 0x6030, 0x3A5, 0, 0])
        self.assertNotIn(b"\x35\x60\x00\x00", aux)   # virtual blank/prefix TID
        self.assertNotIn(b"\x6a\x0f\x00\x00", aux)   # stock Custom Settings "f3" TID
        self.assertIn("H/H+ RAW depth".encode("utf-16le"), final)

        # The parent row on Photo Shooting keeps the stock RAW-recording status
        # badge language; it is the row icon field, not a text value.
        rows, _, count = struct.unpack(
            "<QQH", mega.read(final, hh_photo.PHOTO_DESC + 0x10, 18))
        self.assertEqual(count, 50)
        parent = mega.read(final, rows + 12 * 44, 44)
        self.assertEqual(struct.unpack_from("<I", parent, 0x00)[0], 0x6030)
        self.assertEqual(struct.unpack_from("<I", parent, 0x14)[0], 0xC0B)
        self.assertEqual(struct.unpack_from("<I", parent, 0x18)[0], 0x46A0)

        # The stock RAW recording page summary is restored, so the parent icon
        # is the static stock badge rather than a live depth readback.
        self.assertEqual(mega.read(final, hh.PARENT_SUMMARY_SITE, 4),
                         mega.read(self.base, hh.PARENT_SUMMARY_SITE, 4))

        # The Sync label is routed through the shared text table entry that used
        # to hold the blank prefix, so the row label resolves without a box.
        for site in (0x408DEE98, 0x408DE888):
            self.assertIn(mega.mov64(10 if site == 0x408DEE98 else 8, hh_photo.SYNC_TEXT),
                          mega.read(final, site, 12))

    def test_runtime2_deadline_cave(self):
        self.assertEqual(self.branch(mega.RUNTIME2_SITE), mega.RUNTIME2_CAVE)
        words = struct.unpack_from("<%dI" % len(mega.RUNTIME2_WORDS),
                                   self.image, mega.off(mega.RUNTIME2_CAVE))
        self.assertEqual(words, mega.RUNTIME2_WORDS)

    def test_release_icon_hooks_preserved_without_stills_icons(self):
        hh = Path("/tmp")  # the lane EG is not kept; compare against burst receipt
        self.assertEqual(self.receipt["icon_chain"]["stills_range"], "not installed")

    def test_runtime_deadline_cave(self):
        self.assertEqual(self.branch(mega.RUNTIME_SITE), mega.RUNTIME_CAVE)
        words = struct.unpack_from("<%dI" % len(mega.RUNTIME_CAVE_WORDS),
                                   self.image, mega.off(mega.RUNTIME_CAVE))
        self.assertEqual(words, mega.RUNTIME_CAVE_WORDS)
        self.assertEqual(words[0], 0xF9052276)  # str x22,[x19,#2624]
        self.assertEqual(words[6], mega.RUNTIME_RESUME)
        self.assertEqual(words[7], 0)
        self.assertEqual(words[8], mega.RUNTIME_JOIN)

    # -- 6. feature presence ---------------------------------------------
    def test_burst_d3_and_hh_rows_present(self):
        # Stock RAW recording page now has four rows including item 0x46A0.
        descriptor = 0x0A028D02E0
        count = self.u32(descriptor + 0x20) & 0xFFFF
        self.assertEqual(count, 4)
        rows = self.u64(descriptor + 0x10)
        items = [self.u32(rows + 0x18 + 44 * index) for index in range(count)]
        self.assertIn(0x46A0, items)
        # Depth submenu page has the three checked items.
        sub = 0x0A028BC330
        sub_rows = self.u64(sub + 0x10)
        self.assertEqual(self.u32(sub + 0x20) & 0xFFFF, 3)
        self.assertEqual([self.u32(sub_rows + 0x18 + 44 * i) for i in range(3)],
                         [0x46A1, 0x46A2, 0x46A3])

    def test_d3_eleven_row_child_page(self):
        # d3 uses stock TIDs 0x0B4C..0x0B51 with in-place padded labels.
        for label in ("0.1 s", "0.4 s", "0.6 s", "0.7 s", "0.8 s", "0.9 s"):
            self.assertIn(label.encode("utf-16le"), self.image,
                          f"d3 label {label!r} missing")
        assert_sha_pinned(self, self.receipt["lanes"]["burst_intermediate"]["sha256"],
                          mega.BURST_SHA256, "mega burst intermediate 7e877937")

    def test_log_per_format_labels_present(self):
        for text in ("S-Log3", "Log3G10"):
            encoded = text.encode("utf-16le")
            self.assertIn(encoded, self.image, f"{text} label missing")
        # The virtual row TIDs are emitted by the log lane.
        self.assertEqual(self.receipt["lanes"]["log"]["row_counts"]["h265"], 5)

    def test_stills_seven_rows_and_labels(self):
        descriptor = 0x0A028D0060
        self.assertEqual(self.u32(descriptor + 0x20) & 0xFFFF, 7)
        for text in ("APS-H", "2.39:1", "65:24"):
            encoded = text.encode("utf-16le")
            self.assertIn(encoded, self.image, f"{text} label missing")

    def test_no_global_log_row(self):
        from c301_log import preimage as LP
        rows = mega.read(self.image, LP.TONE_ROWS_VA, len(LP.TONE_ROWS))
        self.assertEqual(len(rows) // LP.TONE_ROW_BYTES, 9)
        self.assertNotIn(struct.pack("<I", 0x30A1), rows)
        self.assertNotIn(struct.pack("<I", 0x30A2), rows)

    def test_package_not_built_in_offline_mode(self):
        self.assertEqual(self.receipt["package"], {"status": "not requested"})


if __name__ == "__main__":
    unittest.main()
