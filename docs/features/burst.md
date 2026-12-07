<p align="right"><b>English</b> | <a href="burst.zh-CN.md">简体中文</a></p>

# `zf-burst` — 14–16 fps H+ RAW & C15/C20/C25/C30 RAW + Pre-Capture

- **Module file:** `FENESTRA/zf-burst.wlm` (`id = zf-burst`)
- **DRAM caves:** `0x41267000..0x4126BFFF` (`20 KiB`) + `0x41274000..0x41276FFF` (`12 KiB`)
- **Persistence:** `/FENESTRA/zfbs.sel`
- **Status:** 🟢 **Real-hardware verified** on Nikon Zf C 3.01.

---

## Features

| Release Mode | Stock Nikon Zf | With `zf-burst` |
|---|---|---|
| **C15 / C30** (*C15 + C30 mod* on) | 15 / 30 fps, **JPEG / HEIF only**, `d3` `0.3 / 0.5 / 1.0 s` | **15 / 20 / 25 / 30 fps** (`C20`/`C25` custom icons), **`.NEF` RAW / RAW + Fine★ JPEG / JPEG**, **0.1–1.0 s** pre-capture (or **Off**), FX + DX, all 4 two-card roles, up to **225-frame** RAW buffer |
| **H+** (mechanical / EFCS) | 11 fps, 14-bit NEF | **14 fps** (or **15 / 16 fps** via *H+ speed*), 12-bit NEF |
| **S, CL, CH, Self-timer** | Stock, 14-bit NEF | **Unchanged**, 14-bit NEF |

- **Custom speeds & icons:** Remap C15 to `15 / 20 / 25 fps` and C30 to `30 / 25 / 20 fps` with native-styled `C20`/`C25` badges in Live View, EVF, `i`-Menu, and dial.
- **Fine-grained Pre-Release Capture:** `Off (0 s)` for instant full-press RAW bursts, or `0.1–1.0 s` in `0.1 s` steps, plus scaled post-release limits (`Camera d3`, `Max`, `1 s`, `2 s`, `3 s`).
