<p align="right"><a href="pixelshift.md">English</a> | <b>简体中文</b></p>

# 像素位移合并（机内）

- **库功能：** `19-pixel-shift` — "Pixel shift merge"
  （`tools/firmware/library/`）
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX4-r1`），
  参考 EG SHA-256 `90377ec0…206`
- **状态：** 已在固件中实现（`lane 3`）。静态与 QEMU UI 验证通过
  （`PT[0x61F]` 正常打开、无 `>` 箭头、物理 `OK` 键 `0x2D7` 触发扫描卡并更新为
  `No PS files`）；真机 NEF 序列合并实测仍待硬件验证。

## 变更内容

- 合并引擎以 `ZF_H1_VERIFIED=1` 重编译
  （`-DZF_H1_VERIFIED=1 -DZF_AF=0 -DZF_SHIFT_SIGN=1
  -DZF_SHIFT_BASE0=0 -DZF_SHIFT_BASE1=0`），`56,519 B` 位于 `0x40900000`，
  包含 5 项 UI/引擎修复（`psmz_commit_refresh` `+0x3C`、`0x4917` 控件即时重绘、
  双卡扫描、`00000.NRW` 保护与状态诊断）。
- **`B-HWFIX4-r1` 死机与 UI 修复：**
  - `PT[0x61F]` 事件组（`0x40915000`、`0x40915200`、`0x40915400`、`0x40915600`）
    记录 `5, 6, 11`（`0x2AF` 右方向键、`0x2B4` 触控点击、`0x2D7` 物理 `OK` 键）从
    `arg = 0`（导致压入 `PT[0]` 崩溃）修复为 `arg = 0x6C6`，保持三种触发方式全部有效且不压入子页。
  - `0x40914000` 全部 4 行标志从 `0x00101040` 改为 `0x00101000`（移除误导性的 `>` 箭头）。
- 页面生命周期绑定于 `PT[0x61F]`（`vec[0] -> 0x409D8440`，`vec[1] -> 0x40900038`），
  `PT[0x3FF]` 保持 100% 原厂。

## "Need Lossless RAW"

- 当扫描仅发现 `PSM_UNSUPPORTED_NEF (9)` 组（HE / HE★ 文件）且无可合并序列时，状态行显示
  **"Need Lossless RAW"**（`需无损压缩RAW` / `需無損壓縮 RAW`）。机内合并按设计要求无损压缩 RAW。
