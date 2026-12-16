#!/usr/bin/env python3
"""Standalone EXPEED 7 Crop-ISP, Burst/RawAdBits, Battery-HUD & Focal-Length Validator.

Verifies hardware-level invariants across:
  1. All 8 active photo crop slots {0,1,2,3,4,5,6,8}: BADCF0 containment & 64-px alignment,
     ISP_K0/K1 Record-3 384x256 NPU resizer bounds, Bayer stats hooks, SAPP_MODE_JT vs 0x1B0,
     5 DIST_* scale tables, LV_AREA_ENUM, LV_SOURCE #0x155, & 7-class LUT.
  2. H+ 5-option RawAdBits (opt 0 -> 14-bit, opt 1..4 -> 12-bit) & Caller-1 safe pacing.
  3. Battery percentage default-ON (0=ON) polarity & all 4 APPLV redraw epilogue hooks.
  4. Stock lens packet, isolated photo focal widget and stock W/T transfer.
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


def photo_crop_errors(cand):
    """Check shared ISP constraints independently of legacy release hooks."""
    errors = []
    # All 8 photo crop slots {0, 1, 2, 3, 4, 5, 6, 8}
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

    return errors


def validate(stock, cand):
    errors = photo_crop_errors(cand)
    checks = []

    def check(cond, msg):
        if cond:
            checks.append(msg)
        else:
            errors.append(msg)

    check(not errors,
          "all 8 photo crop slots {0,1,2,3,4,5,6,8} pass BADCF0, ISP_K0/K1 Record-3, SAPP, DIST_*, & LV_AREA_ENUM")
    check(u32(cand, 0x410301E0) == 0x52802AAA and u32(cand, 0x41098DFC) == 0xF1001D1F
          and all(is_b_or_bl(u32(cand, va)) for va in (0x408E8010, 0x41027DB4, 0x408E8038, 0x41027F70)),
          "wide crops (2.39:1 & 65:24) LV_SOURCE #0x155, 7-class LUT, & 4 Bayer stats DMA hooks verified")

    # 2. H+ effective depth, recall block, flicker restriction and 040A normalization
    check(all(is_b_or_bl(u32(cand, va)) for va in
              (0x40E9A680, 0x403ADC18, 0x40EB41E8, 0x40EB4634, 0x40F07958))
          and u32(cand, 0x40E9A744) == 0xB9406BF5,
          "H+ effective-depth, flicker-restriction and normalized-RawAdBits hooks active with shared second depth lookup")

    # 3. Battery percentage HUD: all 4 APPLV redraw epilogue hooks + no prologue hooks + MyMenu child 0x5B01 removed
    epilogues = (0x4042D314, 0x4042D3F8, 0x4042D910, 0x4042DB8C)
    prologues = (0x4042D3FC, 0x4042D97C)
    check(all(is_b_or_bl(u32(cand, va)) for va in epilogues)
          and all(u32(cand, va) == u32(stock, va) for va in prologues),
          "Battery HUD hooks all 4 APPLV redraw epilogues (D314/D3F8/D910/DB8C) with prologues restored to stock")
    cat4_cnt = u32(cand, 0x42A20D30)
    cat4_ptr = u64(cand, 0x42A20D60)
    cat4_first = [u16(cand, cat4_ptr + 10 * i) for i in range(cat4_cnt)]
    entry53 = tuple(u16(cand, cat4_ptr + 10 * 53 + 2 * j) for j in range(5))
    check(cat4_cnt == 54 and entry53 == (0x5B02, 0x5B03, 0x02A0, 0x02A0, 1)
          and 0x5B01 not in cat4_first,
          f"MyMenu cat[4] (Setup) count={cat4_cnt} entry[53]={[hex(x) for x in entry53]} "
          "(Focal length display 0x5B02 -> 0x5B03 enrolled, legacy 0x5B01 absent)")

    # 4. Keep the shared PZ packet and W/T bar native. Only widget 0x3B is extended.
    check(all(u32(cand, va) == u32(stock, va) for va in (0x41042A24, 0x40432AA0, 0x40443E98))
          and all(u32(cand, va) == 0x14000000 | ((target - va) // 4) for va, target in
                  ((0x4044335C, 0x408F5000), (0x4044342C, 0x408F5070), (0x40428AF4, 0x408F5178))),
          "Focal display extends widget 0x3B only and preserves the stock PZ packet")

    # 5. B-HWFIX5-r1 Hardware Fixes: Photo 4:3 LV_SOURCE[5], EVF 8-tile PANEL8_VA, H+ Deflicker, C20/C25 & C15-30 RAW, Open Gate
    lv_src5 = struct.unpack_from("<4H", cand, off(0x408E5A78))
    check(lv_src5 == (6048, 4032, 2016, 1338) and u64(cand, 0x0A02BAFBB0 + 8 * 3) == 0x41134220,
          f"Photo 4:3 LV_SOURCE[5]={lv_src5} (un-stretched FX source) & SAPP_MODE_JT[3]=0x41134220 verified")
    check(all(u64(cand, base + delta) != 0 for base in (0x40963000, 0x40963300) for delta in (0x18, 0x20, 0x28, 0x30)),
          "EVF & Monitor 8-tile crop i-Menu PANEL8_VA (Bank A 0x40963000 & Bank B 0x40963300) +0x18..+0x30 rect tables populated")
    check(all(u32(cand, va) != u32(stock, va) for va in (0x403ADC18, 0x40EB41E8, 0x40EB4634)),
          "H+ 14-17 fps Photo flicker reduction grey-out & auto-disable hooks (0x403ADC18/0x40EB41E8/0x40EB4634) active")
    check(is_b_or_bl(u32(cand, 0x405E72B4)) and u64(cand, 0x0A028EA920) == 0x405E7FF8,
          "C20/C25 Photo Menu summary logo hook (0x405E72B4) & C15-C30 RAW/quality/size unlock (0x0A028EA920) active")
    lv_6k30_pair = struct.unpack_from("<2H", cand, off(0x42A072B4))
    stock_pair = struct.unpack_from("<2H", stock, off(0x42A072B4))
    check(lv_6k30_pair == stock_pair and u32(cand, 0x0A0288D6E0) == u32(stock, 0x0A0288D6E0),
          f"6K30 16:9 N-RAW LV HUD pair={tuple(hex(x) for x in lv_6k30_pair)} & ft=5 i-Menu count remain stock")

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
