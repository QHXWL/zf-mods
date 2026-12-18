"""Check the downloadable builder using only the Python standard library."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import merge


class Release(unittest.TestCase):
    def test_integrity(self):
        index = merge.load_index(merge.LIB)
        self.assertEqual(index['stock_package_sha256'], merge.package.PACKAGE_SHA)
        self.assertEqual(set(index['versions']), set(merge.VERSIONS))
        entries = index['features']
        self.assertEqual(len({row['id'] for row in entries}), len(entries))
        for row in entries:
            raw = (merge.LIB / 'features' / (row['id'] + '.json')).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row['sha256'])
            records = json.loads(raw)['records']
            self.assertEqual(len(records), row['records'])
            self.assertEqual(sum(size - bytes.fromhex(ops[0][1]).count(0) for _, size, _, ops in records), row['bytes'])

    def invoke(self, cwd, *args):
        return subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'merge.py'), *args], cwd=cwd,
                              capture_output=True, text=True)

    def test_rejects_bad_input_and_existing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / merge.FILENAME
            bad.write_bytes(b'wrong')
            self.assertNotEqual(self.invoke(tmp).returncode, 0)
            self.assertFalse((Path(tmp) / 'build').exists())
            self.assertIn('already exists', self.invoke(tmp, '--out', '.').stderr)
            self.assertEqual(bad.read_bytes(), b'wrong')
            self.assertNotEqual(self.invoke(tmp, '--version', '03.02.00').returncode, 0)

    @unittest.skipUnless('ZF_STOCK_PACKAGE' in os.environ, 'set ZF_STOCK_PACKAGE for package tests')
    def test_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / merge.FILENAME
            shutil.copyfile(os.environ['ZF_STOCK_PACKAGE'], source)
            index = merge.load_index(merge.LIB)
            for i, version in enumerate(merge.VERSIONS):
                args = ['--version', version, str(source)] if i else []
                result = self.invoke(tmp, *args)
                self.assertEqual(result.returncode, 0, result.stderr)
                directory = base / 'build' / version
                receipt = json.loads((directory / 'receipt.json').read_bytes())
                self.assertEqual(receipt['version'], version)
                expected = index['versions'][version]['package_sha256']
                self.assertEqual(receipt['package_sha256'], expected)
                self.assertIn('already exists', self.invoke(tmp, *args).stderr)
                self.assertEqual(merge.sha((directory / merge.FILENAME).read_bytes()), expected)
            self.assertEqual(merge.sha(source.read_bytes()), merge.package.PACKAGE_SHA)
            with source.open('r+b') as f:
                f.write(bytes([source.read_bytes()[0] ^ 1]))
            self.assertIn('SHA-256', self.invoke(tmp, '--out', 'bad').stderr)
            self.assertFalse((base / 'bad').exists())

    @unittest.skipUnless('ZF_STOCK_PACKAGE' in os.environ, 'set ZF_STOCK_PACKAGE for tamper tests')
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            stock = Path(os.environ['ZF_STOCK_PACKAGE']).read_bytes()
            lib = Path(tmp)
            shutil.copytree(merge.LIB / 'features', lib / 'features')
            index = lib / 'library.json'
            shutil.copyfile(merge.LIB / index.name, index)
            (lib / 'features' / '14-video-quality.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, '14-video-quality'):
                merge.merge(stock, merge.VERSIONS[0], lib)
            index.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'index changed'):
                merge.merge(stock, merge.VERSIONS[0], lib)


if __name__ == '__main__':
    unittest.main()
