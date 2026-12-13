<p align="right"><a href="crop.md">English</a> | <b>简体中文</b></p>

# 画幅区域、裁剪与 DX

- **库功能：** `16-image-area` — "Image areas, crops and DX"
  （`tools/firmware/library/`）
- **固件：** 03.01.06（B-HWFIX2-r1），候选 SHA-256 `69aa2e71…c16`
- **状态：** 菜单/实时取景已实现（lane 2）。静态验证通过。
  新增 4:3 行的静态拍摄几何**未实现**（见限制）。

## 八种静态模式

照片菜单 page 43 现列八行，顺序为：

`[0,3,1,5,8,4,2,6]` = FX、APS-H、DX、4:3、1:1、16:9、2.39:1、65:24。

- APS-H 行：tid `0x9100`，icon `0x7110`，item `0x2B17`。
- 4:3 行：tid `0x9103`（`4:3 (32×24)`），icon `0x7116`，
  item `0x2B1D`。
- APS-H 界面 `0x0626` 与 4:3 界面 `0x066C` 已恢复
  （原厂 desc 经验证 `count=8`，各 8 个 widget）。
- M43/`MX` 与 CX/`CX` 模块时代画幅**不在**本固件中；
  不得与独立 `zf-crop.wlm` 同时加载。

## 实时取景死机修复（摘要）

- `LV_MODE_MAP` / AF 表 / 位掩码在六处加宽
  （`0x75→0x7F`、`0xEA→0xFE`；原提示的 `0xFF/0x1FF`
  已按位证据驳回）。
- BADA 验证器清零、BADCF0 元组、ISP K0/K78 对齐、
  `EVF_LV_SIZE` hook 与 slot-5 照片门限（`0x00001F8C`）。

## Auto DX 裁剪 — 严格语义

- 修复仅在上游：门限 `0x40F03240` / `0x40E96800` 加五个
  直调 `0x04002B13` 的调用方；下游代码已回退原厂，
  下游 cave 已清零（toggle 刷新 veneer，无 `snor_save`）。
- `Auto DX = Off` **仅**抑制 DX 镜头强制；不构成其他
  镜头/画幅路径的通用裁剪覆盖。

## 限制

> **4:3 拍摄几何保持 Movie-DX。** 4:3 行仅为菜单/LV/AF；
> slot-5 拍摄尺寸/ISP 仍输出 Movie-DX 几何（3984×2240）。
> 暂勿以输出文件尺寸 QA 此行。此为本页首要硬件 QA 风险。
