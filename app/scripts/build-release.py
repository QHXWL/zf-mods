"""Build distributable executables without developer paths in Rust diagnostics."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def rustflags_env(root: Path | None = None, base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Return a child environment with deduplicated CARGO_ENCODED_RUSTFLAGS and no RUSTFLAGS."""
    env = dict(os.environ if base_env is None else base_env)
    app_root = (root if root is not None else ROOT).resolve()
    home = Path.home()
    cargo = Path(env.get("CARGO_HOME", str(home / ".cargo"))).expanduser().resolve()

    # rustc uses the last matching prefix. Encoded flags keep spaces in paths intact.
    encoded = env.get("CARGO_ENCODED_RUSTFLAGS")
    raw_args = [a for a in encoded.split("\x1f") if a] if encoded else env.get("RUSTFLAGS", "").split()

    remap_flags = [
        f"--remap-path-prefix={directory}={label}"
        for directory, label in [(home, "~"), (cargo, "cargo"), (app_root, "zf-fw-repacker")]
        if directory.parent != directory
    ]
    remap_set = set(remap_flags)

    args: list[str] = []
    i = 0
    while i < len(raw_args):
        tok = raw_args[i]
        if tok in remap_set:
            i += 1
            continue
        if os.name == "nt" and tok == "-C" and i + 1 < len(raw_args) and raw_args[i + 1] == "target-feature=+crt-static":
            i += 2
            continue
        if os.name == "nt" and tok == "-Ctarget-feature=+crt-static":
            i += 1
            continue
        args.append(tok)
        i += 1

    args.extend(remap_flags)
    if os.name == "nt":
        args.extend(["-C", "target-feature=+crt-static"])

    env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(args)
    env.pop("RUSTFLAGS", None)
    return env


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--print-rustflags",
        action="store_true",
        help="Print the canonical CARGO_ENCODED_RUSTFLAGS value and exit",
    )
    args = parser.parse_args(argv)

    env = rustflags_env(ROOT)
    if args.print_rustflags:
        print(env["CARGO_ENCODED_RUSTFLAGS"])
        return 0

    subprocess.run(["cargo", "build", "--locked", "--release", "--workspace"], cwd=ROOT, env=env, check=True)

    # Native CI tests and Clippy can reuse the same remapped dependencies.
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as out:
            print("CARGO_ENCODED_RUSTFLAGS=" + env["CARGO_ENCODED_RUSTFLAGS"], file=out)

    # Prebuilt USB helpers can also carry source paths. Check before replacing an app.
    home = Path.home()
    cargo = Path(os.environ.get("CARGO_HOME", home / ".cargo")).expanduser().resolve()
    suffix = ".exe" if os.name == "nt" else ""
    binaries = [ROOT / "target" / "release" / (name + suffix)
                for name in ("zf-repacker-gui", "zf-repacker")]
    binaries += [ROOT / "embedded" / "sapp" / name for name in ("sapp", "sapp.exe")
                 if (ROOT / "embedded" / "sapp" / name).is_file()]
    for binary in binaries:
        data = binary.read_bytes()
        if any(path.encode(encoding) in data
               for directory in (home, ROOT, cargo) if directory.parent != directory
               for path in {str(directory) + os.sep, directory.as_posix() + "/"}
               for encoding in ("utf-8", "utf-16-le")):
            raise SystemExit(f"{binary.name} contains a developer path. Rebuild Go helpers with go build -trimpath.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
