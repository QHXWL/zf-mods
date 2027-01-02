<p align="right"><b><a href="#english">English</a></b> | <b><a href="#chinese">简体中文</a></b></p>

# All guides · 全部指南

[Home](../README.md) &nbsp;·&nbsp; [主页](../README.zh-CN.md)

**[Find a menu setting](menu-positions.md) · [查找菜单位置](menu-positions.zh-CN.md)**

<a id="english"></a>

## English

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**`zf-mods v0.5.8-beta3` (Beta Prerelease)** includes 40 features in 9 banks (256 combinations), 7 AF model slots (16 variants) and optional Wi-Fi region selection. See the [release notes](../CHANGELOG.md) for changes to Face priority AF and AI AF tuning.

| Guide | What you find there |
| --- | --- |
| **Start here** | |
| [Install](install-and-flash.md) | Step by step with pictures, updates and common problems |
| [Recovery](recovery.md) | Bring back a camera that does not start, or return to Nikon's firmware |
| [SAPP codes](sapp-error-codes.md) | What the green lamp means, when to restart SAPP, build details, upstream guides |
| [Mac app](macos-app.md) | Requirements, first start, saved files |
| [Windows app](windows-app.md) | Requirements, first start, saved files |
| **About the mods** | |
| **[Menu positions](menu-positions.md)** | Find each setting on the camera by following its menu path |
| [Features and menus](features-and-menus.md) | All 40 features, full menu map, test status and sizes |
| [Known limits](known-limits.md) | Current v0.5.8-beta3 limits, card speeds and untested areas |
| [Mod banks and AF models](modular-banks.md) | The 9 banks (256 combinations), 7-slot AF models and opt-in Wi-Fi region |
| [How it works](how-it-works.md) | Common questions, saving, resets, My Menu, playback and card modules |
| **More** | |
| [Building](building.md) | Build the update file yourself |
| [Credits and safety](credits.md) | Upstream attributions, licences and safety boundaries |

### Every feature (v0.5.8-beta3)

| | |
| --- | --- |
| 🎬 Video | [N-RAW 12-bit](features/nraw.md) · [5.4K and 4.8K open gate](features/video-5k4.md) · [3:2 open gate](features/opengate-dx.md) · [ProRes 422](features/prores.md) · [ProRes RAW](features/prores-raw.md) · [S-Log3 and Log3G10](features/log.md) · [H.265 bitrate](features/h265-quality.md) · [Anamorphic desqueeze](features/anamorphic.md) · **[Vertical video (NEW)](features/vertical-video.md)** |
| 📷 Photo | [New image areas](features/crop.md) · [Auto DX crop](features/auto-dx-crop.md) · [RAW in C15 and C30](features/burst.md) · [Faster H+](features/hplus-fps.md) · [Pixel Shift merge](features/pixelshift.md) · [Short intervals](features/interval.md) · [Recall shooting functions](features/recall-shooting.md) · **[Date stamp (NEW)](features/date-stamp.md)** |
| 🎯 Focus | [Better subject detection](features/subject-models.md) · [Manual lens assist](features/noncpu-mf-assist.md) · [Focus point color](features/focus-box-color.md) · [60 Hz live view, Z8 lens ID](features/focus-spoof.md) · **[Single-point AF detection (NEW)](features/spaf-subject-detection.md)** · **[Face priority AF (NEW)](features/face-priority.md)** · **[AI AF tuning (NEW)](features/ai-af.md)** |
| 🎛 Controls | [Shutter Shield](features/shutter-shield.md) · [QWERTY keyboard](features/qwerty-keyboard.md) · [Delete button](features/delete-button.md) · [Cloud Picture Controls](features/cloud-slots.md) · [Hide Creative 1–20](features/hide-creative20.md) · [More control in AUTO](features/auto-unlock.md) · **[Save grain in RAW (NEW)](features/clean-nef-grain.md)** · **[2-page `i` menu (NEW)](features/imenu-page2.md)** |
| 🔋 Display, sound, Wi-Fi | [Battery percentage](features/battery.md) · [Focal length](features/focal-length.md) · [Shutter sound](features/shutter-sound.md) · [29 languages (13 regions)](features/localization.md) · [Wi-Fi region (opt-in)](features/wifi-region.md) |
| 📦 Card modules | [Setup menu → Fenestra → Modules](how-it-works.md#card-modules) manages modules. Under Setup menu → WonderLantern, choose [zf-topscreen → Top display](features/topscreen.md) (Top screen) or [zf-overheat → Mode](features/overheat.md) (Overheat 80C) |

### Folders

| Folder | Contents |
| --- | --- |
| [`app/`](../app/README.md) | The desktop app |
| [`scripts/`](../scripts/README.md) | Command-line tools for building and USB |
| [`scripts/library/`](../scripts/library/README.md) | The mod patch library |
| [`modules/`](../modules/README.md) | Two optional card modules |

<br>

<a id="chinese"></a>

## 简体中文

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**`zf-mods v0.5.8-beta3`（Beta 预发布版）**含 40 项内置功能、9 个功能组（256 种组合）、7 个 AF 模型槽位（16 个变体）及可选 Wi-Fi 区域设定。人脸优先 AF 与智能对焦微调的变化见[更新日志](../CHANGELOG.md)。

| 指南 | 内容 |
| --- | --- |
| **从这里开始** | |
| [安装](install-and-flash.zh-CN.md) | 图文分步说明、更新与常见问题 |
| [恢复](recovery.zh-CN.md) | 恢复无法启动的相机，或恢复尼康固件 |
| [SAPP 代码](sapp-error-codes.zh-CN.md) | 绿色指示灯的含义、何时重新启动 SAPP、构建细节、上游文档 |
| [Mac 版应用](macos-app.zh-CN.md) | 系统要求、首次启动、保存的文件 |
| [Windows 版应用](windows-app.zh-CN.md) | 系统要求、首次启动、保存的文件 |
| **关于模组** | |
| **[菜单位置](menu-positions.zh-CN.md)** | 按菜单路径查找相机中的设置入口 |
| [功能与菜单](features-and-menus.zh-CN.md) | 全部 40 项功能、完整菜单地图、测试情况与尺寸表 |
| [已知限制](known-limits.zh-CN.md) | 当前 v0.5.8-beta3 限制、存储卡速度与待真机验证范围 |
| [功能组与 AF 模型](modular-banks.zh-CN.md) | 9 个功能组（256 种组合）、7 槽位 AF 模型与可选 Wi-Fi 区域 |
| [工作原理](how-it-works.zh-CN.md) | 常见问题、保存、重设、我的菜单、回放与存储卡模块 |
| **更多** | |
| [构建](building.zh-CN.md) | 自行构建更新文件 |
| [致谢与安全](credits.zh-CN.md) | 上游项目致谢、许可与安全边界 |

### 每项功能（v0.5.8-beta3）

| | |
| --- | --- |
| 🎬 视频 | [N-RAW 12 位](features/nraw.zh-CN.md) · [5.4K 与 4.8K 片门全开](features/video-5k4.zh-CN.md) · [3:2 片门全开](features/opengate-dx.zh-CN.md) · [ProRes 422](features/prores.zh-CN.md) · [ProRes RAW](features/prores-raw.zh-CN.md) · [S-Log3 与 Log3G10](features/log.zh-CN.md) · [H.265 码率](features/h265-quality.zh-CN.md) · [变形镜头画面展宽](features/anamorphic.zh-CN.md) · **[竖拍视频旋转（新增）](features/vertical-video.zh-CN.md)** |
| 📷 照片 | [新图像区域](features/crop.zh-CN.md) · [自动 DX 裁切](features/auto-dx-crop.zh-CN.md) · [C15/C30 RAW](features/burst.zh-CN.md) · [更快的 H+](features/hplus-fps.zh-CN.md) · [像素位移合成](features/pixelshift.zh-CN.md) · [短间隔拍摄](features/interval.zh-CN.md) · [调用拍摄功能](features/recall-shooting.zh-CN.md) · **[日期打印（新增）](features/date-stamp.zh-CN.md)** |
| 🎯 对焦 | [更好的主体侦测](features/subject-models.zh-CN.md) · [手动镜头辅助](features/noncpu-mf-assist.zh-CN.md) · [对焦点颜色](features/focus-box-color.zh-CN.md) · [60 Hz 取景与 Z8 镜头 ID](features/focus-spoof.zh-CN.md) · **[单点 AF 对象侦测（新增）](features/spaf-subject-detection.zh-CN.md)** · **[人脸优先 AF（新增）](features/face-priority.zh-CN.md)** · **[AI AF 调优（新增）](features/ai-af.zh-CN.md)** |
| 🎛 操控 | [快门保护](features/shutter-shield.zh-CN.md) · [QWERTY 键盘](features/qwerty-keyboard.zh-CN.md) · [删除按钮](features/delete-button.zh-CN.md) · [云端优化校准](features/cloud-slots.zh-CN.md) · [隐藏创意优化校准 1–20](features/hide-creative20.zh-CN.md) · [AUTO 模式更多控制](features/auto-unlock.zh-CN.md) · **[RAW 中保存胶片颗粒（新增）](features/clean-nef-grain.zh-CN.md)** · **[双页 `i` 菜单（新增）](features/imenu-page2.zh-CN.md)** |
| 🔋 显示、声音与 Wi-Fi | [电量百分比](features/battery.zh-CN.md) · [焦距显示](features/focal-length.zh-CN.md) · [快门声](features/shutter-sound.zh-CN.md) · [29 种语言（13 个销售地区）](features/localization.zh-CN.md) · [Wi-Fi 区域（可选）](features/wifi-region.zh-CN.md) |
| 📦 存储卡模块 | 在[设定菜单 → Fenestra → Modules](how-it-works.zh-CN.md#存储卡模块) 管理模块。在设定菜单 → WonderLantern 下选择 [zf-topscreen → Top display](features/topscreen.zh-CN.md)（Top screen 页）或 [zf-overheat → Mode](features/overheat.zh-CN.md)（Overheat 80C 页）调整设置 |

### 文件夹

| 文件夹 | 内容 |
| --- | --- |
| [`app/`](../app/README.zh-CN.md) | 桌面应用 |
| [`scripts/`](../scripts/README.md) | 构建与 USB 命令行工具 |
| [`scripts/library/`](../scripts/library/README.md) | 模组补丁库 |
| [`modules/`](../modules/README.md) | 两个可选存储卡模块 |
