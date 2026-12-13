<p align="right"><b>English</b> | <a href="battery.zh-CN.md">简体中文</a></p>

# Battery percentage HUD (native firmware)

- **Library feature:** `22-battery` — "Battery display" (`tools/firmware/library/`)
- **Firmware:** 03.01.06 (B-HWFIX2-r1), candidate SHA-256 `69aa2e71…c16`
- **Status:** Implemented in firmware. Static-verified; QEMU boot/shutter
  gates pass on the pre-D02-fix candidate `a0608605…` (lane 4 delta only).
  HUD pixels on a real camera are still owed.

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

## Module status

- `zf-battery.wlm` is **RETIRED / not needed** with 03.01.06.
- Do not load it alongside the firmware HUD (double-draw risk).
- On the development card it was moved to `fw-backup/`. The historical
  module source remains under `modules/zf-battery/` for reference only;
  it is not part of the 03.01.06 firmware package.

## Limits / evidence separation

- Firmware commit/terminator and toggle: static evidence (lane 4).
- QEMU: lane-4-only temp build passed 60 s with 0 exceptions after the
  STATE-constant fix (`#0x04D8<<16`, `#0x000A<<32`).
- Not verified: on-camera HUD pixels, reopen/OFF behaviour, LCD/EVF/HDMI
  appearance. Full menu tour was not completed (static trace only).
