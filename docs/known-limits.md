<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known Limits & Hardware Status

`zf-mods` `03.01.01` / `03.01.00` alternating (`B-HWFIX4-r1`) is experimental firmware research. Review every limitation below before installing anything on a camera. Evidence labels are kept separate: source, static, QEMU, hardware, update admission, installation. No package in this repository is certified for flashing.

## Verification status for `03.01.01` / `03.01.00` (`B-HWFIX4-r1`, honest)

- **Static & library:** `1,051` patches across `22` features in `library.json` (`0` cross-lane overlaps, `0` intra-lane duplicate writes, `0` discarded strings in the binary; `20-dual-slot`, `24-black-level`, and redundant `25-video-orientation` removed completely). `verify.py` and `validation/run_all_validations.py` (`38/38`) PASS on Reference Mod EG `90377ec001f126674f568772ea582b1a7848bffbae3edcaf3d11cfb8b2119206` / Mod Update Package `370ade55d1c2062e58e3a73415317a5b336d5c133b2201a9a450f9a47625c906` (`03.01.01`) and Alternating Mod EG `236d50df78c07e994c1061676222533fe4d8bc27c8d65bcb508a67a130539d58` / Package `3c5e18bf4ff0b187e36418704f9cdd81df410a6721814443b7452dcf96e4031f` (`03.01.00`). Unit tests OK. Incorporates fixes for all 8 physical-camera defects observed on `B-HWFIX3-r1` (`03.01.01`): wide crops `2.39:1` & `65:24` ISP/DMA/SAPP parity, `Video file type` prologue & dynamic Log badges, 100% stock `Custom Setting Menu`, regular text-only Photo-style `C15/C30 speeds`, 5-option `H+ fps` (`[frames]11` `Standard (14-bit)` + `14..17 fps`) with `H+`-only 12/14-bit `RawAdBits` and Zf 6-mode `RSF` (`fn61`/`fn88`), `Pixel shift merge` `0x6C6` physical `OK` + 5 engine fixes, minimal 81-byte always-on `Focal length display`, default-ON `Battery percentage` HUD across Photo/Movie LV & `ON->OFF->ON`, and custom `OG`/`O★` + `[DX]` badges on `DX 3:2`.
- **QEMU:** multi-state QEMU gates pass on `B-HWFIX4-r1`.
- **Hardware / admission / installation:** `03.01.01` / `03.01.00` (`B-HWFIX4-r1`) has **not** yet been camera-tested on physical hardware. Earlier camera runs (`03.01.03`, `03.01.05`, `03.01.06`, and `B-HWFIX3-r1` `03.01.01`) drove the `B-HWFIX4-r1` fixes above. QEMU does not qualify recording, sensor timing, card bandwidth, camera update admission or flashing. Older artifacts' results do not transfer.

## Known limits (`03.01.01` / `03.01.00`, `B-HWFIX4-r1`)

1. **DX Open Gate `hw196` window unverified.** The DX window register write is unwritten and `plan.aux`/`meta` are not cloned — main DX32 hardware check.
2. **FHD Open Gate rows removed.** FHD OG rows were deleted (`0x6155–59` unused).
3. **Shutter sound Tier-1 fixed `A:\SHUTTER.WAV`.** Reads `A:\SHUTTER.WAV` (`<= 64 KiB` 48 kHz 16-bit stereo PCM via the lazy-loader pool-0 `64 KiB` fix); `"All shutter modes"` behaves as default C15/C30 until a mechanical release hook is proven.
4. **Split-word library records (deviation).** `997` split-word `.text` records remain in the library because padding was blocked by neighbouring-feature bytes. The build output is byte-identical regardless; flagged for a future minimality pass.
5. **Not yet camera-tested on physical hardware.** `03.01.01` / `03.01.00` (`B-HWFIX4-r1`) passes static audits, `verify.py`, `validation/run_all_validations.py` (`38/38`), unit tests, and multi-state QEMU gates, and is not yet camera-tested on physical hardware.

## Card modules

Fenestra `.wlm` modules (topscreen, afmodels, demo, hello) are separate card modules, not baked features. `zf-battery.wlm` is retired (`22-battery` is native in firmware), and `29-focal-length` (`Focal length display`) is also native in firmware. Use a clean card without `/FENESTRA/*.wlm` (power-cycle) before any separately authorized firmware update. Copy with `COPYFILE_DISABLE=1`, remove AppleDouble (`._*`) files, hash-verify on card, `sync` and eject; staging is not installation evidence.
