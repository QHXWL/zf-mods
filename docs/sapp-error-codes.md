<p align="right"><b>English</b> | <a href="sapp-error-codes.zh-CN.md">简体中文</a></p>

# SAPP: lamp codes and errors

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; **SAPP codes** &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

SAPP is the small program that the camera starts from the memory card. The screen stays dark, so the **green card lamp** is its only sign.

> [!TIP]
> **After a confirmed fault it is safe to unplug USB, take the battery out and start SAPP again.** SAPP has stopped by then and writes nothing. The bootloader, which starts SAPP, is never written by the app. Two exceptions are [below](#restart-sapp-or-leave-it-on).

## When is it safe to unplug and restart?

> 📘 **AnyZcam guides:** [Errors and recovery](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [Power cut during a write](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#9-crash-recovery-awareness-power-cut-mid-write)

| | Situation |
| --- | --- |
| ✅ **Safe** | **Confirmed fault:** the lamp gives 1 long blink and then 10 or more short ones, and you saw the same signal **at least twice in a row** |
| ✅ **Safe** | The app says **Done** (v0.5.5: **Readback verified**). You can start the camera normally |
| ✅ **Safe** | A backup or a check stopped, and the lamp shows 2 or 3 blinks. These steps only read |
| 🟡 **Only back into SAPP** | A write stopped, no program is writing any more, and the lamp shows 2 or 3 blinks |
| ⏳ **Wait first** | You are not sure what the lamp shows. Watch or film it for one minute |
| ⛔ **Not safe** | The lamp shows **5 blinks**, or the app still shows progress |
| ⛔ **Never** | The app says **The bootloader has changed**. See [below](#the-bootloader-has-changed) |

If a write was unfinished, "safe" means a restart **into SAPP**, not a normal start.

## Restart SAPP, or leave it on?

> 📘 **AnyZcam guides:** [Errors and recovery](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

**To restart SAPP:** unplug USB, take the battery out for 10 seconds, insert a full battery, then hold **`i`, Delete and `OK`** and switch on. Do not start the camera normally in between.

> [!IMPORTANT]
> **Two exceptions, whatever else is on the screen:**
> - **5 blinks:** wait, and do not touch the battery or the cable.
> - **The app said [The bootloader has changed](#the-bootloader-has-changed):** never switch the camera off, unplug USB or take the battery out.

| What you see | What to do |
| --- | --- |
| **5 blinks**, and the app shows progress | 🟢 **Leave it on.** It is working. Do not touch the battery or the cable |
| The app closed or the computer slept, and the lamp shows **5 blinks** | 🟢 **Leave it on.** The camera may still be writing. Wait until it shows 2 or 3 blinks, then open the app again |
| **2 or 3 blinks** after a write stopped | 🟢 **Leave it on.** Check the cable, then follow [The write stopped halfway](recovery.md#the-write-stopped-halfway) |
| "Another program, or a write that still runs in the background, is using the camera's USB port" | 🟢 **Leave it on.** Wait until the message no longer comes. Never stop or close a copy of this app that may still be writing |
| "The camera reports that a flash operation failed earlier" | 🔄 **Restart SAPP** once, as above. Repeat the step only if nothing was written yet. After a write, use [Recovery](recovery.md#the-write-stopped-halfway). If the message comes back, do not write to this camera. This guide has no further step for that |
| The app says that the camera differs after a write | 🟢 **Leave it on.** If the app shows **Check again**, click it. It only reads. If it finds a difference again, click **Start recovery** and restore a backup before you switch off. If there is no **Check again**, an area outside the firmware differs, the settings may be wrong, or it was an [advanced recovery](recovery.md#advanced-recovery-snor--eg): click **Start recovery**. If the app asks for both files, choose the firmware and the settings |
| **1 long blink, then 10 or more short ones**, again and again | 🔄 **Restart SAPP.** It has stopped and does not come back by itself |
| 1 long blink and 26 short ones, **only once**, then normal blinking | 🟢 **Leave it on.** SAPP could not read the card, but it runs and USB works |
| The lamp shows **2 or 3 blinks**, but the app gets no answer (`no_hello`) | Try another cable or port first. No answer after that: 🔄 **Restart SAPP**. With 5 blinks, leave it on and wait |
| The cable was off for more than 30 seconds | 🔄 **Restart SAPP** only if the lamp shows code 23. With 2 or 3 blinks, leave it on and connect the cable |
| The camera switched off, or the battery ran empty | 🔄 **Restart SAPP** with a full battery |
| Another pattern of long and short blinks, or no blinking at all, and the app shows no progress | Watch or film the lamp for one minute. If it stays that way: 🔄 **Restart SAPP** |

After a write that stopped halfway, always go back **into SAPP** and finish the [recovery](recovery.md#the-write-stopped-halfway) before you start the camera normally.

## The bootloader has changed

> 📘 **AnyZcam guides:** [Bootloader check and repair](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#72-mandatory-post-write-boot-integrity-sweep) · [Protected areas](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#71-nor-danger-unit-map)

This has never happened to us, and the app never writes there. It checks the bootloader after every write, also after one that stopped, because this is the one case in which a restart can make things worse. If the camera no longer answers, for example after a lamp code, this check is not possible.

1. **Leave the camera on and connected.** Do not switch it off, do not unplug USB and do not take the battery out, whatever else is on the screen. While SAPP runs, the bootloader can still be repaired.
2. Keep the computer awake and keep your backup folder.
3. Our app has no option to write the bootloader. The parent project describes the check and the repair, block by block with `nor-push`, in its [developer guide](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#72-mandatory-post-write-boot-integrity-sweep). You need `nor-bootloader-0x00000000.bin` from a backup of **this** camera. Do this only if you understand every step.
4. The app shows only this warning, also after you open it again. Confirm **The bootloader was repaired and checked, or this is another camera** only if that is true.

## Normal lamp signals

> 📘 **AnyZcam guides:** [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme)

| Green lamp | Meaning |
| --- | --- |
| Fast flicker | SAPP is starting |
| 2 blinks, pause | Ready. Connect USB-C |
| 5 blinks, pause | Working, or just connected. Wait, do not touch the battery |
| 3 blinks, pause | Connected and idle |

> [!IMPORTANT]
> **Connect the camera to the computer within 30 seconds.** According to its source code, SAPP on the Zf stops with code 23 if no computer has set up the connection by then. Plug the cable into the computer first, and into the camera as soon as the lamp blinks.

## Error codes

> 📘 **AnyZcam guides:** [USB failure codes](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/payload/usb/usb.h#L24-L42) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme)

The lamp gives **1 long blink, then a number of short ones**, and repeats this until the battery is out. The number of short blinks is the code. Filming the lamp with a phone makes counting easier.

With any of these codes except 26, SAPP has stopped. **No write is running any more.** A write that was running stopped after its current step, so one 64 KiB block can be incomplete. Recovery writes that block again.

| Code | Name in the source | Meaning | What to do |
| ---: | --- | --- | --- |
| 10 | `MEMORY` | The memory area for USB is not usable | A |
| 11 | `GIC_ACTIVE` | A USB signal was already active at the start | A |
| 12 | `PHY_STALE` | An old signal of the USB hardware did not clear | A |
| 13 | `PHY_TIMEOUT` | The USB hardware did not answer | A |
| 14 | `PHY_ACK` | The USB hardware did not accept a confirmation | A |
| 15 | `RESET` | The USB controller did not finish its reset | A |
| 16 | `HIBERNATION` | The USB controller asked for an unsupported sleep state | A |
| 17 | `COMMAND_TIMEOUT` | A USB controller command did not finish in time | B |
| 18 | `COMMAND_STATUS` | The USB controller refused a command | B |
| 19 | `EVENT` | The USB controller sent an invalid event | B |
| 20 | `TRANSFER` | A USB transfer ended in a contradictory state | B |
| 21 | `SPEED` | The computer and the camera agreed on an unsupported USB speed | B |
| 22 | `CONTROLLER` | The USB controller reported an error or an overflow | B |
| 23 | `ENUM_TIMEOUT` | No computer set up the connection for 30 seconds | C |
| 24 | `END_TIMEOUT` | A cancelled transfer did not end within 0.1 seconds | B |
| 25 | `DISCONNECTED` | The USB connection was shut down. SAPP needs a new start | B |
| 26 | – | Shown once: the card could not be read. **SAPP keeps running** | D |
| 29 | `QUEUE` | The receive buffer for USB data was wrong | B |
| 30 | – | The camera's clock counter stands still | A |

The names come from the [list of USB failures in ZFlashCore](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/payload/usb/usb.h#L24-L42), for exactly the SAPP version in the app. The advice below is ours. How to restart, and when not to: [Restart SAPP, or leave it on?](#restart-sapp-or-leave-it-on)

- **A · At the start:** restart SAPP with a full battery. If the same code returns, copy `SAPPLED.BIN` from the app to the card again, then restart.
- **B · During the connection:** restart SAPP. Then use another cable, plug it directly into the computer without a hub, and keep the computer awake. Repeat the step. After a write that stopped, use [Recovery](recovery.md#the-write-stopped-halfway) instead.
- **C · Too late:** restart SAPP and connect the cable within 30 seconds. If it returns, use another cable or port. A charging cable without data wires gives this code too.
- **D · Card:** you can continue over USB. If SAPP misbehaves later, format the card on the computer as exFAT with Master Boot Record and copy SAPP again.

If the code returns at the same place twice, stop and read [Recovery](recovery.md) again. Do not start the camera normally while a write is unfinished.

## Messages on the computer

> 📘 **AnyZcam guides:** [Exit codes](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#23-process-exit-codes) · [Error table](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#8-error-taxonomy-and-handling-matrix) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme)

The app shows its own texts. The log and the command line also show the words of the `sapp` tool:

| Exit code | Words | Meaning | What to do |
| ---: | --- | --- | --- |
| 0 | `OK` | Done | – |
| 1 | `ENGINE_ERROR`, `BAD_ARGS`, `BUSY`, `UNAVAILABLE`, `not_advertised` | The camera answered, but refused or failed | Read the line below it. With `not_advertised` the card holds another SAPP |
| 2 | – | The command was wrong, or the computer could not use a file | With `sent: false` beside it, nothing was sent. Otherwise, if a write was running, the camera is half-written: do not start it normally, use [Recovery](recovery.md#the-write-stopped-halfway) |
| 3 | `NO_FIN`, `link_lost` | USB broke off in the middle | Leave SAPP on, unless the lamp shows a code. The app checks what was written |
| 4 | `no_hello`, `busy`, timeout | No answer, or another program uses the port | See the first table |
| 130 | – | You stopped it | If a write was running, the camera is half-written, and no bootloader check was made: do not start it normally, use [Recovery](recovery.md#the-write-stopped-halfway). Never press Ctrl+C during a write |

- `sent: false` means that the camera received nothing.
- `in_doubt: true` means that a write command was sent, but its answer was lost. Never repeat it blindly. This app first reads the block again.

Full list: [exit codes](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#23-process-exit-codes) and [error table](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#8-error-taxonomy-and-handling-matrix) of ZFlashCore.

## The SAPP in this app

> 📘 **AnyZcam guides:** [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [Developer build](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#1-confirming-a-dev-extract-build) · [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

This app contains the finished `SAPPLED.BIN` and copies it to the card. The table shows how it was made.

| | |
| --- | --- |
| File on the card | `SAPPLED.BIN`, 324,028 bytes |
| SHA-256 | `f5e90f13be9b2013ad640a120ca506704381459377ed7a6ce532a9742629d2f5` |
| Source | [ZFlashCore](https://github.com/AnyZcam/ZFlashCore/tree/a4e9eb9) v0.2.1, commit `a4e9eb9`, not changed |
| Built with | `python3 scripts/build.py --model zf --dev-extract` (already done, for information only) |
| Shown by the camera | `rev43 usb-shell Zf 2026-12-05 [ga4e9eb92 i7bb72d2f]` |
| Protocol | SAP1 over a USB serial port, USB ID `1209:0001` |
| Start | SD slot, `i` + Delete + `OK`, first MBR partition, FAT32 or exFAT |
| Flash | 128 MiB in 2,048 blocks of 64 KiB |
| Licence | CC BY-NC-SA 4.0 |

**Why not the ready-made SAPP of ZFlashKit?** That one is made for plugins. It cannot read the whole flash or write single blocks. This app needs both: for the full backup, and to write only the blocks that differ. The developer build (`--dev-extract`) adds these commands:

| Command | Used by this app for |
| --- | --- |
| `nor-pull` | The backup and the second read |
| `nor-hash` | Checksums that the camera calculates itself |
| `nor-push` | Writing one 64 KiB block |
| `nor-stat` | The state of the flash controller |

> [!WARNING]
> The developer build can also write areas that must never change, such as the bootloader. **This app blocks them. The `sapp` tool on its own only asks for a confirmation.** Do not experiment with its `nor-…` commands.

## What the upstream guides say

> 📘 **AnyZcam guides:** [Operations guide](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md) · [Developer build](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#1-confirming-a-dev-extract-build) · [Start SAPP: buttons, slot, card](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

SAPP is made by [AnyZcam](https://github.com/AnyZcam). These are short summaries in our own words. The linked pages count.

| Page | In short |
| --- | --- |
| [ZFlashKit](https://github.com/AnyZcam/ZFlashKit) | A free app that installs and removes plugins. The camera starts a service program from the card. No warranty, and it can potentially brick the camera |
| [ZFlashCore](https://github.com/AnyZcam/ZFlashCore) | The source of SAPP, and how to build it on Ubuntu 24.04. Switch on without the buttons to use the camera as usual |
| [ZFlashCli](https://github.com/AnyZcam/ZFlashCli) | The `sapp` command-line tool that talks to SAPP |
| [Starting SAPP](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) | Card, slot and buttons for each camera. Zf: SD slot, `i` + Delete + `OK`. Only the first MBR partition is read, GPT is not. Exactly one `SAPPLED*.BIN`. FAT32 is proven on all cameras, exFAT only on the ZR. The owner's Zf also starts from exFAT |
| [Operations guide](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) | Use a full battery. After a lost connection, look at the state first and never repeat a write blindly. After a failed write, do not start normally until a good write has finished |
| [Program guide](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#9-crash-recovery-awareness-power-cut-mid-write) | Exit codes and error words. After a power cut during a write the bootloader is untouched, so the camera can start SAPP again |
| [Developer guide](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#7-operational-dangers-and-mandatory-guardrails) | The commands of the developer build and their dangers. Blocks 0–21 (bootloader) and 1432–2047 (calibration) of the Zf are danger zones. Check the bootloader area after every write, before you switch off |

This app follows these rules: it never writes blocks 0–21, it writes calibration only in the advanced recovery, and after every write it reads the whole flash and compares the bootloader too.

ZFlashKit's own **Revert** only knows plugins that were installed with it. It cannot undo these mods. Use [Recovery](recovery.md) instead.
