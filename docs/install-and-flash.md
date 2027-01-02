<p align="right"><b>English</b> | <a href="install-and-flash.zh-CN.md">简体中文</a></p>

# Install zf-mods on your Zf

[Home](../README.md) &nbsp;·&nbsp; **Install** &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Read before you start.** If you do not agree, stop now.
>
> - **Warranty and data:** the mod can void your warranty and erase your data. Everything is provided "as is", without any warranty. The project is not affiliated with Nikon.
> - **Where AI errors can be:** anywhere. AI wrote the camera mods, the build scripts, the Mac and Windows apps, the scripts for USB, the tests and these guides. The camera firmware has no public documentation, so AI can have misunderstood it. Some errors may only show on another camera, lens, card or computer, or after a long time.
> - **What the tests show:** they ran on simulated cameras and on the owner's Zf only. They do not prove that a mod is safe. Do not assume that a person or an expert has checked every line.
> - **What you must do yourself:** understand how the mod works before you use it. Read the guide for your step, and ask AI agents if something is unclear, but their answers can be wrong, too. No instructions are completely foolproof. If you cannot judge the risk, do not install the mod.
> - **If something goes wrong:** you repair your camera yourself, even if you followed every step, or if the app, a guide or a mod caused it. The [recovery guide](recovery.md) is all there is, and it might not work for you. Make a backup first and keep a copy in a second place.
> - **Issues:** you can open one. Name the file or page and the version, and describe the error. Calls for help with a bricked camera, and damage that is your own fault, will be removed. Never post backup files, keys, names or serial numbers.
> - **Your own files:** to build a firmware file, you need your own Nikon file and your own keys. Do not ask for them.
> - **Code from other projects** is listed in [Credits](credits.md) and has its own terms.

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**On this page:** [Choose your way](#choose-your-way) · [Before you start](#before-you-start) · [Install over USB](#install-over-usb) · [Update](#update-from-an-earlier-version) · [If something goes wrong](#if-something-goes-wrong) · [Install from an SD card](#install-from-an-sd-card) · [Reference](#reference)

## Choose your way

> 📘 **AnyZcam guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Operations guide](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md)

| | USB cable (recommended) | SD card |
| --- | --- | --- |
| **You need** | The app, an SD card, a USB-C data cable | The app, an SD card, Nikon's `Z_f_0301.bin` and your own key |
| **Key** | Not needed | Needed. This project does not provide keys |
| **Backup** | Made and compared before anything is written | **None** |
| **Go to** | [Install over USB](#install-over-usb) | [Install from an SD card](#install-from-an-sd-card) |

## Before you start

> 📘 **AnyZcam guides:** [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [Card requirements](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md#universal-requirements-all-verified-models) · [ZFlashKit's card tool](https://github.com/AnyZcam/cardtool#readme)

- [ ] The camera is **fully working**: it starts, takes pictures and shows its menus. If not, go to [Recovery](recovery.md).
- [ ] The camera runs Nikon's **C 3.01** (**Setup menu → Firmware version**) or an earlier zf-mods version, see [Update from an earlier version](#update-from-an-earlier-version). If not, update it with Nikon's own file first. (A backup alone works with any valid firmware version.)
- [ ] The computer is a **Mac with Apple silicon** and macOS 13 or later, or a PC with **64-bit Windows 10 or 11**. There is no version for Macs with an Intel processor or for Windows on ARM.
- [ ] The mode dial is on **P, S, A or M**. On AUTO, **d6 Shutter type** may show Auto after the installation, even if you had chosen another type. Then choose it again.
- [ ] The battery (EN-EL15c) is **fully charged**. If the camera loses power during the write, it may not start until you finish a recovery.
- [ ] The USB-C cable carries **data** and goes straight into the computer, without a hub.
- [ ] You have an SD card whose photos and videos are **copied to the computer**. It will be erased.
- [ ] The computer has **2 GB** of free space. A laptop stays open and on its charger.
- [ ] Old `zf-*.wlm` card modules from [this list](#old-card-modules-to-delete) are deleted.

**Your settings and photos:** an installation writes only the firmware. Your camera settings and the calibration stay. Only the card you format is erased.

The backup and comparison each took about 41 seconds on the owner's Mac. The app reads the whole firmware and **writes only the blocks that differ**. A first install of all v0.5.5 mods changed 339 of 1,208 blocks. At about 1.5 seconds per block, that took about 9 minutes. **`v0.5.8-beta3` (Beta Prerelease) awaits real-camera timing, installation and Windows PC testing.**

---

## Install over USB

> 📘 **AnyZcam guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [Backup](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#6-backup-flow-card-files-vs-raw-nornand-boundary) · [Read and write blocks](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#4-nor-observation-backup-and-mutation-verbs)

The camera starts a small service program called **SAPP** from the SD card. The mods never change the camera's own start-up code (the bootloader), so SAPP can normally be started again even if the main firmware no longer runs.

The numbers match the top bar of the app: **1 Select Mods · 2 AF Models · 3 Prepare · 4 Back up · 5 Build / Flash**. The buttons at the bottom also go from left to right in the order you need them. **5 Build / Flash is not there at the start.** It appears only after your backup was compared with the camera.

### Start: one folder for everything

1. Download the app from [Releases](https://github.com/QHXWL/zf-mods/releases). Compare the SHA-256 of the ZIP with the release page: [on a Mac](macos-app.md#install) · [on Windows](windows-app.md#install). Then extract the **whole** ZIP.
   - **Mac:** open `ZfFirmwareRepacker.app`. If macOS blocks it, open **System Settings → Privacy & Security** and choose **Open Anyway**.
   - **Windows:** keep the whole folder together and run `ZfFirmwareRepacker.exe`. Windows may warn about an unknown publisher.
2. Read the red page. Continue only if you agree.
3. Choose **one folder** for backups, builds, settings and temporary files. The app saves nothing anywhere else on the computer. Use a folder on the computer or on a drive you keep, **not** the memory card, and choose the same one every time.

<p align="center"><img src="images/guide/01-folder.png" width="560" alt="The dialog Choose one folder for all files with a red arrow at the button Choose a folder"></p>

### 1 and 2. Select Mods, AF Models

Switch groups of mods on or off. Keep the suggested AF models if you are unsure.

### 3. Prepare

#### Card: choose it, format it, copy SAPP

1. Click your SD card in the list. The app never chooses a drive for you. Other drives are hidden under **Other drives, not SD cards**. A card in a USB reader can also be listed there.
2. The app asks again. **Check the name and the size**, because the next steps can erase this drive.

<p align="center"><img src="images/guide/02-drive.png" width="560" alt="The caution Is this the right drive, with a red arrow at the button Yes, use this drive"></p>

3. **Format the card. This erases everything on it.** Copy your photos to the computer first.

> [!IMPORTANT]
> **Do not format the card in the camera for this step.** The app may then not see the card correctly, and you cannot copy any files to it. Format it on the computer as **exFAT** with **Master Boot Record (MBR)**.

- **Mac, Disk Utility:** choose **View → Show All Devices**, select the card itself (the top line, not the volume below it), and click **Erase**. Set **Format** to **ExFAT** and **Scheme** to **Master Boot Record**.
- **Windows, Disk Management:** right-click **Start** and open **Disk Management**. Check the size to find your card. If its properties show **GUID Partition Table (GPT)** under **Volumes**, delete its volumes and choose **Convert to MBR Disk**. Then create a **New Simple Volume** with **exFAT**. If the card is already MBR, right-click it in File Explorer, choose **Format** and select **exFAT**.
- **In the app:** **Format card…** asks twice. On a Mac it formats SD cards of any size up to 2 TB, in an SD slot or a USB reader, as **FAT32 with MBR**, which also works for SAPP, and then checks the result. On Windows it opens the Windows format window, only for memory cards and USB drives: choose **exFAT**. If Windows reports a card in a built-in reader as a built-in drive, use Disk Management.

**If formatting fails,** read how the tool of your computer works, then finish there: Apple's guide to [Disk Utility](https://support.apple.com/guide/disk-utility/erase-and-reformat-a-storage-device-dskutl14079/mac), or Microsoft's guides to [Disk Management](https://learn.microsoft.com/en-us/windows-server/storage/disk-management/overview-of-disk-management) and [converting between GPT and MBR](https://learn.microsoft.com/en-us/windows-server/storage/disk-management/change-disk-partition-scheme).

After formatting, click **Refresh Drives** and choose the card again.

<p align="center"><img src="images/guide/03-format.png" width="760" alt="The Card step with a red arrow at the button Format card"></p>

<p align="center"><img src="images/guide/04-format-last.png" width="560" alt="The amber warning before formatting with a red arrow at the button Delete and format"></p>

4. Click **Copy SAPPLED.BIN…** and confirm twice.

<p align="center"><img src="images/guide/05-copy-sapp.png" width="760" alt="The Card step with a red arrow at the button Copy SAPPLED.BIN"></p>

Already have a card with SAPP? Click **I have a SAPP card**. A card without a readable format appears in the list too, on Windows and on a Mac. Use **Format card…** for it.

#### Connect: start the camera in SAPP

1. Eject the card and put it in the camera's **SD slot**, not the microSD slot.
2. Switch the camera **off**.
3. Hold **`i`, Delete and `OK`** together, switch the camera **on**, and keep holding for **2 to 5 seconds**. Then let go.
4. The screen **stays dark** and the green card lamp **blinks**. This is correct.
5. Connect the USB-C cable **within 30 seconds**. After that SAPP stops with [code 23](sapp-error-codes.md#error-codes) and must be started again. If macOS asks to allow the accessory, click **Allow**. Windows may need a few seconds the first time.
6. Click **Check connection**. This only reads from the camera.

| Green card lamp | Meaning |
| --- | --- |
| Fast flicker | SAPP is starting |
| 2 blinks, pause | Ready. Connect USB-C |
| 3 blinks, pause | Connected and idle |
| 5 blinks, pause | Working, or just connected. Wait, do not touch the battery |
| 1 long blink, then many short ones | An error code. Count the short blinks and look them up in [SAPP: lamp codes and errors](sapp-error-codes.md#error-codes). If the signal repeats, the fault is confirmed and you can [restart SAPP](sapp-error-codes.md#restart-sapp-or-leave-it-on) |
| The screen shows a picture | SAPP did not start. See [If something goes wrong](#if-something-goes-wrong) |

The lamp never stays lit. These patterns come from the source code of the SAPP version in the app. When to restart SAPP and when to leave it on: see [this table](sapp-error-codes.md#restart-sapp-or-leave-it-on).

<p align="center"><img src="images/guide/06-check-connection.png" width="760" alt="The Connect step with a red arrow at the button Check connection"></p>

### 4. Back up

#### Back up the whole camera

First the app asks whether the camera works. Click **THE CAMERA IS FULLY WORKING** only if that is true. The backup itself only reads from the camera. If it is not, click **It is not working · Recovery** and follow the [Recovery guide](recovery.md).

<p align="center"><img src="images/guide/07-camera-works.png" width="760" alt="The question Is your camera fully working, with a red arrow at the button THE CAMERA IS FULLY WORKING"></p>

Click **Back up now**. The app saves everything: the bootloader (**BL**), the firmware (**EG**), the settings and calibration (**SNOR**), and one complete copy.

<p align="center"><img src="images/guide/08-back-up.png" width="760" alt="The Back up step with a red arrow at the button Back up now"></p>

While the app reads or writes, the page shows the live log, and the progress bar is below it.

<p align="center"><img src="images/guide/19-reading.png" width="760" alt="The live log and the progress bar during the backup"></p>

#### Verify the backup

The comparison starts by itself. The app reads the whole camera a second time and compares it with the saved file, **byte by byte**. It also checks that the saved firmware (EG) is valid. If all 134,217,728 bytes are identical, **5 Build / Flash** appears in the top bar.

<p align="center"><img src="images/guide/10-verified.png" width="760" alt="The Verify backup step after a successful comparison, with a red arrow at the button Next, Build / Flash"></p>

If the comparison did not run or stopped, click **Compare with the camera**.

<p align="center"><img src="images/guide/09-verify.png" width="760" alt="The Verify backup step with a red arrow at the button Compare with the camera"></p>

If the two are **not** identical, check the cable and click **Back up again**.

> [!IMPORTANT]
> Your **first** backup, made with Nikon's firmware on the camera, is the simplest way back. Copy its folder to a second drive and never delete it. **Open Backup Folder** shows it. The button is on this page and in the **Tools** menu.

### 5. Build / Flash

1. The app finds the starting firmware by itself: a backup with Nikon's firmware, or else the backup you just made. To use a different one, click **Choose another file…** and pick `nor-full-128m.bin` from a backup with C 3.01. It may already hold mods. Nikon's download `Z_f_0301.bin` does **not** work here, because it is encrypted.
2. **Version number shown by the camera:** `03.01.00` is preselected, the same number as Nikon's. `03.01.02` is the other choice. Both hold the same mods, so you can leave it. The app always writes only the blocks that differ, and checks every block right after writing it.
3. Click **Check without writing**. The app builds the firmware and compares it with the camera. **Ready to build** means that every changed place, the code around it and every hook passed the check.

<p align="center"><img src="images/guide/11-check.png" width="760" alt="The Build / Flash step with a red arrow at the button Check without writing"></p>

4. Click **Write to camera…**.

<p align="center"><img src="images/guide/12-write.png" width="760" alt="The finished check with a red arrow at the button Write to camera"></p>

5. Read the summary, tick the box and click **Continue**.

<p align="center"><img src="images/guide/13-confirm.png" width="560" alt="The first confirmation with a red arrow at the button Continue"></p>

6. This is the last warning. Click **Write to camera now** only if you accept the risk.

<p align="center"><img src="images/guide/14-last-warning.png" width="560" alt="The last warning with a red arrow at the button Write to camera now"></p>

<p align="center"><img src="images/guide/20-writing.png" width="760" alt="The live log and the three progress bars during the write"></p>

> [!WARNING]
> Until the app says **Done**: do not unplug the cable, switch the camera off, close the app or let the computer sleep.
>
> If the cable comes loose anyway, plug it back in **within 25 seconds**. If it is the same camera, the app then continues. See [The write stopped halfway](recovery.md#the-write-stopped-halfway).
>
> All other buttons are locked during this time. If you try to close the app, it asks twice. A force quit cannot be stopped by any app: the write then goes on in the background, and the app tells you what to do when you open it again.

### Finish

1. Unplug USB-C.
2. Take the battery **out**, put it back in, turn the photo/video lever to **photo**, and switch the camera on **without** holding any buttons.
3. **Did it work?** Look for **Fenestra** in the **Setup menu**. Every mod installation includes it. The camera's firmware number alone cannot identify a mod release. If you updated from an earlier release with the `focus-lens` bank, check for **Match sensitivity** and **Auto learn** under **Custom Settings → a Focus → Face priority AF**. See [Menu positions](menu-positions.md) for other settings.
4. Test the camera before you use it for anything important: take a photo, record a short clip, play both back, focus with each of your lenses, and switch the camera off and on.

Do you want Nikon's firmware back later? See [Go back to Nikon's firmware](recovery.md#go-back-to-nikons-firmware).

`SAPPLED.BIN` can stay on the card. The camera only starts it while you hold the three buttons. Keep this card as your **recovery card**. Formatting it erases `SAPPLED.BIN`: use another card for pictures, or copy SAPP to it again before you need it.

---

## Update from an earlier version

> 📘 **AnyZcam guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Read and write blocks](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#4-nor-observation-backup-and-mutation-verbs)

A camera that already runs mods works too. You do not need Nikon's original firmware, and you do not need to go back to it first. Installing a firmware file from Nikon removes the mods.

1. Get the new app and choose the **same folder** as before. The app remembers your mods from v0.5.6. After v0.5.5 or older, choose them again.
2. Coming from v0.5.1 to v0.5.6: if **Power-off shutter shield** is on, switch it off in the Setup menu before you update. It can make the camera start a second time after switch-off (seen in the emulator, not on a camera).
3. Make a **new backup** and keep the old ones, above all the first.
4. Go on as in [Install over USB](#install-over-usb).

### What changes for you in v0.5.8-beta3

The `focus-lens` bank updates [Face priority AF](features/face-priority.md) and [AI AF tuning](features/ai-af.md). If you use Registered face, back up your SD gallery before updating. Beta3 imports FPG2, FPG1 and Z5VG galleries and saves in FPG3 format. **Auto learn defaults to OFF.** See the [changelog](../CHANGELOG.md) for the four tracking styles and earlier fixes.

- **v0.5.8 introduced seven features** including [Save grain in RAW](features/clean-nef-grain.md) (`45`), [Vertical video](features/vertical-video.md) (`46`), [Single-point AF detection](features/spaf-subject-detection.md) (`47`), [Date stamp](features/date-stamp.md) (`48`, JPEG-only), [2-page `i` menu](features/imenu-page2.md) (`49`, `f1`/`g1` Page 1/2 & Page 2/2), [Face priority AF](features/face-priority.md) (`50`, separate SD weights required for Registered face), and [AI AF tuning](features/ai-af.md) (`51`).
- **Updated Custom Settings layout:** `AI AF tuning` sits under **`a3`**, `Single-point AF detection` and `Face priority AF` sit under **`a8`**, and **`a10 Focus point display`** contains **`Focus point color` ONLY**. Most new rows can also be added to **My Menu**; see [Menu positions](menu-positions.md) for the exceptions.
- **Reset all settings** has 45 entries in total (14 Nikon entries and 31 additional entries, including the dependent RAW bit depth). Photo, Video and Custom Settings also have separate resets. See the [changelog](../CHANGELOG.md) for other v0.5.7 and v0.5.8 fixes.
- **Coming from v0.5.1–v0.5.6:** check the notes below too — **High ISO NR for Log** is a separate setting (starts at **Off**), **d6 Shutter type** follows what it shows, **Z8 lens body ID** and **Photo live view 60 Hz** moved from `a12` to Setup directly above **Battery info** (keeping prior saved choices), check **f2`/`g2** Delete & Fn rows once, **HX/4:3/2.39:1/65:24 RAWs** are always full-size FX-compatible NEFs (~31 MB), accelerated **H+ Lossless RAW** uses 14-bit containers (~27% larger), and **S-Log3/Log3G10** color tables changed.
- To restore your previous mods, open **Recovery** and pick the backup marked **Before write** from the day you installed `v0.5.8-beta3`.
- **Before you go back to Nikon's firmware or an older release,** do the checklist in [Go back to Nikon's firmware](recovery.md#go-back-to-nikons-firmware).
- **From v0.3.0 only:** check **Retain full RAW in crop** once. Its saved value has had the opposite meaning since v0.3.1.
- **Version number:** `03.01.00` and `03.01.02` do not distinguish mod releases.

More: [Features](features-and-menus.md) · [Mod banks](modular-banks.md) · [Known limits](known-limits.md).

### How the app checks your file

The app looks at the starting file and checks it in one of two ways:

| Your file | Check | Then |
| --- | --- | --- |
| **Unmodified C 3.01** | Its SHA-256 must be exactly Nikon's | The mods are added |
| **With mods** | It must be a published zf-mods release (known SHA-256), or have a correct or an erased checksum. The camera's own update menu can leave it erased | The app takes the mods out of a copy and rebuilds Nikon's original. Only if that has Nikon's exact SHA-256, the new mods are added |

- **Every published zf-mods version works, from v0.2.0 on**, with any selection of mods and AF models.
- **Mods from other authors work too** if they use the empty areas of the firmware and small changes (hooks), like zf-mods does.
- Nothing of the old mods remains, except an AF model that you choose to keep, and only the blocks that differ are written.

### An AF model from someone else

If the camera holds an AF model that is not from zf-mods, the app shows a warning. **You can continue.** Choose one of two:

| Choice | Result |
| --- | --- |
| **Overwrite it with the AF models of this app** (preselected) | The app writes the model you chose in step 2. If you chose Nikon's there, or no AF models at all, Nikon's original comes back |
| **Do not touch it** | It stays exactly as it is. The author of zf-mods has not tested it. All other mods are installed. The app does not offer this if the backup has an erased checksum, because nobody can say whether the model is complete |

<p align="center"><img src="images/guide/21-af-model.png" width="760" alt="The warning about an unknown AF model, with a red arrow at the two buttons Overwrite it with the AF models of this app and Do not touch it"></p>

A model that zf-mods offers, but that was edited afterwards, also counts as unknown. No internet is needed.

**If Nikon's AF model cannot be restored,** the app writes nothing and shows what you can do: switch to **Do not touch it** if the app offers it, install Nikon's C 3.01 first, or choose a file with the original C 3.01 EG. The app's own AF models are based on Nikon's, so they cannot be written in that case either. This did not happen in any test with a complete backup.

### No usable EG file

Some mods change too much, and a damaged file cannot be used either. Then the app writes nothing and asks for Nikon's original C 3.01. You have two ways:

1. **Reinstall Nikon's C 3.01.** Do this if you have **no EG file and no keys**. You only need Nikon's own update file and an SD card: follow [Go back to Nikon's firmware](recovery.md#go-back-to-nikons-firmware). Then start again with [Install over USB](#install-over-usb). The new backup is your starting file.
2. **Choose a file with the original C 3.01 EG:** `eg2110_030100.bi`, or `nor-full-128m.bin` from a backup made with Nikon's firmware. The app accepts it only with this SHA-256: `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8`.

Computer tests used earlier releases, real backups of the owner's modded Zf and test files with simulated mods and AF models. The rebuilt firmware matched Nikon's original byte for byte. On the owner's Zf, eleven selections of the v0.5.5 mods and Nikon's original were written over each other with changed blocks only. The app then read the whole camera back, and it was identical to the built file every time. Real-camera and Windows testing of `v0.5.8-beta3` is pending.

---

## If something goes wrong

> 📘 **AnyZcam guides:** [Error table](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#8-error-taxonomy-and-handling-matrix) · [Errors and recovery](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [USB connection](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#1-device-discovery-transports-and-locking)

| What you see | What to do |
| --- | --- |
| The camera starts normally instead of SAPP | Check that the card is in the SD slot, and hold all three buttons **before** you switch on. Then format the card on the computer as exFAT with Master Boot Record, and copy SAPP again |
| The app finds no camera | The lamp must blink. Try another cable or port without a hub, then click **Refresh USB SAPP Ports** |
| "The USB connection broke off" | The app already tried three times. Look at the lamp first. With 5 blinks, wait and touch neither the battery nor the cable. If the cable is already out, plug it back in. With 2 or 3 blinks, leave the camera on, plug the cable directly into the computer, without a hub, and click **Check connection**. Repeat the step only after a backup or a check, because those only read. If this happened during a write, follow [The write stopped halfway](recovery.md#the-write-stopped-halfway) |
| "The camera stopped answering over USB", or the lamp repeats **one long blink and many short ones** | SAPP stops itself after a USB fault and does not come back by itself. The number of short blinks is an [error code](sapp-error-codes.md#error-codes). What to do for each signal: [Restart SAPP, or leave it on?](sapp-error-codes.md#restart-sapp-or-leave-it-on) If this happened during a write, follow [The write stopped halfway](recovery.md#the-write-stopped-halfway) |
| "The camera reports that a flash operation failed earlier" | [Restart SAPP](sapp-error-codes.md#restart-sapp-or-leave-it-on) once. Repeat the step only if nothing was written yet. If the message comes back, do not write to this camera. This guide has no further step for that |
| "The SAPP on this card cannot read and write single blocks" | The card holds another SAPP. Copy the one from this app: step 3, **Copy SAPPLED.BIN…** |
| "More than one USB port found" | Unplug the other USB devices, or click the port of the camera |
| "Another program, or a write that still runs in the background, is using the camera's USB port" | Close **other** programs that use the camera. **Never stop an earlier copy of this app that may still be writing:** leave the camera on and wait until the message no longer comes. See [The write stopped halfway](recovery.md#the-write-stopped-halfway) |
| The card is not in the list, is shown wrongly, or no files can be copied to it | This can happen when the card was formatted in the camera. Format it on the computer as **exFAT** with **Master Boot Record**, see [Card](#card-choose-it-format-it-copy-sapp). Then click **Refresh Drives**, and look under **Other drives, not SD cards** too |
| **5 Build / Flash** is missing in the top bar | It appears after the backup was compared with the camera. Finish step 4 |
| The backup differs from the camera | Do not use it. Change the cable or port and click **Back up again** |
| "No starting firmware found" | Choose `nor-full-128m.bin` from a backup with C 3.01. It may have mods, if Nikon's original can be rebuilt from it; the app checks this |
| "The app needs Nikon's original C 3.01" | The mods in this file cannot be taken out, or the file is damaged. [Install Nikon's C 3.01 first](#no-usable-eg-file), or choose a file with the original EG |
| "Nikon's AF model cannot be restored" | Switch to **Do not touch it** if the app offers it, install Nikon's C 3.01 first, or choose a file with the original EG. See [An AF model from someone else](#an-af-model-from-someone-else) |
| "Nothing was written to the camera." | A last check found a difference, for example a backup file or a camera that changed. The line below says which one. Repeat the step it names |
| "Another copy of this app … is using the camera" | Only one job can use the camera at a time. Wait until the other one is done |
| A folder is named `INCOMPLETE-do-not-use-…` | That backup failed. Never use its files |
| **The write did not finish** | **Do not start the camera normally.** Leave SAPP on, unless the lamp shows an [error code](sapp-error-codes.md#restart-sapp-or-leave-it-on). If the app shows **Check again**, click that first. Otherwise click **Start recovery**. See [Recovery](recovery.md#the-write-stopped-halfway) |
| **Recovery in this app fails** | Use the [ZFlashKit app](recovery.md#recover-with-zflashkit). Leave the camera in SAPP mode until then. Not after an advanced recovery that stopped, or if the settings may be wrong: see [Advanced recovery](recovery.md#advanced-recovery-snor--eg) |
| The camera stays dark after installing | Look at the card lamp. If it blinks, SAPP is still running: see [Restart SAPP, or leave it on?](sapp-error-codes.md#restart-sapp-or-leave-it-on) If it is dark, take the battery out for a few seconds, turn the lever to **photo** and switch on. If it still does not start, go to [Recovery](recovery.md) |

---

## Install from an SD card

> 📘 **AnyZcam guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

This uses the camera's own update menu. You need Nikon's unmodified `Z_f_0301.bin` (107,820,261 bytes) and your own key. **This way makes no backup.** Make one over USB first.

1. Choose your mods, then open **3 Prepare** and choose **SD Card FW Build**. The app asks you to make a backup first, in step **4 Back up** over USB: at least SNOR, because it holds the settings and the factory calibration of your camera. **Go to the backup (step 4)** takes you there. If the camera is not connected yet, you first prepare the card and start SAPP. You can also continue without one.
2. Add `Z_f_0301.bin` and your key, then click **Validate Key**. Keys are never saved.
3. Pick a version number. `03.01.02` is the normal choice for a camera on Nikon's `03.01.00`. If your camera already shows `03.01.02`, take a higher number, such as `03.01.03`. Every number holds the same mods.
4. Click **Build Firmware**. To copy the file in one step, choose your card and confirm it, hold **Build & copy to SD** and confirm the last warning.
5. If you copy the file yourself, put `Z_f_0301.bin` in the top folder of a card formatted on the computer as exFAT with Master Boot Record. On a Mac, delete `._Z_f_0301.bin` if it appears.
6. Fully charge the battery, unplug USB and insert the card. Choose **Setup menu → Firmware version → Update** and wait until the camera says it is finished. Until then, do not switch it off, do not open the battery or card door.
7. Switch the camera off, then delete `Z_f_0301.bin` from the card.

---

## Check a file (optional)

> 📘 **AnyZcam guides:** [Backup](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#6-backup-flow-card-files-vs-raw-nornand-boundary)

**Tools → Check a file (SHA-256)…** shows the SHA-256 of any file. Paste a published value to compare it. The app also recognises Nikon's original files, and it compares a backup file with the `SHA256.json` beside it, which also says what each file is for.

<p align="center"><img src="images/guide/18-sha256.png" width="560" alt="The SHA-256 dialog with a red arrow at the button Choose a file"></p>

## Command line

> 📘 **AnyZcam guides:** [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [Operations guide](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md) · [Exit codes](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#23-process-exit-codes)

All scripts are in [`scripts/`](../scripts/README.md) and need only Python 3.

```sh
python3 scripts/sapp/zf_sapp_usb.py stage-sappled /Volumes/<CARD>
python3 scripts/sapp/zf_sapp_usb.py probe
python3 scripts/sapp/zf_sapp_usb.py backup --backup-dir ~/Documents/ZfSappBackups
python3 scripts/sapp/zf_sapp_usb.py verify-backup --backup-session ~/Documents/ZfSappBackups/<BACKUP>
python3 scripts/sapp/zf_sapp_usb.py flash-eg --eg <target.eg.bin> --backup-dir ~/Documents/ZfSappBackups --backup-session ~/Documents/ZfSappBackups/<BACKUP>
```

The last command only checks. Add `--apply` to write. On Windows you can also use `.\scripts\build-windows.ps1 -ProbeCamera` and `-BackupCamera C:\Backups\Zf` (add `-ComPort COM3` if needed).

To build the SD card file, run `python3 scripts/merge.py Z_f_0301.bin --all --key-json /path/to/your-key.json`. See [Building](building.md).

---

## Reference

> 📘 **AnyZcam guides:** [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [Protected areas](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#71-nor-danger-unit-map)

### Card requirements

**Recommended: exFAT with Master Boot Record (MBR), formatted on the computer.** Do not format the card in the camera before you copy SAPP or firmware to it.

- MBR partition table, first partition, exFAT (FAT32 also works), 512-byte sectors, up to 2 TB. The owner's working card is MBR with exFAT.
- Better keep the install card as your recovery card. If you want to take pictures with it, format it first, in the camera or with another tool as exFAT. This removes `SAPPLED.BIN`. [Pixel Shift merge](features/pixelshift.md) needs an exFAT card.
- To give a card a GPT partition table again for other devices, use **Tools → Format a card back to GPT…** (GPT with exFAT). It erases the card and warns twice. If it fails, finish in Disk Utility (**ExFAT**, **GUID Partition Map**) or in Windows Disk Management.
- With a **GPT** partition table the camera starts normally and shows **no message**. Some computers create GPT when they format a card.
- For recording the new video formats you need a much faster card than for installing. See [Card speed](known-limits.md#card-speed).
- Only **one** file in the top folder whose name starts with `SAPPLED` and ends with `.BIN`. The camera could start the wrong one.

### What the app reads and writes

| Area of the camera's flash | Backed up | Written |
| --- | :---: | :---: |
| Bootloader (blocks 0–21) | Yes | **Never** |
| Main firmware, called **EG** (blocks 22–1229) | Yes | Only the blocks that change |
| Settings and factory calibration, **SNOR** (inside blocks 1230–2047) | Yes | **Never** when you install mods. Only by the [advanced recovery](recovery.md#advanced-recovery-snor--eg) |

1. **Back up:** reads all 128 MiB, checks each transfer and checks the saved files.
2. **Verify:** reads all 128 MiB again and compares every byte.
3. **Before the write:** makes the camera calculate its checksums once more, so that a changed or different camera is noticed.
4. **Write:** the bootloader is blocked in the code and has no option in the app. The app checks each 64 KiB block before and after it is written.
5. **After the write:** reads all 128 MiB again and compares the firmware, the bootloader and the calibration area.

On the computer, the app writes only into the folder you chose: `zf-nor-backup-…` (backups), `builds`, `temp` and `app-settings.json`. Keys are never saved. macOS and Windows themselves may still remember things like the last folder of a file window.

These checks show that the firmware was copied correctly. They cannot show that it works well.

### Old card modules to delete

Delete these from the `FENESTRA` folder on your card, so that no function runs twice:

`zf-afmodels.wlm` · `zf-battery.wlm` · `zf-anamorphic.wlm` · `zf-crop.wlm` · `zf-burst.wlm` · `zf-nraw.wlm` · `zf-prores.wlm` · `zf-prores-raw.wlm` · `zf-log.wlm` · `zf-focus-spoof.wlm` · `zf-shutter-shield.wlm` · `zf-shield.wlm` · `zf-keyboard.wlm`

### About SAPP

SAPP is made by [AnyZcam](https://github.com/AnyZcam): [ZFlashKit](https://github.com/AnyZcam/ZFlashKit), [ZFlashCore](https://github.com/AnyZcam/ZFlashCore) and [ZFlashCli](https://github.com/AnyZcam/ZFlashCli), under CC BY-NC-SA 4.0. It is free, non-commercial and for educational use. It is an independent project, not affiliated with Nikon, and contains no Nikon code or keys. It uses the camera's own service start mode. Its authors also give no warranty and warn that a failed write can potentially brick the camera and may void its warranty.

This app contains the finished file and copies it to the card.

| The SAPP in this app | |
| --- | --- |
| Source | ZFlashCore v0.2.1, commit [`a4e9eb9`](https://github.com/AnyZcam/ZFlashCore/tree/a4e9eb9), not changed |
| Built with | `python3 scripts/build.py --model zf --dev-extract` (already done, for information only) |
| File | `SAPPLED.BIN`, 324,028 bytes |
| SHA-256 | `f5e90f13be9b2013ad640a120ca506704381459377ed7a6ce532a9742629d2f5` |
| Can do | Read the whole flash, and write single 64 KiB blocks. The ready-made SAPP of ZFlashKit cannot |

Short summaries and all details of the build: [SAPP: lamp codes and errors](sapp-error-codes.md).
