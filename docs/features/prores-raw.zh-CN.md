<p align="right"><a href="prores-raw.md">English</a> | <b>简体中文</b></p>

# ProRes RAW

**MENU → 视频拍摄菜单 → 视频文件类型 → ProRes RAW 12位(MOV)**。该项位于 **N-RAW 12位(NEV)** 和 **ProRes 422 10位(MOV)** 之间。

返回视频拍摄菜单，**画面尺寸/帧频**默认为 `[FX] 4032x2268; 30p`。下一行是**视频品质**，默认为 **ProRes RAW Standard**。[菜单位置](../menu-positions.zh-CN.md)

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> **状态** &nbsp;🟢 已在机主的 Zf 上录出 ProRes RAW 片段。ProRes RAW HQ 与 ProRes RAW Standard 尚未对比。全部 12 个菜单选项已在模拟器中逐项扫过，传感器表格和停录处理已在模拟中检查。如果文件保存过程停滞且一直未返回完成信号，相机可能一直无法开始下一次录制。

> [!IMPORTANT]
> **需要高速存储卡。** 见[存储卡速度](../known-limits.zh-CN.md#存储卡速度)。

## 它能做什么

ProRes RAW 以 MOV 文件录制 12 位 RAW 视频。**视频品质**中提供两档，共有四种几何形态、12 种画面尺寸和帧频，全部只有 30p、25p 和 24p，没有 50p/60p：

| 品质 | 缩写 |
| --- | --- |
| ProRes RAW HQ | HQ |
| ProRes RAW Standard | STD |

| 形态 | 画面尺寸 | 帧频 |
| --- | --- | --- |
| FX 16:9 | 4032×2268 | 30p、25p、24p |
| DX 16:9 | 3984×2240 | 30p、25p、24p |
| FX 3:2 Open Gate | 4032×2688 | 30p、25p、24p |
| DX 3:2 Open Gate | 3984×2656 | 30p、25p、24p |

Open Gate 的标称预算（30p / 25p / 24p）约为：FX 3:2 HQ 为 2,647 / 2,209 / 2,127 Mbps，DX 3:2 HQ 为 2,593 / 2,166 / 2,083 Mbps。Standard 约为 HQ 的三分之二：FX 3:2 约为 1,765 / 1,473 / 1,418 Mbps，DX 3:2 约为 1,729 / 1,445 / 1,389 Mbps。16:9 时 Standard 同样按 HQ 的三分之二缩放。以上数字是码率表中的标称预算，不是实拍文件的测量值。

## 如何使用

1. 选择**视频拍摄菜单 → 视频文件类型 → ProRes RAW 12位(MOV)**。
2. 用**画面尺寸/帧频**选择 FX 或 DX 尺寸，可选 16:9 或 3:2 Open Gate。`[FX 3:2]` 和 `[DX 3:2]` 条目直接列在画面尺寸列表中。
3. 用**视频品质**选择 ProRes RAW HQ（`HQ`）或 ProRes RAW Standard（`STD`）。Standard 要求的码率较低；HQ 对存储卡的负担更大。**视频品质**可以添加到**我的菜单**。录制中不能更改。**重设视频拍摄菜单**和**重设所有设定**会恢复为 ProRes RAW Standard。

如果相机同时写入 MP4 代理文件，剩余可录时间不计入其视频部分，因此存储卡会比显示的稍早写满。写入代理文件时出错也可能使 RAW 片段结束（根据代码得出，未在相机上看到过）。

**在 ProRes RAW 中，电子减震与选择图像区域始终为灰色**，与 [N-RAW](nraw.zh-CN.md#如何使用) 相同。

**microSD 卡。** N-RAW 和 ProRes RAW 现在可以录制到 microSD 卡（尚未在相机上测试）。存储卡必须为 **exFAT** 格式。32 GB 及以下的卡通常为 FAT32，会被拒绝，与 SD 卡槽相同。microSD 卡槽仅支持 UHS-I，总线速度最高 104 MB/s。很多 RAW 尺寸需要的速度超过它。如果存储卡太慢，录制会停止；请选择较小的尺寸或较低的帧频。

Open Gate 条目在不同格式中的用法见[3:2 Open Gate 与 DX 取景](opengate-dx.zh-CN.md)，ProRes 422 见[ProRes 422](prores.zh-CN.md)，6K（最高 30p）或 DX 16:9 的 50p 与 60p 见[N-RAW 12 位](nraw.zh-CN.md)。

## 设计说明

ProRes RAW 使用自己的一组传感器和前端表格，与 N-RAW 分开设置，因此在两种 RAW 格式之间切换不会互相干扰。尼康的编码器增益补偿只对既非 SDR 也非 Log 的片段有改动：它们现在使用 SDR 的增益系数 1.62。N-Log、S-Log3 和 Log3G10 保留尼康的 Log 数值。黑电平基底和写入每帧帧头的曲线也有改动。停止录制时与 [ProRes 422](prores.zh-CN.md) 共用同一套封闭式停录和写回路径：相机等待保存干净完成后再复用空间，而不强行释放，以免损坏文件。

## 目前的测试情况

- 在机主的 Zf 上：录出 FX 与 DX 的 3:2 片门全开片段。

在模拟器和电脑测试中：

- 模拟器完整扫过全部 12 个 ProRes RAW 菜单条目，返回即时取景时无错误、无复位。
- 主机验证了环形缓冲区、两种格式之间的传感器配对，以及封闭式停录的所有权和上限。

模拟器代替了图像传感器和 ProRes RAW 编码器，因此无法判断录制画面的质量。

## 仍未知晓

- [尺寸表](../features-and-menus.zh-CN.md)中标有 `†` 的 16:9 尺寸，以及连续录制多段。
- 基底、色彩和曝光准确度。
- 真实硬件上的回放，以及相机是否为每段 ProRes RAW 视频都写入小的 MP4 代理文件。如果有，请与原片放在一起。
- 剪辑软件、长时间录制及其他未确认之处：见[视频：尚未测试](../known-limits.zh-CN.md#视频尚未测试)。

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
