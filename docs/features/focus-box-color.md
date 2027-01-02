<p align="right"><b>English</b> | <a href="focus-box-color.zh-CN.md">简体中文</a></p>

# Focus point color (`a10`)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

**Custom Settings Menu → a Focus → a10 Focus point display → Focus point color**

Look at the bottom of **a10**, after the five original rows. Choose **Red** (default) or **White**. [Menu positions](../menu-positions.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

Makes the focus point white instead of red, with thin black borders, so that you can see it better on red or dark subjects.

Only the resting focus point changes, in photo and video. While the camera searches, when it is in focus (green), and for errors and tracking, everything looks as before.

## How you use it

Choose **White** for a white focus point with black borders. **Reset custom settings** and **Reset all settings** restore **Red**.

You can add Focus point color to **My Menu** (v0.5.7 / v0.5.8).

**Focus point color** is the only addition inside **a10**. One level up in **a Focus**, **AI AF tuning** follows **a3 Focus tracking with lock-on**. **Single-point AF detection** and **Face priority AF** follow **a8 Limit AF-area mode selection**, in that order.

## Not yet tested on a camera

How it looks on the real screen and in the viewfinder.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### What it does

Appends a persistent **Focus point color** row (`Red` default / `White`) to **Custom Settings → `a` Focus → `a10 Focus point display`** (`PT[0x18E]` → picker `PT[0x199]`), stored in Store B (`0x06000E1F`) and enrolled in **Reset custom settings** and **Setup → Reset all settings**.

- **`Red` (`R`, default):** 100% stock Nikon Zf focus-box rendering.
- **`White` (`W`):** draws the idle focus box, the one you see before you start focusing, in high-contrast OLED white in photo and movie modes. Black inner and outer 1-pixel borders keep it legible against both bright highlights and dark scenes. Near the edge of the screen, part of the black border may be cut off. Every other box stays as Nikon draws it: red while the camera is still searching for focus, green when in focus, and the AF-error and tracking indicators.

### Tested so far

- **Static & Unicorn (`f40_verify`, `f31_verify`, `f32_verify`, `test_reset_execution`, `causal_menus`):** Verified 4 KiB W2 cave (`0x409FF000..0x40A00000`, `W2 = 0x40A00000`), `PT[0x18E]` 6-row descriptor, `PT[0x199]` `Red`/`White` picker, Store B `0x06000E1F` persistence and reset to `0`, and color/border hook ABI.
- **QEMU `M2M3`:** Verified `a10 Focus point display → Focus point color` rendering (`R` → picker `Red / White` → committed `W`) with zero crashes.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
