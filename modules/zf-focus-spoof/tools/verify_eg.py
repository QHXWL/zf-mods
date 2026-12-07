#!/usr/bin/env python3
"""Verify Nikon Zf C 3.01 EG firmware pins for zf-focus-spoof.wlm.

Checks five four-byte AArch64 instruction words against a user-supplied decrypted
Nikon Zf C 3.01 EG image:
  - 2 patched Stage-1 Photo LV idle framerate sites in LiveViewDisplayControl (0x40EED15C):
      0x40EEF7D0 == 0x321F07E8  (mov w8, #6 -> patched to 0x52800088 mov w8, #4)
      0x40EEE570 == 0x321F07E8  (mov w8, #6 -> patched to 0x52800088 mov w8, #4)
  - 1 untouched burst-pacing guard (must remain stock):
      0x40EEF84C == 0x1A8B0108  (csel w8, w8, w11, eq)
  - 2 card-remove wrapper preflight words (for FENESTRA/zffs.sel persistence):
      0x402E6B78 == 0xF81E0FF4
      0x402E6BA0 == 0x941799B8
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

BASE = 0x40160000

HOOK_PINS = [
    ("PHOTOLV_IDLE_30HZ", 0x40EEF7D0, 0x321F07E8, 0x52800088),
    ("PHOTOLV_IDLE_30HZ_ALT", 0x40EEE570, 0x321F07E8, 0x52800088),
]

STOCK_ONLY_PINS = [
    ("PHOTOLV_CONT_30HZ_CSEL", 0x40EEF84C, 0x1A8B0108),
    ("card_remove_entry", 0x402E6B78, 0xF81E0FF4),
    ("card_remove_call", 0x402E6BA0, 0x941799B8),
]


def verify_eg(eg: bytes, name: str) -> None:
    def read_u32(va: int) -> int:
        off = va - BASE
        if off < 0 or off + 4 > len(eg):
            raise ValueError(f"{name}: VA 0x{va:08X} out of image bounds ({len(eg)} bytes)")
        return struct.unpack_from("<I", eg, off)[0]

    for label, va, want, new_word in HOOK_PINS:
        got = read_u32(va)
        assert got == want, f"{name}: hook {label} @ 0x{va:08X}: got 0x{got:08X}, want 0x{want:08X}"
        print(f"  ok  hook   {label:24s} @ 0x{va:08X} == 0x{got:08X} (-> 0x{new_word:08X})")

    for label, va, want in STOCK_ONLY_PINS:
        got = read_u32(va)
        assert got == want, f"{name}: pin  {label} @ 0x{va:08X}: got 0x{got:08X}, want 0x{want:08X}"
        print(f"  ok  stock  {label:24s} @ 0x{va:08X} == 0x{got:08X}")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--eg",
        action="append",
        required=True,
        type=Path,
        help="decrypted Nikon Zf C 3.01 EG image to verify against (repeatable)",
    )
    args = ap.parse_args()

    for path in args.eg:
        print(f"Verifying {path.name}:")
        eg = path.read_bytes()
        verify_eg(eg, path.name)
        print(f"PASS {path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
