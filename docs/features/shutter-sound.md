<p align="right"><b>English</b> | <a href="shutter-sound.zh-CN.md">简体中文</a></p>

# Custom shutter sound

**Setup menu → Camera sounds → Shutter sound source**. Look for the sixth and last row, after Nikon’s five sound settings. **Default** (initial setting) uses the built-in sound. **From card** uses `SHUTTER.WAV`.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟢 The shutter click fixes (no endless click after a Pixel Shift set at 1/50 s and faster, even C15 and C30 bursts, working sleep and power-off after a set) are tested on the owner's Zf. The custom `SHUTTER.WAV` is built and checked in simulation (🟡); sound from the real speaker is not verified. The per-shot rules and burst/timeout fixes below (v0.5.7 / v0.5.8) are also checked in simulation only. The Electronic shutter type and your sound at slow shutter speeds (v0.5.8-beta3) have not been tested on a camera.

## What it does

You can replace Nikon's electronic shutter sound with your own `.WAV` file on the memory card. During [Pixel Shift shooting](pixelshift.md), the camera keeps using Nikon's own sound path. The **Shutter sound source** row is then greyed and cannot be opened.

## How you use it

Prepare a WAV file named **`SHUTTER.WAV`** in the root folder of your memory card (drive A) with these exact specifications:

- A standard 44-byte WAV header, with no extra information or trailing chunks.
- **48 kHz** sample rate, **16-bit PCM**, **stereo (2 channels)**.
- Audio data that is not empty, is a multiple of 4 bytes, and is at most **65,492 bytes** — about **0.34 seconds**. The whole file is at most 65,536 bytes.

Then enable it under **Setup menu → Camera sounds → Shutter sound source → From card**. Choose **Default** to use Nikon's built-in sound instead.

The first file that loads correctly is kept for that power cycle. If loading fails because the file is missing or not valid, putting the card back in or choosing **From card** again tries again.

What you hear:

- Each shot plays your sound from the start. If the file is longer than the time between shots, the next shot cuts it off.
- C15 plays only the first 0.066 seconds of the file.
- C30 and Pixel Shift always use Nikon's sound.
- At slow shutter speeds and in Bulb your sound plays once, at the start of the exposure. Nikon plays two sounds there, one at the start and one at the end.
- If the file is missing or not read yet, the first slow picture after switching on plays only Nikon's short click. The next ones sound as on Nikon's firmware.
- Your file is silent in Silent mode and when Shutter sound is Off, and it follows Volume. Nikon's own exceptions stay: interval, time-lapse and focus shift shooting have their own sound setting, and with headphones or an external speaker connected a click can be heard.
- With 20 or 25 fps in C15 or C30, Nikon's shutter sound keeps the rhythm of C15 or C30. It does not follow the 20 or 25 fps. The pictures are not affected.
- If the card is slow the first time, that shot uses Nikon's sound. Later shots use yours once the file has loaded.
- Choosing **Default** takes effect from the next shot, also in C15.

## Electronic shutter with sound

**Custom Settings → d6 Shutter type → Electronic shutter.** It is also in the i menu and on a button that you set to Shutter type.

- The camera shoots with the electronic shutter and plays the shutter sound. **Silent mode** is a separate setting and stays silent.
- The sound follows Nikon's settings in **Setup menu → Camera sounds**: Shutter sound On/Off and Volume. With **Shutter sound source → From card** you hear your own file.
- **Maximum shots per burst** also applies with the electronic shutter.
- In Silent mode, C15 and C30 the i menu can show **Mechanical**, although the camera shoots electronically.
- **Before you go back to Nikon's firmware or an older release, choose another shutter type.** Otherwise the shutter stays electronic there, although the menu marks Mechanical. The full list: [Go back to Nikon's firmware](../recovery.md#go-back-to-nikons-firmware).
- If the menu marks Mechanical but the shutter is electronic, choose another type once, then the one you want.
- A program connected over USB can read the new type but cannot set it.

## Design notes

Only Nikon's shutter sound is replaced, including the two sounds of a slow exposure, and only outside Pixel Shift. Other camera sounds stay as Nikon made them. Every stage of Pixel Shift shooting is checked, from getting the sound to how long it plays and finishing playback, so Pixel Shift always uses Nikon's native sound path without being disturbed.

Concurrency and burst safeguards (v0.5.7 / v0.5.8, checked in simulation):
- **Overlapping CH/H+ clean restart:** `shot_restart` cleanly restarts the active custom WAV on overlapping CH/H+ shots when the request owner latch is custom (`1`).
- **C15 nonblocking check:** when a C15/C30 loop is still ending (`ps_fcb1 != 0`), `shot_restart` yields immediately to Nikon's native sound path without blocking.
- **Timeout WAV retention:** card-read waits are bounded to 64 yields (64 ms); on timeout, the current shot falls back to Nikon's sound and marks the load cancelled (`4`), while a read that still finishes successfully later retains its loaded WAV buffer for subsequent shots.
- **Loop-end owner reset:** `loop_end` (like `drain` and non-ID-0 first lengths) clears the request-owner latch so a completed playback never leaves a stale custom/native owner behind.

Your choice is saved with your other settings when you turn the camera off normally. It defaults to **Default**. **Reset all settings** puts it back to **Default**, and saving menu settings (NCSET) does not include it.

## Click fixes in v0.4.0

- After a Pixel Shift set at shutter speeds of 1/50 s and faster, the click no longer runs on, and sleep and power-off work (see [Pixel Shift](pixelshift.md)).
- In C15, C30 and other long bursts, the sound is even instead of alternating loud and quiet.

The cause is an empty list of shutter sound lengths in the camera's saved data. This build refills the list in memory at start-up. The fixes are tested on the owner's Zf with the identical code in Nikon's stock firmware.

## Tested so far

- On the owner's Zf: no endless click after a Pixel Shift set, even C15 and C30 bursts, and normal sleep and power-off afterwards.
- Static checks confirmed the file name, folder and header requirements.
- Host tests covered 96 Pixel Shift sound timings matched to Nikon's own, turning the feature off, a playback request that fails, time-lapse shooting, and normal custom sound playback.

## Still unknown

- Whether the sound can be heard from the real speaker on a Zf, and its clipping, volume and timing.
- The sound after Pixel Shift finishes normally, and after it is cancelled.
- Whether loading again after a card swap works on real hardware.
- Electronic shutter: pictures and sound on a camera.
- When your sound plays in a real slow exposure.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
