#!/usr/bin/env python3
"""Host tests for the combined donor-badge + ft16-fix R3D build (no QEMU).

Run from tools/firmware/:  python3 -m unittest c301_r3d.test_donor_ft16
Pure model tests always run; EG-dependent tests build the candidate
once in a temp dir and skip if the pinned phase-1 base / ZR donor EG
are unavailable (override with C301_R3D_BASE_EG / C301_R3D_ZR_EG).
"""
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

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from c301_r3d import build, model, preimage as P, verify  # noqa: E402

GH = Path("~/GitHub")
BASE = Path(os.environ.get(
    "C301_R3D_BASE_EG",
    GH / "zf-fw/build/zf-c301-release-20261208/phase1-video-r2/package/candidate.eg.bin"))
ZR_EG = Path(os.environ.get(
    "C301_R3D_ZR_EG",
    GH / "zf-fw/projects/legacy-builds/analysis/zr200/eg2210_0200i0.b"))
Z8_EG = Path(os.environ.get(
    "C301_Z8_EG", GH / "zf-fw/data/local_only/z8_plain/eg2070_031200.bi"))
FWQ = GH / "zf-fw/projects/firmware-builds/zf-final-merged-20261204/tools/fwq"
REL = GH / "zf-fw/build/zf-c301-release-20261208"


def load_cpu():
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


class Ft16ModelTests(unittest.TestCase):
    """R-2 pure-model pins: ft7 must not resolve to the ft1 record."""

    def test_ft7_record_is_own_nraw_record_not_ft1(self):
        self.assertEqual(model.FT16_FT7_RECORD, (0x05000E53, 0x05000E55, 0x05000E58))
        self.assertEqual(model.FT16_FT1_RECORD, (0x07000E02, 0x07000E04, 0x06000E06))
        self.assertNotEqual(model.FT16_FT7_RECORD, model.FT16_FT1_RECORD)
        index, entry = model.ft16_lookup(7)
        self.assertEqual((index, entry[0]), (6, 7))
        self.assertEqual(entry[1:], model.FT16_FT7_RECORD)

    def test_stock_lookup_would_default_ft7_to_ft1(self):
        index, entry = model.ft16_lookup(7, model.FT16_STOCK_ENTRIES, default_index=0)
        self.assertEqual(index, 0)
        self.assertEqual(entry[1:], model.FT16_FT1_RECORD)

    def test_ft1_to_ft6_records_unchanged_by_cave_table(self):
        self.assertEqual(model.FT16_ENTRIES[:6], model.FT16_STOCK_ENTRIES)
        self.assertEqual(len(model.FT16_ENTRIES), 7)
        for ft in range(1, 7):
            self.assertEqual(model.ft16_lookup(ft)[1],
                             model.ft16_lookup(ft, model.FT16_STOCK_ENTRIES)[1])

    def test_picker_cannot_present_generic_for_ft7(self):
        self.assertEqual(model.ft16_picker_list(7),
                         ("nraw", model.FT16_PICKER_NRAW_LISTS, 0x13))
        self.assertEqual(model.ft16_picker_list(6), model.ft16_picker_list(7))
        self.assertNotEqual(model.ft16_picker_list(7), model.ft16_picker_list(1))
        self.assertEqual(model.ft16_picker_list(1)[0], "generic")
        self.assertEqual(model.ft16_picker_list(5)[0], "ft5")


class DonorModelTests(unittest.TestCase):
    def test_donor_pins(self):
        self.assertEqual(model.DONOR_FT7_ID, 0x1B6D)
        self.assertEqual(model.DONOR_FILL_ID, 0x1B6B)
        self.assertEqual(model.DONOR_OUTLINE_ID, 0x1B6C)
        for _id, sha, dims in model.DONOR_BADGES:
            self.assertEqual(len(sha), 64)
            self.assertIn(dims, [(72, 36), (64, 32), (68, 36)])
        self.assertEqual(model.R3D_FALLBACK_ICON_NUMBER, 0x7120)

    def test_label_mapping_is_language_identity(self):
        self.assertEqual(len(model.ZR_LANG_FOR_ZF), 29)
        self.assertEqual(model.ZR_LANG_FOR_ZF[:26], tuple(range(26)))
        self.assertEqual(model.ZR_LANG_FOR_ZF[26:], (27, 28, None))

    def test_patch_count_constants_agree(self):
        self.assertEqual(build.EXPECTED_PATCH_COUNT, 57)
        self.assertEqual(verify.EXPECTED_PATCH_COUNT, 57)

    def test_writer_gap_documented_and_recorder_disabled(self):
        for key in ("codec_slot_3_rejected_at", "writer_kind_at",
                    "container_create_at", "recorder_start_at", "dcf_getter_at"):
            self.assertIn(key, model.WRITER_GAP)
        self.assertIn("do not claim recording", model.WRITER_GAP["note"])
        self.assertIn("ZR", model.Z8_R3D_REFERENCE_NOTE)
        self.assertIn("zero NR3D", model.Z8_R3D_REFERENCE_NOTE)


class _Built(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not BASE.is_file() or not ZR_EG.is_file():
            raise unittest.SkipTest("phase-1 base and/or ZR donor EG unavailable")
        cls.base = P.load_base(BASE)
        cls.zr = ZR_EG.read_bytes()
        cls.donors = build.zr_donor_pngs(cls.zr)
        cls.cave_proof = build.check_extended_cave_proof(cls.base)
        cls.labels, cls.zr_labels, cls.derived = build.donor_labels(cls.base, cls.zr)
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        prefix = os.environ.get("C301_R3D_TOOL_PREFIX", "aarch64-elf-")
        blob, symbols, layout, _ = build.assemble_reference(
            cls.base, cls.labels, Path(work.name) / "obj", prefix, cls.donors)
        cls.symbols = symbols
        meta = build.build_donor_meta(cls.base, cls.zr, cls.donors, symbols,
                                      cls.cave_proof, cls.labels, cls.derived)
        cls.image, cls.receipt = build.build_image(
            cls.base, blob, symbols, layout, cls.labels, cls.donors, meta)


class BuiltFt16Tests(_Built):
    def test_verify_passes_crc_and_patch_count(self):
        verify.check(self.base, self.image, self.receipt, self.donors)
        self.assertEqual(binascii.crc_hqx(self.image, 0), 0)
        self.assertEqual(len(self.image), P.EG_SIZE)
        self.assertEqual(len(self.receipt["patches"]), 57)
        self.assertTrue(self.receipt["evidence"]["recording"].startswith("unproven"))

    def test_cave_table_ft7_not_ft1_simulated_lookup(self):
        table_va = self.symbols["r3d_ft16_table"]
        cave = [tuple(struct.unpack_from("<4I", P.read(table_va + 16 * i, 16, self.image)))
                for i in range(7)]
        stock = [tuple(struct.unpack_from("<4I", P.read(P.FT16_TABLE + 16 * i, 16, self.base)))
                 for i in range(6)]
        self.assertEqual(tuple(cave[:6]), tuple(stock))
        _i, stock_ft7 = model.ft16_lookup(7, tuple(stock))
        self.assertEqual(stock_ft7[1:], model.FT16_FT1_RECORD)  # old leak
        idx, cave_ft7 = model.ft16_lookup(7, tuple(cave))
        self.assertEqual(idx, 6)
        self.assertEqual(cave_ft7[1:], model.FT16_FT7_RECORD)
        self.assertNotEqual(cave_ft7[1:], stock_ft7[1:])

    def test_all_lookup_sites_point_at_cave_table_count7(self):
        table_va = self.symbols["r3d_ft16_table"]
        for site, rd, count_site, preserved in P.FT16_LOOKUP_SITES:
            words = struct.unpack("<4I", P.load_address(rd, table_va))
            for word, off in zip(words, (0, 4, 8, 16)):
                self.assertEqual(P.u32(site + off, self.image), word,
                                 f"site {site:#x}+{off:#x}")
            self.assertEqual(P.u32(site + 12, self.image), preserved)
            self.assertEqual(P.u32(count_site, self.image), P.movz_w(1, 7))
            # w6 default word unchanged (mov w6, wzr) at the call sites.
            self.assertEqual(P.u32(count_site + 0x18, self.image), 0x2A1F03E6)

    def test_picker_stub_static_and_fwq(self):
        stub = self.symbols["r3d_ft16_branch"]
        self.assertEqual(verify._branch_target(P.FT16_PICKER_CMP6_SITE, self.image), stub)
        self.assertEqual(P.u32(stub, self.image), 0x51001A68)       # sub w8,w19,#6
        self.assertEqual(P.u32(stub + 4, self.image), P.CMP_1)      # cmp w8,#1
        targets = set()
        for off in range(0, 32, 4):
            try:
                targets.add(verify._branch_target(stub + off, self.image))
            except ValueError:
                continue
        self.assertIn(P.FT16_PICKER_NRAW_VA, targets)
        self.assertIn(P.FT16_PICKER_GENERIC_VA, targets)
        # Builder-level: ft5 is taken by the unchanged cmp/b.eq before the
        # stub; ft6/ft7 -> N-RAW; ft1..4 (and invalid) -> generic.
        for ft, want in ((6, P.FT16_PICKER_NRAW_VA), (7, P.FT16_PICKER_NRAW_VA),
                         (1, P.FT16_PICKER_GENERIC_VA), (4, P.FT16_PICKER_GENERIC_VA),
                         (8, P.FT16_PICKER_GENERIC_VA)):
            self.assertEqual(model.ft16_picker_list(ft)[2],
                             0x13 if want == P.FT16_PICKER_NRAW_VA else 0x44)
        Cpu = load_cpu()
        for ft, want in ((6, P.FT16_PICKER_NRAW_VA), (7, P.FT16_PICKER_NRAW_VA),
                         (1, P.FT16_PICKER_GENERIC_VA), (8, P.FT16_PICKER_GENERIC_VA)):
            with self.subTest(ft=ft):
                cpu = Cpu(self.image, {"w19": ft}, {})
                self.assertEqual(
                    cpu.run(stub, {P.FT16_PICKER_NRAW_VA, P.FT16_PICKER_GENERIC_VA}),
                    want)

    def test_writer_sites_unchanged_from_base(self):
        for name, va in model.WRITER_GAP.items():
            if isinstance(va, int):
                self.assertEqual(P.read(va, 16, self.image), P.read(va, 16, self.base), name)


class BuiltDonorTests(_Built):
    def test_ft7_slot_is_donor_not_cleanroom(self):
        self.assertEqual(P.u32(P.FT_ICON_SLOT, self.image), 0x1B6D)
        self.assertEqual(P.u32(P.FT_ICON_BOUND, self.image), P.CMP_6)
        self.assertEqual(P.read(P.FT_ICON_TABLE, 24, self.image),
                         struct.pack("<6I", *P.FT_ICON_ENTRIES))
        self.assertEqual(P.read(P.FT_ICON_FALLBACK, 4, self.image),
                         P.ICON_FALLBACK_WINDOW.data)

    def test_donor_pngs_in_candidate(self):
        for role, rec, png_sym, sha in (
                ("ft7", "r3d_icon_rec", "r3d_icon_png", model.DONOR_FT7_SHA256),
                ("fill", "r3d_fill_rec", "r3d_fill_png", model.DONOR_FILL_SHA256),
                ("outline", "r3d_outline_rec", "r3d_outline_png", model.DONOR_OUTLINE_SHA256)):
            length, ptr = struct.unpack_from("<I", P.read(self.symbols[rec] + 4, 4, self.image))[0], \
                struct.unpack_from("<Q", P.read(self.symbols[rec] + 8, 8, self.image))[0]
            self.assertEqual(ptr, self.symbols[png_sym])
            got = P.read(ptr, length, self.image)
            self.assertEqual(hashlib.sha256(got).hexdigest(), sha)
            self.assertEqual(got, self.donors[role]["png"])

    def test_donor_label_mapping_in_receipt(self):
        labels = self.receipt["staged"]["labels"]
        self.assertEqual(labels[1], "R3D NE 12-bit (R3D)")
        for lang in range(26):
            self.assertEqual(labels[lang], self.zr_labels[lang], f"lang {lang}")
        self.assertEqual(labels[26], self.zr_labels[27])
        self.assertEqual(labels[27], self.zr_labels[28])
        self.assertEqual(labels[28], self.derived[28])  # Arabic: no ZR donor
        # Known mapping difference vs lane-derived labels.
        self.assertEqual(labels[10], self.zr_labels[10])
        self.assertNotEqual(labels[10], self.derived[10])
        prov = self.receipt["staged"]["label_provenance"]
        self.assertEqual([p["zr_lang"] for p in prov], list(model.ZR_LANG_FOR_ZF))


class PriorArtifactRejectionTests(_Built):
    def _rejects(self, eg_rel: str, receipt_dir: Path):
        eg = REL / eg_rel
        receipt_path = receipt_dir / "build.receipt.json"
        if not eg.is_file() or not receipt_path.is_file():
            raise unittest.SkipTest(f"missing {eg}")
        receipt = json.loads(receipt_path.read_text())
        with self.assertRaisesRegex(ValueError, "unexpected patch count"):
            verify.check(self.base, eg.read_bytes(), receipt)

    def test_rejects_r2(self):
        self._rejects("phase1-r3d-exposed-r2/zf-c301-r3d-exposed.eg.bin",
                      REL / "phase1-r3d-exposed-r2")

    def test_rejects_clean_r3_and_donor36(self):
        self._rejects("phase1-r3d-exposed-r3/zf-c301-r3d-exposed.eg.bin",
                      REL / "phase1-r3d-exposed-r3")
        self._rejects("asset-apply-r1/r3d-donor/zf-c301-r3d-donor.eg.bin",
                      REL / "asset-apply-r1/r3d-donor")


class Z8ReferenceTests(unittest.TestCase):
    def test_z8_c312_has_no_r3d(self):
        if not Z8_EG.is_file():
            raise unittest.SkipTest("Z8 EG unavailable")
        data = Z8_EG.read_bytes()
        self.assertEqual(data.count(b"NR3D"), 0)
        self.assertEqual(data.count(b"R3D"), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
