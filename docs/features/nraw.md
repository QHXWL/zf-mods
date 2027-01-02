<p align="right"><b>English</b> | <a href="nraw.zh-CN.md">简体中文</a></p>

# N-RAW 12-bit

**MENU → Video recording menu → Video file type → N-RAW 12-bit (NEV)**. Look at the top of the list, just above **ProRes RAW 12-bit (MOV)**.

Back in the Video recording menu, **Frame size/frame rate** defaults to `[FX] 4032x2268; 30p`. **Video quality** is directly below it and defaults to **High★**. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 N-RAW clips, including 3:2 open gate, are recorded on the owner's Zf. The four quality tiers and the rate and encoder tables are checked in simulation only. After a recording fault, N-RAW no longer stays blocked until restart (simulation only).

> [!IMPORTANT]
> **A fast card is needed.** See [Card speed](../known-limits.md#card-speed).

## What it does

N-RAW records 12-bit RAW video in standard `.NEV` files. R3D NE is not included; N-RAW here uses the standard `.NEV` form. 20 frame-size and frame-rate rows are available:

| Menu entry | Picture | Frame rates |
| --- | --- | --- |
| `[FX] 4032x2268` | 4K 16:9 | 30p, 25p, 24p (actual ~29.97p, 25p, 23.976p) |
| `[DX] 3984x2240` | 4K 16:9 | 30p, 25p, 24p |
| `[FX 3:2] 4032x2688` | 4K Open Gate | 30p, 25p, 24p |
| `[FX] 6048x3402` | 6K 16:9 | 30p, 25p, 24p |
| `[FX 3:2] 6048x4032` | 6K Open Gate | 30p, 25p, 24p |
| `[DX] 3984x2240` | 4K 16:9 | 60p, 50p |
| `[DX 3:2] 3984x2656` | 4K DX Open Gate | 30p, 25p, 24p |

For 60p or 50p, scroll past the 6K Open Gate rows to the second `[DX] 3984x2240` group. These are the only RAW choices at those rates.

The file holds a few more pixels at the edges than the menu says, for example 6060×3410 for 6048×3402. Some programs show that number.

Four quality tiers are offered under **Video quality**, in this order:

| Tier | Bits per pixel |
| --- | ---: |
| High★ | 3.0, capped at 2.5 for 6K 3:2 |
| Fine★ | 2.0 |
| Normal | 1.5 |
| Basic | 1.0 |

Nominal 16:9 rates show the scale of the choice. These are nominal budgets, not measured camera files:

| 16:9 size | High | Normal |
| --- | --- | --- |
| 6K 16:9 (30p / 25p / 24p) | 1,898 / 1,588 / 1,518 Mbps | 968 / 808 / 778 Mbps |
| FX 4K 16:9 (30p / 25p / 24p) | 858 / 728 / 698 Mbps | 448 / 378 / 368 Mbps |
| DX 4K 16:9 (60p / 50p / 30p / 25p / 24p) | 1,676 / 1,406 / 838 / 708 / 678 Mbps | 876 / 736 / 438 / 368 / 358 Mbps |

Open Gate and Fine/Basic rates scale from the coded area, the bits per pixel and the exact frame cadence. For example, 6K 3:2 at 30p is about 1,834 / 1,467 / 1,101 / 734 Mbps nominal for High★ / Fine★ / Normal / Basic.

## How you use it

1. Choose **Video recording menu → Video file type → N-RAW 12-bit (NEV)**.
2. Use **Frame size/frame rate** to choose the framing from the table above.
3. Use **Video quality** to choose High★, Fine★, Normal or Basic. The menu shows them in that order.

You can add **Video quality** to **My Menu**. It cannot be changed while recording. **Reset video recording menu** and **Reset all settings** set it back to High★. **Trim video** and **Save current frame** are grey for RAW clips.

**Electronic VR and Choose image area are always grey in N-RAW**, in 16:9 and in 3:2. This is Nikon's rule for RAW video. Choose an `[FX]` or `[DX]` frame size instead.

**microSD card.** N-RAW and ProRes RAW can now be recorded to the microSD card (not tested on a camera). The card must be **exFAT**. Cards of 32 GB or less are usually FAT32 and are refused, as on the SD slot. The microSD slot supports only UHS-I, up to 104 MB/s on the bus. Many RAW sizes need more than that. If the card is too slow, the recording stops; choose a smaller size or a lower frame rate.

**Two files for each clip.** Next to each `.NEV` file the camera writes a small MP4 proxy (1920×1080, H.264). Keep both files together. In 3:2 the proxy holds the 3:2 picture in a 16:9 frame, with a tag that gives the right shape. A program that ignores this tag shows the proxy too wide. The remaining time does not count the proxy, so the card fills a little earlier than shown. An error while writing the proxy can also end the RAW clip (from the code, not seen on a camera).

<p align="center"><img src="../images/menu-nraw-sizes.png" alt="Frame size/frame rate page for N-RAW 12-bit (NEV), showing [FX] 4032x2268 and [DX] 3984x2240 entries"></p>

<p align="center"><sub>Emulator screenshot: the Frame size/frame rate page for N-RAW, with the FX and DX 4K sizes.</sub></p>

<p align="center"><img src="../images/menu-nraw-quality.png" alt="Video quality page showing High, Fine, Normal and Basic, with High highlighted"></p>

<p align="center"><sub>Emulator screenshot: the four Video quality choices, with High★ highlighted.</sub></p>

<p align="center"><img src="../images/menu-video.png" alt="Video recording menu showing N-RAW, a 4K frame size, Video quality HIGH and Anamorphic desqueeze Off"></p>

<p align="center"><sub>Emulator screenshot: the Video recording menu with N-RAW selected, Video quality set to HIGH, and anamorphic desqueeze shown below it.</sub></p>

## Design notes

High★ and Fine★ share Nikon's upper quality class in the file, and Normal and Basic share the lower class, so playback groups them the same way Nikon groups its own tiers.

In 6K 3:2, High★ uses 2.5 bits per pixel instead of 3.0, to keep each frame inside the frame-buffer space the camera already provides. The other sizes keep the full 3.0 bits per pixel.

Remaining-time estimates take the bitrate of the tier you picked and refresh while the camera is idle, so changing tier updates the estimate without recording. Playback reads the coded height from the file itself, and checks that a companion MP4 proxy file matches the original clip.

## Tested so far

- On the owner's Zf: 6K and 3:2 open gate clips recorded.

In the emulator and in computer tests:

- Emulator menu captures on firmware 03.01.01: the paired Video recording menu, the quality picker and the frame sizes.
- 80 host rate/encoder cases covering the frame modes and quality tiers.
- 32 N-RAW grade × desqueeze pairs on the Video recording menu.
- Companion proxy pair checks for original clips and their MP4 proxies.

The emulator stands in for the sensor and the RAW encoder, so these checks cannot judge picture quality or real bitrates.

## Still unknown

- The sizes and frame rates marked `†` in the [size table](../features-and-menus.md).
- Real compressed bitrates and image quality, especially at Basic.
- File closure, proxy playback and remaining-time accuracy on real hardware.
- Editing programs, long recordings and other open points: see [Video: not tested](../known-limits.md#video-not-tested).

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
