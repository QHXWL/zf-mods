<p align="right"><b>English</b> | <a href="hplus-fps.zh-CN.md">简体中文</a></p>

# Continuous H+ frame rate

Status: 🟢 Scheduler pacing (58 ms at 17 fps) and 14-bit exit restoration verified in QEMU and host suites. Real camera fps unmeasured in v0.2.0.

## What it does

Adds a **H+ fps** selector in the Photo shooting menu, with five options:

| Option | RAW depth | Target period |
| --- | --- | --- |
| Standard (14-bit) | Stock 14-bit RAW | 71 ms mechanical, 71 ms EFCS, 66 ms electronic |
| 14 fps | Temporary 12-bit RAW | 71 ms (mechanical / EFCS / electronic) |
| 15 fps | Temporary 12-bit RAW | 66 ms |
| 16 fps | Temporary 12-bit RAW | 62 ms |
| 17 fps | Temporary 12-bit RAW | 58 ms |

Note the asymmetry: the custom `14 fps` option sets the electronic shutter to 71 ms as well, whereas `Standard (14-bit)` keeps Nikon's stock 66 ms electronic period.

## How you use it

- Open **Photo shooting menu → H+ fps** and choose `Standard (14-bit)` or `14`–`17 fps`.
- Your saved 14-bit RAW bit-depth setting is never overwritten. Switching away from H+ — to Single, CL, CH, movie mode, Pixel Shift, interval timer, focus shift or time-lapse — immediately restores 14-bit RAW and stock pacing. Returning to H+ re-applies your chosen target rate.
- While an accelerated H+ rate (14–17 fps) is active, effective photo flicker reduction is temporarily suspended, without changing your saved flicker preference. It is restored when you leave H+.

## Design notes

The effective 12-bit depth is computed on the stack, and the three pacing timers in memory are updated alongside the depth decision whenever H+ is active, including through Recall shooting functions, without writing to NVRAM — your saved settings stay as they are.

During [Pixel Shift shooting](pixelshift.md), interval timer, focus shift and time-lapse sequences, the feature defers completely to Nikon's stock 14-bit depth, pacing and anti-flicker decisions.

Persisted in Nikon's native settings store (reset by Reset all settings; not in NCSET).

## Tested so far

In QEMU:

- Full-press checks returned the exact requested periods (89/71/66/62/58 ms across Standard → 17 fps).
- Flicker-reduction restoration on exit from H+ was confirmed.

In host suites:

- 28,224 linked depth cases.
- 164,640 drive transitions, 10,080 H+ exits restoring 14-bit, and 49,392 pacing inputs.

## Still unknown

- These periods are scheduler requests, not measured physical sensor frame rates. Earlier card samples on Zf averaged ~72.3 ms (~13.8 fps) at 1/125 s and do not prove 17 fps.
- The actual achieved fps across mechanical, EFCS, electronic and silent shutter at fast shutter speeds (for example 1/1000 s) must be measured on a real Zf.

See [known limits](../known-limits.md).
