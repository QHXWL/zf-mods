<p align="right"><a href="README.md">English</a> | <b>简体中文</b></p>

<p align="center"><img src="docs/images/banner.zh-CN.svg" width="900" alt="zf-mods：为尼康 Zf 增加更多视频、照片和对焦选项，全部融入相机自带菜单"></p>

<div align="center">

![适用固件 C 3.01](https://img.shields.io/badge/%E9%80%82%E7%94%A8%E4%BA%8E%E5%B0%BC%E5%BA%B7_Zf-C_3.01-111111?style=flat-square)
![版本 v0.5.8-beta3 测试版](https://img.shields.io/badge/%E7%89%88%E6%9C%AC-v0.5.8--beta3_(Beta_Prerelease)-4E5F8A?style=flat-square)
![40 项功能 · 9 个功能组](https://img.shields.io/badge/%E5%8A%9F%E8%83%BD-40_%E9%A1%B9_%C2%B7_9_%E7%BB%84_(256_%E7%BB%84%E5%90%88)-454A6B?style=flat-square)
![高风险](https://img.shields.io/badge/%E9%AB%98%E9%A3%8E%E9%99%A9-%E5%90%8E%E6%9E%9C%E8%87%AA%E8%B4%9F-C61E1E?style=flat-square)
[![AI 生成的代码](https://img.shields.io/badge/100%25_AI_生成-可能有错误-C61E1E?style=flat-square)](#开始前必读)

**[下载](https://github.com/QHXWL/zf-mods/releases/latest)** &nbsp;·&nbsp; **[安装](docs/install-and-flash.zh-CN.md)** &nbsp;·&nbsp; **[恢复](docs/recovery.zh-CN.md)** &nbsp;·&nbsp; **[全部功能](docs/features-and-menus.zh-CN.md)** &nbsp;·&nbsp; **[已知限制](docs/known-limits.zh-CN.md)** &nbsp;·&nbsp; **[机内菜单位置](docs/menu-positions.zh-CN.md)**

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

## v0.5.8-beta3（Beta 预发布版）

**40 项内置功能，另有可选的 Wi-Fi 区域设定**。新增菜单支持英文（EN）、简体中文（zh-CN）和繁體中文（zh-TW）。[机内菜单位置](docs/menu-positions.zh-CN.md)按菜单列出选项、顺序和默认值。

### [YCX81/z8-extended](https://github.com/YCX81/z8-extended) 第二阶段自动对焦更新

**[人脸优先AF](docs/features/face-priority.zh-CN.md) · `50-face-priority`** 位于**自定义设定菜单 → a 对焦**，在 `a8` 下方，紧接单点AF侦测。`PT[0x621]` 菜单共 11 行，全部 53 条文字均有英、简、繁三个版本。从 0 开始计数，第 9 行为**识别灵敏度 / 識別靈敏度 / Match sensitivity**（标准、宽容、精确），第 10 行为**自动更新 / 自動更新 / Auto learn**（默认关闭）。

- **注册人脸**采用 P0 纯人脸重识别（Re-ID）状态机，对 1–3 帧的得分进行平滑处理。人脸交叉时如有歧义则暂停切换，换人前需两次探测确认。遮挡时最多预测 32 帧的位置。系统隔离旁人，检查位置突跳和跟踪代次 ID 复用，并优先裁取需要复核的人脸。
- **注册当前人脸**以连续采集 5 个样本为目标。画面中只能有一张脸，尺寸至少 20×20 像素，清晰度 ≥90，中心位置需稳定。关键点模型检查正脸和侧脸几何关系。以中心样本（medoid）剔除离群值后，至少要有 3 个一致样本。失败时会显示“不够清晰”“请保持静止”等本地化提示。
- **FPG3 人脸库**占 4 KiB，可存 8 人 × 4 个姿态（正面、左侧、右侧、额外），自动迁移 FPG2、FPG1 和 Z5VG。原子保存按 `GALLERY.BAK` → `GALLERY.BIN` 顺序写入并回读校验，再尝试镜像到 `VIP_GAL.BIN`。
- **安全自动更新**始终保留姿态 0 的正脸基准。更新时与该基准的相似度须 ≥0.65，且比与其他每位 VIP 的相似度至少高 0.13。冷却时间为 1,800 帧（60 Hz 下约 30 秒）。

**[智能对焦微调](docs/features/ai-af.zh-CN.md) · `51-ai-af`** 位于 **a 对焦**中 `a3` 正下方。`depth_style` / `motion_style` 确认矩阵有四种组合。标准均不启用，锁定优先使用深度，灵敏响应使用运动，均衡同时使用两者。

Hook B1 可恢复受遮挡部位的对焦区域（`b1_rescue_occluded_prec_roi`），稳定子框采样范围（`b1_stabilize_subbox_aperture`），并结合零延迟 PDAF 轮廓细化（`b1_pdaf_zero_lag_refine`）与 α-β 深度滤波（`b1_pdaf_ab_step`）。运动预测受父框速度和回摆保护约束。PDAF 分析会排除目标重叠及背景干扰，在此路径上仅经 PDAF 确认才维持 KLT 跟踪。即使对象侦测选为“自动”，CVT1 也保留鸟类专用 ROM 槽位 30–35。

### 按功能查找菜单

下表用照片、视频、自定义、设定分别简称照片拍摄菜单、视频拍摄菜单、自定义设定菜单、设定菜单。仅显示已安装的项目。

| 功能与指南 | 菜单与位置 |
| --- | --- |
| [`16-image-area`](docs/features/crop.zh-CN.md) | 照片 → 图像区域 → 选择图像区域（8 种）、自动DX裁切（视频共用）、裁切时保留完整 RAW。自定义 `d8` 限制可选项。 |
| [`18-hplus-fps`](docs/features/hplus-fps.zh-CN.md) | 照片 → H+连拍速度，紧接 RAW录制 |
| [`17-burst`](docs/features/burst.zh-CN.md) | 照片 → C15/C30连拍速度，位于 H+连拍速度下方。在图像品质选 RAW。自定义 `d3` 设预拍，`f2` 分配[重新调用拍摄功能](docs/features/recall-shooting.zh-CN.md)。 |
| [`48-date-stamp`](docs/features/date-stamp.zh-CN.md) | 照片 → 日期印记，紧接 C15/C30连拍速度（仅 JPEG） |
| [`45-clean-nef-grain`](docs/features/clean-nef-grain.zh-CN.md) | 照片 → 胶片颗粒选项 → 在RAW中保存胶片颗粒（第 4 行） |
| [`27-sub1s-interval`](docs/features/interval.zh-CN.md) | 照片 → 间隔拍摄 → 间隔时间 → 秒（0.1–0.9 秒） |
| [`19-pixel-shift`](docs/features/pixelshift.zh-CN.md) | 照片 → 像素位移合成，紧接像素位移拍摄 |
| [`35-picctrl`](docs/features/cloud-slots.zh-CN.md) | 照片或视频 → 管理优化校准 → 保存/编辑 → 另存为、重新命名、删除或载入/保存 → 复制到存储卡。云端槽位位于 C-9 之后。 |
| [`39-hide-creative20`](docs/features/hide-creative20.zh-CN.md) | 照片或视频 → 管理优化校准 → 隐藏创意优化校准（第 5 行，紧接载入/保存） |
| [`37-auto-unlock`](docs/features/auto-unlock.zh-CN.md) | AUTO 下开放照片和视频 → 设定优化校准、视频 → HLG品质、对应的 `i` 菜单项和自定义 `d6` 快门类型。 |
| [`10-video-core`](docs/features/nraw.zh-CN.md) | 视频 → 视频文件类型、画面尺寸/帧频（各格式共用） |
| [`11-nraw`](docs/features/nraw.zh-CN.md) | 视频 → 视频文件类型 → N-RAW 12位(NEV)，位于 ProRes RAW 之前 |
| [`13-prores`](docs/features/prores.zh-CN.md) | 视频 → 视频文件类型 → [ProRes RAW 12位](docs/features/prores-raw.zh-CN.md) 或 ProRes 422 10位(MOV)，位于 H.265 之前 |
| [`12-open-gate`](docs/features/opengate-dx.zh-CN.md) | 视频 → 画面尺寸/帧频 → `[FX 3:2]` / `[DX 3:2]`（全开画幅） |
| [`34-5k4`](docs/features/video-5k4.zh-CN.md) | 视频 → 画面尺寸/帧频 → 3840×2560 下方的 `[FX] 5376×3024` 和 `[FX 3:2] 4800×3200` |
| [`14-video-quality`](docs/features/h265-quality.zh-CN.md) | 视频 → 视频品质或视频比特率 (H.265)，紧接画面尺寸/帧频 |
| [`21-desqueeze`](docs/features/anamorphic.zh-CN.md) | 视频 → 变形镜头画面展宽，位于品质/比特率行下方 |
| [`46-vertical-video`](docs/features/vertical-video.zh-CN.md) | 视频 → 竖拍视频旋转，位于变形镜头画面展宽与图像区域之间 |
| [`15-log`](docs/features/log.zh-CN.md) | 视频 → 视频文件类型 → 按右键 → 色调模式 → N-Log 后的 S-Log3 / Log3G10。自定义 `g11` 视图辅助。 |
| [`23-log-nr`](docs/features/log.zh-CN.md) | 视频 → 高ISO降噪（H.265 10 位及 ProRes 422 的 Log 模式） |
| [`51-ai-af`](docs/features/ai-af.zh-CN.md) | 自定义 → a 对焦 → 智能对焦微调，紧接 `a3` 锁定跟踪对焦 |
| [`47-spaf-subject-detection`](docs/features/spaf-subject-detection.zh-CN.md) | 自定义 → a 对焦 → 单点AF侦测，紧接 `a8` 限制 AF 区域模式选择 |
| [`50-face-priority`](docs/features/face-priority.zh-CN.md) | 自定义 → a 对焦 → 人脸优先AF，在 `a8` 与 `a9` 之间，紧接单点AF侦测 |
| [`40-focus-box-color`](docs/features/focus-box-color.zh-CN.md) | 自定义 → a 对焦 → `a10` 对焦点显示 → 对焦点颜色（第 6 行） |
| [`49-imenu-page2`](docs/features/imenu-page2.zh-CN.md) | 自定义 → `f1`（照片）/ `g1`（视频）→ 自定义 `i` 菜单。在顶行按上或底行按下切换至第 2/2 页。 |
| [`36-delete-button`](docs/features/delete-button.zh-CN.md) | 自定义 → `f2` 自定义控制（拍摄）/ `g2` 自定义控制 → 删除按钮（末项） |
| [`00-platform`](docs/how-it-works.zh-CN.md) | 设定菜单顶部 → Fenestra → Modules（模块管理），或设定 → WonderLantern（模块设置） |
| [`01-language`](docs/features/localization.zh-CN.md) | 设定 → 语言。全部 13 个销售地区均可选 29 种语言。 |
| [`26-shutter-sound`](docs/features/shutter-sound.zh-CN.md) | 设定 → 照相机声音 → 快门音来源（第 6 行） |
| [`29-focal-length`](docs/features/focal-length.zh-CN.md) | 设定 → 焦距显示（电池信息上方 6 个开关中的第 1 个） |
| [`38-noncpu-mf-assist`](docs/features/noncpu-mf-assist.zh-CN.md) | 设定 → 非CPU镜头对焦辅助（电池信息上方开关组从上数第 2 个） |
| [`41-focus-spoof`](docs/features/focus-spoof.zh-CN.md) | 设定 → Z8 镜头机身 ID、照片即时取景 60 Hz（电池信息上方开关组第 3、4 个） |
| [`42-shutter-shield`](docs/features/shutter-shield.zh-CN.md) | 设定 → 关机时关闭快门、更换镜头时关闭快门（第 5、6 个，紧邻电池信息上方） |
| [`22-battery`](docs/features/battery.zh-CN.md) | 设定 → 电池信息 → 电池电量(%) |
| [`28-localization`](docs/features/localization.zh-CN.md) | 新增菜单文字与状态提示自动跟随设定 → 语言。 |
| [`30-menus`](docs/menu-positions.zh-CN.md) | 我的菜单 → 添加项目 → 照片拍摄、视频拍摄、自定义设定或设定 |
| [`31-settings`](docs/how-it-works.zh-CN.md) | 设定 → 重设所有设定，以及照片拍摄、视频拍摄和自定义设定各自的重设项 |
| [`32-runtime`](docs/how-it-works.zh-CN.md) | 启动和唤醒时自动恢复，无独立菜单项。 |
| [`33-afmodels`](docs/features/subject-models.zh-CN.md) | 应用 → AF 模型（7 个槽位、16 个变体）。照片或视频 → AF/MF 侦测对象选项选择对象。 |
| [`43-qwerty-keyboard`](docs/features/qwerty-keyboard.zh-CN.md) | 文字输入时自动使用 QWERTY，文件名和 IP 地址除外，无开关。 |
| [`44-wifi-region`](docs/features/wifi-region.zh-CN.md) | 独立于 40 项之外。应用 → 选择模组 → Wi-Fi 区域。默认关闭，无机内菜单项。 |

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

机主 Zf 的真机测试仅覆盖 v0.5.5 或更早版本。**v0.5.8-beta3 尚待真机验证。**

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
| [YCX81/z8-extended](https://github.com/YCX81/z8-extended) | 单点 AF 侦测、人脸优先 AF 与智能对焦微调参考 |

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
