<p align="right"><b>English</b> | <a href="video-5k4.zh-CN.md">简体中文</a></p>

# 5.4K video and 4800×3200 open gate

Status:

- 🟢 **5.4K (5376×3024):** H.265 10-bit and 8-bit and ProRes 422 LT clips recorded and played back on a camera. H.265 10-bit and ProRes LT were recorded at 30p, 25p and 24p.
- 🟢 **4800×3200 open gate, H.265 10-bit:** clips recorded and played back on a camera.
- 🟢 **4800×3200 open gate, ProRes 422 LT:** clips recorded and played back on a camera. ProRes 4800×3200 records with 14 frame buffers, like 5.4K; with fewer, the top and bottom halves of a frame could come from different moments.
- 🟡 **Not yet recorded on a camera:** ProRes 422 HQ, 422 and Proxy at 5376×3024 and 4800×3200, 4800×3200 in H.265 8-bit, 5376×3024 H.265 8-bit at 25p and 24p, and 4800×3200 at 25p and 24p. The badges, the i menu page, the greyed rows and the editing rules are checked in simulation only.

## What it does

Two new frame sizes sit in **Frame size/frame rate** next to Nikon's 4K rows. The 4K rows stay as they are.

| Menu | File | File types | Frame rates |
| --- | --- | --- | --- |
| `[FX] 5376×3024` (5.4K, 16:9) | 5376×3024 | H.265 8-bit, H.265 10-bit, ProRes 422 10-bit (HQ, 422, LT, Proxy) | 30p, 25p, 24p |
| `[FX 3:2] 4800×3200` (4.8K open gate) | 4800×3200 | H.265 8-bit, H.265 10-bit, ProRes 422 10-bit (HQ, 422, LT, Proxy) | 30p, 25p, 24p |

30p, 25p and 24p are 29.97p, 25p and 23.976p, as in Nikon's own rows. There is no 50p or 60p at these sizes, no H.264 and no DX version.

## How you use it

1. Choose **Video recording menu → Video file type**: H.265 8-bit, H.265 10-bit or ProRes 422 10-bit.
2. In **Frame size/frame rate**, choose a `[FX] 5376×3024` or `[FX 3:2] 4800×3200` row.
3. For ProRes 422, choose the grade in **Video quality**. For H.265, the [bitrate tiers](h265-quality.md) apply to these rows too.

The 5.4K rows show Nikon's own ZR 5.4K badges, copied pixel for pixel. The 4800×3200 rows show new 4.8K badges in the OG and O★ forms, made from Nikon's badge art. Both come at 30p, 25p and 24p in the menu, live view and tile sizes.

With the new rows, the H.265 frame size list in the i menu has 21 entries. It uses Nikon's 22-tile grid with 21 tiles.

**Electronic VR and image area are greyed on these rows.** They record FX with electronic VR off, even if electronic VR or a DX image area was stored. With a DX lens and [Auto DX crop](auto-dx-crop.md) on, the camera records Nikon's DX 4K instead.

## Playback and editing

- The camera picks how to play a clip from the clip's own size, not from the row selected now.
- 4800×3200 clips are shown like other open gate clips: full screen in 3:2, with a 3:2 preview picture before you press play.
- **Trim video** and **Save current frame** are greyed for 4800×3200 clips, as for every open gate clip. For 5.4K clips they are greyed for now.
- **Save consecutive frames** works for both. It saves frames at the clip's own size.

## Design notes

- **5.4K** uses Nikon's FX 4K sensor readout and image path. Only the output size changes, from 3840×2160 to 5376×3024. Both encoder cores record the frame in two stripes, as on Nikon's ZR. H.265 uses a record slot the Zf keeps for 8K and never uses. H.265 bitrates are the ZR's 5.4K values. ProRes uses Nikon's own 5.4K ProRes rate rows, which the Zf leaves empty, filled with the ZR's data rates and scaled by grade.
- **4800×3200** uses the open gate front end of the `[FX 3:2] 3840×2560` rows, with the 5.4K back end. Lens correction, focus area layout and metering follow the open gate rules (checked in simulation only). See [3:2 open gate](opengate-dx.md).
- 5.4K clips carry a 3840×2160 preview, as on the ZR. This is confirmed in files from a camera. 4800×3200 clips carry the 3840×2560 preview of the open gate rows.

## Tested so far

- On a camera: 5.4K clips in H.265 10-bit (30p, 25p, 24p), H.265 8-bit (30p) and ProRes 422 LT (30p, 25p, 24p) recorded and played back. 4800×3200 clips in H.265 10-bit and ProRes 422 LT (30p) recorded and played back.
- In simulation: the menus and badges, the greyed electronic VR and image area, the playback size checks for every clip size, the editing rules, and that builds without these rows are unchanged.

## Still unknown

- ProRes 422 HQ, 422 and Proxy at both sizes, H.265 8-bit at 4800×3200, 5376×3024 H.265 8-bit at 25p and 24p, and 4800×3200 at 25p and 24p.
- Long takes, card speed and heat at these sizes.
- These were not checked for the new rows: settings after power-off and after Reset all settings, HDMI output, live view zoom, transfer over USB and Wi-Fi, recall shooting functions, recording to a backup card, and the zoom and info pages in playback.

See also [known limits](../known-limits.md).
