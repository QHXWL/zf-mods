<p align="right"><a href="known-limits.md"><b>English</b></a> | 简体中文</p>

# 已知限制与硬件状态

`zf-mods` `03.01.01` / `03.01.00` 交替版本（`B-HWFIX3-r1`）是实验性固件研究。在把任何内容装入相机之前，请通读以下全部限制。证据标签严格分开：source、static、QEMU、hardware、update admission、installation。本仓库没有任何 package 获得刷机认证。

## `03.01.01`（`B-HWFIX3-r1`）验证状态（如实陈述）

- **Static 与 library：** `library.json` 共 `23` 项功能、`922` 处 patch（二进制中 `0` 个废弃字符串，全部孤立 base caves 已清理；`20-dual-slot` 与 `24-black-level` 已完全移除）。`verify.py` 在 Reference Mod EG `5a138b27c84c5baa741e0b2738d2fdcbadcfb191ca594e83212851d6f831f376` 与 Mod Update Package `7ed522b26085e8f43f055d2858438055aa1ba36b6ca8dbb054deea9a94b4889b` 上 PASS（交替 `03.01.00` EG：`1eac05e2b7a1cb08f2804f32ec3ed7f51c77c6304fb77e5f5fcd8cdfb83f1ca3`）。单元测试 OK（含版本交替解析与已移除功能缺失校验）。静态审计 PASS，包含针对 `03.01.06` 相机黑屏的根因修复（`22-battery` `lane4_tick.S` 64 位指针截断与 caller-saved 寄存器破坏；`12-open-gate` `0x06000E65` SNOR 视频死锁、N-RAW 6K OG `jt5` `10/12`、ProRes RAW 环 `0x24F8AC00`、AF 族 `w0` 保存；移除无效的 Z6III `0x2830` SPI 写入）。
- **QEMU：** `03.01.01`（`B-HWFIX3-r1`）已通过多状态 QEMU gates。
- **Hardware / admission / installation：** `03.01.01`（`B-HWFIX3-r1`）**尚未**在物理相机硬件上测试。此前 `03.01.03` 与 `03.01.06` 的硬件问题促成了上述 `B-HWFIX3-r1` 修复。QEMU 不鉴定录制、sensor timing、card bandwidth、camera update admission 或刷机。旧 artifact 的结果不转移到新 artifact。

## 已知限制（`03.01.01` / `03.01.00`，`B-HWFIX3-r1`）

1. **DX Open Gate `hw196` 窗口未验证。** DX window 寄存器未写入，且 `plan.aux`/`meta` 未克隆——DX32 主要硬件检查项。
2. **FHD Open Gate 行已移除。** FHD OG 行已删除（`0x6155–59` 未用）。
3. **快门音仅 Tier-1 固定 `A:\SHUTTER.WAV`。** 通过 lazy-loader pool-0 `64 KiB` 修复读取 `A:\SHUTTER.WAV`（`<= 64 KiB` 48 kHz 16-bit 立体声 PCM）；在机械快门释放 hook 验证前，`"All shutter modes"` 表现与默认 C15/C30 相同。
4. **Split-word library records（偏差）。** Library 中仍有 `988` 条 split-word `.text` 记录，因 padding 被邻近 feature 字节阻挡。构建输出逐字节一致，不受影响；留作将来 minimality pass。
5. **尚未在物理相机硬件上测试。** `03.01.01` 已通过静态审计、`verify.py`、单元测试与多状态 QEMU gates，但尚未在物理相机硬件上测试。

## 卡 modules

Fenestra `.wlm` modules（topscreen、afmodels、demo、hello）是独立的卡 modules，不是 baked firmware features。`zf-battery.wlm` 已 retired（`22-battery` 已原生集成在固件中），`29-focal-length`（焦距显示）同样为固件原生功能。任何经单独授权的固件更新前，使用无 `/FENESTRA/*.wlm` 的干净卡（并断电重启）。拷贝使用 `COPYFILE_DISABLE=1`，删除 AppleDouble（`._*`）文件，在卡上 hash-verify，`sync` 后 eject；staging 不是 installation 证据。
