<p align="right"><a href="log.md">English</a> | <b>简体中文</b></p>

# `zf-log` — RED Log3G10 / Sony S-Log3 与统一视图辅助

- **模块文件：** `FENESTRA/zf-log.wlm`（`id = zf-log`）
- **DRAM 空洞：** `0x412BE000..0x412C7FFF`（`40 KiB`，载荷 `21,008 B`，另共用 `ZfVidHub` `0x4128C000`）
- **持久化：** `/FENESTRA/zflg.sel`
- **测试状态：** 🟡 模拟器已验证（`zf-qemu`，7/7 项单元测试通过；色彩表源自 Zf C 3.01 标定；独立 `.wlm` 真机实测尚待完成）。

---

## 1. 标定 ISP 色彩管线与统一视图辅助

在运行时将相机的 N-Log 槽位替换为 **RED Log3G10 / REDWideGamutRGB** 或 **Sony S-Log3 / S-Gamut3.Cine**（可随时切回原厂 **N-Log / BT.2020**），并内置匹配的视图辅助与逐片回放：

- **标定 ISP 管线：**
  - `RGB_LUT1`（`0x0A029BFCC4`）：Log3G10（`CRC 0xC9009D75`，对齐 Zf 的 0.00045/knot 曝光锚点）与 S-Log3（`CRC 0x78D9D6D8`）。
  - `NLG_GAMMA`（`0x0A029C1100`）：配对的 12-bit 伴随曲线（`0x17DB5F31` / `0x9938C5AE`）。
  - `M1[2]`（`0x0A029BF722`）：IMX410 标定矩阵 — Log3G10 `(811, 399, -186, -7, 1168, -137, 48, 165, 811)`（精确行和 `1024`），S-Log3 `(1000, 202, -179, 3, 1159, -138, 29, -110, 1106)`。
  - `M2[1]`（`0x0A029C436E`）Q9 全范围 BT.709 与 `CPXS`（`0x0A029C7BE0`，`CRC 0xA649B8AC`）。
- **统一视图辅助与逐片回放：**
  - Log3G10 在 LCD 与 EVF 槽位均采用 Nikon ZR 模式 3 视图辅助矩阵 `(1637, -486, -127, -109, 1455, -322, -73, -404, 1501)` + Curve-B（`0xDD782D9D`）；S-Log3 采用 Zf OLED 标定矩阵与曲线。
  - 逐片回放解析器（`0x0A02979328` `4->2` + `0x406CF074` `1/4->2`）根据 `PictureControlData` 名称（`"S-LOG3"`、`"LOG3G10"`、`"RWGLOG3G10"` 或 `"N-LOG"`）自动识别素材，同卡混拍也能逐片匹配对应 LUT。

---

## 2. 跨编码兼容性与安全保护

| 编码格式 | 色调模式行 | 录制像素 | `NCTG`（`0x26 / 0x27 / 0x31`） | QuickTime `udta/meta` |
|---|---|---|---|---|
| **H.265 10-bit**（内置） | `0x2F7A` | 10-bit Log3G10 / S-Log3 | Log3G10：`4 / 3 / 3`；S-Log3：`1 / 1 / 1` | `0x40D0C0AC`（S-Log3 写入 `com.sony.s-log3-cine`） |
| **ProRes 422**（`zf-prores`） | `0x2F77` | 10-bit Log3G10 / S-Log3 | 同上（`0x25 == 10`） | `0x40D1C8F4`（S-Log3 写入 `com.sony.s-log3-cine`） |
| **ProRes RAW**（`zf-prores-raw`） | `0x3004` | 12-bit RAW + 8-bit Log MP4 代理 | 12-bit RAW（`[b+0xAC]==12`）：**`0x26=2`**；代理：`4` / `1` | RAW 与色调无关 |
| **N-RAW**（`zf-nraw`） | `0x3002` | 12-bit RAW + 8-bit Log MP4 代理 | 12-bit RAW（`[b+0xAC]==12`）：**`0x26=2`**；代理：`4` / `1` | 无 |

- **UI 与图标：** 在屏幕 `0x10D` 上同步重命名全部 4 个色调模式行（`0x2F77`、`0x2F7A`、`0x3004`、`0x3002`），并通过 `B` 链化的 `0x40338A1C`/`0x40338AEC` 显示 `[S-Log3]`/`[Log3G10]` HUD 图标（`0x7015..0x7018`）。
- **内置 Log 固件保护：** 启动时校验 `*(u32*)0x43E9E2CC == 2`，若检测到闪存已内置 Log3G10 替换，则自动禁用（`Blocked (baked Log EG)`）。
