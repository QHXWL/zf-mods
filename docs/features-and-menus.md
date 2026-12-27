<p align="right"><b>English</b> | <a href="features-and-menus.zh-CN.md">简体中文</a></p>

# Features and menus

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; **Features** &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

Almost all options are in the Zf's normal menus. You choose the Wi-Fi region and the detection data in the app, and only a new installation changes them. The menu options stay after power-off and go back to their defaults with **Setup menu → Reset all settings**. The resets of the photo, video and custom settings menus also cover the options added there.

🟢 tested or partly tested on the owner's Zf &nbsp;·&nbsp; 🟡 checked in simulation only &nbsp;·&nbsp; 📦 optional card module

The tests on the owner's Zf ran with v0.5.5 or earlier. v0.5.7 changes many of these mods, and no build of it has run on a camera yet.

**Jump to:** [🎬 Video](#-video) · [📷 Photo](#-photo) · [🎯 Focus](#-focus) · [🎛 Controls](#-controls) · [🔋 Display and sound](#-display-and-sound) · [📦 Card modules](#-card-modules) · [Find it by menu](#find-it-by-menu)

---

## 🎬 Video

<p align="center"><img src="images/menu-video.png" width="560" alt="Nikon's own video menu, with RAW, ProRes, new frame sizes and Log inside it."><br><sub>Nikon's own video menu, with RAW, ProRes, new frame sizes and Log inside it.</sub></p>

| | Feature | What it does | Where in the camera | Tested? |
| :---: | --- | --- | --- | --- |
| 🟢 | **[N-RAW 12-bit](features/nraw.md)** | Record `.NEV` RAW video up to 6K, in four quality levels | Video file type | Partly tested. 6K and 3:2 tested. Quality levels simulated |
| 🟢 | **[5.4K video](features/video-5k4.md)** | `5376×3024` in H.265 and ProRes 422 | Frame size/frame rate | Partly tested. H.265 and ProRes LT tested |
| 🟢 | **[3:2 open gate](features/opengate-dx.md)** | Use the full sensor height. Preview and playback fill the screen | Frame size/frame rate → `[FX 3:2]` / `[DX 3:2]` | Partly tested. FX tested. DX fallback simulated |
| 🟢 | **[4.8K open gate](features/video-5k4.md)** | `4800×3200` in H.265 and ProRes 422 | Frame size/frame rate → `[FX 3:2] 4800×3200` | Partly tested. H.265 10-bit and ProRes LT 30p tested |
| 🟢 | **[ProRes 422 10-bit](features/prores.md)** | `.MOV` in HQ, 422, LT and Proxy | Video file type → Video quality | Partly tested. HQ and LT tested |
| 🟢 | **[ProRes RAW 12-bit](features/prores-raw.md)** | `.MOV` RAW in HQ and Standard | Video file type → Video quality | Partly tested. Recording tested. Quality comparison open |
| 🟢 | **[S-Log3 and Log3G10](features/log.md)** | Two more Log curves, with View assist | Video file type → Tone mode | Partly tested. S-Log3 tags and View assist tested |
| 🟡 | **[High ISO NR in Log](features/log.md)** | Noise reduction for Log in H.265 10-bit and ProRes 422 | High ISO NR | Simulation only |
| 🟡 | **[H.265 bitrate](features/h265-quality.md)** | 100, 80, 60, 40 or 20 percent of the normal bitrate | Video bitrate (H.265) | Simulation only |
| 🟡 | **[Anamorphic desqueeze](features/anamorphic.md)** | `1.25x` to `2.00x` in live view, focus and clip data | Anamorphic desqueeze | Simulation only |

> [!IMPORTANT]
> **These formats need a fast card in the SD slot.** ProRes RAW HQ can ask for more than any SD card can write. See [Card speed](known-limits.md#card-speed).

<details>
<summary><b>Exact new video modes, menu labels, file dimensions &amp; frame rates</b></summary>

30p, 25p, and 24p denote 29.97p, 25p, and 23.976p. A `†` marks a size or rate that was not recorded on the owner's Zf yet.

| Format | Menu | File | Frame rates |
| --- | --- | --- | --- |
| N-RAW 12-bit | `[FX] 6048×3402` (6K 16:9) | 6060×3410 | 30p, 25p, 24p |
| N-RAW 12-bit | `[FX 3:2] 6048×4032` (6K open gate) | 6060×4040 | 30p, 25p, 24p |
| N-RAW 12-bit | `[FX] 4032×2268` (4K 16:9) | 4040×2276 † | 30p, 25p, 24p |
| N-RAW 12-bit | `[FX 3:2] 4032×2688` (4K open gate) | 4040×2692 | 30p, 25p, 24p |
| N-RAW 12-bit | `[DX] 3984×2240` (4K 16:9) | 3996×2248 † | 60p, 50p, 30p, 25p, 24p |
| N-RAW 12-bit | `[DX 3:2] 3984×2656` (DX open gate) | 3996×2664 † | 30p, 25p, 24p |
| ProRes RAW 12-bit | `[FX] 4032×2268` (4K 16:9) | 4040×2276 † | 30p, 25p, 24p |
| ProRes RAW 12-bit | `[DX] 3984×2240` (4K 16:9) | 3996×2248 † | 30p, 25p, 24p |
| ProRes RAW 12-bit | `[FX 3:2] 4032×2688` (4K open gate) | 4040×2692 | 30p, 25p, 24p |
| ProRes RAW 12-bit | `[DX 3:2] 3984×2656` (DX open gate) | 3996×2664 | 30p, 25p, 24p |
| ProRes 422 10-bit | `3840×2160` (4K 16:9) | 3840×2160 | 60p, 50p, 30p, 25p, 24p |
| ProRes 422 10-bit | `1920×1080` (Full HD) | 1920×1080 † | 120p, 100p, 60p, 50p |
| ProRes 422 10-bit | `[FX 3:2] 3840×2560` (open gate) | 3840×2560 | 30p, 25p, 24p |
| ProRes 422 10-bit | `[FX] 5376×3024` (5.4K 16:9) | 5376×3024 | 30p, 25p, 24p |
| ProRes 422 10-bit | `[FX 3:2] 4800×3200` (4.8K open gate) | 4800×3200 | 30p, 25p †, 24p † |
| H.265 10-bit | `[FX] 5376×3024` (5.4K 16:9) | 5376×3024 | 30p, 25p, 24p |
| H.265 10-bit | `[FX 3:2] 4800×3200` (4.8K open gate) | 4800×3200 | 30p, 25p †, 24p † |
| H.265 10-bit | `[FX 3:2] 3840×2560` (open gate) | 3840×2560 | 30p, 25p, 24p |
| H.265 8-bit | `[FX] 5376×3024` (5.4K 16:9) | 5376×3024 | 30p, 25p †, 24p † |
| H.265 8-bit | `[FX 3:2] 4800×3200` (4.8K open gate) | 4800×3200 † | 30p, 25p, 24p |
| H.265 8-bit | `[FX 3:2] 3840×2560` (open gate) | 3840×2560 † | 30p, 25p, 24p |

</details>

---

## 📷 Photo

<p align="center"><img src="images/menu-crops.png" width="560" alt="The new image areas, each with its own badge."><br><sub>The new image areas, each with its own badge.</sub></p>

| | Feature | What it does | Where in the camera | Tested? |
| :---: | --- | --- | --- | --- |
| 🟢 | **[New image areas](features/crop.md)** | HX, 4:3, 2.39:1 and 65:24. Optionally keep the full RAW | Image area | Partly tested. Crops and full RAW tested |
| 🟡 | **[Auto DX crop](features/auto-dx-crop.md)** | Choose whether a DX lens switches to DX | Image area → Auto DX crop | Simulation only |
| 🟢 | **[RAW in C15 and C30](features/burst.md)** | RAW or RAW+JPEG bursts, six speed pairs, pre-release capture | C15/C30 speeds, Custom Settings d3 | Partly tested. RAW+JPEG bursts tested |
| 🟢 | **[Faster H+](features/hplus-fps.md)** | 14, 15, 16 or 17 fps with 12-bit read-out | H+ fps | Partly tested. 12-bit H+ reached 16.8 fps in one test |
| 🟢 | **[Pixel Shift merge](features/pixelshift.md)** | Merge 4, 8, 16 or 32 shots in the camera | Pixel shift merge | Partly tested. An early version merged two sets |
| 🟡 | **[Short intervals](features/interval.md)** | Adds 0.1 to 0.4 and 0.6 to 0.9 seconds to the interval timer | Interval timer shooting → Interval | Simulation only |
| 🟡 | **[Recall shooting functions](features/recall-shooting.md)** | Load saved settings with one button | Custom Settings f2 | Simulation only |

<details>
<summary><b>Exact photo image areas &amp; pixel dimensions</b></summary>

With **Retain full RAW in crop** OFF, RAW uses the column below. With it ON, every area records the full `6064×4040` RAW. HX, 4:3, 2.39:1 and 65:24 always do so from v0.5.7 on, with the crop noted in the file. JPEG/HEIF keep the cropped sizes. A `†` marks a size not yet inspected from a camera file.

| Image area | Aspect | RAW | JPEG / HEIF L | M | S |
| --- | --- | --- | --- | --- | --- |
| FX (Nikon) | 3:2 | 6064×4040 | 6048×4032 | 4528×3024 | 3024×2016 |
| DX (Nikon) | 3:2 | 4000×2672 | 3984×2656 | 2976×1992 | 1984×1328 |
| HX (28×18) | 3:2 | 6064×4040 † | 4656×3104 | 3488×2328 † | 2320×1552 |
| 4:3 (32×24) | 4:3 | 6064×4040 † | 5376×4032 | 4032×3024 † | 2688×2016 |
| 2.39:1 (36×15) | 2.39:1 | 6064×4040 † | 6048×2528 | 4528×1896 † | 3024×1264 |
| 65:24 (36×13) | 65:24 | 6064×4040 † | 6048×2232 | 4528×1672 † | 3024×1104 |

</details>

---

## 🎯 Focus

| | Feature | What it does | Where in the camera | Tested? |
| :---: | --- | --- | --- | --- |
| 🟡 | **[Better subject detection](features/subject-models.md)** | New detection data for people, animals, birds, vehicles and aircraft | AF subject detection options | Simulation only. Earlier models, except the Bird model, ran as a card module on the owner's Zf |
| 🟡 | **[Manual lens assist](features/noncpu-mf-assist.md)** | Focus arrows and green frame for lenses without contacts | Setup → Focus assist for non-CPU lens | Simulation only |
| 🟡 | **[Focus point color](features/focus-box-color.md)** | Red or white focus frame | Custom Settings a10 | Simulation only |
| 🟡 | **[60 Hz live view, Z8 lens ID](features/focus-spoof.md)** | Two switches, both off by default | Setup, above Battery info | Simulation only |

---

## 🎛 Controls

| | Feature | What it does | Where in the camera | Tested? |
| :---: | --- | --- | --- | --- |
| 🟢 | **[Shutter Shield](features/shutter-shield.md)** | Close the shutter at power-off or while you change lenses. Off by default | Setup, above Battery info | Tested on the owner's Zf |
| 🟡 | **[QWERTY keyboard](features/qwerty-keyboard.md)** | For text, except file names and IP addresses | Automatic | Simulation only |
| 🟡 | **[Delete button](features/delete-button.md)** | Give the Delete button its own function while shooting | Custom Settings f2 and g2 | Simulation only |
| 🟡 | **[Cloud Picture Controls](features/cloud-slots.md)** | Manage cloud slots 1 to 9 in the camera | Manage Picture Control | Simulation only |
| 🟡 | **[Hide Creative 1–20](features/hide-creative20.md)** | Shorter Picture Control lists | Manage Picture Control | Simulation only |
| 🟡 | **[More control in AUTO](features/auto-unlock.md)** | Picture Controls and shutter type in AUTO mode | Set Picture Control, d6 | Simulation only |

---

## 🔋 Display and sound

<p align="center"><img src="images/menu-languages.png" width="560" alt="All 29 menu languages on every camera."><br><sub>All 29 menu languages on every camera.</sub></p>

| | Feature | What it does | Where in the camera | Tested? |
| :---: | --- | --- | --- | --- |
| 🟡 | **[Battery percentage](features/battery.md)** | A number beside the battery icon | Setup → Battery info | Simulation only |
| 🟡 | **[Focal length](features/focal-length.md)** | Shown in live view and video standby | Setup → Focal length display | Simulation only |
| 🟢 | **[Shutter sound](features/shutter-sound.md)** | Fixes for the electronic sound, and your own `SHUTTER.WAV` | Setup → Camera sounds | Partly tested. Fixes tested. Own sound simulated |
| 🟡 | **[29 languages](features/localization.md)** | Every Nikon menu language | Setup → Language | Simulation only |
| 🟡 | **[Wi-Fi region](features/wifi-region.md)** | Choose which Wi-Fi channels the camera uses. Off by default | In the app only | Simulation only |

---

## 📦 Card modules

These are not part of the firmware. Copy the `.wlm` file to the `FENESTRA` folder on the card, then switch it on in **Setup menu → Fenestra**.

| | Module | What it does | Tested? |
| :---: | --- | --- | --- |
| 📦 | **[Top display](features/topscreen.md)** | Battery, burst speed or remaining shots on the small top display | Battery mode tested on the owner's Zf |
| 📦 | **[Overheat 80 °C](features/overheat.md)** | Sets several heat limits to 80 °C. Three go down | Tests on a computer only |

---

## Find it by menu

| Nikon menu | New or unlocked |
| --- | --- |
| **Photo shooting menu** | Image area → Choose image area (HX, 4:3, 2.39:1, 65:24), Auto DX crop, Retain full RAW in crop<br>C15/C30 speeds<br>H+ fps (14–17 fps)<br>Pixel shift merge<br>Interval timer shooting → Interval (0.1–0.9 s)<br>Manage Picture Control (Cloud 1–9 & Hide Creative 1-20)<br>Set Picture Control (unlocked in AUTO) |
| **Video recording menu** | Video file type (N-RAW, ProRes RAW, ProRes 422, per-format Tone mode: S-Log3 / Log3G10)<br>Frame size/frame rate (5.4K, 4800×3200, 3:2 Open Gate)<br>Video quality / Video bitrate (H.265) (100%–20%)<br>Anamorphic desqueeze (1.25x–2.00x)<br>Image area → Auto DX crop<br>High ISO NR (in Log)<br>Manage Picture Control (Cloud 1–9 & Hide Creative 1-20) |
| **Custom Settings menu** | a10 Focus point display → Focus point color (Red/White)<br>d3 Pre-release capture options (works with C15/C30 RAW)<br>d6 Shutter type (unlocked in AUTO)<br>f2 Custom controls (independent Delete button & Recall shooting functions)<br>g2 Custom controls (independent Delete button)<br>g13 View assist (supports S-Log3 & Log3G10) |
| **Setup menu** | Language (all 29 languages)<br>Camera sounds → Shutter sound source (Default / From card)<br>Above Battery info: Focal length display, Focus assist for non-CPU lens, Z8 lens body ID, Photo live view 60 Hz, Power-off shutter shield, Close shutter on lens change (the rows of the groups you installed)<br>Battery info → Battery percentage<br>Fenestra (SD .wlm loader) |
| **Automatic / Global** | QWERTY on-screen keyboard for text, except file names and IP addresses<br>new detection data in AF subject detection options<br>settings stay after power-off<br>Reset all settings |

---

## Pictures of the menus

Emulator screenshots. Some are from v0.5.6: in v0.5.7, the added rows of the Setup menu are directly above Battery info.

<table>
  <tr>
    <td width="50%"><img src="images/menu-video.png" alt="Video recording menu"><br><sub>Video recording menu</sub></td>
    <td width="50%"><img src="images/menu-file-types.png" alt="Video file types"><br><sub>Video file types</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-new-sizes.png" alt="New H.265 sizes"><br><sub>New H.265 sizes</sub></td>
    <td width="50%"><img src="images/menu-nraw-sizes.png" alt="N-RAW sizes"><br><sub>N-RAW sizes</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-nraw-quality.png" alt="N-RAW quality"><br><sub>N-RAW quality</sub></td>
    <td width="50%"><img src="images/menu-tone-mode.png" alt="Tone modes"><br><sub>Tone modes</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-h265-bitrate.png" alt="H.265 bitrate"><br><sub>H.265 bitrate</sub></td>
    <td width="50%"><img src="images/menu-desqueeze.png" alt="Anamorphic desqueeze"><br><sub>Anamorphic desqueeze</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-crops.png" alt="Image areas"><br><sub>Image areas</sub></td>
    <td width="50%"><img src="images/menu-crops-2.png" alt="More image areas"><br><sub>More image areas</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-image-area.png" alt="Image area page"><br><sub>Image area page</sub></td>
    <td width="50%"><img src="images/menu-shutter-shield.png" alt="Shutter Shield"><br><sub>Shutter Shield</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-setup-display.png" alt="Focal length and battery"><br><sub>Focal length and battery</sub></td>
    <td width="50%"><img src="images/menu-languages.png" alt="Languages"><br><sub>Languages</sub></td>
  </tr>
</table>
