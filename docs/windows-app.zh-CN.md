<p align="right"><a href="windows-app.md">English</a> | <b>简体中文</b></p>

# Windows 版应用

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

## 安装

需要 64 位 Windows 10 或 11，以及普通电脑处理器（x64）。没有适用于 ARM 版 Windows 的版本。根据程序文件，Windows 10 需要 1607 或更高版本，但这一最低版本未经测试。**性能较弱的普通电脑即可**：一个处理器核心就够，不需要独立显卡或大内存。已内置 Python 和全部工具。

1. 从 [Releases](https://github.com/QHXWL/zf-mods/releases) 下载 `ZfFirmwareRepacker-<版本>-Windows-x64.zip`。
2. 在 PowerShell 中检查 ZIP，并与发布页面上的 SHA-256 比较：

   ```powershell
   Get-FileHash .\ZfFirmwareRepacker-*-Windows-x64.zip
   ```

3. 将 ZIP **完整**解压到本地硬盘上的新文件夹。
4. 运行 `ZfFirmwareRepacker.exe`。请将 `zf-repacker.exe` 和 `sapp` 文件夹保留在它旁边。

应用没有签名，Windows 可能会提示发布者未知。只有 SHA-256 正确时才继续。

> [!NOTE]
> **`v0.5.8-beta3`（Beta 预发布版）仍待 Windows 电脑和真机测试。** 其 Windows 版本只在 Mac 上用 CrossOver（可运行 Windows 程序的软件）测试过：能够启动，所有页面均可正常阅读，构建的固件正确，并用模拟相机运行了自动测试。CrossOver 不是 Windows，USB 连接、存储卡格式化和正常的图形模式（Direct3D 12）未在其中测试。各版本的测试范围见[已知限制](known-limits.zh-CN.md)。
>
> v0.5.6 已在一台 Windows 11 电脑上用机主的 Zf 测试：多次备份和比较，**一次 3 个区块的写入**（之后相机启动和工作正常），以及随后**完整恢复尼康原版和一次完整安装**，各 341 个区块。每次写入后重新备份，内容逐字节正确。安装完成后相机正常启动，显示 03.01.02 版本和模组菜单；两次写入之间没有用尼康原版启动过相机。这些写入由应用自带的 USB 工具完成，而不是通过应用窗口。
>
> **尚未在 Windows 上测试：** 通过应用窗口或在拔出数据线的情况下写入真实相机；在真实相机上恢复设置；内置读卡器中的存储卡、OneDrive 和网络文件夹、远程桌面、内存为 4 GB 的电脑，以及使用尼康文件和密钥构建 SD 卡固件。

## Windows 上的不同之处

- **USB 端口：** 相机显示为 `COM…`。Windows 首次连接可能需要几秒。
- **格式化存储卡…** 会打开 Windows 的格式化窗口，仅限存储卡和 USB 驱动器，绝不用于内置驱动器。Windows 可能把内置读卡器中的卡报告为内置驱动器，这时请使用 Windows 的“磁盘管理”。请选择 **exFAT**。这不会更改 GPT 分区表，此类卡请先在“磁盘管理”中转换为**主引导记录（MBR）**。请勿在相机中格式化，见[存储卡](install-and-flash.zh-CN.md#存储卡选择格式化复制-sapp)。
- **工具 → 将存储卡格式化回 GPT…** 会打开 Windows 的“磁盘管理”并显示步骤。对于读卡器中的卡，Windows 可能会拒绝使用 GPT。
- **小屏幕：** 窗口最小可缩到 640 × 450。所有内容会缩小以适应窗口，不会被截掉。Mac 上也一样。
- **关闭应用：** 传输期间，窗口关闭按钮和 **Alt+F4** 都会确认两次。
- **旧电脑和远程桌面：** 应用需要 Direct3D 12，Windows 也提供软件实现，因此不需要独立显卡。如果窗口无法打开，应用现在会说明原因。
- **内存：** 应用及其工具同一时间只保留一份固件或闪存数据。在 Mac 上的测试中，合计最多约 0.5 GB。

## 使用

1. 同意警告后，选择**一个文件夹**存放所有文件。请使用本地硬盘上的文件夹，不要使用网络文件夹或存储卡。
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

Windows 自身仍可能记录文件窗口的上次位置等信息。

## 更新或移除应用

- **更新：** 将新版 ZIP 解压到**新的**文件夹，不要混用两个版本的文件。然后重新选择原来的文件夹。备份不受影响。更新相机见[从旧版本更新](install-and-flash.zh-CN.md#从旧版本更新)。
- **移除：** 删除应用即可。它没有安装程序。请保留备份。
