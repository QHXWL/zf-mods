<p align="right"><b>English</b> | <a href="battery.zh-CN.md">简体中文</a></p>

# Battery percentage HUD (native firmware)

- **Library feature:** `22-battery` — "Battery display" (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (`lane 4`). Static- and QEMU-verified
  across cold-boot Photo LV (LCD & EVF), `Setup -> Battery info` (`PT[0x2E1]`)
  `ON -> OFF -> ON` toggle cycles, and `Photo -> Movie` Live View transitions;
  physical camera verification is pending.

## What changed

- The battery percentage is a **native firmware HUD** (`0x40916000`), not a card
  module.
- **Default ON (`0 = ON`, `1 = OFF`):** inverted `DSID 0x06000E1C`
  (`*(u32*)0x0A03E4E110`) polarity so factory default `0` enables the numeric
  battery percentage immediately on cold boot and after `Reset all settings`.
- **Clean `Setup -> Battery info` (`PT[0x2E1]`) toggle:** item `0x5B00` (label
  tid `0x60C0`) toggles `ON`/`OFF` directly with no `[OK] Done` footer (eliminating
  the `B-HWFIX3-r1` double-toggle flip-back).
- **4 `APPLV` redraw epilogue hooks & `FxGuiPool` rebuild resilience:** hooks
  all 4 `APPLV` redraw epilogues (`0x403FD314`, `0x403FD3F8`, `0x403FD910`,
  `0x403FDB8C`) with function prologues restored to stock, and preserves
  `STATE+60/64/112` across `RESET_OWNED` (`Photo -> Movie` `FxGuiPool` rebuild)
  and `hide_owned` (`ON -> OFF -> ON`) so `slot 1199` re-allocates cleanly
  against persistent BSS text slot 280 (`0x0A0340BCE8`).

## Module status

- `zf-battery.wlm` is **RETIRED / not needed** — do not load it alongside the
  firmware HUD.
