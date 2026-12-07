<p align="right"><a href="how-it-works.md">English</a> | <b>简体中文</b></p>

# `zf-mods` 工作原理

`zf-mods` 中的全部 11 个模块均为面向 **Nikon Zf（固件 C 3.01）** 的存储卡加载 [Fenestra](https://github.com/WonderLantern/Fenestra)（`.wlm`）模块。所有模块均**不修改**相机闪存中的固件镜像：开机时从 exFAT 存储卡的 `FENESTRA/<id>.wlm` 加载，校验原厂指令与指针特征码，将运行时代码注入未使用的 DRAM 空洞，禁用或拔卡后即完全恢复原厂行为。

---

## 1. 运行时内存架构与安全机制

在 Nikon Zf C 3.01 上，主 RTOS 的 `.text`（`0x40200000..0x41646FFF`）在冷启动时复制到 DRAM 并以只读可执行（`AP=RO, PXN=0`）方式映射；`.rodata`（`0x41647000+`）保留在 SPI-NOR 闪存中只读执行；`.data`（`0x0A02808000..0x0A02BC5FFF`）为可写 DRAM。

- **免刷机 DRAM 补丁：** 每个模块通过 `AT S1E1R` 将目标 `.text` 虚拟地址转换为可写的线性 DRAM 物理别名（`0x0A15xxxxxx+`），写入前逐字校验原厂指令，随后执行 D-cache 清理与 I-cache 失效。
- **不写入 XIP `.rodata` 与 RO 保护页：** 共享只读 ROM 表（菜单、`i` 菜单控件、PTP 映射）在 DRAM 中一次性克隆并通过 `.text`/`.data` 引用重定向；绝不写入 RTOS MMU RO 保护区（`0x0A02BC6000..0x0A02BC9000`）。
- **零浮点/SIMD 与零重定位：** 所有 EL0 模块和 EL1 代码空洞均使用 `-mgeneral-regs-only -mstrict-align -fpie` 编译，并经 Capstone 逐条反汇编校验，确保 `relocations = 0`、`entry_abi = 1` 且不含任何 FP/SIMD 指令。
- **空闲门控与持久化：** 模块等待 `MOVIE_WORK == 0 && CAPTURE_WORK == 0` 后再安装补丁，用户选项通过 `/FENESTRA/<4字符>.sel` 原子保存（N-RAW 画质档位同时通过 SNOR `0x02000E25` 持久化）。

---

## 2. 互不重叠的 DRAM 空洞映射与多模块协同

全部 11 个模块使用严格分离的 DRAM 空洞区间，可按任意组合、任意发现顺序同时加载：

| DRAM 空洞范围 | 大小 | 所属模块 | 说明 |
|---|---:|---|---|
| `0x41267000..0x4126BFFF` | `20 KiB` | `zf-burst` | 高速 RAW 连拍与预拍摄（含 `0x41274000..0x41276FFF` 空洞 B） |
| `0x4127C000..0x4127CFFF` | `4 KiB` | `zf-battery` | 实时取景 / EVF / HDMI 电量百分比 HUD 预渲染桩 |
| `0x4127E000..0x4127EFFF` | `4 KiB` | `zf-topscreen` | 肩屏自定义显示（电量 % / 连拍速度 / 剩余张数） |
| `0x41280000..0x4128BFFF` | `48 KiB` | `zf-crop` | APS-H（`HX`）、M43（`MX`）、CX（`CX`）静态裁切模式 |
| `0x4128C000..0x4128FFFF` | `16 KiB` | 共享 `ZfVidHub` | 克隆的共享视频菜单 / `i` 菜单 / PTP 表 + 有序回放分发器 |
| `0x41290000..0x41293FFF` | `16 KiB` | 共享 `zf_raw_og_common` | 共享 RAW + 4K/6K Open Gate 传感器/ISP/后端/回放管线（`zf-nraw` 与 `zf-prores-raw` 共用） |
| `0x41294000..0x41296FFF` | `12 KiB` | `zf-prores` | ProRes 422 四档压缩、9 种原生模式、录制锁档 |
| `0x41297000..0x4129EFFF` | `32 KiB` | `zf-prores-raw` | ProRes RAW（`aprn`/`aprh`）、9 种原生模式含 4K 3:2 Open Gate |
| `0x4129F000..0x412BDFFF` | `124 KiB` | `zf-nraw` | 15 种同屏 N-RAW 模式（6K OG、6K 16:9、4K OG、4K FX/DX）+ 原生 4 档画质子页 `0x4D` |
| `0x412BE000..0x412C7FFF` | `40 KiB` | `zf-log` | 统一 S-Log3 & Log3G10 ISP 管线 + 视图辅助 + 逐片回放 + 图标 |
| `0x412C8000..0x412CBFFF` | `16 KiB` | `zf-anamorphic` | 1.25x–2.00x 变形宽银幕反挤压（16:9 + 3:2 Open Gate）+ 可选 SAR 标签 |
| *（无 DRAM 空洞）* | `0 B` | `zf-overheat`、`zf-focus-spoof` | 仅修补 DRAM 温控阈值表 / 两条实时取景帧率档位指令 |

### 共享中枢与动态 `B` 链
- **`ZfVidHub`（`0x4128C000`）：** 由最先启动的视频/Log/变形模块通过无活锁 5 方 Burns-Lamport 锁初始化一次，在 DRAM 中克隆 18 张共享 ROM 表使各编码模块互不干扰，按当前在线模块确定性重建 PTP `0xD0A0`，并托管有序回放入口（`0x40714EF4`、`0x407E94B8`），确保无论加载顺序如何，**3:2 Open Gate 始终先于变形反挤压执行**。
- **动态 `B` 链（`0x40338EE8`、`0x40338A1C`、`0x40338AEC`）：** 通过 `ZfVidHub` 中的 Burns-Lamport 锁串行化安装，使 `zf-nraw`、`zf-prores-raw`、`zf-prores`、`zf-log`、`zf-crop` 与 `zf-burst` 的自定义文本/PNG 图标表按任意顺序安全拼接；禁用模块时保持链路透传，不影响下游模块。

---

## 3. 为何 `zf-log` 与 `zf-anamorphic` 采用独立模块设计

在架构设计阶段，我们对比了将 Log 曲线（`Log3G10`/`S-Log3`）与变形宽银幕反挤压内置到各编码模块，还是作为独立 `.wlm` 模块并通过 `ZfVidHub` 协同：

- **`zf-log.wlm`（独立模块 + 统一视图辅助）：**
  - 尼康的 ISP 色彩管线（`M1`、`RGB_LUT1`、`NLG_GAMMA`、`M2`、`CPXS`）、视图辅助（`0x402D9FE4`/`0x402DA23C`）、`NCTG` 元数据写入器以及 QuickTime `udta/meta` 钩子与 `zf-prores`、`zf-prores-raw`、`zf-nraw` **零冲突**。
  - 保持独立后，用户既可以仅在原厂 H.265 下使用 Log3G10/S-Log3（无需加载 RAW/ProRes 模块），也可以在 N-RAW / ProRes 下保留原厂 N-Log；同时加载时自动覆盖全部 4 种编码。
  - 将视图辅助与逐片回放整合进同一个 `zf-log.wlm`，避免色彩曲线与监听 LUT 失配。
- **`zf-anamorphic.wlm`（独立模块 + `ZfVidHub` 协同）：**
  - 11 组反挤压钩子中有 9 组完全独占视口/AF/触控缩放，仅 2 处回放入口（`0x40714EF4`、`0x407E94B8`）由 `ZfVidHub` 有序仲裁。
  - 运行时读取 `ZfVidHub.hdr.og_kind`，与 `zf-nraw` 或 `zf-prores-raw` 搭配时自动计算 **3:2 Open Gate x 变形倍率**，单独使用时也适用于原厂 H.265/H.264，空洞仅占 `3.3 KiB`。
