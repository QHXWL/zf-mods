"""One source of artwork for the Dock, Explorer, taskbar and window."""
import math
import struct
import zlib
from pathlib import Path

def make_png(size: int) -> bytes:
    """Render a square RGBA PNG app icon of `size x size` pixels with antialiased rounded corners."""
    rows = bytearray()
    half = (size - 1) / 2.0
    for y in range(size):
        rows.append(0)  # filter type 0
        fy = (y - half) / half
        for x in range(size):
            fx = (x - half) / half
            # Rounded superellipse mask
            ax, ay = abs(fx), abs(fy)
            r_corner = 0.24
            dx = max(ax - (1.0 - r_corner), 0.0)
            dy = max(ay - (1.0 - r_corner), 0.0)
            corner_dist = math.hypot(dx, dy)
            if corner_dist > r_corner:
                rows.extend((0, 0, 0, 0))
                continue
            alpha = 255
            if corner_dist > r_corner - (2.0 / size):
                alpha = max(0, min(255, int(255 * (r_corner - corner_dist) / (2.0 / size))))
            dist = math.hypot(fx, fy)
            # Warm Porcelain Deck background (#F7F5F0) with subtle warm rim (#DAD7D0)
            r, g, b = 247, 245, 240
            if corner_dist > r_corner - (4.0 / size):
                r, g, b = 218, 215, 208
            elif 0.56 <= dist <= 0.62:
                # Crisp deep charcoal ink ring (#111111)
                r, g, b = 17, 17, 17
            elif dist < 0.56:
                # Pure white Porcelain medallion (#FFFFFF)
                r, g, b = 255, 255, 255
                # Signature Porcelain Deck terracotta dot (#D9714E) slightly upper-right
                dot_dist = math.hypot(fx - 0.16, fy + 0.14)
                if dot_dist < 0.20:
                    r, g, b = 217, 113, 78
                # Minimal charcoal horizontal lens bar lower-left
                if -0.30 <= fx <= 0.06 and 0.14 <= fy <= 0.24:
                    r, g, b = 17, 17, 17
            rows.extend((r, g, b, alpha))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), 9)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")

specs = [
    ("icon_16x16.png", 16),
    ("icon_16x16@2x.png", 32),
    ("icon_32x32.png", 32),
    ("icon_32x32@2x.png", 64),
    ("icon_128x128.png", 128),
    ("icon_128x128@2x.png", 256),
    ("icon_256x256.png", 256),
    ("icon_256x256@2x.png", 512),
    ("icon_512x512.png", 512),
    ("icon_512x512@2x.png", 1024),
]

def mac_iconset(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, size in specs:
        (directory / name).write_bytes(make_png(size))


def windows_assets(directory):
    directory.mkdir(parents=True, exist_ok=True)
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    index = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    pixels = bytearray()
    for size in sizes:
        png = make_png(size)
        if size == 128:
            (directory / "window.png").write_bytes(png)
        offset = 6 + 16 * len(sizes) + len(pixels)
        index += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset)
        pixels += png
    (directory / "AppIcon.ico").write_bytes(index + pixels)


if __name__ == "__main__":
    windows_assets(Path(__file__).resolve().parents[1] / "crates/zf-repacker-gui/assets")
