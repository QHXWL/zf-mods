<p align="right"><a href="subject-models.md">English</a> | <b>简体中文</b></p>

# 优化的主体识别

**应用 → AF 模型 → 自定义优化 AF 模型**。请在构建前选择模型。选择**全部 7 项使用推荐模型**时，鸟类使用 **E7.5-preview**。相机会在尼康原有的主体识别模式下自动使用所选模型，机内没有模型选择菜单项。

[v0.5.8-beta3 (Beta Prerelease) 菜单位置](../menu-positions.zh-CN.md)

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> **状态** &nbsp;🟡 已构建并在模拟中检查。除默认鸟类模型外，同一组权重作为 [zf-afmodels](https://github.com/QHXWL/zf-afmodels) 卡模块已在机主的 Zf 上运行，自动模式识别保持流畅。写入固件后的版本尚未在相机上测试。

## 你能得到什么

相机自带的主体识别模型默认替换为 **Hayes** 的 [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview)（鸟类，CC BY-NC-SA 4.0）与 **YCX81** 的 [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models)（其余 6 个槽位）的组合：

| 检测器 | 默认使用的模型 | 来源 |
| --- | --- | --- |
| 人物 | `PCNNP700` 优化版 | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| 动物 | `PCNNP740` 优化版 | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| 鸟类 | `PCNNP744_E75_PREVIEW`（`E7.5-preview`） | [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview) |
| 车辆 | `PCNNP750` 优化版 | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| 飞机 | `PCNNP754` 优化版 | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| 自动模式：动物 | `QDATA_ANI` V2 | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| 自动模式：车辆与飞机 | `QDATA_VEH` V2 | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |

在应用中，可以为 7 个检测器分别选择模型，也可以选择尼康原厂模型。总共有 16 个模型，其中 5 个用于鸟类（`E7.5-preview`、`V4`、`V3_CAL`、`V3` 和 `V2`）。

默认的鸟类模型（`E7.5-preview`）有自己的许可：[NOTICE](../../NOTICE.md) 写明不允许商业使用。在应用中可以选择其他鸟类模型。

如需让全部槽位使用尼康原厂模型，请在构建前打开 **AF 模型**选项卡，选择**尼康原厂 AF（未修改）**。

## 工作原理

尼康把每个模型在主固件中只存一份，相机开机时把它复制到工作内存，并不校验模型字节。构建时把每个优化模型写在尼康模型的同一位置、同样大小，与 z8-modfusion 在 Z8 上的做法相同。两个自动模式检测器只改动权重区域，相机运行时写入的部分保持尼康原样。

## 说明

- 相机内没有开关。要恢复尼康模型，请安装不含此功能的更新或尼康原厂文件。
- 使用本固件时请从存储卡删除 `zf-afmodels.wlm`。该模块会发现模型已被改动，其“原厂”选项也无法恢复尼康模型。
- 致谢：鸟类 `E7.5-preview` 权重基于 **Hayes** 的 [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview)（CC BY-NC-SA 4.0；修改内容：重新封装写入尼康 Zf C 3.01 NOR 槽位并在图形工具中提供选择）。其余 6 个默认槽位与全部 15 个 YCX81 变体及测试由 **YCX81**（[YCX81/expeed7-models](https://github.com/YCX81/expeed7-models)，CC BY-NC-SA 4.0，另附商业摄影许可）提供。

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
