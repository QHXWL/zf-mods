<p align="right"><b>English</b> | <a href="shutter-sound.zh-CN.md">简体中文</a></p>

# Custom shutter sound

Status: 🟡 Static checks and host tests of the sound timings, including keeping Pixel Shift separate, have passed on v0.3.0. Sound from the real speaker is not verified.

## What it does

You can replace Nikon's electronic shutter sound with your own `.WAV` file on the memory card. During [Pixel Shift shooting](pixelshift.md), the camera keeps using Nikon's own sound path.

## How you use it

Prepare a WAV file named **`SHUTTER.WAV`** in the root folder of your memory card (drive A) with these exact specifications:

- A standard 44-byte WAV header, with no extra information or trailing chunks.
- **48 kHz** sample rate, **16-bit PCM**, **stereo (2 channels)**.
- Audio data that is not empty, is a multiple of 4 bytes, and is at most **65,492 bytes** — about **0.34 seconds**. The whole file is at most 65,536 bytes.

Then enable it under **Setup menu → Camera sounds → Shutter sound source → From card**. Choose **Default** to use Nikon's built-in sound instead.

The first file that loads correctly is kept for that power cycle. If loading fails because the file is missing or not valid, putting the card back in or choosing **From card** again tries again.

## Design notes

Only Nikon's standard shutter sound is replaced, and only outside Pixel Shift. Other camera sounds stay as Nikon made them. Every stage of Pixel Shift shooting is checked, from getting the sound to how long it plays and finishing playback, so Pixel Shift always uses Nikon's native sound path without being disturbed.

Your choice is saved with your other settings when you turn the camera off normally. It defaults to **Default**. **Reset all settings** puts it back to **Default**, and saving menu settings (NCSET) does not include it.

## Tested so far

- Static checks confirmed the file name, folder and header requirements.
- Host tests covered 96 Pixel Shift sound timings matched to Nikon's own, turning the feature off, a playback request that fails, time-lapse shooting, and normal custom sound playback.

## Still unknown

- Whether the sound can be heard from the real speaker on a Zf, and its clipping, volume and timing.
- The sound after Pixel Shift finishes normally, and after it is cancelled.
- Whether loading again after a card swap works on real hardware.

See [known limits](../known-limits.md) for the full v0.3.0 list.
