# Changelog

## v0.2.0 · December 15, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

### Offline stock-only builder

- Added [merge.py](merge.py), an offline single-command builder (`python3 merge.py Z_f_0301.bin`) that needs only Python 3.9+ and Nikon's unmodified Zf C 3.01 update file—no separate keys, decrypted images or third-party packages.
- Defaults to target `03.01.01`, with `--version 03.01.00` available for cameras already running `03.01.01`. Both targets carry the same 22 feature groups (2,177 stock-relative records, 490,892 changed bytes before version strings and CRCs).
- Verifies input size and SHA-256, pinned index and feature hashes, non-overlapping extents, output SHA-256 and disk readback, and refuses to write into an existing directory.

### Video

- Rebuilt the six-format movie catalogue with 82 frame-size and frame-rate rows: N-RAW 12-bit (`.NEV`, 20 rows), ProRes RAW 12-bit (12 rows), ProRes 422 10-bit (12 rows), H.265 10-bit (15 rows), H.265 8-bit (15 rows) and H.264 8-bit (8 stock rows). R3D NE is excluded.
- Restored all four **N-RAW quality tiers** (`High★`, `Fine★`, `Normal`, `Basic`) with matching encoder budgets, remaining-time estimates and the 2.5 bpp buffer cap for 6K 3:2 High.
- Added **Anamorphic desqueeze** (`Off` plus seven ratios from `1.25×` to `2.00×`) immediately below **Video quality** in the Video recording menu, showing both current values side by side on adjacent rows.
- Updated **S-Log3** and **Log3G10** selection inside Nikon's per-format Tone mode page, added the adjacent Video menu profile badge, preserved stock N-Log badge IDs and kept stock High ISO NR unlocked for Log in H.265 10-bit and ProRes 422.
- Updated **ProRes RAW** sensor pairing and shared **ProRes 422 / ProRes RAW** sealed-drain stop logic, and verified all 12 ProRes RAW choices and DX `3840×2560` Open Gate cold restore in QEMU.
- Verified **H.265 bitrate tiers** at 100%, 80%, 60%, 40% and 20% of stock for both 8-bit and 10-bit H.265.

### Stills and shared controls

- Isolated **Pixel Shift shooting** from custom shutter sound, H+ timing/12-bit depth/flicker overrides and HSFC RAW buffers, and kept time-lapse handling separate. Kept in-camera **Pixel shift merge** to `.NEFX` on exFAT cards (with FAT32 fast-fail) and added inactivity keep-alive during active merges.
- Updated **C15/C30 speeds** (`15/30`, `15/25`, `15/20`, `20/30`, `20/25`, `25/30` fps), Recall shooting functions pairs, dedicated C25 artwork, shooting-screen quality badges matching Single, MakerNote TIFF+8 header placement and honest Lossless → HE★ fallback without overwriting your saved Lossless setting.
- Updated **Continuous H+ frame rate** (`Standard (14-bit)` vs 14–17 fps 12-bit) so RAM pacing words update directly and leaving H+ restores 14-bit depth and stock timing.
- Updated **Image area** artwork (APS-H, 4:3, 2.39:1, 65:24), Auto DX crop framing updates on toggle, **Battery info** footer and 100% edge clearance, **Focal length display**, **Custom shutter sound** (`SHUTTER.WAV`), **Sub-second intervals** (0.1–0.9 s), **29-language unlock** and **My Menu / Reset all settings** integration.

### Documentation and validation

- Rewrote all English and Simplified Chinese documentation from source and verification records, with fresh `zf-qemu` screenshots from the `03.01.01` build.
- Both build targets remain **experimental and unverified on a physical Nikon Zf**. See [Known limits](docs/known-limits.md).

## Earlier work

Earlier development history and the transition from standalone card modules to the integrated stock-relative build are preserved in git history (`9b45800` and earlier). Use [RELEASE-HASHES.txt](RELEASE-HASHES.txt) for v0.2.0 verification.
