# Release history

## v0.2.0 · December 15, 2026

[English guide](<README.md>) · [简体中文](<README.zh-CN.md>) · [Checksums](<RELEASE-HASHES.txt>)

### Build from the Nikon package

- Run `python3 merge.py Z_f_0301.bin` in the extracted release. The Python standard library and the original Zf C 3.01 download are enough. The default target is `03.01.01`. Select `03.01.00` explicitly for the other version.
- Regenerated all 22 feature groups from stock. Both target versions share the same functional changes. The merger verifies its inputs, output and disk readback, and refuses an existing output directory.
- Added current English and Simplified Chinese guides, including new interval and sound pages, and captured both video menus from the emulated `.01` image.

### Video

- Restored **High★, Fine★, Normal and Basic** for N-RAW, including the cursor, menu summary, encoder budget and remaining-time estimate. Kept the 6K 3:2 High buffer cap.
- Added the active **anamorphic desqueeze** ratio directly below the quality row. Adjusted S-Log3 badge placement.
- Rebuilt the six-format movie catalogue with 82 size and rate rows. N-RAW uses NEV. Log3G10 remains a separate tone curve. R3D NE is excluded.

### Stills and shared controls

- Isolated Pixel Shift shooting from custom audio, H+ timing, RAW depth, flicker control and high-speed RAW buffer handling. Kept time-lapse behavior separate. Retained on-card Pixel Shift merge and progress updates.
- Updated C25 and crop artwork. Corrected high-speed Recall selection, Auto DX confirmation, lens-change framing, the Battery info footer and clearance at 100% charge.
- Kept the H+ speed selector, pre-release RAW, subsecond intervals, custom shutter sound, focal length display, expanded language list and My Menu support.

### Validation

Both releases are experimental. See [evidence and open hardware questions](<docs/known-limits.md>). Neither package has been admitted or installed on a physical camera in this release process.

## Earlier work

The [previous library](<https://github.com/QHXWL/zf-mods/tree/9b4580078eb4b23624dd2f92e77e9de5e1173f5a>) used the B-HWFIX5-r1 layout and a separate packaging workflow. Its [development history](<https://github.com/QHXWL/zf-mods/blob/9b4580078eb4b23624dd2f92e77e9de5e1173f5a/CHANGELOG.md>) records earlier prototypes, camera observations and the move from optional card modules to integrated firmware. Use the current checksums for v0.2.0.
