<p align="right"><b>English</b> | <a href="prores.zh-CN.md">简体中文</a></p>

# ProRes 422 grades

Status: 🟡 A ProRes 422 HQ clip, with the S-Log3 colour tag, has been recorded on a camera. The other grades are not yet tried on a camera. Menus, grade scaling and stop handling are checked in simulation; the emulator cannot record ProRes. After a recording fault, ProRes no longer stays blocked until restart (simulation only).

## What it does

The Zf records ProRes 422 in HQ only. Four grades are offered under **Video quality**, so you can trade data rate for file size:

| Grade | Short name | Use |
| --- | --- | --- |
| ProRes 422 HQ | HQ | Stock. Highest quality |
| ProRes 422 | 422 | Most grading work, smaller files |
| ProRes 422 LT | LT | Long takes and lighter editing |
| ProRes 422 Proxy | PRXY | Offline editing and review |

12 frame sizes and rates are available. The first nine are the stock 16:9 choices; the last three are the new 3:2 Open Gate choices. Note that there is no 1080p at 30p, 25p or 24p:

| Frame size | Frame rates |
| --- | --- |
| 3840×2160 (16:9) | 60p, 50p, 30p, 25p, 24p |
| 1920×1080 (16:9) | 120p, 100p, 60p, 50p |
| 3840×2560 (3:2 Open Gate) | 30p, 25p, 24p |

## How you use it

1. Choose **Video recording menu → Video file type → ProRes 422 10-bit (MOV)**.
2. Open **Video quality** and choose HQ, 422, LT or PRXY. The main menu shows the short name of the grade you picked. Proxy here is the grade of the main recording, not an extra editing copy.
3. Choose the frame size in **Frame size/frame rate**.

The 3840×2560 Open Gate rows are FX 3:2 only. Electronic VR and the image area are greyed on them, and a DX lens falls back to Nikon's DX 4K. See [3:2 Open Gate and DX framing](opengate-dx.md). For 12-bit ProRes, see [ProRes RAW](prores-raw.md).

<img src="../images/v020-video-file-types.png" alt="Video file type list showing ProRes 422 10-bit (MOV) and the H.265 choices">

<sub>Emulator screenshot: the Video file type list, with ProRes 422 10-bit (MOV) shown among the choices.</sub>

## Design notes

The grades scale the ProRes encoder budget relative to HQ. The relative values are 220 / 147 / 102 / 45 for HQ / 422 / LT / Proxy, so every grade below HQ asks for less data. Eligible 3:2 budgets are scaled further by 32/27 to cover the taller frame.

Files are written as standard QuickTime clips with the usual FourCC headers — `apch`, `apcn`, `apcs` and `apco` for the four grades — and camera playback recognises them. ProRes 422 and ProRes RAW share the same sealed-drain stop: stopping a recording waits for the file-saving process to finish cleanly before its space is reused. If the saving process stalls without reporting back, ownership is kept rather than forcing a release that could corrupt the file, which can block the next recording. If the buffer fills up, the tail of the audio may be dropped.

## Tested so far

All on the host-machine test suites, because the emulator cannot record ProRes:

- Grade scaling from HQ down to Proxy.
- The MOV file templates for all four grades.
- Open Gate buffer sizing, at 116 slots.
- Sealed-drain stop and fault-injection cases: 12 cases where saving finished late, and 6 control cases where the saving process never reported finishing, so ownership must be retained.

## Still unknown

- Whether the hardware encoder accepts all four grades cleanly on a real Zf.
- Real bitrates, file closure and audio sync.
- Playback of LT, Proxy and 3:2 clips, and sustained card speeds, on a physical camera.

See also [known limits](../known-limits.md).
