# Nikon Zf C 3.01 mods — firmware 03.01.06 (B-HWFIX2-r1)

Experimental offline builder for the **Nikon Zf C 3.01** firmware. Current
release: **03.01.06** (build `B-HWFIX2-r1`), built by the zf-mods library
(`tools/firmware/library/build.py`) straight from your own stock
`Z_f_0301.bin`. One build, every feature (24 features), no chain of earlier
images. See [Building](docs/building.md), [How it works](docs/how-it-works.md)
and [Known limits](docs/known-limits.md).

> **Status: statically verified research build, not camera-certified.**
> 03.01.06 has **not** been flashed or tested on hardware by the team; the
> package is staged on the developer card only. No package in this repository
> is certified for flashing. Read [Recovery](docs/RECOVERY.md) and
> [Known limits](docs/known-limits.md) before doing anything with a camera.

This project is not affiliated with or endorsed by Nikon. Use is at your own
risk. Each feature below is evidence-labelled separately (source / static /
QEMU / hardware / admission / installation); results on one artifact do not
transfer to another.

## Current release (03.01.06)

| Artifact | SHA-256 |
| --- | --- |
| Stock input `Z_f_0301.bin` (yours, 107,820,261 B) | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| Mod EG image (03.01.06) | `69aa2e7132954d1f1fe57ba67238026a49c545f9a38e4be916ddb82af4556c16` |
| Mod package `Z_f_0301.bin` (03.01.06) | `94e8e2fb660d840c988bdc2eb64903cde59e6a8248e86c64cc0e272929cf4851` |
| Stock-restore package (03.01.07, escape hatch) | `b2dae73f03fe4a98f7abc15afdd5fe6138ef90f73b34c4734554c159a4492bf4` |

- Base stock EG `eg2110_030100.bi` SHA-256
  `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8`.
- Built from the user's stock package with the private XOR stream and 8-byte
  digest suffix passed as CLI paths only (`--stream` / `--k8`). Key material,
  stock firmware and secrets are never in this repository — supply your own
  stock file.
- Library: `tools/firmware/library/` — 24 features (`library.json`),
  `verify.py` PASS on the reference image, unit tests OK.
- 789 logged patches in the B-HWFIX2-r1 build (7 lanes + settings + version),
  CRC-16/XMODEM residue 0, version strings `Ver.03.01.06`.

Finish the escape hatch **before** flashing any mod build: the camera only
installs a higher version, so build the stock-restore 03.01.07 package first
(`build.py --restore-stock --version 03.01.07`). See [Building](docs/building.md).

## Verification status (honest)

- **Static:** independent static trace on the pre-fix image:
  53 PASS / 1 blocking FAIL / 4 SKIP-CONFIRMED. The one defect (lane-3 D02
  veneer tail looping to its own hook, RSF-menu path only) was fixed with a
  2-word patch, the candidate rebuilt to `69aa2e71…`, and `audit_static.py`
  plus the x30 return-address audit re-run PASS on the final EG.
- **QEMU:** boot + shutter gates PASS (0 exceptions, stock control compared)
  on the pre-D02-fix image `a0608605…`; the D02 delta is RSF-menu only and was
  closed by static trace. Partial menu tour only: Live View clean (H+ badge
  renders), Setup menu in zh-TW with no missing-glyph boxes; the File Type
  submenu and full menu tour were not reached.
- **Hardware / admission / installation:** none for 03.01.06. The first camera
  test (03.01.03) froze in video and the battery overlay path was broken;
  those failures drove the B-HWFIX2 fixes (x30-preservation audit, native
  battery HUD). QEMU does not qualify recording, sensor timing, card
  bandwidth, camera update admission or flashing.

## Build (quick start)

Python 3 standard library only, from `tools/firmware/library/`:

```sh
python3 build.py --stock-package Z_f_0301.bin \
  --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
python3 verify.py --stock-eg eg2110_030100.bi \
  --image out/zf-c301-mod-03.01.06.eg.bin \
  --package out/Z_f_0301.bin \
  --stream zf-body-stream.bin --k8 zf-digest-suffix.bin
python3 tests/test_library.py   # env vars in building.md
```

`out/Z_f_0301.bin` goes in the root of the card. `--stock-eg eg2110_030100.bi`
builds the EG image alone. Full commands, version rules and card-staging
safety: [Building](docs/building.md).

## Features (24, all required)

One file per feature in `tools/firmware/library/features/`; each changed byte
is written by exactly one feature, and copies read stock only, so features
cannot be picked individually. Groups (dependency order for readers):

- Platform/language: `00-platform` Fenestra v2 core, `01-language` all menu languages.
- Video (`10`–`15`): Open Gate / ProRes core, N-RAW 6K/4K, Open Gate rows,
  ProRes grades, video quality/H.265 bitrate, Log3G10/S-Log3.
- Stills (`16`–`19`): image areas/crops/DX, burst speeds, H+ fps/RAW depth,
  Pixel Shift merge.
- Recording/display/sound (`20`–`28`): secondary-slot video, anamorphic
  desqueeze, native battery display, High-ISO NR in Log, stills black level,
  video orientation tag, shutter sound from card, sub-1s interval timer,
  trilingual + 29-language mod texts.
- Shared (`30`–`32`): menus/My Menu/icons, settings storage & reset, runtime fixes.

Titles and hashes: [library.json](tools/firmware/library/library.json),
[library README](tools/firmware/library/README.md).

## Card modules (separate from baked features)

Fenestra `.wlm` modules (topscreen, afmodels, demo, hello) remain separate
card modules; they are not baked firmware features and are staged on the card
separately. `zf-battery.wlm` is **retired**: the battery HUD is native in
03.01.06 firmware (`22-battery`), so the module is no longer needed (on the
developer card it was moved to `fw-backup/`). Module sources live under
`modules/`; no `.wlm` binaries or hashes are published in this repo.

## Previous route (superseded)

The older toolkit route (`toolkit/patch.py` presets such as
`fenestra-v2-compose-final`, EG identity `03.01.02`) is history. It remains in
the tree under `toolkit/` and `presets/` as the historical research route; it
is **not** the current default. The library build above is now THE build route.

## Known limits (headline)

Backup slot mode is inert (menu stores the choice; recording stays stock
single-slot — Overflow and Proxy recording are active); DX Open Gate `hw196`
window unverified and `plan.aux`/`meta` not cloned; FHD Open Gate removed;
4:3 still capture geometry stays Movie-DX; shutter sound is Tier-1 only
(SD-card WAV, no "all modes"/picker); BlackLevel SPI register `0x2830`
unverified on IMX410. Full list: [Known limits](docs/known-limits.md).

## Documentation

- [Build and host tests](docs/building.md)
- [How the build works](docs/how-it-works.md)
- [Known limits](docs/known-limits.md)
- [Recovery](docs/RECOVERY.md)
- [Library README](tools/firmware/library/README.md)
- [Changelog](CHANGELOG.md)

## Credits and license

See [NOTICE.md](NOTICE.md), [EXCEPTIONS.md](EXCEPTIONS.md) and
`toolkit/NOTICE.md`. Reference architectures are RdWing/z63patch,
XinmiaoZhao/NikonFirmwarePatch and WonderLantern/Fenestra. Their Z8/Z6III/ZR
constants are not reused as Zf constants. Stock Zf data is never stored: it is
copied from the user's file at build time.
