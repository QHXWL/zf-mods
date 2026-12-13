<p align="right"><b>English</b> | <a href="crop.zh-CN.md">简体中文</a></p>

# Image areas, crops and DX

- **Library feature:** `16-image-area` — "Image areas, crops and DX"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.06 (B-HWFIX2-r1), candidate SHA-256 `69aa2e71…c16`
- **Status:** Menu/Live View implemented (lane 2). Static-verified.
  Still capture geometry for the new 4:3 row is **not** implemented
  (see Limitation).

## Eight still modes

Photo menu page 43 now lists eight rows, in this order:

`[0,3,1,5,8,4,2,6]` = FX, APS-H, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24.

- APS-H row: tid `0x9100`, icon `0x7110`, item `0x2B17`.
- 4:3 row: tid `0x9103` (`4:3 (32×24)`), icon `0x7116`, item `0x2B1D`.
- APS-H screen `0x0626` and 4:3 screen `0x066C` are restored
  (stock descs verified `count=8`, eight widgets each).
- M43/`MX` and CX/`CX` module-era areas are **not** in this firmware;
  do not load the standalone `zf-crop.wlm` alongside it.

## Live View lockup fixes (summary)

- `LV_MODE_MAP` / AF tables / bitmasks widened at six sites
  (`0x75→0x7F`, `0xEA→0xFE`; the prompt's `0xFF/0x1FF` was rejected
  on bit evidence).
- BADA validator zeroing, BADCF0 tuples, ISP K0/K78 alignment,
  `EVF_LV_SIZE` hooks, and slot-5 photo gates (`0x00001F8C`).

## Auto DX crop — strict semantics

- Fix is upstream only: gates `0x40F03240` / `0x40E96800` plus five
  direct `0x04002B13` callers; downstream code was reverted to stock
  and the downstream cave zeroed (toggle refresh veneer, no
  `snor_save`).
- `Auto DX = Off` suppresses **only** DX-lens forcing. It does not
  create a general crop override for other lens/area paths.

## Limitation

> **4:3 capture geometry stays Movie-DX.** The 4:3 row is menu/LV/AF
> only; slot-5 capture sizing/ISP still emit Movie-DX geometry
> (3984×2240). Do not QA this row by output file dimensions yet.
> This is the top hardware-QA risk for this page.
