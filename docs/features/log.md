<p align="right"><b>English</b> | <a href="log.zh-CN.md">简体中文</a></p>

# Log curves, colour spaces, and High ISO NR in Log

Status: 🟢 Confirmed on a camera: the S-Log3 colour tag in ProRes 422 and H.265 files, and View Assist for the new Log types. Colour accuracy is not measured yet. The S-Log3 dot badge, the tone page changes and the playback badges are new in v0.4.0, with a camera test pending.

## What it does

The Zf's only stock Log option is **N-Log** with BT.2020. This adds two more Log profiles next to it. A Log choice here is not only a curve: each profile is a log curve together with its own colour space, and choosing it changes both in the recording.

| Log profile | Log curve | Colour space |
| --- | --- | --- |
| N-Log (stock) | N-Log | BT.2020 |
| S-Log3 | S-Log3 | S-Gamut3.Cine |
| Log3G10 | Log3G10 | REDWideGamutRGB |

This lets Zf footage drop into workflows and LUTs built for those formats, and match other cameras on the same shoot.

It also unlocks Nikon's stock **High ISO NR** (High / Normal / Low / Off) for Log video in **H.265 10-bit** and **ProRes 422**. ProRes RAW and N-RAW stay excluded.

## How you use it

**Important:** there is no separate “Log type” row in the Video recording menu.

1. Open **Video recording menu → Video file type**.
2. Highlight a supported format (H.265 10-bit, ProRes 422, ProRes RAW, or N-RAW) and press `>` to open Nikon's **Tone mode** page.
3. Choose **N-Log**, **S-Log3**, or **Log3G10** there, alongside **SDR** and **HLG** where Nikon allows them.

![Video file type page with H.265 10-bit highlighted](../images/v020-video-file-types.png)

*The Video file type page: highlight a format and press `>` for its Tone mode page.*

Each of the four supported formats remembers its own Log choice. The default for every format is **N-Log**. Switching a format to SDR or HLG keeps your remembered Log choice for next time, and you cannot commit a change while recording.

The active profile is shown by badges on the **Video file type** row in the Video recording menu (next to the codec icon), in the Video file type submenu, on the Live View display, on the disabled Picture Control tile in the movie *i* menu, and in playback labels. With a non-RAW Log format selected, **High ISO NR** in the Video recording menu can be set to High, Normal, Low, or Off as usual.

## Design notes

Each profile swaps in its own curve and colour conversion at recording time, without rewriting Nikon's own tables. N-Log leaves Nikon's own settings untouched.

**View Assist.** With S-Log3 or Log3G10 selected, View Assist switches to that profile's conversion, both in Live View and for playback of each clip, in the same way as the camera's own N-Log View Assist.

**Metadata.** H.265 10-bit files keep Nikon's usual `1/1/1` colour flags for all three Log modes, so the profile is told apart by the tags below. The name is written into QuickTime `udta/meta` on H.265 10-bit, ProRes 422, and ProRes RAW — S-Log3 sets `com.sony.s-log3-cine` plus Nikon's own keys, and Log3G10 sets Nikon's own keys — and into Nikon's NCTG metadata and Picture Control names (`S-LOG3` / `RWGLOG3G10`). For 12-bit RAW formats (N-RAW and ProRes RAW), the RAW image data is not altered and the tone metadata stays as Nikon writes it; the Picture Control name is what tells the modes apart. Check the input profile in your editor before applying a transform.

**High ISO NR.** Only the Log lockout is lifted, and only in the non-RAW codecs (H.265 10-bit and ProRes 422). It uses Nikon's built-in Zf noise-reduction tables, unchanged.

Settings are stored in Nikon's own settings store. They are saved when the camera powers off normally, are cleared by **Reset all settings**, and are not included in NCSET exports.

## Added in v0.4.0

- **S-Log3 colour tag.** ProRes 422, ProRes RAW and H.265 10-bit clips recorded in S-Log3 carry the S-Log3 colour tag, together with Nikon's own ISO and white balance entries. This is confirmed in files from a camera for ProRes 422 and H.265. ProRes RAW has not been checked yet. N-Log and Log3G10 clips carry no S-Log3 tag, and N-RAW clips carry none either.
- **View Assist.** View Assist for the new Log types looks right on a camera.
- **Badges and pages.** S-Log3 has a dot badge like N-Log, and the tone page shows S-Log3 as text. The tone and file type pages have no help text and show their full list. In playback, each clip's badge and View Assist follow the clip, in any order. These are not yet tested on a camera.

## Tested so far

Computer tests covered every combination of file type and Log profile:

- The per-format choices, checked on the Live View display, the Video file type row, the movie *i* menu, the file type summary, and playback labels.
- Badge artwork, file metadata, and when High ISO NR is available in Log while recording.

## Still unknown

- Colour accuracy on a real camera. It should be checked against a chart under several white balances and exposures before anyone relies on it.
- How View Assist looks on the rear monitor and in the viewfinder.
- Whether editing software picks up the QuickTime and Nikon metadata tags.
- HDMI tone signalling.
- RAW proxy behaviour.
- How much difference High ISO NR makes in real footage.
- Whether the stored choices survive a cold start on real hardware.

See also [known limits](../known-limits.md).
