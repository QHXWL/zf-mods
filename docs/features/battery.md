<p align="right"><b>English</b> | <a href="battery.zh-CN.md">简体中文</a></p>

# `zf-battery` — Live View, EVF & HDMI Battery Percentage HUD

- **Module file:** `FENESTRA/zf-battery.wlm` (`id = zf-battery`)
- **DRAM cave:** `0x4127C000..0x4127CFFF` (`4 KiB`, 128-B synchronous pre-render stub)
- **Persistence:** `/FENESTRA/zfbt.sel`
- **Status:** 🟡 Emulator-verified & host-tested (real-camera testing pending).

---

## Features

Adds a crisp, native-outlined battery percentage readout (`0`–`100`) next to the live battery icon across **Rear LCD, EVF, and External HDMI**:

- **Zero flicker & crisp anti-aliasing:** Synchronous pre-render stub re-dirties the HUD text object only when the stock battery bars object redraws (genuine Plane-2 wipes / dial switches / battery updates), avoiding OpenVG jagged-edge accumulation during 7.6–30 Hz AF passes.
- **Smart obstacle & low-battery handling:** Automatically steps around USB-PD charging, card-slot, and blinking connectivity icons (`wid 0x30/0x33`) with orientation-aware layout; renders in red (`0x35`) at `<= 20%` without blinking.
- **Coexistence:** Works cleanly alongside `zf-topscreen` (which controls the top segment display) and all video/stills modules.
