<p align="right"><a href="features-and-menus.md">English</a> | <b>简体中文</b></p>

# 功能与菜单

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; **功能** &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

> 📘 **SAPP 与 USB 部分的父项目（AnyZcam）：** [ZFlashKit 应用](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

几乎所有选项都位于 Zf 的常规菜单中，Wi-Fi 区域和侦测数据则在应用中选择，只有重新安装才会改变。菜单选项在关机后保留，可通过**设定菜单 → 重设所有设定**恢复默认值。重设照片、视频或自定义设定菜单时，也会重设其中新增的选项。

🟢 已在机主的 Zf 上测试或部分测试 &nbsp;·&nbsp; 🟡 仅模拟测试 &nbsp;·&nbsp; 📦 可选存储卡模块

在机主的 Zf 上进行的测试使用的是 v0.5.5 或更早版本。v0.5.7 修改了其中许多模组，尚未在相机上运行过。

**跳转：** [🎬 视频](#-视频) · [📷 照片](#-照片) · [🎯 对焦](#-对焦) · [🎛 操控](#-操控) · [🔋 显示与声音](#-显示与声音) · [📦 存储卡模块](#-存储卡模块) · [按菜单查找](#按菜单查找)

---

## 🎬 视频

<p align="center"><img src="images/menu-video.png" width="560" alt="尼康原生视频菜单，内含 RAW、ProRes、新画面尺寸和 Log。"><br><sub>尼康原生视频菜单，内含 RAW、ProRes、新画面尺寸和 Log。</sub></p>

| | 功能 | 作用 | 相机中的位置 | 测试情况 |
| :---: | --- | --- | --- | --- |
| 🟢 | **[N-RAW 12 位](features/nraw.zh-CN.md)** | 录制最高 6K 的 `.NEV` RAW 视频，四档品质 | 视频文件类型 | 部分测试。6K 与 3:2 已测试，品质档位为模拟测试 |
| 🟢 | **[5.4K 视频](features/video-5k4.zh-CN.md)** | H.265 与 ProRes 422 的 `5376×3024` | 画面尺寸/帧频 | 部分测试。H.265 与 ProRes LT 已测试 |
| 🟢 | **[3:2 片门全开](features/opengate-dx.zh-CN.md)** | 使用传感器全高，预览与回放铺满屏幕 | 画面尺寸/帧频 → `[FX 3:2]` / `[DX 3:2]` | 部分测试。FX 已测试，DX 回退为模拟测试 |
| 🟢 | **[4.8K 片门全开](features/video-5k4.zh-CN.md)** | H.265 与 ProRes 422 的 `4800×3200` | 画面尺寸/帧频 → `[FX 3:2] 4800×3200` | 部分测试。H.265 10 位与 ProRes LT 30p 已测试 |
| 🟢 | **[ProRes 422 10 位](features/prores.zh-CN.md)** | `.MOV`，HQ、422、LT、Proxy | 视频文件类型 → 视频品质 | 部分测试。HQ 与 LT 已测试 |
| 🟢 | **[ProRes RAW 12 位](features/prores-raw.zh-CN.md)** | `.MOV` RAW，HQ 与标准 | 视频文件类型 → 视频品质 | 部分测试。录制已测试，品质对比未完成 |
| 🟢 | **[S-Log3 与 Log3G10](features/log.zh-CN.md)** | 新增两种 Log 曲线，支持视图辅助 | 视频文件类型 → 色调模式 | 部分测试。S-Log3 标签与视图辅助已测试 |
| 🟡 | **[Log 高 ISO 降噪](features/log.zh-CN.md)** | H.265 10 位与 ProRes 422 的 Log 可用降噪 | 高 ISO 降噪 | 仅模拟测试 |
| 🟡 | **[H.265 码率](features/h265-quality.zh-CN.md)** | 正常码率的 100%、80%、60%、40% 或 20% | 视频比特率 (H.265) | 仅模拟测试 |
| 🟡 | **[变形镜头画面展宽](features/anamorphic.zh-CN.md)** | 取景、对焦与片段数据支持 `1.25x`–`2.00x` | 变形镜头画面展宽 | 仅模拟测试 |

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
| 🟢 | **[新图像区域](features/crop.zh-CN.md)** | HX、4:3、2.39:1、65:24，可选保留完整 RAW | 图像区域 | 部分测试。裁切与完整 RAW 已测试 |
| 🟡 | **[自动 DX 裁切](features/auto-dx-crop.zh-CN.md)** | 选择 DX 镜头是否自动切换到 DX | 图像区域 → 自动 DX 裁切 | 仅模拟测试 |
| 🟢 | **[C15/C30 RAW](features/burst.zh-CN.md)** | RAW 或 RAW+JPEG 连拍、六组速度、预拍 | C15/C30 连拍速度、自定义设定 d3 | 部分测试。RAW+JPEG 连拍已测试 |
| 🟢 | **[更快的 H+](features/hplus-fps.zh-CN.md)** | 12 位读出下 14、15、16 或 17 fps | H+连拍速度 | 部分测试。12 位 H+ 在一次测试中达到 16.8 fps |
| 🟢 | **[像素位移合成](features/pixelshift.zh-CN.md)** | 在相机内合并 4、8、16 或 32 张 | 像素位移合成 | 部分测试。早期版本曾合成两组 |
| 🟡 | **[短间隔拍摄](features/interval.zh-CN.md)** | 新增 0.1–0.4 秒和 0.6–0.9 秒 | 间隔拍摄 → 间隔时间 | 仅模拟测试 |
| 🟡 | **[调用拍摄功能](features/recall-shooting.zh-CN.md)** | 一键调用已保存的设置 | 自定义设定 f2 | 仅模拟测试 |

<details>
<summary><b>照片图像区域与准确像素尺寸对照表</b></summary>

开启“裁切时保留完整 RAW”时，每种区域都会保存完整 `6064×4040` RAW。从 v0.5.7 起，HX、4:3、2.39:1 和 65:24 始终如此，裁切记录在文件中。JPEG/HEIF 保持对应裁切尺寸。标 `†` 表示尚未从真机文件检查。

| 图像区域 | 比例 | RAW（关闭保留完整 RAW） | JPEG / HEIF L | M | S |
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
| 🟡 | **[更好的主体侦测](features/subject-models.zh-CN.md)** | 人物、动物、鸟类、交通工具和飞机的新侦测数据 | AF 侦测对象选项 | 仅模拟测试。除鸟类模型外，较早的模型曾作为存储卡模块在机主的 Zf 上运行 |
| 🟡 | **[手动镜头辅助](features/noncpu-mf-assist.zh-CN.md)** | 无触点镜头可用对焦箭头与绿框 | 设定 → 非CPU镜头对焦辅助 | 仅模拟测试 |
| 🟡 | **[对焦点颜色](features/focus-box-color.zh-CN.md)** | 红色或白色对焦框 | 自定义设定 a10 | 仅模拟测试 |
| 🟡 | **[60 Hz 取景与 Z8 镜头 ID](features/focus-spoof.zh-CN.md)** | 两个开关，默认均关闭 | 设定菜单，电池信息上方 | 仅模拟测试 |

---

## 🎛 操控

| | 功能 | 作用 | 相机中的位置 | 测试情况 |
| :---: | --- | --- | --- | --- |
| 🟢 | **[快门保护](features/shutter-shield.zh-CN.md)** | 关机或更换镜头时关闭快门，默认关闭 | 设定菜单，电池信息上方 | 已在机主的 Zf 上测试 |
| 🟡 | **[QWERTY 键盘](features/qwerty-keyboard.zh-CN.md)** | 用于文字输入（文件名和 IP 地址除外） | 自动生效 | 仅模拟测试 |
| 🟡 | **[删除按钮](features/delete-button.zh-CN.md)** | 拍摄时可为删除按钮指定功能 | 自定义设定 f2 与 g2 | 仅模拟测试 |
| 🟡 | **[云端优化校准](features/cloud-slots.zh-CN.md)** | 在相机内管理云端槽位 1–9 | 管理优化校准 | 仅模拟测试 |
| 🟡 | **[隐藏创意优化校准 1–20](features/hide-creative20.zh-CN.md)** | 缩短优化校准列表 | 管理优化校准 | 仅模拟测试 |
| 🟡 | **[AUTO 模式更多控制](features/auto-unlock.zh-CN.md)** | AUTO 模式可选优化校准与快门类型 | 设定优化校准、d6 | 仅模拟测试 |

---

## 🔋 显示与声音

<p align="center"><img src="images/menu-languages.png" width="560" alt="所有相机均可使用全部 29 种菜单语言。"><br><sub>所有相机均可使用全部 29 种菜单语言。</sub></p>

| | 功能 | 作用 | 相机中的位置 | 测试情况 |
| :---: | --- | --- | --- | --- |
| 🟡 | **[电量百分比](features/battery.zh-CN.md)** | 电池图标旁显示数字 | 设定 → 电池信息 | 仅模拟测试 |
| 🟡 | **[焦距显示](features/focal-length.zh-CN.md)** | 在取景和视频待机时显示 | 设定 → 焦距显示 | 仅模拟测试 |
| 🟢 | **[快门声](features/shutter-sound.zh-CN.md)** | 修复电子快门声，并支持自定义 `SHUTTER.WAV` | 设定 → 照相机声音 | 部分测试。修复已测试，自定义声音为模拟测试 |
| 🟡 | **[29 种语言](features/localization.zh-CN.md)** | 尼康全部菜单语言 | 设定 → 语言 | 仅模拟测试 |
| 🟡 | **[Wi-Fi 区域](features/wifi-region.zh-CN.md)** | 选择相机使用的 Wi-Fi 信道。默认关闭 | 仅在应用中 | 仅模拟测试 |

---

## 📦 存储卡模块

这些模块不包含在固件中。请将 `.wlm` 文件复制到卡上的 `FENESTRA` 文件夹，然后在**设定菜单 → Fenestra** 中启用。

| | 模块 | 作用 | 测试情况 |
| :---: | --- | --- | --- |
| 📦 | **[机顶屏显示](features/topscreen.zh-CN.md)** | 在机顶小屏显示电量、连拍速度或剩余张数 | 电量模式已在机主的 Zf 上测试 |
| 📦 | **[过热 80 °C](features/overheat.zh-CN.md)** | 将多个温度上限设为 80 °C，其中三个会降低 | 仅在电脑上测试 |

---

## 按菜单查找

| 尼康菜单大类 | 新增 / 解锁项目一览 |
| --- | --- |
| **照片拍摄菜单** | 图像区域 → 选择图像区域（HX/4:3/2.39:1/65:24）、自动 DX 裁切、裁切时保留完整 RAW<br>C15/C30 连拍速度<br>H+连拍速度（14–17fps）<br>像素位移合成<br>间隔拍摄 → 间隔时间（0.1–0.9 秒）<br>管理优化校准（云端 1–9 与 隐藏创意优化校准）<br>设定优化校准（AUTO 下已解锁） |
| **视频拍摄菜单** | 视频文件类型（N-RAW、ProRes RAW、ProRes 422 及各格式 色调模式 内的 S-Log3/Log3G10）<br>画面尺寸/帧频（5.4K、4800×3200、3:2 片门全开）<br>视频品质 / 视频比特率 (H.265)（100%–20%）<br>变形镜头画面展宽（1.25x–2.00x）<br>图像区域 → 自动 DX 裁切<br>高 ISO 降噪（Log 下已解锁）<br>管理优化校准（云端 1–9 与 隐藏创意优化校准） |
| **自定义设定菜单** | a10 对焦点显示 → 对焦点颜色（红色/白色）<br>d3 预拍选项（支持 C15/C30 RAW）<br>d6 快门类型（AUTO 下已解锁）<br>f2 自定义控制（独立 删除按钮 与 调用拍摄功能）<br>g2 自定义控制（独立 删除按钮）<br>g13 视图辅助（支持 S-Log3 与 Log3G10） |
| **设定菜单** | 语言（全部 29 种语言）<br>照相机声音 → 快门音来源（默认 / 从存储卡）<br>电池信息上方：焦距显示、非CPU镜头对焦辅助、Z8 镜头机身 ID、照片即时取景 60 Hz、关机时关闭快门、更换镜头时关闭快门（只显示已安装功能组的选项）<br>电池信息 → 电池电量(%)<br>Fenestra（SD 卡 .wlm 加载器） |
| **全局自动生效** | 文本输入使用 QWERTY 屏幕键盘（文件名和 IP 地址除外）<br>AF 侦测对象选项 中的 7 槽位优化 EXPEED 7 模型<br>关机后保留设置与 重设所有设定 |

---

## 菜单截图

模拟器截图。部分图片来自 v0.5.6：在 v0.5.7 中，设定菜单的新增选项位于电池信息正上方。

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
