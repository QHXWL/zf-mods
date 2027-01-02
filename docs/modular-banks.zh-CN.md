<p align="right"><a href="modular-banks.md">English</a> | <b>简体中文</b></p>

# 功能组与 AF 模型

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**`zf-mods v0.5.8-beta3`（Beta 预发布版）**的应用将 **40 项内置功能划分为 9 个功能组**。其中 1 组必选、8 组可独立选择，共有 **256 种组合**（`2^8`）。固件源码将这些功能划分为 13 个内部分组。此版本仍待真机测试。相机中的设置入口见[菜单位置](menu-positions.zh-CN.md)。

## 9 个功能组（40 项功能）

| 命令行功能组 ID | 类型与数量 | 包含的功能 |
| --- | :---: | --- |
| **`base-essentials`** | 必选 · 10 | `00-platform`（[Fenestra 模块管理器](how-it-works.zh-CN.md#存储卡模块)）、`01-language`（全部 13 个销售地区解锁）、`22-battery`（闪光图标闪烁防抖与重叠隐藏）、`29-focal-length`（`>=1000 mm` 整数安全显示）、`19-pixel-shift`（分组标记、I/O 报错、1 秒空闲释放待机、关机取消）、`26-shutter-sound`（CH/H+ 干净重触发、C15 非阻塞、超时保留）、`28-localization`、`30-menus`、`31-settings`（45 个“重设所有设定”键 + 照片/视频/自定义菜单各自重设）、`32-runtime`（启动时载入新增代码，无独立菜单项） |
| **`photo-shooting`** | 可选 · 5 | `16-image-area`（8 种照片裁切、关闭“保留完整 RAW”时的标准 FX NEF 兼容性、机内 RAW 处理/修剪/叠加、8 行 `d8 限制可选择的图像区域`、DX 镜头畸变解算、回放放大修复、真实比例画中画导览）、`17-burst`（6-SubIFD 对齐 NEF、原厂镜头/尾部记录、`MN 0x0045` 裁切框、双卡剩余张数）、`18-hplus-fps`（加速 H+ 下 14 位无损 RAW 显影、焦距变化拍摄排除）、`27-sub1s-interval`（迟到节拍半按 AF 修复）、**`48-date-stamp`**（仅限 JPEG 的 7 段胶片日期印记） |
| **`video-log`** | 可选 · 10 | `10-video-core`、`11-nraw`、`12-open-gate`、`13-prores`、`14-video-quality`、`15-log`、`23-log-nr`（独立 Log 高ISO降噪）、`21-desqueeze`（排除 HDMI、EVF 偏移、角标跟随）、`34-5k4`、**`46-vertical-video`**（关闭加 5 种 MOV 视频旋转模式） |
| **`focus-lens`** | 可选 · 5 | `38-noncpu-mf-assist`（按光圈自适应的 PDAF 合焦点容差）、`40-focus-box-color`（`CSM a10`）、**`47-spaf-subject-detection`**（`CSM a 对焦` 中位于 `a8` 下方）、**`50-face-priority`**（`CSM a 对焦` 中位于 `a8` 下方）、**`51-ai-af`**（`CSM a 对焦` 中位于 `a3` 下方） |
| **`controls-picctrl`** | 可选 · 6 | `35-picctrl`（跨模式云端槽位保护、黑白拨杆校验、空“自定义”标题防卡死修复）、`36-delete-button`（二级选择器差一修复、回放修复、录制视频修复）、`37-auto-unlock`（优化校准按钮+拨盘、HLG `i` 菜单、`d6` 修复）、`39-hide-creative20`（隐藏标题 + 载入设定钳制）、**`45-clean-nef-grain`**（`胶片颗粒设定 → 在RAW中保存胶片颗粒`）、**`49-imenu-page2`**（24 槽位双页照片/视频 `i` 菜单） |
| **`shutter-shield`** | 可选 · 1 | `42-shutter-shield`（开关位于设定菜单“电池信息”正上方；仅开“更换镜头”时的冷启动重开、S2 手动恢复修复、Phase-3 唤醒回弹修复） |
| **`focus-spoof`** | 可选 · 1 | `41-focus-spoof`（从 `CSM a12` 迁至设定菜单“电池信息”正上方，并支持加入我的菜单） |
| **`qwerty-keyboard`** | 可选 · 1 | `43-qwerty-keyboard` |
| **`af-models`** | 可选 · 1 | `33-afmodels`（7 个 NOR 槽位，16 个可选变体） |

**请注意**

- **设定菜单排列：** 6 个自定义开关（焦距显示、非CPU镜头对焦辅助、Z8 镜头机身 ID、照片即时取景 60 Hz、关机时关闭快门、更换镜头时关闭快门）集中在**电池信息**正上方，仅显示已安装功能组对应的行。
- **将删除按钮或 Fn 按钮设为“选择图像区域”时，** 同时安装 `photo-shooting` 才能切换到新增的图像区域（`HX`、`4:3`、`2.39:1`、`65:24`）。
- **重设所有设定**使用的重设表**共 45 项**（尼康原有 14 项，新增 31 项，含联动的 RAW 位深）。**重设照片拍摄菜单**、**重设视频拍摄菜单**和**重设自定义设定**分别重设各菜单中已安装功能组的新增设定。**自动DX裁切**只随照片拍摄菜单重设或“重设所有设定”重设；**隐藏创意优化校准**只随“重设所有设定”重设。
- **我的菜单：** 全部四个分类（照片拍摄、视频拍摄、自定义设定、设定）均可加入新增功能。以下项目不能单独添加：**电池电量(%)**（请添加**电池信息**）、**在RAW中保存胶片颗粒**（请添加**胶片颗粒设定**）、**隐藏创意优化校准**（请添加**管理优化校准**）、**快门音来源**（请添加**照相机声音**）。**Fenestra** 不能添加。如果之后增减了功能组，请检查“我的菜单”并重新添加有变化的项目。
- **移除后重新安装某功能组：** 相机保留已保存的值，重新安装后通常会恢复此前的开关状态。
- **注册人脸模型文件：** `50-face-priority`（位于 `focus-lens` 组）在常规模式下无需额外文件；使用**注册人脸**模式时，需要在存储卡上放置 `ARCINT8.BIN`（`L5NET.BIN` 可选）。详见[人脸优先AF](features/face-priority.zh-CN.md)。

### 可选 Wi-Fi 区域（`44-wifi-region`）

`44-wifi-region` **不属于**上述 9 个功能组。它在功能组列表下方有独立开关，默认**关闭**，选择**全部功能组**时也**不会**开启它。启用前请阅读 [Wi-Fi 区域](features/wifi-region.zh-CN.md)。

## AF 模型（`33-afmodels`）

尼康固件在 NOR 中包含 7 个主体侦测模型槽位。在应用第 2 步中，可为每个槽位保留尼康原厂数据，或从共 **16 个可选优化变体**中选择：

| 槽位 | 主体 | 推荐 | 其他可选 | 作者 |
| :---: | --- | --- | --- | --- |
| 1 | 人物 | 优化版 | 原厂 | [YCX81](https://github.com/YCX81/expeed7-models) |
| 2 | 动物 | 优化版 | 原厂 | [YCX81](https://github.com/YCX81/expeed7-models) |
| 3 | 鸟类 | E7.5-preview | V4、V3 CAL、V3、V2、原厂 | [NNIIYYYX](https://github.com/NNIIYYYX/e7.5-preview)（E7.5）、[YCX81](https://github.com/YCX81/expeed7-models) |
| 4 | 交通工具 | 优化版 | CAL、原厂 | [YCX81](https://github.com/YCX81/expeed7-models) |
| 5 | 飞机 | 优化版 | 原厂 | [YCX81](https://github.com/YCX81/expeed7-models) |
| 6 | 自动 · 动物 | V2 | V1、CAL、原厂 | [YCX81](https://github.com/YCX81/expeed7-models) |
| 7 | 自动 · 交通工具和飞机 | V2 | V1、CAL、原厂 | [YCX81](https://github.com/YCX81/expeed7-models) |

不确定时请保留推荐项。相机内没有切换开关：如需更换模型，请重新安装。见[更好的主体侦测](features/subject-models.zh-CN.md)。

## 各方式可以选择什么

| | 应用 · USB | 应用 · SD 卡 | [`scripts/merge.py`](building.zh-CN.md) |
| --- | :---: | :---: | :---: |
| 选择功能组（256 种组合） | ✅ | ✅ | 全部 40 项 |
| 选择 AF 模型（7 槽位 / 16 变体） | ✅ | ✅ | 推荐模型 |
| 可选 `44-wifi-region` | ✅ | ✅ | – |

<details>
<summary><b>命令行选项</b></summary>

`scripts/sapp/zf_sapp_usb.py` 使用上表中的功能组 ID：

- `--banks all`、`--banks minimum`，或逗号分隔列表，例如 `--banks video-log,focus-lens,controls-picctrl`
- `--af slot=variant` 用于单个 AF 模型槽位

</details>
