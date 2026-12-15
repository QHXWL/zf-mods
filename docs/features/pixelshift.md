# Merge Pixel Shift photographs in camera

[Feature index](<../../README.md>) · [简体中文](<pixelshift.zh-CN.md>)

Use Nikon’s **Pixel shift shooting** to capture a sequence, then use the added **Setup → Pixel shift merge** page to combine the files on the card. The merge is a separate step. You can also add it to **My Menu**.

## Capture and merge

1. Select **FX**, **RAW** and **Lossless compression**. Use a tripod and a stationary subject. Choose a complete set of **4, 8, 16 or 32** frames in **Photo shooting menu → Pixel shift shooting**.
2. Wait for card activity to finish. Back up the original NEFs and leave room for a large output file. For testing, prefer a spare camera-compatible exFAT card. One emulated 16-frame merge produced a file of about 517 MB.
3. Open **Setup → Pixel shift merge → Scan cards**. Check the number of ready groups. Choose **Merge all groups** to process every eligible group. Stay on the page to see progress.
4. Wait for the saved count and card activity to finish. Each output goes beside the first frame of its group, with a name such as `DSC_0001_MERGED.NEFX`. Keep the originals until you have inspected the result on a computer.

**Cancel merge** requests a stop. Leaving the page during a job also requests cancellation. Wait for the operation to finish before removing a card or turning off the camera.

| Message | What to check |
|---|---|
| No PS files | Check that the card contains original Zf Pixel Shift NEFs. Ordinary bursts lack the required sequence information. |
| Need Lossless RAW | Check the compression used at capture. HE and HE★ files cannot be merged. Changing the preference after capture leaves the files unchanged. |
| Unsupported crop | Use full-size FX images with a 6048 × 4032 active area. |
| Incomplete grp or Duplicate frame | Check that the set contains exactly one original for each frame. Scan again after restoring missing files. |
| Already merged | Look for the existing `.NEFX` beside the first frame. |
| Card full/write err | Check free space and write protection. A FAT32 test volume rejected the long output filename even with space available. |

## What changed during shooting

During Pixel Shift capture and cleanup, [custom shutter audio](<shutter-sound.md>), [H+ speed and depth](<hplus-fps.md>) and [high-speed RAW buffering](<burst.md>) defer to Nikon’s shooting sequence. The fixes cover single sets, series, cancellation and restart.

Host tests compare shooting behavior with stock firmware. A separate emulated build completed a 16-frame merge on exFAT and preserved all originals. Actual camera stability, alignment, write performance and software compatibility with the output remain unverified.
