<p align="right"><b>English</b> | <a href="burst.zh-CN.md">简体中文</a></p>

# C15/C30 speeds and RAW pre-capture

Status: 🟢 Speed pairs, shooting badges, C25 icons, the MakerNote fix and decode queues verified in QEMU and host suites. Never run on a real camera in v0.2.0.

## What it does

You can assign two frame rates from 15, 20, 25 and 30 fps to the camera's C15 and C30 release slots. There are six speed pairs:

| Pair | First slot | Second slot |
| --- | --- | --- |
| 15/30 fps | C15 | C30 |
| 15/25 fps | C15 | C25 |
| 15/20 fps | C15 | C20 |
| 20/30 fps | C20 | C30 |
| 20/25 fps | C20 | C25 |
| 25/30 fps | C25 | C30 |

The actual 20 and 25 fps cadences are 20000/1001 ≈ 19.98 fps and 25000/1001 ≈ 24.98 fps. Both **Recall shooting functions** families follow your active pair.

RAW, RAW+JPEG and JPEG recording are unlocked in SDR C15/C30 high-speed frame capture and pre-release bursts. On the stock camera these bursts save JPEG only. HLG remains on Nikon's stock `.HIF` path.

**Honest Lossless RAW limit:** Nikon's high-speed capture pipeline cannot produce genuine Lossless Compressed RAW. If your saved RAW recording setting is **Lossless**, C15/C30 shoots **High Efficiency★ (HE★)** instead, without overwriting your saved Lossless setting. Leaving C15/C30 restores Lossless automatically.

## How you use it

- Choose your speed pair under **Photo shooting menu → C15/C30 speeds**. The default is `15/30 fps`.
- Select C15 or C30 on the release-mode bar, which now has dedicated C25 icons and C20/C25 i-menu captions, and set **Image quality** to RAW, RAW+JPEG or JPEG as usual.
- Pre-release capture uses Nikon's standard **d3 Pre-release capture** intervals (`Off`, `0.3 s`, `0.5 s`, `1.0 s`), scaled automatically to your active pair's frame rate.
- While in C15/C30, the **RAW recording** menu shows **Lossless** greyed out and highlights **High Efficiency★** if Lossless was saved. Pressing OK on High Efficiency★ leaves your saved Lossless preference untouched. Explicitly choosing **High Efficiency** updates your saved preference.

## Design notes

Captures High Efficiency★ (5.0 bpp, ~15.3 MB per frame) or High Efficiency (3.0 bpp, ~9.2 MB per frame) TicoRAW NEFs at full FX (6048×4032 active) or DX (3984×2656 active) resolution, regardless of companion JPEG size, using Nikon's normal folder and file naming.

The merged Nikon MakerNote directory is placed cleanly at TIFF+8, so external tools read RAW quality and white balance accurately. The shooting-screen quality badges match Single shooting (the shooting screen has no separate RAW compression glyph).

Strict ownership checks keep high-speed RAW buffers isolated from [Pixel Shift shooting](pixelshift.md).

Persisted in Nikon's native settings store (reset by Reset all settings; not in NCSET).

## Tested so far

In QEMU:

- Shooting-screen quality badges: 39 crops matching Single across all grades.
- C20/C25 captions on LCD/EVF, and Lossless → HE★ menu preservation.

In host suites:

- 172 linked icon lookups across all 6 pairs.
- 81 reconstructed NEF headers reading as RAW (59 HE★, 22 HE).
- 702 quality combinations, 3,425 writer checks, the decode-queue/wait/held-slot suites and nearly 9 million release-rule checks.

## Still unknown

- Real mechanical/electronic release behaviour, and the actual achieved cadence at 20/25/30 fps.
- Real card write throughput and buffer depth.
- Full NEF and companion JPEG decode from real card files, DCF cleanup, dual-card behaviour and cold-boot persistence on a physical Zf.

See [known limits](../known-limits.md).
