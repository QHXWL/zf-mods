"""Toolkit tests: synthetic-fixture negative/determinism tests plus
pinned-identity tests against the real stock package when it is available.

No stock bytes or firmware content are stored in this file; synthetic fixtures
are generated deterministically at runtime.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLKIT = ROOT / 'toolkit'
CATALOG = ROOT / 'presets' / 'catalog.json'
sys.path.insert(0, str(TOOLKIT))

STOCK_PATH = Path('~/GitHub/zf-fw/firmware/packages/Z_f_0301.bin')
STOCK_SHA256 = 'bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6'
OUTPUT_SHA256 = '22e62314970cd922d6f41af00286073451352fb1320bbc617751213908058211'
EG_SHA256 = 'e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9'
FINAL_OUTPUT_SHA256 = '88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa'
FINAL_EG_SHA256 = 'da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680'
FINAL_RECIPE_SHA256 = '0bc22c5174bab91a4677e1e0e2d6f21b71bb88512cda4f5ef9c09f75b258a8e5'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def make_fixture(tmp):
    """Synthetic stock/target with two changed windows, one buildable and one
    blocked preset, and a conflicting pair. Returns (catalog_path, stock, target)."""
    stock = bytes((i * 7 + 3) % 256 for i in range(8192))
    target = bytearray(stock)
    target[100:104] = b'ABCD'
    target[200:210] = b'0123456789'
    target = bytes(target)
    blob = b'ABCD0123456789'
    extents = [
        {'offset': 100, 'bytes': 4, 'old_sha256': sha(stock[100:104]),
         'new_sha256': sha(b'ABCD')},
        {'offset': 200, 'bytes': 10, 'old_sha256': sha(stock[200:210]),
         'new_sha256': sha(b'0123456789')},
    ]
    recipes = tmp / 'recipes'
    recipes.mkdir()
    (recipes / 'one.delta').write_bytes(blob)
    recipe = {
        'schema': 1, 'id': 'one', 'title': 'fixture',
        'input': {'bytes': len(stock), 'sha256': sha(stock)},
        'output': {'bytes': len(target), 'sha256': sha(target)},
        'delta': {'file': 'one.delta', 'bytes': len(blob), 'sha256': sha(blob)},
        'extents': extents,
    }
    (recipes / 'one.json').write_text(json.dumps(recipe))
    recipe_sha = sha((recipes / 'one.json').read_bytes())
    # A second recipe overlapping the first window (structural conflict).
    (recipes / 'two.delta').write_bytes(b'WXYZ')
    two = dict(recipe, id='two',
               delta={'file': 'two.delta', 'bytes': 4, 'sha256': sha(b'WXYZ')},
               extents=[{'offset': 102, 'bytes': 4, 'old_sha256': sha(stock[102:106]),
                         'new_sha256': sha(b'WXYZ')}])
    (recipes / 'two.json').write_text(json.dumps(two))
    two_sha = sha((recipes / 'two.json').read_bytes())
    out = {'bytes': len(target), 'sha256': sha(target), 'name': 'fixture.research'}
    catalog = {
        'schema': 1,
        'input': {'bytes': len(stock), 'sha256': sha(stock)},
        'features': [{'id': 'f-one', 'title': 'one'}, {'id': 'f-two', 'title': 'two'}],
        'presets': [
            {'id': 'one', 'status': 'buildable', 'title': 'one',
             'recipe': 'recipes/one.json', 'recipe_sha256': recipe_sha,
             'features': ['f-one'], 'conflicts': ['two'], 'output': out},
            {'id': 'two', 'status': 'buildable', 'title': 'two',
             'recipe': 'recipes/two.json', 'recipe_sha256': two_sha,
             'features': ['f-two'], 'conflicts': ['one'],
             'output': {'bytes': len(stock), 'sha256': sha(stock),
                        'name': 'two.research'}},
            {'id': 'blocked', 'status': 'blocked', 'title': 'blocked',
             'features': [], 'conflicts': [], 'blocked_reason': 'fixture blocker'},
        ],
        'combinations': [],
    }
    (tmp / 'catalog.json').write_text(json.dumps(catalog))
    return tmp / 'catalog.json', stock, target


def run_cli(script, *args):
    return subprocess.run([sys.executable, '-B', str(TOOLKIT / script)] +
                          [str(a) for a in args],
                          capture_output=True, text=True)


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        tmp = Path(self.tmpdir.name)
        self.catalog, self.stock, self.target = make_fixture(tmp)
        sys.path.insert(0, str(TOOLKIT))

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_build_and_verify_round_trip(self):
        from zfpatch.builder import build_pair
        import verify
        out, report = build_pair(self.catalog, self.stock, ['one'])
        self.assertEqual(out, self.target)
        self.assertEqual(report['output_sha256'], sha(self.target))
        self.assertTrue(report['all_bytes_outside_windows_preserved'])
        result = verify.verify_pair(self.catalog, self.stock, out, ['one'])
        self.assertEqual(result['status'], 'PASS')

    def test_deterministic_build(self):
        from zfpatch.builder import build_pair
        first, _ = build_pair(self.catalog, self.stock, ['one'])
        second, _ = build_pair(self.catalog, self.stock, ['one'])
        self.assertEqual(first, second)

    def test_wrong_input_rejected(self):
        from zfpatch.builder import build_pair
        bad = bytes([self.stock[0] ^ 1]) + self.stock[1:]
        with self.assertRaises(ValueError):
            build_pair(self.catalog, bad, ['one'])

    def test_corrupted_delta_blob_rejected(self):
        from zfpatch.builder import build_pair
        blob = Path(self.catalog).parent / 'recipes' / 'one.delta'
        raw = bytearray(blob.read_bytes())
        raw[0] ^= 1
        blob.write_bytes(raw)
        with self.assertRaises(ValueError):
            build_pair(self.catalog, self.stock, ['one'])

    def test_tampered_recipe_rejected(self):
        from zfpatch.builder import build_pair
        recipe = Path(self.catalog).parent / 'recipes' / 'one.json'
        data = json.loads(recipe.read_text())
        data['extents'][0]['new_sha256'] = '0' * 64
        recipe.write_text(json.dumps(data))
        # The catalog digest pins the recipe; any edit is caught before use.
        with self.assertRaises(ValueError):
            build_pair(self.catalog, self.stock, ['one'])

    def test_blocked_preset_rejected(self):
        from zfpatch.builder import build_pair
        with self.assertRaises(ValueError) as ctx:
            build_pair(self.catalog, self.stock, ['blocked'])
        self.assertIn('blocked', str(ctx.exception))

    def test_conflicting_presets_rejected(self):
        from zfpatch.builder import build_pair
        import verify
        with self.assertRaises(ValueError) as ctx:
            build_pair(self.catalog, self.stock, ['one', 'two'])
        self.assertIn('Conflicting', str(ctx.exception))
        with self.assertRaises(ValueError):
            verify.verify_pair(self.catalog, self.stock, self.target, ['one', 'two'])

    def test_unreviewed_combination_is_rejected(self):
        # Individual recipes can overlap, so a multi-preset build needs one composed recipe.
        catalog = json.loads(self.catalog.read_text())
        for p in catalog['presets']:
            p['conflicts'] = []
        self.catalog.write_text(json.dumps(catalog))
        import verify
        with self.assertRaises(ValueError) as ctx:
            verify.verify_pair(self.catalog, self.stock, self.target, ['one', 'two'])
        self.assertRegex(str(ctx.exception).lower(), 'overlap|not reviewed')

    def test_reviewed_combination_uses_its_own_stock_recipe(self):
        from zfpatch.builder import build_pair
        import verify

        catalog = json.loads(self.catalog.read_text())
        for preset in catalog['presets']:
            preset['conflicts'] = []
        replacement = b'joined'
        target = self.stock[:100] + replacement + self.stock[106:]
        recipes = self.catalog.parent / 'recipes'
        (recipes / 'one-two.delta').write_bytes(replacement)
        recipe_path = recipes / 'one-two.json'
        output = {'bytes': len(target), 'sha256': sha(target)}
        recipe = {'id': 'one-two', 'schema': 1, 'presets': ['one', 'two'],
                  'input': catalog['input'], 'output': output,
                  'delta': {'file': 'one-two.delta', 'bytes': len(replacement), 'sha256': sha(replacement)},
                  'extents': [{'offset': 100, 'bytes': len(replacement), 'old_sha256': sha(self.stock[100:106]),
                               'new_sha256': sha(replacement)}]}
        recipe_path.write_text(json.dumps(recipe))
        combo = {'id': 'one-two', 'presets': ['one', 'two'], 'recipe': 'recipes/one-two.json',
                 'recipe_sha256': sha(recipe_path.read_bytes()), 'output': {**output, 'name': 'one-two.research'}}
        catalog['combinations'] = [combo]
        self.catalog.write_text(json.dumps(catalog))

        result, report = build_pair(self.catalog, self.stock, ['two', 'one'])
        self.assertEqual(result, target)
        self.assertEqual(report['presets'], ['one', 'two'])
        self.assertEqual(verify.verify_pair(self.catalog, self.stock, result, ['one', 'two'], 'one-two.research')['status'], 'PASS')

        recipe['presets'] = ['two', 'one']
        recipe_path.write_text(json.dumps(recipe))
        combo['recipe_sha256'] = sha(recipe_path.read_bytes())
        self.catalog.write_text(json.dumps(catalog))
        with self.assertRaisesRegex(ValueError, 'selection'):
            build_pair(self.catalog, self.stock, ['one', 'two'])
        with self.assertRaisesRegex(ValueError, 'selection'):
            verify.verify_pair(self.catalog, self.stock, result, ['one', 'two'])

    def test_corrupted_output_changed_window(self):
        import verify
        bad = bytearray(self.target)
        bad[100] ^= 1
        with self.assertRaises(ValueError):
            verify.verify_pair(self.catalog, self.stock, bytes(bad), ['one'])

    def test_corrupted_output_preserved_byte(self):
        import verify
        bad = bytearray(self.target)
        bad[500] ^= 1
        with self.assertRaises(ValueError):
            verify.verify_pair(self.catalog, self.stock, bytes(bad), ['one'])

    def test_cli_non_overwrite(self):
        outdir = Path(self.tmpdir.name) / 'out'
        stock_file = Path(self.tmpdir.name) / 'stock.bin'
        stock_file.write_bytes(self.stock)
        args = [stock_file, '--presets', 'one', '--catalog', self.catalog,
                '--output', outdir]
        first = run_cli('patch.py', *args)
        self.assertEqual(first.returncode, 0, first.stderr)
        second = run_cli('patch.py', *args)
        self.assertNotEqual(second.returncode, 0)
        self.assertIn('already exists', second.stderr)

    def test_cli_check(self):
        stock_file = Path(self.tmpdir.name) / 'stock.bin'
        stock_file.write_bytes(self.stock)
        result = run_cli('patch.py', stock_file, '--check', '--catalog', self.catalog)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('COMPATIBLE', result.stdout)

    def test_cli_wrong_input(self):
        stock_file = Path(self.tmpdir.name) / 'stock.bin'
        stock_file.write_bytes(bytes([self.stock[0] ^ 1]) + self.stock[1:])
        result = run_cli('patch.py', stock_file, '--check', '--catalog', self.catalog)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ERROR:', result.stderr)

    def test_verifier_rejects_wrong_actual_filename(self):
        import verify
        with self.assertRaisesRegex(ValueError, 'filename'):
            verify.verify_pair(self.catalog, self.stock, self.target, ['one'], 'actually.bin')
        with self.assertRaisesRegex(ValueError, 'filename'):
            verify.verify_pair(self.catalog, self.stock, self.target, ['one'], 'other.research')

    def test_catalog_rejects_unsafe_output_names(self):
        from zfpatch.catalog import Catalog
        import verify
        for name in ('../escaped.research', '/tmp/escaped.research', 'nested/out.research',
                     'actually.bin', 'fixture.research.bin', 'fixture'):
            catalog = json.loads(self.catalog.read_text())
            catalog['presets'][0]['output']['name'] = name
            self.catalog.write_text(json.dumps(catalog))
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    Catalog(self.catalog)
                with self.assertRaises(ValueError):
                    verify.verify_pair(self.catalog, self.stock, self.target, ['one'])

    def test_cli_output_escape_creates_nothing(self):
        catalog = json.loads(self.catalog.read_text())
        catalog['presets'][0]['output']['name'] = '../escaped.research'
        self.catalog.write_text(json.dumps(catalog))
        stock_file = Path(self.tmpdir.name) / 'stock.bin'
        stock_file.write_bytes(self.stock)
        outdir = Path(self.tmpdir.name) / 'out'
        result = run_cli('patch.py', stock_file, '--presets', 'one', '--catalog', self.catalog,
                         '--output', outdir)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(outdir.exists())
        self.assertFalse((Path(self.tmpdir.name) / 'escaped.research').exists())

    def test_verifier_imports_no_builder(self):
        import ast
        tree = ast.parse((TOOLKIT / 'verify.py').read_text())
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(a.name.split('.')[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split('.')[0])
        self.assertNotIn('zfpatch', imports)
        self.assertNotIn('patch', imports)


class PinnedIdentityTests(unittest.TestCase):
    """Catalog and recipe integrity against the pinned release identities."""

    def test_catalog_pins(self):
        catalog = json.loads(CATALOG.read_text())
        self.assertEqual(catalog['input']['sha256'], STOCK_SHA256)
        self.assertEqual(catalog['input']['bytes'], 107820261)
        self.assertEqual(catalog['default_preset'], 'fenestra-v2-compose-final')
        preset = next(p for p in catalog['presets'] if p['id'] == 'fenestra-v2-language')
        self.assertEqual(preset['output']['sha256'], OUTPUT_SHA256)
        self.assertEqual(preset['output']['eg_sha256'], EG_SHA256)
        self.assertFalse(preset['output']['name'].endswith('.bin'))
        recipe_path = CATALOG.parent / preset['recipe']
        self.assertEqual(sha(recipe_path.read_bytes()), preset['recipe_sha256'])
        final = next(p for p in catalog['presets'] if p['id'] == 'fenestra-v2-compose-final')
        self.assertEqual(final['output']['sha256'], FINAL_OUTPUT_SHA256)
        self.assertEqual(final['output']['eg_sha256'], FINAL_EG_SHA256)
        self.assertEqual(final['recipe_sha256'], FINAL_RECIPE_SHA256)
        self.assertEqual(final['output']['name'],
                         'Z_f_0301.fenestra-v2-compose-final-030102.research')
        language = next(p for p in catalog['presets'] if p['id'] == 'language-29-only')
        self.assertEqual(language['output']['sha256'], '9bf65619af14a7afd9fdec34b9a2d5f72596c68dbcde483e62f983ad913b908a')
        blocked = [p['id'] for p in catalog['presets'] if p['status'] == 'blocked']
        self.assertEqual(sorted(blocked),
                         ['fenestra-nloader', 'hplus-12bit', 'log3g10', 'native-burst', 'nloader', 'nraw-open-gate',
                          'per-format-log', 'prores-422', 'prores-raw', 'still-crops'])
        for p in catalog['presets']:
            if p['status'] == 'blocked':
                self.assertTrue(p['blocked_reason'])

    def test_recipe_integrity(self):
        import verify
        catalog = json.loads(CATALOG.read_text())
        preset = next(p for p in catalog['presets'] if p['id'] == 'fenestra-v2-language')
        spans = verify.load_recipe(CATALOG.parent.resolve(), preset)
        self.assertEqual(len(spans), 45)
        self.assertEqual(sum(s[1] for s in spans), 284552)


@unittest.skipUnless(STOCK_PATH.is_file(), 'Pinned stock package not present')
class RealInputTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.out = Path(self.tmpdir.name) / 'out'

    def tearDown(self):
        self.tmpdir.cleanup()

    def build(self):
        result = run_cli('patch.py', STOCK_PATH, '--output', self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_stock_to_candidate_round_trip(self):
        # No --presets: the CLI default is the full final route, and the
        # printed summary carries the final package/EG/recipe hashes.
        report = self.build()
        self.assertEqual(report['sha256'], FINAL_OUTPUT_SHA256)
        self.assertEqual(report['eg_sha256'], FINAL_EG_SHA256)
        self.assertEqual(report['recipe_sha256'], FINAL_RECIPE_SHA256)
        name = report['output'].rsplit('/', 1)[-1]
        self.assertFalse(name.endswith('.bin'))
        self.assertEqual(report['presets'], ['fenestra-v2-compose-final'])
        verify = run_cli('verify.py', STOCK_PATH, report['output'])
        self.assertEqual(verify.returncode, 0, verify.stderr)
        self.assertEqual(json.loads(verify.stdout)['status'], 'PASS')

    def test_real_determinism(self):
        first = self.build()
        second_out = Path(self.tmpdir.name) / 'out2'
        second = run_cli('patch.py', STOCK_PATH, '--presets', 'fenestra-v2-compose-final',
                         '--output', second_out)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(Path(first['output']).read_bytes(),
                         (second_out / 'Z_f_0301.fenestra-v2-compose-final-030102.research').read_bytes())

    def test_real_corrupted_output_rejected(self):
        report = self.build()
        path = Path(report['output'])
        bad = bytearray(path.read_bytes())
        bad[0x500] ^= 1  # preserved region
        bad_path = self.out / 'corrupted.research'
        bad_path.write_bytes(bad)
        result = run_cli('verify.py', STOCK_PATH, bad_path, '--presets',
                         'fenestra-v2-compose-final')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ERROR:', result.stderr)

    def test_real_corrupted_window_rejected(self):
        report = self.build()
        path = Path(report['output'])
        bad = bytearray(path.read_bytes())
        bad[0x240] ^= 1  # first changed window
        bad_path = self.out / 'corrupted.research'
        bad_path.write_bytes(bad)
        result = run_cli('verify.py', STOCK_PATH, bad_path, '--presets',
                         'fenestra-v2-compose-final')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ERROR:', result.stderr)

    def test_real_wrong_input_rejected(self):
        report = self.build()
        wrong = Path(self.tmpdir.name) / 'wrong.bin'
        bad = bytearray(STOCK_PATH.read_bytes())
        bad[0x500] ^= 1
        wrong.write_bytes(bad)
        result = run_cli('verify.py', wrong, report['output'], '--presets',
                         'fenestra-v2-compose-final')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ERROR:', result.stderr)

    def test_language_only_round_trip(self):
        result = run_cli('patch.py', STOCK_PATH, '--presets', 'language-29-only',
                         '--output', self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['sha256'], '9bf65619af14a7afd9fdec34b9a2d5f72596c68dbcde483e62f983ad913b908a')
        verified = run_cli('verify.py', STOCK_PATH, report['output'], '--presets', 'language-29-only')
        self.assertEqual(verified.returncode, 0, verified.stderr)

    def test_real_blocked_preset_rejected(self):
        outdir = Path(self.tmpdir.name) / 'blocked-out'
        result = run_cli('patch.py', STOCK_PATH, '--presets', 'nraw-open-gate',
                         '--output', outdir)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('blocked', result.stderr)
        self.assertFalse(outdir.exists())


if __name__ == '__main__':
    unittest.main()
