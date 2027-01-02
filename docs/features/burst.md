<p align="right"><b>English</b> | <a href="burst.zh-CN.md">简体中文</a></p>

# C15/C30 speeds and RAW pre-capture

**Photo shooting menu → C15/C30 speeds** sits between **H+ fps** and **Date stamp**. Choose **15/30 fps** (default), **15/25 fps**, **15/20 fps**, **20/30 fps**, **20/25 fps** or **25/30 fps**.

Set pre-release time separately under **Custom Settings menu → d Shooting/display → d3 Pre-Release Capture options**. [Menu positions](../menu-positions.md) · v0.5.8-beta3 (Beta Prerelease)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 On the owner's Zf running v0.4.0, 305 burst RAW files (174 FX and DX files, then 131 more) carried Nikon's Flexible Color data and opened with the right profile. Earlier simulations checked the i menu and Fn bar restrictions, speed pairs, pre-release times, metadata, playback zoom, remaining-shot estimate and per-frame settings. Those changes still need a camera test (🟡).

## What it does

You can assign two frame rates from 15, 20, 25 and 30 fps to the camera's C15 and C30 release slots. There are six speed pairs:

| Pair | First slot | Second slot |
| --- | --- | --- |
| 15/30 fps | C15 | C30 |
| 15/25 fps | C15 | C25 |
| 15/20 fps | C15 | C20 |
| 20/30 fps | C20 | C30 |
| 20/25 fps | C20 | C25 |
| 25/30 fps | C25 | C30 |

The actual 20 and 25 fps cadences are 20000/1001 ≈ 19.98 fps and 25000/1001 ≈ 24.98 fps. Both **Recall shooting functions** families follow your active pair.

All six pairs and either slot use the same pre-release count calculation; C25 pre-release is not restricted to one pair. Pre-release capture works in both SDR and HLG. In HLG the speed pair, pre-release counts and badges still follow your active pair, while RAW recording and the RAW menu override stay SDR-only: HLG remains on Nikon's stock `.HIF` path. RAW, RAW+JPEG and JPEG recording are unlocked in SDR C15/C30 high-speed frame capture and pre-release bursts. On the stock camera these bursts save JPEG only.

**No Lossless RAW in C15/C30:** this firmware does not save Lossless RAW there. If your saved RAW recording setting is **Lossless**, C15/C30 shoots **High Efficiency★ (HE★)** instead, without overwriting your saved Lossless setting. Leaving C15/C30 restores Lossless automatically.

**Flexible Color profile data.** Since v0.4.0, burst RAW files carry Nikon's Flexible Color / Lightroom profile data, the same data a single shot carries. Lightroom opens a burst RAW with the profile "Camera Flexible Color", and its noise reduction follows each frame's ISO. This is tested on the owner's Zf, in files shot with a Flexible Color Picture Control and Auto ISO, including DX bursts and pre-capture.

**Lens data and NEF structure (v0.5.7 / v0.5.8).** The RAW files of C15 and C30 now carry Nikon's stock `C7D5` lens records (`f05`–`f07` for distortion, vignetting and lateral colour) and dynamic tail records (`f08`, `f0C`, `f10`–`f13`), inside a 6-SubIFD aligned NEF container. How editing programs use the lens data is not yet tested with a file from a camera. Files from v0.5.6 and older do not have it.

**Film grain and playback zoom.** Set [Save grain in RAW](clean-nef-grain.md) to **OFF** to omit the film-grain block from `ShotInfo` (`0x0091`) in C15/C30 burst NEFs. The playback zoom fix for RAW-only pre-capture publishes playback metadata (`0x406c09bc`) and restores the active-plane dimensions and `thumb_bytes`.

## How you use it

- Choose your speed pair under **Photo shooting menu → C15/C30 speeds**. The default is `15/30 fps`.
- Select C15 or C30 on the release-mode bar, which now has dedicated C25 icons and C20/C25 i-menu captions, and set **Image quality** to RAW, RAW+JPEG or JPEG as usual. The six pairs map their first slot to C15/C20/C25 and their second slot to C20/C25/C30; for example C25 can be the first slot in `25/30` or the second slot in `15/25` or `20/25`.
- Pre-release capture uses Nikon's standard **d3 Pre-Release Capture options** times (`None`, `0.3 s`, `0.5 s`, `1.0 s`), scaled automatically to the active slot's frame rate for every pair, including C25 in either slot.
- While in C15/C30, the **RAW recording** menu shows **Lossless** greyed out and highlights **High Efficiency★** if Lossless was saved. Pressing OK on High Efficiency★ leaves your saved Lossless preference untouched. Explicitly choosing **High Efficiency** updates your saved preference.
- In C15/C30, the Image area menu, the i menu and the Fn bar offer only **FX** and **DX**. The other areas are greyed. The i menu and Fn bar greying is not yet tested on a camera.
- If the quality or size dial was locked right after switching to C15/C30 in v0.5.5 or v0.5.6, that is corrected in v0.5.7 (checked in simulation, not yet on a camera).
- With Image quality set to JPEG, the **+ RAW** button adds no RAW in C15/C30, as on Nikon's firmware.
- On v0.5.5 and v0.5.6, **Image quality** and **Image size** are grey in C15 and C30 while **Hi-Res Zoom** (last row of the video recording menu) is ON, and only Normal JPEGs are saved. Set **Hi-Res Zoom** to OFF. If that row is grey, first choose 1920x1080 30p as **Frame size/frame rate**. The cause: the mod read the Hi-Res Zoom setting by mistake instead of the photo tone mode. v0.5.7 no longer does this. Until you install it, keep Hi-Res Zoom OFF.

  <p align="center"><img src="../images/menu-hi-res-zoom.png" width="420" alt="Last row of the video recording menu: Hi-Res Zoom is ON"> <img src="../images/menu-c30-quality-grey-v055.png" width="420" alt="Photo shooting menu in C30 on v0.5.5: Image quality and Image size settings are grey"></p>

  <p align="center"><sub>Emulator screenshots of v0.5.5: with Hi-Res Zoom ON, Image quality is grey in C30.</sub></p>

- With [Pixel Shift](pixelshift.md) on, your speed pair and RAW in C15/C30 are off: Nikon's 15 and 30 fps apply, and the **C15/C30 speeds** row is grey, also in **My Menu**.
- **Reset photo shooting menu** and **Reset all settings** set the speeds back to `15/30 fps`.
- The remaining-shot estimator uses the dual-card calculation right after switching to C15 or C30. If you change **RAW recording** while in C15 or C30, the number of shots left can still update late. Only the number is affected.
- Upgrading from an early two-byte preset build: distinguishable old forms `0x100` (15/25) and `0x101` (20/25) migrate to the matching pair, and other out-of-range values reset to `15/30`. Old value `0x1` (old C15=20/C30=30) cannot be distinguished from current ordinal 1 and reads as `15/25`; re-select your pair after upgrading.

## Design notes

<details>
<summary><b>Show the technical details</b></summary>

Captures High Efficiency★ (5.0 bpp, ~15.3 MB per frame) or High Efficiency (3.0 bpp, ~9.2 MB per frame) TicoRAW NEFs at the full FX frame (6048×4032 active), regardless of companion JPEG size; a DX burst RAW keeps the full frame and carries a DX crop tag, using Nikon's normal folder and file naming.

The merged Nikon MakerNote directory is placed cleanly at TIFF+8, so external tools read RAW quality and white balance accurately. The NEF header uses a 6-SubIFD aligned layout (IFD0, 6-entry SubIFD array including the optional standalone FHD preview in SubIFD[0], the RAW strip SubIFD, the 384×256 8-bit grey plane in SubIFD[3] and the two placeholder IFDs in SubIFD[4..5] expected by Zf Retouch and NX Studio, plus `C7D5` and `PreviewIFD`), with stock `C7D5` lens (`f05`–`f07`, 304 bytes) and tail (`f08`, `f0C`, `f10`–`f13`, 324 bytes) records. When Clean NEF is on, encrypted `ShotInfo` (`0x0091`) omits the grain block via the shared Clean NEF state before re-encryption. The shooting-screen quality badges match Single shooting (the shooting screen has no separate RAW compression glyph).

Strict ownership checks keep high-speed RAW buffers isolated from [Pixel Shift shooting](pixelshift.md). At submission time, each JPEG and RAW+JPEG picture stamps its own grade, star and image size into the picture record `M` (from v0.5.7 on), so changing menu settings while a burst is still being saved does not alter earlier frames in the queue. In C15/C30 only the FX and DX image areas are offered. NEFs use Policy B: standard Nikon tags describe the full FX plane (RAW 6064×4040, `CropHiSpeed` `(11,6064,4040,6064,4040,0,0)`, MakerNote `0x0045` `CropArea` `(8,4,6048,4032)` for FX and `(1040,692,3984,2656)` for DX from v0.5.7 on) and the selected crop is stored in XMP `crs:` plus `zfraw:SelectedArea`/`zfraw:CropRect`; invalid areas fail closed. The HSFC readout-8 path derives half-height LV dimensions for non-FX areas, which remain hardware-unverified.

The six-pair C15/C30 order is persisted in Nikon's native settings store (reset by Reset photo shooting menu and Reset all settings; not in NCSET). The release mode of **Recall shooting functions** is saved as the plain row number. Values saved by v0.3.x are still read correctly.

### Pipeline and evidence corrections

- **Stock C15/C30 never writes NEF.** TENC/TDEC hard-codes rate index 2 (3.0 bpp); HE (3.0 bpp) and HE★ (5.0 bpp) are only the RAW-hook output choices. TENC cfg code 5 selects the 14-bit container while the ADC input is 12-bit (the ×4 scaling model was not freshly traced). This firmware has no Lossless path there.
- **Why stock C15/C30 is JPEG-only.** It comes from the Pred 2F Image-quality lock, the `M+0x294` 1/2→3 coercion, and the absence of a RAW/NEF stage writer, not from greying the RAW recording row. Rule group `0x20` (`{7,8,9}`) with stock handler `0x405E7FF8 = !FN_RULE(0x20)` is generic feature status (Focus Shift / interval / time-lapse); predicates 7/8/9 are not release/HSFC predicates.
- **Stage-table naming.** The primary kind-3 table base is `0x0A02BE0138`; the secondary 5-slot tables are `0x0A02BD9D10` and `0x0A02BDBBD8`. `0x0A02BDA3D8` and `0x0A02BE0DF0` are step records, not base tables. The condition choosing secondary versus primary at `0x40E60FB0` remains open.
- **Black-level citation.** The black-level table is read by `0x411370C0` from `0x0A02BBC868` / `0x0A02BBB9C0` plus the SNOR blob at `+0x10E8B6`, not from `0x0A02BB9A80`.

</details>

### Known limitations

- **NEF metadata / policy B:** standard Nikon tags always describe the full FX plane. For a DX frame, the selected crop is stored in XMP `crs:` plus a deterministic `zfraw:` extension; missing or malformed XMP or too little padding fails with `-5`, and capacity overflow with `-4`. Lightroom Classic 15.2.1 on a Mac shows the right DX area for real files. NX Studio and darktable are not checked. Camera playback and embedded previews stay cropped.
- **NEF crop metadata:** an FX frame (area 0) carries no `crs:`/`zfraw:` crop block, so it matches a normal FX NEF. C15/C30 DX frames always record the full sensor strip and carry the DX crop only as an attribute (XMP `crs:` plus `zfraw:`), like Retain on.
- **Crop selection in C15/C30:** only FX and DX are offered, so no other crop reaches the burst path. DX readout at the sensor, buffers, AF and overlay geometry and the actual 15/20/25/30 fps cadence with a DX crop still need a physical Zf to confirm.
- **Decoder overlap:** the high-speed RAW path uses one shared decoder queue. If two submissions overlap (late or missing completion, or cadence faster than the decode wait), the whole outstanding group is disqualified and tracked RAW/RAW+JPEG frames are rejected with an internal `-15` error until the queue drains and an isolated completion succeeds. A permanently missing callback can keep tracked RAW writes unavailable until restart. Host tests cover the queue state machine; real camera timing is unverified.
- **Mechanical/cadence/card limits:** real release behaviour, achieved 15/20/25/30 fps cadence, card write throughput, DCF cleanup, dual-card behaviour and cold-boot persistence remain unverified on a physical Zf.
- **Pre-release timing:** only Nikon's stock four d3 values (`None`, `0.3 s`, `0.5 s`, `1.0 s`) are included; counts scale by `ceil(fps × duration / 10)`. No 0.1–1.0 s custom d3 page is part of this build.

## Tested so far

On the owner's Zf (v0.4.0), from the card files:

- 305 burst RAW files carry the Flexible Color profile data, once each, with the noise value following the ISO. DX bursts carry the profile data, then the crop.
- Every burst frame is FX or DX.
- Burst RAW files recorded as High Efficiency★.

In earlier QEMU runs (v0.2.0-lineage):

- Shooting-screen quality badges: 39 crops matching Single across all grades.
- C20/C25 captions on LCD/EVF, and Lossless → HE★ menu preservation.

In v0.3.0 host/static suites:

- 172 linked icon lookups across all 6 pairs.
- 81 reconstructed NEF headers reading as RAW (59 HE★, 22 HE).
- 702 quality combinations, 3,425 writer checks, the decode-queue/wait/held-slot suites and nearly 9 million release-rule checks.

## Still unknown

- Real mechanical/electronic release behaviour, and the actual achieved cadence at 20/25/30 fps.
- Real card write throughput and buffer depth.
- The companion JPEG files, saving to two cards, and keeping the settings over power-off on a real Zf.
- HLG speed-pair cadence, pre-release depth, and recalled-release-mode restoration on a physical Zf.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
