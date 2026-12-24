<p align="right"><b>English</b> | <a href="crop.zh-CN.md">简体中文</a></p>

# Image areas and Auto DX crop

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 Files shot on the owner's Zf (build 03.01.02) check out: RAW, JPEG, HEIF, previews and lens correction data for the new areas. A lock-up after a shot in 2.39:1, 4:3 and 65:24 was traced and corrected. It has not come back in hundreds of shots in those areas on 03.01.02, in RAW, RAW+JPEG, HEIF and bursts. The renamed Retain full RAW in crop row, the 4:3 size rows and the per-language area names still need a camera test (🟡).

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
| **65:24 (36×13) (new)** | 65:24 | 6064 × 2240 | 6048 × 2232 (L), 4528 × 1672 (M), 3024 × 1104 (S) |

Auto DX crop, a separate setting, has its own page: [Auto DX crop](auto-dx-crop.md).

## How you use it

<p align="center"><img src="../images/menu-crops.png" width="420" alt="The list of image areas: FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1 and 65:24, each with its badge"> <img src="../images/menu-crops-2.png" width="420" alt="The list of image areas: FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1 and 65:24, each with its badge"></p>

<p align="center"><sub>Choose image area, with the badge of every area. Emulator screenshot of the current firmware.</sub></p>

<p align="center"><img src="../images/menu-image-area.png" width="420" alt="The Image area page with Choose image area, DX crop alert, Auto DX crop and Retain full RAW in crop"></p>

<p align="center"><sub>The Image area page. Emulator screenshot of the current firmware.</sub></p>

Choose an area under **Photo shooting menu → Image area → Choose image area**. The same eight choices appear in the photo *i* menu and the Fn / Quick Action picker when image area is assigned there.

## Design notes

<details>
<summary><b>Show the technical details</b></summary>

The new areas update the RAW and JPEG sizing, the Live View and EVF framing (for example, EVF 1136 × 852 for 4:3, 1280 × 852 for HX, 1280 × 536 for 2.39:1, and 1280 × 472 for 65:24), playback, and thumbnail sizes — 65:24 thumbnails are raised to 352 × 130 so they stay above the minimum height. The four new areas also have 12 dedicated icons across the menus, Live View, and playback.

**4:3 is photo-only.** In Movie mode, the camera falls back cleanly to Nikon's stock Movie DX area.

**4:3 image sizes.** 4:3 uses the FX L, M and S size rows, like 1:1 and 16:9, even when **Enable DX image sizes** is on. DX keeps Nikon's own rule. Not yet tested on a camera.

**Area names.** The names HX, 4:3, 2.39:1 and 65:24 follow Nikon's spacing in each language, and HX is written in capitals like FX and DX. Not yet tested on a camera.

**4:3 autofocus (slot 5).** Photo 4:3 now uses private full-height AF grids, leaving Nikon's stock AF tables and Movie-DX slot 5 untouched:

- `AF_SINGLE_0`: all nine sets have a private 4:3 record. Set 0 (single-point) is calibrated at 33 × 23 cells (846..5202 × 367..3665); sets 2/3/4/7 keep 19 × 13, 19 × 13, 17 × 11 and 19 × 13; shared sets 1/5/6 are trimmed from the FX records to full-height 19 × 13, 17 × 11 and 13 × 9 across x 528..5520 (set 5's exact symmetric trim is 529..5520, matching Nikon's trimming of the stock 1:1 column); set 8 mirrors set 7 at 19 × 13 because its stock 16:9 row is Nikon's set-7 cut to 3400.
- `AF_MULTI_0` (primary 77-set custom wide-area bank): 70 of 77 sets have a private 4:3 record with maximum 19 × 13; the trim rule reproduces the native stock 1:1 column 77/77 exactly before it is applied to 4:3.
- `LIT_AF_MAP[slot 5]` and `AF_GUI_MAP_RW[slot 5]` stay `5` for Movie-DX and resolve to class `0` only in Photo mode at all three real readers. Class `0` is the same full-height class used for APS-H, and maps to `AF_GUI_IDX` 0. Nikon has no stock 4:3 AF GUI class/template, so GUI point masks still use the stock full-frame class-0 pattern.
- The alternate AF tables retain the Movie DX rows for slot 5. The AF reader uses the effective electronic VR value. When the mode rule resolves Photo, it clears that value even if the saved preference is On.

**Cross-mode playback.** Photo 4:3 and Movie DX share slot 5. Six playback readers select class 3 when the stored crop height exceeds 3000 and class 1 otherwise. This field can differ from the output height of a Small JPEG. Preview sizing also uses stored dimensions and aspect information. Live device properties such as PTP dimensions follow a separate path. In a RAW pair, a lookup can prefer the JPEG or HEIF companion.

**Crop metadata.** With Retain enabled, the NEF records the full sensor in MakerNote `0x001B` (CropHiSpeed code `11`) and the selected crop in `0x0045` (CropArea). For example, a retained 65:24 NEF uses `(11,6064,4040,6064,4040,0,0)` and `(8,904,6048,2232)`. In the same host test, JPEG and HEIF used crop code `13` and kept the input FX rectangle `(8,4,6048,4032)` in `0x0045`.

**Retain full RAW in crop.** The Photo shooting menu places this switch below Auto DX crop in **Image area**. It defaults to On (`0x06001E7A`, 0 for On and 1 for Off). For eligible RAW and RAW+JPEG/HEIF shots, the capture snapshot stores FX while framing stays cropped. The firmware saves the selected area in two lookup tables with 480 and 140 entries. The XMP writer can include Adobe `crs:` crop bounds and `zfraw:SelectedArea` / `zfraw:CropRect` when space permits. The separate HEIF XMP reader uses Nikon’s original parser. Companion images and previews remain cropped. JPEG/HEIF-only shots, FX, Movie, high-speed frame capture and Pixel Shift are excluded from the normal Retain path.

**Implementation details for build 03.01.02**

- The alternate AF tables at `0x0A02B6C24C` and `0x0A02B716F4` still have the stock slot-5 rows. Check the effective electronic VR state when tracing dispatch.
- The six playback class calls are `0x407DC260`, `0x407DCB00`, `0x407DDB40`, `0x407E8A94`, `0x407EC60C` and `0x407EEA78`. The preview path runs through `0x407E38E8`–`0x407E3B48`. PTP reads the live area at `0x407F6D74` through `0x40827040`.
- The Photo-only switch was called **Retain full RAW image when cropped** before v0.4.0. Reset all settings restores On. The normal shot hook at `0x40E8E648` stores FX at `M+0x26C` for eligible `ft < 2` shots and leaves the selected area setting `0x00001F24` intact. The tables at `0xA04D82400` and `0xA04D83380` use the low 32 bits of the shot pointer. The replacement index wraps at 620. The Adobe crop coordinates use the 6048 × 4032 active area.

**C15/C30 crop selection.** C15 and C30 offer only the FX and DX image areas. The Image area menu, the i menu and the Fn bar grey out the other areas, and the Retain full RAW in crop row is greyed too. A crop that was set before falls back to FX, and comes back when you leave C15/C30. In C15/C30, DX frames carry the DX crop as an instruction in the RAW, like Retain on. The grey rows in the i menu and Fn bar are not yet tested on a camera.

</details>

## Tested so far

On the owner's Zf: files in the new areas, with the right size, previews and lens data.

Computer tests checked:

- The file sizes for all 8 areas, and their menu, Live View, and playback icons.
- 87 framing checks covering the areas, their display scaling, and their on-screen guides.
- All 8 Auto DX crop switches, including turning the setting back from Off to On.
- The 12-byte `PTR_WINDOW` row and its zero third word, readout-mode-8 LCD sizes, isotropic K0/K1 scale words with centered offsets, and the Auto DX `0x2D7` redraw-only guard.
- Every slot-5 AF grid: all 9 private single-set 4:3 records, all 77 private multi-set 4:3 records (70 populated, max 19 × 13), and simulated photo-vs-movie dispatch through the patched single/multi gates and the three AF class readers.
- Retain menu behavior, reset registration, per-shot area lookup, XMP copy and fallback when space is tight.
- NEF and companion MakerNote writers, selected crop codes and XMP parsing with synthetic records.
- The six slot-5 playback readers on both sides of the 3000 threshold, plus preview sizes with the switch in both positions.

On a camera (build 03.01.02), checked from the files:

- With Retain on, the RAW is 6064 × 4040 and carries the crop in its tags and XMP. JPEG and HEIF are cropped, and so are their previews.
- With Retain off, the RAW has the size of the crop.
- The vignette data for 2.39:1, 4:3 and 65:24 matches the exact circle for each crop.
- In C15 and C30, every frame is FX or DX.

## Still unknown

- Movie-mode behaviour of HX, 2.39:1, and 65:24 is unverified; the alternate “fine” AF banks for Photo 4:3 remain stock and unverified.
- Real LCD and EVF framing, playback rendering, thumbnails, AF coverage/corner brackets/point illumination, and EXIF tags still need a physical Zf.
- Compare 4:3 stills and Movie DX clips with the switch in both positions, including a standalone NEF and a RAW pair after a power cycle.
- Editors can interpret the stored crop and XMP differently. Check the initial view and the available area after resetting the crop in NX Studio, Lightroom/ACR, Capture One, LibRaw, darktable and Apple CIRAWFilter.
- DX-lens corner corrections and sustained burst write times still need camera tests.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
