"""Pack small fixture trees without touching a card or running a compiler."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.dont_write_bytecode = True
import desktop
import icons


class Layout(unittest.TestCase):
    def test_checksum_uses_portable_line_endings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "App 作品.zip"
            path.write_bytes(b"fixture")
            desktop.write_checksum(path)
            self.assertEqual(path.with_suffix(".zip.sha256").read_bytes(),
                             f"{desktop.sha(path)}  {path.name}\n".encode("utf-8"))

    def test_platform_resources(self):
        headers = {"macos": b"\xcf\xfa\xed\xfe\x0c\0\0\x01", "linux": b"\x7fELF",
                   "windows": b"MZ" + bytes(58) + b"\x40\0\0\0PE\0\0\x64\x86"}
        for target, header in headers.items():
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                app = root / "Test"
                gui, cli, tools = desktop.paths(app, target)
                resources = root / "embedded/sapp"
                resources.mkdir(parents=True)
                (root / "embedded/licenses").mkdir()
                for name in desktop.RESOURCES:
                    (resources / name).write_bytes(name.encode())
                for name in ["zf-repacker-gui", "zf-repacker"]:
                    binary = root / (name + gui.suffix)
                    binary.write_bytes(header)
                    binary.chmod(0o755)
                (resources / "sapp.exe").write_bytes(headers["windows"])
                (resources / "sapp").write_bytes(headers["macos"])
                with patch.object(desktop, "ROOT", root), patch.object(desktop, "mac_metadata"), \
                        patch.object(desktop, "runtime") as runtime:
                    desktop.assemble(app, target, root)
                self.assertEqual(runtime.called, target != "linux")
                self.assertEqual(gui.read_bytes(), header)
                self.assertEqual(cli.read_bytes(), header)
                self.assertEqual((tools / "sapp.exe").exists(), target == "windows")
                self.assertEqual((tools / "sapp").exists(), target == "macos")
                archive = root / "app.zip"
                desktop._zip_directory(app, archive)
                with ZipFile(archive) as z:
                    for name in desktop.RESOURCES:
                        self.assertEqual(z.read((tools / name).relative_to(root).as_posix()), name.encode())
                    if target == "linux" and desktop.HOST != "windows":
                        self.assertTrue(z.getinfo("Test/zf-repacker").external_attr >> 16 & 0o111)

    def test_archive_rejects_build_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "release.zip"
            for encoding in ("utf-8", "utf-16-le"):
                with ZipFile(path, "w") as archive:
                    archive.writestr("runtime/file", str(desktop.ROOT / "build").encode(encoding))
                with self.assertRaisesRegex(ValueError, "runtime/file"):
                    desktop.check_archive_paths(path)

    def test_wrong_platform_rejected(self):
        with self.assertRaises(ValueError):
            desktop.check_binary(desktop.ROOT / "embedded/sapp/sapp", "windows")
        with self.assertRaises(ValueError):
            desktop.check_binary(desktop.ROOT / "embedded/sapp/sapp.exe", "macos")

    def test_generated_icons_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            icons.windows_assets(Path(tmp))
            for name in ["AppIcon.ico", "window.png"]:
                self.assertEqual((Path(tmp) / name).read_bytes(),
                                 (desktop.ROOT / "crates/zf-repacker-gui/assets" / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
