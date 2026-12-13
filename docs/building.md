<p align="right"><b>English</b> | <a href="building.zh-CN.md">简体中文</a></p>

# Building & Host Tests

Current release: firmware **03.01.06** (B-HWFIX2-r1), built by the zf-mods library from your stock file. The library build (`tools/firmware/library/build.py`) is THE build route. Python 3 standard library only for build/verify/tests.

## 1. Inputs (supply your own; nothing secret in this repo)

| Input | Identity |
| --- | --- |
| Stock package `Z_f_0301.bin` | 107,820,261 B, SHA-256 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| Stock EG `eg2110_030100.bi` (EG-only route) | SHA-256 `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8` |
| XOR stream (`--stream`) / digest suffix (`--k8`, 8 B) | your private key material, CLI paths only |

This repository contains no stock firmware, stream, digest suffix or other key material. The builder rejects any package/EG whose hash differs.

## 2. Build the mod package (03.01.06)

From `tools/firmware/library/`:

```sh
python3 build.py --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
```

Writes `out/Z_f_0301.bin`, `out/zf-c301-mod-03.01.06.eg.bin`, `out/receipt.json` (`camera_tested: false`); `--out` must not exist. Reference: EG `69aa2e7132954d1f1fe57ba67238026a49c545f9a38e4be916ddb82af4556c16`, package `94e8e2fb660d840c988bdc2eb64903cde59e6a8248e86c64cc0e272929cf4851`. EG only: `python3 build.py --stock-eg eg2110_030100.bi --out out-eg`.

## 3. Version rules and the way back

The camera installs only a version **above** the installed one. Default is `03.01.06`; `--version 03.01.06` reproduces the reference EG byte for byte. After installing a mod build the camera refuses anything lower, including Nikon's own 3.01 — so build the way back **before** flashing any mod build:

```sh
python3 build.py --restore-stock --version 03.01.07 --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out restore
```

This gives stock firmware at 03.01.07 acceptable over 03.01.06 (reference package `b2dae73f03fe4a98f7abc15afdd5fe6138ef90f73b34c4734554c159a4492bf4`). Not tried on a camera. Keep this file before any flash decision.

## 4. Verify and test

```sh
python3 verify.py --stock-eg eg2110_030100.bi --image out/zf-c301-mod-03.01.06.eg.bin --package out/Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin
ZF_STOCK_EG=eg2110_030100.bi ZF_STOCK_PACKAGE=Z_f_0301.bin ZF_STREAM=zf-body-stream.bin ZF_K8=zf-digest-suffix.bin python3 tests/test_library.py
```

`verify.py` is independent (does not use `build.py`'s applier): every changed byte claimed exactly once, none missing, CRC residue 0, package digest and carried image checked. Optional `ZF_V2_EG` proves packaging against a known Fenestra v2 image. Current status: `verify.py` PASS, unit tests OK.

## 5. Maintainer path: regenerating features (numpy)

`build.py`/`verify.py` never need numpy; only `maint/extract.py` does. Use a venv: `python3 -m venv .venv && .venv/bin/pip install numpy`, then `.venv/bin/python maint/extract.py --zf-fw <tree> --reference <new merge8 EG>` regenerates `features/*.json` + `library.json` from a reference image and the development history. See [How it works](how-it-works.md).

## 6. Card staging safety

Staging is separate from installation, and staging is **not** installation evidence: (1) back up the card's existing `FENESTRA` privately, preserve unrelated directories; (2) copy with `COPYFILE_DISABLE=1 cp -X`, remove AppleDouble (`._*`) files; (3) hash-verify source and on-card SHA-256, `sync`, eject. `out/Z_f_0301.bin` goes in the card root, separate from `.wlm` modules in `FENESTRA/`. Flashing needs a separate explicit decision and recovery plan — read [Recovery](RECOVERY.md) and [Known limits](known-limits.md) first.

## 7. Historical toolkit route (superseded)

`toolkit/patch.py` presets (e.g. `fenestra-v2-compose-final`, EG `03.01.02`) remain in the tree as the historical research route. They are not the current default and do not build 03.01.06.
