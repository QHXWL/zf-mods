<p align="right"><b>English</b> | <a href="crop.zh-CN.md">简体中文</a></p>

# `zf-crop` — APS-H (`HX`), M43 (`MX`), and 1-inch (`CX`) Still Crop Modes

- **Module file:** `FENESTRA/zf-crop.wlm` (`id = zf-crop`)
- **DRAM cave:** `0x41280000..0x4128BFFF` (`48 KiB`)
- **Persistence:** `/FENESTRA/zfcr.sel`
- **Status:** 🟡 Emulator-verified (`zf-qemu`, 117 hook checks + 9 PNG tests; real-camera testing pending).

---

## 7-Row Native Image Area Matrix

Expands Nikon Zf's still Image Area menu with three end-to-end sensor-windowed crop formats (true `.NEF` RAW, JPEG, 10-bit HLG HEIF, proportional AF grids, 5-axis IBIS, EXIF 35 mm equiv, `4:3` pillarboxing, and DX crop alert):

| Image Area | Badge | Crop | Aspect | RAW (`.NEF`) | JPEG / HEIF **L** | AF Grid (Single / Wide) |
|---|---|---:|---:|---|---|---|
| **APS-H (28x19)** | **`HX`** | **`1.30x`** | `3:2` | `4672x3120` | `4656x3104` (14.5M) | `29x17` / `17x11` |
| **M43 (17x13)** | **`MX`** | **`2.00x`** | `4:3` | `2928x2200` | `2912x2184` (6.4M) | `21x15` / `11x9` |
| **CX (13x9)** | **`CX`** | **`2.68x`** | `3:2` | `2272x1520` | `2256x1504` (3.4M) | `15x9` / `9x5` |

<p align="center"><img src="../images/hx-mx-cx-badges.png" width="460" alt="Clean-room HX, MX, and CX icon badges rendered by zf-crop"></p>
