<p align="right"><a href="prores-raw.md">English</a> | <b>简体中文</b></p>

# ProRes RAW（12-bit）

- **库功能：** `10-video-core` "Open gate and ProRes video
  core"、`12-open-gate` "Open gate rows, preview, playback
  and badges"
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX5-r1`），
  参考 EG SHA-256 `e8479c3f…71e`
- **状态：** 已在固件中实现（lane 1）。静态与 QEMU 验证通过
  （Open Gate 菜单、`P★/P` 与 `O★/OG` 角标、`i`-Menu）；真机录制仍待验证。
  规范 Open Gate/DX 行表：[opengate-dx.md](opengate-dx.md)。

## 03.01.01 / 03.01.00 模式

- **4K 3:2 Open Gate：** 有效 `4032x2688` / 编码 `4040x2692`，
  30p/25p/24p。七个 `size_code=4` 后端 hook 全部实现；
  `B-HWFIX3-r1` 修复 ring 尺寸 `0x24F8AC00`。
- **4.0K FX 16:9：** `4032x2268` / `4040x2276`，30p/25p/24p。
- **4.0K DX 16:9：** `3984x2240` / `3996x2248`，
  30p/25p/24p，原厂边距 `{6,4,6,4}`。
- **DX32 Open Gate（`[DX 3:2] 3984x2656`，tid `0x6150..0x6152`）：**
  kind-9 门控后端（保留 AF 族 `w0`；1 字节 SNOR `0x06000E65` 编码/解码
  消除视频启动 hydrate 窗口）、`0xA0F000` × 59 ring、lane-1 cave 中速率行。
  见下 DX32 警告。
- **管线：** `kind 8/9` Open Gate 路径经 `plan.aux/meta`、
  `geom.scaler/isp_in/d980/active`、`prores.ring` 与 `og_icls` 接通；
  `LK1/LK2/MAT` `og_kind` 匹配经 `0x404E518C`/`0x404EF0E4` 提交/清除。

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
