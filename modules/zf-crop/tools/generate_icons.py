#!/usr/bin/env python3
"""Generate clean-room HX / MX / CX image-area PNG icons for zf-crop (src/icons_png.h).

Drawn from scratch using pure analytic geometry (zero input images, zero
firmware bytes). Each icon is an 8-bit grayscale PNG (color_type=0, bit_depth=8)
containing only IHDR, IDAT (zlib window <= 2 KiB), and IEND. The camera UI
treats the pixel value (0..255) as an alpha coverage mask and tints it.

Three families (9 icons total, virtual IDs 0x7110..0x7118):
  - 36x36 Menu / Parent badges:   HX (0x7110), MX (0x7111), CX (0x7112)
  - 36x32 Live View / i-Menu:     HX (0x7113), MX (0x7114), CX (0x7115)
  - 28x28 Playback Info (SDR/HLG): HX (0x7116), MX (0x7117), CX (0x7118)

Usage:
  python3 tools/generate_icons.py              # writes src/icons_png.h
  python3 tools/generate_icons.py --png-dir D  # also writes the 9 PNGs to D
  python3 tools/generate_icons.py --check      # fail if src/icons_png.h is stale

Standard library only.
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
import zlib
from pathlib import Path

SS = 16
ROOT = Path(__file__).resolve().parents[1]
OUT_HDR = ROOT / "src" / "icons_png.h"


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def encode_gray8_png(width: int, height: int, rows: list[bytes], wbits: int = 11) -> bytes:
    assert len(rows) == height and all(len(r) == width for r in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    raw = bytearray()
    prev = bytes(width)
    for r in rows:
        candidates = []
        f0 = bytes(r)
        candidates.append((sum(min(b, 256 - b) for b in f0), 0, f0))
        f1 = bytes(((r[i] - (r[i - 1] if i > 0 else 0)) & 0xFF) for i in range(width))
        candidates.append((sum(min(b, 256 - b) for b in f1), 1, f1))
        f2 = bytes(((r[i] - prev[i]) & 0xFF) for i in range(width))
        candidates.append((sum(min(b, 256 - b) for b in f2), 2, f2))
        f4 = bytearray(width)
        for i in range(width):
            a = r[i - 1] if i > 0 else 0
            b = prev[i]
            c = prev[i - 1] if i > 0 else 0
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
            pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
            f4[i] = (r[i] - pr) & 0xFF
        candidates.append((sum(min(b, 256 - b) for b in f4), 4, bytes(f4)))
        _, best_ft, best_bytes = min(candidates, key=lambda t: t[0])
        raw.append(best_ft)
        raw.extend(best_bytes)
        prev = r
    comp = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=wbits, memLevel=8)
    idat = comp.compress(bytes(raw)) + comp.flush()
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def rasterize(width: int, height: int, shapes) -> list[bytes]:
    rows = []
    inv_n = 1.0 / (SS * SS)
    for py in range(height):
        row = bytearray(width)
        for px in range(width):
            hits = 0
            for sy in range(SS):
                y = py + (sy + 0.5) / SS
                for sx in range(SS):
                    x = px + (sx + 0.5) / SS
                    for fn in shapes:
                        if fn(x, y):
                            hits += 1
                            break
            row[px] = min(255, int(round(hits * 255.0 * inv_n)))
        rows.append(bytes(row))
    return rows


def rect(x0: float, y0: float, x1: float, y1: float):
    return lambda x, y: (x0 <= x <= x1) and (y0 <= y <= y1)


def capsule_clipped(
    ax: float, ay: float, bx: float, by: float, half_w: float,
    y_min: float, y_max: float, x_min: float = -99.0, x_max: float = 999.0,
):
    dx = bx - ax
    dy = by - ay
    len2 = dx * dx + dy * dy
    r2 = half_w * half_w

    def _hit(x: float, y: float) -> bool:
        if not (y_min <= y <= y_max and x_min <= x <= x_max):
            return False
        t = ((x - ax) * dx + (y - ay) * dy) / len2
        if t < 0.0:
            t = 0.0
        elif t > 1.0:
            t = 1.0
        px = ax + t * dx
        py = ay + t * dy
        return (x - px) ** 2 + (y - py) ** 2 <= r2

    return _hit


def border_36(y_off: float, vertical_tb_ticks: bool = False):
    shapes = [
        rect(0.0, y_off, 36.0, y_off + 2.0),
        rect(0.0, y_off + 26.0, 36.0, y_off + 28.0),
        rect(0.0, y_off, 2.0, y_off + 28.0),
        rect(34.0, y_off, 36.0, y_off + 28.0),
        rect(4.0, y_off + 3.0, 32.0, y_off + 5.0),
        rect(4.0, y_off + 23.0, 32.0, y_off + 25.0),
        rect(4.0, y_off + 3.0, 6.0, y_off + 25.0),
        rect(30.0, y_off + 3.0, 32.0, y_off + 25.0),
    ]
    if vertical_tb_ticks:
        for tx in (6.0, 17.0, 27.0):
            shapes.append(rect(tx, y_off + 2.0, tx + 2.0, y_off + 3.0))
        for tx in (5.0, 16.0, 26.0):
            shapes.append(rect(tx, y_off + 25.0, tx + 2.0, y_off + 26.0))
    else:
        for tx in (7.0, 18.0, 28.0):
            shapes.append(capsule_clipped(tx + 0.6, y_off + 1.5, tx - 0.6, y_off + 3.5, 0.95, y_off + 2.0, y_off + 3.0))
        for tx in (6.0, 17.0, 27.0):
            shapes.append(capsule_clipped(tx + 0.6, y_off + 24.5, tx - 0.6, y_off + 26.5, 0.95, y_off + 25.0, y_off + 26.0))
    for ty in (y_off + 6.3, y_off + 17.3):
        shapes.append(capsule_clipped(4.3, ty - 1.5, 1.7, ty + 2.7, 0.92, y_off + 2.0, y_off + 26.0, 2.0, 4.0))
    for ty in (y_off + 8.3, y_off + 19.3):
        shapes.append(capsule_clipped(34.3, ty - 1.5, 31.7, ty + 2.7, 0.92, y_off + 2.0, y_off + 26.0, 32.0, 34.0))
    return shapes


def border_28():
    return [
        rect(0.0, 1.0, 28.0, 3.0),
        rect(0.0, 25.0, 28.0, 27.0),
        rect(0.0, 1.0, 1.0, 27.0),
        rect(27.0, 1.0, 28.0, 27.0),
        rect(2.0, 4.0, 26.0, 5.0),
        rect(2.0, 23.0, 26.0, 24.0),
        rect(2.0, 4.0, 3.0, 24.0),
        rect(25.0, 4.0, 26.0, 24.0),
        rect(6.0, 3.0, 8.0, 4.0),
        rect(14.0, 3.0, 16.0, 4.0),
        rect(22.0, 3.0, 24.0, 4.0),
        rect(5.0, 24.0, 7.0, 25.0),
        rect(13.0, 24.0, 15.0, 25.0),
        rect(21.0, 24.0, 23.0, 25.0),
        rect(1.0, 8.0, 2.0, 10.0),
        rect(1.0, 18.0, 2.0, 20.0),
        rect(26.0, 9.0, 27.0, 11.0),
        rect(26.0, 19.0, 27.0, 21.0),
    ]


def glyph_X_36(xc: float, y0: float, half_span_top: float = 3.85):
    y1 = y0 + 14.0
    slope = (half_span_top * 2.0) / 14.0
    pad = 3.0
    ax, ay = xc - half_span_top - slope * pad, y0 - pad
    bx, by = xc + half_span_top + slope * pad, y1 + pad
    cx, cy = xc + half_span_top + slope * pad, y0 - pad
    dx_, dy_ = xc - half_span_top - slope * pad, y1 + pad
    return [
        capsule_clipped(ax, ay, bx, by, 1.03, y0, y1),
        capsule_clipped(cx, cy, dx_, dy_, 1.03, y0, y1),
    ]


def glyph_H_36(x0: float, y0: float):
    return [
        rect(x0, y0, x0 + 2.0, y0 + 14.0),
        rect(x0 + 6.0, y0, x0 + 8.0, y0 + 14.0),
        rect(x0 + 1.5, y0 + 6.0, x0 + 6.5, y0 + 8.0),
    ]


def glyph_C_36(x0: float, y0: float):
    cx, cy = x0 + 4.45, y0 + 7.0
    rx_out, ry_out = 4.45, 7.05
    rx_in, ry_in = 2.38, 5.00

    def _c_hit(x: float, y: float) -> bool:
        if not (y0 - 0.1 <= y <= y0 + 14.1 and x0 <= x <= x0 + 8.35):
            return False
        if ((abs(x - cx) / rx_out) ** 2.15 + (abs(y - cy) / ry_out) ** 2.15) > 1.0:
            return False
        if ((abs(x - (cx + 0.12)) / rx_in) ** 2.15 + (abs(y - cy) / ry_in) ** 2.15) < 1.0:
            return False
        if x > cx + 0.6 and (y0 + 3.65 < y < y0 + 10.35):
            return False
        if x > x0 + 8.15:
            return False
        return True

    return [_c_hit]


def glyph_2_36(x0: float, y0: float):
    cx, cy = x0 + 4.05, y0 + 4.15
    rx_out, ry_out = 4.05, 4.18
    rx_in, ry_in = 2.05, 2.18

    def _arch(x: float, y: float) -> bool:
        if not (y0 <= y <= cy + 0.65 and x0 <= x <= x0 + 8.1):
            return False
        if ((abs(x - cx) / rx_out) ** 2.15 + (abs(y - cy) / ry_out) ** 2.15) > 1.0:
            return False
        if ((abs(x - cx) / rx_in) ** 2.15 + (abs(y - cy) / ry_in) ** 2.15) < 1.0:
            return False
        if x < cx and y > cy + 0.15:
            return False
        return True

    return [
        _arch,
        capsule_clipped(x0 + 7.05, y0 + 4.75, x0 + 1.05, y0 + 12.75, 1.03, y0 + 3.8, y0 + 14.0, x0, x0 + 8.1),
        rect(x0, y0 + 12.0, x0 + 8.1, y0 + 14.0),
    ]


def glyph_M_36(x0: float, y0: float):
    w, stem = 10.0, 1.90
    xm, y1 = x0 + 5.0, y0 + 14.0
    return [
        rect(x0, y0, x0 + stem, y1),
        rect(x0 + w - stem, y0, x0 + w, y1),
        rect(x0, y0, x0 + 2.65, y0 + 2.0),
        rect(x0 + w - 2.65, y0, x0 + w, y0 + 2.0),
        rect(xm - 0.85, y1 - 2.0, xm + 0.85, y1),
        capsule_clipped(x0 + 1.60, y0 - 1.0, xm + 0.12, y1 + 0.5, 0.86, y0, y1, x0 + 0.5, xm + 0.85),
        capsule_clipped(x0 + w - 1.60, y0 - 1.0, xm - 0.12, y1 + 0.5, 0.86, y0, y1, xm - 0.85, x0 + w - 0.5),
    ]


def glyph_X_28(x_left: float):
    xc, y0, y1 = x_left + 4.0, 9.0, 20.0
    slope, pad = 5.4 / 9.0, 2.0
    return [
        rect(x_left, 9.0, x_left + 3.0, 11.0),
        rect(x_left + 5.0, 9.0, x_left + 8.0, 11.0),
        rect(x_left, 18.0, x_left + 3.0, 20.0),
        rect(x_left + 5.0, 18.0, x_left + 8.0, 20.0),
        capsule_clipped(xc - 2.7 - slope * pad, 10.0 - pad, xc + 2.7 + slope * pad, 19.0 + pad, 0.96, y0, y1, x_left, x_left + 8.0),
        capsule_clipped(xc + 2.7 + slope * pad, 10.0 - pad, xc - 2.7 - slope * pad, 19.0 + pad, 0.96, y0, y1, x_left, x_left + 8.0),
    ]


def glyph_H_28(x0: float):
    return [
        rect(x0, 9.0, x0 + 2.0, 20.0),
        rect(x0 + 5.0, 9.0, x0 + 7.0, 20.0),
        rect(x0 + 1.5, 13.0, x0 + 5.5, 15.0),
    ]


def glyph_C_28(x0: float):
    cx, cy = x0 + 3.85, 14.5
    rx_out, ry_out = 3.85, 5.55
    rx_in, ry_in = 1.88, 3.58

    def _c28(x: float, y: float) -> bool:
        if not (8.95 <= y <= 20.05 and x0 <= x <= x0 + 7.0):
            return False
        if ((abs(x - cx) / rx_out) ** 2.15 + (abs(y - cy) / ry_out) ** 2.15) > 1.0:
            return False
        if ((abs(x - (cx + 0.12)) / rx_in) ** 2.15 + (abs(y - cy) / ry_in) ** 2.15) < 1.0:
            return False
        if x > cx + 0.45 and (11.95 < y < 17.05):
            return False
        return True

    return [_c28]


def glyph_2_28(x0: float):
    cx, cy = x0 + 3.5, 12.3
    rx_out, ry_out = 3.5, 3.35
    rx_in, ry_in = 1.65, 1.55

    def _arch28(x: float, y: float) -> bool:
        if not (9.0 <= y <= cy + 0.5 and x0 <= x <= x0 + 7.0):
            return False
        if ((abs(x - cx) / rx_out) ** 2.15 + (abs(y - cy) / ry_out) ** 2.15) > 1.0:
            return False
        if ((abs(x - cx) / rx_in) ** 2.15 + (abs(y - cy) / ry_in) ** 2.15) < 1.0:
            return False
        if x < cx and y > cy + 0.1:
            return False
        return True

    return [
        _arch28,
        capsule_clipped(x0 + 6.0, 12.7, x0 + 0.95, 18.85, 0.92, 12.0, 20.0, x0, x0 + 7.0),
        rect(x0, 18.1, x0 + 7.0, 20.0),
    ]


def glyph_M_28(x0: float):
    w, xm = 9.0, x0 + 4.5
    return [
        rect(x0, 9.0, x0 + 1.85, 20.0),
        rect(x0 + w - 1.85, 9.0, x0 + w, 20.0),
        rect(x0, 9.0, x0 + 2.4, 11.0),
        rect(x0 + w - 2.4, 9.0, x0 + w, 11.0),
        rect(xm - 0.80, 18.0, xm + 0.80, 20.0),
        capsule_clipped(x0 + 1.45, 8.5, xm + 0.10, 20.2, 0.78, 9.0, 20.0, x0 + 0.4, xm + 0.80),
        capsule_clipped(x0 + w - 1.45, 8.5, xm - 0.10, 20.2, 0.78, 9.0, 20.0, xm - 0.80, x0 + w - 0.4),
    ]


def build_icon_36(mode: str, height: int) -> bytes:
    y_off = 4.0 if height == 36 else 2.0
    y_cap = y_off + 7.0
    shapes = list(border_36(y_off, vertical_tb_ticks=(height == 32)))
    if mode == "HX":
        shapes.extend(glyph_H_36(8.0, y_cap))
        shapes.extend(glyph_X_36(22.5, y_cap, half_span_top=3.85))
    elif mode == "CX":
        shapes.extend(glyph_C_36(8.0, y_cap))
        shapes.extend(glyph_X_36(22.5, y_cap, half_span_top=3.85))
    elif mode == "MX":
        shapes.extend(glyph_2_36(8.0, y_cap))
        shapes.extend(glyph_X_36(22.5, y_cap, half_span_top=3.85))
    else:
        raise ValueError(mode)
    return encode_gray8_png(36, height, rasterize(36, height, shapes), wbits=11)


def build_icon_28(mode: str) -> bytes:
    shapes = list(border_28())
    if mode == "HX":
        shapes.extend(glyph_H_28(6.0))
        shapes.extend(glyph_X_28(14.0))
    elif mode == "CX":
        shapes.extend(glyph_C_28(6.0))
        shapes.extend(glyph_X_28(14.0))
    elif mode == "MX":
        shapes.extend(glyph_2_28(6.0))
        shapes.extend(glyph_X_28(14.0))
    else:
        raise ValueError(mode)
    return encode_gray8_png(28, 28, rasterize(28, 28, shapes), wbits=10)


SPECS = [
    ("menu_36x36_hx", "MENU_36X36_HX", 0x7110, 36, 36, "HX"),
    ("menu_36x36_mx", "MENU_36X36_MX", 0x7111, 36, 36, "MX"),
    ("menu_36x36_cx", "MENU_36X36_CX", 0x7112, 36, 36, "CX"),
    ("lv_36x32_hx",   "LV_36X32_HX",   0x7113, 36, 32, "HX"),
    ("lv_36x32_mx",   "LV_36X32_MX",   0x7114, 36, 32, "MX"),
    ("lv_36x32_cx",   "LV_36X32_CX",   0x7115, 36, 32, "CX"),
    ("pb_28x28_hx",   "PB_28X28_HX",   0x7116, 28, 28, "HX"),
    ("pb_28x28_mx",   "PB_28X28_MX",   0x7117, 28, 28, "MX"),
    ("pb_28x28_cx",   "PB_28X28_CX",   0x7118, 28, 28, "CX"),
]


def render_all() -> tuple[str, list[tuple[str, int, bytes]]]:
    blobs: list[tuple[str, int, bytes]] = []
    lines = [
        "/* Auto-generated by tools/generate_icons.py -- DO NOT EDIT.",
        " * Clean-room 8-bit grayscale PNGs (zero firmware bytes).",
        " */",
        "#ifndef ZF_CROP_ICONS_PNG_H",
        "#define ZF_CROP_ICONS_PNG_H",
        "",
        "#include <stdint.h>",
        "",
        "#define ZFCP_ICON_BASE_ID 0x7110u",
        "#define ZFCP_ICON_COUNT   9u",
        "",
    ]
    total_aligned = 0
    for sym, macro, vid, w, h, mode in SPECS:
        png = build_icon_36(mode, h) if w == 36 else build_icon_28(mode)
        blobs.append((sym, vid, png))
        total_aligned += (len(png) + 7) & ~7
        lines.append(f"#define ZFCP_PNG_{macro}_BYTES {len(png)}u")
    lines.append(f"#define ZFCP_PNG_POOL_BYTES {total_aligned}u")
    lines.append("")
    for (sym, vid, png), (_, macro, _, w, h, _) in zip(blobs, SPECS):
        lines.append(f"/* {sym} (virtual ID 0x{vid:04x}, {w}x{h} 8-bit gray PNG, {len(png)} B) */")
        lines.append(f"static const uint8_t zfcp_png_{sym}[ZFCP_PNG_{macro}_BYTES] = {{")
        for off in range(0, len(png), 16):
            chunk = ", ".join(f"0x{b:02x}u" for b in png[off : off + 16])
            lines.append(f"    {chunk},")
        lines.append("};")
        lines.append("")
    lines.append("#endif /* ZF_CROP_ICONS_PNG_H */")
    lines.append("")
    return "\n".join(lines), blobs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--png-dir", type=Path, default=None, help="Optionally write raw PNGs to this directory")
    ap.add_argument("--check", action="store_true", help="Fail if src/icons_png.h differs from generated output")
    args = ap.parse_args()

    header, blobs = render_all()
    if args.png_dir is not None:
        args.png_dir.mkdir(parents=True, exist_ok=True)
        for sym, vid, png in blobs:
            (args.png_dir / f"{sym}_{vid:04x}.png").write_bytes(png)

    if args.check:
        if not OUT_HDR.exists() or OUT_HDR.read_text(encoding="utf-8") != header:
            print(f"error: {OUT_HDR} is out of date; run tools/generate_icons.py", file=sys.stderr)
            return 1
        print(f"ok: {OUT_HDR} matches generated clean-room PNGs ({sum(len(b) for _, _, b in blobs)} B)")
        return 0

    OUT_HDR.parent.mkdir(parents=True, exist_ok=True)
    OUT_HDR.write_text(header, encoding="utf-8")
    print(f"wrote {OUT_HDR} ({len(blobs)} PNGs, {sum(len(b) for _, _, b in blobs)} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
