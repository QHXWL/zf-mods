<p align="right"><a href="prores.md">English</a> | <b>简体中文</b></p>

# `zf-prores` — Apple ProRes 422（四档压缩 + 9 种原生模式）

- **模块文件：** `FENESTRA/zf-prores.wlm`（`id = zf-prores`）
- **DRAM 空洞：** `0x41294000..0x41296FFF`（`12 KiB`，另共用 `ZfVidHub` `0x4128C000`）
- **持久化：** `/FENESTRA/zfpr.sel`
- **测试状态：** 🟡 模拟器已验证（`zf-qemu`，5/5 项单元测试通过；真机 ProRes 录制尚待实测）。

---

## 1. 原生视频格式与 9 种机身内置模式

在尼康原生 **视频文件类型**、**画面尺寸/帧频**、**`i` 菜单（`0xAC`，9 格）**、**DISP** 与 **PTP `0xD0A0`** 中解锁 **ProRes 422 10-bit (MOV)**（`ft=4`，行 `0x3034`）：
- **UHD `3840x2160`：** `60p`（DX）、`50p`（DX）、`30p`（FX/DX）、`25p`（FX/DX）、`24p`（FX/DX）
- **FHD `1920x1080`：** `120p`（FX）、`100p`（FX）、`60p`（FX/DX）、`50p`（FX/DX）
- **色调模式：** SDR（`0x2F76`）与 N-Log（`0x2F77`，加载 `zf-log` 后自动升级为 S-Log3 / Log3G10）。
- **图标：** 直接复用机身内置 ProRes 422 图标（`0x0A62`/`0x0A63`），无需额外 PNG。
- **IMBS Mode-2 UHD 环形缓冲调整：** 将 UHD 环形缓冲从 `180` 帧调整为 `140` 帧，适配 Zf 内存方案。

---

## 2. 四档压缩切换（位于 Fenestra 插件菜单）

压缩档位在 Fenestra 的 **ProRes 422** 菜单中切换（原生子页 `0x4D` 留给 `zf-nraw` 独占）：

| 档位 | 规格 | MOV FourCC | 4K 30p 目标码率 | 说明 |
|---:|---|---|---|---|
| `0` | **HQ** *（默认）* | `apch` | `~1,028 Mbps`（`~128 MB/s`） | 最高画质 |
| `1` | **422** | `apcn` | `~687 Mbps`（`~86 MB/s`） | 标准制作 |
| `2` | **LT** | `apcs` | `~476 Mbps`（`~60 MB/s`） | 适合 V90 UHS-II SD 卡 |
| `3` | **Proxy** | `apco` | `~210 Mbps`（`~26 MB/s`） | 长时间录制 |

录制开始时通过**锁档（anchor-hold）**锁定当前档位（`0x40D21F24`，配合 `dc cvau; dsb ish` 保证缓存一致），确保即使录制途中更改菜单，`.MOV` `stsd` 头部与回放标签始终与硬件编码器一致。
