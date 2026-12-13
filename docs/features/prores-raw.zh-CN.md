<p align="right"><a href="prores-raw.md">English</a> | <b>简体中文</b></p>

# ProRes RAW（12-bit）

- **库功能：** `10-video-core` "Open gate and ProRes video
  core"、`12-open-gate` "Open gate rows, preview, playback
  and badges"
- **固件：** 03.01.06（B-HWFIX2-r1），候选 SHA-256 `69aa2e71…c16`
- **状态：** 已在固件中实现（lane 1）。静态验证通过；
  真机录制仍待验证。规范 Open Gate/DX 行表：
  [opengate-dx.md](opengate-dx.md)。

## 03.01.06 模式

- **4K 3:2 Open Gate：** 有效 `4032x2688` / 编码 `4040x2692`，
  30p/25p/24p。七个 `size_code=4` 后端 hook 全部实现。
- **4.0K FX 16:9：** `4032x2268` / `4040x2276`，30p/25p/24p。
- **4.0K DX 16:9：** `3984x2240` / `3996x2248`，
  30p/25p/24p，原厂边距 `{6,4,6,4}`。
- **DX32 Open Gate（`[DX 3:2] 3984x2656`，tid `0x6150..0x6152`）：**
  kind-9 门控后端、`0xA0F000` × 59 ring、lane-1 cave 中
  速率行。见下 DX32 警告。

## 档位与注意事项

- HQ★（`aprh`）/ Standard（`aprn`）经**原生 Video quality
  行**选择；Standard 为默认。模块时代 Fenestra 插件开关
  为历史 `.wlm` 文档。
- 卡速仍适用：UHS-II SD 对 Standard 的持续性远优于 HQ。
  HQ 应视为短片段取向（模块时代警告，本固件 lane 未改）。
- **DX32 hw196 窗口未验证：** 表驱动消费者未定位；DX
  Open Gate 录制几何可能回落原厂 plan 11/13 FE 几何。
  **FHD Open Gate 行已移除。**
- 1:1 DX 3:2 60p 在 IMX410 上不可能（52.82 fps 上限）；
  见 [opengate-dx.md](opengate-dx.md)。模块时代黑电平/
  停止一致性 hook 不在此固件中重申。
