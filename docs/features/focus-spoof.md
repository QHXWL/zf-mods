<p align="right"><b>English</b> | <a href="focus-spoof.zh-CN.md">简体中文</a></p>

# `zf-focus-spoof` — Photo LV 60 Hz idle lock (card module)

> **Not firmware.** `zf-focus-spoof` is a Fenestra `.wlm` **card module**.
> It is not baked into the 03.01.01 / 03.01.00 (`B-HWFIX5-r1`) firmware package and
> has no `tools/firmware/library/` feature id (00–32). It does not come
> from a firmware menu entry; it loads from the card via Fenestra.

- **Module file:** `FENESTRA/zf-focus-spoof.wlm` (`id = zf-focus-spoof`)
- **Source:** `modules/zf-focus-spoof/` in this repo
- **DRAM cave:** None (`0 B` — patches only two single-instruction
  `mov w8, #6 -> mov w8, #4` sites at `0x40EEF7D0` and `0x40EEE570`)
- **Persistence:** `/FENESTRA/zffs.sel`
- **Status:** Emulator-verified & host-tested (real-camera testing
  pending). These are module-lineage results, not 03.01.01 / 03.01.00 evidence.

## Features (module behaviour)

Locks Stage-1 hands-off Photo Live View standby at **59.94 Hz
(`gear 4`)** instead of Nikon's stock **29.97 Hz (`gear 2`)** idle
throttle, eliminating the 30→60 Hz ramp lag on half-press (`S1` /
`AF-ON`) while preserving Stage-2 Deep Eco (`15 Hz`), Standby Timer
sleep, and stock `CL`/`CH` burst blackout pacing (`0x40EEF84C`
untouched).

| Option (`Focus Spoof` menu) | Stage-1 Photo LV Idle | Stage-2 Deep Eco | Active `CL`/`CH` Burst |
|---|---|---|---|
| `Off (30Hz Idle)` *(default)* | Stock **29.97 Hz** (`gear 2`) | Stock **15 Hz** | Stock |
| `On (60Hz Idle)` | Locked **59.94 Hz** (`gear 4`) across all Photo modes | Stock **15 Hz** | Stock (`0x40EEF84C` untouched) |

Also displays live mounted-lens class (`Native Z`, `Z PZ`, `FTZ F-AF`,
`Manual`, `No Lens`), `CAfGearChange` gear (`G2`/`G4`/`G5`), LV
power-save stage (`Act`/`Idle`/`Eco`), and `LENSPOSI` UART/DMA state
(`LP:On`/`LP:Off`).

## Scope

- Separate from the 03.01.01 / 03.01.00 firmware package. Do not load this
  module and expect firmware-menu presence, or vice versa.
- No claim is made here about Photo LV idle behaviour baked into
  03.01.01 / 03.01.00 firmware.
