<p align="right"><a href="prores.md">English</a> | <b>简体中文</b></p>

# ProRes 422

**MENU → 视频拍摄菜单 → 视频文件类型 → ProRes 422 10位(MOV)**。该项位于 **ProRes RAW 12位(MOV)** 下方、H.265 选项上方。

返回视频拍摄菜单，**画面尺寸/帧频**默认为 3840×2160、30p。下一行是**视频品质**。[菜单位置](../menu-positions.zh-CN.md)

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> **状态** &nbsp;🟢 已在机主的 Zf 上录出 ProRes 422 HQ 片段（4K 与 3:2 Open Gate，其中一段带 S-Log3 色彩标签）和 ProRes 422 LT 片段（4K、3:2 Open Gate、5.4K 与 4800×3200）。5.4K 与 4800×3200 LT 片段可在机内回放。已录出一段 Proxy 片段（4800×3200，30p）。422 档位尚未在相机上试用。菜单和停录处理已在模拟中检查。模拟器无法录制 ProRes。如果文件保存过程停滞且一直未返回完成信号，相机可能一直无法开始下一次录制。

> [!IMPORTANT]
> **需要高速存储卡。** 见[存储卡速度](../known-limits.zh-CN.md#存储卡速度)。

## 它能做什么

尼康 Zf 原本没有 ProRes。本版新增 **ProRes 422 10位(MOV)** 视频文件类型，并在**视频品质**中提供四档，可按需要在码率和文件大小之间取舍：

| 品质 | 缩写 | 用途 |
| --- | --- | --- |
| ProRes 422 HQ | HQ | 品质最高 |
| ProRes 422 | 422 | 适合大多数调色工作，文件更小 |
| ProRes 422 LT | LT | 长镜头和较轻的剪辑 |
| ProRes 422 Proxy | PRXY | 离线剪辑和审片 |

共有 18 种画面尺寸和帧频，全部为新增：12 种 16:9 选项和 6 种 3:2 Open Gate 选项。与尼康 Z8、ZR 相同，1080p 没有 30p、25p 或 24p：

| 画面尺寸 | 帧频 |
| --- | --- |
| 3840×2160（16:9） | 60p、50p、30p、25p、24p |
| 1920×1080（16:9） | 120p、100p、60p、50p |
| `[FX 3:2] 3840x2560`（3:2 Open Gate） | 30p、25p、24p |
| `[FX] 5376x3024`（5.4K，16:9） | 30p、25p、24p |
| `[FX 3:2] 4800x3200`（3:2 Open Gate） | 30p、25p、24p |

## 如何使用

1. 选择**视频拍摄菜单 → 视频文件类型 → ProRes 422 10位(MOV)**。
2. 打开**视频品质**，按上表选择档位。主菜单会显示缩写 `HQ`、`422`、`LT` 或 `PRXY`。这里的 Proxy 是主录文件的品质档位，不会额外生成一份剪辑副本。默认为 `HQ`。**视频品质**可以添加到**我的菜单**。录制中不能更改。**重设视频拍摄菜单**和**重设所有设定**会恢复为 `HQ`。
3. 在**画面尺寸/帧频**中选择画面尺寸。

5.4K 与 Open Gate 条目只有 FX。电子减震与图像区域在这些条目上为灰色；使用 DX 镜头并开启自动DX裁切时，这些条目本身也为灰色。见[3:2 Open Gate 与 DX 取景](opengate-dx.zh-CN.md)与 [5.4K 视频与 4800×3200 片门全开](video-5k4.zh-CN.md)。12 位 ProRes 见[ProRes RAW](prores-raw.zh-CN.md)。

ProRes RAW 现在也可以录制到 microSD 卡：见[ProRes RAW](prores-raw.zh-CN.md#如何使用)。

<p align="center"><img src="../images/menu-file-types.png" alt="视频文件类型列表，显示 ProRes 422 10-bit (MOV) 和 H.265 选项"></p>

<p align="center"><sub>模拟器截图：视频文件类型列表，其中包括 ProRes 422 10-bit (MOV)。</sub></p>

## 设计说明

各档位按 HQ 的相对比例缩放 ProRes 编码器预算。HQ / 422 / LT / Proxy 的相对值为 220 / 147 / 102 / 45，因此低于 HQ 的每一档都需要更少的数据量。符合条件的 3:2 预算再乘以 32/27，以覆盖更高的画面。5.4K 的基础数据率取自尼康 ZR 的 5.4K ProRes 码率行，各档位按同样方式缩放。

文件以标准 QuickTime 形式写入，并带通常的 FourCC 文件头——四档分别为 `apch`、`apcn`、`apcs` 和 `apco`，且机内回放可以识别。ProRes 422 与 ProRes RAW 共用同一套封闭式停录排空机制：停止录制时会等待文件保存过程干净结束，再复用其空间。如果保存过程停滞且没有回报，相机保留所有权，而不强行释放，以免损坏文件，但这可能会阻塞下一次录制。如果缓冲区已满，音频的结尾部分可能会被丢弃。

## 目前的测试情况

- 在机主的 Zf 上：状态行所列尺寸的 HQ 与 LT 片段，已从存储卡文件核对。

以下在主机测试套件中完成，因为模拟器无法录制 ProRes：

- 码率较低的 ProRes RAW Standard 码率表。
- 四档的 MOV 文件模板。
- Open Gate 缓冲区大小，共 116 个槽位。
- 封闭式停录和故障注入用例：12 个保存迟迟才完成的情况，以及 6 个保存过程始终没有回报的对照情况，此时必须保留所有权。

## 仍未知晓

- 422 档位、其他尺寸的 Proxy，以及 5.4K 与 4800×3200 的 HQ。
- 真实码率、文件封口和音频同步情况。
- 实体相机上 Proxy 短片的回放。
- 剪辑软件、长时间录制及其他未确认之处：见[视频：尚未测试](../known-limits.zh-CN.md#视频尚未测试)。

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
