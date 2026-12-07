<p align="right"><b>English</b> | <a href="overheat.zh-CN.md">简体中文</a></p>

# `zf-overheat` — Uniform 80 °C Thermal Limit (Battery Guard Intact)

- **Module file:** `FENESTRA/zf-overheat.wlm` (`id = zf-overheat`)
- **DRAM cave:** None (`0 B` — patches only the live DRAM thermal threshold table)
- **Persistence:** `/FENESTRA/zfoh.sel`
- **Status:** 🟡 Emulator-verified & host-tested (real-camera testing pending).

---

## Modes (`Overheat 80C` menu)

Never disables thermal protection: keeps Nikon's warm-body warning icon (`SZ >= 64.69 °C`), 30-second countdown, auto-shutdown, and the **70 °C EN-EL15c lithium-ion battery guard** 100% active.

| Mode | Nikon Setup = `Standard` | Nikon Setup = `High` |
|---|---|---|
| `Off (Stock)` | Factory (`SZ 68 °C`, `MAIN 84.4 °C`, `WiFi 73.5 °C`) | Factory (`SZ 73 °C`, `MAIN 84.4 °C`, `WiFi 73.5 °C`) |
| `High: 80C Limit` *(default)* | Factory (`SZ 68 °C`) | **80 °C ceiling** (`SZ 80.0 °C`, `MAIN 79.8 °C`, `WiFi 79.8 °C`) |
| `All: 80C Limit` | **80 °C ceiling** (`SZ 80.0 °C`, `MAIN 79.8 °C`, `WiFi 79.8 °C`) | **80 °C ceiling** (`SZ 80.0 °C`, `MAIN 79.8 °C`, `WiFi 79.8 °C`) |
