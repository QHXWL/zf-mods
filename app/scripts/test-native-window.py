"""Exercise the packaged GUI renderer on each native Actions desktop."""
import itertools
import os
import struct
import subprocess

import desktop

target = desktop.HOST
app = desktop.ROOT / "dist" / ("macOS" if target == "macos" else target)
app /= desktop.APP + (".app" if target == "macos" else "")
gui, _, _ = desktop.paths(app, target)
languages = ("en-US", "zh-CN", "zh-TW", "ja-JP")
views = ("mods", "af", "usb-card", "usb-connected", "usb-working", "usb-backed-up", "usb-last", "recovery", "sd", "custom", "agree")
seen = set()
for tag, view in itertools.product(languages, views):
    out = desktop.ROOT / "target/native-frames" / tag / view
    out.mkdir(parents=True, exist_ok=True)
    image = out / "frame.png"
    image.unlink(missing_ok=True)
    env = dict(os.environ)
    env["HOME"] = env["APPDATA"] = env["USERPROFILE"] = str(out)
    subprocess.run([gui, "--check-window", tag, view], cwd=out, env=env, timeout=60, check=True)
    data = image.read_bytes()
    width, height = struct.unpack(">II", data[16:24])
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or min(width, height) < 400 or len(data) < 10000:
        raise ValueError(f"Missing or blank {tag} frame")
    fingerprint = desktop.sha(image)
    if fingerprint in seen:
        raise ValueError(f"Duplicate native frame for {tag} {view}")
    seen.add(fingerprint)
    print(f"{tag} {view} native frame {width} x {height}, {len(data)} bytes")
