#!/usr/bin/env python3
"""Directed tests for the v2 H/H+ release lane (base 55ad3598).

These tests rebuild the lane from the release-correct v2 EG and prove the row
table, the carrier move, the applied-depth write path, the live parent
summary, the interval gate for carrier 4 in H and H+, and the text stub.  They
do not run QEMU: recorded-file bit depth and cold-boot persistence remain
hardware/QEMU gates.
"""
import binascii
import hashlib
import os
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/firmware"))
sys.path.insert(0, str(ROOT / "tools/firmware/c301_burst"))
sys.path.insert(0, "~/GitHub/zf-fw/projects/firmware-builds/zf-final-merged-20261204/tools/fwq")

import cpu  # noqa: E402
from mega import build as mega  # noqa: E402
from mega import hh_release as R  # noqa: E402
from c301_burst import hh_native as H  # noqa: E402
from c301_burst import hh_depth as D  # noqa: E402
from c301_persist.registry import EGImage  # noqa: E402

BASE = Path(os.environ.get("ZF_HH_RELEASE_BASE", str(R.DEFAULT_INPUT)))
RET = 0xDEAD0000
BINUTILS = os.environ.get("ZF_BINUTILS_PREFIX", "aarch64-elf-")


def _wr(ram, addr, value, size=8):
    for i in range(size):
        ram[addr + i] = (value >> (8 * i)) & 0xFF


def _rd(ram, addr, size):
    return sum(ram.get(addr + i, 0) << (8 * i) for i in range(size))


def _put(im, va, data):
    off = mega.off(va)
    im[off:off + len(data)] = data


def _mov64(rd, value):
    return mega.mov64(rd, value)


def _log_stub(base):
    """Record {x0, x1} pairs at ``base`` with a cursor word at ``base``."""
    words = list(struct.unpack("<II", _mov64(9, base))) + [
             0xF940012A,          # ldr x10,[x9]
             0x8B0A012B,          # add x11,x9,x10
             0xF9008160,          # str x0,[x11,#0x100]
             0xF9008561,          # str x1,[x11,#0x108]
             0x9100414A,          # add x10,x10,#0x10
             0xF900012A,          # str x10,[x9]
             0xD65F03C0]
    return struct.pack("<%dI" % len(words), *words)


def _const_stub(value):
    return _mov64(0, value) + struct.pack("<I", 0xD65F03C0)


def _counter_stub(base):
    words = list(struct.unpack("<II", _mov64(9, base))) + [
             0xB940012A,          # ldr w10,[x9]
             0x1100054A,          # add w10,w10,#1
             0xB900012A,          # str w10,[x9]
             0xD65F03C0]
    return struct.pack("<%dI" % len(words), *words)


def _id_value_stub(table):
    """Return table[w0 & 0xFF] (w0 = DS id)."""
    words = list(struct.unpack("<II", _mov64(9, table))) + [
             0x12001C0A,          # and w10,w0,#0xff
             0x8B0A092B,          # add x11,x9,x10,lsl #2
             0xB9400160,          # ldr w0,[x11]
             0xD65F03C0]
    return struct.pack("<%dI" % len(words), *words)


class HhReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not BASE.is_file():
            raise unittest.SkipTest("release base EG absent")
        cls.base = BASE.read_bytes()
        cls.image, cls.receipt = R.apply(cls.base, BINUTILS)

    # -- identity ---------------------------------------------------------
    def test_base_identity(self):
        self.assertEqual(hashlib.sha256(self.base).hexdigest(), R.INPUT_SHA256)
        self.assertEqual(binascii.crc_hqx(self.base, 0), 0)

    def test_output_identity_and_reproducible(self):
        self.assertEqual(binascii.crc_hqx(self.image, 0), 0)
        self.assertEqual(self.image[-2:],
                         struct.pack(">H", binascii.crc_hqx(self.image[:-2], 0)))
        self.assertEqual(R.apply(self.base, BINUTILS)[0], self.image)
        self.assertEqual(len(self.image), len(self.base))

    def test_release_window_zero_in_base_and_copy_end(self):
        self.assertFalse(any(self.base[mega.off(R.ROWS):mega.off(R.COPY_END)]))
        self.assertEqual(R._decode_mov64(mega.read(self.image, H.COPY_END_SITE, 8)),
                         R.COPY_END)

    # -- rows -------------------------------------------------------------
    def test_parent_row_is_directly_below_raw_recording(self):
        desc = R.PHOTO_DESC
        rows, events, count = struct.unpack("<QQH", mega.read(self.image, desc + 0x10, 18))
        self.assertEqual((rows, events, count), (R.ROWS, R.EVENTS, 50))
        raw = mega.read(self.image, rows + 11 * 44, 44)
        self.assertEqual(struct.unpack_from("<I", raw, 0x18)[0], 0x28AA)
        parent = mega.read(self.image, rows + 12 * 44, 44)
        self.assertEqual(struct.unpack_from("<I", parent, 0x00)[0], 0x6030)
        self.assertEqual(struct.unpack_from("<I", parent, 0x04)[0], 0x6034)
        self.assertEqual(struct.unpack_from("<I", parent, 0x0C)[0], 0)
        self.assertEqual(struct.unpack_from("<I", parent, 0x14)[0], R.PARENT_STATIC_ICON)
        self.assertEqual(struct.unpack_from("<I", parent, 0x18)[0], 0x46A0)
        tab, = struct.unpack("<Q", mega.read(self.image, events + 12 * 8, 8))
        self.assertEqual(tab, H.PARENT_TAB_VA)
        for offset in (0xB8, 0xD8, 0x178):
            self.assertEqual(struct.unpack("<Q", mega.read(self.image, tab + offset, 8))[0],
                             R.DEPTH_PAGE_FIELD)
        # The raw page is stock again.
        self.assertEqual(mega.read(self.image, H.STOCK_DESCRIPTOR + 8, 0x1A),
                         mega.read(self.base, H.STOCK_DESCRIPTOR + 8, 0x1A))
        self.assertEqual(mega.read(self.image, H.PARENT_SUMMARY_SITE, 4),
                         mega.read(self.base, H.PARENT_SUMMARY_SITE, 4))

    def test_depth_row_table_and_no_on_badges(self):
        rows, events, count = struct.unpack(
            "<QQH", mega.read(self.image, H.SUBMENU_DESCRIPTOR + 0x10, 18))
        self.assertEqual((rows, events, count), (R.DEPTH_ROWS, R.DEPTH_EVENTS, 4))
        table = mega.read(self.image, rows, 4 * 44)
        self.assertEqual([struct.unpack_from("<I", table, i * 44)[0] for i in range(4)],
                         [0x6031, 0x6032, 0x6033, R.SYNC_TID])
        self.assertEqual([struct.unpack_from("<I", table, i * 44 + 4)[0] for i in range(4)],
                         [0xFFFF] * 4)
        self.assertEqual([struct.unpack_from("<I", table, i * 44 + 8)[0] for i in range(4)],
                         [0xFFFF] * 4)
        self.assertEqual([struct.unpack_from("<I", table, i * 44 + 0x18)[0] for i in range(4)],
                         [0x46A1, 0x46A2, 0x46A3, R.SYNC_ITEM])
        icons = [struct.unpack_from("<I", table, i * 44 + 0x14)[0] for i in range(4)]
        self.assertEqual(icons, [R.ROW_ICON_BLANK] * 4)
        self.assertFalse(set(icons) & set(R.DONOR_ROW_ICONS))
        events_blob = mega.read(self.image, events, 32)
        self.assertEqual(struct.unpack("<4Q", events_blob), (H.SUB_TAB_VA,) * 4)
        aux = mega.read(self.image, H.SUB_AUX_VA, 5 * 68)
        self.assertEqual([struct.unpack_from("<I", aux, i * 68)[0] for i in range(5)],
                         [0, 0x6030, 0x3A5, 0, 0])
        self.assertNotIn(b"\x35\x60\x00\x00", aux)
        self.assertNotIn(b"\x6a\x0f\x00\x00", aux)

    def test_value_cell_resolves_to_a_blank_stock_asset(self):
        """QEMU: on class 0x80001038 icon 0 draws entry 0 (the hourglass).

        The rows therefore use stock entry 0x1D2: a type-0x100 PNG whose every
        pixel is palette index 0 with tRNS 0 (zero alpha, zero luminance).
        """
        import io
        import numpy as np
        from PIL import Image

        def asset(image, icon):
            entry = mega.read(image, 0x4311B9B0 + icon * 0x18, 0x18)
            kind, _pad, size = struct.unpack_from("<HHI", entry, 0)
            png = struct.unpack_from("<Q", entry, 0x10)[0]
            return kind, mega.read(image, png, size)

        kind, blob = asset(self.image, R.ROW_ICON_BLANK)
        self.assertEqual(kind, 0x0100)
        image = Image.open(io.BytesIO(blob))
        self.assertEqual(image.mode, "L")              # normal 8-bit sampler path
        self.assertEqual(image.size, (36, 36))
        self.assertEqual(int(np.array(image).max()), 0)
        entry = mega.read(self.image, R.ICON_TABLE_VA + R.ROW_ICON_BLANK * 0x18, 0x18)
        self.assertEqual(struct.unpack_from("<Q", entry, 0x10)[0], R.ROW_ICON_PNG_VA)
        self.assertNotEqual(R.ROW_ICON_BLANK, 0)
        self.assertNotEqual(R.ROW_ICON_BLANK, 0xFFFF)
        _kind0, blob0 = asset(self.image, 0)
        self.assertGreater(int(np.array(Image.open(io.BytesIO(blob0)).convert("L")).max()), 0)

    def test_value_cell_is_blank_in_the_composite_lineage(self):
        """The same rows/class in 892e01af get the same blank asset."""
        root = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208"
                    "/video-logfix-r1/merged-r2/zf-final-merged.eg.bin")
        if not root.is_file():
            self.skipTest("892e01af composite root absent")
        import io
        import numpy as np
        from PIL import Image

        root_data = root.read_bytes()
        offsets = mega.differing_offsets(self.base, self.image)
        groups = []
        if offsets:
            start = prev = offsets[0]
            for off in offsets[1:]:
                if off == prev + 1:
                    prev = off
                else:
                    groups.append((start, prev))
                    start = prev = off
            groups.append((start, prev))
        for start, end in groups:
            if root_data[start:end + 1] != self.base[start:end + 1]:
                # Only the CRC tail may differ (the compose delta re-signs it).
                self.assertGreaterEqual(start + 0x40160000, mega.EG_SIZE - 2)
        out = bytearray(root_data)
        for start, end in groups:
            out[start:end + 1] = self.image[start:end + 1]
        desc = 0x0A028BC330
        magic = struct.unpack("<I", mega.read(bytes(out), desc, 4))[0]
        rows = struct.unpack("<Q", mega.read(bytes(out), desc + 0x10, 8))[0]
        count = struct.unpack("<I", mega.read(bytes(out), desc + 0x20, 4))[0] & 0xFFFF
        self.assertEqual((magic, count), (0x80001038, 4))
        self.assertEqual([struct.unpack_from("<I", mega.read(bytes(out), rows + i * 44 + 0x14, 4))[0]
                          for i in range(4)], [R.ROW_ICON_BLANK] * 4)
        # The root still has the stock (palette) entry; the transplanted image
        # has the clean-room grayscale entry from this lane.
        stock_entry = mega.read(root_data, R.ICON_TABLE_VA + R.ROW_ICON_BLANK * 0x18, 0x18)
        self.assertNotEqual(struct.unpack_from("<Q", stock_entry, 0x10)[0], R.ROW_ICON_PNG_VA)
        entry = mega.read(bytes(out), R.ICON_TABLE_VA + R.ROW_ICON_BLANK * 0x18, 0x18)
        kind, _pad, size = struct.unpack_from("<HHI", entry, 0)
        png = struct.unpack_from("<Q", entry, 0x10)[0]
        self.assertEqual((kind, png), (0x0100, R.ROW_ICON_PNG_VA))
        blob = mega.read(bytes(out), png, size)
        image = Image.open(io.BytesIO(blob))
        self.assertEqual(image.mode, "L")
        self.assertEqual(int(np.array(image).max()), 0)

    # -- carrier ----------------------------------------------------------
    def test_carrier_is_dormant_in_the_base(self):
        hits = EGImage(BASE).dsid_constructions(0x0412)
        consumers = [h for h in hits
                     if 0x403F6118 in h["bl_targets"] or 0x403F611C in h["bl_targets"]]
        self.assertEqual(consumers, [])
        self.assertEqual(self.receipt["carrier"]["dsid"], "0x6000412")
        self.assertEqual(self.receipt["carrier"]["rom_default"], 0)
        # The stubs must not touch the stock-owned 0x0600040B slot.
        blob = mega.read(self.image, R.SYNC_CODE, 0x80) + \
            mega.read(self.image, R.PARENT_SUMMARY, 0xD0)
        self.assertNotIn(struct.pack("<I", 0x52808160), blob)   # movz w0,#0x40b
        self.assertNotIn(struct.pack("<I", 0x52808140), blob)   # movz w0,#0x40a

    def test_registry_descriptor(self):
        group = 0x43DDD7C0 + 4 * 0x30
        flags = struct.unpack("<I", mega.read(self.image, group + 0x28, 4))[0]
        self.assertEqual(flags & 1, 1)
        desc_base = struct.unpack("<H", mega.read(self.image, group + 0x18, 2))[0]
        desc = R.DESCRIPTOR_TABLE + (desc_base + 0x12) * 24
        self.assertEqual(struct.unpack("<IIQQ", mega.read(self.image, desc, 24)),
                         (9, 4, R.CARRIER_RAM, 0x43DE71AC))
        self.assertEqual(struct.unpack("<I", mega.read(self.image, 0x43DE71AC, 4))[0], 0)

    # -- applied depth write path ----------------------------------------
    def _run_commit(self, item, compression_calls=True):
        im = bytearray(self.image)
        log, save = 0x8000, 0x9000
        _put(im, 0x403F611C, _log_stub(log))
        _put(im, 0x40FD920C, _counter_stub(save))
        ram = {}
        _wr(ram, log, 0)
        _wr(ram, save, 0, 4)
        _wr(ram, 0x5000, 0x6100, 8)
        _wr(ram, 0x6100 + 0x50, 0x6200, 8)
        _wr(ram, 0x6100 + 0x58, 0, 2)
        _wr(ram, 0x6100 + 0x32, 0, 2)
        _wr(ram, 0x6200 + 0x10, 0x7000, 8)
        _wr(ram, 0x7000 + 0x18, item, 4)
        c = cpu.Cpu(bytes(im), {"x0": 0x5000, "x30": RET, "sp": 0xA0F000000}, ram)
        self.assertEqual(c.run(R.SYNC_CODE, {RET}, max_steps=200, keep_lr=True), RET)
        cursor = _rd(c.ram, log, 8)
        pairs = [(_rd(c.ram, log + 0x100 + i, 8), _rd(c.ram, log + 0x108 + i, 8))
                 for i in range(0, cursor, 0x10)]
        return pairs, _rd(c.ram, save, 4)

    def test_commit_drives_applied_depth_and_saves(self):
        cases = {
            0x46A1: [(0x06000412, 1), (0x06000409, 1)],
            0x46A2: [(0x06000412, 2), (0x06000409, 4)],
            0x46A3: [(0x06000412, 3), (0x06000409, 4)],
            0x46A4: [(0x06000412, 4)],
        }
        for item, expected in cases.items():
            pairs, saves = self._run_commit(item)
            self.assertEqual(pairs, expected, f"item {item:#x}")
            self.assertEqual(saves, 1, f"item {item:#x} must call SNOR_SAVE once")
        pairs, saves = self._run_commit(0x9999)
        self.assertEqual((pairs, saves), ([], 0))

    def test_sync_never_writes_the_stock_compression_slot(self):
        pairs, _ = self._run_commit(R.SYNC_ITEM)
        self.assertEqual([i for cid, i in [(p[0], p[1]) for p in pairs]
                          if cid == R.COMPRESSION_DSID], [])
        self.assertIn((R.CARRIER_DSID, R.SYNC_CARRIER), pairs)
        pairs, _ = self._run_commit(0x46A1)
        self.assertEqual(dict(pairs)[R.COMPRESSION_DSID], R.COMPRESSION_LOSSLESS)
        pairs, _ = self._run_commit(0x46A2)
        self.assertEqual(dict(pairs)[R.COMPRESSION_DSID], R.COMPRESSION_HIGH_EFFICIENCY)

    def test_stock_pipeline_reads_the_same_property(self):
        for site in (0x40856880, 0x408568FC):
            words = struct.unpack("<II", mega.read(self.image, site, 8))
            self.assertEqual(words, (0x52808120, 0x72A0C000))   # w0 = 0x06000409
        self.assertEqual(struct.unpack("<I", mega.read(self.image, 0x40856888, 4))[0],
                         0x94003A70)                                # bl 0x40865248
        self.assertEqual(self.receipt["carrier"]["applied_depth"]["dsid"], "0x6000409")

    # -- live parent summary ---------------------------------------------
    def _run_summary(self, carrier, compression=3, text_ctx=False):
        im = bytearray(self.image)
        log, table, ctx = 0x8000, 0xA000, 0x6300
        _put(im, 0x405E6528, _const_stub(0x77))          # stock summary
        _put(im, 0x403F6118, _id_value_stub(table))      # prop_get by low byte
        _put(im, 0x40514C00, _const_stub(0x6100))        # row_find -> fake row
        _put(im, 0x40400458, _log_stub(log))             # set_value
        ram = {}
        _wr(ram, log, 0)
        _wr(ram, table + 4 * 0x12, carrier, 4)
        _wr(ram, table + 4 * 0x09, compression, 4)
        _wr(ram, 0x6100 + 280, ctx if text_ctx else 0, 8)
        c = cpu.Cpu(bytes(im), {"x0": 0x5000, "x30": RET, "sp": 0xA0F000000}, ram)
        self.assertEqual(c.run(R.PARENT_SUMMARY, {RET}, max_steps=300, keep_lr=True), RET)
        cursor = _rd(c.ram, log, 8)
        pairs = [(_rd(c.ram, log + 0x100 + i, 8), _rd(c.ram, log + 0x108 + i, 8))
                 for i in range(0, cursor, 0x10)]
        self.assertEqual(c.x[0] & 0xFFFFFFFF, 0x77, "stock summary return value")
        return pairs, c.ram

    def test_parent_summary_maps_applied_depth(self):
        expected = {1: 0x0C0A, 2: 0x0C09, 3: 0x0C07}
        for carrier, icon in expected.items():
            pairs, _ = self._run_summary(carrier)
            self.assertEqual(pairs, [(0x6100, icon)], f"carrier {carrier}")
        # Sync mirrors the stock compression property.
        pairs, _ = self._run_summary(4, compression=R.COMPRESSION_LOSSLESS)
        self.assertEqual(pairs, [(0x6100, 0x0C0A)])
        pairs, _ = self._run_summary(4, compression=R.COMPRESSION_HIGH_EFFICIENCY)
        self.assertEqual(pairs, [(0x6100, 0x0C09)])
        # Unknown carriers fail closed to the 14-bit entry.
        for bad in (0, 5, 0xFFFFFFFF):
            pairs, _ = self._run_summary(bad)
            self.assertEqual(pairs, [(0x6100, 0x0C0A)], f"carrier {bad}")

    def test_parent_summary_text_and_nul(self):
        tids = {1: 0x6031, 2: 0x6032, 3: 0x6033, 4: 0x6035}
        for carrier, tid in tids.items():
            _, ram = self._run_summary(carrier, text_ctx=True)
            self.assertEqual(_rd(ram, 0x6300 + 8, 4), tid, f"carrier {carrier}")
            for off in (208, 216):
                lo = _rd(ram, 0x6300 + off, 4)
                hi = _rd(ram, 0x6300 + off + 4, 4)
                self.assertEqual((lo, hi), (tid, tid))
            self.assertEqual(_rd(ram, 0x6300 + 224, 4), 0)

    # -- interval consumer ------------------------------------------------
    def _run_gate(self, carrier, quality, submode, row=0, col=0):
        table = struct.pack("<12I", 128, 144, 71, 89, 106, 121, 71, 89, 100, 152, 66, 120)

        def rw(a, v):
            return {a + i: (v >> (8 * i)) & 0xFF for i in range(4)}

        stock = 0x0A02B71FD0
        ram = {**rw(R.CARRIER_RAM, carrier), **rw(0x0A03E4AB14, quality),
               **rw(0x0A03E5C250, submode), **{stock + i: table[i] for i in range(48)}}
        c = cpu.Cpu(self.image, {"x8": stock + row * 16, "x12": stock, "w3": col,
                                 "x30": RET, "sp": 0xA0F000000}, ram)
        c.run(H.CAVE_VA, {RET}, max_steps=200, keep_lr=True)
        return c.x[19] & 0xFFFFFFFF

    def test_sync_uses_stock_interval_for_h_and_h_plus(self):
        for submode, name in ((D.RELEASE_H, "H"), (D.RELEASE_HP, "H+")):
            for quality in (0, 1, 2, 3):
                for row in (0, 1, 2):
                    for col in (0, 1):
                        self.assertEqual(
                            self._run_gate(4, quality, submode, row, col),
                            self._run_gate(1, quality, submode, row, col),
                            f"Sync must equal 14-bit stock timing ({name}, q{quality})")

    def test_twelve_and_auto_use_the_7152_table_in_h_and_h_plus(self):
        for submode in (D.RELEASE_H, D.RELEASE_HP):
            for carrier in (2, 3):
                self.assertEqual(self._run_gate(carrier, 1, submode, 0, 0), 71)
                self.assertEqual(self._run_gate(carrier, 1, submode, 0, 2), 62)
        # q>1 or submode outside H/H+ keeps stock.
        self.assertEqual(self._run_gate(2, 2, D.RELEASE_H, 0, 0), 128)
        self.assertEqual(self._run_gate(2, 1, 0, 0, 0), 128)

    # -- My Menu ----------------------------------------------------------
    def test_my_menu_enrollment_reason(self):
        """The H/H+ row has no Add Items record and its page is not a bucket."""
        counts = struct.unpack("<6I", mega.read(self.image, 0x42A20D20, 24))
        ptrs = struct.unpack("<6Q", mega.read(self.image, 0x42A20D40, 48))
        recs = []
        for count, ptr in zip(counts, ptrs):
            for index in range(count):
                recs.append(struct.unpack("<5H", mega.read(self.image, ptr + index * 10, 10)))
        self.assertEqual(len(recs), 305)
        ours = {0x46A0, 0x46A1, 0x46A2, 0x46A3, 0x46A4}
        self.assertFalse({rec[0] for rec in recs} & ours)
        buckets = {rec[2] for rec in recs}
        self.assertEqual(len(buckets), 24)
        self.assertNotIn(0x1B, buckets)       # Photo Shooting page
        self.assertNotIn(0x1E3, buckets)      # reused depth page

    # -- text -------------------------------------------------------------
    def test_text_stub_serves_every_language_without_boxes(self):
        expected = {0x6030: "H/H+ RAW depth", 0x6031: "14-bit (stock)",
                    0x6032: "12-bit", 0x6033: "Auto: 12-bit in H/H+/C",
                    0x6035: "Sync with RAW recording",
                    0x6034: "Choose RAW bit depth for H, H+, and C modes."}
        out = 0xA0000000
        for lang in (0, 1, 14, 28):
            for tid, want in expected.items():
                c = cpu.Cpu(self.image, {"x0": lang, "x1": tid, "x2": out, "x3": out + 8,
                                         "x30": RET, "sp": 0xA0F000000}, {})
                self.assertEqual(c.run(H.STUB_VA, {RET}, max_steps=100, keep_lr=True), RET)
                ptr, length = c.rd(out, 8), c.rd(out + 8, 4)
                data = self.image[mega.off(ptr):mega.off(ptr) + length]
                self.assertEqual(data.decode("utf-16le"), want)
                self.assertNotIn(b"\x00\x00", data)
                self.assertEqual(length, len(want.encode("utf-16le")))


if __name__ == "__main__":
    unittest.main()
