<p align="right"><a href="log.md">English</a> | <b>简体中文</b></p>

# Log 曲线、高 ISO NR 与黑电平

- **库功能：** `15-log` "Log3G10 and S-Log3"、`23-log-nr`
  "High ISO NR in Log"、`24-black-level`
  "Stills black level flicker fix"
- **固件：** 03.01.06（B-HWFIX2-r1），候选 SHA-256 `69aa2e71…c16`
- **状态：** 已在固件中实现（lane 6）。静态验证通过。
  色彩渲染与黑电平寄存器仍待硬件验证。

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

## 黑电平（G13）

- SPI 包：PKT 头于 `0x409C1000`（`0x08302881` FAST /
  `0x01302881` SLOW），七个 hook（含 DISPATCH(4)-last 序）。
- 菜单：PT[0x633] "Stills black level"（tid `0x61A3/0x61A4`，
  item `0x5B33/34`，DSID `0x06001E39`），加 CSM-d 行
  `0x32C2` 就地修补。
- **未验证注记：** IMX410 寄存器 `0x2830` 位于 12 位 SPI
  地址空间（`&0xFFF = 0x0830` 别名待查）。头字独立放置，
  若硬件显示不同可一字替换。
