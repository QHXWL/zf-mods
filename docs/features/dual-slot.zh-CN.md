<p align="right"><a href="dual-slot.md">English</a> | <b>简体中文</b></p>

# 副槽视频（Overflow / Backup / Proxy）

- **库功能：** `20-dual-slot` — "Secondary slot video"
  （`tools/firmware/library/`）
- **固件：** 03.01.06（B-HWFIX2-r1），候选 SHA-256 `69aa2e71…c16`
- **状态：** 菜单 + Overflow + Proxy 已实现（lane 5）。
  静态验证通过；QEMU 启动/快门门限通过。**Backup 无效。**

## 菜单

- 副槽视频页 `PT[0x59A]`：Overflow / Backup / Proxy
  （3 行，item `0x5B22/23/24`，DSID `0x06001E37`）。
- 自定义 icon `0x734E`（72×36 PNG，slot `0x4098AE70`）。
- 入口行：`pid0x100` 行 `0x5B20`、`pid0x3E4` 行 `0x5B21`、
  My Menu cat2。摘要 binder 将存储值映射为
  原厂/`0x734E` 图标。

## 录制状态 — 精确

- **Overflow：有效（Tier A）。** exFAT segment-limit
  初始化 hook（`0x40D0A9A0` / `0x40D0A460`）在副卡就绪
  （status 5、≥256 MiB）时从 medium 表自由空间来源
  提升总量上限。FAT 与非 Overflow 路径保持原厂。
  若原厂配置 1 segment，则退化为原厂写满即停。
- **Proxy：RAW 双流时有效（Tier B）。** 经
  `0x40874E84` / `0x40875A0C` 调用形状克隆自原厂照片
  wrapper 的同步双槽 DCF。仅带 proxy 引擎的 RAW
  双流编码器（ProRes RAW / N-RAW 含 Open Gate）
  将 proxy 重路由至 slot 2；每条失败路径均不动
  原厂 Slot-1 proxy。单流编码器在所有模式下仅主槽。
- **Backup：无效。** 菜单仅存储选择；录制保持原厂
  单槽。MOVFS 异步 tee（Tier C）已跳过（最终）：
  无定义的双生状态机，猜测有损坏主文件之险。

## 播放（视频）

- `PT[0x69E]` "Delete from both slots (video)" 与
  `PT[0x626]` "Dual-format recording PB slot (video)"
  （`pid0x263` 重定位，13→15 行 @`0x40993800`）。
- 播放 twin 门限 1–4 加四个跨槽 MP4 resolver。
- **Gate 5 已跳过（最终）：** 照片槽位偏好过滤器无
  视频对槽位；`PT[0x626]`/DSID `0x06001E21` 已存储
  并显示，过滤器本身保持原厂照片逻辑。
