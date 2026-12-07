<p align="right"><b>English</b> | <a href="log.zh-CN.md">简体中文</a></p>

# `zf-log` — RED Log3G10 / Sony S-Log3 + Unified View Assist

- **Module file:** `FENESTRA/zf-log.wlm` (`id = zf-log`)
- **DRAM cave:** `0x412BE000..0x412C7FFF` (`40 KiB`, payload `21,008 B`, plus shared `ZfVidHub` `0x4128C000`)
- **Persistence:** `/FENESTRA/zflg.sel`
- **Status:** 🟡 Emulator-verified (`zf-qemu`, 7/7 unit tests; color tables derived from Zf C 3.01 calibration; standalone `.wlm` real-camera verification pending).

---

## 1. Calibrated ISP Color Science & Unified View Assist

Replaces the camera's N-Log tone slot at runtime with either **RED Log3G10 / REDWideGamutRGB** or **Sony S-Log3 / S-Gamut3.Cine** (or returns cleanly to stock **N-Log / BT.2020**), complete with matched View Assist and per-clip Playback:

- **Calibrated ISP Pipeline:**
  - `RGB_LUT1` (`0x0A029BFCC4`): Log3G10 (`CRC 0xC9009D75`, aligned to Zf's 0.00045/knot exposure anchor) and S-Log3 (`CRC 0x78D9D6D8`).
  - `NLG_GAMMA` (`0x0A029C1100`): paired 12-bit companion LUTs (`0x17DB5F31` / `0x9938C5AE`).
  - `M1[2]` (`0x0A029BF722`): IMX410-calibrated post-WB matrices — Log3G10 `(811, 399, -186, -7, 1168, -137, 48, 165, 811)` (exact row-sum `1024`), S-Log3 `(1000, 202, -179, 3, 1159, -138, 29, -110, 1106)`.
  - `M2[1]` (`0x0A029C436E`) Q9 full-range BT.709 & `CPXS` (`0x0A029C7BE0`, `CRC 0xA649B8AC`).
- **Unified View Assist & Per-Clip Playback:**
  - Log3G10 uses the Nikon ZR mode-3 View Assist matrix `(1637, -486, -127, -109, 1455, -322, -73, -404, 1501)` + Curve-B (`0xDD782D9D`) in both LCD and EVF slots; S-Log3 uses Zf OLED calibrated LCD/EVF matrices + Curve-B.
  - Per-clip playback parsers (`0x0A02979328` `4->2` + `0x406CF074` `1/4->2`) classify each clip by its `PictureControlData` name (`"S-LOG3"`, `"LOG3G10"`, `"RWGLOG3G10"`, or `"N-LOG"`), so mixed cards play back every clip with its own LUT.

---

## 2. Cross-Codec Compatibility & Safety

| Codec | Tone Mode Row | Recorded Pixels | `NCTG` (`0x26 / 0x27 / 0x31`) | QuickTime `udta/meta` |
|---|---|---|---|---|
| **H.265 10-bit** (built-in) | `0x2F7A` | 10-bit Log3G10 / S-Log3 | Log3G10: `4 / 3 / 3`; S-Log3: `1 / 1 / 1` | `0x40D0C0AC` (`com.sony.s-log3-cine` for S-Log3) |
| **ProRes 422** (`zf-prores`) | `0x2F77` | 10-bit Log3G10 / S-Log3 | Same (`0x25 == 10`) | `0x40D1C8F4` (`com.sony.s-log3-cine` for S-Log3) |
| **ProRes RAW** (`zf-prores-raw`) | `0x3004` | 12-bit RAW + 8-bit Log MP4 proxy | 12-bit RAW (`[b+0xAC]==12`): **`0x26=2`**; proxy: `4` / `1` | RAW tone-independent |
| **N-RAW** (`zf-nraw`) | `0x3002` | 12-bit RAW + 8-bit Log MP4 proxy | 12-bit RAW (`[b+0xAC]==12`): **`0x26=2`**; proxy: `4` / `1` | N/A |

- **UI & Icons:** Relabels all 4 Tone Mode rows (`0x2F77`, `0x2F7A`, `0x3004`, `0x3002`) on Screen `0x10D` and displays `[S-Log3]`/`[Log3G10]` HUD badges (`0x7015..0x7018`) via `B`-chained `0x40338A1C`/`0x40338AEC`.
- **Baked-EG guard:** Checks `*(u32*)0x43E9E2CC == 2` at boot and cleanly self-disables (`Blocked (baked Log EG)`) if loaded on a firmware that already replaces N-Log in flash.
