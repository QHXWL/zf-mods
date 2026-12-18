<p align="right"><b>English</b> | <a href="README.zh-CN.md">简体中文</a></p>

# zf-battery — Live View & EVF Battery Percentage HUD for the Nikon Zf

A [Fenestra](https://github.com/WonderLantern/Fenestra) `.wlm` module for the **Nikon Zf, firmware C 3.01**
(module file `zf-battery.wlm`, module id `zf-battery`).

The stock Nikon Zf shows only a coarse five-bar battery icon in Live View. `zf-battery` adds a crisp,
native-outlined battery percentage number (`0`–`100`, no `%` sign) directly next to the live battery icon
on the **Rear LCD, Electronic Viewfinder (EVF), and External HDMI**, with **zero firmware `.bin` modification**.

| Display & mode | Placement | Typography & colour |
|---|---|---|
| **Photo — Rear LCD** (`720×480` / `480×720`) | Beside the battery icon (auto-shrinks or steps left around active USB-PD / connectivity icons) | `28 px` (`22 px` / `18 px` in tight gaps), `0x3A` white (`0x35` red at `<= 20%`) |
| **Video — Rear LCD** (standby & REC) | Centred directly **above** the battery icon (clear of Video Auto-ISO) | `28 px`, `0x3A` white (`0x35` red at `<= 20%`) |
| **Photo & Video — EVF** (`1280×960`, `960×1280`, `1280×900`) | Beside the battery icon (clear of Card Slot icon) | `28 px` (`22 px` for `"100"` next to Card Slot), `0x1B` OLED white (`0x35` red at `<= 20%`) |
| **Photo & Video — HDMI** (`720×480` / `480×720`) | Beside the battery icon | `28 px` (`36 px` for tall icons), `0x3A` white (`0x35` red at `<= 20%`) |

It works across all exposure modes (`AUTO`, `P`, `S`, `A`, `M`), landscape and portrait orientations,
Live View zoom, and active video recording, hides cleanly in menus / overlays / DISP Info-Off / AC-adapter
power, remembers its on/off state across power-off, and coexists cleanly with
[zf-topscreen](https://github.com/QHXWL/zf-topscreen),
[zf-burst-precapture](https://github.com/QHXWL/zf-burst-precapture), and
[zf-crop](https://github.com/QHXWL/zf-crop).

> [!WARNING]
> Firmware modules run with full privileges inside the camera firmware. A fault can freeze or
> crash the camera, corrupt a memory card, or require removing the battery. You use it at your
> own risk; see [Disclaimer](#disclaimer).

## Features

- **Native Nikon HUD typography:** Renders with Nikon's own Remaining-Photos (`[ 999 ]`) outlined tabular
  numerals (`family 21 @ 80%`, `2 px` uniform black outline, `h_align = 1`, `v_align = 2`), zero background
  box (`bg_mode = 0x1000`, transparent `bg_color = 0xFB`), and stock HUD white / EVF OLED white / low-battery
  red (`<= 20%`).
- **All outputs & orientations:** Tracks the live EVF flag (`0x0A033768A8`) and per-surface rects across
  Rear LCD, EVF (full and cropped), and HDMI in both landscape and portrait.
- **Crisp edges & zero flicker:** A 128-byte synchronous pre-render stub at `0x4127C000` re-dirties our
  HUD text object **only** when the stock battery bars object is redrawn (genuine Plane-2 wipes / dial
  switches / battery redraws), skipping steady-state 7.6–30 Hz AF/metering passes so OpenVG anti-aliasing
  never accumulates jagged edges.
- **Smart obstacle & blink handling:** Automatically accommodates USB-PD charging icons, card-slot icons,
  and blinking connectivity icons (`wid 0x30/0x33` with orientation-aware 2 s hysteresis and zero overdraw);
  keeps the red percentage steady during low-battery icon blinking instead of flashing the HUD.
- **Safe lifecycle & coexistence:** Validates all 14 native GUI function preimages before opening, verifies
  live `APPLV` pool slot `1199` on every pass, unhooks before re-uploading on reload, restores the stock
  pre-render port first on `FX_EVENT_STOP` (with retries), and uses only its own 128-byte cave at
  `0x4127C000`.

## Requirements

- Nikon Zf with firmware **C 3.01**.
- Fenestra from [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra), version
  `v0.1.0-2-g67ca45f` (commit [`67ca45f`](https://github.com/WonderLantern/Fenestra/commit/67ca45f4a6d49a095ddf7ddb1dccd5954a56c780)), target `zf-c301`.
- An exFAT memory card with the `FENESTRA` folder Fenestra uses.

## Install

1. Download `zf-battery.wlm` from the [Releases](../../releases) page (or build it, below).
2. Copy it to `FENESTRA/zf-battery.wlm` on the card.
   On macOS copy without extended attributes and remove AppleDouble files — Fenestra treats a
   `._zf-battery.wlm` file as a module and refuses to load modules if one is present:
   ```sh
   COPYFILE_DISABLE=1 cp -X zf-battery.wlm "/Volumes/<card>/FENESTRA/"
   find "/Volumes/<card>/FENESTRA" -name '._*' -delete
   ```
3. Start Fenestra on the camera as usual. Enter shooting Live View (LCD, EVF, or HDMI) and the battery
   number appears next to the battery icon within a second.

To disable it, toggle **Battery number** off in the Fenestra menu, rename the file to
`zf-battery.wlm.disabled`, or use Fenestra's module manager.

## Menu

Page **Battery display** in the Fenestra menu (menu text on the camera is in English, using only characters
supported by every Nikon Zf UI font including CJK):

- **Battery number**: `On` (default) or `Off`.
- **Live status**: current battery percentage, active widget and coordinates (or `Standby` / `Disabled`),
  plus `(saved)` or `(save err)` after a setting change.

The on/off choice is remembered across power-off in `FENESTRA/zfbtNNNN.sel` (`zf-battery on=1` / `on=0`,
newest file wins) and applied at start before any HUD allocation.

## How it works

`zf-battery` allocates `FxGuiPool` slot `1199` and dynamic HUD label slot `280` on `"original.ui"` via
`core.tasks`, reads `BatteryCheckService` (`0x0A03C96F44`, double-read equal in `0..100` once per second),
and anchors to whichever stock battery widget (`0x15..0x1A`) is active. A 26-instruction, 128-byte AArch64
stub at `0x4127C000` intercepts the GUI pre-render port (`0x0A0304EFE8`, stock `0x40330628`) so our digits
survive stock Plane-2 wipes synchronously while staying idle during steady-state AF/metering passes.

Full addresses, stub layout, and coexistence map: [docs/battery-display.md](docs/battery-display.md).

## NLoader app

The [Battery app for NLoader](nloader/README.md) reads the battery percentage on Zf C 3.01 from the application list.

## Build

Build with the Fenestra version above and an AArch64 GNU cross-toolchain (`aarch64-linux-gnu-gcc` + GNU `ld`):

```sh
# Optional: verify the 26-instruction stub, camera UI glyphs, and (with --eg) all C 3.01 pins
python3 tools/verify_pins.py --eg /path/to/zf-c301.eg.bin

# In the Fenestra checkout
mkdir -p modules/zf-battery && cp /path/to/zf-battery/src/* modules/zf-battery/
python3 host/build_sdk_module.py modules/zf-battery/module.c \
    --id zf-battery --target zf-c301 --optimize s --output-dir build/zf-battery
```

`--eg` takes a decrypted Zf C 3.01 EG payload that you extracted from your own firmware; no Nikon
firmware is included here.

### Host tests

Both host test suites run without a camera or emulator (and pass under ASan + UBSan with `-Werror`):

```sh
cc -std=c11 -O1 -g -fsanitize=address,undefined -Wall -Wextra -Werror -Wconversion -Wshadow \
    -I src -I tests -I /path/to/Fenestra/include \
    tests/test_battery_module.c /path/to/Fenestra/src/memory.c -o test_battery_module && ./test_battery_module

cc -std=c11 -O1 -g -fsanitize=address,undefined -Wall -Wextra -Werror -Wconversion -Wshadow \
    -I src -I tests -I /path/to/Fenestra/include \
    tests/test_sel_persistence.c /path/to/Fenestra/src/memory.c -o test_sel_persistence && ./test_sel_persistence
```

## Test status

| Check | Result |
|---|---|
| `tools/verify_pins.py --eg …`: 14 native function preimages, EVF/LCD/HDMI surfaces, EVF flag, 6 numeral fonts, alignment maps, icon table, 6 battery widgets, cave `0x4127C000`, 26-instruction stub, and CJK-safe UI strings | passed |
| `.wlm` package build & validation for `zf-c301` (`relocations = 0`, `entry_abi = 1`) | passed |
| Host fixture `tests/test_battery_module.c` (ASan/UBSan/`-Werror`, 19 scenarios): LCD / EVF (full & cropped) / HDMI, landscape & portrait, Video LCD above-centered, `M/A/S/P/AUTO` Plane-2 present, USB-PD, Movie REC & LV Zoom, menu/overlay/slab-reuse safety, low-battery blinking, connectivity blink zero-overdraw & orientation change, pre-render port install/reload/stop-first restore & retry, partial UI failure & transient RAM read fault injection | passed |
| Host fixture `tests/test_sel_persistence.c` (ASan/UBSan/`-Werror`, scenarios A–H): default boot, restore before first poll, multi-file newest-wins, save errors, no-card startup + hot-insert, STOP port restore | passed |
| Nikon Zf C 3.01 hardware & `zf-qemu` | core HUD (`LCD` / `EVF` / `HDMI`, Video above-icon, `M/A/S/P/AUTO`, REC, `0x4127C000` coexistence) verified; latest hardening fixes in `v0.1.0` host-tested only (not yet re-tested on real camera hardware) |

## Disclaimer

This is an unofficial, independent project. It is **not affiliated with, authorised, or endorsed
by Nikon Corporation** or by the Fenestra / WonderLantern authors. "Nikon" and "Zf" are trademarks
of their owners and are used only to describe compatibility.

This repository contains no Nikon firmware, no decrypted or modified firmware images, and no
Nikon code; it contains only original source code, the minimal instruction words and addresses
needed to verify the bound sites, and documentation. You must supply your own camera and firmware.

The software is provided **as is, without warranty of any kind**. Modifying camera firmware
behaviour can void your warranty, damage data, or make the camera malfunction. You are solely
responsible for any use. Do not use it on a camera you cannot afford to have fail.

## License

Original module code uses [AGPL-3.0-or-later](../../LICENSE). See the
[module notice](NOTICE.md) for documentation, artwork and Fenestra terms.
