<p align="right"><b>English</b> | <a href="imenu-page2.zh-CN.md">简体中文</a></p>

# Two-page `i` menu (24 slots per mode)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

- **Photo** · Custom Settings Menu → f Controls → f1 Customize `i` menu
- **Video** · Custom Settings Menu → g Video → g1 Customize `i` menu

Page **2/2** follows **1/2** in the existing grids and the shooting `i` menu. Press **Up** at the top or **Down** at the bottom. No switch is needed. [Menu positions](../menu-positions.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 `v0.5.8-beta3` (Beta Prerelease). Previous checks covered static analysis and emulation only. This feature has not been tested on a camera.

## What it does

Doubles both the **Photo `i` menu** and the **Video `i` menu** from 12 to **24 quick-access slots per mode** (two pages of 12 tiles each), using Nikon's native `i` menu widgets and layouts.

- Dynamic title prefix **`1/2 `** and **`2/2 `** shows which page you are viewing on Live View, the Info screen, and the `f1` / `g1` customization screens.
- Ships with **24 non-empty curated factory defaults** per mode (Nikon's 12 stock Page 1 tiles plus 12 unique, valid Page 2 tiles for Photo and 12 for Video).
- **f1** and **g1** save separate assignments across restarts. Page 2 assignments are saved only when the camera is switched off normally, and are not included in the menu settings file on the card (`NCSET013.BIN`).

## How you use it

There is no new menu entry to enable. Open the `i` menu as usual:

- Press **Up** from the top row or **Down** from the bottom row to flip seamlessly between **Page 1 (`1/2`)** and **Page 2 (`2/2`)**.
- Works in both **landscape (`2×6`)** and **portrait (`3×4`)** layouts across Photo Live View, the Photo Info screen, Video Live View, `f1 Customize i menu`, and `g1 Customize i menu`.
- To customize a slot, open **f1** for photos or **g1** for video. Flip to `2/2`, select a tile and assign a function just as on Page 1.
- **Reset:** **Reset custom settings** and **Setup → Reset all settings** clear the custom Page 2 assignments, restoring the 12 factory default Page 2 tiles for both Photo and Video.

## Design notes

- Photo and Video keep independent active-page state.
- Built on Nikon's own `i` menu widgets and layout scenes — no custom graphic overlays required.
- Stored Page 2 candidate IDs are checked against exact 96-bit valid Photo/Video candidate bitsets; any invalid or out-of-range value safely falls back to its factory default.

## Not yet tested on a camera

- Live View and Info screen page-flip rebuild latency across LCD, EVF, and HDMI output.
- Very long localized title strings combined with the **`1/2 `** / **`2/2 `** prefix on the real display.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### Implementation summary

- **Bank** `controls-picctrl`
- **Menus extended** include the Photo Live View / Info and Video Live View `i` menus, **f1 Customize `i` menu** (`PT[0x1D3]` grid / `PT[0x1D4]` 54-row picker) and **g1 Customize `i` menu** (`PT[0x1FF]` grid / `PT[0x200]` 39-row picker).
- **Storage:** 6 Store B Group `0x1E` DSIDs (ROM default `0`, 1 packed byte per slot with bit 7 validity flag so candidate ID `0` round-trips cleanly):
  - Photo Page 2: `0x06001E29`, `0x06001E2B`, `0x06001E2F`
  - Video Page 2: `0x06001E31`, `0x06001E32`, `0x06001E35`
  - Enrolled in **Reset custom settings** and **Reset all settings**.
- **Cave:** `0x40940200..0x40941200` (4 KiB `W2_LO`: pure AArch64 hooks + 72 B read-only DSID, default, and 96-bit valid candidate mask tables).
- **BSS:** `0x0A04D83E80..0x0A04D83F80` (256 B: active page flags, saved stock TIDs, and separate UTF-16LE dynamic title buffers for LV/Info and `f1`/`g1`).
- **Hooks:** 13 core hooks (6 slot getters, 4 LV/Info edge-flip hooks, `f1`/`g1` edge-flip hook, and 2 dynamic title prefix hooks using TIDs `0x9180`/`0x9181`) plus 93 picker commit tails (54 `f1` + 39 `g1`).

### Tested so far

- **Static & Unicorn (`f49_verify`):** Verified all 6 Store B Group `0x1E` descriptors and zero ROM defaults, 96-bit candidate masks against the stock master table, Capstone disassembly of all hooks, Page 1/2 get/set persistence (including candidate ID `0`), Reset restoring factory Page 2 defaults, landscape `2×6` and portrait `3×4` wrap flips, and dynamic `1/2 ` / `2/2 ` UTF-16LE titles.
- **Not yet run:** Real-camera LCD/EVF/HDMI rebuild latency and long localized title checks.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
