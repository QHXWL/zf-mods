<p align="right"><a href="prores-raw.md">English</a> | <b>简体中文</b></p>

# `zf-prores-raw` — 12-bit Apple ProRes RAW（`aprn` / `aprh`）+ 4K 3:2 Open Gate

- **模块文件：** `FENESTRA/zf-prores-raw.wlm`（`id = zf-prores-raw`）
- **DRAM 空洞：** `0x41297000..0x4129EFFF`（`32 KiB`，另共用 `ZfVidHub` `0x4128C000` 与 `zf_raw_og_common` `0x41290000`）
- **持久化：** `/FENESTRA/zfrw.sel`
- **测试状态：** 🟡 模拟器已验证（`zf-qemu`，8/8 项单元测试通过）。*4.0K FX/DX `aprn`/`aprh` 编码源自此前真机测试方案；4K 3:2 Open Gate 与独立 `.wlm` 运行时封装尚待真机验证。*

> [!WARNING]
> **SD 卡写入速度不足以支持连续录制 ProRes RAW HQ（`aprh`）。**
> Nikon Zf 采用 UHS-II SD 卡槽（而非 CFexpress Type B）。ProRes RAW HQ（`aprh`，约 576–888 Mb/s）超过 UHS-II V90 SD 卡的持续写入速度，约 8–15 秒即会缓存满停录。因此 **`zf-prores-raw.wlm` 默认采用标准 ProRes RAW Non-HQ（`aprn`）**（4K 30p 约 348–351 Mb/s，硬件量化步长 `3x`），可在 V90 UHS-II SD 卡上持续录制。ProRes RAW HQ（`aprh`）仅作为 Fenestra 插件菜单中的可选项供短片段使用。

---

## 1. 9 种原生视频模式（视频菜单与 `i` 菜单 `0xAE`）

| 菜单行 | `E54` / `E56` | 模式 | 有效 / 编码分辨率 | 裁切边距 | IMBS Mode-3 环形缓冲 |
|---|---|---|---|---|---|
| `0x301E, 0x301F, 0x3026` | `3` / `6,7,8` | **4K 3:2 Open Gate**（30p/25p/24p） | `4032x2688` / `4040x2692` | `{4,2,4,2}` | `57 x 10,882,048 B`（`591.5 MiB`） |
| `0x3020..0x3022` | `4` / `6,7,8` | **4.0K FX 16:9**（30p/25p/24p） | `4032x2268` / `4040x2276` | `{4,4,4,4}` | `68 x 9,200,640 B` |
| `0x3023..0x3025` | `5` / `6,7,8` | **4.0K DX 16:9**（30p/25p/24p） | `3984x2240` / `3996x2248` | `{6,4,6,4}` | `69 x 8,988,672 B` |

---

## 2. Fenestra 插件菜单与黑电平/停录修复

- **Compression（压缩档位）：** `Non-HQ (aprn)` *（默认，编码器类型 `5`）* / `HQ (aprh - Fast SD)` *（编码器类型 `4`）*，在录制开始时执行**锁档（anchor-hold）**，确保 `.MOV` `stsd` 与 HUD 始终与实际编码档位一致。
- **Enable（开关）：** `On` / `Off` — 关闭时自动将视频文件类型从 `5` 切回 `2`（H.265 10-bit）后再恢复原厂钩子。
- **黑电平与停录修复：** 注入仿射压扩节点（`0x40CB5A04/08`）与逐帧 `prrf` 帧头默认曲线恢复（`0x40D24E50`），使后期解码器正确还原标准 `0x100` 黑电平而非抬高的 14-bit `1008` 基底；并加入缓存满停录保帧修复（`0x40D2586C..8B`）。
- **图标：** 复用机身内置 ProRes RAW 图标（`0x172E`/`0x172F`），并通过 `B` 链化的 `0x40338A1C`/`0x40338AEC` 挂载 9 个自定义 4K Open Gate PNG（`0x7120..0x7128`）。
