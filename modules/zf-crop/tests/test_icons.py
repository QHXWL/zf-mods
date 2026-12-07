#!/usr/bin/env python3
"""Verify clean-room HX/MX/CX PNG icons in src/icons_png.h."""
from __future__ import annotations

import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HDR = ROOT / "src" / "icons_png.h"

EXPECTED = [
    ("zfcp_png_menu_36x36_hx", 36, 36),
    ("zfcp_png_menu_36x36_mx", 36, 36),
    ("zfcp_png_menu_36x36_cx", 36, 36),
    ("zfcp_png_lv_36x32_hx",   36, 32),
    ("zfcp_png_lv_36x32_mx",   36, 32),
    ("zfcp_png_lv_36x32_cx",   36, 32),
    ("zfcp_png_pb_28x28_hx",   28, 28),
    ("zfcp_png_pb_28x28_mx",   28, 28),
    ("zfcp_png_pb_28x28_cx",   28, 28),
]


def parse_array(text: str, name: str) -> bytes:
    m = re.search(rf"static const uint8_t {name}\[[^\]]+\] = \{{([^}}]+)\}};", text, re.S)
    assert m, f"missing array {name}"
    return bytes(int(tok, 16) for tok in re.findall(r"0x([0-9a-fA-F]{2})u", m.group(1)))


def main() -> int:
    # 1. Verify header matches tools/generate_icons.py --check
    subprocess.run([sys.executable, str(ROOT / "tools" / "generate_icons.py"), "--check"], check=True)

    # 2. Verify every embedded PNG chunk, CRC32, IHDR, zlib window <= 2 KiB, and scanline size
    text = HDR.read_text(encoding="utf-8")
    total = 0
    for name, ew, eh in EXPECTED:
        png = parse_array(text, name)
        total += len(png)
        assert png[:8] == b"\x89PNG\r\n\x1a\n", f"{name}: bad PNG signature"
        pos, idat = 8, bytearray()
        chunks = []
        while pos + 8 <= len(png):
            cl = struct.unpack_from(">I", png, pos)[0]
            tag = png[pos + 4 : pos + 8]
            cd = png[pos + 8 : pos + 8 + cl]
            crc = struct.unpack_from(">I", png, pos + 8 + cl)[0]
            assert crc == (zlib.crc32(tag + cd) & 0xFFFFFFFF), f"{name}: bad CRC on {tag!r}"
            chunks.append(tag)
            if tag == b"IHDR":
                w, h, bd, ct, comp, filt, inter = struct.unpack(">IIBBBBB", cd)
                assert (w, h, bd, ct, comp, filt, inter) == (ew, eh, 8, 0, 0, 0, 0), f"{name}: bad IHDR"
            elif tag == b"IDAT":
                idat.extend(cd)
            pos += 12 + cl
        assert pos == len(png), f"{name}: trailing bytes"
        assert chunks == [b"IHDR", b"IDAT", b"IEND"], f"{name}: unexpected chunks {chunks}"
        assert (idat[0] & 0x0F) == 8 and (idat[0] >> 4) <= 3, f"{name}: zlib CINFO > 3 (>2 KiB window)"
        raw = zlib.decompress(bytes(idat))
        assert len(raw) == eh * (1 + ew), f"{name}: bad scanline length {len(raw)}"
        assert max(raw) == 255 and min(raw) == 0, f"{name}: blank or solid icon"

    print(f"ALL 9 CLEAN-ROOM PNG ICON TESTS PASSED ({total} bytes total)!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
