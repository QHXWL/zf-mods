<p align="right"><a href="burst.md">English</a> | <b>简体中文</b></p>

# 连拍速度与释放模式

- **库功能：** `17-burst` — "Burst speeds and release modes"
  （`tools/firmware/library/`）
- **固件：** 03.01.01 / 03.01.00 交替版（B-HWFIX3-r1），
  参考 EG SHA-256 `5a138b27…376`
- **状态：** 已在固件中实现（lane 3）。静态验证通过；QEMU
  启动/快门门限通过。真机节奏/渲染仍待验证。

## C15/C30 速度 — 已移动

- "C15/C30 speeds" 从自定义设置 `d[29]` 移至**照片菜单
  `photo[13]`** 槽位（插入 index 13，count 51→52）。
- Item `0x33B1`，页 `PT[0x68D]`（克隆 photo[12] 事件组，
  arg `0x61B→0x68D`）。
- My Menu cat1 与 CSM 目录同步加入 tombstone/add-items 项，
  使该行与其他照片项一致地出现。
- 无独立 C20/C25 释放模式：`C15`/`C30` 仍为释放模式，
  条目就地显示所选速度。
- 载体语义不变：byte 0 选 C15（0/1/2 = 15/20/25 fps），
  byte 1 选 C30（0/1/2 = 30/25/20 fps）；0/0 为原厂。

## 03.01.01 / 03.01.00 修复

- **C15 25 fps 减半已修复：** `0x408D95A0` 的
  `(byte0-1)<=1` 路径现正确解析，不再回落到半速。
- **HLG SDR 门限已恢复：** `0x408D97E4/E8`、`0x408D98AC`
  与 cap 门限 veneer `0x408D9808` 重新加载真实 DS 单元
  （helper `0x408D8EA0`），替代此前强制 1 的字。
  tone ≠ 0 时 cap 关闭，与原厂一致。
- `D6FC` 边界掩码加宽（`#0xff0→#0xfff`，count `#0x31→#0x33`）。

## 相关

- H+ fps（14–17）与 Recall Shooting Functions D01–D11 见
  [hplus-fps.md](hplus-fps.md)。预释放捕获（`d3`）在本固件
  中保持原厂：Off / 0.3 / 0.5 / 1.0 s。
