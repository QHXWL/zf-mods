<p align="right"><a href="pixelshift.md">English</a> | <b>简体中文</b></p>

# 像素位移合并（机内）

- **库功能：** `19-pixel-shift` — "Pixel shift merge"
  （`tools/firmware/library/`）
- **固件：** 03.01.01 / 03.01.00 交替版（B-HWFIX3-r1），
  参考 EG SHA-256 `5a138b27…376`
- **状态：** 已在固件中实现（lane 3）。**仅静态验证 —
  未经硬件测试。** 本页不主张已完成真机合并。

## 变更内容

- 合并引擎以 `ZF_H1_VERIFIED=1` 重编译
  （`-DZF_H1_VERIFIED=1 -DZF_AF=0 -DZF_SHIFT_SIGN=1
  -DZF_SHIFT_BASE0=0 -DZF_SHIFT_BASE1=0`），53,831 B
  于 `0x40900000`。完整 lattice builder 取代 156 B 桩。
- 页生命周期经 `PT[0x61F]` 绑定：vec[1] → 引擎出口
  `0x40900038`；vec[0] → cave veneer `0x409D8440`
  （调 `e6_enter`，再以保存的 arg 调引擎入口 vector）。
- `PT[0x3FF]` vector 块恢复原厂
  （`0x405DCB94` / `0x405DCBE4`）；`psmz_page_entry/exit`
  不再经原厂 `FW_P3FF_ENTRY/EXIT` 链接。
- 启动哨兵：运行时单元 `0x0A028161F0`（epoch 单元，
  不写文件字节）于首次启动清 stale 状态 R。

## "Need Lossless RAW"

- 当扫描仅发现 `PSM_UNSUPPORTED_NEF (9)` 组
  （HE / HE★ 文件）且无可合并项时，状态行显示
  **"Need Lossless RAW"**（引擎内 EN；zh-CN/zh-TW
  形式由 lane-7 dispatcher 提供：`需无损压缩RAW` /
  `需無損壓縮 RAW`）。
- 故合并需无损 RAW 输入；HE/HE★ 序列按设计拒绝，
  不静默合并。

## 限制 / 证据分离

- lane 3 外部引用普查：仅 header-vector slots 自外部
  指向引擎；启用 H1 的布局偏移已对照原厂巧合校验安全。
- `+0x1C/+0x24` slots 恢复的引擎分支惰性
  （无 base 代码分支至此）；供 dispatcher 使用。
- 仍待：真机合并、真实传感器 AF/shift-sign 行为与
  文件输出验证。
