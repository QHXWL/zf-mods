<p align="right"><b>English</b> | <a href="auto-unlock.zh-CN.md">简体中文</a></p>

# AUTO mode: unlock Picture Controls and Shutter type (`d6`)

Turn the dial to **AUTO**. Use **Photo shooting menu → Set Picture Control** or **Video recording menu → Set Picture Control**. The existing **Video recording menu → HLG quality** row is also available when the recording settings allow it.

Under **Custom Settings menu → d Shooting/display → d6 Shutter type**, choose **Auto**, **Mechanical shutter** or **Electronic front-curtain shutter**. The list also has [**Electronic shutter**](shutter-sound.md#electronic-shutter-with-sound), which the shutter sound feature adds. AUTO shares the d6 setting with P/S/A/M. There is no new row or unlock switch. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

In AUTO mode, Nikon locks the Picture Controls and the shutter type. This mod unlocks both.

- **Picture Controls** work in AUTO for photo and video: in the menus, in the i menu, and with a button and the dial. This includes the [Cloud slots 1–9](cloud-slots.md).
- **d6 Shutter type** works in AUTO: Auto, mechanical, electronic front-curtain, or Electronic shutter. AUTO and P, S, A and M share one setting.
- Nikon's other rules stay. Silent mode, C15/C30, interval shooting and some lenses still decide the shutter themselves.

## How you use it

There is nothing to switch on. Turn the mode dial to AUTO and choose a Picture Control or **Custom Settings → d6 Shutter type** as usual.

To use a button, set it to **Set Picture Control**. Then hold it and turn the dial.

**After installing, check d6.** If the mode dial was on AUTO, d6 may show Auto even if you had chosen another type in P, S, A or M. The shutter follows what d6 shows. If you want Mechanical or Electronic front-curtain, choose it again.

## Fixes in v0.5.7 / v0.5.8

- In AUTO, a button and the dial can now change the Picture Control, too.
- In AUTO, Video **HLG quality** can now also be set in the *i* menu.
- **d6 Shutter type** `(0, 2)` normalization: The menu rows store Mechanical `(0, 0)`, Electronic front-curtain `(1, 1)` and Auto `(1, 2)`. Nikon's leftover `(0, 2)` is also treated as Auto across every dial setting, so the shutter follows the type that **d6** shows, except where Silent mode, C15/C30, interval shooting or the lens decide it.

## Not yet tested on a camera

The pictures and videos themselves, the real shutter at every speed, flash, and saving after power-off.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### What it does

Removes Nikon's AUTO-mode-only lockouts on **Picture Controls** (Photo, B&W, Video SDR/HLG) and **Shutter type (`d6`)** with **24 in-place patches (79 bytes total, zero code cave)**.

#### Part A — Picture Controls in AUTO (13 patches, 31 bytes)

- **Menu, i menu & Fn access:** Unlocks Photo **Set Picture Control** (SDR and HLG), Video **Set Picture Control**, Video **HLG quality**, and the matching Photo/Video i-menu and Fn controls in AUTO mode. This includes the lists that a button with the dial uses and the i-menu HLG quality tile.
- **Runtime activation & `*` indicator:** Lets AUTO mode enter the same `PictureControlService` Photo Colour, Video (SDR, Same as photo, HLG `0x01000F1F`, N-Log / `f15` S-Log3 & Log3G10), and modified-parameter (`*`) paths as P/S/A/M. Works seamlessly with `35-picctrl` Cloud slots 1–9.
- **Stock vetoes preserved:** Photo SDR/HLG cross-vetoes, Video Log/HLG/RAW tone vetoes, and active-recording vetoes remain unchanged.

#### Part B — Shutter type (`d6`) in AUTO (11 patches, 48 bytes)

- **Menu access & arbitration:** Unlocks **d6 Shutter type** in AUTO mode so **Auto**, **Mechanical shutter**, and **Electronic front-curtain shutter** take effect instead of falling back to Auto.
- **Global shared setting (Option B) & `(0, 2)` normalization:** Removes secondary shutter DSID `0x06001501` from the per-mode `CapModeBank` copy list (two table entries, six count or bound instructions from `225` → `224` entries, and one byte-length instruction from `0x384` → `0x380`) so `0x0600049A` and `0x06001501` stay synchronized globally across P/S/A/M and AUTO, boot upgrades, resets, and `NCSET013.BIN` save/load. The menu rows store **Mechanical** as `(0, 0)`, **Electronic front-curtain** as `(1, 1)` and **Auto** as `(1, 2)`. Nikon's leftover `(0, 2)`, written in AUTO, is also treated as **Auto** on every dial setting, and your choice carries across between P/S/A/M and AUTO unchanged.
- **Stock safety interlocks preserved:** Silent mode (`(2, 0)`), High-Speed Frame Capture C15/C30 (`(2, 0)`), Interval/Time-lapse vetoes, and lens mechanical-shutter restrictions (`0x04002B2B`) remain intact.

### Tested so far

- **Static & Unicorn (`f37_verify`):** Patched VAs and trace ownership (`0` cave, `0` collisions with the other mods); Unicorn ARM64 execution of all 7 Picture Control rules across Photo/Video SDR/HLG/Log/RAW in AUTO vs P/S/A/M, `0x41072390` runtime activator, `0x4107308C`/`0x4107310C` `*` modified checks, `Cap 0x199`, `0x40E9BC34` shutter arbitration (Mechanical, EFCS, Auto, lens restriction, Silent, HSFC), and the `0x410AA204` 224-entry `CapModeBank` copy loop + `0x410A9A00` membership test.

### Still unknown

- **QEMU:** Full boot, `P/S/A/M ↔ AUTO` dial transitions, menu/i-menu/`*` rendering, cold-boot persistence, and `NCSET013.BIN` save/load round trip.
- **Physical Zf hardware:** Rendered JPEG/HEIF/MOV colour and EXIF/MakerNotes in AUTO, Fn+dial Picture Control cycling, mechanical vs EFCS curtain actuation (`1/60 s`, `1/1000 s`), EFCS `1/2000 s` max-Tv clamp, flash sync, and lens mechanical-shutter restriction (`0x04002B2B == 1`) in AUTO.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
