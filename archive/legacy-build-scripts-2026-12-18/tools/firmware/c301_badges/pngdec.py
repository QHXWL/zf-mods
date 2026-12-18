"""Stdlib PNG decoder for the stock badge families.

Supports the encodings present in the Zf/ZR catalogs: colour type 0
(grayscale) and 3 (palette) at bit depth 8, palette at bit depth 1/2/4,
non-interlaced, all five row filters.  Returns luminance rows (0..255)
so palette and grayscale twins can be compared on equal footing.
"""
from __future__ import annotations

import struct
import zlib


def decode(data: bytes) -> tuple[int, int, list[bytes]]:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    off = 8
    width = height = depth = ctype = interlace = 0
    palette: list[tuple[int, int, int]] = []
    idat = bytearray()
    seen_iend = False
    while off < len(data):
        if off + 8 > len(data):
            raise ValueError("truncated chunk header")
        (length,) = struct.unpack_from(">I", data, off)
        tag = data[off + 4:off + 8]
        body = data[off + 8:off + 8 + length]
        if len(body) != length or off + 12 + length > len(data):
            raise ValueError("truncated chunk")
        (crc,) = struct.unpack_from(">I", data, off + 8 + length)
        if zlib.crc32(tag + body) & 0xFFFFFFFF != crc:
            raise ValueError(f"chunk CRC mismatch {tag!r}")
        off += 12 + length
        if tag == b"IHDR":
            width, height, depth, ctype, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", body)
        elif tag == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body) - 2, 3)]
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            seen_iend = True
            break
    if not seen_iend or not width or not height:
        raise ValueError("missing IHDR/IEND")
    if interlace:
        raise ValueError("interlaced PNG not supported")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if channels is None:
        raise ValueError(f"colour type {ctype} not supported")
    raw = zlib.decompress(bytes(idat))
    bits_per_pixel = channels * depth
    row_bytes = (width * bits_per_pixel + 7) // 8
    bpp = max(1, (bits_per_pixel + 7) // 8)
    if len(raw) != (row_bytes + 1) * height:
        raise ValueError("decompressed size mismatch")
    rows: list[bytearray] = []
    prev = bytearray(row_bytes)
    pos = 0
    for _y in range(height):
        filt = raw[pos]
        line = bytearray(raw[pos + 1:pos + 1 + row_bytes])
        pos += row_bytes + 1
        if filt == 0:
            pass
        elif filt == 1:
            for i in range(bpp, row_bytes):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif filt == 2:
            for i in range(row_bytes):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(row_bytes):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(row_bytes):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        else:
            raise ValueError(f"filter {filt}")
        rows.append(line)
        prev = line

    out: list[bytes] = []
    for line in rows:
        if ctype == 0 and depth == 8:
            out.append(bytes(line[:width]))
        elif ctype == 3:
            if depth == 8:
                idx = line[:width]
            else:
                per_byte = 8 // depth
                mask = (1 << depth) - 1
                idx = bytearray()
                for byte in line:
                    for shift in range(8 - depth, -1, -depth):
                        idx.append((byte >> shift) & mask)
                idx = idx[:width]
            row = bytearray(width)
            for x, i in enumerate(idx):
                if i >= len(palette):
                    raise ValueError("palette index out of range")
                r, g, b = palette[i]
                row[x] = (299 * r + 587 * g + 114 * b) // 1000
            out.append(bytes(row))
        elif ctype == 2 and depth == 8:
            row = bytearray(width)
            for x in range(width):
                r, g, b = line[3 * x:3 * x + 3]
                row[x] = (299 * r + 587 * g + 114 * b) // 1000
            out.append(bytes(row))
        elif ctype == 0 and depth == 1:
            row = bytearray(width)
            for x in range(width):
                row[x] = 255 if (line[x >> 3] >> (7 - (x & 7))) & 1 else 0
            out.append(bytes(row))
        else:
            raise ValueError(f"unsupported depth/ctype {depth}/{ctype}")
    return width, height, out


def ink_count(rows: list[bytes], threshold: int = 120) -> int:
    return sum(1 for row in rows for v in row if v > threshold)


def diff_bbox(a: list[bytes], b: list[bytes]) -> tuple[int, int, int, int, int]:
    """(count, xmin, xmax, ymin, ymax) of pixels differing by >60."""
    if len(a) != len(b) or (a and b and len(a[0]) != len(b[0])):
        raise ValueError("size mismatch")
    pts = [(x, y) for y, (ra, rb) in enumerate(zip(a, b))
           for x in range(len(ra)) if abs(ra[x] - rb[x]) > 60]
    if not pts:
        return (0, 0, 0, 0, 0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (len(pts), min(xs), max(xs), min(ys), max(ys))
