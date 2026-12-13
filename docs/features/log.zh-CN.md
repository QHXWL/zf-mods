<p align="right"><a href="log.md">English</a> | <b>简体中文</b></p>

# Log 曲线与高感光度降噪

- **库功能：** `15-log` "Log3G10 and S-Log3"、`23-log-nr`
  "High ISO NR in Log"
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX4-r1`），
  参考 EG SHA-256 `90377ec0…206`
- **状态：** 已在固件中实现（lane 6）。静态验证通过。
  色彩渲染仍待硬件验证。

<p align="center"><img src="../images/log3g10-tone-mode.png" width="460" alt="Log3G10 色调模式行"></p>

## Log 图标与标签

- ZR Log3G10 PNG 原样复制到 icon `0x7358`（108×36）。
- 生成 S-Log3 `0x7359` 与 N-Log `0x735A` 字标
  （108×36、ct0，3× 渲染加 box-blur AA）。
- 上限提升 `cmp #0x57→#0x66`（`0x40980008/88`）；HUD 交换
  hook 于 `0x40752F6C`；builder subbadge mode=1（四处）；
  `NCTG` 拼写修复。
- 文件类型命名跟随每段片段曲线（Log3G10 / S-Log3 / N-Log）；
  播放标签 hook 于 `0x4065AB58`（PB_INFO 门控标签移植）。

## Log 高 ISO NR（G12）— 已实现，静态验证

- 菜单行提供 **Off / Low / Normal / High**（hook
  `0x40EED7D0` `cmp #2→#3`，加 NR/TDNR/header-copy hook）。
- lane 6 于构建时派生表：83 张去重表，131,632 B，
  cave 总计 138,168 B 于 `0x4296C000`
  （TDNR `f0306384…`、FIXED `228471ef…`、EXT `9778b6d6…`）。
- 派生以 ZR Log ≠ ZR SDR 处替换 Zf 原厂列，
  精确复现 G12 dossier 布局。未经硬件测试。
- Z6III 的 `0x2830` 黑电平 SPI 寄存器（`24-black-level`）未适配到本版本，
  因其位于 Zf IMX410 的 `< 0x0A00` SPI 寄存器空间之外。
