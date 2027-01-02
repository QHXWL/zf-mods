<p align="right"><b>English</b> | <a href="battery.zh-CN.md">简体中文</a></p>

# Battery percentage

**Setup menu → Battery info → Battery percentage**. In the full build, **Battery info** sits just below **Close shutter on lens change**. Open the page to choose **On** (default) or **Off**.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

Next to Nikon's battery icon, the camera shows the remaining charge as plain digits. For example, `84` means 84%. There is no `%` sign. The digits turn red when the charge is 20% or less.

You see them on the rear screen, in the viewfinder and over HDMI. The setting is **On** by default.

On USB power, the digits are hidden while they would cover the shots counter (viewfinder, flash ready) or the power zoom (PZ) display (camera upright). Flash-blink stability is handled cleanly so blinking battery/flash states do not leave stale digits overlapping other icons (v0.5.7 / v0.5.8, checked in simulation).

## How you use it

<p align="center"><img src="../images/menu-setup-display.png" width="420" alt="Setup menu with Focal length display and Battery info"></p>

<p align="center"><sub>Emulator screenshot of v0.5.6. In v0.5.7 / v0.5.8, more added rows stand between Focal length display and Battery info.</sub></p>

The **Battery percentage** switch sits inside the **Battery info** page, so you cannot add the switch on its own to **My Menu**. You can add **Battery info** itself instead, then open it from there.

This is built into the firmware. It replaces the old standalone `zf-battery.wlm` card module, so do not load `zf-battery.wlm` alongside this firmware.

## Design notes

The digits sit beside Nikon's own battery icon, in a size that matches it. On the rear screen and over HDMI in photo mode, the camera picks the largest size that fits between the other icons. In video, the digits sit above the icon on the rear screen and over HDMI; in the viewfinder they stay beside it. The digit size starts at 36, 28 or 22 px, depending on the icon height. In the viewfinder, 28 px digits shrink to 22 or 18 px when icons nearby are close. At `100` they leave a little extra space at the right edge, so they stay clear of the icons on that side of the rear screen. The footer of the **Battery info** page is tidied up too, so the background behind the Done button does not overlap the page. The reading is accepted only when two back-to-back loads of the battery value agree and fall in the 0–100 range (a double-read, not a timed stability filter over multiple samples).

Your choice is saved with your other settings when you turn the camera off normally. **Reset all settings** puts it back to **On**. Saving or loading menu settings (NCSET) does not include it.

## Tested so far

- In the emulator (QEMU), an older build opened the **Battery info** page and changed the switch. For the current build, computer tests checked only how the switch is connected. It is **On** by default.
- Host tests checked the extra space at `100`, the tidied footer, and the shooting display logic.

## Still unknown

- Turning it **Off** and reopening it on a real body.
- How the digits actually look on the rear screen, in the viewfinder and over HDMI, in every DISP mode and at every charge level.
- Whether the choice is still there after a cold start on real hardware.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
