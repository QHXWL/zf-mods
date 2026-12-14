<p align="right"><a href="focal-length.md">English</a> | <b>简体中文</b></p>

# 焦距显示（`29-focal-length`）

- **库功能：** `29-focal-length` — "Focal length display"
  （`tools/firmware/library/`，`24` 条记录 / `3,114` 变更字节）
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX5-r1`），
  参考 EG SHA-256 `e8479c3f…71e`
- **状态：** 已在固件中实现（`lane 8`）。静态与 QEMU 验证通过（`Battery info`
  上方第 37 行的设置开关与默认开启、我的菜单添加行、三语字符串、LCD 与 EVF
  `50mm -> 24mm -> 85mm` 实时更新、纯净 DISP 页隐藏、进出菜单恢复）；
  真机各镜头实测仍待硬件验证。

## `Battery info` 上方的设置开关（默认开启）

- Store-B 载体 `DSID 0x06000E20` 位于 `0x0A03E4E120`，反相极性
  （`0 = ON` 默认，`1 = OFF`），与 `22-battery` 一致。
- 设置菜单根页 `PT[0x2A0]`（`0x0A028CD3B0`）：rows/events 迁移至
  `0x408F5800`/`0x408F6100`，count `47 -> 48`；新行位于索引 `37`
  （item `0x5B02`，`w4 = 0x20901005`，tid `0x60C1/0x60C2/0x60C1`），
  `Battery info` 顺延至索引 38。
- 我的菜单 `PT[0x3ED]` count `48 -> 49`（索引 39 新增添加行，item
  `0x5B03`），`cat4` `53 -> 54`；`0x60C1`/`0x60C2` 已在 EN、zh-CN 与
  zh-TW 中逐字形校验。
- Hook：`0x41042A24 -> 0x408F5000` 按载体门控原厂焦距数据包注入，
  `0x4044342C -> 0x408F5070` 门控 LV 控件绘制；OFF 立即抑制 CPU 镜头渲染，
  非 CPU 镜头恢复 100% 原厂行为（`tbz w23,#1`）。开关（`0x408F50A0`）翻转载体、
  执行 `prop_set` + `SNOR_SAVE`（`0x40FD920C`），并使实时 LV 对象失效以立即重绘。
- 原厂 LCD `0x3B` / EVF `0x3C` vtables、`0x40428A64` 格式化器、纯净 DISP
  隐藏与 `0x404AD7B0` 退出实时取景隐藏均保持 100% 原厂。
