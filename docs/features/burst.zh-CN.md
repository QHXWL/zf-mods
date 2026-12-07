<p align="right"><a href="burst.md">English</a> | <b>简体中文</b></p>

# `zf-burst` — 14–16 fps H+ RAW 与 C15/C20/C25/C30 RAW 预拍摄

- **模块文件：** `FENESTRA/zf-burst.wlm`（`id = zf-burst`）
- **DRAM 空洞：** `0x41267000..0x4126BFFF`（`20 KiB`）+ `0x41274000..0x41276FFF`（`12 KiB`）
- **持久化：** `/FENESTRA/zfbs.sel`
- **测试状态：** 🟢 **已在 Nikon Zf C 3.01 真机验证**。

---

## 功能概览

| 释放模式 | 原厂 Nikon Zf | 启用 `zf-burst` 后 |
|---|---|---|
| **C15 / C30**（开启 *C15 + C30 mod*） | 15 / 30 fps，**仅限 JPEG / HEIF**，`d3` 仅 `0.3 / 0.5 / 1.0 s` | **15 / 20 / 25 / 30 fps**（自定义 `C20`/`C25` 图标）、**`.NEF` RAW / RAW + Fine★ JPEG / JPEG**、**0.1–1.0 s** 预拍摄（或关闭）、FX + DX、全部 4 种双卡模式、最高 **225 张** RAW 缓存 |
| **H+**（机械 / 电子前帘） | 11 fps，14-bit NEF | **14 fps**（或通过 *H+ speed* 选 **15 / 16 fps**），12-bit NEF |
| **S、CL、CH、自拍** | 原厂，14-bit NEF | **保持原厂不变**，14-bit NEF |

- **自定义帧率与图标：** 可将 C15 映射为 `15 / 20 / 25 fps`，C30 映射为 `30 / 25 / 20 fps`，在实时取景、EVF、`i` 菜单和拨盘中显示 `C20`/`C25` 图标。
- **精细预拍摄控制：** 支持关闭预拍摄（`Off 0 s`）直接全按高速 RAW 连拍，或按 `0.1 s` 步进设置 `0.1–1.0 s`，并自动按帧率缩放释放后张数上限。
