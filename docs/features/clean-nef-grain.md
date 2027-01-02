<p align="right"><b>English</b> | <a href="clean-nef-grain.zh-CN.md">简体中文</a></p>

# Save grain in RAW (Clean NEF)

**Photo shooting menu → Film grain options → Save grain in RAW** is the fourth and last row, directly below Nikon's three film grain controls.

Leave it **ON** (default) to save grain settings in RAW. Choose **OFF** for a clean NEF while keeping the grain effect in JPEG and HEIF. [Menu positions](../menu-positions.md) · v0.5.8-beta3 (Beta Prerelease)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Introduced in v0.5.8. An earlier fix covered a second NEF `MakerNote 0x006B` path. Testing to date covers static analysis and emulation only. Camera testing is pending.

## What it does

Adds a **Save grain in RAW** toggle to the camera's **Film grain options** menu so you can shoot with Nikon's in-camera film grain enabled for JPEGs and HEIFs while keeping your RAW (NEF) files free of embedded film grain metadata.

- **ON** (default): Matches stock Nikon Zf behavior. Film grain settings are saved inside both NEF metadata and JPEG/HEIF output.
- **OFF**: Strips film grain metadata strictly from NEF files (XMP `crd:Grain*` tags, `MakerNote 0x006B`, and `ShotInfo 0x0091` slot-4 grain bytes) while keeping full in-camera film grain rendered on your JPEGs and HEIFs and preserving JPEG/HEIF `ShotInfo 0x0091` metadata.

The aim is that editors like Nikon NX Studio or third-party RAW converters open a clean, grain-free NEF without having to turn off film grain manually on every frame. Opening a clean NEF in NX Studio, other converters or in-camera RAW processing is untested.

## How you use it

Open **Photo Shooting Menu → Film grain options → Save grain in RAW** and toggle between **ON** (default) and **OFF**.

- **Reset:** **Reset photo shooting menu** and **Setup → Reset all settings** restore **Save grain in RAW** to **ON**.
- **My Menu:** Nikon's parent **Film grain options** page remains enrollable in **My Menu**; **Save grain in RAW** appears as the fourth row inside it.

## Design notes

- When set to **OFF**, the XMP gate skips emitting `GrainAmount`, `GrainSize`, and `GrainFrequency` only for NEF output without clearing the shared internal grain state used by JPEG and HEIF encoding.
- Both `MakerNote 0x006B` and `ShotInfo 0x0091` slot-4 zero gates check the writer mode so they run strictly for NEF files (leaving JPEG and HEIF files untouched).
- These NEF metadata gates cover normal stills only. C15/C30 burst NEFs use their own writer, which reads the same setting and removes the grain data itself.
- Included in the `controls-picctrl` modular bank.

## Not yet tested on a camera

- Live LCD/EVF rendering of the fourth row inside **Film grain options**.
- Opening **OFF** NEF files alongside JPEG/HEIF pairs in Nikon NX Studio, Lightroom, Capture One, and other RAW converters to confirm zero grain metadata remains in both normal and C15/C30 NEFs.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### Implementation summary

- **Bank:** `controls-picctrl`
- **Menu:** Extends stock **Photo Shooting Menu → Film grain options** (`PT[0x079]`) from 3 rows to 4 rows, adding inline toggle row **Save grain in RAW** (`0x5E80`).
- **Storage:** Store B DSID `0x06001E21` (bit 0: `0` = ON stock default, `1` = OFF clean NEF; bits `[31:1]` preserved across reads, toggles, and summaries). Enrolled in **Reset photo shooting menu** and **Reset all settings**.
- The `0x450` bytes at `0x40998000..0x40998450` in `W2_LO` hold the 4-row table, 4 event pointers, 16-record inline-toggle EVG and AArch64 handlers.
- **Hooks:**
  - `0x410DB3FC` — NEF XMP `crd:Grain*` emission gate (preserves scratch grain fields needed by JPEG/HEIF `ShotInfo 0x0091`).
  - `0x406EA5E4` — NEF-only `ShotInfo 0x0091` slot-4 post-copy zero gate.
  - `0x406E9BAC` and `0x406ED68C` clear the `MakerNote 0x006B` grain fields on both NEF writer paths.

### Tested so far

- **Static & Unicorn (`f45_verify`):** Verified Store B descriptor and zero ROM default, `PT[0x079]` 4-row schema and callback chain, inline toggle event handling, and 32-case Unicorn ARM64 coverage of XMP, `ShotInfo 0x0091`, and `MakerNote 0x006B` gating across NEF, JPEG, and HEIF writer states.
- **Not yet run:** Real-camera RAW/JPEG/HEIF capture verification (normal and C15/C30).

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
