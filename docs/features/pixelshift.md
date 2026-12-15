<p align="right"><b>English</b> | <a href="pixelshift.zh-CN.md">简体中文</a></p>

# Pixel Shift shooting and in-camera merge

Status: 🟢 End-to-end 16-frame exFAT merge and FAT32 fast-fail verified in QEMU; capture isolation verified in host suites. Never run on a real camera in v0.2.0.

## What it does

Adds an in-camera **Pixel shift merge** page right below Nikon's **Pixel shift shooting** menu, so you can merge eligible 4-, 8-, 16- or 32-shot Pixel Shift sequences directly on the camera into a `.NEFX` file, with live progress display and sleep keep-alive while merging.

Pixel Shift **shooting** itself stays completely stock. It is isolated from custom shutter audio, accelerated H+ timing/12-bit depth/flicker overrides and high-speed burst RAW buffers.

## How you use it

- Shoot your Pixel Shift sequence normally using Nikon's **Photo shooting menu → Pixel shift shooting** (4, 8, 16 or 32 shots). During capture, Nikon's sequence controls take priority over custom shutter sound, H+ fps and HSFC RAW handling.
- Open **Photo shooting menu → Pixel shift merge**, immediately below **Pixel shift shooting**:
  - **Scan cards**: scans for eligible, unmerged Pixel Shift groups.
  - **Merge all groups**: merges the discovered groups into long-name `.NEFX` files (`_NZF..._MERGED.NEFX`) while showing live progress.
  - **Cancel merge**: cancels an active merge cleanly, without leaving partial output files.

**exFAT memory card required:** because `.NEFX` uses long filenames, merging requires an **exFAT** card. On a **FAT32** card, the pre-merge filename check fails fast with a write-error notice and leaves all source NEFs untouched.

## Design notes

The merge engine operates only on already-recorded files, and performs a create/close/remove probe for the long `.NEFX` filename before allocating scratch memory.

While a merge job is running, the camera's inactivity timers are refreshed so the body does not go to sleep mid-merge. Normal sleep resumes once the merge finishes or is cancelled.

Capture-time isolation checks all Pixel Shift lifecycle signals, so [custom shutter sound](shutter-sound.md) falls back to Nikon's native audio path, [H+ fps](hplus-fps.md) restores stock 14-bit depth/pacing/flicker, and [C15/C30 burst](burst.md) never claims Pixel Shift RAW buffers. Time-lapse video remains cleanly separated.

## Tested so far

In QEMU, on emulated media:

- A 16-frame NEF group on exFAT scanned, showed percentage progress, and produced a deterministic 516.6 MB `.NEFX` file — identical SHA-256 across two runs.
- Re-merging an already-merged group was refused.
- A merge cancelled cleanly with zero partial files.
- On FAT32 the merge failed fast, with all 16 source NEFs intact.

In host suites:

- 192 Pixel Shift sequences (2,880 synthetic frames).
- 96 stock-matched audio schedules, 640 depth/timing/flicker checks, 600 RAW lifecycles and merge inactivity keep-alive.

## Still unknown

- End-to-end merging has been run in QEMU only on a 16-frame fixture. The 4-, 8- and 32-frame merges have math and source checks only.
- Real-camera merge speed, heat, battery draw and image alignment quality.
- Storage removal during a merge, normal sleep after cleanup, and physical audio timing during capture, remain untested on hardware.

See [known limits](../known-limits.md).
