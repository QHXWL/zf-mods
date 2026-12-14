<p align="right"><b>English</b> | <a href="crop.zh-CN.md">简体中文</a></p>

# Image areas, crops and DX

- **Library feature:** `16-image-area` — "Image areas, crops and DX"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Menu, Live View, and full `4:3` (`slot 5`) photo-gated
  still capture geometry implemented (lane 2). Static- and QEMU-verified
  (true `4:3` pillarbox, EVF 8-tile crop `i`-Menu, wide-crop LV); physical
  camera capture validation is pending.

## Eight still modes & custom icon suite (`0x7110..0x711B`)

Photo menu page 43 and the native 8-box `i`-Menu / Fn / Quick Action picker (`0x0626` / `0x066C`) list eight still rows in this order:

`[0,3,1,5,8,4,2,6]` = FX, APS-H, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24.

- **APS-H (`slot 3`):** tid `0x9100`, item `0x2B17`, custom `HX` icons restored from `zf-crop` (`0x7110` `36×36` menu, `0x7113` `36×32` LV/i-Menu, `0x7118` `28×28` playback).
- **4:3 (`slot 5`, photo-gated):** tid `0x9103` (`4:3 (32×24)`), item `0x2B1D`, custom vertical-pillarbox `4:3` icons (`0x7116` `36×36` menu, `0x7117` `36×32` LV/i-Menu, `0x711B` `28×28` playback with symmetrically centered `4:3` glyphs).
- **2.39:1 (`slot 2`) & 65:24 (`slot 6`):** custom horizontal-letterbox `2.39` (`0x7111`, `0x7114`, `0x7119`) and `65` (`0x7112`, `0x7115`, `0x711A`) icons; Still Photo Playback jump table (`0x42A33088`) wired for `[2, 3, 5, 7]` while Video Playback (`0x42A33018`) stays stock.
- M43/`MX` and CX/`CX` module-era areas are **not** in this firmware; do not load the standalone `zf-crop.wlm` alongside it.

## Z8-aligned 7-class Live View & EVF pipeline

- Stock Zf `1:1` (`class 4`) and `16:9` (`class 1`) architecture extended to Z8 `z8area`'s 7-class model (`0=3:2, 1=16:9, 2=5:4, 3=4:3, 4=1:1, 5=2.39:1, 6=65:24`):
  - `window_leaf` (`0x41147968`) populates `class 3` (`910×682` LCD, `1136×852` EVF) and adds `class 5` (`1024×428` LCD, `1280×536` EVF) and `class 6` (`1024×378` LCD, `1280×472` EVF), enabling instant runtime `DISP1` transitions and non-black EVF Live View on `2.39:1` and `65:24`.
  - Five preview class tables, three preview JPEG capacity tables, ratio classifier `0x41024598`, and `(class - 1) < 6` clamps widened cleanly; `AREA_CLASS` and `BLACKOUT` photo-gated for `slot 5 → class 3`, `slot 2 → class 5`, `slot 6 → class 6`; `BADA00` entries clone stock `16:9` (`(2,2,0,0)`) and `1:1` (`(1,1,0,0)`).
  - `LV_MODE_MAP` / AF tables / bitmasks widened at six sites (`0x75→0x7F`, `0xEA→0xFE`), `BADCF0` in-bounds `y_top` (`1522` / `1692`) & heights (`2964` / `2624`), `ISP_K0[80]`/`ISP_K1[80]` Record-3 (`+0x28..+0x33`) limits, 4 Bayer stats DMA hooks (`0x41027CD0`, `0x4102821C`, `0x41028BA4`, `0x41028BFC`), `SAPP_MODE_JT` aux-ring parity (`slots 2 & 6 -> case 1`), `wbits=11` custom PNGs, and `EVF_LV_SIZE` hooks verified across LCD + EVF in QEMU (`0` exceptions).

## Auto DX crop — strict semantics

- Fix is upstream only: gates `0x40F03240` / `0x40E96800` plus five
  direct `0x04002B13` callers; downstream code was reverted to stock
  and the downstream cave zeroed (toggle refresh veneer, no
  `snor_save`).
- `Auto DX = Off` suppresses **only** DX-lens forcing. It does not
  create a general crop override for other lens/area paths.

## 4:3 still capture geometry (slot 5)

- Full `4:3` (`slot 5`) photo-gated still capture geometry is now
  implemented: `5376×4032` L / `4032×3024` M / `2688×2016` S
  JPEG/HEIF and `5392×4040` RAW.
- `LV_SOURCE[5]` uses the full FX plane `(6048, 4032, 2016, 1338)` gated on
  `[0x0A03E5C3F8] == 0` (Photo), with isotropic `K1_43`/`K0_43` `w[80]`
  (`597/597`, `893/893`) and `isp_mode 23`, so the `1152×864` LCD pillarbox
  packs a true 4:3 image instead of double-cropping and stretching `9/8×`.
  The same path applies when entering `4:3` from `1:1` or `65:24`; Movie-DX
  `slot 5` stays stock. The 0-diff witness-verified `ISP_K0[5]` / `ISP_S0[5]`
  / `S1_43` / `RAWOUT_43` tables are retained under `DSID 0x00001F8C == 0`.
- Playback/thumbnails are photo-gated: `PB_CLASS[5] = 3` (was `0`), the
  decode-size category mask enables category 2, and the `65:24` thumb entry
  moves to `352×130`, producing `1440×1080` / `640×480` / `320×240`
  embedded previews rather than 3:2 sizes.
- **EVF 8-tile crop `i`-Menu:** both `PANEL8_VA` banks (`0x40963000`
  Monitor `0x0626`, `0x40963300` EVF `0x066C`) point `+0x18/+0x20/+0x28/+0x30`
  at `MON8_NORM_RECT` / `MON8_FOC_RECT` / `EVF8_NORM_RECT` / `EVF8_FOC_RECT`
  with an `idx * 8` stride; previously the EVF tiles were stacked at slot 0.
- Hardware capture validation remains pending first physical test.
