<p align="right"><a href="install-and-flash.md">English</a> | <b>简体中文</b></p>

# 在尼康 Zf 上安装 zf-mods

[主页](../README.zh-CN.md) &nbsp;·&nbsp; **安装** &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **开始前必读。** 如不同意，请立即停止。
>
> - **保修和数据：** 此模组可能使保修失效并清除数据。所有内容按“原样”提供，不附带任何保证。本项目与尼康无关。
> - **AI 的错误可能在哪里：** 任何地方。相机模组、构建脚本、Mac 和 Windows 应用、USB 脚本、测试以及这些指南都由 AI 编写。相机固件没有公开文档，AI 可能理解有误。有些错误可能只在其他相机、镜头、存储卡或电脑上，或在很长时间之后才会出现。
> - **测试说明什么：** 测试只在模拟相机和机主的 Zf 上运行过，不能证明模组是安全的。请不要以为每一行都有人或专家检查过。
> - **您必须自己做什么：** 使用前先了解模组的原理。请阅读对应步骤的指南，不清楚时可以询问 AI 代理，但它们的回答也可能有错。没有任何说明是万无一失的。如果您无法判断风险，请不要安装此模组。
> - **如果出现问题：** 相机需要您自行修复，即使您按照每一步操作，或者问题由应用、指南或模组引起，也是如此。能提供的只有[恢复指南](recovery.zh-CN.md)，而且它不一定对您有效。请先备份，并在另一处再保存一份。
> - **Issue：** 您可以提交。请写明文件或页面以及版本，并描述错误。相机变砖的求助以及您自己造成的损坏会被移除。请勿发布备份文件、密钥、姓名或序列号。
> - **您自己的文件：** 如需构建固件文件，您需要使用自己的尼康文件和自己的密钥。请不要索取。
> - **来自其他项目的代码**列在[致谢](credits.zh-CN.md)中，适用其各自的条款。

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**本页内容：** [选择安装方式](#选择安装方式) · [开始之前](#开始之前) · [通过 USB 安装](#通过-usb-安装) · [更新](#从旧版本更新) · [遇到问题时](#遇到问题时) · [通过 SD 卡安装](#通过-sd-卡安装) · [参考资料](#参考资料)

## 选择安装方式

> 📘 **AnyZcam 文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [操作指南](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md)

| | USB 数据线（推荐） | SD 卡 |
| --- | --- | --- |
| **需要准备** | 本应用、一张 SD 卡、一根 USB-C 数据线 | 本应用、一张 SD 卡、尼康的 `Z_f_0301.bin` 和您自己的密钥 |
| **密钥** | 不需要 | 需要。本项目不提供密钥 |
| **备份** | 写入之前先备份并比对 | **没有备份** |
| **前往** | [通过 USB 安装](#通过-usb-安装) | [通过 SD 卡安装](#通过-sd-卡安装) |

## 开始之前

> 📘 **AnyZcam 文档（英文）：** [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [存储卡要求](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md#universal-requirements-all-verified-models) · [ZFlashKit 的存储卡工具](https://github.com/AnyZcam/cardtool#readme)

- [ ] 相机**完全正常**：能开机、拍照并显示菜单。如果不正常，请前往[恢复](recovery.zh-CN.md)。
- [ ] 相机运行尼康 **C 3.01**（**设定菜单 → 固件版本**）或较早的 zf-mods 版本，见[从旧版本更新](#从旧版本更新)。否则请先用尼康官方文件更新。（仅做备份时，任何有效的固件版本都可以。）
- [ ] 电脑为**配备 Apple 芯片的 Mac**（macOS 13 或更高版本），或 **64 位 Windows 10 或 11** 电脑。没有适用于 Intel 处理器 Mac 或 ARM 版 Windows 的版本。
- [ ] 模式拨盘位于 **P、S、A 或 M**。如果位于 AUTO，安装后 **d6 快门类型**可能显示“自动”，即使您之前选过其他类型。这时请重新选择。
- [ ] 电池（EN-EL15c）**已充满**。如果写入时断电，在完成恢复之前相机可能无法启动。
- [ ] USB-C 线**支持数据传输**，并直接连接电脑，不经过集线器。
- [ ] 准备一张 SD 卡，其中的照片和视频**已复制到电脑**。此卡将被清空。
- [ ] 电脑有 **2 GB** 可用空间。笔记本电脑请保持开盖并接通电源。
- [ ] 已删除[此列表](#需要删除的旧存储卡模块)中的旧 `zf-*.wlm` 存储卡模块。

**您的设定和照片：** 安装只写入固件。相机设定和校准数据会保留。只有您格式化的那张卡会被清空。

备份和比对会读取相机两遍，在机主的 Mac 上每遍约 41 秒。应用读取整个固件，**只写入有差异的区块**。首次安装 v0.5.5 的全部模组时，1,208 个区块中改写了 339 个，每个约需 1.5 秒，总共约 9 分钟。**`v0.5.8-beta3`（Beta 预发布版）仍待真机计时、写入与 Windows 电脑测试。**

---

## 通过 USB 安装

> 📘 **AnyZcam 文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [备份](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#6-backup-flow-card-files-vs-raw-nornand-boundary) · [读取和写入区块](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#4-nor-observation-backup-and-mutation-verbs)

相机会从 SD 卡启动一个名为 **SAPP** 的小型服务程序。模组从不更改相机自身的启动代码（引导程序），因此即使主固件无法运行，通常仍可再次启动 SAPP。

步骤编号与应用顶部栏一致：**1 选择模组 · 2 AF 模型 · 3 准备 · 4 备份 · 5 构建 / 刷写**。底部按钮也按使用顺序从左到右排列。**一开始没有“5 构建 / 刷写”。** 只有备份与相机比对一致后，它才会出现。

### 开始：所有文件放在一个文件夹

1. 从 [Releases](https://github.com/QHXWL/zf-mods/releases) 下载应用。将 ZIP 的 SHA-256 与发布页面比较：[Mac 上的方法](macos-app.zh-CN.md#安装) · [Windows 上的方法](windows-app.zh-CN.md#安装)。然后**完整**解压 ZIP。
   - **Mac：** 打开 `ZfFirmwareRepacker.app`。如果被 macOS 拦截，请打开**系统设置 → 隐私与安全性**，选择**仍要打开**。
   - **Windows：** 保持整个文件夹完整，运行 `ZfFirmwareRepacker.exe`。Windows 可能会提示发布者未知。
2. 阅读红色页面。同意后才能继续。
3. 选择**一个文件夹**，用于存放备份、构建、设置和临时文件。应用不会在电脑的其他位置保存任何内容。请使用电脑或长期保留的硬盘上的文件夹，**不要**使用存储卡，并且每次都选择同一个文件夹。

<p align="center"><img src="images/guide/01-folder.zh-CN.png" width="560" alt="“选择一个存放所有文件的文件夹”窗口，红色箭头指向“选择文件夹”按钮"></p>

### 1 和 2. 选择模组、AF 模型

打开或关闭各组模组。不确定时请保留推荐的 AF 模型。

### 3. 准备

#### 存储卡：选择、格式化、复制 SAPP

1. 在列表中点击您的 SD 卡。应用绝不会替您选择驱动器。其他驱动器隐藏在**其他驱动器，非 SD 卡**中。USB 读卡器中的卡也可能显示在那里。
2. 应用会再次确认。**请核对名称和容量**，因为接下来的步骤可能会清空该驱动器。

<p align="center"><img src="images/guide/02-drive.zh-CN.png" width="560" alt="“是这个驱动器吗？”，红色箭头指向“是，使用此驱动器”按钮"></p>

3. **格式化存储卡。这会清除卡上的所有内容。** 请先将照片复制到电脑。

> [!IMPORTANT]
> **此步骤请勿在相机中格式化存储卡。** 否则应用可能无法正确识别该卡，也无法向其中复制任何文件。请在电脑上格式化为 **exFAT**，并使用**主引导记录（MBR）**。

- **Mac，磁盘工具：** 选择**显示 → 显示所有设备**，选中存储卡本身（最上面一行，而不是下面的宗卷），点击**抹掉**。**格式**选择 **ExFAT**，**方案**选择**主引导记录**。
- **Windows，磁盘管理：** 右键点击**开始**，打开**磁盘管理**，根据容量找到您的卡。如果其属性的**卷**页面显示 **GUID 分区表（GPT）**，请删除卡上的卷，选择**转换成 MBR 磁盘**，然后**新建简单卷**，文件系统选择 **exFAT**。如果该卡已经是 MBR，在文件资源管理器中右键点击它，选择**格式化**，再选择 **exFAT** 即可。
- **在应用中：** **格式化存储卡…** 会确认两次。在 Mac 上，它可以将 SD 卡插槽或 USB 读卡器中不超过 2 TB 的 SD 卡格式化为 **FAT32 + MBR**（同样适用于 SAPP），之后会检查结果；在 Windows 上，它会打开 Windows 的格式化窗口（仅限存储卡和 USB 驱动器），请选择 **exFAT**。如果 Windows 把内置读卡器中的卡报告为内置驱动器，请使用“磁盘管理”。

**如果格式化失败，** 请先查阅电脑自带工具的使用方法，再用它完成格式化：Apple 的[磁盘工具](https://support.apple.com/zh-cn/guide/disk-utility/dskutl14079/mac)指南，或微软的[磁盘管理](https://learn.microsoft.com/zh-cn/windows-server/storage/disk-management/overview-of-disk-management)和 [GPT 与 MBR 转换](https://learn.microsoft.com/zh-cn/windows-server/storage/disk-management/change-disk-partition-scheme)指南。

格式化后请点击**刷新驱动器**，并重新选择该卡。

<p align="center"><img src="images/guide/03-format.zh-CN.png" width="760" alt="存储卡步骤，红色箭头指向“格式化存储卡”按钮"></p>

<p align="center"><img src="images/guide/04-format-last.zh-CN.png" width="560" alt="格式化前的黄色警告，红色箭头指向“删除并格式化”按钮"></p>

4. 点击**复制 SAPPLED.BIN…** 并确认两次。

<p align="center"><img src="images/guide/05-copy-sapp.zh-CN.png" width="760" alt="存储卡步骤，红色箭头指向“复制 SAPPLED.BIN”按钮"></p>

已经有 SAPP 卡？请点击**我已有 SAPP 卡**。没有可读取格式的卡在 Windows 和 Mac 上也会出现在列表中，请对它使用**格式化存储卡…**。

#### 连接：让相机进入 SAPP

1. 弹出存储卡，插入相机的 **SD 卡插槽**，不要用 microSD 插槽。
2. **关闭**相机。
3. 同时按住 **`i`、删除和 `OK`**，然后**开机**，继续按住 **2 至 5 秒**，再松开。
4. 屏幕**保持黑屏**，绿色存储卡指示灯**闪烁**。这是正常现象。
5. **在 30 秒内**连接 USB-C 线。超过时间后，SAPP 会以[代码 23](sapp-error-codes.zh-CN.md#错误代码) 停止，需要重新启动。如果 macOS 询问是否允许配件连接，请点击**允许**。Windows 首次连接可能需要几秒。
6. 点击**检查连接**。此操作只读取相机。

| 绿色存储卡指示灯 | 含义 |
| --- | --- |
| 快速闪烁 | SAPP 正在启动 |
| 闪 2 下后停顿 | 已就绪，请连接 USB-C |
| 闪 3 下后停顿 | 已连接，空闲 |
| 闪 5 下后停顿 | 正在工作，或刚连接。请等待，不要动电池 |
| 1 次长闪，然后多次短闪 | 错误代码。数一数短闪次数，并在 [SAPP：指示灯代码与错误](sapp-error-codes.zh-CN.md#错误代码) 中查找。如果信号重复出现，即可确认故障，此时可以[重新启动 SAPP](sapp-error-codes.zh-CN.md#重新启动-sapp还是保持开机) |
| 屏幕正常显示 | SAPP 未启动，见[遇到问题时](#遇到问题时) |

指示灯不会常亮。以上规律来自应用所含 SAPP 版本的源代码。何时重新启动 SAPP、何时保持开机，见[此表](sapp-error-codes.zh-CN.md#重新启动-sapp还是保持开机)。

<p align="center"><img src="images/guide/06-check-connection.zh-CN.png" width="760" alt="连接步骤，红色箭头指向“检查连接”按钮"></p>

### 4. 备份

#### 备份整个相机

应用会先询问相机是否正常。只有相机确实正常时，才点击**相机完全正常**。备份本身只读取相机。如果不正常，请点击**相机不正常 · 恢复**，并按[恢复指南](recovery.zh-CN.md)操作。

<p align="center"><img src="images/guide/07-camera-works.zh-CN.png" width="760" alt="“相机是否完全正常？”，红色箭头指向“相机完全正常”按钮"></p>

点击**立即备份**。应用会保存全部内容：引导程序（**BL**）、固件（**EG**）、设置和校准数据（**SNOR**），以及一份完整副本。

<p align="center"><img src="images/guide/08-back-up.zh-CN.png" width="760" alt="备份步骤，红色箭头指向“立即备份”按钮"></p>

读取或写入期间，页面会显示实时日志，下方是进度条。

<p align="center"><img src="images/guide/19-reading.zh-CN.png" width="760" alt="备份期间的实时日志和进度条"></p>

#### 验证备份

比对会自动开始。应用会再次读取整个相机，并与保存的文件**逐字节**比对，并检查保存的固件（EG）是否有效。134,217,728 个字节全部一致后，顶部栏会出现**5 构建 / 刷写**。

<p align="center"><img src="images/guide/10-verified.zh-CN.png" width="760" alt="比对成功后的验证备份步骤，红色箭头指向“下一步 · 构建 / 刷写”按钮"></p>

如果比对没有开始或中断，请点击**与相机比对**。

<p align="center"><img src="images/guide/09-verify.zh-CN.png" width="760" alt="验证备份步骤，红色箭头指向“与相机比对”按钮"></p>

如果两者**不**一致，请检查数据线，然后点击**重新备份**。

> [!IMPORTANT]
> 在相机仍为尼康原厂固件时所做的**第一份**备份，是恢复原厂最简单的方法。请将该文件夹复制到另一个硬盘，并且永远不要删除。点击**打开备份文件夹**即可看到它；该按钮在本页面和**工具**菜单中。

### 5. 构建 / 刷写

1. 应用会自动找到起始固件：优先使用含尼康原厂固件的备份，否则使用您刚才所做的备份。如需使用其他文件，请点击**选择其他文件…**，选择 C 3.01 备份中的 `nor-full-128m.bin`，其中可以已装有模组。尼康下载文件 `Z_f_0301.bin` 在此处**无法使用**，因为它已加密。
2. **相机显示的版本号：** 默认选择 `03.01.00`，与尼康的版本号相同；也可以选择 `03.01.02`。两者包含的模组相同，可以保持默认。应用始终只写入有差异的区块，并在写入后立即检查每个区块。
3. 点击**检查（不写入）**。应用会构建固件并与相机比较。显示**可以构建**，表示每处改动、其周围代码和每个跳转都已通过检查。

<p align="center"><img src="images/guide/11-check.zh-CN.png" width="760" alt="构建 / 刷写步骤，红色箭头指向“检查（不写入）”按钮"></p>

4. 点击**写入相机…**。

<p align="center"><img src="images/guide/12-write.zh-CN.png" width="760" alt="检查完成后的界面，红色箭头指向“写入相机”按钮"></p>

5. 阅读摘要，勾选复选框，再点击**继续**。

<p align="center"><img src="images/guide/13-confirm.zh-CN.png" width="560" alt="第一次确认，红色箭头指向“继续”按钮"></p>

6. 这是最后警告。只有接受风险时，才点击**立即写入相机**。

<p align="center"><img src="images/guide/14-last-warning.zh-CN.png" width="560" alt="最后警告，红色箭头指向“立即写入相机”按钮"></p>

<p align="center"><img src="images/guide/20-writing.zh-CN.png" width="760" alt="写入期间的实时日志和三条进度条"></p>

> [!WARNING]
> 在应用显示**完成**之前：请勿拔线、关闭相机、关闭应用或让电脑睡眠。
>
> 如果数据线还是松脱了，请**在 25 秒内**插回。如果是同一台相机，应用会继续。见[写入中途停止](recovery.zh-CN.md#写入中途停止)。
>
> 在此期间，其他按钮全部锁定。如果尝试关闭应用，它会确认两次。任何应用都无法阻止强制退出：此时写入会在后台继续，下次打开应用时会提示您该怎么做。

### 收尾

1. 拔下 USB-C。
2. **取出**电池再装回，把照片/视频拨杆拨到**照片**，然后**不按任何按钮**正常开机。
3. **安装成功了吗？** 打开**设定菜单**，查看是否有 **Fenestra**。每次模组安装都包含它。仅凭相机固件编号无法区分模组版本。从旧版本更新且安装了 `focus-lens` 功能组时，可在**自定义设定 → a 对焦 → 人脸优先AF**中查看是否有**识别灵敏度**和**自动更新**。其他设置见[菜单位置](menu-positions.zh-CN.md)。
4. 用于重要拍摄之前，请先测试相机：拍一张照片，录一段短视频，回放两者，用您的每支镜头对焦，再关机并开机一次。

以后想恢复尼康固件？见[恢复尼康固件](recovery.zh-CN.md#恢复尼康固件)。

`SAPPLED.BIN` 可以留在卡上。只有按住三个按钮开机时，相机才会启动它。请保留此卡作为**恢复卡**。格式化会删除 `SAPPLED.BIN`：请用另一张卡拍摄，或在需要恢复前重新复制 SAPP。

---

## 从旧版本更新

> 📘 **AnyZcam 文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [读取和写入区块](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#4-nor-observation-backup-and-mutation-verbs)

已经装有模组的相机同样可以使用。不需要尼康原厂固件，也不必先恢复原厂。安装尼康的固件文件会移除模组。

1. 下载新版应用，并选择与以前**相同的文件夹**。应用会记住您在 v0.5.6 中选择的模组。如果来自 v0.5.5 或更早版本，请重新选择。
2. 从 v0.5.1 至 v0.5.6 更新：如果**关机时关闭快门**已开启，请在更新前到设定菜单中将其关闭。它可能使相机在关机时再次启动一次（在模拟器中发现，尚未在相机上确认）。
3. 制作**新的备份**，并保留旧备份，尤其是第一份。
4. 按[通过 USB 安装](#通过-usb-安装)继续操作。

### v0.5.8-beta3 中的变化

`focus-lens` 功能组更新了[人脸优先AF](features/face-priority.zh-CN.md)与[智能对焦微调](features/ai-af.zh-CN.md)。如使用注册人脸功能，更新前请备份 SD 卡上的人脸库。beta3 可导入 FPG2、FPG1 和 Z5VG 人脸库，保存时使用 FPG3 格式。**自动更新默认关闭。** 四种跟踪风格与早期版本的修复见[更新日志](../CHANGELOG.md)。

- **v0.5.8 新增的 7 项功能**包括[在RAW中保存胶片颗粒](features/clean-nef-grain.zh-CN.md)（`45`）、[竖拍视频旋转](features/vertical-video.zh-CN.md)（`46`）、[单点AF侦测](features/spaf-subject-detection.zh-CN.md)（`47`）、[日期印记](features/date-stamp.zh-CN.md)（`48`，仅限 JPEG）、[双页 `i` 菜单](features/imenu-page2.zh-CN.md)（`49`，`f1`/`g1` 第 1/2 与第 2/2 页）、[人脸优先AF](features/face-priority.zh-CN.md)（`50`，注册人脸模式需单独提供 SD 模型权重），以及[智能对焦微调](features/ai-af.zh-CN.md)（`51`）。
- **自定义设定菜单布局更新：** `智能对焦微调` 位于 **`a3`** 正下方，`单点AF侦测` 与 `人脸优先AF` 位于 **`a8`** 正下方，**`a10 对焦点显示`** 下**仅**保留 **`对焦点颜色`**。大多数新增项目也可添加到**我的菜单**，例外项目见[菜单位置](menu-positions.zh-CN.md)。
- **重设所有设定**的重设表共 45 项（尼康原有 14 项，新增 31 项，含联动的 RAW 位深）。照片、视频和自定义设定菜单还可独立重设。v0.5.7 与 v0.5.8 的其他修复见[更新日志](../CHANGELOG.md)。
- **如从 v0.5.1–v0.5.6 升级：** **Log 的高ISO降噪**现为独立设置（初始为**关闭**）；**d6 快门类型**现在遵循界面显示值；**Z8 镜头机身 ID** 与**照片即时取景 60 Hz** 已从 `a12` 移至设定菜单“电池信息”正上方（保留旧设置）；请检查一次 **f2/g2** 的 Fn 与删除按钮；**HX/4:3/2.39:1/65:24 RAW** 始终保存为全尺寸 FX 兼容 NEF（约 31 MB）；加速 **H+ 无损 RAW** 采用 14 位容器（体积约大 27%）；**S-Log3/Log3G10** 色彩表已更新。
- 如需退回此前模组，打开**恢复**，选择安装 `v0.5.8-beta3` 当天标有**写入前**的备份。
- **恢复尼康固件或旧版本之前，** 请先完成[恢复尼康固件](recovery.zh-CN.md#恢复尼康固件)中的步骤。
- **仅限从 v0.3.0 升级：** 请检查一次**裁切时保留完整 RAW**（自 v0.3.1 起保存值含义相反）。
- **版本号：** `03.01.00` 与 `03.01.02` 不区分模组发行版本。

更多信息：[功能与菜单](features-and-menus.zh-CN.md) · [功能组与 AF 模型](modular-banks.zh-CN.md) · [已知限制](known-limits.zh-CN.md)。

### 应用如何检查您的文件

应用会识别起始文件，并用以下两种方式之一进行检查：

| 您的文件 | 检查 | 然后 |
| --- | --- | --- |
| **未修改的 C 3.01** | SHA-256 必须与尼康原厂完全一致 | 加入模组 |
| **含有模组** | 必须是已发布的 zf-mods 版本（SHA-256 已知），或校验和正确或已被擦除（相机自带的更新菜单可能会留下这种情况） | 应用从副本中移除模组，重建尼康原厂固件。只有其 SHA-256 与尼康原厂完全一致，才会加入新模组 |

- **自 v0.2.0 起公开发布的所有 zf-mods 版本都可以使用**，适用于任意模组和对焦模型组合。
- **其他作者的模组也可以使用**，前提是它们像 zf-mods 一样使用固件中的空白区域和少量改动（跳转）。
- 除您选择保留的 AF 模型外，不会残留旧模组的内容，并且只会写入有差异的区块。

### 来自他人的 AF 模型

如果相机中有并非来自 zf-mods 的 AF 模型，应用会显示警告。**您可以继续。** 请二选一：

| 选择 | 结果 |
| --- | --- |
| **用本应用的 AF 模型覆盖**（默认） | 应用写入您在第 2 步选择的模型。如果您在那里选择了尼康原厂模型，或未选择任何 AF 模型，则恢复尼康原厂模型 |
| **不改动** | 它将原样保留。zf-mods 作者未测试过该模型。其他模组照常安装。如果备份的校验和已被擦除，应用不会提供此选项，因为无法确定该模型是否完整 |

<p align="center"><img src="images/guide/21-af-model.zh-CN.png" width="760" alt="未知 AF 模型的警告，红色箭头指向“用本应用的 AF 模型覆盖”和“不改动”两个按钮"></p>

zf-mods 提供的模型如果后来被修改过，也会视为未知模型。整个过程不需要联网。

**如果无法恢复尼康原厂 AF 模型，** 应用不会写入任何内容，并会提示可行的方法：改选**不改动**（如果应用提供该选项）、先安装尼康 C 3.01，或选择含有原厂 C 3.01 EG 的文件。应用自带的 AF 模型以尼康原厂模型为基础，因此此时也无法写入。使用完整备份的所有测试中都没有出现过这种情况。

### 没有可用的 EG 文件

有些模组改动过多，损坏的文件也无法使用。此时应用不会写入任何内容，并会要求提供尼康原厂 C 3.01。有两种方法：

1. **重新安装尼康 C 3.01。** 如果您**没有 EG 文件，也没有密钥**，请使用此方法。只需要尼康官方更新文件和一张 SD 卡：请按[恢复尼康固件](recovery.zh-CN.md#恢复尼康固件)操作，然后重新开始[通过 USB 安装](#通过-usb-安装)。新的备份就是起始文件。
2. **选择含有原厂 C 3.01 EG 的文件：** `eg2110_030100.bi`，或在尼康原厂固件下所做备份中的 `nor-full-128m.bin`。只有 SHA-256 为以下值时应用才会接受：`0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8`。

电脑测试使用过往公开版本、机主 Zf 的真实已改备份，以及含有虚构模组和 AF 模型的测试文件。重建的固件与尼康原厂逐字节一致。在机主的 Zf 上，v0.5.5 模组的十一种选择和尼康原厂固件已相互覆盖写入，每次只写入有变化的区块。随后应用读回整个相机，每次都与构建的文件完全一致。`v0.5.8-beta3` 仍待真机写入与 Windows 电脑测试。

---

## 遇到问题时

> 📘 **AnyZcam 文档（英文）：** [错误表](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#8-error-taxonomy-and-handling-matrix) · [错误与恢复](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [USB 连接](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#1-device-discovery-transports-and-locking)

| 现象 | 处理方法 |
| --- | --- |
| 相机正常启动，没有进入 SAPP | 确认卡在 SD 卡插槽中，并在开机**之前**按住三个按钮。然后在电脑上将存储卡格式化为 exFAT + 主引导记录（MBR），重新复制 SAPP |
| 应用找不到相机 | 指示灯必须闪烁。更换数据线或端口，不用集线器，然后点击**刷新 USB SAPP 端口** |
| “USB 连接中断” | 应用已自动重试三次。请先看指示灯。闪 5 下时，请等待，不要动电池或数据线；如果数据线已经拔出，请插回。闪 2 下或 3 下时，请保持相机开机，将数据线直接插到电脑上（不用集线器），并点击**检查连接**。只有备份或检查中断时才重复此步骤，因为它们只读取数据。如果发生在写入过程中，请参阅[写入中途停止](recovery.zh-CN.md#写入中途停止) |
| “相机不再响应 USB”，或指示灯反复**一次长闪加多次短闪** | SAPP 遇到 USB 故障后会自行停止，不会自动恢复。短闪次数就是[错误代码](sapp-error-codes.zh-CN.md#错误代码)。每种信号的处理方法：[重新启动 SAPP，还是保持开机？](sapp-error-codes.zh-CN.md#重新启动-sapp还是保持开机)如果发生在写入过程中，请参阅[写入中途停止](recovery.zh-CN.md#写入中途停止) |
| “相机报告之前有一次闪存操作失败” | [重新启动 SAPP](sapp-error-codes.zh-CN.md#重新启动-sapp还是保持开机) 一次。只有尚未写入任何内容时，才重复此步骤。如果再次出现此消息，请不要对这台相机进行写入。对此本指南没有进一步的步骤 |
| “此卡上的 SAPP 无法读写单个区块” | 卡上是其他版本的 SAPP。请在第 3 步用**复制 SAPPLED.BIN…** 复制本应用自带的版本 |
| 提示发现多个 USB 端口 | 拔下其他 USB 设备，或点击相机对应的端口 |
| “另一个程序或仍在后台运行的写入正在使用相机的 USB 端口” | 关闭**其他**使用相机的程序。**本应用较早打开的窗口如果可能仍在写入，绝对不要中止它：** 请让相机保持开机，等到此消息不再出现。见[写入中途停止](recovery.zh-CN.md#写入中途停止) |
| 列表中没有存储卡、显示不正确，或无法向其中复制文件 | 在相机中格式化过的卡可能出现这种情况。请在电脑上格式化为 **exFAT** + **主引导记录（MBR）**，见[存储卡](#存储卡选择格式化复制-sapp)。然后点击**刷新驱动器**，并查看**其他驱动器，非 SD 卡** |
| 顶部栏没有**5 构建 / 刷写** | 备份与相机比对一致后才会出现。请完成第 4 步 |
| 备份与相机不一致 | 不要使用该备份。更换数据线或端口，然后点击**重新备份** |
| 未找到起始固件 | 选择 C 3.01 备份中的 `nor-full-128m.bin`。备份可以装有模组，前提是能从中重建尼康原厂固件；应用会检查这一点 |
| “需要尼康原厂 C 3.01” | 无法移除此文件中的模组，或文件已损坏。请[先安装尼康 C 3.01](#没有可用的-eg-文件)，或选择含有原厂 EG 的文件 |
| “无法恢复尼康原厂 AF 模型” | 改选**不改动**（如果应用提供该选项），先安装尼康 C 3.01，或选择含原厂 EG 的文件 |
| “没有向相机写入任何内容。” | 最后一次检查发现了差异，例如备份文件或相机内容发生了变化。下一行会说明原因，请重做其中提到的步骤 |
| “另一个应用副本……正在使用相机” | 同一时间只能有一项操作使用相机。请等另一项完成 |
| 文件夹名为 `INCOMPLETE-do-not-use-…` | 该备份失败，切勿使用其中的文件 |
| **写入未完成** | **请勿正常启动相机。** 除非指示灯显示[错误代码](sapp-error-codes.zh-CN.md#重新启动-sapp还是保持开机)，否则让 SAPP 保持开机。如果应用显示**重新检查**，请先点击它；否则点击**开始恢复**。见[恢复](recovery.zh-CN.md#写入中途停止) |
| **本应用的恢复失败** | 使用 [ZFlashKit 应用](recovery.zh-CN.md#用-zflashkit-恢复)。在此之前请让相机留在 SAPP 模式。高级恢复中断后，或设置可能有误时，不要使用：见[高级恢复](recovery.zh-CN.md#高级恢复snor--eg) |
| 安装后相机黑屏 | 请看存储卡指示灯。如果在闪烁，说明 SAPP 仍在运行：见[重新启动 SAPP，还是保持开机？](sapp-error-codes.zh-CN.md#重新启动-sapp还是保持开机)如果不亮，请取出电池几秒再装回，把拨杆拨到**照片**后开机。如果仍无法启动，请前往[恢复](recovery.zh-CN.md) |

---

## 通过 SD 卡安装

> 📘 **AnyZcam 文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

此方式使用相机自带的更新菜单。您需要尼康未修改的 `Z_f_0301.bin`（107,820,261 字节）和自己的密钥。**此方式不会备份相机。** 请先通过 USB 备份。

1. 选择模组，然后打开**3 准备**，选择**SD 卡固件构建**。应用会提示您先在第 **4 步“备份”** 中通过 USB 备份，至少备份 SNOR，因为其中保存着相机的设置和出厂校准数据。点击**前往备份（第 4 步）** 即可前往。如果相机尚未连接，请先准备存储卡并启动 SAPP。您也可以不备份直接继续。
2. 添加 `Z_f_0301.bin` 和密钥，然后点击**验证密钥**。密钥绝不会被保存。
3. 选择版本号。相机为尼康 `03.01.00` 时，通常选择 `03.01.02`。如果相机已显示 `03.01.02`，请选择更高的编号，例如 `03.01.03`。所有版本号包含的模组都相同。
4. 点击**构建固件**。如需一步完成复制，请选择并确认存储卡，按住**构建并复制到 SD 卡**按钮，并确认最后警告。
5. 如果自行复制，请将 `Z_f_0301.bin` 放在已在电脑上格式化为 exFAT + 主引导记录（MBR）的卡的根目录。在 Mac 上，如出现 `._Z_f_0301.bin`，请删除。
6. 充满电池，拔下 USB，插入存储卡。选择**设定菜单 → 固件版本 → 更新**，等待相机提示完成。在此之前，请勿关闭相机，也不要打开电池仓盖或存储卡仓盖。
7. 关闭相机，然后从卡上删除 `Z_f_0301.bin`。

---

## 检查文件（可选）

> 📘 **AnyZcam 文档（英文）：** [备份](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#6-backup-flow-card-files-vs-raw-nornand-boundary)

**工具 → 检查文件（SHA-256）…** 可显示任何文件的 SHA-256。粘贴公布的值即可比较。应用还能识别尼康原厂文件，并将备份文件与同一文件夹中的 `SHA256.json` 比较，该文件也说明了每个文件的用途。

<p align="center"><img src="images/guide/18-sha256.zh-CN.png" width="560" alt="SHA-256 窗口，红色箭头指向“选择文件”按钮"></p>

## 命令行

> 📘 **AnyZcam 文档（英文）：** [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [操作指南](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md) · [退出代码](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#23-process-exit-codes)

所有脚本都在 [`scripts/`](../scripts/README.md) 中，只需 Python 3。

```sh
python3 scripts/sapp/zf_sapp_usb.py stage-sappled /Volumes/<CARD>
python3 scripts/sapp/zf_sapp_usb.py probe
python3 scripts/sapp/zf_sapp_usb.py backup --backup-dir ~/Documents/ZfSappBackups
python3 scripts/sapp/zf_sapp_usb.py verify-backup --backup-session ~/Documents/ZfSappBackups/<BACKUP>
python3 scripts/sapp/zf_sapp_usb.py flash-eg --eg <target.eg.bin> --backup-dir ~/Documents/ZfSappBackups --backup-session ~/Documents/ZfSappBackups/<BACKUP>
```

最后一条命令只做检查，加上 `--apply` 才会写入。Windows 上也可以使用 `.\scripts\build-windows.ps1 -ProbeCamera` 和 `-BackupCamera C:\Backups\Zf`（必要时加上 `-ComPort COM3`）。

构建 SD 卡文件：`python3 scripts/merge.py Z_f_0301.bin --all --key-json /path/to/your-key.json`。见[构建](building.zh-CN.md)。

---

## 参考资料

> 📘 **AnyZcam 文档（英文）：** [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [受保护区域](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#71-nor-danger-unit-map)

### 存储卡要求

**推荐：在电脑上格式化为 exFAT + 主引导记录（MBR）。** 在向卡中复制 SAPP 或固件之前，请勿在相机中格式化。

- MBR 分区表、第一个分区、exFAT（FAT32 也可以）、512 字节扇区、不超过 2 TB。机主使用的卡为 MBR + exFAT。
- 最好把安装用的卡保留为恢复卡。如果要用它拍摄，请先格式化：在相机中，或用其他工具格式化为 exFAT。这会删除 `SAPPLED.BIN`。[像素位移合成](features/pixelshift.zh-CN.md)需要 exFAT 卡。
- 如果要让卡重新使用 GPT 分区表以便用于其他设备，请使用**工具 → 将存储卡格式化回 GPT…**（GPT + exFAT）。它会清除整张卡，并警告两次。如果失败，请在“磁盘工具”（**ExFAT**、**GUID 分区图**）或 Windows 的“磁盘管理”中完成。
- 使用 **GPT** 分区表时，相机会正常启动，且**没有任何提示**。有些电脑格式化时会创建 GPT。
- 录制新视频格式所需的存储卡速度远高于安装所需。见[存储卡速度](known-limits.zh-CN.md#存储卡速度)。
- 根目录中以 `SAPPLED` 开头、以 `.BIN` 结尾的文件只能有**一个**，否则相机可能启动错误的文件。

### 应用读取和写入的内容

| 相机闪存区域 | 备份 | 写入 |
| --- | :---: | :---: |
| 引导程序（区块 0–21） | 是 | **绝不** |
| 主固件，称为 **EG**（区块 22–1229） | 是 | 仅写入有变化的区块 |
| 设置与出厂校准，**SNOR**（区块 1230–2047 之内） | 是 | 安装模组时**绝不写入**。只有[高级恢复](recovery.zh-CN.md#高级恢复snor--eg)才会写入 |

1. **备份：** 读取全部 128 MiB，检查每次传输和保存的文件。
2. **验证：** 再次读取全部 128 MiB，逐字节比对。
3. **写入之前：** 让相机重新计算校验值，以便发现内容已变或连接了另一台相机。
4. **写入：** 每个 64 KiB 区块在写入前后都会检查。引导程序在代码中被禁止写入，应用中也没有相关选项。
5. **写入之后：** 再次读取全部 128 MiB，核对固件、引导程序和校准区域。

在电脑上，应用只写入您选择的文件夹：`zf-nor-backup-…`（备份）、`builds`、`temp` 和 `app-settings.json`。密钥绝不会被保存。macOS 和 Windows 自身仍可能记录文件窗口的上次位置等信息。

这些检查只能证明固件复制正确，不能证明固件运行良好。

### 需要删除的旧存储卡模块

请从卡上的 `FENESTRA` 文件夹删除以下文件，避免同一功能运行两次：

`zf-afmodels.wlm` · `zf-battery.wlm` · `zf-anamorphic.wlm` · `zf-crop.wlm` · `zf-burst.wlm` · `zf-nraw.wlm` · `zf-prores.wlm` · `zf-prores-raw.wlm` · `zf-log.wlm` · `zf-focus-spoof.wlm` · `zf-shutter-shield.wlm` · `zf-shield.wlm` · `zf-keyboard.wlm`

### 关于 SAPP

SAPP 由 [AnyZcam](https://github.com/AnyZcam) 制作，包括 [ZFlashKit](https://github.com/AnyZcam/ZFlashKit)、[ZFlashCore](https://github.com/AnyZcam/ZFlashCore) 和 [ZFlashCli](https://github.com/AnyZcam/ZFlashCli)，许可为 CC BY-NC-SA 4.0。它免费、非商业，仅供学习研究。这是独立项目，与尼康无关，不含尼康代码或密钥，使用相机自带的服务启动模式。其作者同样不提供任何保证，并提醒：写入失败可能使相机变砖，并可能使保修失效。

本应用中已包含成品文件，并会将它复制到卡上。

| 本应用所含的 SAPP | |
| --- | --- |
| 来源 | ZFlashCore v0.2.1，提交 [`a4e9eb9`](https://github.com/AnyZcam/ZFlashCore/tree/a4e9eb9)，未作修改 |
| 构建命令 | `python3 scripts/build.py --model zf --dev-extract`（已完成，仅供参考） |
| 文件 | `SAPPLED.BIN`，324,028 字节 |
| SHA-256 | `f5e90f13be9b2013ad640a120ca506704381459377ed7a6ce532a9742629d2f5` |
| 功能 | 读取整个闪存，并写入单个 64 KiB 区块。ZFlashKit 现成的 SAPP 做不到 |

简短摘要和构建的全部细节：[SAPP：指示灯代码与错误](sapp-error-codes.zh-CN.md)。
