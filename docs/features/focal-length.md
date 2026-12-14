<p align="right"><b>English</b> | <a href="focal-length.zh-CN.md">简体中文</a></p>

# Focal length display (`29-focal-length`)

- **Library feature:** `29-focal-length` — "Focal length display"
  (`tools/firmware/library/`, `24` records / `3,114` changed bytes)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (`lane 8`). Static- and QEMU-verified
  (Setup row 37 above `Battery info` with default ON, My Menu add row,
  trilingual strings, `50mm -> 24mm -> 85mm` live update on LCD & EVF,
  Clean DISP hide, MENU round-trip); physical lens sweep on camera hardware
  is still owed.

## Setup toggle above `Battery info` (default ON)

- Store-B carrier `DSID 0x06000E20` at `0x0A03E4E120`, inverted polarity
  (`0 = ON` default, `1 = OFF`), matching `22-battery`.
- Setup root `PT[0x2A0]` (`0x0A028CD3B0`): rows/events relocated to
  `0x408F5800`/`0x408F6100`, count `47 -> 48`; the new row sits at index `37`
  (item `0x5B02`, `w4 = 0x20901005`, tids `0x60C1/0x60C2/0x60C1`), pushing
  `Battery info` to index 38.
- My Menu `PT[0x3ED]` count `48 -> 49` (new add row at index 39, item
  `0x5B03`) and `cat4` `53 -> 54`; `0x60C1`/`0x60C2` are glyph-verified in EN,
  zh-CN and zh-TW.
- Hooks: `0x41042A24 -> 0x408F5000` gates the stock focal-packet injection on
  the carrier, and `0x4044342C -> 0x408F5070` gates the LV widget painter;
  OFF suppresses CPU-lens rendering immediately and restores 100% stock
  Non-CPU behavior (`tbz w23,#1`). The toggle (`0x408F50A0`) flips the carrier,
  `prop_set` + `SNOR_SAVE` (`0x40FD920C`), and invalidates the live LV objects
  for an immediate redraw.
- Stock LCD `0x3B` / EVF `0x3C` vtables, the `0x40428A64` formatter, DISP
  Clean hiding, and `0x404AD7B0` Live View exit hiding remain 100% stock.
