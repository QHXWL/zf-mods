<p align="right"><b>English</b> | <a href="delete-button.zh-CN.md">简体中文</a></p>

# Independent Delete button in custom controls (`f2` / `g2`)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

- **Photo** · Custom Settings Menu → f Controls → f2 Custom controls (shooting) → Delete button
- **Video** · Custom Settings Menu → g Video → g2 Custom controls → Delete button

Look for the trash-can icon at the end of each control list, after the original controls. Both modes default to **Zoom on/off**. [Menu positions](../menu-positions.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

The **Delete** button on the back gets its own function while you shoot. It offers the same choices as the Fn button.

- Photo and video have separate settings, and the Fn button keeps its own.
- In playback, in menus, in the i menu and during text entry, Delete keeps its normal job. Your chosen function works only while you shoot, in photo or video, with live view on or off.
- The default is **Zoom on/off**. Resetting the custom controls also brings this back.

## How you use it

Select **Delete button** in **f2** or **g2** and assign a function from that mode’s Fn list. Choose **None** to leave it unassigned. In **f2**, the last two additions are [Recall shooting functions and Recall shooting functions (hold)](recall-shooting.md).

## Fixes in v0.5.7 / v0.5.8

- **Playback** (role 22) and **Record videos** on the Delete button now work. Up to v0.5.6 they did nothing.
- Secondary sub-picker commits (AF-area, AF-area + AF-ON, Zoom) now write to Delete's own settings instead of ending up on **Fn**.
- The chosen function no longer runs inside menus (playback/menu guard in `SwitchService`).

## Not yet tested on a camera

Pressing, holding and turning a dial with the real button, lenses with a control ring, deleting in playback, and saving both settings after power-off.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### What it does

Adds the rear **Delete** button as an independent customizable shooting control in both **f2 Custom controls (shooting)** (Photo) and **g2 Custom controls** (Video), with **Fn**'s function list (including Recall shooting functions in Photo). It is not full parity: with the shutter half-pressed Nikon has a button-pair entry for Fn and none for Delete, so the two can differ in some camera states.

- **Separate Photo and Video assignments:** Photo (`0x02001725`) and Video (`0x02001763`) store independent roles, separate from each other and from stock **Fn** (`0x02001446` / `0x02001488`).
- **Independent sub-settings:** Zoom magnification (`0x02001454` / `0x0200148C`), AF-area (`0x02001450`), AF-area + AF-ON (`0x02001451`), Preset focus point (`0x0200144F`), Save focus position (`0x17DF` / `0x17EB`), and sync (`0x02001452` / `0x02001453`) stay decoupled from **Fn**. Delete is row 13 in `f2` and row 14 in `g2`. The AF-area and zoom pickers use zero-based indices (`w9 = row - 1`: 12 and 13); **Preset focus point** and **Save focus position** use the row numbers directly. Visible row counts vary with the lens.
- **Playback role & Movie Record dispatch:** The Playback role is 22 (`0x16`); `0x1E` is Delete's key ID. Photo and Video Playback mappings for Delete use that key ID across the dispatch tables, live-view filter, zoom checks, and WB bitmasks. In `SwitchService` (`#41`/`#43`/`#45`), Delete's Movie Record and shooting checks test SW1 bit `14` consistently (replacing mismatched photo bit `12` / movie bit `31`) and guard playback/menus so Delete keeps its normal role outside live shooting.
- **Native UI & lens-ring layout:** Uses stock trash-can cap icon `0x0090`, text ID `308`, and a dedicated Delete rear-camera diagram (`0x7490`, keeping stock Play `0x1789` intact). Handles hidden control ring, variant A, and variant B layouts cleanly without changing saved assignments.
- **Custom-controls reset:** Resets each mode's Delete assignment independently to its ROM default (Zoom on/off, role 25) via shooting reset slot 2 without altering Fn or the other mode. Existing saved `0` remains selectable as None.
- **Other modes unchanged:** Playback deletion, instant review, menus, keyboard editing, and stock button chords stay untouched. Zoom on Delete is refused in the same situations as zoom on Fn.

### Previous tests

- **Static & Unicorn** checks with `f36_verify` covered the resolver, filter, dispatch template, AF-area, sub-setting setters, lens visibility/variant selectors, custom-controls reset lists and virtual icon `0x7490`. The previous Fn and Delete dispatch comparison covered 73 Photo and 42 Video candidates. The `v0.5.8-beta3` (Beta Prerelease) assignment tables contain 74 Photo and 43 Video entries.
- **QEMU:** f2/g2 UI rendering with hidden and simulated visible control rings (variants A & B), separate photo/video custom-controls reset to Zoom (role 25 / action 78), live photo/video dispatch logging independent from Fn, and photo persistence across shutdown/cold boot.

### Still unknown

- Keeping both the Photo and Video values `(photo != 0, movie != 0)` after power-off still needs a camera test on the current `v0.5.8-beta3` build.
- Physical camera testing: real control-ring lenses and hot-swapping, actual press/hold/dial execution (Recall, microphone sensitivity, focus position), playback deletion of real files, instant review, keyboard, chords, and factory reset.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
