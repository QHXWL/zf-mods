#!/usr/bin/env python3
"""Persistence audit tests for Zf C3.01 v2 lineage (read-only).

Images: e4c9f54d (v2+lang baseline), 328cf259 (N-RAW+Log3G10),
55ad3598 (video r10, release-correct).  Missing images skip, never fake.
Run:  python3 -m unittest c301_persist.test_persist -v   (from tools/firmware)
"""
from __future__ import annotations

import os
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from c301_persist import model as M  # noqa: E402
from c301_persist.carriers import CARRIERS  # noqa: E402
from c301_persist.registry import EGImage  # noqa: E402

FW = Path(os.environ.get("ZF_FW", "~/GitHub/zf-fw"))
REL = FW / "build/zf-c301-release-20261208"
IMAGES = {
    "e4c9": FW / "projects/firmware-builds/zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin",
    "328c": REL / "phase1-video-r2/log/zf-nraw-z52-log3g10.eg.bin",
    "55ad": REL / "firmware-native-raw-grade-r10/zf-final-merged.eg.bin",
}
EXPECTED_SHA = {
    "e4c9": "e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9",
    "328c": "328cf259ef2eb54d85138ea799cbfa3e6ff6115815f252337491a9e53f76cca1",
    "55ad": "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a",
}

_cache = {}


def image(key: str) -> EGImage:
    if key not in _cache:
        _cache[key] = EGImage(IMAGES[key], name=key)
    return _cache[key]


def need(*keys):
    return unittest.skipUnless(all(IMAGES[k].exists() for k in keys),
                               f"missing image(s) {[str(IMAGES[k]) for k in keys if not IMAGES[k].exists()]}")


@need("e4c9", "328c", "55ad")
class RegistryIntegrityTests(unittest.TestCase):
    def test_registry_identical_across_v2_lineage(self):
        for name, spec in CARRIERS.items():
            rows = []
            for key in IMAGES:
                d = image(key).describe(spec["dsid"])
                self.assertTrue(d["registered"], f"{key} {name}")
                rows.append((d["desc_va"], d["type"], d["size"], d["ptr"],
                             d["aux"], d["rom_word"],
                             d["group_rec"]["flags28"]))
            self.assertEqual(len(set(rows)), 1, name)
            self.assertEqual(rows[0], (rows[0][0], spec["type"], spec["size"],
                                       spec["ptr"], spec["aux"], spec["rom"],
                                       spec["flags"]), name)

    def test_no_ptr_collisions(self):
        img = image("e4c9")
        seen = {}
        for name, spec in CARRIERS.items():
            owners = img.ptr_owners(spec["ptr"])
            self.assertEqual(len(owners), 1, f"{name} owners={owners}")
            self.assertNotIn(spec["ptr"], seen, name)
            seen[spec["ptr"]] = name

    def test_shared_carrier_padding_is_unowned(self):
        # E134 word: byte0 = item 0x25 (1B); bytes1..3 are padding;
        # next descriptor ptr must be E138 (no overlap into bytes1..3
        # from a neighbouring u32).
        img = image("e4c9")
        d25 = img.describe(0x02000E25)
        d26 = img.describe(0x02000E26)
        self.assertEqual((d25["type"], d25["size"], d25["ptr"]), (0, 1, 0x0A03E4E134))
        self.assertEqual(d26["ptr"], 0x0A03E4E138)

    def test_fallback_slots_have_no_bank_constructions(self):
        # Battery/HH replacement slots chosen in REPORT F3/F4: no stock
        # movz+movk DSID construction (any bank) in the e4c9 code region.
        img = image("e4c9")
        for low in (0x0E62, 0x0412):
            cons = [c for c in img.dsid_constructions(low)
                    if c["bank"] is not None]
            self.assertEqual(cons, [], f"low16 {low:#06x}: {cons[:3]}")

    def test_battery_and_hh_slots_are_not_dormant(self):
        # Stock bank-alias consumers exist for E5E (bank7) and 040B (bank3).
        img = image("e4c9")
        e5e = [c for c in img.dsid_constructions(0x0E5E) if c["bank"] == 0x700]
        self.assertTrue(e5e)
        b3 = [c for c in img.dsid_constructions(0x040B) if c["bank"] == 0x300]
        self.assertTrue(b3)

    def test_group_flag_census_bit1_is_special_record_set(self):
        img = image("e4c9")
        census = img.group_flag_census()
        self.assertEqual(set(census[3]),
                         {0x08, 0x10, 0x2F, 0x3C, 0x3E, 0x5C, 0x5E, 0x71, 0x72})
        self.assertIn(0x0E, census[1])
        self.assertIn(0x04, census[1])
        self.assertIn(0x19, census[1])
        self.assertIn(0x47, census[1])


@need("55ad")
class Integrated55adTests(unittest.TestCase):
    def test_boot_hooks(self):
        img = image("55ad")
        self.assertEqual(img.bl_target(0x40FD8A68), 0x401EA530)   # og_persist_boot
        self.assertEqual(img.bl_target(0x40FD8EA4), 0x401EA550)   # og_persist_reinit

    def test_snor_save_sites(self):
        img = image("55ad")
        tgts = {}
        for lo, hi in [(0x401E0000, 0x40210000), (0x408D0000, 0x408F0000)]:
            for t, sites in img.branch_targets_in(lo, hi).items():
                tgts.setdefault(t, []).extend(sites)
        self.assertEqual(set(tgts.get(0x40FD920C, [])),
                         {0x401EA444, 0x401FFDF0, 0x408D62C0})

    def test_qm_literal_pools_point_at_e134(self):
        img = image("55ad")
        self.assertEqual(img.u64(0x408D6308), 0x0A03E4E134)  # qm_store/qm_hydrate
        self.assertEqual(img.u64(0x408D6300), 0x0A02BC5FE5)  # grade byte
        hits = img.literal_hits(0x0A03E4E134)
        self.assertIn(0x401EA7E8, hits)
        self.assertIn(0x408D6308, hits)


@need("e4c9", "328c")
class BaselineTests(unittest.TestCase):
    def test_stock_boot_sites(self):
        for key in ("e4c9", "328c"):
            img = image(key)
            self.assertEqual(img.bl_target(0x40FD8A68), 0x40FDD178, key)
            self.assertEqual(img.bl_target(0x40FD8EA4), 0x40FDD268, key)

    def test_no_custom_snor_save_callers(self):
        for key in ("e4c9", "328c"):
            img = image(key)
            tgts = img.branch_targets_in(0x401E0000, 0x40210000)
            self.assertNotIn(0x40FD920C, tgts, key)
            # cave P window is zero-filled in both baseline images
            self.assertEqual(img.read(0x401EA400, 0x400), bytes(0x400), key)

    def test_stock_snor_save_wrapper(self):
        img = image("e4c9")
        # 0x40FDA348: tbz w0,#0,ret ; b 0x40FD920C (dispatch-table entry)
        self.assertEqual(img.u32(0x40FDA348), 0x36000040)  # tbz w0,#0,ret
        self.assertEqual(img.bl_target(0x40FDA34C), 0x40FD920C)


class SharedCarrierModelTests(unittest.TestCase):
    def test_round_trip_all_fields(self):
        word = 1  # stock bool byte0=1, empty upper
        changed, word = M.qm_store(word, 2, 10)   # N-RAW tier 2 (Normal)
        self.assertEqual(changed, 1)
        changed, word = M.qm_store(word, 1, 0)    # ProRes422 grade 1
        self.assertEqual(changed, 1)
        changed, word = M.qm_store(word, 1, 12)   # ProResRAW on (synthetic)
        self.assertEqual(changed, 1)
        h = M.qm_hydrate(word)
        self.assertEqual((h["tier_nraw"], h["grade_pr422"], h["raw_proraw"]),
                         (2, 1, 1))
        self.assertTrue(h["valid"])

    def test_noop_store_reports_unchanged(self):
        word = M.qm_encode(tier=3, grade=2, raw=0)
        changed, word2 = M.qm_store(word, 3, 10)
        self.assertEqual((changed, word2), (0, word))

    def test_empty_tier0_is_noop(self):
        changed, word = M.qm_store(1, 0, 10)
        self.assertEqual((changed, word), (0, 1))

    def test_byte0_foreign_rejected(self):
        word = M.qm_encode(tier=1, byte0=2)
        changed, out = M.qm_store(word, 3, 10)
        self.assertEqual((changed, out), (0, word))

    def test_corrupt_crc_and_marker_rejected(self):
        good = M.qm_encode(tier=1, grade=1)
        bad_crc = good ^ (0xFF << 24)
        self.assertEqual(M.qm_store(bad_crc, 2, 10), (0, bad_crc))
        h = M.qm_hydrate(bad_crc)  # fail-closed defaults
        self.assertEqual((h["tier_nraw"], h["grade_pr422"]), (0, 0))
        self.assertFalse(h["valid"])
        bad_marker = (good & ~0xE00000) | (0x4000 << 8)  # payload bits13-15 wrong
        # recompute crc so only the marker check can reject it
        payload = (bad_marker >> 8) & 0xFFFF
        bad_marker = (bad_marker & 0x00FFFFFF) | (M.crc8(payload) << 24)
        self.assertEqual(M.qm_decode(bad_marker)[1], -1)

    def test_recording_refusal(self):
        word = M.qm_encode(tier=1)
        self.assertEqual(M.qm_store(word, 2, 10, recording=True), (0, word))


class LogCarrierModelTests(unittest.TestCase):
    def test_round_trip_and_independence(self):
        word = M.log_encode([0, 0, 0, 0], preserved=0)
        self.assertEqual(M.log_decode(word), (0, (0, 0, 0, 0)))
        ok, word = M.log_store(word, 1, 1)  # prraw -> S-Log3
        self.assertEqual(ok, 1)
        ok, word = M.log_store(word, 3, 2)  # h265 -> Log3G10
        self.assertEqual(ok, 1)
        self.assertEqual(M.log_hydrate(word), (0, 1, 0, 2))

    def test_malformed_rejected(self):
        good = M.log_encode([1, 2, 1, 0])
        for bad in (good ^ (1 << 24),          # CRC
                    good & ~(1 << 8) & 0xFFFFFFFF,  # version bit cleared
                    ):
            self.assertIsNone(M.log_decode(bad))
            self.assertEqual(M.log_hydrate(bad), (0, 0, 0, 0))
        # slot value 3 must decode-reject even with a correct CRC
        payload = (0b11 << 14) | (1 << 8) | 3
        w = (payload << 8) | (M.crc8(payload) << 24)
        self.assertIsNone(M.log_decode(w & 0xFFFFFFFF))

    def test_foreign_shared_word_rejected_by_log(self):
        word = M.qm_encode(tier=2, grade=1, raw=1)
        self.assertIsNone(M.log_decode(word))

    def test_recording_refusal(self):
        word = M.log_encode([0, 1, 0, 0])
        self.assertEqual(M.log_store(word, 1, 2, recording=True), (0, word))
        self.assertEqual(M.log_store(word, 9, 1), (0, word))
        self.assertEqual(M.log_store(word, 1, 3), (0, word))


if __name__ == "__main__":
    unittest.main(verbosity=2)
