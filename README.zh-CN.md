<p align="right"><a href="README.md"><b>English</b></a> | 简体中文</p>

# Nikon Zf C 3.01 mods — 固件 03.01.06（B-HWFIX2-r1）

实验性离线构建器，面向 **Nikon Zf C 3.01** 固件。当前版本：
**03.01.06**（构建 `B-HWFIX2-r1`），由 zf-mods library
（`tools/firmware/library/build.py`）直接从你自己的 stock
`Z_f_0301.bin` 构建。一个构建包含全部功能（24 项功能），
不需要此前镜像的链条。见[构建](docs/building.zh-CN.md)、[工作原理](docs/how-it-works.zh-CN.md)
与[已知限制](docs/known-limits.zh-CN.md)。

> **状态：经静态验证的研究构建，未经相机认证。**
> 03.01.06 **尚未**刷入相机，也未在硬件上由团队测试；
> 该 package 仅 staging 在 developer card 上。本仓库中的任何 package
> 均未获刷机认证。在对相机做任何操作之前，先阅读[恢复](docs/RECOVERY.md)与
> [已知限制](docs/known-limits.zh-CN.md)。

本项目与 Nikon 无隶属关系，也未经 Nikon 背书或认可。使用风险自担。每项功能各自标注证据等级（source / static /
QEMU / hardware / admission / installation）；一个 artifact 上的结果不会
转移到另一个 artifact。

## 当前版本（03.01.06）

| 产物 | SHA-256 |
| --- | --- |
| Stock input `Z_f_0301.bin`（你自备的，107,820,261 B） | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| Mod EG image（03.01.06） | `69aa2e7132954d1f1fe57ba67238026a49c545f9a38e4be916ddb82af4556c16` |
| Mod package `Z_f_0301.bin`（03.01.06） | `94e8e2fb660d840c988bdc2eb64903cde59e6a8248e86c64cc0e272929cf4851` |
| Stock-restore package（03.01.07，escape hatch） | `b2dae73f03fe4a98f7abc15afdd5fe6138ef90f73b34c4734554c159a4492bf4` |

- 基础 stock EG `eg2110_030100.bi` 的 SHA-256 为
  `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8`。
- 使用你自己的 stock package 构建，私有 XOR stream 与 8-byte
  digest suffix 仅以 CLI 路径传入（`--stream` / `--k8`）。密钥材料、
  stock 固件和秘密信息从不进入本仓库——请自备你的
  stock 文件。
- Library：`tools/firmware/library/`——24 项功能（`library.json`），
  `verify.py` 在 reference image 上 PASS，unit tests OK。
- B-HWFIX2-r1 构建中记录了 789 处 patch（7 条 lane + settings + version），
  CRC-16/XMODEM 残差为 0，版本字符串为 `Ver.03.01.06`。

**在刷入任何 mod 构建之前**先完成 escape hatch：相机只
安装更高版本，因此先构建 stock-restore 03.01.07 package
（`build.py --restore-stock --version 03.01.07`）。见[构建](docs/building.zh-CN.md)。

## 验证状态（如实说明）

- **静态：**对修复前 image 的独立静态追踪：
  53 PASS / 1 blocking FAIL / 4 SKIP-CONFIRMED。唯一缺陷（lane-3 D02
  veneer tail 自环回其自身 hook，仅 RSF-menu 路径）已用
  2-word patch 修复，候选构建重新生成至 `69aa2e71…`，且 `audit_static.py`
  与 x30 返回地址审计在最终 EG 上重新运行均为 PASS。
- **QEMU：**在 D02 修复前的 image `a0608605…` 上，boot + shutter gates PASS（0 exceptions，已与 stock 对照）；
  D02 的差异仅限 RSF-menu，并已由静态追踪关闭。仅部分菜单巡检：Live View 干净（H+
  badge 正常渲染），Setup 菜单为 zh-TW 且无缺字方框；File Type
  子菜单与完整菜单巡检均未到达。
- **硬件 / admission / installation：**03.01.06 无。首次相机
  测试（03.01.03）在视频模式下死机，battery overlay 路径损坏；
  这些失败促成了 B-HWFIX2 的修复（x30-preservation audit、原生
  battery HUD）。QEMU 不能证明录制、sensor timing、card
  bandwidth、相机更新准入（camera update admission）或刷机合格。

## 构建（快速开始）

仅需 Python 3 标准库，在 `tools/firmware/library/` 下运行：

```sh
python3 build.py --stock-package Z_f_0301.bin \
  --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
python3 verify.py --stock-eg eg2110_030100.bi \
  --image out/zf-c301-mod-03.01.06.eg.bin \
  --package out/Z_f_0301.bin \
  --stream zf-body-stream.bin --k8 zf-digest-suffix.bin
python3 tests/test_library.py   # env vars in building.md
```

`out/Z_f_0301.bin` 放在卡根目录。`--stock-eg eg2110_030100.bi`
仅构建 EG image。完整命令、版本规则与卡 staging
安全：[构建](docs/building.zh-CN.md)。

## 功能（24 项，全部必需）

`tools/firmware/library/features/` 中每项功能一个文件；每个变更字节
恰由一项功能写入，副本只读取 stock，因此功能
无法单独挑选。分组（按依赖顺序，供阅读）：

- 平台/语言：`00-platform` Fenestra v2 core、`01-language` 全部菜单语言。
- 视频（`10`–`15`）：Open Gate / ProRes core、N-RAW 6K/4K、Open Gate rows、
  ProRes grades、视频质量/H.265 bitrate、Log3G10/S-Log3。
- 静态照片（`16`–`19`）：image areas/crops/DX、burst speeds、H+ fps/RAW depth、
  Pixel Shift merge。
- 录制/显示/声音（`20`–`28`）：副卡槽视频、变形宽银幕反挤压（anamorphic
  desqueeze）、原生 battery display、Log 中的 High-ISO NR、静态照片 black level、
  视频方向 tag、来自卡的 shutter sound、sub-1s interval timer、
  trilingual + 29-language mod texts。
- 共享（`30`–`32`）：菜单/My Menu/icons、settings 存储与重置、runtime fixes。

标题与哈希：[library.json](tools/firmware/library/library.json)、
[library README](tools/firmware/library/README.md)。

## 卡模块（与 baked features 分开）

Fenestra `.wlm` 模块（topscreen、afmodels、demo、hello）仍是独立的
卡模块；它们不是 baked firmware features，在卡上单独
staging。`zf-battery.wlm` 已 **retired（退役）**：battery HUD 已原生内置于
03.01.06 固件（`22-battery`），因此不再需要该模块（在
developer card 上它已被移至 `fw-backup/`）。模块源码位于
`modules/` 下；本仓库不发布任何 `.wlm` 二进制或哈希。

## 旧路线（已取代）

旧的 toolkit 路线（`toolkit/patch.py` presets，如
`fenestra-v2-compose-final`，EG identity `03.01.02`）已是历史。它仍保留在
`toolkit/` 与 `presets/` 下，作为历史研究路线；它
**不是**当前默认路线。上面的 library 构建现在是**唯一**构建路线。

## 已知限制（要点）

Backup slot 模式为 inert（无效）（菜单会保存该选择；录制仍为 stock
单卡槽——Overflow 与 Proxy recording 则有效）；DX Open Gate `hw196`
window 未经验证（unverified），且 `plan.aux`/`meta` 未克隆；FHD Open Gate 已移除（removed）；
4:3 静态照片 capture geometry 仍为 Movie-DX；shutter sound 仅 Tier-1
（SD 卡 WAV，无 "all modes"/picker）；BlackLevel SPI 寄存器 `0x2830`
在 IMX410 上未经验证。完整列表：[已知限制](docs/known-limits.zh-CN.md)。

## 文档

- [构建与主机测试](docs/building.zh-CN.md)
- [工作原理](docs/how-it-works.zh-CN.md)
- [已知限制](docs/known-limits.zh-CN.md)
- [恢复](docs/RECOVERY.md)
- [Library README](tools/firmware/library/README.md)
- [Changelog](CHANGELOG.md)

## 致谢与许可证

见 [NOTICE.md](NOTICE.md)、[EXCEPTIONS.md](EXCEPTIONS.md) 与
`toolkit/NOTICE.md`。参考架构为 RdWing/z63patch、
XinmiaoZhao/NikonFirmwarePatch 与 WonderLantern/Fenestra。它们的 Z8/Z6III/ZR
常量不被复用作 Zf 常量。Stock Zf 数据从不存储：它在
构建时从你的文件复制。
