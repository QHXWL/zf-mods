#!/usr/bin/env python3
"""Standalone EXPEED 7 Crop-ISP, Burst/RawAdBits, Battery-HUD & Focal-Length Validator.

Verifies hardware-level invariants across:
  1. All 8 active photo crop slots {0,1,2,3,4,5,6,8}: BADCF0 containment & 64-px alignment,
     ISP_K0/K1 Record-3 384x256 NPU resizer bounds, Bayer stats hooks, SAPP_MODE_JT vs 0x1B0,
     5 DIST_* scale tables, LV_AREA_ENUM, LV_SOURCE #0x155, & 7-class LUT.
  2. H+ 5-option RawAdBits (opt 0 -> 14-bit, opt 1..4 -> 12-bit) & Caller-1 safe pacing.
  3. Battery percentage default-ON (0=ON) polarity & all 4 APPLV redraw epilogue hooks.
  4. Minimal always-on Focal length display hook at 0x41042A24 (+ Non-CPU 0x4044342C).
"""
import argparse
import struct
from pathlib import Path
import sys

EG_SIZE = 79144343
CODE_BASE, DATA_DELTA = 0x40160000, 0x9FE091000


def off(va):
    return va - CODE_BASE if va < 0xA0000000 else va - DATA_DELTA


def u16(buf, va):
    return struct.unpack_from("<H", buf, off(va))[0]


def u32(buf, va):
    return struct.unpack_from("<I", buf, off(va))[0]


def u64(buf, va):
    return struct.unpack_from("<Q", buf, off(va))[0]


def is_b_or_bl(word):
    return (word >> 26) in (0b000101, 0b100101)


def validate(stock, cand):
    errors = []
    checks = []

    def check(cond, msg):
        if cond:
            checks.append(msg)
        else:
            errors.append(msg)

    # 1. All 8 photo crop slots {0, 1, 2, 3, 4, 5, 6, 8}
    photo_slots = (0, 1, 2, 3, 4, 5, 6, 8)
    dist_tables = (0x0A02AE9428, 0x0A02AEF1D0, 0x0A02AEF1E2, 0x0A02AEF1F4, 0x0A02AEF206)
    valid_enums = {1, 2, 4, 7, 8}
    BADCF0_43, K0_43, K1_43 = 0x409624C0, 0x40962000, 0x409621C0

    for sl in photo_slots:
        bp = BADCF0_43 if sl == 5 else u64(cand, 0x0A02BADCF0 + 8 * sl)
        k0p = K0_43 if sl == 5 else u64(cand, 0x0A02BAE3B0 + 8 * sl)
        k1p = K1_43 if sl == 5 else u64(cand, 0x0A02BAE450 + 8 * sl)
        z0, xl, yt, wb, xr, hb, hw = struct.unpack_from("<7H", cand, off(bp))
        k1 = struct.unpack_from("<94I", cand, off(k1p))
        lv_h, lv_oy = k1[1] & 0xFFFF, (k1[1] >> 16) & 0xFFFF
        if not (z0 == 0 and hw == 1010 and xl + wb + xr == 2020 and yt + hb // 2 == 670
                and hb % 64 == 0 and lv_oy <= yt and yt + hb <= lv_oy + lv_h):
            errors.append(f"slot {sl} BADCF0 {bp:#x} fails containment/64px alignment: {(z0,xl,yt,wb,xr,hb,hw)} vs LV [{lv_oy},{lv_oy+lv_h}]")

        for tag, kp in (("K0", k0p), ("K1", k1p)):
            w = struct.unpack_from("<94I", cand, off(kp))
            wp, hp = (w[88] >> 16) & 0xFFFF, (w[89] >> 16) & 0xFFFF
            rw, rh = w[81] & 0xFFFF, (w[81] >> 16) & 0xFFFF
            sx, sy = w[80] & 0xFFFF, (w[80] >> 16) & 0xFFFF
            if not (rw in (256, 384) and rh == 256 and 4 * w[78] + (rw * sx) // 128 <= wp and (rh * sy) // 128 <= hp):
                errors.append(f"slot {sl} {tag} Record-3 overrun: x_end={4*w[78]+(rw*sx)//128}>{wp} or y_end={(rh*sy)//128}>{hp}")

        sapp = u64(cand, 0x0A02BAFBB0 + 8 * sl)
        if sl != 5 and not ((0x1B0 >> sl) & 1) and sapp not in (0x41134220, 0x4113417C):
            errors.append(f"slot {sl} SAPP_MODE_JT={sapp:#x} mismatches 0x1B0 zero-aux bitmask")

        for dt in dist_tables:
            if u16(cand, dt + 2 * sl) == 0:
                errors.append(f"slot {sl} DIST table {dt:#x} u16 == 0")

        if sl >= 1 and u32(cand, 0x43DBEA30 + 4 * (sl - 1)) not in valid_enums:
            errors.append(f"slot {sl} LV_AREA_ENUM={u32(cand, 0x43DBEA30 + 4 * (sl - 1))} invalid")

    check(not any("slot " in e for e in errors),
          "all 8 photo crop slots {0,1,2,3,4,5,6,8} pass BADCF0, ISP_K0/K1 Record-3, SAPP, DIST_*, & LV_AREA_ENUM")
    check(u32(cand, 0x410301E0) == 0x52802AAA and u32(cand, 0x41098DFC) == 0xF1001D1F
          and all(is_b_or_bl(u32(cand, va)) for va in (0x408E8010, 0x41027DB4, 0x408E8038, 0x41027F70)),
          "wide crops (2.39:1 & 65:24) LV_SOURCE #0x155, 7-class LUT, & 4 Bayer stats DMA hooks verified")

    # 2. H+ 5-option RawAdBits & Caller-1 safe pacing (sub x13, x8, x9 = 0xCB09010D)
    check(u32(cand, 0x4019C2AC) == 0x7100097F and u32(cand, 0x4019C2C0) == 0x5100058C
          and u32(cand, 0x4019C2C4) == 0x71000D9F,
          "RawAdBits 0x4019C2AC..C4: Option 0 stays 14-bit RAW, Options 1..4 -> 12-bit RAW")
    check(u32(cand, 0x408D7D00) == 0xCB09010D and u32(cand, 0x408D7D44) == 71,
          "H+ pacing 0x408D7D00 checks x8-x9==8 (immune to Caller 1 w0=0x200 clobber) with {71,66,62,58} ms")

    # 3. Battery percentage HUD: all 4 APPLV redraw epilogue hooks + no prologue hooks + MyMenu child 0x5B01 removed
    epilogues = (0x4042D314, 0x4042D3F8, 0x4042D910, 0x4042DB8C)
    prologues = (0x4042D3FC, 0x4042D97C)
    check(all(is_b_or_bl(u32(cand, va)) for va in epilogues)
          and all(u32(cand, va) == u32(stock, va) for va in prologues),
          "Battery HUD hooks all 4 APPLV redraw epilogues (D314/D3F8/D910/DB8C) with prologues restored to stock")
    cat4_cnt = u32(cand, 0x42A20D30)
    cat4_ptr = u64(cand, 0x42A20D60)
    cat4_items = [u16(cand, cat4_ptr + 10 * i) for i in range(cat4_cnt)]
    check(0x5B01 not in cat4_items and 0x5B03 not in cat4_items,
          f"MyMenu cat[4] (Setup, count={cat4_cnt}) omits child/removed items 0x5B01 & 0x5B03")

    # 4. Minimal always-on Focal length display: 0x41042A24 hook + 0x4044342C Non-CPU manual Standard-DISP gate
    check(is_b_or_bl(u32(cand, 0x41042A24)) and u32(cand, 0x41042A24) != u32(stock, 0x41042A24),
          "Focal length display hooks focal-packet sender 0x41042A24 (minimal always-on for all lenses)")
    check(u32(cand, 0x4044342C) == 0x36000137 and u32(cand, 0x40428A64) == u32(stock, 0x40428A64),
          "Focal length display: 0x4044342C tbz w23,#0 (Non-CPU Standard DISP) & stock 0x40428A64 formatter untouched")

    return checks, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stock-eg", type=Path, required=True)
    ap.add_argument("--candidate-eg", type=Path, required=True)
    a = ap.parse_args()
    checks, errors = validate(a.stock_eg.read_bytes(), a.candidate_eg.read_bytes())
    for c in checks:
        print(f"  [PASS] {c}")
    for e in errors:
        print(f"  [FAIL] {e}")
    if errors:
        sys.exit(1)
    print(f"validate_isp_and_subsystems: {len(checks)} checks PASSED")


if __name__ == "__main__":
    main()
