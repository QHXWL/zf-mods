<p align="right"><b>English</b> | <a href="nraw.zh-CN.md">简体中文</a></p>

# `zf-nraw` — 12-bit N-RAW (`.NEV`), 4K/6K Open Gate & 4-Tier Quality

- **Module file:** `FENESTRA/zf-nraw.wlm` (`id = zf-nraw`)
- **DRAM cave:** `0x4129F000..0x412BDFFF` (`124 KiB`, plus shared `ZfVidHub` `0x4128C000` & `zf_raw_og_common` `0x41290000`)
- **Persistence:** Native SNOR carrier `0x02000E25` + `/FENESTRA/zfnr.sel`
- **Status:** 🟡 Emulator-verified (`zf-qemu`, 10/10 unit tests). *Underlying 4.0K FX/DX and 4K 3:2 Open Gate pipelines are derived from prior hardware-tested Zf C 3.01 pipelines; 6K 3:2 Open Gate, 6K 16:9, and standalone `.wlm` runtime packaging await real-camera verification.*

---

## 1. Simultaneous 15-Mode Matrix (Zero Sub-Mode Toggle)

All 5 N-RAW resolution/aspect families appear simultaneously in Nikon's native **Video file type**, **Frame size/frame rate**, **15-tile `i`-Menu (`0xAD`)**, **DISP strip**, and **PTP `0xD0A0`**:

| Rows | `E53` | Resolution (Active / Coded) | Rates | Quality Tiers (`bpp`) | Verification |
|---|---|---|---|---|---|
| `0x300B..0x300D` | `2` | **6K 3:2 Open Gate** (`6048x4032` / `6060x4040`) | 30p, 25p, 24p | High **`2.5` (clamped)** / Fine `2.0` / Normal `1.5` / Basic `1.0` | Emulator-verified |
| `0x300E..0x3010` | `6` | **6K 16:9** (`6048x3402` / `6060x3410`) | 30p, 25p, 24p | High **`3.0` (unclamped)** / Fine `2.0` / Normal `1.5` / Basic `1.0` | Emulator-verified |
| `0x3011..0x3013` | `3` | **4K 3:2 Open Gate** (`4032x2688` / `4040x2692`) | 30p, 25p, 24p | High `3.0` / Fine `2.0` / Normal `1.5` / Basic `1.0` | Pipeline HW-derived; `.wlm` emulator-verified |
| `0x3014..0x3016` | `4` | **4.0K FX 16:9** (`4032x2268` / `4040x2276`) | 30p, 25p, 24p | High `3.0` / Fine `2.0` / Normal `1.5` / Basic `1.0` | Pipeline HW-derived; `.wlm` emulator-verified |
| `0x3019..0x301B` | `5` | **4.0K DX 16:9** (`3984x2240` / `3996x2248`) | 30p, 25p, 24p | High `3.0` / Fine `2.0` / Normal `1.5` / Basic `1.0` | Pipeline HW-derived; `.wlm` emulator-verified |

---

## 2. Native 4-Tier Video Quality Menu (Subpage `0x4D`)

- Appears natively inside Nikon's Video Shooting Menu (`Video quality (N-RAW)`, row `0x3030`) **strictly when `Video file type == N-RAW (6)`** (hidden under H.265, H.264, ProRes 422, and ProRes RAW).
- Offers **High**, **Fine**, **Normal**, and **Basic** with `HIGH` / `FINE` / `NORM` / `BASC` summary badges, synced live with the Fenestra menu and `/FENESTRA/zfnr.sel`.
- On **6K 3:2 Open Gate (`E53=2`)**, High is capped at `2.5 bpp` (`7,651,840 B`) to stay safely inside the `7,762,432 B` IMBS `0x4F` frame slot; on **6K 16:9 (`E53=6`)**, High stays unclamped at `3.0 bpp` (`7,750,656 B`).

---

## 3. Icons, Tone Mode & Composition

- **Icons:** Reuses stock in-body N-RAW file-type icons (`0x15D1`/`0x15D2`) and adds 72 custom virtual PNG icons (`0x7150..0x7197`: `72x36` menu, `64x32` LV OSD, `68x36` `i`-Menu) via `B`-chained `0x40338A1C`/`0x40338AEC`.
- **Coexistence:** Shares `zf_raw_og_common` idempotently with `zf-prores-raw`, works with `zf-log` (Tone Mode row `0x3002`, 12-bit `.NEV` preserves `NCTG 0x26=2` while the 8-bit `.MP4` proxy gets Log3G10/S-Log3), and publishes `og_kind` (`3` / `6`) to `ZfVidHub` so `zf-anamorphic` automatically applies 3:2 Open Gate desqueeze in Live View and Playback.
