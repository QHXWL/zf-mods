<p align="right"><b>English</b> | <a href="face-priority.zh-CN.md">简体中文</a></p>

# Face priority AF & registered face recognition

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 New in v0.5.8, updated in `v0.5.8-beta2` (fixed modal menu click freeze / watchdog reboot `0x00901005 → 0x0010100D` (`0x00040004`) verified live in `zf-qemu`, 6-block residual ReLU, `sh>0`, `SS+0x159C=0` coexistence, Wide-S enable, `1.20×` ROI, and `0-diff` parity vs upstream `YCX81/z8-extended`). Checked in static analysis and emulation only. Not yet tested on a camera.

## What it does

Adds deterministic multi-face priority selection in **People AF** — choosing the **leftmost**, **rightmost**, **largest**, or a **registered face** (up to 8 slots) — with anti-flicker hysteresis and automatic yield when you switch subjects manually.

- Spatial modes (**Leftmost**, **Rightmost**, **Largest**) use **zero extra heap memory, zero worker threads, and zero SD card access**.
- **Registered face** mode optionally runs a pure-integer INT8 face Re-ID worker using user-supplied model files on the SD card. **No model weights are bundled** with the firmware; when weights are absent, Re-ID disables itself cleanly and immediately frees its temporary workspace with zero RAM leak.

Adapted from [BCLWC/Z502-Patch](https://github.com/BCLWC/Z502-Patch).

## How you use it

Open **Custom Settings Menu → a Focus** (directly under **a8 Limit AF-area mode selection** / **Single-point AF detection**) **→ Face priority AF**:

| Row | Option | Summary / behavior |
| --- | --- | --- |
| 1 | **OFF** *(default)* | `OFF` — stock Nikon Zf People AF behavior. |
| 2 | **Leftmost face** | `Left` — prioritizes the leftmost detected face. |
| 3 | **Rightmost face** | `Right` — prioritizes the rightmost detected face. |
| 4 | **Largest face** | `Max` — prioritizes the largest detected face by area. |
| 5 | **Registered face** | `VIP` — matches and prioritizes the selected registered face slot (requires SD weights). |
| 6 | **Priority slot** *(in-place cycler)* | **Face 1**–**Face 8** (populated slots show `*`, e.g., `Face 1 *`). |
| 7 | **Face registration** *(action)* | Arms one-shot enrollment of the current face into the selected slot (`Idle` / `Ready` / `Saved` / `No card`). |
| 8 | **Clear current face** *(action)* | Clears the selected slot and updates the gallery file (`Cleared`). |
| 9 | **Clear all faces** *(action)* | Clears all 8 registered face slots and updates the gallery file. |

- **My Menu:** Enrollable in **My Menu** (Category 3, Custom Settings).
- **Reset:** **Reset custom settings** and **Setup → Reset all settings** restore **OFF** and **Face 1** (they do not delete `GALLERY.BIN` on the SD card).

### Optional SD card files (for Registered face only)

Place the INT8 model weights on your SD card if you want to use **Registered face**:

- `A:\NIKON\FACEID\L5NET.BIN` — 5-point facial landmark aligner (`Z8L5`, 29,984 B)
- `A:\NIKON\FACEID\ARCINT8.BIN` — MobileFaceNet-MBConv-128 embedder (`Z8FA` v2, 106,592 B)
- `A:\NIKON\FACEID\GALLERY.BIN` — 8-slot EMA face gallery (`FPG2`, 2,048 B; created/updated automatically by registration and clear actions)

Fallback legacy paths under `A:\FACE_VIP\` (`LAND5MDL_V2.BIN`/`LAND5MDL.BIN`, `FACEMDL_A1A_V2.BIN`/`FACEMDL_A1A.BIN`, `VIP_GAL.BIN`) and legacy 4-slot `FPG1` / 8-slot `Z5VG` galleries are also accepted on load.

## Design notes

- **Hysteresis:** Prevents jumping between similarly placed faces using a `5%` grid-width margin for Leftmost/Rightmost and a `+20%` area margin for Largest.
- **Manual override yield:** Pressing Left or Right to switch detected subjects manually suspends automatic priority override for **90 frames**.
- **Single-point AF coexistence:** Strictly yields when **Single-point AF detection** is active so your Single-point cursor retains full ownership.
- **Clean missing-weights fallback:** If **Registered face** is selected without valid model files on the card, the worker transitions to `NO_WEIGHTS` and immediately releases its ~284 KiB temporary heap workspace.
- **Face/Head crop safety:** Re-ID crops strictly from `Face` or tight `Head` detections — never `Body` boxes.
- Included in the `focus-lens` modular bank.

## Not yet tested on a camera

- Geometric priority hysteresis feel and 90-frame manual Left/Right switch yield during real shooting.
- Live-view `sub3` planar channel ordering (YUV444 vs RGB) for face crop input.
- SD card I/O reliability and A53 worker latency for `L5NET.BIN`, `ARCINT8.BIN`, and `GALLERY.BIN` during 60 Hz Live View.
- Real-world VIP enrollment and match accuracy across lighting and head angles.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### Implementation summary

- **Bank:** `focus-lens`
- **Menu:** Adds **Face priority AF** row (`0x5C00`, My Menu proxy `0x5C1E`) in **Custom Settings Menu → `a` Focus** (`PT[0x183]`, under `a8` / `Single-point AF detection`), opening Type-5 modal `PT[0x621]` (9 rows, events `0x5C01..0x5C09`).
- **Storage:** Store B DSID `0x06001E1F` (`[2:0]` mode `0..4`, `[5:3]` VIP slot `0..7`; ROM default `0`). Enrolled in **Reset custom settings** and **Reset all settings**.
- **Cave:** `0x40934100..0x40940100` (48 KiB `W2`: pure integer code, `.rodata` SD paths/alignment template, and `PT[0x621]` / CSM `a` opener tables).
- **BSS:** `0x0A04D83C80..0x0A04D83D80` (256 B, starting with 16 B `'FP50'` export header shared with `51-ai-af`).
- **Hooks:**
  - `H1` `0x410B8090` — `SubjectSelectService` auto primary face & VIP lock override (uses Zf `SubjectDb` category mapping `0=Face`, `1=Body`, `2=Head`).
  - `H2` `0x410B7FA4` — manual Left/Right switch 90-frame yield latch.
  - `H3` `0x40FB0E4C` — live-view `sub3` Face/Head cropper and lazy Re-ID worker wake (only in mode `4`).
- **Credits:** Adapted from [BCLWC/Z502-Patch](https://github.com/BCLWC/Z502-Patch).

### Tested so far

- **Static, Host ASan/UBSan & Unicorn (`f50_verify`):** Verified Store B descriptor and zero ROM default, 38 strings clean across all 29 Zf font pools, `PT[0x621]` 9-row modal, zero-FP/NEON build (`CPACR_EL1.FPEN=0`), geometric hysteresis and 90-frame yield, Single-point AF yield, missing-weights heap free, and INT8 Re-ID + `FPG2`/`FPG1`/`Z5VG` gallery logic under ASan/UBSan and Unicorn ARM64.
- **Not yet run:** Real-camera `sub3` channel ordering, SD card I/O, and live 60 Hz Re-ID latency.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
