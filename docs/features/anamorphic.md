<p align="right"><b>English</b> | <a href="anamorphic.zh-CN.md">简体中文</a></p>

# Anamorphic desqueeze

- **Library feature:** `21-desqueeze` — "Anamorphic desqueeze"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX4-r1`),
  reference EG SHA-256 `90377ec0…206`
- **Status:** Desqueeze fixes implemented in firmware (lane 6 F2:
  21-A/21-B/21-C). Static-verified; EVF/LCD/HDMI on a real camera
  are still owed.

## Firmware fixes in 03.01.01 / 03.01.00

- **Coprime SAR pairs (21-A):** EXTENDED_SAR numerator map
  {125→5, 130→13, 133→133, 150→3, 160→8, 180→9, 200→2} and
  denominator map {5→4, 13→10, 133→100, 3→2, 8→5, 9→5, 2→1}
  at `0x409B4C80/88`, reading the shared stock table at
  `0x409B5000` (shared table itself not patched; ProRes `pasp`
  still uses `dq_num/100`).
- **Navigator guard (21-B):** `dq_nav_rect_hook` at `0x409B4870`
  now checks `[0x0A03E5C3F8]==1` (movie) before applying the
  desqueeze rect; otherwise returns stock `w0=0` with the rect
  untouched.
- **Star/plain pairs and LV guards (21-C area):** 14-A guards and
  LV star/plain pairs landed with the same lane; one star hook
  (`0x40425DC4`) was skipped as a stale VA.
- Typo fix: `'Q'→'q'` at `0x409B617E` (corrected VA; `0x409B6180`
  in the dossier is the following `'u'`).

## Module distinction

- The standalone `zf-anamorphic.wlm` card module still exists under
  `modules/zf-anamorphic/` (Fenestra menu, `/FENESTRA/zfdq.sel`,
  `ZfVidHub` ordering). That is a **separate module lineage**, not
  the firmware path above.
- Do not assume module menu/persistence claims transfer to the
  03.01.01 / 03.01.00 firmware, and do not load two desqueeze
  implementations together without a hardware check.

<p align="center"><img src="../images/anamorphic-plugin-menu.png" width="460" alt="Anamorphic module menu (module lineage, not firmware)"></p>
