<p align="right"><b>English</b> | <a href="date-stamp.zh-CN.md">简体中文</a></p>

# Film-style date stamp (JPEG only)

**Photo shooting menu → Date stamp** is the third row below **RAW recording**, immediately after **H+ fps** and **C15/C30 speeds**.

Rows 1–6 select a format (default **OFF**). Row 7 cycles **Stamp color** (default **Amber**). Row 8 toggles **Film glow** (default **OFF**). [Menu positions](../menu-positions.md) · v0.5.8-beta3 (Beta Prerelease)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Introduced in v0.5.8. An earlier `zf-qemu` run verified the fix for a menu freeze and watchdog restart. Other changes include a touch guard for **Film glow** and BT.601 color palettes. Testing to date covers static analysis and emulation only. Camera testing is pending.

## What it does

Burns a classic slanted 7-segment LED film-camera date/time stamp **strictly into SDR JPEG photos** while keeping RAW (NEF) files, NEF embedded previews, HLG HEIFs, and videos completely untouched.

- **Format choices (6):** Choose date only, date with time, day with time, or **OFF**.
- **Color choices (4):** **Amber** (default), **Red**, **Yellow**, or **White**.
- **Film glow:** Optional soft optical halo around the digits (**OFF** by default).
- **Crop & orientation aware:** Scales cleanly across all 8 Zf crop modes (`FX`, `HX`, `DX`, `4:3`, `1:1`, `16:9`, `2.39:1`, `65:24`), supports both normal stills and C15/C30 bursts, and rotates upright for portrait shots when EXIF orientation metadata is active.

## How you use it

Open **Photo Shooting Menu → Date stamp**:

| Row | Option | Rendered example | Summary |
| --- | --- | --- | --- |
| 1 | **OFF** *(default)* | *(none)* | `OFF` |
| 2 | **YY MM DD** | `'26 12 29` | `YMD` |
| 3 | **YY MM DD HH:MM** | `'26 12 29 14:30` | `YMD+T` |
| 4 | **MM DD YY** | `12 29 '26` | `MDY` |
| 5 | **DD MM YY** | `29 12 '26` | `DMY` |
| 6 | **DD HH:MM** | `29 14:30` | `D+T` |
| 7 | **Stamp color** *(in-place cycler)* | **Amber** → **Red** → **Yellow** → **White** | — |
| 8 | **Film glow** *(in-place toggle)* | **OFF** / **ON** | — |

- **Pixel Shift:** **Date stamp** is grey while Pixel Shift shooting is on.
- **Touch:** the format rows, **Stamp color** and **Film glow** respond to touch (not tested on a camera).
- **Year:** the camera adds no stamp if its clock's year is outside 2000–2099.
- **My Menu:** Enrollable in **My Menu** (Category 1, Photo Shooting).
- **Reset:** **Reset photo shooting menu** and **Setup → Reset all settings** restore **OFF**, **Amber**, and **Film glow OFF**.

## Design notes

- **Strict JPEG-only protection:**
  - **RAW only:** Zero pixels modified (normal and C15/C30 bursts).
  - **RAW + JPEG:** Stamps only standalone `MAIN`/`SEC` JPEG encodes and skips `HD`/`VGA`/`THUMB` so the NEF's embedded previews remain clean.
  - **`RAW + JPEG Basic` preview sharing:** Automatically disabled whenever **Date stamp** is active so the JPEG and the NEF embedded preview do not share the same pixel buffer.
  - **Excluded sources:** HLG HEIF, retouch/in-camera RAW development, movie frame grabs, Pixel Shift records, and all video recording are skipped.
- **Buffer hygiene:** Saves the original pixels under the stamp rectangle into a temporary heap buffer, renders the stamp, runs line-granular DCache clean/invalidate, invokes the stock JPEG encoder, and then restores the original pixels and frees the buffer.
- **Orientation:** Uses the camera's orientation flag (EXIF 6/8) when auto-rotate is enabled; when auto-rotate is off, the stamp stays in landscape orientation.
- Included in the `photo-shooting` modular bank (requires `16-image-area`, `17-burst`/`18-hplus-fps`, and `30-menus`).

## Not yet tested on a camera

- Real-camera heap pool headroom for the temporary save/restore buffer under continuous shooting.
- Visual placement, size, color, and **Film glow** appearance across all 8 crop modes (`FX`, `HX`, `DX`, `4:3`, `1:1`, `16:9`, `2.39:1`, `65:24`), portrait EXIF 6/8 shots, and C15/C30 bursts.
- Confirming zero stamp leakage into NEF embedded `JpgFromRaw`, VGA, or thumbnail previews on real-camera `RAW + JPEG` and `RAW + JPEG Basic` pairs.
- Menu row rendering and **My Menu** pinning on the camera screen.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### Implementation summary

- **Bank:** `photo-shooting` (unwraps `16-image-area` encoder wrapper LR, uses `f18_photo_add`, and preserves Type-5 modal in `30-menus`).
- **Photo shooting menu → Date stamp** (`0x5C40`, My Menu proxy `0x5C50`) opens the eight-row Type-2 menu `PT[0x620]`. The first six rows (`0x5C41..0x5C46`) select the format. **Stamp color** (`0x5C47`) and **Film glow** (`0x5C48`) change in place. The original Type-5 record remains available for display modes 4 and 5.
- **Storage:** Store B DSID `0x06001E7E` (`[2:0]` format `0..5`, `[4:3]` color `0..3`, `[5]` Film glow `0..1`; ROM default `0`). Enrolled in **Reset photo shooting menu** and **Reset all settings**.
- The code, glyphs, palettes and menu tables occupy `0x40966980..0x4096E8A0` within the 44 KiB `W2` allocation.
- **BSS:** `0x0A04D83D80..0x0A04D83E80` (256 B runtime telemetry).
- **Hooks:**
  - `0x40E46170` (`JPEG_SUBMIT`) — fast-path bypass when format is `0`; strict caller allowlist (`MAIN`/`SEC`/`HD`/`VGA`/`THUMB`), quality gate (including `17-burst` per-frame `fr->qual`), save/render/restore wrapper.
  - `0x41023994` — disables `RAW + JPEG Basic` NEF preview sharing when date stamp is active.

### Tested so far

- **Static & Unicorn (`f48_verify`):** Verified Store B descriptor and zero ROM default, 20 localized strings clean across all 29 Zf font pools, `PT[0x620]` menu handlers, save/restore buffer hygiene, `RAW`-only and `RAW + JPEG` preview-share gating, and rendered glyph/orientation math in Unicorn ARM64 emulation.
- **Not yet run:** Real-camera heap headroom, burst timing, and NEF/JPEG file verification.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
