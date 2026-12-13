<p align="right"><a href="focal-length.md">English</a> | <b>简体中文</b></p>

# 焦距显示（`P-FOCAL`）

- **库功能：** `29-focal-length` — "Focal length display"
  （`tools/firmware/library/`）
- **固件：** 03.01.01 / 03.01.00 交替版（B-HWFIX3-r1），
  参考 EG SHA-256 `5a138b27…376`
- **状态：** 已在固件中实现。静态验证通过；真机各镜头
  实时取景渲染仍待硬件验证。

## 菜单与持久化

- 设置菜单根开关行 **"焦距显示"**（item `0x5B02`，tid `0x60C1`，
  help `0x60C2`）直接插入在 `"Battery info"` 上方。
- 可登录至我的菜单（`cat 4`，item `0x5B03`）。
- 持久化于 Store-B `DSID 0x06000E20`（默认 `OFF`，包含于
  `重设所有设定`）。采用普通 `prop_set`，不在 UI 线程执行阻塞式
  SNOR 刷写。

## 实时取景渲染

- Hook 照片实时取景详细拍摄信息 widget `0x3B` 的
  builder/painter 虚表（`0x429E9B28`、`0x429E7A30`），同时覆盖
  LCD（style `0x3A`）与 EVF（style `0x1B`）。
- 从 `DS 0x00002B01`（`0x0A03E5CF58` / `0x0A0297BA84`）读取
  实时 CPU 镜头焦距（`mm × 10`，Z 与 FTZ AF 镜头
  `lens_type ∈ {3,4,5,6,8}`）。
- 从 `GUI 0x2348`（`C9B0+0x58`）读取已登录的非 CPU 手动镜头焦距
  （`lens_type ∈ {1,9,10,11}`）。
- 当焦距为 `0`、未安装镜头、安装未登录手动镜头（永不绘制 `0mm`）
  或不在照片 LV 详细信息页时自动隐藏。
- 数值未变化时抑制逐帧标脏（`G-CAD`）；当开关为 `OFF` 或安装
  电动变焦（`14`）镜头时 100% 旁路回原厂逻辑。
