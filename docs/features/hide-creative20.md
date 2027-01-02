<p align="right"><b>English</b> | <a href="hide-creative20.zh-CN.md">简体中文</a></p>

# Manage Picture Control: hide Creative Picture Controls 1–20

Open **Photo shooting menu → Manage Picture Control → Hide Creative 1-20** or **Video recording menu → Manage Picture Control → Hide Creative 1-20**.

The shared switch is the fifth and last row, directly below **Load/save**. **OFF** (default) shows the 20 Creative Picture Controls. **ON** hides them in both modes. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

Hides Nikon's 20 Creative Picture Controls (01 Dream to 20 Carbon), so the lists get shorter.

- They disappear at once from the menus, the i menu, the button and dial selection and RAW processing. No restart is needed.
- Nikon's basic Picture Controls, black and white, HLG, your own C-1 to C-9 and the [Cloud slots](cloud-slots.md) stay, including those based on a Creative Picture Control.
- Their group title is hidden, too (preventing the empty `"Creative"` heading freeze seen up to v0.5.6).
- If a Creative Picture Control is active, the camera changes it to **Standard**. It does the same if you load saved settings that use a hidden one. Turning the switch off shows the Creative Picture Controls again, but does not switch back to the one that was active before.
- Pictures you already took do not change.

## How you use it

Change **Hide Creative 1-20** in either menu. **Reset all settings** restores **OFF**. Resetting only the photo or video menu leaves this switch unchanged.

## Not yet tested on a camera

The look of the shorter lists on a real screen, touch, the black and white lever, and saving after power-off.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### What it does

Adds a runtime **Hide Creative 1-20** inline ON/OFF toggle (`OFF` by default, stock-preserving) at the bottom of both **Photo shooting → Manage Picture Control** (`PT[0x64]`) and **Video recording → Manage Picture Control** (`PT[0x13E]`).

When switched **ON**, all 20 Creative Picture Controls (`01 Dream` through `20 Carbon`) disappear immediately — with no reboot required — across every Picture Control selection interface:

- **Menus:** Photo **Set Picture Control** (`PT[0x53]`), Video **Set Picture Control** (`PT[0x12D]`), Photo & Video **Manage Picture Control → Save/edit** (`PT[0x65]`, `PT[0x13F]`), and Retouch **NEF (RAW) processing → Set Picture Control** (`PT[0x32B]`).
- **Quick-select, i-Menu & dials:** i-Menu Picture Control strip on both LCD and EVF (compacting smoothly with zero blank slots), Quick-Select / Picture Control panels, and command-dial Picture Control cycling (including custom buttons such as `Fn` and `Delete`).
- **Safe transition, Load-settings clamp & heading fix:** Switching **OFF → ON** automatically clamps any active Creative Picture Control (Photo, Video, Retouch, and saved user banks 1 & 2) to **Standard** without disturbing Video **Same as photo settings**, invalidates the shared icon cache, and rebuilds the live Picture Control lists immediately. The same safety clamp also runs at boot (`0x410A1CA0`) and immediately after **Load menu settings** (`0x410AB0C0`), and the `"Creative"` group heading hook (`0x4060B328`) suppresses the empty heading so **Set Picture Control** does not freeze when Hide Creative is ON. Switching **ON → OFF** restores all 20 Creative Picture Controls live. The toggle persists across power cycles in Store B (`0x06000E1E`) and returns to **OFF** under **Setup → Reset all settings**.
- **Unaffected profiles:** All 11 Base Picture Controls (`Auto` through `Flat`), B&W lever 3 Monochrome profiles, HLG Picture Controls, Custom slots `C-1..C-9`, Nikon Imaging Cloud slots `1..9` (`35-picctrl`), and playback of existing NEF/JPEG files shot with Creative Picture Controls remain completely intact.

### Tested so far

- **Static & Unicorn (`f39_verify`, `f31_verify`, `f28_verify`, `test_reset_execution`, `causal_menus`, `causal_hygiene`, `check_hook_frames`, `check_flow`):** Verified `PT[0x64]`/`PT[0x13E]` 5-row descriptors, 16-record inline-toggle EVG, 4 KiB W2 cave (`0x409FE000..0x409FF000`) with pure-instruction code block and separate 64-bit literal pool, 29-pool glyph coverage for `0x60C6`/`0x60C7`, `Reset all settings` resetting `0x06000E1E` to `0`, and 5 Unicorn ARM64 suites covering Layer A `OFF → ON → OFF` round-trip, Layer B/C1 across all 18 enum ranges, all 28 UI-1..UI-5 stubs with NZCV preservation, `f39_toggle_event` / summary / boot clamp, and UI-6 strip compaction + `0x404A787C` lookup.

### Still unknown

- **QEMU:** Live LCD/EVF rendering of the fifth row in EN/SC/TC, UI-6 i-Menu visual compaction and Cloud badge placement, live `OFF ↔ ON` transitions, SNOR cold-boot persistence, and `Reset all settings`.
- **Physical Zf hardware:** Touchscreen targets on the fifth row, Photo/Video/B&W physical lever and HLG tone-mode transitions, Fn/Delete custom button + dial feel, live-view ISP LUT update when clamping from a Creative profile, and battery-pull SNOR persistence.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
