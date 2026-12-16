<p align="right"><b>English</b> | <a href="anamorphic.zh-CN.md">简体中文</a></p>

# Anamorphic desqueeze

Status: 🟢 Menu layout, ratio picker, and display and file-tag maths checked in the earlier emulator build and computer tests; v0.3.0 passed static/host replay. Never run on a real Nikon Zf.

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

**Panel-only vertical scaling.** The height of the main LCD and EVF video rectangles is adjusted to the chosen ratio and centred, with black bars filling the rest of the screen. For example, at 1.33× a 16:9 LCD preview scales from 576 to 434 px high, and a 3:2 Open Gate preview scales from 682 to 512 px. AF boxes, touch focus, and the zoom navigator are **not** remapped — they stay in Nikon's original geometry, so overlays may not line up with the desqueezed subject. HDMI output and camera playback are **not** desqueezed.

**File aspect metadata.** Whenever a ratio is active in movie mode, the firmware writes the MOV `tkhd` display width, ProRes `pasp` (`hSpacing` / `vSpacing`) for ProRes 422 and ProRes RAW, and a matching H.265 VUI SAR (`EXTENDED_SAR`, in coprime form). Note that H.265 files carry **both** the `tkhd` display width and the VUI SAR, so check that your player or editor does not desqueeze the picture twice. N-RAW (`.NEV`) files get no dedicated aspect tag.

Settings are stored in Nikon's own settings store. They are cleared by **Reset all settings** and are not included in NCSET exports.

## Tested so far

- Emulator captures of the paired menu rows and of the ratio list.
- Computer checks of all 32 combinations of N-RAW quality and desqueeze ratio, across 29 languages.
- The display-height figures and the aspect-tag values for every ratio.

## Still unknown

- How the picture lines up on a real LCD and EVF while recording, including transitions with Open Gate.
- How noticeable the AF and touch overlay offset is in real use.
- How players and editors handle the dual `tkhd` + VUI SAR tags in H.265 files, or portrait rotation.
- Whether `.NEV` files carry any usable aspect tag.
- Whether the stored ratio survives a cold start on real hardware.

See also [known limits](../known-limits.md).
