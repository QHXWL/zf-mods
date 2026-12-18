import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools/release/admit_candidate.py"
STOCK = Path("~/GitHub/zf-fw/firmware/packages/Z_f_0301.bin")
CAND = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208/phase1-candidate-r1/"
            "Z_f_0301.fenestra-v2-video-phase1-030102.research")
RECEIPT = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208/phase1-video-r2/"
               "merged/build_final.receipt.json")


@unittest.skipUnless(STOCK.is_file() and CAND.is_file() and RECEIPT.is_file(),
                     "optional real candidate artifacts absent")
class CandidateAdmissionTests(unittest.TestCase):
    def run_tool(self, candidate, preset="fenestra-v2-video-phase1", receipt=None):
        cmd = [sys.executable, "-B", str(TOOL), "--stock", str(STOCK),
               "--candidate", str(candidate), "--preset", preset]
        if receipt is not None:
            cmd += ["--receipt", str(receipt)]
        return subprocess.run(cmd, capture_output=True, text=True, check=False)

    def test_valid_candidate_admitted(self):
        result = self.run_tool(CAND, receipt=RECEIPT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"status": "ADMITTED"', result.stdout)

    def test_wrong_name_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            wrong = Path(directory) / "Z_f_0301.fenestra.candidate.bin"
            shutil.copyfile(CAND, wrong)
            result = self.run_tool(wrong)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("candidate name", result.stderr)

    def test_corrupt_byte_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / CAND.name
            shutil.copyfile(CAND, bad)
            data = bytearray(bad.read_bytes())
            data[-100] ^= 1
            bad.write_bytes(data)
            result = self.run_tool(bad)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("SHA-256 mismatch", result.stderr)

    def test_blocked_preset_rejected(self):
        result = self.run_tool(CAND, preset="hplus-12bit")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not buildable", result.stderr)


if __name__ == "__main__":
    unittest.main()
