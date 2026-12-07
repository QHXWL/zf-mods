<p align="right"><b>English</b> | <a href="anamorphic.zh-CN.md">简体中文</a></p>

# `zf-anamorphic` — Real-Time Anamorphic Desqueeze (`1.25x`–`2.00x`)

- **Module file:** `FENESTRA/zf-anamorphic.wlm` (`id = zf-anamorphic`)
- **DRAM cave:** `0x412C8000..0x412CBFFF` (`16 KiB`, payload `3,336 B`, plus shared `ZfVidHub` `0x4128C000`)
- **Persistence:** `/FENESTRA/zfdq.sel`
- **Status:** 🟡 Emulator-verified (`zf-qemu`, 2/2 host/ASan tests; real-camera EVF/LCD/HDMI verification pending).

---

## 1. Controls & 3:2 Open Gate Composition

Select ratio in Fenestra's **Anamorphic** page (`Ratio`: `Off`, `1.25x`, `1.30x`, `1.33x`, `1.50x`, `1.60x`, `1.80x`, `2.00x`; `File Aspect Tag`: `Off` / `On`). Active only in Movie Live View (`0x1F8C == 1`) and Movie Playback.

`zf-anamorphic` reads `ZfVidHub.hdr.og_kind` (`0x4128C020`) dynamically so 3:2 Open Gate modes from `zf-nraw` or `zf-prores-raw` squeeze from the full `1024x682` 3:2 canvas rather than assuming 16:9:

| Ratio | 16:9 Source -> LCD Rect (DAR) | 3:2 Open Gate Source -> LCD Rect (DAR) |
|---|---|---|
| `Off` (`1.00x`) | `1024x576` (`1.78:1`) | `1024x682` (`1.50:1`) |
| `1.25x` | `1024x460` (`2.22:1`) | `1024x546` (`1.88:1`) |
| `1.30x` | `1024x444` (`2.31:1`) | `1024x524` (`1.95:1`) |
| `1.33x` | `1024x434` (`2.36:1`) | `1024x512` (`2.00:1`) |
| `1.50x` | `1024x384` (`2.67:1`) | `1024x454` (`2.25:1`) |
| `1.60x` | `1024x360` (`2.84:1`) | `1024x426` (`2.40:1`) |
| `1.80x` | `1024x320` (`3.20:1`) | `1024x378` (`2.70:1`) |
| `2.00x` | `1024x288` (`3.56:1`) | `1024x340` (`3.01:1`) |

---

## 2. Overlays, Playback & Optional File Tagging

- **AF, touch & navigator alignment:** Scales AF rectangles, touch-AF hit coordinates, and magnified navigator inset to match the active letterboxed rect across Rear LCD, EVF, and HDMI.
- **Ordered Playback (`ZfVidHub`):** Registers `dq_pb_fit_cb` (`0x4128C050`) and `dq_pb_prev_cb` (`0x4128C060`) on `ZfVidHub` so **3:2 Open Gate runs first and Anamorphic Desqueeze runs second** in every SD load order.
- **Optional File Aspect Tag (`Off` by default):** When enabled, writes QuickTime `pasp` (`hSpacing:100`) on ProRes 422 / ProRes RAW `.MOV` and H.265 VUI `EXTENDED_SAR` (`num:100`) on H.265 clips.
