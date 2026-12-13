<p align="right"><b>English</b> | <a href="pixelshift.zh-CN.md">简体中文</a></p>

# Pixel shift merge (in-camera)

- **Library feature:** `19-pixel-shift` — "Pixel shift merge"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX4-r1`),
  reference EG SHA-256 `90377ec0…206`
- **Status:** Implemented in firmware (`lane 3`). Static- and QEMU-UI-verified
  (`PT[0x61F]` opens cleanly, no `>` arrows, physical `OK` `0x2D7` triggers
  `Scan cards` -> `No PS files`); physical NEF sequence merge on camera
  hardware is still owed.

## What changed

- Merge engine recompiled with `ZF_H1_VERIFIED=1`
  (`-DZF_H1_VERIFIED=1 -DZF_AF=0 -DZF_SHIFT_SIGN=1
  -DZF_SHIFT_BASE0=0 -DZF_SHIFT_BASE1=0`), `56,519 B` at `0x40900000`,
  incorporating 5 UI/engine fixes (`psmz_commit_refresh` `+0x3C`, widget
  `0x4917` live repaint, multi-card scan, `00000.NRW` guard, and status
  diagnostics).
- **`B-HWFIX4-r1` lockup & UI fixes:**
  - `PT[0x61F]` EVGs (`0x40915000`, `0x40915200`, `0x40915400`, `0x40915600`)
    records `5, 6, 11` (`0x2AF` RIGHT, `0x2B4` Touch Tap, `0x2D7` physical `OK`)
    patched from `arg = 0` (`PT[0]` crash!) to `arg = 0x6C6`, keeping all 3
    commit triggers active without pushing a subpage.
  - All 4 rows at `0x40914000` updated from `0x00101040` to `0x00101000`
    (no misleading `>` drill-down arrows).
- Page lifecycle bind via `PT[0x61F]`: `vec[1]` → engine exit `0x40900038`;
  `vec[0]` → cave veneer `0x409D8440`; `PT[0x3FF]` vector block stays 100% stock.

## "Need Lossless RAW"

- When a scan finds only `PSM_UNSUPPORTED_NEF (9)` groups (HE / HE★ files) and
  nothing mergeable, the status row shows **"Need Lossless RAW"** (`需无损压缩RAW` /
  `需無損壓縮 RAW`). Lossless RAW input is required by design.
