# High-speed frame capture and pre-release RAW

[Feature index](<../../README.md>) · [简体中文](<burst.zh-CN.md>)

Use **Photo shooting menu → C15/C30 speeds** to choose the two speeds offered in the release mode selector. The setting sits below [H+ fps](<hplus-fps.md>). Choosing a pair leaves the release mode itself up to you.

| Pair in the menu | First high-speed slot | Second high-speed slot |
|---|---|---|
| 15/30 fps (default) | C15 | C30 |
| 15/25 fps | C15 | C25 |
| 15/20 fps | C15 | C20 |
| 20/30 fps | C20 | C30 |
| 20/25 fps | C20 | C25 |
| 25/30 fps | C25 | C30 |

For **C25 with pre-release capture**, select **20/25 fps**, then choose the second high-speed slot. Under **Custom Settings → d3 Pre-Release Capture options → Pre-release burst**, choose a pre-release window of 0.3, 0.5 or 1.0 seconds. **Off** disables pre-release capture. Half-press to start buffering, then fully press to capture the sequence.

The quick selector and **Recall shooting functions** follow the active pair. A recalled slot can therefore change speed when you change pairs. Check it after upgrading from an older build, since earlier presets used a different format. C20 and C25 have distinct release icons.

## What gets saved

Use **SDR** for the added RAW, RAW + JPEG and JPEG controls. HLG keeps Nikon’s restrictions. For FX and DX, **L/M/S** changes JPEG size, including the JPEG in a RAW + JPEG pair. It leaves RAW resolution alone.

| Saved RAW recording preference | RAW written during SDR high-speed frame capture |
|---|---|
| Lossless compression | **High efficiency★** |
| High efficiency★ | High efficiency★ |
| High efficiency | High efficiency |

The saved preference is preserved. **C15 through C30 cannot produce lossless RAW.** For a [Pixel Shift merge](<pixelshift.md>), shoot a separate Pixel Shift sequence with lossless compression.

The speeds are targets. Actual cadence, buffer depth, successful card writes and recovery from card errors still need camera testing. Use disposable test shots and inspect the saved files before relying on this mode.
