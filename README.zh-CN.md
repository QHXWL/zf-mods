<p align="right"><a href="README.md">English</a> | <b>简体中文</b></p>

<p align="center"><img src="docs/images/banner.zh-CN.svg" width="900" alt="zf-mods：为尼康 Zf 增加更多视频、照片和对焦选项，全部融入相机自带菜单"></p>

<div align="center">

![适用固件 C 3.01](https://img.shields.io/badge/%E9%80%82%E7%94%A8%E4%BA%8E%E5%B0%BC%E5%BA%B7_Zf-C_3.01-111111?style=flat-square)
![版本 v0.5.8-beta2 测试版](https://img.shields.io/badge/%E7%89%88%E6%9C%AC-v0.5.8--beta2_(Beta)-4E5F8A?style=flat-square)
![40 项功能 · 9 个功能组](https://img.shields.io/badge/%E5%8A%9F%E8%83%BD-40_%E9%A1%B9_%C2%B7_9_%E7%BB%84_(256_%E7%BB%84%E5%90%88)-454A6B?style=flat-square)
![高风险](https://img.shields.io/badge/%E9%AB%98%E9%A3%8E%E9%99%A9-%E5%90%8E%E6%9E%9C%E8%87%AA%E8%B4%9F-C61E1E?style=flat-square)
[![AI 生成的代码](https://img.shields.io/badge/100%25_AI_生成-可能有错误-C61E1E?style=flat-square)](#开始前必读)

**[下载](https://github.com/QHXWL/zf-mods/releases/latest)** &nbsp;·&nbsp; **[安装](docs/install-and-flash.zh-CN.md)** &nbsp;·&nbsp; **[恢复](docs/recovery.zh-CN.md)** &nbsp;·&nbsp; **[全部功能](docs/features-and-menus.zh-CN.md)** &nbsp;·&nbsp; **[已知限制](docs/known-limits.zh-CN.md)**

</div>

<br>

<p align="center"><img src="docs/images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

## 开始前必读

> [!CAUTION]
> **红框是简短版本，以下说明它对您意味着什么。** 如不同意，请立即停止。

- **保修和数据：** 此模组可能使保修失效并清除数据。所有内容按“原样”提供，不附带任何保证。本项目与尼康无关。
- **AI 的错误可能在哪里：** 任何地方。相机模组、构建脚本、Mac 和 Windows 应用、USB 脚本、测试以及这些指南都由 AI 编写。相机固件没有公开文档，AI 可能理解有误。有些错误可能只在其他相机、镜头、存储卡或电脑上，或在很长时间之后才会出现。
- **测试说明什么：** 测试只在模拟相机和机主的 Zf 上运行过，不能证明模组是安全的。请不要以为每一行都有人或专家检查过。
- **您必须自己做什么：** 使用前先了解模组的原理。请阅读对应步骤的指南，不清楚时可以询问 AI 代理，但它们的回答也可能有错。没有任何说明是万无一失的。如果您无法判断风险，请不要安装此模组。
- **如果出现问题：** 相机需要您自行修复，即使您按照每一步操作，或者问题由应用、指南或模组引起，也是如此。能提供的只有[恢复指南](docs/recovery.zh-CN.md)，而且它不一定对您有效。请先备份，并在另一处再保存一份。
- **Issue：** 您可以提交。请写明文件或页面以及版本，并描述错误。相机变砖的求助以及您自己造成的损坏会被移除。请勿发布备份文件、密钥、姓名或序列号。
- **您自己的文件：** 如需构建固件文件，您需要使用自己的尼康文件和自己的密钥。请不要索取。
- **来自其他项目的代码**列在[致谢](docs/credits.zh-CN.md)中，适用其各自的条款。

<br>

## v0.5.8-beta2（测试版）包含的内容

共 **40 项内置功能、9 个内聚功能组（256 种零冲突组合）**，另加 7 槽位 AF 模型（16 个可选变体）与可选 Wi-Fi 区域设定。所有新选项均融入 Zf 的常规菜单中，关机后保留，您可以自由选择要装入哪些功能组。

> [!NOTE]
> **`v0.5.8-beta2` 核心修复（318/318 自动化校验 + `zf-qemu` 实测通过）：**
> - **修复菜单点击卡死 / ~10 秒看门狗重启（`48-date-stamp`、`50-face-priority`、`51-ai-af`）：** 修正弹窗动作号（`0x00901005 → 0x0010100D`，`0x00040004`）导致的 `libpng` Data Abort，已在 `zf-qemu` 中实机模拟验证通过。
> - **修复预拍摄纯 RAW 回放放大（`17-burst`）：** 补全回放元数据发布（`0x406c09bc`）并恢复有效平面尺寸与 `thumb_bytes`。
> - **修复单点 AF 对象侦测（`47-spaf-subject-detection`）：** 修复 `AF_CFG+0x14 == 0 && +0xC0 == 0` 枚举判断、菜单切换时立即触发 `0x40E8A8A8` 仲裁器刷新以及双框 `0x0A0337418C` 同步。
> - **纯净 NEF（`45`）、日期打印（`48`）、人脸优先（`50`）、AI AF（`51`）：** 修复未挂载的 NEF `0x006B` 路径（`45`）；修复第 7 行触控保护与 BT.601 调色板（`48`）；修复 6 块残差 ReLU、`sh>0`、`SS+0x159C=0` 共存、宽区域 S 启用、`1.20×` ROI 并与上游 `YCX81/z8-extended` 达到 `0-diff` 一致（`50`）；修复 `0..9` AF 区域枚举、运动/交通工具预设、B1→L4 槽位切换同步与零深度前导保护（`51`）。

| | |
| --- | --- |
| 🎬 **视频** | [N-RAW 12 位，最高 6K](docs/features/nraw.zh-CN.md) · [5.4K 视频](docs/features/video-5k4.zh-CN.md) · [3:2 片门全开](docs/features/opengate-dx.zh-CN.md) · [4.8K 片门全开](docs/features/video-5k4.zh-CN.md) · [ProRes 422 10 位](docs/features/prores.zh-CN.md) · [ProRes RAW 12 位](docs/features/prores-raw.zh-CN.md) · [S-Log3 与 Log3G10](docs/features/log.zh-CN.md) · [Log 高 ISO 降噪](docs/features/log.zh-CN.md) · [H.265 码率](docs/features/h265-quality.zh-CN.md) · [变形镜头画面展宽](docs/features/anamorphic.zh-CN.md) · **[竖拍视频旋转（新增）](docs/features/vertical-video.zh-CN.md)** |
| 📷 **照片** | [图像区域 HX、4:3、2.39:1、65:24](docs/features/crop.zh-CN.md) · [C15/C30 RAW](docs/features/burst.zh-CN.md) · [更快的 H+](docs/features/hplus-fps.zh-CN.md) · [像素位移合成](docs/features/pixelshift.zh-CN.md) · [自动 DX 裁切](docs/features/auto-dx-crop.zh-CN.md) · [短间隔拍摄](docs/features/interval.zh-CN.md) · [调用拍摄功能](docs/features/recall-shooting.zh-CN.md) · **[日期打印（新增）](docs/features/date-stamp.zh-CN.md)** |
| 🎯 **对焦** | [更好的主体侦测](docs/features/subject-models.zh-CN.md) · [手动镜头辅助](docs/features/noncpu-mf-assist.zh-CN.md) · [对焦点颜色](docs/features/focus-box-color.zh-CN.md) · [60 Hz 取景与 Z8 镜头 ID](docs/features/focus-spoof.zh-CN.md) · **[单点 AF 对象侦测（新增）](docs/features/spaf-subject-detection.zh-CN.md)** · **[人脸优先 AF（新增）](docs/features/face-priority.zh-CN.md)** · **[AI AF 调优（新增）](docs/features/ai-af.zh-CN.md)** |
| 🎛 **操控** | [快门保护](docs/features/shutter-shield.zh-CN.md) · [QWERTY 键盘](docs/features/qwerty-keyboard.zh-CN.md) · [删除按钮](docs/features/delete-button.zh-CN.md) · [云端优化校准](docs/features/cloud-slots.zh-CN.md) · [隐藏创意优化校准 1–20](docs/features/hide-creative20.zh-CN.md) · [AUTO 模式更多控制](docs/features/auto-unlock.zh-CN.md) · **[RAW 中保存胶片颗粒（新增）](docs/features/clean-nef-grain.zh-CN.md)** · **[双页 `i` 菜单（新增）](docs/features/imenu-page2.zh-CN.md)** |
| 🔋 **显示、声音与区域** | [电量百分比](docs/features/battery.zh-CN.md) · [焦距显示](docs/features/focal-length.zh-CN.md) · [快门声](docs/features/shutter-sound.zh-CN.md) · [29 种语言（全部 13 个销售地区解锁）](docs/features/localization.zh-CN.md) · [Wi-Fi 区域（可选）](docs/features/wifi-region.zh-CN.md) |

**[查看每项功能、菜单位置和测试情况 →](docs/features-and-menus.zh-CN.md)**

<br>

<table>
  <tr>
    <td width="50%"><img src="docs/images/menu-file-types.png" alt="视频文件类型菜单，含 N-RAW、ProRes RAW、ProRes 422、H.265 与 H.264"><br><sub>N-RAW、ProRes RAW 与 ProRes 422 和尼康格式并列</sub></td>
    <td width="50%"><img src="docs/images/menu-new-sizes.png" alt="H.265 画面尺寸 3840x2560、5376x3024 与 4800x3200"><br><sub>H.265 的 5.4K 与片门全开尺寸</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/menu-crops.png" alt="图像区域 FX、HX、DX、4:3、1:1 与 16:9"><br><sub>带专属图标的新图像区域</sub></td>
    <td width="50%"><img src="docs/images/menu-tone-mode.png" alt="色调模式 SDR、HLG、N-Log、S-Log3 与 Log3G10"><br><sub>S-Log3 与 Log3G10 和 N-Log 并列</sub></td>
  </tr>
</table>

> [!IMPORTANT]
> **新视频格式需要高速存储卡。** 录制前请查看[存储卡速度](docs/known-limits.zh-CN.md#存储卡速度)。

### 测试过什么？

🟢 &nbsp;已在机主的 Zf 上测试或部分测试（v0.5.5 或更早版本）<br>
🟡 &nbsp;仅通过静态检查、宿主机 ASan/UBSan、Unicorn 及/或 `zf-qemu` 模拟验证，**尚未**在相机上测试<br>
📦 &nbsp;需复制到存储卡的可选模块

机主 Zf 上的真机测试使用的是 v0.5.5 或更早版本。**`v0.5.8-beta2（测试版）`——包括全部 7 项新功能以及 v0.5.7/v0.5.8/v0.5.8-beta2 修复——已通过静态检查、宿主机 ASan/UBSan、Unicorn 与 `zf-qemu` 验证，尚未在真实相机上运行。**

[功能列表](docs/features-and-menus.zh-CN.md)为每项功能标出了对应状态，各功能页面写明了仍待真机确认的细节。

<br>

## 开始使用

<table>
  <tr>
    <td width="33%" valign="top"><h3>1 · 准备</h3>运行尼康 <b>C 3.01</b> 且完全正常的 Zf，电池充满。请先阅读<a href="docs/install-and-flash.zh-CN.md">安装指南</a>和<a href="docs/recovery.zh-CN.md">恢复指南</a>。</td>
    <td width="33%" valign="top"><h3>2 · 备份</h3>应用会读取整个相机两遍并逐字节比对。两者完全一致之前，写入保持锁定。</td>
    <td width="33%" valign="top"><h3>3 · 写入</h3>应用先检查，确认两次，只写入有变化的部分，最后重新读取相机核对。</td>
  </tr>
</table>

<p align="center"><a href="docs/install-and-flash.zh-CN.md"><img src="docs/images/guide/10-verified.zh-CN.png" width="760" alt="备份通过验证后的应用界面，箭头指向“下一步 · 构建 / 刷写”按钮"></a></p>

<div align="center">

**[下载 Mac 或 Windows 版](https://github.com/QHXWL/zf-mods/releases/latest)** &nbsp;·&nbsp; **[打开安装指南](docs/install-and-flash.zh-CN.md)**

<sub>Apple 芯片的 Mac：文件名以 <code>macOS-arm64.zip</code> 结尾。64 位 Windows 10 或 11：<code>Windows-x64.zip</code>。</sub>

</div>

本项目**不含尼康固件，也不含密钥**。通过 USB 安装不需要密钥。

<br>

## 指南

| 我想…… | 指南 |
| --- | --- |
| 安装模组 | **[图文分步安装](docs/install-and-flash.zh-CN.md)** |
| 了解应用的系统要求和保存的文件 | **[Mac 版应用](docs/macos-app.zh-CN.md)** · **[Windows 版应用](docs/windows-app.zh-CN.md)** |
| 恢复无法启动的相机，或恢复尼康固件 | **[恢复](docs/recovery.zh-CN.md)** |
| 查找选项、视频尺寸或照片尺寸 | **[功能与菜单](docs/features-and-menus.zh-CN.md)** |
| 了解哪些不可用、未测试以及当前已知限制 | **[已知限制](docs/known-limits.zh-CN.md)** |
| 选择固件包含的内容 | [功能组与 AF 模型](docs/modular-banks.zh-CN.md) |
| 了解保存、回放、重设与存储卡模块 | [工作原理](docs/how-it-works.zh-CN.md) |
| 自行构建更新文件 | [构建](docs/building.zh-CN.md) |
| 查看全部内容 | [全部文档](docs/README.md) · [更新记录](CHANGELOG.md) |

<br>

## 致谢

本项目以他人的工作为基础。详情与许可见[致谢](docs/credits.zh-CN.md)和 [NOTICE.md](NOTICE.md)。

| 项目 | 用途 |
| --- | --- |
| [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra) | 运行时与存储卡模块 |
| [AnyZcam/ZFlashKit](https://github.com/AnyZcam/ZFlashKit)、[ZFlashCore](https://github.com/AnyZcam/ZFlashCore)、[ZFlashCli](https://github.com/AnyZcam/ZFlashCli) | **USB 部分的父项目：** SAPP、USB 备份与写入。它的应用也可以[写回备份](docs/recovery.zh-CN.md#用-zflashkit-恢复) |
| [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) | 模拟 |
| [RdWing/z63patch](https://github.com/RdWing/z63patch)、[XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch) | 视频与 Log 研究 |
| [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview)、[YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) | 主体侦测数据 |
| [BCLWC/Z502-Patch](https://github.com/BCLWC/Z502-Patch) | 人脸优先 AF 参考 |
| [YCX81/z8-extended](https://github.com/YCX81/z8-extended) | 单点 AF 主体侦测与 AI AF 调优参考 |

<details>
<summary><b>项目文件夹</b></summary>
<br>

| 文件夹 | 内容 |
| --- | --- |
| [`app/`](app/README.zh-CN.md) | 桌面应用 |
| [`docs/`](docs/README.md) | 全部指南和功能页面 |
| [`scripts/`](scripts/README.md) | 构建与 USB 命令行工具 |
| [`modules/`](modules/README.md) | 两个可选存储卡模块 |

</details>

---

<p align="center"><sub>作者 <b>QHXWL</b>，采用 <a href="LICENSE">CC BY-NC-SA 4.0</a> 许可，并附带<a href="EXCEPTIONS.md">商业摄影许可</a>。<br>默认的鸟类模型（E7.5-preview）有自己的许可：<a href="NOTICE.md">NOTICE</a> 写明不允许商业使用。在应用中可以选择其他鸟类模型。<br>与尼康、AnyZcam、WonderLantern、Sony、RED、Apple 或 Adobe 无关，也未获其认可。</sub></p>
