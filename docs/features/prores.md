<p align="right"><b>English</b> | <a href="prores.zh-CN.md">简体中文</a></p>

# ProRes grades and RAW stop

- **Library features:** `13-prores` "ProRes grades and RAW stop",
  `10-video-core` "Open gate and ProRes video core",
  `14-video-quality` "Video quality and H.265 bitrate"
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (lanes 1–2). Static- and QEMU-verified
  (menus, `P★/P` vs `O★/OG` logos, `i`-Menu); recording on a real camera is
  still owed. For Open Gate/DX rows see [opengate-dx.md](opengate-dx.md).

## What is in 03.01.01 / 03.01.00

- ProRes 422 (10-bit MOV) unlock with native Video file type row
  (`ft=4`, row `0x3034`), frame-size/rate, `i`-Menu `0xAC`,
  DISP and PTP `0xD0A0` presentation.
- UHD `3840x2160`: 60p/50p (DX), 30p/25p/24p (FX/DX).
  FHD `1920x1080`: 120p/100p (FX), 60p/50p (FX/DX).
- Tone modes: SDR (`0x2F76`) and Log (`0x2F77`, upgraded to
  Log3G10/S-Log3/N-Log naming by the firmware Log lane — see
  [log.md](log.md)).
- Grades HQ / 422 / LT / Proxy are selected from the **native Video
  quality row**. The module-era Fenestra plugin-menu tier selector
  and its anchor-hold latch description are historical `.wlm`
  documentation, not the 03.01.01 / 03.01.00 firmware path.
- Open Gate rows (3840×2560, `[3:2]` labels tids `0x6140/0x6148`)
  are covered canonically in [opengate-dx.md](opengate-dx.md);
  this page does not duplicate that row map.
- **`ft=4` FX 3:2 expanded `9 -> 12` modes** (`ft=2/3` H.265 grew
  `12 -> 15`): relocated tables, cloned tiles, widened banner/badge/greyout/
  DISP/strip tables, and the `ft=4` `QMAP` moved to `0x40958800`.
- `P★/P` and `O★/OG` badges follow the Open Gate state on the Movie Live View
  HUD and `i`-Menu; stock modes keep `P★/P`.

## Caveats

- 4K Open Gate recording depends on the H.265/ProRes backend hooks
  in lane 1 (frame_size, hv_reg/hv_bld, pool `0x4F`, PAIR kind 8,
  Type `0x11`, ISP `0x40E41EA4`). Full plan.aux/plan.meta/ISP-pipe
  kind-8 clones were skipped, so record-start still depends on
  stock plan geometry in places — **hardware risk**.
- **FHD Open Gate rows are removed** in 03.01.01 / 03.01.00 (see opengate-dx.md).
- No firmware-menu claim is made for the standalone `zf-prores.wlm`
  module under `modules/`: that is a separate card module lineage.
