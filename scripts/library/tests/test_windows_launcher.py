"""Run build-windows.ps1 and build-windows.bat for real (Windows only): Windows PowerShell 5.1 and, if there, 7."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[2]
SYSTEM = Path(os.environ.get('SystemRoot', 'C:/Windows')) / 'System32'
SHELLS = [str(SYSTEM / 'WindowsPowerShell/v1.0/powershell.exe')] + [p for p in [shutil.which('pwsh')] if p]


@unittest.skipUnless(sys.platform == 'win32', 'Windows only')
class Launcher(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.place = self.tmp / '\u5c3c\u5eb7 Zf [files]'
        shutil.copytree(SCRIPTS, self.place / 'scripts')
        self.stock = self.place / '\u539f\u7248 Z_f_0301.bin'
        self.stock.write_bytes(b'not the Nikon file')

    def env(self, *folders):
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith('PYTHON')}
        env['PATH'] = os.pathsep.join(map(str, [*folders, SYSTEM, SYSTEM / 'WindowsPowerShell/v1.0']))
        return env

    def ps(self, shell, *args, env=None, policy='Bypass'):
        return subprocess.run([shell, '-NoProfile', '-ExecutionPolicy', policy, '-File',
                               str(self.place / 'scripts/build-windows.ps1'), *map(str, args)],
                              cwd=self.tmp, env=env or self.env(Path(sys.executable).parent), capture_output=True, text=True,
                              errors='replace', timeout=300)

    def placeholder(self, name):
        """What the Microsoft Store entry does without Python: a message on the error output and code 9009."""
        folder = self.tmp / 'WindowsApps'
        folder.mkdir(exist_ok=True)
        (folder / (name + '.cmd')).write_text('@echo Python was not found; run without arguments to install 1>&2\n@exit /b 9009\n')
        return folder

    def test_own_tests_run_through_the_launcher(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                r = self.ps(shell, '-RunTests')
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn('OK', r.stderr + r.stdout)

    def test_wrong_file_and_missing_keys(self):
        key = self.place / 'key.json'
        key.write_text('{}')
        for shell in SHELLS:
            with self.subTest(shell=shell):
                r = self.ps(shell, '-Stock', self.stock, '-Version', '03.01.00', '-KeyJson', key)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn('expected the original', r.stdout + r.stderr)
                self.assertNotIn('Traceback', r.stdout + r.stderr)
                r = self.ps(shell, '-Stock', self.stock)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('own keys', r.stdout + r.stderr)
                r = self.ps(shell, '-Stock', self.stock, '-ValidateKey', '-KeyJson', key)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('KEY FAIL', r.stdout + r.stderr)

    def test_store_placeholder_does_not_stop_it(self):
        real = Path(sys.executable).parent
        fake = self.placeholder('python')
        self.placeholder('python3')
        self.placeholder('py')
        for shell in SHELLS:
            with self.subTest(shell=shell):
                r = self.ps(shell, '-RunTests', env=self.env(fake, real))
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                r = self.ps(shell, '-RunTests', env=self.env(fake))
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('not found', r.stdout + r.stderr)

    def test_batch_file_when_scripts_are_blocked(self):
        blocked = self.ps(SHELLS[0], '-RunTests', policy='Restricted')
        self.assertNotEqual(blocked.returncode, 0)
        cmd = [str(SYSTEM / 'cmd.exe'), '/d', '/c', str(self.place / 'scripts/build-windows.bat')]
        env = self.env(Path(sys.executable).parent)
        r = subprocess.run([*cmd, '-RunTests'], cwd=self.tmp, env=env, capture_output=True, text=True, errors='replace', timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = subprocess.run([*cmd, '-Stock', 'missing.bin'], cwd=self.tmp, env=env, capture_output=True, text=True,
                           errors='replace', timeout=300)
        self.assertNotEqual(r.returncode, 0)

    def test_rejects_partial_stream_k8_and_all_with_outdir(self):
        stream = self.place / 'stream.bin'
        stream.write_bytes(b's')
        k8 = self.place / 'k8.bin'
        k8.write_bytes(b'k')
        key = self.place / 'key.json'
        key.write_text('{}')
        for shell in SHELLS:
            with self.subTest(shell=shell):
                r = self.ps(shell, '-Stock', self.stock, '-ValidateKey', '-Stream', stream)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('KEY FAIL', r.stdout + r.stderr)
                r = self.ps(shell, '-Stock', self.stock, '-ValidateKey', '-K8', k8)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('KEY FAIL', r.stdout + r.stderr)
                r = self.ps(shell, '-Stock', self.stock, '-All', '-OutDir', str(self.place / 'out') + '\\', '-KeyJson', key)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('-OutDir', r.stdout + r.stderr)
                r = self.ps(shell, '-Stock', self.stock, '-KeyJson', key, '-Stream', stream, '-K8', k8)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('not both', r.stdout + r.stderr)
                r = self.ps(shell, '-Stock', self.stock, '-Version', '03.01.00', '-KeyJson', key,
                            '-OutDir', str(self.place / 'out dir') + '\\')
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn('expected the original', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
