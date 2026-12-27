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
Yes. Install again with a different choice. The app writes only the difference, and your camera settings stay. Before you leave out a group, set its options back to Nikon's values, for example Image area FX and Video file type H.264 or H.265. The saved choice stays, even if the firmware no longer knows it.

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
| **Reset photo shooting menu** | From v0.5.7: H+ fps to Standard (14-bit), C15/C30 speeds to 15/30 fps, Retain full RAW in crop to On, Auto DX crop to Off |
| **Reset video recording menu** | From v0.5.7: the 3:2 or 5.4K choice, the added quality and bitrate choice, the Log types with their High ISO NR (Off), Anamorphic desqueeze to Off. Auto DX crop stays |
| **Reset custom settings** | Focus point color to Red (from v0.5.7) |
| **Reset all settings** | All of these. Only this reset also covers: Battery percentage, Focal length display and Focus assist for non-CPU lens (On); Z8 lens body ID, Photo live view 60 Hz, both Shutter Shield switches and Hide Creative 1-20 (Off); Shutter sound source (Default) |
| **Save/load menu settings** | Nikon's settings file on the card does not contain the new settings. It can contain an added image area or video format. Load it only on a camera with the same mods |
| **My Menu** | You can add most of the new rows, from v0.5.7 also Auto DX crop, Retain full RAW in crop, Focus point color and Video bitrate (H.265) / Video quality. With an H.264 file type that last row is grey in My Menu. Not possible: Battery percentage (add Battery info instead), Hide Creative 1-20 and Shutter sound source |
| **Languages** | All 29 Nikon languages can be chosen on every Zf. Most new rows are in Simplified and Traditional Chinese, too. In the other languages they are in English. See [Languages](features/localization.md) |

## Video playback and editing

- **Playback follows the clip.** Open gate clips fill the screen in 3:2, also in the preview before you press play.
- **Trim video and Save current frame** work only for 8-bit H.265 and H.264, as on Nikon's ZR and Z8. They are grey for RAW clips with an MP4 proxy, for open gate clips and, for now, for 5.4K clips.
- **Save consecutive frames** saves open gate and 5.4K frames at the full size of the clip.

## The two version numbers

`03.01.00` and `03.01.02` contain exactly the same mods. Only the number differs.

- **Over USB** it does not matter which one you choose.
- **From an SD card,** choose `03.01.02` for a camera on Nikon's `03.01.00`, and a higher number, such as `03.01.03`, for a camera that is already on `03.01.02`. The app can set `03.01.01` to `03.01.99`. In the firmware's code, the card update does not compare version numbers. Installing the same or a lower number over v0.5.7 has not been tested on a camera.

## Card modules

The firmware includes **Fenestra**, which can load small extra programs (`.wlm` files) from the card. You find it in the Setup menu.

<p align="center"><img src="images/menu-setup.png" width="520" alt="Setup menu showing Fenestra and WonderLantern above Format memory card and Language"></p>

<p align="center"><sub>Setup menu with Fenestra and WonderLantern at the top. Emulator screenshot.</sub></p>

- Two modules go with this firmware: [Top display](features/topscreen.md) and [Overheat 80 °C](features/overheat.md).
- **Load one card module at a time.** Several modules together can stop the camera with an error screen. If this happens, take the card out and restart the camera.
- **Delete the older single-feature modules** from the card. The firmware already contains them, and both together cause conflicts. See [the list](install-and-flash.md#old-card-modules-to-delete).

**If Fenestra reports an abnormal shutdown:** the last run did not end cleanly. Choose **Setup menu > Fenestra > Shutdown guard > Clear abnormal flag**. If nothing happens, switch the camera off, put the card in a computer and delete `FENESTRA/boot-zf.flag`. Wait until the modules are active before you switch off.

**If the camera reports a card error at the start:** put an SD card in the SD slot (a microSD card alone is not enough), slide the card's lock switch to unlocked, and free some space.

**Module files:** delete every file in `FENESTRA` that starts with `._`. Use names of at most 15 characters before `.wlm`, with small letters, digits, `-` and `_`.

New in v0.5.7, not tested on a camera: one badly named file no longer stops all modules, and **Clear abnormal flag** also removes a damaged flag file.

## What the SD card way changes

Nikon's update file has five parts. The build changes only the main firmware (EG). The other four stay byte for byte the same. It works only with Nikon's unmodified C 3.01 file and your own keys. [Building](building.md) explains how to check the result.
