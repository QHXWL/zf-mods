#!/usr/bin/env python3
"""Build a self-contained desktop release from the frozen application checkout."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zipfile

sys.dont_write_bytecode = True
import icons

ROOT = Path(__file__).resolve().parents[1]
APP = "ZfFirmwareRepacker"
HOST = {"darwin": "macos", "win32": "windows"}.get(sys.platform, "linux")
PYTHON = "3.13.18"
RUNTIMES = {"windows": f"cpython-{PYTHON}-windows-x86_64-none",
            "macos": f"cpython-{PYTHON}-macos-aarch64-none"}
SERIAL_SHA = "c4451db6ba391ca6ca299fb3ec7bae67a5c55dde170964c7a14ceefec02f2cf0"
RESOURCES = ("constants.py", "rev43_usb.py", "zf_sapp_usb.py", "eg-references.json", "SAPPLED.BIN")


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 21), b""):
            h.update(chunk)
    return h.hexdigest()


@contextmanager
def _temp_dir(dir=None, prefix=None):
    """Temporary directory with Windows retry loop on cleanup (Python 3.9 compatible)."""
    path = Path(tempfile.mkdtemp(dir=dir, prefix=prefix))
    try:
        yield path
    finally:
        for wait in (0.2, 0.5, 1.0, 2.0, 4.0):
            try:
                shutil.rmtree(path)
                break
            except FileNotFoundError:
                break
            except PermissionError:
                if os.name != "nt":
                    raise
                time.sleep(wait)
        else:
            shutil.rmtree(path, ignore_errors=(os.name == "nt"))


def run(*cmd, cwd=ROOT):
    subprocess.run(cmd, cwd=cwd, check=True)


def version():
    text = (ROOT / "Cargo.toml").read_text(encoding="utf-8")
    return re.search(r'(?ms)^\[workspace\.package\].*?^version\s*=\s*"([^"]+)"', text)[1]


def check_inputs():
    meta = json.loads((ROOT / "embedded/library-meta.json").read_bytes())
    helper = (ROOT / "embedded/sapp/constants.py").read_text(encoding="utf-8")
    if f'SUITE_VERSION = "v{version()}"' not in helper or sha(ROOT / "embedded/zf-mods-library.zfm") != meta["container_sha256"]:
        raise ValueError("Version of the USB helper or mod library file mismatch")
    for name in RESOURCES:
        if sha(ROOT / "embedded/sapp" / name) != meta["sapp_files_sha256"][name]:
            raise ValueError(f"Resource differs from synchronized library: {name}")


MACOS_MIN = "13.0"


def check_macos_version(path):
    """A program built for a newer macOS than the app declares would fail only at the camera."""
    build = subprocess.run(["xcrun", "vtool", "-show-build", path], check=True, capture_output=True, text=True).stdout
    needed = re.search(r"\b(?:minos|version) (\d+)\.(\d+)", build)
    if not needed or tuple(map(int, needed.groups())) > tuple(map(int, MACOS_MIN.split("."))):
        raise ValueError(f"{path.name} needs a newer macOS than {MACOS_MIN}")


def check_binary(path, target):
    with path.open("rb") as stream:
        header = stream.read(64)
        if target == "windows" and header.startswith(b"MZ"):
            stream.seek(struct.unpack_from("<I", header, 60)[0])
            if stream.read(6) == b"PE\0\0\x64\x86":
                return
        if target == "macos" and header.startswith(b"\xcf\xfa\xed\xfe\x0c\0\0\x01"):
            return
        if target == "linux" and header.startswith(b"\x7fELF"):
            return
    raise ValueError(f"Wrong architecture or executable format for {target}: {path.name}")


def runtime(tools, target):
    # uv verifies its pinned Python distribution on download. Copy the interpreter
    # and stdlib only. No venv, pip, project paths or developer site-packages.
    cache = ROOT / "target/desktop-python"
    key = RUNTIMES[target]
    source = cache / key
    if not source.is_dir():
        run("uv", "python", "install", "--no-bin", "--no-registry", "-i", cache, key)
    win = target == "windows"
    dest = tools / "runtime"
    lib = Path("Lib" if win else "lib/python3.13")
    # uv writes the absolute installation prefix to Python extension build metadata.
    # This runtime only executes the bundled scripts. No extension builds or installs.
    shutil.copytree(source / lib, dest / lib, ignore=shutil.ignore_patterns(
        "__pycache__", "*.pyc", "site-packages", "config-*", "_tkinter.*", "_xxtestfuzz.*",
        "_sysconfigdata*", "_sysconfig_vars*", "ensurepip", "idlelib", "tkinter", "turtledemo", "test", "tests"))
    if win:
        for name in ("python.exe", "python313.dll", "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
            shutil.copy2(source / name, dest / name)
        shutil.copy2(source / "LICENSE.txt", dest)
        shutil.copytree(source / "DLLs", dest / "DLLs", ignore=shutil.ignore_patterns(
            "_test*", "_tkinter*", "tk*.dll", "tcl*.dll", "*sqlite*"))
        wheel = ROOT / "embedded/windows/pyserial-3.5-py2.py3-none-any.whl"
        if sha(wheel) != SERIAL_SHA:
            raise ValueError("pySerial wheel checksum mismatch")
        with zipfile.ZipFile(wheel) as archive:
            for name in archive.namelist():
                if name.startswith("serial/") and name.endswith(".py"):
                    archive.extract(name, dest / lib)
        exe = dest / "python.exe"
    else:
        exe = dest / "bin/python3"
        exe.parent.mkdir()
        shutil.copy2(source / "bin/python3.13", exe)
        # Some CPython builds provide binascii, zlib and other stdlib modules
        # as separate Mach-O extensions. Sign these before sealing the app.
        for module in sorted((dest / lib / "lib-dynload").glob("*.so")):
            run("codesign", "--force", "--sign", "-", module)
        run("codesign", "--force", "--sign", "-", exe)
    check_binary(exe, target)
    return exe


def mac_metadata(app):
    contents = app / "Contents"
    manifest = dict(CFBundleDevelopmentRegion="en", CFBundleDisplayName="Zf Firmware Repacker",
                    CFBundleExecutable=APP, CFBundleIconFile="AppIcon",
                    CFBundleIdentifier="org.zfresearch.ZfFirmwareRepacker",
                    CFBundleInfoDictionaryVersion="6.0", CFBundleName="Zf Firmware Repacker",
                    CFBundlePackageType="APPL", CFBundleShortVersionString=version(),
                    CFBundleVersion=version(), LSApplicationCategoryType="public.app-category.developer-tools",
                    LSMinimumSystemVersion=MACOS_MIN, NSHighResolutionCapable=True,
                    NSSupportsAutomaticGraphicsSwitching=True)
    (contents / "Info.plist").write_bytes(plistlib.dumps(manifest))
    (contents / "PkgInfo").write_bytes(b"APPL????")
    with tempfile.TemporaryDirectory() as temp:
        icons_dir = Path(temp) / "AppIcon.iconset"
        icons.mac_iconset(icons_dir)
        run("iconutil", "-c", "icns", icons_dir, "-o", contents / "Resources/AppIcon.icns")
    run("codesign", "--force", "--deep", "--sign", "-", app)
    run("codesign", "--verify", "--deep", "--strict", app)


def paths(app, target):
    mac = target == "macos"
    suffix = ".exe" if target == "windows" else ""
    executables = app / "Contents/MacOS" if mac else app
    resources = app / "Contents/Resources" if mac else app
    return executables / (APP + suffix), executables / ("zf-repacker" + suffix), resources / "sapp"


def assemble(app, target, binaries):
    gui, cli, tools = paths(app, target)
    gui.parent.mkdir(parents=True, exist_ok=True)
    tools.mkdir(parents=True)
    for name, dest in (("zf-repacker-gui", gui), ("zf-repacker", cli)):
        src = binaries / (name + dest.suffix)
        check_binary(src, target)
        shutil.copy2(src, dest)
    embedded = ROOT / "embedded/sapp"
    for name in RESOURCES:
        shutil.copy2(embedded / name, tools / name)
    native = embedded / ("sapp" + gui.suffix)
    if target != "linux" or (native.is_file() and native.read_bytes()[:4] == b"\x7fELF"):
        check_binary(native, target)
        shutil.copy2(native, tools / native.name)
    shutil.copytree(ROOT / "embedded/licenses", tools / "licenses")
    if target in RUNTIMES:
        runtime(tools, target)
    if target == "macos":
        mac_metadata(app)


def smoke(app, target):
    gui, cli, tools = paths(app, target)
    for exe in [gui, cli]:
        check_binary(exe, target)
    if target != "linux":
        check_binary(tools / ("sapp" + gui.suffix), target)
        interpreter = tools / ("runtime/python.exe" if target == "windows" else "runtime/bin/python3")
        check_binary(interpreter, target)
    for name in RESOURCES:
        if sha(tools / name) != sha(ROOT / "embedded/sapp" / name):
            raise ValueError(f"Packaged helper differs: {name}")
    if target != HOST:
        print(f"Cross-build for {target}: files and architecture checked. Native runtime tests pending.")
        return
    run(gui, "--check-bundle", cwd=app.parent)
    if target == "macos":
        for exe in (gui, cli, tools / "sapp", interpreter):
            check_macos_version(exe)
        run("codesign", "--verify", "--deep", "--strict", app)


def move(source, dest):
    """Rename. Windows refuses it for a moment while a virus scanner still reads the new files."""
    for wait in (0.2, 0.5, 1, 2, 4):
        try:
            return source.replace(dest)
        except PermissionError:
            if os.name != "nt":
                raise
            time.sleep(wait)
    return source.replace(dest)


def package(target, binaries=None):
    check_inputs()
    if binaries is None:
        if target != HOST:
            raise ValueError("Supply --binaries for a cross-compiled target")
        run(sys.executable, "-B", ROOT / "scripts/build-release.py")
        binaries = ROOT / "target/release"
    dest = ROOT / "dist" / ("macOS" if target == "macos" else target)
    dest.mkdir(parents=True, exist_ok=True)
    final = dest / (APP + (".app" if target == "macos" else ""))
    with _temp_dir(dir=dest, prefix="stage ") as tmp:
        app = tmp / final.name
        assemble(app, target, binaries.resolve())
        smoke(app, target)
        previous = tmp / "previous"
        if final.exists():
            move(final, previous)
        try:
            move(app, final)
        except BaseException:
            if previous.exists():
                move(previous, final)
            raise
    return final


def _zip_directory(src_dir: Path, zip_path: Path) -> None:
    """Create a deterministic ZIP archive containing `src_dir` (preserving POSIX exec bits)."""
    parent = src_dir.parent
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in sorted(src_dir.rglob("*")):
            if path.is_dir() or path.name.startswith("._") or path.name == ".DS_Store":
                continue
            arcname = path.relative_to(parent).as_posix()
            info = zipfile.ZipInfo(arcname)
            st = path.stat()
            info.external_attr = (st.st_mode & 0xFFFF) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, path.read_bytes())


def check_archive_paths(path):
    prefixes = {p.encode(enc) for directory in (Path.home(), ROOT)
                if directory.parent != directory
                for p in (str(directory) + os.sep, directory.as_posix() + "/")
                for enc in ("utf-8", "utf-16-le")}
    with zipfile.ZipFile(path) as archive:
        for item in archive.infolist():
            data = archive.read(item)
            if any(prefix in data for prefix in prefixes):
                raise ValueError(f"Build machine path in {item.filename}")


def archive(app, target, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with _temp_dir(dir=output.parent, prefix="Verify 作品 ") as temp:
        path = temp / output.name
        if target == "macos":
            # Without ._ files, plain unzip keeps the signature valid, too.
            run("ditto", "-c", "-k", "--norsrc", "--noextattr", "--keepParent", app, path)
            run("ditto", "-x", "-k", path, temp)
        else:
            _zip_directory(app, path)
            with zipfile.ZipFile(path) as z:
                z.extractall(temp)
            if target == "linux":
                for name in (APP, "zf-repacker", "sapp/sapp"):
                    executable = temp / app.name / name
                    if executable.is_file():
                        executable.chmod(0o755)
        check_archive_paths(path)
        smoke(temp / app.name, target)
        move(path, output)
    return output


def write_checksum(output):
    """Keep LF endings so Unix checksum readers see the exact ZIP filename."""
    checksum = f"{sha(output)}  {output.name}\n"
    output.with_suffix(".zip.sha256").write_bytes(checksum.encode("utf-8"))
    print(checksum, end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["macos", "windows", "linux"], default=HOST)
    parser.add_argument("--binaries", type=Path, help="Use a precompiled Cargo release directory")
    parser.add_argument("--bundle-only", action="store_true")
    args = parser.parse_args()
    app = package(args.target, args.binaries)
    if args.bundle_only:
        print(app)
        return
    label = {"macos": "macOS-arm64", "windows": "Windows-x64", "linux": "Linux"}[args.target]
    # ZF_TEST_BUILD also puts TEST into the app's title. Never overwrite a published file with it.
    folder, mark = ("dist/test-next", "-TEST") if os.environ.get("ZF_TEST_BUILD") else ("dist/desktop", "")
    output = ROOT / folder / f"{APP}{mark}-v{version()}-{label}.zip"
    archive(app, args.target, output)
    write_checksum(output)



if __name__ == "__main__":
    main()
