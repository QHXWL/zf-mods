<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known Limits & Hardware Status

`zf-mods` `03.01.01` / `03.01.00` alternating (`B-HWFIX3-r1`) is experimental firmware research. Review every limitation below before installing anything on a camera. Evidence labels are kept separate: source, static, QEMU, hardware, update admission, installation. No package in this repository is certified for flashing.

## Verification status for `03.01.01` (`B-HWFIX3-r1`, honest)

- **Static & library:** `922` patches across `23` features in `library.json` (`0` discarded strings in the binary, all orphaned base caves cleaned up; `20-dual-slot` and `24-black-level` removed completely). `verify.py` PASS on Reference Mod EG `5a138b27c84c5baa741e0b2738d2fdcbadcfb191ca594e83212851d6f831f376` and Mod Update Package `7ed522b26085e8f43f055d2858438055aa1ba36b6ca8dbb054deea9a94b4889b` (alternating `03.01.00` EG `1eac05e2b7a1cb08f2804f32ec3ed7f51c77c6304fb77e5f5fcd8cdfb83f1ca3`). Unit tests OK (including alternating version resolution and absent discarded features). Static audits PASS, incorporating root-cause fixes for the `03.01.06` camera blackscreen (`22-battery` `lane4_tick.S` 64-bit pointer truncation & caller-saved register clobbers; `12-open-gate` `0x06000E65` SNOR video deadlock, N-RAW 6K OG `jt5` `10/12`, ProRes RAW ring `0x24F8AC00`, AF family `w0` save; removal of invalid Z6III `0x2830` SPI writes).
- **QEMU:** multi-state QEMU gates pass on `03.01.01` (`B-HWFIX3-r1`).
- **Hardware / admission / installation:** `03.01.01` (`B-HWFIX3-r1`) has **not** yet been camera-tested on physical hardware. Earlier camera issues (`03.01.03` and `03.01.06`) drove the `B-HWFIX3-r1` fixes above. QEMU does not qualify recording, sensor timing, card bandwidth, camera update admission or flashing. Older artifacts' results do not transfer.

## Known limits (`03.01.01` / `03.01.00`, `B-HWFIX3-r1`)

1. **DX Open Gate `hw196` window unverified.** The DX window register write is unwritten and `plan.aux`/`meta` are not cloned — main DX32 hardware check.
2. **FHD Open Gate rows removed.** FHD OG rows were deleted (`0x6155–59` unused).
3. **Shutter sound Tier-1 fixed `A:\SHUTTER.WAV`.** Reads `A:\SHUTTER.WAV` (`<= 64 KiB` 48 kHz 16-bit stereo PCM via the lazy-loader pool-0 `64 KiB` fix); `"All shutter modes"` behaves as default C15/C30 until a mechanical release hook is proven.
4. **Split-word library records (deviation).** `989` split-word `.text` records remain in the library because padding was blocked by neighbouring-feature bytes. The build output is byte-identical regardless; flagged for a future minimality pass.
5. **Not yet camera-tested on physical hardware.** `03.01.01` passes static audits, `verify.py`, unit tests, and multi-state QEMU gates, and is not yet camera-tested on physical hardware.

## Card modules

Fenestra `.wlm` modules (topscreen, afmodels, demo, hello) are separate card modules, not baked features. `zf-battery.wlm` is retired (`22-battery` is native in firmware), and `29-focal-length` (`Focal length display`) is also native in firmware. Use a clean card without `/FENESTRA/*.wlm` (power-cycle) before any separately authorized firmware update. Copy with `COPYFILE_DISABLE=1`, remove AppleDouble (`._*`) files, hash-verify on card, `sync` and eject; staging is not installation evidence.
