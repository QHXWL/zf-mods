<p align="right"><a href="known-limits.md"><b>English</b></a> | 简体中文</p>

# 已知限制与硬件状态

`zf-mods` `03.01.01` / `03.01.00` 交替版本（`B-HWFIX4-r1`）是实验性固件研究。在把任何内容装入相机之前，请通读以下全部限制。证据标签严格分开：source、static、QEMU、hardware、update admission、installation。本仓库没有任何 package 获得刷机认证。

## `03.01.01` / `03.01.00`（`B-HWFIX4-r1`）验证状态（如实陈述）

- **Static 与 library：** `library.json` 共 `22` 项功能、`1,051` 处 patch（`0` 跨 lane 重叠，`0` 同 lane 重复写入，二进制中 `0` 个废弃字符串；`20-dual-slot`、`24-black-level` 与冗余的 `25-video-orientation` 均已完全移除）。`verify.py` 与 `validation/run_all_validations.py`（`38/38`）在 Reference Mod EG `90377ec001f126674f568772ea582b1a7848bffbae3edcaf3d11cfb8b2119206` / Mod Update Package `370ade55d1c2062e58e3a73415317a5b336d5c133b2201a9a450f9a47625c906`（`03.01.01`）以及交替 Mod EG `236d50df78c07e994c1061676222533fe4d8bc27c8d65bcb508a67a130539d58` / Package `3c5e18bf4ff0b187e36418704f9cdd81df410a6721814443b7452dcf96e4031f`（`03.01.00`）上均 PASS。单元测试 OK。包含针对 `B-HWFIX3-r1`（`03.01.01`）真机测试全部 8 项缺陷的修复：`2.39:1` 与 `65:24` 宽画幅 ISP/DMA/SAPP 对齐、`Video file type` 序言与动态 Log 角标、100% 原厂 `自定义设定菜单`（CSM）、常规纯文字照片菜单风格 `C15/C30 speeds`、5 档 `H+ fps`（`[frames]11` `Standard (14-bit)` + `14..17 fps`）及仅 `H+` 切换 12/14-bit `RawAdBits` + 原厂 Zf 6 释放模式 `RSF`（`fn61`/`fn88`）、`Pixel shift merge` `0x6C6` 物理 `OK` 键与 5 项引擎修复、精简 81 字节全镜头常驻 `焦距显示`、默认开启跨照片/视频 LV 与开关循环生效的 `电量百分比` HUD，以及 `DX 3:2` 自定义 `OG`/`O★` + `[DX]` 角标。
- **QEMU：** `B-HWFIX4-r1` 已通过多状态 QEMU gates。
- **Hardware / admission / installation：** `03.01.01` / `03.01.00`（`B-HWFIX4-r1`）**尚未**在物理相机硬件上测试。此前 `03.01.03`、`03.01.05`、`03.01.06` 与 `B-HWFIX3-r1`（`03.01.01`）的硬件问题促成了上述 `B-HWFIX4-r1` 修复。QEMU 不鉴定录制、sensor timing、card bandwidth、camera update admission 或刷机。旧 artifact 的结果不转移到新 artifact。

## 已知限制（`03.01.01` / `03.01.00`，`B-HWFIX4-r1`）

1. **DX Open Gate `hw196` 窗口未验证。** DX window 寄存器未写入，且 `plan.aux`/`meta` 未克隆——DX32 主要硬件检查项。
2. **FHD Open Gate 行已移除。** FHD OG 行已删除（`0x6155–59` 未用）。
3. **快门音仅 Tier-1 固定 `A:\SHUTTER.WAV`。** 通过 lazy-loader pool-0 `64 KiB` 修复读取 `A:\SHUTTER.WAV`（`<= 64 KiB` 48 kHz 16-bit 立体声 PCM）；在机械快门释放 hook 验证前，`"All shutter modes"` 表现与默认 C15/C30 相同。
4. **Split-word library records（偏差）。** Library 中仍有 `997` 条 split-word `.text` 记录，因 padding 被邻近 feature 字节阻挡。构建输出逐字节一致，不受影响；留作将来 minimality pass。
5. **尚未在物理相机硬件上测试。** `03.01.01` / `03.01.00`（`B-HWFIX4-r1`）已通过静态审计、`verify.py`、`validation/run_all_validations.py`（`38/38`）、单元测试与多状态 QEMU gates，但尚未在物理相机硬件上测试。

## 卡 modules

Fenestra `.wlm` modules（topscreen、afmodels、demo、hello）是独立的卡 modules，不是 baked firmware features。`zf-battery.wlm` 已 retired（`22-battery` 已原生集成在固件中），`29-focal-length`（焦距显示）同样为固件原生功能。任何经单独授权的固件更新前，使用无 `/FENESTRA/*.wlm` 的干净卡（并断电重启）。拷贝使用 `COPYFILE_DISABLE=1`，删除 AppleDouble（`._*`）文件，在卡上 hash-verify，`sync` 后 eject；staging 不是 installation 证据。
