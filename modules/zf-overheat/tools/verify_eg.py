#!/usr/bin/env python3
"""Verify Nikon Zf C 3.01 EG firmware pins for zf-overheat.wlm (80 C thermal limit).

Checks:
  - 3 read-only .text preflight fingerprint words (never written at runtime):
      0x40C90924 == 0xA9BF7BF3  (tempsrv_load_params)
      0x40C90A14 == 0xF81E0FF4  (tempsrv_check_limit)
      0x40C90F20 == 0x7100041F  (tempsrv_get_sz_level)
  - 2 card-remove wrapper preflight words (for FENESTRA/zfoh.sel persistence):
      0x402E6B78 == 0xF81E0FF4
      0x402E6BA0 == 0x941799B8
  - Persistent backup/RAM mirror page 0x412CC000..0x412CCFFF is 4096 zero bytes.
  - NTC LUT at 0x41669270 (1024 x int16 Q8.8) exact temperatures for managed/stock ADCs:
      ADC 150 -> 79.80 C  (80 C limit MAIN active/standby & WiFi trip)
      ADC 168 -> 75.00 C  (80 C limit MAIN boot lockout)
      ADC 172 -> 74.00 C  (80 C limit WiFi release)
      ADC 135 -> 84.40 C  (stock MAIN active/standby trip)
      ADC 157 -> 77.90 C  (stock MAIN boot lockout)
      ADC 174 -> 73.50 C  (stock WiFi trip)
      ADC 202 -> 67.10 C  (stock WiFi release)
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

BASE = 0x40160000
BACKUP_VA = 0x412CC000
MAIN_LUT_VA = 0x41669270

TEXT_PREFLIGHT = [
    ("tempsrv_load_params", 0x40C90924, 0xA9BF7BF3),
    ("tempsrv_check_limit", 0x40C90A14, 0xF81E0FF4),
    ("tempsrv_get_sz_level", 0x40C90F20, 0x7100041F),
]

RM_PREFLIGHT = [
    ("card_remove_entry", 0x402E6B78, 0xF81E0FF4),
    ("card_remove_call", 0x402E6BA0, 0x941799B8),
]

# (adc, expected_celsius, tolerance_c, description)
LUT_CHECKS = [
    (150, 79.80, 0.05, "80C limit MAIN active/standby & WiFi trip"),
    (168, 75.00, 0.05, "80C limit MAIN boot lockout"),
    (172, 74.00, 0.05, "80C limit WiFi release"),
    (135, 84.40, 0.05, "stock MAIN active/standby trip"),
    (157, 77.90, 0.05, "stock MAIN boot lockout"),
    (174, 73.50, 0.05, "stock WiFi trip"),
    (202, 67.10, 0.05, "stock WiFi release"),
]


def verify_eg(eg: bytes, name: str) -> None:
    def read_u32(va: int) -> int:
        return struct.unpack_from("<I", eg, va - BASE)[0]

    def read_i16(va: int) -> int:
        return struct.unpack_from("<h", eg, va - BASE)[0]

    for label, va, want in TEXT_PREFLIGHT:
        got = read_u32(va)
        assert got == want, f"{name}: .text {label} @ {va:#x}: got {got:#010x}, want {want:#010x}"
        print(f"  ok  .text  {label:22s} @ 0x{va:08X} == 0x{got:08X}")

    for label, va, want in RM_PREFLIGHT:
        got = read_u32(va)
        assert got == want, f"{name}: rm {label} @ {va:#x}: got {got:#010x}, want {want:#010x}"
        print(f"  ok  rm     {label:22s} @ 0x{va:08X} == 0x{got:08X}")

    page = eg[BACKUP_VA - BASE : BACKUP_VA - BASE + 0x1000]
    assert len(page) == 0x1000 and page == bytes(0x1000), (
        f"{name}: backup page 0x{BACKUP_VA:08X} is not 4096 zero bytes"
    )
    print(f"  ok  backup 0x{BACKUP_VA:08X}..0x{BACKUP_VA + 0xFFF:08X} == 4096 zero bytes")

    for adc, want_c, tol_c, desc in LUT_CHECKS:
        raw = read_i16(MAIN_LUT_VA + adc * 2)
        temp_c = raw / 256.0
        assert abs(temp_c - want_c) <= tol_c, (
            f"{name}: LUT[{adc}] = {raw:#06x} ({temp_c:.2f} C), want {want_c:.2f} +/- {tol_c:.2f} C"
        )
        print(f"  ok  LUT[{adc:3d}] = 0x{raw & 0xFFFF:04X} ({temp_c:6.2f} C)  -- {desc}")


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
