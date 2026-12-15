<p align="right"><b>English</b> | <a href="opengate-dx.zh-CN.md">简体中文</a></p>

# Open Gate video in FX and DX

Choose **3:2** for extra height when you plan to crop the same shot for landscape and portrait delivery. **FX** uses the wider field of view. **DX** crops the center. Every Open Gate entry offers **30p, 25p and 24p**.

## Choose the recording area

Start in **Video recording menu → Video file type**, then open **Frame size/frame rate**. The way you choose FX or DX depends on the file type.

| File type | FX 3:2 | DX 3:2 | Where to choose FX or DX |
|---|---|---|---|
| H.265 8-bit or 10-bit | 3840 × 2560 | 3840 × 2560 | Image area → Choose image area |
| [ProRes 422](<prores.md>) | 3840 × 2560 | 3840 × 2560 | Image area → Choose image area |
| [ProRes RAW](<prores-raw.md>) | 4032 × 2688 | 3984 × 2656 | Frame size/frame rate |
| [N-RAW](<nraw.md>) | 6048 × 4032 or 4032 × 2688 | 3984 × 2656 | Frame size/frame rate |

- **H.265 and ProRes 422** require **Electronic VR → Off** for Open Gate. Select the 3840 × 2560 row and check the image area. Switching to DX narrows the view while keeping the same output dimensions.
- **RAW** lists **[FX 3:2]** and **[DX 3:2]** separately. For 50p or 60p in N-RAW, switch to the 16:9 DX row. H.264 and Full HD have no Open Gate option.

The frame badge uses **OG** or **O★** for Open Gate. Check the size and badge again after changing file types, as some 3:2 selections share a saved setting. Choose a 16:9 row to return to widescreen. [Anamorphic desqueeze](<anamorphic.md>) is independent of frame size.

## H.265 bitrate

**Video bitrate (H.265)** offers **100%, 80%, 60%, 40% and 20%** of the selected mode’s target bitrate. Both H.265 bit depths share this setting. Use 100% for the original target. Lower percentages reduce the target without changing resolution or frame rate.

## Playback and limits

Playback now reads H.265 frame dimensions from the clip, so a later change in shooting mode should preserve the original framing. The firmware also adjusts the preview for recognized 3:2 RAW clips with 1080p proxies. Check actual playback, edge focus, touch alignment, DX framing and sustained card performance on camera. Menu availability alone cannot establish recording reliability.
