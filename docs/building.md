# Build a Nikon Zf update from stock

[Features](<../README.md>) · [简体中文](<building.zh-CN.md>) · [Known limits](<known-limits.md>)

The **v0.2.0** release runs offline with Python 3.9 or newer. Supply the original Nikon **Zf C 3.01** update. Extract the Nikon download first. The outer installer, firmware for other cameras and previously patched files will be rejected.

## Choose a target

The GitHub version identifies the scripts. The camera compares the internal main firmware (EG) version. Both targets have the same features. Building twice with the same arguments always produces the same bytes.

| Currently installed | Target | Command from the extracted project directory |
|---|---|---|
| Factory C 3.01 or confirmed modified `03.01.00` | `03.01.01` | `python3 merge.py Z_f_0301.bin` |
| Confirmed modified `03.01.01` with the different-version check | `03.01.00` | `python3 merge.py Z_f_0301.bin --version 03.01.00` |

On Windows, `py -3` can replace `python3`. Put the original beside [merge.py](<../merge.py>) or pass its quoted path. A stock camera expects a newer version. The modified check rejects an identical version. A previous download, card file or build history cannot establish the installed version. If uncertain, check your installation records. Never force an update.

## Check the result

The original must be **107,820,261 bytes** with SHA-256 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`. The script checks all patch files, checks the completed package and reads it back. Compare the printed hash to [the release checksums](<../RELEASE-HASHES.txt>).

| File under `build/<version>/` | Purpose |
|---|---|
| `Z_f_0301.bin` | Complete experimental update. Keep it separate from the identically named original. |
| `receipt.json` | Release, target, feature identifiers, byte count and input/output hashes. Keep this with your build records. |

For a fresh output use `python3 merge.py Z_f_0301.bin --out another-build`. Existing directories are refused. If verification fails, discard that output. Re-extract a clean release and check the original download before trying again.

## Card and recovery limits

Building ends on the computer. Staging means copying only the verified update to the root of a backed-up, camera-compatible card. Keep a single updater there, avoid duplicate modules, compare the on-card hash and eject cleanly. Do not copy the receipt or patch files to the card.

**This release has no verified physical recovery procedure.** Keep a separate copy of the official Nikon package. On a functioning modified `.01` the different-version check is designed to allow the stock `.00` application. A modified `.00` can reject the original as the same version. Renaming the file cannot change this. The camera finding a file, offering an update and completing installation are separate events. Stop if the expected version is absent. See [known limits](<known-limits.md>) before making an installation decision.
