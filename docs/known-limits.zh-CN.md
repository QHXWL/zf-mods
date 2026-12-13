<p align="right"><a href="known-limits.md"><b>English</b></a> | 简体中文</p>

# 已知限制与硬件状态

`zf-mods` 03.01.06（B-HWFIX2-r1）是实验性固件研究。在把任何内容装入
相机之前，请通读以下全部限制。证据标签严格分开：source、static、QEMU、
hardware、update admission、installation。本仓库没有任何 package 获得
刷机认证。

## 03.01.06 验证状态（如实陈述）

- **Static：** 对修复前 image 的独立 static trace：53 PASS /
  1 blocking FAIL / 4 SKIP-CONFIRMED。唯一缺陷——lane-3 D02 veneer tail
  循环回自身 hook（仅 RSF-menu 路径）——已修复（2 words），candidate
  重建为 EG
  `69aa2e7132954d1f1fe57ba67238026a49c545f9a38e4be916ddb82af4556c16`，
  `audit_static.py` + x30 audit 在最终 EG 上重跑 PASS。
- **Library 检查：** `verify.py` 对 reference image PASS；unit tests OK
  （24 features）。Package `94e8e2fb…` 构建出的 EG 逐字节一致。
- **QEMU：** boot + shutter gates PASS（0 exceptions，与 stock control
  对照）在 D02 修复前 image `a0608605…` 上；D02 delta 仅 RSF-menu 路径，
  由 static trace 关闭、非 QEMU 关闭。Menu tour 仅 partial：Live View
  干净（H+ badge 正常渲染），Setup menu 为 zh-TW 且无缺字方框；
  File Type submenu 与完整 tour（全部页面 × 语言、Reset-all 执行、
  RSF pages）未完成。
- **Hardware / admission / installation：** 03.01.06 尚未由团队刷入或在
  相机上测试；package 仅 staged 在 developer card 上。首次相机测试
  （03.01.03）出现 video freeze 且 battery overlay 路径损坏——这些失败
  促成了 B-HWFIX2 的修复。
- QEMU 不鉴定录制、sensor timing、card bandwidth、camera update
  admission 或刷机。旧 artifact 的结果不转移到新 artifact。

## 已知限制（03.01.06）

1. **Backup slot mode inert（备用槽模式无效）。** 菜单存储该选择，但录制
   仍为 stock 单槽。Overflow 与 Proxy（RAW 双流）录制已启用；Backup
   录制未启用。
2. **DX Open Gate `hw196` window 未验证。** DX window 寄存器未写入
   （table-driven consumer 未定位），且 `plan.aux`/`meta` DX32 bodies
   未克隆。DX Open Gate 录制几何未经硬件验证——这是 DX32 主要硬件风险。
3. **FHD Open Gate removed（已移除）。** FHD OG rows 已删除（无 bounded
   Type-14 backend）；tids `0x6155–59` 保留未用。
4. **4:3 still capture geometry stays Movie-DX。** Slot-5 menu/LV gating
   已修复，但 still capture sizing 未改（hardware-QA 首要风险）。
5. **Shutter sound Tier-1 only。** 经 stock SoundTest 路径的 SD-card WAV；
   "All modes" tier 与 `CUSTOM_SOUND` picker 未开放。
6. **BlackLevel SPI `0x2830` unverified on IMX410。** SPI register address
   超出已证实的 12-bit 空间；toggle 已存在——依赖前建议硬件核查。
7. **Split-word library records（偏差）。** 988 个 `.text` records 仍为
   split-word，因 padding 被邻近 feature 字节阻挡。构建输出逐字节一致，
   不受影响；留作将来 minimality pass。

## 卡 modules

Fenestra `.wlm` modules（topscreen、afmodels、demo、hello）是独立的卡
modules，不是 baked firmware features。`zf-battery.wlm` 已 retired——
battery HUD 已原生集成在 03.01.06 固件中——在 developer card 上已移至
`fw-backup/`。任何经单独授权的固件更新前，使用无 `/FENESTRA/*.wlm` 的
干净卡（并 power-cycle）。拷贝使用 `COPYFILE_DISABLE=1`，删除
AppleDouble（`._*`）文件，在卡上 hash-verify，`sync` 后 eject；
staging 不是 installation 证据。
