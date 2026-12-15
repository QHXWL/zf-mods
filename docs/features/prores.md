<p align="right"><b>English</b> | <a href="prores.zh-CN.md">简体中文</a></p>

# ProRes 422 10-bit video

Choose **Video recording menu → Video file type → ProRes 422 10-bit (MOV)**. This adds four recording grades and 12 combinations of frame size and frame rate. For 12-bit recording, see [ProRes RAW](<prores-raw.md>).

## Set the recording grade

Open **Video quality** and choose a grade. The main menu shows its short name. At the same frame size and rate, target data rates decrease from HQ to Proxy.

| Video quality | Main menu | MOV codec tag |
|---|---|---|
| ProRes 422 HQ | `HQ` | `apch` |
| ProRes 422 | `422` | `apcn` |
| ProRes 422 LT | `LT` | `apcs` |
| ProRes 422 Proxy | `PRXY` | `apco` |

**ProRes 422 Proxy** sets the quality of the main recording. Selecting it does not create an additional editing copy.

## Choose a frame size

| Frame size/frame rate | Menu frame rates |
|---|---|
| UHD 3840 × 2160 | 60p, 50p, 30p, 25p, 24p |
| Full HD 1920 × 1080 | 120p, 100p, 60p, 50p |
| Open Gate 3840 × 2560 | 30p, 25p, 24p |

For [Open Gate](<opengate-dx.md>), set **Electronic VR → Off**, choose the 3:2 row and select FX or DX under **Image area**. For [Log recording](<log.md>), choose a curve under the file type’s **Tone mode** options. High ISO NR is available in Log with this format.

## Recording limits

The firmware adjusts 3:2 recording buffers and waits for outstanding file writes before reusing them. A stalled write can still block the next recording. A full buffer can cut off the last part of the audio. Sustained recording, stop behavior and MOV integrity on real cards remain unverified. Check the final frames and audio of a short test clip.
