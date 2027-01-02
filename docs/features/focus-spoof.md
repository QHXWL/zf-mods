<p align="right"><b>English</b> | <a href="focus-spoof.zh-CN.md">简体中文</a></p>

# 60 Hz photo live view and Z8 lens body ID

**Setup menu → Z8 lens body ID** and **Setup menu → Photo live view 60 Hz** appear in that order above **Battery info**. In the full build, they sit between **Focus assist for non-CPU lens** and **Power-off shutter shield**. Each switch offers **On** or **Off** (default).

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. Not yet tested on a camera.

## What it does

Two separate switches. Both are **off** by default.

- **Photo live view 60 Hz:** the Zf normally slows photo live view down when it is idle. With this switch on, live view stays at about 60 Hz when the camera is idle or on the monitor. Slow shutter speeds or other sensor timing limits can still lower the rate below 60 Hz.
- **Z8 lens body ID:** the camera tells Z-mount lenses that it is a Z8.

## How you use it

You can add either switch to **My Menu**. They moved from **Custom Settings → a12 Focus peaking** to the **Setup menu** in v0.5.7. Your choices carry over from v0.5.5 and v0.5.6.

Only **Reset all settings** sets both switches back to **Off**. **Reset custom settings** does not.

After you change **Z8 lens body ID**, take the lens off and put it back on, or restart the camera. With an FTZ, changing only the F-mount lens is not enough. Take the FTZ off and put it back on, or restart the camera.

## Design notes

- Video is not changed. Deep power saving and Starlight view stay as Nikon made them.
- Photos still show "Z f" as the camera name. USB and flash also still see a Zf.
- A faster live view uses more battery.
- This replaces the old card module. Delete `FENESTRA/zf-focus-spoof.wlm` from the card.
- Both switches use Store B setting `0x06000E21`. **Z8 lens body ID** uses bit 1 and My Menu proxy `0x5B0B`. **Photo live view 60 Hz** uses bit 0 and proxy `0x5B0D`.

## Tested so far

- In simulation: both switches, the live view rate rules, and the lens ID from attaching a lens to removing it.

## Still unknown

- How both switches behave on a camera, and which lenses react to the Z8 ID.
- How much more battery 60 Hz uses.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
