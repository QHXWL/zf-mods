<p align="right"><b>English</b> | <a href="building.zh-CN.md">简体中文</a></p>

# Building the update

> [!CAUTION]
> **v0.3.0 has not been admitted, installed or tested on a real Nikon Zf.**
> A firmware update that fails early in startup can disable a camera with no known recovery path outside Nikon service. This page explains how to build and verify the update file offline. Keep backups of your original Nikon download and memory card contents.

`merge.py` is an offline command-line tool that runs on your computer. It reads your unmodified copy of Nikon's official Zf C 3.01 update file (`Z_f_0301.bin`), applies the 22 stock-relative feature files from `tools/firmware/library/`, verifies the result and writes a new update file into a fresh folder. Nothing is downloaded and nothing is sent anywhere.

## What you need

- **Nikon's official C 3.01 firmware file for the Zf**, `Z_f_0301.bin`, unmodified as Nikon distributes it (`107,820,261` bytes, SHA-256 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`).
- **Python 3.9 or newer.** `merge.py` uses only the Python standard library—no `venv`, `pip`, compiler or external key file is needed.
- About 250 MB of free disk space for each built variant.

## Build the update file

From the repository root (or the extracted release directory), place your unmodified `Z_f_0301.bin` beside `merge.py` and run:

```sh
python3 merge.py Z_f_0301.bin
```

You can also pass a path anywhere on disk, choose the alternate version target, or name a custom output folder:

```sh
python3 merge.py /path/to/Z_f_0301.bin --version 03.01.01 --out build/03.01.01
```

- `stock` (positional, optional; defaults to `Z_f_0301.bin` in the current directory): your unmodified Nikon file. It is never modified.
- `--version` (`03.01.01` or `03.01.00`; defaults to `03.01.01`): the internal EG version written into the update package.
- `--out` (optional; defaults to `build/<version>`): a new directory for the output. `merge.py` refuses to write into a directory that already exists.

When the build succeeds, `merge.py` prints four lines and writes two files into the output folder:

```text
Nikon Zf C3.01 | v0.3.0 | 03.01.01 | 22 features
SHA-256 05fe1f7cbee1624e500227858253c88be419893f1266f3a2d1795baa7ffe5026
Verified build/03.01.01/Z_f_0301.bin
Experimental. Camera acceptance and installation are unverified.
```

| File | What it is |
| --- | --- |
| `Z_f_0301.bin` | The built update file (`107,820,261` bytes) |
| `receipt.json` | Build metadata: `release`, `version`, `stock_sha256`, `package_sha256`, `bytes`, the 22 `features` IDs, and `"camera_tested": false` |

## Choosing `03.01.01` vs `03.01.00`

Both targets contain the exact same 22 features. Nikon's update menu only accepts a package whose version differs from the version currently on the camera:

- **Camera on stock C 3.01 (`03.01.00`):** build the default **`03.01.01`**.
- **Camera already on a `03.01.01` modified build:** build **`03.01.00`**:

```sh
python3 merge.py Z_f_0301.bin --version 03.01.00
```

Keep your original stock `Z_f_0301.bin` in a separate folder from `build/03.01.01/Z_f_0301.bin` and `build/03.01.00/Z_f_0301.bin`, because all three share the same filename.

## What `merge.py` checks and refuses

`merge.py` exits with an error and writes nothing if any of these checks fails:

1. **Existing output folder.** The `--out` path must not exist or be a symlink.
2. **Input file size and SHA-256.** The input must be exactly `107,820,261` bytes and match Nikon's unmodified Zf C 3.01 SHA-256. Any other camera, version or modified file is refused.
3. **Pinned library index.** `tools/firmware/library/library.json` must match the SHA-256 pinned inside `merge.py`.
4. **Every feature file.** All 22 `tools/firmware/library/features/*.json` files must match their pinned SHA-256, feature ID, record count and valid operation bounds.
5. **Non-overlapping extents.** All feature records and version-specific package fields must cover disjoint byte ranges inside the update file.
6. **Expected output SHA-256.** The in-memory result must match the exact expected size and SHA-256 for the selected target (`03.01.01` or `03.01.00`) before the output directory is even created.
7. **Disk readback.** After writing `Z_f_0301.bin`, `merge.py` reads the file back from disk and confirms its SHA-256 matches before writing `receipt.json`.

Note: `merge.py` verifies the exact input file hash, pinned patch library hashes and exact final output hash; per-record preimage verification and deeper structural checks live in the maintainer tools (`build.py`, `verify.py` and `run_all_validations.py`), documented in [tools/firmware/library/README.md](../tools/firmware/library/README.md).

## Check your result

The same unmodified stock file always produces the exact same output bytes on any machine. Built from Nikon's official Zf C 3.01 download, the SHA-256 hashes are:

| File | SHA-256 |
| --- | --- |
| Stock `Z_f_0301.bin` | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| `build/03.01.01/Z_f_0301.bin` | `05fe1f7cbee1624e500227858253c88be419893f1266f3a2d1795baa7ffe5026` |
| `build/03.01.00/Z_f_0301.bin` | `93039afa485bad01de17f2032f8c94906335e6af893aee85ef150ce569886bcb` |

To verify a single file yourself:

```sh
shasum -a 256 build/03.01.01/Z_f_0301.bin      # macOS
sha256sum build/03.01.01/Z_f_0301.bin          # Linux
```

If you have built **both** targets (`03.01.01` and `03.01.00`) and have your stock `Z_f_0301.bin` in the repository root, you can verify all three at once with [RELEASE-HASHES.txt](../RELEASE-HASHES.txt):

```sh
shasum -a 256 -c RELEASE-HASHES.txt
```

To verify the merger's own unit tests (including bad input, tamper rejection and both targets):

```sh
ZF_STOCK_PACKAGE=/path/to/Z_f_0301.bin python3 -B tools/firmware/library/tests/test_merge.py -v
```

## Going back to stock

If a camera is running the `03.01.01` build, Nikon's unmodified `Z_f_0301.bin` (`03.01.00`) has a different version number and is designed to be accepted through Nikon's normal **Setup → Firmware version** menu. If a camera is running the `03.01.00` build, alternate to `03.01.01` first, then install stock `03.01.00`.

Returning to stock has **not** been tested on a physical Zf running v0.3.0.

## Troubleshooting

| Message | What it means |
| --- | --- |
| `<out> already exists, use --out with a new directory` | `merge.py` never overwrites an existing output folder. Remove the old folder yourself or pass a new path with `--out`. |
| `expected the original 107,820,261-byte Nikon Zf C3.01 file at ...` | The path is wrong, the file is incomplete, or it is not Nikon's Zf C 3.01 update file. |
| `expected the original Nikon Zf C3.01 package, SHA-256 bfc1ef4e...` | The file size matched, but its contents differ from Nikon's unmodified C 3.01 download (for example, a previously modified update file). |
| `release index changed, download a fresh copy` or `<feature> changed, download a fresh copy` | A file inside `tools/firmware/library/` was modified or corrupted. Extract a clean copy of the release. |
| `file readback failed, discard this output` | The written file did not match when read back from disk (storage or I/O error). Delete the output folder and check your disk. |
| `overlapping patch ranges` or `update hash mismatch` | Internal integrity check failed. Do not use any output; re-extract a clean release copy and open an issue if it persists. |
