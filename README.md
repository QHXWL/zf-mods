<p align="right"><b>English</b> | <a href="README.zh-CN.md">简体中文</a></p>

<p align="center"><img src="docs/images/banner.svg" width="900" alt="zf-mods: more video, photo and focus options for the Nikon Zf, inside its own menus"></p>

<div align="center">

![For firmware C 3.01](https://img.shields.io/badge/for_Nikon_Zf-C_3.01-111111?style=flat-square)
![Version v0.5.8-beta2](https://img.shields.io/badge/version-v0.5.8--beta2_(Beta)-4E5F8A?style=flat-square)
![40 features · 9 banks](https://img.shields.io/badge/features-40_in_9_banks_(256_combos)-454A6B?style=flat-square)
![High risk](https://img.shields.io/badge/HIGH_RISK-at_your_own_risk-C61E1E?style=flat-square)
[![AI-generated code](https://img.shields.io/badge/100%25_AI--GENERATED-might_contain_errors-C61E1E?style=flat-square)](#read-before-you-start)

**[Download](https://github.com/QHXWL/zf-mods/releases/latest)** &nbsp;·&nbsp; **[Install](docs/install-and-flash.md)** &nbsp;·&nbsp; **[Recovery](docs/recovery.md)** &nbsp;·&nbsp; **[All features](docs/features-and-menus.md)** &nbsp;·&nbsp; **[Known limits](docs/known-limits.md)**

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

## What you get in v0.5.8-beta2 (Beta)

**40 integrated features across 9 cohesive banks (256 zero-conflict combinations)**, plus 7-slot AF models (16 selectable variants) and opt-in Wi-Fi region selection. The new options sit inside the Zf's normal menus and stay after power-off. You choose which banks go into your camera.

> [!NOTE]
> **Key fixes in `v0.5.8-beta2` (318/318 automated checks + live `zf-qemu` verified):**
> - **Menu click freeze / ~10 s watchdog reboot fixed (`48-date-stamp`, `50-face-priority`, `51-ai-af`):** fixed modal menu action (`0x00901005 → 0x0010100D`, `0x00040004`) that caused a `libpng` Data Abort, verified live in `zf-qemu`.
> - **Pre-Capture RAW-only playback zoom fixed (`17-burst`):** publishes playback metadata (`0x406c09bc`) and restores active-plane dimensions & `thumb_bytes`.
> - **Single-point AF subject detection fixed (`47-spaf-subject-detection`):** fixed `AF_CFG+0x14 == 0 && +0xC0 == 0` enum check, added immediate `0x40E8A8A8` Arbitrator refresh on menu toggle, and fixed dual-box `0x0A0337418C` sync.
> - **Clean NEF (`45`), Date stamp (`48`), Face priority (`50`), AI AF (`51`):** fixed unhooked NEF `0x006B` path (`45`); fixed row-7 touch guard & BT.601 palettes (`48`); fixed 6-block residual ReLU, `sh>0`, `SS+0x159C=0` coexistence, Wide-S enable, `1.20×` ROI & `0-diff` parity vs upstream `YCX81/z8-extended` (`50`); fixed `0..9` AF-area enum, Sports & Vehicle presets, B1→L4 slot-switch sync & zero-depth lead guard (`51`).

| | |
| --- | --- |
| 🎬 **Video** | [N-RAW 12-bit up to 6K](docs/features/nraw.md) · [5.4K video](docs/features/video-5k4.md) · [3:2 open gate](docs/features/opengate-dx.md) · [4.8K open gate](docs/features/video-5k4.md) · [ProRes 422 10-bit](docs/features/prores.md) · [ProRes RAW 12-bit](docs/features/prores-raw.md) · [S-Log3 and Log3G10](docs/features/log.md) · [High ISO NR in Log](docs/features/log.md) · [H.265 bitrate](docs/features/h265-quality.md) · [Anamorphic desqueeze](docs/features/anamorphic.md) · **[Vertical video (NEW)](docs/features/vertical-video.md)** |
| 📷 **Photo** | [Image areas HX, 4:3, 2.39:1, 65:24](docs/features/crop.md) · [RAW in C15 and C30](docs/features/burst.md) · [Faster H+](docs/features/hplus-fps.md) · [Pixel Shift merge](docs/features/pixelshift.md) · [Auto DX crop](docs/features/auto-dx-crop.md) · [Short intervals](docs/features/interval.md) · [Recall shooting functions](docs/features/recall-shooting.md) · **[Date stamp (NEW)](docs/features/date-stamp.md)** |
| 🎯 **Focus** | [Better subject detection](docs/features/subject-models.md) · [Manual lens assist](docs/features/noncpu-mf-assist.md) · [Focus point color](docs/features/focus-box-color.md) · [60 Hz live view and Z8 lens ID](docs/features/focus-spoof.md) · **[Single-point AF detection (NEW)](docs/features/spaf-subject-detection.md)** · **[Face priority AF (NEW)](docs/features/face-priority.md)** · **[AI AF tuning (NEW)](docs/features/ai-af.md)** |
| 🎛 **Controls** | [Shutter Shield](docs/features/shutter-shield.md) · [QWERTY keyboard](docs/features/qwerty-keyboard.md) · [Delete button](docs/features/delete-button.md) · [Cloud Picture Controls](docs/features/cloud-slots.md) · [Hide Creative 1–20](docs/features/hide-creative20.md) · [More control in AUTO](docs/features/auto-unlock.md) · **[Save grain in RAW (NEW)](docs/features/clean-nef-grain.md)** · **[2-page `i` menu (NEW)](docs/features/imenu-page2.md)** |
| 🔋 **Display, sound and region** | [Battery percentage](docs/features/battery.md) · [Focal length](docs/features/focal-length.md) · [Shutter sound](docs/features/shutter-sound.md) · [29 languages (all 13 sales regions)](docs/features/localization.md) · [Wi-Fi region (opt-in)](docs/features/wifi-region.md) |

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

Earlier camera tests on the owner's Zf ran with v0.5.5 or earlier. **`v0.5.8-beta2` — including all 7 new features and the v0.5.7/v0.5.8/v0.5.8-beta2 fixes — has passed static, host ASan/UBSan, Unicorn and `zf-qemu` verification, and has not run on a physical camera yet.**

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
| [YCX81/z8-extended](https://github.com/YCX81/z8-extended) | Single-point AF subject detection and AI AF tuning reference |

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
