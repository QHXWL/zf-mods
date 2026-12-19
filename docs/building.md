<p align="right"><b>English</b> | <a href="building.zh-CN.md">简体中文</a></p>

# Building the update

> [!CAUTION]
> **This is experimental firmware. Only the author's own Zf has run it.**
> A firmware update that fails early in startup can disable a camera, and there is no known way to recover it without Nikon service. Keep a copy of Nikon's original download and of everything on your memory card.

`merge.py` runs on your computer. It reads your unmodified copy of Nikon's official Zf C 3.01 update file, applies the changes in `tools/firmware/library/`, checks the result and writes a new update file into a new folder. It downloads nothing and sends nothing.

## What you need

- **Nikon's official C 3.01 update file for the Zf**, `Z_f_0301.bin`, unmodified, as Nikon distributes it. It is `107,820,261` bytes and its SHA-256 is `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`.
- **Python 3.9 or newer.** `merge.py` uses only the Python standard library. You need no virtual environment, compiler or key file.
- About 250 MB of free disk space for each target you build.

## Build the update file

Put your unmodified `Z_f_0301.bin` beside `merge.py` and run:

```sh
python3 merge.py Z_f_0301.bin
```

You can also give a path, pick the target, or name the output folder:

```sh
python3 merge.py /path/to/Z_f_0301.bin --version 03.01.02 --out build/03.01.02
```

- `stock` (optional): your unmodified Nikon file. It defaults to `Z_f_0301.bin` in the current folder. It is never changed.
- `--version`: the update target, `03.01.00` or `03.01.02`. The default is `03.01.02`.
- `--out` (optional): a new folder for the output. It defaults to `build/<version>`. `merge.py` refuses to write into a folder that already exists.

When the build works, `merge.py` prints four lines and writes two files:

```text
Nikon Zf C3.01 | v0.4.5 | 03.01.02 | 23 features
SHA-256 f4714feb66a9ced9dae07ed7059719d7ffe744443fce6789a8abd27f4d9f4b93
Verified build/03.01.02/Z_f_0301.bin
Experimental. Camera acceptance and installation are unverified.
```

| File | What it is |
| --- | --- |
| `Z_f_0301.bin` | The update file, `107,820,261` bytes |
| `receipt.json` | Build details: release, version, the SHA-256 of the input and of the output, the size and the feature list |

## Choose the target

Both targets have identical features and differ only in the version number. `03.01.02` is the normal choice. `03.01.00` exists for installing over a camera that is already on `03.01.02` (the author's camera accepted an older version number). Nothing here claims how Nikon's update menu treats a file with the same version number as the one on the camera; that is unproven.

- **Camera on Nikon's stock `03.01.00`:** build `03.01.02`.
- **Camera already on a `03.01.02` build:** build `03.01.00`, to install over it.

```sh
python3 merge.py Z_f_0301.bin --version 03.01.00
```

Every build has the same file name, `Z_f_0301.bin`. Keep Nikon's original, the `03.01.00` build and the `03.01.02` build in separate folders.

## What `merge.py` checks

`merge.py` stops with an error and writes nothing if any of these checks fails:

1. **Output folder.** The `--out` path must not exist and must not be a link.
2. **Input.** The file must be exactly `107,820,261` bytes and match Nikon's SHA-256. Any other model, version or modified file is refused.
3. **Change library.** `tools/firmware/library/library.json` must match the hash stored in `merge.py`.
4. **Every feature file.** Each file in `tools/firmware/library/features/` must match its stored hash, its feature name, its record count and its limits.
5. **No overlap.** All changes, and the version fields, must touch separate byte ranges.
6. **Result.** The finished file in memory must have the exact size and SHA-256 expected for the target. This check runs before the output folder is created.
7. **Readback.** After writing, `merge.py` reads the file back from disk and checks its hash again before it writes `receipt.json`.

The release has 2,431 changed records and 6,138,295 changed bytes, in 23 feature files. Deeper checks of each record are in the developer tools. They are described in [tools/firmware/library/README.md](../tools/firmware/library/README.md), and the release build passes 34 firmware regression checks and 39 release validations on both targets.

## Check your result

The same input always gives the same output, on any computer. From Nikon's original file the SHA-256 values are:

| File | SHA-256 |
| --- | --- |
| Nikon's `Z_f_0301.bin` | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| `build/03.01.00/Z_f_0301.bin` | `828b8bacd43e7f0fb471e541f0f8bea5c19596980a169aae5325a46da205ec17` |
| `build/03.01.02/Z_f_0301.bin` | `f4714feb66a9ced9dae07ed7059719d7ffe744443fce6789a8abd27f4d9f4b93` |

To check one file:

```sh
shasum -a 256 build/03.01.02/Z_f_0301.bin      # macOS
sha256sum build/03.01.02/Z_f_0301.bin          # Linux
```

If you built both targets and Nikon's file is in the repository folder, one command checks all three with [RELEASE-HASHES.txt](../RELEASE-HASHES.txt):

```sh
shasum -a 256 -c RELEASE-HASHES.txt
```

To run the tests of the merger itself, including bad input and both targets:

```sh
ZF_STOCK_PACKAGE=/path/to/Z_f_0301.bin python3 -B tools/firmware/library/tests/test_merge.py -v
```

## Put the file on a memory card

`merge.py` never writes to a card. Copy the file yourself, then update the camera through its own menu as Nikon describes for official updates.

On macOS, copy without extra metadata, then remove any `._` files. Those files belong to macOS, and they can confuse the camera.

```sh
cp -X build/03.01.02/Z_f_0301.bin /Volumes/YOURCARD/
find /Volumes/YOURCARD -name '._*' -delete
```

Replace `YOURCARD` with the name of your card. On Windows and Linux, a plain copy is enough. The file must be called `Z_f_0301.bin`, and it goes in the top folder of the card.

In the camera, open **Setup, Firmware version** and start the update from there.

Before you install, remove the older card modules that duplicate built-in features (`zf-afmodels.wlm`, `zf-battery.wlm`, `zf-anamorphic.wlm`, `zf-crop.wlm`, `zf-burst.wlm`, `zf-nraw.wlm`, `zf-prores.wlm`, `zf-prores-raw.wlm`, `zf-log.wlm`) from the card's `FENESTRA/` folder. The full list is in the [README](../README.md#card-modules-not-to-use-with-this-firmware).

## Go back to stock

Install Nikon's unmodified `Z_f_0301.bin` (`03.01.00`) from a card the same way.

Try Nikon's stock file first. If the camera does not take it, install the other target of this firmware first, then Nikon's stock file.

Going back this way has not been tested on a camera.

## Troubleshooting

| Message | What it means |
| --- | --- |
| `<out> already exists, use --out with a new directory` | `merge.py` never overwrites. Remove the old folder or give `--out` a new path. |
| `expected the original 107,820,261-byte Nikon Zf C3.01 file at ...` | The path is wrong, the file is incomplete, or it is not Nikon's Zf C 3.01 file. |
| `expected the original Nikon Zf C3.01 package, SHA-256 bfc1ef4e...` | The size is right but the content is not Nikon's unmodified download. Download it again. |
| `release index changed, download a fresh copy` or `<feature> changed, download a fresh copy` | A file in `tools/firmware/library/` was changed or damaged. Extract a clean copy of the release. |
| `file readback failed, discard this output` | The written file did not match when read back. Delete the output folder and check your disk. |
| `overlapping patch ranges` or `update hash mismatch` | An internal check failed. Do not use the output. Extract a clean copy of the release, and open an issue if it happens again. |
