<p align="right"><a href="README.md">English</a> | <b>简体中文</b></p>

<div align="center">

# zf-mods

**为尼康 Zf 在固件层面内置专业视频与静态摄影功能。**

6K N-RAW · 3:2 片门全开 · ProRes 422 · ProRes RAW · H.265 码率档位 · S-Log3 与 Log3G10 · 变形镜头反挤压 · 自定义影像区域 · C15/C30 RAW 连拍 · 像素位移合并 · 优化的主体识别（Z8 权重）

![实验性版本](https://img.shields.io/badge/status-experimental-orange)
![仅作者相机实测](https://img.shields.io/badge/hardware-author's%20camera%20only-yellow)
![固件 Zf C 3.01](https://img.shields.io/badge/firmware-Zf%20C%203.01-informational)
![许可 CC BY-NC-SA 4.0](https://img.shields.io/badge/license-CC%20BY--NC--SA%204.0-blue)

[当前状态](#当前状态) · [功能一览](#功能一览) · [工作原理](#工作原理) · [已知限制](#已知限制) · [界面截图](#界面截图) · [准备工作](#准备工作) · [构建固件](#构建固件) · [安全与责任](#安全与责任) · [致谢与许可](#致谢与许可)

<img src="docs/images/v020-paired.png" width="640" alt="视频拍摄菜单，显示 N-RAW、4.0K 30p、视频品质 FINE 与变形反挤压 1.33x">

<sub>模拟器中的尼康 Zf 视频拍摄菜单，来自 v0.2.0 构建。N-RAW、四档视频品质与变形镜头反挤压都位于尼康原生菜单内。</sub>

</div>

---

> [!CAUTION]
> **这是实验性固件，目前只有作者自己的 Zf 运行过它。**
> 更新失败或启动早期崩溃，可能使相机无法自行恢复，需要联系尼康售后。实验性录制模式也可能丢失数据。把任何文件放到存储卡之前，请先阅读[已知限制](docs/known-limits.zh-CN.md)和[安全与责任](#安全与责任)。

## 当前状态

- v0.4.5 是一个包含下表全部功能的单一构建，提供两个更新目标：`03.01.00` 与 `03.01.02`。
- 作者在自己的真实 Zf 上安装并使用这些构建。下表每项功能都会写明哪些已在这台相机上确认，哪些尚未确认。
- 其余内容都在模拟中检查：包括 Zf 的全系统模拟器，以及对固件代码的自动检查。全新构建的两个目标都通过了 34 项固件回归检查和 40 项发布校验，且 `merge.py` 能从尼康文件逐字节重建两个包。
- 没有其他相机运行过这套固件。如果更新后无法启动，目前没有已知的办法在不联系尼康售后的情况下恢复相机。

## 项目简介

Zf 与尼康的高端机型共用处理器（EXPEED 7）和大量固件。那些机型的不少功能在 Zf 上缺失。本项目把它们加到 Zf 上，并加入一些尼康任何机型都没有的功能。

改动写在相机自己的固件里。新选项出现在尼康的菜单中，在尼康允许的地方可加入“我的菜单”，并像其他设置一样保存。只需一条命令 `python3 merge.py Z_f_0301.bin`，即可在你自己的电脑上把尼康官方 Zf C 3.01 下载文件变成更新文件，并逐字节核对发布内容。本仓库不含任何尼康固件。

当前版本 v0.4.5 是一个构建，涵盖视频格式、片门全开与 Log，静态摄影的新影像区域与 RAW 连拍，像素位移合并，调用拍摄功能，菜单与显示修正，以及 YCX81 优化的主体识别模型。另有三个独立的存储卡模块（机顶屏显示、对焦伪装、温度控制）可叠加使用。

## 功能一览

只有一个构建，包含下列全部功能。控制项位于尼康的照片拍摄、视频拍摄和设定菜单中。

🟢 已在相机上确认 · 🟡 已构建并在模拟中检查，相机测试待进行 · ⚠️ 已知限制

### 视频

| | 功能 | 你能得到什么 | 状态 |
| :---: | --- | --- | --- |
| 🟢 | **[N-RAW 12 位](docs/features/nraw.zh-CN.md)** | `.NEV` 格式的 N-RAW，6K 与 4K，FX 与 DX，16:9 与 3:2，分高、精细、标准、基础四档品质 | 已在相机上录出 N-RAW 片段，含 3:2 片门全开。四档品质仅在模拟中检查 |
| 🟢 | **[3:2 片门全开](docs/features/opengate-dx.zh-CN.md)** | N-RAW、ProRes RAW、ProRes 422 与 H.265 的 30p、25p、24p 全高 3:2 视频。新的 `[FX 3:2]` 行名称与尼康原生一致，并配有新的 3.8K 片门全开图标 | 录制已在相机上确认。行名称、灰显的电子减震与影像区域、DX 镜头回退和Open Gate 片段以 3:2 全屏播放；播放前的预览与暂停页面也为 3:2（v0.4.5） |
| 🟡 | **[H.265 码率档位](docs/features/h265-quality.zh-CN.md)** | H.265 8 位与 10 位可选原厂码率的 100%、80%、60%、40%、20% | 已在相机上录出 H.265 片段。码率各档尚未在相机上测量 |
| 🟡 | **[ProRes 422](docs/features/prores.zh-CN.md)** | Zf 原本没有的 ProRes 422 10 位（MOV），支持 4K、全高清与 3:2 片门全开，共四档：HQ、422、LT 与 Proxy | 已在相机上录出 ProRes 422 HQ 片段。其他档位尚未试用 |
| 🟡 | **[ProRes RAW](docs/features/prores-raw.zh-CN.md)** | FX 与 DX、16:9 与 3:2 的 ProRes RAW HQ 与标准 | 已在相机上录出 ProRes RAW 片段。HQ 与标准尚未对比 |
| 🟢 | **[S-Log3 与 Log3G10](docs/features/log.zh-CN.md)** | N-Log 之外再增两种 Log，每种都是曲线加上自己的色彩空间，并带视图辅助。ProRes 与 H.265 的 S-Log3 片段写入 S-Log3 色彩标签 | 色彩标签已在相机拍出的文件中确认，视图辅助显示正常。色彩准确度尚未测量 |
| 🟡 | **[变形镜头反挤压](docs/features/anamorphic.zh-CN.md)** | 实时取景 1.25x 至 2.00x 反挤压，可与片门全开同用。在背屏上，触控对焦、对焦框与放大导航框跟随反挤压后的画面。比例会写入文件 | 触控与对焦、新片段的干净回放是 v0.4.0 的新内容，尚未在相机上测试 |

#### 新增视频模式与准确尺寸

除另有说明外，每行都支持 30p、25p 与 24p（29.97p、25p 与 23.976p）。“菜单”为尼康画面尺寸/帧频列表中显示的尺寸，“文件”为写入片段的画面尺寸，来自固件的编码器表，与目前所有相机实拍片段一致；标 † 的条目尚未实拍。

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
| H.265 10 位 | `[FX 3:2] 3840×2560`（片门全开） | 3840×2560 | 30p、25p、24p |
| H.265 8 位 | `[FX 3:2] 3840×2560`（片门全开） | 3840×2560 | 30p、25p、24p |

Zf 原本没有 ProRes，因此所有 ProRes 条目都是新增的。H.265 保留尼康原有尺寸，并在所有尺寸上增加码率档位。

### 静态摄影

| | 功能 | 你能得到什么 | 状态 |
| :---: | --- | --- | --- |
| 🟢 | **[影像区域与完整 RAW](docs/features/crop.zh-CN.md)** | 四个新影像区域：HX、4:3、2.39:1 与 65:24。开启**裁切时保留完整 RAW**后，RAW 保留全部像素并把裁切作为指令携带，JPEG 与 HEIF 则被裁切。镜头校正对每种裁切使用精确的圆 | 相机拍出的文件检查通过：RAW、JPEG、HEIF、预览与镜头数据。2.39:1、4:3、65:24 拍摄后死机的问题已找到原因并修正，是否彻底消失还需更多相机测试（⚠️） |
| 🟡 | **[自动 DX 裁切](docs/features/auto-dx-crop.zh-CN.md)** | 只有一个设置，默认关闭。关闭时，DX 镜头在照片与视频中保持全画幅，四角偏暗 | 已构建并在模拟中检查，尚未在相机上测试 |
| 🟡 | **[优化的主体识别（Z8 / EXPEED 7 权重）](docs/features/subject-models.zh-CN.md)** | YCX81 优化的 EXPEED 7（Z8 改装所用）人物、动物、鸟类、车辆（汽车、摩托车、火车）与飞机模型，以及两个自动模式检测器，直接写入固件。菜单仍是尼康原有菜单 | 同一组权重作为 zf-afmodels 卡模块已在相机上流畅运行。写入固件后只在模拟中检查 |
| 🟢 | **[C15 与 C30 的 RAW 连拍](docs/features/burst.zh-CN.md)** | C15 与 C30 可存 RAW、RAW+JPEG 或 JPEG，提供六组速度搭配。连拍 RAW 带有尼康的 Flexible Color 配置数据，在 Lightroom 中的表现与单拍一致 | 已在相机上确认：305 个连拍 RAW 文件带有 Flexible Color 数据。i 菜单与 Fn 栏会灰显除 FX 与 DX 之外的所有区域（🟡） |
| 🟡 | **[连拍 H+ 速度](docs/features/hplus-fps.zh-CN.md)** | H+ 可设为 14、15、16 或 17 fps，使用 12 位 RAW。此时照片闪烁抑制会灰显 | 相机上的 H+ 文件为 12 位。实际速度尚未测量 |
| 🟡 | **[像素位移合并](docs/features/pixelshift.zh-CN.md)** | 在相机内把像素位移序列合并为 exFAT 卡上的 `.NEFX` 文件，合并期间相机不再进入休眠 | 合并与保持唤醒尚未在相机上测试。随之而来的快门声修复已确认（见“快门声修复”） |
| 🟡 | **[调用拍摄功能](docs/features/recall-shooting.zh-CN.md)** | Fn、AE-L/AF-L 与录制按钮可调用已保存的释放模式、快门速度、ISO 等。设置页显示自己的标题，也适用于手动镜头 | 已构建并在模拟中检查，尚未在相机上测试 |
| 🟡 | **[亚秒级间隔定时](docs/features/interval.zh-CN.md)** | 0.1 秒至 0.9 秒，以 0.1 秒为步进 | 已构建并在模拟中检查，尚未在相机上测试 |

### 显示、声音与系统

| | 功能 | 你能得到什么 | 状态 |
| :---: | --- | --- | --- |
| 🟢 | **[快门声修复与自定义快门声](docs/features/shutter-sound.zh-CN.md)** | 1/50 秒及更快时，像素位移结束后快门声不再持续；C15 与 C30 连拍声音均匀；像素位移之后的休眠与关机正常。也可加载自己的 `SHUTTER.WAV` | 修复已在相机上确认。自定义声音文件尚未在相机上测试（🟡） |
| 🟡 | **[电量百分比](docs/features/battery.zh-CN.md)** | 在电池图标旁以数字显示剩余电量 | 已构建并在模拟中检查，尚未在相机上测试 |
| 🟡 | **[焦距显示](docs/features/focal-length.zh-CN.md)** | 在照片取景与视频待机时显示焦距 | 已构建并在模拟中检查，尚未在相机上测试 |
| 🟡 | **[语言](docs/features/localization.zh-CN.md)** | 设定菜单中开放全部 29 种界面语言，影像区域名称按各语言并使用尼康的间距 | 已构建并在模拟中检查，尚未在相机上测试 |

### 独立存储卡模块

这些是复制到存储卡上的 Fenestra 模块，不属于固件构建。

| | 模块 | 作用 | 状态 |
| :---: | --- | --- | --- |
| 📦 | **[机顶屏显示](docs/features/topscreen.zh-CN.md)** | 在机顶小屏上显示电量、连拍计数或剩余张数 | 电量模式已在相机上见到 |
| 📦 | **[对焦伪装](docs/features/focus-spoof.zh-CN.md)** | 空闲时让照片实时取景保持 60 Hz | 仅在模拟中检查 |
| 📦 | **[温度控制](docs/features/overheat.zh-CN.md)** | 把温度警告阈值提高到 80 °C | 仅在模拟中检查 |

#### 不要与本固件同用的存储卡模块

下列旧的存储卡模块与现已写入固件的功能作用相同，同时加载会重复改动相同的相机代码或数据。安装本固件前，请从存储卡的 `FENESTRA/` 文件夹删除它们。

| 模块文件 | 对应的内置功能 |
| --- | --- |
| `zf-afmodels.wlm` | 优化的主体识别 |
| `zf-battery.wlm` | 电量百分比 |
| `zf-anamorphic.wlm` | 变形镜头反挤压 |
| `zf-crop.wlm` | 影像区域与完整 RAW |
| `zf-burst.wlm` | C15 与 C30 的 RAW 连拍 |
| `zf-nraw.wlm` | N-RAW 12 位 |
| `zf-prores.wlm` | ProRes 422 |
| `zf-prores-raw.wlm` | ProRes RAW |
| `zf-log.wlm` | S-Log3 与 Log3G10 |

上表中的三个模块（机顶屏显示、对焦伪装、温度控制）可与本固件一起使用。

点击功能名称可查看原理与仍未确认的内容。

本版本的其他小改动：

- 视频回放中的“返回”按钮触控区域更大。尚未在相机上测试。
- 视频菜单中的色调与文件类型页面不再显示说明文字，并显示完整列表。
- 设定中的语言列表、影像区域名称和菜单文字已检查过，不含相机无法绘制的字符。

**本版本不包含：**

- **R3D NE** 录制。N-RAW 记录标准 `.NEV` 文件。
- **C15 或 C30 下的延时摄影。** 尼康不允许这种组合，因此不添加。

### 调查中

下列内容仍在开发，不在本版本中，也不保证能够实现。

- 5.4K 视频
- 5376×3024 的 ProRes

## 工作原理

完整说明见[工作原理](docs/how-it-works.zh-CN.md)。简要概括：

- **内置于尼康菜单。** 存储卡上没有激活文件。更新后，功能就在照片拍摄、视频拍摄与设定菜单中。关机时，设置会和其他设置一起保存。
- **一个构建，两个更新目标。** 两个目标的功能完全相同，只有版本号不同。`03.01.02` 是常规选择；`03.01.00` 用于覆盖安装到已经运行 `03.01.02` 的相机上（作者的相机接受了较低的版本号）。
- **含存储卡模块的运行时。** 构建包含 Fenestra，因此机顶屏等独立存储卡模块仍可加载，它们显示在设定菜单的 Fenestra 下。
- **自行离线构建。** `merge.py` 读取你自己未修改的尼康文件和本仓库中的改动，只需要 Python。

## 已知限制

完整清单见[已知限制](docs/known-limits.zh-CN.md)。主要事项：

- **多数新功能尚未在相机上测试。** 上表注明了哪些已测试。
- **C15 与 C30 只提供 FX 与 DX 影像区域。** i 菜单与 Fn 栏会灰显其他区域。C15 与 C30 不能保存无损压缩 RAW，会改存高效率★，并保留你设置的无损压缩。
- **14 位下 H+ 有速度上限。** 只有 12 位 RAW 能达到 14 至 17 fps。14 位下相机很难比约 11 fps 更快。
- **H.265 与 ProRes 422 的 3:2 片门全开只支持 FX。** 这些行的电子减震与影像区域会灰显。使用 DX 镜头且开启自动 DX 裁切时，相机会改录尼康的 DX 4K。
- **触控对焦、对焦框与放大导航框只在背屏上跟随反挤压。** HDMI 输出与机内回放保持尼康原样。
- **像素位移合并需要 exFAT 存储卡。** FAT32 卡会在合并开始前中止，不会动你的文件。
- **机内对裁切 RAW 做 NEF 处理，得到的是完整画幅。** 这是“裁切时保留完整 RAW”的已知限制。
- **设置不属于尼康的保存与载入菜单设定。** 但“重设所有设定”会重置它们。

## 界面截图

这些截图来自 v0.2.0 构建，在模拟器中运行，显示尼康界面与本项目新增的控制项。此后部分菜单文字已有变化。

<table>
  <tr>
    <td width="50%"><img src="docs/images/v020-video-file-types.png" alt="视频文件类型菜单，列出 ProRes RAW、ProRes 422、H.265 10 位 N-Log、H.265 8 位与 H.264 8 位"><br><sub><b>视频文件类型</b>：六种原生格式，含 N-RAW、ProRes RAW 与 ProRes 422（v0.2.0）</sub></td>
    <td width="50%"><img src="docs/images/v020-nraw-frame-sizes.png" alt="N-RAW 的画面尺寸/帧速率页面，显示 FX 与 DX 4K 行及 FX 3:2 的开头"><br><sub><b>N-RAW 画面尺寸</b>：FX 与 DX 16:9，以及 3:2 片门全开（v0.2.0）</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/v020-savedgrade.png" alt="N-RAW 视频品质页面，列出高、精细、标准、基础"><br><sub><b>N-RAW 品质</b>：高、精细、标准、基础（v0.2.0）</sub></td>
    <td><img src="docs/images/v020-desqueeze-ratios.png" alt="变形反挤压页面，从关闭到 1.80x 与 2.00x"><br><sub><b>变形反挤压</b>：关闭，以及 1.25x 至 2.00x 的各档比例（v0.2.0）</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/v020-h265-bitrate.png" alt="视频拍摄菜单，选中 H.265 10 位 N-Log，视频码率（H.265）为 100%"><br><sub><b>H.265 码率</b>：品质行变为“视频码率（H.265）”（v0.2.0）</sub></td>
    <td><img src="docs/images/v020-languages.png" alt="语言菜单，显示乌克兰语、阿拉伯语、简体中文、繁体中文、印地语、日语与韩语"><br><sub><b>全部 29 种语言</b>：在设定、语言中开放（v0.2.0）</sub></td>
  </tr>
</table>

## 准备工作

- **运行固件 C 3.01 的尼康 Zf。**
- **尼康官方 C 3.01 更新文件** `Z_f_0301.bin`，保持尼康发布时的原样，未经修改（107,820,261 字节）。
- **Python 3.9 或更新版本。** `merge.py` 只使用 Python 标准库。
- **一张存储卡**，用来把更新文件带到相机上。
- **exFAT 存储卡**，如果你想使用机内像素位移合并。

## 构建固件

更新文件在你自己的电脑上，用你自己的尼康文件构建。本仓库不含任何尼康固件，也不含密钥材料。

把未修改的 `Z_f_0301.bin` 放在 [merge.py](merge.py) 旁边，运行：

```sh
python3 merge.py Z_f_0301.bin
```

这会在 `build/` 下的新文件夹里写出更新文件和 `receipt.json`。它不会改动你的原始文件，也不会向存储卡或相机写入任何内容。

[构建指南](docs/building.zh-CN.md)说明两个更新目标、`merge.py` 的检查内容、如何核对结果、如何把文件放到存储卡上，以及如何退回原厂。

## 安全与责任

安装修改后的固件可能导致相机永久失效。本项目不提供任何形式的担保，修改相机固件很可能使尼康保修失效。如果你选择安装，一切风险由你自己承担。

合并脚本为降低风险所做的事：

- **检查输入。** 它只接受尼康未修改的 Zf C 3.01 文件，按大小与 SHA-256 核对，拒绝其他机型、其他版本或被改动的文件。
- **检查自己的数据。** 改动库用哈希固定，各项改动不得重叠。
- **检查输出。** 只有尼康更新文件的主程序部分发生变化，其余部分逐字节保持不变。写入后，`merge.py` 会读回文件并核对哈希。
- **从不覆盖。** 它只写入新的文件夹。

这些都无法消除最主要的风险：如果固件在相机进入设定菜单之前就无法启动，**<ins>目前没有已知的办法在不联系尼康售后的情况下恢复相机</ins>**。通过更新菜单退回原厂，尚未在相机上测试。

## 相关项目

- [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra)：在受支持的尼康相机上从存储卡加载独立模块的运行时与 SDK。
- [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu)：实验性的尼康 Zf 全系统模拟器，本文的菜单模拟即来自它。
- [RdWing/z63patch](https://github.com/RdWing/z63patch)：尼康 Z6III 固件补丁项目，其视频、RAW、Log 研究和文档风格对本项目有所启发。
- [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch)：上游 EXPEED 固件补丁与 Log 曲线研究。

## 致谢与许可

- 由 QHXWL 构建，研究与思路参考了 [RdWing/z63patch](https://github.com/RdWing/z63patch)、[WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra)、[WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) 与 [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch)。[NOTICE.md](NOTICE.md) 列出确切的版本、范围和上游条款。
- 优化后的主体识别权重（人物、动物、鸟类、车辆与飞机模型，以及两个自动模式检测器）来自 **YCX81** 的 [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models)。感谢 YCX81 的模型工作及其背后的测试。固件中使用的模型组合与卡模块 [QHXWL/zf-afmodels](https://github.com/QHXWL/zf-afmodels) 相同。
- Copyright (C) 2026 QHXWL。采用 [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](LICENSE)（`CC BY-NC-SA 4.0`）许可，并附带[商业摄影例外许可](EXCEPTIONS.md)。该许可不授予任何对尼康固件、商标或其他第三方材料的权利。
- 开发者说明见 [tools/firmware/library/README.md](tools/firmware/library/README.md)，版本历史见 [CHANGELOG.md](CHANGELOG.md)。
- 本项目与尼康公司及 Fenestra、WonderLantern 作者无任何关联，亦未获得其认可。Nikon、Zf、N-RAW 与 N-Log 为尼康公司商标；ProRes 为 Apple Inc. 商标；S-Log3 与 S-Gamut3.Cine 为 Sony Group Corporation 商标；Log3G10 与 REDWideGamutRGB 为 RED Digital Cinema 商标；Lightroom 为 Adobe Inc. 商标。
- 本仓库不含尼康固件、解密或修改后的固件镜像，也不含任何密钥材料。修改相机固件可能使保修失效、损坏数据或导致相机故障。本软件**按“原样”提供，不附带任何形式的担保**。
