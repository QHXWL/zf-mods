<p align="right"><a href="README.md">English</a> | <b>简体中文</b></p>

# 桌面应用

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](../docs/install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../docs/recovery.zh-CN.md) &nbsp;·&nbsp; [Mac 版](../docs/macos-app.zh-CN.md) &nbsp;·&nbsp; [Windows 版](../docs/windows-app.zh-CN.md) &nbsp;·&nbsp; [全部指南](../docs/README.md)

<p align="center"><img src="../docs/images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**只想安装 zf-mods？** 请从 [Releases](https://github.com/QHXWL/zf-mods/releases) 下载应用，并按照[安装指南](../docs/install-and-flash.zh-CN.md)操作。您不需要此文件夹。

此文件夹包含 `ZfFirmwareRepacker` 应用的源代码，面向 **`zf-mods v0.5.8-beta3`（Beta 预发布版）**，支持 40 项内置功能、9 个功能组（256 种组合）、7 个 AF 模型槽位（16 个可选变体）及可选 Wi-Fi 区域设定。

## 工作流程

1. **选择模组：** 打开或关闭 8 个可选功能组（`base-essentials` 始终包含，共 256 种零冲突组合）。可选的 **Wi-Fi 区域**（`44-wifi-region`）位于功能组列表下方，默认关闭。见[功能组与 AF 模型](../docs/modular-banks.zh-CN.md)。
2. **AF 模型：** 保留推荐的主体侦测数据，或按主体选择。
3. **准备**，然后有两种方式：
   - **USB SAPP 刷写（无需密钥）：** 顶部栏依次引导**准备 → 备份 → 构建 / 刷写**。只有第二次读取相机与备份逐字节一致后，才会出现最后一步。备份包含 BL、EG 和 SNOR，绝不写入引导程序。每次清除和写入都会确认两次。
   - **SD 卡固件构建（需要自己的密钥）：** 生成用于相机更新菜单的 `Z_f_0301.bin`。密钥绝不会被保存。

**工具 → 恢复**会写回已保存的固件（EG）。**工具 → 高级恢复**还会还原同一台相机的设置和校准数据（SNOR），并有单独的警告。两者都不备份，也不安装模组。**工具 → 检查文件（SHA-256）…** 可将任何文件与公布的值比较。

**一个文件夹：** 备份、`builds`、`temp` 和 `app-settings.json` 都保存在每次启动时选择的文件夹中，不会保存在电脑的其他位置。

**驱动器：** 除系统盘、软盘、CD/DVD、网络驱动器和磁盘映像外，所有驱动器都会列出。非 SD 卡的驱动器位于子菜单中。应用不会预先选择，每次选择都需要再次确认。

应用在 Mac 与 Windows 上外观一致，只有以下部分不同：

| | Mac | Windows |
| --- | --- | --- |
| 中文与日文字体 | 苹方、Hiragino | 微软雅黑、微软正黑体、Yu Gothic |
| **格式化存储卡…** | 格式化 SD 卡，也支持 USB 读卡器 | 打开 Windows 格式化窗口 |
| USB 端口 | `/dev/cu.usbmodem…` | `COM…` |
| USB 工具 | 内置 Python 与 `sapp` | 内置 Python 与 `sapp.exe` |

拉丁字母和数字使用内置字体 Inter（SIL Open Font License）与 Hack（MIT），许可文件位于 `embedded/licenses/`。

## 此文件夹的内容

| | |
| --- | --- |
| `crates/` | 用 Rust 编写的应用：共用核心、窗口界面和命令行 |
| `embedded/zf-mods-library.zfm` | 模组，以与尼康固件的差异形式保存 |
| `embedded/stock-repair.zlib` | 用于从已修改的备份重建尼康原厂固件的数据 |
| `embedded/sapp/` | USB 工具 |
| `scripts/` | 构建、打包与测试 |

如需自行构建应用，见[构建与分发](DESKTOP-RELEASES.md)。
