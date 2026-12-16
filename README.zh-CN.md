<p align="right"><a href="README.md">English</a> | <b>简体中文</b></p>

<div align="center">

# zf-mods

**为尼康 Zf 在固件层面解锁专业视频与静态摄影功能。**

6K N-RAW · 3:2 片门全开 · ProRes 422 与 ProRes RAW · H.265 码率档位 · S-Log3 与 Log3G10 · 变形镜头反挤压 · RAW 预拍摄 · 机内像素位移合并

![实验性版本](https://img.shields.io/badge/status-experimental-orange)
![真机未验证](https://img.shields.io/badge/hardware-unverified-red)
![固件 Zf C 3.01](https://img.shields.io/badge/firmware-Zf%20C%203.01-informational)
![许可 CC BY-NC-SA 4.0](https://img.shields.io/badge/license-CC%20BY--NC--SA%204.0-blue)

[当前状态](#当前状态) · [功能一览](#功能一览) · [工作原理](#工作原理) · [已知限制](#已知限制) · [界面截图](#界面截图) · [准备工作](#准备工作) · [构建固件](#构建固件) · [安全与责任](#安全与责任) · [致谢与许可](#致谢与许可)

<img src="docs/images/v020-paired.png" width="640" alt="视频拍摄菜单，显示 N-RAW、4.0K 30p、视频品质 FINE 与变形反挤压 1.33x">

<sub>在模拟器中运行的尼康 Zf 视频拍摄菜单（<code>03.01.01</code>）。N-RAW、四档视频品质与变形镜头反挤压均直接集成在尼康原生菜单中。</sub>

</div>

---

> [!CAUTION]
> **v0.3.1 尚未在真实尼康 Zf 机身上进行固件识别、刷写或实拍验证。**
> 两个构建目标（`03.01.01` 与 `03.01.00`）均已通过离线包校验与静态/宿主机验证；此前 v0.2.0 谱系的镜像在 `zf-qemu` 模拟器中启动过，但 v0.3.1 本身尚未经 QEMU 启动或真机测试。固件刷写失败或启动早期崩溃可能导致相机无法自行恢复而需联系尼康售后，实验性录制模式也可能导致数据丢失。在将任何文件拷入存储卡之前，请先阅读[已知限制](docs/known-limits.zh-CN.md)。

## 当前状态

- 全部 22 组集成功能可直接基于尼康官方 Zf C 3.01 更新文件（`Z_f_0301.bin`）离线合成为单个固件更新包（`03.01.01` 或 `03.01.00`）。
- 全新 v0.3.1 源码重建已通过原厂记录回放、静态与宿主机 A64/Unicorn 验证（`33/33` 因果回归、`47/47` 发布校验），以及两个版本目标的逐字节包校验。本文档中的 QEMU 菜单截图与硬件结果均属于所注明的较旧构建，除非另有说明。
- **v0.3.1 尚未在任何实体尼康 Zf 上安装或实拍。**更新菜单识别、刷机过程、真实传感器读出、存储卡持续写入、机内回放、EVF 显示、快门扬声器发声及真机退回原厂固件均尚未实测。

## v0.3.1 新增与修复

- **裁切时保留完整 RAW 图像（重构，默认开启）。** 仅照片可用的图像区域开关（`0 = 开`、`1 = 关`，默认开启）在启用 RAW（RAW 或 RAW+JPEG/HEIF）时于单帧快照处将 `[M+0x26C]` 置为 FX（`0`），使整条静态拍摄链路（DMA、ISP、RAW 编码、伴随 JPEG/HEIF、预览与标准尼康标签）走纯原厂 FX `6064×4040` 路径，并通过按帧 M 键表无竞态地向 XMP 追加 Policy B `crs:` 软裁切与精确像素 `zfraw:CropRect`；实时取景、构图黑边、AF/AE 与 HUD 保持裁切；仅拍 JPEG/HEIF 时仍走原厂裁切且不写 `crs:` XMP。
- **像素位移快门音循环与关机死机隔离修复。** 移除重入式快门音停止钩子与队列损坏钩子，在 `f26` 中新增请求归属锁存确保“默认”音源与像素位移全程透传原厂音频路径，在像素位移激活期间自动屏蔽 `f17a` 全部 HSFC 钩子，并修复 `f19` 防休眠释放。
- **Log 回放视图辅助修复。** 修复全部三个回放映射器（`0x40D8BD98`/`A99C`/`C290`）、补全视图辅助矩阵槽位 `2..3` 并挂钩读取器汇合点，使全部 Log 格式回放正确启用视图辅助。
- **OK 键开关、外层菜单图标与 C25/C30 图标缓存修复。** 修复自定义开关对实体 OK 键（`0x2D7`）的响应，恢复 H+ 与 C15/C30 外层菜单图标，修复 C25/C30 图标缓存写回，恢复旧版 Recall 释放行 `3..5`，并恢复非全画幅裁切时的原厂 `CropHiSpeed` 代码。

## 这是什么

尼康 Zf 采用 EXPEED 7 处理器，并与更高定位的尼康机型共享大量固件架构。原厂 Zf C 3.01 缺失的许多视频与静态摄影功能——如 6K N-RAW、3:2 片门全开、ProRes 422 多档位、ProRes RAW、H.265 码率档位、S-Log3 与 Log3G10、RAW 预拍摄、更高帧率 H+ 连拍、额外画幅裁切以及机内像素位移合并——都可以直接整合进相机主固件。

由于改动直接位于主固件中，新增选项会出现在尼康原生菜单里，支持“我的菜单”（适用项），并在正常关机时通过尼康自带设置存储保存。集成功能无需在存储卡上放置插件模块。开发与验证依托静态分析、宿主机 A64 执行套件以及运行 Zf C 3.01 固件的 `zf-qemu` 模拟器。

## 功能一览

本次发布为单一集成构建，包含全部 22 组功能。所有控制项均位于尼康原生照片、视频与设定菜单内。

### 视频功能

| | 功能 | 提供的能力 | 当前验证状态 |
| :---: | --- | --- | --- |
| 🟢 | **[N-RAW 12-bit](docs/features/nraw.zh-CN.md)** | `.NEV` 格式下 20 种尺寸与帧率组合，含 FX 6K（16:9 与 3:2）、FX 4K（16:9 与 3:2）及 DX 4K（16:9 最高 60p，3:2 最高 30p）。四档品质：High★（3.0 bpp，6K 3:2 上限 2.5 bpp）、Fine★（2.0）、Normal（1.5）与 Basic（1.0） | 菜单项、四档品质及码率/编码器表已通过较旧构建的 QEMU 菜单与宿主机套件验证；v0.3.0 原厂回放/宿主机验证通过；尚未真机录制 |
| 🟢 | **[3:2 片门全开与 DX 构图](docs/features/opengate-dx.zh-CN.md)** | 在 N-RAW、ProRes RAW、ProRes 422 与 H.265 8/10-bit 中提供 30p/25p/24p 3:2 全高画幅（FX 6K/4K 与 DX 3:2；YUV 编码下为 `3840×2560`，需关闭电子减震） | 菜单选择、DX 冷启动恢复与回放分类器已通过较旧构建的 QEMU 与宿主机套件验证；真实读出与回放未测 |
| 🟢 | **[H.265 码率档位](docs/features/h265-quality.zh-CN.md)** | 为 8-bit 与 10-bit H.265 提供五档码率：原厂的 100%、80%、60%、40% 与 20%，并按比例更新剩余可录时长估算 | `Video bitrate (H.265)` 菜单项、缩放运算与持久化钩子已通过较旧构建的 QEMU 与宿主机套件验证；实际成片码率未测 |
| 🟡 | **[ProRes 422 档位](docs/features/prores.zh-CN.md)** | 提供 ProRes 422 HQ、ProRes 422、ProRes 422 LT 与 ProRes 422 Proxy 四档，以及 30/25/24p `3840×2560` 3:2 片门全开（需关闭电子减震） | 菜单、缩放、封装头与停录排空逻辑已通过宿主机套件验证；模拟器无法输出 ProRes 实录文件 |
| 🟡 | **[ProRes RAW](docs/features/prores-raw.zh-CN.md)** | ProRes RAW HQ 与 Standard，覆盖 12 种画幅/帧率组合：FX/DX 16:9 与 FX/DX 3:2 片门全开（30p/25p/24p） | 全部 12 项已在较旧构建的 QEMU 完成切换遍历；传感器配对表与停录排空已通过宿主机套件验证；尚未真机录制 |
| 🟢 | **[Log 曲线、色彩空间与高感降噪](docs/features/log.zh-CN.md)** | 在尼康原生“色调模式”页内按格式独立选择 N-Log、S-Log3（S-Gamut3.Cine）或 Log3G10（REDWideGamutRGB），含视图辅助钩子，并为 H.265 10-bit / ProRes 422 的 Log 模式解锁原厂高 ISO 降噪 | 色调页、图标角标、元数据钩子与降噪解锁已通过宿主机验证；色彩准确度、视图辅助效果与剪辑软件兼容性未测 |
| 🟢 | **[变形镜头反挤压](docs/features/anamorphic.zh-CN.md)** | LCD 与 EVF 实时取景纵向反挤压（1.25×、1.30×、1.33×、1.50×、1.60×、1.80×、2.00×，支持片门全开），并向 MOV/ProRes/H.265 写入显示宽高比元数据 | 视频菜单并排显示、倍率列表及画面/元数据运算已在较旧构建的 QEMU 与宿主机套件中验证；AF 框、触控、HDMI 与回放未做重映射 |

### 静态摄影功能

| | 功能 | 提供的能力 | 当前验证状态 |
| :---: | --- | --- | --- |
| 🟢 | **[影像区域与自动 DX 裁切](docs/features/crop.zh-CN.md)** | 新增四种照片画幅：APS-H（3:2）、4:3（32×24，仅照片）、2.39:1（36×15）与 65:24（36×13）；照片/视频菜单提供“自动 DX 裁切”；照片菜单另提供**裁切时保留完整 RAW 图像**开关（默认开：拍 RAW 时保留纯原厂 FX RAW 与伴随 JPEG + 无竞态 XMP `crs:`/`zfraw:` 裁切元数据；实时取景/AF/构图与仅拍 JPEG 保持裁切） | 8 画幅选择、ISP/LV/EVF/回放表、槽位 5 AF、图标、自动 DX OK 键开关及 626 项完整 RAW 快照/XMP Unicorn 检查已通过宿主机验证；尚未真机实拍 |
| 🟢 | **[C15/C30 速率与 RAW 预拍摄](docs/features/burst.zh-CN.md)** | 六组可选速率组合（`15/30`、`15/25`、`15/20`、`20/30`、`20/25`、`25/30` fps，联动拍摄功能呼出）；SDR C15/C30 随 f16 开放裁切并采用 Policy B NEF 元数据；支持 RAW、RAW+JPEG 与 JPEG（已保存的无损压缩如实回退为 HE★）；预拍仅使用原厂 d3 时长 | 速率组合、品质角标、C25 图标、MakerNote TIFF+8、归属/解码队列、Policy B NEF/XMP 与裁切钩子已在较旧构建的 QEMU 与 v0.3.0 宿主机/静态套件中验证；未实拍 |
| 🟢 | **[H+ 连拍帧率](docs/features/hplus-fps.zh-CN.md)** | 可选`标准（14 位）`或 14、15、16、17 fps 目标（临时以 12 位拍摄）；只有临时 12 位路径能达到 14–17 fps（14 位下限约 85.6 ms + Tv，约 10.8–11.6 fps）。无标签旧设置按标准回退，调用拍摄功能中的自定义 H+ 被阻止，脏的已保存 `RawAdBits=0` 会归一化为 14 位有效位深 | v0.3.0 静态验证与主机/Unicorn 检查通过；较旧 QEMU 的调度时序（17 fps 为 58 ms）仅为请求级证据；真机实际帧率未测 |
| 🟢 | **[像素位移合并](docs/features/pixelshift.zh-CN.md)** | 在机内将符合条件的像素位移拍摄组合并输出为 exFAT 卡上的 `.NEFX` 文件，合成期间保持不休眠，拍摄期间 `f17a`/`f18`/`f26` 退让给原厂，支持零位移晶格并保持原厂快门音透传 | 较旧 QEMU 已跑通 16 张样片 exFAT 合并与 FAT32 快速失败；v0.3.1 合成工作线程、晶格策略、96 组音频调度与 HSFC 隔离已通过静态/宿主机检查；尚未真机合并 |
| 🟡 | **[亚秒级间隔拍摄](docs/features/interval.zh-CN.md)** | 在尼康原生间隔拍摄编辑器中直接设置 0.1 s 至 0.9 s（步进 0.1 s）的拍摄间隔 | 仅完成静态写入校验与 100–900 ms 穷举算术验证；无模拟器或真机计时实测 |

### 显示、声音与系统

| | 功能 | 提供的能力 | 当前验证状态 |
| :---: | --- | --- | --- |
| 🟢 | **[电量百分比显示](docs/features/battery.zh-CN.md)** | 在 LCD、EVF 与 HDMI 上以纯数字显示剩余电量（≤ 20% 变红），可在设定菜单 → 电池信息中开关 | 较旧构建的 QEMU 菜单开关与宿主机套件已验证；含 100% 边界避让修复与 HUD 逻辑；真机像素显示未测 |
| 🟡 | **[实时焦距显示](docs/features/focal-length.zh-CN.md)** | 在照片实时取景中显示 CPU/Z 镜头实时焦距（以及已登记非 CPU 镜头的原厂焦距），在设定菜单中开关 | 仅通过静态与链接钩子检查；真实变焦/定焦/手动镜头未测 |
| 🟡 | **[自定义快门音](docs/features/shutter-sound.zh-CN.md)** | 在设定菜单 → 相机声音 → 快门音来源中切换加载存储卡根目录的 48 kHz 16-bit 立体声 `SHUTTER.WAV`；像素位移拍摄保持使用原厂声音路径 | 静态与宿主机音频调度验证（含像素位移隔离）通过；真机扬声器发声未测 |
| 🟢 | **[全语言解锁与本地化](docs/features/localization.zh-CN.md)** | 在设定菜单 → 语言中解锁全部 29 种界面语言；新增项提供英文、简体中文与繁体中文标签，其余语言安全回退至经字库校验的英文 | 语言列表已在模拟器渲染；29 套字库的字形覆盖已静态核验 |

### 独立存储卡模块（未包含在集成固件中）

以下模块作为独立的 Fenestra 模块源码保存在 `modules/` 中，**未合入**主固件更新包：

| | 模块 | 作用 | 状态 |
| :---: | --- | --- | --- |
| 📦 | **[机顶小屏显示](docs/features/topscreen.zh-CN.md)** | 在 Zf 机顶小屏显示电量百分比、连拍计数或剩余张数 | 独立 `zf-topscreen` Fenestra 存储卡模块源码 |
| 📦 | **[对焦刷新率锁定](docs/features/focus-spoof.zh-CN.md)** | 使照片实时取景在空闲时保持 60 Hz 刷新 | 独立 `zf-focus-spoof` Fenestra 存储卡模块源码 |
| 📦 | **[温控阈值调整](docs/features/overheat.zh-CN.md)** | 将统一温控告警阈值调整至 80 °C | 独立 `zf-overheat` Fenestra 存储卡模块源码 |

🟢 已通过较旧构建的模拟器菜单和/或宿主机 A64 套件验证 · 🟡 仅静态或部分模拟验证 · 📦 独立 Fenestra 存储卡模块，未合并。除非另有说明，QEMU 证据来自较早的 v0.2.0 谱系；v0.3.0 已通过静态、宿主机、Unicorn 与包校验。

点击上方任意功能可查看具体用法、实现思路、已测范围与未知事项。

**未包含在本次集成构建中：**

- **不含 R3D NE**。N-RAW 仍使用标准 `.NEV` 文件。
- **不含 Z8 对焦主体模型（火车）**（飞机主体已包含在原厂 Zf C 3.01 中）。
- **历史独立模块**（`zf-battery`、`zf-burst`、`zf-crop`、`zf-nraw`、`zf-prores`、`zf-prores-raw`、`zf-log`、`zf-anamorphic`）已被集成固件取代，请勿与本固件同时加载同类存储卡模块。

## 工作原理

完整说明见[工作原理](docs/how-it-works.zh-CN.md)。简要概括：

- **原生集成于尼康菜单。**集成功能无需存储卡激活开关；安装后直接显示在照片、视频与设定菜单中，并在正常关机时随其他相机设置一并保存。
- **单一构建，两个版本目标。**尼康升级程序只接受与当前版本不同的固件。`merge.py` 默认生成 `03.01.01`，供原厂 `03.01.00` 相机使用；若相机已运行 `03.01.01`，可用 `--version 03.01.00` 交替刷入，或安装尼康官方 `03.01.00` 更新包退回原厂。
- **内置 Fenestra 运行时。**集成构建包含 Fenestra `link81` 平台（设定菜单 → `Fenestra` / `WonderLantern`），仍可从存储卡加载机顶屏等兼容独立模块。
- **离线、纯原厂输入构建。**`merge.py` 只需你自备的未修改尼康 `Z_f_0301.bin` 和本仓库内的相对差异库，不需要额外密钥文件、解密固件或第三方 Python 依赖。

## 已知限制

完整清单见[已知限制](docs/known-limits.zh-CN.md)。主要事项：

- **真机尚未验证。**v0.3.0 的菜单识别、刷机、实录、回放、EVF 对齐与退回原厂均未在实体 Zf 上确认。
- **电子减震会停用 YUV 片门全开。**H.265 与 ProRes 422 下的 `3840×2560` 3:2 片门全开要求关闭电子减震；若开启电子减震，菜单仍可能显示选中状态但片门全开不会生效。
- **变形反挤压仅作用于取景画面。**LCD 与 EVF 画面会纵向缩放，但 AF 框、触控对焦、HDMI 输出和机内回放均未重映射。开启时 H.265 会同时写入 `tkhd` 显示宽度与 VUI SAR 标签，请在剪辑软件中确认解析结果。
- **C15/C30 连拍不支持真正的无损压缩 RAW。**尼康高速连拍通道不包含无损压缩管线；若已选无损压缩，C15/C30 会自动改拍高效率★而不改写你原本保存的无损压缩偏好。连拍 NEF 使用 Policy B 完整 FX 标准标签加 XMP `crs:`/`zfraw:` 所选裁切元数据；重叠的解码请求会用 `-15` 拒绝已跟踪的 RAW 帧。
- **H+ 14 位下限。**只有临时 12 位路径才能以 14–17 fps 为目标；全画幅 14 位读出加管线时间约为 85.6 ms + Tv（约 10.8–11.6 fps）。`Standard (14-bit)` 是请求位深；旧式无标签 H+ 设置按标准处理，调用拍摄功能中的自定义 H+ 被阻止，脏的已保存 12 位值会归一化为 14 位有效位深。
- **影像区域与完整 RAW。**跨模式回放/EXIF/PTP 仍按实时相机模式而非文件拍摄模式判定；自定义裁切使用 CropHiSpeed 代码 `11` 并保留实际窗口几何。仅照片的“裁切时保留完整 RAW 图像”开关写入完整 FX 标准标签，并将所选裁切存入 XMP `crs:`/`zfraw:`；外部编辑器（ACR/NX Studio/LibRaw/darktable）、机内回放、DX 镜头暗角和缓存/写入时间影响尚未验证，在拍摄与保存之间切换图像区域是未测试边界。SDR C15/C30 裁切支持需要 f16 表，HSFC readout-8 对非 FX 画幅的尺寸为推导值。
- **像素位移机内合并必须使用 exFAT 存储卡，且仍需真机确认。**输出采用长文件名 `.NEFX`；FAT32 卡会在探测阶段立即报错退出，不会改动原始 NEF。快门音停止/重设定时器修复仅通过静态检查，因此真机上的电子快门音停止与关机卡死行为仍未验证。
- **设置导出范围。**“重设所有设定”会将新增自定义设置一并重置回默认值，但尼康的“保存/载入菜单设定（NCSET）”不会导出或导入这些新增项。

## 界面截图

以下截图是运行在 `zf-qemu` 模拟器中的较早 `03.01.01`（v0.2.0）构建的历史截图，用于展示集成菜单，并非 v0.3.0 的新验证证据。

<table>
  <tr>
    <td width="50%"><img src="docs/images/v020-video-file-types.png" alt="视频文件类型菜单，列出 ProRes RAW、ProRes 422、H.265 10-bit N-Log、H.265 8-bit 与 H.264 8-bit"><br><sub><b>视频文件类型</b>：六种原生格式，包含 N-RAW（NEV）、ProRes RAW 与 ProRes 422</sub></td>
    <td width="50%"><img src="docs/images/v020-nraw-frame-sizes.png" alt="N-RAW 12-bit (NEV) 画面尺寸/帧频页，显示 FX/DX 4K 以及 FX 3:2 顶部"><br><sub><b>N-RAW 画面尺寸</b>：FX/DX 16:9 与 3:2 片门全开选项并列</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/v020-savedgrade.png" alt="N-RAW 视频品质菜单，显示 High★、选中的 Fine★、Normal 与 Basic"><br><sub><b>N-RAW 品质档位</b>：High★、Fine★、Normal 与 Basic</sub></td>
    <td><img src="docs/images/v020-desqueeze-ratios.png" alt="变形镜头反挤压菜单，列出 Off 至 1.80x 与 2.00x"><br><sub><b>变形镜头反挤压</b>：Off 加 1.25× 至 2.00× 共七档倍率</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/v020-h265-bitrate.png" alt="视频拍摄菜单，选中 H.265 10-bit N-Log 且 Video bitrate (H.265) 为 100%"><br><sub><b>H.265 码率</b>：切换至 H.265 时品质项自动变为 Video bitrate (H.265)</sub></td>
    <td><img src="docs/images/v020-languages.png" alt="语言菜单，显示乌克兰语、阿拉伯语、简体中文、繁体中文、印地语、日语与韩语"><br><sub><b>全部 29 种语言</b>：已在设定菜单 → 语言中全部解锁</sub></td>
  </tr>
</table>

## 准备工作

- **一台运行 C 3.01 固件的尼康 Zf。**
- **尼康官方 C 3.01 固件更新文件** `Z_f_0301.bin`，保持原样未修改（107,820,261 字节）。
- **Python 3.9 或更高版本。**`merge.py` 仅使用 Python 标准库。
- **exFAT 格式存储卡**（如计划使用机内像素位移合并，长文件名 `.NEFX` 需要 exFAT）。

## 构建固件

本项目以纯源码离线合并工具的形式发布。脚本在本地读取你自己准备的未修改尼康 `Z_f_0301.bin`，应用经校验的相对差异数据，核验结果后输出到全新目录。本仓库不包含任何尼康固件或密钥材料。

将原厂 `Z_f_0301.bin` 放在 [merge.py](merge.py) 同级目录，运行：

```sh
python3 merge.py Z_f_0301.bin
```

该命令会生成 `build/03.01.01/Z_f_0301.bin` 与 `build/03.01.01/receipt.json`，不会修改你的原厂文件，也绝不会自动向存储卡或相机写入任何数据。

关于版本目标选择（`03.01.01` 与 `03.01.00`）、`merge.py` 的校验与拒绝条件、对照 [RELEASE-HASHES.txt](RELEASE-HASHES.txt) 核对哈希、退回原厂固件以及常见报错排查，请参阅[构建指南](docs/building.zh-CN.md)。

## 安全与责任

安装修改后的固件可能导致相机永久失效。本项目不提供任何形式的担保，修改相机固件很可能会使尼康官方保修失效。若你决定安装构建结果，一切风险均由你自己承担。

合并脚本采取的风险控制措施：

- **严格核验输入。**`merge.py` 在执行任何修改前会先校验原厂 Zf C 3.01 更新包的精确字节长度与 SHA-256，拒绝其他机型、其他版本或已被改动的文件。
- **锁定差异库完整性。**`merge.py` 固定校验 `library.json` 与全部 22 个功能文件的 SHA-256，拒绝区间重叠，并拒绝覆盖已存在的输出目录。
- **精确输出与磁盘回读校验。**仅改动主程序组件（EG）及其目录元数据与校验值，原厂更新包中的其余四个组件逐字节保持不变。写入磁盘后，`merge.py` 会重新读取输出文件并核对最终 SHA-256。
- **不等版本退回机制。**平台检查接受任意与当前已装版本不同的更新包，因此从 `03.01.01` 通过常规更新菜单装回官方 `03.01.00` 在机制上是可行的——但尚未在运行 v0.3.0 的真机上实测。

以上措施都无法消除最核心的风险：如果修改固件在进入尼康设定菜单之前启动失败，**<ins>目前没有已知的办法能让用户在没有尼康售后的情况下自行救砖</ins>**。

## 相关项目

- [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra)：在受支持的尼康相机上从存储卡加载独立模块的运行时与 SDK（Zf `link81` 平台）。
- [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu)：用于先前菜单验证与参考的实验性尼康 Zf 全系统模拟器。
- [RdWing/z63patch](https://github.com/RdWing/z63patch)：尼康 Z6III C 2.01 固件补丁项目，其 EXPEED 视频、RAW、Log 研究及文档风格直接启发了本项目。
- [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch)：上游 EXPEED 固件补丁与 Log 曲线研究。

## 致谢与许可

- 由 QHXWL 独立构建，研究思路与功能设计参考了 [RdWing/z63patch](https://github.com/RdWing/z63patch)、[WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra)、[WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) 与 [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch)。具体上游版本、适用范围与许可条款见 [NOTICE.md](NOTICE.md)。
- Copyright (C) 2026 QHXWL。采用 [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](LICENSE)（`CC BY-NC-SA 4.0`）许可，并附带[商业摄影例外许可](EXCEPTIONS.md)。上游致谢与第三方材料说明详见 [NOTICE.md](NOTICE.md)。
- 开发者参考与校验套件用法见 [tools/firmware/library/README.md](tools/firmware/library/README.md)，版本历史见 [CHANGELOG.md](CHANGELOG.md)。
- 本项目与尼康公司及 Fenestra / WonderLantern 作者无任何关联，亦未获得其授权或认可。Nikon、Zf、N-RAW 与 N-Log 为尼康公司商标；ProRes 为 Apple Inc. 商标；S-Log3 与 S-Gamut3.Cine 为 Sony Group Corporation 商标；Log3G10 与 REDWideGamutRGB 为 RED Digital Cinema 商标。
- 本仓库不包含尼康固件、解密或修改后的固件镜像及任何密钥材料。修改相机固件可能使保修失效、损坏数据或导致相机故障。本软件**按“原样”提供，不附带任何形式的担保**。
