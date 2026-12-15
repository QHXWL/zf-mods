#!/usr/bin/env python3
"""Library checks.  Needs your own stock inputs:
  ZF_STOCK_EG       eg2110_030100.bi
  ZF_STOCK_PACKAGE  Z_f_0301.bin      ZF_STREAM  zf-body-stream.bin      ZF_K8  zf-digest-suffix.bin
  ZF_V2_EG          (optional) the Fenestra v2 image whose package is known: proves the packaging step
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
LIB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LIB))
import build
import package as pkg

V2_PACKAGE = "22e62314970cd922d6f41af00286073451352fb1320bbc617751213908058211"
env = lambda name: Path(os.environ[name]).read_bytes()


class Library(unittest.TestCase):
    @unittest.skipUnless("ZF_STOCK_EG" in os.environ, "ZF_STOCK_EG not set")
    def test_reference_image_and_order(self):
        stock = env("ZF_STOCK_EG")
        index = json.loads((LIB / "library.json").read_text())
        eg, report = build.build_eg(stock, index["reference_version"])
        self.assertEqual(hashlib.sha256(eg).hexdigest(), index["reference_sha256"])
        self.assertEqual(len(report), len(index["features"]))
        # no record depends on another: reverse file order gives the same image
        out = bytearray(stock)
        for entry in reversed(index["features"]):
            build.zflib.apply_feature(stock, out, json.loads((LIB / "features" / f"{entry['id']}.json").read_text()),
                                      bytearray(len(stock)))
        build.zflib.set_version(stock, out, index["reference_version"])
        build.zflib.seal(out)
        self.assertEqual(bytes(out), eg)

    @unittest.skipUnless("ZF_STOCK_EG" in os.environ, "ZF_STOCK_EG not set")
    def test_modified_stock_is_refused(self):
        stock = bytearray(env("ZF_STOCK_EG"))
        stock[1000] ^= 1
        with self.assertRaises(ValueError):
            build.build_eg(bytes(stock), "03.01.03")

    @unittest.skipUnless("ZF_STOCK_EG" in os.environ, "ZF_STOCK_EG not set")
    def test_restore_stock_differs_only_in_version_and_crc(self):
        stock = env("ZF_STOCK_EG")
        eg, report = build.build_eg(stock, "03.01.04", features=False)
        allowed = {o + i for o in build.zflib.VERSION_OFFSETS for i in range(12)} | {len(stock) - 2, len(stock) - 1}
        self.assertEqual(report, [])
        self.assertTrue({i for i in range(len(stock)) if stock[i] != eg[i]} <= allowed)

    def test_alternating_version_resolution(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / ".last_version"
            self.assertEqual(build.resolve_version("auto", state_file=state), "03.01.01")
            self.assertEqual(build.resolve_version("auto", state_file=state), "03.01.00")
            self.assertEqual(build.resolve_version("auto", state_file=state), "03.01.01")
            self.assertEqual(build.resolve_version("03.01.00", state_file=state), "03.01.00")
            self.assertEqual(build.resolve_version("auto", state_file=state), "03.01.01")

    def test_development_replay_requires_tested_image(self):
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stock = root / 'stock.bi'
            stock.write_bytes(b'fixture')
            out = root / 'output'
            expected = hashlib.sha256(b'tested').hexdigest()
            owners = [str(i) for i in range(22)]
            index = dict(release_approved=False, version='03.01.00', stock_sha256=build.zflib.STOCK_EG_SHA,
                         reference_sha256=expected, implemented_steps=owners, resources={'pngs': 107},
                         features=[{'id': name} for name in owners])
            command = ['build.py', '--stock-eg', str(stock), '--development-library', str(root),
                       '--expect-eg-sha256', expected, '--version', '03.01.00', '--out', str(out)]
            with patch.object(sys, 'argv', command), patch.object(build, 'build_eg') as merge:
                for change in ({'version': '03.01.01'}, {'resources': {'pngs': 92}},
                               {'features': index['features'][:-1]}, {'reference_sha256': '0'*64}):
                    (root / 'library.json').write_text(json.dumps({**index, **change}))
                    with self.assertRaises(ValueError):
                        build.main()
                merge.assert_not_called()
                (root / 'library.json').write_text(json.dumps(index))
                merge.return_value = (b'unexpected', [])
                with self.assertRaisesRegex(ValueError, 'rebuilt EG'):
                    build.main()
                self.assertFalse(out.exists())

    def test_discarded_features_absent(self):
        index = json.loads((LIB / "library.json").read_text())
        ids = {f["id"] for f in index["features"]}
        self.assertNotIn("20-dual-slot", ids)
        self.assertNotIn("24-black-level", ids)
        self.assertNotIn("25-video-orientation", ids)

    @unittest.skipUnless("ZF_V2_EG" in os.environ, "ZF_V2_EG not set")
    def test_packaging_reproduces_the_camera_accepted_file(self):
        p = pkg.Package(env("ZF_STOCK_PACKAGE"), env("ZF_STREAM"), env("ZF_K8"))
        self.assertEqual(hashlib.sha256(p.build(env("ZF_V2_EG"), "03.01.02")).hexdigest(), V2_PACKAGE)


if __name__ == "__main__":
    unittest.main()
