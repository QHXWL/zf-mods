<p align="right"><b>English</b> | <a href="opengate-dx.zh-CN.md">简体中文</a></p>

# 3:2 Open Gate and DX framing

Status: 🟢 Menu selection, DX cold restore and playback classifier verified in earlier QEMU and host suites; v0.3.0 passed static/host replay. Never run on a real camera.

## What it does

Open gate records the taller 3:2 frame instead of only the 16:9 window, so you keep more image above and below to reframe, stabilise or crop for vertical delivery later. Selecting 16:9 again returns to widescreen.

27 new 3:2 Open Gate rows are added across five codecs. Every one is at 30p, 25p or 24p only. There is no 50p/60p Open Gate, no H.264 Open Gate and no DX 6K:

| File type | 3:2 frame sizes | Frame rates |
| --- | --- | --- |
| N-RAW 12-bit | [FX 3:2] 6048×4032, [FX 3:2] 4032×2688, [DX 3:2] 3984×2656 | 30p, 25p, 24p |
| ProRes RAW 12-bit | [FX 3:2] 4032×2688, [DX 3:2] 3984×2656 | 30p, 25p, 24p |
| ProRes 422 10-bit | 3840×2560 (FX [3:2] or DX 3:2, depending on Image area / Auto DX) | 30p, 25p, 24p |
| H.265 10-bit | 3840×2560 (FX [3:2] or DX 3:2, depending on Image area / Auto DX) | 30p, 25p, 24p |
| H.265 8-bit | 3840×2560 (FX [3:2] or DX 3:2, depending on Image area / Auto DX) | 30p, 25p, 24p |

For H.265 and ProRes 422, FX and DX give the same recorded size, 3840×2560, but DX narrows the field of view. For RAW, FX and DX are listed as separate frame sizes.

## How you use it

Start with **Video recording menu → Video file type**, then choose the frame size:

- **N-RAW and ProRes RAW:** choose the `[FX 3:2]` or `[DX 3:2]` entry directly in **Frame size/frame rate**.
- **H.265 8-bit, H.265 10-bit and ProRes 422:** choose the `3840×2560` entry in **Frame size/frame rate**, then set **Image area** to FX or DX (including Auto DX). This decides whether the entry is treated as FX [3:2] or DX 3:2.

**Important:** H.265 and ProRes 422 Open Gate (`3840×2560`) require **electronic VR off**. With electronic VR on, the saved menu choice can still appear selected while Open Gate is inactive, so check that electronic VR is off. RAW Open Gate does not have this electronic VR gate.

Open gate combines with [anamorphic desqueeze](anamorphic.md). For H.265, see the bitrate tiers in [H.265 bitrate tiers](h265-quality.md).

## Design notes

Open gate uses the sensor's full-height readout. For FX the active full-height frame is 6048×4032, read from the 6064×4040 sensor area. DX 3:2 is a crop taken from that full-height readout down to 3984×2656, so DX Open Gate and FX Open Gate come from the same taller readout.

Playback decides how to show a clip from the clip's own recorded dimensions, not from the shooting setting you happen to have selected later. Proxy playback is scaled to fit the LCD and EVF. Your choice is saved with Nikon's normal settings and written when the camera is switched off in the usual way.

## Tested so far

All in the emulator or on the host-machine test suites:

- The emulator committed all nine DX Open Gate choices for H.265 8-bit, H.265 10-bit and ProRes 422.
- After a cold restart in the emulator, a saved DX 8-bit 24p Open Gate choice was restored correctly.
- Host suites verified the full 82-row frame-size matrix and the playback classifier that reads a clip's recorded dimensions.

## Still unknown

- Real sensor readout and recording in every Open Gate codec on a physical camera.
- Real-camera playback, including seek, pause and exit.
- EVF and LCD framing and touch-AF alignment at 3:2.
- Full dial cycling across DX/FX Open Gate transitions on hardware. Earlier emulator dial tests saw missed rows, and a reset when crossing from DX 24p to FX 3:2 30p under the codec model, so this needs careful checking on a real body.

See also [known limits](../known-limits.md).
