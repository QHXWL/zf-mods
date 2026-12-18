<p align="right"><b>English</b> | <a href="anamorphic.zh-CN.md">简体中文</a></p>

# Anamorphic desqueeze

Status: 🟡 Menu layout, ratio picker and the display and file-tag maths were checked in the earlier emulator build and in computer tests. Tap focus, the focus box, the zoom frame and clean playback of new clips are new in v0.4.0, built and checked in simulation, with a camera test pending.

## What it does

Anamorphic lenses squeeze a wide image onto the sensor. Without desqueeze, live view shows everyone tall and thin. This firmware vertically squeezes the movie live-view display on the LCD and EVF, so an anamorphic picture shows in its right proportions while you frame.

The ratios are **Off**, **1.25×**, **1.30×**, **1.33×** (exact 133/100), **1.50×**, **1.60×**, **1.80×**, and **2.00×**. It works with both 16:9 and 3:2 [Open Gate](opengate-dx.md).

It also writes display-aspect metadata into recorded video files whenever a ratio is active. The recorded pixels themselves are never resized.

## How you use it

Choose **Video recording menu → Anamorphic desqueeze**, which sits immediately below **Video quality**. It can also be added to My Menu. The Video recording menu shows your active video quality and desqueeze ratio side by side on adjacent rows.

![Video recording menu with video quality and desqueeze ratio on adjacent rows](../images/v020-paired.png)

*The Video recording menu: video quality and the desqueeze ratio, side by side.*

Match the ratio to the squeeze factor marked on your lens. There is no separate metadata switch: picking a ratio controls both the live-view display and the aspect tagging in the file. You cannot commit a change while recording, and a stored ratio has no effect in Photo mode — it only applies to movie live view and movie files. Choose **Off** for a spherical lens.

![Anamorphic desqueeze ratio list](../images/v020-desqueeze-ratios.png)

*The desqueeze ratio list.*

## Design notes

**Panel-only vertical scaling.** The height of the main LCD and EVF video rectangles is adjusted to the chosen ratio and centred, with black bars filling the rest of the screen. For example, at 1.33× a 16:9 LCD preview scales from 576 to 434 px high, and a 3:2 Open Gate preview scales from 682 to 512 px. On the rear screen, a tap focuses where you touch, the focus box sits on the subject and the zoom navigator frame follows the desqueezed picture. The viewfinder keeps Nikon's geometry for these. HDMI output and camera playback are **not** desqueezed.

**File aspect metadata.** Whenever a ratio is active in movie mode, the firmware writes ProRes `pasp` (`hSpacing` / `vSpacing`) for ProRes 422 and ProRes RAW, and a matching H.265 VUI SAR (`EXTENDED_SAR`, in coprime form). The MOV `tkhd` width is left at the coded width, because Nikon playback sizes its decode buffers from it. N-RAW (`.NEV`) files get no dedicated aspect tag. Clips recorded with this build are meant to play back in the camera without artifacts; clips recorded with older builds can still show large graphic artifacts in playback.

Settings are stored in Nikon's own settings store. They are cleared by **Reset all settings** and are not included in NCSET exports.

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

See also [known limits](../known-limits.md).
