<p align="right"><b>English</b> | <a href="nraw.zh-CN.md">简体中文</a></p>

# N-RAW 12-bit video

Choose **Video recording menu → Video file type → N-RAW 12-bit (NEV)**. The firmware adds 20 frame size and rate combinations and restores four quality settings. Use **Frame size/frame rate** for framing and **Video quality** for compression.

## Frame size and rate

| Image area | Active image | Menu frame rates |
|---|---|---|
| FX 6K 16:9 | 6048 × 3402 | 30p, 25p, 24p |
| FX 6K 3:2 | 6048 × 4032 | 30p, 25p, 24p |
| FX 4K 16:9 | 4032 × 2268 | 30p, 25p, 24p |
| FX 4K 3:2 | 4032 × 2688 | 30p, 25p, 24p |
| DX 4K 16:9 | 3984 × 2240 | 60p, 50p, 30p, 25p, 24p |
| DX 4K 3:2 | 3984 × 2656 | 30p, 25p, 24p |

For 50p or 60p select **DX 3984 × 2240**. For more height, choose a row marked **[FX 3:2]** or **[DX 3:2]**. The [Open Gate guide](<opengate-dx.md>) explains how these rows differ across formats.

## Four quality settings

| Video quality | Main menu | Target bits per pixel |
|---|---|---:|
| High★ | `HIGH` | 3.0, capped at 2.5 in 6K 3:2 |
| Fine★ | `FINE` | 2.0 |
| Normal | `NORM` | 1.5 |
| Basic | `BASC` | 1.0 |

High★ and Fine★ share a starred frame icon. Normal and Basic share the plain icon. Check the four-letter value on the Video recording menu for the exact grade. The [anamorphic ratio](<anamorphic.md>) appears directly below it.

Changing grades updates the encoder budget and recording-time estimate. The 6K 3:2 High★ cap keeps each frame within the allocated buffer. Lower grades target smaller files at the same resolution. Actual file size and sustained card speed vary.

Host tests covered all 80 combinations of frame mode and quality. Physical recording, DX framing, achieved bitrate, proxy playback and power-cycle persistence still need verification. Check a short original and its proxy before relying on a mode.
