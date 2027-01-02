<p align="right"><b>English</b> | <a href="prores.zh-CN.md">简体中文</a></p>

# ProRes 422

**MENU → Video recording menu → Video file type → ProRes 422 10-bit (MOV)**. Look below **ProRes RAW 12-bit (MOV)** and above the H.265 choices.

Back in the Video recording menu, **Frame size/frame rate** defaults to 3840×2160 at 30p. **Video quality** is directly below it. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 ProRes 422 HQ clips (4K and 3:2 open gate, one with the S-Log3 colour tag) and ProRes 422 LT clips (4K, 3:2 open gate, 5.4K and 4800×3200) have been recorded on the owner's Zf. 5.4K and 4800×3200 LT clips play back in the camera. One Proxy clip (4800×3200, 30p) was recorded. The 422 grade is not yet tried on a camera. Menus and stop handling were checked in simulation. The emulator cannot record ProRes. If saving stalls and never reports completion, further recording can remain blocked.

> [!IMPORTANT]
> **A fast card is needed.** See [Card speed](../known-limits.md#card-speed).

## What it does

The Zf has no ProRes of its own. This adds **ProRes 422 10-bit (MOV)** as a video file type, with four grades under **Video quality**, so you can trade data rate for file size:

| Grade | Short name | Use |
| --- | --- | --- |
| ProRes 422 HQ | HQ | Highest quality |
| ProRes 422 | 422 | Most grading work, smaller files |
| ProRes 422 LT | LT | Long takes and lighter editing |
| ProRes 422 Proxy | PRXY | Offline editing and review |

18 frame sizes and rates are available, all new: 12 in 16:9 and six in 3:2 open gate. There is no 1080p at 30p, 25p or 24p, as on Nikon's Z8 and ZR:

| Frame size | Frame rates |
| --- | --- |
| 3840×2160 (16:9) | 60p, 50p, 30p, 25p, 24p |
| 1920×1080 (16:9) | 120p, 100p, 60p, 50p |
| `[FX 3:2] 3840x2560` (3:2 open gate) | 30p, 25p, 24p |
| `[FX] 5376x3024` (5.4K, 16:9) | 30p, 25p, 24p |
| `[FX 3:2] 4800x3200` (3:2 open gate) | 30p, 25p, 24p |

## How you use it

1. Choose **Video recording menu → Video file type → ProRes 422 10-bit (MOV)**.
2. Open **Video quality** and choose a grade from the table. The main menu shows `HQ`, `422`, `LT` or `PRXY`. Proxy is the grade of the main recording. It creates no extra editing copy. The default is `HQ`. You can add **Video quality** to **My Menu**. It cannot be changed during recording. **Reset video recording menu** and **Reset all settings** restore `HQ`.
3. Choose the frame size in **Frame size/frame rate**.

The 5.4K and open gate rows are FX only. Electronic VR and the image area are greyed on them, and with a DX lens and Auto DX crop on the rows themselves are grey. See [3:2 Open Gate and DX framing](opengate-dx.md) and [5.4K video and 4800×3200 open gate](video-5k4.md). For 12-bit ProRes, see [ProRes RAW](prores-raw.md).

ProRes RAW can now also be recorded to the microSD card: see [ProRes RAW](prores-raw.md#how-you-use-it).

<p align="center"><img src="../images/menu-file-types.png" alt="Video file type list showing ProRes 422 10-bit (MOV) and the H.265 choices"></p>

<p align="center"><sub>Emulator screenshot: the Video file type list, with ProRes 422 10-bit (MOV) shown among the choices.</sub></p>

## Design notes

The grades scale the ProRes encoder budget relative to HQ. The relative values are 220 / 147 / 102 / 45 for HQ / 422 / LT / Proxy, so every grade below HQ asks for less data. Eligible 3:2 budgets are scaled further by 32/27 to cover the taller frame. At 5.4K the base data rates are those of Nikon's ZR 5.4K ProRes rows, and the grades scale them in the same way.

Files are written as standard QuickTime clips with the usual FourCC headers — `apch`, `apcn`, `apcs` and `apco` for the four grades — and camera playback recognises them. ProRes 422 and ProRes RAW share the same sealed-drain stop: stopping a recording waits for the file-saving process to finish cleanly before its space is reused. If the saving process stalls without reporting back, ownership is kept rather than forcing a release that could corrupt the file, which can block the next recording. If the buffer fills up, the tail of the audio may be dropped.

## Tested so far

- On the owner's Zf: HQ and LT clips at the sizes listed in the status line, checked from the card files.

On the host-machine test suites, because the emulator cannot record ProRes:

- The lower-rate ProRes RAW Standard table.
- The MOV file templates for all four grades.
- Open Gate buffer sizing, at 116 slots.
- Sealed-drain stop and fault-injection cases: 12 cases where saving finished late, and 6 control cases where the saving process never reported finishing, so ownership must be retained.

## Still unknown

- The 422 grade, Proxy at other sizes, and HQ at 5.4K and 4800×3200.
- Real bitrates, file closure and audio sync.
- Playback of Proxy clips on a physical camera.
- Editing programs, long recordings and other open points: see [Video: not tested](../known-limits.md#video-not-tested).

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
