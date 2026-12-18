import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

VIDEO = Path(__file__).resolve().parents[2] / "tools/firmware/c301_video"
sys.path.insert(0, str(VIDEO))
import verify_direct_v2 as verifier


class DirectVerificationTests(unittest.TestCase):
    def test_wrong_byte_inside_receipted_window(self):
        row = {"file_offset": "0x1", "bytes": 1,
               "before_sha256": hashlib.sha256(b"b").hexdigest(),
               "after_sha256": hashlib.sha256(b"x").hexdigest()}
        report = verifier.check_stage("test", b"abc00", b"axc00", [row], "file_offset")
        self.assertEqual(report["changed_bytes"], 1)
        with self.assertRaisesRegex(ValueError, "postimage mismatch"):
            verifier.check_stage("test", b"abc00", b"ayc00", [row], "file_offset")

    def test_ordered_amendment_checks_original_write(self):
        rows = [{"file_off": "0x1", "bytes": 2, "before": "6263", "after": "7879"},
                {"file_off": "0x2", "bytes": 1, "before": "79", "after": "7a",
                 "amends": ["original"]}]
        verifier.check_stage("test", b"abcd00", b"axzd00", rows, "file_off")
        rows[1]["before"] = "77"
        with self.assertRaisesRegex(ValueError, "postimage mismatch"):
            verifier.check_stage("test", b"abcd00", b"axzd00", rows, "file_off")

    def test_rejects_arbitrary_stop_request_and_relocated_fourcc(self):
        # Canonical r10 H3 Z8-parity TAIL (32 B). The phase-1-only P-H3-1
        # 16-byte sequence must be rejected here (video-repro-r1).
        body = bytes.fromhex(
            "28030691090140b96900003549008052090100b9298f40b93f09007161000054")
        ph3_1 = bytes.fromhex("280306912a8f40b95f050071e0000054")
        markers = b"NEV NRAW NR3D   "
        baseline = bytes(len(body)) + markers
        with patch.object(verifier, "BASE", 0x40D2586C):
            verifier.check_recording_contract(baseline, body + markers)
            with self.assertRaisesRegex(ValueError, "stop-request postimage mismatch"):
                verifier.check_recording_contract(baseline, bytes([1]) + body[1:] + markers)
            with self.assertRaisesRegex(ValueError, "stop-request postimage mismatch"):
                verifier.check_recording_contract(
                    baseline, ph3_1 + body[len(ph3_1):] + markers)
            for token in (b"NEV", b"NRAW", b"NR3D"):
                relocated = markers.replace(token, b" " * len(token)) + token
                with self.subTest(token=token), self.assertRaisesRegex(ValueError, token.decode()):
                    verifier.check_recording_contract(baseline, body + relocated)
