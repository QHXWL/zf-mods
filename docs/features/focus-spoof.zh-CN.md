<p align="right"><a href="focus-spoof.md">English</a> | <b>简体中文</b></p>

# `zf-focus-spoof` — 照片实时取景 60 Hz 空闲锁定与 AF 遥测

- **模块文件：** `FENESTRA/zf-focus-spoof.wlm`（`id = zf-focus-spoof`）
- **DRAM 空洞：** 无（`0 B` — 仅修补 `0x40EEF7D0` 与 `0x40EEE570` 两处单条指令 `mov w8, #6 -> mov w8, #4`）
- **持久化：** `/FENESTRA/zffs.sel`
- **测试状态：** 🟡 模拟器与主机测试通过（真机实测尚待完成）。

---

## 功能特点

将照片实时取景一阶段无操作待机锁定在 **59.94 Hz（`gear 4`）** 而非原厂 **29.97 Hz（`gear 2`）** 降频档位，消除半按快门（`S1` / `AF-ON`）时的 30->60 Hz 拉升延迟；同时 100% 保留二阶段深度节能（`15 Hz`）、自动待机休眠与原厂 `CL`/`CH` 连拍黑屏节拍（`0x40EEF84C` 不动）。

| 选项（`Focus Spoof` 菜单） | 一阶段照片实时取景空闲 | 二阶段深度节能 | `CL`/`CH` 连拍中 |
|---|---|---|---|
| `Off (30Hz Idle)` *（默认）* | 原厂 **29.97 Hz**（`gear 2`） | 原厂 **15 Hz** | 原厂 |
| `On (60Hz Idle)` | 全拍照模式锁定 **59.94 Hz**（`gear 4`） | 原厂 **15 Hz** | 原厂（`0x40EEF84C` 不动） |

并在插件页实时显示已安装镜头类型（`Native Z` / `Z PZ` / `FTZ F-AF` / `Manual` / `No Lens`）、`CAfGearChange` 档位（`G2`/`G4`/`G5`）、实时取景节能阶段（`Act`/`Idle`/`Eco`）及 `LENSPOSI` 串口/DMA 状态。
