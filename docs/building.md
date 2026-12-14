<p align="right"><b>English</b> | <a href="building.zh-CN.md">简体中文</a></p>

# Building & Host Tests

Current release: firmware **`03.01.01` / `03.01.00` alternating** (`B-HWFIX5-r1`), built by the `zf-mods` library (`tools/firmware/library/build.py`) from your stock file. The library build is THE build route. Python 3 standard library only for build/verify/validation/tests.

## 1. Inputs (supply your own; nothing secret in this repo)

| Input | Identity |
| --- | --- |
| Stock package `Z_f_0301.bin` | `107,820,261 B`, SHA-256 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| Stock EG `eg2110_030100.bi` (EG-only route) | `79,144,343 B`, SHA-256 `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8` |
| XOR stream (`--stream`) / digest suffix (`--k8`, 8 B) | your private key material, CLI paths only |

This repository contains no stock firmware, stream, digest suffix or other key material. The builder rejects any package/EG whose hash differs.

## 2. Build the mod package (`03.01.01` / `03.01.00`)

From `tools/firmware/library/`:

```sh
python3 build.py --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
```

`build.py` defaults to `--version auto`, starting at `03.01.01` on the first run and alternating between `03.01.01` and `03.01.00` via gitignored `local/.last_version` (pass `--no-record-version` to skip updating `local/.last_version`). `--out` must not exist.

- **First build (`03.01.01`):** writes `out/Z_f_0301.bin`, `out/zf-c301-mod-03.01.01.eg.bin`, and `out/receipt.json` (`camera_tested: false`). Reference `B-HWFIX5-r1` (`1,530` patches, `22` features): EG `5a0c778a4ab20bd51248271f9d94cb1b4f21cfca35e65d641e4db63e3dd64f26`, package `2acdca846124f12d0219219568175e70c5c63800931ff37d85a6f63999e2771b`.
- **Alternating build (`03.01.00`):** next `auto` run (or `--version 03.01.00`) writes `out/zf-c301-mod-03.01.00.eg.bin` and `out/Z_f_0301.bin`. Reference `03.01.00` EG: `9bef738b7bf34b0b728260648f7163abe9435db53b7d122956d641d95bf38770`, package `be4bd100d3141380a525d1b83b7dc0bbad03f75e304c530a188b11f4066ede2f`.
- **EG only:** `python3 build.py --stock-eg eg2110_030100.bi --out out-eg`.

## 3. Version rules and the way back

`00-platform` patches the two EG update version gates (`0x40FE9224` and `0x40FE9324`) from `strcmp(file, installed) > 0` to `strcmp(file, installed) != 0`.

- A camera on stock `03.01.00` only accepts a version higher than `03.01.00`, so `build.py --version auto` starts at `03.01.01`.
- Once on modded `03.01.01`, the patched gate accepts any version `!= 03.01.01` — so subsequent mod builds alternate `03.01.00` <-> `03.01.01` automatically via `local/.last_version` (`--no-record-version` skips updating it).
- **Going back to stock:**
  - When the camera has **`03.01.01`** installed, it directly accepts the unmodified official Nikon `Z_f_0301.bin` (`03.01.00`) without needing a bumped stock-restore version.
  - When the camera has modded **`03.01.00`** installed, build a `03.01.01` stock-restore package (or flash a `03.01.01` mod build first, then official `03.01.00`):

```sh
python3 build.py --restore-stock --version 03.01.01 --no-record-version --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out restore
```

## 4. Verify and test

```sh
python3 verify.py --stock-eg eg2110_030100.bi --image out/zf-c301-mod-03.01.01.eg.bin --package out/Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin
python3 validation/run_all_validations.py --stock-eg eg2110_030100.bi --candidate-eg out/zf-c301-mod-03.01.01.eg.bin
ZF_STOCK_EG=eg2110_030100.bi ZF_STOCK_PACKAGE=Z_f_0301.bin ZF_STREAM=zf-body-stream.bin ZF_K8=zf-digest-suffix.bin python3 tests/test_library.py
```

`verify.py` is independent (does not use `build.py`'s applier): every changed byte claimed exactly once, none missing, CRC residue 0, package digest and carried image checked. Optional `ZF_V2_EG` proves packaging against a known Fenestra v2 image. Current status: `verify.py` PASS, `validation/run_all_validations.py` `89/89` with library + package-seal inputs (`53` standalone, `61` with package seal), unit tests OK.

## 5. Maintainer path: regenerating features (numpy)

`build.py`/`verify.py` never need numpy; only `maint/extract.py` does. Use a venv: `python3 -m venv .venv && .venv/bin/pip install numpy`, then `.venv/bin/python maint/extract.py --zf-fw <tree> --reference <new merge8 EG>` regenerates `features/*.json` + `library.json` from a reference image and the development history. See [How it works](how-it-works.md).

## 6. Card staging safety

Staging is separate from installation, and staging is **not** installation evidence: (1) back up the card's existing `FENESTRA` privately, preserve unrelated directories, and use a clean card without `/FENESTRA/*.wlm` (power-cycle) before any separately authorized firmware update; (2) copy with `COPYFILE_DISABLE=1 cp -X`, remove AppleDouble (`._*`) files; (3) hash-verify source and on-card SHA-256, `sync`, eject. `out/Z_f_0301.bin` goes in the card root, separate from `.wlm` modules in `FENESTRA/`. Flashing needs a separate explicit decision and recovery plan — read §3 above and [Known limits](known-limits.md) first.

## 7. Historical toolkit route (superseded)

`toolkit/patch.py` presets (e.g. `fenestra-v2-compose-final`, EG `03.01.02`) remain in the tree as the historical research route. They are not the current default and do not build `03.01.01` / `03.01.00` (`B-HWFIX5-r1`).
