<p align="right"><b>English</b> | <a href="pixelshift.zh-CN.md">简体中文</a></p>

# Pixel Shift shooting and in-camera merge

**Photo shooting menu → Pixel shift merge** is directly below **Pixel shift shooting**. Shoot the sequence first using **FX** and **Lossless compression**.

Choose **Scan cards**, then **Merge all groups**. **Cancel merge** stops a running job. The fourth row shows live status. There is no On/Off setting. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 An early version merged two sets into complete `.NEFX` files on the owner's Zf (December 2026). Alignment, colour and speed were not checked, and the v0.5.7 / v0.5.8 version (per-group `merged=1`, card-read error distinction, keep-awake release and storage-busy power-off cancel) is checked in simulation only. The shutter click fix that came with this feature is tested on the owner's Zf (see below).

## What it does

Adds an in-camera **Pixel shift merge** page right below Nikon's **Pixel shift shooting** menu, so you can merge 4-, 8-, 16- or 32-shot Pixel Shift sequences directly on the camera into a `.NEFX` file, with live progress display and sleep keep-alive while merging. Merging 4 or 8 shots gives a 6048 × 4032 image. Merging 16 or 32 shots gives a 12096 × 8064 image. You can add **Pixel shift merge** to **My Menu**.

Pixel Shift **shooting** itself stays Nikon's stock sequence. During capture, the shared custom features defer to Nikon: [custom shutter sound](shutter-sound.md) falls back to Nikon's native audio path, [H+ fps](hplus-fps.md) restores stock 14-bit depth/pacing/flicker, and [C15/C30 burst](burst.md) does not claim Pixel Shift RAW buffers. While Pixel Shift is on, the photo features of this project that could disturb it (for example Retain full RAW in crop and the H+ speed) are switched off and greyed. This is not yet tested on a camera.

## How you use it

- Before you shoot, set **Image area** to **FX** and **RAW recording** to **Lossless compression**. The camera can merge only such sets. It does not warn you before you shoot.
- In every other image area, Pixel Shift RAW files are saved cropped, whatever **Retain full RAW in crop** says. The camera cannot merge them, and Adobe programs refuse HX, 2.39:1 and 65:24. Shoot in FX and crop later.
- Keep all pictures of a set on the same card.
- Shoot your Pixel Shift sequence normally using Nikon's **Photo shooting menu → Pixel shift shooting** (4, 8, 16 or 32 shots). During capture, Nikon's sequence controls take priority over custom shutter sound, H+ fps and HSFC RAW handling.
- Open **Photo shooting menu → Pixel shift merge**, directly below **Pixel shift shooting** (not in Setup):
  - **Scan cards**: looks on both cards (top folder and the folders in DCIM) for Pixel Shift sets that are not merged yet.
  - **Merge all groups**: merges the discovered groups into long-name `.NEFX` files (`_NZF..._MERGED.NEFX`) while showing live progress. If the name already exists, `_2` to `_99` is added.
  - **Cancel merge**: cancels an active merge cleanly, without leaving partial output files.

Switching the camera off cancels a running merge. The camera normally waits until the merge has stopped using the card, so switching off can take longer. It is still safer to let a merge finish before you switch off. Your original files are not changed. Start the merge again later.

If the card does not answer for 30 seconds, the camera stops waiting: it cancels the merge, and switching off can go ahead. A `PSMERGE.TMP` file can then be left on the card. A complete merged file that the camera could not rename also stays as `PSMERGE.TMP`. To keep it, copy it to a computer and rename it to `.NEFX` before you merge again, because the next merge on that card deletes it.

**exFAT memory card required:** because `.NEFX` uses long filenames, merging requires an **exFAT** card. On a **FAT32** card, the pre-merge filename check fails fast with a write-error notice and leaves all source NEFs untouched. Cards of 32 GB or less that were formatted in the camera are normally FAT32. Format the card on a computer as exFAT, or use a larger card. Formatting erases the card, so copy your files first.

**Do not delete a set because the camera shows "Corrupt NEF".** Up to v0.5.6 the camera also shows this for a set that was shot in another image area than FX, although the files are fine. v0.5.7 shows **Unsupported crop** for such a set. Copy the files to a computer and check them there.

### What the status line means

| Status | Meaning | What to do |
| --- | --- | --- |
| Scanning … NEF | The cards are being scanned | Wait |
| Merging 1/2 50% | Set 1 of 2 is being merged | Wait, or choose **Cancel merge** |
| Saved 2 .NEFX | 2 merged files were saved | Nothing to do |
| Cancelled | The job was cancelled | Start it again later |
| Idle 2 grp | No job is running; 2 sets are listed | Choose **Scan cards** or **Merge all groups** |
| Ready: 2/3 grp | 2 of the 3 sets found can be merged | Choose **Merge all groups** |
| Scan cards first | Nothing has been scanned yet | Choose **Scan cards** |
| No memory card | No card was found | Insert a card and scan again |
| No PS files | No Pixel Shift pictures were found | Shoot a set, then scan again |
| Need Lossless RAW | The set was shot in High efficiency | Shoot the next set in Lossless compression |
| Unsupported crop | The set was not shot in FX. The files are fine | Shoot the next set in FX |
| Corrupt NEF | A file could not be read as expected. Up to v0.5.6 also shown for a set that was not shot in FX | Keep the files and check them on a computer |
| Incomplete grp | Pictures of the set are missing on this card | Put all pictures of the set on one card |
| Duplicate frame | The same picture of a set is on the card twice | Copy the card to a computer, then keep only one copy on the card |
| Bad shift lattice | The position data in the files is not as expected | This set cannot be merged in the camera |
| Already merged | Every set found has a merged file | Nothing to do |
| Folder limit exceeded | Too much on the cards for one scan: more than 512 sets or 4,096 Pixel Shift pictures, or more than 1,000 picture folders on a card | Use a card with fewer pictures |
| Card read error | A file could not be read from the card | Copy the files to a computer and check the card |
| Card full/write err | The merged file could not be written: the card is full or FAT32 | Use an exFAT card with enough free space |
| Scan err or Merge err, with a number | The scan or merge stopped for another reason | Your original files are not changed |

If the cards hold several sets with different problems, the line names only one of them.

## Shutter click and power-off

On Nikon's own firmware, the electronic shutter click can run on after a Pixel Shift set at 1/50 s and faster, and sleeping or powering off then freezes the camera until the battery is removed. It happens on stock firmware too. The cause is an empty list of shutter sound lengths in the camera's saved data. This build refills that list in memory at start-up. The click then stops after each set, sleep and power-off work, and C15 and C30 bursts sound even instead of loud and quiet in turn. This was tested on the owner's Zf with the identical code in Nikon's stock firmware. The same code is in this build, and the Pixel Shift part of the camera test list checks it again.

## Design notes

<details>
<summary><b>Show the technical details</b></summary>

The merge engine operates only on already-recorded files, and performs a create/close/remove probe for the long `.NEFX` filename before allocating scratch memory. A successful merge sets `merged=1` per group (`groups[gi].merged = 1`), so after a partial run or cancel, pressing **Merge all groups** again skips already-finished groups instead of saving a duplicate `_MERGED_2.NEFX`. Card-read failures are tracked separately (`read_failed` / `read_error`) so the status line reports **Card read error** instead of misreporting **No PS files**, **Incomplete grp**, or **Corrupt NEF**.

Real Zf Pixel Shift NEFs write constant MakerNote `0x0054 = (0, 256, 0, 256)` (zero shift) on every frame and record frame position in `0x005E`/`0x0056`, so the engine synthesizes Nikon's deterministic 4/8/16/32-shot nominal lattice for that measured zero base. A constant nonzero `0x0054` base is treated as ambiguous and refused (`PSM_BAD_LATTICE`); varying `0x0054` values subtract frame 0 before the lattice/residual check.

While a merge is running, the camera does not go to sleep or switch off by itself, even if the **Power off delay** for **Menus** (custom setting c3, 1 minute) runs out; if another screen covers the merge page and drops its refresh, the keep-awake slot is automatically released 1 s after the job finishes so standby resumes normally. During active card I/O, the worker holds Nikon's counted storage hold (busy bit `0x80`), so switching the camera off cancels the merge and waits until the card is idle before powering down, or until the card has not answered for 30 s. Not yet tested on a camera.

Capture-time isolation checks all Pixel Shift lifecycle signals, so custom shutter sound falls back to Nikon's native audio path, H+ fps restores stock depth/pacing/flicker, and C15/C30 burst never claims Pixel Shift RAW buffers.

</details>

## Tested so far

In earlier QEMU runs (v0.2.0-lineage), on emulated media:

- A 16-frame NEF group on exFAT scanned, showed percentage progress, and produced a deterministic 516.6 MB `.NEFX` file — identical SHA-256 across two runs.
- Re-merging an already-merged group was refused (after rescan in the archived QEMU run; the in-memory merged flag and refusal without rescan are covered by host tests).
- A merge cancelled cleanly with zero partial files.
- On FAT32 the merge failed fast, with all 16 source NEFs intact.

In v0.3.0 host/static suites:

- 192 Pixel Shift sequences (2,880 synthetic frames).
- 640 depth/timing/flicker checks, 600 RAW lifecycles and merge inactivity checks. Simulated shutter schedules: with the sound list refilled, none of 550 runs on without end, and without it 230 of 550 do.
- Host worker tests for repeated-merge refusal and lattice zero-base acceptance and nonzero-constant refusal.

## Still unknown

- End-to-end merging has been run in QEMU only on a 16-frame fixture. The 4-, 8- and 32-frame merges have math and source checks only.
- Real-camera merge speed, heat, battery draw and image alignment quality; nominal lattice frame order/sign is not hardware-verified.
- Whether the camera stays awake for the whole merge with a 1 minute menu delay, and sleeps about a minute after it.
- Storage removal during a merge, normal sleep after cleanup, and physical audio timing during capture, remain untested on hardware.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
