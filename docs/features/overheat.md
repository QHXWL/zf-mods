<p align="right"><b>English</b> | <a href="overheat.zh-CN.md">简体中文</a></p>

# `zf-overheat` — uniform 80 °C thermal limit (card module)

> **Not firmware.** `zf-overheat` is a Fenestra `.wlm` **card module**.
> It is not baked into the 03.01.01 / 03.01.00 (`B-HWFIX5-r1`) firmware package and
> has no `tools/firmware/library/` feature id (00–32). It does not come
> from a firmware menu entry; it loads from the card via Fenestra.

- **Module file:** `FENESTRA/zf-overheat.wlm` (`id = zf-overheat`)
- **Source:** `modules/zf-overheat/` in this repo
- **DRAM cave:** None (`0 B` — patches only the live DRAM thermal
  threshold table)
- **Persistence:** `/FENESTRA/zfoh.sel`
- **Status:** Emulator-verified & host-tested (real-camera testing
  pending). These are module-lineage results, not 03.01.01 / 03.01.00 evidence.

## Modes (`Overheat 80C` menu, module menu)

Never disables thermal protection: keeps Nikon's warm-body warning
icon (`SZ >= 64.69 °C`), 30-second countdown, auto-shutdown, and the
**70 °C EN-EL15c lithium-ion battery guard** 100% active.

| Mode | Nikon Setup = `Standard` | Nikon Setup = `High` |
|---|---|---|
| `Off (Stock)` | Factory (`SZ 68 °C`, `MAIN 84.4 °C`, `WiFi 73.5 °C`) | Factory (`SZ 73 °C`, `MAIN 84.4 °C`, `WiFi 73.5 °C`) |
| `High: 80C Limit` *(default)* | Factory (`SZ 68 °C`) | **80 °C ceiling** (`SZ 80.0 °C`, `MAIN 79.8 °C`, `WiFi 79.8 °C`) |
| `All: 80C Limit` | **80 °C ceiling** (`SZ 80.0 °C`, `MAIN 79.8 °C`, `WiFi 79.8 °C`) | **80 °C ceiling** (`SZ 80.0 °C`, `MAIN 79.8 °C`, `WiFi 79.8 °C`) |

## Scope

- Separate from the 03.01.01 / 03.01.00 firmware package: thermal thresholds in
  that firmware are stock unless a card module changes them at runtime.
- Raising a thermal ceiling changes shutdown behaviour. The table
  above is the module's documented behaviour, not a safety claim
  for any particular card, climate, or recording mode.
