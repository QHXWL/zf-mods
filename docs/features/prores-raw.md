<p align="right"><b>English</b> | <a href="prores-raw.zh-CN.md">简体中文</a></p>

# ProRes RAW

Status: 🟡 ProRes RAW clips have been recorded on a camera. HQ and Standard have not been compared yet. The 12 menu choices were swept in the emulator, and the sensor tables and stop handling are checked in simulation. After a recording fault, ProRes RAW no longer stays blocked until restart (simulation only).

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
3. Use **Video quality** to choose ProRes RAW HQ (`HQ`) or ProRes RAW Standard (`STD`). Standard asks for a lower data rate; HQ puts more load on the card.

See [3:2 Open Gate and DX framing](opengate-dx.md) for how the Open Gate rows work across formats, [ProRes 422 grades](prores.md) for the non-RAW ProRes grades, and [N-RAW 12-bit](nraw.md) for 6K or DX 16:9 at 50p/60p.

## Design notes

ProRes RAW uses its own sensor and front-end tables, kept separate from N-RAW, so switching between the two RAW formats does not disturb the other one's settings. Nikon's own encoder gain compensation is kept. Stopping a recording uses the same shared sealed-drain stop and flush path as [ProRes 422](prores.md): the camera waits for saving to finish cleanly before reusing the space, rather than forcing a release that could corrupt the file.

## Tested so far

All in the emulator or on the host-machine test suites:

- A clean emulator sweep across all 12 ProRes RAW menu rows, returning to Live View with zero errors or resets.
- Host verification of the ring buffers, the sensor pairing between formats, and sealed-drain ownership and limits.

The emulator stands in for the sensor and the ProRes RAW encoder, so a real recorded file has not been checked.

## Still unknown

- Real recording and file closure across all four geometries, including consecutive takes, on a physical Zf.
- Real card bandwidth needed for sustained recording.
- Pedestal, colour and exposure accuracy.
- Playback and proxy behaviour on real hardware.

See also [known limits](../known-limits.md).
