#!/usr/bin/env python3
"""Cross-lane release invariants for the pinned Nikon Zf C3.01 candidates.

This file is the only cross-cutting test for the 2026-12-08 handoff.  It does
not rebuild a lane, does not run QEMU and does not touch any lane-owned source
or test.  It only reads the already-built artifacts under

    zf-fw/build/zf-c301-release-20261208/,

so it fails when a lane silently re-pins an image without updating its receipt.

Every assertion prints the path and hash it checked.  A missing artifact is
*reported and skipped*, never faked: the test only skips when every artifact it
needs is absent.  Present-but-wrong is always a failure.

Invariants
----------
(a) each pinned EG has the pinned SHA-256, is 79,144,343 bytes and has a
    CRC-16/XMODEM residue of 0;
(b) each candidate's receipt SHA-256 equals the bytes on disk;
(c) each receipt's changed-window list is non-overlapping and bounded by its
    declared cave/Window-2 endpoint;
(d) every derivative candidate has a receipt that declares its exact input
    hash, and that hash matches the parent image on disk;
(e) the top display WLM hash (and the size its own module.json declares);
(f) the phase-1 recovery package hash.
"""
from __future__ import annotations

import binascii
import hashlib
import json
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ZF_FW = Path(os.environ.get("ZF_FW", str(ROOT.parent / "zf-fw")))
BUILD = Path(os.environ.get(
    "ZF_C301_BUILD_ROOT",
    str(ZF_FW / "build" / "zf-c301-release-20261208")))

EG_BYTES = 79_144_343
STOCK_EG = ZF_FW / "firmware/qemu-inputs/eg2110_030100.bi"

# (label, path, pinned sha256) -- only artifacts whose path is known.
P1 = BUILD / "phase1-video-r2/package/candidate.eg.bin"
R4 = BUILD / "runtime-fix-r4/zf-c301-runtime-fix-r4.eg.bin"
BAT5 = BUILD / "battery-r5/zf-c301-phase1-battery.eg.bin"
BAT6 = BUILD / "battery-r6/zf-c301-phase1-battery.eg.bin"
MEGA = BUILD / "mega-runtime-r4-rebuild-r2/zf-c301-mega.eg.bin"
BAT7 = BUILD / "mega-runtime-r4-battery-r7/zf-c301-mega-runtime-r4-battery.eg.bin"
QUICK = BUILD / "mega-runtime-r4-battery-quick-r1/zf-c301-menu-catalog.eg.bin"
HH = BUILD / "mega-hh-photo-sync-r1/zf-c301-hh-photo.eg.bin"
R3D = BUILD / "phase1-r3d-exposed-r2/zf-c301-r3d-exposed.eg.bin"
STILLS = BUILD / "phase1-stills-seven-r3/zf-c301-stills.eg.bin"
LOG = BUILD / "mega-r2/lanes/log.eg.bin"

PINNED_EGS = [
    ("stock", STOCK_EG,
     "0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8"),
    ("phase1", P1,
     "6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e"),
    ("runtime-r4", R4,
     "cd670b434fb429136cc425c934552fd3fd5c4bc65e04a764bd0aa7488176ad0b"),
    ("battery-r5", BAT5,
     "8f878348a55e69db949b65f405615e0bfcb257b7e8d6133dd664d16bb3c09fad"),
    ("battery-r6", BAT6,
     "4aae6ba36b20fb9d65c3e203aacf5232e6c0671c358b7a215effd3bef0b3f673"),
    ("mega-r4", MEGA,
     "18fba52c44983fe23ddb3e77eeccd663b7644d178424c38002856c5ee7e0a21b"),
    ("battery-r7", BAT7,
     "f2b30be5138cb1052a5d67eeda6584137a5f9926debe501771361b6f22b81588"),
    ("quick-release-r1", QUICK,
     "37acd3228935d590cfc87610d26075cda689792d1cc77e09c37af60980650715"),
    ("hh-photo-sync-r1", HH,
     "e60d99ca9a55135217d88810d5d7f9a5378e211180b3053ba1f62822ca5f9bde"),
    ("r3d-exposed-r2", R3D,
     "7009469452f221d9afc2a11146babd63956ea942e14698c6e1e805c68e7d0d86"),
    ("stills-seven-r3", STILLS,
     "23291c0ade83efcf77191971ba6156383c892786f52543628b38656ba6daafe6"),
    ("log-fixed", LOG,
     "6592bc6b438fd2caab0462008490afe3819231991fd47835fbe12e79507886f3"),
]

# label -> (receipt path, key path to the emitted hash)
RECEIPTS = {
    "phase1": (BUILD / "phase1-video-r2/merged/build_final.receipt.json",
               ("eg", "sha256"), "phase1"),
    "runtime-r4": (BUILD / "runtime-fix-r4/fix-r4.receipt.json",
                   ("output", "sha256"), "runtime-r4"),
    "battery-r5": (BUILD / "battery-r5/battery-build.receipt.json",
                   ("eg", "sha256"), "battery-r5"),
    "battery-r6": (BUILD / "battery-r6/battery-build.receipt.json",
                   ("eg", "sha256"), "battery-r6"),
    "mega-r4": (BUILD / "mega-runtime-r4-rebuild-r2/mega-build.receipt.json",
                ("output", "sha256"), "mega-r4"),
    "battery-r7": (BUILD / "mega-runtime-r4-battery-r7/battery-build.receipt.json",
                   ("eg", "sha256"), "battery-r7"),
    "quick-release-r1": (
        BUILD / "mega-runtime-r4-battery-quick-r1/menu-catalog.receipt.json",
        ("output", "sha256"), "quick-release-r1"),
    "hh-photo-sync-r1": (BUILD / "mega-hh-photo-sync-r1/hh-photo.receipt.json",
                         ("eg_sha256",), "hh-photo-sync-r1"),
    "r3d-exposed-r2": (BUILD / "phase1-r3d-exposed-r2/build.receipt.json",
                       ("eg_sha256",), "r3d-exposed-r2"),
    "stills-seven-r3": (BUILD / "phase1-stills-seven-r3/receipt.json",
                        ("output", "sha256"), "stills-seven-r3"),
}

EG_PATHS = {label: path for label, path, _ in PINNED_EGS}

# label -> (receipt path, declared input key, parent image path)
DECLARED_INPUTS = [
    ("mega-r4", BUILD / "mega-runtime-r4-rebuild-r2/mega-build.receipt.json",
     ("inputs", "phase1", "sha256"), P1),
    ("quick-release-r1",
     BUILD / "mega-runtime-r4-battery-quick-r1/menu-catalog.receipt.json",
     ("input", "sha256"), BAT7),
    ("hh-photo-sync-r1", BUILD / "mega-hh-photo-sync-r1/hh-photo.receipt.json",
     ("input_sha256",), QUICK),
    ("battery-r5", BUILD / "battery-r5/battery-build.receipt.json",
     ("baseline", "sha256"), P1),
    ("runtime-r4", BUILD / "runtime-fix-r4/fix-r4.receipt.json",
     ("application", "sha256"),
     BUILD / "runtime-deadline-r1/eg/zf-c301-phase1-runtime-deadline-r3.eg.bin"),    ("battery-r6", BUILD / "battery-r6/battery-build.receipt.json",
     ("baseline", "sha256"), P1),
    ("battery-r7", BUILD / "mega-runtime-r4-battery-r7/battery-build.receipt.json",
     ("baseline", "sha256"), MEGA),
    ("r3d-exposed-r2", BUILD / "phase1-r3d-exposed-r2/build.receipt.json",
     ("base_sha256",), P1),
    ("stills-seven-r3", BUILD / "phase1-stills-seven-r3/receipt.json",
     ("base", "sha256"), P1),
]

# H/H+ Sync build extends Window 2 through this VA (handoff, Dec 9).
HH_CAVE_ENDPOINT = 0x408EE000
MEGA_COPY_END = 0x408E9000

_IDENTITY: dict[str, tuple[int, str, int]] = {}
_JSON: dict[str, dict] = {}


def identity(path: Path) -> tuple[int, str, int]:
    """(bytes, sha256, CRC-16/XMODEM residue), read exactly once per process."""
    key = str(path)
    if key not in _IDENTITY:
        digest = hashlib.sha256()
        crc = 0
        size = 0
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(1 << 20)
                if not chunk:
                    break
                size += len(chunk)
                digest.update(chunk)
                crc = binascii.crc_hqx(chunk, crc)
        _IDENTITY[key] = (size, digest.hexdigest(), crc)
    return _IDENTITY[key]


def load_json(path: Path) -> dict:
    key = str(path)
    if key not in _JSON:
        _JSON[key] = json.loads(path.read_text())
    return _JSON[key]


def dig(mapping: dict, keys: tuple[str, ...]):
    value = mapping
    for key in keys:
        value = value[key]
    return value


def intervals_overlap(intervals) -> list[tuple]:
    ordered = sorted(intervals)
    return [(left, right) for left, right in zip(ordered, ordered[1:])
            if left[1] > right[0]]


class CrossLaneCase(unittest.TestCase):
    maxDiff = None

    def report_absent(self, label: str, path: Path) -> None:
        print(f"SKIP {label}: artifact absent at {path}")


class PinnedIdentityTests(CrossLaneCase):
    def test_each_pinned_eg_hash_size_and_crc(self):
        """(a) every pinned EG matches its hash, size and zero CRC residue."""
        present = 0
        for label, path, pinned in PINNED_EGS:
            if not path.is_file():
                self.report_absent(label, path)
                continue
            present += 1
            size, actual, crc = identity(path)
            with self.subTest(artifact=label):
                print(f"CHECK EG {label}: path={path} sha256={actual} "
                      f"bytes={size} crc16_xmodem_residue={crc}")
                self.assertEqual(actual, pinned, f"{label} hash drift")
                self.assertEqual(size, EG_BYTES, f"{label} size drift")
                self.assertEqual(crc, 0, f"{label} CRC-16/XMODEM residue != 0")
        if not present:
            self.skipTest("no pinned EG artifacts present")

    def test_top_wlm_hash_and_declared_size(self):
        """(e) top display WLM is a module and keeps its pinned identity."""
        wlm = BUILD / "phase1-modules-final-top-r1/zf-topscreen/zf-topscreen.wlm"
        pinned = ("bdc983fcc0c8ff3a38c60cc684b4548fb1d78b26f45cd4ec8480a9e1f53c2cd0")
        if not wlm.is_file():
            self.report_absent("top-wlm", wlm)
            self.skipTest("top WLM absent")
        size, actual, _ = identity(wlm)
        print(f"CHECK WLM top: path={wlm} sha256={actual} bytes={size}")
        self.assertEqual(actual, pinned, "top WLM hash drift")

        # The sibling module.json is the module's own statement of size.  The
        # build tree may not carry it, so fall back to the Fenestra build that
        # emitted the same pinned bytes.
        candidates = [wlm.parent / "module.json",
                      ZF_FW / "repos/fenestra/Fenestra-v2/build/topfix-pragma-z/module.json"]
        module_json = next((p for p in candidates if p.is_file()), None)
        if module_json is not None:
            declared = load_json(module_json)["modules"][0]
            print(f"CHECK WLM module.json: {module_json} "
                  f"sha256={declared['sha256']} bytes={declared['bytes']}")
            self.assertEqual(declared["sha256"], pinned)
            self.assertEqual(declared["bytes"], size,
                             "module.json size disagrees with the .wlm")
        else:
            self.report_absent("top-wlm module.json", candidates[0])

        # Bind the handoff's 20,460-byte figure to the artifact it belongs to,
        # so a doc/artifact mismatch cannot hide behind the pinned hash.
        older = BUILD / "phase1-modules-r2/zf-topscreen/zf-topscreen.wlm"
        if older.is_file():
            old_size, old_sha, _ = identity(older)
            print(f"CHECK WLM previous: path={older} sha256={old_sha} "
                  f"bytes={old_size}")
            if old_size == 20460:
                self.assertEqual(
                    old_sha,
                    "6e872f68145c39b15f8438f4c92661bd29bd2c8ff3cbc9e049edb6a45c26251f",
                    "20,460-byte WLM is not the previously pinned artifact")
        else:
            self.report_absent("previous top-wlm", older)

    def test_phase1_recovery_package(self):
        """(f) the phase-1 package is the pinned recovery artifact."""
        package = BUILD / "phase1-video-r2/package/Z_f_0301.fenestra.candidate.bin"
        pinned = "3a7041be5c9abd5167a66fcef8a29e1621c850f70545ca03182d7bb9b883a6a0"
        if not package.is_file():
            self.report_absent("phase1-package", package)
            self.skipTest("phase-1 package absent")
        size, actual, _ = identity(package)
        print(f"CHECK PACKAGE phase1: path={package} sha256={actual} bytes={size}")
        self.assertEqual(actual, pinned, "phase-1 package hash drift")


class ReceiptIdentityTests(CrossLaneCase):
    def test_receipt_sha256_matches_image(self):
        """(b) every candidate receipt names the bytes actually on disk."""
        checked = 0
        for label, (receipt, keys, eg_label) in RECEIPTS.items():
            image = EG_PATHS[eg_label]
            if not receipt.is_file():
                self.report_absent(f"{label} receipt", receipt)
                continue
            if not image.is_file():
                self.report_absent(f"{label} image", image)
                continue
            checked += 1
            declared = dig(load_json(receipt), keys)
            _, actual, _ = identity(image)
            with self.subTest(receipt=label):
                print(f"CHECK RECEIPT {label}: receipt={receipt} "
                      f"declares={declared} image={image} actual={actual}")
                self.assertRegex(str(declared), r"^[0-9a-f]{64}$")
                self.assertEqual(declared, actual,
                                 f"{label} receipt/image mismatch")
        if not checked:
            self.skipTest("no receipts with images present")

    def test_derived_candidates_have_receipts_and_declared_inputs(self):
        """(d) a derivative candidate must name the exact input it came from."""
        checked = 0
        covered = {label for label, *_ in DECLARED_INPUTS}
        for label, path, _ in PINNED_EGS:
            if not path.is_file():
                continue
            if label in ("stock", "phase1", "log-fixed"):
                continue  # stock/base inputs; log is a lane preimage
            with self.subTest(candidate=label):
                self.assertIn(label, covered,
                              f"{label} changes bytes but declares no input")
                self.assertIn(label, RECEIPTS,
                              f"{label} has no emitting receipt")
        for label, receipt, keys, parent in DECLARED_INPUTS:
            if not receipt.is_file():
                self.report_absent(f"{label} receipt", receipt)
                continue
            declared = dig(load_json(receipt), keys)
            child = EG_PATHS[label]
            checked += 1
            with self.subTest(declared_input=label):
                print(f"CHECK INPUT {label}: receipt={receipt} "
                      f"declares={declared} parent={parent}")
                self.assertRegex(str(declared), r"^[0-9a-f]{64}$")
                if parent.is_file():
                    _, parent_sha, _ = identity(parent)
                    print(f"CHECK PARENT {label}: {parent} sha256={parent_sha}")
                    self.assertEqual(declared, parent_sha,
                                     f"{label} declares a parent hash that is "
                                     f"not the parent on disk")
                else:
                    self.report_absent(f"{label} parent", parent)
                if child.is_file():
                    _, child_sha, _ = identity(child)
                    self.assertNotEqual(child_sha, declared,
                                        f"{label} is not a derivative")
        if not checked:
            self.skipTest("no declared-input receipts present")


class ChangedWindowTests(CrossLaneCase):
    def _file_offset_windows(self, receipt, list_keys, limits=("offset", "bytes")):
        rows = dig(receipt, list_keys)
        return [(int(row[limits[0]]), int(row[limits[0]]) + int(row[limits[1]]))
                for row in rows]

    def test_file_offset_windows_are_disjoint_and_in_bounds(self):
        """(c) receipt changed windows never overlap and never leave the image."""
        cases = [
            ("menu-catalog", BUILD / "mega-runtime-r4-battery-quick-r1/menu-catalog.receipt.json",
             ("changed_windows",)),
            ("hh-photo-sync-r1", BUILD / "mega-hh-photo-sync-r1/hh-photo.receipt.json",
             ("edits",)),
            ("battery-r5", BUILD / "battery-r5/battery-build.receipt.json",
             ("changes",)),
            ("battery-r6", BUILD / "battery-r6/battery-build.receipt.json",
             ("changes",)),
            ("battery-r7", BUILD / "mega-runtime-r4-battery-r7/battery-build.receipt.json",
             ("changes",)),
        ]
        checked = 0
        for label, path, keys in cases:
            if not path.is_file():
                self.report_absent(f"{label} receipt", path)
                continue
            checked += 1
            receipt = load_json(path)
            windows = self._file_offset_windows(receipt, keys)
            print(f"CHECK WINDOWS {label}: receipt={path} windows={len(windows)}")
            with self.subTest(receipt=label):
                self.assertTrue(windows, f"{label} has no changed windows")
                self.assertEqual(intervals_overlap(windows), [],
                                 f"{label} changed windows overlap")
                for start, end in windows:
                    self.assertGreaterEqual(start, 0)
                    self.assertLessEqual(end, EG_BYTES,
                                         f"{label} window leaves the image")
        if not checked:
            self.skipTest("no file-offset changed-window receipts present")

    def test_hh_photo_cave_edits_stay_inside_declared_endpoint(self):
        """(c) H/H+ cave edits stop at the 0x408EE000 copy endpoint."""
        path = BUILD / "mega-hh-photo-sync-r1/hh-photo.receipt.json"
        if not path.is_file():
            self.report_absent("hh-photo receipt", path)
            self.skipTest("H/H+ receipt absent")
        edits = load_json(path)["edits"]
        cave = []
        endpoint = []
        for edit in edits:
            va = int(edit["va"], 16)
            end = va + int(edit["bytes"])
            if 0x40800000 <= va < 0x40900000:
                cave.append((va, end, edit["purpose"]))
            if edit["purpose"] == "Window 2 endpoint":
                endpoint.append(va)
        print(f"CHECK HH CAVE: receipt={path} edits={len(cave)} "
              f"endpoint=0x{HH_CAVE_ENDPOINT:08X}")
        self.assertTrue(cave, "H/H+ receipt has no cave edits")
        self.assertEqual(len(endpoint), 1,
                         "H/H+ receipt must carry exactly one endpoint site")
        self.assertEqual(endpoint[0], 0x41147D80)
        for start, end, purpose in cave:
            with self.subTest(purpose=purpose):
                self.assertLessEqual(
                    end, HH_CAVE_ENDPOINT,
                    f"cave edit {purpose} beyond 0x{HH_CAVE_ENDPOINT:08X}")
        self.assertEqual(intervals_overlap([(s, e) for s, e, _ in cave]), [],
                         "H/H+ cave edits overlap")

    def test_mega_window2_ranges_are_disjoint_and_bounded(self):
        """(c) mega Window-2 ranges end at their declared copy endpoint."""
        path = BUILD / "mega-runtime-r4-rebuild-r2/mega-build.receipt.json"
        if not path.is_file():
            self.report_absent("mega receipt", path)
            self.skipTest("mega receipt absent")
        receipt = load_json(path)
        window = receipt["window2"]
        copy_end = int(window["copy_end"], 16)
        ranges = [(name, int(lo, 16), int(hi, 16))
                  for name, lo, hi in window["ranges"]]
        print(f"CHECK MEGA WINDOW2: receipt={path} ranges={len(ranges)} "
              f"copy_end=0x{copy_end:08X}")
        self.assertEqual(copy_end, MEGA_COPY_END)
        self.assertIs(window["ranges_disjoint"], True)
        for name, lo, hi in ranges:
            with self.subTest(range=name):
                self.assertLess(lo, hi, f"{name} is empty")
                self.assertLessEqual(hi, copy_end,
                                     f"{name} runs past copy_end")
        self.assertEqual(intervals_overlap([(lo, hi) for _, lo, hi in ranges]),
                         [], "Window-2 ranges overlap")

    def test_va_window_receipts_are_disjoint(self):
        """(c) VA-keyed receipts (R3D, runtime) never overlap."""
        cases = [
            ("r3d-exposed-r2",
             BUILD / "phase1-r3d-exposed-r2/build.receipt.json",
             lambda row: (int(row["va"], 16),
                          int(row["va"], 16) + int(row["bytes"]))),
            ("runtime-r4",
             BUILD / "runtime-fix-r4/fix-r4.receipt.json",
             lambda row: (int(row["file_off"], 16),
                          int(row["file_off"], 16) + len(row["after"]) // 2)),
        ]
        checked = 0
        for label, path, extract in cases:
            if not path.is_file():
                self.report_absent(f"{label} receipt", path)
                continue
            checked += 1
            receipt = load_json(path)
            key = "patches" if label.startswith("r3d") else "changes"
            windows = [extract(row) for row in receipt[key]]
            print(f"CHECK VA WINDOWS {label}: receipt={path} "
                  f"windows={len(windows)}")
            with self.subTest(receipt=label):
                self.assertTrue(windows)
                self.assertEqual(intervals_overlap(windows), [],
                                 f"{label} windows overlap")
                for start, end in windows:
                    self.assertGreaterEqual(start, 0)
                    self.assertLessEqual(end, 1 << 40,
                                         f"{label} window is not a sane address")
        if not checked:
            self.skipTest("no VA-keyed receipts present")


class ReceiptDeclarationsTests(CrossLaneCase):
    def test_mega_receipt_lane_hashes_are_pinned(self):
        """Derived lane hashes inside the mega receipt match the handoff."""
        path = BUILD / "mega-runtime-r4-rebuild-r2/mega-build.receipt.json"
        if not path.is_file():
            self.report_absent("mega receipt", path)
            self.skipTest("mega receipt absent")
        receipt = load_json(path)
        lanes = receipt["lanes"]
        expected = {
            ("burst_hh", "sha256"):
                "f51e5b5f8464c2ba28a42caa6495d8d64bd415321b02f26ca9476512cd21f422",
            ("log", "sha256"):
                "6592bc6b438fd2caab0462008490afe3819231991fd47835fbe12e79507886f3",
        }
        for keys, pinned in expected.items():
            actual = dig(lanes, keys)
            print(f"CHECK LANE {'.'.join(keys)}: receipt={path} "
                  f"declares={actual}")
            self.assertEqual(actual, pinned)
        self.assertEqual(lanes["stills"]["copy_end"], "0x408e9000")
        self.assertEqual(lanes["stills"]["cave_va"], "0x408e4000")
        print(f"CHECK STILLS WINDOW: receipt={path} cave=0x408e4000 "
              f"copy_end=0x408e9000 spans={0x408E9000 - 0x408E4000} bytes")
        self.assertEqual(0x408E9000 - 0x408E4000, 0x5000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
