<p align="right"><b>English</b> | <a href="prores-raw.zh-CN.md">简体中文</a></p>

# ProRes RAW 12-bit video

Choose **Video recording menu → Video file type → ProRes RAW 12-bit (MOV)**. This adds two quality settings and separate FX and DX frame sizes. Each size offers **30p, 25p and 24p**.

## Frame size/frame rate

| Area | 16:9 | 3:2 Open Gate |
|---|---|---|
| FX | 4032 × 2268 | 4032 × 2688 |
| DX | 3984 × 2240 | 3984 × 2656 |

Choose **[FX 3:2]** or **[DX 3:2]** directly in the frame list for [Open Gate](<opengate-dx.md>). For 6K or DX 16:9 at 50p or 60p, use [N-RAW](<nraw.md>).

## Video quality

| Option | Main menu | MOV codec tag |
|---|---|---|
| ProRes RAW HQ | `HQ` | `aprh` |
| ProRes RAW Standard | `STD` | `aprn` |

Standard is the default and targets a lower data rate. HQ puts more load on the card. The [ProRes 422](<prores.md>) grades are saved separately. You can choose a [Log curve](<log.md>) for ProRes RAW, while High ISO NR remains disabled for RAW.

## Recording limits

The firmware adjusts the FX and DX recording buffers for 3:2 and protects files that are still closing. A stalled write may prevent another recording. A full buffer can leave the last part of the audio incomplete. Physical recording duration, file integrity, proxy playback and DX crop alignment remain unverified. Check the original MOV and any proxy through the end of a short test clip.
