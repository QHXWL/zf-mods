<p align="right"><b>English</b> | <a href="spaf-subject-detection.zh-CN.md">简体中文</a></p>

# Single-point AF subject detection

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

**Custom Settings Menu → a Focus → Single-point AF detection**

Look directly below **a8 Limit AF-area mode selection** and above **Face priority AF**. Choose **Off** (default) or **On**. [Menu positions](../menu-positions.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 `v0.5.8-beta3` (Beta Prerelease). Checked in simulation only. An earlier v0.5.8 build was tried on a camera and did nothing. Beta2 and beta3 fixed the causes that were found, but this feature has not been tested on a camera since.

## What it does

Lets the camera look for the chosen subject in **Single-point AF** and show its box when your focus point is on it. The lens still focuses on your focus point, not on the face or the eye.

- **Off** *(default)*: 100% stock Nikon Zf AF behavior (subject detection is disabled in Single-point AF).
- **On**: Activates subject detection inside Single-point AF with **1×1 acquire / 3×3 retain hysteresis** and **dual-box display**, showing both your Single-point cursor and the detected subject box at the same time.

Adapted from [YCX81/z8-extended](https://github.com/YCX81/z8-extended).

## How you use it

Select **On**, then use **Single-point AF** and place the focus point over the subject. The setting has its own row in **a Focus**. **a10 Focus point display** contains the separate **Focus point color** setting.

Up to and including beta2, this option did nothing in AF-S: the camera did not look for a subject there. This is fixed. With **On**, the camera now looks for the chosen subject in AF-S and AF-C and shows its box when your focus point is on it.

**The lens still focuses on your focus point, not on the face or the eye.** To focus on the eye, place the point on it or use Auto-area AF or Wide-area AF. Focusing on the detected subject in Single-point AF is being worked on.

**AF subject detection options** must not be Off. With **Off** (default), everything works as on Nikon's firmware.

- **My Menu:** Enrollable in **My Menu** (Category 3, Custom Settings).
- **Reset:** **Reset custom settings** and **Setup → Reset all settings** restore **Single-point AF detection** to **Off**.

## Design notes

- A subject must initially overlap the strict **1×1** focus-point grid cell (`29×17` grid) before it is picked. After that, its box is kept as long as the subject stays within the surrounding clamped **3×3** grid-cell region, preventing flicker or abrupt drops on small movements.
- When a subject is detected in Single-point AF, both the Single-point cursor box and the detected subject box coexist on screen.
- Touch tracking and 3D-tracking both fall back to Nikon's own tracking.
- **Pinpoint AF** and **Dynamic-area AF (S/M/L)** remain unchanged (stock behavior).
- Designed to coexist with **Face priority AF** (which automatically yields when Single-point AF is active) and **AI AF tuning**.
- Included in the `focus-lens` bank (requires `40-focus-box-color`).

## Not yet tested on a camera

- How quickly the subject box appears in AF-S and AF-C on a camera.
- Dual-box rendering alongside the `a10` **White** focus point color on LCD and EVF.
- Coordinate scaling across all photo crops, **Open Gate**, and **5.4K** video modes.
- Confirming **Reset custom settings** and **Reset all settings** return to **Off** on hardware.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### Implementation summary

- **Bank:** `focus-lens` (requires `40-focus-box-color`).
- Earlier fixes corrected the mode check (`AF_CFG+0x14 == 0 && +0xC0 == 0`), refreshed the arbitrator (`0x40E8A8A8`) on menu changes and synchronized the two boxes (`0x0A0337418C`).
- **Menu:** Adds **Single-point AF detection** row (`0x5E60`, My Menu proxy `0x5E64`) in **Custom Settings Menu → `a` Focus** (`PT[0x183]`) directly under **`a8`**, repurposing hidden stock page `PT[0x18D]` as a 2-row **Off** / **On** picker (`0x5E61` / `0x5E62`).
- **Storage:** Store B DSID `0x06001E1D` (`0` = Off default, `1` = On). Enrolled in **Reset custom settings** and **Reset all settings**.
- **Cave:** `0x408D4000..0x408D5800` (6 KiB `W2`: CSM `a` opener EVG, `PT[0x18D]` header/rows/EVG, and pure AArch64 hooks).
- **Hooks:** 15 runtime-gated AF and UI hooks (AF-23 mode gate `0x40EDD118`, S1 `1×1`/`3×3` ROI filter `0x40E00A78`, S2 dual-box state 6 `0x4038B1A8`, AF-area bitmask wideners for internal mode 1, flags merge `0x40EF180C`, and seed naturalization `0x40E28710`). Every hook executes stock behavior when `DSID == 0`.
- **Reuses stock helpers:** grid-to-pixel converter `0x40E04B28`, subject-type filter `0x40DFFD70`, target commit `0x40E24580`, subject-mode check `0x40DFFDE8`, and stock S1 producer `0x40E23730`.
- **Credits:** Adapted from [YCX81/z8-extended](https://github.com/YCX81/z8-extended).

### Tested so far

- **Static & Unicorn (`f47_verify`):** Verified Store B descriptor and zero ROM default, `PT[0x183]`/`PT[0x18D]` menu structure, the runtime-gated hook preimages, `DSID == 0` stock equivalence, `1×1` acquire / `3×3` retain filtering, and dual-box state 6 coexistence in Unicorn ARM64 emulation.
- **Not yet run:** Real-camera AF-S/AF-C tracking, crop/video coordinate checks, and dual-box visual verification with the White focus box.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
