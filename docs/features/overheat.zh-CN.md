<p align="right"><a href="overheat.md">English</a> | <b>简体中文</b></p>

# `zf-overheat` — 统一 80 °C 机身温控上限（保留电池保护）

- **模块文件：** `FENESTRA/zf-overheat.wlm`（`id = zf-overheat`）
- **DRAM 空洞：** 无（`0 B` — 仅修改实时 DRAM 温控阈值表）
- **持久化：** `/FENESTRA/zfoh.sel`
- **测试状态：** 🟡 模拟器与主机测试通过（真机实测尚待完成）。

---

## 模式说明（`Overheat 80C` 菜单）

**绝不关闭**过热保护：原厂高温警告图标（`SZ >= 64.69 °C`）、30 秒关机倒计时、自动停录/关机以及 **70 °C 锂电池防热失控保护** 100% 保持原厂启用。

| 模式 | 机身设定菜单 = `标准` | 机身设定菜单 = `高` |
|---|---|---|
| `Off (Stock)` | 原厂（`SZ 68 °C`、`MAIN 84.4 °C`、`WiFi 73.5 °C`） | 原厂（`SZ 73 °C`、`MAIN 84.4 °C`、`WiFi 73.5 °C`） |
| `High: 80C Limit` *（默认）* | 原厂（`SZ 68 °C`） | **80 °C 上限**（`SZ 80.0 °C`、`MAIN 79.8 °C`、`WiFi 79.8 °C`） |
| `All: 80C Limit` | **80 °C 上限**（`SZ 80.0 °C`、`MAIN 79.8 °C`、`WiFi 79.8 °C`） | **80 °C 上限**（`SZ 80.0 °C`、`MAIN 79.8 °C`、`WiFi 79.8 °C`） |
