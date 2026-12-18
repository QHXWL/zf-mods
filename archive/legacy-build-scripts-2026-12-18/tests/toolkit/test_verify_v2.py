"""Negative/positive tests for tools/release/verify_v2.py (independent verifier).

Synthetic fixtures are generated at runtime; no firmware bytes are stored.
Real-EG critical-site tests are skipped unless the pinned release EG files
are present on this machine.
"""
import ast
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "verify_v2", ROOT / "tools" / "release" / "verify_v2.py")
v2 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v2)

BASE_EG = Path("~/GitHub/zf-fw/projects/firmware-builds/"
               "zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin")
R10_EG = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208/"
              "stock-cli-video-r1/merged/zf-final-merged.eg.bin")
BASE_BODY = Path("~/GitHub/zf-fw/projects/firmware-builds/"
                 "zf-fenestra-v2-20261207/out-final/candidate.body.bin")
PH3_1_BUFFERFULL = bytes.fromhex(
    "280306912a8f40b95f050071e0000054"
    "090140b969000035e9031f32090100b9e0031f2ab9fafd97")  # older lineage, not r10


def sha(data):
    return hashlib.sha256(data).hexdigest()


def synthetic_pair():
    stock = bytearray((i * 7 + 3) % 256 for i in range(8192))
    # give the synthetic package a valid header digest/tail area
    stock[0x240:0x254] = bytes(range(20))
    stock[0x254:0x260] = v2.lcg_tail(bytes(range(20)))
    stock = bytes(stock)
    cand = bytearray(stock)
    cand[100:104] = b"ABCD"
    cand[500] ^= 0xFF
    # candidate keeps a self-consistent tail for its (here unchanged) digest:
    # changing body bytes at 100/500 is inside the package; for the generic
    # synthetic test we also recompute the header extent as part of cand.
    cand = bytes(cand)
    return stock, cand


def make_recipe(tmp, stock, cand):
    blob = cand[100:104] + cand[500:501]
    extents = [
        {"offset": 100, "bytes": 4, "old_sha256": sha(stock[100:104]),
         "new_sha256": sha(cand[100:104])},
        {"offset": 500, "bytes": 1, "old_sha256": sha(stock[500:501]),
         "new_sha256": sha(cand[500:501])},
    ]
    (tmp / "syn.delta").write_bytes(blob)
    recipe = {"schema": 1, "id": "syn",
              "input": {"bytes": len(stock), "sha256": sha(stock)},
              "output": {"bytes": len(cand), "sha256": sha(cand)},
              "delta": {"file": "syn.delta", "bytes": len(blob), "sha256": sha(blob)},
              "extents": extents}
    (tmp / "syn.json").write_text(json.dumps(recipe))
    return tmp / "syn.json", recipe


class SyntheticVerifyTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self.tmpdir.name)
        self.stock, self.cand = synthetic_pair()
        self.exp = {"stock_package_sha256": sha(self.stock),
                    "stock_package_bytes": len(self.stock),
                    "candidate_package_sha256": sha(self.cand),
                    "candidate_package_bytes": len(self.cand)}

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_generic_round_trip_with_recipe(self):
        rp, _ = make_recipe(self.tmp, self.stock, self.cand)
        recipe = v2.load_recipe(rp)
        report = v2.verify_pair(self.stock, self.cand, expectations=self.exp,
                                recipe=recipe)
        self.assertTrue(report["status"].startswith("PASS"))
        self.assertEqual(report["diff"]["changed_bytes"], 5)
        self.assertEqual(report["checks"]["all_non_window_bytes_preserved"], "PASS")

    def test_wrong_stock_rejected(self):
        bad = bytes([self.stock[0] ^ 1]) + self.stock[1:]
        with self.assertRaisesRegex(ValueError, "stock package SHA-256"):
            v2.verify_pair(bad, self.cand, expectations=self.exp)

    def test_truncated_candidate_rejected(self):
        with self.assertRaisesRegex(ValueError, "length mismatch"):
            v2.verify_pair(self.stock, self.cand[:-1], expectations=self.exp)

    def test_undeclared_change_rejected(self):
        # Isolate coverage: recipe output claim is updated to the bad bytes,
        # declared windows are unchanged, so only computed-diff coverage fails.
        bad = bytearray(self.cand)
        bad[7000] ^= 1
        bad = bytes(bad)
        rp, recipe_doc = make_recipe(self.tmp, self.stock, self.cand)
        recipe_doc["output"] = {"bytes": len(bad), "sha256": sha(bad)}
        rp.write_text(json.dumps(recipe_doc))
        recipe = v2.load_recipe(rp)
        with self.assertRaisesRegex(ValueError, "outside every declared extent"):
            v2.verify_pair(self.stock, bad, recipe=recipe)

    def test_corrupted_recipe_rejected(self):
        rp, recipe_doc = make_recipe(self.tmp, self.stock, self.cand)
        recipe_doc["extents"][0]["new_sha256"] = "0" * 64
        rp.write_text(json.dumps(recipe_doc))
        with self.assertRaisesRegex(ValueError, "delta segment"):
            v2.load_recipe(rp)

    def test_stale_recipe_manifest_rejected(self):
        # Delta/extents stay self-consistent; only the output claim goes stale.
        rp, recipe_doc = make_recipe(self.tmp, self.stock, self.cand)
        recipe_doc["output"]["sha256"] = "0" * 64
        rp.write_text(json.dumps(recipe_doc))
        recipe = v2.load_recipe(rp)
        with self.assertRaisesRegex(ValueError, "stale manifest"):
            v2.verify_pair(self.stock, self.cand, expectations=self.exp, recipe=recipe)

    def test_recipe_path_traversal_rejected(self):
        rp, recipe_doc = make_recipe(self.tmp, self.stock, self.cand)
        recipe_doc["delta"]["file"] = "../evil.delta"
        rp.write_text(json.dumps(recipe_doc))
        with self.assertRaisesRegex(ValueError, "traversal"):
            v2.load_recipe(rp)

    def test_header_tail_tamper_rejected(self):
        bad = bytearray(self.cand)
        bad[0x254] ^= 1
        with self.assertRaisesRegex(ValueError, "corrected tail"):
            v2.verify_pair(self.stock, bytes(bad))

    def test_relocated_fourcc_rejected(self):
        # Same counts as stock, different positions: a count-only check passes.
        stock_eg = b"aaNEVbbNRAWccNR3Ddd"
        cand_eg = b"aaNEVbbNR3DccNRAWdd"  # NR3D/NRAW swapped positions
        self.assertEqual(cand_eg.count(b"NR3D"), stock_eg.count(b"NR3D"))
        with self.assertRaisesRegex(ValueError, "FourCC NR3D|FourCC NRAW"):
            v2.check_fourcc_positions(cand_eg, stock_eg=stock_eg, use_pinned=False)

    def test_renamed_normal_nev_rejected(self):
        stock_eg = b"aaNEVbbNEVcc"
        cand_eg = b"aaNR3DbbNEVcc"  # normal NEV renamed, count of NEV drops/moves
        with self.assertRaisesRegex(ValueError, "FourCC NEV"):
            v2.check_fourcc_positions(cand_eg, stock_eg=stock_eg, use_pinned=False)

    def test_cli_generic_round_trip_and_wrong_stock(self):
        rp, _ = make_recipe(self.tmp, self.stock, self.cand)
        stock_f = self.tmp / "stock.bin"; stock_f.write_bytes(self.stock)
        cand_f = self.tmp / "cand.bin"; cand_f.write_bytes(self.cand)
        script = ROOT / "tools" / "release" / "verify_v2.py"
        ok = subprocess.run(
            [sys.executable, "-B", str(script), str(stock_f), str(cand_f),
             "--allow-custom", "--recipe", str(rp)],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertTrue(json.loads(ok.stdout)["status"].startswith("PASS"))
        bad_f = self.tmp / "bad.bin"
        bad_f.write_bytes(bytes([self.stock[0] ^ 1]) + self.stock[1:])
        bad = subprocess.run(
            [sys.executable, "-B", str(script), str(bad_f), str(cand_f),
             "--allow-custom", "--expect-stock-sha256", sha(self.stock)],
            capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("ERROR:", bad.stderr)

    def test_verifier_imports_no_builder(self):
        tree = ast.parse((ROOT / "tools" / "release" / "verify_v2.py").read_text())
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0])
        self.assertTrue(imports <= {"argparse", "binascii", "hashlib", "hmac",
                                    "json", "pathlib", "re", "struct", "sys", "zipfile"})
        self.assertNotIn("zfpatch", imports)
        self.assertNotIn("zf_c301", imports)


class BlackLevelTests(unittest.TestCase):
    """Closed-form knots, pedestal postimages, and the do-not-patch set."""

    def test_affine_knots_recomputed_from_closed_form(self):
        # Independent recomputation from the reviewed constants; any drift
        # in the verifier's pinned knots fails here.
        a = (65532 - 256) / (65532 - 4032)
        for offset in (4032 - 256 / a, 3790.8088):
            recomputed = tuple(round(offset + d / a)
                                 for d in (0, 512, 1024, 2048, 4096, 8192, 16384, 32768))
            self.assertEqual(recomputed,
                             (3791, 4273, 4756, 5720, 7650, 11509, 19227, 34663))
        self.assertEqual(v2.affine_pedestal_knots(),
                         (3791, 4273, 4756, 5720, 7650, 11509, 19227, 34663))
        self.assertEqual(v2.BLACK_KNOTS_AFFINE, v2.affine_pedestal_knots())
        self.assertEqual(v2.BLACK_KNOTS_AFFINE_HEX,
                         "cf0eb11094125816e21df52c1b4b6787")
        self.assertEqual(v2.BLACK_KNOTS_STOCK_HEX,
                         "00000002000400080010002000400080")
        self.assertEqual(v2.PEDESTAL_HOOK_BRANCH4, "5416d317")

    def _buffer(self, profile):
        size = (v2.BLACK_KNOT_VA - v2.EG_BASE_VA) + 16
        buf = bytearray(size)

        def put(va, hexbytes):
            off = va - v2.EG_BASE_VA
            buf[off:off + len(bytes.fromhex(hexbytes))] = bytes.fromhex(hexbytes)

        for _name, va, hexbytes in v2.BLACKLEVEL_STOCK_SITES:
            put(va, hexbytes)
        if profile == "video-r10":
            put(0x40D24E50, v2.R10_PEDESTAL_HOOK16)
            put(0x401EA7A0, v2.R10_PEDESTAL_CAVE52)
            put(0x40D2586C, v2.R10_BUFFERFULL32)
            put(v2.BLACK_KNOT_VA, v2.BLACK_KNOTS_AFFINE_HEX)
        else:
            put(v2.BLACK_KNOT_VA, v2.BLACK_KNOTS_STOCK_HEX)
        return buf

    def test_synthetic_patched_and_stock_profiles_pass(self):
        for profile in ("video-r10", "base"):
            with self.subTest(profile=profile):
                checked = v2.check_blacklevel_invariants(bytes(self._buffer(profile)), profile)
                self.assertEqual(checked, ["blacklevel_knots_closed_form",
                                           "blacklevel_pedestal_postimage",
                                           "blacklevel_do_not_patch"])

    def test_identity_knots_rejected_in_patched_profile(self):
        buf = self._buffer("video-r10")
        off = v2.BLACK_KNOT_VA - v2.EG_BASE_VA
        buf[off:off + 16] = bytes.fromhex(v2.BLACK_KNOTS_STOCK_HEX)
        with self.assertRaisesRegex(ValueError, "blacklevel knots|identity"):
            v2.check_blacklevel_invariants(bytes(buf), "video-r10")

    def test_byte_swapped_knots_rejected(self):
        # Guard against byte-order confusion: the EG table stores the affine
        # tuple as LE u16 (cf0eb110...).  The BE spelling of the same tuple
        # (0ecf10b1...) is a different table and must fail, even though it
        # decodes to the same numbers under the wrong order.
        import struct as _struct
        buf = self._buffer("video-r10")
        off = v2.BLACK_KNOT_VA - v2.EG_BASE_VA
        buf[off:off + 16] = b"".join(
            _struct.pack(">H", value) for value in v2.BLACK_KNOTS_AFFINE)
        self.assertEqual(bytes(buf[off:off + 16]).hex(),
                         "0ecf10b1129416581de22cf54b1b8767")
        with self.assertRaisesRegex(ValueError, "blacklevel knots"):
            v2.check_blacklevel_invariants(bytes(buf), "video-r10")

    def test_knot_drift_rejected(self):
        buf = self._buffer("video-r10")
        buf[v2.BLACK_KNOT_VA - v2.EG_BASE_VA] ^= 1
        with self.assertRaisesRegex(ValueError, "blacklevel knots"):
            v2.check_blacklevel_invariants(bytes(buf), "video-r10")

    def test_hook_and_cave_drift_rejected(self):
        for va in (0x40D24E50, 0x401EA7A0):
            with self.subTest(va=hex(va)):
                buf = self._buffer("video-r10")
                buf[va - v2.EG_BASE_VA] ^= 1
                with self.assertRaisesRegex(ValueError, "blacklevel pedestal"):
                    v2.check_blacklevel_invariants(bytes(buf), "video-r10")

    def test_bufferfull_drift_rejected(self):
        buf = bytearray(self._buffer("video-r10"))
        off = 0x40D2586C - v2.EG_BASE_VA
        buf[off:off + len(PH3_1_BUFFERFULL)] = PH3_1_BUFFERFULL
        with self.assertRaisesRegex(ValueError, "buffer-full|bufferfull"):
            v2.check_blacklevel_invariants(bytes(buf), "video-r10")

    def test_do_not_patch_sites_rejected(self):
        # Black-ref override, MakerNote-override site, stills request/reader
        # sites, tempsrv (thermal spoof) site, knot loader: all must stay stock.
        for name, va, _hex in v2.BLACKLEVEL_STOCK_SITES:
            with self.subTest(site=name):
                buf = self._buffer("video-r10")
                buf[va - v2.EG_BASE_VA] ^= 1
                with self.assertRaisesRegex(ValueError, "do not patch"):
                    v2.check_blacklevel_invariants(bytes(buf), "video-r10")


@unittest.skipUnless(BASE_EG.is_file() and R10_EG.is_file(),
                     "pinned real EG files not present")
class RealCriticalSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = BASE_EG.read_bytes()
        cls.r10 = R10_EG.read_bytes()

    def test_base_critical_sites_pass(self):
        # 14 original sites + knots + 7 black-level stock sites + successor
        # literal + 3 black-level invariant assertions.
        self.assertEqual(len(v2.check_critical_sites(self.base, "base")), 26)

    def test_r10_critical_sites_pass(self):
        self.assertEqual(len(v2.check_critical_sites(self.r10, "video-r10")), 26)

    def test_byte_flipped_pedestal_rejected(self):
        bad = bytearray(self.base)
        off = 0x40D24E50 - v2.EG_BASE_VA
        bad[off] ^= 1
        with self.assertRaisesRegex(ValueError, "pedestal_hook"):
            v2.check_critical_sites(bytes(bad), "base")

    def test_arbitrary_finalization_rejected(self):
        # Buffer-full bytes that merely *differ* from stock must not pass:
        # the older P-H3-1 sequence is a different exact postimage than r10.
        bad = bytearray(self.r10)
        off = 0x40D2586C - v2.EG_BASE_VA
        bad[off:off + len(PH3_1_BUFFERFULL)] = PH3_1_BUFFERFULL
        with self.assertRaisesRegex(ValueError, "bufferfull"):
            v2.check_critical_sites(bytes(bad), "video-r10")

    def test_byte_flipped_runtime_cave_rejected(self):
        bad = bytearray(self.r10)
        bad[0x401A0000 - v2.EG_BASE_VA + 100] ^= 1
        with self.assertRaisesRegex(ValueError, "runtime_cave_core"):
            v2.check_critical_sites(bytes(bad), "video-r10")

    def test_blacklevel_knot_drift_in_real_r10_rejected(self):
        bad = bytearray(self.r10)
        bad[v2.BLACK_KNOT_VA - v2.EG_BASE_VA] ^= 1
        with self.assertRaisesRegex(ValueError, "blacklevel_knots"):
            v2.check_critical_sites(bytes(bad), "video-r10")

    def test_byte_swapped_knots_in_real_r10_rejected(self):
        import struct as _struct
        bad = bytearray(self.r10)
        off = v2.BLACK_KNOT_VA - v2.EG_BASE_VA
        # Real bytes in the verified EG are LE; transplant the BE spelling.
        self.assertEqual(bytes(bad[off:off + 16]).hex(),
                         "cf0eb11094125816e21df52c1b4b6787")
        bad[off:off + 16] = b"".join(
            _struct.pack(">H", value) for value in v2.BLACK_KNOTS_AFFINE)
        with self.assertRaisesRegex(ValueError, "blacklevel_knots"):
            v2.check_critical_sites(bytes(bad), "video-r10")

    def test_blacklevel_stock_site_drift_in_real_r10_rejected(self):
        for va, pattern in ((0x40CB5A70, "black_white_ref"),
                            (0x40C90E90, "tempsrv"),
                            (0x406E803C, "makernote")):
            with self.subTest(va=hex(va)):
                bad = bytearray(self.r10)
                bad[va - v2.EG_BASE_VA] ^= 1
                with self.assertRaisesRegex(ValueError, pattern):
                    v2.check_critical_sites(bytes(bad), "video-r10")

    def test_relocated_fourcc_in_real_eg_rejected(self):
        bad = bytearray(self.base)
        # move NR3D presence: overwrite a NEV occurrence with NR3D
        pos = self.base.find(b"NEV")
        bad[pos:pos + 3] = b"NR3"
        bad[pos + 3:pos + 4] = b"D"
        with self.assertRaisesRegex(ValueError, "FourCC"):
            v2.check_fourcc_positions(bytes(bad), use_pinned=True)


@unittest.skipUnless(BASE_BODY.is_file(), "pinned real candidate body not present")
class RealBodyTests(unittest.TestCase):
    def test_body_directory_and_crcs_pass(self):
        rows = v2.parse_body(BASE_BODY.read_bytes())
        self.assertEqual(len(rows), 5)
        self.assertIn("eg2110_030102.bi", [r["name"] for r in rows])

    def test_body_component_tamper_rejected(self):
        body = bytearray(BASE_BODY.read_bytes())
        body[1000] ^= 1  # inside component 0 payload -> its CRC residue breaks
        with self.assertRaisesRegex(ValueError, "CRC"):
            v2.parse_body(bytes(body))


if __name__ == "__main__":
    unittest.main()
