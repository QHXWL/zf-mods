<p align="right"><b>English</b> | <a href="log.zh-CN.md">简体中文</a></p>

# Log curves, colour spaces, and High ISO NR in Log

**MENU → Video recording menu → Video file type**. Highlight N-RAW, ProRes RAW, ProRes 422 or H.265 10-bit and press **▶** for **Tone mode**. **S-Log3** and **Log3G10** follow **N-Log**, the default Log profile for each format.

For display, use **MENU → Custom Settings menu → g Video → g11 View assist**, just before the zebra settings. For H.265 10-bit and ProRes 422 in Log, use **MENU → Video recording menu → High ISO NR** (default **Off**). [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 Tested on the owner's Zf: S-Log3 colour tagging in ProRes 422 and H.265 files, View Assist for both added Log profiles, and Round-2 NOR readback of the hardened `v0.5.2` (`LOG-R10 + C8`) build. Physical colour-chart accuracy and external NLE auto-detection of the new `v0.5.2` calibration and `2/2/1` Log3G10 signaling remain pending (🟡).

## What it does

The Zf's stock Log option is **N-Log** with BT.2020. The two added profiles each pair a curve with a colour space. In H.265 10-bit and ProRes 422 the choice changes both in the recording. In N-RAW and ProRes RAW it identifies the profile in metadata and leaves the linear RAW data unchanged.

| Log profile | Log curve | Colour space |
| --- | --- | --- |
| N-Log (stock) | N-Log | BT.2020 |
| S-Log3 | S-Log3 | S-Gamut3.Cine |
| Log3G10 | Log3G10 | REDWideGamutRGB |

This lets Zf footage drop into workflows and LUTs built for those formats, and match other cameras on the same shoot.

**The colours of S-Log3 and Log3G10 change in v0.5.7** in H.265 10-bit and ProRes 422. Up to v0.5.6 a colour table made for them was never used. Greys stay the same. New clips do not match older ones exactly, so check your grade. The new colours are calculated, not measured on a camera.

Log also gets its own **High ISO NR** level (High / Normal / Low / Off) in **H.265 10-bit** and **ProRes 422**. ProRes RAW and N-RAW stay excluded.

## How you use it

**Important:** there is no separate “Log type” row in the Video recording menu.

1. Open **Video recording menu → Video file type**.
2. Highlight a supported format (H.265 10-bit, ProRes 422, ProRes RAW, or N-RAW) and press `>` to open Nikon's **Tone mode** page.
3. Choose **N-Log**, **S-Log3**, or **Log3G10** there, alongside **SDR** and **HLG** where Nikon allows them.

<p align="center"><img src="../images/menu-file-types.png" width="420" alt="Video file type page with H.265 10-bit highlighted"></p>

*The Video file type page: highlight a format and press `>` for its Tone mode page.*

<p align="center"><img src="../images/menu-tone-mode.png" width="420" alt="Tone mode page with SDR, HLG, N-Log, S-Log3 and Log3G10"></p>

*The Tone mode page. Emulator screenshot of v0.5.7.*

Each supported format remembers its own Log profile. Switching to SDR or HLG keeps the remembered profile for next time. You cannot commit a change while recording. H.265 8-bit and H.264 have no Log.

A tone set to Log from outside the camera (a USB program, or loaded menu settings) uses the Log type you chose last, for example S-Log3, not always N-Log.

The active profile is shown by badges on the **Video file type** row in the Video recording menu (next to the codec icon), in the Video file type submenu, on the Live View display, on the disabled Picture Control tile in the movie *i* menu, and in playback labels.

**View Assist and HDMI.** View Assist for S-Log3 and Log3G10 covers the camera's own screens. An HDMI monitor can show other colours (from the code, not seen on a camera).

**High ISO NR in Log.** New in v0.5.7: with Log in H.265 10-bit or ProRes 422, **High ISO NR** in the Video recording menu sets a level that only Log uses. It is **Off** until you choose one, as Nikon records N-Log. The level for SDR and HLG is separate. If you had set a level for Log in an older version, set it again. USB programs see the SDR level while Log is active. This is checked in simulation, not yet on a camera.

## Design notes

<details>
<summary><b>Show the technical details</b></summary>

Each profile swaps in its own curve and colour conversion at recording time, without rewriting Nikon's own tables. N-Log leaves Nikon's own settings untouched.

**Gamut, curve & cache architecture (`v0.5.2` `LOG-R10 + C8`).** Each profile runs a dedicated linear gamut matrix (`M1`) after Nikon's per-unit `SNOR_USER` factory calibration trim (`0x1170B2` / `0x1170C4`), followed by its 229-knot transfer LUT, custom BT.709 packing matrix (`M2`), and, new in v0.5.7, a flat 32-sector `CPXS` table:
- **Log3G10 / REDWideGamutRGB (`C1 + C8`):** all 229 curve knots match the official RED Log3G10 Rev C formula (`2997..26894`, `~93.66..840.44` 10-bit codes, removing the earlier 24-knot `24693` plateau while retaining Zf's knot-400 middle-grey anchor at `~340.94` codes). The linear `M1` (`791, 244, -11 / -34, 1085, -27 / 7, 18, 999`, exact `1024/1024/1024` neutral row sums) transfers Nikon ZR `C 2.00`'s dedicated tone-3 RED camera-to-XYZ reference onto the Zf IMX410 sensor while preserving every individual Zf body's runtime `SNOR_USER` factory trim.
- **S-Log3 / S-Gamut3.Cine (`B`):** all 229 curve knots match the Sony S-Log3 specification (`3040..31775`), and `v0.5.2` upgrades `M1` to the analytical Zf `D65` `S-Gamut3.Cine` fit (`996, 207, -179 / 12, 1152, -140 / 37, -130, 1117`, exact `1024/1024/1024` neutral row sums, reducing peak reference residual from `19.75` to `0.46` Q10 steps).
- **CPXS sector table (descriptor-0 fix, v0.5.7 / v0.5.8):** the ISP converts with BT.601 coefficients, while the clip uses BT.709. The flat table cancels this difference. Up to v0.5.6 the code tested Picture Control row 35, which is HLG Standard. N-Log, S-Log3 and Log3G10 use row 0 (descriptor 0, ID `0x8001`), so both added profiles kept Nikon's N-Log sector table. The swap now checks descriptor 0 directly and is limited to Movie mode (`A1`), preserving the custom descriptor over the stock fixed override.
- **View Assist slots & shared hardware-state coordination (`A2.1`):** Sony S-Log3 adapts both Zf display slots closely to Nikon's native N-Log View Assist response (slot 0: ~1.80% / 44.78% / 79.48%; slot 1: ~7.90% / 51.71% / 81.50%), while RED Log3G10 uses View Assist tables taken from an earlier Zf Log project in both slots (~1.81% / 45.18% / 79.23%); they have not been checked against Nikon ZR `C 2.00`. `v0.5.2` tracks the actually uploaded hardware tables on the shared `0xA02F84A88` display cache with 4-slot CAS concurrency protection and overflow recovery.

**View Assist.** In live view, View Assist follows the Log type you selected, in the same way as the camera's own N-Log View Assist. In playback it reads a per-frame Log tag (`0x00..0x02` stored on the frame record; `0` uses the live setting for UI images or the accepted clip tag) so each clip follows its own recorded Log type, whatever is selected in the camera. An SDR clip stays SDR even if its Picture Control is named S-LOG3. This playback rule is introduced in v0.5.7/v0.5.8 and checked in simulation, not yet on a camera.

**Metadata & container signaling (`C5.1`, `D1`, `D2.1`).**
- **H.265 10-bit Log3G10 (`C5.1`):** emits Nikon ZR `C 2.00`-style `2/2/1` (`Unspecified / Unspecified / BT.709`) full-range (`video_full_range_flag = 1`) container `colr` (`nclc`) and HEVC/AVC SPS VUI signaling when incoming color index is `0`, while leaving `S-Log3` (`1/1/1`), `N-Log`, `SDR`, `HLG`, and RAW proxy streams untouched. Nikon's selector for the container tag gives only `1/1/1` or `9/18/9`.
- **QuickTime & NCTG tags (`D1`, `D2.1`):** in `H.265 10-bit`, S-Log3 clips write only the manufacturer, model and `customcolor` (`com.sony.s-log3-cine`) keys, and `Log3G10` clips only the manufacturer and model. `ProRes 422` keeps Nikon's ISO/WB block, and S-Log3 adds `customcolor` to it (`ProRes RAW` keeps Nikon's block unchanged; `ProRes RAW` and `N-RAW` get no Sony `customcolor`, since `v0.5.2`). `Log3G10` writes NCTG tone 4 (tag `0x26`) and gamut 3 (tag `0x31`), except in the 12-bit RAW files. The Picture Control names are `S-LOG3` / `RWGLOG3G10`. All muxer, NCTG, and encoder tags read a monotonic-generation clip-open snapshot (`D2.1`) synchronized with the live ISP producer anchor; when the recording descriptor is idle/zeroed, the stock NCTG descriptor guard keeps `0x8001` N-Log/stock metadata cleanly at `0` instead of leaking a stale Log selection. For 12-bit RAW formats (`N-RAW` and `ProRes RAW`), linear RAW sensor data is untouched and the Picture Control name identifies the chosen Log mode. Check the input profile in your editor before applying a transform.

**High ISO NR (`23-log-nr`).** The independent Log level is implemented in its own feature unit (`23-log-nr`), stored apart from Nikon's SDR/HLG setting (`0x06000E23`) in bits 8–9 of the Log choice word (`0x06001E3B`: `0` Off default, `1` Low, `2` Normal, `3` High). It applies only in non-RAW codecs (H.265 10-bit and ProRes 422) and uses Nikon's built-in Zf noise-reduction tables unchanged.

**`Log3G10` text row & wordmarks.** The Tone mode picker includes a dedicated `Log3G10` text row alongside Nikon's `N-Log` and `S-Log3` rows, matching Nikon ZR `C 2.00` terminology across languages, and pairs with the ZR-derived `Log3G10` badge artwork.

Settings are stored in Nikon's own settings store. They are saved when the camera powers off normally, are cleared by **Reset video recording menu** and **Reset all settings** (High ISO NR for Log goes back to Off), and are not included in NCSET exports.

</details>

## Updated in v0.5.2

- **Hardened ISP color pipeline (`A1`, `B`, `C1`, `C8`):** Movie-lever isolation, analytical Zf `S-Gamut3.Cine` `M1`, unclamped 229-knot RED `Log3G10` curve, and ZR `C 2.00` tone-3 RED camera-to-XYZ calibration transferred to Zf IMX410 while preserving per-unit `SNOR_USER` factory trim.
- **View Assist & clip metadata hardening (`A2.1`, `C5.1`, `D1`, `D2.1`):** shared `0xA02F84A88` hardware-table state tracking with 4-slot CAS concurrency, ZR-style `2/2/1` full-range BT.709 `colr` + HEVC/AVC SPS VUI on `H.265 10-bit Log3G10`, ProRes RAW Sony customcolor isolation, and monotonic-generation recording lifecycle snapshots.
- **Earlier v0.4.0 additions preserved:** S-Log3 QuickTime colour tag on rendered H.265 10-bit and ProRes 422 (ProRes 422 retains Nikon's ISO and white balance entries), S-Log3 dot badge and text picker row, full-height tone/file-type lists, and per-clip playback badges and View Assist.

## Tested so far

- On the owner's Zf: S-Log3 colour tags in ProRes 422 and H.265 files, and View Assist for both added profiles.

Computer tests covered every combination of file type and Log profile:

- The per-format choices, checked on the Live View display, the Video file type row, the movie *i* menu, the file type summary, and playback labels.
- Badge artwork, file metadata, and when High ISO NR is available in Log while recording.

## Still unknown

- Colour accuracy on a real camera. It should be checked against a chart under several white balances and exposures before anyone relies on it.
- RAW proxy behaviour.
- Editing programs, HDMI and external recorders: see [Video: not tested](../known-limits.md#video-not-tested).
- How much difference High ISO NR makes in real footage.
- Whether the stored choices survive a cold start on real hardware.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
