<p align="right"><b>English</b> | <a href="pixelshift.zh-CN.md">简体中文</a></p>

# Pixel shift merge (in-camera)

- **Library feature:** `19-pixel-shift` — "Pixel shift merge"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (B-HWFIX3-r1),
  reference EG SHA-256 `5a138b27…376`
- **Status:** Implemented in firmware (lane 3). **Static-verified
  only — not hardware-tested.** No claim of a completed on-camera
  merge is made on this page.

## What changed

- Merge engine recompiled with `ZF_H1_VERIFIED=1`
  (`-DZF_H1_VERIFIED=1 -DZF_AF=0 -DZF_SHIFT_SIGN=1
  -DZF_SHIFT_BASE0=0 -DZF_SHIFT_BASE1=0`), 53,831 B at
  `0x40900000`. The full lattice builder replaces the 156 B stub.
- Page lifecycle bind via `PT[0x61F]`: vec[1] → engine exit
  `0x40900038`; vec[0] → cave veneer `0x409D8440` (calls
  `e6_enter`, then the engine entry vector with the saved arg).
- `PT[0x3FF]` vector block restored to stock
  (`0x405DCB94` / `0x405DCBE4`); `psmz_page_entry/exit` no longer
  chain through stock `FW_P3FF_ENTRY/EXIT`.
- Boot sentinel: runtime cell `0x0A028161F0` (epoch cell, no file
  bytes written) clears stale state R on first boot.

## "Need Lossless RAW"

- When a scan finds only `PSM_UNSUPPORTED_NEF (9)` groups (HE /
  HE★ files) and nothing mergeable, the status row shows
  **"Need Lossless RAW"** (EN in-engine; zh-CN/zh-TW forms are
  served by the lane-7 dispatcher, `需无损压缩RAW` /
  `需無損壓縮 RAW`).
- Lossless RAW input is therefore required for a merge; HE/HE★
  sequences are rejected by design, not silently merged.

## Limits / evidence separation

- External-reference census in lane 3: only header-vector slots
  point into the engine from outside; layout shift from enabling
  H1 was checked safe against stock coincidences.
- Vector slots `+0x1C/+0x24` restored to engine branches are inert
  (no base code branches to them); available to the dispatcher.
- Still owed: any hardware merge, AF/shift-sign behaviour on a
  real sensor, and file-output verification.
