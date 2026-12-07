<p align="right"><b>English</b> | <a href="prores.zh-CN.md">简体中文</a></p>

# `zf-prores` — Apple ProRes 422 (4-Tier + 9 Native Modes)

- **Module file:** `FENESTRA/zf-prores.wlm` (`id = zf-prores`)
- **DRAM cave:** `0x41294000..0x41296FFF` (`12 KiB`, plus shared `ZfVidHub` `0x4128C000`)
- **Persistence:** `/FENESTRA/zfpr.sel`
- **Status:** 🟡 Emulator-verified (`zf-qemu`, 5/5 unit tests; real-camera ProRes recording verification pending).

---

## 1. Native Video Format & 9 Built-In Modes

Unlocks **ProRes 422 10-bit (MOV)** (`ft=4`, row `0x3034`) across Nikon's native **Video file type**, **Frame size/frame rate**, **`i`-Menu (`0xAC`, 9 tiles)**, **DISP**, and **PTP `0xD0A0`**:
- **UHD `3840x2160`:** `60p` (DX), `50p` (DX), `30p` (FX/DX), `25p` (FX/DX), `24p` (FX/DX)
- **FHD `1920x1080`:** `120p` (FX), `100p` (FX), `60p` (FX/DX), `50p` (FX/DX)
- **Tone modes:** SDR (`0x2F76`) and N-Log (`0x2F77`, automatically upgraded to S-Log3 / Log3G10 when `zf-log` is loaded).
- **Icons:** Reuses stock in-body ProRes 422 icons (`0x0A62`/`0x0A63`) — zero custom PNGs needed.
- **IMBS Mode-2 UHD ring resize:** Resizes UHD ProRes ring (`180 -> 140` frames) so UHD fits Zf DRAM plans cleanly.

---

## 2. 4-Tier Compression Switch (Fenestra Plugin Menu Only)

Compression tier is selected in Fenestra's **ProRes 422** menu (native Subpage `0x4D` is intentionally left untouched for `zf-nraw`):

| Tier | Profile | MOV FourCC | 4K 30p Target Bitrate | Notes |
|---:|---|---|---|---|
| `0` | **HQ** *(default)* | `apch` | `~1,028 Mbps` (`~128 MB/s`) | Highest quality |
| `1` | **422** | `apcn` | `~687 Mbps` (`~86 MB/s`) | Standard production |
| `2` | **LT** | `apcs` | `~476 Mbps` (`~60 MB/s`) | V90 UHS-II SD card friendly |
| `3` | **Proxy** | `apco` | `~210 Mbps` (`~26 MB/s`) | Extended recording time |

An **anchor-hold grade latch** locks the active tier at recording start (`0x40D21F24`) with D-cache coherency (`dc cvau; dsb ish`), guaranteeing `.MOV` `stsd` headers and playback labels always match the hardware encoder even if the menu changes mid-recording.
