<p align="right"><a href="battery.md">English</a> | <b>简体中文</b></p>

# 电量百分比 HUD（固件原生）

- **库功能：** `22-battery` — "Battery display"（`tools/firmware/library/`）
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX5-r1`），
  参考 EG SHA-256 `e8479c3f…71e`
- **状态：** 已在固件中实现（`lane 4`）。静态与 QEMU 验证通过
  （覆盖冷启动照片 LV LCD/EVF、`设置 -> 电池信息` `PT[0x2E1]` `ON -> OFF -> ON`
  开关循环，以及 `照片 -> 视频` 实时取景切换）；真机验证待测。

## 变更内容

- 电量百分比为**固件原生 HUD**（`0x40916000`），不再需要卡模块。
- **默认开启（`0 = ON`，`1 = OFF`）：** 反转 `DSID 0x06000E1C`
  （`*(u32*)0x0A03E4E110`）极性，使出厂默认值 `0` 与 `重设所有设定` 后均默认显示数字电量百分比。
- **`设置 -> 电池信息`（`PT[0x2E1]`）干净切换：** 条目 `0x5B00`（标签 tid `0x60C0`）
  直接切换 `ON`/`OFF`，移除底栏多余的 `[OK] 完成` 按钮（消除 `B-HWFIX3-r1` 按 `OK` 退出时被二次翻转的问题）。
- **4 处 `APPLV` 重绘尾声 hook 与 `FxGuiPool` 重建恢复：** Hook 全部 4 处 `APPLV`
  重绘尾声（`0x403FD314`、`0x403FD3F8`、`0x403FD910`、`0x403FDB8C`）并将函数序言恢复原厂；
  在 `RESET_OWNED`（`照片 -> 视频` `FxGuiPool` 重建）与 `hide_owned`（`ON -> OFF -> ON`）
  中保留 `STATE+60/64/112`，识别持久 BSS 文本槽 280（`0x0A0340BCE8`）并可靠重分配 `slot 1199`。

## 模块状态

- `zf-battery.wlm` 已**退役，不再需要**——请勿与固件原生 HUD 同时加载。
