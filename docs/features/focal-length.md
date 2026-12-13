<p align="right"><b>English</b> | <a href="focal-length.zh-CN.md">简体中文</a></p>

# Focal length display (`P-FOCAL`)

- **Library feature:** `29-focal-length` — "Focal length display"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (B-HWFIX3-r1),
  reference EG SHA-256 `5a138b27…376`
- **Status:** Implemented in firmware. Static-verified; on-camera
  Live View rendering across lenses is still hardware-owed.

## Menu & persistence

- Setup menu root toggle row **"Focal length display"** (item
  `0x5B02`, tid `0x60C1`, help `0x60C2`) inserted directly above
  `"Battery info"`.
- Enrollable in My Menu (`cat 4`, item `0x5B03`).
- Persisted in Store-B `DSID 0x06000E20` (default `OFF`, included in
  `Reset all settings`). Uses plain `prop_set` with no blocking
  UI-thread SNOR flush.

## Live View rendering

- Hooks Photo Live View detailed shooting info widget `0x3B`
  builder/painter vtables (`0x429E9B28`, `0x429E7A30`) for both LCD
  (style `0x3A`) and EVF (style `0x1B`).
- Reads live CPU lens focal length (`mm × 10`, Z & FTZ AF lenses
  `lens_type ∈ {3,4,5,6,8}`) from `DS 0x00002B01`
  (`0x0A03E5CF58` / `0x0A0297BA84`).
- Reads registered Non-CPU manual lens focal length
  (`lens_type ∈ {1,9,10,11}`) from `GUI 0x2348` (`C9B0+0x58`).
- Hides automatically when focal length is `0`, no lens is mounted,
  an unregistered manual lens is mounted (`0mm` is never drawn), or
  outside Photo LV detailed info pages.
- Suppresses per-frame dirtying when the value is unchanged (`G-CAD`),
  and bypasses 100% to stock when `OFF` or on Power Zoom (`14`) lenses.
