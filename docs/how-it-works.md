<p align="right"><b>English</b> | <a href="how-it-works.zh-CN.md">简体中文</a></p>

# How the patch behaves

This page describes how the v0.3.0 integrated build is designed to behave on a Nikon Zf running C 3.01. v0.3.0 has been checked through static analysis, host A64/Unicorn suites and stock-trace replay; QEMU emulator evidence and screenshots in this repository belong to the earlier v0.2.0 lineage unless a page says otherwise. **v0.3.0 has not been admitted, installed, QEMU-booted or shot on a physical Nikon Zf yet.** See [Known limits](known-limits.md) for what is untested or has quirks.

## One integrated build

There is one integrated build, and it includes all 22 feature groups listed in the [README](../README.md#features). You do not pick individual features when building the update, because several features share Nikon's menu tables, persistence slots, video pipelines and runtime hooks.

Unlike card-loaded plugins or arm-file gates, the integrated features live directly inside the camera's main firmware image (EG). Once installed, they appear in Nikon's own Photo, Video and Setup menus with no extra file required on the memory card.

## Menus, My Menu and settings

The new controls use Nikon's native menu layouts and save through Nikon's own settings store:

- **Power-off saving.** The 11 new custom settings (plus the dependent RAW bit-depth key) live inside Nikon's native Store B settings store, which Nikon flushes to non-volatile memory during a normal power-off. Cutting power or pulling the battery before a normal shutdown can discard recent changes.
- **Reset all settings.** Running **Reset all settings** resets the custom settings back to their defaults alongside Nikon's stock reset list (26 entries total: 14 stock, 11 custom and the RAW bit-depth key). Display toggles such as **Battery percentage** and **Focal length display** default to **On**; **Auto DX crop** defaults to **On**; **Retain full RAW image when cropped** defaults to **Off**; **Log** defaults to **N-Log** for every format; **Anamorphic desqueeze** defaults to **Off**; **H+ fps** defaults to **Standard (14-bit)**; **C15/C30 speeds** defaults to **15/30 fps**; **Shutter sound source** defaults to **Default**.
- **Save/load menu settings (NCSET).** Nikon's card-based settings export does **not** include the custom settings. They are not saved to or restored from an `NCSET` file.
- **My Menu.** Most top-level added rows—such as **Anamorphic desqueeze**, **Focal length display** and added Photo menu items—can be added to My Menu. Internal sub-toggles such as the **Battery percentage** switch inside **Battery info** are not individually addable (add **Battery info** itself instead).
- **Languages.** All 29 camera UI languages are unlocked in **Setup → Language**. Custom menu labels provide English, Simplified Chinese and Traditional Chinese (plus Japanese/Korean safe fallbacks on select rows and 29-language Recall Shooting Functions donor labels); all other languages fall back to glyph-checked English.

## Two version targets (`03.01.01` and `03.01.00`)

Nikon's update menu only offers a firmware file whose version differs from the version already installed on the camera. The platform patch (`00-platform`) changes the version check to accept **any version that is not equal** to the installed one:

- A stock Zf C 3.01 camera reports `03.01.00`, so `merge.py` builds **`03.01.01`** by default.
- If a camera is already running a `03.01.01` modified build, build **`03.01.00`** (`--version 03.01.00`) so the updater sees a different version.
- Both `03.01.01` and `03.01.00` contain the exact same features; they differ only in three version strings, the package header label and checksums.

## Going back to stock

By the same unequal-version rule, if a camera is running `03.01.01`, Nikon's unmodified official `Z_f_0301.bin` (`03.01.00`) has a different version and is designed to be accepted through Nikon's normal **Firmware version** menu. If a camera is running a modified `03.01.00` build, you would first alternate to `03.01.01` before installing stock `03.01.00`.

Update admission, installation and returning to stock have **not** been tested on a physical Zf with v0.3.0.

## Fenestra runtime and standalone card modules

The integrated firmware includes the **Fenestra `link81`** runtime (`Setup menu → Fenestra` and `WonderLantern`), so compatible standalone `.wlm` modules can still be loaded from a memory card.

<img src="images/v020-setup-menu.png" width="520" alt="Setup menu showing Fenestra and WonderLantern above Format memory card and Language">

<sub>Emulator screenshot (<code>03.01.01</code>): the Setup menu with Fenestra and WonderLantern at the top.</sub>

- **Compatible separate modules** (maintained as standalone sources under `modules/`): [Top LCD display](features/topscreen.md) (`zf-topscreen`), [Focus spoof](features/focus-spoof.md) (`zf-focus-spoof`) and [Thermal control](features/overheat.md) (`zf-overheat`).
- **Do not load superseded modules.** Older standalone card modules for battery percentage, burst, crop, N-RAW, ProRes, ProRes RAW, Log or anamorphic desqueeze (`zf-battery`, `zf-burst`, `zf-crop`, `zf-nraw`, `zf-prores`, `zf-prores-raw`, `zf-log`, `zf-anamorphic`) are replaced by the integrated firmware. Loading them alongside v0.3.0 will conflict with the built-in hooks.

## Other modified firmware

The build replaces the camera's main application firmware (EG) inside Nikon's update container while leaving the other four components untouched. It cannot be merged on top of another modified firmware file; `merge.py` accepts only Nikon's unmodified C 3.01 update.
