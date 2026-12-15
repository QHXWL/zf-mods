# Zf C 3.01 release library

[Feature guide](<../../../README.md>) · [简体中文](<../../../README.zh-CN.md>) · [Architecture](<../../../docs/how-it-works.md>) · [Local inputs](<docs/temp-files.md>)

From the repository root, `python3 merge.py Z_f_0301.bin` builds the full release from a stock package. It needs only Python 3.9+ and the original download. The merger works offline, refuses modified inputs and writes into a new directory. See [target selection](<../../../docs/building.md>) for the alternate version.

## What ships

| File | Purpose |
|---|---|
| [library.json](<library.json>) | SHA-256 of the stock package and main firmware, the 22 feature files, layout and both expected outputs. Also lists version-specific package changes. |
| `features/*.json` | Records in the form `[virtual_address, byte_count, preimage_hash_prefix, operations]`. Each release operation `x` applies a bytewise difference mask at the same offset in the original. |
| [layout.json](<layout.json>) | Executable record addresses, reserved ranges, owners and resource identifiers for structural validation. |
| [merge.py](<../../../merge.py>) | Stock-package entry point. The index hash is pinned in this file. |
| [build.py](<build.py>) · [verify.py](<verify.py>) | Maintainer tools for decoded application images. The lower-level builder also supports older libraries and explicit private packaging inputs. |
| [freeze.py](<maint/freeze.py>) | Converts two reviewed application builds and matching packages to the current format. Requires the source build traces. Never run against a working release directory. |

The 2,177 common records change 490,892 bytes before version edits and the CRC. `03.01.01` additionally changes three version strings. Every feature reads the original input. The complete set is required because features share tables, menus and handlers.

## Reproduce and verify

Run these commands from the repository root. The public merger tests include bad input, changed patch data, version selection, repeat builds and both full packages when `ZF_STOCK_PACKAGE` is supplied.

```sh
ZF_STOCK_PACKAGE=/path/to/Z_f_0301.bin python3 -B tools/firmware/library/tests/test_merge.py -v
```

With your own decoded C 3.01 main image, the following commands check an explicit version without changing any saved version preference. Use a fresh directory for each build.

```sh
lib=tools/firmware/library
stock=/path/to/eg2110_030100.bi
python3 -B "$lib/build.py" --stock-eg "$stock" --version 03.01.01 --no-record-version --out build/eg01
image=build/eg01/zf-c301-mod-03.01.01.eg.bin
python3 -B "$lib/verify.py" --stock-eg "$stock" --image "$image"
```

For disassembly and structural checks install Capstone 5 in a separate Python environment, then run the following in the same shell.

```sh
python3 -B "$lib/validation/run_all_validations.py" --stock-eg "$stock" --candidate-eg "$image"
```

The v2 validators reconstruct the code and data layout, replay from stock, check the movie catalogue, follow direct branches and stack frames, validate icons and test damaged menu bindings. Additional package checks require private local packaging inputs. The v1 layout checks and historical extractor apply only to previous releases. Neither path establishes physical camera safety.
