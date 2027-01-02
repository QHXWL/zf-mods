<p align="right"><a href="sapp-error-codes.md">English</a> | <b>简体中文</b></p>

# SAPP：指示灯代码与错误

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; **SAPP 代码** &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md#chinese)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

SAPP 是相机从存储卡启动的小程序。屏幕保持黑屏，因此**绿色存储卡指示灯**是唯一的状态提示。

> [!TIP]
> **确认故障后，可以安全地拔下 USB、取出电池并重新启动 SAPP。** 此时 SAPP 已停止，不再写入任何内容。负责启动 SAPP 的引导程序从不会被应用写入。两种例外见[下文](#重新启动-sapp还是保持开机)。

## 什么时候可以安全地拔线并重新启动？

> 📘 **AnyZcam 文档（英文）：** [错误与恢复](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [写入时断电](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#9-crash-recovery-awareness-power-cut-mid-write)

| | 情况 |
| --- | --- |
| ✅ **安全** | **已确认的故障：** 指示灯长闪 1 次，然后短闪 10 次或更多，并且您**至少连续两次**看到相同的信号 |
| ✅ **安全** | 应用显示**完成**（v0.5.5 中为回读验证完成）。可以正常启动相机 |
| ✅ **安全** | 备份或检查已停止，指示灯闪 2 下或 3 下。这些步骤只读取数据 |
| 🟡 **只能重新进入 SAPP** | 写入已停止，没有程序仍在写入，指示灯闪 2 下或 3 下 |
| ⏳ **先等待** | 不确定指示灯显示的是什么。请观察或拍摄一分钟 |
| ⛔ **不安全** | 指示灯**闪 5 下**，或应用仍显示进度 |
| ⛔ **绝对不要** | 应用显示**引导程序已改变**。见[下文](#引导程序已改变) |

如果写入尚未完成，“安全”是指重新启动并**进入 SAPP**，而不是正常启动。

## 重新启动 SAPP，还是保持开机？

> 📘 **AnyZcam 文档（英文）：** [错误与恢复](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

**重新启动 SAPP 的方法：** 拔下 USB，取出电池 10 秒，装入充满电的电池，然后按住 **`i`、删除键和 `OK`** 开机。中间不要正常启动相机。

> [!IMPORTANT]
> **两种例外，无论屏幕上还显示什么：**
> - **闪 5 下：** 请等待，不要动电池或数据线。
> - **应用提示过[引导程序已改变](#引导程序已改变)：** 绝对不要关闭相机、拔下 USB 或取出电池。

| 现象 | 处理方法 |
| --- | --- |
| **闪 5 下**，应用显示进度 | 🟢 **保持开机。** 正在工作，不要动电池或数据线 |
| 应用已关闭或电脑已休眠，指示灯**闪 5 下** | 🟢 **保持开机。** 相机可能仍在写入。等到变为闪 2 下或 3 下，再打开应用 |
| 写入停止后**闪 2 下或 3 下** | 🟢 **保持开机。** 检查数据线，然后按[写入中途停止](recovery.zh-CN.md#写入中途停止)操作 |
| “另一个程序或仍在后台运行的写入正在使用相机的 USB 端口” | 🟢 **保持开机。** 请等到此消息不再出现。切勿中止或关闭可能仍在写入的本应用副本 |
| “相机报告之前有一次闪存操作失败” | 🔄 按上述方法**重新启动 SAPP** 一次。只有尚未写入任何内容时，才重复此步骤。写入之后请使用[恢复](recovery.zh-CN.md#写入中途停止)。如果再次出现此消息，请不要对这台相机进行写入。对此本指南没有进一步的步骤 |
| 写入后，应用提示相机内容不一致 | 🟢 **保持开机。** 如果应用显示**重新检查**，请点击它，它只读取。如果再次发现差异，请点击**开始恢复**，并在关机前还原一个备份。如果没有**重新检查**，则表示固件以外的区域存在差异、设置可能有误，或之前进行的是[高级恢复](recovery.zh-CN.md#高级恢复snor--eg)：请点击**开始恢复**。如果应用要求两个文件，请选择固件和设置 |
| 反复出现 **1 次长闪，然后 10 次或更多短闪** | 🔄 **重新启动 SAPP。** 它已停止，不会自行恢复 |
| 1 次长闪加 26 次短闪，**只出现一次**，之后正常闪烁 | 🟢 **保持开机。** SAPP 无法读取存储卡，但仍在运行，USB 可用 |
| 指示灯**闪 2 下或 3 下**，但应用得不到响应（`no_hello`） | 先更换数据线或端口。仍无响应：🔄 **重新启动 SAPP**。如果闪 5 下，请保持开机并等待 |
| 数据线断开超过 30 秒 | 只有指示灯显示代码 23 时，才 🔄 **重新启动 SAPP**。闪 2 下或 3 下时，请保持开机并接上数据线 |
| 相机已关闭，或电池耗尽 | 🔄 装入充满电的电池，**重新启动 SAPP** |
| 其他长短闪组合，或完全不闪，且应用没有显示进度 | 请观察或拍摄指示灯一分钟。如果没有变化：🔄 **重新启动 SAPP** |

如果写入中途停止，请务必回到 **SAPP** 并完成[恢复](recovery.zh-CN.md#写入中途停止)，然后再正常启动相机。

## 引导程序已改变

> 📘 **AnyZcam 文档（英文）：** [引导程序的检查与修复](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#72-mandatory-post-write-boot-integrity-sweep) · [受保护区域](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#71-nor-danger-unit-map)

我们从未遇到过这种情况，应用也从不写入该区域。但应用在每次写入后都会检查引导程序，写入中断后也会检查，因为只有在这种情况下，重新启动会让问题更严重。如果相机不再响应，例如出现指示灯代码之后，就无法进行这项检查。

1. **让相机保持开机和连接。** 无论屏幕上还显示什么，都不要关机、不要拔下 USB、不要取出电池。只要 SAPP 还在运行，引导程序就仍可修复。
2. 防止电脑休眠，并保留备份文件夹。
3. 本应用没有写入引导程序的选项。父项目在其[开发者指南（英文）](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#72-mandatory-post-write-boot-integrity-sweep)中说明了如何检查，以及如何用 `nor-push` 逐个区块修复。您需要**这台**相机的备份中的 `nor-bootloader-0x00000000.bin`。只有完全理解每一步时才可以这样做。
4. 应用只显示这条警告，重新打开后也一样。只有情况属实时，才确认**引导程序已修复并检查过，或这是另一台相机**。

## 正常的指示灯信号

> 📘 **AnyZcam 文档（英文）：** [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme)

| 绿色指示灯 | 含义 |
| --- | --- |
| 快速闪烁 | SAPP 正在启动 |
| 闪 2 下后停顿 | 已就绪，请连接 USB-C |
| 闪 5 下后停顿 | 正在工作，或刚连接。请等待，不要动电池 |
| 闪 3 下后停顿 | 已连接，空闲 |

> [!IMPORTANT]
> **请在 30 秒内将相机连接到电脑。** 根据源代码，如果届时没有电脑建立连接，Zf 上的 SAPP 会以代码 23 停止。请先将数据线插到电脑上，指示灯一开始闪烁就插到相机上。

## 错误代码

> 📘 **AnyZcam 文档（英文）：** [USB 故障代码](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/payload/usb/usb.h#L24-L42) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme)

指示灯先**长闪 1 次，再短闪若干次**，并一直重复，直到取出电池。短闪的次数就是代码。用手机拍下指示灯，更容易数清。

除代码 26 外，出现以下任一代码时，SAPP 已经停止，**不再有写入在进行**。正在进行的写入会在当前步骤结束后停止，因此可能有一个 64 KiB 区块不完整。恢复时会重新写入该区块。

| 代码 | 源代码中的名称 | 含义 | 处理 |
| ---: | --- | --- | --- |
| 10 | `MEMORY` | USB 使用的内存区域不可用 | A |
| 11 | `GIC_ACTIVE` | 启动时已有 USB 信号处于活动状态 | A |
| 12 | `PHY_STALE` | USB 硬件的旧信号未清除 | A |
| 13 | `PHY_TIMEOUT` | USB 硬件没有响应 | A |
| 14 | `PHY_ACK` | USB 硬件没有接受确认 | A |
| 15 | `RESET` | USB 控制器未完成复位 | A |
| 16 | `HIBERNATION` | USB 控制器请求了不支持的休眠状态 | A |
| 17 | `COMMAND_TIMEOUT` | USB 控制器命令未按时完成 | B |
| 18 | `COMMAND_STATUS` | USB 控制器拒绝了命令 | B |
| 19 | `EVENT` | USB 控制器发送了无效事件 | B |
| 20 | `TRANSFER` | USB 传输以矛盾的状态结束 | B |
| 21 | `SPEED` | 电脑与相机协商出不支持的 USB 速度 | B |
| 22 | `CONTROLLER` | USB 控制器报告错误或溢出 | B |
| 23 | `ENUM_TIMEOUT` | 30 秒内没有电脑建立连接 | C |
| 24 | `END_TIMEOUT` | 已取消的传输未在 0.1 秒内结束 | B |
| 25 | `DISCONNECTED` | USB 连接已关闭，SAPP 需要重新启动 | B |
| 26 | – | 只显示一次：无法读取存储卡。**SAPP 继续运行** | D |
| 29 | `QUEUE` | USB 数据的接收缓冲区出错 | B |
| 30 | – | 相机的时钟计数器停止不动 | A |

名称来自 [ZFlashCore 的 USB 故障列表](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/payload/usb/usb.h#L24-L42)，与应用所含的 SAPP 版本完全对应。以下建议由本项目提供。如何重新启动，以及何时不能：[重新启动 SAPP，还是保持开机？](#重新启动-sapp还是保持开机)

- **A · 启动时：** 装入充满电的电池，重新启动 SAPP。如果再次出现相同代码，请从应用重新复制 `SAPPLED.BIN` 到卡上，再重新启动。
- **B · 连接期间：** 重新启动 SAPP。然后更换数据线，直接插到电脑上，不用集线器，并防止电脑休眠。重复此步骤。如果是写入中断，请改用[恢复](recovery.zh-CN.md#写入中途停止)。
- **C · 连接太晚：** 重新启动 SAPP，并在 30 秒内连接数据线。如果再次出现，请更换数据线或端口。没有数据线芯的充电线也会导致此代码。
- **D · 存储卡：** 可以继续使用 USB。如果之后 SAPP 出现异常，请在电脑上将存储卡格式化为 exFAT + 主引导记录（MBR），并重新复制 SAPP。

如果代码在同一位置出现两次，请停止并重新阅读[恢复指南](recovery.zh-CN.md)。写入未完成时，请勿正常启动相机。

## 电脑上的消息

> 📘 **AnyZcam 文档（英文）：** [退出代码](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#23-process-exit-codes) · [错误表](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#8-error-taxonomy-and-handling-matrix) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme)

应用会显示自己的文字。日志和命令行还会显示 `sapp` 工具的用语：

| 退出代码 | 用语 | 含义 | 处理方法 |
| ---: | --- | --- | --- |
| 0 | `OK` | 完成 | – |
| 1 | `ENGINE_ERROR`、`BAD_ARGS`、`BUSY`、`UNAVAILABLE`、`not_advertised` | 相机有响应，但拒绝或执行失败 | 查看下一行说明。出现 `not_advertised` 表示卡上是其他版本的 SAPP |
| 2 | – | 命令有误，或电脑无法使用某个文件 | 如果旁边有 `sent: false`，则没有发送任何内容。否则，如果当时正在写入，相机只写入了一半：请勿正常启动，请使用[恢复](recovery.zh-CN.md#写入中途停止) |
| 3 | `NO_FIN`、`link_lost` | USB 中途断开 | 除非指示灯显示代码，否则让 SAPP 保持开机。应用会检查已写入的内容 |
| 4 | `no_hello`、`busy`、超时 | 没有响应，或其他程序占用端口 | 见第一个表格 |
| 130 | – | 您已停止操作 | 如果当时正在写入，相机只写入了一半，并且没有检查引导程序：请勿正常启动，请使用[恢复](recovery.zh-CN.md#写入中途停止)。写入期间切勿按 Ctrl+C |

- `sent: false` 表示相机没有收到任何内容。
- `in_doubt: true` 表示写入命令已发送，但没有收到答复。切勿盲目重复。本应用会先重新读取该区块。

完整列表：ZFlashCore 的[退出代码](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#23-process-exit-codes)和[错误表](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#8-error-taxonomy-and-handling-matrix)。

## 本应用所含的 SAPP

> 📘 **AnyZcam 文档（英文）：** [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [开发者构建](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#1-confirming-a-dev-extract-build) · [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

本应用中已包含成品 `SAPPLED.BIN`，并会将它复制到卡上。下表说明它是如何制作的。

| | |
| --- | --- |
| 卡上的文件 | `SAPPLED.BIN`，324,028 字节 |
| SHA-256 | `f5e90f13be9b2013ad640a120ca506704381459377ed7a6ce532a9742629d2f5` |
| 来源 | [ZFlashCore](https://github.com/AnyZcam/ZFlashCore/tree/a4e9eb9) v0.2.1，提交 `a4e9eb9`，未作修改 |
| 构建命令 | `python3 scripts/build.py --model zf --dev-extract`（已完成，仅供参考） |
| 相机报告的版本 | `rev43 usb-shell Zf 2026-12-05 [ga4e9eb92 i7bb72d2f]` |
| 协议 | 通过 USB 串口的 SAP1，USB ID `1209:0001` |
| 启动 | SD 卡插槽，`i` + 删除键 + `OK`，第一个 MBR 分区，FAT32 或 exFAT |
| 闪存 | 128 MiB，共 2,048 个 64 KiB 区块 |
| 许可 | CC BY-NC-SA 4.0 |

**为什么不用 ZFlashKit 现成的 SAPP？** 那个版本用于插件，不能读取整个闪存，也不能写入单个区块。本应用两者都需要：用于完整备份，以及只写入有差异的区块。开发者构建（`--dev-extract`）增加了这些命令：

| 命令 | 本应用的用途 |
| --- | --- |
| `nor-pull` | 备份和第二次读取 |
| `nor-hash` | 由相机自行计算校验值 |
| `nor-push` | 写入一个 64 KiB 区块 |
| `nor-stat` | 查看闪存控制器状态 |

> [!WARNING]
> 开发者构建也能写入绝不能更改的区域，例如引导程序。**本应用会阻止这些操作，而单独使用的 `sapp` 工具只会要求确认。** 请勿试用它的 `nor-…` 命令。

## 上游文档摘要

> 📘 **AnyZcam 文档（英文）：** [操作指南](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md) · [开发者构建](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#1-confirming-a-dev-extract-build) · [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

SAPP 由 [AnyZcam](https://github.com/AnyZcam) 制作。以下是用我们自己的话写的简短摘要，请以链接页面为准。

| 页面 | 摘要 |
| --- | --- |
| [ZFlashKit](https://github.com/AnyZcam/ZFlashKit) | 安装和移除插件的免费应用。相机从卡上启动服务程序。不提供保证，并可能使相机变砖 |
| [ZFlashCore](https://github.com/AnyZcam/ZFlashCore) | SAPP 的源代码，以及在 Ubuntu 24.04 上的构建方法。不按按钮开机即可照常使用相机 |
| [ZFlashCli](https://github.com/AnyZcam/ZFlashCli) | 与 SAPP 通信的命令行工具 `sapp` |
| [启动 SAPP](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) | 各机型的存储卡、插槽和按钮。Zf：SD 卡插槽，`i` + 删除键 + `OK`。只读取第一个 MBR 分区，不支持 GPT。只能有一个 `SAPPLED*.BIN`。FAT32 在所有相机上均已验证，exFAT 仅在 ZR 上验证。机主的 Zf 也能从 exFAT 启动 |
| [操作指南](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) | 使用充满电的电池。连接中断后先查看状态，切勿盲目重复写入。写入失败后，在成功完成一次写入之前不要正常启动 |
| [程序集成指南](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#9-crash-recovery-awareness-power-cut-mid-write) | 退出代码和错误用语。写入时断电不会影响引导程序，因此相机可以再次启动 SAPP |
| [开发者指南](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#7-operational-dangers-and-mandatory-guardrails) | 开发者构建的命令及其危险。Zf 的区块 0–21（引导程序）和 1432–2047（校准数据）是危险区域。每次写入后、关机前，都要检查引导程序区域 |

本应用遵循这些规则：从不写入区块 0–21；只在高级恢复中写入校准数据；每次写入后读取整个闪存，并同时比较引导程序。

ZFlashKit 自带的 **Revert**（还原）只能识别用它安装的插件，无法撤销本项目的模组。请使用[恢复](recovery.zh-CN.md)。
