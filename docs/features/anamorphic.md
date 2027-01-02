<p align="right"><b>English</b> | <a href="anamorphic.zh-CN.md">简体中文</a></p>

# Anamorphic desqueeze

**MENU → Video recording menu → Anamorphic desqueeze**. Look directly below **Video quality** (or **Video bitrate (H.265)**) and above **Vertical video rotation**. The default is **Off**. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Menu layout, ratio picker and the display and file-tag maths were checked in the earlier emulator build and in computer tests. Tap focus, the focus box, the zoom frame and clean playback of new clips came with v0.4.0, and the subject boxes, outer corner brackets, EVF top-offset alignment and HDMI exclusion with v0.5.7 / v0.5.8. They are checked in simulation, not yet on a camera.

## What it does

Anamorphic lenses squeeze a wide image onto the sensor. Without desqueeze, live view shows everyone tall and thin. The firmware reduces the height of the movie preview on the rear LCD and in both viewfinder views to restore the correct proportions. **The viewfinder picture still needs a test on a camera.**

The choices are **Off**, **1.25x**, **1.30x**, **1.33x** (exact 133/100), **1.50x**, **1.60x**, **1.80x**, and **2.00x**. It works with both 16:9 and 3:2 [Open Gate](opengate-dx.md).

On the rear screen and in both viewfinder views, the boxes and marks follow the adjusted picture in simulation, and so does tap focus on the rear screen. HDMI output and in-camera playback keep their original proportions.

When a ratio is active, the file also gets a tag with the right picture shape. The recorded pixels themselves are never resized.

| File type | Shape tag in the file |
| --- | --- |
| H.265, ProRes 422, ProRes RAW | Yes |
| H.264, N-RAW, and the MP4 proxy of N-RAW or ProRes RAW | No. Set the ratio in your editor |

## How you use it

Choose **Anamorphic desqueeze** and select the ratio marked on your lens. To add a shortcut, use **My Menu → Add items → Video recording menu → Anamorphic desqueeze**.

<p align="center"><img src="../images/menu-video.png" width="420" alt="Video recording menu with video quality and desqueeze ratio on adjacent rows"></p>

*The Video recording menu shows the desqueeze ratio below the quality setting.*

The ratio controls live view and aspect tags in supported files. You cannot change it while recording. A stored ratio has no effect in Photo mode. Choose **Off** for a spherical lens.

<p align="center"><img src="../images/menu-desqueeze.png" width="420" alt="Anamorphic desqueeze ratio list"></p>

*The desqueeze ratio list.*

## Design notes

<details>
<summary><b>Show the technical details</b></summary>

**Panel scaling and overlays.** The firmware centres the preview between black bars, on the rear LCD and in both viewfinder views. At 1.33×, a 16:9 LCD preview scales from 576 to 434 px high and a 3:2 Open Gate preview from 682 to 512 px. Rear-screen touch focus, the focus and subject boxes, the outer corner brackets (AF-area corner marks), and the zoom navigator scale vertically by `shown / native` rows. Simulations cover the boxes and marks in both viewfinder views too, but the viewfinder image and overlay alignment still need a camera check. HDMI output keeps Nikon's original frame and overlay positions.

**File aspect metadata.** Whenever a ratio is active in movie mode, the firmware writes ProRes `pasp` (`hSpacing` / `vSpacing`) for ProRes 422 and ProRes RAW, and a matching H.265 VUI SAR (`EXTENDED_SAR`, in coprime form). The MOV `tkhd` width is left at the coded width, because Nikon playback sizes its decode buffers from it. Clips recorded with this build are meant to play back in the camera without artifacts; clips recorded with older builds can still show large graphic artifacts in playback.

Settings are stored in Nikon's own settings store. They are cleared by **Reset video recording menu** and **Reset all settings** and are not included in NCSET exports.

</details>

## Tested so far

- Emulator captures of the paired menu rows and of the ratio list.
- Computer checks of all 32 combinations of N-RAW quality and desqueeze ratio, across 29 languages.
- The display-height figures and the aspect-tag values for every ratio.

## Still unknown

- How the picture lines up on a real LCD and EVF while recording, including transitions with Open Gate.
- Whether tap focus, the boxes and the zoom frame line up on a real screen and viewfinder at every ratio.
- How players and editors handle the H.265 VUI SAR tag, or portrait rotation.
- Whether the stored ratio survives a cold start on real hardware.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
