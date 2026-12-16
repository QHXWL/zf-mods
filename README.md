<p align="right"><b>English</b> | <a href="README.zh-CN.md">简体中文</a></p>

<div align="center">

# zf-mods

**Pro video and stills features for the Nikon Zf, unlocked in firmware.**

6K N-RAW · 3:2 open gate · ProRes 422 & ProRes RAW · H.265 bitrate tiers · S-Log3 & Log3G10 · anamorphic desqueeze · RAW pre-capture · Pixel Shift merge

![Experimental](https://img.shields.io/badge/status-experimental-orange)
![Hardware unverified](https://img.shields.io/badge/hardware-unverified-red)
![Firmware Zf C 3.01](https://img.shields.io/badge/firmware-Zf%20C%203.01-informational)
![License CC BY-NC-SA 4.0](https://img.shields.io/badge/license-CC%20BY--NC--SA%204.0-blue)

[Status](#current-status) · [Features](#features) · [How it works](#how-it-works) · [Known limits](#known-limits) · [Screenshots](#screenshots) · [What you will need](#what-you-will-need) · [Building](#building-the-update) · [Safety](#safety-and-responsibility) · [Credits](#credits-and-legal)

<img src="docs/images/v020-paired.png" width="640" alt="Video recording menu showing N-RAW, 4.0K 30p, Video quality set to FINE, and Anamorphic desqueeze set to 1.33x">

<sub>The Nikon Zf's own Video recording menu in the emulator (<code>03.01.01</code>). N-RAW, the four-tier Video quality control and Anamorphic desqueeze live directly inside Nikon's menus.</sub>

</div>

---

> [!CAUTION]
> **v0.3.0 has not been admitted, flashed or tested on a physical Nikon Zf.**
> Both build targets (`03.01.01` and `03.01.00`) passed offline package verification and static/host validation; earlier v0.2.0-lineage artifacts booted in the `zf-qemu` emulator, but v0.3.0 itself has not been QEMU-booted or camera-tested. A failed firmware update or early startup crash can leave a camera that cannot be recovered without Nikon service, and experimental recording modes can lose data. Read [Known limits](docs/known-limits.md) before putting any file on a memory card.

## Current status

- All 22 integrated feature groups build offline from Nikon's official Zf C 3.01 update file (`Z_f_0301.bin`) into a single update image (`03.01.01` or `03.01.00`).
- The fresh v0.3.0 source rebuild passed stock-trace replay, static and host A64/Unicorn validation, and byte-exact package checks for both targets. QEMU menu captures and hardware results in these guides belong to the named earlier artifacts unless a section says otherwise.
- **No build in v0.3.0 has been installed or shot on a real Nikon Zf yet.** Update menu acceptance, flashing, real sensor readout, sustained card throughput, playback, EVF rendering, audio output and returning to stock on a real body all remain unverified.

## What’s new in v0.3.0

- **Retain full RAW image when cropped.** A photo-only Image area toggle keeps the full FX RAW plane (6064×4040), writes standard full-FX Nikon tags plus XMP `crs:`/`zfraw:` crop metadata, and leaves JPEG/HEIF, Live View, AF and previews cropped.
- **Crop and AF corrections.** Photo 4:3 now has private single/multi AF grids and class mapping; Auto DX avoids a redraw-only event; custom crop metadata uses CropHiSpeed code 11; readout-8 sizing and C15/C30 SDR crop selection are wired; cross-mode playback/EXIF/PTP remains a documented limit.
- **C15/C30 burst fixes.** Versioned Recall release rows, refreshed C25 artwork/captions, submit-time L/M/S snapshots, DCF cleanup, corrected Nikon MakerNote placement, Policy B NEF/XMP metadata for all eight crop areas, single-queue decoder ownership, honest HE★ fallback and **stock d3 pre-release times only** (Off / 0.3 / 0.5 / 1.0 s).
- **Continuous H+ hardening.** Tagged settings with legacy untagged values treated as Standard, recalled custom H+ blocked, interrupt-masked atomic pacing, temporary flicker suspension, dirty `RawAdBits=0` normalized to safe 14-bit effective depth, and documented 14-bit physical floor.
- **Pixel Shift merge/audio fixes.** Guarded shutter-sound stop and one-shot re-arm hooks for Pixel Shift, zero-shift lattice handling based on real Zf NEF evidence with constant-nonzero-base refusal, repeated-merge refusal, and merge-owned inactivity hold.
- **Consistent settings and intervals.** New DSID/reset coverage at the exact 26-key frame limit, sub-second interval summary fixes, and refreshed single-command stock-to-package merger/library for both version targets.

## What this is

The Nikon Zf runs EXPEED 7 and shares much of its firmware architecture with higher-tier Nikon cameras. Many video and stills capabilities that are absent from stock Zf C 3.01—such as 6K N-RAW, 3:2 open gate, ProRes 422 grades, ProRes RAW, H.265 bitrate tiers, S-Log3 and Log3G10, RAW pre-release capture, faster Continuous H+ pacing, extra photo crops and in-camera Pixel Shift merging—can be integrated directly into the camera's own firmware.

Because the changes live in the main firmware image, the new options appear in Nikon's own menus, work with My Menu where supported, and save through Nikon's normal settings store on power-off. No memory-card plugins are needed for the integrated features. Verification uses static analysis, host A64 execution suites and `zf-qemu` running the Zf's own C 3.01 firmware.

## Features

There is one integrated build, and it includes all 22 feature groups. Controls live directly in Nikon's Photo, Video and Setup menus.

### Video

| | Feature | What you get | Current verification |
| :---: | --- | --- | --- |
| 🟢 | **[N-RAW 12-bit](docs/features/nraw.md)** | 20 size and rate choices in `.NEV`, including FX 6K (16:9 and 3:2), FX 4K (16:9 and 3:2) and DX 4K (up to 60p in 16:9, up to 30p in 3:2). Four quality tiers: High★ (3.0 bpp, capped at 2.5 bpp in 6K 3:2), Fine★ (2.0), Normal (1.5) and Basic (1.0) | Menu rows, all four quality tiers and rate/encoder tables verified in earlier QEMU menus and host suites; v0.3.0 stock-trace/host replay; no physical recording yet |
| 🟢 | **[3:2 Open Gate & DX framing](docs/features/opengate-dx.md)** | 3:2 full-height framing at 30p, 25p and 24p across N-RAW, ProRes RAW, ProRes 422 and H.265 8-bit/10-bit (FX 6K/4K and DX 3:2; `3840×2560` in YUV codecs with electronic VR off) | Menu selection, DX cold restore and playback classifier verified in earlier QEMU and host suites; real sensor readout and playback unverified |
| 🟢 | **[H.265 bitrate tiers](docs/features/h265-quality.md)** | Five bitrate tiers for 8-bit and 10-bit H.265: 100%, 80%, 60%, 40% and 20% of stock, with remaining-time estimates scaled to match | Menu row (`Video bitrate (H.265)`), scaling arithmetic and persistence hooks verified in earlier QEMU and host suites; actual bitrates unverified |
| 🟡 | **[ProRes 422 grades](docs/features/prores.md)** | Four grades—ProRes 422 HQ, ProRes 422, ProRes 422 LT and ProRes 422 Proxy—plus `3840×2560` 3:2 Open Gate at 30/25/24p (electronic VR off) | Menus, scaling, container headers and sealed-drain stop logic verified in host suites; emulator cannot record ProRes |
| 🟡 | **[ProRes RAW](docs/features/prores-raw.md)** | ProRes RAW HQ and Standard across 12 geometries and rates: FX/DX 16:9 and FX/DX 3:2 Open Gate at 30p, 25p and 24p | All 12 menu selections swept cleanly in earlier QEMU; sensor tables and sealed-drain stop verified in host suites; no real recording yet |
| 🟢 | **[Log curves, colour spaces & Log NR](docs/features/log.md)** | S-Log3 (S-Gamut3.Cine) and Log3G10 (REDWideGamutRGB) alongside N-Log, selectable per recording format inside Nikon's Tone mode page, with View Assist hooks and unlocked stock High ISO NR for Log in H.265 10-bit and ProRes 422 | Tone page, badges, metadata hooks and NR unlock verified in host suites; colour accuracy, View Assist and NLE handling unverified |
| 🟢 | **[Anamorphic desqueeze](docs/features/anamorphic.md)** | Live-view vertical desqueeze on LCD and EVF at 1.25×, 1.30×, 1.33×, 1.50×, 1.60×, 1.80× and 2.00× (including Open Gate), plus display-aspect metadata in MOV/ProRes/H.265 | Paired Video menu row, picker and panel/metadata math verified in earlier QEMU and host suites; AF/touch, HDMI and playback are not remapped |

### Stills

| | Feature | What you get | Current verification |
| :---: | --- | --- | --- |
| 🟢 | **[Image area & Auto DX crop](docs/features/crop.md)** | Four new photo crops—APS-H (3:2), 4:3 (32×24, photo-only), 2.39:1 (36×15) and 65:24 (36×13)—Auto DX crop in Photo/Video, and a Photo-only **Retain full RAW image when cropped** toggle (full FX RAW + XMP `crs:`/`zfraw:` crop metadata; JPEG/HEIF/LV/AF stay cropped) | 8-area picker, ISP/LV/EVF/playback tables, slot-5 AF, artwork, Auto DX gates, CropHiSpeed policy and full-RAW getter/XMP tests verified in host suites; no captured crop files or external editor/hardware validation yet |
| 🟢 | **[C15/C30 speeds & RAW pre-capture](docs/features/burst.md)** | Six speed pairs (`15/30`, `15/25`, `15/20`, `20/30`, `20/25`, `25/30` fps) with Recall shooting functions support; SDR C15/C30 unlocks crop areas with f16 and Policy B NEF metadata; RAW/RAW+JPEG/JPEG capture (saved Lossless falls back to HE★ honestly); stock d3 pre-release times only | Menu pairs, badges, C25 art, MakerNote TIFF+8, ownership/decode queues, policy-B NEF/XMP and crop hooks verified in earlier QEMU and v0.3.0 host/static suites; no physical burst capture yet |
| 🟢 | **[Continuous H+ frame rate](docs/features/hplus-fps.md)** | Choose `Standard (14-bit)` or target 14, 15, 16 or 17 fps with temporary 12-bit RAW; only temporary 12-bit can reach 14–17 fps (the 14-bit floor is about 85.6 ms + Tv, ~10.8–11.6 fps). Legacy untagged settings fall back to Standard, recalled custom H+ is blocked, and dirty saved `RawAdBits=0` is normalized to 14-bit effective depth | v0.3.0 static verifier and host/Unicorn checks; earlier QEMU scheduler pacing (58 ms at 17 fps) is request-level evidence only; real sensor fps unmeasured |
| 🟢 | **[Pixel Shift merge](docs/features/pixelshift.md)** | In-camera merging of eligible Pixel Shift sets into `.NEFX` on exFAT cards, with sleep keep-alive, capture-time feature deferral, zero-shift lattice handling and guarded shutter-audio stop/re-arm hooks; electronic shutter sound and power-off behavior still require hardware confirmation | End-to-end 16-frame exFAT merge and FAT32 fast-fail verified in earlier QEMU; v0.3.0 merge worker, lattice policy and audio hooks checked statically/host-only; no physical camera merge yet |
| 🟡 | **[Sub-second interval timer](docs/features/interval.md)** | Intervals from 0.1 s to 0.9 s in 0.1 s steps directly inside Nikon's Interval timer editor | Static write verification and exhaustive 100–900 ms arithmetic checks only; no timed emulator or camera run |

### Displays, audio and system

| | Feature | What you get | Current verification |
| :---: | --- | --- | --- |
| 🟢 | **[Battery percentage](docs/features/battery.md)** | Numeric battery readout (turning red at ≤ 20%) on LCD, EVF and HDMI, toggled in Setup → Battery info | Earlier QEMU menu toggle and host suites; 100% clearance fix and HUD logic; real-body HUD pixels unverified |
| 🟡 | **[Live focal length](docs/features/focal-length.md)** | Live focal length in Photo Live View for CPU/Z lenses (and stock registered non-CPU lenses), toggled in Setup → Focal length display | Static and linked hook checks only; real zoom, prime and manual lenses unverified |
| 🟡 | **[Custom shutter sound](docs/features/shutter-sound.md)** | Load a custom 48 kHz 16-bit stereo `SHUTTER.WAV` from the card root via Setup → Camera sounds → Shutter sound source; Pixel Shift stays on Nikon's native sound path | Static and host audio schedule checks (including Pixel Shift isolation) passed; physical speaker playback unverified |
| 🟢 | **[Languages & localization](docs/features/localization.md)** | Unlocks all 29 UI languages in Setup → Language, with English, Simplified Chinese and Traditional Chinese custom labels and glyph-checked English fallback everywhere else | Language list rendered in QEMU; font glyph coverage verified statically across all 29 pools |

### Separate standalone card modules (not in the integrated build)

These live as separate Fenestra module sources under `modules/` and are **not** part of the integrated firmware merge:

| | Module | What it does | Status |
| :---: | --- | --- | --- |
| 📦 | **[Top LCD display](docs/features/topscreen.md)** | Shows battery percentage, burst counter or remaining shots on the Zf's small top LCD | Separate `zf-topscreen` Fenestra card module source |
| 📦 | **[Focus spoof](docs/features/focus-spoof.md)** | Keeps Photo Live View at 60 Hz when idle | Separate `zf-focus-spoof` Fenestra card module source |
| 📦 | **[Thermal control](docs/features/overheat.md)** | Raises uniform thermal warning thresholds to 80 °C | Separate `zf-overheat` Fenestra card module source |

🟢 verified in earlier QEMU menus and/or host A64 suites · 🟡 static or partial emulation only · 📦 separate Fenestra card module, not merged. Unless stated, QEMU evidence is from the earlier v0.2.0 lineage; v0.3.0 passed static, host, Unicorn and package checks.

Click any feature above for how it works, what was tested and what is still unknown.

**Not in the integrated build:**

- **R3D NE** is excluded. N-RAW records standard `.NEV` files.
- **Z8 AF subject models (Trains)** are not included (`Airplanes` is already in stock Zf C 3.01).
- **Historical standalone modules** (`zf-battery`, `zf-burst`, `zf-crop`, `zf-nraw`, `zf-prores`, `zf-prores-raw`, `zf-log`, `zf-anamorphic`) are superseded by the integrated firmware. Do not load duplicate card modules alongside this build.

## How it works

The full description is in [How it works](docs/how-it-works.md). In short:

- **Built straight into Nikon's menus.** There is no separate card-arm switch for the integrated features; once installed, they appear in Nikon's Photo, Video and Setup menus and save with your other camera settings on normal power-off.
- **One build, two version targets.** Nikon's updater only accepts a firmware version that differs from the one installed. `merge.py` builds `03.01.01` by default for cameras on stock `03.01.00`. If your camera already runs `03.01.01`, build `--version 03.01.00` to alternate—or install Nikon's official `03.01.00` file to return to stock.
- **Fenestra runtime included.** The integrated build includes the Fenestra `link81` platform (`Setup menu → Fenestra / WonderLantern`) so compatible standalone card modules such as the top-screen display can still be loaded from a card.
- **Offline, stock-only patcher.** `merge.py` takes only your unmodified Nikon `Z_f_0301.bin` and the stock-relative patch records in this repository. It needs no external key files, no decrypted firmware and no third-party Python packages.

## Known limits

The full list is in [Known limits](docs/known-limits.md). The main ones:

- **Unverified on real hardware.** Update admission, flashing, recording, playback, EVF alignment and returning to stock have not been confirmed on a physical Zf running v0.3.0.
- **Electronic VR disables YUV Open Gate.** `3840×2560` 3:2 Open Gate in H.265 and ProRes 422 requires electronic VR off. With electronic VR on, the menu choice can still look selected while Open Gate is inactive.
- **Anamorphic desqueeze is panel-only.** LCD and EVF video frames are squeezed vertically, but AF boxes, touch focus, HDMI output and playback are not remapped. When active, H.265 writes both `tkhd` display width and VUI SAR tags, so verify how your editor interprets them.
- **No Lossless RAW in C15/C30 bursts.** Nikon's HSFC pipeline does not support Lossless Compressed RAW. If Lossless is saved, C15/C30 shoots High Efficiency★ without overwriting your saved Lossless setting. Burst NEFs use Policy B full-FX standard tags plus XMP `crs:`/`zfraw:` selected-crop metadata; overlapping decoder requests reject tracked RAW frames with `-15`.
- **H+ 14-bit floor.** Only the temporary 12-bit path can target 14–17 fps; full-frame 14-bit readout plus pipeline time is about 85.6 ms + Tv (~10.8–11.6 fps). Standard (14-bit) is a requested depth, old untagged H+ settings are treated as Standard, recalled custom H+ is blocked, and a dirty saved 12-bit value is normalized to 14-bit effective depth.
- **Image areas and full RAW.** Cross-mode playback/EXIF/PTP still follows the live camera mode rather than the file's capture mode; custom crop areas use CropHiSpeed code `11` with actual window geometry preserved. The Photo-only Retain full RAW toggle writes full FX standard tags with selected crop in XMP `crs:`/`zfraw:`; external editor behavior (ACR/NX Studio/LibRaw/darktable), camera playback, DX-lens corners and buffer/write-time impact are unverified, and changing the image area between capture and save is an untested edge. SDR C15/C30 crop support requires the f16 tables and HSFC readout-8 non-FX dimensions are derived.
- **Pixel Shift merge requires exFAT and still needs hardware confirmation.** Output uses long `.NEFX` filenames; FAT32 cards fail fast at the filename probe without modifying source NEFs. The shutter-audio stop/re-arm fixes are statically checked only, so electronic shutter sound and power-off freeze behavior on a real camera remain unverified.
- **Settings export.** **Reset all settings** resets the custom settings back to defaults, but Nikon's **Save/load menu settings (NCSET)** does not export or import them.

## Screenshots

The screenshots below are historical captures from the earlier `03.01.01` v0.2.0 build running in `zf-qemu`; they illustrate the integrated menus and are not new-capture evidence for v0.3.0.

<table>
  <tr>
    <td width="50%"><img src="docs/images/v020-video-file-types.png" alt="Video file type menu listing ProRes RAW, ProRes 422, H.265 10-bit N-Log, H.265 8-bit and H.264 8-bit"><br><sub><b>Video file types</b>: six native formats including N-RAW (NEV), ProRes RAW and ProRes 422</sub></td>
    <td width="50%"><img src="docs/images/v020-nraw-frame-sizes.png" alt="Frame size/frame rate page for N-RAW 12-bit (NEV) showing FX and DX 4K rows and the top of FX 3:2"><br><sub><b>N-RAW frame sizes</b>: FX and DX 16:9 alongside 3:2 Open Gate choices</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/v020-savedgrade.png" alt="Video quality page for N-RAW with High★, Fine★ highlighted, Normal and Basic"><br><sub><b>N-RAW quality</b>: High★, Fine★, Normal and Basic</sub></td>
    <td><img src="docs/images/v020-desqueeze-ratios.png" alt="Anamorphic desqueeze page listing Off through 1.80x and 2.00x"><br><sub><b>Anamorphic desqueeze</b>: Off plus seven ratios from 1.25× to 2.00×</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/v020-h265-bitrate.png" alt="Video recording menu with H.265 10-bit N-Log selected and Video bitrate (H.265) set to 100%"><br><sub><b>H.265 bitrate</b>: the quality row switches to Video bitrate (H.265) for H.265</sub></td>
    <td><img src="docs/images/v020-languages.png" alt="Language menu showing Ukrainian, Arabic, Simplified Chinese, Traditional Chinese, Hindi, Japanese and Korean"><br><sub><b>All 29 languages</b>: unlocked in Setup → Language</sub></td>
  </tr>
</table>

## What you will need

- **A Nikon Zf on firmware C 3.01.**
- **Nikon's official C 3.01 update file**, `Z_f_0301.bin`, unmodified, as Nikon distributes it (107,820,261 bytes).
- **Python 3.9 or newer.** `merge.py` uses only the Python standard library.
- **An exFAT-formatted memory card** if you plan to run in-camera Pixel Shift merging (long `.NEFX` filenames require exFAT).

## Building the update

The project is distributed as a source-only offline merger. It reads your own unmodified copy of Nikon's `Z_f_0301.bin`, applies the verified stock-relative changes, checks the resulting file and writes a new update package into a fresh output folder. This repository contains no Nikon firmware and no key material.

Put your unmodified `Z_f_0301.bin` beside [merge.py](merge.py) and run:

```sh
python3 merge.py Z_f_0301.bin
```

That writes `build/03.01.01/Z_f_0301.bin` and `build/03.01.01/receipt.json` without changing your original file, and never writes to an SD card or camera automatically.

[Building the update](docs/building.md) explains target selection (`03.01.01` vs `03.01.00`), what `merge.py` checks and refuses, verifying hashes against [RELEASE-HASHES.txt](RELEASE-HASHES.txt), returning to stock and troubleshooting.

## Safety and responsibility

Installing modified firmware can permanently disable a camera. This project comes with no warranty of any kind, and modifying camera firmware will probably void Nikon's warranty. If you ever choose to install a build, you do so entirely at your own risk.

What the merger does to reduce risk:

- **Exact input check.** `merge.py` verifies the exact byte length and SHA-256 hash of Nikon's unmodified Zf C 3.01 package before making any change, and refuses any other model, version or modified file.
- **Pinned patch library.** `merge.py` pins the SHA-256 hash of `library.json` and every one of the 22 feature files, rejects overlapping write ranges, and refuses to write into an existing output directory.
- **Exact output and readback check.** Only the main application component (EG) and its directory metadata/checksums change; the other four components of Nikon's update file stay byte-for-byte identical. After writing, `merge.py` reads the file back from disk and verifies the final SHA-256 against the expected target hash.
- **Unequal-version return path.** The platform check accepts any version that differs from the installed one, so installing Nikon's official `03.01.00` update over `03.01.01` is designed to work through Nikon's normal update menu—though this has not been tested on a real Zf with v0.3.0.

None of this removes the core risk: if a patched firmware fails to start before reaching Nikon's Setup menu, **<ins>there is no known way for an owner to recover the camera without Nikon service</ins>**.

## Related projects

- [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra): the runtime and SDK that loads independent modules from a memory card on supported Nikon cameras (Zf `link81` platform).
- [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu): the experimental full-system emulator for the Nikon Zf used for earlier menu evidence and reference.
- [RdWing/z63patch](https://github.com/RdWing/z63patch): Nikon Z6III C 2.01 firmware patcher whose EXPEED video, RAW, Log research and documentation style directly informed this project.
- [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch): upstream EXPEED firmware patching and Log curve research.

## Credits and legal

- Built by QHXWL with research and concepts informed by [RdWing/z63patch](https://github.com/RdWing/z63patch), [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra), [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) and [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch). See [NOTICE.md](NOTICE.md) for exact revisions, scope and upstream terms.
- Copyright (C) 2026 QHXWL. Licensed under [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](LICENSE) (`CC BY-NC-SA 4.0`) with the [commercial photography permission](EXCEPTIONS.md). See [NOTICE.md](NOTICE.md) for upstream credits and third-party terms.
- Developer reference and verification suite instructions live in [tools/firmware/library/README.md](tools/firmware/library/README.md); release history is in [CHANGELOG.md](CHANGELOG.md).
- Not affiliated with, authorised or endorsed by Nikon Corporation or the Fenestra / WonderLantern authors. Nikon, Zf, N-RAW and N-Log are trademarks of Nikon Corporation. ProRes is a trademark of Apple Inc. S-Log3 and S-Gamut3.Cine are trademarks of Sony Group Corporation. Log3G10 and REDWideGamutRGB are trademarks of RED Digital Cinema.
- This repository contains no Nikon firmware, no decrypted or modified firmware images and no key material. Modifying camera firmware can void your warranty, damage data or make the camera malfunction. The software is provided **as is, without warranty of any kind**.
