<p align="right"><b>English</b> | <a href="how-it-works.zh-CN.md">简体中文</a></p>

# How it works

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

- **The mods become part of the camera's main firmware.** Once installed, they need no card and nothing has to be activated. (Only the **Registered face** mode of [Face priority AF](features/face-priority.md) reads models from the SD card: `ARCINT8.BIN` is required, `L5NET.BIN` is optional. **Shutter sound source → From card** also reads its sound file from the card.)
- **You find them in Nikon's own menus:** Photo shooting, Video recording, Custom Settings and Setup. [Features and menus](features-and-menus.md) shows where each of the 40 features lives.
- **You choose what goes in.** The app always includes `base-essentials`. Its other 8 banks toggle independently for **256 combinations**. See [Mod banks and AF models](modular-banks.md).
- **Your own data stays.** Installing over USB changes neither the start-up code of the camera (bootloader) nor its settings and factory calibration.

## Common questions

**Which way should I install?**<br>
Over USB. It needs no key, makes a verified backup first, and writes only what changed. The SD card way needs your own key and makes no backup.

**Who has tested this?**<br>
**`v0.5.8-beta3` (Beta Prerelease) awaits real-camera testing.** The owner tested some features on a Zf with v0.5.5 or earlier. See [Known limits](known-limits.md) for test coverage by release.

**Who wrote the code?**<br>
AI, on the owner's instructions. See [Read before you start](../README.md#read-before-you-start).

**Can I see which zf-mods version is installed?**<br>
Not in the camera. **Setup menu → Firmware version** shows only a firmware number. If you choose a backup of this camera in the app, it names the version when the file holds a complete published build; otherwise it reports that the firmware is modded.

**Can I change my choice of banks later?**<br>
Yes. Install again with a different selection. The app writes only the changed blocks, and your camera settings stay. Before removing a bank, set its options back to Nikon's defaults (for example Image area FX and Video file type H.264/H.265).

**What if Nikon releases a new firmware?**<br>
Installing any Nikon firmware file removes the mods. zf-mods works only with **C 3.01**.

**Do I need the SAPP card after installing?**<br>
Not for normal use. Keep it as your recovery card.

**Can I go back?**<br>
Yes, see [Recovery](recovery.md#go-back-to-nikons-firmware). Keep your first backup forever.

**Does it affect the warranty?**<br>
Modified firmware can void it, and it can potentially brick the camera.

## Menus, My Menu and saved settings

| | How it behaves in v0.5.8-beta3 |
| --- | --- |
| **Saving** | The camera saves added settings alongside Nikon's own during a **normal power-off**. Sudden battery removal can discard recent changes |
| **Reset photo shooting menu** | Resets the added Photo shooting settings belonging to installed banks (including H+ fps, C15/C30 speeds, Retain full RAW in crop, Auto DX crop, Date stamp and Save grain in RAW) |
| **Reset video recording menu** | Resets the added Video recording settings belonging to installed banks (3:2 / 5.4K choice, added quality/bitrate, Log modes and independent High ISO Log NR, Anamorphic desqueeze and Vertical video rotation; Auto DX crop stays in Photo) |
| **Reset custom settings** | Resets the added Custom Settings items belonging to installed banks (including `a3` AI AF tuning, `a8` Single-point AF detection & Face priority AF, `a10` Focus point color, `d8` crop limits, and `f1`/`g1` 2-page `i` menu defaults) |
| **Reset all settings** | The reset table has **45 entries in total** (14 Nikon entries and 31 additional entries, including the dependent RAW bit depth). It covers Setup menu switches and Hide Creative 1–20 |
| **Save/load menu settings** | Nikon's settings file on the card does not store custom keys, though it may hold an added image area or video format. Load it only on a camera with the same banks. Hide Creative 1–20 clamps loaded settings so hidden styles do not return |
| **My Menu** | All 4 categories (**Photo**, **Video**, **Custom Settings**, **Setup**) enroll the new features (check My Menu after changing installed banks). These cannot be added by themselves: **Battery percentage** (add **Battery info**), **Save grain in RAW** (add **Film grain options**), **Hide Creative 1–20** (add **Manage Picture Control**) and **Shutter sound source** (add **Camera sounds**). **Fenestra** cannot be added |
| **Languages** | All 29 Nikon languages are unlocked across all 13 sales regions. Most added rows include English, Simplified Chinese and Traditional Chinese; other languages fall back to checked English. See [Languages](features/localization.md) |

## Video playback and editing

- **Playback follows the clip.** Open gate clips fill the screen in 3:2, including in preview before playback.
- **Trim video and Save current frame** work only for 8-bit H.265 and H.264, as on Nikon's ZR and Z8. They are grey for RAW clips with an MP4 proxy, for open gate clips and for 5.4K clips.
- **Save consecutive frames** saves open gate and 5.4K frames at the clip's own resolution.
- **Vertical video (`46-vertical-video`)** offers Off plus five rotation modes, written as `.MOV` rotation metadata (Off keeps Nikon's own behavior); playback orientation depends on your player or editor honoring rotation metadata.

## The two version numbers

`03.01.00` and `03.01.02` contain exactly the same mods. Only the number differs.

- **Over USB** either number works identically.
- **From an SD card,** choose `03.01.02` for a camera on Nikon's `03.01.00`, and a higher number such as `03.01.03` for a camera already showing `03.01.02`. The app can set `03.01.01` to `03.01.99`. The owner's Zf accepted a lower number with v0.5.5 or earlier installed. With the current release, installing the same or a lower number from a card has not been tested on a camera.

## Card modules

Open **Setup menu → Fenestra → Modules** to manage `.wlm` files on the card. `00-platform` supplies Fenestra. `32-runtime` works at startup, loading the added code and preparing RAW video data again after a warm start; it has no menu row of its own. After loading a module, open **WonderLantern** and choose its module ID to adjust settings.

<p align="center"><img src="images/menu-setup.png" width="520" alt="Setup menu showing Fenestra and WonderLantern above Format memory card and Language"></p>

<p align="center"><sub>Setup menu with Fenestra and WonderLantern at the top. Emulator screenshot.</sub></p>

- For [Top display](features/topscreen.md), open **Setup menu → WonderLantern → zf-topscreen → Top display**. The page title is **Top screen**.
- For [Overheat 80 °C](features/overheat.md), open **Setup menu → WonderLantern → zf-overheat → Mode**. The page title is **Overheat 80C**.
- **Load one card module at a time.** Multiple modules together can trigger an error screen; remove the card and restart if that happens.
- **Delete older single-feature modules** from `FENESTRA/` — the firmware already includes them and running both causes conflicts. See [the list](install-and-flash.md#old-card-modules-to-delete).

**If Fenestra reports an abnormal shutdown:** choose **Setup menu → Fenestra → Shutdown guard → Clear abnormal flag**. If needed, switch the camera off and delete `FENESTRA/boot-zf.flag` on a computer.

**If the camera reports a card error at start:** put an unlocked SD card with free space in the **SD slot** (a microSD card alone is not enough).

**Module files:** delete every `._*` file inside `FENESTRA/`. Use names of at most 15 characters before `.wlm` (lowercase letters, digits, `-` and `_`). Badly named or `._*` files are skipped instead of blocking module loading, and **Clear abnormal flag** can remove a damaged flag file (simulated, not yet tested on a camera).

## What the SD card way changes

Nikon's update file has five parts. The build changes only the main firmware (**EG**); the other four stay byte-for-byte identical. It works only with Nikon's unmodified C 3.01 file and your own keys. See [Building](building.md).
