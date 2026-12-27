<p align="right"><b>English</b> | <a href="modular-banks.zh-CN.md">简体中文</a></p>

# Mod groups and AF models

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

The app sorts all 33 mods into groups. **The essentials are always included.** You switch the other eight on or off in step 1, in any combination. Every combination was built and checked on the computer. On the owner's Zf, eleven of them were written and read back with v0.5.5.

## The groups

| Group in the app | What is inside | Name for the command line |
| --- | --- | --- |
| **Essentials + Fenestra** | **Always included.** All 29 languages, battery percentage, focal length, Pixel Shift merge, shutter sound, menus, saved settings, and Fenestra for card modules | `base-essentials` |
| **Photo & Stills** | New image areas, Auto DX crop, full RAW in crop, RAW in C15 and C30, Recall shooting functions, faster H+, short intervals | `photo-shooting` |
| **Video & Log** | N-RAW, ProRes RAW, ProRes 422, open gate, 5.4K, H.265 bitrate, S-Log3 and Log3G10, noise reduction in Log, anamorphic desqueeze | `video-log` |
| **Focus Assist** | Manual lens assist, focus point color | `focus-lens` |
| **Controls & PicCtrl** | Cloud Picture Controls, hide Creative 1–20, Delete button, more control in AUTO | `controls-picctrl` |
| **Shutter Shield** | Closes the shutter at power-off or lens change. Both switches start at Off | `shutter-shield` |
| **LV 60 Hz & Z8 ID** | 60 Hz live view for photos, Z8 lens ID. Both switches start at Off | `focus-spoof` |
| **QWERTY Keyboard** | QWERTY layout when you enter text, except for file names | `qwerty-keyboard` |
| **AF Models** | Better subject detection. You choose the data in step 2 of the app | `af-models` |

**Good to know**

- **Delete or Fn set to Choose image area** reaches the new image areas only if **Photo & Stills** is installed, too.
- **The added rows in the Setup menu** come from several groups. You see only the rows of the groups that you installed.
- **Reset photo shooting menu, Reset video recording menu and Reset custom settings** cover the added settings of the installed groups.
- **If you remove a group and add it again later,** its switches are as you left them, because the camera keeps the saved values. This follows from the code and was not tested.
- **Check My Menu after you change the groups.** A saved row of a group can turn into another added row or disappear. Remove a wrong row and add the right one again. With the same groups, your rows stay as they are.

**Wi-Fi region** is not a group. It has its own switch below the groups, is off by default, and **All banks** does not include it. Read [Wi-Fi region](features/wifi-region.md) first.

## AF models

Nikon's firmware holds seven sets of subject detection data. In step 2 you choose for each one: Nikon's original, or a retrained set.

| Slot | Subject | Recommended | Also available | Made by |
| :---: | --- | --- | --- | --- |
| 1 | People | Optimized | – | [YCX81](https://github.com/YCX81/expeed7-models) |
| 2 | Animal | Optimized | – | [YCX81](https://github.com/YCX81/expeed7-models) |
| 3 | Bird | E7.5-preview | V4, V3 CAL, V3, V2 | [NNIIYYYX](https://github.com/NNIIYYYX/e7.5-preview) (E7.5), [YCX81](https://github.com/YCX81/expeed7-models) |
| 4 | Vehicle | Optimized | CAL | [YCX81](https://github.com/YCX81/expeed7-models) |
| 5 | Airplane | Optimized | – | [YCX81](https://github.com/YCX81/expeed7-models) |
| 6 | Auto · animals | V2 | V1, CAL | [YCX81](https://github.com/YCX81/expeed7-models) |
| 7 | Auto · vehicles and airplanes | V2 | V1, CAL | [YCX81](https://github.com/YCX81/expeed7-models) |

Not sure? Keep the recommended ones. There is no switch in the camera: to change a model, install again. See [Better subject detection](features/subject-models.md).

## Which way allows which choice

| | USB in the app | SD card in the app | [`scripts/merge.py`](building.md) |
| --- | :---: | :---: | :---: |
| Choose groups | ✅ | ✅ | All mods |
| Choose AF models | ✅ | ✅ | Recommended |

<details>
<summary><b>Command line options</b></summary>

`scripts/sapp/zf_sapp_usb.py` takes the names from the first table:

- `--banks all`, `--banks minimum`, or a list such as `--banks video-log,focus-lens`
- `--af slot=variant` for a single AF model

</details>
