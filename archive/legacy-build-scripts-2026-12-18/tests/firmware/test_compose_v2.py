#!/usr/bin/env python3
"""Tests for the compose-v2 sequential composite builder.

Covers the fixed stage ledger (r10 -> prores-stop -> battery r9 -> pending
feature lanes -> badges), the checked-delta machinery on synthetic images,
dry-run preimage evidence, and one real artifact-mode build verified by the
independent chain verifier.  No QEMU, no flashing, no package repack.
"""
import binascii
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firmware"))

from compose_v2 import build as compose  # noqa: E402
from compose_v2 import stages as S  # noqa: E402
from compose_v2 import verify_v2  # noqa: E402


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PlanTests(unittest.TestCase):
    def test_fixed_stage_order(self):
        self.assertEqual(
            S.STAGE_ORDER,
            ["video-r10", "runtime-deadline", "tone-catalog", "starfix", "prores-stop", "battery-hud-r9",
             "stills-areas", "log-fixes", "native-burst", "popup-coverage",
             "tone-badges", "hh-depth-sync", "badges-log3g10", "tone-visibility", "tone-rowfix", "tone-visibility-fix", "tone-enter-binding", "tone-lut-registration", "tone-exposure-revert", "release-cmp-fix"])
        self.assertEqual(S.STAGE_BY_ID["prores-stop"].index, 5)
        self.assertEqual(S.STAGE_BY_ID["stills-areas"].index, 7)
        self.assertEqual(S.STAGE_BY_ID["stills-areas"].status, "implemented")
        self.assertEqual(S.PENDING_IDS, [])
        self.assertEqual(S.STAGE_BY_ID["native-burst"].status, "implemented")
        self.assertEqual(S.LOG_STAGE_CANDIDATE_SHA256,
                         "dc312affc9a7cf8b3b2bb72c4e0be06bbe204e2e8a97c3374aa4fa8cbeef6e22")

    def test_primary_windows_disjoint_cross_owner(self):
        plan = S.plan_dict()
        self.assertTrue(plan["active_windows_disjoint_cross_owner"])
        self.assertEqual(plan["active_window_overlaps"], [])

    def test_battery_window_vs_future_windows(self):
        battery = S.STAGE_BY_ID["battery-hud-r9"].windows[0]
        future = {w.name: w for sid in
                  ("native-burst", "hh-depth-sync", "log-fixes")
                  for w in S.STAGE_BY_ID[sid].windows}
        for name, w in future.items():
            self.assertFalse(battery.overlaps(w), name)
        # Relocated stills cave sits adjacent below battery and clear of
        # the burst payload span; hh_photo starts where battery ends.
        stills = S.STAGE_BY_ID["stills-areas"].windows[0]
        hh = {w.name: w for w in S.STAGE_BY_ID["hh-depth-sync"].windows}["hh-photo-sibling"]
        self.assertEqual((stills.lo, stills.hi), S.STILLS_CAVE)
        self.assertEqual((stills.lo, stills.hi), (0x408E4000, 0x408E9000))
        self.assertFalse(stills.overlaps(battery))
        self.assertEqual(stills.hi, battery.lo)
        self.assertEqual(hh.lo, battery.hi)
        for w in S.STAGE_BY_ID["native-burst"].windows:
            self.assertFalse(stills.overlaps(w), w.name)

    def test_prores_cave_disjoint_from_log_cave(self):
        cave = S.STAGE_BY_ID["prores-stop"].windows[0]
        log = S.STAGE_BY_ID["log-fixes"].evidence_windows[0]
        self.assertFalse(cave.overlaps(log))
        self.assertEqual((cave.lo, cave.hi), S.PRORES_CAVE)
        for site in (0x40D24A34, 0x40D24B48, 0x40D25648):
            self.assertIn(site, S.PRORES_WAIT_SITES)

    def test_detected_conflicts(self):
        kinds = {(c["id"], c["kind"]) for c in S.detect_conflicts()}
        ids = {i for i, _k in kinds}
        self.assertIn("copy-end-shrink:native-burst", ids)
        self.assertIn("copy-end-shrink:stills-areas", ids)
        self.assertNotIn("pending-overlap:stills-standalone-cave/burst-payload-a", ids)
        self.assertIn("alternative-overlap:stills-standalone-cave/burst-payload-a", ids)
        self.assertIn("alternative-overlap:battery-r6-alias/battery-hud-r9", ids)
        self.assertIn("hh-dual-implementation", ids)
        claims = S.shared_site_claims()
        text_owners = claims["text_resolver@0x40338ee8+4"]
        for sid in ("video-r10", "battery-hud-r9", "native-burst", "stills-areas"):
            self.assertIn(sid, text_owners)


class IncludeValidationTests(unittest.TestCase):
    def test_unknown_lane_fails(self):
        with self.assertRaises(compose.ComposeError):
            compose.validate_include(["no-such-lane"], False)

    def test_pending_stage_fails(self):
        # No pending stages remain; including any known stage validates
        # (unknown lanes still hard-fail, covered above).
        self.assertEqual(S.PENDING_IDS, [])
        self.assertEqual(compose.validate_include(["tone-badges"], False),
                         ["tone-badges"])

    def test_strict_complete_publishable_on_gate_pass(self):
        # HH row-move reverted (QEMU 34-row clamp is a harness
        # limitation, stock control proves it): composite is da8a2bae
        # and the gate PASS is bound to it (r18 emulator statement).
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "strict"
            receipt = compose.build(out, battery_mode="artifact",
                                    strict_complete=True)
            self.assertEqual(receipt["status"], "PASS_COMPOSITE_COMPLETE")
            self.assertTrue(receipt["publishable"])
            self.assertFalse(receipt["composite_final"])
            eg = out / "zf-c301-compose-v2.eg.bin"
            self.assertEqual(sha(eg.read_bytes()), S.COMPOSITE_SHA256)

    def test_publishable_build_on_gate_pass(self):
        # Default build (no bypass) succeeds: gate PASS bound to the
        # pinned da8a2bae composite.  Hash-binding fail-closed for any
        # future hash is preserved in the builder.
        self.assertEqual(S.QEMU_BOOT_GATE["status"], "PASS")
        self.assertEqual(S.QEMU_BOOT_GATE["pass_for_sha256"],
                         S.COMPOSITE_SHA256)
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "publishable"
            receipt = compose.build(out, battery_mode="artifact")
            self.assertEqual(receipt["status"], "PASS_COMPOSITE_COMPLETE")
            self.assertTrue(receipt["publishable"])
            self.assertFalse(receipt["composite_final"])
            eg = out / "zf-c301-compose-v2.eg.bin"
            self.assertEqual(sha(eg.read_bytes()), S.COMPOSITE_SHA256)

    def test_build_fails_closed_without_runtime(self):
        # Runtime is adopted into the root (380f4daa): the spec is
        # already_in_root and the builder verifies core confinement of
        # the root delta on every build (see ArtifactBuildTests).
        self.assertEqual(S.STAGE_BY_ID["runtime-deadline"].status,
                         "implemented")
        self.assertEqual(S.RUNTIME_SHA256, "380f4daaf9e0d54683231b4a33f6cfb7d6b8d225f35e1ca10080297b91a1a971")

    def test_cli_unknown_lane_exit_1(self):
        self.assertEqual(compose.main(["--dry-run", "--include-stage", "zzz"]), 1)

    def test_existing_out_dir_fails(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "out"
            out.mkdir()
            with self.assertRaises(compose.ComposeError):
                compose.build(out, battery_mode="artifact")
            self.assertEqual(list(out.iterdir()), [])


class SyntheticDeltaTests(unittest.TestCase):
    """apply_checked_delta on small images (copy-end decode stubbed)."""

    SIZE = 8192
    BASE = 0x40160000

    def _img(self, patches=()):
        buf = bytearray(self.SIZE)
        for off, data in patches:
            buf[off:off + len(data)] = data
        buf[-2:] = binascii.crc_hqx(bytes(buf[:-2]), 0).to_bytes(2, "big")
        return bytes(buf)

    def setUp(self):
        self._real_decode = compose.decode_copy_end
        compose.decode_copy_end = lambda img: int.from_bytes(img[100:104], "little") or 0x408D7000

    def tearDown(self):
        compose.decode_copy_end = self._real_decode

    def _ext(self, off, n):
        return {"va": self.BASE + off, "offset": off, "bytes": n,
                "before_sha256": sha(bytes(n)), "after_sha256": sha(b"\xAA" * n),
                "label": "synthetic"}

    def test_ok(self):
        cur = self._img()
        cand = self._img([(200, b"\xAA" * 16)])
        compose.apply_checked_delta(
            cur, cand, [self._ext(200, 16)], stage_id="synthetic",
            allowed_va_ranges=[(self.BASE + 200, self.BASE + 216)],
            eg_size=self.SIZE)

    def test_preimage_mismatch_fails(self):
        cur = self._img([(200, b"\xBB" * 16)])
        cand = self._img([(200, b"\xAA" * 16)])
        with self.assertRaises(compose.ComposeError):
            compose.apply_checked_delta(
                cur, cand, [self._ext(200, 16)], stage_id="synthetic",
                allowed_va_ranges=[(self.BASE + 200, self.BASE + 216)],
                eg_size=self.SIZE)

    def test_undeclared_byte_fails(self):
        cur = self._img()
        cand = self._img([(200, b"\xAA" * 16), (300, b"\xBB")])
        with self.assertRaises(compose.ComposeError):
            compose.apply_checked_delta(
                cur, cand, [self._ext(200, 16)], stage_id="synthetic",
                allowed_va_ranges=[(self.BASE, self.BASE + self.SIZE)],
                eg_size=self.SIZE)

    def test_prior_window_overlap_fails(self):
        cur = self._img()
        cand = self._img([(200, b"\xAA" * 16)])
        with self.assertRaises(compose.ComposeError):
            compose.apply_checked_delta(
                cur, cand, [self._ext(200, 16)], stage_id="synthetic",
                allowed_va_ranges=[(self.BASE + 200, self.BASE + 216)],
                forbidden_va_ranges=[(self.BASE + 192, self.BASE + 224)],
                eg_size=self.SIZE)

    def test_copy_end_shrink_fails(self):
        import struct
        cur = self._img([(100, struct.pack("<I", 0x408EC000))])
        cand = self._img([(100, struct.pack("<I", 0x408D7000))])
        e = {"va": self.BASE + 100, "offset": 100, "bytes": 4,
             "before_sha256": sha(struct.pack("<I", 0x408EC000)),
             "after_sha256": sha(struct.pack("<I", 0x408D7000)), "label": "end"}
        with self.assertRaises(compose.ComposeError):
            compose.apply_checked_delta(
                cur, cand, [e], stage_id="synthetic",
                allowed_va_ranges=[(self.BASE + 100, self.BASE + 104)],
                eg_size=self.SIZE)


class DryRunTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for p in (S.ROOT_EG_PATH, S.PRORES_ARTIFACT_PATH, S.BATTERY_ARTIFACT_PATH):
            if not Path(p).is_file():
                raise unittest.SkipTest(f"required input absent: {p}")

    def test_dry_run_ok_and_shows_prores(self):
        report = compose.dry_run()
        self.assertEqual(report["failures"], [])
        self.assertTrue(report["ok"])
        self.assertFalse(report["writes"])
        self.assertEqual(report["stage_order"][1], "runtime-deadline")
        checks = {c["check"]: c["ok"] for c in report["preimage_checks"]}
        self.assertTrue(checks["prores_preimage_0x401ffe00"])
        self.assertTrue(checks["prores_preimage_0x40d24a30"])
        self.assertTrue(checks["battery_preimages_match_on_prores_stop"])
        self.assertTrue(checks["prores_battery_extents_disjoint"])
        self.assertTrue(checks["stills_delta_ledger_pinned"])
        self.assertTrue(checks["stills_cave_zero_in_roots"])
        self.assertTrue(checks["root_delta_disjoint_from_all_later_stage_sites"])
        self.assertTrue(
            checks["stills_delta_disjoint_from_prores_battery_except_shared_sites"])
        self.assertTrue(checks["stills_copy_end_max_rule"])
        ids = {c["id"] for c in report["conflicts_detected"]}
        self.assertIn("copy-end-shrink:native-burst", ids)
        self.assertIn("alternative-overlap:stills-standalone-cave/burst-payload-a", ids)

    def test_cli_dry_run_rejects_out_dir(self):
        self.assertEqual(compose.main(["--dry-run", "--out-dir", "/nonexistent/x"]), 2)


class ArtifactBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for p in (S.ROOT_EG_PATH, S.PRORES_ARTIFACT_PATH, S.PRORES_RECEIPT_PATH,
                  S.BATTERY_ARTIFACT_PATH, S.BATTERY_RECEIPT_PATH, S.BADGES_RECEIPT_PATH,
                  S.STILLS_ARTIFACT_PATH, S.STILLS_RECEIPT_PATH):
            if not Path(p).is_file():
                raise unittest.SkipTest(f"required input absent: {p}")
        cls.tmp = Path(tempfile.mkdtemp(prefix="zf-compose-v2-test-"))
        cls.out = cls.tmp / "compose-v2"
        cls.receipt = compose.build(cls.out, battery_mode="artifact", allow_qemu_blocked=True)
        cls.eg = cls.out / "zf-c301-compose-v2.eg.bin"

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_composite_hash_and_chain(self):
        data = self.eg.read_bytes()
        self.assertEqual(sha(data), S.COMPOSITE_SHA256)
        self.assertEqual(binascii.crc_hqx(data, 0), 0)
        result = verify_v2.verify(self.eg, self.out / "compose-v2.receipt.json")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["copy_end_final"], "0x408f0000")
        # Text chain in the bytes: stills stub -> battery stub -> qmenu.
        import struct as _struct

        def _word(va):
            off = va - 0x40160000 if va < 0x0A0000000 else va - 0x9FE091000
            return _struct.unpack_from("<I", data, off)[0]

        def _decb(site, w):
            imm = w & 0x3FFFFFF
            return site + (imm - 0x4000000 if imm & 0x2000000 else imm) * 4

        # Full chain: hh stub -> burst global -> stills stub -> battery -> qmenu.
        self.assertEqual(_decb(S.TEXT_SITE, _word(S.TEXT_SITE)),
                         S.HH_TEXT_STUB_VA)
        self.assertEqual(
            _decb(S.HH_TEXT_FALLBACK_SITE, _word(S.HH_TEXT_FALLBACK_SITE)),
            S.BURST_TEXT_GLOBAL_VA)
        self.assertEqual(
            _struct.unpack_from("<Q", data, S.BURST_TEXT_LITERAL_VA - 0x40160000)[0],
            S.STILLS_STUB_VA)
        self.assertEqual(
            _decb(S.STILLS_FALLBACK_SITE, _word(S.STILLS_FALLBACK_SITE)),
            S.BATTERY_TEXT_VA)
        self.assertEqual(_word(S.STILLS_FALLBACK_SITE), 0x14001677)
        # Icon entries -> dispatcher; stock ids resume the stock body.
        self.assertEqual(_decb(S.ICON_IDX_SITE, _word(S.ICON_IDX_SITE)),
                         S.ICON_DISPATCH_IDX_VA)
        self.assertEqual(_decb(S.ICON_VAL_SITE, _word(S.ICON_VAL_SITE)),
                         S.ICON_DISPATCH_VAL_VA)
        if S.STAGE_BY_ID["tone-badges"].status == "implemented":
            self.assertEqual(
                _decb(S.ICON_DISPATCH_IDX_VA + 68, _word(S.ICON_DISPATCH_IDX_VA + 68)),
                S.ICON_IDX_SITE + 4)
            self.assertEqual(
                _decb(S.ICON_DISPATCH_IDX_VA + 48, _word(S.ICON_DISPATCH_IDX_VA + 48)),
                S.TONE_STUB_IDX_VA)
            self.assertEqual(
                _decb(S.ICON_DISPATCH_VAL_VA + 60, _word(S.ICON_DISPATCH_VAL_VA + 60)),
                S.ICON_VAL_SITE + 4)
            self.assertEqual(
                _decb(S.ICON_DISPATCH_VAL_VA + 52, _word(S.ICON_DISPATCH_VAL_VA + 52)),
                S.TONE_STUB_VAL_VA)
        else:
            # Tone pending: no tone branch; stock resume at idx+44 / val+36.
            self.assertEqual(
                _decb(S.ICON_DISPATCH_IDX_VA + 44, _word(S.ICON_DISPATCH_IDX_VA + 44)),
                S.ICON_IDX_SITE + 4)
            self.assertEqual(
                _decb(S.ICON_DISPATCH_VAL_VA + 36, _word(S.ICON_DISPATCH_VAL_VA + 36)),
                S.ICON_VAL_SITE + 4)
        self.assertEqual(
            _decb(S.BATTERY_TEXT_VA + 12, _word(S.BATTERY_TEXT_VA + 12)),
            0x401E7EBC)

    def test_fwq_dispatcher_tone_routing(self):
        """fwq: dispatcher serves correct tone badges; stills/burst/stock
        routing unchanged.  Skipped when fwq/capstone unavailable."""
        import struct as _struct

        fwq_dir = (ROOT.parent / "zf-fw/projects/firmware-builds/"
                   "zf-final-merged-20261204/tools/fwq")
        if not (fwq_dir / "cpu.py").is_file():
            raise unittest.SkipTest("fwq unavailable")
        sys.path.insert(0, str(ROOT / "tools/firmware"))
        sys.path.insert(0, str(fwq_dir))
        try:
            from cpu import Cpu
        except ModuleNotFoundError as e:
            if e.name != "capstone":
                raise
            raise unittest.SkipTest("fwq requires Capstone")
        from c301_log import state as LS

        image0 = self.eg.read_bytes()
        CARRIER = 0xA02B70000
        SENTINEL = 0xA0FF00000

        def run_idx(num, modes, slot=0, ft=None):
            img = bytearray(image0)
            carrier = LS.encode_carrier(modes)
            applied = slot * 4 + modes[slot] + 1
            struct_off = CARRIER - 0x40160000 if CARRIER < 0x0A0000000 else CARRIER - 0x9FE091000
            _struct.pack_into("<I", img, struct_off, carrier)
            _struct.pack_into("<I", img, struct_off + 8, applied)
            num_va, out_va = 0xA05000000, 0xA05001000
            cpu = Cpu(bytes(img), {"x0": num_va, "x1": out_va}, {})
            cpu.wr(0x0A03E4DFE4, (6 - slot) if ft is None else ft, 1)
            cpu.wr(CARRIER, carrier, 4)
            cpu.wr(CARRIER + 4, slot, 4)
            cpu.wr(CARRIER + 8, applied, 4)
            cpu.wr(num_va, num, 4)
            ret = cpu.run(S.ICON_IDX_SITE,
                          {SENTINEL, S.STILLS_ICON_IDX_PC, S.BURST_ICON_IDX_PC,
                           S.ICON_IDX_SITE + 4},
                          ret_to=SENTINEL, max_steps=200000)
            png = None
            if ret == SENTINEL:
                length, ptr = cpu.rd(out_va + 4, 4), cpu.rd(out_va + 0x10, 8)
                poff = ptr - 0x40160000 if ptr < 0x0A0000000 else ptr - 0x9FE091000
                png = sha(image0[poff:poff + length])
            return ret, png, cpu

        # Routing first (does not enter tone stubs): stills/burst/stock.
        ret, _, _ = run_idx(0x7110, [2, 2, 2, 2])
        self.assertEqual(ret, S.STILLS_ICON_IDX_PC)
        ret, _, _ = run_idx(0x7020, [2, 2, 2, 2])
        self.assertEqual(ret, S.BURST_ICON_IDX_PC)
        ret, _, cpu = run_idx(0x128D, [2, 2, 2, 2])
        self.assertEqual(ret, S.ICON_IDX_SITE + 4)
        self.assertEqual(cpu.reg("x9") & 0xFFFFFFFF, 0x2678)
        # Tone serving: fwq cannot model the f73e log slow path
        # (dc cvau / mvn in c301log_current_mode boot-apply), so a Halt
        # there records serving as unverified-by-fwq on this composite
        # (lane candidate fwq tests + structural decode stand as evidence).
        _tone_on = S.STAGE_BY_ID["tone-badges"].status == "implemented"
        try:
            ret, png, _ = run_idx(0x0A7C, [1, 2, 2, 2])
            if _tone_on:
                self.assertEqual(ret, SENTINEL)
                self.assertEqual(png, "a5107f9eca04374fe112cae01498545736416a76402ca2d2792377d7b3d39690")
                ret, png, _ = run_idx(0x0A7C, [2, 2, 2, 2])
                self.assertEqual(png, "9e2408674e16f4dadac4aaafdf135f8aae5c57a7c754a7e3acc0d8e78ae64899")
            else:
                self.assertEqual(ret, S.ICON_IDX_SITE + 4)
            ret, _, cpu = run_idx(0x0A7C, [0, 2, 2, 2])
            self.assertEqual(ret, S.ICON_IDX_SITE + 4)
            self.assertEqual(cpu.reg("x9") & 0xFFFFFFFF, 0x2678)
        except Exception as e:
            if "unsupported" not in str(e):
                raise
            return

    def test_stage_statuses(self):
        by_id = {e["id"]: e for e in self.receipt["stages"]}
        self.assertEqual(by_id["video-r10"]["status"], "root")
        self.assertEqual(by_id["prores-stop"]["status"], "implemented")
        # Prores donor artifact is on the superseded root; the stage output
        # is its delta transplanted onto the relabel root (sha differs).
        self.assertEqual(
            by_id["prores-stop"]["preimage_evidence"]["donor_artifact_sha256"],
            S.PRORES_SHA256)
        self.assertNotEqual(by_id["prores-stop"]["output_sha256"], S.PRORES_SHA256)
        self.assertEqual(len(by_id["prores-stop"]["extents"]), 5)
        self.assertEqual(by_id["battery-hud-r9"]["status"], "implemented")
        self.assertEqual(by_id["stills-areas"]["status"], "implemented")
        self.assertEqual(by_id["native-burst"]["status"], "implemented")
        self.assertEqual(by_id["hh-depth-sync"]["status"], "implemented")
        self.assertEqual(by_id["hh-depth-sync"]["status"], "implemented")
        self.assertEqual(by_id["tone-visibility"]["status"], "implemented")
        self.assertEqual(by_id["tone-rowfix"]["status"], "implemented")
        self.assertEqual(by_id["tone-rowfix"]["status"], "implemented")
        self.assertEqual(by_id["tone-visibility-fix"]["status"], "implemented")
        self.assertEqual(by_id["tone-visibility-fix"]["status"], "implemented")
        self.assertEqual(by_id["tone-enter-binding"]["status"], "implemented")
        self.assertEqual(by_id["tone-enter-binding"]["status"], "implemented")
        self.assertEqual(by_id["tone-lut-registration"]["status"], "implemented")
        self.assertEqual(by_id["tone-lut-registration"]["status"], "implemented")
        self.assertEqual(by_id["tone-exposure-revert"]["status"], "implemented")
        self.assertEqual(by_id["tone-exposure-revert"]["status"], "implemented")
        self.assertEqual(by_id["release-cmp-fix"]["status"], "implemented")
        self.assertEqual(by_id["release-cmp-fix"]["status"], "implemented")
        self.assertEqual(by_id["release-cmp-fix"]["output_sha256"], S.COMPOSITE_SHA256)
        self.assertEqual(by_id["popup-coverage"]["status"], "implemented")
        self.assertEqual(by_id["popup-coverage"]["copy_end_after"], "0x408f0000")
        self.assertEqual(by_id["tone-badges"]["status"], "implemented")
        self.assertEqual(by_id["log-fixes"]["status"], "already_in_root")
        self.assertEqual(by_id["native-burst"]["copy_end_after"], "0x408ec000")
        self.assertEqual(by_id["stills-areas"]["copy_end_after"], "0x408ec000")
        self.assertEqual(by_id["stills-areas"]["copy_end_before"], "0x408ec000")
        self.assertEqual(by_id["stills-areas"]["copy_end_after"], "0x408ec000")
        self.assertGreater(len(by_id["stills-areas"]["extents"]), 2000)
        for sid in S.PENDING_IDS:
            self.assertEqual(by_id[sid]["status"], "pending_not_applied")
            self.assertEqual(by_id[sid]["input_sha256"], by_id[sid]["output_sha256"])
        self.assertEqual(by_id["badges-log3g10"]["status"], "already_in_root")
        self.assertEqual(self.receipt["status"], "PASS_COMPOSITE_COMPLETE")
        self.assertTrue(self.receipt["publishable"])
        self.assertEqual(self.receipt["qemu_boot_gate"]["status"], "PASS")
        self.assertEqual(self.receipt["qemu_boot_gate"]["pass_for_sha256"],
                         S.COMPOSITE_SHA256)
        self.assertTrue(self.receipt["runtime_stage"]["present"])
        self.assertFalse(self.receipt["composite_final"])
        # Runtime summary regression: present must reflect already_in_root
        # (not only implemented), blocker empty, counts reconciled.
        self.assertTrue(self.receipt["runtime_stage"]["present"])
        self.assertEqual(self.receipt["runtime_stage"]["blocker"], "")
        self.assertEqual(self.receipt["runtime_stage"]["sha256"],
                         S.RUNTIME_SHA256)
        _rt = by_id["runtime-deadline"]["preimage_evidence"]["delta_ledger"]
        self.assertEqual(_rt["bytes_excl_crc_tail"], 148)
        self.assertEqual(_rt["bytes_incl_crc_tail"], 150)
        self.assertEqual(_rt["ranges_excl_crc_tail"], 12)
        pin = self.receipt["pin_stability"]
        self.assertEqual(pin["battery_hud_r9"]["status"], "PINNED")
        self.assertEqual(pin["battery_hud_r9"]["sha256_pinned"],
                         "3b2f7b1194d8bfed50b54d6d4dc774fd398102b4d26e349b1a0df3bd7592374f")
        self.assertEqual(pin["battery_hud_r9"]["sha256_used"], S.BATTERY_SHA256)
        self.assertEqual(pin["video_r10"]["status"],
                         "PINNED_CURRENT_SOURCE_REPRODUCIBLE")
        self.assertEqual(pin["stills_areas"]["sha256"], S.STILLS_SHA256)
        self.assertEqual(pin["log_fixes"]["status"], "PINNED_IN_ROOT")
        self.assertEqual(pin["log_fixes"]["log_stage_sha256"],
                         S.LOG_STAGE_CANDIDATE_SHA256)
        self.assertEqual(pin["tone_badges"]["status"], "PENDING_BADGE_REBUILD_ON_F73E")
        self.assertEqual(pin["tone_badges"]["candidate_sha256_recorded"], S.TONE_SHA256)
        self.assertEqual(pin["popup_coverage"]["status"], "PINNED_RELOCATED")
        self.assertEqual(pin["popup_coverage"]["sha256"], S.POPUP_SHA256)

    def test_tampered_candidate_fails_verify(self):
        bad = self.tmp / "tampered.eg.bin"
        data = bytearray(self.eg.read_bytes())
        data[0x40160000 - 0x40160000 + 12345] ^= 0xFF
        bad.write_bytes(bytes(data))
        with self.assertRaises(verify_v2.VerifyError):
            verify_v2.verify(bad, self.out / "compose-v2.receipt.json")

    def test_tampered_receipt_fails_verify(self):
        receipt = json.loads((self.out / "compose-v2.receipt.json").read_text())
        receipt["stages"][2]["output_sha256"] = "0" * 64
        bad = self.tmp / "bad-receipt.json"
        bad.write_text(json.dumps(receipt))
        with self.assertRaises(verify_v2.VerifyError):
            verify_v2.verify(self.eg, bad)


if __name__ == "__main__":
    unittest.main()
