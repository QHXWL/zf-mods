<p align="right"><a href="prores.md">English</a> | <b>简体中文</b></p>

# ProRes 档位与 RAW 停止

- **库功能：** `13-prores` "ProRes grades and RAW stop"、
  `10-video-core` "Open gate and ProRes video core"、
  `14-video-quality` "Video quality and H.265 bitrate"
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX5-r1`），
  参考 EG SHA-256 `e8479c3f…71e`
- **状态：** 已在固件中实现（lane 1–2）。静态与 QEMU 验证通过
  （菜单、`P★/P` 与 `O★/OG` 角标、`i`-Menu）；真机录制仍待验证。
  Open Gate/DX 行见 [opengate-dx.md](opengate-dx.md)。

## 03.01.01 / 03.01.00 内容

- ProRes 422（10-bit MOV）解锁，原生 Video file type 行
  （`ft=4`，行 `0x3034`）、画幅/速率、`i`-Menu `0xAC`、
  DISP 与 PTP `0xD0A0` 呈现。
- UHD `3840x2160`：60p/50p（DX）、30p/25p/24p（FX/DX）。
  FHD `1920x1080`：120p/100p（FX）、60p/50p（FX/DX）。
- 色调模式：SDR（`0x2F76`）与 Log（`0x2F77`，由固件 Log
  lane 升级为 Log3G10/S-Log3/N-Log 命名 — 见
  [log.md](log.md)）。
- 档位 HQ / 422 / LT / Proxy 经**原生 Video quality 行**
  选择。模块时代 Fenestra 插件菜单档位选择器与
  anchor-hold 锁存描述为历史 `.wlm` 文档，非 03.01.01 / 03.01.00
  固件路径。
- Open Gate 行（3840×2560、`[3:2]` 标签 tid `0x6140/0x6148`）
  规范见 [opengate-dx.md](opengate-dx.md)；本页不重复行表。
- **`ft=4` FX 3:2 扩展 `9 -> 12` 个模式**（`ft=2/3` H.265 为 `12 -> 15`）：
  迁移表格、克隆磁贴、加宽 banner/badge/greyout/DISP/strip 表，`ft=4`
  `QMAP` 移至 `0x40958800`。
- `P★/P` 与 `O★/OG` 角标随视频实时取景 HUD 与 `i`-Menu 的 Open Gate
  状态切换；原厂模式保持 `P★/P`。

## 注意事项

- 4K Open Gate 录制依赖 lane 1 的 Open Gate 管线（`kind 8`、`plan.aux/meta`、
  `geom.scaler/isp_in/d980/active`、`prores.ring`、`og_icls`、
  `frame_size`、`hv_reg/hv_bld`、pool `0x4F`、Type `0x11`、ISP `0x40E41EA4`）。
  记录启动的 sensor 几何与编码器实际行为仍属 **硬件风险**。
- **FHD Open Gate 行已在 03.01.01 / 03.01.00 中移除**（见 opengate-dx.md）。
- 本页不对 `modules/` 下独立 `zf-prores.wlm` 模块作固件
  菜单主张：那是独立的卡模块谱系。
