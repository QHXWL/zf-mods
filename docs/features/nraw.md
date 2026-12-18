<p align="right"><b>English</b> | <a href="nraw.zh-CN.md">简体中文</a></p>

# N-RAW 12-bit

Status: 🟢 N-RAW clips, including 3:2 open gate, are recorded on a camera. The four quality tiers and the rate and encoder tables are checked in simulation only. After a recording fault, N-RAW no longer stays blocked until restart (simulation only).

## What it does

N-RAW records 12-bit RAW video in standard `.NEV` files. R3D NE is not included; N-RAW here uses the standard `.NEV` form. 20 frame-size and frame-rate rows are available:

| Menu entry | Recorded size | Frame rates |
| --- | --- | --- |
| [FX] 6048×3402 | 6K 16:9 | 30p, 25p, 24p (actual ~29.97p, 25p, 23.976p) |
| [FX 3:2] 6048×4032 | 6K Open Gate | 30p, 25p, 24p |
| [FX] 4032×2268 | 4K 16:9 | 30p, 25p, 24p |
| [FX 3:2] 4032×2688 | 4K Open Gate | 30p, 25p, 24p |
| [DX] 3984×2240 | 4K 16:9 | 60p, 50p, 30p, 25p, 24p |
| [DX 3:2] 3984×2656 | 4K DX Open Gate | 30p, 25p, 24p |

The DX 3984×2240 row is the only 50p/60p RAW choice. There is no 6K 50p/60p and no DX 3:2 50p/60p.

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

<img src="../images/v020-nraw-frame-sizes.png" alt="Frame size/frame rate page for N-RAW 12-bit (NEV), showing [FX] 4032x2268 and [DX] 3984x2240 entries">

<sub>Emulator screenshot: the Frame size/frame rate page for N-RAW, with FX 4K and DX 4K entries highlighted in turn.</sub>

<img src="../images/v020-savedgrade.png" alt="Video quality page showing High, Fine, Normal and Basic, with Fine highlighted">

<sub>Emulator screenshot: the four Video quality choices, with Fine★ highlighted.</sub>

<img src="../images/v020-paired.png" alt="Video recording menu showing N-RAW, a 4K frame size, Video quality FINE and Anamorphic desqueeze 1.33x">

<sub>Emulator screenshot: the Video recording menu with N-RAW selected, Video quality set to FINE, and anamorphic desqueeze shown below it.</sub>

## Design notes

High★ and Fine★ share Nikon's upper quality class in the file, and Normal and Basic share the lower class, so playback groups them the same way Nikon groups its own tiers.

In 6K 3:2, High★ uses 2.5 bits per pixel instead of 3.0, to keep each frame inside the frame-buffer space the camera already provides. The other sizes keep the full 3.0 bits per pixel.

Remaining-time estimates take the bitrate of the tier you picked and refresh while the camera is idle, so changing tier updates the estimate without recording. Playback reads the coded height from the file itself, and checks that a companion MP4 proxy file matches the original clip.

## Tested so far

All in the emulator or on the host-machine test suites:

- Emulator menu captures on firmware 03.01.01: the paired Video recording menu, the quality picker and the frame sizes.
- 80 host rate/encoder cases covering the frame modes and quality tiers.
- 32 N-RAW grade × desqueeze pairs on the Video recording menu.
- Companion proxy pair checks for original clips and their MP4 proxies.

The emulator stands in for the sensor and the RAW encoder, so picture quality and real compressed bitrates cannot be judged from these checks.

## Still unknown

- Real sensor readout at 6K, 4K and Open Gate on a physical camera.
- Real compressed bitrates and image quality, especially at Basic.
- Sustained card write speed and heat on long recordings.
- File closure, proxy playback and remaining-time accuracy on real hardware.

See also [known limits](../known-limits.md).
