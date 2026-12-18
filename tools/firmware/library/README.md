# Developer notes & release library

[English README](../../../README.md) · [简体中文](../../../README.zh-CN.md) · [Building](../../../docs/building.md) · [Local files](docs/temp-files.md)

This page is for people who want to inspect the stock-relative patch library, run the test suites, or validate decoded firmware images. To build an update file from Nikon's download, see [Building the update](../../../docs/building.md).

## Layout

| Path | What it holds |
| --- | --- |
| `merge.py` (repo root) | Offline single-command builder (`python3 merge.py Z_f_0301.bin`). Pins `library.json`'s SHA-256 and applies all 23 feature files plus version-specific package fields directly to Nikon's unmodified update file. |
| `library.json` | Schema `zf-mod-library/v2`: SHA-256 hashes of Nikon's stock package and main firmware (EG), all 23 feature files, `layout.json`, and both expected targets (`03.01.00` and `03.01.02`) with their version-specific XOR masks. |
| `features/*.json` | 22 stock-relative feature files. Each record has `[virtual_address, byte_count, preimage_hash_prefix, operations]`, where `x` applies a bytewise XOR difference mask against Nikon's unmodified C 3.01 image. |
| `layout.json` | Executable record addresses, reserved ranges, feature owners and resource IDs for structural validation. |
| `package.py` · `zflib.py` | Shared Nikon package offsets, stock hashes and record-application helpers. |
| `build.py` · `verify.py` | Maintainer tools for decoded EG images. `build.py` supports `--stock-eg`, `--version`, `--no-record-version`, `--restore-stock`, `--expect-eg-sha256`, `--development-library`, and optional private packaging inputs (`--stock-package`, `--stream`, `--k8`). `verify.py` runs `validate_release` on v2 libraries. |
| `maint/freeze.py` · `maint/extract.py` | Maintainer utilities for freezing reviewed builds into the v2 library format (requires local build traces; never run against a working release tree). |
| `tests/` | `test_merge.py` (public merger integrity, tamper and package tests) and `test_library.py` (maintainer library and decoded-EG tests). |
| `validation/` | Disassembly, hook-frame, artwork, catalogue and release validators (`run_all_validations.py` and helpers). |

The 23 feature files contain **2,397 common records** changing **6,137,391 bytes** before version strings and CRCs (`03.01.02` adds three version-string edits, header label and updated checksums). Every feature is anchored directly to stock C 3.01; the complete set is required because features share menus, tables and handlers.

## Running the tests

Run these commands from the repository root.

### Public merger tests (`test_merge.py`)

Runs integrity and bad-input/existing-directory checks immediately without any firmware file. When `ZF_STOCK_PACKAGE` points to Nikon's unmodified `Z_f_0301.bin`, it also builds both targets in a temp directory, verifies receipts and SHA-256 hashes, and checks tamper rejection:

```sh
ZF_STOCK_PACKAGE=/path/to/Z_f_0301.bin python3 -B tools/firmware/library/tests/test_merge.py -v
```

### Maintainer library tests (`test_library.py`)

Runs unconditional library checks without env vars; supply your own local decoded EG and private packaging inputs to run the full set:

```sh
ZF_STOCK_EG=/path/to/eg2110_030100.bi \
ZF_STOCK_PACKAGE=/path/to/Z_f_0301.bin \
ZF_STREAM=/path/to/stream \
ZF_K8=/path/to/k8 \
  python3 -B tools/firmware/library/tests/test_library.py -v
```

### Building and verifying a decoded EG image

With your own decoded Zf C 3.01 main firmware (`eg2110_030100.bi`), build an explicit target without touching any local version preference file, then verify it:

```sh
lib=tools/firmware/library
stock=/path/to/eg2110_030100.bi
python3 -B "$lib/build.py" --stock-eg "$stock" --version 03.01.02 --no-record-version --out build/eg02
image=build/eg02/zf-c301-mod-03.01.02.eg.bin
python3 -B "$lib/verify.py" --stock-eg "$stock" --image "$image"
```

### Deep disassembly and structural validation

Install Capstone 5 in a separate Python environment, then run the v2 validation runner against your decoded stock and candidate images:

```sh
python3 -B "$lib/validation/run_all_validations.py" --stock-eg "$stock" --candidate-eg "$image"
```

The v2 runner checks byte accounting, code/data layout, replay from stock, the 82-row movie catalogue, direct branches and hook stack frames, icon artwork and damaged menu bindings. Additional package checks accept optional `--package`, `--stock-package`, `--stream` and `--k8` arguments. Legacy v1 layout checks apply only to older releases. Static and host checks do not establish physical camera safety.
