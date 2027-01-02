<p align="right"><b>English</b> | <a href="modular-banks.zh-CN.md">简体中文</a></p>

# Mod banks and AF models

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

The **`zf-mods v0.5.8-beta3` (Beta Prerelease)** app groups **40 features into 9 banks**. One bank is required and eight are optional, giving **256 combinations** (`2^8`). The firmware source organizes the same features into 13 internal groups. Real-camera testing is pending. See [Menu positions](menu-positions.md) to find a setting on the camera.

## The 9 banks (40 features)

| Bank ID | Requirement & count | Features included |
| --- | :---: | --- |
| **`base-essentials`** | Required · 10 | `00-platform` ([Fenestra module manager](how-it-works.md#card-modules)), `01-language` (all 13 sales regions unlocked), `22-battery` (flash-blink stability & overlap hide), `29-focal-length` (`>=1000 mm` whole-mm safety), `19-pixel-shift` (per-group mark, I/O error reporting, 1 s idle standby release, power-off cancel), `26-shutter-sound` (clean CH/H+ restart, C15 nonblocking, timeout retention), `28-localization`, `30-menus`, `31-settings` (45 Reset All keys + per-menu Photo/Video/Custom resets), `32-runtime` (startup loading of the added code, no separate menu row) |
| **`photo-shooting`** | Optional · 5 | `16-image-area` (8 photo crops, Retain-Off standard FX NEF compatibility, in-camera RAW Processing/Trim/Overlay, 8-row `d8 Limit selectable image area`, DX-lens distortion solver, playback zoom fix, true-aspect PiP navigator), `17-burst` (6-SubIFD aligned NEF, stock lens/tail records, `MN 0x0045` crop rect, dual-card remaining shots), `18-hplus-fps` (14-bit Lossless RAW development on accelerated H+, Focus Shift exclusion), `27-sub1s-interval` (late-beat half-press AF fix), **`48-date-stamp`** (JPEG-only 7-segment film date stamp) |
| **`video-log`** | Optional · 10 | `10-video-core`, `11-nraw`, `12-open-gate`, `13-prores`, `14-video-quality`, `15-log`, `23-log-nr` (independent High ISO Log NR), `21-desqueeze` (HDMI exclude, EVF offset, corner brackets), `34-5k4`, **`46-vertical-video`** (Off plus five MOV rotation modes) |
| **`focus-lens`** | Optional · 5 | `38-noncpu-mf-assist` (aperture-aware PDAF dot tolerance), `40-focus-box-color` (`CSM a10`), **`47-spaf-subject-detection`** (`CSM a Focus` under `a8`), **`50-face-priority`** (`CSM a Focus` under `a8`), **`51-ai-af`** (`CSM a Focus` under `a3`) |
| **`controls-picctrl`** | Optional · 6 | `35-picctrl` (cross-mode Cloud protection, B&W validation, empty Custom heading fix), `36-delete-button` (secondary picker off-by-one fix, Playback fix, Movie Record fix), `37-auto-unlock` (PicCtrl button+dial, HLG i-Menu, `d6` fix), `39-hide-creative20` (heading hide + Load-settings clamp), **`45-clean-nef-grain`** (`Film grain options → Save grain in RAW`), **`49-imenu-page2`** (24-slot 2-page Photo/Video `i` menu) |
| **`shutter-shield`** | Optional · 1 | `42-shutter-shield` (Setup toggles above Battery info; Lens-change single-toggle cold-boot reopen, `S2` manual recovery fix, Phase-3 wake-bounce fix) |
| **`focus-spoof`** | Optional · 1 | `41-focus-spoof` (relocated from `CSM a12` to Setup Menu directly above Battery info + My Menu) |
| **`qwerty-keyboard`** | Optional · 1 | `43-qwerty-keyboard` |
| **`af-models`** | Optional · 1 | `33-afmodels` (7 NOR slots, 16 selectable variants) |

**Good to know**

- **Setup menu grouping:** the 6 custom toggles (`Focal length display`, `Focus assist for non-CPU lens`, `Z8 lens body ID`, `Photo live view 60 Hz`, `Power-off shutter shield`, `Close shutter on lens change`) appear together directly above **Battery info**. Only the rows belonging to installed banks are shown.
- **Delete or Fn set to Choose image area** reaches the added image areas (`HX`, `4:3`, `2.39:1`, `65:24`) when `photo-shooting` is installed.
- **Reset all settings** uses a table of **45 entries in total** (14 Nikon entries and 31 additional entries, including the dependent RAW bit depth). **Reset photo shooting menu**, **Reset video recording menu** and **Reset custom settings** reset the added settings belonging to installed banks in each menu. **Auto DX crop** resets only with the Photo shooting reset or Reset all settings, and **Hide Creative 1–20** only with Reset all settings.
- **My Menu:** all four categories (**Photo shooting**, **Video recording**, **Custom Settings** and **Setup**) accept the added features. These cannot be added by themselves: **Battery percentage** (add **Battery info**), **Save grain in RAW** (add **Film grain options**), **Hide Creative 1–20** (add **Manage Picture Control**) and **Shutter sound source** (add **Camera sounds**). **Fenestra** cannot be added. If you later change which banks are installed, check **My Menu** and re-add any row whose bank changed.
- **Removing and re-adding a bank:** saved settings remain in camera memory; when a bank is installed again, its prior values return.
- **Registered face models:** `50-face-priority` (inside `focus-lens`) runs its general face-priority modes without extra card files; its **Registered face** mode needs `ARCINT8.BIN` on the card (`L5NET.BIN` is optional). See [Face priority AF](features/face-priority.md).

### Opt-in Wi-Fi region (`44-wifi-region`)

`44-wifi-region` is **not** one of the 9 banks. It has its own switch below the bank list, defaults to **Off**, and is **not** turned on by **All banks**. Read [Wi-Fi region](features/wifi-region.md) before enabling it.

## AF models (`33-afmodels`)

Nikon's firmware holds 7 subject-detection model slots in NOR. In step 2 of the app you can keep Nikon's original or pick from **16 selectable variants** across the 7 slots:

| Slot | Subject | Recommended | Other variants | Source |
| :---: | --- | --- | --- | --- |
| 1 | People | Optimized | Stock | [YCX81](https://github.com/YCX81/expeed7-models) |
| 2 | Animal | Optimized | Stock | [YCX81](https://github.com/YCX81/expeed7-models) |
| 3 | Bird | E7.5-preview | V4, V3 CAL, V3, V2, Stock | [NNIIYYYX](https://github.com/NNIIYYYX/e7.5-preview) (E7.5), [YCX81](https://github.com/YCX81/expeed7-models) |
| 4 | Vehicle | Optimized | CAL, Stock | [YCX81](https://github.com/YCX81/expeed7-models) |
| 5 | Airplane | Optimized | Stock | [YCX81](https://github.com/YCX81/expeed7-models) |
| 6 | Auto · animals | V2 | V1, CAL, Stock | [YCX81](https://github.com/YCX81/expeed7-models) |
| 7 | Auto · vehicles and airplanes | V2 | V1, CAL, Stock | [YCX81](https://github.com/YCX81/expeed7-models) |

*(Variants listed above count all 16 non-stock selectable models plus Nikon's stock baseline per slot.)* Not sure? Keep the recommended ones. There is no switch in the camera: to change a model, install again. See [Better subject detection](features/subject-models.md).

## Which method allows which choice

| | USB in the app | SD card in the app | [`scripts/merge.py`](building.md) |
| --- | :---: | :---: | :---: |
| Choose banks (256 combinations) | ✅ | ✅ | All 40 features |
| Choose AF models (7 slots / 16 variants) | ✅ | ✅ | Recommended |
| Opt-in `44-wifi-region` | ✅ | ✅ | – |

<details>
<summary><b>Command line options</b></summary>

`scripts/sapp/zf_sapp_usb.py` takes the bank IDs from the table above:

- `--banks all`, `--banks minimum`, or a comma-separated list such as `--banks video-log,focus-lens,controls-picctrl`
- `--af slot=variant` for a single AF model slot

</details>
