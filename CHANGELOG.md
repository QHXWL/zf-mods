# Changelog

## Unreleased — C3.01 research integration

### B-HWFIX2 library regeneration, 03.01.06 (2026-12-13)

- Regenerated `tools/firmware/library` from the B-HWFIX2-r1 candidate
  (`69aa2e71…`, 789 logged patches) with a new `maint/extract.py` ownership stage
  (range-based, log order, last-writer-wins) plus 4-byte word alignment of `.text`
  records where a neighbouring feature does not block it (988 records remain
  split-word). Extraction: 0 unattributed bytes, 0 unmapped HW2 patches.
- Lanes: 1 Open Gate/DX OG/i-Menu icons; 2 8-mode crops/LV/Auto DX; 3 PixelShift/RSF/
  H+ fps/settings (incl. reset-all widening); 4 native battery HUD; 5 secondary-slot
  video + playback; 6 Log icons/High-ISO NR/black level/orientation/shutter sound/
  sub-1s interval; 7 trilingual + 29-language localization dispatcher; plus
  31-settings reset fixes. New/renamed features: `18-hplus-fps` (was 18-raw-depth),
  `23-log-nr`, `24-black-level`, `25-video-orientation`, `26-shutter-sound`,
  `27-sub1s-interval`, `28-localization`; `13-prores` reactivated; `20-dual-slot`
  and `22-battery` summaries updated (playback; native HUD).
- Packages (static build only): mod 03.01.06 in
  `zf-fw/build/zf-c301-release-20261208/library-build-r3/` — EG `69aa2e71…`
  (byte-identical to the B-HWFIX2-r1 candidate), `Z_f_0301.bin` `94e8e2fb…`;
  stock restore 03.01.07 in `…/library-restore-03.01.07/` — EG `b87cd47a…`,
  `Z_f_0301.bin` `b2dae73f…`. `verify.py` PASS (image + update file), unit tests
  pass. No QEMU run, no SD-card writes, no git operations for this regeneration.
- Known limitations: Backup slot mode is inert (menu stores the choice, recording
  stays single-slot; Overflow + Proxy are active); DX32 hw196 window unwritten/
  unverified; FHD Open Gate rows removed. Not tried on a camera.

### Camera test fixes, 03.01.05 (2026-12-12)

- Video black screen: two added hooks lost their return address (open gate, N-RAW metadata).
- Video black screen with Auto DX crop Off: Off now only drops the DX lens condition. Not tried with a DX lens.
- Video file type list shows S-Log3 / Log3G10 instead of "N-Log" when that Log type is selected.
- Built-in battery percentage removed; use the `zf-battery.wlm` card module.
- Video secondary slot feature removed.
- Emulator checks only; not yet run on a camera.

## Stock-built mod library (2026-12-12)

- New `tools/firmware/library`: builds the complete firmware from the stock C3.01 file, one file per feature, no chain of earlier images. At version 03.01.02 it reproduces the verified image `1e57c86a` byte for byte.
- Default build is version `03.01.03` (image `ea1dcf23…`, update file `a05802bd…`), above the installed Fenestra v2 `03.01.02` so the camera accepts it. Emulator boot check passed; not tested on a camera.
- `tools/firmware/merge8` is now the development history only.
- `build.py --restore-stock --version 03.01.04`: stock firmware with a higher version, the way back after installing a mod build.

### Base

- Selected the exact Fenestra v2 package with SHA-256 `22e62314970cd922d6f41af00286073451352fb1320bbc617751213908058211` and EG `03.01.02` with SHA-256 `e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9`.
- Preserved the v2 runtime fixes and 29-language unlock. The old `fw4d` EG is not overlaid because its helper, icon, and hook regions conflict with the v2 core.

### Integration and correctness work

- Added the reviewed `fenestra-v2-video-phase1` stock-to-candidate recipe: package `3a7041be5c9abd5167a66fcef8a29e1621c850f70545ca03182d7bb9b883a6a0`, EG `6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e`. It inherits Fenestra v2 + 29 languages and bakes the N-RAW/Open Gate, ProRes 422, ProRes RAW and calibrated Log3G10 groups.
- Corrected the ProRes 422 option-label order to `HQ / 422 / LT / Proxy`, matching grade commits and star mapping (`HQ`/`422` starred, `LT`/`Proxy` plain).
- Replaced the ProRes RAW Z8-parity stop-request alternative with P-H3-1: codec 1 preserves the normal `stopreq=1` drain so the final partial audio chunk is eligible; codec 0/2 remains stock.
- Kept ProRes RAW black-pedestal correction at `0x40D24E50` and kept the NEV FourCC unchanged.
- Kept the ZR Log3G10 badge and calibrated Log3G10 tables; the audit confirms no literal R3D NE asset is present in the built EGs.
- Kept `zf-battery` and `zf-topscreen` as independent Fenestra modules.

### Release engineering

- Added a reviewed stock-to-preset builder and an independent verifier.
- Added deterministic source/toolkit archives, manifests, presets, and a Mac app that invokes the same CLI.
- Added recovery documentation, a Menu Map, and a feature-by-feature evidence matrix.

### Verification status

The release remains incomplete until the exact integrated candidate passes its static, host, and available QEMU gates and the resulting receipts are recorded. QEMU does not qualify actual video recording. No camera update admission, installation, or physical feature result is implied by this changelog.
