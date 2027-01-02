<p align="right"><b>English</b> | <a href="h265-quality.zh-CN.md">简体中文</a></p>

# H.265 bitrate tiers

**MENU → Video recording menu → Video bitrate (H.265)**. Under **Video file type**, first select **H.265 10-bit (MOV)** or **H.265 8-bit (MOV)**.

The **Video quality** row between **Frame size/frame rate** and **Anamorphic desqueeze** changes to **Video bitrate (H.265)**. The default is **100%**. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 H.265 clips have been recorded on the owner's Zf, including 5.4K and 4800×3200. The bitrate steps are checked in simulation and are not yet measured on a camera. The remaining-time estimate has not been tested.

## What it does

H.265 on the Zf gives each size and frame rate a single stock bitrate. This adds five tiers, so you can record longer on a card or hand off smaller files. The tiers apply to both **H.265 8-bit (MOV)** and **H.265 10-bit (MOV)**:

| Tier | Bitrate |
| --- | --- |
| 100% | Stock |
| 80% | 80% of stock |
| 60% | 60% of stock |
| 40% | 40% of stock |
| 20% | 20% of stock |

The target rates in Mbps, at 100% and at 20%:

| Frame size | 10-bit | 8-bit |
| --- | ---: | ---: |
| 3840×2160 at 60p and 50p | 400 / 80 | 360 / 72 |
| 3840×2160 and 3840×2560 at 30p, 25p and 24p | 225 / 45 | 180 / 36 |
| 5376×3024 and 4800×3200 | 400 / 80 | 350 / 70 |

The setting does not change H.264 clips. With H.264 selected, the row is hidden in the Video recording menu and grey in **My Menu**, though you can still add it there.

## How you use it

With **H.265 8-bit (MOV)** or **H.265 10-bit (MOV)** selected as the file type, the quality row in the Video recording menu changes its name to **Video bitrate (H.265)** and shows the active percentage beside it. Choose the percentage there. It cannot be changed while recording. **Reset video recording menu** and **Reset all settings** set it back to 100%.

<p align="center"><img src="../images/menu-h265-bitrate.png" alt="Video recording menu showing Video bitrate (H.265) set to 100%"></p>

<p align="center"><sub>Emulator screenshot: the Video recording menu with Video bitrate (H.265) set to 100%.</sub></p>

## Design notes

The tiers scale the target bitrate handed to Nikon's H.265 encoder. The scaled target is the stock bitrate multiplied by the chosen percentage and rounded down — `floor(stock × tier / 5)`, where the five tiers run from the full stock rate down to one-fifth of it. This applies across all qualifying Zf H.265 rows, including the 5.4K and 4800×3200 rows, whose 100% rate is the ZR's 5.4K bitrate. Resolution, frame rate, bit depth and colour are unchanged; the encoder simply works with a smaller budget.

The scaled bitrate also feeds Nikon's remaining-time estimate, so the estimate follows your chosen tier. Labels are plain percentages, without a `★`.

## Tested so far

- On the owner's Zf: H.265 clips recorded at the normal bitrate, including 5.4K and 4800×3200.

In the emulator and in computer tests:

- Emulator menu rendering, with the row showing as **Video bitrate (H.265)** at 100%.
- Host verification of the qualifying H.265 rows at all five tiers. The 5.4K and 4800×3200 rows go through the same scaling code, but their scaled rates have not been tested on their own.
- Mutation checks, where deliberately broken values must be caught rather than slipping through.

The emulator and host suites check the menus and the bitrate arithmetic. They cannot judge the recorded picture.

## Still unknown

- Actual achieved output bitrates and picture quality on a real Zf, especially at 40% and 20%.
- Remaining-time accuracy and cold-boot persistence on hardware.
- Long recordings and other open points: see [Video: not tested](../known-limits.md#video-not-tested).

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
