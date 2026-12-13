<p align="right"><a href="battery.md">English</a> | <b>简体中文</b></p>

# 电量百分比 HUD（固件原生）

- **库功能：** `22-battery` — "Battery display"（`tools/firmware/library/`）
- **固件：** 03.01.01 / 03.01.00 交替版（B-HWFIX3-r1），
  参考 EG SHA-256 `5a138b27…376`
- **状态：** 已在固件中实现。静态验证通过；`B-HWFIX3-r1` 修复后，
  QEMU 启动、快门与模拟活动 EN-EL15c 电池格 + 相邻 widget 均已通过。
  真机 HUD 像素仍待验证。

## 变更内容

- 电量百分比现为**固件原生 HUD**，不再是卡模块。
- 开关：设置 → Battery info（`PT[0x2E1]` 页，混合行）。
  标签 tid `0x60C0`，item `0x5B00`，DSID `0x06000E1C`。
- `zf-battery.wlm` 的 APPLV tick 与同步预渲染桩已移植到固件
  cave `0x40916000`，由 `*(u32*)0x0A03E4E110` 门控。
- 遥测链：`0x15E..0x166 → 0x405A8F70`；`0x0A028F0878 → 0x405A3D74`。
- 原厂保存路径 `0x40331AA8` 保持原厂。孤立区间已清零
  （仅 `0x408E9A00..DF`、`0x408EB024..43F`）；live
  `0x408EA100..FFF` 除 lane 4 精确插入外未动。
- **`B-HWFIX3-r1` 修复：** 修复了 `03.01.06` 中 `APPLV` tick 的
  64 位指针截断（`ldr w14`）以及跨 `bl` 调用的调用者保存寄存器破坏。

## 模块状态

- `zf-battery.wlm` 已**退役，不再需要**（03.01.01 / 03.01.00
  `B-HWFIX3-r1`）。
- 不得与固件 HUD 同时加载（重复绘制风险）。
- 开发卡上已移至 `fw-backup/`。历史模块源码保留于
  `modules/zf-battery/` 仅供参考；不属于 `03.01.01 / 03.01.00` 固件包。

## 限制 / 证据分离

- 固件提交/终止符与开关：静态证据（lane 4）。
- QEMU：在 `B-HWFIX3-r1` 指针位宽与 `bl` 破坏修复以及早期
  STATE 常量修复后，经 QEMU 模拟活动 EN-EL15c 电池格与相邻
  widget 验证通过（0 异常）。
- 未验证：真机 HUD 像素、重新开启/关闭行为、LCD/EVF/HDMI
  外观。完整菜单巡览未完成（仅静态追踪）。
