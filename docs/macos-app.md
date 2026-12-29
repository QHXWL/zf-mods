<p align="right"><b>English</b> | <a href="macos-app.zh-CN.md">简体中文</a></p>

# The app on a Mac

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

## Install

You need a Mac with Apple silicon and macOS 13 or later. There is no version for Macs with an Intel processor. **Any Mac with Apple silicon is enough**: the app needs no fast graphics, no fast processor and little memory. Python and all tools are included.

1. Download `ZfFirmwareRepacker-<version>-macOS-arm64.zip` from [Releases](https://github.com/QHXWL/zf-mods/releases).
2. Check the ZIP in Terminal and compare the result with the SHA-256 on the release page:

   ```sh
   shasum -a 256 ZfFirmwareRepacker-*-macOS-arm64.zip
   ```

3. Unzip it and move `ZfFirmwareRepacker.app` to **Applications**.
4. Open it. The app is not notarized by Apple, so macOS blocks it the first time. Continue only if the SHA-256 is correct:
   1. Close the message.
   2. Open **System Settings → Privacy & Security** and scroll down to the line about `ZfFirmwareRepacker`.
   3. Click **Open Anyway** and confirm.

   On macOS 13 and 14 you can also right-click the app and choose **Open**.

## Different on a Mac

- **USB port:** the camera appears as `/dev/cu.usbmodem…`. If macOS asks to allow the accessory, click **Allow**.
- **Format card…** formats a card in an SD slot or a USB reader as FAT32 with an MBR partition table. It also works with cards the Mac cannot read. **Tools → Format a card back to GPT…** gives a card GPT and exFAT again. SAPP does not work from a GPT card.
- A card in a USB reader is listed under **Other drives**. The app never formats hard drives or SSDs.
- **Closing the app:** during a transfer, the window button, **Command+Q** and **Quit** in the Dock ask twice.
- **Sleep:** the app keeps the Mac awake during a transfer. Keep a MacBook open and on its charger.

## Use it

1. Agree to the warning, then choose **one folder** for all files. Use a folder on the Mac or on a drive you keep, not a network folder and not the memory card.
2. Follow the top bar from left to right: **Select Mods → AF Models → Prepare → Back up → Build / Flash**. The app exposes all **9 cohesive banks (40 features, 256 zero-conflict combinations)**, 7-slot AF models (16 selectable variants), and the opt-in **Wi-Fi region** switch. The [install guide](install-and-flash.md) shows every step with pictures.
3. While the app reads or writes, the page shows the live log and the progress bar. The log has one line for every block that was written.
4. After a write, the app reads the whole camera again and compares it. Only then does it say **Done**.

## What the app saves

Everything stays in the folder you chose:

| Name | Contents |
| --- | --- |
| `zf-nor-backup-…` | A backup: BL, EG, SNOR, a complete copy, check results and `SHA256.json`, which says what each file is |
| `zf-recovery-…` | The check results of a recovery. This is not a backup |
| `builds` | Update files for the SD card way, each with a receipt and checksums |
| `WRITE-NOT-CONFIRMED.txt` | Only there from the start of a write until the camera was read back |
| `temp` | Temporary copies. The app removes them |
| `app-settings.json` | Language, chosen mods and file locations. No keys |

macOS itself may remember things like the last folder of a file window.

## Update or remove the app

- **Update:** replace the app in Applications with the new one (for **`zf-mods v0.5.8 (Beta)`**, choose the same folder for your files again). Your backups stay as they are. For the camera, see [Update from an earlier version](install-and-flash.md#update-from-an-earlier-version).
- **Remove:** delete the app. It has no installer. Keep your backups.
