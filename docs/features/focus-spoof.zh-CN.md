<p align="right"><a href="focus-spoof.md">English</a> | <b>简体中文</b></p>

# `zf-focus-spoof` — 照片 LV 60 Hz 空闲锁定（卡模块）

> **非固件。** `zf-focus-spoof` 是 Fenestra `.wlm` **卡模块**。
> 它未烘入 03.01.01 / 03.01.00（`B-HWFIX4-r1`）固件包，在
> `tools/firmware/library/`（00–32）中无功能 id。
> 它不来自固件菜单项；经 Fenestra 从卡加载。

- **模块文件：** `FENESTRA/zf-focus-spoof.wlm`（`id = zf-focus-spoof`）
- **源码：** 本仓 `modules/zf-focus-spoof/`
- **DRAM cave：** 无（`0 B` — 仅修补两条单指令
  `mov w8, #6 -> mov w8, #4`，于 `0x40EEF7D0` 与 `0x40EEE570`）
- **持久化：** `/FENESTRA/zffs.sel`
- **状态：** 模拟器验证与主机测试通过（真机测试待完成）。
  此为模块谱系结果，非 03.01.01 / 03.01.00 证据。

## 功能（模块行为）

将 Stage-1 无操作照片实时取景待机锁定为 **59.94 Hz
（`gear 4`）**，代替 Nikon 原厂 **29.97 Hz（`gear 2`）**
空闲节流，消除半按（`S1` / `AF-ON`）时 30→60 Hz
爬升延迟，同时保留 Stage-2 Deep Eco（`15 Hz`）、
Standby Timer 休眠与原厂 `CL`/`CH` 连拍黑场节奏
（`0x40EEF84C` 未动）。

| 选项（`Focus Spoof` 菜单） | Stage-1 照片 LV 空闲 | Stage-2 Deep Eco | 活动 `CL`/`CH` 连拍 |
|---|---|---|---|
| `Off (30Hz Idle)`（默认） | 原厂 **29.97 Hz**（`gear 2`） | 原厂 **15 Hz** | 原厂 |
| `On (60Hz Idle)` | 全部照片模式锁定 **59.94 Hz**（`gear 4`） | 原厂 **15 Hz** | 原厂（`0x40EEF84C` 未动） |

同时显示已装镜头类别（`Native Z`、`Z PZ`、`FTZ F-AF`、
`Manual`、`No Lens`）、`CAfGearChange` gear（`G2`/`G4`/`G5`）、
LV 省电阶段（`Act`/`Idle`/`Eco`）与 `LENSPOSI` UART/DMA
状态（`LP:On`/`LP:Off`）。

## 范围

- 与 03.01.01 / 03.01.00 固件包分离。加载本模块不构成固件菜单
  存在性，反之亦然。
- 本页不对烘入 03.01.01 / 03.01.00 固件的照片 LV 空闲行为作主张。
