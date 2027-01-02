<p align="right"><b>English</b> | <a href="prores-raw.zh-CN.md">简体中文</a></p>

# ProRes RAW

**MENU → Video recording menu → Video file type → ProRes RAW 12-bit (MOV)**. Look below **N-RAW 12-bit (NEV)** and above **ProRes 422 10-bit (MOV)**.

Back in the Video recording menu, **Frame size/frame rate** defaults to `[FX] 4032x2268; 30p`. **Video quality** is directly below it and defaults to **ProRes RAW Standard**. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 ProRes RAW clips have been recorded on the owner's Zf. HQ and Standard have not been compared yet. The 12 menu choices were swept in the emulator, and the sensor tables and stop handling were checked in simulation. If saving stalls and never reports completion, further recording can remain blocked.

> [!IMPORTANT]
> **A fast card is needed.** See [Card speed](../known-limits.md#card-speed).

## What it does

ProRes RAW records 12-bit RAW video in MOV files. Two grades are offered under **Video quality**, and 12 frame sizes and rates are available across four geometries. All are at 30p, 25p or 24p only; there is no 50p/60p:

| Grade | Short name |
| --- | --- |
| ProRes RAW HQ | HQ |
| ProRes RAW Standard | STD |

| Geometry | Frame size | Frame rates |
| --- | --- | --- |
| FX 16:9 | 4032×2268 | 30p, 25p, 24p |
| DX 16:9 | 3984×2240 | 30p, 25p, 24p |
| FX 3:2 Open Gate | 4032×2688 | 30p, 25p, 24p |
| DX 3:2 Open Gate | 3984×2656 | 30p, 25p, 24p |

Nominal Open Gate budgets (30p / 25p / 24p) are about 2,647 / 2,209 / 2,127 Mbps for FX 3:2 HQ and 2,593 / 2,166 / 2,083 Mbps for DX 3:2 HQ. Standard is about two-thirds of HQ: roughly 1,765 / 1,473 / 1,418 Mbps for FX 3:2 and 1,729 / 1,445 / 1,389 Mbps for DX 3:2. For 16:9, Standard likewise scales at two-thirds of HQ. These are nominal budgets from the rate tables, not measured camera files.

## How you use it

1. Choose **Video recording menu → Video file type → ProRes RAW 12-bit (MOV)**.
2. Use **Frame size/frame rate** to choose an FX or DX size, in 16:9 or 3:2 Open Gate. The `[FX 3:2]` and `[DX 3:2]` entries are listed directly in the frame list.
3. Use **Video quality** to choose ProRes RAW HQ (`HQ`) or ProRes RAW Standard (`STD`). Standard asks for a lower data rate; HQ puts more load on the card. You can add **Video quality** to **My Menu**. It cannot be changed during recording. **Reset video recording menu** and **Reset all settings** put it back to ProRes RAW Standard.

If the camera also writes an MP4 proxy, the remaining time shown does not count its video, so the card fills a little earlier. An error while writing the proxy can also end the RAW clip (from the code, not seen on a camera).

**Electronic VR and Choose image area are always grey in ProRes RAW**, as in [N-RAW](nraw.md#how-you-use-it).

**microSD card.** N-RAW and ProRes RAW can now be recorded to the microSD card (not tested on a camera). The card must be **exFAT**. Cards of 32 GB or less are usually FAT32 and are refused, as on the SD slot. The microSD slot supports only UHS-I, up to 104 MB/s on the bus. Many RAW sizes need more than that. If the card is too slow, the recording stops; choose a smaller size or a lower frame rate.

See [3:2 Open Gate and DX framing](opengate-dx.md) for how the Open Gate rows work across formats, [ProRes 422](prores.md) for ProRes 422, and [N-RAW 12-bit](nraw.md) for 6K (up to 30p), or for DX 16:9 at 50p and 60p.

## Design notes

ProRes RAW uses its own sensor and front-end tables, kept separate from N-RAW, so switching between the two RAW formats does not disturb the other one's settings. Nikon's encoder gain compensation is changed only for clips that are neither SDR nor Log: they now get the SDR gain factor of 1.62. N-Log, S-Log3 and Log3G10 keep Nikon's Log value. The black pedestal and the curve written into each frame header are also changed. Stopping a recording uses the same shared sealed-drain stop and flush path as [ProRes 422](prores.md): the camera waits for saving to finish cleanly before reusing the space, rather than forcing a release that could corrupt the file.

## Tested so far

- On the owner's Zf: 3:2 open gate clips recorded in FX and DX.

In the emulator and in computer tests:

- A clean emulator sweep across all 12 ProRes RAW menu rows, returning to Live View with zero errors or resets.
- Host verification of the ring buffers, the sensor pairing between formats, and sealed-drain ownership and limits.

The emulator stands in for the sensor and the ProRes RAW encoder, so these checks cannot judge a recorded picture.

## Still unknown

- The 16:9 sizes marked `†` in the [size table](../features-and-menus.md), and several takes in a row.
- Pedestal, colour and exposure accuracy.
- Playback on real hardware, and whether the camera writes a small MP4 proxy for every ProRes RAW clip. If you find one, keep it with the clip.
- Editing programs, long recordings and other open points: see [Video: not tested](../known-limits.md#video-not-tested).

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
