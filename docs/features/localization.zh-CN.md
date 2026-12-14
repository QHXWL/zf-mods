<p align="right"><a href="localization.md">English</a> | <b>简体中文</b></p>

# 本地化 dispatcher（mod 文本）

- **库功能：** `28-localization` — "Trilingual + 29-language
  mod texts"（`tools/firmware/library/`）。与原厂
  `01-language` "All menu languages" 不同。
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX5-r1`），
  参考 EG SHA-256 `e8479c3f…71e`
- **状态：** 已在固件中实现（lane 7，202 tids，399 个唯一字符串）。
  静态验证通过；代码内字形验证。全部语言完整菜单巡览未完成
  （仅静态追踪）。

## Dispatcher

- `0x40338EE8 → b 0x409F9000`：cave `0x409F9000` 中
  无帧 leaf 二分搜索 dispatcher，字符串于 `0x43E32400`。
- 模式：
  - **mode 0** — 固定/自定义模式标签 tid（含 `0x6150..0x615E`
    视频模式标签与多态 `Video quality` `0x600F..0x6014`）。
  - **mode 1** — 4 槽三语 + JA-KO tid：EN / zh-CN（blob2）/
    zh-TW（blob0）/ JA-KO（含实时 `Pixel shift merge` 状态
    `0x6104` 与 `P-FOCAL` 字符串 `0x60C1`/`0x60C2`）。
  - **mode 2** — **29 语言 Z8 donor 字符串**（出处：Z8
    `eg2070_031200.bi`）。CK 池应用 `例如→比如`。
  - **mode 3** — 原厂别名（别名前以 DB 校验原厂 tid EN 文本）。
  - **mode 4** — 尾跳至保留的 base handler。
- **`B-HWFIX3-r1` 更新：** 新增多态 `Video quality`
  （`0x600F..0x6014`）、实时 `Pixel shift merge` 状态
  （`0x6104`）与 `P-FOCAL` 三语字符串（`0x60C1`/`0x60C2`）；
  移除 `20-dual-slot` 与 `24-black-level` 字符串
  （`202` tids、`399` 个唯一字符串）。
- **对照 `localization.db` 代码内字形验证 100%（0 dropped slots）**；
  zh/mode2 slot 失败时回落，而非渲染缺失字形。
- **原厂字体未动。** 修复 `0x401E9A8C → b 0x401DE7D0`；
  ft2/3 标题 `0x600F→0x6185` 经 stub。

## 保留 tids

- `0x6150–0x615E` 为视频模式保留（DX32/FHD 标签段）。
  `0x6155–0x6159`（FHD Open Gate）在 03.01.01 / 03.01.00 中
  **故意未绑定**，因 lane 1 已移除 FHD 行。
- `0x615D/0x615E` spares 为模式补全；lane 1 不将其
  用作新行（模式已存在于 rows 65–67）。

## 注记

- CK 文本用 `比如` 替代 Z8 donor 的 `例如`
  （lane 7 应用 CK `例如→比如`）。此为 donor 文本
  修正，非其他语言池的翻译政策变更。
