<p align="right"><a href="prores.md">English</a> | <b>简体中文</b></p>

# ProRes 档位与 RAW 停止

- **库功能：** `13-prores` "ProRes grades and RAW stop"、
  `10-video-core` "Open gate and ProRes video core"、
  `14-video-quality` "Video quality and H.265 bitrate"
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX4-r1`），
  参考 EG SHA-256 `90377ec0…206`
- **状态：** 已在固件中实现（lane 1–2）。静态验证通过；
  真机录制仍待验证。Open Gate/DX 行见
  [opengate-dx.md](opengate-dx.md)。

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

## 注意事项

- 4K Open Gate 录制依赖 lane 1 的 H.265/ProRes 后端 hook
  （frame_size、hv_reg/hv_bld、pool `0x4F`、PAIR kind 8、
  Type `0x11`、ISP `0x40E41EA4`）。完整 plan.aux/plan.meta/
  ISP-pipe kind-8 克隆已跳过，故录制启动部分仍依赖原厂
  plan 几何 — **硬件风险**。
- **FHD Open Gate 行已在 03.01.01 / 03.01.00 中移除**（见 opengate-dx.md）。
- 本页不对 `modules/` 下独立 `zf-prores.wlm` 模块作固件
  菜单主张：那是独立的卡模块谱系。
