<p align="right"><b>English</b> | <a href="pixelshift.zh-CN.md">简体中文</a></p>

# Pixel Shift shooting and in-camera merge

Status: 🟢 Earlier QEMU verified the end-to-end 16-frame exFAT merge and FAT32 fast-fail; v0.3.0 capture isolation, merge worker, lattice policy and audio stop/re-arm hooks pass host/static checks. Never run on a real Nikon Zf. Real-camera audio teardown and optical alignment remain unverified.

## What it does

Adds an in-camera **Pixel shift merge** page right below Nikon's **Pixel shift shooting** menu, so you can merge eligible 4-, 8-, 16- or 32-shot Pixel Shift sequences directly on the camera into a `.NEFX` file, with live progress display and sleep keep-alive while merging.

Pixel Shift **shooting** itself stays Nikon's stock sequence. During capture, the shared custom features defer to Nikon: [custom shutter sound](shutter-sound.md) falls back to Nikon's native audio path, [H+ fps](hplus-fps.md) restores stock 14-bit depth/pacing/flicker, and [C15/C30 burst](burst.md) does not claim Pixel Shift RAW buffers. Deferring to Nikon does **not** by itself make Nikon's shutter-audio teardown safe; see the warning below.

## How you use it

- Shoot your Pixel Shift sequence normally using Nikon's **Photo shooting menu → Pixel shift shooting** (4, 8, 16 or 32 shots). During capture, Nikon's sequence controls take priority over custom shutter sound, H+ fps and HSFC RAW handling.
- Open **Photo shooting menu → Pixel shift merge**, directly below **Pixel shift shooting** (not in Setup):
  - **Scan cards**: scans for eligible, unmerged Pixel Shift groups.
  - **Merge all groups**: merges the discovered groups into long-name `.NEFX` files (`_NZF..._MERGED.NEFX`) while showing live progress.
  - **Cancel merge**: cancels an active merge cleanly, without leaving partial output files.

**exFAT memory card required:** because `.NEFX` uses long filenames, merging requires an **exFAT** card. On a **FAT32** card, the pre-merge filename check fails fast with a write-error notice and leaves all source NEFs untouched.

## Shutter-audio / power-off warning

On builds without the current `f26` fixes, or on any capture path not covered by them, the electronic shutter sound could **continue after a Pixel Shift set ends**, and **powering off while that audio state is stuck could freeze the camera until the battery is removed**. Do not assume this is fixed on hardware until a real-camera test confirms it.

Current `f26` code changes (statically verified only so far):

- A guarded helper calls Nikon's self-checking CapSnd stop routine `0x40F643EC` from three Pixel Shift capture-service terminal entry hooks: `0x40F73648` (set end/stop), `0x40F96F08` (cancel) and `0x40F87308` when `w1 == 0` (mode off). It calls the stop only when `FCB1 == 1 && FCB8 == 1`, preserves every register and NZCV, and leaves the unrelated time-lapse reset `0x40F88910` and the stock `0x40F45E2C` call site untouched.
- A guarded helper at `0x40F63D88` re-arms the one-shot `FC68` stop timer through `0x40F644D8` when a second shutter event has cancelled it and the active sound is one-shot request 0 (`FCB1 == 0`, `FCB4 == 0`, `FCB8 == 1`, `FCBD != 0`). Continuous-loop, idle and other-request paths keep stock behavior.

These hooks pass static/host checks, but the physical camera's audio shutdown, the real capture timing that hits the overlap path, and power-off behavior have not been tested on hardware.

## Design notes

The merge engine operates only on already-recorded files, and performs a create/close/remove probe for the long `.NEFX` filename before allocating scratch memory. A successful merge marks the chosen groups as merged, so pressing **Merge all groups** again before rescanning is refused with the already-merged notice instead of creating `_MERGED_2.NEFX`.

Real Zf Pixel Shift NEFs write constant MakerNote `0x0054 = (0, 256, 0, 256)` (zero shift) on every frame and record frame position in `0x005E`/`0x0056`, so the engine synthesizes Nikon's deterministic 4/8/16/32-shot nominal lattice for that measured zero base. A constant nonzero `0x0054` base is treated as ambiguous and refused (`PSM_BAD_LATTICE`); varying `0x0054` values subtract frame 0 before the lattice/residual check.

While a merge job is running, the camera's inactivity timers are refreshed so the body does not go to sleep mid-merge. Normal sleep resumes once the merge finishes or is cancelled.

Capture-time isolation checks all Pixel Shift lifecycle signals, so custom shutter sound falls back to Nikon's native audio path, H+ fps restores stock depth/pacing/flicker, and C15/C30 burst never claims Pixel Shift RAW buffers. The `f26` stop/rearm hooks above additionally target Pixel Shift capture-service teardown; time-lapse video remains cleanly separated.

## Tested so far

In earlier QEMU runs (v0.2.0-lineage), on emulated media:

- A 16-frame NEF group on exFAT scanned, showed percentage progress, and produced a deterministic 516.6 MB `.NEFX` file — identical SHA-256 across two runs.
- Re-merging an already-merged group was refused (after rescan in the archived QEMU run; the in-memory merged flag and refusal without rescan are covered by host tests).
- A merge cancelled cleanly with zero partial files.
- On FAT32 the merge failed fast, with all 16 source NEFs intact.

In v0.3.0 host/static suites:

- 192 Pixel Shift sequences (2,880 synthetic frames).
- 96 audio capture-ordering schedules (the artificial 10 ms overlap is now covered by the guarded re-arm and the test asserts the intended divergence from stock), 640 depth/timing/flicker checks, 600 RAW lifecycles and merge inactivity keep-alive.
- `f26_verify` static checks for the Pixel Shift stop and one-shot re-arm hooks; `f19_verify` host worker tests for repeated-merge refusal and lattice zero-base acceptance / nonzero-constant refusal.

## Still unknown

- End-to-end merging has been run in QEMU only on a 16-frame fixture. The 4-, 8- and 32-frame merges have math and source checks only.
- Real-camera merge speed, heat, battery draw and image alignment quality; nominal lattice frame order/sign is not hardware-verified.
- Electronic shutter audio shutdown, lost-timer overlap timing and power-off freeze behavior on physical hardware.
- Storage removal during a merge, normal sleep after cleanup, and physical audio timing during capture, remain untested on hardware.

See [known limits](../known-limits.md).
