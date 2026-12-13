# Zf C3.01 mod library

Builds the complete modded firmware straight from **your own stock Nikon Zf C3.01 file**, in the style of
[z63patch](https://github.com/RdWing/z63patch): one build with every feature, one file per feature, no
chain of earlier images.

## Build

```sh
python3 build.py --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
```

`out/Z_f_0301.bin` goes in the root of the card. `--stock-eg eg2110_030100.bi` builds the image alone.
Python 3 standard library only.  The stream and digest suffix are your private key material.

```sh
python3 verify.py --stock-eg eg2110_030100.bi --image out/zf-c301-mod-03.01.01.eg.bin \
    --package out/Z_f_0301.bin --stream ... --k8 ...
python3 tests/test_library.py      # see the file for the environment variables
```

## Layout

| Path | What it holds |
| --- | --- |
| `features/NN-*.json` | one feature each: `[address, length, stock hash, operations]` |
| `library.json` | file order, each file's hash, the reference image hash |
| `build.py`, `package.py`, `zflib.py` | build and packaging |
| `verify.py` | independent check: every changed byte claimed exactly once |
| `maint/extract.py` | maintainer only: regenerate `features/` from a reference image and the history |

Operations: `c` copy from your stock firmware, `l` literal bytes, `z` zeros, `k` keep stock.

## Order

The numbers are the dependency order for readers: platform (`00`–`01`: Fenestra v2 core with `.01`/`.00` version alternation, all menu languages), video (`10`–`15`), stills (`16`–`19`: image areas incl. `4:3` `5376×4032`, burst, H+ fps/RAW depth, pixel shift), recording/display/sound (`21`–`29`: desqueeze, battery, Log NR, video orientation, shutter sound, sub-1s interval, localization, focal length display — filed after `31-settings`, before the `32-runtime` catch-all), shared menus, settings and runtime (`30`–`32`).  Each changed byte is written by exactly one of the 23 files and copies only read **stock**, so the order does not change the result.  All 23 files are required: features share menus and tables and cannot be picked individually (`20-dual-slot` and `24-black-level` were removed).

## Battery & Focal Length Display

The built-in battery percentage HUD (22-battery) and focal length display (29-focal-length) are
firmware-native Setup menu toggles; no `.wlm` card module is needed for either.

## Version (Alternating `03.01.01` / `03.01.00`)

`00-platform` relaxes the two EG update admission gates (`0x40FE9224` and `0x40FE9324`) from `strcmp(file, installed) > 0` to `strcmp(file, installed) != 0`.  By default (`--version auto`), `build.py` alternates between `03.01.01` and `03.01.00` using gitignored `local/.last_version` (starting at `03.01.01` so a camera on stock `03.01.00` accepts the first build, the next build uses `03.01.00`, then `03.01.01`, etc.; pass `--no-record-version` to skip updating `local/.last_version`).

**Going back to stock.** When the camera is on `03.01.01`, it directly accepts the unmodified
official Nikon `Z_f_0301.bin` (`03.01.00`).  When on modded `03.01.00`, use
`python3 build.py --restore-stock --version 03.01.01 ...` (or install a `03.01.01` build first).

## Changing a feature

Code is carried as bytes; it is not reassembled from source here.  Develop and test the change as before
(`merge8` lanes, emulator), then run `maint/extract.py --zf-fw <tree> --reference <new image>` and the tests.

## Before publishing

* Literal bytes are mostly this project's code (the Fenestra core is the largest part), but about 43 KB
  matches code or tables in Nikon's **Z6III and ZR** firmware, and the badge art is drawn from Nikon glyphs.
* Stock Zf data is never stored: it is copied from the user's file.
* Reference (`03.01.01`, `B-HWFIX3-r1`, `922` patches): EG `5a138b27c84c5baa741e0b2738d2fdcbadcfb191ca594e83212851d6f831f376`, package `7ed522b26085e8f43f055d2858438055aa1ba36b6ca8dbb054deea9a94b4889b`.  Alternating `03.01.00` EG: `1eac05e2b7a1cb08f2804f32ec3ed7f51c77c6304fb77e5f5fcd8cdfb83f1ca3`.
* Verification status (`03.01.01`, `B-HWFIX3-r1`): passes static audits, `verify.py`, unit tests, and multi-state QEMU gates; not yet camera-tested on physical hardware.  Known limitations: DX Open Gate `hw196` window unverified and `plan.aux`/`meta` not cloned; FHD Open Gate rows removed (`0x6155–59` unused); shutter sound is Tier-1 fixed `A:\SHUTTER.WAV` (`<= 64 KiB` 48 kHz 16-bit stereo PCM, `"All shutter modes"` behaves as default C15/C30 until mechanical release hook is proven); `989` split-word `.text` records remain (byte-identical output).
