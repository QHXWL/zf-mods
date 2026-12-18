#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

from build_release import source_files
from check_release import bundle_version, normalize_provenance_bytes, version_for_root

ROOT = Path(__file__).resolve().parents[2]
APP_NAME = "ZfPatchBuilder.app"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise ValueError("output directory already exists")
    swiftc = shutil.which("swiftc")
    if not swiftc:
        raise RuntimeError("swiftc is required on macOS")
    sources = source_files()
    swift_source = ROOT / "macos/ZfPatchBuilder/main.swift"
    app = args.output_dir / APP_NAME
    macos = app / "Contents" / "MacOS"
    resources = app / "Contents" / "Resources"
    macos.mkdir(parents=True)
    resources.mkdir(parents=True)
    swift_bytes = swift_source.read_bytes()
    swift_sha = hashlib.sha256(swift_bytes).hexdigest()
    stamp = args.output_dir / "swift-source.sha256"
    stamp.write_bytes(bytes.fromhex(swift_sha))
    subprocess.run([swiftc, "-O", "-target", "arm64-apple-macos12.0", "-parse-as-library",
                    "-Xlinker", "-sectcreate", "-Xlinker", "__TEXT", "-Xlinker", "__zf_source",
                    "-Xlinker", str(stamp), "-", "-o", str(macos / "ZfPatchBuilder")],
                   input=swift_bytes, check=True)
    version = version_for_root(ROOT)
    for path in sources:
        relative = path.relative_to(ROOT)
        if relative.parts[0] in ("toolkit", "presets"):
            destination = resources / relative
            destination.parent.mkdir(exist_ok=True, parents=True)
            destination.write_bytes(normalize_provenance_bytes(relative.as_posix(), path.read_bytes()))
    info = {
        "CFBundleName": "ZfPatchBuilder",
        "CFBundleDisplayName": "Zf Patch Builder",
        "CFBundleIdentifier": "local.qhxwl.zfpatchbuilder",
        "CFBundleVersion": bundle_version(version),
        "CFBundleShortVersionString": bundle_version(version),
        "CFBundleExecutable": "ZfPatchBuilder",
        "CFBundlePackageType": "APPL",
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
    }
    import plistlib
    (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps(info, fmt=plistlib.FMT_XML))
    subprocess.run(["codesign", "--force", "--sign", "-", "--timestamp=none", str(app)], check=True)
    manifest = {
        "schema": "zf-c301-mac-builder/v1", "version": version,
        "app": APP_NAME,
        "signing": "ad-hoc (not Developer ID, not notarized)",
        "architecture": "arm64",
        "source_sha256": swift_sha,
        "compiler": subprocess.check_output([swiftc, "--version"], text=True).strip(),
        "minimum_macos": "12.0",
        "files": [],
    }
    for path in sorted(p for p in app.rglob("*") if p.is_file()):
        manifest["files"].append({"path": str(path.relative_to(app)), "bytes": path.stat().st_size, "sha256": sha(path)})
    (args.output_dir / "mac-app-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"app": str(app), "sha256": sha(macos / "ZfPatchBuilder"), "signing": manifest["signing"]}, indent=2))


if __name__ == "__main__":
    main()
