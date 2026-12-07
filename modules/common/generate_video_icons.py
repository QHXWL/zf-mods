#!/usr/bin/env python3
"""Generate clean-room procedural video & log badge PNGs from pure analytic geometry.

Zero input images, zero firmware bytes, standard library only.
Outputs 8-bit grayscale PNGs (color_type=0, bit_depth=8, IHDR/IDAT/IEND only,
zlib wbits=11 <= 2 KiB window for embedded PNG decoder compatibility):
  - modules/zf-nraw/assets/        (72 badges: 6K OG, 6K 16:9, 4K OG, 4K 16:9)
  - modules/zf-prores-raw/assets/  (9 badges:  4K OG 30/25/24p)
  - modules/zf-log/assets/         (4 badges:  S-Log3 & Log3G10 fill + outline)
"""
from __future__ import annotations

import argparse
import hashlib
import math
import struct
import sys
import zlib
from pathlib import Path

SS = 6  # 6x6 = 36 subpixels/pixel analytic anti-aliasing


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def encode_gray8_png(width: int, height: int, rows: list[bytes], wbits: int = 11) -> bytes:
    assert len(rows) == height and all(len(r) == width for r in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    raw = bytearray()
    prev = bytes(width)
    for r in rows:
        cands = []
        f0 = bytes(r)
        cands.append((sum(min(b, 256 - b) for b in f0), 0, f0))
        f1 = bytes(((r[i] - (r[i - 1] if i > 0 else 0)) & 0xFF) for i in range(width))
        cands.append((sum(min(b, 256 - b) for b in f1), 1, f1))
        f2 = bytes(((r[i] - prev[i]) & 0xFF) for i in range(width))
        cands.append((sum(min(b, 256 - b) for b in f2), 2, f2))
        f4 = bytearray(width)
        for i in range(width):
            a = r[i - 1] if i > 0 else 0
            b = prev[i]
            c = prev[i - 1] if i > 0 else 0
            pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
            pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
            f4[i] = (r[i] - pr) & 0xFF
        cands.append((sum(min(b, 256 - b) for b in f4), 4, bytes(f4)))
        _, ft, best = min(cands, key=lambda t: t[0])
        raw.append(ft)
        raw.extend(best)
        prev = r
    comp = zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=wbits, memLevel=8)
    idat = comp.compress(bytes(raw)) + comp.flush()
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


class Subgrid:
    """Boolean supersampled canvas of size (w * SS) x (h * SS)."""

    def __init__(self, w: int, h: int) -> None:
        self.w = w
        self.h = h
        self.sw = w * SS
        self.sh = h * SS
        self.buf = bytearray(self.sw * self.sh)

    def fill_rrect(self, x0: float, y0: float, x1: float, y1: float, r: float = 0.0, val: int = 1) -> None:
        sx0 = max(0, int(math.floor(x0 * SS)))
        sy0 = max(0, int(math.floor(y0 * SS)))
        sx1 = min(self.sw, int(math.ceil(x1 * SS)))
        sy1 = min(self.sh, int(math.ceil(y1 * SS)))
        r2 = r * r
        inv = 1.0 / SS
        sw = self.sw
        buf = self.buf
        for sy in range(sy0, sy1):
            y = (sy + 0.5) * inv
            if y < y0 or y > y1:
                continue
            dy = 0.0
            if r > 0.0:
                if y < y0 + r:
                    dy = (y0 + r) - y
                elif y > y1 - r:
                    dy = y - (y1 - r)
            row_off = sy * sw
            for sx in range(sx0, sx1):
                x = (sx + 0.5) * inv
                if x < x0 or x > x1:
                    continue
                if r > 0.0:
                    dx = 0.0
                    if x < x0 + r:
                        dx = (x0 + r) - x
                    elif x > x1 - r:
                        dx = x - (x1 - r)
                    if dx > 0.0 and dy > 0.0 and (dx * dx + dy * dy) > r2:
                        continue
                buf[row_off + sx] = val

    def stroke_seg(self, ax: float, ay: float, bx: float, by: float, half_w: float, val: int = 1) -> None:
        pad = half_w + 0.5
        sx0 = max(0, int(math.floor((min(ax, bx) - pad) * SS)))
        sy0 = max(0, int(math.floor((min(ay, by) - pad) * SS)))
        sx1 = min(self.sw, int(math.ceil((max(ax, bx) + pad) * SS)))
        sy1 = min(self.sh, int(math.ceil((max(ay, by) + pad) * SS)))
        dx = bx - ax
        dy = by - ay
        l2 = dx * dx + dy * dy
        r2 = half_w * half_w
        inv = 1.0 / SS
        sw = self.sw
        buf = self.buf
        for sy in range(sy0, sy1):
            y = (sy + 0.5) * inv
            row_off = sy * sw
            for sx in range(sx0, sx1):
                x = (sx + 0.5) * inv
                if l2 > 1e-9:
                    t = ((x - ax) * dx + (y - ay) * dy) / l2
                    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                    px, py = ax + t * dx, ay + t * dy
                else:
                    px, py = ax, ay
                if (x - px) ** 2 + (y - py) ** 2 <= r2:
                    buf[row_off + sx] = val

    def fill_star5(self, cx: float, cy: float, r_out: float, r_in: float, val: int = 1) -> None:
        pts: list[tuple[float, float]] = []
        for i in range(10):
            ang = -math.pi / 2.0 + i * (math.pi / 5.0)
            rad = r_out if (i % 2 == 0) else r_in
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        sx0 = max(0, int(math.floor((cx - r_out - 0.5) * SS)))
        sy0 = max(0, int(math.floor((cy - r_out - 0.5) * SS)))
        sx1 = min(self.sw, int(math.ceil((cx + r_out + 0.5) * SS)))
        sy1 = min(self.sh, int(math.ceil((cy + r_out + 0.5) * SS)))
        inv = 1.0 / SS
        sw = self.sw
        buf = self.buf
        for sy in range(sy0, sy1):
            y = (sy + 0.5) * inv
            row_off = sy * sw
            for sx in range(sx0, sx1):
                x = (sx + 0.5) * inv
                inside = False
                j = 9
                for i in range(10):
                    xi, yi = pts[i]
                    xj, yj = pts[j]
                    if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
                        inside = not inside
                    j = i
                if inside:
                    buf[row_off + sx] = val

    def to_rows(self) -> list[bytes]:
        rows: list[bytes] = []
        sw = self.sw
        buf = self.buf
        scale = 255.0 / (SS * SS)
        for py in range(self.h):
            row = bytearray(self.w)
            base_y = py * SS
            for px in range(self.w):
                base_x = px * SS
                s = 0
                for dy in range(SS):
                    off = (base_y + dy) * sw + base_x
                    for dx in range(SS):
                        s += buf[off + dx]
                row[px] = min(255, int(round(s * scale)))
            rows.append(bytes(row))
        return rows


def make_halo_ring(fg64: Subgrid, halo_px: float = 2.0) -> Subgrid:
    """Embed (64x32) foreground at (+2,+2) in (68x36) and return (dilated_2px & ~fg)."""
    out = Subgrid(fg64.w + 4, fg64.h + 4)
    rad = int(math.ceil(halo_px * SS))
    r2 = (halo_px * SS) ** 2
    offsets: list[tuple[int, int]] = []
    for dy in range(-rad, rad + 1):
        for dx in range(-rad, rad + 1):
            if dx * dx + dy * dy <= r2:
                offsets.append((dx, dy))

    pad = 2 * SS
    fg_sw, fg_sh = fg64.sw, fg64.sh
    fg_buf = fg64.buf
    out_sw = out.sw
    out_buf = out.buf

    # Dilate only boundary/active subpixels
    for sy in range(fg_sh):
        row_off = sy * fg_sw
        for sx in range(fg_sw):
            if not fg_buf[row_off + sx]:
                continue
            # Interior subpixel check: if all 4 neighbors are 1, only interior if far, still fast to check 4 neighbors
            if (
                0 < sx < fg_sw - 1
                and 0 < sy < fg_sh - 1
                and fg_buf[row_off + sx - 1]
                and fg_buf[row_off + sx + 1]
                and fg_buf[row_off - fg_sw + sx]
                and fg_buf[row_off + fg_sw + sx]
            ):
                out_buf[(sy + pad) * out_sw + (sx + pad)] = 1
                continue
            ox = sx + pad
            oy = sy + pad
            for dx, dy in offsets:
                out_buf[(oy + dy) * out_sw + (ox + dx)] = 1

    # Subtract foreground so imenu68 / outline is strictly the exterior halo ring
    for sy in range(fg_sh):
        row_off = sy * fg_sw
        out_off = (sy + pad) * out_sw + pad
        for sx in range(fg_sw):
            if fg_buf[row_off + sx]:
                out_buf[out_off + sx] = 0
    return out


# ---- Clean Analytic Vector Glyph Primitives ----
def draw_glyph(g: Subgrid, ch: str, x: float, y: float, w: float, h: float, st: float, val: int = 1) -> None:
    r = min(w, h) * 0.32
    ri = max(0.6, r - st * 0.85)
    ym = y + h * 0.5
    if ch in ("0", "O"):
        g.fill_rrect(x, y, x + w, y + h, r, val)
        g.fill_rrect(x + st, y + st, x + w - st, y + h - st, ri, 1 - val)
    elif ch == "G":
        g.fill_rrect(x, y, x + w, y + h, r, val)
        g.fill_rrect(x + st, y + st, x + w - st, y + h - st, ri, 1 - val)
        g.fill_rrect(x + w - st - 0.2, y + h * 0.27, x + w + 0.2, ym, 0.0, 1 - val)
        g.fill_rrect(x + w * 0.48, ym - st * 0.2, x + w, ym + st * 0.85, 0.0, val)
    elif ch == "P":
        bh = h * 0.60
        g.fill_rrect(x, y, x + st, y + h, 0.0, val)
        g.fill_rrect(x, y, x + w, y + bh, r * 0.85, val)
        g.fill_rrect(x + st, y + st * 0.9, x + w - st, y + bh - st * 0.9, max(0.4, ri * 0.7), 1 - val)
    elif ch == "6":
        g.fill_rrect(x, y, x + w, y + h, r, val)
        g.fill_rrect(x + st, y + st, x + w - st, ym - st * 0.45, ri * 0.6, 1 - val)
        g.fill_rrect(x + w - st - 0.2, y + st, x + w + 0.2, ym - st * 0.35, 0.0, 1 - val)
        g.fill_rrect(x + st, ym + st * 0.45, x + w - st, y + h - st, ri * 0.6, 1 - val)
    elif ch == "4":
        vy = y + h * 0.64
        g.fill_rrect(x + w * 0.56, y, x + w * 0.56 + st, y + h, 0.0, val)
        g.fill_rrect(x, vy - st * 0.5, x + w, vy + st * 0.5, 0.0, val)
        g.stroke_seg(x + w * 0.58, y + st * 0.5, x + st * 0.5, vy, st * 0.52, val)
    elif ch == "3":
        g.fill_rrect(x, y, x + w, y + st, 0.4, val)
        g.fill_rrect(x, y + h - st, x + w, y + h, 0.4, val)
        g.fill_rrect(x + w * 0.22, ym - st * 0.48, x + w - st * 0.3, ym + st * 0.48, 0.0, val)
        g.fill_rrect(x + w - st, y, x + w, y + h, r * 0.6, val)
    elif ch == "2":
        g.fill_rrect(x, y, x + w, y + st, 0.4, val)
        g.fill_rrect(x + w - st, y, x + w, ym + st * 0.3, r * 0.5, val)
        g.fill_rrect(x, ym - st * 0.45, x + w, ym + st * 0.45, 0.4, val)
        g.fill_rrect(x, ym - st * 0.2, x + st, y + h, 0.0, val)
        g.fill_rrect(x, y + h - st, x + w, y + h, 0.0, val)
    elif ch == "5":
        g.fill_rrect(x, y, x + w, y + st, 0.0, val)
        g.fill_rrect(x, y, x + st, ym + st * 0.4, 0.0, val)
        g.fill_rrect(x, ym - st * 0.45, x + w, ym + st * 0.45, 0.4, val)
        g.fill_rrect(x + w - st, ym - st * 0.2, x + w, y + h, r * 0.5, val)
        g.fill_rrect(x, y + h - st, x + w, y + h, 0.4, val)
    elif ch == "1":
        g.fill_rrect(x + w * 0.38, y, x + w * 0.38 + st, y + h, 0.0, val)
        g.stroke_seg(x + w * 0.42, y + st * 0.5, x + st * 0.4, y + h * 0.28, st * 0.48, val)
    elif ch == "K":
        g.fill_rrect(x, y, x + st, y + h, 0.0, val)
        g.stroke_seg(x + st * 0.8, ym + 0.3, x + w - st * 0.4, y + st * 0.4, st * 0.52, val)
        g.stroke_seg(x + st * 1.1, ym - 0.3, x + w - st * 0.4, y + h - st * 0.4, st * 0.52, val)
    elif ch == "S":
        g.fill_rrect(x, y, x + w, y + st, 0.5, val)
        g.fill_rrect(x, y, x + st, ym + st * 0.35, 0.5, val)
        g.fill_rrect(x, ym - st * 0.45, x + w, ym + st * 0.45, 0.5, val)
        g.fill_rrect(x + w - st, ym - st * 0.35, x + w, y + h, 0.5, val)
        g.fill_rrect(x, y + h - st, x + w, y + h, 0.5, val)
    elif ch == "L":
        g.fill_rrect(x, y, x + st, y + h, 0.0, val)
        g.fill_rrect(x, y + h - st, x + w, y + h, 0.0, val)
    elif ch == "o":
        yt = y + h * 0.26
        g.fill_rrect(x, yt, x + w, y + h, r * 0.85, val)
        g.fill_rrect(x + st * 0.9, yt + st * 0.85, x + w - st * 0.9, y + h - st * 0.85, max(0.4, ri * 0.7), 1 - val)
    elif ch == "g":
        yt = y + h * 0.26
        yb = y + h * 1.18
        g.fill_rrect(x, yt, x + w, y + h * 0.94, r * 0.8, val)
        g.fill_rrect(x + st * 0.9, yt + st * 0.8, x + w - st * 0.9, y + h * 0.94 - st * 0.8, max(0.35, ri * 0.6), 1 - val)
        g.fill_rrect(x + w - st, yt, x + w, yb, 0.4, val)
        g.fill_rrect(x + w * 0.15, yb - st * 0.9, x + w, yb, 0.4, val)
    elif ch == "-":
        g.fill_rrect(x, ym - st * 0.45, x + w, ym + st * 0.45, 0.0, val)
    elif ch == ".":
        g.fill_rrect(x, y + h - st * 1.15, x + st * 1.15, y + h, 0.2, val)


def render_res_badge_fg(w: int, h: int, res_k: int, is_og: bool, is_high: bool, fps: int) -> Subgrid:
    """Render clean-room (72x36) menu72 or (64x32) osd64 foreground Subgrid."""
    g = Subgrid(w, h)
    s = w / 72.0
    st = 2.6 * s
    top_h = 13.5 * (h / 36.0)
    top_y = 0.5

    # Left: "6.0K" or "4.0K"
    cx = 1.0
    gw = 8.2 * s
    draw_glyph(g, str(res_k), cx, top_y, gw, top_h, st, 1)
    cx += gw + 1.4 * s
    draw_glyph(g, ".", cx, top_y, st * 1.2, top_h, st, 1)
    cx += st * 1.2 + 1.4 * s
    draw_glyph(g, "0", cx, top_y, gw, top_h, st, 1)
    cx += gw + 1.6 * s
    draw_glyph(g, "K", cx, top_y, gw * 1.04, top_h, st, 1)

    # Right quality marker: O+star / OG (3:2 Open Gate) or P+star / P (16:9)
    qx = 48.0 * s
    qw = 8.8 * s
    draw_glyph(g, "O" if is_og else "P", qx, top_y, qw, top_h, st, 1)
    if is_high:
        g.fill_star5(qx + qw + 6.8 * s, top_y + top_h * 0.50, 5.4 * s, 2.2 * s, 1)
    elif is_og:
        draw_glyph(g, "G", qx + qw + 2.2 * s, top_y, qw, top_h, st, 1)

    # Bottom rounded pill bar with knocked-out frame-rate digits ("30", "25", "24")
    py0 = round(h * 0.47)
    py1 = h - 1.0
    g.fill_rrect(0.5, py0, w - 0.5, py1, 2.8 * s, 1)

    fps_s = str(fps)
    dw = 9.0 * s
    dh = (py1 - py0) - 4.2 * (h / 36.0)
    dy = py0 + 2.1 * (h / 36.0)
    gap = 2.4 * s
    tot_w = 2 * dw + gap
    dx0 = (w - tot_w) * 0.5
    draw_glyph(g, fps_s[0], dx0, dy, dw, dh, st, 0)
    draw_glyph(g, fps_s[1], dx0 + dw + gap, dy, dw, dh, st, 0)
    return g


def render_log_badge_fg(kind: str) -> Subgrid:
    """Render clean-room 64x32 Live View Log badge foreground ('S-Log3' or 'Log3G10')."""
    g = Subgrid(64, 32)
    # Rounded border box [2..62, 3..29]
    g.fill_rrect(1.5, 3.0, 62.5, 29.0, 3.5, 1)
    g.fill_rrect(3.5, 5.0, 60.5, 27.0, 2.0, 0)

    if kind == "slog3":
        specs = [("S", 6.2), ("-", 3.8), ("L", 5.6), ("o", 5.8), ("g", 5.8), ("3", 6.0)]
        st = 1.75
        gap = 1.45
    else:
        specs = [("L", 5.2), ("o", 5.4), ("g", 5.4), ("3", 5.5), ("G", 6.2), ("1", 4.2), ("0", 5.6)]
        st = 1.65
        gap = 1.25

    tot_w = sum(w for _, w in specs) + gap * (len(specs) - 1)
    cx = (64.0 - tot_w) * 0.5
    gy = 8.5
    gh = 13.5
    for ch, gw in specs:
        draw_glyph(g, ch, cx, gy, gw, gh, st, 1)
        cx += gw + gap
    return g


def write_or_check(path: Path, data: bytes, check_only: bool) -> None:
    if check_only:
        if not path.exists() or path.read_bytes() != data:
            raise SystemExit(f"STALE or missing clean-room icon: {path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def generate_all(modules_dir: Path, check_only: bool = False) -> dict[str, int]:
    nraw_dir = modules_dir / "zf-nraw" / "assets"
    praw_dir = modules_dir / "zf-prores-raw" / "assets"
    log_dir = modules_dir / "zf-log" / "assets"

    counts = {"nraw": 0, "praw": 0, "log": 0}

    # 1. Generate 72 N-RAW badges + 9 ProRes RAW 4K OG badges
    fams = [
        ("6k_og",  6, True),
        ("6k_169", 6, False),
        ("4k_og",  4, True),
        ("4k_169", 4, False),
    ]
    for fam_tag, res_k, is_og in fams:
        for fps in (30, 25, 24):
            for qual_tag, is_high in (("high", True), ("norm", False)):
                fg72 = render_res_badge_fg(72, 36, res_k, is_og, is_high, fps)
                fg64 = render_res_badge_fg(64, 32, res_k, is_og, is_high, fps)
                ring68 = make_halo_ring(fg64, 2.0)

                b72 = encode_gray8_png(72, 36, fg72.to_rows())
                b64 = encode_gray8_png(64, 32, fg64.to_rows())
                b68 = encode_gray8_png(68, 36, ring68.to_rows())

                write_or_check(nraw_dir / f"nraw_{fam_tag}_menu72_{fps}_{qual_tag}.png", b72, check_only)
                write_or_check(nraw_dir / f"nraw_{fam_tag}_osd64_{fps}_{qual_tag}.png", b64, check_only)
                write_or_check(nraw_dir / f"nraw_{fam_tag}_imenu68_{fps}_{qual_tag}.png", b68, check_only)
                counts["nraw"] += 3

                if fam_tag == "4k_og" and not is_high:
                    write_or_check(praw_dir / f"praw_4k_og_menu72_{fps}.png", b72, check_only)
                    write_or_check(praw_dir / f"praw_4k_og_osd64_{fps}.png", b64, check_only)
                    write_or_check(praw_dir / f"praw_4k_og_imenu68_{fps}.png", b68, check_only)
                    counts["praw"] += 3

    # 2. Generate 4 Log Live View badges
    for kind in ("slog3", "log3g10"):
        fg = render_log_badge_fg(kind)
        ring = make_halo_ring(fg, 2.0)
        write_or_check(log_dir / f"{kind}_fill.png", encode_gray8_png(64, 32, fg.to_rows()), check_only)
        write_or_check(log_dir / f"{kind}_outline.png", encode_gray8_png(68, 36, ring.to_rows()), check_only)
        counts["log"] += 2

    return counts


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--modules-dir", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--check", action="store_true", help="Verify existing PNG assets match deterministic output")
    args = ap.parse_args()
    counts = generate_all(args.modules_dir.resolve(), check_only=args.check)
    mode = "Verified" if args.check else "Generated"
    print(f"{mode} clean-room icons: zf-nraw={counts['nraw']}, zf-prores-raw={counts['praw']}, zf-log={counts['log']}")


if __name__ == "__main__":
    main()
