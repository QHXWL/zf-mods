<p align="right"><a href="opengate-dx.md">English</a> | <b>简体中文</b></p>

# Open Gate 与 DX Open Gate 行

- **库功能：** `12-open-gate` "Open gate rows, preview,
  playback and badges"、`10-video-core` "Open gate and
  ProRes video core"、`11-nraw` "N-RAW 6K and 4K"
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX4-r1`），
  参考 EG SHA-256 `90377ec0…206`
- **状态：** 已在固件中实现（`lane 1`，299 处 patch）。
  静态与 QEMU 验证通过（覆盖菜单、`i`-Menu 与视频实时取景 HUD）。
  DX32 录制几何仍待真机验证（见下）。

## 各编码器模式

- **H.265 与 ProRes 422 4K Open Gate（`[3:2] 3840x2560`）：** 支持通过 `选择图像区域`
  在 FX 与 DX 间切换；包含 `frame_size 7→2`（×5 处）、`hv_reg`/`hv_bld` 对齐、
  pool `0x4F` veneer、PAIR kind 8、Type `0x11`、ISP `0x40E41EA4` `0xA00` 等修复。
- **ProRes RAW Open Gate（`4032x2688`）：** 全部 7 处 `size_code=4` 后端 hook，
  ring 尺寸 `0x24F8AC00`。见 [prores-raw.zh-CN.md](prores-raw.zh-CN.md)。
- **N-RAW 6K（`6048x4032`）：** jt5 modes `10/12`、`OGKIND` 保持、原厂 6K 16:9 守卫、
  TENC Slot-6 高 `0xFC8`。见 [nraw.zh-CN.md](nraw.zh-CN.md)。
- **DX 3:2 Open Gate（`[DX 3:2] 3984x2656; 30/25/24p`）：** 86 行 `MODE_TAB`
  @`0x40954000`，含 ProRes RAW（`0x6150..0x6152`，`MODE_TAB[80..82]`）与 N-RAW
  （`0x615A..0x615C`，`MODE_TAB[83..85]`），以及 `0x6153/0x6154` N-RAW
  `[DX] 3984x2240; 60/50p`。

## DX 3:2 全路径自定义 `OG`（`O`）与 `O★`（`Ostar`）角标 + `[DX]` 画幅角标

- 全部 15 个 `DX 3:2` 自定义图标（`0x735D..0x736B`，`64×32` + `72×36`，`wbits=11`）
  以及全部 4 处显示界面（`PT[0x10E]` 画面尺寸/帧频列表、`PT[0x100]` 摘要、`i`-Menu
  `64×32` 磁贴、LCD 与 EVF 视频实时取景 `68×36` HUD）均统一显示自定义 Open Gate
  **`O★`** 与 **`OG`** 角标（不再显示原厂 `2160p` 或 `P★`/`P`）。
- `lane1_commit_dx32`（`0x409F40E4`）在菜单确认时立即锁存 `0x06000E65`（`kind = 9`），
  `lane1_233e_dx32`（`0x406A9530`）将 `DX 3:2` RAW（`30/25/24p`）路由至 `MAP9` /
  `.Llvh_tab9`，`lane1_area_dx32`（`0x40E9F564`）在实时取景中显示 **`[DX]`** 画幅角标
  （`area = 5`），而非 `[2.3x]`（`area = 7`）。

## 限制

> **1:1 DX 3:2 60p 在 IMX410 上不可能**（52.82 fps 读出上限）。未尝试。
>
> **FHD Open Gate 已移除：** 行已删除（`0x6155..0x6159` 未绑定）。
>
> **DX32 hw196 窗口未验证：** `plan.aux`/`meta` DX32 本体未克隆；DX Open Gate 录制几何为主要真机检查项。
