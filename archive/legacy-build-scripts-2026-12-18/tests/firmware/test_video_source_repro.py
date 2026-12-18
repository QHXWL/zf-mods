#!/usr/bin/env python3
"""Anti-drift test: current c301_video source must reproduce the pinned
release video EG (video-stall-r1 candidate; supersedes video-logfix-r1's 892e01af).

Chain pinned here:
    stock bfc1ef4e -> v2+lang e4c9f54d -> N-RAW 42cf724b
    -> corrected Log dc312aff (c301_log.build --initial-mode log3g10
       --install, log-fix-r1)
    -> merged video 2c956f74 (build_v2_relocated on the stall-fix Log base,
       relabeled qmenu, r10 Z8-parity buffer-full TAIL)

Background: on 2026-12-08 16:59 the shared ``merged/pr.py`` was edited at
the same time as the ``qmenu.py`` label fix, replacing the r10
buffer-full TAIL (H3 Z8 stop parity, Variant F/M/fw4d hardware-proven)
with the phase-1-only P-H3-1 sequence, so a verbatim rebuild silently
produced EG ``6ee5199f...`` instead of the release EG.  The builder is
now dual-base (video-logfix-r1): the legacy 328cf259 Log base still
reproduces ``eeb198d0...`` byte-identically, and the corrected dc312aff
base reproduces ``892e01af...``.  See
``zf-fw/build/zf-c301-release-20261208/video-stall-r1/REPORT.md``.

Guard layers (fast tests always run):
  1. Exact SHA-256 pins for the load-bearing source files.
  2. Whole-tree manifest pin (220 files under ``c301_video``, excluding
     ``_work``/``__pycache__`` scratch) - any other source drift fails.
  3. ``pr.py`` content pins: r10 TAIL present, P-H3-1 absent.
  4. EG checks (skipped if no built EG is found): pinned EG SHA-256,
     CRC-16 residue 0, exact buffer-full postimage, corrected
     ProRes 422 Fine/Normal labels, 7 ISP slots vs log-fix receipt.
  5. Full clean rebuild (opt-in, slow): set ``ZF_VIDEO_REPRO_REBUILD=1``
     to rebuild nraw -> corrected Log -> merged from the CURRENT shared
     source into ``$ZF_VIDEO_REPRO_OUT`` (default: video-stall-r1
     rebuild-test-out) and assert every stage SHA-256 equals its pin.

Run:
    python3 -m unittest tests.firmware.test_video_source_repro
    ZF_VIDEO_REPRO_REBUILD=1 python3 -m unittest \
        tests.firmware.test_video_source_repro
"""
import binascii
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import unittest
from pathlib import Path

ZF_MODS = Path(__file__).resolve().parents[2]
VIDEO = ZF_MODS / "tools/firmware/c301_video"
ZF_FW = Path("~/GitHub/zf-fw")
LANE = ZF_FW / "build/zf-c301-release-20261208/video-stall-r1"

PINNED_EG_SHA256 = "2c956f741629436e7c28aba19b5292c4ecad8e24380313ea662bc67b04a39dbd"
PINNED_EG_CRC_TAIL = "863e"
PINNED_LOG_SHA256 = "cbfbc9a58aed6db876f8a81597ed0ff8956e27f2731b1b158a59738a255aa1c0"
PINNED_NRAW_SHA256 = "42cf724b8fdef486cac0abc56d44574d1eaa5540da1ea5bbae79b437275df45e"
BUFFERFULL_VA = 0x40D2586C
EG_BASE = 0x40160000
R10_BUFFERFULL32 = bytes.fromhex(
    "28030691090140b96900003549008052090100b9298f40b93f09007161000054")
PH3_1_HEAD16 = bytes.fromhex("280306912a8f40b95f050071e0000054")

PINNED_SOURCE_SHA256 = {
    "merged/pr.py": "db4a706d923622443bbb338230b1be1df79583575d54f709540cc0e47702768b",
    "merged/shared.py": "6b8f0999c04f57d03d0de94ea998cb7b628bb7b88fc1baad968b2c641f427c95",
    "merged/qmenu.py": "4f764957fb7fe47a46b6a7f8330514ebfa977ec4ea4ff454d78620f263d94ffd",
    "build_zf_final.py": "4c1174a6e75ee5579a894ca498141f54c3e40cfded90a0c6767f91cc7992089e",
    "build_v2_relocated.py": "cd5d04fc2e3fc8091b32d7d9e6bde10082ce2d3ddf956d0b13c027bb8cbe9b9b",
    "verify_direct_v2.py": "cdf9b60979988d210b18fdf58fbdb262ed0969450a801c5c453e6414940548b6",
}
# SHA-256 of json.dumps({relpath: sha256}, sort_keys=True, indent=1)
# over every file under c301_video except _work/__pycache__ trees.
PINNED_MANIFEST_SHA256 = "fb11707da5cd92d2a6f26da643e05fc5a76185435e7ac2785743cbb907f7c077"
PINNED_MANIFEST_FILES = 220
PINNED_VERIFY_V2_SHA256 = "e0319e12212590701e096435c6ddf2479b3bde5c9e3b3135f8289ed47525d2a5"

# 7 ISP slots from log-fix-r1 receipt initial_live (dc312aff = eeb198d0 =
# canonical merged, byte-identical): (name, data VMA, bytes, sha256)
ISP_SLOTS = [
    ("RGB_LUT1", 0xA029BFCC4, 1374, "aaf419a5346d862b883a2e38b851dcd5f7e4330bf399b062bd8de0bc12d4af32"),
    ("NLG_GAMMA", 0xA029C1100, 458, "cc3a17d69bbde21d0945b187ead58abc51bec4334b7caa8a6c4b9e0a1bd00ed1"),
    ("M1", 0xA029BF722, 18, "9e5a52f517ce4fdf294ae973a02c2828c856868502f60b81b9f9b3a7e4e19308"),
    ("M2", 0xA029C436E, 18, "394d682e5c4aaedac190219e6d775780c3527c32af8c03bd0438f326b38e8412"),
    ("CPXS", 0xA029C7BE0, 384, "e2db0d546ac4cc1e6dca9869f1b59103cf052a772b739c51212e0bff75f7cced"),
    ("VA_MAT", 0xA02810BE0, 48, "bb64d527a2238aecf13328530709e39517adf60221999fbb75fca3e095cc9785"),
    ("VA_CB", 0xA02811978, 256, "69c6c50f1c8d9ed100102d92d8e52b191aa686e0145fbbb5c44004ec54aa03ae"),
]


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def tree_manifest(root: Path) -> dict:
    files = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if "_work" in p.parts or "__pycache__" in p.parts:
            continue
        files[p.relative_to(root).as_posix()] = sha256_hex(p.read_bytes())
    return files


def find_eg():
    env = os.environ.get("ZF_VIDEO_EG")
    candidates = []
    if env:
        candidates.append(Path(env))
    candidates.append(LANE / "merged-r1/zf-final-merged.eg.bin")
    candidates.append(LANE / "merged-r2/zf-final-merged.eg.bin")
    for c in candidates:
        if c.is_file():
            return c
    return None


class TestSourceIdentity(unittest.TestCase):
    def test_pinned_source_files(self):
        for rel, want in PINNED_SOURCE_SHA256.items():
            with self.subTest(file=rel):
                self.assertEqual(sha256_hex((VIDEO / rel).read_bytes()), want,
                                 f"{rel} drifted from the video-stall-r1 pin")

    def test_verify_v2_pin_file(self):
        path = ZF_MODS / "tools/release/verify_v2.py"
        self.assertEqual(sha256_hex(path.read_bytes()), PINNED_VERIFY_V2_SHA256,
                         "verify_v2.py drifted; pin updates require a receipt "
                         "(video-stall-r1 candidate receipt pattern)")

    def test_whole_tree_manifest(self):
        files = tree_manifest(VIDEO)
        self.assertEqual(len(files), PINNED_MANIFEST_FILES)
        blob = json.dumps(files, sort_keys=True, indent=1).encode()
        self.assertEqual(sha256_hex(blob), PINNED_MANIFEST_SHA256,
                         "c301_video tree drifted from the video-stall-r1 manifest")

    def test_pr_tail_is_r10_not_ph3_1(self):
        src = (VIDEO / "merged/pr.py").read_bytes()
        self.assertIn(b"H3 Z8 stop parity", src)
        self.assertIn(b"28030691", src)
        self.assertNotIn(b"P-H3-1", src,
                         "pr.py must not contain the phase-1 P-H3-1 TAIL")
        self.assertNotIn(b"2a8f40b9", src,
                         "pr.py must not contain the P-H3-1 codec-1 check")


@unittest.skipUnless(find_eg() is not None, "no built video EG found (set ZF_VIDEO_EG)")
class TestBuiltEgIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eg_path = find_eg()
        cls.data = cls.eg_path.read_bytes()

    def test_eg_sha256_and_crc(self):
        self.assertEqual(sha256_hex(self.data), PINNED_EG_SHA256)
        self.assertEqual(self.data[-2:].hex(), PINNED_EG_CRC_TAIL)
        self.assertEqual(binascii.crc_hqx(self.data, 0), 0)

    def test_bufferfull_postimage_is_r10(self):
        off = BUFFERFULL_VA - EG_BASE
        self.assertEqual(self.data[off:off + 32], R10_BUFFERFULL32)
        self.assertNotEqual(self.data[off:off + 16], PH3_1_HEAD16)

    def test_prores422_labels_corrected(self):
        pool_idx = 0x42968A20 + 1 * 64
        def label(tid):
            va, ln = struct.unpack_from("<II", self.data, pool_idx + (tid - 0x600F) * 8 - EG_BASE)
            return self.data[va - EG_BASE:va - EG_BASE + ln].decode("utf-16le")
        self.assertEqual(label(0x6010), "ProRes 422 HQ")
        self.assertEqual(label(0x6012), "ProRes 422")       # Fine -> grade 1
        self.assertEqual(label(0x6011), "ProRes 422 LT")    # Normal -> grade 2
        self.assertEqual(label(0x6013), "ProRes 422 Proxy")

    def test_isp_slots_match_logfix_receipt(self):
        for name, vma, n, want in ISP_SLOTS:
            with self.subTest(slot=name):
                off = 0x4777000 + (vma - 0xA02808000)
                self.assertEqual(sha256_hex(self.data[off:off + n]), want)


@unittest.skipUnless(os.environ.get("ZF_VIDEO_REPRO_REBUILD") == "1",
                     "set ZF_VIDEO_REPRO_REBUILD=1 for the full clean-rebuild test")
class TestCleanRebuild(unittest.TestCase):
    def test_current_source_rebuilds_pinned_eg(self):
        out_root = Path(os.environ.get("ZF_VIDEO_REPRO_OUT") or (LANE / "rebuild-test-out"))
        nraw_dir, log_dir, merged_dir = out_root / "nraw", out_root / "log", out_root / "merged"
        py = sys.executable
        subprocess.run([py, "-B", str(VIDEO / "nraw/build_zf_nraw_z52.py"),
                        "--root", str(ZF_FW), "--out-dir", str(nraw_dir)],
                       check=True, capture_output=True)
        nraw_eg = nraw_dir / "zf-nraw-z52.eg.bin"
        self.assertEqual(sha256_hex(nraw_eg.read_bytes()), PINNED_NRAW_SHA256)
        # Corrected Log stage (per-format builder on the freshly built N-RAW).
        if log_dir.exists():
            shutil.rmtree(log_dir)
        env_log = dict(os.environ)
        env_log["PYTHONPATH"] = str(ZF_MODS / "tools/firmware") + os.pathsep + env_log.get("PYTHONPATH", "")
        subprocess.run([py, "-B", "-m", "c301_log.build",
                        "--base-eg", str(nraw_eg),
                        "--base-sha256", PINNED_NRAW_SHA256,
                        "--skip-stock-identity", "--initial-mode", "log3g10",
                        "--install", "--out-dir", str(log_dir)],
                       check=True, capture_output=True, env=env_log)
        log_eg = log_dir / "zf-c301-log-submenu.eg.bin"
        self.assertEqual(sha256_hex(log_eg.read_bytes()), PINNED_LOG_SHA256)
        env = dict(os.environ,
                   DIRECT_BASE_EG=str(log_eg), ZF_FW_ROOT=str(ZF_FW),
                   ZF_C301_ARTWORK_ROOT=str(VIDEO))
        subprocess.run([py, "-B", str(VIDEO / "build_v2_relocated.py"),
                        "--out", str(merged_dir)],
                       check=True, capture_output=True, env=env)
        self.assertEqual(sha256_hex((merged_dir / "zf-final-merged.eg.bin").read_bytes()),
                         PINNED_EG_SHA256,
                         "clean rebuild from current source drifted from the pinned EG")


if __name__ == "__main__":
    unittest.main(verbosity=2)
