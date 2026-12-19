<p align="right"><b>English</b> | <a href="how-it-works.zh-CN.md">简体中文</a></p>

# How the firmware behaves

This page describes how the v0.5.0 build behaves on a Nikon Zf running C 3.01. The author installs and uses these builds on their own Zf. The [README](../README.md#features) says, feature by feature, what is confirmed on that camera and what is only checked in simulation.

## One build, no switch

There is one build, and it contains every feature. You do not choose features when you build the update, because they share Nikon's menus, saved settings and video paths.

The features are part of the camera's main firmware. There is no arm file and no card plugin to load. After the update they appear in Nikon's Photo shooting, Video recording and Setup menus.

## Menus, My Menu and saved settings

- **Saving.** The new settings are saved with Nikon's own settings, when you switch the camera off in the usual way. If you cut the power or pull the battery first, recent changes can be lost.
- **Reset all settings.** It also resets the new settings. Battery percentage and Focal length display go back to On, Auto DX crop to Off and Retain full RAW in crop to On.
- **Save and load menu settings.** Nikon's settings file on the card does not contain the new settings.
- **My Menu.** Most added rows can be added to My Menu, for example Anamorphic desqueeze, Focal length display and the added Photo menu rows. A switch inside another page, such as Battery percentage inside Battery info, cannot be added alone. Add Battery info instead.
- **Languages.** All 29 interface languages are available in Setup, Language. Added rows are English in every language, with Simplified and Traditional Chinese for a few rows. The Recall shooting functions rows use Nikon's own text in all 29 languages. See [Languages](features/localization.md).

## Video playback and editing

- **Playback follows the clip.** The camera decides how to show a clip from the clip's own recorded size, not from the frame size selected now. Open gate clips play full screen in 3:2, and the preview picture before you press play is 3:2 too.
- **Editing follows Nikon's ZR and Z8.** Trim video and Save current frame work only for 8-bit H.265 and H.264 clips. They are greyed for RAW clips with an MP4 proxy, for open gate clips and, for now, for 5.4K clips. Save consecutive frames saves open gate and 5.4K frames at the clip's own size.

## Two update targets

Both targets have identical features and differ only in the version number. `03.01.02` is the normal choice. `03.01.00` exists for installing over a camera that is already on `03.01.02`. The author's camera accepted an older version number. How Nikon's update menu treats a file with the same version number as the one on the camera is unproven.

## Going back to stock

Install Nikon's unmodified `Z_f_0301.bin` (`03.01.00`) from a card, the same way as any update. If the camera does not take it, install the other target of this firmware first, then Nikon's file. Going back through the update menu has not been tested on a camera. [Building the update](building.md) has the steps.

## Card modules

The build includes the Fenestra runtime (Setup menu, Fenestra and WonderLantern). Separate `.wlm` modules still load from the card.

<img src="images/v020-setup-menu.png" width="520" alt="Setup menu showing Fenestra and WonderLantern above Format memory card and Language">

<sub>Emulator screenshot from the v0.2.0 build: the Setup menu with Fenestra and WonderLantern at the top.</sub>

- **Modules that go with this build:** [Top display](features/topscreen.md), [Focus spoof](features/focus-spoof.md) and [Thermal control](features/overheat.md).
- **Do not load the old single-feature modules** for subject detection, battery, burst, crop, N-RAW, ProRes, ProRes RAW, Log or anamorphic. The firmware replaces them, and loading them alongside it will conflict.

## What changes in the update file

`merge.py` changes only the main application part of Nikon's update file. The other four parts stay byte for byte the same. It works only on Nikon's unmodified C 3.01 file, so it cannot be applied on top of another modified firmware. After building, `shasum -a 256 -c RELEASE-HASHES.txt` confirms that your files match the release; see [Building the update](building.md).
