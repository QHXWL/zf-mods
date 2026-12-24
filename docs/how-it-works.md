<p align="right"><b>English</b> | <a href="how-it-works.zh-CN.md">简体中文</a></p>

# How it works

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

- **The mods become part of the camera's main firmware.** Once installed, they need no card and nothing has to be activated.
- **You find them in Nikon's own menus:** Photo shooting, Video recording, Custom Settings and Setup. [Features and menus](features-and-menus.md) shows where each one is.
- **You choose what goes in.** The basics are always included, everything else is in [groups](modular-banks.md) that you switch on or off in the app.
- **Your own data stays.** Installing over USB changes neither the start-up code of the camera (bootloader) nor its settings and factory calibration.

## Common questions

**Which way should I install?**<br>
Over USB. It needs no key, makes a backup first and writes only what changed. The SD card way needs your own key and makes no backup.

**Who has tested this?**<br>
Only the owner's Zf. The feature list says for each feature whether it was tested on that camera or in simulation only.

**Who wrote the code?**<br>
AI, on the owner's instructions. See [Read before you start](../README.md#read-before-you-start).

**Can I see which zf-mods version is installed?**<br>
Not in the camera. **Setup menu → Firmware version** shows only a firmware number. If you choose a backup of this camera in the app, it names the version when the file holds a complete published build. With your own choice of mods, it can only say that the firmware is modded.

**Can I change my choice of mods later?**<br>
Yes. Install again with a different choice. The app writes only the difference, and your camera settings stay.

**What if Nikon releases a new firmware?**<br>
Any Nikon firmware file you install removes the mods. zf-mods works only with **C 3.01**. Do not expect it to work with a newer version.

**Do I need the SAPP card after installing?**<br>
Not for normal use. Keep it as your recovery card.

**Can I go back?**<br>
Yes, see [Recovery](recovery.md#go-back-to-nikons-firmware). Keep your first backup forever.

**Does it affect the warranty?**<br>
Modified firmware can void it, and it can potentially brick the camera.

## Menus, My Menu and saved settings

| | How it behaves |
| --- | --- |
| **Saving** | The camera saves the new settings with Nikon's own when you **switch it off normally**. If you pull the battery first, recent changes can be lost |
| **Reset all settings** | Also resets the new settings. Battery percentage, Focal length display and Retain full RAW in crop go back to On, Auto DX crop to Off |
| **Save/load menu settings** | Nikon's settings file on the card does not contain the new settings |
| **My Menu** | You can add most of the new rows. A switch inside another page, such as Battery percentage in Battery info, cannot be added alone. Add Battery info instead |
| **Languages** | All 29 Nikon languages can be chosen. The new rows are in English, a few also in Simplified and Traditional Chinese. See [Languages](features/localization.md) |

## Video playback and editing

- **Playback follows the clip.** Open gate clips fill the screen in 3:2, also in the preview before you press play.
- **Trim video and Save current frame** work only for 8-bit H.265 and H.264, as on Nikon's ZR and Z8. They are grey for RAW clips with an MP4 proxy, for open gate clips and, for now, for 5.4K clips.
- **Save consecutive frames** saves open gate and 5.4K frames at the full size of the clip.

## The two version numbers

`03.01.00` and `03.01.02` contain exactly the same mods. Only the number differs.

- **Over USB** it does not matter which one you choose.
- **From an SD card,** choose `03.01.02` for a camera on Nikon's `03.01.00`, and `03.01.00` for a camera that is already on `03.01.02`. The owner's Zf accepted an older number. It is not known what the camera's update menu does with the same number. The app can also set another number, such as `03.01.03`.

## Card modules

The firmware includes **Fenestra**, which can load small extra programs (`.wlm` files) from the card. You find it in the Setup menu.

<p align="center"><img src="images/menu-setup.png" width="520" alt="Setup menu showing Fenestra and WonderLantern above Format memory card and Language"></p>

<p align="center"><sub>Setup menu with Fenestra and WonderLantern at the top. Emulator screenshot.</sub></p>

- Two modules go with this firmware: [Top display](features/topscreen.md) and [Overheat 80 °C](features/overheat.md).
- **Delete the older single-feature modules** from the card. The firmware already contains them, and both together cause conflicts. See [the list](install-and-flash.md#old-card-modules-to-delete).

## What the SD card way changes

Nikon's update file has five parts. The build changes only the main firmware (EG). The other four stay byte for byte the same. It works only with Nikon's unmodified C 3.01 file and your own keys. [Building](building.md) explains how to check the result.
