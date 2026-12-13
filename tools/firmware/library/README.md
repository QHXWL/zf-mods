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
python3 verify.py --stock-eg eg2110_030100.bi --image out/zf-c301-mod-03.01.06.eg.bin \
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

The numbers are the dependency order for readers: platform (00-01), video (10-15), stills (16-19:
image areas, burst, H+ fps/RAW depth, pixel shift), recording/display/sound (20-28: dual slot,
desqueeze, battery, Log NR, black level, video orientation, shutter sound, sub-1s interval,
localization — filed after 31-settings, before the 32-runtime catch-all), shared menus, settings
and runtime (30-32).  Each changed byte is written by exactly one file and copies only read
**stock**, so the order does not change the result.  All files are required: features share menus
and tables and cannot be picked individually.

## Battery display

The built-in battery percentage HUD is reactivated natively (22-battery).  The `zf-battery.wlm` card
module is no longer needed for it.

## Version

The camera installs only a version **above** the one it has.  The default is `03.01.06`; use `--version`
to go higher.  `--version 03.01.06` reproduces the reference image `69aa2e71` (B-HWFIX2-r1) byte for byte.

**Going back.** After installing a mod build the camera refuses anything with a lower version, including
Nikon's own 3.01.  Build the way back first: `python3 build.py --restore-stock --version 03.01.07 ...`
gives stock firmware that the camera will accept over `03.01.06`.  (Not tried on a camera.)

## Changing a feature

Code is carried as bytes; it is not reassembled from source here.  Develop and test the change as before
(`merge8` lanes, emulator), then run `maint/extract.py --zf-fw <tree> --reference <new image>` and the tests.

## Before publishing

* Literal bytes are mostly this project's code (the Fenestra core is the largest part), but about 43 KB
  matches code or tables in Nikon's **Z6III and ZR** firmware, and the badge art is drawn from Nikon glyphs.
* Stock Zf data is never stored: it is copied from the user's file.
* Checked by static verification (`verify.py` + unit tests) only in this regeneration; no QEMU run, no
  card writes.  The first camera test (03.01.03) froze in video; the 03.01.06 (B-HWFIX2) build has not
  been tried on a camera.  Known limitations: Backup slot mode is inert (menu stores, recording stays
  single-slot), DX32 hw196 window unverified, FHD Open Gate rows removed.
