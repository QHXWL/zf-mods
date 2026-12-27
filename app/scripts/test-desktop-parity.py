"""Compare only portable behavior. All file writes use temporary, synthetic media."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import desktop

COMMANDS = ["inspect", "verify-pair", "build-eg", "repack", "validate-key", "check-sd",
            "stage-sd", "mods info", "mods list", "mods banks", "mods af-models",
            "mods verify", "mods build"]
HELPERS = ["probe", "backup", "flash-eg", "restore-stock", "stage-sappled"]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def collect(app):
    gui, cli, tools = desktop.paths(app.resolve(), desktop.HOST)
    bundled_py = tools / ("runtime/python.exe" if gui.suffix else "runtime/bin/python3")
    python = bundled_py if bundled_py.is_file() else Path(sys.executable)
    helper = [python, "-I", "-B", "-X", "utf8", tools / "zf_sapp_usb.py"]
    # Run the shipped modules under the shipped interpreter, without a camera
    # or any user captures. The real-backup replay stays a local opt-in.
    env = dict(os.environ, ZF_SAPP_HELPERS=str(tools))
    env.pop("ZF_AUDIT_BACKUPS", None)
    subprocess.run([python, "-I", "-B", "-X", "utf8", desktop.ROOT / "scripts/test-sapp-recovery.py"],
                   env=env, check=True, timeout=900)
    with tempfile.TemporaryDirectory(prefix="Zf 作品 ") as tmp:
        root = Path(tmp)

        def run(*args, fail=False):
            result = subprocess.run(args, cwd=root, capture_output=True, encoding="utf-8",
                                    timeout=90, env=dict(os.environ, COLUMNS="100", NO_COLOR="1"))
            if result.returncode != (1 if fail else 0):
                raise RuntimeError(f"{args} returned {result.returncode}: {result.stderr}")
            return result.stderr if fail else result.stdout

        report = {"resources": {name: desktop.sha(tools / name) for name in desktop.RESOURCES}}
        for name in COMMANDS:
            text = run(cli, *name.split(), "--help")
            assert "Usage:" in text
            report[name] = digest(" ".join(text.replace("zf-repacker.exe", "zf-repacker").split()))
        for name in HELPERS:
            text = run(*helper, name, "--help")
            assert "usage:" in text
            report["usb " + name] = digest(sorted(set(re.findall(r"--[a-z-]+", text))))
        for name, size in (("info", None), ("list", 33), ("banks", 9), ("af-models", 7), ("verify", 91)):
            data = json.loads(run(cli, "mods", name, "--json"))
            if size is not None:
                assert len(data) == size, name
            if name == "verify":
                assert all(step["passed"] for step in data)
            if name == "info":
                assert data["tag"] == json.loads((desktop.ROOT / "embedded/library-meta.json").read_bytes())["tag"]
            report["json " + name] = digest(data)

        card = root / "SD 記録"
        card.mkdir()
        invalid = card / "Z_f_0301.bin"
        invalid.write_bytes(b"short input")
        (card / "._Z_f_0301.bin").write_bytes(b"sidecar")
        other = card / "keep.bin"
        other.write_bytes(b"keep")
        sd = json.loads(run(cli, "check-sd", card, "--json"))
        assert Path(sd.pop("root_path")).samefile(card)
        assert sd["read_only"] and len(sd["matched_zf_packages"]) == 1
        assert not sd["matched_zf_packages"][0]["expected_size_ok"]
        report["check-sd result"] = digest(sd)
        assert "unsupported file" in run(cli, "inspect", invalid, "--json", fail=True)
        assert "size" in run(cli, "stage-sd", "--package", invalid, "--sd-root", card, fail=True).lower()
        assert not (card / "SAPPLED.BIN").exists()
        before = (card / "._Z_f_0301.bin")
        assert before.is_file()
        run(*helper, "stage-sappled", card)
        assert desktop.sha(card / "SAPPLED.BIN") == desktop.sha(tools / "SAPPLED.BIN")
        assert not before.exists() and other.read_bytes() == b"keep" and invalid.read_bytes() == b"short input"
        print("13 CLI commands, 5 helper commands, catalog, verification and SD fixture passed")
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", nargs=2, type=Path)
    parser.add_argument("--app", type=Path)
    args = parser.parse_args()
    if args.compare:
        a, b = (json.loads(path.read_bytes()) for path in args.compare)
        differences = [k for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
        if differences or not a:
            raise SystemExit(f"Platform differences: {differences}")
        print(f"All {len(a)} portable comparisons matched.")
    else:
        mac = desktop.HOST == "macos"
        dist_dir = "macOS" if mac else desktop.HOST
        app = args.app or desktop.ROOT / "dist" / dist_dir / (desktop.APP + (".app" if mac else ""))
        output = desktop.ROOT / "target" / ("parity-" + desktop.HOST + ".json")
        output.parent.mkdir(exist_ok=True)
        output.write_text(json.dumps(collect(app), indent=2, sort_keys=True) + "\n", encoding="utf-8")
