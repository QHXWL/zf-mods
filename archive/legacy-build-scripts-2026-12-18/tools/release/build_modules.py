#!/usr/bin/env python3
"""In-repo producer for the pinned four-module build.

Builds demo-zf, hello-zf, zf-battery and zf-topscreen from the module sources
in this tree through a Fenestra SDK checkout (``host/build_sdk_module.py``,
target ``zf-c301``), stages the results in the ``--modules-build`` layout
``<module>/<module>.wlm`` that build_release.py consumes, and verifies every
produced .wlm against the exact pinned SHA-256 in check_release.MODULES.
Any toolchain/host mismatch, missing SDK, or hash mismatch fails closed and
leaves no output directory.

The pinned builds were produced with the GNU AArch64 cross toolchain
(module.json records GCC 13.3.0 / GNU ld 2.42); a different toolchain will
almost certainly produce different bytes and be refused here by design.
Pass ``--fenestra-root`` for the SDK checkout. Sources are staged under
``<fenestra-root>/build/_zf_release_stage`` (the SDK builder requires owned
sources inside its own root) and always removed afterwards.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from check_release import MODULES, version_for_root  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MODULE_SOURCES = {
    "demo-zf": {"stage_from": "modules/demo-zf", "source": "module.c",
                "support": ["sdk.c"], "optimize": "2"},
    "hello-zf": {"stage_from": "modules/hello-zf", "source": "module.c",
                 "support": [], "optimize": "2"},
    "zf-battery": {"stage_from": "modules/zf-battery/src", "source": "module.c",
                   "support": [], "optimize": "s"},
    "zf-topscreen": {"stage_from": "modules/zf-topscreen/src", "source": "module.c",
                     "support": [], "optimize": "z"},
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_modules(fenestra_root, output_dir, source_root=ROOT, modules=None):
    fenestra_root = Path(fenestra_root).resolve()
    output_dir = Path(output_dir)
    source_root = Path(source_root).resolve()
    modules = dict(modules or MODULES)
    builder = fenestra_root / "host/build_sdk_module.py"
    if not builder.is_file():
        raise ValueError(f"Fenestra SDK builder not found: {builder} (pass --fenestra-root)")
    if output_dir.exists():
        raise ValueError("output directory already exists")
    for module in modules:
        if module not in MODULE_SOURCES:
            raise ValueError(f"no in-repo producer spec for module: {module}")
        if not (source_root / MODULE_SOURCES[module]["stage_from"] / MODULE_SOURCES[module]["source"]).is_file():
            raise ValueError(f"module source missing: {MODULE_SOURCES[module]['stage_from']}")
    staging_root = fenestra_root / "build" / "_zf_release_stage"
    if staging_root.exists():
        raise ValueError(f"stale Fenestra staging directory exists, refusing to reuse: {staging_root}")
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staged_out = Path(tempfile.mkdtemp(prefix=output_dir.name + ".tmp-", dir=str(output_dir.parent)))
    receipt = {"schema": "zf-c301-modules-build/v1", "version": version_for_root(source_root),
               "fenestra_root_builder_sha256": sha(builder), "modules": {}}
    try:
        staging_root.mkdir(parents=True)
        for module, expected in modules.items():
            spec = MODULE_SOURCES[module]
            stage_mod = staging_root / module
            shutil.copytree(source_root / spec["stage_from"], stage_mod)
            build_out = staging_root / f"out-{module}"
            cmd = [sys.executable, "-B", str(builder), str(stage_mod / spec["source"]),
                   "--id", module, "--target", "zf-c301", "--optimize", spec["optimize"],
                   "--output-dir", str(build_out)]
            for support in spec["support"]:
                cmd += ["--source", str(stage_mod / support)]
            result = subprocess.run(cmd, capture_output=True, text=True, check=False)
            if result.returncode:
                raise ValueError(f"module build failed for {module}:\n{result.stdout}{result.stderr}")
            wlm = build_out / f"{module}.wlm"
            if not wlm.is_file():
                raise ValueError(f"module build produced no {module}.wlm")
            data = wlm.read_bytes()
            actual = hashlib.sha256(data).hexdigest()
            if actual != expected:
                raise ValueError(
                    f"unreviewed module identity: {module} produced {actual} != pinned {expected} "
                    "(toolchain or source differs from the pinned build)")
            dest = staged_out / module
            dest.mkdir(parents=True)
            (dest / f"{module}.wlm").write_bytes(data)
            row = {"bytes": len(data), "sha256": actual, "optimize": spec["optimize"],
                   "source_sha256": sha(source_root / spec["stage_from"] / spec["source"])}
            module_json = build_out / "module.json"
            if module_json.is_file():
                try:
                    info = json.loads(module_json.read_text())
                    row["toolchain"] = info.get("toolchain")
                    row["compiler"] = (info.get("compiler") or {}).get("version")
                    row["linker"] = (info.get("linker") or {}).get("version")
                except json.JSONDecodeError:
                    pass
            receipt["modules"][module] = row
        (staged_out / "modules-build.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        staged_out.rename(output_dir)
    finally:
        if staging_root.exists():
            shutil.rmtree(staging_root, ignore_errors=True)
        if staged_out.exists():
            shutil.rmtree(staged_out, ignore_errors=True)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fenestra-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    args = parser.parse_args()
    receipt = build_modules(args.fenestra_root, args.output_dir, args.source_root)
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
