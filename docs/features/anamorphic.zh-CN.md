<p align="right"><a href="anamorphic.md">English</a> | <b>简体中文</b></p>

# 变形宽银幕去挤压（desqueeze）

- **库功能：** `21-desqueeze` — "Anamorphic desqueeze"
  （`tools/firmware/library/`）
- **固件：** 03.01.01 / 03.01.00 交替版（`B-HWFIX4-r1`），
  参考 EG SHA-256 `90377ec0…206`
- **状态：** desqueeze 修复已在固件中实现（lane 6 F2：
  21-A/21-B/21-C）。静态验证通过；真机 EVF/LCD/HDMI
  仍待验证。

## 03.01.01 / 03.01.00 固件修复

- **互质 SAR 对（21-A）：** EXTENDED_SAR 分子映射
  {125→5, 130→13, 133→133, 150→3, 160→8, 180→9, 200→2}
  与分母映射 {5→4, 13→10, 133→100, 3→2, 8→5, 9→5, 2→1}
  于 `0x409B4C80/88`，读取共享原厂表 `0x409B5000`
  （共享表本身未改；ProRes `pasp` 仍用 `dq_num/100`）。
- **导航守卫（21-B）：** `dq_nav_rect_hook` 于 `0x409B4870`
  现先校验 `[0x0A03E5C3F8]==1`（movie）再应用 desqueeze
  矩形；否则返回原厂 `w0=0` 且矩形不动。
- **星/普通对与 LV 守卫（21-C 区域）：** 14-A 守卫与 LV
  星/普通对同 lane 落地；一个星 hook（`0x40425DC4`）
  因 VA 过期已跳过。
- 拼写修复：`0x409B617E` 处 `'Q'→'q'`（已修正 VA；
  dossier 的 `0x409B6180` 实为其后 `'u'`）。

## 模块区别

- 独立 `zf-anamorphic.wlm` 卡模块仍存在于
  `modules/zf-anamorphic/`（Fenestra 菜单、
  `/FENESTRA/zfdq.sel`、`ZfVidHub` 排序）。那是**独立
  模块谱系**，非上述固件路径。
- 不得将模块菜单/持久化主张移至 03.01.01 / 03.01.00 固件，
  未经硬件检查不得同时加载两套 desqueeze 实现。

<p align="center"><img src="../images/anamorphic-plugin-menu.png" width="460" alt="变形模块菜单（模块谱系，非固件）"></p>
