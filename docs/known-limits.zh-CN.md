<p align="right"><a href="known-limits.md">English</a> | <b>简体中文</b></p>

# 已知限制与硬件测试状态

`zf-mods` 是一套实验性的运行时固件模块集合。在真机上安装任何模块之前，请仔细阅读以下所有限制。

---

## 1. 真机与模拟器验证状态

- **已在 Nikon Zf C 3.01 真机验证：**
  - `zf-topscreen` — 已在 Zf C 3.01 真机完成拍照/视频模式与重启持久化验证。
  - `zf-burst` — 已在 Zf C 3.01 真机完成验证（`14–16 fps` H+ RAW、`C15/C20/C25/C30` RAW + Fine★ JPEG 与预拍摄）。
- **已在模拟器（`zf-qemu`）验证 — `.wlm` 独立封装尚待真机验证：**
  - `zf-prores`、`zf-prores-raw`、`zf-nraw`、`zf-log`、`zf-anamorphic`、`zf-crop`、`zf-battery`、`zf-overheat`、`zf-focus-spoof`。
  - 全部 5 个视频/Log/变形模块（`zf-prores`、`zf-prores-raw`、`zf-nraw`、`zf-log`、`zf-anamorphic`）已在 `zf-qemu` 中同时启动通过，无 EL1 异常、原生菜单正常，全部 31/31 项主机与二进制单元测试通过。
  - *关于 `zf-nraw` 与 `zf-prores-raw` 的说明：* 4.0K FX/DX N-RAW、4K 3:2 Open Gate N-RAW 及 4.0K ProRes RAW（`aprn`/`aprh`）的底层管线源自此前的真机测试方案；而 **6K 3:2 Open Gate**、**6K 16:9 N-RAW**、**4K 3:2 Open Gate ProRes RAW** 以及独立 `.wlm` 运行时封装仍需真机实测。

---

## 2. ProRes RAW HQ（`aprh`）的 SD 卡写入速度限制

> [!WARNING]
> **Nikon Zf 的 UHS-II SD 卡槽写入速度不足以支持连续录制 ProRes RAW HQ（`aprh`）。**
> ProRes RAW HQ（`aprh`，约 576–888 Mb/s）超出 UHS-II V90 SD 卡的持续写入速度，通常录制约 8–15 秒后就会触发缓存满停录。因此 **`zf-prores-raw.wlm` 默认使用标准 ProRes RAW Non-HQ（`aprn`）**（4K 30p 实测约 348–351 Mb/s），可在高速 V90 UHS-II SD 卡上持续录制。ProRes RAW HQ（`aprh`）仅作为 Fenestra 插件菜单中的可选项供短片段测试使用。

---

## 3. 通用模块限制

- **Fenestra 关机停止机制：** Fenestra `v0.1.0-2-g67ca45f` 在关机时不会向 EL0 模块派发 `FX_EVENT_STOP`。若需在不拔卡的情况下恢复原厂行为，请在 Fenestra 菜单中将模块的 `Enable` 或 `Mode` 切换为 `Off`，或从 `/FENESTRA/` 删除对应 `.wlm` 后重启相机。
- **macOS AppleDouble（`._*`）隐藏文件：** 通过 macOS 访达复制 `.wlm` 文件会在 `/FENESTRA/` 下生成 `._<name>.wlm` 资源分叉文件，导致 Fenestra 目录扫描报模块故障。请务必使用 `COPYFILE_DISABLE=1 cp -X` 复制，并在弹出前删除所有 `._*` 文件。
- **尼康 UI 字体限制：** Zf 的比例字体缺少 17 个 ASCII 字符（`$ & ' < = ? @ \ ^ _ ` j q { | } ~`）。所有模块文件名与 Fenestra UI 文本均已审计并避开这些字符（因此反挤压模块命名为 `zf-anamorphic.wlm`）。
- **与内置 Log 固件的冲突保护（`zf-log`）：** `zf-log.wlm` 要求原厂 Zf C 3.01 Log 表（`*(u32*)0x43E9E2CC == 2`）。若运行在已刷入内置 Log3G10 的固件上，`zf-log.wlm` 会自动禁用（显示 `Blocked (baked Log EG)`）以防止重复修补。
- **官方固件升级：** 执行任何尼康官方固件升级前，请先移除 `/FENESTRA/*.wlm`（或换用空白卡）并彻底开关机一次。
- **温控余量（`zf-overheat`）：** 将传感器/Wi-Fi 温控上限提高至 80 °C 会使长时间录制时机身更热，请勿在高温环境下无人值守使用；70 °C 电池安全保护始终保持原厂不变。
- **待机功耗（`zf-focus-spoof`）：** 将照片实时取景一阶段空闲锁定在 59.94 Hz（原厂为 29.97 Hz）会略微增加待机耗电；二阶段深度节能（15 Hz）与自动待机休眠保持原厂不变。
