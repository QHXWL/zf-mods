<p align="right"><b>English</b> | <a href="opengate-dx.zh-CN.md">简体中文</a></p>

# 3:2 Open Gate and DX framing

**MENU → Video recording menu → Frame size/frame rate**. First choose **Video file type**. Open Gate defaults to off. Select a 3:2 size to enable it.

For either RAW format, the first `[FX 3:2]` group follows `[DX] 3984x2240; 24p`. `[DX 3:2]` comes last. For H.265 or ProRes 422, the two `[FX 3:2]` groups sit on either side of `[FX] 5376x3024`, after 1080p. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 Open gate recording is tested on the owner's Zf (v0.5.5 or earlier): clips in N-RAW, ProRes RAW, H.265 and ProRes 422, and RAW DX 3:2 live view and recording work. The 4800×3200 rows (new in v0.5.0) record and play back on the owner's Zf in H.265 10-bit and ProRes 422 LT (see [5.4K video and 4800×3200 open gate](video-5k4.md)). The greyed electronic VR and image area, the DX lens fallback and the lens, focus and metering settings still need a camera test (🟡).

> [!IMPORTANT]
> **A fast card is needed.** See [Card speed](../known-limits.md#card-speed).

## What it does

Open gate records the taller 3:2 frame instead of only the 16:9 window, so you keep more image above and below to reframe, stabilise or crop for vertical delivery later. Selecting 16:9 again returns to widescreen.

New 3:2 Open Gate rows are added across five codecs. Every one is at 30p, 25p or 24p only. There is no 50p/60p Open Gate, no H.264 Open Gate and no DX 6K:

| File type | 3:2 frame sizes | Frame rates |
| --- | --- | --- |
| N-RAW 12-bit | `[FX 3:2] 4032x2688`, `[FX 3:2] 6048x4032`, `[DX 3:2] 3984x2656` | 30p, 25p, 24p |
| ProRes RAW 12-bit | `[FX 3:2] 4032x2688`, `[DX 3:2] 3984x2656` | 30p, 25p, 24p |
| ProRes 422 10-bit | `[FX 3:2] 3840x2560`, `[FX 3:2] 4800x3200` | 30p, 25p, 24p |
| H.265 10-bit | `[FX 3:2] 3840x2560`, `[FX 3:2] 4800x3200` | 30p, 25p, 24p |
| H.265 8-bit | `[FX 3:2] 3840x2560`, `[FX 3:2] 4800x3200` | 30p, 25p, 24p |

H.265 and ProRes 422 have FX 3:2 rows only. For RAW, FX and DX are listed as separate frame sizes.

**With a DX lens and [Auto DX crop](auto-dx-crop.md) on**, the 3:2 and 5.4K rows of H.265 and ProRes 422 are grey. If you chose one of them before, the camera records Nikon's own DX 4K instead. The badge and the i menu show the size that is recorded. The menu row still shows your choice, which comes back with an FX lens. A RAW FX row chosen before records DX 3:2 (3984×2656). This is not yet tested on a camera.

**One choice for all file types.** H.265, ProRes 422, ProRes RAW and N-RAW share one 3:2 or 5.4K choice. If you choose such a size in one file type, another file type goes back to 16:9 without 5.4K. The exception is `[FX 3:2] 4032x2688` in N-RAW and ProRes RAW: this size is selected on its own and does not clear another file type's choice.

## How you use it

Start with **Video recording menu → Video file type**, then choose the frame size:

- **N-RAW and ProRes RAW:** choose the `[FX 3:2]` or `[DX 3:2]` entry directly in **Frame size/frame rate**.
- **H.265 8-bit, H.265 10-bit and ProRes 422:** choose the `[FX 3:2] 4800×3200` or `[FX 3:2] 3840×2560` entry in **Frame size/frame rate**. These rows have their own 4.8K and 3.8K open gate badges, in two forms (OG and O★) at 30p, 25p and 24p, in the menu, live view and tile sizes.

**Electronic VR and image area are greyed on the 3:2 H.265 and ProRes 422 rows.** A 3:2 row records with electronic VR off, even if electronic VR was stored as On, and a stored DX image area records FX. Switching between the 16:9 and 3:2 rows with electronic VR on changes the settings at once. A button set to **Choose image area** is locked for video on these rows, too. In [N-RAW](nraw.md#how-you-use-it) and ProRes RAW both items are always grey, in 16:9 as well. Not yet tested on a camera.

**USB programs** can read a 3:2 or 5.4K size but cannot choose one. Choose it on the camera. Choosing 3840×2160 over USB selects the normal 16:9 size. With the lever on photo, a program sees the movie size that will be recorded, and writing it back does not change your choice. Checked in simulation, not yet on a camera.

**Lens, focus and metering.** In 3:2 video, lens correction follows the recorded size, straight lines near the top and bottom edges stay straight, the focus area layout allows the largest FX custom area (21×13), and metering covers the full frame. Not yet tested on a camera.

The 4800×3200 rows use the same open gate front end as the 3840×2560 rows, with the recording back end of [5.4K video](video-5k4.md).

Open gate combines with [anamorphic desqueeze](anamorphic.md). For H.265, see the bitrate tiers in [H.265 bitrate tiers](h265-quality.md). H.265 `3840×2560` clips recorded up to v0.5.6 have a fault at the bottom edge: see [Clips made before v0.5.7](../known-limits.md#clips-made-before-v057).

## Design notes

Open gate uses the sensor's full-height readout. For FX the active full-height frame is 6048×4032, read from the 6064×4040 sensor area. DX 3:2 is a crop taken from that full-height readout down to 3984×2656, so DX Open Gate and FX Open Gate come from the same taller readout.

Playback decides how to show a clip from the clip's own recorded dimensions, not from the shooting setting you happen to have selected later. Open gate clips play full screen in 3:2. The preview picture before you press play and the paused page use Nikon's full-screen 3:2 still layout, and open gate thumbnails in the index grid show their whole 3:2 picture, like photos. In-camera editing: Trim video and Save current frame are greyed for open gate clips, 4800×3200 included (Nikon's own message); Save consecutive frames saves frames at the clip's own size. As on Nikon's ZR and Z8, Trim and Save current frame are also greyed for RAW, ProRes and 10-bit H.265 clips. Proxy playback is scaled to fit the LCD and EVF. Your choice is saved with Nikon's normal settings and written when the camera is switched off in the usual way. **Reset video recording menu** and **Reset all settings** clear your Open Gate choice.

## Tested so far

- On the owner's Zf (v0.5.5 or earlier): open gate clips recorded in N-RAW, ProRes RAW, H.265 and ProRes 422, checked from the card files. 4800×3200 clips recorded in H.265 10-bit and ProRes 422 LT at 30p.
- In simulation and host test suites: the frame-size matrix, and the playback check that reads a clip's recorded size.

## Still unknown

- Every open gate row at every frame rate on a camera, and the 3.8K and 4.8K badges on every screen that draws them.
- Seeking, pausing and leaving a clip during playback.
- EVF and LCD framing and touch-AF alignment at 3:2.
- Full dial cycling across DX/FX Open Gate transitions on hardware. Earlier emulator dial tests saw missed rows, and a reset when crossing from DX 24p to FX 3:2 30p under the codec model, so this needs careful checking on a real body.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
