#!/usr/bin/env python3
"""Host tests: PNG decoding + icon-id-per-feature/tier contracts.

Run:  python3 -m unittest firmware.c301_badges.test_badges   (from
tools/firmware/) or simply execute this file.  EG-dependent tests use
ZF_C301_BADGES_E4 / ZF_C301_BADGES_R10 / ZF_C301_ZR_EG env vars, falling
back to the verified release-chain paths; missing files skip, they do
not fail.
"""
from __future__ import annotations

import os
import struct
import sys
import unittest
from pathlib import Path

if (__package__ or "") in ("", None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from firmware.c301_badges import model as M, pngdec, preimage as P
else:
    from . import model as M, pngdec, preimage as P

ZR_DEFAULT = "~/GitHub/zf-fw/projects/legacy-builds/analysis/zr200/eg2210_0200i0.b"
E4_DEFAULT = ("~/GitHub/zf-fw/projects/firmware-builds/"
              "zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin")
R10_DEFAULT = ("~/GitHub/zf-fw/build/zf-c301-release-20261208/"
               "firmware-native-raw-grade-r10/zf-final-merged.eg.bin")


def _load(env, default):
    p = Path(os.environ.get(env, default))
    return p.read_bytes() if p.exists() else None


class ModelTests(unittest.TestCase):
    def test_praw_hq_starred_standard_plain(self):
        for plain, starred in M.PRAW_PAIRS:
            self.assertEqual(M.icon_for(M.PRAW_PAIRS, "praw", 0, plain), starred)
            self.assertEqual(M.icon_for(M.PRAW_PAIRS, "praw", 1, plain), plain)
            self.assertEqual(M.icon_for(M.PRAW_PAIRS, "praw", 1, starred), plain)

    def test_pr422_hq_and_422_starred_lt_proxy_plain(self):
        for plain, starred in M.PR422_PAIRS:
            for grade, want_star in ((0, True), (1, True), (2, False), (3, False)):
                self.assertEqual(M.icon_for(M.PR422_PAIRS, "pr422", grade, starred),
                                 starred if want_star else plain)

    def test_nraw_high_fine_starred_normal_basic_plain(self):
        for tier, want_star in enumerate((True, True, False, False)):
            self.assertEqual(M.starred_for("nraw", tier), want_star)

    def test_pair_census_and_distinctness(self):
        self.assertEqual((len(M.PRAW_PAIRS), len(M.PR422_PAIRS)), (27, 30))
        for pairs in (M.PRAW_PAIRS, M.PR422_PAIRS):
            flat = [x for pair in pairs for x in pair]
            self.assertTrue(all(a != b for a, b in pairs))
            self.assertTrue(all(0 < x < 0x2000 for x in flat))  # stock catalog only
        self.assertEqual(len(M.Z52_4K_MAP), 36)
        self.assertEqual(len(set(M.Z52_4K_MAP)), 36)
        # No virtual ids anywhere in this lane's mapping.
        self.assertNotIn(M.R3D_VIRTUAL_ID,
                         [x for pair in M.PRAW_PAIRS + M.PR422_PAIRS for x in pair])

    def test_ft_summary_contract(self):
        # ft1..ft6 entries, ft7/ft8 spare zero; bound stays cmp w8,#5 so an
        # ft7 value falls through to 0x128D -- never to a virtual R3D id.
        self.assertEqual(M.FT_ICON_ENTRIES, (0x128C, 0x128D, 0x128E, 0x128F, 0x1644, 0x1645))
        self.assertEqual(M.FT7_SLOT_VA, M.FT_ICON_TABLE + 24)


class ZrDonorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.zr = _load("ZF_C301_ZR_EG", ZR_DEFAULT)
        if cls.zr is None:
            raise unittest.SkipTest("ZR donor EG not found")

    def test_log_pngs_decode_and_hash(self):
        import hashlib
        for icon_id, dims, sha in (
                (M.LOG_ZR_FILL_ID, (64, 32), M.LOG_FILL_SHA256),
                (M.LOG_ZR_OUTLINE_ID, (68, 36), M.LOG_OUTLINE_SHA256)):
            png = P.png_of(self.zr, icon_id, M.ZR_PNG_TABLE)
            self.assertEqual(hashlib.sha256(png).hexdigest(), sha)
            w, h, rows = pngdec.decode(png)
            self.assertEqual((w, h), dims)
            self.assertGreater(pngdec.ink_count(rows), 100)


class EgTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e4 = _load("ZF_C301_BADGES_E4", E4_DEFAULT)
        cls.r10 = _load("ZF_C301_BADGES_R10", R10_DEFAULT)
        if cls.e4 is None and cls.r10 is None:
            raise unittest.SkipTest("no supported EG found")

    def test_ft_table_stock_in_both(self):
        for img in (self.e4, self.r10):
            if img is not None:
                P.check_ft_summary(img)

    def test_log_descriptors(self):
        if self.e4 is not None:
            P.check_log_stock(self.e4)
        if self.r10 is not None:
            from firmware.c301_badges import build as B
            zr = _load("ZF_C301_ZR_EG", ZR_DEFAULT)
            if zr is not None:
                fill, outline = B.zr_log_pngs(zr)
                P.check_log_installed(self.r10, fill, outline)
                P.check_r10_badges(self.r10)

    def test_all_pair_pngs_decode_same_dims(self):
        img = self.r10 or self.e4
        for pairs in (M.PRAW_PAIRS, M.PR422_PAIRS):
            for plain, starred in pairs:
                wa, ha, ra = pngdec.decode(P.png_of(img, plain))
                wb, hb, rb = pngdec.decode(P.png_of(img, starred))
                self.assertEqual((wa, ha), (wb, hb), (plain, starred))
                self.assertNotEqual(ra, rb)


class StarfixTests(unittest.TestCase):
    def test_starred_suffix_mechanism(self):
        from firmware.c301_badges import starfix as SF
        self.assertEqual(SF.starred("ProRes RAW HQ"), "ProRes RAW HQ\u2605")
        with self.assertRaises(ValueError):
            SF.starred("already\u2605")

    def test_starfix_build_on_r10_if_present(self):
        img = _load("ZF_C301_BADGES_R10", R10_DEFAULT)
        if img is None:
            raise unittest.SkipTest("r10 EG not found")
        from firmware.c301_badges import starfix as SF
        candidate, receipt = SF.build_image(img)
        SF.verify(img, candidate, receipt)
        self.assertEqual(receipt["diff_bytes_vs_base"], 1166)
        # slot2 (LT) correction + starred slots decode from candidate
        def rd(va, n):
            return candidate[va - M.EG_BASE:va - M.EG_BASE + n]
        va, ln = struct.unpack_from("<II", rd(0x42968A00 + 0x20 + (1 * 8 + 3) * 8, 8))
        self.assertEqual(rd(va, ln).decode("utf-16le"), "ProRes 422\u2605")
        va, ln = struct.unpack_from("<II", rd(0x42968A00 + 0x20 + (1 * 8 + 2) * 8, 8))
        self.assertEqual(rd(va, ln).decode("utf-16le"), "ProRes 422 LT")


class StarfixNewRootTests(unittest.TestCase):
    def _check_root(self, env, default, expect_diff):
        img = _load(env, default)
        if img is None:
            raise unittest.SkipTest(f"{env} EG not found")
        from firmware.c301_badges import starfix as SF
        candidate, receipt = SF.build_image(img)
        SF.verify(img, candidate, receipt)
        self.assertEqual(receipt["diff_bytes_vs_base"], expect_diff)
        self.assertFalse(receipt["label_swap_corrected_here"])

    def test_starfix_on_95cb_root(self):
        self._check_root(
            "ZF_C301_BADGES_95CB",
            "~/GitHub/zf-fw/build/zf-c301-release-20261208/"
            "log-fix-r1/merged1/zf-final-merged.eg.bin", 1108)

    def test_starfix_on_a327_runtime_r5_root(self):
        self._check_root(
            "ZF_C301_BADGES_A327",
            "~/GitHub/zf-fw/build/zf-c301-release-20261208/"
            "v2-runtime-r5-95cb-r2/zf-c301-v2-runtime-r5.eg.bin", 1108)

    def test_starfix_on_2c956_canonical_root(self):
        self._check_root(
            "ZF_C301_BADGES_2C956",
            "~/GitHub/zf-fw/build/zf-c301-release-20261208/"
            "log-fix-r1/merged-v2a/zf-final-merged.eg.bin", 1108)


if __name__ == "__main__":
    unittest.main(verbosity=2)
