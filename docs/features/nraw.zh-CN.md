<p align="right"><a href="nraw.md">English</a> | <b>简体中文</b></p>

# N-RAW 6K 与 4K

- **库功能：** `11-nraw` "N-RAW 6K and 4K"、`12-open-gate`
  "Open gate rows, preview, playback and badges"
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX4-r1`），
  参考 EG SHA-256 `90377ec0…206`
- **状态：** 已在固件中实现（lane 1–2）。静态验证通过；
  真机录制仍待验证。完整 Open Gate/DX 行表见
  [opengate-dx.md](opengate-dx.md)。

<p align="center"><img src="../images/nraw-opengate-frame-size.png" width="460" alt="N-RAW Open Gate 画幅菜单"></p>

## 03.01.01 / 03.01.00 模式

- **6K Open Gate（3:2）：** `B-HWFIX3-r1` 恢复 jt5 modes 10/12、
  OGKIND 保持、原厂 6K 16:9 锁存守卫、TENC Slot-6 高 `0xFC8`。
  有效 `6048x4032`，编码 `6060x4040`。
- **6K 16:9：** 有效 `6048x3402`，编码 `6060x3410`。
- **4K Open Gate（3:2）：** 有效 `4032x2688`，编码 `4040x2692`。
- **4.0K FX 16:9：** 有效 `4032x2268`，编码 `4040x2276`。
- **4.0K DX 16:9：** 有效 `3984x2240`，编码 `3996x2248`
  （原厂边距 `{6,4,6,4}` — 已验证，非 `{8,8,8,8}`）。
- 上述 6K 与 4K 行速率均为 30p/25p/24p。DX 3984x2240
  60/50p 标签（tid `0x6153/0x6154`）以 desc 3017/3018
  存在；见 opengate-dx.md。

## DX Open Gate（DX32）— 新增行

- DX32 模式行在 86 行 `MODE_TAB`（`0x40954000`）中
  （N-RAW tid `0x615A..0x615C`，标签 `[DX 3:2] 3984x2656`）。
- DX32 后端：size `0xA0F000` × 59 ring、TENC Slot-7 高 2664、
  TDEC 接受 `(3996,2664)`、scaler 2656、PBKIND/PBCLASS。
- 画幅解锁与 kind-9 carrier 锁存经 jt5 于 `0x40928024`
  （无原厂 carrier writer — 扫描已证）。`B-HWFIX3-r1` 保留
  AF 族 `w0`，并修复 `0x06000E65` SNOR 视频启动死锁
  （原厂模式下清除）。

## 录制注意事项

- **DX32 hw196 窗口未验证**（表驱动消费者未定位）。
  DX Open Gate 录制几何为本页主要硬件风险；勿以菜单行
  作为拍摄证明。
- FHD Open Gate 行已**移除**（无有界 Type-14 后端）。
- 画质档位（High/Fine/Normal/Basic）经原生 Video quality
  行选择；模块时代 2.5/3.0 bpp clamp 注记为历史模块
  文档，此处不重申。
- 交叉链接：[opengate-dx.md](opengate-dx.md) 为规范行表；
  本页不重复其内容。
