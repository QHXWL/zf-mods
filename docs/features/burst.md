<p align="right"><b>English</b> | <a href="burst.zh-CN.md">简体中文</a></p>

# Burst speeds and release modes

- **Library feature:** `17-burst` — "Burst speeds and release modes"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (B-HWFIX3-r1),
  reference EG SHA-256 `5a138b27…376`
- **Status:** Implemented in firmware (lane 3). Static-verified; QEMU
  boot/shutter gates pass. Cadence/render on a real camera are still owed.

## C15/C30 speeds — moved

- "C15/C30 speeds" moved from Custom Settings `d[29]` to the **Photo menu
  `photo[13]`** slot (insert at index 13, count 51→52).
- Item `0x33B1`, page `PT[0x68D]` (cloned photo[12] event group, arg
  `0x61B→0x68D`).
- My Menu cat1 and the CSM catalogue gained matching tombstone/add-items
  entries so the row appears in the same places as other Photo items.
- There are no separate C20/C25 release modes: `C15`/`C30` remain the
  release modes, and the entry shows the selected speed in place.
- Carrier semantics are unchanged: byte 0 selects C15
  (0/1/2 = 15/20/25 fps), byte 1 selects C30 (0/1/2 = 30/25/20 fps);
  0/0 is stock.

## Fixes in 03.01.01 / 03.01.00

- **C15 25 fps halving fixed:** the `(byte0-1)<=1` path at `0x408D95A0`
  now resolves correctly instead of falling back to half speed.
- **HLG SDR gate restored:** tone/quality/release gates at
  `0x408D97E4/E8`, `0x408D98AC` and the cap-gate veneer at `0x408D9808`
  load the real DS cells again (helper `0x408D8EA0`), replacing the
  earlier forced-1 words. Tone ≠ 0 forces the cap off, as stock.
- `D6FC` bounds masks widened (`#0xff0→#0xfff`, counts `#0x31→#0x33`).

## Related

- H+ fps (14–17) and Recall Shooting Functions D01–D11 are documented on
  [hplus-fps.md](hplus-fps.md). Pre-release capture (`d3`) remains stock:
  Off / 0.3 / 0.5 / 1.0 s in this firmware.
