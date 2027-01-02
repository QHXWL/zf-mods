<p align="right"><b>English</b> | <a href="hplus-fps.zh-CN.md">简体中文</a></p>

# Continuous H+ frame rate

**Photo shooting menu → H+ fps** sits directly below **RAW recording** and above **C15/C30 speeds**.

Choose **Standard (14-bit)** (default), **14 fps**, **15 fps**, **16 fps** or **17 fps**. Select **H+** as the release mode to use the chosen rate. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 Partly tested on the owner's Zf with an earlier version: one test reached 16.8 fps. The 14-bit Lossless RAW development on accelerated H+ (introduced in v0.5.7) and the v0.5.8 fixes are checked in simulation only (🟡).

## What it does

Makes **Continuous H+** faster. For this the camera reads the sensor with 12 bits, because it cannot be read faster with 14 bits. From v0.5.7 on, the RAW is saved as a 14-bit file. Lossless compression stays lossless.

| Choice | RAW | Target |
| --- | --- | --- |
| **Standard (14-bit)** | as Nikon made it, normally 14-bit | Nikon's speed, about 11 fps |
| **14 fps** · **15 fps** · **16 fps** · **17 fps** | 12-bit read-out, saved as a 14-bit file | the chosen speed |

These are targets. One test on the owner's Zf reached 16.8 fps at 1/1000 s, and 16.2 to 16.5 fps at 1/500 s. The choices were not measured one by one.

## How you use it

1. Open **Photo shooting menu → H+ fps** and choose a speed.
2. Set the release mode to **H+** and use a shutter speed of 1/500 s or faster.

- The **H+ fps** row is grey whenever **RAW recording** is grey, and during Pixel Shift. You can add it to **My Menu**.
- While a faster speed is active, **Photo flicker reduction** is off and grey. Your own setting comes back when you leave H+.
- Single, CL, CH, self-timer, HDR overlay, video, Pixel Shift, interval timer, focus shift and time-lapse keep 14-bit and Nikon's speed.
- With a faster speed, the single RAW pictures of a **multiple exposure** are saved as 14-bit files, too. Checked in simulation. How the combined picture looks has not been tested.
- **The RAW files of 14 to 17 fps (v0.5.7 / v0.5.8):** accelerated 12-bit H+ develops Lossless RAW into a 14-bit file (and writes HE/HE★ as 14-bit as well), so Adobe programs should be able to read them. This is not yet proven with a file from a camera. Take one test picture and check its brightness before you rely on it.
- Lossless files are about 27% larger than before (one file converted on a computer). The longest Lossless burst is 16 instead of 18 pictures in RAW and 13 instead of 16 in RAW+JPEG (calculated).
- ⚠️ **Files from v0.5.6 and older do not change.** Lightroom and Adobe DNG Converter show the Lossless ones almost black and refuse High Efficiency files marked 12-bit. NX Studio can open them, as one user reported.
- **Reset photo shooting menu** and **Reset all settings** go back to **Standard (14-bit)**.

## Not yet tested on a camera

Each speed with each shutter type, and flicker reduction coming back after H+.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### What it does

Adds a **H+ fps** selector in the Photo shooting menu, with five options:

| Option | RAW depth requested / effective | Scheduler target period |
| --- | --- | --- |
| Standard (14-bit) | Stock depth request, normally 14-bit; stock logic can still select 12-bit in some modes or flags | 71 ms mechanical, 71 ms EFCS, 66 ms electronic |
| 14 fps | Temporary 12-bit effective depth | 71 ms (mechanical / EFCS / electronic) |
| 15 fps | Temporary 12-bit effective depth | 66 ms |
| 16 fps | Temporary 12-bit effective depth | 62 ms |
| 17 fps | Temporary 12-bit effective depth | 58 ms |

These are **requested scheduler periods**, not guaranteed physical frame rates. The actual period cannot be shorter than sensor readout plus downstream pipeline time plus exposure. The custom `14 fps` option sets the electronic shutter to 71 ms too, whereas `Standard (14-bit)` keeps Nikon's stock 66 ms electronic period.

#### Physical floor (important)

- **14-bit stills:** full-frame 14-bit sensor readout is 54.027 ms (4270 lines × HMAX 911 at 72 MHz). The downstream pipeline adds roughly 30.6 ms (HW-bounded sum; its internal split is unpartitioned), giving about **85.6 ms + Tv** (~11.5 fps at Tv = 1 ms, ~10.8 fps at 1/125 s). Stock 14-bit H+ already uses the 89 ms table entry; editing or requesting 71/66/62/58 ms cannot make the stock 14-bit pipeline faster.
- **12-bit H+:** full-frame 12-bit readout is 27.874 ms; with the same ~30.6 ms downstream and exposure the floor is about **58.5 ms + Tv**. A measurement on the owner's Zf reached 59.47 ms (16.81 fps) at 1/1000 s and about 60.8–61.6 ms (16.2–16.5 fps) at 1/500 s. The 17 fps / 58 ms row sits at this floor; 14–16 fps targets (71/66/62 ms) are reachable only on the temporary 12-bit path.
- Earlier card samples averaged ~72.3 ms (~13.8 fps) at 1/125 s with unrecorded settings and do not establish any option's physical rate. A 104.29 ms sample at 1/125 s labelled 14-bit Lossless also had unrecorded shutter/flicker/rate state and is only corroborative, not a controlled floor measurement.

#### RAW compression and evidence corrections

- **One encode stage, two dynamic paths.** `0x40E705DC` and `0x40E7064C` are both conditional wrappers around the same RAW encode stage `0x40E70328`, differing only in the stage bit0; Lossless versus TicoRAW is selected dynamically by `[Y+0x58] <= 2` versus `> 2`, not by two separate encoders.
- **Depth tags and linearization.** 12-bit Lossless writes `BitsPerSample=12` with the 512-knee linearization table at `0x0A02BABBAC`; 14-bit Lossless writes `BitsPerSample=14` with the 2048-knee table at `0x0A02BABBDA`. TicoRAW HE/HE★ is tagged `BitsPerSample=14` in C15/C30, even though the ADC input is 12-bit. At the 14 to 17 fps speeds of H+, files of v0.5.6 and older are tagged `BitsPerSample=12`, HE/HE★ too. From v0.5.7 on, they are all written as 14-bit files (simulation). Black level is 1008, TIFF Compression is 34713, and MakerNote `0x0093` carries 3/13/14.
- **Black-level citation.** The black-level table is read by `0x411370C0` from `0x0A02BBC868` / `0x0A02BBB9C0` plus the SNOR blob at `+0x10E8B6`, not from `0x0A02BB9A80`.
- **Timing/sample caveats.** 54.027 ms is the firmware 14-bit readout and is not interchangeable with the 52.1 ms Sony flyer value; the 104.29 ms card sample has unrecorded shutter/flicker/rate state; `0x40F1C3F4` and `0x41125850` are mid-function/conditional sites, not function entries or a “120 Hz LV VD” source; the 5108/4760 VMAX branch is not on the mechanical H+ path; the 152 versus 226 mechanical NEF count depends on unrecorded capture conditions.
- **Open inferences.** The last-hop writer at `[0x0A03CC3578+0x38]`, the `0x40F53D80` caller mapping, the internal split of the ~30.6 ms downstream budget, the normal-still TicoRAW descriptor link `M+0x2A4` → `[Y+0x58] > 2`, and the fresh MakerNote `0x0093` emitter remain untraced.

### How you use it

- Open **Photo shooting menu → H+ fps** and choose `Standard (14-bit)` or `14`–`17 fps`.
- **Saved settings and legacy migration:** Standard is stored as `0`; custom options store a tagged value (`0x00100000 + 0..3`) in the same setting (`0x06001E36`). Unmarked legacy values (`1=14-bit`, `2=12-bit`, `3=Auto`, `4=Sync` from older builds, and untagged development values) fail the tag check and are treated as **Standard** until you select an option again. This prevents a stored legacy `4` (Sync) from silently becoming 17 fps 12-bit. Reset photo shooting menu and Reset all settings also return the option to Standard. No additional DSID or reset slot is consumed.
- The saved RAW-depth setting (`0x0600040A`) is never written by this feature. Outside custom H+ the effective depth is forced to 14-bit (including movie and the protected timer modes). If an earlier build persisted the dirty 12-bit value `0x0600040A = 0`, the loaded depth mirror is normalized to 14-bit and Pixel Shift also forces 14-bit effective depth; the stored cell itself remains `0` until **Reset photo shooting menu** or **Reset all settings** restores its factory `1`.
- While an accelerated H+ rate (14–17 fps) applies, the **Photo flicker reduction** row is greyed and flicker reduction is off, without changing your saved flicker preference. It is back when you leave H+. With **Standard (14-bit)**, flicker reduction is available as in stock. Not yet tested on a camera.
- **Recall shooting functions:** a recalled release mode H+ uses the global H+ fps (`0x06001E36`, not part of the recall set) exactly like a live H+: 12-bit depth, the custom pacing triple and flicker reduction off with the lock. Nikon's depth and flicker policies already resolve the recalled release mode, so the hooks do not test recall shooting (`0x4000012C`). A recall that does not recall the release mode leaves a live custom H+ unchanged. The other override (`C+0x1c`, Nikon's `0x40000122`) still keeps depth, pacing and flicker restriction stock, and C15/C30 recalled behave as live.
- Switching away from H+ — to Single, CL, CH, movie mode, Pixel Shift, interval timer, focus shift or time-lapse — restores 14-bit effective depth and stock pacing. **Standard (14-bit)** requests the stock 14-bit depth, but downstream stock conditions (for example some mode or flag combinations) can still resolve the effective depth to 12-bit; the label/help and docs therefore describe it as a requested depth, not a guarantee.

### Design notes

The effective 12-bit depth is computed on the stack, and the three pacing cells in memory are updated with interrupts masked and an ordered store when H+ is active. For an idle, already-active H+ transition, **Standard → custom** reconciles pacing synchronously, while **custom → Standard** skips overwriting the pacing row early and lets Nikon's queued `040A` policy update the pacing row and 14-bit depth together (avoiding a race where a shot could see a stock pacing row with 12-bit depth still active). The dependent `040A`/`042F` policies are queued to Nikon's stock asynchronous arbiter refresh. The three-cell update is atomic against same-core interrupt/preemption readers; no global cross-core lock exists in the stock readers.

All five picker labels are registered as custom TIDs (including 15 fps), so the menu is consistently localized in English/Simplified Chinese/Traditional Chinese and falls back to English for other languages instead of mixing one 29-language stock TID with custom labels. The Photo summary writes the selected label TID directly into the existing text cell, and calls `bind_value` only to keep the icon cell.

During [Pixel Shift shooting](pixelshift.md), interval timer, **Focus shift shooting**, and time-lapse video sequences, the custom H+ guard excludes the feature so Nikon's stock 14-bit depth, pacing, and anti-flicker decisions apply throughout (including Focus Shift bit-depth planning). Persisted in Nikon's native settings store (reset by Reset photo shooting menu and Reset all settings; not in NCSET).

### Tested so far

- Static verifier (`validation.f18_verify` in the maintainer firmware build tree): exact linked code, tagged DSID range/legacy fallback, override (`0x40000122`) guard, normalized RawAdBits load, order-masked pacing/sync stores, picker rows/strings, summary binding helpers, labels and artwork.
- Host/Unicorn checks (when Unicorn is available): picker encode/decode with legacy values, commit setter failure preserving 0 and skipping refresh, summary cell binding, recalled-H+ passthrough and override fallback, dirty RawAdBits/Pixel Shift depth, and sync-rate Standard/custom/mixed/flicker refusal cases.
- Earlier QEMU/host suites covered scheduler depth decisions, flicker restoration on exit and picker navigation; those models are request-level only.

### Still unknown

- The actual achieved fps across mechanical, EFCS, electronic and silent shutter at fast shutter speeds (for example 1/1000 s) must be measured on a real Zf.
- Whether the camera writes the 12-bit values into the 14-bit file with the right brightness, real flicker reduction timing, recall behavior on hardware, and persistence across cold boots / Reset All remain unverified.
- The asynchronous 040A/042F refreshes depend on Nikon's arbiter worker scheduling; no hardware timing of that refresh is proven.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
