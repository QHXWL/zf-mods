<p align="right"><a href="menu-positions.md">English</a> | <b>简体中文</b></p>

# 菜单位置

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

按菜单路径查找相机中的每项设置。本页适用于 **`zf-mods v0.5.8-beta3`（测试预发布版）**。只有安装了相应功能，对应的行才会出现。**`—`** 表示无可选项，或指南未给出默认值。尼康原有菜单的名称以相机显示为准。

**跳转：** [照片拍摄菜单](#照片拍摄菜单) · [视频拍摄菜单](#视频拍摄菜单) · [自定义设定](#自定义设定) · [设定菜单](#设定菜单) · [i 菜单](#i-菜单) · [我的菜单](#我的菜单) · [回放](#回放) · [在应用中设置，相机内没有](#在应用中设置相机内没有) · [自动生效，无设置项](#自动生效无设置项) · [存储卡模块](#存储卡模块)

## 照片拍摄菜单

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| **选择图像区域** | 照片拍摄菜单 → 图像区域 → 选择图像区域 | FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24 | FX | [图像区域](features/crop.zh-CN.md) |
| **自动DX裁切** | 照片拍摄菜单 → 图像区域 → 自动DX裁切（第三行；与视频共用） | **开启** / **关闭** | 关闭 | [自动DX裁切](features/auto-dx-crop.zh-CN.md) |
| **裁切时保留完整 RAW** | 照片拍摄菜单 → 图像区域 → 裁切时保留完整 RAW（第四行） | **开启** / **关闭** | 开启 | [图像区域](features/crop.zh-CN.md) |
| **H+连拍速度** | 照片拍摄菜单 → H+连拍速度（RAW录制下方） | 标准 (14位)、14fps、15fps、16fps、17fps | 标准 (14位) | [H+ 速度](features/hplus-fps.zh-CN.md) |
| **C15/C30连拍速度** | 照片拍摄菜单 → C15/C30连拍速度（H+连拍速度下方） | 15/30、15/25、15/20、20/30、20/25、25/30 fps | 15/30 fps | [C15/C30](features/burst.zh-CN.md) |
| **日期印记** | 照片拍摄菜单 → 日期印记（C15/C30连拍速度下方） | 关闭、年 月 日、年 月 日 时:分、月 日 年、日 月 年、日 时:分 | 关闭 | [日期印记](features/date-stamp.zh-CN.md) |
| **印记颜色** | 照片拍摄菜单 → 日期印记 → 印记颜色（第 7 行） | 琥珀色、红色、黄色、白色 | 琥珀色 | [日期印记](features/date-stamp.zh-CN.md) |
| **胶片发光** | 照片拍摄菜单 → 日期印记 → 胶片发光（第 8 行） | 启用 / 关闭 | 关闭 | [日期印记](features/date-stamp.zh-CN.md) |
| **在RAW中保存胶片颗粒** | 照片拍摄菜单 → 胶片颗粒设定 → 在RAW中保存胶片颗粒（第四行） | **开启** / **关闭** | 开启 | [RAW 颗粒](features/clean-nef-grain.zh-CN.md) |
| **像素位移合成** | 照片拍摄菜单 → 像素位移合成（像素变化拍摄下方） | 扫描存储卡、合成全部组、取消合成、状态行 | — | [像素位移](features/pixelshift.zh-CN.md) |
| **间隔时间** | 照片拍摄菜单 → 间隔拍摄 → 间隔时间 | 在尼康原有数值上新增 0.1–0.4 和 0.6–0.9 秒 | 不变 | [间隔拍摄](features/interval.zh-CN.md) |
| **隐藏创意优化校准** | 照片拍摄菜单 → 管理优化校准 → 隐藏创意优化校准（第五行；与视频共用） | 开启 / 关闭 | 关闭 | [隐藏创意校准](features/hide-creative20.zh-CN.md) |
| 云端槽位 **1–9**（云朵图标） | 照片拍摄菜单 → 管理优化校准 → 保存/编辑、重命名、删除或载入/保存 → 槽位列表，C-9 之后 | 槽位 1–9 | — | [云端槽位](features/cloud-slots.zh-CN.md) |
| **设定优化校准** | 照片拍摄菜单 → 设定优化校准 | AUTO 下现在可用 | — | [AUTO 解锁](features/auto-unlock.zh-CN.md) |

## 视频拍摄菜单

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| **N-RAW 12位(NEV)** | 视频拍摄菜单 → 视频文件类型 | 文件类型 | — | [N-RAW](features/nraw.zh-CN.md) |
| **ProRes RAW 12位(MOV)** | 视频拍摄菜单 → 视频文件类型 | 文件类型 | — | [ProRes RAW](features/prores-raw.zh-CN.md) |
| **ProRes 422 10位(MOV)** | 视频拍摄菜单 → 视频文件类型 | 文件类型 | — | [ProRes 422](features/prores.zh-CN.md) |
| N-RAW 画面尺寸 | 视频拍摄菜单 → 画面尺寸/帧频 | [FX] 4032x2268, [DX] 3984x2240, [FX 3:2] 4032x2688, [FX] 6048x3402, [FX 3:2] 6048x4032, [DX 3:2] 3984x2656 | [FX] 4032x2268; 30p | [N-RAW](features/nraw.zh-CN.md), [片门全开](features/opengate-dx.zh-CN.md) |
| ProRes RAW 画面尺寸 | 视频拍摄菜单 → 画面尺寸/帧频 | [FX] 4032x2268, [DX] 3984x2240, [FX 3:2] 4032x2688, [DX 3:2] 3984x2656 | [FX] 4032x2268; 30p | [ProRes RAW](features/prores-raw.zh-CN.md), [片门全开](features/opengate-dx.zh-CN.md) |
| ProRes 422 画面尺寸 | 视频拍摄菜单 → 画面尺寸/帧频 | 3840×2160、1920×1080、[FX 3:2] 3840x2560、[FX] 5376x3024、[FX 3:2] 4800x3200 | 3840×2160; 30p | [ProRes 422](features/prores.zh-CN.md), [5.4K 与 4.8K](features/video-5k4.zh-CN.md) |
| 新增 H.265 画面尺寸 | 视频拍摄菜单 → 画面尺寸/帧频 | [FX 3:2] 3840x2560, [FX] 5376x3024, [FX 3:2] 4800x3200 | 3840×2160; 30p | [片门全开](features/opengate-dx.zh-CN.md), [5.4K 与 4.8K](features/video-5k4.zh-CN.md) |
| **视频品质**（N-RAW） | 视频拍摄菜单 → 视频品质 | 高★、精细★、标准、基本 | 高★ | [N-RAW](features/nraw.zh-CN.md) |
| **视频品质**（ProRes RAW） | 视频拍摄菜单 → 视频品质 | ProRes RAW HQ、ProRes RAW Standard | ProRes RAW Standard | [ProRes RAW](features/prores-raw.zh-CN.md) |
| **视频品质**（ProRes 422） | 视频拍摄菜单 → 视频品质 | ProRes 422 HQ、ProRes 422、ProRes 422 LT、ProRes 422 Proxy | ProRes 422 HQ | [ProRes 422](features/prores.zh-CN.md) |
| **视频比特率 (H.265)** | 视频拍摄菜单 → 视频比特率 (H.265)（替换视频品质一行） | 100%, 80%, 60%, 40%, 20% | 100% | [H.265 码率](features/h265-quality.zh-CN.md) |
| **色调模式** | 视频拍摄菜单 → 视频文件类型 → 高亮文件类型，按 ▶（色调模式） | 在 N-Log 下方新增 S-Log3 与 Log3G10（N-RAW、ProRes RAW、ProRes 422、H.265 10位） | Log 配置：N-Log | [Log](features/log.zh-CN.md) |
| **高ISO降噪** | 视频拍摄菜单 → 高ISO降噪（H.265 10位或 ProRes 422 使用 Log 时） | 高、标准、低、关闭；Log 单独保存 | 关闭 | [Log](features/log.zh-CN.md) |
| **变形镜头画面展宽** | 视频拍摄菜单 → 变形镜头画面展宽（视频品质下方） | 关闭、1.25x、1.30x、1.33x、1.50x、1.60x、1.80x、2.00x | 关闭 | [变形镜头](features/anamorphic.zh-CN.md) |
| **竖拍视频旋转** | 视频拍摄菜单 → 竖拍视频旋转（变形镜头画面展宽下方） | 关闭、自动 (90°/270°)、自动 (+180°)、90° (手柄向下)、270° (手柄向上)、180° | 关闭 | [竖拍视频](features/vertical-video.zh-CN.md) |
| **自动DX裁切** | 视频拍摄菜单 → 图像区域 → 自动DX裁切（最后一行；与照片共用） | **开启** / **关闭** | 关闭 | [自动DX裁切](features/auto-dx-crop.zh-CN.md) |
| **隐藏创意优化校准** | 视频拍摄菜单 → 管理优化校准 → 隐藏创意优化校准 | 开启 / 关闭 | 关闭 | [隐藏创意校准](features/hide-creative20.zh-CN.md) |
| 云端槽位 **1–9** | 视频拍摄菜单 → 管理优化校准 → 槽位列表，C-9 之后 | 槽位 1–9 | — | [云端槽位](features/cloud-slots.zh-CN.md) |
| **设定优化校准**、**HLG 品质** | 视频拍摄菜单 → 设定优化校准 / HLG 品质 | AUTO 下现在可用 | — | [AUTO 解锁](features/auto-unlock.zh-CN.md) |

## 自定义设定

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| **智能对焦微调** | 自定义设定菜单 → a 对焦 → 智能对焦微调（a3 锁定跟踪对焦下方） | 关闭 / 启用；跟踪风格：标准、锁定优先、灵敏响应、均衡；场景预设：自动、动物优先、人像优先、运动优先、交通工具；遮挡保持、部位锁定、景深范围：级别 1–5；侦测灵敏度：标准、高灵敏、防误检 | 关闭；标准、自动、级别 1、级别 1、级别 1、标准 | [智能对焦微调](features/ai-af.zh-CN.md) |
| **单点AF侦测** | 自定义设定菜单 → a 对焦 → 单点AF侦测（a8 限制AF区域模式选择下方） | 关闭 / 开启 | 关闭 | [单点AF侦测](features/spaf-subject-detection.zh-CN.md) |
| **人脸优先AF** | 自定义设定菜单 → a 对焦 → 人脸优先AF（单点AF侦测下方） | 关闭、最左人脸、最右人脸、最大人脸、注册人脸 | 关闭 | [人脸优先](features/face-priority.zh-CN.md) |
| **优先位置**、**识别灵敏度**、**自动更新** | 自定义设定菜单 → a 对焦 → 人脸优先AF | 人脸 1–8；标准、宽容、精确；开启 / 关闭 | 人脸 1；标准；关闭 | [人脸优先](features/face-priority.zh-CN.md) |
| **注册当前人脸**、**清除当前人脸**、**清除全部人脸** | 自定义设定菜单 → a 对焦 → 人脸优先AF | 操作项；需要卡上的模型文件 | — | [人脸优先](features/face-priority.zh-CN.md) |
| **对焦点颜色** | 自定义设定菜单 → a 对焦 → a10 对焦点显示 → 对焦点颜色（最后一行） | 红色、白色 | 红色 | [对焦点颜色](features/focus-box-color.zh-CN.md) |
| **d3 预拍选项** | 自定义设定菜单 → d 拍摄/显示 → d3 预拍选项 | 无、0.3、0.5、1.0 秒（尼康原有；现在支持 C15/C30 RAW） | 不变 | [C15/C30](features/burst.zh-CN.md) |
| **d6 快门类型** | 自定义设定菜单 → d 拍摄/显示 → d6 快门类型 | 自动、机械快门、电子前帘快门、电子快门（随快门声功能增加；i 菜单和“快门类型”按钮中也有）；AUTO 下可用 | 不变 | [AUTO 解锁](features/auto-unlock.zh-CN.md), [快门音](features/shutter-sound.zh-CN.md) |
| **d8 限制可选择的图像区域** | 自定义设定菜单 → d 拍摄/显示 → d8 限制可选择的图像区域 | FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24 | 全部勾选；FX 无法取消 | [图像区域](features/crop.zh-CN.md) |
| `f1` **自定义 `i` 菜单**第 2/2 页 | 自定义设定菜单 → f 控制 → f1 自定义 i 菜单 → 按上或下翻页 | 另 12 个槽位 | 出厂预设 | [双页 i 菜单](features/imenu-page2.zh-CN.md) |
| **删除按钮** | 自定义设定菜单 → f 控制 → f2 自定义控制（拍摄） → 删除按钮 | Fn 按钮的功能列表；无 | 缩放开启/关闭 | [删除按钮](features/delete-button.zh-CN.md) |
| **重新调用拍摄功能**、**重新调用拍摄功能(保持)** | 自定义设定菜单 → f 控制 → f2 自定义控制（拍摄） → Fn、AE-L/AF-L、视频录制按钮或删除按钮 | 在其设置页面选择要调用的值 | 未分配；调用快门速度 1/8000 秒 | [重新调用拍摄功能](features/recall-shooting.zh-CN.md) |
| `g1` **自定义 `i` 菜单**第 2/2 页 | 自定义设定菜单 → g 视频 → g1 自定义 i 菜单 → 按上或下翻页 | 另 12 个槽位 | 出厂预设 | [双页 i 菜单](features/imenu-page2.zh-CN.md) |
| **删除按钮** | 自定义设定菜单 → g 视频 → g2 自定义控制 → 删除按钮 | 视频 Fn 功能列表；无 | 缩放开启/关闭 | [删除按钮](features/delete-button.zh-CN.md) |
| **色彩显示辅助** | 自定义设定菜单 → g 视频 → 色彩显示辅助 | 尼康原有开关；现在也适用于 S-Log3 与 Log3G10 | 不变 | [Log](features/log.zh-CN.md) |

## 设定菜单

从**焦距显示**到**更换镜头时关闭快门**的六个开关按此顺序排列，位于**电池信息**正上方。

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| **Fenestra** | 设定菜单 → Fenestra | 管理存储卡模块（.wlm） | — | [存储卡模块](how-it-works.zh-CN.md) |
| **语言(Language)** | 设定菜单 → 语言(Language) | 29 种语言 | 当前语言 | [语言](features/localization.zh-CN.md) |
| **快门音来源** | 设定菜单 → 照相机声音 → 快门音来源（第六行） | 默认、从存储卡 | 默认 | [快门音](features/shutter-sound.zh-CN.md) |
| **焦距显示** | 设定菜单 → 焦距显示 | **开启** / **关闭** | 开启 | [焦距](features/focal-length.zh-CN.md) |
| **非CPU镜头对焦辅助** | 设定菜单 → 非CPU镜头对焦辅助 | **开启** / **关闭** | 开启 | [非CPU辅助](features/noncpu-mf-assist.zh-CN.md) |
| **Z8 镜头机身 ID** | 设定菜单 → Z8 镜头机身 ID | **开启** / **关闭** | 关闭 | [60 Hz 与 Z8 ID](features/focus-spoof.zh-CN.md) |
| **照片即时取景 60 Hz** | 设定菜单 → 照片即时取景 60 Hz | **开启** / **关闭** | 关闭 | [60 Hz 与 Z8 ID](features/focus-spoof.zh-CN.md) |
| **关机时关闭快门** | 设定菜单 → 关机时关闭快门 | **开启** / **关闭** | 关闭 | [快门保护](features/shutter-shield.zh-CN.md) |
| **更换镜头时关闭快门** | 设定菜单 → 更换镜头时关闭快门 | **开启** / **关闭** | 关闭 | [快门保护](features/shutter-shield.zh-CN.md) |
| **电池电量(%)** | 设定菜单 → 电池信息 → 电池电量(%) | **开启** / **关闭** | 开启 | [电量](features/battery.zh-CN.md) |

## i 菜单

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| **1/2** 与 **2/2** 页 | 拍摄 i 菜单 → 首行按上或末行按下 | 照片 24 个槽位，视频 24 个槽位 | 第 1/2 页 | [双页 i 菜单](features/imenu-page2.zh-CN.md) |
| **图像区域** | 照片 i 菜单 → 图像区域 | FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24 | FX | [图像区域](features/crop.zh-CN.md) |
| **设定优化校准** | i 菜单 → 设定优化校准 | AUTO 下现在可用；含云端槽位 | — | [AUTO 解锁](features/auto-unlock.zh-CN.md), [云端槽位](features/cloud-slots.zh-CN.md) |
| **HLG 品质** | 视频 i 菜单 → HLG 品质 | AUTO 下现在可用 | — | [AUTO 解锁](features/auto-unlock.zh-CN.md) |
| **画面尺寸/帧频** | 视频 i 菜单 → 画面尺寸/帧频 | 包含新增尺寸 | — | [5.4K 与 4.8K](features/video-5k4.zh-CN.md) |

## 我的菜单

以下项目不能单独添加：**电池电量(%)**（请添加**电池信息**）、**在RAW中保存胶片颗粒**（请添加**胶片颗粒设定**）、**隐藏创意优化校准**（请添加**管理优化校准**）、**快门音来源**（请添加**照相机声音**）。**Fenestra** 不能添加。

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| 照片项目，如**日期印记**、**自动DX裁切**、**裁切时保留完整 RAW**、**胶片颗粒设定** | 我的菜单 → 添加项目 → 照片拍摄菜单 | — | 未添加 | [日期印记](features/date-stamp.zh-CN.md), [图像区域](features/crop.zh-CN.md), [RAW 颗粒](features/clean-nef-grain.zh-CN.md) |
| 视频项目，如**变形镜头画面展宽**、**竖拍视频旋转**、**自动DX裁切** | 我的菜单 → 添加项目 → 视频拍摄菜单 | — | 未添加 | [变形镜头](features/anamorphic.zh-CN.md), [竖拍视频](features/vertical-video.zh-CN.md), [自动DX裁切](features/auto-dx-crop.zh-CN.md) |
| **智能对焦微调**、**单点AF侦测**、**人脸优先AF**、**对焦点颜色** | 我的菜单 → 添加项目 → 自定义设定菜单 | — | 未添加 | [智能对焦微调](features/ai-af.zh-CN.md), [单点AF侦测](features/spaf-subject-detection.zh-CN.md), [人脸优先](features/face-priority.zh-CN.md), [对焦点颜色](features/focus-box-color.zh-CN.md) |
| 设定菜单的六个开关；**电池信息** | 我的菜单 → 添加项目 → 设定菜单 | — | 未添加 | [焦距](features/focal-length.zh-CN.md), [非CPU辅助](features/noncpu-mf-assist.zh-CN.md), [60 Hz 与 Z8 ID](features/focus-spoof.zh-CN.md), [快门保护](features/shutter-shield.zh-CN.md), [电量](features/battery.zh-CN.md) |

## 回放

尼康的回放菜单中没有新增项目。

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| 放大显示裁切画面 | 回放 → 放大 | — | 自动 | [图像区域](features/crop.zh-CN.md) |
| 新增视频尺寸与 Log 回放 | 回放 → 播放片段 | — | 自动 | [5.4K 与 4.8K](features/video-5k4.zh-CN.md), [片门全开](features/opengate-dx.zh-CN.md), [Log](features/log.zh-CN.md) |

## 在应用中设置，相机内没有

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| **自定义优化 AF 模型** | 应用 → AF 模型 | 7 个侦测器分别选择模型或尼康原版；也可全部保留尼康原版 | — | [主体识别模型](features/subject-models.zh-CN.md) |
| **Wi-Fi 区域** | 应用 → 选择模组 → Wi-Fi 区域 | 4-6、1-3、20-22、17-19、25、23-24、8-10、14-16、7 | 关闭（保留相机原区域；列表预选 4-6） | [Wi-Fi 区域](features/wifi-region.zh-CN.md) |

## 自动生效，无设置项

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| QWERTY 键盘 | 任意文字输入（文件名、IP 地址与 ATOMOS AirGlu BT 相机名除外） | — | 自动 | [QWERTY](features/qwerty-keyboard.zh-CN.md) |
| 新增项目的重设 | 设定菜单 → 重设所有设定；照片、视频、自定义设定的重设各管自己的项目。例外：**隐藏创意优化校准**只随“重设所有设定”重设；**自动DX裁切**只随照片重设或“重设所有设定”重设 | — | 自动 | [功能与菜单](features-and-menus.zh-CN.md) |
| 其他功能共用的基础代码 | 无菜单项 | — | 自动 | [工作原理](how-it-works.zh-CN.md) |

## 存储卡模块

这是单独的 `.wlm` 文件，不属于固件。请复制到卡上的 `FENESTRA` 文件夹。一次只加载一个，并阅读过热控制页面的高温警告。

| 设置项 | 菜单路径 | 选项 | 默认值 | 功能页面 |
| --- | --- | --- | --- | --- |
| **Top display** | 设定菜单 → WonderLantern → zf-topscreen → Top display | Aperture (stock)、Battery %、Burst speed、Shots left (K)、RAW depth（12/14；已发布文件中尚无） | Battery % | [顶部显示屏](features/topscreen.zh-CN.md) |
| **Mode** | 设定菜单 → WonderLantern → zf-overheat → Mode | Off (Stock), High: 80C Limit, All: 80C Limit | High: 80C Limit | [过热控制](features/overheat.zh-CN.md) |
