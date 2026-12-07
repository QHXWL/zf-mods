<p align="right"><b>English</b> | <a href="prores-raw.zh-CN.md">简体中文</a></p>

# `zf-prores-raw` — 12-bit Apple ProRes RAW (`aprn` / `aprh`) + 4K 3:2 Open Gate

- **Module file:** `FENESTRA/zf-prores-raw.wlm` (`id = zf-prores-raw`)
- **DRAM cave:** `0x41297000..0x4129EFFF` (`32 KiB`, plus shared `ZfVidHub` `0x4128C000` & `zf_raw_og_common` `0x41290000`)
- **Persistence:** `/FENESTRA/zfrw.sel`
- **Status:** 🟡 Emulator-verified (`zf-qemu`, 8/8 unit tests). *4.0K FX/DX `aprn`/`aprh` encoding is derived from prior hardware-tested Zf C 3.01 pipelines; 4K 3:2 Open Gate and standalone `.wlm` runtime packaging await real-camera verification.*

> [!WARNING]
> **The SD card is too slow for continuous ProRes RAW HQ (`aprh`) recording.**
> The Nikon Zf uses a UHS-II SD card slot (not CFexpress Type B). ProRes RAW HQ (`aprh`, ~576–888 Mb/s) exceeds sustained UHS-II V90 SD write speeds and stops on buffer-full after ~8–15 seconds. For this reason, **`zf-prores-raw.wlm` defaults to Standard ProRes RAW Non-HQ (`aprn`)** (~348–351 Mb/s at 4K 30p, `3x` coarser silicon tile quantisation), which records continuously on V90 UHS-II SD cards. ProRes RAW HQ (`aprh`) is available as an optional switch in the Fenestra plugin menu for short clips only.

---

## 1. 9 Native Video Modes (Video Menu & `i`-Menu `0xAE`)

| Rows | `E54` / `E56` | Mode | Active / Coded | Crop Margins | IMBS Mode-3 Ring |
|---|---|---|---|---|---|
| `0x301E, 0x301F, 0x3026` | `3` / `6,7,8` | **4K 3:2 Open Gate** (30p/25p/24p) | `4032x2688` / `4040x2692` | `{4,2,4,2}` | `57 x 10,882,048 B` (`591.5 MiB`) |
| `0x3020..0x3022` | `4` / `6,7,8` | **4.0K FX 16:9** (30p/25p/24p) | `4032x2268` / `4040x2276` | `{4,4,4,4}` | `68 x 9,200,640 B` |
| `0x3023..0x3025` | `5` / `6,7,8` | **4.0K DX 16:9** (30p/25p/24p) | `3984x2240` / `3996x2248` | `{6,4,6,4}` | `69 x 8,988,672 B` |

---

## 2. Fenestra Plugin Menu & Black-Level / Stop Parity

- **Compression:** `Non-HQ (aprn)` *(default, encoder type `5`)* / `HQ (aprh - Fast SD)` *(encoder type `4`)* with **anchor-hold latch** at recording start so `.MOV` `stsd` and HUD always match the active encoder compression.
- **Enable:** `On` / `Off` — disabling safely switches `Video file type` away from `5` to `2` (H.265 10-bit) before restoring stock hooks.
- **Black-level & stop parity:** Installs affine companding knots (`0x40CB5A04/08`) + per-frame `prrf` header default-curve restore (`0x40D24E50`) so decoders place black at standard `0x100` instead of lifted 14-bit `1008` pedestal, plus buffer-full stop parity (`0x40D2586C..8B`) so coded frames are not dropped on card-full stops.
- **Icons:** Reuses stock in-body ProRes RAW icons (`0x172E`/`0x172F`) and embeds 9 custom 4K Open Gate PNGs (`0x7120..0x7128`) via `B`-chained `0x40338A1C`/`0x40338AEC`.
