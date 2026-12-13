<p align="right"><a href="hplus-fps.md">English</a> | <b>简体中文</b></p>

# H+ fps 与 Recall Shooting Functions

- **库功能：** `18-hplus-fps` — "H+ fps and RAW depth"
  （`tools/firmware/library/`；由 18-raw-depth 改名，
  历史保留）
- **固件：** 03.01.01 / 03.01.00 交替版（B-HWFIX3-r1），
  参考 EG SHA-256 `5a138b27…376`
- **状态：** 已在固件中实现（lane 3）。静态验证通过；
  QEMU 启动/快门门限通过。RSF 菜单路径由后验证的
  D02 尾部修复覆盖（见下），非 QEMU 菜单巡览。

## "H+ fps" — 14–17

- 页位于照片菜单 `photo[12]`（`PT[0x61B]`，count 2→4），
  标题 tid `0x6030` "H+ fps"（由 localization
  dispatcher 提供）。
- DSID `0x06001E36`（item−`0x46A1` ∈ 0..3，
  item `0x46A1..0x46A4`）。
- 14/15/16/17 fps 图标：`10BF / 1493 / 735B / 735C`
  （tid `0x6031/0x6032/0x6033/0x6035`；`0x6034` 为 help tid）。
- `[H+]` icon `0x17D8` **未动**。
- **节奏：** `{71, 66, 62, 58}` ms 当且仅当 H+ 12-bit
  （`w0==1 && w1==2 && w3==0`，index clamp 0..3）；
  否则原厂表加载。Single/CL/H 节奏逐字节保持原厂。

## Recall Shooting Functions D01–D11（摘要）

- **D01 ISO 阶梯：** 34 项就地重写（容量精确，无增长；
  合成 64/80 行已消除）。ISO **64000 = APEX 344**
  （原厂网格 @`0x44C20AFC`；384 为 Hi1.7）。finder
  模拟在 p588/p780 解析 64000 badge。
- **D02/p597 干净：** `0x409D825C` veneer 尾部原分支
  至自身 hook（p597/p789 无限循环）。后验证修复为
  重播 `sub sp,#0x80` 并分支至 `0x4051FAB8`；
  随 `B-HWFIX3-r1`（`5a138b27…376`）延续。
- **Bird/Airplane 图标：** p788 在 base 中已有 7 行
  含 Bird 与 Airplane 主体 — 无需修补。
- **ExpComp 拨盘覆盖（D09）：** `0x40E9AC58` veneer 在
  `w5!=0 && (w6&8)!=0` 时强制拨盘值，同时保留 NZCV
  flags 供 live `ccmp`；WR-clone tid 未动。
- **D04 限制：** `[ptrB+0x178]` @`0x4051E2B4` **已跳过**
  — fallback 路径上 `x8` 未设，加载将解引用未定义
  寄存器。硬编码 `0x32E4` 光标 fallback 保持原样。
