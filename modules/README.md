# `modules/` — Optional Compatible SD Card `.wlm` Modules

[English README](../README.md) · [简体中文](../README.zh-CN.md) · [Install & prerequisites](../docs/install-and-flash.md#before-you-start)

<p align="center"><img src="../docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

This directory contains source code **only for the 2 optional standalone Fenestra `.wlm` card modules** that are **not** built into `zf-mods` (`C 3.01`) and can be loaded from `FENESTRA/` on an SD card via **Setup menu → Fenestra**:

| Directory | Module | What it does | Docs |
| --- | --- | --- | --- |
| `zf-topscreen/` | `zf-topscreen.wlm` | Shows battery %, burst speed or shots left (K) on the top monochrome LCD. The source code here also has RAW depth. The released file (v0.5.2) does not have it and can show a wrong speed in C15/C30 | **[Download](https://github.com/QHXWL/zf-topscreen/releases)** · [zf-topscreen/README.md](zf-topscreen/README.md) · [topscreen.md](../docs/features/topscreen.md) ([中文](../docs/features/topscreen.zh-CN.md)) |
| `zf-overheat/` | `zf-overheat.wlm` | Sets most heat limits to 80 °C. Three limits of the main board get lower, not higher, so a recording can also stop earlier *(use with caution)* | **[Download](https://github.com/QHXWL/zf-overheat/releases)** · [overheat.md](../docs/features/overheat.md) ([中文](../docs/features/overheat.zh-CN.md)) |

## Built-In Duplicates Removed

The older modules whose features are now built directly into `zf-mods` were removed from `modules/` to prevent duplicate-hook conflicts. Before running `zf-mods`, delete any legacy duplicates from `FENESTRA/` on your SD card:

`zf-afmodels.wlm`, `zf-battery.wlm`, `zf-anamorphic.wlm`, `zf-crop.wlm`, `zf-burst.wlm`, `zf-nraw.wlm`, `zf-prores.wlm`, `zf-prores-raw.wlm`, `zf-log.wlm`, `zf-focus-spoof.wlm`, `zf-shutter-shield.wlm`, `zf-shield.wlm`, and `zf-keyboard.wlm`.
