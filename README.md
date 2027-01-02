<p align="right"><b>English</b> | <a href="README.zh-CN.md">简体中文</a></p>

<p align="center"><img src="docs/images/banner.svg" width="900" alt="zf-mods: more video, photo and focus options for the Nikon Zf, inside its own menus"></p>

<div align="center">

![For firmware C 3.01](https://img.shields.io/badge/for_Nikon_Zf-C_3.01-111111?style=flat-square)
![Version v0.5.8-beta3](https://img.shields.io/badge/version-v0.5.8--beta3_(Beta_Prerelease)-4E5F8A?style=flat-square)
![40 features · 9 banks](https://img.shields.io/badge/features-40_in_9_banks_(256_combos)-454A6B?style=flat-square)
![High risk](https://img.shields.io/badge/HIGH_RISK-at_your_own_risk-C61E1E?style=flat-square)
[![AI-generated code](https://img.shields.io/badge/100%25_AI--GENERATED-might_contain_errors-C61E1E?style=flat-square)](#read-before-you-start)

**[Download](https://github.com/QHXWL/zf-mods/releases/latest)** &nbsp;·&nbsp; **[Install](docs/install-and-flash.md)** &nbsp;·&nbsp; **[Recovery](docs/recovery.md)** &nbsp;·&nbsp; **[All features](docs/features-and-menus.md)** &nbsp;·&nbsp; **[Known limits](docs/known-limits.md)** &nbsp;·&nbsp; **[Menu positions](docs/menu-positions.md)**

</div>

<br>

<p align="center"><img src="docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

## Read before you start

> [!CAUTION]
> **The red box is the short version. This is what it means for you.** If you do not agree, stop now.

- **Warranty and data:** the mod can void your warranty and erase your data. Everything is provided "as is", without any warranty. The project is not affiliated with Nikon.
- **Where AI errors can be:** anywhere. AI wrote the camera mods, the build scripts, the Mac and Windows apps, the scripts for USB, the tests and these guides. The camera firmware has no public documentation, so AI can have misunderstood it. Some errors may only show on another camera, lens, card or computer, or after a long time.
- **What the tests show:** they ran on simulated cameras and on the owner's Zf only. They do not prove that a mod is safe. Do not assume that a person or an expert has checked every line.
- **What you must do yourself:** understand how the mod works before you use it. Read the guide for your step, and ask AI agents if something is unclear, but their answers can be wrong, too. No instructions are completely foolproof. If you cannot judge the risk, do not install the mod.
- **If something goes wrong:** you repair your camera yourself, even if you followed every step, or if the app, a guide or a mod caused it. The [recovery guide](docs/recovery.md) is all there is, and it might not work for you. Make a backup first and keep a copy in a second place.
- **Issues:** you can open one. Name the file or page and the version, and describe the error. Calls for help with a bricked camera, and damage that is your own fault, will be removed. Never post backup files, keys, names or serial numbers.
- **Your own files:** to build a firmware file, you need your own Nikon file and your own keys. Do not ask for them.
- **Code from other projects** is listed in [Credits](docs/credits.md) and has its own terms.

<br>

## What you get in v0.5.8-beta3 (Beta Prerelease)

**40 integrated features plus optional Wi-Fi region selection.** Added menu text supports English (EN), Simplified Chinese (zh-CN) and Traditional Chinese (zh-TW). [Menu positions](docs/menu-positions.md) lists the choices and defaults by tab.

### Phase 2 autofocus changes from [YCX81/z8-extended](https://github.com/YCX81/z8-extended)

**[Face priority AF](docs/features/face-priority.md) · `50-face-priority`** is under **Custom Settings → a Focus**, below `a8` and Single-point AF detection. The 11-row `PT[0x621]` menu has 53 strings in all three languages. Counting from zero, row 9 is **Match sensitivity / 识别灵敏度 / 識別靈敏度** (Standard, Loose, Strict). Row 10 is **Auto learn / 自动更新 / 自動更新** (default OFF).

- **Registered face** uses a P0 pure-face Re-ID state machine (FSM). It smooths scores over 1–3 frames, pauses on ambiguous crossings and requires two probes to confirm a swap. A shadow track predicts the face position through up to 32 frames of occlusion. The tracker quarantines bystanders, rejects sudden jumps and recycled generation IDs, and gives the cropper priority targets to check again.
- **Registration** aims for a five-frame burst of one isolated face, at least 20×20 pixels, with sharpness ≥90 and a stable center. The landmark model checks frontal and side geometry. Medoid filtering rejects outliers and requires at least three consistent samples. Localized prompts explain failures such as **Blurry** or **Hold still**.
- **FPG3** stores 8 people × 4 poses (Front, Left, Right, Extra) in 4 KiB. It migrates FPG2, FPG1 and Z5VG galleries. The atomic save sequence verifies `GALLERY.BAK` → `GALLERY.BIN`, then attempts a `VIP_GAL.BIN` mirror.
- **Safe Auto Learn** keeps the pose-0 frontal anchor immutable. An update needs similarity ≥0.65 to that anchor and a margin ≥0.13 over every other VIP. The cooldown is 1,800 frames (about 30 s at 60 Hz).

**[AI AF tuning](docs/features/ai-af.md) · `51-ai-af`** is directly below `a3` in **a Focus**. The `depth_style` / `motion_style` confirmation matrix uses neither flag for Standard, depth for Locked-on, motion for Responsive and both for Balanced.

Hook B1 rescues occluded parts (`b1_rescue_occluded_prec_roi`), stabilizes the sub-box aperture (`b1_stabilize_subbox_aperture`) and refines the PDAF silhouette without lag (`b1_pdaf_zero_lag_refine`) using an alpha-beta depth filter (`b1_pdaf_ab_step`). Parent velocity and recoil checks constrain motion lead. The PDAF analyzer guards against overlapping subjects and background contamination. KLT tracking stays alive only with PDAF confirmation on this path. CVT1 preserves Bird-only ROM slots 30–35 even when subject detection is set to Auto.

### Find a feature on the camera

Photo, Video, Custom and Setup refer to the Photo Shooting, Video Recording, Custom Settings and Setup menus. Only installed features appear.

| Feature and guide | Camera tab and position |
| --- | --- |
| [`16-image-area`](docs/features/crop.md) | Photo → Image area → Choose image area (8 formats), Auto DX crop (also Video), Retain full RAW in crop. Custom `d8` limits the list. |
| [`18-hplus-fps`](docs/features/hplus-fps.md) | Photo → H+ fps, immediately after RAW recording |
| [`17-burst`](docs/features/burst.md) | Photo → C15/C30 speeds, below H+ fps. Set RAW in Image quality. Custom `d3` for pre-release, `f2` for [Recall shooting functions](docs/features/recall-shooting.md). |
| [`48-date-stamp`](docs/features/date-stamp.md) | Photo → Date stamp, immediately below C15/C30 speeds (JPEG) |
| [`45-clean-nef-grain`](docs/features/clean-nef-grain.md) | Photo → Film grain options → Save grain in RAW (fourth row) |
| [`27-sub1s-interval`](docs/features/interval.md) | Photo → Interval timer shooting → Interval → seconds (0.1–0.9 s) |
| [`19-pixel-shift`](docs/features/pixelshift.md) | Photo → Pixel shift merge, immediately below Pixel shift shooting |
| [`35-picctrl`](docs/features/cloud-slots.md) | Photo or Video → Manage Picture Control → Save/edit → Save as, Rename, Delete or Load/save → Copy to card. Cloud slots follow C-9. |
| [`39-hide-creative20`](docs/features/hide-creative20.md) | Photo or Video → Manage Picture Control → Hide Creative 1-20 (fifth, after Load/save) |
| [`37-auto-unlock`](docs/features/auto-unlock.md) | AUTO unlocks Photo and Video → Set Picture Control, Video → HLG quality, the `i` menu controls and Custom `d6` Shutter type. |
| [`10-video-core`](docs/features/nraw.md) | Video → Video file type and Frame size/frame rate (shared format controls) |
| [`11-nraw`](docs/features/nraw.md) | Video → Video file type → N-RAW 12-bit (NEV), before ProRes RAW |
| [`13-prores`](docs/features/prores.md) | Video → Video file type → [ProRes RAW 12-bit](docs/features/prores-raw.md) or ProRes 422 10-bit (MOV), before H.265 |
| [`12-open-gate`](docs/features/opengate-dx.md) | Video → Frame size/frame rate → `[FX 3:2]` / `[DX 3:2]` (open gate) |
| [`34-5k4`](docs/features/video-5k4.md) | Video → Frame size/frame rate → `[FX] 5376×3024` and `[FX 3:2] 4800×3200` after 3840×2560 |
| [`14-video-quality`](docs/features/h265-quality.md) | Video → Video quality or Video bitrate (H.265), immediately below Frame size/frame rate |
| [`21-desqueeze`](docs/features/anamorphic.md) | Video → Anamorphic desqueeze, below the quality/bitrate row |
| [`46-vertical-video`](docs/features/vertical-video.md) | Video → Vertical video rotation, between Anamorphic desqueeze and Image area |
| [`15-log`](docs/features/log.md) | Video → Video file type → press right → Tone mode → S-Log3 / Log3G10 after N-Log. Custom `g11` View assist. |
| [`23-log-nr`](docs/features/log.md) | Video → High ISO NR in Log (H.265 10-bit and ProRes 422) |
| [`51-ai-af`](docs/features/ai-af.md) | Custom → a Focus → AI AF tuning, directly below `a3` Focus tracking with lock-on |
| [`47-spaf-subject-detection`](docs/features/spaf-subject-detection.md) | Custom → a Focus → Single-point AF detection, directly below `a8` Limit AF-area mode selection |
| [`50-face-priority`](docs/features/face-priority.md) | Custom → a Focus → Face priority AF, below Single-point AF detection between `a8` and `a9` |
| [`40-focus-box-color`](docs/features/focus-box-color.md) | Custom → a Focus → `a10` Focus point display → Focus point color (sixth row) |
| [`49-imenu-page2`](docs/features/imenu-page2.md) | Custom → `f1` (Photo) / `g1` (Video) → Customize `i` menu. Press Up at the top or Down at the bottom for page 2/2. |
| [`36-delete-button`](docs/features/delete-button.md) | Custom → `f2` Custom controls (shooting) / `g2` Custom controls → Delete button (last) |
| [`00-platform`](docs/how-it-works.md) | Setup → Fenestra → Modules (manager) and Setup → WonderLantern (module settings), at the top |
| [`01-language`](docs/features/localization.md) | Setup → Language. All 29 languages available across 13 regions. |
| [`26-shutter-sound`](docs/features/shutter-sound.md) | Setup → Camera sounds → Shutter sound source (sixth row) |
| [`29-focal-length`](docs/features/focal-length.md) | Setup → Focal length display (1st of six switches above Battery info) |
| [`38-noncpu-mf-assist`](docs/features/noncpu-mf-assist.md) | Setup → Focus assist for non-CPU lens (2nd in the group above Battery info) |
| [`41-focus-spoof`](docs/features/focus-spoof.md) | Setup → Z8 lens body ID and Photo live view 60 Hz (3rd and 4th in the group above Battery info) |
| [`42-shutter-shield`](docs/features/shutter-shield.md) | Setup → Power-off shutter shield and Close shutter on lens change (5th and 6th, just above Battery info) |
| [`22-battery`](docs/features/battery.md) | Setup → Battery info → Battery percentage |
| [`28-localization`](docs/features/localization.md) | Automatic labels and status text follow Setup → Language. |
| [`30-menus`](docs/menu-positions.md) | My Menu → Add items → Photo, Video, Custom Settings or Setup |
| [`31-settings`](docs/how-it-works.md) | Setup → Reset all settings, plus the reset commands in Photo, Video and Custom Settings |
| [`32-runtime`](docs/how-it-works.md) | Automatic startup and wake restoration. No camera control. |
| [`33-afmodels`](docs/features/subject-models.md) | App → AF Models (7 slots, 16 variants). Photo or Video → AF/MF subject detection options selects the subject. |
| [`43-qwerty-keyboard`](docs/features/qwerty-keyboard.md) | Automatic during text entry, except file names and IP addresses. No switch. |
| [`44-wifi-region`](docs/features/wifi-region.md) | Optional, outside the 40. App → Select Mods → Wi-Fi region. Off by default, no camera entry. |

**[See every feature, menu location and test status →](docs/features-and-menus.md)**

<br>

<table>
  <tr>
    <td width="50%"><img src="docs/images/menu-file-types.png" alt="Video file type menu with N-RAW, ProRes RAW, ProRes 422, H.265 and H.264"><br><sub>N-RAW, ProRes RAW and ProRes 422 beside Nikon's formats</sub></td>
    <td width="50%"><img src="docs/images/menu-new-sizes.png" alt="H.265 frame sizes 3840x2560, 5376x3024 and 4800x3200"><br><sub>5.4K and open gate sizes for H.265</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/menu-crops.png" alt="Image areas FX, HX, DX, 4:3, 1:1 and 16:9"><br><sub>New image areas with their own badges</sub></td>
    <td width="50%"><img src="docs/images/menu-tone-mode.png" alt="Tone modes SDR, HLG, N-Log, S-Log3 and Log3G10"><br><sub>S-Log3 and Log3G10 beside N-Log</sub></td>
  </tr>
</table>

> [!IMPORTANT]
> **The new video formats need a fast card.** Check [Card speed](docs/known-limits.md#card-speed) before you record.

### What was tested?

🟢 &nbsp;tested, or partly tested, on the owner's Zf (v0.5.5 or earlier)<br>
🟡 &nbsp;checked with static, host ASan/UBSan, Unicorn and/or `zf-qemu` simulation only, **not** yet on a camera<br>
📦 &nbsp;optional module that you copy to the memory card

Camera tests on the owner’s Zf cover v0.5.5 and earlier. **Physical testing of v0.5.8-beta3 is pending.**

The [feature list](docs/features-and-menus.md) shows the status for each feature. Each feature page explains what is still pending hardware confirmation.

<br>

## Get started

<table>
  <tr>
    <td width="33%" valign="top"><h3>1 · Prepare</h3>A Zf with Nikon's <b>C 3.01</b>, fully working, with a full battery. Read the <a href="docs/install-and-flash.md">install guide</a> and the <a href="docs/recovery.md">recovery guide</a> first.</td>
    <td width="33%" valign="top"><h3>2 · Back up</h3>The app reads the whole camera twice and compares every byte. Writing stays locked until both are identical.</td>
    <td width="33%" valign="top"><h3>3 · Write</h3>The app checks first, asks twice, writes only what changed, and reads the camera again at the end.</td>
  </tr>
</table>

<p align="center"><a href="docs/install-and-flash.md"><img src="docs/images/guide/10-verified.png" width="760" alt="The app after a verified backup, with an arrow at the button Next, Build / Flash"></a></p>

<div align="center">

**[Download for Mac or Windows](https://github.com/QHXWL/zf-mods/releases/latest)** &nbsp;·&nbsp; **[Open the install guide](docs/install-and-flash.md)**

<sub>Mac with Apple silicon: the file ending in <code>macOS-arm64.zip</code>. Windows 10 or 11, 64-bit: <code>Windows-x64.zip</code>.</sub>

</div>

This project contains **no Nikon firmware and no keys**. Installing over USB needs no key.

<br>

## Guides

| I want to … | Guide |
| --- | --- |
| install the mods | **[Install, step by step with pictures](docs/install-and-flash.md)** |
| know what the app needs and saves | **[Mac app](docs/macos-app.md)** · **[Windows app](docs/windows-app.md)** |
| bring back a camera that does not start, or return to Nikon's firmware | **[Recovery](docs/recovery.md)** |
| find an option, a video size or a photo size | **[Features and menus](docs/features-and-menus.md)** |
| see what does not work, what is untested and known limits | **[Known limits](docs/known-limits.md)** |
| choose what goes into my firmware | [Mod banks and AF models](docs/modular-banks.md) |
| understand saving, playback, resets and card modules | [How it works](docs/how-it-works.md) |
| build the update file myself | [Building](docs/building.md) |
| see everything | [All documents](docs/README.md) · [Changelog](CHANGELOG.md) |

<br>

## Thanks to

This project builds on the work of others. See [Credits](docs/credits.md) and [NOTICE.md](NOTICE.md) for details and licences.

| Project | Used for |
| --- | --- |
| [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra) | Runtime and card modules |
| [AnyZcam/ZFlashKit](https://github.com/AnyZcam/ZFlashKit), [ZFlashCore](https://github.com/AnyZcam/ZFlashCore), [ZFlashCli](https://github.com/AnyZcam/ZFlashCli) | **Parent project of the USB part:** SAPP, backup and writing over USB. Its app can also [write a backup back](docs/recovery.md#recover-with-zflashkit) |
| [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) | Simulation |
| [RdWing/z63patch](https://github.com/RdWing/z63patch), [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch) | Video and Log research |
| [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview), [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) | Subject detection data |
| [BCLWC/Z502-Patch](https://github.com/BCLWC/Z502-Patch) | Face priority AF reference |
| [YCX81/z8-extended](https://github.com/YCX81/z8-extended) | Single-point AF detection, Face priority AF and AI AF tuning |

<details>
<summary><b>Folders in this project</b></summary>
<br>

| Folder | Contents |
| --- | --- |
| [`app/`](app/README.md) | The desktop app |
| [`docs/`](docs/README.md) | All guides and feature pages |
| [`scripts/`](scripts/README.md) | Command-line tools for building and USB |
| [`modules/`](modules/README.md) | Two optional card modules |

</details>

---

<p align="center"><sub>By <b>QHXWL</b>, under <a href="LICENSE">CC BY-NC-SA 4.0</a> with a <a href="EXCEPTIONS.md">permission for commercial photography</a>.<br>The default Bird model (E7.5-preview) has its own licence: <a href="NOTICE.md">NOTICE</a> says commercial use is not permitted. Another Bird model can be chosen in the app.<br>Not affiliated with or endorsed by Nikon, AnyZcam, WonderLantern, Sony, RED, Apple or Adobe.</sub></p>
