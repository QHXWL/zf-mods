<p align="right"><a href="modular-banks.md">English</a> | <b>简体中文</b></p>

# 功能组与 AF 模型

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

应用将全部 33 项模组分为若干组。**基础功能始终包含。** 其余八组可在第 1 步中任意组合，打开或关闭。所有组合都已在电脑上构建并检查。其中十一种已写入机主的 Zf 并回读核对。

## 功能组

| 应用中的名称 | 包含内容 | 命令行名称 |
| --- | --- | --- |
| **基础功能 + Fenestra** | **始终包含。** 29 种语言、电量百分比、焦距显示、像素位移合并、快门声、菜单、设置保存，以及用于存储卡模块的 Fenestra | `base-essentials` |
| **照片拍摄** | 新影像区域、自动 DX 裁切、裁切时保留完整 RAW、C15/C30 RAW、调用拍摄功能、更快的 H+、短间隔定时 | `photo-shooting` |
| **视频与 Log** | N-RAW、ProRes RAW、ProRes 422、片门全开、5.4K、H.265 码率、S-Log3 与 Log3G10、Log 降噪、变形镜头反挤压 | `video-log` |
| **对焦辅助** | 手动镜头辅助、对焦点颜色 | `focus-lens` |
| **操控与优化校准** | 云端优化校准、隐藏创意优化校准 1–20、删除按钮、AUTO 模式更多控制 | `controls-picctrl` |
| **快门保护** | 关机或更换镜头时关闭快门。相机中的两个开关默认关闭，需自行开启 | `shutter-shield` |
| **60 Hz 取景与 Z8 ID** | 照片 60 Hz 实时取景、Z8 镜头 ID。相机中的两个开关默认关闭，需自行开启 | `focus-spoof` |
| **QWERTY 键盘** | 所有字母输入框均使用 QWERTY 布局 | `qwerty-keyboard` |
| **AF 模型** | 更好的主体侦测。在应用的第 2 步中选择数据 | `af-models` |

**Wi-Fi 区域**不是功能组。它在功能组下方有单独的开关，默认关闭，**全部模组**也不包含它。请先阅读 [Wi-Fi 区域](features/wifi-region.zh-CN.md)。

## AF 模型

尼康固件包含七组主体侦测数据。在第 2 步中，可以为每一组选择尼康原厂数据或重新训练的数据。

| 槽位 | 主体 | 推荐 | 其他可选 | 作者 |
| :---: | --- | --- | --- | --- |
| 1 | 人物 | 优化版 | – | [YCX81](https://github.com/YCX81/expeed7-models) |
| 2 | 动物 | 优化版 | – | [YCX81](https://github.com/YCX81/expeed7-models) |
| 3 | 鸟类 | E7.5-preview | V4、V3 CAL、V3、V2 | [NNIIYYYX](https://github.com/NNIIYYYX/e7.5-preview)（E7.5）、[YCX81](https://github.com/YCX81/expeed7-models) |
| 4 | 交通工具 | 优化版 | CAL | [YCX81](https://github.com/YCX81/expeed7-models) |
| 5 | 飞机 | 优化版 | – | [YCX81](https://github.com/YCX81/expeed7-models) |
| 6 | 自动 · 动物 | V2 | V1、CAL | [YCX81](https://github.com/YCX81/expeed7-models) |
| 7 | 自动 · 交通工具和飞机 | V2 | V1、CAL | [YCX81](https://github.com/YCX81/expeed7-models) |

不确定时请保留推荐项。相机中没有开关：如需更换模型，请重新安装。见[更好的主体侦测](features/subject-models.zh-CN.md)。

## 各方式可以选择什么

| | 应用 · USB | 应用 · SD 卡 | [`scripts/merge.py`](building.zh-CN.md) |
| --- | :---: | :---: | :---: |
| 选择功能组 | ✅ | ✅ | 全部模组 |
| 选择 AF 模型 | ✅ | ✅ | 推荐模型 |

<details>
<summary><b>命令行选项</b></summary>

`scripts/sapp/zf_sapp_usb.py` 使用第一张表中的名称：

- `--banks all`、`--banks minimum`，或列表，例如 `--banks video-log,focus-lens`
- `--af slot=variant` 用于单个 AF 模型

</details>
