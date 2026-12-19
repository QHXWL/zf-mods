# Changelog

## v0.5.0 · December 19, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.5 plus 5.4K video and a 4800×3200 open gate. Same two update targets, `03.01.00` and `03.01.02`. Status marks: 🟢 confirmed on a camera, 🟡 built and checked in simulation with a camera test pending, ⚠️ known limit.

### Video

- 🟢 **5.4K video:** new `[FX] 5376×3024` rows at 30p, 25p and 24p in H.265 8-bit, H.265 10-bit and ProRes 422 (HQ, 422, LT and Proxy), next to the 4K rows. 5.4K uses Nikon's FX 4K sensor readout with a 5376×3024 output, and both encoder cores, as on the ZR. H.265 10-bit (30p, 25p, 24p), H.265 8-bit (30p) and ProRes LT (30p, 25p, 24p) clips recorded and played back on a camera. ProRes HQ, 422 and Proxy, and H.265 8-bit at 25p and 24p, are not yet recorded (🟡).
- 🟢 **4800×3200 open gate:** new `[FX 3:2] 4800×3200` rows at 30p, 25p and 24p in H.265 8-bit, H.265 10-bit and ProRes 422 (all four grades). They use the open gate front end of the 3840×2560 rows with the 5.4K back end, and follow the open gate lens, focus and metering rules (🟡). H.265 10-bit and ProRes LT clips record and play back on a camera. ProRes 4800×3200 records with 14 frame buffers, as 5.4K does, so both halves of a frame come from the same moment, and plays back at Nikon's own line padding. H.265 8-bit, ProRes HQ, 422 and Proxy, and 25p and 24p are not yet recorded (🟡).
- 🟡 **Badges:** the 5.4K rows show Nikon's own ZR 5.4K badges, copied pixel for pixel. The 4800×3200 rows show new 4.8K badges in the OG and O★ forms. Both come at 30p, 25p and 24p in the menu, live view and tile sizes.
- 🟡 **i menu:** with the new rows, the H.265 frame size list has 21 entries. It uses Nikon's 22-tile grid with 21 tiles.
- 🟡 **Electronic VR and image area** are greyed on the new rows, which record FX with electronic VR off. With a DX lens and Auto DX crop on, the camera records Nikon's DX 4K instead.
- 🟡 **Playback by the clip's own size:** 5.4K and 4800×3200 clips are recognised from their own size. 4800×3200 clips get the open gate 3:2 playback and preview picture. Playback of older clips is unchanged from v0.4.5 in simulation, and 4K, 3840×2560 and 5.4K clips played normally on a camera with this firmware.
- 🟡 **In-camera editing:** Trim video and Save current frame are greyed for 4800×3200 clips, as for every open gate clip, and for now for 5.4K clips. Save consecutive frames saves 5.4K and 4800×3200 frames at the clip's own size.
- 🟡 **H.265 bitrate tiers** cover the 5.4K and 4800×3200 rows too. Their 100% rate is the ZR's 5.4K bitrate. ProRes at 5.4K uses Nikon's own 5.4K ProRes rate rows with the ZR's data rates, scaled by grade.
- ⚠️ **Not yet checked with the new rows:** settings after power-off and after Reset all settings, HDMI output, live view zoom, USB and Wi-Fi transfer, recall shooting functions, recording to a backup card, and the zoom and info pages in playback.

### Photo

- 🟢 **Lock-up after a shot in 2.39:1, 4:3 and 65:24:** since the v0.4.0 correction it has not come back in hundreds of shots in those areas on `03.01.02` (RAW, RAW+JPEG, HEIF and bursts). It is no longer listed as a known limit.

### Offline stock-only merger

- `python3 merge.py Z_f_0301.bin` still builds both targets byte for byte from Nikon's unmodified file. After building both, `shasum -a 256 -c RELEASE-HASHES.txt` is the only check needed. The package SHA-256 values are in [RELEASE-HASHES.txt](RELEASE-HASHES.txt), and the build details are in [Building the update](docs/building.md).

### Documentation

- README, known limits, How it works and the feature pages are rewritten for this release, in English and Simplified Chinese. New page: [5.4K video and 4800×3200 open gate](docs/features/video-5k4.md).
- The README vehicle list no longer names trains.

## v0.4.5 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.4 with open gate live view, preview and in-camera editing fixes. Same two update targets, `03.01.00` and `03.01.02`.

### Video

- 🟡 **Open gate live view after the photo/video lever:** choosing a `[FX 3:2] 3840×2560` row after a lever round trip squeezed the 3:2 picture into a 16:9 area, and going from open gate straight back to a 16:9 row stretched a 16:9 picture into a 3:2 area (both seen on a camera). Nikon redraws the screen layout only when the image area changes, and open gate and 4K share the FX area. The mod now raises Nikon's own layout-redraw request when the open gate choice changes. Checked in simulation; not yet tested on a camera.
- 🟡 **Open gate preview picture:** the picture shown before pressing play, and the paused page, now use Nikon's full-screen 3:2 still layout for open gate clips on the rear screen, viewfinder and HDMI. Playing a clip was already 3:2 and is unchanged. Open gate thumbnails in the index grid now show their whole 3:2 picture, like photos. 4K, Full HD and 5.4K clips and stills are unchanged. Checked in simulation; not yet tested on a camera.
- 🟡 **In-camera editing, matching Nikon's ZR and Z8:** Trim video and Save current frame stay available only for 8-bit H.265 and H.264 clips, which Nikon's own rule already enforces. RAW clips with an MP4 proxy slipped past that rule and are now greyed too, using Nikon's own RAW refusal. Open gate clips are greyed for Trim video and Save current frame, because their full editing size could not be proven safe. Save consecutive frames now saves open gate frames at the clip's own size instead of 1280×720. Trimming a 4K clip while an open gate row is selected now keeps Nikon's 2160 height in the edited clip's metadata. 4K, Full HD and 720p editing is unchanged. Checked in simulation; not yet tested on a camera.
- Correction to the v0.4.4 notes: playing open gate clips was already 3:2; only the preview before playing was shown in a 16:9 box.

### Offline stock-only merger

- 23 feature files, `2,431` records, `6,138,295` changed bytes before version strings and CRCs (`03.01.02`: `2,434` and `6,138,298`).
- Package SHA-256: `03.01.00` `828b8bac…ec17`, `03.01.02` `f4714feb…4b93`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets.

## v0.4.4 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.3 with an open gate playback fix. Same two update targets, `03.01.00` and `03.01.02`.

### Video

- 🟡 **Open gate clips play back sharp again:** open gate clips looked very blurry in in-camera playback, with bars at the top and bottom. The mod told Nikon's playback a 3:2 picture size (1620×1080 / 640×424) that the clips do not store (they store 1920×1080 and 640×360, like every Nikon movie), so the camera fell back to the small thumbnail. Nikon's own sizes are back. Open gate clips now play in a 16:9 box, as Nikon plays every movie; a full-screen 3:2 view is planned separately. Checked in simulation; not yet tested on a camera.

### Offline stock-only merger

- 23 feature files, `2,397` records, `6,137,391` changed bytes before version strings and CRCs (`03.01.02`: `2,400` and `6,137,394`).
- Package SHA-256: `03.01.00` `335a7225…5175`, `03.01.02` `24880e8d…528e`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets.

### Known issue

- Choosing a `[FX 3:2] 3840×2560` row after a photo/video lever round trip can show the 3:2 live view squeezed into the 16:9 area; live view zoom restores it. Being traced.

## v0.4.3 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.2 with one open gate fix. Same two update targets, `03.01.00` and `03.01.02`.

### Video

- 🟡 **In-camera editing with an open gate row selected:** while a `[FX 3:2] 3840×2560` H.265 or ProRes 422 row was selected, saving a frame from a normal 4K clip, or trimming it, used the 3840×2560 size instead of the clip's own. Those two editing size lookups now return the clip's real size. Recording, live view and RAW open gate rows are unchanged. Checked in simulation (a new test fails on v0.4.2 and passes now; 1,296 other cases unchanged); not yet tested on a camera. The size written into the edited clip's metadata is not changed yet.

### Offline stock-only merger

- 23 feature files, `2,402` records, `6,137,495` changed bytes before version strings and CRCs (`03.01.02`: `2,405` and `6,137,498`).
- Package SHA-256: `03.01.00` `6479db39…ab82`, `03.01.02` `45a3a025…94a1`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets.

## v0.4.2 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.1 with new badges for the 3840×2560 open gate rows. Same two update targets, `03.01.00` and `03.01.02`.

### Video

- 🟡 **3.8K open gate badges:** the 18 badges of the `[FX 3:2] 3840×2560` rows (30p, 25p and 24p; OG and O★; menu, live view and tile sizes) now read **3.8K** instead of 2560. The "3.8K" lettering is copied pixel for pixel from Nikon's own Zf 3.8K badges, on Nikon's 4.0K OG / O★ badge, so the frame-rate digits now match Nikon's too. Same icon IDs (`0x7454` to `0x7465`); no other change.

### Offline stock-only merger

- 23 feature files, `2,402` records, `6,137,465` changed bytes before version strings and CRCs (`03.01.02`: `2,405` and `6,137,468`).
- Package SHA-256: `03.01.00` `f12cbb90…0de1`, `03.01.02` `e0fe3da0…3873`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets. Against v0.4.1 the firmware differs only in the 18 badge images, their size records and the checksums.

## v0.4.1 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.0 plus YCX81's optimized subject-detection models built into the firmware. Same two update targets, `03.01.00` and `03.01.02`.

### Photo and video

- 🟡 **Optimized subject detection:** the People, Animal, Bird (V4), Vehicle and Airplane detectors and the two Auto-mode detectors (V2) are replaced by the optimized models from [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models), the same set as the camera-tested card module [zf-afmodels](https://github.com/QHXWL/zf-afmodels). Trains are covered by Vehicle detection and Auto. Each model is written over Nikon's at the same place and size; in the Auto-mode detectors only the weight areas change. No on/off switch: to return to Nikon's models, install a build without this feature or Nikon's own file. Built into the firmware, this is checked in simulation only.
- ⚠️ **Remove duplicate card modules:** older card modules that do the same job as built-in features must not be loaded with this firmware: `zf-afmodels.wlm`, `zf-battery.wlm`, `zf-anamorphic.wlm`, `zf-crop.wlm`, `zf-burst.wlm`, `zf-nraw.wlm`, `zf-prores.wlm`, `zf-prores-raw.wlm`, `zf-log.wlm`.

### Offline stock-only merger

- 23 feature files, `2,402` records, `6,137,841` changed bytes before version strings and CRCs (`03.01.02`: `2,405` and `6,137,844`), `474` direct hook targets, `131` icons.
- Package SHA-256: `03.01.00` `3a2c5dce…7e92`, `03.01.02` `d13840d7…22e9`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets. The models differ from a build without them only inside the 39 model areas.

### Credits

- The optimized weights and their benchmarks are by **YCX81**.

## v0.4.0 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

One build with all features, for two update targets, `03.01.00` and `03.01.02` (`03.01.01` is dropped). The author installs and uses these builds on their own Zf. Status marks: 🟢 confirmed on a camera, 🟡 built and checked in simulation with a camera test pending, ⚠️ known limit. 5.4K video (H.265 and ProRes, 5376×3024) is in development and not in this release.

### Offline stock-only merger

- Regenerated all 22 stock-relative feature files from fresh builds (`2,361` records, `532,387` changed bytes before version strings and CRCs, `474` direct hook targets, `131` icons, `library.json` SHA-256 `70c64d37…0bd8`). The `03.01.02` target has `2,364` records and `532,390` bytes, because three records hold version strings.
- `python3 merge.py Z_f_0301.bin` builds `03.01.02` by default. `--version 03.01.00` builds the other target. Both packages are rebuilt byte for byte from Nikon's unmodified file.
- Package SHA-256: `03.01.00` `8fdeb7d7…5490`, `03.01.02` `09adbdab…a4fd`.

### Photo

- 🟢 **Burst RAW carries Flexible Color:** C15/C30 burst RAW files now carry Nikon's Flexible Color / Lightroom profile data. Lightroom opens them with the profile "Camera Flexible Color", and noise reduction follows each frame's ISO. Confirmed on a camera in 305 files (174 and 131), including DX bursts and pre-capture.
- 🟡 **C15/C30 i menu and Fn bar:** only FX and DX stay active, and the other image areas are greyed. A greyed box may still be selected by touch or OK, and the camera records FX.
- 🟢 **Image areas with full RAW:** files from a camera check out: with Retain on, the RAW is 6064×4040 with the crop in the tags and XMP, and JPEG, HEIF and their previews are cropped. With Retain off the RAW is the crop size.
- 🟢 **Exact RAW vignette for 2.39:1, 4:3 and 65:24:** with Retain off, vignette and lateral lens correction use the exact circle for each crop. Confirmed in files from a camera.
- 🟡 **Retain row renamed:** the row is now "Retain full RAW in crop", in English and in Chinese. HX is written in capitals, and the area names follow Nikon's spacing and text in each language.
- 🟡 **4:3 image sizes:** 4:3 uses the FX L, M and S rows, and its icon no longer blinks.
- 🟡 **Auto DX crop:** one shared setting for photo and video, off by default. Reset all settings puts it back to off. With Auto DX on and a DX lens, RAW open gate rows record DX 3:2.
- 🟡 **Recall shooting functions:** the bar above the rows reads "Recall shooting functions" (or the hold version), with Nikon's Z8 text, instead of "Disable". It works with manual lenses and recalls the H+ speed. Saved release modes are read correctly again.
- 🟡 **Photo flicker reduction** is greyed while H+ at 14–17 fps applies.
- 🟡 **Pixel Shift merge keeps the camera awake:** the camera no longer powers off during a merge when the menu power off delay runs out.
- ⚠️ **Focus-line crash:** corrected the likely cause of the lock-up after a shot in 2.39:1, 4:3 and 65:24. The old build passed the same simulation, so only more camera use can confirm it.
- 🟢 **Shutter click:** the click no longer runs on after a Pixel Shift set at 1/50 s and faster, C15/C30 bursts sound even instead of loud and quiet in turn, and sleep and power-off work after a set. Confirmed on a camera with the identical sound-list fix.

### Video

- 🟡 **3:2 open gate rows:** the H.265 and ProRes 422 rows are named `[FX 3:2] 3840×2560`, and electronic VR and the image area are greyed on them. A 3:2 row records with electronic VR off, and a stored DX area records FX. With a DX lens and Auto DX on, these rows record Nikon's DX 4K. Open gate recording itself is confirmed on a camera (🟢).
- 🟡 **RAW open gate DX fallback:** with a DX lens, RAW open gate rows record DX 3:2. RAW DX 3:2 live view and recording work on a camera (🟢).
- 🟡 **Open gate lens, focus and metering:** lens correction follows the recorded size, the focus area allows the largest FX custom area (21×13), and metering covers the full frame.
- 🟡 **Open gate playback:** RAW open gate clips show their 3:2 picture in the playback box and on the paused page.
- 🟡 **Live view fixes:** the 3:2 live view no longer squeezes to 16:9 when the lever switches between photo and video, and switching between the UHD and 3:2 rows with electronic VR on takes the settings along at once.
- 🟡 **Anamorphic:** tap focus, the focus box and the zoom frame follow the desqueeze on the rear screen. New clips play back in the camera without artifacts. Clips recorded before v0.4.0 may still show artifacts.
- 🟡 **Focal length in video standby:** shown, and hidden while recording.
- 🟢 **S-Log3 colour tag:** ProRes 422, ProRes RAW and H.265 clips recorded in S-Log3 carry the S-Log3 colour tag, and Nikon's own ISO and white balance entries are kept. Confirmed in ProRes 422 and H.265 files from a camera. ProRes RAW is not yet checked, and N-RAW has no tag. View Assist for the new Log types looks right on a camera.
- 🟡 **S-Log3 badge, tone and file type pages:** S-Log3 has a dot badge like N-Log and a text row on the tone page. The tone and file type pages have no help text and show their full list. Log playback badges follow each clip.
- 🟡 **ProRes and N-RAW recording stops:** after a recording fault they no longer stay blocked until restart. Tested in simulation only.
- 🟡 **18 new 2560p open gate icons:** 30p, 25p and 24p, in the OG and O★ forms, in the menu, live view and tile sizes. Nikon's own icons are not replaced.
- 🟡 **Playback Back button:** the Back button in movie playback has a larger touch area.

### Build and release tooling

- One developer-side build entry point, `zf-build`, runs the whole build from Nikon's file. It is not part of this public repository.
- The release targets are `03.01.00` and `03.01.02`. `03.01.01` is dropped.
- `merge.py` reports v0.4.0 and the targets above.
- Parts of the build moved to simplify it. This includes moving the video encoder tables out of the area Nikon's encoder microcode overlaps, and smaller shared hooks.

### Validation

- 34 firmware regression checks and 39 release validations pass on both targets. `merge.py` output for both targets equals the freshly built packages.
- Camera status is as marked above. Everything marked 🟡 has been checked in simulation only.

## v0.3.1 · December 16, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

### Offline stock-only merger

- Refreshed [merge.py](merge.py) and the 22 stock-relative feature files (`2,200` records, `503,267` changed bytes, `392` direct hook targets, `library.json` SHA-256 `bd2518ed…1a6f`) from fresh `03.01.01` and `03.01.00` source builds. Single command remains `python3 merge.py Z_f_0301.bin` (`--version 03.01.00` to alternate).

### Major bug fixes & re-architecture

- **Retain full RAW image when cropped (re-architected, default On):** Replaced v0.3.0's descriptor-only overrides (which caused RAW stride corruption on cropped captures) with a clean 4-hook snapshot architecture. When the Photo → Image area toggle (`DSID 0x06001E7A`, `0 = On`, `1 = Off`, default On & Reset All = On) is On and RAW is enabled (`RAW-only` or `RAW+JPEG`/`RAW+HEIF`), normal still capture forces `[M+0x26C] = 0` (FX) at the per-shot snapshot (`0x40E8E648`) so the entire still pipeline (DMA, ISP `K0/S0`, `RAWOUT`/`T1` pools, RAW encoder, develop, companion JPEG/HEIF, embedded preview, SubIFD1, `0x001B`, `0x0045`, Playback) runs 100% factory-stock FX `6064×4040`, while Live View, framing bars, blackout, AF, AE, Auto DX and HUD stay cropped. A 16-entry M-keyed RAM table carries the per-shot crop area race-free into the XMP serializer (`0x4101E690`/`0x4101E75C`/`0x410DB464`) to append Policy-B `crs:` + `zfraw:SelectedArea`/`zfraw:CropRect` metadata. **JPEG/HEIF-only** (`ft == 3`) stays stock-style cropped with no `crs:` XMP.
- **Pixel Shift shutter audio loop & shutdown hang fixes (`f26`, `f17a`, `f19`):** Removed the three re-entrant `STOP_HOOKS` (`0x40F73648`/`0x40F87308`/`0x40F96F08`) and queue-corrupting `QUEUE` hook (`0x40E29D60`); added a `[cache+16]` request-owner latch in `f26` enforcing 100% stock pass-through whenever shutter sound source is Default or any of the four canonical Pixel Shift cells (`CD0C50`/`CD0A84`/`CD0C70`/`CA5B0C`) is active; gated `f17a` (`raw_mod_on()` plus `size_pub`/`size_eval`/`hsfc_lv_lookup`) off during Pixel Shift even when the release dial is on C15/C20/C25/C30; restored conditional `power_held` release in `f19` `drop_stale_heap`.
- **Log playback View Assist fix (`f15`):** Fixed all three playback mappers (`0x40D8BD98`, `0x40D8A99C`, `0x40D8C290`), populated View Assist donor pointers in indices `2..3`, and hooked View Assist getter join/bypass sites so all Log formats and modes receive proper View Assist in playback.
- **Menu OK-button (`0x2D7`) & custom crop fixes (`f16`):** Fixed physical OK button presses on Auto DX (Photo & Movie) and Retain full RAW toggles, removed the non-stock `0x2A8` enter guard, restored stock `CropHiSpeed` jump-table codes (`3/4/7/13`) for cropped capture, and fixed slot-2/6 LCD helper miss-path stores.
- **Outer Photo menu icons & C25/C30 icon cache fixes (`f18`, `f17a`, `f17b`):** Restored dual-bind (`[[widget+0x118]]` + `bind_value 0x40400458`) so H+ and C15/C30 outer menu icons render properly; added `*id_io` writeback in `f17a` `.Llookup` to eliminate blitter cache poisoning on C25/C30; added boot-time `preset()` migration; restored legacy plain Recall rows `3..5` in `f17b`.

### Validation

- Both `03.01.00` and `03.01.01` builds passed `run_all_validations.py` (**47/47**), `verify.py`, `test_merge.py` (**4/4**), `test_library.py` (**6/6**), `check_all_causal_regressions.py` (**33/33**), and individual feature Unicorn/host suites (including **626 Unicorn checks** in `f16_test.py` and **96 stock-matched Pixel Shift audio schedules** in `test_pixel_audio.py`).
- **Not yet QEMU-booted or tested on physical Nikon Zf hardware.**

## v0.3.0 · December 15, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

### Offline stock-only merger

- Refreshed [merge.py](merge.py) and the 22 stock-relative feature files from a fresh source rebuild of both targets. The same single command still builds from Nikon's unmodified Zf C 3.01 package with only Python 3.9+ and the standard library: `python3 merge.py Z_f_0301.bin`.
- Both targets carry the same 22 feature groups (2,204 stock-relative records, 502,128 changed bytes before version strings and CRCs). Default target `03.01.01`; `--version 03.01.00` alternates for a camera already on `03.01.01`.
- Verifies exact input size/SHA-256, pinned index/feature hashes, non-overlapping extents, exact output SHA-256 and disk readback, and refuses an existing output directory.

### Stills, crops and burst fixes

- **Retain full RAW image when cropped** (Photo-only toggle, default Off): keeps the full FX RAW plane (6064×4040), writes standard full-FX Nikon tags plus XMP `crs:`/`zfraw:SelectedArea`/`zfraw:CropRect` selected-crop metadata, and leaves JPEG/HEIF, Live View, AF, previews and thumbnails cropped.
- **Image area/Auto DX fixes:** private 4:3 single/multi AF grids and photo-gated class mapping, Auto DX redraw-only guard, readout-8 sizing, custom CropHiSpeed code 11 policy, and width/origin/RAWOUT handling. Cross-mode playback/EXIF/PTP remains live-mode-keyed and is documented as an open limit.
- **C15/C30 fixes:** versioned Recall release rows, refreshed C25 artwork/captions, submit-time L/M/S class snapshots, DCF cleanup, corrected Nikon MakerNote TIFF+8 placement, Policy B NEF/XMP metadata for all eight crop areas, SDR crop selection with f16 present, guarded single-queue RAW decoder ownership, honest HE★ fallback without overwriting saved Lossless, and **stock d3 pre-release times only** (Off / 0.3 / 0.5 / 1.0 s).
- **Continuous H+ hardening:** tagged setting `0x06001E36` (Standard `0`, custom `0x00100000+0..3`), legacy untagged values treated as Standard, recalled custom H+ blocked, interrupt-masked atomic pacing updates, temporary photo flicker suspension, dirty saved `RawAdBits=0` normalized to safe 14-bit effective depth (including Pixel Shift), and the 14-bit physical floor (~85.6 ms + Tv) documented.
- **Pixel Shift fixes:** guarded shutter-sound stop hooks at Pixel Shift set end/cancel/mode-off and one-shot re-arm, zero-shift lattice synthesis from real Zf NEF evidence with constant-nonzero-base refusal (`PSM_BAD_LATTICE`), repeated-merge refusal, merge-owned inactivity keep-alive, and capture-time feature deferral.
- **Settings and intervals:** new full-RAW DSID registration reaches the exact 26-key reset frame limit (16 bytes before saved LR); sub-second interval summary/persistence fixes; battery/focal/shutter-sound/localization behavior carried forward.

### Video and modules

- Retained the six-format movie catalogue (82 frame-size/frame-rate rows), N-RAW four quality tiers, 3:2 Open Gate and DX framing, four ProRes 422 grades, ProRes RAW Standard/HQ, five H.265 bitrate tiers, S-Log3/Log3G10 per-format Tone mode selection with Log High ISO NR, and panel/display-aspect anamorphic desqueeze.
- Separate Fenestra card modules (`zf-topscreen`, `zf-focus-spoof`, `zf-overheat`) remain outside the integrated firmware build; the integrated firmware includes the Fenestra `link81` runtime.

### Documentation and validation

- Rewrote the bilingual user guides, feature pages, known limits, build guide and feature overview for v0.3.0, including exact screen paths, persisted settings, evidence boundaries and physical test checklists.
- Fresh `03.01.00` and `03.01.01` source builds passed stock-trace replay, static/host A64 and Unicorn suites, and byte-exact package verification. Targeted feature verifiers and causal regression checks passed on the fresh full build.
- **No v0.3.0 build has been QEMU-booted or tested on a physical Nikon Zf.** QEMU screenshots and menu results in the guides are historical v0.2.0-lineage evidence; physical camera and external-editor validation remain open. See [Known limits](docs/known-limits.md).

## v0.2.0 · December 15, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

### Offline stock-only builder

- Added [merge.py](merge.py), an offline single-command builder (`python3 merge.py Z_f_0301.bin`) that needs only Python 3.9+ and Nikon's unmodified Zf C 3.01 update file—no separate keys, decrypted images or third-party packages.
- Defaults to target `03.01.01`, with `--version 03.01.00` available for cameras already running `03.01.01`. Both targets carry the same 22 feature groups (2,177 stock-relative records, 490,892 changed bytes before version strings and CRCs).
- Verifies input size and SHA-256, pinned index and feature hashes, non-overlapping extents, output SHA-256 and disk readback, and refuses to write into an existing directory.

### Video

- Rebuilt the six-format movie catalogue with 82 frame-size and frame-rate rows: N-RAW 12-bit (`.NEV`, 20 rows), ProRes RAW 12-bit (12 rows), ProRes 422 10-bit (12 rows), H.265 10-bit (15 rows), H.265 8-bit (15 rows) and H.264 8-bit (8 stock rows). R3D NE is excluded.
- Restored all four **N-RAW quality tiers** (`High★`, `Fine★`, `Normal`, `Basic`) with matching encoder budgets, remaining-time estimates and the 2.5 bpp buffer cap for 6K 3:2 High.
- Added **Anamorphic desqueeze** (`Off` plus seven ratios from `1.25×` to `2.00×`) immediately below **Video quality** in the Video recording menu, showing both current values side by side on adjacent rows.
- Updated **S-Log3** and **Log3G10** selection inside Nikon's per-format Tone mode page, added the adjacent Video menu profile badge, preserved stock N-Log badge IDs and kept stock High ISO NR unlocked for Log in H.265 10-bit and ProRes 422.
- Updated **ProRes RAW** sensor pairing and shared **ProRes 422 / ProRes RAW** sealed-drain stop logic, and verified all 12 ProRes RAW choices and DX `3840×2560` Open Gate cold restore in QEMU.
- Verified **H.265 bitrate tiers** at 100%, 80%, 60%, 40% and 20% of stock for both 8-bit and 10-bit H.265.

### Stills and shared controls

- Isolated **Pixel Shift shooting** from custom shutter sound, H+ timing/12-bit depth/flicker overrides and HSFC RAW buffers, and kept time-lapse handling separate. Kept in-camera **Pixel shift merge** to `.NEFX` on exFAT cards (with FAT32 fast-fail) and added inactivity keep-alive during active merges.
- Updated **C15/C30 speeds** (`15/30`, `15/25`, `15/20`, `20/30`, `20/25`, `25/30` fps), Recall shooting functions pairs, dedicated C25 artwork, shooting-screen quality badges matching Single, MakerNote TIFF+8 header placement and honest Lossless → HE★ fallback without overwriting your saved Lossless setting.
- Updated **Continuous H+ frame rate** (`Standard (14-bit)` vs 14–17 fps 12-bit) so RAM pacing words update directly and leaving H+ restores 14-bit depth and stock timing.
- Updated **Image area** artwork (APS-H, 4:3, 2.39:1, 65:24), Auto DX crop framing updates on toggle, **Battery info** footer and 100% edge clearance, **Focal length display**, **Custom shutter sound** (`SHUTTER.WAV`), **Sub-second intervals** (0.1–0.9 s), **29-language unlock** and **My Menu / Reset all settings** integration.

### Documentation and validation

- Rewrote all English and Simplified Chinese documentation from source and verification records, with fresh `zf-qemu` screenshots from the `03.01.01` build.
- Both build targets remain **experimental and unverified on a physical Nikon Zf**. See [Known limits](docs/known-limits.md).

## Earlier work

Earlier development history and the transition from standalone card modules to the integrated stock-relative build are preserved in git history (`9b45800` and earlier). Use [RELEASE-HASHES.txt](RELEASE-HASHES.txt) for v0.2.0 verification.
