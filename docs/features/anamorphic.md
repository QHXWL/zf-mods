<p align="right"><b>English</b> | <a href="anamorphic.zh-CN.md">简体中文</a></p>

# Anamorphic desqueeze

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Menu layout, ratio picker and the display and file-tag maths were checked in the earlier emulator build and in computer tests. Tap focus, the focus box, the zoom frame and clean playback of new clips are new in v0.4.0, built and checked in simulation, with a camera test pending.

## What it does

Anamorphic lenses squeeze a wide image onto the sensor. Without desqueeze, live view shows everyone tall and thin. This firmware vertically squeezes the movie live-view display on the LCD and EVF, so an anamorphic picture shows in its right proportions while you frame.

The ratios are **Off**, **1.25×**, **1.30×**, **1.33×** (exact 133/100), **1.50×**, **1.60×**, **1.80×**, and **2.00×**. It works with both 16:9 and 3:2 [Open Gate](opengate-dx.md).

It also writes display-aspect metadata into recorded video files whenever a ratio is active. The recorded pixels themselves are never resized.

## How you use it

Choose **Video recording menu → Anamorphic desqueeze**, which sits immediately below **Video quality**. It can also be added to My Menu. The Video recording menu shows your active video quality and desqueeze ratio side by side on adjacent rows.

<p align="center"><img src="../images/menu-video.png" width="420" alt="Video recording menu with video quality and desqueeze ratio on adjacent rows"></p>

*The Video recording menu: video quality and the desqueeze ratio, side by side.*

Match the ratio to the squeeze factor marked on your lens. There is no separate metadata switch: picking a ratio controls both the live-view display and the aspect tagging in the file. You cannot commit a change while recording, and a stored ratio has no effect in Photo mode — it only applies to movie live view and movie files. Choose **Off** for a spherical lens.

<p align="center"><img src="../images/menu-desqueeze.png" width="420" alt="Anamorphic desqueeze ratio list"></p>

*The desqueeze ratio list.*

## Design notes

<details>
<summary><b>Show the technical details</b></summary>

**Panel scaling and overlays.** The firmware adjusts the height of the LCD and EVF movie image and centres it between black bars. At 1.33×, a 16:9 LCD preview scales from 576 to 434 px high and a 3:2 Open Gate preview from 682 to 512 px. Rear-screen touch focus, the focus box and the zoom navigator use adjusted coordinates. Tests of the drawing code also show changes to the navigator in both EVF sizes. A separate external overlay pass can use the same coordinates. These tests do not establish what reaches an HDMI monitor. Desqueeze targets live view and leaves in-camera playback unchanged.

**File aspect metadata.** Whenever a ratio is active in movie mode, the firmware writes ProRes `pasp` (`hSpacing` / `vSpacing`) for ProRes 422 and ProRes RAW, and a matching H.265 VUI SAR (`EXTENDED_SAR`, in coprime form). The MOV `tkhd` width is left at the coded width, because Nikon playback sizes its decode buffers from it. N-RAW (`.NEV`) files get no dedicated aspect tag. Clips recorded with this build are meant to play back in the camera without artifacts; clips recorded with older builds can still show large graphic artifacts in playback.

Settings are stored in Nikon's own settings store. They are cleared by **Reset all settings** and are not included in NCSET exports.

</details>

## Tested so far

- Emulator captures of the paired menu rows and of the ratio list.
- Computer checks of all 32 combinations of N-RAW quality and desqueeze ratio, across 29 languages.
- The display-height figures and the aspect-tag values for every ratio.

## Still unknown

- How the picture lines up on a real LCD and EVF while recording, including transitions with Open Gate.
- Whether tap focus, the focus box and the zoom frame line up on a real rear screen at every ratio.
- How players and editors handle the H.265 VUI SAR tag, or portrait rotation.
- Whether `.NEV` files carry any usable aspect tag.
- Whether the stored ratio survives a cold start on real hardware.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
