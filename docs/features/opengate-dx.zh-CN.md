<p align="right"><a href="opengate-dx.md">English</a> | <b>简体中文</b></p>

# Open Gate 与 DX Open Gate 行

- **库功能：** `12-open-gate` "Open gate rows, preview,
  playback and badges"、`10-video-core` "Open gate and
  ProRes video core"、`11-nraw` "N-RAW 6K and 4K"
- **固件：** 03.01.01 / 03.01.00 交替版（B-HWFIX3-r1），
  参考 EG SHA-256 `5a138b27…376`
- **状态：** 已在固件中实现（lane 1，232 patches）。
  静态验证通过。DX32 录制几何**未验证**（见下）。

## 各编码器模式

- **H.265 4K Open Gate：** 死机修复 — `frame_size 7→2`
  （×5 处）、对齐 `hv_reg`/`hv_bld` 查找、pool `0x4F`
  veneer（`w1=4, blk=0xBB5600`）、PAIR kind 8、J-MUX
  回退、Type `0x11`、ISP `0x40E41EA4` 接受 `0xA00`。
  完整 plan.aux/meta/ISP kind-8 克隆已跳过 — 录制启动
  仍带硬件风险。
- **ProRes RAW Open Gate：** `4032x2688`，七个
  `size_code=4` 后端 hook，ring 尺寸 `0x24F8AC00`。见 [prores-raw.md](prores-raw.md)。
- **N-RAW 6K：** jt5 modes 10/12 恢复（原 11/13 修复）、OGKIND
  保持、原厂 6K 16:9 锁存守卫、TENC Slot-6 高 `0xFC8`。见 [nraw.md](nraw.md)。
- **DX32 行（86 行 `MODE_TAB` @`0x40954000`，desc
  @`0x40955000`）：** tid `0x6150..0x6152`
  `[DX 3:2] 3984x2656; 30/25/24p`（ProRes RAW）、
  `0x615A..0x615C`（N-RAW DX32）；`0x6153/0x6154`
  `[DX] 3984x2240; 60/50p`。kind-9 锁存于 jt5 `0x40928024`
  （保留 AF 族 `w0`；修复 `0x06000E65` SNOR 视频启动死锁并在原厂模式下清除）。
- **N-RAW DX 60/50p：** 即上述 `0x6153/0x6154` DX
  3984x2240 行；与 DX32（`0x6150` 段）不同。

## 命名规则

- FX/DX Open Gate 行用 `[3:2] 3840x2560` 标签
  （tid `0x6140` / `0x6148`，base 中已正确）。
- DX Open Gate 行用 `[DX 3:2] 3984x2656`
  （`0x6150..0x6152`、`0x615A..0x615C`）。`[3:2]` 与
  `[DX 3:2]` 前缀即画幅区别；勿将单独 `[3:2]` 读作 DX。

## 限制

> **1:1 DX 3:2 60p 在 IMX410 上不可能**（52.82 fps
> 上限，2900 行读出 vs 59.94p 的 2556 行预算）。未尝试。
>
> **FHD Open Gate 已移除：** 行已删除（无有界 Type-14
> 后端）；tid `0x6155..0x6159` 保留但未绑定。
>
> **DX32 hw196 窗口未验证：** 表驱动消费者未定位；
> plan.aux/meta DX32 本体未克隆。DX Open Gate 录制
> 几何为主要硬件风险 — 菜单行不是证明。

## 图标 / 预览

- 五个 `.data` 图标表已重指（97 项）；ft5/ft7 图标
  修复；slots `0x735D..65`。3:2 AF 几何、EVF PB
  分配 `0x18D800` 与 pitch idx0 hook 同 lane 落地。
