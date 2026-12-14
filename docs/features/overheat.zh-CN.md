<p align="right"><a href="overheat.md">English</a> | <b>简体中文</b></p>

# `zf-overheat` — 统一 80 °C 热限（卡模块）

> **非固件。** `zf-overheat` 是 Fenestra `.wlm` **卡模块**。
> 它未烘入 03.01.01 / 03.01.00（`B-HWFIX5-r1`）固件包，在
> `tools/firmware/library/`（00–32）中无功能 id。
> 它不来自固件菜单项；经 Fenestra 从卡加载。

- **模块文件：** `FENESTRA/zf-overheat.wlm`（`id = zf-overheat`）
- **源码：** 本仓 `modules/zf-overheat/`
- **DRAM cave：** 无（`0 B` — 仅修补 live DRAM 热阈值表）
- **持久化：** `/FENESTRA/zfoh.sel`
- **状态：** 模拟器验证与主机测试通过（真机测试待完成）。
  此为模块谱系结果，非 03.01.01 / 03.01.00 证据。

## 模式（模块菜单 `Overheat 80C`）

从不禁用热保护：保留 Nikon 机身过热警告图标
（`SZ >= 64.69 °C`）、30 秒倒计时、自动关机与
**70 °C EN-EL15c 锂电电池守卫** 100% 激活。

| 模式 | Nikon Setup = `Standard` | Nikon Setup = `High` |
|---|---|---|
| `Off (Stock)` | 出厂（`SZ 68 °C`、`MAIN 84.4 °C`、`WiFi 73.5 °C`） | 出厂（`SZ 73 °C`、`MAIN 84.4 °C`、`WiFi 73.5 °C`） |
| `High: 80C Limit`（默认） | 出厂（`SZ 68 °C`） | **80 °C 上限**（`SZ 80.0 °C`、`MAIN 79.8 °C`、`WiFi 79.8 °C`） |
| `All: 80C Limit` | **80 °C 上限**（`SZ 80.0 °C`、`MAIN 79.8 °C`、`WiFi 79.8 °C`） | **80 °C 上限**（`SZ 80.0 °C`、`MAIN 79.8 °C`、`WiFi 79.8 °C`） |

## 范围

- 与 03.01.01 / 03.01.00 固件包分离：该固件热阈值保持原厂，
  除非卡模块在运行时更改。
- 提高热上限改变关机行为。上表为模块文档行为，
  非对任何特定卡、气候或录制模式的安全主张。
