<p align="right"><b>English</b> | <a href="pixelshift.zh-CN.md">简体中文</a></p>

# Pixel shift merge (in-camera)

- **Library feature:** `19-pixel-shift` — "Pixel shift merge"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (`lane 3`). Static- and QEMU-UI-verified
  (`PT[0x61F]` opens cleanly, no `>` arrows, physical `OK` `0x2D7` triggers
  `Scan cards` -> `No PS files`, and the engine now accepts real Zf NEF
  lattice metadata); an end-to-end merge of a physical Zf NEF sequence on
  camera hardware is still owed.

## What changed

- Merge engine `57,575 B` at `0x40900000` (SHA-256
  `c635260d732d5a540639640003a24a08143968aeaba14317e9543e75ceeeb6b8`),
  `ZF_H1_VERIFIED=1` (`-DZF_AF=0 -DZF_SHIFT_SIGN=1 -DZF_SHIFT_BASE0=0
  -DZF_SHIFT_BASE1=0`).
- **`B-HWFIX5-r1` real-Zf NEF fixes:**
  - Removed the `% 64` lattice rejection (`group.c`); `psm_group_config()`
    detects a constant `MN 0x0054` across frames (real Zf Pixel Shift NEFs
    record `(0,0)`) and populates Nikon's deterministic 4/8/16/32-shot
    lattice, or subtracts the first frame's shift when the value varies.
  - `allocate()` falls back from Pool 0 (`7 MiB` General) to Pool 1
    (`4 MiB` Heap) on exhaustion, covering 16/32-shot working sets.
  - Supports the `MN 0x001D = "       "` path and emits the
    `[APPMENU] 0x0332` live refresh: all four `PT[0x61F]` event groups use
    `rec[14] = {0x0332, 0, 0x4090003C, 0, 0x6C6}` with `rec[15]` as the
    `0x3DC` sentinel.
- **`B-HWFIX4-r1` lockup & UI fixes (preserved):**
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
