<p align="right"><b>English</b> | <a href="README.zh-CN.md">简体中文</a></p>

<div align="center">

# zf-mods

**Modular pro video, colour science, RAW burst, and body enhancements for the Nikon Zf — loaded purely from SD card via Fenestra.**

12-bit N-RAW & 4K/6K Open Gate · ProRes RAW (`aprn`/`aprh`) · ProRes 422 4-tier · RED Log3G10 & Sony S-Log3 · Anamorphic Desqueeze · 14–30 fps RAW Burst & Pre-Capture · APS-H / M43 / CX Crop · Top Display & Battery HUD · 80 °C Thermal Limit · 60 Hz Photo LV

![Firmware Zf C 3.01](https://img.shields.io/badge/firmware-Zf%20C%203.01-informational)
![Fenestra v0.1.0-2-g67ca45f](https://img.shields.io/badge/Fenestra-v0.1.0--2--g67ca45f-blueviolet)
![License CC BY-NC-SA 4.0](https://img.shields.io/badge/license-CC%20BY--NC--SA%204.0-blue)

[Features](#features) · [Screenshots](#screenshots) · [How it works](#how-it-works) · [Install](#install) · [Known limits](#known-limits) · [Build & Host Tests](#build--host-tests) · [Credits](#credits) · [Disclaimer](#disclaimer) · [License](#license)

<img src="docs/images/nraw-opengate-frame-size.png" width="640" alt="Nikon Zf native Frame size/frame rate menu showing 6K 3:2 Open Gate, 6K 16:9, and 4K 3:2 Open Gate N-RAW in the emulator">

<sub>The Nikon Zf's own native Frame size/frame rate menu in the emulator (`zf-qemu`), with <b>[FX 3:2] 6048x4032</b> (6K Open Gate), <b>[FX] 6048x3402</b> (6K 16:9), and <b>[FX 3:2] 4032x2688</b> (4K Open Gate) loaded at runtime from `FENESTRA/zf-nraw.wlm`.</sub>

</div>

---

> [!WARNING]
> Firmware modules run with full privileges inside the camera firmware. A fault can freeze or
> crash the camera, corrupt a memory card, or require removing the battery. You use these modules
> at your own risk; see [Disclaimer](#disclaimer).

> [!CAUTION]
> **SD card speed limit for ProRes RAW HQ (`aprh`):** The Nikon Zf uses a UHS-II SD card slot (not CFexpress Type B), and **the SD card is too slow for continuous ProRes RAW HQ (`aprh`) recording** (~576–888 Mb/s hits buffer-full after ~8–15 s). `zf-prores-raw.wlm` therefore defaults to **Standard ProRes RAW Non-HQ (`aprn`)** (~348–351 Mb/s at 4K 30p, V90 SD-capable), with `aprh` available as an optional switch for short clips only.

---

## Features

All 11 modules are independent `.wlm` files that live in `/FENESTRA/` on your memory card. Mix and match any subset — or load all 11 together in any order — with zero firmware `.bin` modification.

| Status | Module | What you get | `.sel` File | Verification |
| :---: | --- | --- | --- | --- |
| 🟡 | **[`zf-nraw`](docs/features/nraw.md)** | **12-bit N-RAW (`.NEV`)** with all **15 native modes** simultaneously (6K 3:2 Open Gate, 6K 16:9, 4K 3:2 Open Gate, 4.0K FX/DX at 30/25/24p) + native 4-tier **Video quality** menu (High/Fine/Normal/Basic) | `zfnr.sel` | Emulator-verified (`zf-qemu`, 10/10 tests); 4K/4K-OG pipelines HW-derived; 6K modes & `.wlm` HW-pending |
| 🟡 | **[`zf-prores-raw`](docs/features/prores-raw.md)** | **12-bit ProRes RAW (`.MOV`)** with **9 native modes** (4.0K FX/DX + **4K 3:2 Open Gate**), Non-HQ (`aprn`) default + HQ (`aprh`) switch, black-level & stop parity | `zfrw.sel` | Emulator-verified (`zf-qemu`, 8/8 tests); 4K `aprn`/`aprh` HW-derived; 4K OG & `.wlm` HW-pending |
| 🟡 | **[`zf-prores`](docs/features/prores.md)** | **10-bit ProRes 422 (`.MOV`)** with **9 built-in modes** (UHD 60p–24p, FHD 120p–50p) + **4-tier** compression (`HQ`/`422`/`LT`/`Proxy`) + anchor-hold latch | `zfpr.sel` | Emulator-verified (`zf-qemu`, 5/5 tests); real-camera recording pending |
| 🟡 | **[`zf-log`](docs/features/log.md)** | **RED Log3G10 / RWG** & **Sony S-Log3 / S-Gamut3.Cine** + **Unified View Assist** & per-clip Playback across H.265, ProRes 422, ProRes RAW & N-RAW | `zflg.sel` | Emulator-verified (`zf-qemu`, 7/7 tests); calibrated tables; `.wlm` HW-pending |
| 🟡 | **[`zf-anamorphic`](docs/features/anamorphic.md)** | **Real-time Anamorphic Desqueeze** (`1.25x`–`2.00x`) across all codecs + automatic **3:2 Open Gate x Anamorphic** Live View & Playback + optional `pasp`/SAR tagging | `zfdq.sel` | Emulator-verified (`zf-qemu`, 2/2 ASan tests); real-camera pending |
| 🟢 | **[`zf-topscreen`](docs/features/topscreen.md)** | Top segment display: **Battery %** (`84`, `FL`), **Burst speed** (`7.8`, `14`, `30`), **Shots left (K)** + buffer, or stock Aperture | `zftb.sel` | **Real Nikon Zf C 3.01 hardware verified** |
| 🟢 | **[`zf-burst`](docs/features/burst.md)** | **14–16 fps H+ 12-bit RAW** and **C15/C20/C25/C30 `.NEF` RAW / RAW+Fine★ JPEG + 0.1–1.0 s Pre-Capture** (all 4 two-card roles, up to 225-frame buffer) | `zfbs.sel` | **Real Nikon Zf C 3.01 hardware verified** |
| 🟡 | **[`zf-crop`](docs/features/crop.md)** | End-to-end **APS-H (`HX` 1.3x)**, **M43 (`MX` 2.0x 4:3)**, and **1-inch (`CX` 2.7x)** still RAW/JPEG/HEIF crop modes with proportional AF grids & badges | `zfcr.sel` | Emulator-verified (`zf-qemu`, 117 hook + 9 PNG tests); real-camera pending |
| 🟡 | **[`zf-battery`](docs/features/battery.md)** | Crisp, flicker-free **Battery % HUD** (`0`–`100`) on Rear LCD, EVF, and HDMI with obstacle & low-battery handling | `zfbt.sel` | Emulator-verified & host-tested; real-camera pending |
| 🟡 | **[`zf-overheat`](docs/features/overheat.md)** | Uniform **80 °C thermal limit** across sensor/main PCB/Wi-Fi while keeping Nikon warnings, 30 s countdown, and **70 °C battery guard** 100% active | `zfoh.sel` | Emulator-verified & host-tested; real-camera pending |
| 🟡 | **[`zf-focus-spoof`](docs/features/focus-spoof.md)** | **60 Hz Photo LV idle lock** (`gear 4` instead of 30 Hz `gear 2`) eliminating half-press ramp lag + live lens & AF telemetry | `zffs.sel` | Emulator-verified & host-tested; real-camera pending |

🟢 Real Nikon Zf C 3.01 hardware verified · 🟡 Verified in `zf-qemu` emulator & host unit tests (real-camera testing pending)

---

## Screenshots

All UI screenshots below come from `zf-qemu` running unmodified Nikon Zf C 3.01 firmware with all 5 video/log/anamorphic `.wlm` modules loaded simultaneously; the top-display photo is from real Nikon Zf hardware.

<table>
  <tr>
    <td width="50%"><img src="docs/images/video-file-type-menu.png" alt="Native Video File Type menu with N-RAW, ProRes RAW, and ProRes 422"><br><sub><b>Native Video File Type menu:</b> N-RAW 12-bit (NEV), ProRes RAW 12-bit (MOV), and ProRes 422 HQ 10-bit (MOV)</sub></td>
    <td width="50%"><img src="docs/images/nraw-quality-menu.png" alt="Native Video Recording Menu showing N-RAW Video quality HIGH alongside 6.0K 30p"><br><sub><b>Native N-RAW Video quality:</b> 4-tier High / Fine / Normal / Basic directly in Nikon's Video menu</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/log3g10-tone-mode.png" alt="Native Tone Mode menu showing Log3G10 on N-RAW"><br><sub><b>Native Tone Mode (`zf-log`):</b> Log3G10 / S-Log3 relabeled across H.265, ProRes 422, ProRes RAW, and N-RAW</sub></td>
    <td><img src="docs/images/prores-raw-plugin-menu.png" alt="Fenestra ProRes RAW menu showing Non-HQ aprn default and SD speed warning"><br><sub><b>ProRes RAW plugin menu:</b> Non-HQ (`aprn`) default + optional HQ (`aprh`) switch</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/prores-plugin-menu.png" alt="Fenestra ProRes 422 menu with HQ, 422, LT, Proxy tiers"><br><sub><b>ProRes 422 plugin menu:</b> 4-tier compression (`HQ` / `422` / `LT` / `Proxy`)</sub></td>
    <td><img src="docs/images/nraw-plugin-menu.png" alt="Fenestra N-RAW plugin menu"><br><sub><b>N-RAW plugin menu:</b> Live tier sync & 15-mode overview</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/log-plugin-menu.png" alt="Fenestra Log Curves menu with Log3G10 and View Assist Auto"><br><sub><b>Log Curves plugin menu:</b> S-Log3 / Log3G10 + unified View Assist toggle</sub></td>
    <td><img src="docs/images/anamorphic-plugin-menu.png" alt="Fenestra Anamorphic menu with Ratio and File Aspect Tag"><br><sub><b>Anamorphic plugin menu:</b> `1.25x`–`2.00x` ratio + optional `pasp`/SAR file tag</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/hx-mx-cx-badges.png" alt="zf-crop clean-room HX, MX, and CX icon badges"><br><sub><b>`zf-crop` badges:</b> Clean-room `HX` (APS-H), `MX` (M43), and `CX` (1-inch) icons</sub></td>
    <td align="center"><img src="docs/images/zf-top-display-84.webp" width="240" alt="Real Nikon Zf top display showing battery at 84% with zf-topscreen"><br><sub><b>`zf-topscreen` (real hardware):</b> Top display showing battery at 84%</sub></td>
  </tr>
</table>

---

## How it works

See **[How `zf-mods` Works](docs/how-it-works.md)** for the full DRAM cave map, shared `ZfVidHub` architecture, `B`-chain composition protocol, and why `zf-log` and `zf-anamorphic` are standalone modules.

- **Zero firmware modification:** Every module loads from `FENESTRA/<id>.wlm` at boot, verifies stock instruction preimages before writing to DRAM, and leaves SPI-NOR flash untouched.
- **Any subset, any load order:** Disjoint DRAM cave slices (`0x41267000..0x412CBFFF`), Burns-Lamport initialization locks, and dynamic `B`-chaining (`0x40338EE8`, `0x40338A1C`, `0x40338AEC`) let you install any combination of the 11 modules cleanly.
- **Persistent settings:** Each module remembers its settings across power-cycles in `/FENESTRA/<4char>.sel`.

---

## Install

### Requirements
- **Nikon Zf** running firmware **C 3.01**.
- **[WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra)**, version **`v0.1.0-2-g67ca45f`** (commit `67ca45f`), target **`zf-c301`**.
- An **exFAT** memory card with the `FENESTRA` folder Fenestra uses.

### Steps
1. Download the `.wlm` files you want from the GitHub **Releases** page and verify their SHA-256 against `RELEASE-HASHES.txt`.
2. Copy them into the `FENESTRA/` folder on your SD card. **On macOS, always strip AppleDouble (`._*`) metadata files** — hidden `._*.wlm` files cause Fenestra to fail with a module fault:

```sh
COPYFILE_DISABLE=1 cp -X /path/to/zf-*.wlm "/Volumes/NIKON Z F  /FENESTRA/"
find "/Volumes/NIKON Z F  /FENESTRA" -name '._*' -delete
```

3. Safely eject the card, insert it into the Nikon Zf, power on, and open the Fenestra menu.

---

## Known limits

See **[Known Limits & Hardware Status](docs/known-limits.md)** for the complete list, including the UHS-II SD speed limit for ProRes RAW HQ (`aprh`), Fenestra power-off restore behaviour, macOS `._*` cleanup, and official firmware-update precautions.

---

## Build & Host Tests

Full instructions live in **[Building & Host Tests](docs/building.md)**.

```sh
# Example: build and verify zf-log.wlm against your own decrypted Zf C 3.01 EG payload
python3 modules/common/suite_build.py \
  modules/zf-log/module.c \
  --id zf-log \
  --fenestra /path/to/Fenestra \
  --eg /path/to/zf-c301.eg.bin \
  --output-dir build/zf-log
```

`--eg` takes a decrypted Zf C 3.01 EG payload that you extracted from your own firmware; no Nikon firmware is included here.

---

## Credits

- **[WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra)** — card-loaded `.wlm` runtime and SDK for Nikon Zf (`v0.1.0-2-g67ca45f`).
- **[RdWing/z63patch](https://github.com/RdWing/z63patch)** — inspiration for the Open Gate, ProRes 422 tiers, N-RAW quality tiers, Log3G10/S-Log3, View Assist, and Anamorphic Desqueeze designs and documentation layout.
- **[XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch)** — community Nikon EXPEED 7 Log colour science research and reference tables.

---

## Disclaimer

This is an unofficial, independent project. It is **not affiliated with, authorised, or endorsed
by Nikon Corporation** or by the Fenestra / WonderLantern authors. "Nikon" and "Zf" are trademarks
of their owners and are used only to describe compatibility.

This repository contains no Nikon firmware, no decrypted or modified firmware images, and no
Nikon code; it contains only original source code, the minimal instruction words and addresses
needed to verify the bound sites, clean-room icon assets, and documentation. You must supply your own camera and firmware.

The software is provided **as is, without warranty of any kind**. Modifying camera firmware
behaviour can void your warranty, damage data, or make the camera malfunction. You are solely
responsible for any use. Do not use it on a camera you cannot afford to have fail.

---

## License

Copyright (C) 2026 QHXWL. Licensed under **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International** ([`LICENSE`](LICENSE)), with the Fenestra Commercial Photography Permission ([`EXCEPTIONS.md`](EXCEPTIONS.md)). See [`NOTICE.md`](NOTICE.md) for full attribution and third-party artifact disclosures.
