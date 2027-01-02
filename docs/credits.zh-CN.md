<p align="right"><a href="credits.md">English</a> | <b>简体中文</b></p>

# 致谢、许可与安全声明

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

## 安全与责任

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

- **有哪些保护：** 应用和 `scripts/merge.py` 会按大小和 SHA-256 检查每个输入文件。SD 卡文件只更改尼康五个固件部分中的一个。通过 USB 写入时，每个区块写入后都会回读并比较。
- **保护不了什么：** 如果相机无法启动，而您既没有 SAPP 存储卡也没有备份，可能只有尼康售后才能处理。
- **绝不写入：** 相机的启动代码（引导程序）。设置和出厂校准数据（SNOR）只会由单独的[高级恢复](recovery.zh-CN.md#高级恢复snor--eg)写入，并且只能来自同一台相机的备份。

## 致谢与许可

以下列出所有为 `zf-mods` 奠定基础的公开上游项目之完整致谢与许可声明（另见 [NOTICE.md](../NOTICE.md)）：

- **项目集成：** 由 **QHXWL** 构建。Copyright (C) 2026 QHXWL。采用 [CC BY-NC-SA 4.0](../LICENSE) 许可并附带[商业摄影例外许可](../EXCEPTIONS.md)。开发者说明见 [scripts/library/README.md](../scripts/library/README.md)。
- **Fenestra 运行时与 SDK：** [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra) 提供尼康 Zf `link81` 运行时、存储卡模块加载器与 SDK 设计（`CC BY-NC-SA 4.0` 附带商业摄影例外许可）。
- **免密钥 USB SAPP 直刷与恢复（`SAPPLED.BIN`）：** **AnyZcam** 的 [AnyZcam/ZFlashKit](https://github.com/AnyZcam/ZFlashKit)、[AnyZcam/ZFlashCore](https://github.com/AnyZcam/ZFlashCore) 与 [AnyZcam/ZFlashCli](https://github.com/AnyZcam/ZFlashCli)（CC BY-NC-SA 4.0）提供免密钥 USB SAPP 引导协议、`sapp` 命令行工具及官方 `v0.2.1`（`a4e9eb9`）`--dev-extract`（`PAYLOAD_DEV_EXTRACT=1`）构建版 `SAPPLED.BIN`（SHA-256 `f5e90f13be9b2013ad640a120ca506704381459377ed7a6ce532a9742629d2f5`，`324,028` 字节），内置于 `ZfFirmwareRepacker` 并随版本发布，支持快速单元差异 NOR 刷写（`nor-hash` `0x33` / `nor-push` `0x3a`）、128 MiB 完整备份与写后读回校验（`nor-pull` `0x34`）以及紧急恢复。
- **全系统仿真器：** [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) 提供实验性尼康 Zf QEMU 全系统仿真器，用于启动、菜单、显示与硬件安全验证。
- **EXPEED 7 固件与 Log 研究：** [RdWing/z63patch](https://github.com/RdWing/z63patch) 与 [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch) 为 EXPEED 7 视频、RAW 与 Log 工程、功能构想及文档提供了重要参考。
- **人脸优先 AF 参考（`50-face-priority`）：** **BCLWC** 的 [BCLWC/Z502-Patch](https://github.com/BCLWC/Z502-Patch) 为人脸优先 AF 的设计与实现提供了参考。
- **YCX81** 的 [YCX81/z8-extended](https://github.com/YCX81/z8-extended) 为单点 AF 主体侦测（`47-spaf-subject-detection`）与智能对焦微调（`51-ai-af`）提供了参考。`v0.5.8-beta3` 的人脸优先 AF（`50-face-priority`）与智能对焦微调第二阶段升级也参考了该项目。
- **默认鸟类（744）AF 权重（`E7.5-preview`）：** 基于 **Hayes** 重训的 EXPEED 7 鸟类检测权重 — [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview)（[CC BY-NC-SA 4.0](https://github.com/NNIIYYYX/e7.5-preview/blob/main/LICENSE)；原样嵌入尼康 Zf `C 3.01` NOR 744 槽位并在 `ZfFirmwareRepacker` 中提供选择）。
- **优化 EXPEED 7 主体识别权重：** 人物、动物、鸟类（`V4`/`V3_CAL`/`V3`/`V2`）、车辆、飞机、自动动物与自动车辆权重来自 **YCX81** 的 [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models)（CC BY-NC-SA 4.0，另附商业摄影许可；与 [QHXWL/zf-afmodels](https://github.com/QHXWL/zf-afmodels) 相同模型集）。
- **独立键盘参考仓库：** QWERTY 屏幕键盘亦曾以 [QHXWL/zf-keyboard](https://github.com/QHXWL/zf-keyboard) 独立发布。
- **独立性与免责声明：** 本项目与尼康公司、WonderLantern/Fenestra、AnyZcam、Sony、RED、Apple、Adobe 无任何关联，不含任何尼康固件、解密镜像或密钥材料，**按“原样”提供，不附带任何形式的担保**。另见[已知限制](known-limits.zh-CN.md)。
