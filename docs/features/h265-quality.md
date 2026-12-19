<p align="right"><b>English</b> | <a href="h265-quality.zh-CN.md">简体中文</a></p>

# H.265 bitrate tiers

Status: 🟡 H.265 clips have been recorded on a camera, including 5.4K and 4800×3200. The bitrate steps and the remaining-time hooks are checked in simulation and are not yet measured on a camera.

## What it does

H.265 on the Zf gives each size and frame rate a single stock bitrate. This adds five tiers, so you can record longer on a card or hand off smaller files. The tiers apply to both **H.265 8-bit (MOV)** and **H.265 10-bit (MOV)**:

| Tier | Bitrate |
| --- | --- |
| 100% | Stock |
| 80% | 80% of stock |
| 60% | 60% of stock |
| 40% | 40% of stock |
| 20% | 20% of stock |

## How you use it

With **H.265 8-bit (MOV)** or **H.265 10-bit (MOV)** selected as the file type, the quality row in the Video recording menu changes its name to **Video bitrate (H.265)** and shows the active percentage beside it. Choose the percentage there.

<img src="../images/v020-h265-bitrate.png" alt="Video recording menu showing Video bitrate (H.265) set to 100%">

<sub>Emulator screenshot: the Video recording menu with Video bitrate (H.265) set to 100%.</sub>

## Design notes

The tiers scale the target bitrate handed to Nikon's H.265 encoder. The scaled target is the stock bitrate multiplied by the chosen percentage and rounded down — `floor(stock × tier / 5)`, where the five tiers run from the full stock rate down to one-fifth of it. This applies across all qualifying Zf H.265 rows, including the 5.4K and 4800×3200 rows, whose 100% rate is the ZR's 5.4K bitrate. Resolution, frame rate, bit depth and colour are unchanged; the encoder simply works with a smaller budget.

The scaled bitrate also feeds Nikon's remaining-time estimate, so the estimate follows your chosen tier. Labels are plain percentages, without a `★`.

## Tested so far

All in the emulator or on the host-machine test suites:

- Emulator menu rendering, with the row showing as **Video bitrate (H.265)** at 100%.
- Host verification of the qualifying H.265 rows at all five tiers. The 5.4K and 4800×3200 rows go through the same scaling code, but their scaled rates have not been tested on their own.
- Mutation checks, where deliberately broken values must be caught rather than slipping through.

The emulator and host suites check the menus and the bitrate arithmetic. They cannot judge the recorded picture.

## Still unknown

- Actual achieved output bitrates and picture quality on a real Zf, especially at 40% and 20%.
- Long recordings at the lower tiers.
- Remaining-time accuracy and cold-boot persistence on hardware.

See also [known limits](../known-limits.md).
