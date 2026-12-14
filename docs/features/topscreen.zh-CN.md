<p align="right"><a href="topscreen.md">English</a> | <b>简体中文</b></p>

# `zf-topscreen` — 顶屏（卡模块）

> **非固件。** `zf-topscreen` 是 Fenestra `.wlm` **卡模块**。
> 它未烘入 03.01.01 / 03.01.00（`B-HWFIX5-r1`）固件包，在
> `tools/firmware/library/`（00–32）中无功能 id。
> 它不来自固件菜单项；经 Fenestra 从卡加载。

- **模块文件：** `FENESTRA/zf-topscreen.wlm`（`id = zf-topscreen`）
- **源码：** 本仓 `modules/zf-topscreen/`
- **DRAM cave：** `0x4127E000..0x4127EFFF`（`4 KiB`）
- **持久化：** `/FENESTRA/zftb.sel`
- **状态：** 模块谱系内已在 Nikon Zf C 3.01 真机验证
  （照片与影片模式、断电保持）。当前固件镜像上的读取
  仍待硬件验证。

## 模式（模块菜单 `Top display`）

取代 Zf 双位顶屏段码显示（通常为光圈），不改变后屏
LCD、EVF 或 HDMI：

| 模式 | 顶屏显示 | 示例 |
|---|---|---|
| `Battery %`（默认） | 电量百分比（`FL` = 100%） | `84`、`FL` |
| `Burst speed` | 当前释放模式 fps；自拍定时闪烁 | `7.8`、`14`、`30` |
| `Shots left (K)` | 剩余张数（千）；半按时缓冲数 | `1.2`、`12`、`43` |
| `Aperture (stock)` | 原厂光圈读数 | `5.6` |

<p align="center"><img src="../images/zf-top-display-84.webp" width="320" alt="使用 zf-topscreen 的 Nikon Zf 顶屏显示 84"></p>

## 与固件的交互注记

- 后屏 LCD/EVF/HDMI 电量百分比在 03.01.01 / 03.01.00 中为固件原生
  （见 [battery.md](battery.md)）；本模块仅驱动顶屏段码。
- 连拍速度读取：固件 C15/C30 载体 byte 为 0/1/2
  （C15：15/20/25 fps，C30：30/25/20 fps）。任何
  byte==1-only（20/25 fps）读数解码均已过期；依赖模块
  读数前先对照 [burst.md](burst.md)。
