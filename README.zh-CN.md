<p align="right"><a href="README.md"><b>English</b></a> | 简体中文</p>

# Nikon Zf C 3.01 mods — 固件 03.01.01 / 03.01.00（B-HWFIX3-r1）

实验性离线构建器，面向 **Nikon Zf C 3.01** 固件。当前版本：
**`03.01.01` / `03.01.00` 交替版本**（构建 `B-HWFIX3-r1`），由 zf-mods library
（`tools/firmware/library/build.py`）直接从你自己的 stock `Z_f_0301.bin`
构建。单次构建包含全部功能（`library.json` 共 `23` 项功能），无需此前镜像链条。
见[构建](docs/building.zh-CN.md)、[工作原理](docs/how-it-works.zh-CN.md)与
[已知限制](docs/known-limits.zh-CN.md)。

> **状态：经静态与 QEMU 验证的研究构建，未经相机认证。**
> `03.01.01`（`B-HWFIX3-r1`）已通过静态审计、`verify.py`、单元测试以及
> 多状态 QEMU gates，但**尚未**在物理相机硬件上测试。本仓库中的任何
> package 均未获刷机认证。在对相机做任何操作之前，先阅读[版本交替与恢复官方固件](docs/building.zh-CN.md)与
> [已知限制](docs/known-limits.zh-CN.md)。

本项目与 Nikon 无隶属关系，也未经 Nikon 背书或认可。使用风险自担。每项功能各自标注证据等级（source / static /
QEMU / hardware / admission / installation）；一个 artifact 上的结果不会
转移到另一个 artifact。

## 当前版本（`03.01.01` / `03.01.00`，`B-HWFIX3-r1`）

| 产物 | SHA-256 |
| --- | --- |
| Stock package `Z_f_0301.bin`（`107,820,261 B`） | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| Stock EG `eg2110_030100.bi`（`79,144,343 B`） | `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8` |
| Reference Mod EG（`03.01.01`，`B-HWFIX3-r1`，`922` 处 patch） | `5a138b27c84c5baa741e0b2738d2fdcbadcfb191ca594e83212851d6f831f376` |
| Mod Update Package `Z_f_0301.bin`（`03.01.01`） | `7ed522b26085e8f43f055d2858438055aa1ba36b6ca8dbb054deea9a94b4889b` |
| Alternating Mod EG（`03.01.00`） | `1eac05e2b7a1cb08f2804f32ec3ed7f51c77c6304fb77e5f5fcd8cdfb83f1ca3` |

- 使用你自己的 stock package 构建，私有 XOR stream 与 8-byte digest suffix
  仅以 CLI 路径传入（`--stream` / `--k8`）。密钥材料、stock 固件和秘密信息从不进入本仓库——请自备你的
  stock 文件。
- **版本交替（`03.01.01` <-> `03.01.00`）：** `00-platform` 将两处 EG 更新版本检查门
  （`0x40FE9224` 与 `0x40FE9324`）从 `strcmp(file, installed) > 0` 修补为
  `strcmp(file, installed) != 0`。`tools/firmware/library/build.py` 默认使用
  `--version auto`，通过 git 忽略的 `local/.last_version` 在 **`03.01.01`**
  与 **`03.01.00`** 之间自动交替（首次输出 `03.01.01` 以便 stock `03.01.00`
  相机接受，下一次构建输出 `03.01.00`，再下一次 `03.01.01`，依此类推；传入
  `--no-record-version` 可跳过更新 `local/.last_version`）。
- **恢复到原厂固件：** 当相机安装的是 `03.01.01` 时，它可直接接受未修改的 Nikon
  官方 `Z_f_0301.bin`（`03.01.00`），无需额外提升版本的 stock-restore 包！若相机当前是
  modded `03.01.00`，请运行 `build.py --restore-stock --version 03.01.01`
  （或先刷入一个 `03.01.01` 构建，再刷官方 `03.01.00`）。见[构建](docs/building.zh-CN.md)。
- Library：`tools/firmware/library/`——`23` 项功能（`library.json`），`B-HWFIX3-r1`
  共 `922` 处 patch，二进制中 `0` 个废弃字符串，CRC-16/XMODEM 残差为 `0`，版本字符串为
  `Ver.03.01.01` / `Ver.03.01.00`，`verify.py` 在参考镜像上 PASS，单元测试 OK。

## 验证状态（如实说明）

- **静态与 library：** `922` 处 patch（`0` 个废弃字符串，全部孤立 base caves
  已清理），`verify.py` 在 `5a138b27…` 与 package `7ed522b2…` 上 PASS，单元测试 OK。已落实
  `03.01.06` 相机黑屏的根因修复（`22-battery` `lane4_tick.S` 64 位指针截断与
  caller-saved 寄存器破坏；`12-open-gate` `0x06000E65` SNOR 视频死锁、N-RAW 6K OG
  `jt5` `10/12`、ProRes RAW 环 `0x24F8AC00`、AF 族 `w0` 保存；移除无效的 Z6III `0x2830`
  SPI 写入）。
- **QEMU：** `03.01.01`（`B-HWFIX3-r1`）已通过多状态 QEMU gates。
- **硬件 / admission / installation：** `03.01.01`（`B-HWFIX3-r1`）尚未在物理相机
  硬件上测试。此前 `03.01.03` 与 `03.01.06` 的硬件问题促成了上述 `B-HWFIX3-r1` 修复。QEMU
  不能证明录制、sensor timing、card bandwidth、相机更新准入（camera update admission）或刷机合格。

## 构建（快速开始）

仅需 Python 3 标准库，在 `tools/firmware/library/` 下运行：

```sh
python3 build.py --stock-package Z_f_0301.bin \
  --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
python3 verify.py --stock-eg eg2110_030100.bi \
  --image out/zf-c301-mod-03.01.01.eg.bin \
  --package out/Z_f_0301.bin \
  --stream zf-body-stream.bin --k8 zf-digest-suffix.bin
python3 tests/test_library.py   # 环境变量见 building.zh-CN.md
```

`out/Z_f_0301.bin` 放在卡根目录。`--stock-eg eg2110_030100.bi`
仅构建 EG image。完整命令、版本交替规则与卡 staging
安全：[构建](docs/building.zh-CN.md)。

## 功能（23 项，全部必需）

`tools/firmware/library/features/` 中每项功能一个文件；每个变更字节
恰由一项功能写入，副本只读取 stock，因此功能无法单独挑选。`20-dual-slot`（副卡槽视频）与
`24-black-level`（静态照片 black level）已完全移除。分组（按依赖顺序，供阅读）：

- 平台/语言（`00`–`01`）：`00-platform` Fenestra v2 core + `.01`/`.00` 版本交替、
  `01-language` 29 种菜单语言。
- 视频（`10`–`15`）：`10-video-core` Open Gate / ProRes core、`11-nraw` N-RAW 6K/4K、
  `12-open-gate` Open Gate rows/预览/回放/角标、`13-prores` ProRes 等级与 RAW stop、
  `14-video-quality` 视频质量/H.265 码率、`15-log` Log3G10/S-Log3。
- 静态照片（`16`–`19`）：`16-image-area` 8 种裁切（含 APS-H 与完整 `4:3` `5376×4032`
  photo-gated 拍摄）+ Auto DX、`17-burst` C15/C20/C25/C30 + RSF、`18-hplus-fps`
  14/15/16/17 fps + 12-bit H+/C15+、`19-pixel-shift` 机内像素偏移合成。
- 录制/显示/声音（`21`–`29`）：`21-desqueeze` 变形宽银幕反挤压、`22-battery`
  原生电量百分比 HUD、`23-log-nr` Log 下高 ISO 降噪、`25-video-orientation` 视频方向标签、
  `26-shutter-sound` 卡内快门音、`27-sub1s-interval` 亚秒级间隔定时、`28-localization`
  三语 + 29 语 mod 文本（含多态 `Video quality` 与实时 `Pixel shift merge` 状态）、
  `29-focal-length` [焦距显示](docs/features/focal-length.zh-CN.md)（Setup 菜单开关
  `焦距显示` / `焦距顯示` + LCD 与 EVF 照片实时取景焦距读数）。
- 共享（`30`–`32`）：`30-menus` 菜单/My Menu/图标、`31-settings` 设置存储与重置、
  `32-runtime` 共享运行时修复。

标题与哈希：[library.json](tools/firmware/library/library.json)、
[library README](tools/firmware/library/README.md)。

## 卡模块（与 baked features 分开）

Fenestra `.wlm` 模块（topscreen、afmodels、demo、hello）仍是独立的
卡模块；它们不是 baked firmware features，在卡上单独
staging。`zf-battery.wlm` 已 **retired（退役）**（battery HUD 已原生内置于
`22-battery`），`29-focal-length` 同样为固件原生功能——两者均不再需要 `.wlm` 模块。模块源码位于
`modules/` 下；本仓库不发布任何 `.wlm` 二进制或哈希。

## 旧路线（已取代）

旧的 toolkit 路线（`toolkit/patch.py` presets，如
`fenestra-v2-compose-final`，EG identity `03.01.02`）已是历史。它仍保留在
`toolkit/` 与 `presets/` 下，作为历史研究路线；它
**不是**当前默认路线。上面的 library 构建现在是**唯一**构建路线。

## 已知限制（要点）

- DX Open Gate `hw196` 窗口未经验证，且 `plan.aux`/`meta` 未克隆（DX32 主要硬件检查项）。
- FHD Open Gate 行已移除（`0x6155–59` 未用）。
- 快门音仅 Tier-1 固定读取 `A:\SHUTTER.WAV`（`<= 64 KiB` 48 kHz 16-bit 立体声 PCM；在机械快门释放 hook 验证前，`"All shutter modes"` 表现与默认 C15/C30 相同）。
- Library 中仍有 `988` 条 split-word `.text` 记录（构建输出逐字节一致）。
- `03.01.01` 已通过静态审计、`verify.py`、单元测试和多状态 QEMU gates，尚未在物理相机硬件上测试。

完整列表：[已知限制](docs/known-limits.zh-CN.md)。

## 文档

- [构建与主机测试](docs/building.zh-CN.md)
- [工作原理](docs/how-it-works.zh-CN.md)
- [已知限制](docs/known-limits.zh-CN.md)
- [Library README](tools/firmware/library/README.md)
- [Changelog](CHANGELOG.md)

## 致谢与许可证

见 [NOTICE.md](NOTICE.md)、[EXCEPTIONS.md](EXCEPTIONS.md) 与
`toolkit/NOTICE.md`。参考架构为 RdWing/z63patch、
XinmiaoZhao/NikonFirmwarePatch 与 WonderLantern/Fenestra。它们的 Z8/Z6III/ZR
常量不被复用作 Zf 常量。Stock Zf 数据从不存储：它在
构建时从你的文件复制。
