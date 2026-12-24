"""Build distributable executables without developer paths in Rust diagnostics."""
import os
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
home = Path.home()
cargo = Path(os.environ.get("CARGO_HOME", home / ".cargo")).expanduser().resolve()

# rustc uses the last matching prefix. Encoded flags keep spaces in paths intact.
flags = os.environ.get("CARGO_ENCODED_RUSTFLAGS")
args = flags.split("\x1f") if flags else os.environ.get("RUSTFLAGS", "").split()
for directory, label in [(home, "~"), (cargo, "cargo"), (root, "zf-fw-repacker")]:
    if directory.parent != directory:
        args.append(f"--remap-path-prefix={directory}={label}")
if os.name == "nt":
    args.extend(["-C", "target-feature=+crt-static"])
env = dict(os.environ, CARGO_ENCODED_RUSTFLAGS="\x1f".join(args))
subprocess.run(["cargo", "build", "--locked", "--release", "--workspace"], cwd=root, env=env, check=True)

# Native CI tests and Clippy can reuse the same remapped dependencies.
if os.environ.get("GITHUB_ENV"):
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as out:
        print("CARGO_ENCODED_RUSTFLAGS=" + env["CARGO_ENCODED_RUSTFLAGS"], file=out)

# Prebuilt USB helpers can also carry source paths. Check before replacing an app.
suffix = ".exe" if os.name == "nt" else ""
binaries = [root / "target" / "release" / (name + suffix)
            for name in ("zf-repacker-gui", "zf-repacker")]
binaries += [root / "embedded" / "sapp" / name for name in ("sapp", "sapp.exe")
             if (root / "embedded" / "sapp" / name).is_file()]
for binary in binaries:
    data = binary.read_bytes()
    if any(path.encode(encoding) in data
           for directory in (home, root, cargo) if directory.parent != directory
           for path in {str(directory) + os.sep, directory.as_posix() + "/"}
           for encoding in ("utf-8", "utf-16-le")):
        raise SystemExit(f"{binary.name} contains a developer path. Rebuild Go helpers with go build -trimpath.")
