<p align="right"><b>English</b> | <a href="windows-app.zh-CN.md">简体中文</a></p>

# The app on Windows

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

## Install

You need 64-bit Windows 10 or 11 on a normal PC processor (x64). There is no version for Windows on ARM. According to the program files, Windows 10 needs version 1607 or newer. That oldest version was not tested. **A normal weak PC is enough**: one processor core, no graphics card and no large memory. Python and all tools are included.

1. Download `ZfFirmwareRepacker-<version>-Windows-x64.zip` from [Releases](https://github.com/QHXWL/zf-mods/releases).
2. Check the ZIP in PowerShell and compare the result with the SHA-256 on the release page:

   ```powershell
   Get-FileHash .\ZfFirmwareRepacker-*-Windows-x64.zip
   ```

3. Extract the **whole** ZIP into a new folder on a local drive.
4. Run `ZfFirmwareRepacker.exe`. Keep `zf-repacker.exe` and the `sapp` folder beside it.

The app is not signed, so Windows may show a warning about an unknown publisher. Only continue if the SHA-256 is correct.

> [!NOTE]
> **`v0.5.8-beta3` (Beta Prerelease) awaits testing on a Windows PC and a physical camera.** Its Windows package was only tested on a Mac with CrossOver, a program that runs Windows apps: it starts, every page is readable, the firmware it builds is correct, and the automatic tests ran with simulated cameras. CrossOver is not Windows. The USB connection, card formatting and the normal graphics mode (Direct3D 12) were not tested there. See [Known limits](known-limits.md) for test coverage by release.
>
> v0.5.6 was tested on one Windows 11 PC with the owner's Zf: many backups and comparisons, **one write of 3 blocks**, after which the camera started and worked normally, and later **a full way back to Nikon's original and a full installation**, 341 blocks each. A new backup after each of the two was correct, byte for byte. After the installation the camera started normally, with version 03.01.02 and the mod menus. It was not started with Nikon's original in between. The app's own USB tool made these writes, not the window.
>
> **Not tested on Windows:** a write to a real camera through the window, or with a pulled cable. Recovery of settings on a real camera. A card in a built-in reader, OneDrive and network folders, Remote Desktop, a PC with 4 GB of memory, and the build of the SD card file with Nikon's file and a key.

## Different on Windows

- **USB port:** the camera appears as `COM…`. Windows may need a few seconds the first time.
- **Format card…** opens the Windows format window, only for memory cards and USB drives, never for built-in drives. Windows may report a card in a built-in reader as a built-in drive. Then use Windows Disk Management. Choose **exFAT**. This does not change a GPT partition table. Change such a card to **Master Boot Record (MBR)** in Disk Management first. Do not format the card in the camera, see [Card](install-and-flash.md#card-choose-it-format-it-copy-sapp).
- **Tools → Format a card back to GPT…** opens Windows Disk Management and shows the steps. Windows may refuse GPT for a card in a card reader.
- **Small screens:** the window can be as small as 640 × 450. Everything scales down to fit, and nothing is cut off. This is the same on a Mac.
- **Closing the app:** during a transfer, the window button and **Alt+F4** ask twice.
- **Old computers and remote desktops:** the app needs Direct3D 12. Windows also offers it in software, so no graphics card is needed. If the window cannot open, the app now says why.
- **Memory:** the app and its tools hold only one copy of the firmware or the flash at a time. In tests on a Mac, they used about 0.5 GB together at most.

## Use it

1. Agree to the warning, then choose **one folder** for all files. Use a folder on a local drive, not a network folder and not the memory card.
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

Windows itself may remember things like the last folder of a file window.

## Update or remove the app

- **Update:** extract the new ZIP into a **new** folder. Do not mix files of two versions. Choose the same folder for your files again. Your backups stay as they are. For the camera, see [Update from an earlier version](install-and-flash.md#update-from-an-earlier-version).
- **Remove:** delete the app. It has no installer. Keep your backups.
