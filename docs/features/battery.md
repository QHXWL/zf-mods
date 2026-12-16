<p align="right"><b>English</b> | <a href="battery.zh-CN.md">简体中文</a></p>

# Battery percentage

Status: 🟢 Earlier QEMU and host tests verified the menu switch, the 100% clearance fix and the shooting display logic; v0.3.0 passed static/host replay. Never run on a real camera.

## What it does

Next to Nikon's battery icon, the camera shows the remaining charge as plain digits. For example, `84` means 84%. There is no `%` sign. The digits turn red when the charge is 20% or less.

You see them on the rear screen, in the viewfinder and over HDMI. The setting is **On** by default.

## How you use it

Turn it on or off under **Setup menu → Battery info → Battery percentage**.

The **Battery percentage** switch sits inside the **Battery info** page, so you cannot add the switch on its own to **My Menu**. You can add **Battery info** itself instead, then open it from there.

This is built into the firmware. It replaces the old standalone `zf-battery.wlm` card module, so do not load `zf-battery.wlm` alongside v0.3.0.

## Design notes

The digits sit beside Nikon's own battery icon, in a size that matches it. They get smaller when other icons are close by. At `100` they leave a little extra space at the right edge, so they stay clear of the icons on that side of the rear screen. The footer of the **Battery info** page is tidied up too, so the background behind the Done button does not overlap the page. The reading is accepted only when two back-to-back loads of the battery value agree and fall in the 0–100 range (a double-read, not a timed stability filter over multiple samples).

Your choice is saved with your other settings when you turn the camera off normally. **Reset all settings** puts it back to **On**. Saving or loading menu settings (NCSET) does not include it.

## Tested so far

- In the emulator (QEMU), the **Battery info** switch works and is **On** by default.
- Host tests checked the extra space at `100`, the tidied footer, and the shooting display logic.

## Still unknown

- Turning it **Off** and reopening it on a real body.
- How the digits actually look on the rear screen, in the viewfinder and over HDMI, in every DISP mode and at every charge level.
- Whether the choice is still there after a cold start on real hardware.

See [known limits](../known-limits.md) for the full v0.3.0 list.
