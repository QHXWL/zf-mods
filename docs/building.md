<p align="right"><b>English</b> | <a href="building.zh-CN.md">简体中文</a></p>

# Building the update

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

`scripts/merge.py` runs on your computer. It reads your unmodified copy of Nikon's official Zf C 3.01 update file with your own keys, applies the changes in `scripts/library/`, checks the result and writes a new update file into a new folder. It downloads nothing and sends nothing.

For keyless USB NOR flashing or the desktop GUI, see [Flash and installation guide](install-and-flash.md) and [Emergency recovery](recovery.md).

## What you need

- **Nikon's official C 3.01 update file for the Zf**, `Z_f_0301.bin`, unmodified, as Nikon distributes it. It is `107,820,261` bytes and its SHA-256 is `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`.
- **Your own keys for the Zf C 3.01 update file.** Either one JSON file with `aes_key`, `ctr_iv` and `digest_suffix`, or a stream file together with a K8 file. **This project does not provide keys** and does not help you get them. No keys? Use the [USB way](install-and-flash.md), which needs none.
- **Python 3.9 or newer.** You need no virtual environment and no compiler. Nothing else has to be installed on Windows, macOS or Linux. With a key JSON, `merge.py` uses the encryption library of the system or of Python. If there is none, it does the work in plain Python, which takes some minutes instead of seconds.
- **Any ordinary computer.** A build needs about 550 MB of free memory, uses one processor core and takes some seconds on a current computer.
- About 250 MB of free disk space for each target you build.

## Build the update file

> [!WARNING]
> **A build without an error message can still contain a faulty mod.** The checksums only show that your file is the same as ours, not that it is free of errors.

Run from the repository root with your unmodified `Z_f_0301.bin` in the repository root (or pass a path to it):

```sh
python3 scripts/merge.py Z_f_0301.bin --all --key-json /path/to/your-key.json
python3 scripts/merge.py --check-hashes
# or on macOS / Linux:
shasum -a 256 -c RELEASE-HASHES.txt
```

On Windows PowerShell (or via `scripts\build-windows.bat`):

```powershell
.\scripts\build-windows.ps1 -Stock Z_f_0301.bin -All -KeyJson C:\keys\your-key.json
```

The first command builds both targets into `build/03.01.00` and `build/03.01.02`. `python3 scripts/merge.py --check-hashes` (cross-platform) or `shasum -a 256 -c RELEASE-HASHES.txt` checks Nikon's file and both results against [RELEASE-HASHES.txt](../RELEASE-HASHES.txt) (use `sha256sum -c` on Linux). Every line must say `OK`; that is the whole check of the build. It says nothing about the mods themselves. To build only one target, pass `--version`:

```sh
python3 scripts/merge.py Z_f_0301.bin --version 03.01.02 --key-json /path/to/your-key.json
```

You can also give a path, pick the target, or name the output folder:

```sh
python3 scripts/merge.py /path/to/Z_f_0301.bin --version 03.01.02 --key-json /path/to/your-key.json --out build/03.01.02
```

- `stock` (optional): your unmodified Nikon file. It defaults to `Z_f_0301.bin` in the current folder. It is never changed.
- `--key-json`: your key file. Instead, you can use `--stream FILE --k8 FILE`. The keys are only read. They are never saved, printed or sent.
- `--version`: the update target, `03.01.00` or `03.01.02`. The default is `03.01.02`.
- `--out` (optional): a new folder for the output. It defaults to `build/<version>`. `merge.py` refuses to write into a folder that already exists.

When the build succeeds, `merge.py` prints a short summary and writes two files. This is the output on macOS. The last line differs on Windows and Linux.

<!-- zf:output -->
```text
Nikon Zf C3.01 | v0.5.8-beta3 | 03.01.02 | 40 features
SHA-256 600169a8bdbf4f722474d56c2aa9eabfaf72c495736746015fc46483d26b9a69
Verified build/03.01.02/Z_f_0301.bin
Experimental. Camera acceptance and installation are unverified.
Check the result: shasum -a 256 -c RELEASE-HASHES.txt
```
<!-- /zf:output -->

| File | What it is |
| --- | --- |
| `Z_f_0301.bin` | The update file, `107,820,261` bytes |
| `receipt.json` | Build details: release, version, the SHA-256 of the input and of the output, the size and the feature list |

## Choose the target

Both targets have identical features and differ only in the version number. `03.01.02` is the normal choice. `03.01.00` has the same number as Nikon's original. In the firmware's code, the card update does not compare version numbers, but installing the same or a lower number over v0.5.7 has not been tested on a camera.

- **Camera on Nikon's stock `03.01.00`:** build `03.01.02`.
- **Camera already on a `03.01.02` build:** install over USB, or build a higher number, such as `03.01.03`, in the app. With v0.5.5 or earlier installed, the owner's Zf also accepted `03.01.00` from a card. This is not tested with v0.5.7.

```sh
python3 scripts/merge.py Z_f_0301.bin --version 03.01.00 --key-json /path/to/your-key.json
```

Every build has the same file name, `Z_f_0301.bin`. Keep Nikon's original, the `03.01.00` build and the `03.01.02` build in separate folders.

## What `merge.py` checks

`merge.py` stops with an error and writes nothing if any of these checks fails:

1. **Output folder.** The `--out` path must not exist and must not be a link.
2. **Input.** The file must be exactly `107,820,261` bytes and match Nikon's SHA-256. Any other model, version or modified file is refused. **A backup or a modded 3.01 file does not work here.**
3. **Keys.** The decoded file must match Nikon's SHA-256, and every key must fit. One wrong key stops the build.
4. **Change library.** `scripts/library/library.json` must match the hash stored in `scripts/merge.py`.
5. **Every feature file.** Each file in `scripts/library/features/` must match its stored hash, its feature name, its record count and its limits.
6. **No overlap.** All changes, and the version fields, must touch separate byte ranges.
7. **Result.** The finished file in memory must have the exact size and SHA-256 expected for the target. This check runs before the output folder is created.
8. **Readback.** After writing, `merge.py` reads the file back from disk and checks its hash again before it writes `receipt.json`.

<!-- zf:counts -->
The release has 3,683 changed records and 6,513,933 changed bytes, in 40 feature files.
<!-- /zf:counts -->

## Check your result

<!-- zf:hashes -->
| File | SHA-256 |
| --- | --- |
| Nikon's `Z_f_0301.bin` | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| `build/03.01.00/Z_f_0301.bin` | `5765076f35028f4263949daac3bcc1ba321844baeddb8d2601e3912fe5e7ac26` |
| `build/03.01.02/Z_f_0301.bin` | `600169a8bdbf4f722474d56c2aa9eabfaf72c495736746015fc46483d26b9a69` |
<!-- /zf:hashes -->

To check one file:

```sh
shasum -a 256 build/03.01.02/Z_f_0301.bin      # macOS
sha256sum build/03.01.02/Z_f_0301.bin          # Linux
```

If you built both targets and Nikon's file is in the repository folder, one command checks all three with [RELEASE-HASHES.txt](../RELEASE-HASHES.txt):

```sh
python3 scripts/merge.py --check-hashes          # macOS / Linux / Windows
shasum -a 256 -c RELEASE-HASHES.txt             # macOS
```

## Zero-secret key validation (`scripts/library/package.py`)

You can check your keys offline before you build, without storing or printing any secret material (`KEY PASS` or `KEY FAIL`):

```sh
python3 scripts/library/package.py --stock Z_f_0301.bin --key-json /path/to/zf-c301-key.json
# or with stream + K8:
python3 scripts/library/package.py --stock Z_f_0301.bin --stream /path/to/stream.bin --k8 /path/to/k8.bin
```

On Windows PowerShell:

```powershell
.\scripts\build-windows.ps1 -Stock Z_f_0301.bin -ValidateKey -KeyJson C:\keys\zf-c301-key.json
```

## Put the file on a memory card

`merge.py` never writes to a card. Copy the file yourself, then update the camera through its own menu as Nikon describes for official updates.

On macOS, copy without extra metadata, then remove any `._` files. Those files belong to macOS, and they can confuse the camera.

```sh
cp -X build/03.01.02/Z_f_0301.bin /Volumes/YOURCARD/
find /Volumes/YOURCARD -name '._*' -delete
```

Replace `YOURCARD` with the name of your card. On Windows and Linux, a plain copy is enough. The file must be called `Z_f_0301.bin`, and it goes in the top folder of the card.

Before you start the update, remove the older card modules that duplicate built-in features (`zf-afmodels.wlm`, `zf-battery.wlm`, `zf-anamorphic.wlm`, `zf-crop.wlm`, `zf-burst.wlm`, `zf-nraw.wlm`, `zf-prores.wlm`, `zf-prores-raw.wlm`, `zf-log.wlm`, `zf-focus-spoof.wlm`, `zf-shutter-shield.wlm`, `zf-shield.wlm`, `zf-keyboard.wlm`) from the card's `FENESTRA/` folder. See [Old card modules to delete](install-and-flash.md#old-card-modules-to-delete).

In the camera, open **Setup, Firmware version** and start the update from there. Use a fully charged battery and unplug USB. Until the camera says it is finished, do not switch it off and do not open the battery or card door.

## Go back to stock

First do the checklist in [Go back to Nikon's firmware](recovery.md#go-back-to-nikons-firmware). Then install Nikon's unmodified `Z_f_0301.bin` (`03.01.00`) from a card the same way.

If the camera refuses Nikon's file, use [USB recovery](recovery.md#go-back-to-nikons-firmware).

Going back this way has not been tested on a camera.

## Troubleshooting

| Message | What it means |
| --- | --- |
| `<out> already exists, use --out with a new directory` | `merge.py` never overwrites. Remove the old folder or give `--out` a new path. |
| `expected the original 107,820,261-byte Nikon Zf C3.01 file at ...` | The path is wrong, the file is incomplete, or it is not Nikon's Zf C 3.01 file. |
| `expected the original Nikon Zf C3.01 package, SHA-256 bfc1ef4e...` | The size is right but the content is not Nikon's unmodified download. Download it again. |
| `release index changed, download a fresh copy` or `<feature> changed, download a fresh copy` | A file in `scripts/library/` was changed or damaged. Extract a clean copy of the release. |
| `your own keys are required: ...` | Add `--key-json FILE`, or `--stream FILE` with `--k8 FILE`. |
| `KEY FAIL: ...` | A key is wrong or the key file is incomplete. Nothing was written. |
| `No AES library found ...` | Not an error. The build goes on in plain Python and takes some minutes. To make it faster, install `cryptography`: `python3 -m pip install cryptography`. |
| Windows: `running scripts is disabled on this system` | Use `scripts\build-windows.bat` with the same options, or run `py -3 scripts\merge.py` directly. |
| `file readback failed, discard this output` | The written file did not match when read back. Delete the output folder and check your disk. |
| `overlapping patch ranges` or `update hash mismatch` | An internal check failed. Do not use the output. Extract a clean copy of the release and try again. |
