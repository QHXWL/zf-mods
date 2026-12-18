<p align="right"><b>English</b> | <a href="crop.zh-CN.md">简体中文</a></p>

# Image areas and Auto DX crop

Status: 🟢 Files shot on a camera (build 03.01.02) check out: RAW, JPEG, HEIF, previews and lens correction data for the new areas. A lock-up after a shot in 2.39:1, 4:3 and 65:24 was traced to its likely cause and corrected, but only more camera use can show that it is gone (⚠️). Retain full RAW in crop, the 4:3 size rows and the per-language area names are newer than that build and still need a camera test.

## What it does

This expands Photo **Choose image area** from Nikon's 4 stock choices to **8 areas**:

| Image area | Framing | RAW | JPEG |
| --- | --- | --- | --- |
| FX (stock) | 3:2 | 6064 × 4040 | 6048 × 4032 (L) |
| **HX (28×18) (new; called APS-H in earlier versions)** | 3:2 | 4672 × 3120 | 4656 × 3104 (L), 3488 × 2328 (M), 2320 × 1552 (S) |
| DX (stock) | 3:2 | 3984 × 2656 active | Nikon stock sizes |
| **4:3 (32×24) (new, photo-only)** | 4:3 | 5392 × 4040 | 5376 × 4032 (L), 4032 × 3024 (M), 2688 × 2016 (S) |
| 1:1 (stock) | 1:1 | 4032 × 4032 active | Nikon stock sizes |
| 16:9 (stock) | 16:9 | 6048 × 3400 active | Nikon stock sizes |
| **2.39:1 (36×15) (new)** | 2.39:1 | 6064 × 2536 | 6048 × 2528 (L), 4528 × 1896 (M), 3024 × 1264 (S) |
| **65:24 (36×13) (new)** | 65:24 | 6064 × 2240 | 6048 × 2232 (L), 4528 × 1674 (M), 3024 × 1116 (S) |

Auto DX crop, a separate setting, has its own page: [Auto DX crop](auto-dx-crop.md).

## How you use it

Choose an area under **Photo shooting menu → Image area → Choose image area**. The same eight choices appear in the photo *i* menu and the Fn / Quick Action picker when image area is assigned there.

## Design notes

The new areas update the RAW and JPEG sizing, the Live View and EVF framing (for example, EVF 1136 × 852 for 4:3, 1280 × 852 for HX, 1280 × 536 for 2.39:1, and 1280 × 472 for 65:24), playback, and thumbnail sizes — 65:24 thumbnails are raised to 352 × 130 so they stay above the minimum height. The four new areas also have 12 dedicated icons across the menus, Live View, and playback.

**4:3 is photo-only.** In Movie mode, the camera falls back cleanly to Nikon's stock Movie DX area.

**4:3 image sizes.** 4:3 uses the FX L, M and S size rows, like 1:1 and 16:9, even when **Enable DX image sizes** is on. DX keeps Nikon's own rule. Not yet tested on a camera.

**Area names.** The names HX, 4:3, 2.39:1 and 65:24 follow Nikon's spacing in each language, and HX is written in capitals like FX and DX. Not yet tested on a camera.

**4:3 autofocus (slot 5).** Photo 4:3 now uses private full-height AF grids, leaving Nikon's stock AF tables and Movie-DX slot 5 untouched:

- `AF_SINGLE_0`: all nine sets have a private 4:3 record. Set 0 (single-point) is calibrated at 33 × 23 cells (846..5202 × 367..3665); sets 2/3/4/7 keep 19 × 13, 19 × 13, 17 × 11 and 19 × 13; shared sets 1/5/6 are trimmed from the FX records to full-height 19 × 13, 17 × 11 and 13 × 9 across x 528..5520 (set 5's exact symmetric trim is 529..5520, matching Nikon's trimming of the stock 1:1 column); set 8 mirrors set 7 at 19 × 13 because its stock 16:9 row is Nikon's set-7 cut to 3400.
- `AF_MULTI_0` (primary 77-set custom wide-area bank): 70 of 77 sets have a private 4:3 record with maximum 19 × 13; the trim rule reproduces the native stock 1:1 column 77/77 exactly before it is applied to 4:3.
- `LIT_AF_MAP[slot 5]` and `AF_GUI_MAP_RW[slot 5]` stay `5` for Movie-DX and resolve to class `0` only in Photo mode at all three real readers. Class `0` is the same full-height class used for APS-H, and maps to `AF_GUI_IDX` 0. Nikon has no stock 4:3 AF GUI class/template, so GUI point masks still use the stock full-frame class-0 pattern.
- The alternate “fine” AF tables (0x0A02B6C24C / 0x0A02B716F4) still contain stock Movie-DX slot-5 rows and are not photo-gated. Their use in Photo 4:3 is not established.

**Cross-mode playback is still keyed on the live camera mode.** Every slot-5 photo gate (capture/display getters, playback class, playback preview sizes, PTP dimensions, EXIF factor, EVF) checks the live mode word `[0x0A03E5C3F8] == 0`, not the stored file's capture mode. Consequently a 4:3 still reviewed while the camera is in Movie mode is handled as Movie-DX (16:9 preview/class geometry), and a Movie-DX clip reviewed in Photo mode is handled as 4:3. The blocker is concrete: the six PB_CLASS readers (`0x407DC260`, `0x407DCB00`, `0x407DDB40`, `0x407E8A94`, `0x407EC60C`, `0x407EEA78`) and the playback preview dispatch (`0x407E38E8`..`0x407E3B48`) receive the shared area slot 5 from record field `[record+0x26c]` plus a preview size/aspect class, and no statically verified file-kind/capture-mode field exists in that record (fields such as `+0x12d` are documented for unrelated purposes); guessing an unverified field could corrupt playback. PTP dimensions (`0x407F6D74` reads the live area through `0x40827040`) and the EXIF factor writer (`0x406E076C`) are live capture/device-property paths, while shared display getters (for example `0x4102C40C`, called by preview code at `0x407E3888` with only a slot argument) are used by both capture and playback. A safe fix therefore needs a traced file-kind/playback metadata source or separate playback call sites. This remains unresolved; `f16_test.py` records the current live-mode vectors.

**CropHiSpeed metadata policy.** Stock MakerNote `0x001B` (`CropHiSpeed`) jump-table leaves (`11/2/3/4/6/7/13/20/17`) are kept untouched so cropped captures retain coherent Nikon codes. When **Retain full RAW image when cropped** is On with RAW enabled, `[M+0x26C]` is forced to `0` (FX) at capture snapshot, so Nikon's stock writer emits FX Uncropped code `11` `(11,6064,4040,6064,4040,0,0)` and `CropArea = (8,4,6048,4032)` automatically.

**Retain full RAW in crop (Photo-only toggle, default On; called "Retain full RAW image when cropped" before v0.4.0).** A fourth row sits directly below Auto DX crop in **Photo shooting menu → Image area**; it does not appear in Movie Image area. The setting is stored as DSID `0x06001E7A` (`0 = On`, `1 = Off`, so both fresh stock NVRAM and Reset All Settings default to **On**). When On and RAW is enabled (`RAW-only` or `RAW+JPEG`/`RAW+HEIF`, `ft < 2`), a 4-hook snapshot architecture forces `[M+0x26C] = 0` (FX) at the per-shot normal-still snapshot (`0x40E8E648`) while keeping `DSID 0x00001F24` untouched. Live View, framing bars, blackout, AF, AE, Auto DX and HUD stay cropped, while the entire still capture pipeline (DMA, ISP `K0/S0`, `BADA48`/`BADCA0`, on-demand `RAWOUT`/`T1` pools, RAW encoder, develop, companion JPEG/HEIF, embedded preview, SubIFD1, `0x001B`, `0x0045` and Playback) runs 100% factory-stock FX `6064×4040`. The true per-shot crop area is saved in a 16-entry `M`-keyed RAM table (`0xA04D83380`) and handed synchronously to the XMP serializer (`0x4101E690`/`0x4101E75C`/`0x410DB464`, non-consuming so both NEF and companion JPEG receive it without racing live area changes) to append Adobe `crs:` soft-crop metadata (`HasCrop=True`, bounds normalized to `6048×4032`) plus `zfraw:SelectedArea` / `zfraw:CropRect`. **JPEG/HEIF-only** captures (`ft == 3`), FX, Movie mode, HSFC (`[M] == 3`), and Pixel Shift (all 4 canonical cells checked) are excluded so JPEG/HEIF-only stays stock-style cropped with no `crs:` XMP. LibRaw/darktable empirical tests on synthetic NEFs confirm clean full-FX decode with zero stride corruption; Lightroom/ACR apply the soft `crs:` crop non-destructively while retaining all FX pixels; NX Studio and in-camera playback display the full FX frame.

**C15/C30 crop selection.** C15 and C30 offer only the FX and DX image areas. The Image area menu, the i menu and the Fn bar grey out the other areas, and the Retain full RAW in crop row is greyed too. A crop that was set before falls back to FX, and comes back when you leave C15/C30. In C15/C30, DX frames carry the DX crop as an instruction in the RAW, like Retain on. The grey rows in the i menu and Fn bar are not yet tested on a camera.

## Tested so far

Host/Unicorn tests checked:

- The file sizes for all 8 areas, and their menu, Live View, and playback icons.
- 87 framing checks covering the areas, their display scaling, and their on-screen guides.
- All 8 Auto DX crop switches, including turning the setting back from Off to On.
- The 12-byte `PTR_WINDOW` row and its zero third word, readout-mode-8 LCD sizes, isotropic K0/K1 scale words with centered offsets, and the Auto DX `0x2D7` redraw-only guard.
- Every slot-5 AF grid: all 9 private single-set 4:3 records, all 77 private multi-set 4:3 records (70 populated, max 19 × 13), and simulated photo-vs-movie dispatch through the patched single/multi gates and the three AF class readers.
- Retain-full-RAW toggle row/handlers/wrapper/localization/grey rules and DSID `0x06001E7A` reset registration; 626 Unicorn checks cover the full `carrier × ft × area` matrix, Photo/4-cell Pixel Shift/HSFC gates, recycled-`M` stale-entry clearing, 16-slot burst wraparound, non-consuming XMP copy, fail-soft tight-buffer skip, all 7 byte-exact Policy-B XMP blocks, and `0 = On / 1 = Off` OK-button toggle flips.
- CropHiSpeed policy with synthetic NEF MakerNotes read back by ExifTool for stock and custom areas, plus policy-B full-FX tags and selected-crop XMP round-trips.
- Current live-mode vectors for cross-mode playback/EXIF/PTP (documenting the unresolved file-mode issue above).

On a camera (build 03.01.02), checked from the files:

- With Retain on, the RAW is 6064 × 4040 and carries the crop in its tags and XMP. JPEG and HEIF are cropped, and so are their previews.
- With Retain off, the RAW has the size of the crop.
- The vignette data for 2.39:1, 4:3 and 65:24 matches the exact circle for each crop.
- In C15 and C30, every frame is FX or DX.

## Still unknown

- Whether the lock-up after a shot in 2.39:1, 4:3 and 65:24 is gone for good. The likely cause was corrected, but only more camera use can show it.
- Movie-mode behaviour of HX, 2.39:1, and 65:24 is unverified; the alternate “fine” AF banks for Photo 4:3 remain stock and unverified.
- Real LCD and EVF framing, playback rendering, thumbnails, AF coverage/corner brackets/point illumination, and EXIF tags still need a physical Zf.
- Cross-mode playback (a 4:3 still reviewed in Movie mode or a Movie-DX clip reviewed in Photo mode) remains live-mode-keyed and unresolved; file metadata/playback tracing is needed before changing it.
- CropHiSpeed custom-area code `11` is a deliberate policy, not a Nikon-defined 4:3/2.39:1/65:24 label; editor behaviour (NX Studio, Lightroom/ACR, C1) with these files is untested.
- Full-frame RAW-open policy B (`crs:` XMP + `zfraw:` custom metadata, full-FX standard tags) is tested with synthetic NEF/XML/ExifTool checks only; ACR's default-crop normalization on Zf, NX Studio/LibRaw/darktable, Apple CIRAWFilter behavior, camera playback of full-frame RAW with cropped previews, DX-lens corners/calibration metadata, and buffer/burst/H+ write-time impact remain hardware/editor validation items. The Photo-only toggle currently has no optional help TID (0x60C4 unused), and its reset list reaches the exact `f31` frame limit of 26 keys with 16 bytes before saved LR.

See also [known limits](../known-limits.md).
