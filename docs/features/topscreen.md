<p align="right"><b>English</b> | <a href="topscreen.zh-CN.md">简体中文</a></p>

# `zf-topscreen` — top display (card module)

> **Not firmware.** `zf-topscreen` is a Fenestra `.wlm` **card module**.
> It is not baked into the 03.01.01 / 03.01.00 (`B-HWFIX4-r1`) firmware package and
> has no `tools/firmware/library/` feature id (00–32). It does not come
> from a firmware menu entry; it loads from the card via Fenestra.

- **Module file:** `FENESTRA/zf-topscreen.wlm` (`id = zf-topscreen`)
- **Source:** `modules/zf-topscreen/` in this repo
- **DRAM cave:** `0x4127E000..0x4127EFFF` (`4 KiB`)
- **Persistence:** `/FENESTRA/zftb.sel`
- **Status:** Real-hardware verified on Nikon Zf C 3.01 in the module
  lineage (photo & movie modes, power-cycle persistence). Readout on
  the current firmware image is still hardware-owed.

## Modes (`Top display` menu, module menu)

Replaces the Zf's two-digit top segment display (normally aperture)
without altering Rear LCD, EVF, or HDMI:

| Mode | What the top display shows | Example |
|---|---|---|
| `Battery %` *(default)* | Battery percentage (`FL` = 100%) | `84`, `FL` |
| `Burst speed` | Active release mode fps; flashing self-timer delay | `7.8`, `14`, `30` |
| `Shots left (K)` | Remaining shots in thousands; buffer count on half-press | `1.2`, `12`, `43` |
| `Aperture (stock)` | Stock aperture readout | `5.6` |

<p align="center"><img src="../images/zf-top-display-84.webp" width="320" alt="Nikon Zf top display showing 84 with zf-topscreen"></p>

## Firmware interaction note

- Battery % on the rear LCD/EVF/HDMI is native firmware in 03.01.01 / 03.01.00
  (see [battery.md](battery.md)); this module only drives the top
  segment display.
- Burst-speed readout: firmware C15/C30 carrier bytes are
  0/1/2 (C15: 15/20/25 fps, C30: 30/25/20 fps). Any byte==1-only
  (20/25 fps) readout decode is stale; verify against
  [burst.md](burst.md) before relying on the module readout.
