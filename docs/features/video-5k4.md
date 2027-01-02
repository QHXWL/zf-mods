<p align="right"><b>English</b> | <a href="video-5k4.zh-CN.md">简体中文</a></p>

# 5.4K video and 4800×3200 open gate

**MENU → Video recording menu → Frame size/frame rate**. First set **Video file type** to H.265 8-bit, H.265 10-bit or ProRes 422 10-bit (MOV).

Scroll past `[FX 3:2] 3840x2560` to the last two groups, `[FX] 5376x3024` then `[FX 3:2] 4800x3200`. Each offers 30p, 25p and 24p. The default is 3840×2160 at 30p. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status**
>
> - 🟢 **5.4K (5376×3024):** H.265 10-bit and 8-bit and ProRes 422 LT clips recorded and played back on the owner's Zf. H.265 10-bit and ProRes LT were recorded at 30p, 25p and 24p.
> - 🟢 **4800×3200 open gate, H.265 10-bit:** clips recorded and played back on the owner's Zf.
> - 🟢 **4800×3200 open gate, ProRes 422 LT:** clips recorded and played back on the owner's Zf. One Proxy clip at 30p was also recorded. ProRes 4800×3200 records with 14 frame buffers, like 5.4K; with fewer, the top and bottom halves of a frame could come from different moments.
> - 🟡 **Not yet recorded on a camera:** ProRes 422 HQ and 422 at 5376×3024 and 4800×3200, Proxy at 5376×3024, 4800×3200 in H.265 8-bit, 5376×3024 H.265 8-bit at 25p and 24p, and 4800×3200 at 25p and 24p. The badges, the i menu page, the greyed rows and the editing rules are checked in simulation only.

> [!IMPORTANT]
> **A fast card is needed.** See [Card speed](../known-limits.md#card-speed).

## What it does

Both sizes appear at the end of **Frame size/frame rate**. The standard 4K and 1080p rows stay at the top.

| Menu | File | File types | Frame rates |
| --- | --- | --- | --- |
| `[FX] 5376x3024` (5.4K, 16:9) | 5376×3024 | H.265 8-bit, H.265 10-bit, ProRes 422 10-bit (HQ, 422, LT, Proxy) | 30p, 25p, 24p |
| `[FX 3:2] 4800x3200` (4.8K open gate) | 4800×3200 | H.265 8-bit, H.265 10-bit, ProRes 422 10-bit (HQ, 422, LT, Proxy) | 30p, 25p, 24p |

30p, 25p and 24p are 29.97p, 25p and 23.976p, as in Nikon's own rows. There is no 50p or 60p at these sizes, no H.264 and no DX version.

## How you use it

<p align="center"><img src="../images/menu-new-sizes.png" width="420" alt="Frame sizes for H.265 10-bit with 3840x2560, 5376x3024 and 4800x3200"> <img src="../images/menu-new-sizes-2.png" width="420" alt="Frame sizes for H.265 10-bit with 3840x2560, 5376x3024 and 4800x3200"></p>

<p align="center"><sub>Emulator screenshots of the added H.265 sizes.</sub></p>

1. Choose **Video recording menu → Video file type**: H.265 8-bit, H.265 10-bit or ProRes 422 10-bit.
2. In **Frame size/frame rate**, choose a `[FX] 5376x3024` or `[FX 3:2] 4800x3200` row.
3. For ProRes 422, choose the grade in **Video quality**. For H.265, the [bitrate tiers](h265-quality.md) apply to these rows too.

The 5.4K rows show Nikon's own ZR badges for this size, copied pixel for pixel. They read 3024. The 4800×3200 rows show new 4.8K badges in the OG and O★ forms, made from Nikon's badge art. Both come at 30p, 25p and 24p in the menu, live view and tile sizes.

With the new rows, the H.265 frame size list in the i menu has 21 entries. It uses Nikon's 22-tile grid with 21 tiles.

**Electronic VR and image area are greyed on these rows.** They record FX with electronic VR off, even if electronic VR or a DX image area was stored. A button set to **Choose image area** is locked for video on these rows, too. With a DX lens and Auto DX crop on, the rows themselves are grey. For this case, for USB programs and for the one choice shared by all file types, see [3:2 Open Gate and DX framing](opengate-dx.md#what-it-does).

## Playback and editing

- The camera picks how to play a clip from the clip's own size, not from the row selected now.
- 4800×3200 clips are shown like other open gate clips: full screen in 3:2, with a 3:2 preview picture before you press play.
- **Trim video** and **Save current frame** are greyed for 4800×3200 clips, as for every open gate clip. For 5.4K clips they are greyed for now.
- **Save consecutive frames** works for both. It saves frames at the clip's own size.

For a playback problem, record the codec, bit depth, frame rate, previous clip size and [package hash](../../RELEASE-HASHES.txt). Check the same file in an independent player. A split visible there points to the recording. A problem seen only when switching sizes on the camera calls for a separate playback test. The successful 4800×3200 ProRes LT test used the v0.5.0 build with 14 recording buffers.

## Design notes

- **5.4K** uses Nikon's FX 4K sensor readout and image path. Only the output size changes, from 3840×2160 to 5376×3024. Both encoder cores record the frame in two stripes, as on Nikon's ZR. H.265 uses a record slot the Zf keeps for 8K and never uses. H.265 bitrates are the ZR's 5.4K values. ProRes uses Nikon's own 5.4K ProRes rate rows, which the Zf leaves empty, filled with the ZR's data rates and scaled by grade.
- **4800×3200** uses the open gate front end of the `[FX 3:2] 3840×2560` rows, with the 5.4K back end. Lens correction, focus area layout and metering follow the open gate rules (checked in simulation only). See [3:2 open gate](opengate-dx.md).
- 5.4K clips carry a 3840×2160 preview, as on the ZR. This is confirmed in files from a camera. 4800×3200 clips carry the 3840×2560 preview of the open gate rows.

## Tested so far

- On the owner's Zf: 5.4K clips in H.265 10-bit (30p, 25p, 24p), H.265 8-bit (30p) and ProRes 422 LT (30p, 25p, 24p) recorded and played back. 4800×3200 clips in H.265 10-bit and ProRes 422 LT (30p) recorded and played back.
- In simulation: the menus and badges, the greyed electronic VR and image area, the playback size checks for every clip size, the editing rules, and that builds without these rows are unchanged.

## Still unknown

- The formats marked as not yet recorded at the top of this page.
- Long takes, HDMI and other open points: see [Video: not tested](../known-limits.md#video-not-tested).

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
