# 尼康 Zf 固件扩展 · v0.2.0

[English](<README.md>) · [构建指南](<docs/building.zh-CN.md>) · [已知限制](<docs/known-limits.zh-CN.md>) · [更新记录](<CHANGELOG.md>)

本项目适用于 **尼康 Zf C 3.01**。用自己的尼康原厂更新文件，即可在本机生成一份实验性固件。新增功能包括 6K N-RAW、3:2 Open Gate、ProRes、更多照片画幅、RAW 预拍和机内像素变化合成。各项控制直接放在相机菜单内，不需要另装存储卡模块。

**本版本尚未通过真机验证。** 更新失败可能导致相机无法启动，拍摄或写卡时也可能丢失数据。请保留原厂文件及独立备份，并先阅读[已知限制](<docs/known-limits.zh-CN.md>)。

## 一条命令构建

解压[发布包](<https://github.com/QHXWL/zf-mods/releases/tag/v0.2.0>)，将尼康原厂 C 3.01 更新文件放在 [merge.py](<merge.py>) 旁。在该目录下用 Python 3.9 或更高版本运行以下命令。

```sh
python3 merge.py Z_f_0301.bin
```

输出为 `build/03.01.01/Z_f_0301.bin` 和校验记录。脚本完全离线运行，只使用 Python 标准库，无需密钥、解包文件、额外依赖或历史版本。原文件保持不变。若相机已安装 `03.01.01`，请先查看[目标版本选择方法](<docs/building.zh-CN.md>)。脚本不会自动写入相机或存储卡。

## 视频录制菜单

现在可以直接在主菜单确认**视频品质**和**变形镜头还原倍率**。例如，选择 N-RAW 精细★ 和 1.33 倍后，两行右侧会分别显示 **FINE** 和 **1.33x**。

| 视频录制菜单 | N-RAW 品质选项 |
|---|---|
| ![视频菜单中的 FINE 和 1.33x](<docs/images/v020-paired.png>) | ![四档品质，当前选中精细](<docs/images/v020-savedgrade.png>) |

画面来自运行 03.01.01 的 QEMU 模拟器，界面语言为英语。

| 功能 | 用途 |
|---|---|
| [N-RAW 12 位](<docs/features/nraw.zh-CN.md>) | 20 种大小与帧率组合，含 FX 6K 和 DX 4K 16:9 最高 60p。品质可选高★、精细★、标准和基本。 |
| [Open Gate 与 DX](<docs/features/opengate-dx.zh-CN.md>) | 以 24p、25p 或 30p 使用更高的 3:2 画面。各格式的画幅与电子减震限制见指南。 |
| [ProRes 422](<docs/features/prores.zh-CN.md>) · [ProRes RAW](<docs/features/prores-raw.zh-CN.md>) | 422 HQ、422、LT、Proxy 四档和 RAW HQ、标准两档。 |
| [H.265 比特率](<docs/features/opengate-dx.zh-CN.md>) | 目标比特率可选原始值的 100%、80%、60%、40% 或 20%。 |
| [Log 曲线和降噪](<docs/features/log.zh-CN.md>) | 在 N-Log 之外增加 S-Log3 与 Log3G10。部分非 RAW Log 模式可调高 ISO 降噪。 |
| [变形镜头还原](<docs/features/anamorphic.zh-CN.md>) | 可选关闭或 1.25x 至 2.00x 七档倍率。在剪辑软件内检查宽高比元数据。 |

## 照片拍摄

| 功能 | 用途 |
|---|---|
| [图像区域](<docs/features/crop.zh-CN.md>) | 新增 APS-H、4:3、2.39:1 和 65:24，提供照片和视频共用的自动 DX 裁切开关。 |
| [C15/C30 速度](<docs/features/burst.zh-CN.md>) | 从 15、20、25、30 fps 中任选两档。支持的模式可用 RAW 预拍。 |
| [H+ 帧率](<docs/features/hplus-fps.zh-CN.md>) | 保留标准 14 位模式，或以 12 位 RAW 选择 14–17 fps。 |
| [像素变化合成](<docs/features/pixelshift.zh-CN.md>) | 在机内合成符合要求的序列。拍摄时沿用尼康原生时序，隔离自定义快门音和高速连拍设置。 |
| [间隔拍摄](<docs/features/interval.zh-CN.md>) | 增加 0.1 至 0.9 秒间隔。 |

## 显示、声音和设置

- 查看[电池电量百分比](<docs/features/battery.zh-CN.md>)和[实时焦距](<docs/features/focal-length.zh-CN.md>)。
- 从存储卡载入[自定义快门音](<docs/features/shutter-sound.zh-CN.md>)。
- 使用[扩展语言列表](<docs/features/localization.zh-CN.md>)、我的菜单与[重设功能](<docs/how-it-works.zh-CN.md>)。

本次合并包含 Fenestra link81 平台。[机顶屏](<docs/features/topscreen.zh-CN.md>)、[对焦模拟](<docs/features/focus-spoof.zh-CN.md>)和[温控](<docs/features/overheat.zh-CN.md>)为单独归档的模块实验，未包含在合并固件中。请避免重复加载同类模块。N-RAW 使用 NEV，不含 R3D NE。

[工作原理](<docs/how-it-works.zh-CN.md>) · [22 组补丁](<tools/firmware/library/README.md>) · [校验值](<RELEASE-HASHES.txt>) · [致谢](<NOTICE.md>) · [许可](<LICENSE>) · [商业摄影例外](<EXCEPTIONS.md>)

本项目由 QHXWL 独立研究，未经尼康或 WonderLantern 认可。发布包仅提供脚本、差异数据及文档，原厂固件由用户自备。
