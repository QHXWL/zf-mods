# Nikon Zf C 3.01 mods — firmware 03.01.01 / 03.01.00 (B-HWFIX4-r1)

Experimental offline builder for the **Nikon Zf C 3.01** firmware. Current
release: **`03.01.01` / `03.01.00` alternating** (build `B-HWFIX4-r1`), built
by the zf-mods library (`tools/firmware/library/build.py`) straight from your
own stock `Z_f_0301.bin`. One build, every feature (`22` features in
`library.json`), no chain of earlier images. See [Building](docs/building.md),
[How it works](docs/how-it-works.md) and [Known limits](docs/known-limits.md).

> **Status: statically and QEMU-verified research build, not camera-certified.**
> `03.01.01` (`B-HWFIX4-r1`) passes static audits, `verify.py`, the 38-check
> `validation/` suite, unit tests, and multi-state QEMU gates, and is **not**
> yet camera-tested on physical hardware. No package in this repository is
> certified for flashing. Read
> [Building & returning to stock](docs/building.md#3-version-rules-and-the-way-back)
> and [Known limits](docs/known-limits.md) before
> doing anything with a camera.

This project is not affiliated with or endorsed by Nikon. Use is at your own
risk. Each feature below is evidence-labelled separately (source / static /
QEMU / hardware / admission / installation); results on one artifact do not
transfer to another.

## Current release (`03.01.01` / `03.01.00`, `B-HWFIX4-r1`)

| Artifact | SHA-256 |
| --- | --- |
| Stock package `Z_f_0301.bin` (`107,820,261 B`) | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| Stock EG `eg2110_030100.bi` (`79,144,343 B`) | `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8` |
| Reference Mod EG (`03.01.01`, `B-HWFIX4-r1`, `1,051` patches) | `90377ec001f126674f568772ea582b1a7848bffbae3edcaf3d11cfb8b2119206` |
| Mod Update Package `Z_f_0301.bin` (`03.01.01`) | `370ade55d1c2062e58e3a73415317a5b336d5c133b2201a9a450f9a47625c906` |
| Alternating Mod EG (`03.01.00`) | `236d50df78c07e994c1061676222533fe4d8bc27c8d65bcb508a67a130539d58` |
| Alternating Mod Update Package `Z_f_0301.bin` (`03.01.00`) | `3c5e18bf4ff0b187e36418704f9cdd81df410a6721814443b7452dcf96e4031f` |

- Built from the user's stock package with the private XOR stream and 8-byte
  digest suffix passed as CLI paths only (`--stream` / `--k8`). Key material,
  stock firmware and secrets are never in this repository — supply your own
  stock file.
- **Version alternation (`03.01.01` <-> `03.01.00`):** `00-platform` patches
  the two EG update version gates (`0x40FE9224` and `0x40FE9324`) from
  `strcmp(file, installed) > 0` to `strcmp(file, installed) != 0`.
  `tools/firmware/library/build.py` defaults to `--version auto`, alternating
  between `03.01.01` and `03.01.00` via gitignored `local/.last_version`
  (starting at `03.01.01` so a stock `03.01.00` camera accepts the first build,
  the next build produces `03.01.00`, then `03.01.01`, etc.; `--no-record-version`
  skips updating `local/.last_version`).
- **Going back to stock:** when the camera has `03.01.01` installed, it
  directly accepts the unmodified official Nikon `Z_f_0301.bin` (`03.01.00`)
  without needing a bumped stock-restore version. When on modded `03.01.00`,
  build `build.py --restore-stock --version 03.01.01` (or flash a `03.01.01`
  build first, then official `03.01.00`). See [Building](docs/building.md).
- Library: `tools/firmware/library/` — `22` features (`library.json`), `1,051`
  patches in `B-HWFIX4-r1`, `0` discarded strings in the binary,
  CRC-16/XMODEM residue `0`, version strings `Ver.03.01.01` / `Ver.03.01.00`,
  `verify.py` and `validation/run_all_validations.py` (`38/38`) PASS on both
  `03.01.01` and `03.01.00`, unit tests OK.

## Verification status (honest)

- **Static & library:** `1,051` patches (`0` cross-lane overlaps, `0` intra-lane
  duplicate writes, `0` discarded strings), `verify.py` and
  `validation/run_all_validations.py` (`38/38`) PASS on `90377ec0…` (`03.01.01`)
  and `236d50df…` (`03.01.00`), unit tests OK. Fixes all 8 physical-camera
  defects observed on `B-HWFIX3-r1` (`03.01.01`): wide crops `2.39:1` & `65:24`
  ISP/DMA/SAPP parity, `Video file type` prologue & dynamic Log badges, 100%
  stock `Custom Setting Menu`, regular text-only Photo-style `C15/C30 speeds`,
  5-option `H+ fps` (`[frames]11` `Standard (14-bit)` + `14..17 fps`) with
  `H+`-only 12/14-bit `RawAdBits` and Zf 6-mode `RSF` (`fn61`/`fn88`),
  `Pixel shift merge` `0x6C6` physical `OK` + 5 engine fixes, minimal 81-byte
  always-on `Focal length display`, default-ON `Battery percentage` HUD across
  Photo/Movie LV & `ON->OFF->ON`, custom `OG`/`O★` + `[DX]` badges on `DX 3:2`,
  and removal of redundant `25-video-orientation`.
- **QEMU:** multi-state QEMU gates pass on `B-HWFIX4-r1`.
- **Hardware / admission / installation:** `03.01.01` / `03.01.00` (`B-HWFIX4-r1`)
  is not yet camera-tested on physical hardware. Earlier hardware runs
  (`03.01.03`, `03.01.05`, `03.01.06`, and `B-HWFIX3-r1` `03.01.01`) drove the
  `B-HWFIX4-r1` fixes above. QEMU does not qualify recording, sensor timing,
  card bandwidth, camera update admission or flashing.

## Build (quick start)

Python 3 standard library only, from `tools/firmware/library/`:

```sh
python3 build.py --stock-package Z_f_0301.bin \
  --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
python3 verify.py --stock-eg eg2110_030100.bi \
  --image out/zf-c301-mod-03.01.01.eg.bin \
  --package out/Z_f_0301.bin \
  --stream zf-body-stream.bin --k8 zf-digest-suffix.bin
python3 validation/run_all_validations.py \
  --stock-eg eg2110_030100.bi --candidate-eg out/zf-c301-mod-03.01.01.eg.bin
python3 tests/test_library.py   # env vars in building.md
```

`out/Z_f_0301.bin` goes in the root of the card. `--stock-eg eg2110_030100.bi`
builds the EG image alone. Full commands, version alternation and card-staging
safety: [Building](docs/building.md).

## Features (22, all required)

One file per feature in `tools/firmware/library/features/`; each changed byte
is written by exactly one feature, and copies read stock only, so features
cannot be picked individually. `20-dual-slot` (`Secondary slot video`),
`24-black-level` (`Stills black level`), and redundant `25-video-orientation`
(stock Zf already provides `Playback menu -> Record camera orientation -> Video`)
were removed completely. Groups (dependency order for readers):

- Platform/language (`00`–`01`): `00-platform` Fenestra v2 core + `.01`/`.00`
  version alternation, `01-language` 29 menu languages.
- Video (`10`–`15`): `10-video-core` Open Gate / ProRes core, `11-nraw` N-RAW
  6K/4K, `12-open-gate` Open Gate & DX 3:2 rows/preview/playback/`OG` & `O★`
  badges, `13-prores` ProRes grades & RAW stop, `14-video-quality` video
  quality/H.265 bitrate, `15-log` Log3G10/S-Log3.
- Stills (`16`–`19`): `16-image-area` 8 crops incl. APS-H, full `4:3`
  `5376×4032` photo-gated capture, `2.39:1` & `65:24` + strict Auto DX,
  `17-burst` regular Photo-style `C15/C30 speeds` + stock Zf 6-mode RSF
  (`fn61`/`fn88`), `18-hplus-fps` 5-option `H+ fps` (`[frames]11` `Standard
  (14-bit)` + `14/15/16/17 fps`) with `H+`-only 12/14-bit switching,
  `19-pixel-shift` in-camera Pixel Shift merge.
- Recording/display/sound (`21`–`29`): `21-desqueeze` anamorphic desqueeze,
  `22-battery` default-ON native battery % HUD, `23-log-nr` High ISO NR in Log,
  `26-shutter-sound` shutter sound from card, `27-sub1s-interval` sub-1s
  interval timer, `28-localization` trilingual + 29-language mod texts,
  `29-focal-length` [Focal length display](docs/features/focal-length.md)
  minimal always-on live Photo LV focal readout on LCD & EVF for all reporting
  lenses.
- Shared (`30`–`32`): `30-menus` menus/My Menu/icons (100% stock CSM),
  `31-settings` settings storage & reset, `32-runtime` shared runtime fixes.

Titles and hashes: [library.json](tools/firmware/library/library.json),
[library README](tools/firmware/library/README.md).

## Card modules (separate from baked features)

Fenestra `.wlm` modules (topscreen, afmodels, demo, hello) remain separate
card modules; they are not baked firmware features and are staged on the card
separately. `zf-battery.wlm` is **retired** (the battery HUD is native in
`22-battery`), and `29-focal-length` is also native in firmware — no `.wlm`
module is needed for either. Module sources live under `modules/`; no `.wlm`
binaries or hashes are published in this repo.

## Previous route (superseded)

The older toolkit route (`toolkit/patch.py` presets such as
`fenestra-v2-compose-final`, EG identity `03.01.02`) is history. It remains in
the tree under `toolkit/` and `presets/` as the historical research route; it
is **not** the current default. The library build above is now THE build route.

## Known limits (headline)

- DX Open Gate `hw196` window unverified & `plan.aux`/`meta` not cloned (main
  DX32 hardware check).
- FHD Open Gate rows removed (`0x6155–59` unused).
- Shutter sound is Tier-1 fixed `A:\SHUTTER.WAV` (`<= 64 KiB` 48 kHz 16-bit
  stereo PCM; `"All shutter modes"` behaves as default C15/C30 until a
  mechanical release hook is proven).
- `989` split-word `.text` records remain in the library (byte-identical
  output).
- `03.01.01` passes static audits, `verify.py`, unit tests, and multi-state
  QEMU gates, and is not yet camera-tested on physical hardware.

Full list: [Known limits](docs/known-limits.md).

## Documentation

- [Build and host tests](docs/building.md)
- [How the build works](docs/how-it-works.md)
- [Known limits](docs/known-limits.md)
- [Returning to stock](docs/building.md#3-version-rules-and-the-way-back)
- [Library README](tools/firmware/library/README.md)
- [Changelog](CHANGELOG.md)

## Credits and license

See [NOTICE.md](NOTICE.md), [EXCEPTIONS.md](EXCEPTIONS.md) and
`toolkit/NOTICE.md`. Reference architectures are RdWing/z63patch,
XinmiaoZhao/NikonFirmwarePatch and WonderLantern/Fenestra. Their Z8/Z6III/ZR
constants are not reused as Zf constants. Stock Zf data is never stored: it is
copied from the user's file at build time.
