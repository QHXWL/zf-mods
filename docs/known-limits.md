<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known limits

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; **Known limits** &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

This guide covers **`zf-mods v0.5.8-beta3` (Beta Prerelease)**. See the [changelog](../CHANGELOG.md) for fixes in earlier releases.

**This list can be incomplete or wrong.** A feature not listed here can still have an undiscovered bug on real hardware.

⚠️ &nbsp;by-design limit or open item<br>
🟡 &nbsp;verified by static checks, host ASan/UBSan, Unicorn and/or `zf-qemu` only — real-camera testing pending<br>
🟠 &nbsp;unproven edge case read in code or simulation<br>
🟢 &nbsp;tested on the owner's Zf with v0.5.5 or earlier

**Jump to:** [Camera testing (v0.5.8-beta3)](#camera-testing-v058-beta3) · [Reports from camera tests](#reports-from-camera-tests) · [New v0.5.8 features](#new-v058-features) · [Wi-Fi region](#wi-fi-region) · [Card speed](#card-speed) · [Video](#video) · [Log](#log) · [Stills](#stills) · [Display, sound, settings and modules](#display-sound-settings-and-modules) · [Open items](#open-items)

## Camera testing (v0.5.8-beta3)

- ⚠️ **Real-camera testing is pending.** Nothing new or fixed in beta3 was tested on a camera. The seven features introduced in v0.5.8 and the fixes from v0.5.7 through beta2 are pending too.
- 🟡 **`v0.5.8-beta3`:** all 168 check groups of the final firmware passed, in simulation and code only.
- 🟢 **Earlier camera testing used v0.5.5 or earlier on the owner's Zf only.** Not all 40 features have completed hardware tests. [Features and menus](features-and-menus.md) marks the status of each feature.
- ⚠️ **Going back to stock through the camera's SD update menu** has not been tested on a camera.
- 🟡 **All 29 menu languages (13 sales regions)** are verified in simulation, not yet tested on cameras sold in every market. See [Languages](features/localization.md).
- ⚠️ **Emulation cannot judge real optics or codecs.** `zf-qemu` stands in for the sensor, encoders and AF hardware, so image quality, color accuracy, autofocus behavior, real bitrates and file closing must be checked on a camera.
- ⚠️ Flashing from the [Windows app](windows-app.md) still needs testing with `v0.5.8-beta3`.

## Reports from camera tests

If you test on your own camera, at your own risk, reports on these points are useful. There is no support and no promise of a reply.

1. Electronic shutter: one picture, a CH and an H+ burst, 1 s and Bulb, each with Shutter sound On, Off and Silent mode, then once with your own file.
2. N-RAW and ProRes RAW on an exFAT microSD card, 1 minute each, then play the clip.
3. Single-point AF detection On, AF-S and AF-C: point on a face, does the subject box appear, and is the thing under the point sharp?
4. Play a 3.8K 3:2 clip, step to a 4K UHD clip and back, in H.265 and ProRes.
5. Face priority: register a face, switch off, change the card, register again.
6. Change two values in a row on the date stamp, Face priority and AI AF pages.

## New v0.5.8 features

- 🟡 **Save grain in RAW (`45-clean-nef-grain`):** unhooked NEF `0x006B` path fixed in `v0.5.8-beta2`; static, Unicorn and `zf-qemu` verified; real-camera testing pending. See [Save grain in RAW](features/clean-nef-grain.md).
- 🟡 **Vertical video (`46-vertical-video`):** offers Off plus five rotation modes, written as `.MOV` rotation metadata (Off keeps Nikon's own rotation behavior); real-camera recording and playback orientation across editors/players are pending. See [Vertical video](features/vertical-video.md).
- 🟡 **Single-point AF detection (`47-spaf-subject-detection`):** enum check (`AF_CFG+0x14 == 0 && +0xC0 == 0`), immediate `0x40E8A8A8` Arbitrator refresh, and dual-box `0x0A0337418C` sync fixed in `v0.5.8-beta2`; real-camera AF tracking and subject switching pending. Beta3 fixes detection in AF-S; the lens still focuses on your focus point. See [Single-point AF detection](features/spaf-subject-detection.md).
- ⚠️ **Date stamp (`48-date-stamp`):** **JPEG-only** by design (7-segment film date stamp is not burned into RAW/NEF files); modal menu crash, Film glow (eighth row) touch guard, and BT.601 palettes fixed in `v0.5.8-beta2` (live `zf-qemu` verified); real-camera appearance and placement pending. See [Date stamp](features/date-stamp.md).
- 🟡 **2-page `i` menu (`49-imenu-page2`):** 24-slot Photo/Video `i` menu verified in emulation; real-camera touch/dial ergonomics and persistence pending. See [2-page `i` menu](features/imenu-page2.md).
- ⚠️ [Face priority AF](features/face-priority.md) (`50-face-priority`) needs the separate SD model weights for Registered face. Both general and registered modes await camera tests. Open questions include subject crossings, live-view channel order, recognition latency at 60 Hz, and reading and saving the FPG3 gallery on a card. **Auto learn defaults to OFF.**
- ⚠️ [AI AF tuning](features/ai-af.md) (`51-ai-af`) needs real-camera checks of AF-C response, PDAF depth selection, sensor alignment across crops, bird detection thresholds and interaction with Single-point AF detection and Face priority AF.

## Wi-Fi region

- 🟡 **Opt-in (`44-wifi-region`), not yet tested on a camera.** Choose only a region number permitted where you operate the camera. See [Wi-Fi region](features/wifi-region.md).

## Card speed

The card must keep up with the data rate of the format. If it cannot, the camera stops the recording, as on Nikon's firmware, and the end of the sound can be missing. This table is for 30p unless a row says otherwise. All numbers are MB/s.

| Format | Calculated | Measured on the owner's Zf | Card to use |
| --- | ---: | ---: | --- |
| H.265 `3840×2560` | 28 | 13–24 | V60 |
| H.265 `4800×3200` | 50 | 25–40 | V60 |
| H.265 `5376×3024` | 50 | 33–42 | V60 |
| ProRes 422 Proxy `4800×3200` | 49 | 44 | V60 |
| ProRes 422 LT `3840×2560` | 71 | 64 | V90 |
| ProRes 422 LT `3840×2160` 50p | 100 | 89 | Fast V90 |
| ProRes 422 LT `4800×3200` | 110 | 98–99 | Fast V90 |
| ProRes 422 LT `5376×3024` | 117 | 84–104 | Fast V90 |
| ProRes 422 HQ `3840×2160` | 128 | 114 | Fast V90 |
| ProRes 422 HQ `3840×2560` | 152 | 136 | Fast V90 |
| ProRes 422 HQ `3840×2160` 50p / 60p | 215 / 257 | not measured | ⚠️ Only the fastest V90 cards |
| ProRes 422 HQ `4800×3200` / `5376×3024` | 237 / 252 | not measured | ⚠️ Only the fastest V90 cards |
| ProRes RAW Standard 16:9 | 187 | not measured | Fast V90 |
| ProRes RAW Standard 3:2 | 221 | 62–77 | Fast V90 |
| ProRes RAW HQ 16:9 | 280 | not measured | ⚠️ Can be too fast for any SD card |
| ProRes RAW HQ 3:2 | **331** | not measured | ⚠️ Can be too fast for any SD card |
| N-RAW 4K 3:2, High★ / Normal | 122 / 61 | 62 | High★: fast V90. Normal: V90 |
| N-RAW DX 4K 16:9 60p, High★ / Normal | 210 / 110 | not measured | High★: ⚠️ only the fastest V90 cards. Normal: fast V90 |
| N-RAW 6K 16:9, High★ / Normal | 237 / 121 | 116 | High★: ⚠️ only the fastest V90 cards. Normal: fast V90 |
| N-RAW 6K 3:2, High★ / Normal | 229 / 138 | 115–230 | High★: ⚠️ only the fastest V90 cards. Normal: fast V90 |

**Calculated** is the target in the firmware's rate tables. Measured ProRes 422 clips reached about 90% of it. **Measured** is the average of short clips, 29 seconds at most, and some ranges include 25p and 24p. RAW rates change with the scene. H.265 is given for 10-bit at 100% bitrate; 8-bit asks for less.

- **Use the SD slot.** It supports UHS-II, up to 312 MB/s on the bus. The microSD slot supports only UHS-I, up to 104 MB/s. N-RAW and ProRes RAW can be recorded there too (exFAT card, not tested on a camera), but many RAW sizes need more than UHS-I can write. The mod blocks no size because of card speed. If the card is too slow, the recording stops.
- **V60 and V90** promise only 60 and 90 MB/s of steady writing. "Fast V90" means a card whose sustained write speed is well above the figure in the table.
- **Not in the table:** ProRes 422 (the grade above LT) needs up to about 172 MB/s. Lower N-RAW quality levels go down to about 40 MB/s.
- **Buffer margin:** about 2 to 6 seconds in ProRes 422 at 4K+ and about 2 to 3 seconds in ProRes RAW (calculated). If recording stops early, pick a lower quality or bitrate.
- 100 MB/s fills about 6 GB/min; 230 MB/s fills about 14 GB/min.
- Format recording cards as **exFAT** and test for the full take length you need before relying on a mode. Cards of 32 GB or less formatted in camera are FAT32 (4 GB max file size).

## Video

- **125-minute single-take limit** (slow motion about 3 minutes): Nikon's own limit, unchanged.
- 🟡 **Not yet recorded on a camera:** ProRes 422 HQ and 422 at `5376×3024` and `4800×3200`, Proxy at `5376×3024`, H.265 8-bit at `4800×3200`, H.265 8-bit at `5376×3024` at 25p/24p, and `4800×3200` at 25p/24p. Other unrecorded sizes/rates are marked `†` in [Features and menus](features-and-menus.md).
- ⚠️ **Trim video and Save current frame** work only for 8-bit H.265 and H.264 clips, as on Nikon's ZR and Z8. They are grey for open gate clips, RAW clips with an MP4 proxy, and 5.4K clips. Save consecutive frames works for open gate and 5.4K clips at the clip's own size (🟡).
- ⚠️ **Open gate in H.265 and ProRes 422, and 5.4K, are FX only.** Electronic VR and image area are grey on those rows, and the rows are grey with a DX lens and Auto DX crop on (🟡).
- ⚠️ **Electronic VR and Choose image area are always grey in N-RAW and ProRes RAW.** This is Nikon's rule.
- ⚠️ **One 3:2 or 5.4K choice is shared across file types.** Choosing it in one file type clears it from another.
- ⚠️ **Open gate and 5.4K are 30p, 25p and 24p only** (no 50p/60p, no H.264).
- ⚠️ **8K H.265 clips from other cameras do not play** (same as stock Nikon firmware).
- ⚠️ **R3D NE is not included.** N-RAW records standard `.NEV` files.
- ⚠️ **N-RAW 6K 3:2 at High★ quality is capped at 2.5 bits per pixel** instead of 3.0 to fit Nikon's frame buffer.
- 🟡 **ProRes/N-RAW recovery after a recording fault** is checked in simulation only; pulling the card mid-recording is untested on a camera.
- 🟠 **RAW video and its MP4 proxy:** the remaining time does not count the proxy, so the card can fill a little earlier than shown. An error while writing the proxy can also end the RAW clip or mark it as failed. Read from the code only.
- ⚠️ **Anamorphic desqueeze:** tap focus works on the rear screen; focus box, EVF offset and corner brackets match desqueeze while **HDMI is excluded**. In-camera playback is not desqueezed. H.264 and N-RAW clips carry no aspect tag; set the ratio in your editor.

### Clips made before v0.5.7

Updating the firmware does not retroactively repair clips recorded with earlier releases:

- ⚠️ **H.265 `3840×2560` clips** recorded on v0.5.6 or earlier repeat a line in the bottom 16 rows; crop at least 16 rows from the bottom in your editor.
- ⚠️ **1080p H.264 clips trimmed in camera** on v0.5.6 or earlier may look squeezed; set pixel aspect ratio to square (`1.0`) in your editor.

### Video: not tested

- **Editing programs:** test a short clip of N-RAW, ProRes RAW, Log, anamorphic ratio tags and vertical `.MOV` rotation in your editor before relying on a format.
- **HDMI and external recorders** with N-RAW, ProRes, 3:2 open gate, 5.4K, S-Log3 and Log3G10.
- **Long recordings and heat:** measured clips above were at most 29 seconds.
- **FAT32 cards:** in simulation, H.265 spans up to 8 files at 4 GB while ProRes 422 stops near 4 GB. N-RAW and ProRes RAW refuse a FAT32 card in either slot. Use exFAT.
- **Dual-card backup recording** and **playback on other Nikon bodies**.
- **5.4K and `4800×3200` edge workflows:** persistence across power-off, live view zoom, USB/Wi-Fi transfer, recall shooting functions, and playback info/zoom pages.

## Log

- ⚠️ **Log types are selected per video file type**, inside its **Tone mode** page.
- ⚠️ **High ISO NR in Log** applies to H.265 10-bit and ProRes 422 only, using its own independent setting (starts at **Off**) (🟡).
- ⚠️ **N-RAW and ProRes RAW clips carry no S-Log3 color tag.** The Picture Control name (`S-LOG3` or `RWGLOG3G10`) indicates which Log was used; select the input transform manually in your editor.
- 🟡 **Color accuracy has not been measured on a color chart.** The updated S-Log3 and Log3G10 color tables are calculated, not measured on hardware. Extreme highlights and Log3G10 View assist brightness remain unverified on a real camera.
- 🟠 **View assist for S-Log3 and Log3G10** covers the camera's own screens. An HDMI monitor can show other colors. Read from the code, not seen on a camera.

## Stills

- ⚠️ **C15 and C30 offer FX and DX only.** Other areas are greyed in the `i` menu and Fn bar (🟡); if forced, the camera records FX.
- ⚠️ **C15 and C30 do not save Lossless RAW.** With Lossless selected, they record High Efficiency★ while keeping your menu setting.
- ⚠️ **C15/C30 DX RAW files are full `6064×4040` frames with a DX crop tag.** (From v0.5.7/v0.5.8 they include stock lens/tail records and `MN 0x0045` crop metadata, and `v0.5.8-beta2` fixes Pre-Capture RAW-only playback zoom; real-camera testing in Apple/Adobe/LibRaw editors is pending 🟡.)
- 🟡 **Accelerated H+ (14–17 fps) 14-bit Lossless RAW development:** stores 12-bit readout data in a 14-bit container for Adobe compatibility (Focus Shift excluded); real-camera brightness check is pending. Files captured on **v0.5.6 or earlier** remain incompatible with Adobe programs (use NX Studio).
- ⚠️ **H+ speed limit at 14-bit readout:** only 12-bit readout reaches 14–17 fps; 14-bit readout tops out around ~11 fps.
- ⚠️ **Editor handling of full-size cropped NEFs differs:** Lightroom Classic 15.2.1 and Adobe DNG Converter 18.5 honored the crop on v0.5.5 Retain-On files; NX Studio and darktable have not been checked for v0.5.7/v0.5.8 files.
- ⚠️ **Files captured with Retain-Off on v0.5.6 or earlier** remain as originally written (not retroactively changed).
- ⚠️ **In-camera Resize** is unavailable for `4:3`, `2.39:1` and `65:24` images.
- ⚠️ **RAW processing in camera** follows the selected crop in HX, 4:3, 2.39:1 and 65:24, with **Retain full RAW in crop** On or Off. In DX, 1:1 and 16:9 it produces the full frame when the switch was On, and the chosen area when Off (🟡).
- ⚠️ **Multiple exposure starting from a cropped HX/4:3/2.39:1/65:24 NEF** produces an FX sequence because the NEF contains the full frame (🟡); crop on a computer.
- ⚠️ **HLG RAW-only DX image with Retain full RAW On, trimmed via Retouch menu:** at `3840×2560` and `3360×2240`, the on-screen frame is larger than the saved area; choose a smaller size or crop on a computer.
- ⚠️ **Blending older pre-v0.5.7 cropped 2.39:1/65:24 JPEGs/files on a nearly full card** may under-reserve up to ~195 KB; keep free space on the card.
- ⚠️ **Pixel Shift merge requires FX image area, Lossless compression and an exFAT card.** An early version merged two sets on the owner's Zf; the updated per-group mark, I/O error reporting, 1 s idle standby release and power-off cancel are simulated only (🟡).
- ⚠️ **Wait until a Pixel Shift merge has finished before you switch the camera off.** Switching off cancels the merge.
- 🟡 **Sub-second intervals (`0.1–0.4`, `0.6–0.9` s)** are checked in simulation only; sustained real-world shot rate under load is untested.

## Display, sound, settings and modules

- ⚠️ **Battery drain while off:** Nikon's **Upload while off**, **Connect to Cloud while off** and firmware **Auto update** can wake the camera when off. Switch them off (or enable Airplane mode) when diagnosing drain.
- ⚠️ **Battery percentage** renders bare digits without a `%` symbol and cannot be added to My Menu independently (add **Battery info** instead).
- ⚠️ **Custom shutter sound** requires `SHUTTER.WAV` in the card root (48 kHz, 16-bit, stereo, max ~0.34 s, standard 44-byte header); real-speaker playback is unverified (🟡).
- ⚠️ **Electronic shutter** (d6, part of the shutter sound): in Silent mode, C15 and C30 the i menu can show Mechanical. Choose another shutter type before you go back to Nikon's firmware or an older release (🟡). See [Go back to Nikon's firmware](recovery.md#go-back-to-nikons-firmware).
- ⚠️ **Shutter sound rhythm at 20 or 25 fps:** Nikon's sound engine keeps the C15/C30 rhythm rather than matching 20/25 fps (images are unaffected).
- ⚠️ **Settings save on normal power-off.** Sudden power loss can lose recent changes. Nikon's Save/load menu settings file does not include custom keys.
- ⚠️ **Load one card module at a time.** Multiple `.wlm` modules together can trigger an error screen; remove the card and restart if needed. After a quick off→on restart before full shutdown, card modules stay inactive until the next full cycle.
- ⚠️ **Delete older single-feature `.wlm` modules** from `FENESTRA/` so features do not run twice; see [Old card modules to delete](install-and-flash.md#old-card-modules-to-delete).
- ⚠️ **AF models (`33-afmodels`) have no in-camera toggle.** To restore Nikon's models, reinstall without `af-models` or flash stock firmware.
- 🟡 **Cloud Picture Control slots 1–9** are verified in simulation only; live Nikon Imaging Cloud Wi-Fi sync has not been tested on a camera.
- 🟡 **Delete button (`36-delete-button`)** is verified in simulation only; physical button feel, control-ring lenses and real playback deletion remain untested on hardware.
- 🟡 **Shutter Shield (`42-shutter-shield`)** fixes (including single-toggle lens-change cold-boot reopen, `S2` manual recovery and Phase-3 wake-bounce prevention) are verified in simulation/`zf-qemu` only; long-term hardware cycling across all lens/adapter combinations is untested. Nikon's battery/temperature locks and certain shutter faults can still block opening.

## Open items

| Area | What happens | Status / workaround |
| --- | --- | --- |
| Slow card (Issue 13, closed) | Long H.265 recording stops early with "Recording interrupted" | 🟠 Likely card speed or FAT32 4 GB limit; use an exFAT V60+ card ([Card speed](#card-speed)) |
| C15 / C30 display | Shots remaining updates late after changing RAW compression inside C15/C30 | ⚠️ Display only; not planned |
| Interval + time-lapse video | Shots remaining can read too low for DX/16:9 RAW with Retain full RAW On | ⚠️ Display only; not planned |
| Accelerated H+ transition | Very rare window where one RAW may look ~2 stops dark if switching H+ speed to Standard at the exact moment of exposure | 🟠 Read from code only; use H+ Standard (14-bit) if concerned |
| Sub-second intervals | A display or standby change can fire a late beat immediately | ⚠️ Not seen on a camera |
| Shutter Shield | Battery/temperature locks or certain shutter faults can still prevent opening on S2 press | ⚠️ Nikon safety behavior; power cycle once lock clears |
| Custom shutter sound | Rare sound hang if firing while a C15/C30 sound is still finishing | 🟠 Seen in simulation only (window up to 0.016 s longer than stock); pause briefly after a burst |
| Cloud Picture Controls | Saved menu settings file may omit Cloud slots (same as stock Nikon) | 🟠 Needs camera check |
| Top display card module | Burst speed readout after changing C15/C30 speeds may read the old format until the downloadable `.wlm` is rebuilt; last value may persist on removal | ⚠️ / 🟠 Optional module |
| Retain full RAW race | Switching Retain full RAW Off at the exact instant of shutter release in DX/16:9/1:1 could display the frame as 3:2 | 🟠 Sub-keypress window read from code only; do not toggle mid-release |
