<p align="right"><a href="recovery.md">English</a> | <b>简体中文</b></p>

# 恢复尼康 Zf

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; **恢复** &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **开始前必读。** 如不同意，请立即停止。
>
> - **保修和数据：** 此模组可能使保修失效并清除数据。所有内容按“原样”提供，不附带任何保证。本项目与尼康无关。
> - **AI 的错误可能在哪里：** 任何地方。相机模组、构建脚本、Mac 和 Windows 应用、USB 脚本、测试以及这些指南都由 AI 编写。相机固件没有公开文档，AI 可能理解有误。有些错误可能只在其他相机、镜头、存储卡或电脑上，或在很长时间之后才会出现。
> - **测试说明什么：** 测试只在模拟相机和机主的 Zf 上运行过，不能证明模组是安全的。请不要以为每一行都有人或专家检查过。
> - **您必须自己做什么：** 使用前先了解模组的原理。请阅读对应步骤的指南，不清楚时可以询问 AI 代理，但它们的回答也可能有错。没有任何说明是万无一失的。如果您无法判断风险，请不要安装此模组。
> - **如果出现问题：** 相机需要您自行修复，即使您按照每一步操作，或者问题由应用、指南或模组引起，也是如此。能提供的只有本指南，而且它不一定对您有效。请先备份，并在另一处再保存一份。
> - **Issue：** 您可以提交。请写明文件或页面以及版本，并描述错误。相机变砖的求助以及您自己造成的损坏会被移除。请勿发布备份文件、密钥、姓名或序列号。
> - **您自己的文件：** 如需构建固件文件，您需要使用自己的尼康文件和自己的密钥。请不要索取。
> - **来自其他项目的代码**列在[致谢](credits.zh-CN.md)中，适用其各自的条款。

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

请不要着急。模组从不更改相机的引导程序，因此即使屏幕一直黑屏，通常仍可启动 SAPP 并写回可用的固件。

> [!IMPORTANT]
> **只有已经拥有备份或 EG 固件转储文件（来自本机，或来自固件版本相同的另一台 Zf）时，才能恢复。** 恢复不会备份，也不会安装模组。

> [!TIP]
> **如果本应用失败，请使用 [ZFlashKit 应用](#用-zflashkit-恢复)。** 在此之前请让相机留在 SAPP 模式；写入未完成时，不要正常启动相机。ZFlashKit 可以写回您保存的 `eg-live-before.bin`。

## 现在是什么情况？

> 📘 **AnyZcam 文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [错误与恢复](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [写入时断电](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#9-crash-recovery-awareness-power-cut-mid-write)

| 您的相机 | 前往 |
| --- | --- |
| 🔴 黑屏、死机或无法启动 | [相机无法启动](#相机无法启动) |
| 🟠 写入时应用或数据线中断 | [写入中途停止](#写入中途停止) |
| 🟠 指示灯长闪一次，然后多次短闪 | [SAPP：指示灯代码与错误](sapp-error-codes.zh-CN.md) |
| 🟢 工作正常，但想恢复尼康固件 | [恢复尼康固件](#恢复尼康固件) |
| 🔵 **本应用失败，或无法在您的电脑上运行** | [用 ZFlashKit 恢复](#用-zflashkit-恢复) |
| ⚪ 没有备份 | [没有原厂备份](#没有原厂备份) |

### 两条规则

1. **绝不写入引导程序。** `nor-bootloader…` 只是安全副本，应用没有写入它的选项。设置和校准数据（`snor-user…`）只属于您的相机，只有[高级恢复](#高级恢复snor--eg)才会写入。
2. **切勿删除备份。** 应用也从不删除备份。

---

## 相机无法启动

> 📘 **AnyZcam 文档（英文）：** [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [将 SAPP 放到卡上](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#5-card-deployment-and-payload-update-rules) · [错误与恢复](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery)

**写入中途停止了吗？** 那么请勿正常启动，请前往[写入中途停止](#写入中途停止)。

否则，先取出电池几秒，装回后不按任何按钮开机。如果仍无法启动：

### 1. 启动 SAPP

1. 使用**充满电**的电池。
2. 使用恢复卡。如果没有，请在应用中制作：**3 准备 → 存储卡**。此时相机无法格式化存储卡，请在电脑上格式化为 **exFAT** + **主引导记录（MBR）**，或使用应用中的**格式化存储卡…**。请参阅[存储卡要求](install-and-flash.zh-CN.md#存储卡要求)。
3. 将卡插入 **SD 卡插槽**，并**关闭**相机。
4. 按住 **`i`、删除和 `OK`** 并**开机**，继续按住 2 至 5 秒，再松开。
5. 屏幕保持黑屏，绿色存储卡指示灯闪烁。请**在 30 秒内**用 USB-C 直接连接电脑，否则 SAPP 会以[代码 23](sapp-error-codes.zh-CN.md#错误代码) 停止。

指示灯不闪，或长闪一次后多次短闪？请查看 [SAPP：指示灯代码与错误](sapp-error-codes.zh-CN.md)和[遇到问题时](install-and-flash.zh-CN.md#遇到问题时)。

### 2. 写回可用的固件

1. 选择**工具 → 恢复 · 还原固件（EG）…**。它只还原固件。棕色横幅**恢复模式**表示当前不是普通安装，点击右上角的 **← 返回普通模式**即可返回。在**准备 → 连接**中点击**检查连接**。
2. 选择固件：
   - **选择备份的 EG…** 会列出已保存的备份。要恢复尼康固件，请选择标有**原厂**的条目；也可选择某个正常版本的**写入前**条目。
   - **选择 EG / NOR 文件…** 可打开文件：备份文件夹中的 `nor-full-128m.bin` 或 `eg-live-before.bin`，或原厂 EG。
   - 如果文件中装有模组，应用会询问要写回哪一种：**此版本（含模组）**，或**从中重建的尼康原厂固件**。选择后者时，应用会从副本中移除模组，并确认 SHA-256 与尼康原厂完全一致。
   - 只有应用从相机读取、位于其备份文件夹且旁边有回执的文件，才会提供**此版本（含模组）**。其他装有模组的文件（例如构建文件）只能写回尼康原厂固件。恢复模式绝不会安装模组。

<p align="center"><img src="images/guide/15-recovery.zh-CN.png" width="760" alt="恢复页面，红色箭头指向“选择 EG / NOR 文件”按钮"></p>

   可用**检查其 SHA-256（可选）** 核对文件。

3. 点击**检查（不写入）**。应用会检查文件，读取相机一遍并进行比较，不写入任何内容。
4. 点击**恢复到相机…**，阅读摘要，勾选复选框，点击**继续**。
5. **这个备份能正常使用吗？** 应用会询问此问题，因为它能检查文件是否完整，却无法检查相机用它能否正常工作。只有相机曾用此固件正常工作时才确认。不确定？点击**选择其他备份**，改选标有**原厂**的备份。

<p align="center"><img src="images/guide/22-backup-works.zh-CN.png" width="560" alt="“这个备份能正常使用吗？”的提问，红色箭头指向“是，能正常使用”按钮"></p>

6. 在最后警告中点击**立即恢复到相机**。
7. 写入后，应用会再次读取相机并逐字节比对。请等待应用显示**完成**。在此之前请勿断开任何连接。

### 3. 重新启动

拔下 USB-C，取出电池再装回，不按任何按钮开机。在**设定菜单 → 固件版本**中确认版本。

---

## 写入中途停止

> 📘 **AnyZcam 文档（英文）：** [错误与恢复](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#9-mutation-protocol-error-handling-and-recovery) · [写入时断电](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUI-INTEGRATION.md#9-crash-recovery-awareness-power-cut-mid-write) · [USB 故障代码](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/payload/usb/usb.h#L24-L42)

相机中可能同时存在新旧固件的部分内容。这可以修复。

**只是 USB 线松脱了？** 在安装或恢复期间，请**在 25 秒内**插回。应用会重新找到相机（换一个 USB 插口也可以），确认是同一台相机后继续。超过这一时间，应用会停止并显示消息，这时请重新启动 SAPP，再运行一次该操作。已经写入的区块会被跳过。如果连接的是另一台相机，或应用无法判断是否为同一台，它会停止，不再写入任何内容。应用会尝试几次。备份或比较只有插回**同一个** USB 插口才会继续。

**备份文件夹所在的驱动器断开了？** 应用在开始写入前已把整个备份读入内存并检查过，会在没有该驱动器的情况下完成写入，最后用校验和比较相机，并提示这次检查没有保存文件。如果写入仍然停止，请重新连接该驱动器，再运行一次该操作。

> [!TIP]
> **确认故障后，可以安全地拔下 USB、取出电池并重新进入 SAPP。** “确认”是指：至少连续两次看到一次长闪加多次短闪。指示灯闪 5 下时**不**安全。见[什么时候可以安全地拔线并重新启动？](sapp-error-codes.zh-CN.md#什么时候可以安全地拔线并重新启动)
>
> 应用从不写入引导程序，而且相机在使用主固件之前就会检查三个按钮。这一结论来自机主的 Zf 的代码和 SAPP 制作者的说明，尚未在真正写入一半的相机上试过。

1. **请勿正常启动相机。**
2. **查看绿色指示灯**，找到对应的情况：

| 绿色指示灯或消息 | SAPP | 处理方法 |
| --- | --- | --- |
| **闪 5 下**后停顿 | 🟢 保持开机 | 仍在工作。请等待，不要动电池 |
| **闪 2 下或 3 下**后停顿 | 🟢 保持开机 | 将数据线直接插到电脑上，不用集线器，然后从第 3 点继续 |
| **1 次长闪加 17 次短闪**（18–22、24、25、29 同理） | 🔄 重新启动 | SAPP 因 USB 故障而停止，已不再写入 |
| **1 次长闪加 23 次短闪** | 🔄 重新启动 | 30 秒内没有连接电脑。请尽早连接数据线 |
| **1 次长闪加 10–16 或 30 次短闪** | 🔄 重新启动 | SAPP 无法启动 USB。请使用充满电的电池 |
| `no_hello`，或“相机不再响应 USB” | 🔄 重新启动 | 如果指示灯正常，请先更换数据线或端口 |
| 相机已关闭，或电池耗尽 | 🔄 重新启动 | 使用充满电的电池 |
| “另一个程序或仍在后台运行的写入正在使用相机的 USB 端口” | 🟢 保持开机 | 窗口关闭后，写入可能仍在后台继续。请等待几分钟 |

   **重新启动 SAPP 的方法：** 拔下 USB，取出电池 10 秒，装入**充满电**的电池，然后再次[启动 SAPP](#1-启动-sapp)。全部代码见 [SAPP：指示灯代码与错误](sapp-error-codes.zh-CN.md)。

3. 如果已关闭应用，请重新打开并选择同一个文件夹。应用会显示**上次写入未确认**。
4. **看到“重新检查”了吗？** 这表示所有区块都已写入，只差最后一次比较。点击它，连接相机，然后运行**检查（不写入）**。这一步只读取。显示**完成**即表示新固件完整。
5. 否则点击**开始恢复**，或选择**工具 → 恢复 · 还原固件（EG）…**。选择中断的那次操作的**写入前**条目，然后从第 3 步开始执行[写回可用的固件](#2-写回可用的固件)。

如果再次停止，请从第 2 点重复。已经正确的区块会被跳过。**如果本应用再次失败，请使用 [ZFlashKit](#用-zflashkit-恢复)。**

### 常见问题

**我的相机变砖了吗？**<br>
在 SAPP 中黑屏是正常的，指示灯代码只表示 SAPP 已停止。只要 SAPP 能启动，并且您有可用的备份，就可以重新写入固件。

**已经写入了多少个区块？**<br>
您不需要知道。恢复会比较全部 1,208 个固件区块，只写入有差异的部分。

**可以正常开机看看能不能用吗？**<br>
写入未完成时不可以。请先完成恢复。

**电脑上仍能看到 USB 端口，SAPP 还在运行吗？**<br>
不一定。SAPP 停止后，端口可能仍然可见。请以指示灯为准。

**我的设置和校准数据丢失了吗？**<br>
没有。安装和普通恢复只写入固件区域。写入后，应用还会比较其他区域。

**现在需要重新备份吗？**<br>
不需要。写入一半的相机备份不能用于恢复。请保留写入前的备份，并复制到另一个位置。

**可以使用 v0.5.5 的备份吗？**<br>
可以。v0.5.6 会列出 v0.5.5 的备份文件夹，并能用它们恢复。已使用 v0.5.5 自己的备份代码和写入一半的模拟相机进行测试：固件逐字节恢复。

### 在 v0.5.5 中恢复

应用 v0.5.5 的界面不同，但启动 SAPP 的方法相同。

1. 打开 **3 安装**，选择 **SAPP USB**，点击顶部的**恢复**。
2. 在**恢复来源**下点击**选择备份的 EG…**，选择**写入前 · 原厂**；或选择 EG / NOR 文件。
3. 点击**检测相机**，然后点击**恢复预检**。它会新建一个备份，不会写入。
4. 点击**确认恢复…**，勾选复选框，然后点击**立即恢复 EG**。等待回读验证完成。

v0.5.5 的指南说指示灯会常亮，这是错误的：它会闪烁，见[指示灯表](sapp-error-codes.zh-CN.md#正常的指示灯信号)。

---

## 用 ZFlashKit 恢复

> 📘 **AnyZcam 文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [下载 ZFlashKit](https://github.com/AnyZcam/ZFlashKit/releases) · [用 ZFlashCore 刷写](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#8-the-flash-verb-contract-eg-li-both---check---force) · [启动 SAPP：按钮、插槽、存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md)

[ZFlashKit](https://github.com/AnyZcam/ZFlashKit) 是我们的**上游父项目** AnyZcam 的应用，zf-mods 的 USB 部分就建立在它之上。**如果本应用失败**或无法在您的电脑上运行，请使用它。它也能写回已保存的固件。它支持 macOS 12 或更高版本以及 Windows 11。

为此您不需要使用本应用，也不需要新的固件文件。在 ZFlashKit 应用中直接选择您保存的 `eg-live-before.bin` 即可。

> [!NOTE]
> 本节依据 ZFlashKit 0.2.2 和 ZFlashCore 0.2.1 的源代码写成，我们**没有**在相机上试过这种方法。AnyZcam 自己的警告和条款同样适用。

**您需要**备份文件夹中的 `eg-live-before.bin`：本应用标为**原厂**的那一份，或某个正常版本的备份。

1. 从 [anyz.cam](https://anyz.cam) 或其[发布页面](https://github.com/AnyZcam/ZFlashKit/releases)下载 ZFlashKit。
2. 按照它的设置步骤操作，选择 **Zf**。它会准备存储卡，把自己的 SAPP 复制到卡上，并显示需要按住的按钮。将卡插入 **SD 卡插槽**，并使用充满电的电池。

   **相机仍在用本应用的卡运行 SAPP？** 请等到指示灯不再闪 5 下，然后拔下 USB，取出电池，更换存储卡，再按住按钮重新启动 SAPP。这样做是安全的，因为中间不会启动正常固件。唯一的例外：应用显示[引导程序已改变](sapp-error-codes.zh-CN.md#引导程序已改变)。

3. 相机连接后，在左侧**固件**下选择**刷写**。
4. 在**主固件（EG）** 处选择您的 `eg-live-before.bin`。**NAND 固件（LI）留空**。
5. 点击**开始刷写**，等待显示**固件已写入**。期间不要动电池和数据线。
6. 拔下 USB，取出电池再装回，不按任何按钮开机。

| 须知 | |
| --- | --- |
| 它会拒绝的文件 | `nor-full-128m.bin`（整个闪存）和尼康加密的 `Z_f_0301.bin` |
| 切勿选择的文件 | `snor-user…` 和 `nor-bootloader…` |
| ZFlashKit 的**卸载** | 只移除用 ZFlashKit 安装的插件，不会移除 zf-mods |
| 不做备份 | ZFlashKit 不制作完整备份。请保留您已有的备份 |
| 引导程序 | ZFlashKit 同样从不写入 |
| 回到本应用 | 请从本应用重新复制 `SAPPLED.BIN` 到卡上。ZFlashKit 的 SAPP 不能读取整个闪存 |

**它自己的文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [命令行刷写步骤](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md) · [启动按钮与存储卡](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/SAPP-ENTRY-MATRIX.md) · [命令行工具 ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme)

---

## 高级恢复（SNOR + EG）

> 📘 **AnyZcam 文档（英文）：** [受保护区域](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#71-nor-danger-unit-map) · [读取和写入区块](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#4-nor-observation-backup-and-mutation-verbs)

仅在普通恢复无效时使用，例如设置区域已损坏。它会写入固件，**并且**写入设置和出厂校准数据。

> [!CAUTION]
> SNOR 保存着**某一台相机**专属的校准数据。使用另一台相机的数据或损坏的文件，可能会使相机变砖。您需要一份在**这台相机**正常工作时制作的备份。

1. 选择**工具 → 高级恢复（SNOR + EG）…**。阅读红色警告，勾选复选框，点击**继续**。

<p align="center"><img src="images/guide/16-snor-caution.zh-CN.png" width="560" alt="高级恢复前的警告，红色箭头指向“普通恢复”按钮"></p>

2. 按[启动 SAPP](#1-启动-sapp)的说明启动 SAPP 并连接相机。
3. 先选择固件，再选择设置。**使用同一备份中的 SNOR** 会从同一文件夹中取用两者。

<p align="center"><img src="images/guide/17-snor.zh-CN.png" width="760" alt="高级恢复页面，红色箭头指向“选择 SNOR / NOR 文件”按钮"></p>

4. 点击**检查（不写入）**，然后点击**恢复到相机…**。依次确认摘要、备份能正常使用，以及最后警告。

应用会将 SNOR 文件与相机比较。机主 Zf 在三周内的九份备份和一份更早的转储，616 个区块中至少有 578 个一致。如果一致的区块少于 500 个，应用会拒绝该文件，因为它看起来来自另一台相机。本应用的 SNOR 恢复仅在模拟相机上测试过。

---

## 恢复尼康固件

> 📘 **AnyZcam 文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [用 ZFlashCore 刷写](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#8-the-flash-verb-contract-eg-li-both---check---force)

**通过 USB：** 按[写回可用的固件](#2-写回可用的固件)操作，选择标有**原厂**的条目。没有该条目？选择任意装有模组的备份，再选择**从中重建的尼康原厂固件**。

**通过 SD 卡（相机必须仍能启动）：**

1. 将尼康未修改的 `Z_f_0301.bin`（107,820,261 字节）放在已在电脑上格式化为 exFAT + 主引导记录（MBR）的卡的根目录。在 Mac 上，如出现 `._Z_f_0301.bin`，请删除。
2. 充满电池，拔下 USB，插入存储卡。
3. 选择**设定菜单 → 固件版本 → 更新**，等待相机提示完成。

机主的 Zf 接受过版本号较低的构建。通过此菜单恢复尼康原始文件尚未测试。如果您的相机拒绝该文件，请使用 USB。

**恢复之前，** 请将**影像区域**设为 FX、**视频文件类型**设为 H.264 或 H.265，然后正常关机。尼康固件不支持新增的影像区域、ProRes 和 RAW 视频，但您上次的选择仍会保留。已经恢复了？开机前请先将拨杆拨到**照片**，然后选择**设定菜单 → 重设所有设定**。如果屏幕一直是黑的，或相机不断重启，请取出电池，将拨杆拨到照片后再试。如果仍保存着 RAW 视频，拨杆在视频位置开机可能会导致无限重启。有一位 Zf 用户在存储卡上使用 RAW 视频模块时报告过这种情况。此建议尚未在我们的相机上测试。

---

## 没有原厂备份

> 📘 **AnyZcam 文档（英文）：** [ZFlashKit](https://github.com/AnyZcam/ZFlashKit#readme) · [备份](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-PRODUCTION.md#6-backup-flow-card-files-vs-raw-nornand-boundary)

- 在备份文件夹（**工具 → 打开备份文件夹**）和其他硬盘中查找名为 `zf-nor-backup-…` 的文件夹。应用会将正确的条目标为**原厂**。
- **有装有模组的备份：** 通常这就足够了。在恢复模式中选择它，再选择**从中重建的尼康原厂固件**。适用于自 v0.2.0 起公开发布的所有 zf-mods 版本，以及大多数其他作者的模组，即使它们更换了 AF 模型。
- **没有 EG 文件，也没有密钥，但相机能启动：** 请按下一条重新安装尼康 C 3.01。
- **相机能启动：** 用 [SD 卡](#恢复尼康固件)安装尼康的 `Z_f_0301.bin`，然后立即备份。
- **相机无法启动：** 任何正常版本的备份都可以恢复相机，例如上次操作的**写入前**条目。之后再安装尼康文件。
- **完全没有备份：** 您需要来自另一台 Zf 的 C 3.01 EG 转储文件。应用会检查它是否为尼康原厂固件。
- `Z_f_0301.bin` 已加密，无法通过 USB 写入。

---

## 参考资料

> 📘 **AnyZcam 文档（英文）：** [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [受保护区域](https://github.com/AnyZcam/ZFlashCore/blob/a4e9eb9/docs/GUIDE-DEV.md#71-nor-danger-unit-map)

### 备份内容

每份备份都是一个名为 `zf-nor-backup-YYYYMMDD-HHMMSS` 的文件夹。

| 文件 | 内容 | 大小 | 可用于恢复？ |
| --- | --- | ---: | --- |
| `nor-full-128m.bin` | 整个闪存 | 134,217,728 B | **是。** 普通恢复只取用其中的固件 |
| `eg-live-before.bin` | 写入前的固件（EG） | 79,144,343 B | **是** |
| `eg-live-after.bin` | 写入后的固件 | 79,144,343 B | 该版本正常时可用 |
| `nor-bootloader-0x00000000.bin` | 引导程序 | 1,441,792 B | **切勿写入** |
| `snor-user-0x05980000.bin` | 设置与出厂校准（SNOR） | 40,370,176 B | 仅用于[高级恢复](#高级恢复snor--eg)，且只能用于**本机** |
| `SHA256.json` | 每个文件的名称、大小、SHA-256 和用途。应用用它核对您选择的文件 | | 用于核对 |
| `backup-receipt.json`、`backup-validation.json`、`SHA256SUMS.txt` | 检查结果 | | 用于核对 |

名为 `zf-recovery-…` 的文件夹属于恢复操作。其中的 `camera-before-recovery-UNVERIFIED.bin` **不是**备份。

要自行检查备份，请使用**工具 → 检查文件（SHA-256）…**，或在该文件夹中打开终端：

```sh
shasum -a 256 -c SHA256SUMS.txt
```

每一行都必须显示 `OK`。Linux 上请使用 `sha256sum -c SHA256SUMS.txt`。

### 命令行

```sh
python3 scripts/sapp/zf_sapp_usb.py probe
python3 scripts/sapp/zf_sapp_usb.py flash-eg --skip-backup --eg /path/to/nor-full-128m.bin --backup-dir ~/Documents/ZfSappBackups
```

第二条命令只做检查，加上 `--apply` 才会写入。`--skip-backup` 只能与 `--eg` 一起用于恢复。高级恢复请加上 `--snor /path/to/snor-user-0x05980000.bin`。

### 闪存布局

| 区域 | 地址 | 64 KiB 区块 |
| --- | --- | --- |
| 引导程序 | `0x00000000`–`0x00160000` | 0–21 |
| 固件（EG） | `0x00160000`–`0x04CE0000` | 22–1229 |
| 其他数据 | `0x04CE0000`–`0x08000000` | 1230–2047 |
| 其中的 SNOR_USER | `0x05980000`–`0x08000000` | 1432–2047 |

原厂 C 3.01 EG：SHA-256 `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8`。
