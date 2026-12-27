<p align="right"><b>English</b></p>

# zf-topscreen compatibility matrix

<p align="center"><img src="../../../docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../../README.md#read-before-you-start)**

Target: Nikon Zf C 3.01 top display. This document separates **source/host-test behaviour** from
camera or QEMU runtime evidence. The matrix below is host-test behaviour; an older
file was run in QEMU on 8 December 2026.
The host suite in `tests/test_display.c` exercises the numeric, fallback and gate rows (video
formats share the photo/movie gate rather than a per-codec test).

## Inputs the module treats as optional

| Input | Address | Meaning | If absent / invalid |
|---|---|---|---|
| Release mode #88 | `0x0A03E4A87C` | 0 S, 1 continuous/self-timer | `--` |
| Self-timer #89 | `0x0A03E4A880` | 1 self-timer | `--` |
| Continuous sub-mode #2373 | `0x0A03E5C250` | 0 CL, 1 CH (H), 2 CH+ (H+), 3 C30, 6 C15 | `--` |
| CL speed #913 | `0x0A03E4E814` | fps − 1 | `--` |
| Shutter in use #2565 | `0x0A03E5C568` | 0 mechanical, 1 EFCS, 2 electronic | `--` |
| RAW recorded #2357 | `0x0A03E5C204` | 1 NEF, 0 JPEG/HEIF | stock 14-bit display |
| Tone mode #322 | `0x0A03E4AF48` | 1 HLG | stock 14-bit display in H+ |
| Self-timer delay #906 | `0x0A03E4E7F8` | 0–3 = 2/5/10/20 s | `--` |
| RAW bit depth #156 | `0x0A03E4AB2C` | 1 14-bit, 0 12-bit | depth unknown; stock 14-bit display |
| Flicker reduction #2445 | `0x0A03E5C378` | 1 active | no cap |
| Photo/movie state | `0x0A03CD9170` | 1 movie | treated as photo (stock burst value) |
| Native release `0x06000205` (group 2) | `0x0A03E4A884` | 7 C20, 8 C25 | stock C15/C30 |
| Depth carrier `0x06000412` (final) | `0x0A03E4AB4C` | 1 14-bit, 2 12-bit, 3 Auto, 4 Sync | carrier 0/outside 1…4: fall back to #156; Sync source invalid: depth unknown |
| RAW compression `0x06000409` (Sync source) | `0x0A03E4AB28` | 1 lossless 14-bit, 3 HE* / 4 HE 12-bit | Sync depth unknown (`--` / stock burst) |
| Battery toggle `0x06000E1C` / percent source | `0x0A03E4E110` / `0x0A03C96F44` | toggle gates firmware HUD only | topscreen Battery % reads percent source regardless |
| H/H+ interval table | `0x0A02B71FD0` + 0…44 | twelve u32 ms words (3 shutter rows × 4 columns) | stock 14-bit / documented 12-bit fallback |

The module reads these only after `core.translation` returns a non-faulting PAR that maps into
`0x0A00000000..0x0A40000000`, is 4-byte aligned, and keeps the 4-byte read inside that window.
A translation failure is recorded as `UINT32_MAX`; the address is **not** passed to
`core.machine`. No firmware pointer is followed.

## Compatibility matrix

| Firmware / state | Native release item | Depth carrier | Interval table | Display (burst mode) | Notes |
|---|---|---|---|---|---|
| Stock C 3.01, no burst module | absent / 0 | absent / 0 | stock 128/144/71/89 etc. | H/H+ stock 14-bit: `7.0`, `8.2`, `6.5`, `11`, `11`, `8.3`; C15 `15`, C30 `30` | depth mode follows #156 (stock `14`); no C20/C25 |
| Fenestra v2 without native burst | absent / 0 | absent / 0 | stock | same as stock | carrier zero means "no selector", never 12-bit |
| zf-burst WLM (legacy) | absent / 0 | absent / 0 | may be 66 / 62 / 58 ms | `15` / `16` / `17` in H+ 12-bit; stock 14-bit values otherwise | uses #156 and the live table |
| Native burst candidate, 14-bit | 7/8 as selected | 1 | stock 14-bit columns | stock 14-bit: `7.0`/`8.2`/`6.5`, `11`/`11`/`8.3`; C15/C20/C25/C30 | C20/C25 need native 7/8 **and** sub-mode 6/3 |
| Native burst candidate, 12-bit | 7/8 as selected | 2 | 71 / 62 ms shadow table | H `14`, H+ `16`; C15/C20/C25/C30 | table may be unavailable; documented fallback is still H `14`, H+ `16` |
| Native burst candidate, Auto | 7/8 as selected | 3 | 71 / 62 ms in H/H+/C | 12-bit H/H+/C, 14-bit elsewhere | invalid carrier falls back to #156 |
| Native burst candidate, Sync + lossless | 7/8 as selected | 4, compression 1 | stock timing | 14-bit column (`7.0`/`11` in H/H+ mech) | depth mode `14`; live compression wins over stale #156 |
| Native burst candidate, Sync + HE/HE* | 7/8 as selected | 4, compression 4/3 | stock 12-bit timing | 12-bit stock column (`7.8`/`14` in H/H+ mech) | depth mode `12`; never the 62 ms native-shadow `16` unless the live table itself says so |
| Native burst candidate, Sync + comp unread/invalid | 7/8 as selected | 4, compression absent/other | any | stock 14-bit fallback | depth mode `--`; no stale depth substituted |
| Native C20 selected | 7 | any | any | `20` | only with sub-mode 6 (C15 slot) |
| Native C25 selected | 8 | any | any | `25` | only with sub-mode 3 (C30 slot) |
| Native item 7 + sub-mode 3 | 7 | any | any | `30` | inconsistent native pair; stock value preferred |
| Native item 8 + sub-mode 6 | 8 | any | any | `15` | inconsistent native pair; stock value preferred |
| Native item 0/other/absent | absent | any | any | `15` / `30` | no guess |
| Photo, H/H+ NEF | any | 1/2/3/4 (4 resolved via compression) | any | as above | RAW depth mode shows `12`/`14`/`--` |
| Photo, H/H+ JPEG/HEIF | any | any | 12-bit column | stock JPEG rates (`7.8`, `9.4`, `10`, `14`, `14`, `15`) | depth mode `--` (no RAW depth) |
| Photo, S/CL | any | any | any | `--` / ` 1`–` 7` | self-timer shows the delay, flashing |
| Video (N-RAW, ProRes RAW, RAW, H.265) | any | any | any | `--` | photo/movie state 1 suppresses every burst value; battery/shots still work, depth is `--` |
| Camera menu open or closed | any | any | any | unchanged | display logic ignores menu focus; no extra address is read |
| Playback | any | any | any | unchanged | panel is off on stock playback, as before |
| Missing carrier | absent / 0 | 0 | any | falls back to #156 (`0` -> 12-bit, `1` -> 14-bit); both missing -> stock 14-bit | no crash, no guessed C20/C25 |
| Invalid carrier 5…UINT32_MAX | invalid | invalid | any | ignores carrier, falls back to #156 | |
| Sync with unread/invalid compression | any | 4 | any | stock 14-bit burst fallback; depth `--` | neutral, never stale #156 |
| Invalid table pointer / unmapped table | any | any | absent | 12-bit: H `14`, H+ `16`; otherwise stock 14-bit | no read at the unmapped address |
| Table word 0 / <20 / >2000 | any | any | invalid | whole table ignored, same fallback | bounded display |
| Table word 58 / 62 / 66 (zf-burst) | any | 0/2 | custom | `17` / `16` / `15` (H+) | flicker cap applies in mech/EFCS |
| Flicker reduction active, mech/EFCS H+ | any | any | >15 fps | cap `15` | electronic shutter unaffected |
| Flicker reduction unread | any | any | any | no cap | prefer the camera's rate |

## Bounded values

- Burst display accepts `10..999` (fps × 10) after conversion; anything else is `--`.
- C modes are only `15`, `20`, `25`, `30`.
- Depth display is only `12`, `14` or `--`.
- Interval words must be `20..2000` ms; `10000 / ms` is the only derived rate.
- Shots-left and buffer formatting is unchanged and bounded to `0.0`…`99`, ` 0`…`99`.

## Build artifact

| Field | Value |
|---|---|
| File | `zf-topscreen.wlm` |
| Bytes | 13,148 |
| SHA-256 | `bdc983fcc0c8ff3a38c60cc684b4548fb1d78b26f45cd4ec8480a9e1f53c2cd0` |
| Target | `zf-c301`, ABI 1 |
| Builder | Fenestra v2 `host/build_sdk_module.py --optimize z` in Lima `zf-ubuntu`, GNU GCC 13.3.0 / GNU ld 2.42; source pins `#pragma GCC optimize ("no-inline-functions-called-once")`; second clean build byte-identical |
| Package preflight | PASS |
| Reproducible | identical SHA-256 on a second clean build |

## What is not claimed

- QEMU run of an older file on 8 December 2026, with only this module on the card: no `CALL SETUP` panic, top LCD frames/writes grow and the native menu opens. The four-module
  card is blocked by the runtime's first-worker continuation deadline (the first module in
  filename order panics, including the old `ad7767ba…` WLM and the official `demo-zf.wlm`), not by
  this module. No camera run was made for this change.
- The native burst candidate and the standalone zf-burst module are not required; the module
  degrades to stock values when either is absent.
- No NVRAM, NOR, serial number, key, or private data is read or written. Only the module's own
  DRAM cave mailbox and SEL word are written.
