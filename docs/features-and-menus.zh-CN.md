<p align="right"><a href="features-and-menus.md">English</a> | <b>简体中文</b></p>

# 功能与菜单

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; **功能** &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**`zf-mods v0.5.8-beta2（测试版）`** 集成了 **40 项内置功能、9 个内聚功能组（256 种零冲突组合）**，另加 7 槽位 AF 模型（16 个可选变体）和可选 Wi-Fi 区域设定。几乎所有选项都直接位于 Zf 的常规菜单中，关机后保留，可通过**设定菜单 → 重设所有设定**恢复默认（共 45 个设置键）；重设**照片拍摄**、**视频拍摄**与**自定义设定**菜单也会重设各自菜单中的新增项。

🟢 已在机主的 Zf 上测试或部分测试（v0.5.5 或更早版本） &nbsp;·&nbsp; 🟡 仅通过静态检查、宿主机 ASan/UBSan、Unicorn 及/或 `zf-qemu` 模拟验证 &nbsp;·&nbsp; 📦 可选存储卡模块

机主 Zf 上的真机测试基于 v0.5.5 或更早版本。**`v0.5.8-beta2（测试版）`——包括全部 7 项新功能及 v0.5.7/v0.5.8/v0.5.8-beta2 修复——尚未在真实相机上运行。**

**跳转：** [🎬 视频](#-视频) · [📷 照片](#-照片) · [🎯 对焦](#-对焦) · [🎛 操控](#-操控) · [🔋 显示、声音与区域](#-显示声音与区域) · [📦 存储卡模块](#-存储卡模块) · [按菜单查找](#按菜单查找)

---

## 🎬 视频

<p align="center"><img src="images/menu-video.png" width="560" alt="尼康原生视频菜单，内含 RAW、ProRes、新画面尺寸和 Log。"><br><sub>尼康原生视频菜单，内含 RAW、ProRes、新画面尺寸和 Log。</sub></p>

| | 功能 | 作用 | 相机中的位置 | 测试情况 |
| :---: | --- | --- | --- | --- |
| 🟢 | **[N-RAW 12 位](features/nraw.zh-CN.md)** | 录制最高 6K 的 `.NEV` RAW 视频，四档品质 | 视频文件类型 | 部分测试（6K 与 3:2）；品质档位为模拟测试 |
| 🟢 | **[5.4K 视频](features/video-5k4.zh-CN.md)** | H.265 与 ProRes 422 的 `5376×3024` | 画面尺寸/帧频 | 部分测试（H.265 与 ProRes LT） |
| 🟢 | **[3:2 片门全开](features/opengate-dx.zh-CN.md)** | 使用传感器全高，预览与回放铺满屏幕 | 画面尺寸/帧频 → `[FX 3:2]` / `[DX 3:2]` | 部分测试（FX）；DX 回退为模拟测试 |
| 🟢 | **[4.8K 片门全开](features/video-5k4.zh-CN.md)** | H.265 与 ProRes 422 的 `4800×3200` | 画面尺寸/帧频 → `[FX 3:2] 4800×3200` | 部分测试（H.265 10 位、ProRes LT 30p） |
| 🟢 | **[ProRes 422 10 位](features/prores.zh-CN.md)** | `.MOV`，HQ、422、LT、Proxy | 视频文件类型 → 视频品质 | 部分测试（HQ 与 LT） |
| 🟢 | **[ProRes RAW 12 位](features/prores-raw.zh-CN.md)** | `.MOV` RAW，HQ 与标准 | 视频文件类型 → 视频品质 | 部分测试；品质对比未完成 |
| 🟢 | **[S-Log3 与 Log3G10](features/log.zh-CN.md)** | 新增两种 Log 曲线，支持视图辅助 | 视频文件类型 → 色调模式 | 部分测试；色彩表修复为模拟测试 |
| 🟡 | **[Log 高 ISO 降噪](features/log.zh-CN.md)** | H.265 10 位与 ProRes 422 的独立 Log 降噪档位 | 高 ISO 降噪 | 仅模拟测试 |
| 🟡 | **[H.265 码率](features/h265-quality.zh-CN.md)** | 正常码率的 100%、80%、60%、40% 或 20% | 视频品质 | 仅模拟测试 |
| 🟡 | **[变形镜头画面展宽](features/anamorphic.zh-CN.md)** | `1.25x`–`2.00x`，排除 HDMI、EVF 偏移、角标跟随 | 变形镜头画面展宽 | 仅模拟测试 |
| 🟡 | **[竖拍视频旋转（新增）](features/vertical-video.zh-CN.md)** | 6 模式 `.MOV` 旋转元数据（`46-vertical-video`） | 视频旋转 | 仅静态、Unicorn 与 `zf-qemu` |

> [!IMPORTANT]
> **这些格式需要在 SD 卡插槽中使用高速存储卡。** ProRes RAW HQ 的数据率可能超出任何 SD 卡的能力。见[存储卡速度](known-limits.zh-CN.md#存储卡速度)。

<details>
<summary><b>新增视频模式与准确尺寸对照表</b></summary>

30p、25p、24p 对应 29.97p、25p、23.976p；标 `†` 表示尚未在机主的 Zf 上录制过。

| 格式 | 菜单 | 文件 | 帧频 |
| --- | --- | --- | --- |
| N-RAW 12 位 | `[FX] 6048×3402`（6K 16:9） | 6060×3410 | 30p、25p、24p |
| N-RAW 12 位 | `[FX 3:2] 6048×4032`（6K 片门全开） | 6060×4040 | 30p、25p、24p |
| N-RAW 12 位 | `[FX] 4032×2268`（4K 16:9） | 4040×2276 † | 30p、25p、24p |
| N-RAW 12 位 | `[FX 3:2] 4032×2688`（4K 片门全开） | 4040×2692 | 30p、25p、24p |
| N-RAW 12 位 | `[DX] 3984×2240`（4K 16:9） | 3996×2248 † | 60p、50p、30p、25p、24p |
| N-RAW 12 位 | `[DX 3:2] 3984×2656`（DX 片门全开） | 3996×2664 † | 30p、25p、24p |
| ProRes RAW 12 位 | `[FX] 4032×2268`（4K 16:9） | 4040×2276 † | 30p、25p、24p |
| ProRes RAW 12 位 | `[DX] 3984×2240`（4K 16:9） | 3996×2248 † | 30p、25p、24p |
| ProRes RAW 12 位 | `[FX 3:2] 4032×2688`（4K 片门全开） | 4040×2692 | 30p、25p、24p |
| ProRes RAW 12 位 | `[DX 3:2] 3984×2656`（DX 片门全开） | 3996×2664 | 30p、25p、24p |
| ProRes 422 10 位 | `3840×2160`（4K 16:9） | 3840×2160 | 60p、50p、30p、25p、24p |
| ProRes 422 10 位 | `1920×1080`（全高清） | 1920×1080 † | 120p、100p、60p、50p |
| ProRes 422 10 位 | `[FX 3:2] 3840×2560`（片门全开） | 3840×2560 | 30p、25p、24p |
| ProRes 422 10 位 | `[FX] 5376×3024`（5.4K 16:9） | 5376×3024 | 30p、25p、24p |
| ProRes 422 10 位 | `[FX 3:2] 4800×3200`（4.8K 片门全开） | 4800×3200 | 30p、25p †、24p † |
| H.265 10 位 | `[FX] 5376×3024`（5.4K 16:9） | 5376×3024 | 30p、25p、24p |
| H.265 10 位 | `[FX 3:2] 4800×3200`（4.8K 片门全开） | 4800×3200 | 30p、25p †、24p † |
| H.265 10 位 | `[FX 3:2] 3840×2560`（片门全开） | 3840×2560 | 30p、25p、24p |
| H.265 8 位 | `[FX] 5376×3024`（5.4K 16:9） | 5376×3024 | 30p、25p †、24p † |
| H.265 8 位 | `[FX 3:2] 4800×3200`（4.8K 片门全开） | 4800×3200 † | 30p、25p、24p |
| H.265 8 位 | `[FX 3:2] 3840×2560`（片门全开） | 3840×2560 † | 30p、25p、24p |

</details>

---

## 📷 照片

<p align="center"><img src="images/menu-crops.png" width="560" alt="新图像区域，各有专属图标。"><br><sub>新图像区域，各有专属图标。</sub></p>

| | 功能 | 作用 | 相机中的位置 | 测试情况 |
| :---: | --- | --- | --- | --- |
| 🟢 | **[新图像区域](features/crop.zh-CN.md)** | 8 种照片裁切（含 HX、4:3、2.39:1、65:24）；关闭“保留完整 RAW”时的标准 FX NEF 兼容性；8 行 `d8`；DX 镜头畸变解算；回放放大与真实比例画中画导览 | 选择图像区域 / `d8` | 部分测试；v0.5.7/v0.5.8 修复为模拟测试 |
| 🟡 | **[自动 DX 裁切](features/auto-dx-crop.zh-CN.md)** | 选择 DX 镜头是否自动切换到 DX | 选择图像区域 → 自动 DX 裁切 | 仅模拟测试 |
| 🟢 | **[C15/C30 RAW](features/burst.zh-CN.md)** | 6-SubIFD 对齐 NEF、原厂镜头/尾部记录、`MN 0x0045` 裁切框、双卡剩余张数、预拍与预拍纯 RAW 回放放大修复 | C15/C30 RAW、自定义设定 `d3` | 部分测试；v0.5.7/v0.5.8/beta2 修复为模拟测试 |
| 🟢 | **[更快的 H+](features/hplus-fps.zh-CN.md)** | 14、15、16 或 17 fps；14 位无损 RAW 显影并排除焦距变化拍摄 | H+连拍速度 | 部分测试（16.8 fps）；14 位路径为模拟测试 |
| 🟢 | **[像素位移合成](features/pixelshift.zh-CN.md)** | 机内合并 4、8、16 或 32 张；分组标记、I/O 报错、1 秒空闲释放待机、关机取消 | 像素位移合成 | 部分测试（早期版本）；修复为模拟测试 |
| 🟡 | **[短间隔拍摄](features/interval.zh-CN.md)** | 新增 0.1–0.4 与 0.6–0.9 秒间隔，修复迟到节拍半按 AF | 间隔拍摄 → 间隔时间 | 仅模拟测试 |
| 🟡 | **[调用拍摄功能](features/recall-shooting.zh-CN.md)** | 一键调用已保存的设置 | 自定义设定 `f2` | 仅模拟测试 |
| 🟡 | **[日期打印（新增）](features/date-stamp.zh-CN.md)** | 仅限 JPEG 的 7 段胶片日期打印（`48-date-stamp`） | 照片拍摄 → 日期打印 | 仅静态、Unicorn 与 `zf-qemu` |

<details>
<summary><b>照片图像区域与准确像素尺寸对照表</b></summary>

关闭**裁切时保留完整 RAW** 时，HX、4:3、2.39:1 与 65:24 仍保存完整 `6064×4040` 的标准 FX 兼容 NEF，并将裁切信息写入文件（兼容 Adobe 软件及机内 RAW 处理/修剪/叠加）。开启**裁切时保留完整 RAW** 时，所有区域均记录 `6064×4040` RAW。JPEG/HEIF 保持对应裁切尺寸。标 `†` 表示尚未从真机文件检查。

| 图像区域 | 比例 | RAW | JPEG / HEIF L | M | S |
| --- | --- | --- | --- | --- | --- |
| FX（尼康） | 3:2 | 6064×4040 | 6048×4032 | 4528×3024 | 3024×2016 |
| DX（尼康） | 3:2 | 4000×2672 | 3984×2656 | 2976×1992 | 1984×1328 |
| HX (28×18) | 3:2 | 6064×4040 † | 4656×3104 | 3488×2328 † | 2320×1552 |
| 4:3 (32×24) | 4:3 | 6064×4040 † | 5376×4032 | 4032×3024 † | 2688×2016 |
| 2.39:1 (36×15) | 2.39:1 | 6064×4040 † | 6048×2528 | 4528×1896 † | 3024×1264 |
| 65:24 (36×13) | 65:24 | 6064×4040 † | 6048×2232 | 4528×1672 † | 3024×1104 |

</details>

---

## 🎯 对焦

| | 功能 | 作用 | 相机中的位置 | 测试情况 |
| :---: | --- | --- | --- | --- |
| 🟡 | **[更好的主体侦测](features/subject-models.zh-CN.md)** | 7 个 NOR 槽位、16 个可选优化变体（人物、动物、鸟类、车辆、飞机） | AF 侦测对象选项（在应用中选择） | 仅模拟测试 |
| 🟡 | **[手动镜头辅助](features/noncpu-mf-assist.zh-CN.md)** | 无触点镜头对焦箭头与绿框，按光圈自适应 PDAF 合焦点容差 | 设定 → 非CPU镜头对焦辅助 | 仅模拟测试 |
| 🟡 | **[对焦点颜色](features/focus-box-color.zh-CN.md)** | 红色或白色静止对焦框（带黑边） | 自定义设定 `a10 对焦点显示`（该菜单下唯一的自定义项） | 仅模拟测试 |
| 🟡 | **[60 Hz 取景与 Z8 镜头 ID](features/focus-spoof.zh-CN.md)** | 两个开关，默认均关闭（已从 `a12` 迁至设定菜单） | 设定菜单，电池信息正上方（支持我的菜单） | 仅模拟测试 |
| 🟡 | **[单点 AF 对象侦测（新增）](features/spaf-subject-detection.zh-CN.md)** | 单点 AF 模式下启用对象侦测（`47-spaf-subject-detection`） | 自定义设定 `a 对焦`，位于 `a8` 下方 | 仅静态、Unicorn 与 `zf-qemu` |
| 🟡 | **[人脸优先 AF（新增）](features/face-priority.zh-CN.md)** | 人脸优先 AF；已注册 VIP 模式需可选 SD 模型权重（`50-face-priority`） | 自定义设定 `a 对焦`，位于 `a8` 下方 | 仅静态、Unicorn 与 `zf-qemu` |
| 🟡 | **[AI AF 调优（新增）](features/ai-af.zh-CN.md)** | 可调 AI AF 策略（`51-ai-af`） | 自定义设定 `a 对焦`，位于 `a3` 下方 | 仅静态、Unicorn 与 `zf-qemu` |

---

## 🎛 操控

| | 功能 | 作用 | 相机中的位置 | 测试情况 |
| :---: | --- | --- | --- | --- |
| 🟢 | **[快门保护](features/shutter-shield.zh-CN.md)** | 关机或更换镜头时关闭快门；单开关冷启动重开、S2 手动恢复与 Phase-3 唤醒回弹修复 | 设定菜单，电池信息正上方 | 已测试（v0.5.5）；v0.5.7/v0.5.8 修复为模拟测试 |
| 🟡 | **[QWERTY 键盘](features/qwerty-keyboard.zh-CN.md)** | 用于文字输入（文件名和 IP 地址除外） | 自动生效 | 仅模拟测试 |
| 🟡 | **[删除按钮](features/delete-button.zh-CN.md)** | 独立删除按钮功能；二级选择器、回放与录制视频修复 | 自定义设定 `f2` 与 `g2` | 仅模拟测试 |
| 🟡 | **[云端优化校准](features/cloud-slots.zh-CN.md)** | 管理云端槽位 1–9，含跨模式保护、黑白拨杆校验与空标题防卡死修复 | 管理优化校准 | 仅模拟测试 |
| 🟡 | **[隐藏创意优化校准 1–20](features/hide-creative20.zh-CN.md)** | 缩短优化校准列表；隐藏标题并钳制载入设定 | 管理优化校准 | 仅模拟测试 |
| 🟡 | **[AUTO 模式更多控制](features/auto-unlock.zh-CN.md)** | AUTO 下优化校准按钮+拨盘、HLG `i` 菜单及 `d6` 修复 | 设定优化校准、`i` 菜单、`d6` | 仅模拟测试 |
| 🟡 | **[RAW 中保存胶片颗粒（新增）](features/clean-nef-grain.zh-CN.md)** | 控制是否在 RAW 中写入胶片颗粒（`45-clean-nef-grain`） | 照片拍摄 → 胶片颗粒选项 → 在 RAW 中保存颗粒 | 仅静态、Unicorn 与 `zf-qemu` |
| 🟡 | **[双页 `i` 菜单（新增）](features/imenu-page2.zh-CN.md)** | 24 槽位双页照片/视频 `i` 菜单（`49-imenu-page2`） | 自定义设定 `f1` / `g1` 自定义 `i` 菜单（第 1/2 页与第 2/2 页） | 仅静态、Unicorn 与 `zf-qemu` |

---

## 🔋 显示、声音与区域

<p align="center"><img src="images/menu-languages.png" width="560" alt="所有相机均可使用全部 29 种菜单语言。"><br><sub>所有相机均可使用全部 29 种菜单语言。</sub></p>

| | 功能 | 作用 | 相机中的位置 | 测试情况 |
| :---: | --- | --- | --- | --- |
| 🟡 | **[电量百分比](features/battery.zh-CN.md)** | 数字电量显示，闪光图标闪烁防抖与重叠隐藏 | 设定 → 电池信息 | 仅模拟测试 |
| 🟡 | **[焦距显示](features/focal-length.zh-CN.md)** | 取景与视频待机显示，`>=1000 mm` 整数安全显示 | 设定 → 焦距显示 | 仅模拟测试 |
| 🟢 | **[快门声](features/shutter-sound.zh-CN.md)** | CH/H+ 干净重触发、C15 非阻塞、超时保留，支持可选 `SHUTTER.WAV` | 设定 → 照相机声音 | 部分测试；修复与自定义声音为模拟测试 |
| 🟡 | **[29 种语言](features/localization.zh-CN.md)** | 解锁全部 13 个销售地区的 29 种菜单语言 | 设定 → 语言 | 仅模拟测试 |
| 🟡 | **[Wi-Fi 区域（可选）](features/wifi-region.zh-CN.md)** | 选择相机使用的 Wi-Fi 信道列表（`44-wifi-region`，默认关闭） | 仅在应用中 | 仅模拟测试 |

---

## 📦 存储卡模块

这些模块不包含在固件中。请将 `.wlm` 文件复制到卡上的 `FENESTRA` 文件夹，然后在**设定菜单 → Fenestra** 中启用。

| | 模块 | 作用 | 测试情况 |
| :---: | --- | --- | --- |
| 📦 | **[机顶屏显示](features/topscreen.zh-CN.md)** | 在机顶小屏显示电量、连拍速度或剩余张数 | 电量模式已在机主的 Zf 上测试 |
| 📦 | **[过热 80 °C](features/overheat.zh-CN.md)** | 将多个温度上限设为 80 °C，其中三个会降低 | 仅在电脑上测试 |

---

## 按菜单查找

**`zf-mods v0.5.8（测试版）`** 的精确菜单分布（**我的菜单**全部四个分类——照片、视频、自定义设定、设定——均可正常添加新增功能）：

| 尼康菜单大类 | 新增 / 解锁项目一览 |
| --- | --- |
| **照片拍摄菜单** | **H+连拍速度**（`18`：14–17 fps、14 位无损 RAW、排除焦距变化拍摄）<br>**C15/C30 RAW**（`17`：RAW/RAW+JPEG 连拍、六组速度）<br>**日期打印**（`48`：仅限 JPEG 的 7 段胶片日期打印）<br>**胶片颗粒选项 → 在 RAW 中保存颗粒**（`45`）<br>**选择图像区域 → 8 种区域 + 自动 DX + 保留完整 RAW**（`16`）<br>**像素位移合成**（`19`）<br>**间隔拍摄 → 间隔时间**（`27`：0.1–0.4、0.6–0.9 秒）<br>**管理优化校准**（`35`/`39`：云端 1–9 与隐藏创意优化校准 1–20）<br>**设定优化校准**（`37`：AUTO 下已解锁） |
| **视频拍摄菜单** | **视频文件类型 / 画面尺寸**（`10..13, 34`：N-RAW、ProRes RAW、ProRes 422、5.4K、4800×3200、3:2 片门全开）<br>**视频品质**（`14`：H.265 100%–20% 比特率与 ProRes 档位）<br>**色调模式**（`15`：S-Log3 与 Log3G10）<br>**高 ISO 降噪**（`23`：独立 Log 高 ISO 降噪）<br>**变形镜头画面展宽**（`21`：1.25x–2.00x，排除 HDMI）<br>**视频旋转**（`46`：6 模式 MOV 旋转）<br>**图像区域 → 自动 DX 裁切**（`16`）<br>**管理优化校准**（`35`/`39`：云端 1–9 与隐藏创意优化校准 1–20） |
| **自定义设定菜单** | **`a 对焦`，位于 `a3 锁定跟踪对焦` 正下方：** **`AI AF 调优`**（`51`）<br>**`a 对焦`，位于 `a8 限制 AF 区域模式选择` 正下方：** **`单点 AF 对象侦测`**（`47`）、**`人脸优先 AF`**（`50`）<br>**`a10 对焦点显示`：** **仅** **`对焦点颜色`**（`40`）<br>**`d3 预拍选项`：** 支持 C15/C30 RAW（`17`）<br>**`d6 快门类型`：** AUTO 下已解锁（`37`）<br>**`d8 限制可选择的图像区域`：** 8 行裁切区域复选框（`16`）<br>**`f1` / `g1` 自定义 `i` 菜单：** **第 1/2 页与第 2/2 页**（`49`，24 槽位双页照片/视频 `i` 菜单）<br>**`f2` / `g2` 自定义控制：** 独立**删除按钮**（`36`）与调用拍摄功能（`f2`）<br>**`g13 视图辅助`：** 支持 S-Log3 与 Log3G10（`15`） |
| **设定菜单** | **Fenestra**（`32`：顶部 SD 卡 `.wlm` 加载器）<br>**语言**（`01`：解锁全部 13 个销售地区的 29 种语言）<br>**照相机声音 → 快门音来源**（`26`：默认 / 从存储卡）<br>**`电池信息` 正上方 6 个连续自定义开关**（仅显示已安装功能组）：<br>1. **焦距显示**（`29`）<br>2. **非CPU镜头对焦辅助**（`38`）<br>3. **Z8 镜头机身 ID**（`41`）<br>4. **照片即时取景 60 Hz**（`41`）<br>5. **关机时关闭快门**（`42`）<br>6. **更换镜头时关闭快门**（`42`）<br>**电池信息 → 电池电量(%)**（`22`） |
| **我的菜单** | 全部四个分类（**照片拍摄**、**视频拍摄**、**自定义设定**、**设定**）均可正常加入新增功能 |
| **全局自动生效** | QWERTY 屏幕键盘（`43`，文件名与 IP 地址除外） · 7 槽位 AF 模型（`33`，在应用中选择） · 可选 Wi-Fi 区域（`44`，在应用中选择） · 45 个重设键 + 菜单各自重设（`31`） |

---

## 菜单截图

模拟器截图来自较早版本（v0.5.6/v0.5.7），尚未包含 `v0.5.8（测试版）` 新增的 7 项功能行；设定菜单的 6 个开关位于**电池信息**正上方。

<table>
  <tr>
    <td width="50%"><img src="images/menu-video.png" alt="视频拍摄菜单"><br><sub>视频拍摄菜单</sub></td>
    <td width="50%"><img src="images/menu-file-types.png" alt="视频文件类型"><br><sub>视频文件类型</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-new-sizes.png" alt="新增 H.265 尺寸"><br><sub>新增 H.265 尺寸</sub></td>
    <td width="50%"><img src="images/menu-nraw-sizes.png" alt="N-RAW 尺寸"><br><sub>N-RAW 尺寸</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-nraw-quality.png" alt="N-RAW 品质"><br><sub>N-RAW 品质</sub></td>
    <td width="50%"><img src="images/menu-tone-mode.png" alt="色调模式"><br><sub>色调模式</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-h265-bitrate.png" alt="H.265 码率"><br><sub>H.265 码率</sub></td>
    <td width="50%"><img src="images/menu-desqueeze.png" alt="变形镜头画面展宽"><br><sub>变形镜头画面展宽</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-crops.png" alt="图像区域"><br><sub>图像区域</sub></td>
    <td width="50%"><img src="images/menu-crops-2.png" alt="更多图像区域"><br><sub>更多图像区域</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-image-area.png" alt="图像区域页面"><br><sub>图像区域页面</sub></td>
    <td width="50%"><img src="images/menu-shutter-shield.png" alt="快门保护"><br><sub>快门保护</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="images/menu-setup-display.png" alt="焦距与电量"><br><sub>焦距与电量</sub></td>
    <td width="50%"><img src="images/menu-languages.png" alt="语言"><br><sub>语言</sub></td>
  </tr>
</table>
