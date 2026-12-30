<p align="right"><a href="macos-app.md">English</a> | <b>简体中文</b></p>

# Mac 版应用

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

## 安装

需要配备 Apple 芯片的 Mac 和 macOS 13 或更高版本。没有适用于 Intel 处理器 Mac 的版本。**任何配备 Apple 芯片的 Mac 都够用**：应用不需要高性能显卡或处理器，占用内存也很少。已内置 Python 和全部工具。

1. 从 [Releases](https://github.com/QHXWL/zf-mods/releases) 下载 `ZfFirmwareRepacker-<版本>-macOS-arm64.zip`。
2. 在“终端”中检查 ZIP，并与发布页面上的 SHA-256 比较：

   ```sh
   shasum -a 256 ZfFirmwareRepacker-*-macOS-arm64.zip
   ```

3. 解压后，将 `ZfFirmwareRepacker.app` 移到**应用程序**。
4. 打开应用。它未经 Apple 公证，因此 macOS 首次会拦截。只有 SHA-256 正确时才继续：
   1. 关闭提示窗口。
   2. 打开**系统设置 → 隐私与安全性**，向下滚动到有关 `ZfFirmwareRepacker` 的一行。
   3. 点击**仍要打开**并确认。

   在 macOS 13 和 14 上，也可以右键点击应用并选择**打开**。

## Mac 上的不同之处

- **USB 端口：** 相机显示为 `/dev/cu.usbmodem…`。如果 macOS 询问是否允许配件连接，请点击**允许**。
- **格式化存储卡…** 将 SD 卡插槽或 USB 读卡器中的卡格式化为 FAT32 + MBR 分区表，Mac 无法读取的卡也可以。**工具 → 将存储卡格式化回 GPT…** 会改回 GPT + exFAT。SAPP 无法从 GPT 卡启动。
- USB 读卡器中的卡会列在**其他驱动器**下。应用绝不会格式化硬盘或 SSD。
- **关闭应用：** 传输期间，窗口关闭按钮、**Command+Q** 和程序坞中的**退出**都会确认两次。
- **睡眠：** 传输期间应用会让 Mac 保持唤醒。请让 MacBook 保持开盖并接通电源。

## 使用

1. 同意警告后，选择**一个文件夹**存放所有文件。请使用 Mac 或长期保留的硬盘上的文件夹，不要使用网络文件夹或存储卡。
2. 按顶部栏从左到右操作：**选择模组 → AF 模型 → 准备 → 备份 → 构建 / 刷写**。应用提供全部 **9 个内聚功能组（40 项功能，256 种零冲突组合）**、7 槽位 AF 模型（16 个可选变体）以及可选 **Wi-Fi 区域**开关。[安装指南](install-and-flash.zh-CN.md)为每一步配有图片。
3. 读取或写入期间，页面会显示实时日志和进度条。每写入一个区块，日志都会记录一行。
4. 写入后，应用会再次读取整个相机并进行比对，然后才显示**完成**。

## 应用保存的内容

所有内容都在您选择的文件夹中：

| 名称 | 内容 |
| --- | --- |
| `zf-nor-backup-…` | 备份：BL、EG、SNOR、完整副本、检查结果，以及说明每个文件用途的 `SHA256.json` |
| `zf-recovery-…` | 恢复操作的检查结果。这不是备份 |
| `builds` | 用于 SD 卡方式的更新文件，附带记录和校验值 |
| `WRITE-NOT-CONFIRMED.txt` | 仅在写入开始后、读回确认前存在 |
| `temp` | 临时副本，应用会自动删除 |
| `app-settings.json` | 语言、所选模组和文件位置，不含密钥 |

macOS 自身仍可能记录文件窗口的上次位置等信息。

## 更新或移除应用

- **更新：** 用新版（如 **`zf-mods v0.5.8-beta2（测试版）`**）替换“应用程序”中的旧版，然后重新选择原来的文件夹。备份不受影响。更新相机见[从旧版本更新](install-and-flash.zh-CN.md#从旧版本更新)。
- **移除：** 删除应用即可。它没有安装程序。请保留备份。
