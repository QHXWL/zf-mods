<p align="right"><b>English</b> | <a href="how-it-works.zh-CN.md">简体中文</a></p>

# How `zf-mods` Works

All 11 modules in `zf-mods` are card-loaded [Fenestra](https://github.com/WonderLantern/Fenestra) (`.wlm`) modules for the **Nikon Zf (firmware C 3.01)**. None of them modify the camera's flash firmware image on disk: every module loads from `FENESTRA/<id>.wlm` on an exFAT memory card at boot, verifies exact stock instruction and pointer preimages, stages its runtime payload into unused DRAM, and cleanly returns the camera to stock behaviour when disabled or removed.

---

## 1. Runtime Memory Architecture & Safety Guards

On the Nikon Zf C 3.01, the camera's main RTOS `.text` (`0x40200000..0x41646FFF`) is copied into DRAM at boot and mapped read-only/executable (`AP=RO, PXN=0`), while `.rodata` (`0x41647000+`) remains read-only XIP in SPI-NOR flash and `.data` (`0x0A02808000..0x0A02BC5FFF`) is writable DRAM.

- **Zero-reflash DRAM patching:** Each module translates target `.text` VAs to their writable linear DRAM physical alias (`AT S1E1R` -> `0x0A15xxxxxx+`), verifies every stock preimage before writing, cleans D-cache, and invalidates I-cache.
- **No XIP `.rodata` or RO-guard writes:** Shared read-only ROM tables (menus, `i`-menu widgets, PTP maps) are cloned into DRAM once and repointed via `.text`/`.data` references. The RTOS MMU RO-guard window (`0x0A02BC6000..0x0A02BC9000`) is never touched.
- **Zero FP/SIMD & zero relocations:** Every EL0 module and EL1 cave is compiled with `-mgeneral-regs-only -mstrict-align -fpie` and audited with Capstone to guarantee `relocations = 0`, `entry_abi = 1`, and zero FP/SIMD instructions.
- **Idle-gated installation & persistence:** Modules wait until `MOVIE_WORK == 0 && CAPTURE_WORK == 0` before patching, and persist user choices atomically in `/FENESTRA/<4char>.sel` (plus SNOR `0x02000E25` for N-RAW quality tier).

---

## 2. Disjoint DRAM Cave Map & Multi-Module Composition

All 11 modules occupy strictly non-overlapping DRAM cave slices and can be loaded in any subset and any discovery order:

| DRAM Cave Range | Size | Owner | Notes |
|---|---:|---|---|
| `0x41267000..0x4126BFFF` | `20 KiB` | `zf-burst` | High-speed RAW burst & pre-capture (Cave A + Cave B at `0x41274000..0x41276FFF`) |
| `0x4127C000..0x4127CFFF` | `4 KiB` | `zf-battery` | Live View / EVF / HDMI battery percentage HUD pre-render stub |
| `0x4127E000..0x4127EFFF` | `4 KiB` | `zf-topscreen` | Top segment display replacement (`Battery %`, `Burst speed`, `Shots left`) |
| `0x41280000..0x4128BFFF` | `48 KiB` | `zf-crop` | APS-H (`HX`), M43 (`MX`), and CX (`CX`) still crop modes |
| `0x4128C000..0x4128FFFF` | `16 KiB` | Shared `ZfVidHub` | Cloned shared video menu/`i`-menu/PTP tables + ordered playback dispatchers |
| `0x41290000..0x41293FFF` | `16 KiB` | Shared `zf_raw_og_common` | Shared RAW + 4K/6K Open Gate sensor/ISP/BE/playback pipeline (`zf-nraw` + `zf-prores-raw`) |
| `0x41294000..0x41296FFF` | `12 KiB` | `zf-prores` | ProRes 422 4-tier compression, 9 native modes, anchor-hold grade latch |
| `0x41297000..0x4129EFFF` | `32 KiB` | `zf-prores-raw` | ProRes RAW (`aprn`/`aprh`), 9 native modes incl. 4K 3:2 Open Gate |
| `0x4129F000..0x412BDFFF` | `124 KiB` | `zf-nraw` | 15 simultaneous N-RAW modes (6K OG, 6K 16:9, 4K OG, 4K FX/DX) + 4-tier Subpage `0x4D` |
| `0x412BE000..0x412C7FFF` | `40 KiB` | `zf-log` | Unified S-Log3 & Log3G10 ISP pipeline + View Assist + per-clip Playback + icons |
| `0x412C8000..0x412CBFFF` | `16 KiB` | `zf-anamorphic` | 1.25x–2.00x anamorphic desqueeze (16:9 + 3:2 Open Gate) + optional SAR tagging |
| *(No DRAM cave)* | `0 B` | `zf-overheat`, `zf-focus-spoof` | Direct DRAM threshold table / two-instruction LV gear patches only |

### Shared Hub & Dynamic `B`-Chaining
- **`ZfVidHub` (`0x4128C000`):** Initialized once via a livelock-free 5-party Burns-Lamport lock by whichever video/log/anamorphic module boots first. Clones 18 shared ROM tables into DRAM so each codec module owns disjoint rows, rebuilds PTP `0xD0A0` deterministically, and owns the ordered playback prologues (`0x40714EF4`, `0x407E94B8`) so **3:2 Open Gate runs before Anamorphic Desqueeze** in every load order.
- **Dynamic `B`-Chains (`0x40338EE8`, `0x40338A1C`, `0x40338AEC`):** Serialized via a Burns-Lamport lock in `ZfVidHub` so custom text and PNG icon lookup tables compose across `zf-nraw`, `zf-prores-raw`, `zf-prores`, `zf-log`, `zf-crop`, and `zf-burst` in any order, and disabling a module leaves the chain intact as a transparent pass-through.

---

## 3. Why `zf-log` and `zf-anamorphic` Are Standalone Modules

During design, we evaluated embedding Log curves (`Log3G10`/`S-Log3`) and Anamorphic Desqueeze inside the codec modules versus shipping them as standalone `.wlm` modules coordinated through `ZfVidHub`:

- **`zf-log.wlm` (Standalone + Unified View Assist):**
  - Nikon's ISP color pipeline (`M1`, `RGB_LUT1`, `NLG_GAMMA`, `M2`, `CPXS`), View Assist (`0x402D9FE4`/`0x402DA23C`), `NCTG` metadata writers, and QuickTime `udta/meta` hooks have **zero hook overlap** with `zf-prores`, `zf-prores-raw`, or `zf-nraw`.
  - Keeping `zf-log` standalone lets users shoot **built-in H.265 + Log3G10/S-Log3** without loading RAW/ProRes modules, or shoot **N-RAW / ProRes with stock N-Log** without loading `zf-log`, while working seamlessly across all 4 codecs when loaded together.
  - Unifying View Assist and per-clip Playback inside `zf-log.wlm` prevents LUT drift and eliminates separate View Assist modules.
- **`zf-anamorphic.wlm` (Standalone + `ZfVidHub` Composition):**
  - 9 of 11 desqueeze hook groups are completely exclusive to viewport/AF/touch scaling; the 2 shared playback sites (`0x40714EF4`, `0x407E94B8`) are arbitrated via `ZfVidHub` callbacks.
  - Reading `ZfVidHub.hdr.og_kind` dynamically gives automatic **3:2 Open Gate x Anamorphic** aspect composition when paired with `zf-nraw` or `zf-prores-raw`, while still working standalone on stock H.265/H.264 with only a `3.3 KiB` cave footprint.
