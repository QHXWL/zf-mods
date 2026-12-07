<p align="right"><b>English</b> | <a href="topscreen.zh-CN.md">简体中文</a></p>

# `zf-topscreen` — Top Display Battery %, Burst Speed & Shots Left

- **Module file:** `FENESTRA/zf-topscreen.wlm` (`id = zf-topscreen`)
- **DRAM cave:** `0x4127E000..0x4127EFFF` (`4 KiB`)
- **Persistence:** `/FENESTRA/zftb.sel`
- **Status:** 🟢 **Real-hardware verified** on Nikon Zf C 3.01 (photo & movie modes, power-cycle persistence).

---

## Modes (`Top display` menu)

Replaces the Zf's two-digit top segment display (normally aperture) without altering Rear LCD, EVF, or HDMI:

| Mode | What the top display shows | Example |
|---|---|---|
| `Battery %` *(default)* | Battery percentage (`FL` = 100%) | `84`, `FL` |
| `Burst speed` | Active release mode fps; flashing self-timer delay | `7.8`, `14`, `30` |
| `Shots left (K)` | Remaining shots in thousands; buffer count on half-press | `1.2`, `12`, `43` |
| `Aperture (stock)` | Stock aperture readout | `5.6` |

<p align="center"><img src="../images/zf-top-display-84.webp" width="320" alt="Nikon Zf top display showing 84 with zf-topscreen"></p>
