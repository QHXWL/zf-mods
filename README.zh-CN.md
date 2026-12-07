<p align="right"><a href="README.md">English</a> | <b>简体中文</b></p>

<div align="center">

# zf-mods

**面向 Nikon Zf 的模块化专业视频、色彩科学、高速 RAW 连拍与机身增强套件 — 通过 Fenestra 从 SD 卡免刷机加载。**

12-bit N-RAW 与 4K/6K Open Gate · ProRes RAW（`aprn`/`aprh`）· ProRes 422 四档压缩 · RED Log3G10 与 Sony S-Log3 · 变形宽银幕反挤压 · 14–30 fps RAW 连拍与预拍摄 · APS-H / M43 / CX 静态裁切 · 肩屏与电量 HUD · 80 °C 温控上限 · 60 Hz 照片实时取景

![固件 Zf C 3.01](https://img.shields.io/badge/firmware-Zf%20C%203.01-informational)
![Fenestra v0.1.0-2-g67ca45f](https://img.shields.io/badge/Fenestra-v0.1.0--2--g67ca45f-blueviolet)
![协议 CC BY-NC-SA 4.0](https://img.shields.io/badge/license-CC%20BY--NC--SA%204.0-blue)

[功能列表](#功能列表) · [界面截图](#界面截图) · [工作原理](#工作原理) · [安装方法](#安装方法) · [已知限制](#已知限制) · [构建与测试](#构建与主机测试) · [致谢](#致谢) · [免责声明](#免责声明) · [许可证](#许可证)

<img src="docs/images/nraw-opengate-frame-size.png" width="640" alt="模拟器中 Nikon Zf 原生画面尺寸/帧频菜单显示 6K 3:2 Open Gate、6K 16:9 与 4K 3:2 Open Gate N-RAW">

<sub>在模拟器（`zf-qemu`）中运行的 Nikon Zf 原生画面尺寸/帧频菜单：从 `FENESTRA/zf-nraw.wlm` 运行时加载的 <b>[FX 3:2] 6048x4032</b>（6K Open Gate）、<b>[FX] 6048x3402</b>（6K 16:9）与 <b>[FX 3:2] 4032x2688</b>（4K Open Gate）。</sub>

</div>

---

> [!WARNING]
> 固件模块在相机固件内部以最高权限运行。任何故障都可能导致相机死机或崩溃、损坏存储卡，
> 或需要拔出电池重启。使用风险完全由您自行承担；请参阅 [免责声明](#免责声明)。

> [!CAUTION]
> **ProRes RAW HQ（`aprh`）的 SD 卡写入速度限制：** Nikon Zf 使用 UHS-II SD 卡槽（而非 CFexpress Type B），**SD 卡写入速度不足以支持连续录制 ProRes RAW HQ（`aprh`）**（约 576–888 Mb/s，约 8–15 秒即缓存满停录）。因此 `zf-prores-raw.wlm` 默认采用 **标准 ProRes RAW Non-HQ（`aprn`）**（4K 30p 约 348–351 Mb/s，V90 SD 卡可持续录制），`aprh` 仅保留为 Fenestra 插件菜单中的可选项供短片段测试使用。

---

## 功能列表

全部 11 个模块均为位于存储卡 `/FENESTRA/` 目录下的独立 `.wlm` 文件。你可以按需任意组合，或按任意顺序同时加载全部 11 个模块，全程**不修改**任何 `.bin` 固件文件。

| 状态 | 模块 | 功能说明 | `.sel` 文件 | 验证状态 |
| :---: | --- | --- | --- | --- |
| 🟡 | **[`zf-nraw`](docs/features/nraw.zh-CN.md)** | **12-bit N-RAW（`.NEV`）** 同屏 **15 种原生模式**（6K 3:2 Open Gate、6K 16:9、4K 3:2 Open Gate、4.0K FX/DX 30/25/24p）+ 原生 4 档 **视频品质** 菜单（High/Fine/Normal/Basic） | `zfnr.sel` | 模拟器已验证（`zf-qemu`，10/10 测试）；4K/4K-OG 管线源自真机；6K 与 `.wlm` 待真机测试 |
| 🟡 | **[`zf-prores-raw`](docs/features/prores-raw.zh-CN.md)** | **12-bit ProRes RAW（`.MOV`）** **9 种原生模式**（4.0K FX/DX + **4K 3:2 Open Gate**），默认 Non-HQ（`aprn`）+ 可选 HQ（`aprh`），含黑电平与停录修复 | `zfrw.sel` | 模拟器已验证（`zf-qemu`，8/8 测试）；4K `aprn`/`aprh` 源自真机；4K OG 与 `.wlm` 待真机测试 |
| 🟡 | **[`zf-prores`](docs/features/prores.zh-CN.md)** | **10-bit ProRes 422（`.MOV`）** **9 种内置模式**（UHD 60p–24p、FHD 120p–50p）+ **4 档**压缩（`HQ`/`422`/`LT`/`Proxy`）+ 录制锁档 | `zfpr.sel` | 模拟器已验证（`zf-qemu`，5/5 测试）；真机录制待实测 |
| 🟡 | **[`zf-log`](docs/features/log.zh-CN.md)** | **RED Log3G10 / RWG** 与 **Sony S-Log3 / S-Gamut3.Cine** + **统一视图辅助**与逐片回放，覆盖 H.265、ProRes 422、ProRes RAW 与 N-RAW | `zflg.sel` | 模拟器已验证（`zf-qemu`，7/7 测试）；标定色彩表；`.wlm` 待真机测试 |
| 🟡 | **[`zf-anamorphic`](docs/features/anamorphic.zh-CN.md)** | **实时变形宽银幕反挤压**（`1.25x`–`2.00x`），全编码支持 + 自动 **3:2 Open Gate x 变形倍率**实时取景与回放 + 可选 `pasp`/SAR 标签 | `zfdq.sel` | 模拟器已验证（`zf-qemu`，2/2 ASan 测试）；待真机测试 |
| 🟢 | **[`zf-topscreen`](docs/features/topscreen.zh-CN.md)** | 肩屏自定义显示：**电量 %**（`84`、`FL`）、**连拍速度**（`7.8`、`14`、`30`）、**剩余张数（K）**与缓存余量，或原厂光圈 | `zftb.sel` | **已在 Nikon Zf C 3.01 真机验证** |
| 🟢 | **[`zf-burst`](docs/features/burst.zh-CN.md)** | **14–16 fps H+ 12-bit RAW** 与 **C15/C20/C25/C30 `.NEF` RAW / RAW+Fine★ JPEG + 0.1–1.0 s 预拍摄**（支持全部 4 种双卡角色，最高 225 张缓存） | `zfbs.sel` | **已在 Nikon Zf C 3.01 真机验证** |
| 🟡 | **[`zf-crop`](docs/features/crop.zh-CN.md)** | 端到端 **APS-H（`HX` 1.3x）**、**M43（`MX` 2.0x 4:3）** 与 **1 英寸（`CX` 2.7x）** 静态 RAW/JPEG/HEIF 裁切模式、等比例 AF 网格与徽标 | `zfcr.sel` | 模拟器已验证（`zf-qemu`，117 项钩子 + 9 项 PNG 测试）；待真机测试 |
| 🟡 | **[`zf-battery`](docs/features/battery.zh-CN.md)** | 后屏 LCD、EVF 与外接 HDMI 清晰无闪烁 **电量百分比 HUD**（`0`–`100`），智能避让图标与低电红字 | `zfbt.sel` | 模拟器与主机测试通过；待真机测试 |
| 🟡 | **[`zf-overheat`](docs/features/overheat.zh-CN.md)** | 传感器/主板/Wi-Fi 统一 **80 °C 温控上限**，100% 保留尼康高温警告、30 秒倒计时与 **70 °C 电池保护** | `zfoh.sel` | 模拟器与主机测试通过；待真机测试 |
| 🟡 | **[`zf-focus-spoof`](docs/features/focus-spoof.zh-CN.md)** | **60 Hz 照片实时取景空闲锁定**（`gear 4` 替代原厂 30 Hz `gear 2`）消除半按拉升延迟 + 实时镜头与 AF 遥测 | `zffs.sel` | 模拟器与主机测试通过；待真机测试 |

🟢 已在 Nikon Zf C 3.01 真机验证 · 🟡 已在 `zf-qemu` 模拟器与主机单元测试中验证（真机实测尚待完成）

---

## 界面截图

以下界面截图均来自运行原厂 Nikon Zf C 3.01 固件且同时加载全部 5 个视频/Log/变形 `.wlm` 模块的 `zf-qemu` 模拟器；肩屏照片来自 Nikon Zf 真机实拍。

<table>
  <tr>
    <td width="50%"><img src="docs/images/video-file-type-menu.png" alt="原生视频文件类型菜单显示 N-RAW、ProRes RAW 与 ProRes 422"><br><sub><b>原生视频文件类型菜单：</b>N-RAW 12-bit (NEV)、ProRes RAW 12-bit (MOV) 与 ProRes 422 HQ 10-bit (MOV)</sub></td>
    <td width="50%"><img src="docs/images/nraw-quality-menu.png" alt="原生视频拍摄菜单显示 N-RAW 视频品质 HIGH 与 6.0K 30p"><br><sub><b>原生 N-RAW 视频品质：</b>在尼康视频菜单中原生选择 High / Fine / Normal / Basic 四档</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/log3g10-tone-mode.png" alt="原生色调模式菜单在 N-RAW 下显示 Log3G10"><br><sub><b>原生色调模式（`zf-log`）：</b>覆盖 H.265、ProRes 422、ProRes RAW 与 N-RAW 的 Log3G10 / S-Log3 显示</sub></td>
    <td><img src="docs/images/prores-raw-plugin-menu.png" alt="Fenestra ProRes RAW 插件菜单显示默认 Non-HQ aprn 与 SD 卡速度提示"><br><sub><b>ProRes RAW 插件菜单：</b>默认 Non-HQ（`aprn`）+ 可选 HQ（`aprh`）切换</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/prores-plugin-menu.png" alt="Fenestra ProRes 422 插件菜单显示 HQ、422、LT、Proxy 四档"><br><sub><b>ProRes 422 插件菜单：</b>四档压缩（`HQ` / `422` / `LT` / `Proxy`）</sub></td>
    <td><img src="docs/images/nraw-plugin-menu.png" alt="Fenestra N-RAW 插件菜单"><br><sub><b>N-RAW 插件菜单：</b>实时档位同步与 15 种模式概览</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/log-plugin-menu.png" alt="Fenestra Log Curves 插件菜单显示 Log3G10 与视图辅助 Auto"><br><sub><b>Log Curves 插件菜单：</b>S-Log3 / Log3G10 与统一视图辅助开关</sub></td>
    <td><img src="docs/images/anamorphic-plugin-menu.png" alt="Fenestra Anamorphic 插件菜单显示倍率与文件标签开关"><br><sub><b>Anamorphic 插件菜单：</b>`1.25x`–`2.00x` 倍率与可选 `pasp`/SAR 文件标签</sub></td>
  </tr>
  <tr>
    <td><img src="docs/images/hx-mx-cx-badges.png" alt="zf-crop 原创 HX、MX、CX 徽标"><br><sub><b>`zf-crop` 徽标：</b>原创 `HX`（APS-H）、`MX`（M43）与 `CX`（1 英寸）图标</sub></td>
    <td align="center"><img src="docs/images/zf-top-display-84.webp" width="240" alt="Nikon Zf 真机肩屏显示电量 84%（zf-topscreen）"><br><sub><b>`zf-topscreen`（真机实拍）：</b>肩屏显示电量 84%</sub></td>
  </tr>
</table>

---

## 工作原理

完整 DRAM 空洞映射、共享 `ZfVidHub` 架构、`B` 链拼接协议以及 `zf-log` / `zf-anamorphic` 采用独立模块的原因请参阅 **[工作原理](docs/how-it-works.zh-CN.md)**。

- **免刷机运行：** 每个模块开机时从 `FENESTRA/<id>.wlm` 加载，写入 DRAM 前逐字校验原厂指令，不修改 SPI-NOR 闪存。
- **任意组合与加载顺序：** 严格分离的 DRAM 空洞区间（`0x41267000..0x412CBFFF`）、Burns-Lamport 初始化锁与动态 `B` 链（`0x40338EE8`、`0x40338A1C`、`0x40338AEC`）确保 11 个模块可任意混装。
- **断电记忆：** 各模块将设置保存在 `/FENESTRA/<4字符>.sel` 中，开关机自动恢复。

---

## 安装方法

### 运行条件
- 运行 **C 3.01** 固件的 **Nikon Zf**。
- 来自 **[WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra)** 的 Fenestra 运行时，版本 **`v0.1.0-2-g67ca45f`**（commit `67ca45f`），目标 **`zf-c301`**。
- 一张包含 Fenestra 所需 `FENESTRA` 目录的 **exFAT** 存储卡。

### 安装步骤
1. 从 GitHub **Releases** 页面下载所需的 `.wlm` 文件，并对照 `RELEASE-HASHES.txt` 校验 SHA-256。
2. 将 `.wlm` 文件复制到存储卡的 `FENESTRA/` 目录。**在 macOS 上务必清除 AppleDouble（`._*`）隐藏文件** — `._*.wlm` 会导致 Fenestra 报模块故障：

```sh
COPYFILE_DISABLE=1 cp -X /path/to/zf-*.wlm "/Volumes/NIKON Z F  /FENESTRA/"
find "/Volumes/NIKON Z F  /FENESTRA" -name '._*' -delete
```

3. 安全弹出存储卡，插入 Nikon Zf 并开机，在 Fenestra 菜单中启用与配置模块。

---

## 已知限制

完整限制列表请参阅 **[已知限制与硬件测试状态](docs/known-limits.zh-CN.md)**，包括 ProRes RAW HQ（`aprh`）的 UHS-II SD 卡速度限制、Fenestra 关机恢复行为、macOS `._*` 清理以及官方固件升级注意事项。

---

## 构建与主机测试

完整构建与测试命令请参阅 **[从源码构建与主机测试](docs/building.zh-CN.md)**。

```sh
# 示例：使用你自己的已解密 Zf C 3.01 EG 载荷构建并审计 zf-log.wlm
python3 modules/common/suite_build.py \
  modules/zf-log/module.c \
  --id zf-log \
  --fenestra /path/to/Fenestra \
  --eg /path/to/zf-c301.eg.bin \
  --output-dir build/zf-log
```

`--eg` 接收你自己从官方固件中提取并解密的 Zf C 3.01 EG 载荷；本仓库不包含任何尼康固件。

---

## 致谢

- **[WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra)** — 面向 Nikon Zf 的存储卡 `.wlm` 运行时与 SDK（`v0.1.0-2-g67ca45f`）。
- **[RdWing/z63patch](https://github.com/RdWing/z63patch)** — 为 Open Gate、ProRes 422 档位、N-RAW 画质档位、Log3G10/S-Log3、视图辅助、变形反挤压架构与文档风格提供重要参考与启发。
- **[XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch)** — 社区尼康 EXPEED 7 Log 色彩科学研究与参考数据表。

---

## 免责声明

这是一个非官方的独立项目，**与尼康公司（Nikon Corporation）及 Fenestra / WonderLantern
的作者均无关联，也未获得其授权或认可**。"Nikon" 和 "Zf" 是其各自所有者的商标，此处仅用于说明兼容性。

本仓库不包含尼康固件、解密或修改过的固件镜像，也不包含尼康代码；只包含原创源代码、
校验绑定位置所需的最小指令字和地址、原创图标资源以及文档。相机和固件需由你自行提供。

本软件**按"原样"提供，不附带任何形式的担保**。改变相机固件的行为可能使保修失效、损坏数据
或导致相机故障。任何使用后果由你自行负责。请不要在无法承受故障风险的相机上使用。

---

## 许可证

Copyright (C) 2026 QHXWL。采用 **知识共享 署名-非商业性使用-相同方式共享 4.0 国际许可协议（CC BY-NC-SA 4.0）**（[`LICENSE`](LICENSE)）授权，并附带 Fenestra 商业摄影许可（[`EXCEPTIONS.md`](EXCEPTIONS.md)）。完整署名与第三方声明请参阅 [`NOTICE.md`](NOTICE.md)。
