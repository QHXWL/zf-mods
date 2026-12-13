<p align="right"><b>English</b> | <a href="focal-length.zh-CN.md">简体中文</a></p>

# Focal length display (`29-focal-length`)

- **Library feature:** `29-focal-length` — "Focal length display"
  (`tools/firmware/library/`, `81 B` across 3 records)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX4-r1`),
  reference EG SHA-256 `90377ec0…206`
- **Status:** Implemented in firmware (`lane 8`). Static- and QEMU-verified
  across LCD & EVF (`50mm -> 24mm -> 85mm`, Clean DISP hide, MENU round-trip);
  physical lens sweep on camera hardware is still owed.

## Minimal always-on design (no Setup menu row)

- There is **no** Setup menu toggle row (`0x5B02`), My Menu item (`0x5B03`),
  or Store-B carrier (`0x06000E20`). Setup root `PT[0x2A0]` (`0x0A028CD3B0`)
  remains at its stock 47 rows.
- Hooks stock focal-packet sender `0x41042A24 -> 0x40974000`: stock firmware
  already computes `pkt+4` (`mm × 10` for all reporting CPU lenses and
  registered Non-CPU manual lenses) and sets `pkt+1 = 1` only for Power Zoom
  lenses (`lens_type == 14`). The 97-byte cave sets `pkt+1 = 1` whenever
  `pkt+4 != 0` (`mm × 10 > 0`), leaving `pkt+1 = 0` when `mm × 10 == 0`
  (no lens or unregistered manual lens, so `0mm` is never rendered).
- Single-instruction relaxation at `0x4044342C` (`tbz w23,#0` instead of
  `cbz w23`) enables registered Non-CPU manual lenses on Standard DISP pages as
  well as Detailed DISP pages.
- Stock formatter `0x40428A64` (LCD `0x3B`, style `0x3A`) and EVF widget `0x3C`
  (style `0x1B`), `DISP` Clean hiding, and `0x404AD7B0` Live View exit hiding
  all run 100% stock.
