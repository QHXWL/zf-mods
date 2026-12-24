<p align="right"><a href="nraw.md">English</a> | <b>简体中文</b></p>

# N-RAW 12 位

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> **状态** &nbsp;🟢 N-RAW 片段（含 3:2 Open Gate）已在机主的 Zf 上录出。四档品质与码率/编码器表格仅在模拟中检查。录制出错后，N-RAW 不再一直被锁定到重启（仅在模拟中验证）。

> [!IMPORTANT]
> **需要高速存储卡。** 见[存储卡速度](../known-limits.zh-CN.md#存储卡速度)。

## 它能做什么

N-RAW 以标准 `.NEV` 文件录制 12 位 RAW 视频。本版不包含 R3D NE；这里的 N-RAW 使用标准 `.NEV` 形式。共有 20 个画面尺寸和帧频选项：

| 菜单条目 | 录制尺寸 | 帧频 |
| --- | --- | --- |
| [FX] 6048×3402 | 6K 16:9 | 30p、25p、24p（实际约 29.97p、25p、23.976p） |
| [FX 3:2] 6048×4032 | 6K Open Gate | 30p、25p、24p |
| [FX] 4032×2268 | 4K 16:9 | 30p、25p、24p |
| [FX 3:2] 4032×2688 | 4K Open Gate | 30p、25p、24p |
| [DX] 3984×2240 | 4K 16:9 | 60p、50p、30p、25p、24p |
| [DX 3:2] 3984×2656 | 4K DX Open Gate | 30p、25p、24p |

DX 3984×2240 是唯一的 50p/60p RAW 选项。没有 6K 50p/60p，也没有 DX 3:2 50p/60p。

**视频品质**中按以下顺序提供四档品质：

| 品质 | 每像素位数 |
| --- | ---: |
| High★ | 3.0，6K 3:2 时上限为 2.5 |
| Fine★ | 2.0 |
| Normal | 1.5 |
| Basic | 1.0 |

下表为 16:9 的标称码率，便于了解各档的差别。这些数字是标称预算，不是实拍文件的测量值：

| 16:9 尺寸 | High | Normal |
| --- | --- | --- |
| 6K 16:9（30p / 25p / 24p） | 1,898 / 1,588 / 1,518 Mbps | 968 / 808 / 778 Mbps |
| FX 4K 16:9（30p / 25p / 24p） | 858 / 728 / 698 Mbps | 448 / 378 / 368 Mbps |
| DX 4K 16:9（60p / 50p / 30p / 25p / 24p） | 1,676 / 1,406 / 838 / 708 / 678 Mbps | 876 / 736 / 438 / 368 / 358 Mbps |

Open Gate 以及 Fine/Basic 档的码率按编码区域、每像素位数和实际帧频推算。例如，6K 3:2 在 30p 时，High★ / Fine★ / Normal / Basic 的标称码率约为 1,834 / 1,467 / 1,101 / 734 Mbps。

## 如何使用

1. 选择**视频拍摄菜单 → 视频文件类型 → N-RAW 12-bit (NEV)**。
2. 用**画面尺寸/帧频**按上表选择取景范围。
3. 用**视频品质**选择 High★、Fine★、Normal 或 Basic。菜单中按此顺序排列。

<p align="center"><img src="../images/menu-nraw-sizes.png" alt="N-RAW 12-bit (NEV) 的画面尺寸/帧频页面，显示 [FX] 4032x2268 和 [DX] 3984x2240 条目"></p>

<p align="center"><sub>模拟器截图：N-RAW 的画面尺寸/帧频页面，显示 FX 与 DX 的 4K 尺寸。</sub></p>

<p align="center"><img src="../images/menu-nraw-quality.png" alt="视频品质页面，显示 High、Fine、Normal 和 Basic，并高亮 High"></p>

<p align="center"><sub>模拟器截图：四档视频品质选项，高亮显示 High★。</sub></p>

<p align="center"><img src="../images/menu-video.png" alt="视频拍摄菜单，显示 N-RAW、4K 画面尺寸、视频品质 HIGH 和变形镜头还原 Off"></p>

<p align="center"><sub>模拟器截图：视频拍摄菜单中选中 N-RAW，视频品质设为 HIGH，下方显示变形镜头还原。</sub></p>

## 设计说明

High★ 和 Fine★ 在文件中共用尼康的上层品质标记，Normal 和 Basic 共用下层标记，因此回放时的分组方式与尼康自有档位相同。

在 6K 3:2 时，High★ 采用每像素 2.5 位而非 3.0 位，以免单帧超出相机已有的帧缓冲空间。其他尺寸仍使用完整的每像素 3.0 位。

剩余可录时间按所选档位的码率估算，并在相机空闲时刷新，因此更改档位后无需录制即可更新估算值。回放时从文件本身读取编码高度，并核对配套的 MP4 代理文件是否与原片匹配。

## 目前的测试情况

- 在机主的 Zf 上：录出 6K 与 3:2 片门全开片段。

在模拟器和电脑测试中：

- 固件 03.01.01 的模拟器菜单截图：配对显示的视频拍摄菜单、品质选择页面和画面尺寸。
- 80 个主机码率/编码器测试用例，覆盖各画面模式和品质档位。
- 视频拍摄菜单中 32 个 N-RAW 品质 × 变形还原配对。
- 原片与 MP4 代理文件的配对核对。

模拟器代替了图像传感器和 RAW 编码器，因此无法通过这些测试判断画质和真实压缩码率。

## 仍未知晓

- [尺寸表](../features-and-menus.zh-CN.md)中标有 `†` 的尺寸与帧频。
- 真实压缩码率和画质，尤其是 Basic 档。
- 长时间录制时的存储卡持续写入速度和发热。
- 真实硬件上的文件封口、代理回放和剩余可录时间准确度。

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
