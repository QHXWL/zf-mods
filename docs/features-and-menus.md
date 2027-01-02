<p align="right"><b>English</b> | <a href="features-and-menus.zh-CN.md">简体中文</a></p>

# Features and menus

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; **Features** &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**`zf-mods v0.5.8-beta3`** integrates **40 features across 9 cohesive banks (256 zero-conflict combinations)**, plus 7-slot AF models (16 selectable variants) and opt-in Wi-Fi region selection. Almost all options live directly inside the Zf's normal menus, persist after power-off, and reset with **Setup menu → Reset all settings** (45 setting keys). Per-menu resets (**Photo shooting**, **Video recording**, **Custom Settings**) also reset the added rows in their own menu. Exceptions: **Auto DX crop** resets only with the Photo shooting reset or Reset all settings, and **Hide Creative 1–20** only with Reset all settings.

🟢 tested or partly tested on the owner's Zf (v0.5.5 or earlier) &nbsp;·&nbsp; 🟡 verified by static, host ASan/UBSan, Unicorn and/or `zf-qemu` simulation only &nbsp;·&nbsp; 📦 optional card module

Earlier camera tests on the owner's Zf ran with v0.5.5 or earlier. **`v0.5.8-beta3` — including all 7 v0.5.8 features, the v0.5.7/v0.5.8/beta2 fixes and everything new in beta3 — has not run on a physical camera yet.**

**Jump to:** [🎬 Video](#-video) · [📷 Photo](#-photo) · [🎯 Focus](#-focus) · [🎛 Controls](#-controls) · [🔋 Display, sound and region](#-display-sound-and-region) · [📦 Card modules](#-card-modules) · [Find it by menu](#find-it-by-menu)

---

## 🎬 Video

<p align="center"><img src="images/menu-video.png" width="560" alt="Nikon's own video menu, with RAW, ProRes, new frame sizes and Log inside it."><br><sub>Nikon's own video menu, with RAW, ProRes, new frame sizes and Log inside it.</sub></p>

| | Feature | What it does | Where in the camera | Tested? |
| :---: | --- | --- | --- | --- |
| 🟢 | **[N-RAW 12-bit](features/nraw.md)** | Record `.NEV` RAW video up to 6K, in four quality levels | Video file type | Partly tested (6K and 3:2); quality levels simulated |
| 🟢 | **[5.4K video](features/video-5k4.md)** | `5376×3024` in H.265 and ProRes 422 | Frame size/frame rate | Partly tested (H.265 and ProRes LT) |
| 🟢 | **[3:2 open gate](features/opengate-dx.md)** | Use the full sensor height; preview and playback fill the screen | Frame size/frame rate → `[FX 3:2]` / `[DX 3:2]` | Partly tested (FX); DX fallback simulated |
| 🟢 | **[4.8K open gate](features/video-5k4.md)** | `4800×3200` in H.265 and ProRes 422 | Frame size/frame rate → `[FX 3:2] 4800×3200` | Partly tested (H.265 10-bit, ProRes LT 30p) |
| 🟢 | **[ProRes 422 10-bit](features/prores.md)** | `.MOV` in HQ, 422, LT and Proxy | Video recording menu → Video quality | Partly tested (HQ and LT) |
| 🟢 | **[ProRes RAW 12-bit](features/prores-raw.md)** | `.MOV` RAW in HQ and Standard | Video recording menu → Video quality | Partly tested; quality comparison open |
| 🟢 | **[S-Log3 and Log3G10](features/log.md)** | Two more Log curves, with View assist | Video file type → Tone mode | Partly tested; color table fix simulated |
| 🟡 | **[High ISO NR in Log](features/log.md)** | Independent High ISO NR level for Log in H.265 10-bit and ProRes 422 | High ISO NR | Simulation only |
| 🟡 | **[H.265 bitrate](features/h265-quality.md)** | 100, 80, 60, 40 or 20 percent of the normal bitrate | Video bitrate (H.265) | Simulation only |
| 🟡 | **[Anamorphic desqueeze](features/anamorphic.md)** | `1.25x` to `2.00x` in live view, focus, EVF offset and corner brackets (HDMI excluded) | Anamorphic desqueeze | Simulation only |
| 🟡 | **[Vertical video (NEW)](features/vertical-video.md)** | Off plus five rotation modes, written as `.MOV` rotation metadata (`46-vertical-video`) | Vertical video rotation | Static, Unicorn & `zf-qemu` only |

> [!IMPORTANT]
> **These formats need a fast card. Use the SD slot for high data rates.** N-RAW and ProRes RAW can also go to a microSD card (exFAT). ProRes RAW HQ can ask for more than any SD card can write. See [Card speed](known-limits.md#card-speed).

<details>
<summary><b>Exact new video modes, menu labels, file dimensions &amp; frame rates</b></summary>

30p, 25p, and 24p denote 29.97p, 25p, and 23.976p. A `†` marks a size or rate not yet recorded on the owner's Zf.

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
| 🟢 | **[New image areas](features/crop.md)** | 8 areas including HX, 4:3, 2.39:1 and 65:24; Retain-Off standard FX NEF compatibility; 8-row `d8` crop limits; DX-lens distortion solver; playback zoom & true-aspect PiP navigator | Choose image area / `d8` | Partly tested; v0.5.7/v0.5.8 fixes simulated |
| 🟡 | **[Auto DX crop](features/auto-dx-crop.md)** | Choose whether a DX lens switches to DX | Image area → Auto DX crop | Simulation only |
| 🟢 | **[RAW in C15 and C30](features/burst.md)** | 6-SubIFD aligned NEF, stock lens/tail records, `MN 0x0045` crop rect, dual-card remaining shots, pre-release capture & RAW-only playback zoom fix | Photo shooting → C15/C30 speeds; Custom Settings `d3` | Partly tested; v0.5.7/v0.5.8/beta2 fixes simulated |
| 🟢 | **[Faster H+](features/hplus-fps.md)** | 14, 15, 16 or 17 fps with 12-bit sensor readout saved as a 14-bit file, and Focus Shift exclusion | H+ fps | Partly tested (16.8 fps); 14-bit path simulated |
| 🟢 | **[Pixel Shift merge](features/pixelshift.md)** | Merge 4, 8, 16 or 32 shots in camera; per-group mark, I/O error reporting, 1 s idle standby release, power-off cancel | Pixel Shift merge | Partly tested (early merge); fixes simulated |
| 🟡 | **[Short intervals](features/interval.md)** | Adds 0.1–0.4 and 0.6–0.9 s intervals with late-beat half-press AF fix | Interval timer shooting → Interval | Simulation only |
| 🟡 | **[Recall shooting functions](features/recall-shooting.md)** | Load saved settings with one button | Custom Settings `f2` | Simulation only |
| 🟡 | **[Date stamp (NEW)](features/date-stamp.md)** | JPEG-only 7-segment film date stamp (`48-date-stamp`) | Photo shooting → Date stamp | Static, Unicorn & `zf-qemu` only |

<details>
<summary><b>Exact photo image areas &amp; pixel dimensions</b></summary>

With **Retain full RAW in crop** OFF, HX, 4:3, 2.39:1 and 65:24 still store full `6064×4040` standard FX-compatible NEFs with the crop metadata recorded inside the file (for Adobe compatibility and in-camera RAW Processing/Trim/Overlay). With **Retain full RAW in crop** ON, every area records `6064×4040` RAW, with two exceptions: Pixel Shift RAW files are saved cropped in every area except FX, and in interval shooting with time-lapse video a DX or 16:9 RAW is saved cropped. JPEG/HEIF keep the cropped dimensions. A `†` marks a size not yet inspected from a camera file.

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
| 🟡 | **[Better subject detection](features/subject-models.md)** | 7 NOR slots, 16 selectable model variants for people, animals, birds, vehicles and aircraft | AF subject detection options (chosen in app) | Simulation only |
| 🟡 | **[Manual lens assist](features/noncpu-mf-assist.md)** | Focus arrows and green frame with aperture-aware PDAF dot tolerance for lenses without contacts | Setup → Focus assist for non-CPU lens | Simulation only |
| 🟡 | **[Focus point color](features/focus-box-color.md)** | Red or white idle focus frame with black borders | Custom Settings `a10 Focus point display` (ONLY custom row there) | Simulation only |
| 🟡 | **[60 Hz live view, Z8 lens ID](features/focus-spoof.md)** | Two switches, both off by default (relocated from `a12` to Setup) | Setup, directly above Battery info (+ My Menu) | Simulation only |
| 🟡 | **[Single-point AF detection (NEW)](features/spaf-subject-detection.md)** | Finds the subject in Single-point AF and shows its box; the lens focuses on your focus point (`47-spaf-subject-detection`) | Custom Settings `a Focus` under `a8` | Static, Unicorn & `zf-qemu` only |
| 🟡 | **[Face priority AF (NEW)](features/face-priority.md)** | Face priority AF; the Registered face mode needs `ARCINT8.BIN` on the card (`L5NET.BIN` is optional) (`50-face-priority`) | Custom Settings `a Focus` under `a8` | Static, Unicorn & `zf-qemu` only |
| 🟡 | **[AI AF tuning (NEW)](features/ai-af.md)** | Tunable AI AF behavior (`51-ai-af`) | Custom Settings `a Focus` under `a3` | Static, Unicorn & `zf-qemu` only |

---

## 🎛 Controls

| | Feature | What it does | Where in the camera | Tested? |
| :---: | --- | --- | --- | --- |
| 🟢 | **[Shutter Shield](features/shutter-shield.md)** | Close shutter at power-off or lens change; single-toggle cold-boot reopen, `S2` manual recovery & Phase-3 wake-bounce fixes | Setup, directly above Battery info | Tested (v0.5.5); v0.5.7/v0.5.8 fixes simulated |
| 🟡 | **[QWERTY keyboard](features/qwerty-keyboard.md)** | QWERTY layout for text entry, except file names, IP addresses and the ATOMOS AirGlu BT camera name | Automatic | Simulation only |
| 🟡 | **[Delete button](features/delete-button.md)** | Independent Delete button assignment; secondary picker, Playback and Movie Record fixes | Custom Settings `f2` and `g2` | Simulation only |
| 🟡 | **[Cloud Picture Controls](features/cloud-slots.md)** | Manage cloud slots 1–9 with cross-mode protection, B&W validation and empty heading fix | Manage Picture Control | Simulation only |
| 🟡 | **[Hide Creative 1–20](features/hide-creative20.md)** | Shorter Picture Control lists; heading hide and Load-settings clamp | Manage Picture Control | Simulation only |
| 🟡 | **[More control in AUTO](features/auto-unlock.md)** | Picture Control button+dial, HLG `i` menu and `d6` fixes in AUTO | Set Picture Control, `i` menu, `d6` | Simulation only |
| 🟡 | **[Save grain in RAW (NEW)](features/clean-nef-grain.md)** | Choose whether film grain is written into RAW (`45-clean-nef-grain`) | Photo shooting → Film grain options → Save grain in RAW | Static, Unicorn & `zf-qemu` only |
| 🟡 | **[2-page `i` menu (NEW)](features/imenu-page2.md)** | 24-slot 2-page Photo and Video `i` menu (`49-imenu-page2`) | Custom Settings `f1` / `g1` Customize `i` menu (Page 1/2 & Page 2/2) | Static, Unicorn & `zf-qemu` only |

---

## 🔋 Display, sound and region

<p align="center"><img src="images/menu-languages.png" width="560" alt="All 29 menu languages on every camera."><br><sub>All 29 menu languages on every camera.</sub></p>

| | Feature | What it does | Where in the camera | Tested? |
| :---: | --- | --- | --- | --- |
| 🟡 | **[Battery percentage](features/battery.md)** | Numeric battery readout with flash-blink stability & overlap hide | Setup → Battery info | Simulation only |
| 🟡 | **[Focal length](features/focal-length.md)** | Live view & video standby display with `>=1000 mm` whole-mm safety | Setup → Focal length display | Simulation only |
| 🟢 | **[Shutter sound](features/shutter-sound.md)** | Clean CH/H+ restart, C15 nonblocking, timeout retention, optional `SHUTTER.WAV`, and Electronic shutter with sound | Setup → Camera sounds; `d6` | Partly tested; fixes & custom WAV simulated |
| 🟡 | **[29 languages](features/localization.md)** | Every Nikon menu language unlocked across all 13 sales regions | Setup → Language | Simulation only |
| 🟡 | **[Wi-Fi region (opt-in)](features/wifi-region.md)** | Choose which Wi-Fi channel list the camera uses (`44-wifi-region`, off by default) | In the app only | Simulation only |

---

## 📦 Card modules

These are not part of the firmware. Copy the `.wlm` file to the `FENESTRA` folder on the card, then switch it on in **Setup menu → Fenestra**.

| | Module | What it does | Tested? |
| :---: | --- | --- | --- |
| 📦 | **[Top display](features/topscreen.md)** | Battery, burst speed or remaining shots on the small top display | Battery mode tested on the owner's Zf |
| 📦 | **[Overheat 80 °C](features/overheat.md)** | Sets several heat limits to 80 °C; three go down | Tests on a computer only |

---

## Find it by menu

Exact menu placement in **`zf-mods v0.5.8-beta3`** (all 4 **My Menu** categories — Photo, Video, Custom Settings, and Setup — enroll the added features, except those named in that row):

| Nikon menu | New or unlocked items |
| --- | --- |
| **Photo shooting menu** | **H+ fps** (`18`: 14–17 fps, 12-bit sensor readout saved as a 14-bit file, Focus Shift exclusion)<br>**C15/C30 speeds** (`17`: RAW/RAW+JPEG bursts, 6 speed pairs)<br>**Date stamp** (`48`: JPEG-only 7-segment film date stamp)<br>**Film grain options → Save grain in RAW** (`45`)<br>**Image area →** **Choose image area** (8 areas), **Auto DX crop**, **Retain full RAW in crop** (`16`)<br>**Pixel Shift merge** (`19`)<br>**Interval timer shooting → Interval** (`27`: 0.1–0.4, 0.6–0.9 s)<br>**Manage Picture Control** (`35`/`39`: Cloud 1–9 & Hide Creative 1–20)<br>**Set Picture Control** (`37`: unlocked in AUTO) |
| **Video recording menu** | **Video file type / Frame size** (`10..13, 34`: N-RAW, ProRes RAW, ProRes 422, 5.4K, 4800×3200, 3:2 Open Gate)<br>**Video bitrate (H.265)** / **Video quality** (`14`: H.265 100%–20% bitrate & ProRes grades)<br>**Tone mode** (`15`: S-Log3 & Log3G10)<br>**High ISO NR** (`23`: independent High ISO Log NR)<br>**Anamorphic desqueeze** (`21`: 1.25x–2.00x, HDMI excluded)<br>**Vertical video rotation** (`46`: Off plus five MOV rotation modes)<br>**Image area → Auto DX crop** (`16`)<br>**Manage Picture Control** (`35`/`39`: Cloud 1–9 & Hide Creative 1–20) |
| **Custom Settings menu** | **`a Focus` directly under `a3 Focus tracking with lock-on`:** **`AI AF tuning`** (`51`)<br>**`a Focus` directly under `a8 Limit AF-area mode selection`:** **`Single-point AF detection`** (`47`), **`Face priority AF`** (`50`)<br>**`a10 Focus point display`:** **`Focus point color`** (`40`) **ONLY**<br>**`d3 Pre-release capture options`:** works with C15/C30 RAW (`17`)<br>**`d6 Shutter type`:** unlocked in AUTO (`37`); added **Electronic shutter** choice (`26`)<br>**`d8 Limit selectable image area`:** 8-row crop limit checkboxes (`16`)<br>**`f1` / `g1` Customize `i` menu:** **Page 1/2 & Page 2/2** (`49`, 24-slot 2-page Photo/Video `i` menu)<br>**`f2` / `g2` Custom controls:** independent **Delete button** (`36`) & Recall shooting functions (`f2`)<br>**`g11 View assist`:** supports S-Log3 & Log3G10 (`15`) |
| **Setup menu** | **Fenestra** (`00-platform`: SD `.wlm` loader at top)<br>**Language** (`01`: all 29 languages across all 13 sales regions)<br>**Camera sounds → Shutter sound source** (`26`: Default / From card)<br>**6 contiguous custom toggles directly above `Battery info`** (showing only installed banks):<br>1. **Focal length display** (`29`)<br>2. **Focus assist for non-CPU lens** (`38`)<br>3. **Z8 lens body ID** (`41`)<br>4. **Photo live view 60 Hz** (`41`)<br>5. **Power-off shutter shield** (`42`)<br>6. **Close shutter on lens change** (`42`)<br>**Battery info → Battery percentage** (`22`) |
| **My Menu** | All 4 categories (**Photo**, **Video**, **Custom Settings**, **Setup**) enroll the added features. These cannot be added by themselves: **Battery percentage** (add **Battery info**), **Save grain in RAW** (add **Film grain options**), **Hide Creative 1–20** (add **Manage Picture Control**) and **Shutter sound source** (add **Camera sounds**). **Fenestra** cannot be added |
| **Automatic / Global** | QWERTY on-screen keyboard (`43`, except file names, IP addresses & the ATOMOS AirGlu BT camera name) · 7-slot AF models (`33`, chosen in app) · opt-in Wi-Fi region (`44`, chosen in app) · 45 Reset All keys + per-menu resets (`31`) |

---

## Pictures of the menus

Emulator screenshots from earlier builds (v0.5.6/v0.5.7). They do not yet show the 7 new `v0.5.8 (Beta)` rows; the 6 Setup menu switches sit directly above **Battery info**.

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
