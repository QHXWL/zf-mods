<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known Limits & Hardware Status

`zf-mods` is an experimental collection of runtime firmware modules. Please review every limitation below before installing any module on a camera.

---

## 1. Hardware vs Emulator Verification Status

- **Real Nikon Zf C 3.01 hardware verified:**
  - `zf-topscreen` — verified on real Nikon Zf C 3.01 hardware across photo/movie modes and reboot persistence.
  - `zf-burst` — verified on real Nikon Zf C 3.01 hardware (`14–16 fps` H+ RAW, `C15/C20/C25/C30` RAW + Fine★ JPEG + pre-capture).
- **Emulator-verified (`zf-qemu`) — real-hardware testing pending for `.wlm` packaging:**
  - `zf-prores`, `zf-prores-raw`, `zf-nraw`, `zf-log`, `zf-anamorphic`, `zf-crop`, `zf-battery`, `zf-overheat`, `zf-focus-spoof`.
  - All 5 video/log/anamorphic modules (`zf-prores`, `zf-prores-raw`, `zf-nraw`, `zf-log`, `zf-anamorphic`) boot simultaneously in `zf-qemu` with zero EL1 aborts, clean native menus, and 31/31 host/binary unit tests passing.
  - *Note on `zf-nraw` and `zf-prores-raw`:* The underlying 4.0K FX/DX N-RAW, 4K 3:2 Open Gate N-RAW, and 4.0K ProRes RAW (`aprn`/`aprh`) pipelines are derived from prior hardware-tested Zf C 3.01 pipelines, while **6K 3:2 Open Gate**, **6K 16:9 N-RAW**, **4K 3:2 Open Gate ProRes RAW**, and the standalone `.wlm` runtime packaging still require real-camera verification.

---

## 2. SD Card Bandwidth Limit for ProRes RAW HQ (`aprh`)

> [!WARNING]
> **The Nikon Zf's UHS-II SD card slot is too slow for continuous ProRes RAW HQ (`aprh`) recording.**
> ProRes RAW HQ (`aprh`, ~576–888 Mb/s) exceeds sustained UHS-II V90 SD card write speeds and will stop on buffer-full after roughly 8–15 seconds. **`zf-prores-raw.wlm` therefore defaults to Standard ProRes RAW Non-HQ (`aprn`)** (~348–351 Mb/s at 4K 30p), which records continuously on fast V90 UHS-II SD cards. ProRes RAW HQ (`aprh`) remains selectable in the Fenestra plugin menu for short clips only.

---

## 3. General Module Limits

- **Fenestra shutdown/stop behaviour:** Fenestra `v0.1.0-2-g67ca45f` does not deliver `FX_EVENT_STOP` to EL0 modules on camera power-off. To return a module to stock without removing the SD card, use the module's own `Enable -> Off` or `Mode -> Off` control in the Fenestra menu, or remove the `.wlm` file from `/FENESTRA/` and power-cycle.
- **macOS AppleDouble (`._*`) files:** Copying `.wlm` files from macOS Finder can create hidden `._<name>.wlm` resource forks inside `/FENESTRA/`, which cause Fenestra's directory scanner to fail with a module fault. Always copy with `COPYFILE_DISABLE=1 cp -X` and delete any `._*` files before ejecting.
- **Nikon UI font restrictions:** Zf's proportional UI font omits 17 ASCII characters (`$ & ' < = ? @ \ ^ _ ` j q { | } ~`). All module filenames and Fenestra UI strings are audited to exclude these glyphs (which is why the desqueeze module is named `zf-anamorphic.wlm`).
- **Baked custom firmware conflict (`zf-log`):** `zf-log.wlm` requires stock Zf C 3.01 Log tables (`*(u32*)0x43E9E2CC == 2`). If loaded on a modified firmware that already bakes Log3G10 in flash, `zf-log.wlm` cleanly self-disables (`Blocked (baked Log EG)`) to prevent double-patching.
- **Firmware updates:** Always remove `/FENESTRA/*.wlm` (or use a clean card) and power-cycle before running any official Nikon firmware update.
- **Thermal headroom (`zf-overheat`):** Raising sensor/Wi-Fi thermal limits to 80 °C lets the camera body run hotter during extended recording. Never leave the camera unattended in high ambient heat; the 70 °C battery guard remains untouched.
- **Standby battery draw (`zf-focus-spoof`):** Locking Stage-1 Photo Live View idle at 59.94 Hz instead of 29.97 Hz slightly increases idle power draw; Stage-2 Deep Eco (15 Hz) and Standby Timer sleep remain stock.
