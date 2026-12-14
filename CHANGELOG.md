# Changelog

## Unreleased — C3.01 research integration

### B-HWFIX5 release regeneration, 03.01.01 / 03.01.00 alternating (2026-12-14)

- DX 3:2 Open Gate rows fixed: the six `MODE_TAB` rows were filed under size-group
  class `2` (FHD) and never appeared on the Movie `Frame size/frame rate` page;
  class `5` (DX group) now renders `[DX 3:2] 3984x2656` with the Open Gate `O★`/`OG`
  badges (never `P★`/`P`) + `[DX]` labels (QEMU-captured; the Photo/menu
  surfaces are byte-identical to the final image).
- Pixel-shift merge write path root-caused and fixed: the QEMU synthetic FAT32
  card failed at the final `.NEFX` name because the Zf FAT32 driver accepts
  strict 8.3 names only (`FW_CREATE`/`FW_EXISTS` return `0x80000001` for a
  4-character extension or long name; the engine had written the full 516 MB
  `PSMERGE.TMP` before the failed rename). On an ExFAT card (the physical Zf
  card's filesystem) the merge completes end-to-end in QEMU: `PSM_OK`,
  `merged=1`, `DCIM/100NZF__/_NZF3294_MERGED.NEFX` = 516,596,992 B, SHA-256
  `7c01eefaf9286f43ce78cd524e7320ed43e78884b4c94b9731d6259d5c7495ed`, no temp
  file left. The engine (`job.c`) now probes the final output path
  (`create`+`close`+`remove`) before allocating/writing: FAT32 cards fail
  immediately with `PSM_WRITE_ERROR` and zero writes; ExFAT proceeds normally
  (verified on both filesystem types).
- Regenerated `tools/firmware/library` from the `B-HWFIX5-r1` reference build
  (`5a0c778a…`, `1,530` patches, `0` cross-lane overlaps, `0` intra-lane
  duplicate writes, `22` features in `library.json`, `unmapped 0`,
  `unattributed 0`, `0` discarded strings in the binary) and expanded the
  standalone `tools/firmware/library/validation/` suite to `89` checks with
  library/package-seal inputs (`53` standalone, `61` with package seal):
  - Reference Mod EG (`03.01.01`):
    `5a0c778a4ab20bd51248271f9d94cb1b4f21cfca35e65d641e4db63e3dd64f26`.
  - Mod Update Package `Z_f_0301.bin` (`03.01.01`):
    `2acdca846124f12d0219219568175e70c5c63800931ff37d85a6f63999e2771b`.
  - Alternating Mod EG (`03.01.00`):
    `9bef738b7bf34b0b728260648f7163abe9435db53b7d122956d641d95bf38770`.
  - Alternating Mod Update Package `Z_f_0301.bin` (`03.01.00`):
    `be4bd100d3141380a525d1b83b7dc0bbad03f75e304c530a188b11f4066ede2f`.
  - Pixel-shift engine `zf_engine.bin` (`57,687 B`):
    `20f5bf07e8008cafaa0bcaa3431c47ce48bd5a80be032605e3a5d5bc41bac46d`.
- Root-cause fixes for all 10 physical-camera defects reported on `B-HWFIX4-r1`
  (`03.01.00`):
  - `17-burst`: restored `C20`/`C25` logos (in-place `*id_io` stores plus the
    Photo Shooting Menu summary mapping `C20 -> 0x1280`, `C25 -> 0x17E5`) and
    unlocked `C15`–`C30` `Image quality`, `Image size` (`L/M/S`) and
    `RAW recording` (SDR `C15/C30`, i-Menu tiles, native `L/M/S` publish,
    `PT[0x33].vec[3]`) while keeping the CSM 100% stock.
  - `18-hplus-fps`: `H+ 14–17 fps` now grey out and force `Photo flicker
    reduction` off (`DSID 0x1F6E = 0`); option `0` (`Standard (14-bit)`) leaves
    it enabled.
  - `16-image-area`: Photo `4:3` uses the full FX `LV_SOURCE` plane with
    isotropic `K1_43`/`K0_43` `w[80]`, so Live View is a true 4:3 pillarbox,
    never a stretched `1:1` field, and playback/thumbnails use the photo-gated
    `PB_CLASS`/decode tables. EVF 8-tile crop `i`-Menu now populates per-tile
    `MON8`/`EVF8` rects (`idx * 8` stride) for both banks.
  - `12-open-gate`, `30-menus`, `14-video-quality`: Video `i`-Menu `ft=5`
    NULL path fixed (`subs[9..11]` + 17 `T2d` words), `ft=7` clamp67 applied at
    8 sites + `0x40576024` guard + LV HUD `7 -> 6` + `QMAP`, and the lane-6
    mutable `0xDC` widget buffer moved from RO `.text` `0x409BC240` to RW
    `.bss` `0x0A04D83500` with both runtime re-pointers hooked (MMU RO-write).
  - `10-video-core`/`11-nraw`/`12-open-gate`/`13-prores`: full Open Gate
    pipeline — `kind 6/8/9`, `lv.readout`, `sensor.jt5`, `plan.aux/meta`,
    `geom.*`, `af.family`, `be.pool48`, `prores.ring`, N-RAW
    `n6k_select6 11/13` + `JT3_OG` + `E54SLOT`, `6K30` `P★/P` vs `O★/OG`
    logos (`0x42A072B4..CB` + `QMAP`), 1-byte SNOR `0x06000E65` encode/decode,
    and `ft=2/3` `12 -> 15` / `ft=4` `9 -> 12` FX 3:2 modes with relocated
    tables, widened banners/badges/greyout/DISP/strip tables and cloned tiles.
  - `19-pixel-shift`: recompiled engine detects the constant real-Zf
    `MN 0x0054 = (0,0)` across frames, removes the `% 64` lattice rejection,
    fills Nikon's deterministic 4/8/16/32-shot lattice, adds Pool 1 fallback
    and the `[APPMENU] 0x0332` live refresh (`rec[14] = 0x0332` in all four
    `PT[0x61F]` event groups).
  - `18-hplus-fps` + `26-shutter-sound`: endless electronic shutter sound
    removed structurally — `RawAdBits` is **`H+` only** (12-bit selector
    reachable only from the guard's H+ path `0x409DB1CC`; every other mode is
    forced 14-bit), sequencer-active means no `PROPSET`, `0x40F643EC` runs
    before any `PROPSET`, plus the lane-6 WAV clamp `>= 8 ms`, atomic
    `state = 3 -> 1/2` and `FCBD` guard.
  - `29-focal-length`: restored the Setup menu `Focal length display` toggle
    at row 37 directly above `Battery info` (default ON, inverted `0 = ON`
    carrier `0x06000E20`), plus My Menu row 39 and trilingual
    EN/zh-CN/zh-TW strings. Stock `LCD 0x3B` / `EVF 0x3C` vtables stay
    untouched; live focal rendering remains gated by the toggle.
- Fixed a HW5-only Movie-mode `[APPLV]` regression found by the QEMU gate:
  `T_LVHUD_CONT` was defined twice (the clamp67 veneer re-bound it to
  `0x40425D00`), so the non-`kind 9` `i`-Menu path resumed into the wrong
  function. The clamp resume is now `T_HUD43_CONT` (`0x40425D00`) and
  `T_LVHUD_CONT` is back to the stock `0x40972A90`, with a permanent
  `verify_all_rows` §1f / `validate_code_and_pointers` assertion.
- Preserved: 100% stock `CSM`, text-only `C15/C30 speeds`, 5-option `H+ fps`,
  Zf 6-mode `RSF`, default-ON `Battery percentage` HUD, trilingual strings, and
  the removal of `20-dual-slot` / `24-black-level` / `25-video-orientation` /
  M43 / CX.
- Verification: `03.01.01` and `03.01.00` (`B-HWFIX5-r1`) pass `verify.py`,
  `validation/run_all_validations.py` (`89/89` with library + package-seal
  inputs, `0` failures), unit tests, and QEMU boot + Wave-3 visual/runtime
  gates (incl. ExFAT pixel-shift merge producing `.NEFX`); not yet
  camera-tested on physical hardware.

### B-HWFIX4 library regeneration, 03.01.01 / 03.01.00 alternating (2026-12-13)

- Regenerated `tools/firmware/library` from the `B-HWFIX4-r1` (`r3`) reference
  build (`90377ec0…`, `1,051` patches, `0` cross-lane overlaps, `0` intra-lane
  duplicate writes, `22` features in `library.json`, `0` discarded strings in
  the binary) and added the standalone 38-check `tools/firmware/library/validation/`
  verification suite:
  - Reference Mod EG (`03.01.01`):
    `90377ec001f126674f568772ea582b1a7848bffbae3edcaf3d11cfb8b2119206`.
  - Mod Update Package `Z_f_0301.bin` (`03.01.01`):
    `370ade55d1c2062e58e3a73415317a5b336d5c133b2201a9a450f9a47625c906`.
  - Alternating Mod EG (`03.01.00`):
    `236d50df78c07e994c1061676222533fe4d8bc27c8d65bcb508a67a130539d58`.
  - Alternating Mod Update Package `Z_f_0301.bin` (`03.01.00`):
    `3c5e18bf4ff0b187e36418704f9cdd81df410a6721814443b7452dcf96e4031f`.
- Root-cause fixes for all 8 hardware defects reported on `B-HWFIX3-r1` (`03.01.01`)
  plus UI/feature refinements:
  - `16-image-area`: fixed `2.39:1` (`slot 2`) and `65:24` (`slot 6`) Live View /
    capture lockups (`BADCF0` in-bounds `y_top`, `ISP_K0[80]`/`ISP_K1[80]` Record-3
    limits, 4 Bayer stats DMA hooks, and `SAPP_MODE_JT` aux-ring parity) and
    re-encoded all 12 custom crop PNGs (`0x7110..0x711B`) to `wbits=11`.
  - `12-open-gate`, `14-video-quality`, `15-log`: fixed `Video file type`
    (`PID 0x10C`) crash (`CLEAR = 0x404002D4` true function prologue), wired
    dynamic `Log type` badge dispatch (`Log3G10`, `S-Log3`, `N-Log`), split
    `Video quality` (`PT[0x10F]`, 4 rows) vs `Video bitrate (H.265)` (`PT[0x62B]`,
    5 rows), equipped all `DX 3:2` Open Gate modes (`ProRes RAW`, `N-RAW`,
    `H.265`, `ProRes 422`) with custom `OG` / `O★` and `[DX]` badges across
    `PT[0x10E]`, `PT[0x100]`, `i`-Menu, and Movie Live View HUD, and removed
    redundant `25-video-orientation` (stock Zf already provides
    `Playback menu -> Record camera orientation -> Video`).
  - `17-burst` & `30-menus`: restored `Custom Setting Menu` (`PT[0x183]`,
    `PT[0x183].vec`, `PT[0x3E9]`, `My Menu cat[3]`) 100% byte-for-byte to stock
    (`f2` / `g2` aligned); converted `C15/C30 speeds` (`Photo[13]`, `PT[0x68D]`)
    into a regular Photo Shooting Menu subpage (no `d1` logo, no icons, full
    90-record `0x3DC`-terminated `EVG_33B1`); reused stock Zf's compiled-in
    `Recall shooting functions` (`fn61` & `fn88`) state machine with `p598` &
    `p790` listing all 6 Zf non-timer release modes (`Single`, `CL -> 7..1 fps`,
    `CH`, `H+`, `C15`, `C30`).
  - `18-hplus-fps`: expanded `H+ fps` (`Photo[12]`, `PT[0x61B]`) to 5 options
    with Option `0` `Standard (14-bit)` using stock Nikon `[frames]11` (`0x0DB5`
    re-encoded at `0x734F` with `wbits=11` and pure `0x00` background) plus
    `14 / 15 / 16 / 17 fps` (`0x10BF`, `0x1493`, `0x735B`, `0x735C`); Live View
    `[frames]H+` (`0x17D8`) untouched; enforced `H+`-only 12/14-bit `RawAdBits`
    switching (`Single`/`Self-timer`/`CL`/`CH` stay 14-bit; `C15`/`C30` force
    12-bit) across both live and RSF transitions.
  - `19-pixel-shift`: fixed `PT[0x61F]` EVG `arg = 0 -> 0x6C6` (physical `OK`
    `0x2D7`, Touch Tap, and `RIGHT` all active), removed `>` arrows, and
    recompiled `zf_engine.bin` (`56,519 B`) with `ZF_H1_VERIFIED=1` and 5 UI/engine
    fixes.
  - `29-focal-length`: replaced the Setup/My Menu toggle with a minimal 81-byte
    always-on patch (`0x41042A24` + `0x4044342C`) enabling live Photo LV focal
    length display on LCD & EVF for all reporting CPU and registered Non-CPU lenses.
  - `22-battery` & `26-shutter-sound`: set `Battery percentage` default ON
    (`0 = ON`), removed `[OK] Done` footer on `PT[0x2E1]`, hooked all 4 `APPLV`
    redraw epilogues, preserved `STATE+60/64/112` across `Photo -> Movie` and
    `ON -> OFF -> ON`, and switched `PT[0x2D1]` (`Setup -> Camera sounds`) rows
    5 & 6 to stock `0x00101041` localized text summary rows.
- Verification: `03.01.01` and `03.01.00` (`B-HWFIX4-r1`) pass `verify.py`,
  `validation/run_all_validations.py` (`38/38`), unit tests, and multi-state
  QEMU gates; not yet camera-tested on physical hardware.

### B-HWFIX3 library regeneration, 03.01.01 / 03.01.00 alternating (2026-12-13)

- Regenerated `tools/firmware/library` from the `B-HWFIX3-r1` reference build
  (`5a138b27…`, `922` patches, `23` features in `library.json`, `0` discarded
  strings in the binary, and all orphaned base caves removed):
  - Reference Mod EG (`03.01.01`):
    `5a138b27c84c5baa741e0b2738d2fdcbadcfb191ca594e83212851d6f831f376`.
  - Mod Update Package `Z_f_0301.bin` (`03.01.01`):
    `7ed522b26085e8f43f055d2858438055aa1ba36b6ca8dbb054deea9a94b4889b`.
  - Alternating Mod EG (`03.01.00`):
    `1eac05e2b7a1cb08f2804f32ec3ed7f51c77c6304fb77e5f5fcd8cdfb83f1ca3`.
- Root-cause fixes for the `03.01.06` camera blackscreen:
  - `22-battery`: fixed 64-bit pointer truncation and caller-saved register
    clobbers in `lane4_tick.S`.
  - `12-open-gate`: fixed `0x06000E65` SNOR video deadlock, N-RAW 6K OG `jt5`
    `10/12`, ProRes RAW ring `0x24F8AC00`, and AF family `w0` save.
  - Removed invalid Z6III `0x2830` SPI writes (outside the Zf IMX410 `< 0x0A00`
    SPI register range).
- Feature set and platform updates:
  - Removed `20-dual-slot` (`Secondary slot video`) and `24-black-level`
    (`Stills black level`) completely and cleaned up all orphaned base caves.
  - Added `29-focal-length` (`P-FOCAL`): Setup menu `Focal length display`
    toggle plus live Photo LV focal readout on LCD and EVF.
  - `00-platform` & `build.py`: patched the two EG update version gates
    (`0x40FE9224` and `0x40FE9324`) from `strcmp(file, installed) > 0` to
    `strcmp(file, installed) != 0`; `build.py` now defaults to `--version auto`,
    alternating `03.01.01` <-> `03.01.00` via gitignored `local/.last_version`
    (`--no-record-version` skips recording).
  - `16-image-area`: full photo-gated `4:3` (`5376×4032`) still capture geometry,
    Z8-aligned 7-class LCD + EVF Live View / runtime `DISP1` pipeline for `APS-H`,
    `4:3`, `2.39:1`, and `65:24`, native 8-box `i`-Menu/Fn picker (`0x0626`/`0x066C`),
    and 12 custom crop icons (`0x7110..0x711B`: `zf-crop` `HX`, horizontal-letterbox
    `2.39` & `65`, and vertical-pillarbox `4:3` with centered `28×28` playback glyphs).
  - `26-shutter-sound`: `A:\SHUTTER.WAV` lazy-loader pool-0 `64 KiB` fix.
  - `27-sub1s-interval`: `0x0A03CD02A0` scheduler fix.
  - `28-localization`: polymorphic `Video quality` and live `Pixel shift merge`
    status strings.
- Verification: `03.01.01` (`B-HWFIX3-r1`) passes static audits, `verify.py`,
  unit tests, and multi-state QEMU gates; not yet camera-tested on physical
  hardware. Remaining limits: DX Open Gate `hw196` window unverified and
  `plan.aux`/`meta` not cloned; FHD Open Gate rows removed (`0x6155–59`
  unused); shutter sound is Tier-1 fixed `A:\SHUTTER.WAV` (`<= 64 KiB` 48 kHz
  16-bit stereo PCM, `"All shutter modes"` behaves as default C15/C30 until a
  mechanical release hook is proven); `989` split-word `.text` records remain
  (byte-identical output).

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
