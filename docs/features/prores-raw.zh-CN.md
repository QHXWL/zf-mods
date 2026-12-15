<p align="right"><a href="prores-raw.md">English</a> | <b>简体中文</b></p>

# ProRes RAW 12 位视频

选择**视频拍摄菜单 → 视频文件类型 → ProRes RAW 12-bit (MOV)**。该格式提供两档品质，FX 与 DX 的画面尺寸分开列出。每种尺寸均提供 **30p、25p 和 24p**。

## 画面尺寸/帧频

| 图像区域 | 16:9 | 3:2 Open Gate |
|---|---|---|
| FX | 4032 × 2268 | 4032 × 2688 |
| DX | 3984 × 2240 | 3984 × 2656 |

使用 [Open Gate](<opengate-dx.zh-CN.md>) 时，直接在画面尺寸列表中选择 **[FX 3:2]** 或 **[DX 3:2]**。如果需要 6K，或需要以 50p、60p 拍摄 DX 16:9 视频，请使用 [N-RAW](<nraw.zh-CN.md>)。

## 视频品质

| 选项 | 主菜单显示 | MOV 编码标记 |
|---|---|---|
| ProRes RAW HQ | `HQ` | `aprh` |
| ProRes RAW Standard | `STD` | `aprn` |

默认档位 Standard 的目标码率较低，HQ 对存储卡的写入速度要求更高。[ProRes 422](<prores.zh-CN.md>) 的档位单独保存。ProRes RAW 可以单独选择 [Log 曲线](<log.zh-CN.md>)，RAW 格式下的高 ISO 降噪保持禁用。

## 录制限制

本版调整了 FX 和 DX 在 3:2 模式下的录制缓冲区，并在文件关闭过程中保留其写入所需的资源。若写入卡住，可能无法开始下一次录制。缓冲区已满时，片尾音频可能不完整。实际持续录制时间、文件完整性、代理回放和 DX 裁切位置仍需真机验证。建议先录制一段短片，将 MOV 原片及其代理文件完整播放至片尾。
