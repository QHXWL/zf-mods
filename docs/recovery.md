<p align="right"><b>English</b> | <a href="recovery.zh-CN.md">简体中文</a></p>

# Recover your Zf

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; **Recovery** &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Read before you start.** If you do not agree, stop now.
>
> - **Warranty and data:** the mod can void your warranty and erase your data. Everything is provided "as is", without any warranty. The project is not affiliated with Nikon.
> - **Where AI errors can be:** anywhere. AI wrote the camera mods, the build scripts, the Mac and Windows apps, the scripts for USB, the tests and these guides. The camera firmware has no public documentation, so AI can have misunderstood it. Some errors may only show on another camera, lens, card or computer, or after a long time.
> - **What the tests show:** they ran on simulated cameras and on the owner's Zf only. They do not prove that a mod is safe. Do not assume that a person or an expert has checked every line.
> - **What you must do yourself:** understand how the mod works before you use it. Read the guide for your step, and ask AI agents if something is unclear, but their answers can be wrong, too. No instructions are completely foolproof. If you cannot judge the risk, do not install the mod.
> - **If something goes wrong:** you repair your camera yourself, even if you followed every step, or if the app, a guide or a mod caused it. This guide is all there is, and it might not work for you. Make a backup first and keep a copy in a second place.
> - **Issues:** you can open one. Name the file or page and the version, and describe the error. Calls for help with a bricked camera, and damage that is your own fault, will be removed. Never post backup files, keys, names or serial numbers.
> - **Your own files:** to build a firmware file, you need your own Nikon file and your own keys. Do not ask for them.
> - **Code from other projects** is listed in [Credits](credits.md) and has its own terms.

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

Take your time. The mods never change the camera's bootloader, so you can normally still start SAPP and write a good firmware back, even if the screen stays black.

> [!IMPORTANT]
> **Recovery only works if you already have a backup, or a dump of the EG firmware, from this Zf or from another Zf with the same firmware version.** It makes no backup and installs no mods.

> [!TIP]
> **If this app fails, use the [ZFlashKit app](#recover-with-zflashkit).** Leave the camera in SAPP mode until then, and do not start it normally after an unfinished write. ZFlashKit writes a saved firmware file back. **Not after an advanced recovery that stopped, or if the app said that the settings may be wrong:** see [Advanced recovery](#advanced-recovery-snor--eg).

## What is happening?

> 📘 **AnyZcam guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Errors and recovery](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [Power cut during a write](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#9-crash-recovery-awareness-power-cut-mid-write)

| Your camera | Go to |
| --- | --- |
| 🔴 Black screen, freezes, or does not start | [The camera does not start](#the-camera-does-not-start) |
| 🟠 The app or the cable stopped during a write | [The write stopped halfway](#the-write-stopped-halfway) |
| 🟠 The lamp gives one long blink and many short ones | [SAPP: lamp codes and errors](sapp-error-codes.md) |
| 🔴 It restarts again and again after you went back to Nikon's firmware | Take the battery out, turn the lever to **photo**, then see [Go back to Nikon's firmware](#go-back-to-nikons-firmware) |
| 🟢 It works, but you want Nikon's firmware back | [Go back to Nikon's firmware](#go-back-to-nikons-firmware) |
| 🔵 **This app fails, or does not run on your computer** | [Recover with ZFlashKit](#recover-with-zflashkit). Not after an [advanced recovery](#advanced-recovery-snor--eg) that stopped, or if the settings may be wrong |
| ⚪ You have no backup | [No stock backup](#no-stock-backup) |

### Two rules

1. **The bootloader is never written.** `nor-bootloader…` is a safety copy, and the app has no option to write it. The settings and calibration (`snor-user…`) belong to your camera alone. Only the [advanced recovery](#advanced-recovery-snor--eg) can write them.
2. **Never delete your backups.** The app never deletes them either.

---

## The camera does not start

> 📘 **AnyZcam guides:** [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [Put SAPP on a card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#5-card-deployment-and-payload-update-rules) · [Errors and recovery](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery)

**Did a write stop halfway?** Then do not start normally. Go to [The write stopped halfway](#the-write-stopped-halfway).

**Does the green card lamp blink?** Then SAPP is still running. See [Restart SAPP, or leave it on?](sapp-error-codes.md#restart-sapp-or-leave-it-on) before you touch the battery.

Otherwise, first take the battery out for a few seconds, put it back, turn the lever to **photo** and switch on without holding any buttons. If that does not help:

### 1. Start SAPP

1. Use a **fully charged** battery.
2. Use your recovery card. If you have none, make one in the app: **3 Prepare → Card**. Your camera cannot format the card now, so format it on the computer as **exFAT** with **Master Boot Record**, or use **Format card…** in the app. See [Card requirements](install-and-flash.md#card-requirements).
3. Put the card in the **SD slot**. Camera **off**.
4. Hold **`i`, Delete and `OK`**, switch **on**, keep holding for 2 to 5 seconds, then let go.
5. The screen stays dark and the green card lamp blinks. Connect USB-C straight to the computer **within 30 seconds**, or SAPP stops with [code 23](sapp-error-codes.md#error-codes).

No blinking, or a long blink with many short ones? See [SAPP: lamp codes and errors](sapp-error-codes.md) and [If something goes wrong](install-and-flash.md#if-something-goes-wrong).

### 2. Write a good firmware back

1. Choose **Tools → Recovery · Restore firmware (EG)…**. It only restores the firmware. A brown bar with **RECOVERY MODE** shows that you are not in the normal install. **← Back to normal mode** at the top right takes you back. In **Prepare → Connect**, click **Check connection**.
2. Choose the firmware:
   - **Choose backup EG…** lists your saved backups. Pick one marked **Stock** for Nikon's firmware, or **Before write** of a version that worked.
   - **Choose EG / NOR File…** opens a file: `nor-full-128m.bin` or `eg-live-before.bin` from a backup folder, or a stock EG.
   - If the file holds mods, the app asks what should go back: **This version, with its mods**, or **Nikon's original, rebuilt from it**. For the original, the app takes the mods out of a copy and checks that the SHA-256 is exactly Nikon's.
   - **This version, with its mods** is offered only for a file that the app read from a camera, in its own backup folder with the receipt beside it. From any other file with mods, for example a build, only Nikon's original can go back. Recovery never installs mods.
   - The checksum at the end of a backup can be missing, for example if the firmware came from an SD card through the camera's own update menu. The app lists such a backup too. If it holds mods of an unknown version, the app restores Nikon's original, rebuilt from it.

<p align="center"><img src="images/guide/15-recovery.png" width="760" alt="The Recovery page with a red arrow at the button Choose EG / NOR File"></p>

   You can check the file with **Check its SHA-256 (optional)**.

3. Click **Check without writing**. The app checks the file, reads the camera once and compares. It writes nothing. **Does it say that nothing needs to be written?** Then the camera already holds exactly this firmware, and **Restore to camera…** stays grey. Continue with [Restart](#3-restart). If the camera does not work with this firmware, start SAPP again and choose another backup.
4. Click **Restore to camera…**, read the summary, tick the box and click **Continue**.
5. **Does this backup work?** The app asks this because it can check that a file is complete, but not that a camera works with it. Confirm only if the camera worked normally with this firmware. Not sure? Click **Choose another backup** and pick one marked **Stock**.

<p align="center"><img src="images/guide/22-backup-works.png" width="560" alt="The question Does this backup work with a red arrow at the button Yes, it works"></p>

6. Confirm the last warning with **Restore to camera now**.
7. Afterwards the app reads the camera again and compares every byte. Wait until it says **Done**, or that the firmware is complete and another area may still differ. Do not unplug anything before that.

### 3. Restart

Unplug USB-C, take the battery out and put it back. Turn the photo/video lever to **photo**, then switch the camera on without any buttons. Check **Setup menu → Firmware version**. Did you write a version with mods back while the mode dial was on AUTO? Then check **d6 Shutter type** and choose your type again if it shows Auto.

---

## The write stopped halfway

> 📘 **AnyZcam guides:** [Errors and recovery](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [Power cut during a write](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#9-crash-recovery-awareness-power-cut-mid-write) · [USB failure codes](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/payload/usb/usb.h#L24-L42)

The camera may now hold parts of the old and the new firmware. That can be repaired.

**Did the USB cable only come loose?** During an install or a recovery, plug it back in **within 25 seconds**. The app finds the camera again, also in another USB socket, checks that it is the same camera and continues. After that time it stops with a message. Leave the camera on, plug the cable back in and follow the points below. The lamp tells you whether to wait, continue or restart SAPP. Usually it shows code 23 by then. Do not start the installation again, and do not make a new backup. If a different camera is connected, or the app cannot tell whether it is the same one, it stops and writes nothing more. It tries this a few times. A backup or a comparison continues only if you use the **same** USB socket.

**Did the drive with the backup folder disappear?** The app has read the whole backup into memory and checked it before the first write. It finishes the write without the drive and compares the camera with checksums at the end. It then says that it saved no files of this check. If the write stops anyway, connect the drive again and follow points 3 to 5 below.

> [!TIP]
> **After a confirmed fault it is safe to unplug USB, take the battery out and restart into SAPP.** Confirmed means: one long blink and many short ones, seen at least twice in a row. It is **not** safe while the lamp shows 5 blinks. See [When is it safe to unplug and restart?](sapp-error-codes.md#when-is-it-safe-to-unplug-and-restart) **Not if the app said [The bootloader has changed](sapp-error-codes.md#the-bootloader-has-changed):** then do not unplug USB, do not switch the camera off and do not take the battery out.
>
> The app never writes the bootloader, and the camera checks the three buttons before it uses the main firmware. This comes from the code of the owner's Zf and from the makers of SAPP. It was not tried on a real camera with half-written firmware.

1. **Do not start the camera normally.**
2. **Look at the green lamp** and find your case:

| Green lamp or message | SAPP | What to do |
| --- | --- | --- |
| **5 blinks**, pause | 🟢 Leave it on | It is still working. Wait. Touch neither the battery nor the cable. If the cable is already out, plug it back in |
| **2 or 3 blinks**, pause | 🟢 Leave it on | Plug the cable directly into the computer, without a hub, and continue with point 3 |
| **1 long and 17 short** (also 18–22, 24, 25, 29) | 🔄 Restart it | SAPP stopped after a USB fault. Nothing is being written any more |
| **1 long and 23 short** | 🔄 Restart it | No computer was connected for 30 seconds. Connect the cable sooner |
| **1 long and 10–16 or 30 short** | 🔄 Restart it | SAPP could not start USB. Use a full battery |
| `no_hello`, or "The camera stopped answering over USB", with **2 or 3 blinks** | 🔄 Restart it | First try another cable or port. With **5 blinks**, leave it on and wait |
| The camera is off, or the battery is empty | 🔄 Restart it | Use a full battery |
| "Another program, or a write that still runs in the background, is using the camera's USB port" | 🟢 Leave it on | A write can continue after the window is closed. If all blocks must be written, it takes more than half an hour (calculated). Open the app and click **Check connection**. As long as this message comes back, keep waiting |

   How to restart SAPP, and the two cases in which you must not: [Restart SAPP, or leave it on?](sapp-error-codes.md#restart-sapp-or-leave-it-on)

3. Open the app again if you closed it and choose the same folder. It shows **The last write was not confirmed**. Click **Open Recovery**. Click **The camera already works** only if the camera has already started normally since that write. It deletes the note about the unfinished write. Do not start the camera just to find out.
4. **Was the app still open, and do you see Check again?** Then every block was already written, but the last comparison is missing or found a difference in the firmware. Leave the camera on. Click it, connect and run **Check without writing**. It only reads and compares the whole flash, with the bootloader and the settings. **Done** then means that the whole flash is as this write should have left it. If this check finds a difference, leave the camera on, click **Start recovery** and continue with point 5.
   **Does the app say that an area outside the firmware differs?** Then there is no **Check again**. Leave the camera on and continue with point 5. If the settings may be wrong, the app opens the [advanced recovery](#advanced-recovery-snor--eg). Recovery cannot write the small area between the firmware and the settings. If only that area differs, this guide has no repair for it. After the recovery, the app then says that this area may still differ, instead of **Done**. It remembers this only until you close it.
5. Otherwise click **Start recovery**, or choose **Tools → Recovery · Restore firmware (EG)…**. Choose the **Before write** entry of the installation that stopped. If a recovery stopped, choose the same entry as before. Then follow [Write a good firmware back](#2-write-a-good-firmware-back) from step 3. **Was it an advanced recovery?** Then the app opens the [advanced recovery](#advanced-recovery-snor--eg) again and asks for both files. Choose the same two again. Do not use the normal recovery instead. **Normal recovery (EG)** in that window is only for people without a settings file: it restores only the firmware, and the settings then stay half-written.

If it stops again, repeat from point 2. Blocks that are already correct are skipped. **If this app fails again, use [ZFlashKit](#recover-with-zflashkit).** Not for an advanced recovery that stopped, and not if the app said that the settings may be wrong: ZFlashKit writes only the firmware, not the settings. In these cases, use our app on another computer.

### Common questions

**Is my camera bricked?**<br>
A black screen in SAPP is normal, and a lamp code only means that SAPP stopped. As long as SAPP starts and you have a good backup, you can write the firmware again.

**How many blocks were written?**<br>
You do not need to know. Recovery compares all 1,208 firmware blocks and writes only those that differ.

**Can I switch the camera on normally to see if it works?**<br>
Not while a write is unfinished. Finish the recovery first.

**The computer still shows the USB port. Is SAPP alive?**<br>
Not always. The port can stay visible after SAPP has stopped. The lamp tells you more.

**Are my settings and the calibration lost?**<br>
Not by an install or the normal recovery: they write only the firmware area, and the app also compares the other areas after a write. An [advanced recovery](#advanced-recovery-snor--eg) writes the settings too. If it stops, they can be incomplete until you finish it.

**Do I need a new backup now?**<br>
No. A backup of a half-written camera is no use for recovery. Keep the one from before the write, and copy it to a second place.

**Can I use a backup folder that I copied or moved?**<br>
Yes, for recovery. A new installation needs a new backup.

**Can I use a backup from another Zf?**<br>
Only its firmware (EG), never its settings (SNOR).

**Can I use a backup from v0.5.5?**<br>
Yes. The app lists the backup folders of v0.5.5 and v0.5.6 and restores from them. v0.5.6 was tested with the backup code of v0.5.5 and a simulated camera that was half written: the firmware came back byte for byte. v0.5.7: tested on a Mac with the app and simulated cameras, including restoring backups after interrupted writes and verifying byte-for-byte readback; not yet tested on a physical camera or a Windows PC.

### Recovery in v0.5.5

The app v0.5.5 looks different. SAPP starts in the same way.

1. Open **3 Install** and choose **SAPP USB**. Click **Recovery** at the top.
2. Under **Recovery source**, click **Choose backup EG…** and pick **Before write · Stock**, or **Choose EG / NOR File…**.
3. Click **Probe Camera**, then **Preflight recovery**. It makes a new backup and writes nothing.
4. Click **Review recovery…**, tick the box, then **Restore EG now**. Wait for **Readback verified**.

The v0.5.5 guide says that the lamp stays lit. That is wrong: it blinks, as in the [lamp table](sapp-error-codes.md#normal-lamp-signals).

---

## Recover with ZFlashKit

> 📘 **AnyZcam guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Download ZFlashKit](https://github.com/AnyZcam/ZFlashKit/releases) · [Flash with ZFlashCore](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#8-the-flash-verb-contract-eg-li-both---check---force) · [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

[ZFlashKit](https://github.com/AnyZcam/ZFlashKit) is the app of our **parent project**, AnyZcam. The USB part of zf-mods is built on it. **Use it if our app fails** or does not run on your computer. It can also write a saved firmware back. **Do not use it after an [advanced recovery](#advanced-recovery-snor--eg) that stopped, or if the app said that the settings may be wrong:** it does not write the settings. Then use our app on another computer. ZFlashKit runs on macOS 12 or later and on Windows 11.

You do not need our app or a new firmware file for this. Give the ZFlashKit app a saved firmware file as it is.

> [!NOTE]
> We read ZFlashKit 0.2.2 and ZFlashCore 0.2.1 in the source code for this section. We did **not** try this way on a camera. AnyZcam's own warnings and terms apply.

**You need one of these files,** with Nikon's firmware or a version that worked:

- `eg-live-after.bin` from a `zf-nor-backup-…` folder, but only from an installation after which the camera worked. Never take it from the installation after which the camera stopped starting,
- `target-recovery.eg.bin` from a `zf-recovery-…` folder,
- `eg-live-before.bin` from a `zf-nor-backup-…` folder.

**ZFlashKit refuses a file whose checksum is missing.** This can happen with `eg-live-before.bin` if the firmware was installed from an SD card with the camera's own update menu. ZFlashKit checks the file before it writes, so nothing has changed on the camera. Then choose one of the other two files, under the same condition. If you have none, use our app on another computer: it repairs the checksum in a copy.

1. Download ZFlashKit from [anyz.cam](https://anyz.cam) or its [releases page](https://github.com/AnyZcam/ZFlashKit/releases).
2. Follow its setup and choose **Zf**. It prepares the card, copies its own SAPP to it and shows the buttons to hold. The card goes in the **SD slot**, with a full battery.

   **Is the camera still in SAPP with our card?** Wait until the lamp no longer shows 5 blinks. Unplug USB, take the battery out, change the card, and start SAPP again with the buttons. This is safe as long as the camera does not start its normal firmware in between. So check the new card on the computer first: **Master Boot Record**, and exactly one `SAPPLED….BIN`. Hold the three buttons **before** you switch on. If the screen shows a picture, take the battery out at once and try again. Best use a second card and keep ours unchanged. Do not restart at all if the app said [The bootloader has changed](sapp-error-codes.md#the-bootloader-has-changed).

3. When the camera is connected, choose **Flash** under **Firmware** on the left.
4. For **Main firmware (EG)**, choose your file. Leave **NAND firmware (LI) empty**.
5. Click **Start Flash** and wait for **Firmware Written**. Do not touch the battery or the cable.
6. Unplug USB, take the battery out and put it back. Turn the lever to **photo**, then switch on without any buttons.

| Good to know | |
| --- | --- |
| Files it refuses | `nor-full-128m.bin` (the whole flash) and Nikon's encrypted `Z_f_0301.bin` |
| Files you must never choose | `snor-user…` and `nor-bootloader…` |
| **Revert** in ZFlashKit | Removes only plugins that ZFlashKit installed. It does not remove zf-mods |
| No backup | ZFlashKit makes no full backup. Keep the one you have |
| Bootloader | ZFlashKit never writes it either |
| Back to our app | Copy `SAPPLED.BIN` from our app to the card again. The SAPP of ZFlashKit cannot read the whole flash |

**Its own guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Flash, step by step for the command line](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md) · [Start buttons and cards](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [Command-line tool ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme)

---

## Advanced recovery (SNOR + EG)

> 📘 **AnyZcam guides:** [Protected areas](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#71-nor-danger-unit-map) · [Read and write blocks](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#4-nor-observation-backup-and-mutation-verbs)

Use this only if the normal recovery did not help, for example because a small part of the settings area is damaged. It writes the firmware **and** the settings and factory calibration.

> [!CAUTION]
> SNOR holds the calibration of **one single camera**. Data from another camera, or a damaged file, can potentially brick it. You need a backup of **this exact camera**, made while it was working.

1. Choose **Tools → Advanced recovery (SNOR + EG)…**. Read the red caution, tick the box and click **Continue**.

<p align="center"><img src="images/guide/16-snor-caution.png" width="560" alt="The caution before the advanced recovery with a red arrow at the button Normal recovery"></p>

   The arrow in the picture shows the way to the normal recovery, which you should try first. For the advanced recovery, click **Continue**. After an advanced recovery that stopped, do not follow the arrow, unless you have no settings file.

2. Start SAPP and connect the camera, as in [Start SAPP](#1-start-sapp).
3. Choose the firmware, then the settings. **Use SNOR from the same backup** takes both from one folder.

<p align="center"><img src="images/guide/17-snor.png" width="760" alt="The advanced recovery page with a red arrow at the button Choose SNOR / NOR File"></p>

4. Click **Check without writing**, then **Restore to camera…**. Confirm the summary, that the backup works, and the last warning. If the app says that nothing needs to be written, the camera already holds both files. Continue with [Restart](#3-restart).

The app compares the SNOR file with the camera. Nine backups of the owner's Zf and one older dump, taken over three weeks, agreed in at least 578 of 616 blocks. If fewer than 500 match, the app refuses the file, because it looks like another camera. A badly damaged settings area is refused for the same reason. Restoring SNOR in this app was tested with a simulated camera only.

**If an advanced recovery stops,** look at the lamp: [restart SAPP, or leave it on?](sapp-error-codes.md#restart-sapp-or-leave-it-on) Then open the app. **Choose the same backup folder as before:** the note about the stopped write is in it, and the app cannot warn you from a new folder. It then opens the advanced recovery again and asks for both files. Choose the same two and finish it. Never choose a settings file that was saved after the write stopped, also not `nor-postverify-128m.bin`: it can hold the half-written settings. The app refuses a backup that was clearly made after that write began. If the dates leave it unclear, for example for a file you moved to another folder, it asks you to confirm before it uses the file. It does not notice a wrong computer clock. Do not use the normal recovery instead. **Normal recovery (EG)** is only for people without a settings file: it restores only the firmware, and the settings then stay half-written.

---

## Go back to Nikon's firmware

> 📘 **AnyZcam guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Flash with ZFlashCore](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#8-the-flash-verb-contract-eg-li-both---check---force)

**Before you go back to Nikon's firmware or an older release,** while the mods are still installed and the camera works, do this in order:

1. Set **Video file type** to H.264 or H.265.
2. Set **Image area** to FX, in the photo menu and in the video menu.
3. Under **d6 Shutter type**, choose another type than **Electronic shutter**.
4. Turn the photo/video lever to **photo**.
5. Switch the camera off normally.

Nikon's firmware does not know the added image areas, ProRes and RAW video, but your last choice stays saved. The shutter also stays electronic there, although the menu marks Mechanical. If that happened, choose another type once, then the one you want. If the camera does not start, only turn the lever to **photo**. Never start the camera normally after an interrupted write, not even for this list.

**With USB:** [start SAPP](#1-start-sapp), then follow [Write a good firmware back](#2-write-a-good-firmware-back) and pick the entry marked **Stock**. No such entry? Pick a backup with mods and choose **Nikon's original, rebuilt from it**. This works if Nikon's original can be rebuilt from it; the app checks this.

**With an SD card (the camera must still start):**

1. Put Nikon's unmodified `Z_f_0301.bin` (107,820,261 bytes) in the top folder of a card formatted on the computer as exFAT with Master Boot Record. On a Mac, delete `._Z_f_0301.bin` if it appears.
2. Fully charge the battery, unplug USB and insert the card.
3. Choose **Setup menu → Firmware version → Update** and wait until the camera says it is finished. Until then, do not switch it off, do not open the battery or card door.
4. Switch the camera off, then delete `Z_f_0301.bin` from the card.

The owner's Zf accepted a build with a lower version number, with v0.5.5 or earlier installed. Going back to Nikon's original file through this menu has not been tested. If your camera refuses the file, use USB.

**The screen stays black, or the camera restarts again and again after going back?** Take the battery out, turn the lever to **photo**, put the battery back and switch on. If RAW video is still stored as Video file type, starting with the lever on video can cause this. One Zf user reported it with a RAW video module on the card, and the camera started again with the lever on photo. We have not tried it on a camera.

**Already went back without these steps?** Turn the lever to **photo** before you switch the camera on. On Nikon's firmware, run **Reset photo shooting menu** (it covers Image area) and **Reset video recording menu** (it covers Video file type and the video image area). Both also reset your other settings in those menus. Settings that only the mods add stay saved, but Nikon's firmware does not read them. If the resets do not help, install the mods again, do the steps above, and go back once more. If the camera does not start, use SAPP to write the version that worked back. All this comes from the firmware code and was not tested on a camera.

---

## No stock backup

> 📘 **AnyZcam guides:** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [Backup](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#6-backup-flow-card-files-vs-raw-nornand-boundary)

- Look for folders named `zf-nor-backup-…` in your backup folder (**Tools → Open Backup Folder**) and on other drives. The app marks the right ones **Stock**.
- **You have a backup with mods:** that is usually enough. In Recovery, pick it and choose **Nikon's original, rebuilt from it**. This works with every published zf-mods version since v0.2.0, and with most mods from other authors, also if they changed the AF models.
- **You have no EG file and no keys, but the camera starts:** reinstall Nikon's C 3.01 as described in the next point.
- **The camera starts:** install Nikon's `Z_f_0301.bin` from an [SD card](#go-back-to-nikons-firmware). Then make a backup at once.
- **The camera does not start:** any backup of a version that worked can bring it back, for example **Before write** from your last session. After that, install Nikon's file.
- **You have no backup at all:** you need an EG dump of C 3.01 from another Zf. The app checks whether it is Nikon's original.
- `Z_f_0301.bin` cannot be written over USB, because it is encrypted.

---

## Reference

> 📘 **AnyZcam guides:** [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [Protected areas](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#71-nor-danger-unit-map)

### What a backup contains

Each backup is a folder named `zf-nor-backup-YYYYMMDD-HHMMSS`.

| File | Contents | Size | Use it for recovery? |
| --- | --- | ---: | --- |
| `nor-full-128m.bin` | The whole flash | 134,217,728 B | **Yes.** The normal recovery takes only the firmware from it |
| `eg-live-before.bin` | The firmware (EG) before the write | 79,144,343 B | **Yes** |
| `eg-live-after.bin` | The firmware after the write | 79,144,343 B | Yes, if it worked |
| `nor-bootloader-0x00000000.bin` | Bootloader | 1,441,792 B | **Never write it** |
| `snor-user-0x05980000.bin` | Settings and factory calibration (SNOR) | 40,370,176 B | Only in the [advanced recovery](#advanced-recovery-snor--eg), only on **this** camera |
| `SHA256.json` | Name, size, SHA-256 and purpose of every file. The app uses it to check a file you choose | | For checking |
| `backup-receipt.json`, `backup-validation.json`, `SHA256SUMS.txt` | Check results | | For checking |

Folders named `zf-recovery-…` belong to a recovery. `target-recovery.eg.bin` in them is the firmware that the recovery was to write, with a correct checksum. The file `camera-before-recovery-UNVERIFIED.bin` in them is **not** a backup.

To check a backup yourself, use **Tools → Check a file (SHA-256)…**, or open a terminal in its folder:

```sh
shasum -a 256 -c SHA256SUMS.txt
```

Every line must say `OK`. On Linux use `sha256sum -c SHA256SUMS.txt`.

### Command line

```sh
python3 scripts/sapp/zf_sapp_usb.py probe
python3 scripts/sapp/zf_sapp_usb.py flash-eg --skip-backup --eg /path/to/nor-full-128m.bin --backup-dir ~/Documents/ZfSappBackups
```

The second command only checks. Add `--apply` to write. `--skip-backup` works only for recovery with `--eg`. For the advanced recovery add `--snor /path/to/snor-user-0x05980000.bin`.

### Flash layout

| Area | Address | 64 KiB blocks |
| --- | --- | --- |
| Bootloader | `0x00000000`–`0x00160000` | 0–21 |
| Firmware (EG) | `0x00160000`–`0x04CE0000` | 22–1229 |
| Other data | `0x04CE0000`–`0x08000000` | 1230–2047 |
| of which SNOR_USER | `0x05980000`–`0x08000000` | 1432–2047 |

Stock C 3.01 EG: SHA-256 `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8`.
