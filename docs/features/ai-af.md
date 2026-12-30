<p align="right"><b>English</b> | <a href="ai-af.zh-CN.md">简体中文</a></p>

# AI AF tuning

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 New in v0.5.8, updated in `v0.5.8-beta2` (fixed modal menu click freeze / watchdog reboot `0x00901005 → 0x0010100D` (`0x00040004`) verified live in `zf-qemu`, `0..9` AF-area enum, Sports & Vehicle presets, B1→L4 slot-switch sync, and zero-depth lead guard). Checked in static analysis and emulation only. Not yet tested on a camera.

## What it does

Brings a pure-integer EXPEED 7 AI AF tuning suite to the Nikon Zf, giving you direct control over subject selection hysteresis, scene priority, occlusion hold, part lock, PDAF depth filtering, and CV detection thresholds.

- **OFF** *(default)*: 100% stock Nikon Zf AF passthrough.
- **ON**: Activates **SubjectPolicy v2**, **`37×25` PDAF depth-shrink ROI**, **crop-aware `AfService` sensor geometry sync**, and **`CVT1` Stage-1/Stage-2 threshold tuning** (with **Birds mode exempted** by default to preserve optimized bird-detection models).

Adapted from [YCX81/z8-extended](https://github.com/YCX81/z8-extended).

## How you use it

Open **Custom Settings Menu → a Focus** (directly under **a3 Focus tracking with lock-on**) **→ AI AF tuning**:

| Row | Option | Choices | Default |
| --- | --- | --- | --- |
| 1–2 | **AI AF** *(radio switch)* | **OFF** / **ON** | **OFF** |
| 3 | **Tracking style** *(cycler)* | **Standard** / **Locked-on** / **Responsive** / **Balanced** | **Standard** |
| 4 | **Scene preset** *(cycler)* | **Auto** / **Animal** / **Portrait** / **Sports** / **Vehicle** | **Auto** |
| 5 | **Occlusion hold** *(cycler)* | **Level 1**–**Level 5** | **Level 1** |
| 6 | **Part lock** *(cycler)* | **Level 1**–**Level 5** | **Level 1** |
| 7 | **Depth range** *(cycler)* | **Level 1**–**Level 5** | **Level 1** |
| 8 | **Detection level** *(cycler)* | **Normal** / **High** / **Strict** *(Birds exempted)* | **Normal** |

- **My Menu:** Enrollable in **My Menu** (Category 3, Custom Settings).
- **Reset:** **Reset custom settings** and **Setup → Reset all settings** restore **AI AF** to **OFF** and all tuning options to their defaults.

## Design notes

- **SubjectPolicy v2 (`ZSP1`):** Pre-commit subject policy optimizer built for Zf's `29×17` focus-point grid while enforcing Nikon's `SelectionList` invariants.
- **PDAF depth-shrink ROI (`AFB1`):** Uses the `37×25` PDAF depth grid to suppress foreground distractions inside the active AF ROI.
- **Origin-preserving sensor sync (`B1L4`):** Dynamically synchronizes `AfService` sensor bounds across all 8 photo crops (`FX`, `HX`, `DX`, `4:3`, `1:1`, `16:9`, `2.39:1`, `65:24`), **5.4K**, and **Open Gate** video while preserving stock crop origins and enforcing a crop-aware tiny-eye floor (`>= 192` px when head envelope permits).
- **`CVT1` detection threshold engine:** Tunes Stage-1 pre-filter and Stage-2 track admission thresholds (`Normal` / `High` / `Strict`). **Birds mode is exempted** by default to avoid interfering with optimized Bird models.
- **Multi-feature coexistence:** Explicitly coordinates with **Single-point AF detection** and **Face priority AF** (reading the shared `'FP50'` export header).
- Runs purely in integer EL1 code with zero FP/NEON register usage.
- Included in the `focus-lens` modular bank.

## Not yet tested on a camera

- Live AF-C tracking hysteresis, occlusion hold, and part-lock behavior across real subjects.
- `37×25` PDAF depth shrink and origin-preserving L4 sensor geometry sync across all photo crops, **5.4K**, and **Open Gate** video.
- `CVT1` **Detection level** (`Normal` / `High` / `Strict`) sensitivity in the field and confirming the **Birds** exemption.
- Coexistence with **Single-point AF detection** and **Face priority AF** enabled at the same time on real hardware.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### Implementation summary

- **Bank:** `focus-lens`
- **Menu:** Adds **AI AF tuning** row (`0x5C20`, My Menu proxy `0x5C3E`) in **Custom Settings Menu → `a` Focus** (`PT[0x183]`, directly under **`a3`**), opening Type-5 modal `PT[0x622]` (8 rows: `0x5C21`/`0x5C22` OFF/ON radio rows + `0x5C23..0x5C28` in-place cyclers).
- **Storage:** Store B DSID `0x06001E73` (ROM default `0` = 100% stock passthrough). Enrolled in **Reset custom settings** and **Reset all settings**.
- **Cave:** `0x40945600..0x40952E00` (54 KiB `W2_LO`: pure integer code, `.rodata` tuning tables, and `PT[0x622]` / CSM `a` opener tables).
- **BSS:** `0x0A04D80600..0x0A04D80B80` (1,408 B: `ZSP1`, `AFB1`, `B1L4`, control cache, and `CVT1` state).
- **Hooks:**
  - `A1` `0x40FB0EE4` — `SubjectPolicy v2` pre-commit optimizer.
  - `CVT1 S1` `0x40FB67F8` — Stage-1 CV pre-filter threshold override.
  - `CVT1 S2` `0x40FB764C` — Stage-2 CV track admission threshold override.
  - `B1` `0x410B7D44` — AF-ROI & `37×25` PDAF foreground lobe shrink.
  - `L4` `0x40E00D28` — dynamic `AfService` sensor geometry sync.
- **Credits:** Adapted from [YCX81/z8-extended](https://github.com/YCX81/z8-extended).

### Tested so far

- **Static, Host ASan/UBSan & Unicorn (`f51_verify`):** Verified Store B descriptor and zero ROM default, 28 strings clean across all 29 Zf font pools, `PT[0x622]` 8-row modal, zero-FP/NEON build, `DSID == 0` stock passthrough, `ZSP1`/`AFB1`/`B1L4`/`CVT1` invariants, Birds exemption, and coexistence gates with `47` and `50` under ASan/UBSan and Unicorn AArch64 emulation.
- **Not yet run:** Real-camera AF-C tracking, crop/video L4 geometry sync, and live `CVT1` sensitivity testing.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
