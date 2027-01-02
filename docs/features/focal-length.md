<p align="right"><b>English</b> | <a href="focal-length.zh-CN.md">简体中文</a></p>

# Live focal length

**Setup menu → Focal length display**. In the full build, this is the first of six switches above **Battery info**. The next row is **Focus assist for non-CPU lens**. Choose **On** (default) or **Off** for the display.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

In **Live View** (photo and movie standby), the camera shows the current focal length for CPU and Z-mount lenses. Turn a zoom lens and the reading changes as you zoom. With a prime it shows that lens's fixed focal length. If you have registered a non-CPU lens in Nikon's own menu, its registered focal length keeps showing as before.

The setting is **On** by default.

## How you use it

<p align="center"><img src="../images/menu-setup-display.png" width="420" alt="Setup menu with Focal length display and Battery info"></p>

<p align="center"><sub>Emulator screenshot of v0.5.6. In v0.5.7 / v0.5.8, more added rows stand between Focal length display and Battery info.</sub></p>

You can add **Focal length display** to **My Menu**.

It applies to Live View in both photo and movie modes. As with Nikon's own power-zoom indicator, it is hidden while a movie is recording and returns afterwards, and it does not show on a movie DISP page that Nikon displays clean. On genuine Power Zoom (PZ) lenses, Nikon's native power-zoom indicator always takes precedence.

For a manual lens that has not been registered, no focal length is made up. Register the lens in Nikon's **Non-CPU lens data** menu as usual if you want its focal length shown.

## Design notes

Only the focal-length display in Live View is changed (the same display position Nikon uses for power-zoom lenses in movie standby). Below 1000 mm it shows tenths where the lens has them. From 1000 mm on (`>= 1000 mm`), it truncates to whole millimetres (for example `1043mm`) because the painter's 8-byte text buffer would overflow on values like `1043.7mm` and disrupt live view (v0.5.7 / v0.5.8, checked in simulation). It redraws the display when the value changes. Nikon's shared lens information and the power-zoom (W/T) timer are left unchanged.

Your choice is saved with your other settings when you turn the camera off normally. **Reset all settings** puts it back to **On**. Saving or loading menu settings (NCSET) does not include it.

## Tested so far

- Static verification passed.
- Checks confirmed that the three small changes for this display are present in the build and limited to that display.

## Still unknown

- How real zoom, prime, FTZ, Power Zoom and non-CPU lenses behave on a real Zf.
- How the reading renders in Live View, photo and movie, on the rear screen and in the viewfinder, and where it sits against the movie timecode and audio meters. HDMI output is untested.
- Whether the number includes a teleconverter or the DX crop.
- Whether the choice is still there after a cold start on real hardware.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
