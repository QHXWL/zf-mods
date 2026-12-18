"""Host checks for the C3.01 R3D menu candidate and staged recording contract."""
from __future__ import annotations

import binascii
import hashlib
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firmware"))

from c301_r3d import badge, build, model, preimage as P, verify  # noqa: E402

DEFAULT_BASE = (ROOT.parent / "zf-fw/build/zf-c301-release-20261208"
                / "phase1-video-r2/merged/zf-final-merged.eg.bin")
BASE = Path(os.environ.get("C301_R3D_BASE_EG", DEFAULT_BASE))
ZR_EG = Path(os.environ.get(
    "C301_R3D_ZR_EG",
    ROOT.parent / "zf-fw/projects/legacy-builds/analysis/zr200/eg2210_0200i0.b"))
FWQ = ROOT.parent / "zf-fw/projects/firmware-builds/zf-final-merged-20261204/tools/fwq"
RELEASE_ROOT = ROOT.parent / "zf-fw/build/zf-c301-release-20261208"
# Current donor/ft16 candidate (r3d-donor-ft16-r1 + -rebuild, identical):
# built by _Built below via build.assemble_reference(..., donors) and
# build.build_image(...); the rebuilt bytes must reproduce this pin and
# the on-disk receipt eg_sha256 byte-for-byte.
PINNED_CANDIDATE_SHA256 = "39cbee1ee92d3107a9e002edf3dbf3c58c5737138ea183e20b258e80e07cd45b"
PINNED_CANDIDATE_EG = RELEASE_ROOT / "r3d-donor-ft16-r1/zf-c301-r3d-donor-ft16.eg.bin"
PINNED_CANDIDATE_RECEIPT = RELEASE_ROOT / "r3d-donor-ft16-r1/build.receipt.json"


def assert_sha_pinned(case, actual, expected, label):
    """Fail with expected-vs-actual hashes so a stale pin is obvious."""
    case.assertEqual(
        actual, expected,
        f"stale pin for {label}: expected sha256 {expected} "
        f"actual sha256 {actual}; artifact/receipt drifted -- "
        f"re-pin {label} from its candidate receipt, do not loosen the check")


def load_cpu():
    """Import the checked host CPU interpreter, or skip the calling test."""
    if not (FWQ / "cpu.py").is_file():
        raise unittest.SkipTest("fwq CPU interpreter unavailable")
    if str(FWQ) not in sys.path:
        sys.path.insert(0, str(FWQ))
    try:
        from cpu import Cpu
    except ModuleNotFoundError as error:
        if error.name != "capstone":
            raise
        raise unittest.SkipTest("fwq requires Capstone")
    return Cpu


class ContractTests(unittest.TestCase):
    def test_distinct_recorder_format(self):
        nev, r3d = model.ROUTES[6], model.ROUTES[7]
        self.assertEqual((nev.request_format, nev.request_container, nev.writer_kind), (2, 1, 2))
        self.assertEqual((r3d.request_format, r3d.request_container, r3d.writer_kind), (3, 2, 3))
        self.assertEqual((nev.fourcc, nev.extension), ("NRAW", "NEV"))
        self.assertEqual((r3d.fourcc, r3d.extension), ("NR3D", "R3D"))
        self.assertEqual((nev.dcf_kind, nev.mtp_object_format, nev.playback_codec), (6, 0xB201, 4))
        self.assertEqual((r3d.dcf_kind, r3d.mtp_object_format, r3d.playback_codec), (13, 0xB202, 5))
        self.assertEqual(r3d.mtp_file_type, 0x00310C03)

    def test_gain_lock_and_ei_bounds(self):
        for base, sv, low, high in ((800, 0x600, 200, 3200), (6400, 0x840, 1600, 25600)):
            for ei in (low, base, high):
                with self.subTest(base=base, ei=ei):
                    self.assertEqual(model.exposure(base, ei), model.Exposure(base, sv, ei))
            for ei in (low - 1, high + 1):
                with self.assertRaises(ValueError):
                    model.exposure(base, ei)
        with self.assertRaises(ValueError):
            model.exposure(1600, 1600)

    def test_nctg_uses_base_iso_and_keeps_nev_separate(self):
        self.assertEqual(model.nctg(6), {0x21: 0x31, 0x24: 1, 0x26: 2, 0x27: 1})
        for base, ei in ((800, 1600), (6400, 3200)):
            self.assertEqual(model.nctg(7, r3d_exposure=model.exposure(base, ei)),
                             {0x21: 0x41, 0x24: 1, 0x26: 4, 0x27: 3, 0x1020: base})
        with self.assertRaises(ValueError):
            model.nctg(7)


class _Built(unittest.TestCase):
    """Build the candidate once and share it with the assertion classes."""

    @classmethod
    def setUpClass(cls):
        if not BASE.is_file() and "C301_R3D_BASE_EG" not in os.environ:
            raise unittest.SkipTest("phase-1 EG unavailable")
        cls.Cpu = load_cpu()
        cls.base = P.load_base(BASE)
        if not ZR_EG.is_file():
            raise unittest.SkipTest("ZR donor EG unavailable")
        cls.zr = ZR_EG.read_bytes()
        cls.donors = build.zr_donor_pngs(cls.zr)
        cls.labels, cls.zr_labels, cls.derived = build.donor_labels(cls.base, cls.zr)
        cave_proof = build.check_extended_cave_proof(cls.base)
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        prefix = os.environ.get("C301_R3D_TOOL_PREFIX", "aarch64-elf-")
        blob, symbols, layout, _ = build.assemble_reference(
            cls.base, cls.labels, Path(work.name) / "obj", prefix, cls.donors)
        meta = build.build_donor_meta(cls.base, cls.zr, cls.donors, symbols,
                                      cave_proof, cls.labels, cls.derived)
        cls.image, cls.receipt = build.build_image(
            cls.base, blob, symbols, layout, cls.labels, cls.donors, meta)


class BuildTests(_Built):
    def test_verify_full_eg(self):
        verify.check(self.base, self.image, self.receipt, self.donors)

    def test_pinned_candidate_identity(self):
        # Rebuilt candidate (assemble_reference(..., donors)) must reproduce
        # the checked donor/ft16 candidate byte-for-byte; a stale pin fails
        # here naming expected vs actual, not as a downstream KeyError.
        actual = hashlib.sha256(self.image).hexdigest()
        assert_sha_pinned(self, actual, PINNED_CANDIDATE_SHA256,
                          "R3D donor/ft16 candidate 39cbee1e (r3d-donor-ft16-r1)")
        assert_sha_pinned(self, self.receipt["eg_sha256"],
                          PINNED_CANDIDATE_SHA256,
                          "R3D donor/ft16 receipt eg_sha256")
        self.assertEqual(len(self.receipt["patches"]), 57)
        if PINNED_CANDIDATE_EG.is_file() and PINNED_CANDIDATE_RECEIPT.is_file():
            on_disk = hashlib.sha256(PINNED_CANDIDATE_EG.read_bytes()).hexdigest()
            assert_sha_pinned(self, on_disk, PINNED_CANDIDATE_SHA256,
                              "on-disk R3D donor/ft16 EG")
            self.assertEqual(on_disk, actual,
                             f"rebuilt R3D candidate drifted from on-disk "
                             f"checked artifact: expected {on_disk} actual {actual}")
            receipt = json.loads(PINNED_CANDIDATE_RECEIPT.read_text())
            assert_sha_pinned(self, receipt["eg_sha256"],
                              PINNED_CANDIDATE_SHA256,
                              "on-disk R3D donor/ft16 receipt eg_sha256")
            self.assertEqual(len(receipt["patches"]), 57)

    def test_stale_pin_guard_message_names_expected_and_actual(self):
        with self.assertRaises(AssertionError) as cm:
            assert_sha_pinned(self, "a" * 64, "b" * 64, "R3D candidate")
        msg = str(cm.exception)
        self.assertIn("stale pin", msg)
        self.assertIn("expected sha256 " + "b" * 64, msg)
        self.assertIn("actual sha256 " + "a" * 64, msg)

    def test_reject_changed_base(self):
        base = bytearray(self.base)
        base[P.file_offset(P.BPP.va)] ^= 1
        with self.assertRaisesRegex(ValueError, "exact phase-1 video EG"):
            P.validate(base)

    def test_reject_unrelated_change_even_with_matching_hash_and_crc(self):
        image = bytearray(self.image)
        image[P.file_offset(0x40338F48)] ^= 1
        image[-2:] = binascii.crc_hqx(memoryview(image)[:-2], 0).to_bytes(2, "big")
        receipt = {**self.receipt, "eg_sha256": hashlib.sha256(image).hexdigest()}
        with self.assertRaisesRegex(ValueError, "unexpected EG change"):
            verify.check(self.base, image, receipt)

    def test_stock_rows_and_exposed_row(self):
        rows, events, count = struct.unpack("<QQH", P.read(P.FT_DESC + 0x10, 18, self.image))
        self.assertEqual(count, P.OLD_ROW_COUNT + 1)
        self.assertEqual(events, int(self.receipt["layout"]["events"], 16))
        stock_bytes = P.OLD_ROW_COUNT * P.ROW_BYTES
        self.assertEqual(P.read(rows, stock_bytes, self.image),
                         P.read(P.OLD_ROWS, stock_bytes, self.base))
        self.assertIs(self.receipt["exposed"], True)
        staged = self.receipt["staged"]
        row = P.read(rows + stock_bytes, P.ROW_BYTES, self.image)
        self.assertEqual(struct.unpack_from("<I", row, 0x18)[0], 0x2FC7)
        self.assertEqual(struct.unpack_from("<I", row)[0], 0x6020)
        self.assertEqual(len(staged["labels"]), 29)
        self.assertEqual(staged["labels"][1], "R3D NE 12-bit (R3D)")
        for text in staged["labels"]:
            self.assertIn("R3D NE", text)
            self.assertIn("12", text)
            self.assertTrue(text.endswith("(R3D)"))

    def test_new_stsd_and_extension_keep_nev_template(self):
        staged = int(self.receipt["symbols"]["r3d_stsd"], 16)
        original = P.read(P.NRAW_STSD, P.STSD_BYTES, self.base)
        current = P.read(P.NRAW_STSD, P.STSD_BYTES, self.image)
        r3d = P.read(staged, P.STSD_BYTES, self.image)
        self.assertEqual(original, current)
        self.assertEqual(r3d[4:8], b"NR3D")
        self.assertEqual(r3d[:6] + r3d[8:], original[:6] + original[8:])
        self.assertEqual(P.read(0x43F615A8, 4, self.image), b"NEV\0")
        self.assertEqual(P.read(staged + P.STSD_BYTES, 4, self.image), b"R3D\0")

    def test_encoder_rate_and_stock_ft6_continuation(self):
        self.assertEqual(P.read(0x40E51D10, 8, self.image), bytes.fromhex("a1010054 096d43b9"))
        table = struct.unpack("<9I", P.read(P.BPP_TABLE, 36, self.image))
        self.assertEqual(table[model.R3D_BPP_INDEX], model.R3D_BPP_TIMES_TEN)
        self.assertEqual(table[7], 15)
        alignment, = struct.unpack("<I", P.read(0x41019264, 4, self.image))
        self.assertEqual((alignment >> 5) & 0xFFFF, model.R3D_POOL_ALIGNMENT)
        self.assertEqual(P.read(0x41019270, 12, self.image), P.ALIGN.data[4:])

    def test_encoder_hooks_execute_in_fwq(self):
        Cpu = self.Cpu
        context = 0xA00002000
        for file_type, quality, size, rate, expected in (
            (5, 0, 4, 0, 3), (6, 0, 4, 0, 7), (6, 1, 4, 0, 2),
            (6, 1, 6, 4, 8), (7, 0, 4, 0, 2), (7, 1, 6, 4, 2),
        ):
            with self.subTest(ft=file_type, quality=quality, size=size, rate=rate):
                cpu = Cpu(self.image, {"x8": context, "x9": file_type}, {})
                for offset, value in ((0x36C, quality), (0x360, size), (0x364, rate)):
                    cpu.wr(context + offset, value, 4)
                self.assertEqual(cpu.run(P.BPP.va, {0x40E51D50}), 0x40E51D50)
                self.assertEqual(cpu.reg("w8"), expected)

        for file_type, expected in ((5, 0x1FF), (6, 0x5FF), (7, 0x5FF), (8, 0x1FF)):
            with self.subTest(ft=file_type):
                cpu = Cpu(self.image, {"x8": file_type, "x10": 0x1FF, "x11": 0x5FF}, {})
                self.assertEqual(cpu.run(P.ALIGN.va, {0x4101927C}), 0x4101927C)
                self.assertEqual(cpu.reg("x8"), expected)


class RecorderFrontierTests(_Built):
    """Pins the recorder evidence the stage does *not* change.

    These run the stock producer fragment and pin the stock consumer words, so
    a later claim that "R3D records" has to come with a new checked patch
    rather than a drift in these facts.
    """

    def test_request_producer_maps_only_prores_raw_and_nraw(self):
        Cpu = self.Cpu
        sp, cfg = 0xA0F000000, 0xA06000000
        # 0x40729380 is the 0x90-byte request producer.  0x407294D8 loads the
        # UI codec value (record +0x20); 0x407294DC..0x407294F4 map it into
        # request +0x6C with only 5 -> 1 and 6 -> 2.  0x407294B0 seeds w10 = 2.
        observed = {}
        for codec in (4, 5, 6, 7, 8):
            cpu = Cpu(self.base, {"x8": cfg, "sp": sp, "w10": 2}, {})
            cpu.wr(cfg + 0x20, codec, 4)
            cpu.run(0x407294D8, {0x40729534})
            observed[codec] = cpu.rd(sp + 0x6C, 4)
        self.assertEqual(observed, {4: 0, 5: 1, 6: 2, 7: 0, 8: 0})
        # Identical in the candidate: the stage does not touch the producer.
        self.assertEqual(P.read(0x407294D8, 0x20, self.image),
                         P.read(0x407294D8, 0x20, self.base))

    def test_recorder_consumer_handles_only_formats_0_1_2(self):
        # 0x40D2451C dispatches request +0x6C: ==2 RAW, <=1 the other path,
        # >2 skips both.  0x40D24534 b.hi / 0x40D2455C b.cs + b.ne leave 3
        # with no geometry, no RAW setup and no record flags.
        for va, word in ((0x40D2451C, 0x7100091F),   # cmp w8, #2
                         (0x40D24534, 0x7100051F),   # cmp w8, #1
                         (0x40D24538, 0x54000128),   # b.hi 0x40d2455c
                         (0x40D2455C, 0x7100091F),   # cmp w8, #2
                         (0x40D24560, 0x54000062),   # b.cs 0x40d2456c
                         (0x40D246E4, 0x7100095F)):  # cmp w10, #2 (record flags)
            self.assertEqual(P.read(va, 4, self.image), P.read(va, 4, self.base))
            self.assertEqual(struct.unpack("<I", P.read(va, 4, self.base))[0], word)

    def test_no_nr3d_container_asset_exists(self):
        # The image carries exactly one RAW sample entry template (NRAW) and
        # one extension (NEV); there is no NR3D/R3D asset to route to.
        self.assertNotIn(b"NR3D", self.base)
        self.assertNotIn(b"R3D", self.base)
        self.assertEqual(self.base.count(b"NRAW"), 2)
        self.assertEqual(self.base.count(b"NEV\x00"), 1)
        self.assertEqual(P.read(P.NRAW_STSD + 4, 4, self.image), b"NRAW")
        self.assertEqual(P.read(0x43F615A8, 4, self.image), b"NEV\0")


class SummaryBadgeTests(_Built):
    """ft7 parent-summary badge: bounded table entry, artwork and consumers."""

    def test_stock_badge_table_is_untouched(self):
        stock = struct.pack("<6I", *P.FT_ICON_ENTRIES)
        self.assertEqual(P.read(P.FT_ICON_TABLE, 24, self.image), stock)
        # The six stock entries are byte-identical to the base image.
        self.assertEqual(P.read(P.FT_ICON_TABLE, 24, self.base), stock)
        # ft7 uses the first spare slot with the ZR donor number; the
        # clean-room 0x7120 is fallback only. Second spare slot stays free.
        self.assertEqual(struct.unpack("<I", P.read(P.FT_ICON_SLOT, 4, self.image))[0],
                         model.DONOR_FT7_ID)
        self.assertEqual(P.read(P.FT_ICON_SLOT + 4, 4, self.image), bytes(4))
        self.assertEqual(P.read(P.FT_ICON_TABLE + 24, 8, self.base), bytes(8))

    def test_bound_admits_only_ft7(self):
        self.assertEqual(struct.unpack("<I", P.read(P.FT_ICON_BOUND, 4, self.base))[0],
                         P.CMP_5)
        self.assertEqual(struct.unpack("<I", P.read(P.FT_ICON_BOUND, 4, self.image))[0],
                         P.CMP_6)
        # Index instruction before and `b.hi` after are untouched, as is the
        # H.265 8-bit fallback every out-of-range file type still gets.
        self.assertEqual(P.read(P.FT_ICON_BOUND - 4, 4, self.image), bytes.fromhex("08040051"))
        self.assertEqual(P.read(P.FT_ICON_BOUND + 4, 4, self.image), bytes.fromhex("e8000054"))
        self.assertEqual(P.read(P.FT_ICON_FALLBACK, 4, self.image),
                         P.ICON_FALLBACK_WINDOW.data)

    def test_badge_artwork_is_bounded_and_clean(self):
        # Primary ft7 artwork is the ZR donor PNG; clean-room is fallback.
        donor_png = self.donors["ft7"]["png"]
        self.assertEqual(hashlib.sha256(donor_png).hexdigest(), model.DONOR_FT7_SHA256)
        self.assertEqual(P.read(int(self.receipt["symbols"]["r3d_icon_png"], 16),
                                len(donor_png), self.image), donor_png)
        self.assertEqual(struct.unpack(">II", donor_png[16:24]), (72, 36))
        png = badge.png_bytes(model.R3D_BADGE_TEXT)
        self.assertEqual(P.read(int(self.receipt["symbols"]["r3d_clean_png"], 16),
                                len(png), self.image), png)
        width, height, rows = badge.decode_gray8(png)
        self.assertEqual((width, height), (72, 36))
        ink = sum(1 for row in rows for value in row if value)
        self.assertGreater(ink, 400)
        self.assertLess(ink, 2500)
        self.assertLess(len(png), 0x800)

    def test_badge_descriptor_serves_the_artwork(self):
        symbols = {k: int(v, 16) for k, v in self.receipt["symbols"].items()}
        kind, pad, length, ptr = struct.unpack("<HHIQ",
                                              P.read(symbols["r3d_icon_rec"], 16, self.image))
        self.assertEqual((kind, pad), (0x0100, 0))
        self.assertEqual(ptr, symbols["r3d_icon_png"])
        self.assertEqual(len(P.read(ptr, length, self.image)), length)
        self.assertEqual(P.read(ptr, length, self.image), self.donors["ft7"]["png"])

    def test_consumer_picks_badge_per_file_type(self):
        Cpu = self.Cpu
        expected = {0: 0x128D, 1: 0x128C, 2: 0x128D, 3: 0x128E, 4: 0x128F,
                    5: 0x1644, 6: 0x1645, 7: model.DONOR_FT7_ID, 8: 0x128D}
        for file_type, icon in expected.items():
            with self.subTest(ft=file_type):
                cpu = Cpu(self.image, {"w0": file_type}, {})
                self.assertEqual(cpu.run(0x4057CFA8, {0x4057CFD0}), 0x4057CFD0)
                self.assertEqual(cpu.reg("w1"), icon)

    def test_stock_consumer_still_falls_back_for_ft7(self):
        cpu = self.Cpu(self.base, {"w0": 7}, {})
        self.assertEqual(cpu.run(0x4057CFA8, {0x4057CFD0}), 0x4057CFD0)
        self.assertEqual(cpu.reg("w1"), 0x128D)

    def test_badge_stubs_execute_in_fwq(self):
        Cpu = self.Cpu
        symbols = {k: int(v, 16) for k, v in self.receipt["symbols"].items()}
        ret = 0xA0FF00000
        number_va, out_va = 0xA05000000, 0xA05001000
        # Donor ids first (ft7/fill/outline), clean-room 0x7120 fallback last.
        assets = [(model.DONOR_FT7_ID, "r3d_icon_rec", "r3d_icon_png"),
                  (model.DONOR_FILL_ID, "r3d_fill_rec", "r3d_fill_png"),
                  (model.DONOR_OUTLINE_ID, "r3d_outline_rec", "r3d_outline_png"),
                  (model.R3D_FALLBACK_ICON_NUMBER, "r3d_clean_rec", "r3d_clean_png")]
        for icon_id, rec, png_sym in assets:
            with self.subTest(icon=hex(icon_id)):
                length = struct.unpack(
                    "<I", P.read(symbols[rec] + 4, 4, self.image))[0]
                cpu = Cpu(self.image, {"x0": number_va, "x1": out_va}, {})
                cpu.wr(number_va, icon_id, 4)
                self.assertEqual(cpu.run(symbols["r3d_icon_idx"],
                                         {ret, P.ICON_IDX_NEXT}, ret_to=ret), ret)
                self.assertEqual(cpu.rd(out_va, 2), 0x0100)
                self.assertEqual(cpu.rd(out_va + 4, 4), length)
                self.assertEqual(cpu.rd(out_va + 0x10, 8), symbols[png_sym])
        length = struct.unpack("<I", P.read(symbols["r3d_icon_rec"] + 4, 4, self.image))[0]

        cpu = Cpu(self.image, {"x0": number_va, "x1": out_va}, {})
        cpu.wr(number_va, 0x128D, 4)
        self.assertEqual(cpu.run(symbols["r3d_icon_idx"], {ret, P.ICON_IDX_NEXT},
                                 ret_to=ret), P.ICON_IDX_NEXT)
        self.assertEqual(cpu.reg("x9"), 0x2678)

        bytes_va, ptr_va = 0xA05002000, 0xA05002010
        cpu = Cpu(self.image, {"w0": model.DONOR_FT7_ID, "x1": bytes_va, "x2": ptr_va}, {})
        self.assertEqual(cpu.run(symbols["r3d_icon_val"], {ret, P.ICON_VAL_NEXT},
                                 ret_to=ret), ret)
        self.assertEqual(cpu.rd(bytes_va, 4), length)
        self.assertEqual(cpu.rd(ptr_va, 8), symbols["r3d_icon_png"])

        cpu = Cpu(self.image, {"w0": 0x1645, "x1": bytes_va, "x2": ptr_va}, {})
        self.assertEqual(cpu.run(symbols["r3d_icon_val"], {ret, P.ICON_VAL_NEXT},
                                 ret_to=ret), P.ICON_VAL_NEXT)
        self.assertEqual(cpu.reg("x8"), 0x2678)

    def test_crc_and_receipt(self):
        self.assertEqual(binascii.crc_hqx(self.image, 0), 0)
        self.assertEqual(self.receipt["crc_residue"], 0)
        self.assertEqual(self.receipt["eg_sha256"],
                         hashlib.sha256(self.image).hexdigest())
        self.assertEqual(len(self.receipt["patches"]), 57)
        self.assertIn("checked statically", self.receipt["evidence"]["parent_badge"])


class Ft16PickerTests(_Built):
    """Audit R-2: ft7 must not resolve to the ft1/H.264 record or list."""

    def test_cave_table_ft7_record_not_ft1(self):
        symbols = {k: int(v, 16) for k, v in self.receipt["symbols"].items()}
        cave = [tuple(struct.unpack_from("<4I", P.read(symbols["r3d_ft16_table"] + 16 * i, 16, self.image)))
                for i in range(7)]
        self.assertEqual(tuple(cave), model.FT16_ENTRIES)
        _i, ft7 = model.ft16_lookup(7, tuple(cave))
        _j, ft1 = model.ft16_lookup(1, tuple(cave))
        self.assertEqual(ft7[1:], (0x05000E53, 0x05000E55, 0x05000E58))
        self.assertNotEqual(ft7[1:], ft1[1:])

    def test_all_lookup_sites_count7_and_picker_stub(self):
        symbols = {k: int(v, 16) for k, v in self.receipt["symbols"].items()}
        for site, rd, count_site, preserved in P.FT16_LOOKUP_SITES:
            words = struct.unpack("<4I", P.load_address(rd, symbols["r3d_ft16_table"]))
            for word, off in zip(words, (0, 4, 8, 16)):
                self.assertEqual(P.u32(site + off, self.image), word)
            self.assertEqual(P.u32(site + 12, self.image), preserved)
            self.assertEqual(P.u32(count_site, self.image), P.movz_w(1, 7))
        self.assertEqual(verify._branch_target(P.FT16_PICKER_CMP6_SITE, self.image),
                         symbols["r3d_ft16_branch"])
        self.assertEqual(model.ft16_picker_list(7)[0], "nraw")
        cpu = self.Cpu(self.image, {"w19": 7}, {})
        self.assertEqual(cpu.run(symbols["r3d_ft16_branch"],
                                 {P.FT16_PICKER_NRAW_VA, P.FT16_PICKER_GENERIC_VA}),
                         P.FT16_PICKER_NRAW_VA)

    def test_donor_labels_mapping(self):
        labels = self.receipt["staged"]["labels"]
        for lang in range(26):
            self.assertEqual(labels[lang], self.zr_labels[lang])
        self.assertEqual(labels[26], self.zr_labels[27])
        self.assertEqual(labels[27], self.zr_labels[28])
        self.assertEqual(labels[28], self.derived[28])
        self.assertEqual(labels[10], self.zr_labels[10])
        self.assertNotEqual(labels[10], self.derived[10])


class PriorArtifactRejectionTests(_Built):
    """Fail-closed: r2 / r3 / donor-only predecessors must not verify
    against the current 57-patch donor/ft16 contract."""

    def _rejects(self, label, eg_rel, receipt_dir, expected_sha, expected_patches):
        eg = RELEASE_ROOT / eg_rel
        receipt_path = receipt_dir / "build.receipt.json"
        if not eg.is_file() or not receipt_path.is_file():
            raise unittest.SkipTest(f"missing {label} artifact: {eg}")
        data = eg.read_bytes()
        assert_sha_pinned(self, hashlib.sha256(data).hexdigest(), expected_sha,
                          f"{label} prior artifact")
        receipt = json.loads(receipt_path.read_text())
        assert_sha_pinned(self, receipt["eg_sha256"], expected_sha,
                          f"{label} receipt eg_sha256")
        self.assertEqual(
            len(receipt["patches"]), expected_patches,
            f"{label} patch count drift: expected {expected_patches} "
            f"actual {len(receipt['patches'])}")
        with self.assertRaisesRegex(ValueError, "unexpected patch count"):
            verify.check(self.base, data, receipt)

    def test_rejects_r2(self):
        self._rejects(
            "r3d-exposed-r2",
            "phase1-r3d-exposed-r2/zf-c301-r3d-exposed.eg.bin",
            RELEASE_ROOT / "phase1-r3d-exposed-r2",
            "7009469452f221d9afc2a11146babd63956ea942e14698c6e1e805c68e7d0d86", 32)

    def test_rejects_r3(self):
        self._rejects(
            "r3d-exposed-r3",
            "phase1-r3d-exposed-r3/zf-c301-r3d-exposed.eg.bin",
            RELEASE_ROOT / "phase1-r3d-exposed-r3",
            "f3e7956e84f7467b2af097adc346b0d8e7d25e885d112d110c3addbd58085950", 36)

    def test_rejects_donor_only(self):
        self._rejects(
            "r3d-donor-only",
            "asset-apply-r1/r3d-donor/zf-c301-r3d-donor.eg.bin",
            RELEASE_ROOT / "asset-apply-r1/r3d-donor",
            "58360b3961f4b0eacd9b99e9269e30af2e395d98004e596cfae96f326620c225", 36)


class ReservationTests(unittest.TestCase):
    def test_r3d_cave_is_disjoint_from_stills_and_battery(self):
        from c301_r3d import reservation as R
        self.assertFalse(R.CAVE.overlaps(R.STILLS))
        self.assertFalse(R.CAVE.overlaps(R.BATTERY))
        self.assertFalse(R.STILLS.overlaps(R.BATTERY))
        R.check()

    def test_virtual_icon_number_is_outside_the_stills_range(self):
        from c301_r3d import reservation as R
        self.assertGreater(model.R3D_ICON_NUMBER, R.STILLS_ICONS[1])
        self.assertNotIn(model.R3D_ICON_NUMBER,
                         range(R.STILLS_ICONS[0], R.STILLS_ICONS[1] + 1))

    def test_badge_table_is_stock_data_not_cave(self):
        from c301_r3d import reservation as R
        self.assertFalse(R.CAVE.start <= P.FT_ICON_TABLE < R.CAVE.end)
        self.assertFalse(R.CAVE.start <= P.FT_ICON_SLOT < R.CAVE.end)


if __name__ == "__main__":
    unittest.main()
