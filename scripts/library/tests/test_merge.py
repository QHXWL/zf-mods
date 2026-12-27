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
from unittest.mock import patch

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parents[2]
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
import merge


class Release(unittest.TestCase):
    def test_integrity(self):
        index = merge.load_index(merge.LIB)
        self.assertEqual(index['stock_package_sha256'], merge.package.PACKAGE_SHA)
        self.assertEqual(set(index['versions']), set(merge.VERSIONS))
        entries = index['features']
        self.assertEqual(len({row['id'] for row in entries}), len(entries))
        for row in entries:
            raw = merge.read_library(merge.LIB / 'features' / (row['id'] + '.json'))
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row['sha256'])
            records = json.loads(raw)['records']
            self.assertEqual(len(records), row['records'])
            for _, size, _, ops in records:
                self.assertEqual(sum(op[2] if op[0] == 'c' else len(op[1]) // 2 for op in ops), size)

    def invoke(self, cwd, *args):
        return subprocess.run([sys.executable, '-I', '-B', str(SCRIPTS / 'merge.py'), *args], cwd=cwd,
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

    @unittest.skipUnless({'ZF_STOCK_PACKAGE', 'ZF_KEY_JSON'} <= os.environ.keys(), 'set ZF_STOCK_PACKAGE and ZF_KEY_JSON')
    def test_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / merge.FILENAME
            shutil.copyfile(os.environ['ZF_STOCK_PACKAGE'], source)
            index = merge.load_index(merge.LIB)
            self.assertIn('your own keys are required', self.invoke(tmp).stderr)
            wrong = base / 'wrong.json'
            wrong.write_text(json.dumps(dict(aes_key='00' * 32, ctr_iv='00' * 16, digest_suffix='00' * 8)))
            self.assertIn('KEY FAIL', self.invoke(tmp, '--key-json', str(wrong)).stderr)
            self.assertFalse((base / 'build').exists())
            for i, version in enumerate(merge.VERSIONS):
                args = ['--version', version, str(source)] if i else []
                args += ['--key-json', os.environ['ZF_KEY_JSON']]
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
            self.assertIn('SHA-256', self.invoke(tmp, '--out', 'bad', '--key-json', os.environ['ZF_KEY_JSON']).stderr)
            self.assertFalse((base / 'bad').exists())

    @unittest.skipUnless({'ZF_STOCK_PACKAGE', 'ZF_KEY_JSON'} <= os.environ.keys(), 'set ZF_STOCK_PACKAGE and ZF_KEY_JSON')
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            stock = Path(os.environ['ZF_STOCK_PACKAGE']).read_bytes()
            eg = merge.package.stock_eg(stock, key_json=os.environ['ZF_KEY_JSON'])
            lib = Path(tmp)
            shutil.copytree(merge.LIB / 'features', lib / 'features')
            index = lib / 'library.json'
            shutil.copyfile(merge.LIB / index.name, index)
            (lib / 'features' / '14-video-quality.json').write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, '14-video-quality'):
                merge.merge(stock, eg, merge.VERSIONS[0], lib)
            index.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'index changed'):
                merge.merge(stock, eg, merge.VERSIONS[0], lib)

    def test_windows_line_ends(self):
        """Git on Windows may check the library out with CRLF; the build must still accept it."""
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp) / 'library'
            shutil.copytree(merge.LIB, lib)
            for path in [lib / 'library.json', *sorted((lib / 'features').glob('*.json'))[:3]]:
                path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
            index = merge.load_index(lib)
            for row in index['features'][:3]:
                raw = merge.read_library(lib / 'features' / (row['id'] + '.json'))
                self.assertEqual(hashlib.sha256(raw).hexdigest(), row['sha256'])

    def test_any_folder_and_console(self):
        """Paths with spaces and Chinese, and a console that can show neither, must give a normal error or result."""
        env = dict(os.environ, PYTHONIOENCODING='ascii', PYTHONUTF8='0')
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / '\u5c3c\u5eb7 Zf files'
            shutil.copytree(SCRIPTS, place / 'scripts')
            stock = place / '\u539f\u7248 3.01.bin'
            stock.write_bytes(b'wrong')
            r = subprocess.run([sys.executable, '-B', str(place / 'scripts' / 'merge.py'), str(stock)], cwd=tmp, env=env,
                               capture_output=True, text=True, encoding='ascii')
            self.assertEqual(r.returncode, 2)
            self.assertIn('expected the original', r.stderr)
            self.assertNotIn('Traceback', r.stderr)
            data = b'1'
            (place / 'list.txt').write_text(hashlib.sha256(data).hexdigest() + '  Z_f_0301.bin\n', encoding='utf-8')
            stock.write_bytes(data)
            self.assertEqual(merge.verify_hashes(place / 'list.txt', stock), 1)

    def test_every_aes_route(self):
        """AES-256-CTR of every library here and of the plain Python one: NIST SP 800-38A, F.5.5."""
        pkg = merge.package
        key = bytes.fromhex('603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4')
        iv = bytes.fromhex('f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff')
        plain = bytes.fromhex('6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51'
                              '30c81c46a35ce411e5fbc1191a0a52eff69f2445df4f9b17ad2b417be66c3710')
        want = ('601ec313775789a5b7a7f504bbf3d228f443e3ca4d62b59aca84e990cacaf5c5'
                '2b0930daa23de94ce87017ba2d84988ddfc9c58db67aada613c2dd08457941a6')
        long = bytes(range(256)) * 9 + b'tail'
        want_long = pkg._python_aes256_ctr(long, key, iv)
        used = []
        for way in (pkg._python_aes256_ctr, pkg._cryptography_aes256_ctr,
                    pkg._apple_aes256_ctr if sys.platform == 'darwin' else pkg._openssl_aes256_ctr):
            try:
                got = way(plain, key, iv)
            except (ImportError, OSError, RuntimeError):
                continue
            used.append(way.__name__)
            self.assertEqual(got.hex(), want, way.__name__)
            self.assertEqual(way(long, key, iv), want_long, way.__name__)
        self.assertIn('_python_aes256_ctr', used)

    def test_key_file_with_byte_order_mark(self):
        """Notepad and PowerShell put a byte order mark in front of the key file."""
        with tempfile.TemporaryDirectory() as tmp:
            key = Path(tmp) / 'key.json'
            key.write_bytes(b'\xef\xbb\xbf{"aes_key": "00"}')
            seen = []
            original = merge.package.validate_key_entry_bytes
            try:
                merge.package.validate_key_entry_bytes = lambda *a, **k: seen.append(k) or dict(checks=[])
                with self.assertRaises(ValueError):
                    merge.package.stock_eg(b'', key_json=key)
            finally:
                merge.package.validate_key_entry_bytes = original
            self.assertEqual(json.loads(seen[0]['key_json_text']), {'aes_key': '00'})

    def test_key_validation_synthetic_zero_secret(self):
        # Synthetic test-only key material (zero real Nikon keys or firmware).
        pkg_mod = merge.package
        plain_body = bytearray(b' ' * 32 + b'SYNTHETIC-BODY-PAYLOAD' * 8 + b'\x00' * 16)
        eg_at, eg_size = 32, 32
        crc = pkg_mod.binascii.crc_hqx(bytes(plain_body[:-16]), 0).to_bytes(2, 'big')
        plain_body[-16:-14] = crc
        plain_body[-14:] = bytes(14)
        plain_body = bytes(plain_body)

        good_aes = bytes.fromhex('00112233445566778899aabbccddeeff0123456789abcdef0123456789abcdef')
        good_iv = bytes.fromhex('aabbccddeeff00112233445566778899')
        good_k8 = bytes.fromhex('1122334455667788')
        bad_k8 = bytes.fromhex('1122334455667789')

        # Build synthetic stream-encrypted package
        stream = bytes((i * 37 + 11) & 0xFF for i in range(len(plain_body)))
        enc_body = pkg_mod.xor(plain_body, stream)
        digest = hashlib.sha1(plain_body + good_k8).digest()
        pkg = b'\x42\x06\x01\xf5' + bytes(pkg_mod.DIGEST.start - 4) + digest + pkg_mod.tail(digest) + enc_body
        common = dict(
            expected_package_sha=hashlib.sha256(pkg).hexdigest(),
            expected_body_sha=hashlib.sha256(plain_body).hexdigest(),
            expected_eg_sha=hashlib.sha256(plain_body[eg_at:eg_at + eg_size]).hexdigest(),
            eg_at=eg_at,
            eg_size=eg_size,
            expected_body_size=len(plain_body),
        )
        ok = pkg_mod.validate_key_entry_bytes(pkg, stream_bytes=stream, k8_bytes=good_k8, **common)
        self.assertTrue(ok['passed'])
        self.assertEqual(ok['status'], 'KEY PASS')

        # Flip 1 bit of stream -> KEY FAIL
        bad_stream = bytes([stream[40] ^ 1 if i == 40 else b for i, b in enumerate(stream)])
        f_stream = pkg_mod.validate_key_entry_bytes(pkg, stream_bytes=bad_stream, k8_bytes=good_k8, **common)
        self.assertFalse(f_stream['passed'])
        self.assertEqual(f_stream['status'], 'KEY FAIL')

        # Flip 1 bit of K8 only -> KEY FAIL
        f_k8 = pkg_mod.validate_key_entry_bytes(pkg, stream_bytes=stream, k8_bytes=bad_k8, **common)
        self.assertFalse(f_k8['passed'])
        self.assertEqual(f_k8['status'], 'KEY FAIL')
        self.assertTrue(f_k8['cipher_key_ok'])
        self.assertFalse(f_k8['digest_suffix_ok'])

        enc_ctr = pkg_mod._aes256_ctr_body(plain_body, good_aes, good_iv)
        pkg_ctr = b'\x42\x06\x01\xf5' + bytes(pkg_mod.DIGEST.start - 4) + digest + pkg_mod.tail(digest) + enc_ctr
        common_ctr = dict(common, expected_package_sha=hashlib.sha256(pkg_ctr).hexdigest())
        mk = lambda a, iv, k: json.dumps({'aes_key': a, 'ctr_iv': iv, 'digest_suffix': k})
        ok_j = pkg_mod.validate_key_entry_bytes(pkg_ctr, key_json_text=mk(good_aes.hex(), good_iv.hex(), good_k8.hex()), **common_ctr)
        self.assertTrue(ok_j['passed'])
        self.assertEqual(ok_j['status'], 'KEY PASS')
        bad_aes_hex = ('01' + good_aes.hex()[2:])
        bad_iv_hex = ('ab' + good_iv.hex()[2:])
        for label, bad_json in (
            ('bad_aes', mk(bad_aes_hex, good_iv.hex(), good_k8.hex())),
            ('bad_iv', mk(good_aes.hex(), bad_iv_hex, good_k8.hex())),
            ('bad_k8', mk(good_aes.hex(), good_iv.hex(), bad_k8.hex())),
        ):
            r = pkg_mod.validate_key_entry_bytes(pkg_ctr, key_json_text=bad_json, **common_ctr)
            self.assertFalse(r['passed'], label)
            self.assertEqual(r['status'], 'KEY FAIL', label)

    def test_conflicting_key_flags_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for extra in (('--stream', 's.bin'), ('--k8', 'k.bin'), ('--stream', 's.bin', '--k8', 'k.bin')):
                r = self.invoke(tmp, '--key-json', 'k.json', *extra)
                self.assertEqual(r.returncode, 2, extra)
                self.assertIn('not both', r.stderr)
                self.assertNotIn('Traceback', r.stderr)

    def test_atomic_cleanup_on_readback_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            out = base / 'out_fail'
            existing = base / 'keep_existing'
            existing.mkdir()
            marker = existing / 'stay.txt'
            marker.write_text('keep', encoding='utf-8')
            fake_receipt = dict(release=merge.RELEASE, version=merge.VERSIONS[0],
                                stock_sha256=merge.package.PACKAGE_SHA,
                                package_sha256='0' * 64, bytes=4, features=[], camera_tested=False)
            with patch.object(merge, 'merge', return_value=(b'data', fake_receipt)), \
                 patch.object(merge, 'sha_file', return_value='f' * 64):
                with self.assertRaisesRegex(ValueError, 'readback failed'):
                    merge.build(base / 'unused.bin', {}, merge.VERSIONS[0], out, stock=b'x', eg=b'y')
            self.assertFalse(out.exists())
            with self.assertRaisesRegex(ValueError, 'already exists'):
                merge.build(base / 'unused.bin', {}, merge.VERSIONS[0], existing, stock=b'x', eg=b'y')
            self.assertTrue(marker.is_file())

    def test_all_prechecks_both_dirs_and_decodes_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            second = base / 'build' / merge.VERSIONS[1]
            second.mkdir(parents=True)
            r = self.invoke(tmp, '--all', '--key-json', 'k.json')
            self.assertEqual(r.returncode, 2)
            self.assertIn('already exists', r.stderr)
            self.assertFalse((base / 'build' / merge.VERSIONS[0]).exists())

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            stock_path = base / merge.FILENAME
            stock_path.write_bytes(b's')
            decode_calls = []
            build_calls = []
            old_cwd = Path.cwd()
            try:
                os.chdir(base)
                with patch.object(merge.package, 'PACKAGE_SIZE', 1), \
                     patch.object(merge.package, 'stock_eg',
                                  side_effect=lambda s, **k: decode_calls.append(s) or b'eg'), \
                     patch.object(merge, 'build',
                                  side_effect=lambda *a, **k: build_calls.append((a[2], k.get('stock'), k.get('eg')))):
                    merge.main([str(stock_path), '--all', '--key-json', 'k.json'])
            finally:
                os.chdir(old_cwd)
            self.assertEqual(len(decode_calls), 1)
            self.assertEqual([v for v, _, _ in build_calls], list(merge.VERSIONS))
            self.assertTrue(all(s == b's' and e == b'eg' for _, s, e in build_calls))

    def test_package_py_isolated_mode(self):
        r = subprocess.run([sys.executable, '-I', '-B', str(SCRIPTS / 'library' / 'package.py'), '--help'],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('KEY FAIL', r.stdout)

    @unittest.skipUnless({'ZF_STOCK_PACKAGE', 'ZF_KEY_JSON'} <= os.environ.keys(), 'set ZF_STOCK_PACKAGE and ZF_KEY_JSON')
    def test_all_real_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / merge.FILENAME
            shutil.copyfile(os.environ['ZF_STOCK_PACKAGE'], source)
            r = self.invoke(tmp, str(source), '--all', '--key-json', os.environ['ZF_KEY_JSON'])
            self.assertEqual(r.returncode, 0, r.stderr)
            index = merge.load_index(merge.LIB)
            for version in merge.VERSIONS:
                expected = index['versions'][version]['package_sha256']
                self.assertEqual(merge.sha_file(base / 'build' / version / merge.FILENAME), expected)


if __name__ == '__main__':
    unittest.main()
