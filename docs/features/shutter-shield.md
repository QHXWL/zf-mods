<p align="right"><b>English</b> | <a href="shutter-shield.zh-CN.md">简体中文</a></p>

# Shutter Shield

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 Tested on the owner's Zf.

## What it does

Closes the shutter in front of the sensor. Two separate switches, both **off** by default:

- **Power-off shutter shield:** closes the shutter when you switch the camera off.
- **Close shutter on lens change:** closes it when you take a lens off while the camera is on.

The shutter opens again when you switch the camera on, also without a lens or with a manual lens, and when you attach a lens.

## How you use it

<p align="center"><img src="../images/menu-shutter-shield.png" width="420" alt="Setup menu with Power-off shutter shield and Close shutter on lens change below Clean image sensor"></p>

<p align="center"><sub>Emulator screenshot of the current firmware.</sub></p>

Open the **Setup menu**. Both switches are directly below **Clean image sensor**. You can add them to **My Menu**.

If the shutter ever stays closed, press the shutter button once.

## Design notes

- It works only when you use the power switch. Standby, the automatic power-off, an empty battery and overheating do not close the shutter. Neither does inserting a battery or card while the camera is off.
- Switching off and quickly on again cancels the closing.
- The lens switch needs a lens with electronic contacts. It waits until an adapter such as FTZ or ETZ is steady, pauses for one second, and stops after three times within ten seconds.
- A shutter blade is thin. **Do not touch it**, and do not blow air at it.
- This replaces the old card modules. Delete `zf-shutter-shield.wlm` and `zf-shield.wlm` from the `FENESTRA` folder.

## Still unknown

- Long-term use, and every combination of lens and adapter.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
