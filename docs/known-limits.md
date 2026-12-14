<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known Limits & Hardware Status

`zf-mods` `03.01.01` / `03.01.00` alternating (`B-HWFIX5-r1`) is experimental firmware research. Review every limitation below before installing anything on a camera. Evidence labels are kept separate: source, static, QEMU, hardware, update admission, installation. No package in this repository is certified for flashing.

## Verification status for `03.01.01` / `03.01.00` (`B-HWFIX5-r1`, honest)

- **Static & library:** `1,530` patches across `22` features in `library.json` (`0` cross-lane overlaps, `0` intra-lane duplicate writes, `0` discarded strings in the binary; `20-dual-slot`, `24-black-level`, and redundant `25-video-orientation` removed completely). `verify.py` and `validation/run_all_validations.py` (`61/61`) PASS on Reference Mod EG `72acfe5e1b7d701ea854d9e5b2e31152ebe7bc897b7dbe2e46da68280dffae39` / Mod Update Package `dd691b07f6cc4c7a78d06524752dea6ac90ccf78ba14e4e0d57f683603f195fe` (`03.01.01`) and Alternating Mod EG `c1158cc9981accb3811c52d0d545855070ea82e86d66b43b5e64e8e9b86673d2` / Package `3f0891cc2a096be1c30576411b4e940696756a77b08d5c586624494a5c9f0e71` (`03.01.00`). Unit tests OK. Incorporates fixes for all 10 physical-camera defects observed on `B-HWFIX4-r1` (`03.01.00`): `C20`/`C25` logos, `C15`–`C30` RAW/quality/size unlock, `H+ 14–17 fps` flicker-reduction grey-out & auto-off, un-stretched Photo `4:3` LV/playback, EVF 8-tile crop `i`-Menu, Video `i`-Menu `ft=5`/`ft=7`/lane-6 MMU `.text` RO-write, the full Open Gate pipeline (`6K30` `P★/P` vs `O★/OG`, 1-byte SNOR `0x06000E65`, `ft=2/3` `12 -> 15` and `ft=4` `9 -> 12` modes), Pixel Shift merge on real Zf `MN 0x0054=(0,0)` NEFs + `0x0332` live refresh, endless electronic shutter sound (`RawAdBits` is `H+` only), and the `Focal length display` Setup toggle above `Battery info` (default ON).
- **QEMU:** boot gates pass on both versions; Wave-3 visual/runtime suites cover stills, burst, deflicker, pixel shift, Photo `4:3`/wide crops/EVF 8-tile crop `i`-Menu, Video `i`-Menu/Quick Menu/Open Gate/`6K30` logos, and the focal toggle/battery HUD/CSM/localization. The HW5-only Movie `[APPLV]` regression found by the harness is fixed (`0x40972A90`) with a permanent validator assertion.
- **Hardware / admission / installation:** `03.01.01` / `03.01.00` (`B-HWFIX5-r1`) has **not** yet been camera-tested on physical hardware. Earlier camera runs (`03.01.03`, `03.01.05`, `03.01.06`, `B-HWFIX3-r1` `03.01.01`, and `B-HWFIX4-r1` `03.01.00`) drove the `B-HWFIX5-r1` fixes above. QEMU does not qualify recording, sensor timing, card bandwidth, camera update admission or flashing. Older artifacts' results do not transfer.

## Known limits (`03.01.01` / `03.01.00`, `B-HWFIX5-r1`)

1. **DX Open Gate `hw196` window unverified.** The DX window register write is unwritten and `plan.aux`/`meta` are not cloned — main DX32 hardware check.
2. **FHD Open Gate rows removed.** FHD OG rows were deleted (`0x6155–59` unused).
3. **Shutter sound Tier-1 fixed `A:\SHUTTER.WAV`.** Reads `A:\SHUTTER.WAV` (`<= 64 KiB` 48 kHz 16-bit stereo PCM via the lazy-loader pool-0 `64 KiB` fix); `"All shutter modes"` behaves as default C15/C30 until a mechanical release hook is proven.
4. **Split-word library records (deviation).** `979` split-word `.text` records remain in the library because padding was blocked by neighbouring-feature bytes. The build output is byte-identical regardless; flagged for a future minimality pass.
5. **`C15`/`C30` now record 14-bit.** The `H+`-only `RawAdBits` contract forces every non-`H+` mode to 14-bit, so `C15`/`C30` no longer use Nikon's stock 12-bit HSFC default. This is the deliberate trade-off that removes the endless electronic-shutter-sound trigger.
6. **Not yet camera-tested on physical hardware.** `03.01.01` / `03.01.00` (`B-HWFIX5-r1`) passes static audits, `verify.py`, `validation/run_all_validations.py` (`61/61`), unit tests, and multi-state QEMU gates, and is not yet camera-tested on physical hardware.

## Card modules

Fenestra `.wlm` modules (topscreen, afmodels, demo, hello) are separate card modules, not baked features. `zf-battery.wlm` is retired (`22-battery` is native in firmware), and `29-focal-length` (`Focal length display`) is also native in firmware. Use a clean card without `/FENESTRA/*.wlm` (power-cycle) before any separately authorized firmware update. Copy with `COPYFILE_DISABLE=1`, remove AppleDouble (`._*`) files, hash-verify on card, `sync` and eject; staging is not installation evidence.
