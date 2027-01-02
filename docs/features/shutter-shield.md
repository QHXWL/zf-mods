<p align="right"><b>English</b> | <a href="shutter-shield.zh-CN.md">简体中文</a></p>

# Shutter Shield

**Setup menu → Power-off shutter shield** and **Setup menu → Close shutter on lens change** are the last two switches above **Battery info**, in that order. In the full build they follow **Photo live view 60 Hz**. Each offers **On** or **Off** (default).

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 Tested on the owner's Zf with v0.5.5 or earlier. The corrections in v0.5.7 / v0.5.8 are checked in simulation, not yet on a camera.

## What it does

Closes the shutter in front of the sensor. Two separate switches, both **off** by default:

- **Power-off shutter shield:** closes the shutter when you switch the camera off.
- **Close shutter on lens change:** closes it when you take a lens off while the camera is on.

The shutter opens again when you switch the camera on, also without a lens or with a manual lens, and when you attach a lens. While the shutter is held closed, the camera shows Nikon's “shutter closed” banner and, according to the code, greys out **Clean image sensor**, **Pixel mapping** and **Image Dust Off ref photo**.

## How you use it

<p align="center"><img src="../images/menu-shutter-shield.png" width="420" alt="Setup menu of v0.5.7 with Power-off shutter shield highlighted and On, and Close shutter on lens change Off below it"></p>

<p align="center"><sub>Emulator screenshot of v0.5.7. Both rows are above Battery info.</sub></p>

You can add either switch to **My Menu**.

If the shutter ever stays closed, press the shutter button once. Up to v0.5.6 the camera could ignore this press after an error; then switch the camera off and on. v0.5.7 ignores the press less often. It can still refuse during a battery or temperature lock, while the camera switches off, and after certain shutter faults (not yet tested on a camera).

Up to v0.5.6, **Power-off shutter shield** can make the camera start a second time after you switch it off. This was seen in the emulator, not on a camera, and it can use battery. Until you have a version with the fix, switch **Power-off shutter shield** off in the Setup menu.

With a lens without electronic contacts, you may also need to press the shutter button once after attaching it. That press takes no picture.

**Before you clean the sensor by hand,** switch off **Close shutter on lens change**. Otherwise the shutter closes in front of the sensor when you take the lens off.

## Design notes

- It works only when you use the power switch. Standby, the automatic power-off, an empty battery and overheating do not close the shutter. Neither does inserting a battery or card while the camera is off.
- Switching off and quickly on again cancels the closing.
- If the camera is already asleep when you switch it off, the shutter may stay open. Press the shutter button halfway to wake the camera, then switch it off. This is read from the code and not proven.
- The lens switch needs a lens with electronic contacts. After you take the lens off, it waits 0.25 s (0.4 s with an FTZ adapter). It leaves at least one second between two closings, and stops after three times within ten seconds. To open again, the camera needs a steady lens connection for 0.35 s within three seconds.
- If the camera is still busy (for example saving) when you take the lens off, it waits only about half a second and then leaves the shutter open.
- If a closing at a lens change fails, the camera does not try again until you switch it off and on.
- If you change the lens during a battery or temperature lock, the shutter can close and then stays closed until the lock ends. This is Nikon's safety rule for opening the shutter. Read from the code, not tested on a camera.
- If you switch **Close shutter on lens change** off while the shutter is closed, it stays closed, also after you attach a lens. Press the shutter button fully once to open it. A lens without contacts needs this one press too.
- The lens switch does not close the shutter during a recording, an interval or time-lapse series, a self-timer countdown or a long exposure, or during sensor cleaning or dark-frame capture.
- New in v0.5.7 / v0.5.8 (checked in simulation, not yet on a camera):
  - **Single-toggle Lens-change shield cold-boot reopen:** with only **Close shutter on lens change** enabled, switching the camera on also opens the shutter even when no lens is attached.
  - **`S2` manual recovery bit-4 fix:** automatic reopen excludes `[45AC] & 0x1031`, while a manual full-shutter press checks only fatal bit 4 (`0x0010`), allowing recovery in more post-error closed states than up to v0.5.6.
  - **No second start at power-off:** Phase 3 checks whether the shutter can close, and closes it. Just before power cuts off, Phase 4 clears new lens events that could restart the camera.
  - **100 ms settling delay:** after a failed close turns the coil off, the shield waits 100 ms before reading the PI sensor so a curtain still falling is not misread as open.
- A shutter blade is thin. **Do not touch it**, and do not blow air at it.
- This replaces the old card modules. Delete `zf-shutter-shield.wlm` and `zf-shield.wlm` from the `FENESTRA` folder.

## Still unknown

- Long-term use, and every combination of lens and adapter.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
