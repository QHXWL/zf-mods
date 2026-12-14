<p align="right"><a href="known-limits.md"><b>English</b></a> | 简体中文</p>

# 已知限制与硬件状态

`zf-mods` `03.01.01` / `03.01.00` 交替版本（`B-HWFIX5-r1`）是实验性固件研究。在把任何内容装入相机之前，请通读以下全部限制。证据标签严格分开：source、static、QEMU、hardware、update admission、installation。本仓库没有任何 package 获得刷机认证。

## `03.01.01` / `03.01.00`（`B-HWFIX5-r1`）验证状态（如实陈述）

- **Static 与 library：** `library.json` 共 `22` 项功能、`1,530` 处 patch（`0` 跨 lane 重叠，`0` 同 lane 重复写入，二进制中 `0` 个废弃字符串；`20-dual-slot`、`24-black-level` 与冗余的 `25-video-orientation` 均已完全移除）。`verify.py` 与 `validation/run_all_validations.py`（含 library + package-seal 输入时 `89/89`）在 Reference Mod EG `5a0c778a4ab20bd51248271f9d94cb1b4f21cfca35e65d641e4db63e3dd64f26` / Mod Update Package `2acdca846124f12d0219219568175e70c5c63800931ff37d85a6f63999e2771b`（`03.01.01`）以及交替 Mod EG `9bef738b7bf34b0b728260648f7163abe9435db53b7d122956d641d95bf38770` / Package `be4bd100d3141380a525d1b83b7dc0bbad03f75e304c530a188b11f4066ede2f`（`03.01.00`）上均 PASS。单元测试 OK。包含针对 `B-HWFIX4-r1`（`03.01.00`）真机测试全部 10 项缺陷的修复：`C20`/`C25` 图标、`C15`–`C30` RAW/画质/尺寸解锁、`H+ 14–17 fps` 闪烁消减置灰与自动关闭、照片 `4:3` 实时取景/回放不拉伸、EVF 8 格裁切 `i`-Menu、视频 `i`-Menu `ft=5`/`ft=7`/lane6 MMU `.text` 只读写入、完整 Open Gate 管线（`6K30` `P★/P` 与 `O★/OG`、1 字节 SNOR `0x06000E65`、`ft=2/3` `12 -> 15` 与 `ft=4` `9 -> 12` 模式）、真实 Zf `MN 0x0054=(0,0)` NEF 的 Pixel Shift 合并与 `0x0332` 实时刷新（QEMU ExFAT 端到端合并生成 516,596,992 B 的 `.NEFX`；FAT32 卡立即失败且不残留临时文件）、无限电子快门音（`RawAdBits` 仅 `H+`），以及 `Battery info` 上方的 `焦距显示` 设置开关行（默认开启）。
- **QEMU：** 两个版本 boot gates 均通过；Wave-3 视觉/运行时套件覆盖静态照片、连拍、防闪烁、像素偏移、照片 `4:3`/宽画幅/EVF 8 格裁切 `i`-Menu、视频 `i`-Menu/快捷菜单/Open Gate/`6K30` 角标，以及焦距开关/电量 HUD/CSM/本地化。QEMU 发现的两个崩溃已修复并加入永久 validator 断言：HW5 专属视频 `[APPLV]` resume 缺陷（`0x40972A90`），以及 `B-HWFIX3-r1` 起就存在的 H.265 画幅/帧率弹窗崩溃（快门声触发页误用 `PT[0x62A]`，现已迁到空闲页号 `0x59A`）。
- **Hardware / admission / installation：** `03.01.01` / `03.01.00`（`B-HWFIX5-r1`）**尚未**在物理相机硬件上测试。此前 `03.01.03`、`03.01.05`、`03.01.06`、`B-HWFIX3-r1`（`03.01.01`）与 `B-HWFIX4-r1`（`03.01.00`）的硬件问题促成了上述 `B-HWFIX5-r1` 修复。QEMU 不鉴定录制、sensor timing、card bandwidth、camera update admission 或刷机。旧 artifact 的结果不转移到新 artifact。

## 已知限制（`03.01.01` / `03.01.00`，`B-HWFIX5-r1`）

1. **DX Open Gate `hw196` 窗口未验证。** DX window 寄存器未写入，且 `plan.aux`/`meta` 未克隆——DX32 主要硬件检查项。
2. **FHD Open Gate 行已移除。** FHD OG 行已删除（`0x6155–59` 未用）。
3. **快门音仅 Tier-1 固定 `A:\SHUTTER.WAV`。** 通过 lazy-loader pool-0 `64 KiB` 修复读取 `A:\SHUTTER.WAV`（`<= 64 KiB` 48 kHz 16-bit 立体声 PCM）；在机械快门释放 hook 验证前，`"All shutter modes"` 表现与默认 C15/C30 相同。
4. **Split-word library records（偏差）。** Library 中仍有 `979` 条 split-word `.text` 记录，因 padding 被邻近 feature 字节阻挡。构建输出逐字节一致，不受影响；留作将来 minimality pass。
5. **`C15`/`C30` 现以 14-bit 记录。** 仅 `H+` 的 `RawAdBits` 契约将所有非 `H+` 模式强制为 14-bit，因此 `C15`/`C30` 不再使用原厂 12-bit HSFC 默认值。这是消除无限电子快门音触发源的刻意取舍。
6. **QEMU 中无法观察 LV HUD 分辨率角标。** 提交 N-RAW `6K30 16:9` 后，stock、`B-HWFIX4-r1` 与 `B-HWFIX5-r1` 的 Movie LV 均只显示 `[FX]` + `N-RAW`——QEMU HUD 模型在任何镜像上都不渲染 `6.0K P★ 30` 角标。`i`-Menu 弹窗角标（`6.0K P★30` / `6.0K O★30`）已验证；LV HUD 角标需物理相机复测。
6. **Pixel Shift 合并输出需要 ExFAT 卡。** 最终 `.NEFX` 文件名不是 8.3 FAT 名；Zf FAT32 驱动在 `FW_CREATE`/`FW_RENAME` 阶段拒绝 4 字符扩展名/长文件名（`0x80000001`）。引擎现在合并前先探测最终路径：FAT32 卡立即以 `Card full/write err`（`PSM_WRITE_ERROR`）失败，不写入任何数据、不残留 `PSMERGE.TMP`。ExFAT 卡（物理 Zf 卡的文件系统）在 QEMU 中可端到端完成合并（`_NZF3294_MERGED.NEFX`，516,596,992 B，`PSM_OK`）。
7. **尚未在物理相机硬件上测试。** `03.01.01` / `03.01.00`（`B-HWFIX5-r1`）已通过静态审计、`verify.py`、`validation/run_all_validations.py`（含 library + package-seal 输入时 `89/89`）、单元测试与多状态 QEMU gates，但尚未在物理相机硬件上测试。

## 卡 modules

Fenestra `.wlm` modules（topscreen、afmodels、demo、hello）是独立的卡 modules，不是 baked firmware features。`zf-battery.wlm` 已 retired（`22-battery` 已原生集成在固件中），`29-focal-length`（焦距显示）同样为固件原生功能。任何经单独授权的固件更新前，使用无 `/FENESTRA/*.wlm` 的干净卡（并断电重启）。拷贝使用 `COPYFILE_DISABLE=1`，删除 AppleDouble（`._*`）文件，在卡上 hash-verify，`sync` 后 eject；staging 不是 installation 证据。
