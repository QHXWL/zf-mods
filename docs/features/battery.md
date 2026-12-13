<p align="right"><b>English</b> | <a href="battery.zh-CN.md">简体中文</a></p>

# Battery percentage HUD (native firmware)

- **Library feature:** `22-battery` — "Battery display" (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (B-HWFIX3-r1),
  reference EG SHA-256 `5a138b27…376`
- **Status:** Implemented in firmware. Static-verified; QEMU boot,
  shutter, and simulated active EN-EL15c battery bars + neighbor
  widgets pass after `B-HWFIX3-r1` fixes. HUD pixels on a real camera
  are still owed.

## What changed

- The battery percentage is now a **native firmware HUD**, not a card module.
- Toggle: Setup → Battery info (`PT[0x2E1]` page, hybrid row).
  Label tid `0x60C0`, item `0x5B00`, DSID `0x06000E1C`.
- The `zf-battery.wlm` APPLV tick and synchronous pre-render stub were
  ported into firmware cave `0x40916000`, gated on `*(u32*)0x0A03E4E110`.
- Telemetry chain: `0x15E..0x166 → 0x405A8F70`; `0x0A028F0878 → 0x405A3D74`.
- Stock save path `0x40331AA8` is kept stock. Orphan ranges were zeroed
  (`0x408E9A00..DF`, `0x408EB024..43F` only); live `0x408EA100..FFF` is
  untouched except for precise lane-4 inserts.
- **`B-HWFIX3-r1` fixes:** fixed the `03.01.06` `APPLV` tick 64-bit
  pointer truncation (`ldr w14`) and caller-saved register clobbers
  across `bl` calls.

## Module status

- `zf-battery.wlm` is **RETIRED / not needed** with 03.01.01 /
  03.01.00 (`B-HWFIX3-r1`).
- Do not load it alongside the firmware HUD (double-draw risk).
- On the development card it was moved to `fw-backup/`. The historical
  module source remains under `modules/zf-battery/` for reference only;
  it is not part of the `03.01.01 / 03.01.00` firmware package.

## Limits / evidence separation

- Firmware commit/terminator and toggle: static evidence (lane 4).
- QEMU: verified in QEMU with simulated active EN-EL15c battery bars +
  neighbor widgets (0 exceptions after the `B-HWFIX3-r1` pointer-width
  and `bl`-clobber fixes and earlier STATE-constant fix).
- Not verified: on-camera HUD pixels, reopen/OFF behaviour, LCD/EVF/HDMI
  appearance. Full menu tour was not completed (static trace only).
