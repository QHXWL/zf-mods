#!/usr/bin/env python3
"""Cross-platform zf-mods -> ZfFirmwareRepacker Sync, Gate, Build & Release Driver.

Runs natively on macOS, Linux, and Windows using the shared desktop packager and uv-managed runtime:
  1/7. Public zf-mods merger integrity & private zfbuild unit tests
  2/7. Embedded ZFMLIB02 bank container + single-source SAPP helper sync & version parity check
  3/7. GUI ownership checks, cargo clippy (-D warnings), and cargo test --release --workspace
  4/7. Release binary build + OS-native bundle packaging + `--check-bundle` (includes `mods verify` 91/91):
         - macOS:   dist/macOS/ZfFirmwareRepacker.app (icon + deep ad-hoc codesign)
         - Linux:   dist/linux/ZfFirmwareRepacker/
         - Windows: dist/windows/ZfFirmwareRepacker/
  5/7. In-memory SAPP syntax compile, byte-exact SAPP parity, and offline SD/USB build parity
  6/7. Distributable release archives (app zip, optional `git archive` zf-mods zip, SAPPLED.BIN)
  7/7. Pure-Python SHA256SUMS manifest generation & self-verification (no shasum/sha256sum needed)

Never reads, logs, or embeds any private AES keys, CTR IVs, K8 suffixes, or XOR streams.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
import desktop

ROOT_DIR = Path(__file__).resolve().parents[1]
if (ROOT_DIR.parent / "scripts" / "library").is_dir():
    DEFAULT_ZF_MODS_DIR = ROOT_DIR.parent
    WORKSPACE_ROOT = DEFAULT_ZF_MODS_DIR.parent
else:
    WORKSPACE_ROOT = ROOT_DIR.parent
    DEFAULT_ZF_MODS_DIR = WORKSPACE_ROOT / "zf-mods"
IS_MACOS = sys.platform == "darwin"
IS_WINDOWS = sys.platform == "win32"


def _build_env() -> dict[str, str]:
    """Return environment with Cargo (and Homebrew on macOS) added if present on disk."""
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    extra: list[str] = []
    cargo_bin = Path.home() / ".cargo" / "bin"
    if cargo_bin.is_dir():
        extra.append(str(cargo_bin))
    if IS_MACOS:
        for p in (Path("/opt/homebrew/bin"), Path("/usr/local/bin")):
            if p.is_dir():
                extra.append(str(p))
    if extra:
        cur = env.get("PATH", "")
        env["PATH"] = os.pathsep.join(extra + ([cur] if cur else []))
    return env


def _detect_default_python() -> Path:
    env_py = os.environ.get("ZF_BUILD_PYTHON")
    if env_py:
        return Path(env_py).expanduser()
    for candidate in (
        WORKSPACE_ROOT / ".venvs" / "zf-build" / "Scripts" / "python.exe",
        WORKSPACE_ROOT / ".venvs" / "zf-build" / "bin" / "python",
        WORKSPACE_ROOT / ".venvs" / "zf-build" / "bin" / "python3",
    ):
        if candidate.is_file():
            return candidate
    return Path(sys.executable)


def _detect_default_stock() -> Path:
    env_stock = os.environ.get("ZF_STOCK_PACKAGE")
    if env_stock:
        return Path(env_stock).expanduser()
    return WORKSPACE_ROOT / "zf-fw" / "firmware" / "packages" / "Z_f_0301.bin"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _run(cmd: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None) -> None:
    subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=env, check=True)


def _resolve_sappled(explicit: Path | None, zf_mods_dir: Path) -> Path:
    """Resolve SAPPLED.BIN without requiring a fixed folder layout."""
    candidates: list[Path] = []
    if explicit is not None:
        p = explicit.expanduser().resolve()
        if not p.is_file():
            raise FileNotFoundError(f"--sappled file not found: {p}")
        return p
    candidates.append(zf_mods_dir / "scripts" / "sapp" / "SAPPLED.BIN")
    candidates.append(ROOT_DIR / "embedded" / "sapp" / "SAPPLED.BIN")
    for c in candidates:
        if c.is_file():
            return c.resolve()
    raise FileNotFoundError(
        "SAPPLED.BIN not found in --zf-mods/scripts/sapp/ or embedded/sapp/; pass --sappled PATH"
    )


def _load_rustflags_env(base_env: dict[str, str]) -> dict[str, str]:
    """Reuse canonical CARGO_ENCODED_RUSTFLAGS from app/scripts/build-release.py."""
    spec = importlib.util.spec_from_file_location("build_release", ROOT_DIR / "scripts" / "build-release.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load scripts/build-release.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.rustflags_env(ROOT_DIR, base_env)


def _sync_presynced_public(zf_mods_dir: Path, sappled_src: Path) -> None:
    """Verify pre-synced embedded ZFMLIB02 container against public zf-mods & sync SAPP tools."""
    meta_json = ROOT_DIR / "embedded" / "library-meta.json"
    zfm_file = ROOT_DIR / "embedded" / "zf-mods-library.zfm"
    lib_json = zf_mods_dir / "scripts" / "library" / "library.json"
    for p in (meta_json, zfm_file, lib_json):
        if not p.is_file():
            raise FileNotFoundError(f"missing required file for pre-synced build: {p}")

    meta = json.loads(meta_json.read_text(encoding="utf-8"))
    actual_index_sha = hashlib.sha256(lib_json.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if actual_index_sha != meta.get("index_sha256"):
        raise RuntimeError(
            f"embedded library-meta.json index_sha256 ({meta.get('index_sha256')}) "
            f"does not match {lib_json} ({actual_index_sha}); run maintainer sync-zf-mods.py first"
        )
    actual_zfm_sha = _sha256_file(zfm_file)
    if actual_zfm_sha != meta.get("container_sha256"):
        raise RuntimeError(
            f"embedded zf-mods-library.zfm SHA-256 ({actual_zfm_sha}) "
            f"does not match library-meta.json ({meta.get('container_sha256')})"
        )

    sapp_src_dir = zf_mods_dir / "scripts" / "sapp"
    sapp_dst_dir = ROOT_DIR / "embedded" / "sapp"
    sapp_dst_dir.mkdir(parents=True, exist_ok=True)
    for fname in ("constants.py", "rev43_usb.py", "zf_sapp_usb.py", "eg-references.json"):
        src_p = sapp_src_dir / fname
        if not src_p.is_file():
            raise FileNotFoundError(f"missing SAPP source file: {src_p}")
        dst_p = sapp_dst_dir / fname
        if src_p.resolve() != dst_p.resolve():
            shutil.copy2(src_p, dst_p)
        if fname == "zf_sapp_usb.py" and not IS_WINDOWS:
            os.chmod(dst_p, 0o755)
        if _sha256_file(src_p) != _sha256_file(dst_p):
            raise RuntimeError(f"SAPP sync SHA-256 mismatch for {fname}")

    sappled_dst = sapp_dst_dir / "SAPPLED.BIN"
    if sappled_src.resolve() != sappled_dst.resolve():
        shutil.copy2(sappled_src, sappled_dst)
    if _sha256_file(sappled_src) != _sha256_file(sappled_dst):
        raise RuntimeError("SAPPLED.BIN sync SHA-256 mismatch")
    meta["sapp_files_sha256"] = {
        name: _sha256_file(sapp_dst_dir / name)
        for name in ("constants.py", "rev43_usb.py", "zf_sapp_usb.py", "eg-references.json", "SAPPLED.BIN")
    }
    if json.loads(meta_json.read_bytes()) != meta:
        meta_json.write_bytes((json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    print(f"    Verified pre-synced ZFMLIB02 ({actual_zfm_sha[:16]}...) & synced SAPP tools from {sapp_src_dir}")


def _verify_sha256sums(sums_path: Path) -> None:
    """Pure-Python equivalent of `shasum -a 256 -c SHA256SUMS` (works on macOS, Linux, Windows)."""
    out_dir = sums_path.parent
    checked = 0
    for raw in sums_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        expected, name = line.split(None, 1)
        target = out_dir / name.strip()
        if not target.is_file():
            raise FileNotFoundError(f"missing asset in SHA256SUMS: {target}")
        actual = _sha256_file(target)
        if actual != expected.lower():
            raise RuntimeError(f"SHA-256 mismatch for {name}: got {actual}, expected {expected}")
        print(f"{name.strip()}: OK")
        checked += 1
    if checked == 0:
        raise RuntimeError(f"no checksum lines verified in {sums_path}")


def _verify_build_parity(mods: Path, cli: Path, helpers: Path, stock: Path, stock_eg: Path | None,
                         key_json: Path | None, env: dict[str, str]) -> None:
    """Exercise distributable builds with local fixtures only, never a camera or card."""
    meta = json.loads((ROOT_DIR / "embedded/library-meta.json").read_bytes())
    index = json.loads((mods / "scripts" / "library" / "library.json").read_bytes())
    features = [f["id"] for bank in meta["banks"] for f in bank["features"]]
    if sorted(features) != sorted(f["id"] for f in index["features"]):
        raise RuntimeError("app bank membership differs from release feature list")
    versions = {v: {field: entry[field] for field in ("package_sha256", "eg_sha256")}
                for v, entry in index["versions"].items()}
    if meta["versions"] != versions:
        raise RuntimeError("app targets or release hashes differ from library.json")
    if stock.is_file() and key_json is not None:
        merge = [sys.executable, "-I", "-B", str(mods / "scripts" / "merge.py"), str(stock.resolve())]
        keys = ["--key-json", str(key_json)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _run([*merge, "--all", *keys], cwd=root, env=env)
            _run([*merge, "--check-hashes"], cwd=root, env=env)
            for version, refs in versions.items():
                candidate = root / "build" / version / "Z_f_0301.bin"
                result = subprocess.check_output(
                    [str(cli), "verify-pair", "--stock", str(stock.resolve()), "--candidate", str(candidate),
                     "--all", "--version", version, "--json"], cwd=root, env=env)
                report = json.loads(result)
                if (report["passed"] is not True or report["official_hash_matched"] is not True
                        or report["candidate_package_sha256"] != refs["package_sha256"]
                        or report["target_version"] != version or report["unexpected_diff_bytes"] != 0):
                    raise RuntimeError(f"app verifier disagrees with merge.py for {version}")
                print(f"    Package matched merge.py and release manifest: {version}")
    else:
        print("    SD package parity skipped (supply --stock and --key-json or set ZF_KEY_JSON)")
    if stock_eg is not None:
        if not stock_eg.is_file() or _sha256_file(stock_eg) != index["stock_eg_sha256"]:
            raise ValueError("--stock-eg requires the original full C 3.01 EG")
        bundled_py = helpers / ("runtime/python.exe" if IS_WINDOWS else "runtime/bin/python3")
        test_python = str(bundled_py) if bundled_py.is_file() else sys.executable
        test_env = dict(env, ZF_STOCK_EG=str(stock_eg), ZF_TEST_CLI=str(cli),
                        ZF_SAPP_HELPERS=str(helpers), ZF_TEST_PYTHON=test_python)
        _run(["cargo", "test", "--release", "-p", "zf-repacker-gui",
              "gui_script_and_packaged_cli_build_parity", "--", "--ignored"], cwd=ROOT_DIR, env=test_env)
    else:
        print("    USB build parity skipped (supply --stock-eg)")


def _check_source_ref(mods: Path, ref: str) -> None:
    # git archive reads the given commit, whereas the app is built from the working tree.
    paths = ["scripts/merge.py", "RELEASE-HASHES.txt", "scripts/library", "scripts/sapp"]
    diff = subprocess.run(["git", "-C", str(mods), "diff", "--quiet", ref, "--", *paths])
    if diff.returncode or subprocess.run(
            ["git", "-C", str(mods), "cat-file", "-e", f"{ref}:scripts/sapp/eg-references.json"],
            stderr=subprocess.DEVNULL).returncode:
        raise RuntimeError("Source archive differs from the app build inputs. Choose a matching --git-ref "
                           "or use --no-git-archive to build the app alone.")


def main(argv: list[str] | None = None) -> int:
    default_zf_mods = Path(os.environ.get("ZF_MODS_DIR", str(DEFAULT_ZF_MODS_DIR))).expanduser()
    default_stock = _detect_default_stock()
    default_python = _detect_default_python()

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zf-mods", type=Path, default=default_zf_mods,
                        help=f"Path to zf-mods repository (default: {default_zf_mods})")
    parser.add_argument("--release-dir", type=Path, default=ROOT_DIR / "dist" / "release",
                        help="Output directory for unified release assets + SHA256SUMS (default: dist/release)")
    parser.add_argument("--stock", type=Path, default=default_stock,
                        help=f"Path to stock Nikon Z_f_0301.bin (default: {default_stock})")
    parser.add_argument("--key-json", type=Path, default=os.environ.get("ZF_KEY_JSON") or None,
                        help="Path to your own key JSON file for SD package parity tests (or ZF_KEY_JSON)")
    parser.add_argument("--stock-eg", type=Path, default=os.environ.get("ZF_STOCK_EG") or None,
                        help="Original C 3.01 EG for offline GUI/USB parity tests (or ZF_STOCK_EG)")
    parser.add_argument("--python", type=Path, default=default_python,
                        help=f"Python interpreter with zfbuild dependencies (default: {default_python})")
    parser.add_argument("--sappled", type=Path, default=None,
                        help="Explicit path to SAPPLED.BIN (default: <zf-mods>/scripts/sapp/SAPPLED.BIN or embedded/sapp/SAPPLED.BIN)")
    parser.add_argument("--skip-sync", action="store_true",
                        help="Skip private zfbuild container regeneration and verify pre-synced embedded/zf-mods-library.zfm")
    parser.add_argument("--git-ref", default="HEAD",
                        help="Git ref to archive for zf-mods-<TAG>.zip (default: HEAD)")
    parser.add_argument("--no-git-archive", action="store_true",
                        help="Skip creating zf-mods-<TAG>.zip")
    args = parser.parse_args(argv)

    env = _load_rustflags_env(_build_env())
    zf_mods_dir = args.zf_mods.expanduser().resolve()
    stock_pkg = args.stock.expanduser().resolve()
    key_json = args.key_json.expanduser().resolve() if args.key_json else None
    stock_eg = args.stock_eg.expanduser().resolve() if args.stock_eg else None
    venv_py = args.python.expanduser().resolve()
    out_dir = args.release_dir.expanduser().resolve()

    if not zf_mods_dir.is_dir():
        raise FileNotFoundError(f"zf-mods directory not found: {zf_mods_dir}")
    if not venv_py.is_file():
        raise FileNotFoundError(f"expected Python interpreter not found: {venv_py}")
    if key_json is not None and not key_json.is_file():
        raise FileNotFoundError(f"--key-json file not found: {key_json}")

    has_mods_zip = not args.no_git_archive and (zf_mods_dir / ".git").exists()
    sappled_src = _resolve_sappled(args.sappled, zf_mods_dir)
    has_private_zfbuild = (
        (zf_mods_dir / "firmware" / "zfbuild" / "config.py").is_file()
        and (zf_mods_dir.parent / "zf-fw").is_dir()
        and (zf_mods_dir.parent / "zf-afmodels").is_dir()
    )
    use_presynced = args.skip_sync or not has_private_zfbuild
    if not use_presynced:
        if stock_eg is None or not stock_eg.is_file():
            raise ValueError("--stock-eg is required for private sync (must exist before sync-zf-mods.py)")
        if (zf_mods_dir / "app").resolve() != ROOT_DIR.resolve():
            # The script would clean only the mod files and leave the library of this app as it is.
            raise ValueError(f"the mod files must be in the same checkout as this app: {ROOT_DIR.parent}")

    # -------------------------------------------------------------------------
    # Stage 1/7: Public merger integrity & optional private zfbuild unit tests
    # -------------------------------------------------------------------------
    print("==> [1/7] Rechecking zf-mods public build & merge integrity...")
    merge_test = zf_mods_dir / "scripts" / "library" / "tests" / "test_merge.py"
    if not merge_test.is_file():
        raise FileNotFoundError(f"missing {merge_test}")
    merge_env = dict(env)
    if stock_pkg.is_file():
        merge_env["ZF_STOCK_PACKAGE"] = str(stock_pkg)
    else:
        print(f"WARNING: stock package not found at {stock_pkg}; running test_merge.py without ZF_STOCK_PACKAGE",
              file=sys.stderr)
    if key_json is not None:
        merge_env["ZF_KEY_JSON"] = str(key_json)
    _run([sys.executable, "-I", "-B", str(merge_test), "-v"], env=merge_env)

    zfbuild_tests = zf_mods_dir / "firmware" / "zfbuild" / "tests"
    if not use_presynced and zfbuild_tests.is_dir():
        _run(
            [str(venv_py), "-m", "unittest", "discover", "-s", "zfbuild/tests", "-p", "test_*.py", "-v"],
            cwd=zf_mods_dir / "firmware",
            env=env,
        )

    # -------------------------------------------------------------------------
    # Stage 2/7: Sync embedded ZFMLIB02 bank container + single-source SAPP helpers
    # -------------------------------------------------------------------------
    if use_presynced:
        reason = "--skip-sync requested" if args.skip_sync else "public/relocated zf-mods without private zfbuild workspace"
        print(f"==> [2/7] Verifying pre-synced ZFMLIB02 & syncing SAPP tools ({reason})...")
        _sync_presynced_public(zf_mods_dir, sappled_src)
    else:
        print("==> [2/7] Syncing ZFMLIB02 (16-mask check_flow) + single-source SAPP tools...")
        sync_cmd = [
            str(venv_py), str(ROOT_DIR / "scripts" / "sync-zf-mods.py"),
            "--zf-mods", str(zf_mods_dir),
            "--python", str(venv_py),
            "--sappled", str(sappled_src),
        ]
        _run(sync_cmd, cwd=ROOT_DIR, env=env)
        # Published mod files must not repeat pieces of Nikon's tables.
        assert stock_eg is not None
        _run([str(venv_py), str(ROOT_DIR / "scripts" / "strip-nikon-tables.py"), str(stock_eg), str(zf_mods_dir)],
             cwd=ROOT_DIR, env=env)

    if has_mods_zip:
        _check_source_ref(zf_mods_dir, args.git_ref)

    meta_json = ROOT_DIR / "embedded" / "library-meta.json"
    if not meta_json.is_file():
        raise FileNotFoundError(f"missing {meta_json} after sync")
    # The app has its own version. The mods inside it keep theirs.
    tag = f"v{desktop.version()}"
    print(f"==> App: {tag} | mods: {json.loads(meta_json.read_text(encoding='utf-8'))['tag']}")

    # -------------------------------------------------------------------------
    # Stage 3/7: Static GUI ownership, Clippy (-D warnings) & Rust test suite
    # -------------------------------------------------------------------------
    print("==> [3/7] Running cargo clippy --release --locked (-D warnings) & cargo test --release --locked --workspace...")
    _run([sys.executable, "-B", str(ROOT_DIR / "scripts" / "check-ui-ownership.py")], cwd=ROOT_DIR, env=env)
    _run(["cargo", "clippy", "--release", "--locked", "--workspace", "--all-targets", "--", "-D", "warnings"], cwd=ROOT_DIR, env=env)
    _run(["cargo", "test", "--release", "--locked", "--workspace"], cwd=ROOT_DIR, env=env)

    # -------------------------------------------------------------------------
    # Stage 4/7: Build & package OS-appropriate bundle
    # -------------------------------------------------------------------------
    print("==> [4/7] Packaging the desktop application...")
    app_dir = desktop.package(desktop.HOST)
    gui_bin, cli_bin, sapp_res_dir = desktop.paths(app_dir, desktop.HOST)
    mark = "-TEST" if env.get("ZF_TEST_BUILD") else ""
    if IS_MACOS:
        zip_name = f"ZfFirmwareRepacker{mark}-{tag}-macOS-arm64.zip"
    elif IS_WINDOWS:
        zip_name = f"ZfFirmwareRepacker{mark}-{tag}-Windows-x64.zip"
    else:
        zip_name = f"ZfFirmwareRepacker{mark}-{tag}-Linux.zip"

    zfm_file = ROOT_DIR / "embedded" / "zf-mods-library.zfm"
    sapp_src_dir = zf_mods_dir / "scripts" / "sapp"

    # -------------------------------------------------------------------------
    # Stage 5/7: Post-package verification (SAPP syntax/parity, SD/USB parity)
    # -------------------------------------------------------------------------
    print("==> [5/7] Verifying bundled CLI and SAPP helper parity...")
    for py_path in sorted(sapp_res_dir.glob("*.py")):
        if py_path.name.startswith("._"):
            continue
        compile(py_path.read_bytes(), str(py_path), "exec")
    for fname in ("constants.py", "rev43_usb.py", "zf_sapp_usb.py", "eg-references.json"):
        src_b = (sapp_src_dir / fname).read_bytes()
        dst_b = (sapp_res_dir / fname).read_bytes()
        if src_b != dst_b:
            raise RuntimeError(f"bundled sapp/{fname} differs from zf-mods/scripts/sapp/{fname}")
    if sappled_src.read_bytes() != (sapp_res_dir / "SAPPLED.BIN").read_bytes():
        raise RuntimeError(f"bundled sapp/SAPPLED.BIN differs from {sappled_src}")

    # -------------------------------------------------------------------------
    # Check the actual packaged binaries and helpers before publishing any archives.
    _verify_build_parity(zf_mods_dir, cli_bin, sapp_res_dir, stock_pkg, stock_eg, key_json, env)

    # Stage 6/7: Package distributable release archives into out_dir
    # -------------------------------------------------------------------------
    print(f"==> [6/7] Assembling release artifacts for {tag}...")
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / zip_name
    mods_zip_name = f"zf-mods-{tag}.zip"
    mods_zip_path = out_dir / mods_zip_name
    sappled_out = out_dir / "SAPPLED.BIN"
    sums_path = out_dir / "SHA256SUMS"

    for stale in (zip_path, mods_zip_path, sappled_out, sums_path, out_dir / "SHA256SUMS.txt"):
        if stale.exists():
            stale.unlink()

    desktop.archive(app_dir, desktop.HOST, zip_path)

    shutil.copy2(sappled_src, sappled_out)

    if has_mods_zip:
        _run(["git", "-C", str(zf_mods_dir), "archive", "--format=zip",
              f"--prefix=zf-mods-{tag}/", "-o", str(mods_zip_path), args.git_ref], env=env)

    # -------------------------------------------------------------------------
    # Stage 7/7: Emit unified SHA256SUMS manifest & self-verify in pure Python
    # -------------------------------------------------------------------------
    print(f"==> [7/7] Writing & verifying unified {sums_path}...")
    zip_sha = _sha256_file(zip_path)
    sappled_sha = _sha256_file(sappled_out)
    gui_sha = _sha256_file(gui_bin)
    cli_sha = _sha256_file(cli_bin)
    zfm_sha = _sha256_file(zfm_file)

    lines = [
        f"# QHXWL/zf-mods {tag} · Unified Release Asset SHA-256 Checksums",
        f"{zip_sha}  {zip_name}",
    ]
    mods_zip_sha = ""
    if has_mods_zip:
        mods_zip_sha = _sha256_file(mods_zip_path)
        lines.append(f"{mods_zip_sha}  {mods_zip_name}")
    lines.extend([
        f"{sappled_sha}  SAPPLED.BIN",
        f"# component-sha256: {gui_sha}  {gui_bin.relative_to(app_dir.parent).as_posix()}",
        f"# component-sha256: {cli_sha}  {cli_bin.relative_to(app_dir.parent).as_posix()}",
        f"# component-sha256: {zfm_sha}  embedded/zf-mods-library.zfm",
    ])
    sums_path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    _verify_sha256sums(sums_path)

    print(f"==> Unified release pipeline complete ({tag}):")
    print(f"    OUT DIR:  {out_dir}")
    print(f"    APP ZIP:  {zip_name} ({zip_sha})")
    if has_mods_zip:
        print(f"    MODS ZIP: {mods_zip_name} ({mods_zip_sha})")
    print(f"    SAPPLED:  SAPPLED.BIN ({sappled_sha})")
    print(f"    GUI BIN:  {gui_sha}")
    print(f"    CLI BIN:  {cli_sha}")
    print(f"    ZFM LIB:  {zfm_sha}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
