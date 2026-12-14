<p align="right"><a href="pixelshift.md">English</a> | <b>简体中文</b></p>

# 像素位移合并（机内）

- **库功能：** `19-pixel-shift` — "Pixel shift merge"
  （`tools/firmware/library/`）
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX5-r1`），
  参考 EG SHA-256 `e8479c3f…71e`
- **状态：** 已在固件中实现（`lane 3`）。静态与 QEMU UI 验证通过
  （`PT[0x61F]` 正常打开、无 `>` 箭头、物理 `OK` 键 `0x2D7` 触发扫描卡并更新为
  `No PS files`；引擎已接受真实 Zf NEF 的晶格元数据）；真机 NEF 序列端到端
  合并实测仍待硬件验证。

## 变更内容

- 合并引擎 `57,575 B` 位于 `0x40900000`（SHA-256
  `c635260d732d5a540639640003a24a08143968aeaba14317e9543e75ceeeb6b8`），
  `ZF_H1_VERIFIED=1`（`-DZF_AF=0 -DZF_SHIFT_SIGN=1 -DZF_SHIFT_BASE0=0
  -DZF_SHIFT_BASE1=0`）。
- **`B-HWFIX5-r1` 真实 Zf NEF 修复：**
  - 移除 `% 64` 晶格拒绝（`group.c`）；`psm_group_config()` 检测到各帧
    `MN 0x0054` 恒定（真实 Zf Pixel Shift NEF 记录 `(0,0)`）时，填入 Nikon
    确定性的 4/8/16/32 张晶格；数值有变化时改为减去首帧偏移。
  - `allocate()` 在 Pool 0（`7 MiB` General）耗尽时回退到 Pool 1
    （`4 MiB` Heap），覆盖 16/32 张工作集。
  - 支持 `MN 0x001D = "       "` 路径，并发出 `[APPMENU] 0x0332` 实时刷新：
    四个 `PT[0x61F]` 事件组均使用 `rec[14] = {0x0332, 0, 0x4090003C, 0, 0x6C6}`，
    `rec[15]` 为 `0x3DC` 哨兵。
- **`B-HWFIX4-r1` 死机与 UI 修复（保留）：**
  - `PT[0x61F]` 事件组（`0x40915000`、`0x40915200`、`0x40915400`、`0x40915600`）
    记录 `5, 6, 11`（`0x2AF` 右方向键、`0x2B4` 触控点击、`0x2D7` 物理 `OK` 键）从
    `arg = 0`（导致压入 `PT[0]` 崩溃）修复为 `arg = 0x6C6`，保持三种触发方式全部有效且不压入子页。
  - `0x40914000` 全部 4 行标志从 `0x00101040` 改为 `0x00101000`（移除误导性的 `>` 箭头）。
- 页面生命周期绑定于 `PT[0x61F]`（`vec[0] -> 0x409D8440`，`vec[1] -> 0x40900038`），
  `PT[0x3FF]` 保持 100% 原厂。

## "Need Lossless RAW"

- 当扫描仅发现 `PSM_UNSUPPORTED_NEF (9)` 组（HE / HE★ 文件）且无可合并序列时，状态行显示
  **"Need Lossless RAW"**（`需无损压缩RAW` / `需無損壓縮 RAW`）。机内合并按设计要求无损压缩 RAW。
