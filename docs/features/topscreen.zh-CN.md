<p align="right"><a href="topscreen.md">English</a> | <b>简体中文</b></p>

# `zf-topscreen` — 肩屏自定义显示（电量 % / 连拍速度 / 剩余张数）

- **模块文件：** `FENESTRA/zf-topscreen.wlm`（`id = zf-topscreen`）
- **DRAM 空洞：** `0x4127E000..0x4127EFFF`（`4 KiB`）
- **持久化：** `/FENESTRA/zftb.sel`
- **测试状态：** 🟢 **已在 Nikon Zf C 3.01 真机验证**（拍照/视频模式与开关机持久化）。

---

## 模式说明（`Top display` 菜单）

仅替换机身顶部两位数码管肩屏（原厂显示光圈），不改动后屏 LCD、EVF 或 HDMI 输出：

| 模式 | 肩屏显示内容 | 示例 |
|---|---|---|
| `Battery %` *（默认）* | 电池电量百分比（`FL` = 100%） | `84`、`FL` |
| `Burst speed` | 当前释放模式连拍帧率；自拍倒计时闪烁显示 | `7.8`、`14`、`30` |
| `Shots left (K)` | 卡内剩余可拍张数（千张）；半按快门时显示缓存余量 | `1.2`、`12`、`43` |
| `Aperture (stock)` | 恢复原厂光圈显示 | `5.6` |

<p align="center"><img src="../images/zf-top-display-84.webp" width="320" alt="Nikon Zf 肩屏显示 84（zf-topscreen）"></p>
