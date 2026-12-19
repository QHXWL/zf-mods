<p align="right"><b>English</b> | <a href="README.zh-CN.md">简体中文</a></p>

<div align="center">

# zf-mods

**Pro video and stills features for the Nikon Zf, built into the firmware.**

6K N-RAW · 5.4K · 3:2 open gate up to 4800×3200 · ProRes 422 · ProRes RAW · H.265 bitrate tiers · S-Log3 and Log3G10 · anamorphic desqueeze · custom image areas · RAW bursts and pre-capture at C15/C30 · Pixel Shift merge · optimized subject detection (Z8 weights)

![Experimental](https://img.shields.io/badge/status-experimental-orange)
![Tested on the author's camera](https://img.shields.io/badge/hardware-author's%20camera%20only-yellow)
![Firmware Zf C 3.01](https://img.shields.io/badge/firmware-Zf%20C%203.01-informational)
![License CC BY-NC-SA 4.0](https://img.shields.io/badge/license-CC%20BY--NC--SA%204.0-blue)

[Status](#current-status) · [Features](#features) · [How it works](#how-it-works) · [Known limits](#known-limits) · [Screenshots](#screenshots) · [What you will need](#what-you-will-need) · [Building](#building-the-update) · [Safety](#safety-and-responsibility) · [Credits](#credits-and-legal)

<img src="docs/images/v020-paired.png" width="640" alt="Video recording menu showing N-RAW, 4.0K 30p, Video quality set to FINE, and Anamorphic desqueeze set to 1.33x">

<sub>The Zf's own Video recording menu, in the emulator, from the v0.2.0 build. N-RAW, the four-tier Video quality row and Anamorphic desqueeze sit inside Nikon's menus.</sub>

</div>

---

> [!CAUTION]
> **This is experimental firmware. Only the author's own Zf has run it.**
> A failed update or a crash early in startup can leave a camera that cannot be recovered without Nikon service. Experimental recording modes can lose data. Read [Known limits](docs/known-limits.md) and [Safety and responsibility](#safety-and-responsibility) before you put any file on a memory card.

## Current status

- v0.5.0 is one build with every feature in the tables below. It comes in two update targets, `03.01.00` and `03.01.02`.
- New in v0.5.0: 5.4K video (`[FX] 5376×3024`) and a 4800×3200 open gate (`[FX 3:2] 4800×3200`), in H.265 and ProRes 422. See [CHANGELOG.md](CHANGELOG.md).
- The author installs and uses these builds on a real Zf. Each feature below says what has been confirmed on that camera and what has not.
- Everything else was checked in simulation: a full-system emulator of the Zf, and automatic checks on the firmware code.
- `merge.py` rebuilds both update files byte for byte from Nikon's file. [RELEASE-HASHES.txt](RELEASE-HASHES.txt) has their SHA-256 values, and [Building the update](docs/building.md) shows how to check them.
- No other camera has run this firmware. If an update fails to start, there is no known way to recover the camera without Nikon service.

## What this is

The Zf shares its processor (EXPEED 7) and much of its firmware with Nikon's higher-end cameras. Several features of those cameras are missing from the Zf. This project adds them, and adds some features no Nikon camera has.

The changes go into the camera's own firmware. The new options appear in Nikon's menus, work with My Menu where Nikon allows it, and are saved like any other setting. One command, `python3 merge.py Z_f_0301.bin`, turns Nikon's official Zf C 3.01 download into the update file on your own computer, and checks every byte against the release. This repository contains no Nikon firmware.

The current release, v0.5.0, is one build that covers video formats including 5.4K, open gate and Log, new image areas and RAW bursts for stills, Pixel Shift merge, recall shooting functions, menu and display fixes, and YCX81's optimized subject-detection models. Three separate card modules (top display, focus spoof, thermal control) can be added on top.

## Features

There is one build, and it contains every feature below. Controls sit in Nikon's Photo shooting, Video recording and Setup menus.

🟢 confirmed on a camera · 🟡 built and checked in simulation, camera test pending · ⚠️ known limit

### Video

| | Feature | What you get | Status |
| :---: | --- | --- | --- |
| 🟢 | **[N-RAW 12-bit](docs/features/nraw.md)** | N-RAW in `.NEV` files at 6K and 4K, in FX and DX, 16:9 and 3:2, with four quality tiers: High, Fine, Normal and Basic | N-RAW clips, including 3:2 open gate, recorded on a camera. The four quality tiers are checked in simulation only |
| 🟢 | **[5.4K video](docs/features/video-5k4.md)** | `[FX] 5376×3024` at 30p, 25p and 24p in H.265 8-bit, H.265 10-bit and ProRes 422 (all four grades), next to the 4K rows. Uses Nikon's FX 4K sensor readout and both encoder cores. Nikon's own ZR 5.4K badges | H.265 10-bit, H.265 8-bit and ProRes LT recorded and played back on a camera. ProRes HQ, 422 and Proxy not yet recorded (🟡). Trim video and Save current frame are greyed for 5.4K clips for now |
| 🟢 | **[3:2 open gate](docs/features/opengate-dx.md)** | Full-height 3:2 video at 30p, 25p and 24p in N-RAW, ProRes RAW, ProRes 422 and H.265. The `[FX 3:2]` rows are named like Nikon's own, with 3.8K and 4.8K open gate badges | Recording confirmed on a camera. Open gate clips play full screen in 3:2, and the preview before playing is 3:2 too. Greyed e-VR and image area and the DX lens fallback still need a camera test (🟡) |
| 🟢 | **[4800×3200 open gate](docs/features/video-5k4.md)** | `[FX 3:2] 4800×3200` at 30p, 25p and 24p in H.265 8-bit, H.265 10-bit and ProRes 422 (all four grades), with new 4.8K OG and O★ badges | H.265 10-bit and ProRes LT recorded and played back on a camera. H.265 8-bit, ProRes HQ, 422 and Proxy, and 25p and 24p not yet recorded (🟡) |
| 🟡 | **[H.265 bitrate tiers](docs/features/h265-quality.md)** | 100%, 80%, 60%, 40% and 20% of the stock bitrate for H.265 8-bit and 10-bit, at every size including 5.4K and 4800×3200 | H.265 clips recorded on a camera. The bitrate steps are not yet measured on a camera |
| 🟡 | **[ProRes 422](docs/features/prores.md)** | ProRes 422 10-bit (MOV), which the Zf does not have, at 5.4K, 4K, Full HD and 3:2 open gate, in four grades: HQ, 422, LT and Proxy | HQ and LT clips recorded on a camera. 422 and Proxy are not yet tried |
| 🟡 | **[ProRes RAW](docs/features/prores-raw.md)** | ProRes RAW HQ and Standard at FX and DX, 16:9 and 3:2 | ProRes RAW clips recorded on a camera. HQ and Standard are not yet compared |
| 🟢 | **[S-Log3 and Log3G10](docs/features/log.md)** | Two more Log types next to N-Log. Each is a curve with its own colour space. View Assist for each. S-Log3 clips in ProRes and H.265 carry the S-Log3 colour tag | The colour tag is confirmed in files from a camera, and View Assist looks right on it. Colour accuracy is not yet measured |
| 🟡 | **[High ISO NR in Log](docs/features/log.md)** | Nikon's High ISO NR also works in Log (N-Log, S-Log3 and Log3G10), in H.265 10-bit and ProRes 422. It uses Nikon's own Zf noise reduction tables. N-RAW and ProRes RAW stay as Nikon made them | Built and checked in simulation. The effect is not yet compared on a camera |
| 🟡 | **[Anamorphic desqueeze](docs/features/anamorphic.md)** | Live-view desqueeze from 1.25x to 2.00x, also with open gate. On the rear screen, touch focus, the focus box and the zoom frame follow the desqueezed picture. The ratio is written into the file | Touch and focus, and clean playback of new clips, are not yet tested on a camera |

#### New video modes and their exact sizes

30p, 25p and 24p are 29.97p, 25p and 23.976p. "Menu" is the size Nikon's Frame size/frame rate list shows. "File" is the frame size written to the clip, from the firmware's encoder tables. It matches every clip recorded on a camera so far. A † on a file size means no clip of that size has been recorded on a camera yet. On the 5.4K and 4800×3200 rows, a † on a frame rate means that rate has not been recorded yet.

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

The Zf has no ProRes of its own, so every ProRes row is new. At 5376×3024 and 4800×3200, only the LT grade has been recorded so far. H.265 keeps Nikon's sizes, adds 5.4K and 4800×3200, and has bitrate tiers at all of them.

### Stills

| | Feature | What you get | Status |
| :---: | --- | --- | --- |
| 🟢 | **[Image areas and full RAW](docs/features/crop.md)** | Four new image areas: HX, 4:3, 2.39:1 and 65:24. With **Retain full RAW in crop** on, the RAW keeps every pixel and carries the crop as an instruction, while JPEG and HEIF are cropped. Lens correction uses the exact circle for each crop | Files from a camera check out: RAW, JPEG, HEIF, previews and lens data. A lock-up after a shot in 2.39:1, 4:3 and 65:24 was traced and corrected, and it has not come back in hundreds of shots in those areas on `03.01.02` |
| 🟡 | **[Auto DX crop](docs/features/auto-dx-crop.md)** | One setting, off by default. With it off, a DX lens keeps the full frame, with dark corners, in photo and video | Built and checked in simulation. Not yet tested on a camera |
| 🟡 | **[Optimized subject detection (Z8 / EXPEED 7 weights)](docs/features/subject-models.md)** | YCX81's optimized EXPEED 7 models, as used in Z8 mods, for people, animals, birds, vehicles (cars, motorcycles) and airplanes, and the two Auto-mode detectors, built into the firmware. The menus stay Nikon's | The same weights ran smoothly on a camera as the zf-afmodels card module. Built into the firmware they are checked in simulation only |
| 🟢 | **[RAW bursts and pre-capture at C15 and C30](docs/features/burst.md)** | RAW, RAW+JPEG or JPEG in C15 and C30, also with pre-release capture (Nikon's Off, 0.3 s, 0.5 s and 1.0 s). Six speed pairs: 15/30, 15/25, 15/20, 20/30, 20/25 and 25/30 fps. Burst RAW files carry Nikon's Flexible Color profile data, so they open in Lightroom like single shots | Confirmed on a camera: RAW+JPEG bursts with pre-capture at 15, 20, 25 and 30 fps, and 305 burst RAW files carry the Flexible Color data. The i menu and Fn bar grey out every area except FX and DX (🟡) |
| 🟡 | **[Continuous H+ speed](docs/features/hplus-fps.md)** | H+ at 14, 15, 16 or 17 fps with 12-bit RAW. Photo flicker reduction is greyed while it applies | H+ files are 12-bit on a camera. The achieved speed is not yet measured |
| 🟡 | **[Pixel Shift merge](docs/features/pixelshift.md)** | Merge Pixel Shift sets in the camera into `.NEFX` files on an exFAT card. The camera no longer goes to sleep during a merge | Merging and staying awake are not yet tested on a camera. The shutter click fix that came with it is confirmed (see Shutter sound fixes) |
| 🟡 | **[Recall shooting functions](docs/features/recall-shooting.md)** | Fn, AE-L/AF-L and record buttons can recall a saved release mode, shutter speed, ISO and more. The settings page shows its own title. It also works with manual lenses | Built and checked in simulation. Not yet tested on a camera |
| 🟡 | **[Sub-second interval timer](docs/features/interval.md)** | Intervals from 0.1 s to 0.9 s in 0.1 s steps | Built and checked in simulation. Not yet tested on a camera |

#### Photo image areas and their sizes

Sizes are in pixels, from the firmware's size tables. "RAW" is the RAW size with **Retain full RAW in crop** off. With it on, every area records the full 6064×4040 RAW with the crop in the file's tags, and JPEG and HEIF keep the sizes below. The L sizes are the same with Retain on and off. A † marks a size of a new area not yet seen in a file from a camera.

| Image area | Shape | RAW | JPEG and HEIF L | M | S |
| --- | --- | --- | --- | --- | --- |
| FX (Nikon) | 3:2 | 6064×4040 | 6048×4032 | 4528×3024 | 3024×2016 |
| DX (Nikon) | 3:2 | 4000×2672 | 3984×2656 | 2976×1992 | 1984×1328 |
| HX (28×18) | 3:2 | 4672×3120 | 4656×3104 | 3488×2328 † | 2320×1552 |
| 4:3 (32×24) | 4:3 | 5392×4040 | 5376×4032 | 4032×3024 † | 2688×2016 |
| 2.39:1 (36×15) | 2.39:1 | 6064×2536 | 6048×2528 | 4528×1896 † | 3024×1264 |
| 65:24 (36×13) | 65:24 | 6064×2240 | 6048×2232 | 4528×1672 † | 3024×1104 |

Nikon's 1:1 and 16:9 areas keep their own sizes. M and S with Retain on have not been shot on a camera yet. C15 and C30 offer FX and DX only. Their RAW is always the full 6064×4040 frame, and a DX burst RAW carries a DX crop tag. Their JPEG and HEIF use the same L, M and S sizes as single shots.

### Display, sound and system

| | Feature | What you get | Status |
| :---: | --- | --- | --- |
| 🟢 | **[Shutter sound fixes and custom sound](docs/features/shutter-sound.md)** | The click no longer runs on after a Pixel Shift set at 1/50 s and faster, C15 and C30 bursts sound even, and sleep and power-off work after a set. You can also load your own `SHUTTER.WAV` | The fixes are confirmed on a camera. The custom sound file is not yet tested on a camera (🟡) |
| 🟡 | **[Battery percentage](docs/features/battery.md)** | Battery charge as digits next to the battery icon | Built and checked in simulation. Not yet tested on a camera |
| 🟡 | **[Focal length display](docs/features/focal-length.md)** | Focal length in live view, in photo and in video standby | Built and checked in simulation. Not yet tested on a camera |
| 🟡 | **[Languages](docs/features/localization.md)** | All 29 interface languages in Setup, and image area names in each language with Nikon's spacing | Built and checked in simulation. Not yet tested on a camera |
| 🟡 | **[Menus, My Menu and saved settings](docs/how-it-works.md#menus-my-menu-and-saved-settings)** | The new rows sit in Nikon's own menus, with Nikon-style icons and badges. Most can be added to My Menu. The new settings are saved at a normal power-off, and Reset all settings resets them | Checked in simulation. Saving and resetting the new settings are not yet tested on a camera |

### Separate card modules

These are Fenestra modules you copy to the card. They are not part of the firmware build. The Fenestra runtime that loads them is built in and appears in the Setup menu under Fenestra.

| | Module | What it does | Status |
| :---: | --- | --- | --- |
| 📦 | **[Top display](docs/features/topscreen.md)** | Battery, burst counter or remaining shots on the small top screen | Battery mode has been seen on a camera |
| 📦 | **[Focus spoof](docs/features/focus-spoof.md)** | Keeps photo live view at 60 Hz when idle | Checked in simulation only |
| 📦 | **[Thermal control](docs/features/overheat.md)** | Raises the thermal warning thresholds to 80 °C | Checked in simulation only |

#### Card modules not to use with this firmware

These older card modules do the same job as features now built into the firmware. Loading them as well would change the same camera code or data twice. Remove them from the card's `FENESTRA/` folder before you install this firmware.

| Module file | Built in as |
| --- | --- |
| `zf-afmodels.wlm` | Optimized subject detection |
| `zf-battery.wlm` | Battery percentage |
| `zf-anamorphic.wlm` | Anamorphic desqueeze |
| `zf-crop.wlm` | Image areas and full RAW |
| `zf-burst.wlm` | RAW bursts and pre-capture at C15 and C30 |
| `zf-nraw.wlm` | N-RAW 12-bit |
| `zf-prores.wlm` | ProRes 422 |
| `zf-prores-raw.wlm` | ProRes RAW |
| `zf-log.wlm` | S-Log3 and Log3G10 |

The three modules in the table above (top display, focus spoof, thermal control) are meant to be used with this firmware.

Click a feature for how it works and what is still unknown.

Smaller changes in this build:

- In-camera editing follows Nikon's ZR and Z8: Trim video and Save current frame work only for 8-bit H.265 and H.264 clips. They are greyed for RAW clips with an MP4 proxy, for open gate clips and, for now, for 5.4K clips. Save consecutive frames saves open gate and 5.4K frames at the clip's own size. Checked in simulation only.
- With the new rows, the H.265 frame size list in the i menu has 21 entries on Nikon's 22-tile grid. Checked in simulation only.
- The Back button in movie playback has a larger touch area. It is not yet tested on a camera.
- Open gate live view after the photo/video lever: choosing a 3:2 open gate row after a lever round trip no longer squeezes the picture into 16:9, and going back to a 16:9 row no longer stretches it. Switching between 4K and 3:2 rows with electronic VR on takes the settings along at once. Checked in simulation only.
- ProRes and N-RAW no longer stay blocked until restart after a recording fault. Checked in simulation only.
- Tone and file type pages in the Video menu have no help text and show their full list.
- The Setup language list, the image area names and the menu text were checked for characters the camera cannot draw.

**Not in this release:**

- **R3D NE** recording. N-RAW records standard `.NEV` files.
- **Time-lapse with C15 or C30.** Nikon does not allow the combination, so it is not added.
- **5.4K and 4800×3200 at 50p or 60p, in H.264 or in DX.**

## How it works

The full description is in [How it works](docs/how-it-works.md). In short:

- **Built into Nikon's menus.** There is no arm file on the card. After the update, the features are in the Photo shooting, Video recording and Setup menus. Settings are saved with your other settings when you switch the camera off.
- **One build, two update targets.** Both targets have identical features and differ only in the version number. `03.01.02` is the normal choice. `03.01.00` exists for installing over a camera that is already on `03.01.02` (the author's camera accepted an older version number).
- **The runtime for card modules is included.** The build contains Fenestra, so separate card modules, such as the top display, still load. They appear in Setup under Fenestra.
- **You build it yourself, offline.** `merge.py` takes your own unmodified Nikon file and the changes in this repository. It needs only Python.

## Known limits

The full list is in [Known limits](docs/known-limits.md). The main ones:

- **Most new features are not yet tested on a camera.** The table above says which ones are.
- **Some parts of the camera were not checked with 5.4K and 4800×3200**: settings after power-off and reset, HDMI output, live view zoom, USB and Wi-Fi transfer, recall shooting functions, the backup card and the playback zoom and info pages.
- **C15 and C30 offer only the FX and DX image areas.** The i menu and Fn bar grey out the others. C15 and C30 cannot save Lossless RAW. They save High Efficiency★ instead and keep your Lossless setting.
- **H+ has a speed limit at 14-bit.** Only 12-bit RAW can reach 14 to 17 fps. At 14-bit the camera cannot go much faster than about 11 fps.
- **Open gate in H.265 and ProRes 422, and 5.4K, are FX only.** Electronic VR and the image area are greyed on those rows. With a DX lens and Auto DX crop on, the camera records Nikon's DX 4K instead.
- **Touch focus, the focus box and the zoom frame follow the desqueeze on the rear screen only.** HDMI output and in-camera playback stay as Nikon made them.
- **Pixel Shift merge needs an exFAT card.** A FAT32 card stops the merge before it starts and leaves your files alone.
- **In-camera NEF processing of a cropped RAW gives the full frame.** This is a known limit of Retain full RAW in crop.
- **Settings are not part of Nikon's save and load menu settings.** Reset all settings does reset them.

## Screenshots

These screenshots are from the v0.2.0 build, running in the emulator. They show Nikon's interface with the project's added controls. Menu text has changed in some places since then.

<table>
  <tr>
    <td width="50%"><img src="docs/images/v020-video-file-types.png" alt="Video file type menu listing ProRes RAW, ProRes 422, H.265 10-bit N-Log, H.265 8-bit and H.264 8-bit"><br><sub><b>Video file types</b>: six native formats, including N-RAW, ProRes RAW and ProRes 422 (v0.2.0)</sub></td>
    <td width="50%"><img src="docs/images/v020-nraw-frame-sizes.png" alt="Frame size and frame rate page for N-RAW showing FX and DX 4K rows and the top of FX 3:2"><br><sub><b>N-RAW frame sizes</b>: FX and DX 16:9 next to 3:2 open gate (v0.2.0)</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/v020-savedgrade.png" alt="Video quality page for N-RAW with High, Fine, Normal and Basic"><br><sub><b>N-RAW quality</b>: High, Fine, Normal and Basic (v0.2.0)</sub></td>
    <td><img src="docs/images/v020-desqueeze-ratios.png" alt="Anamorphic desqueeze page listing Off through 1.80x and 2.00x"><br><sub><b>Anamorphic desqueeze</b>: Off, then ratios from 1.25x to 2.00x (v0.2.0)</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/v020-h265-bitrate.png" alt="Video recording menu with H.265 10-bit N-Log selected and Video bitrate (H.265) set to 100%"><br><sub><b>H.265 bitrate</b>: the quality row becomes Video bitrate (H.265) (v0.2.0)</sub></td>
    <td><img src="docs/images/v020-languages.png" alt="Language menu showing Ukrainian, Arabic, Simplified Chinese, Traditional Chinese, Hindi, Japanese and Korean"><br><sub><b>All 29 languages</b>: unlocked in Setup, Language (v0.2.0)</sub></td>
  </tr>
</table>

## What you will need

- **A Nikon Zf on firmware C 3.01.**
- **Nikon's official C 3.01 update file**, `Z_f_0301.bin`, unmodified, as Nikon distributes it (107,820,261 bytes).
- **Python 3.9 or newer.** `merge.py` uses only the Python standard library.
- **A memory card** to carry the update file to the camera.
- **An exFAT card** if you want in-camera Pixel Shift merging.

## Building the update

You build the update file on your own computer from your own copy of Nikon's file. The repository contains no Nikon firmware and no key material.

Put your unmodified `Z_f_0301.bin` beside [merge.py](merge.py) and run:

```sh
python3 merge.py Z_f_0301.bin
```

This writes the update file and a `receipt.json` into a new folder under `build/`. It does not change your original file. It never writes to a card or a camera.

Then build the other target and check both against the published hashes:

```sh
python3 merge.py Z_f_0301.bin --version 03.01.00
shasum -a 256 -c RELEASE-HASHES.txt
```

If every line says `OK`, your files are the release, byte for byte. No other check of the files is needed. [Building the update](docs/building.md) explains the two targets, what `merge.py` checks, how to put the file on a card and how to go back to stock.

## Safety and responsibility

Installing modified firmware can permanently disable a camera. This project comes with no warranty of any kind, and modifying your camera's firmware will probably void Nikon's warranty. If you install it, you do so at your own risk.

What the merger does to reduce the risk:

- **Checks your input.** It accepts only Nikon's unmodified Zf C 3.01 file, by size and SHA-256. It refuses any other model, version or modified file.
- **Checks its own data.** The change library is pinned by hash, and the changes must not overlap.
- **Checks the output.** Only the main application part of Nikon's update file changes. The other parts stay byte for byte the same. After writing, `merge.py` reads the file back and checks its hash.
- **Never overwrites.** It writes only into a new folder.

None of this removes the main risk. If a firmware fails to start before the camera reaches its Setup menu, **<ins>there is no known way to recover it without Nikon service</ins>**. Going back to stock through the update menu has not been tested on a camera.

## Related projects

- [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra): the runtime and SDK that loads independent modules from a memory card on supported Nikon cameras.
- [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu): the experimental full-system emulator for the Nikon Zf, used for the menu simulation here.
- [RdWing/z63patch](https://github.com/RdWing/z63patch): firmware patcher for the Nikon Z6III. Its video, RAW and Log research and its documentation style informed this project.
- [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch): upstream EXPEED firmware patching and Log curve research.

## Credits and legal

- Built by QHXWL, with research and ideas informed by [RdWing/z63patch](https://github.com/RdWing/z63patch), [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra), [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) and [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch). [NOTICE.md](NOTICE.md) lists exact revisions, scope and upstream terms.
- The optimized subject-detection weights (people, animal, bird, vehicle and airplane models, and the two Auto-mode detectors) come from [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) by **YCX81**. Thanks to YCX81 for the model work and the benchmarks behind it. They reach the firmware through the same model set as the card module [QHXWL/zf-afmodels](https://github.com/QHXWL/zf-afmodels).
- Copyright (C) 2026 QHXWL. Licensed under [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](LICENSE) (`CC BY-NC-SA 4.0`) with the [commercial photography permission](EXCEPTIONS.md). The licence grants no rights to Nikon firmware, trademarks or other third-party material.
- Developer notes are in [tools/firmware/library/README.md](tools/firmware/library/README.md). Release history is in [CHANGELOG.md](CHANGELOG.md).
- Not affiliated with or endorsed by Nikon Corporation or the Fenestra and WonderLantern authors. Nikon, Zf, N-RAW and N-Log are trademarks of Nikon Corporation. ProRes is a trademark of Apple Inc. S-Log3 and S-Gamut3.Cine are trademarks of Sony Group Corporation. Log3G10 and REDWideGamutRGB are trademarks of RED Digital Cinema. Lightroom is a trademark of Adobe Inc.
- This repository contains no Nikon firmware, no decrypted or modified firmware images and no key material. Modifying camera firmware can void your warranty, damage data or make the camera malfunction. The software is provided **as is, without warranty of any kind**.
