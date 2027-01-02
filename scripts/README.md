# Command-line tools

[Home](../README.md) &nbsp;·&nbsp; [主页](../README.zh-CN.md) &nbsp;·&nbsp; [Building](../docs/building.md) &nbsp;·&nbsp; [Install](../docs/install-and-flash.md) &nbsp;·&nbsp; [Recovery](../docs/recovery.md) &nbsp;·&nbsp; [All guides](../docs/README.md)

<p align="center"><img src="../docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

All scripts in `scripts/` need **Python 3.9 or newer** (and Windows PowerShell 5.1 or newer for the `.ps1` file). They target **`zf-mods v0.5.8-beta3` (Beta Prerelease)** with 40 features, 9 banks and 256 combinations. They contain **no Nikon firmware and no keys**. `merge.py` needs Nikon's original `Z_f_0301.bin` and **your own keys**. The USB tools need no key.

## Directory Layout

| Path | Purpose |
| --- | --- |
| `merge.py` | Offline builder for `Z_f_0301.bin` with all 40 features, using your own keys (`--version 03.01.02` / `03.01.00`, `--all`) and cross-platform SHA-256 manifest verifier (`--check-hashes` against [RELEASE-HASHES.txt](../RELEASE-HASHES.txt)) |
| `build-windows.ps1` / `build-windows.bat` | Native Windows wrapper for `merge.py`, `test_merge.py` (`-RunTests`), zero-secret key check (`-ValidateKey`), SD staging (`-StageSappled`), and USB SAPP (`-ProbeCamera`, `-BackupCamera`) |
| `library/` | Stock-relative XOR patch library (`library.json`, `features/*.json`, `layout.json`), `package.py` (with zero-secret `KEY PASS`/`KEY FAIL` validator), `zflib.py`, and `tests/test_merge.py` — see [scripts/library/README.md](library/README.md) |
| `sapp/` | Keyless USB SAPP flasher & 128 MiB NOR backup/validator (`zf_sapp_usb.py`, `rev43_usb.py`, `constants.py`, `eg-references.json`; supports `--banks` across all 9 banks and `--af slot=variant` across all 7 slots / 16 variants; clean upstream `AnyZcam/ZFlashCore v0.2.1` `--dev-extract` `SAPPLED.BIN` lives in `app/embedded/sapp/`) |

## Common Commands (Run from Repository Root)

```sh
# Build both 03.01.02 and 03.01.00 offline packages and verify RELEASE-HASHES.txt
python3 scripts/merge.py Z_f_0301.bin --all --key-json /path/to/your-key.json
python3 scripts/merge.py --check-hashes

# Zero-secret key validation (outputs KEY PASS or KEY FAIL; never stores or prints keys)
python3 scripts/library/package.py --stock Z_f_0301.bin --key-json /path/to/zf-c301-key.json

# Keyless USB SAPP workflow
python3 scripts/sapp/zf_sapp_usb.py stage-sappled /Volumes/<SD>
python3 scripts/sapp/zf_sapp_usb.py probe
python3 scripts/sapp/zf_sapp_usb.py backup --backup-dir ~/Documents/ZfSappBackups
python3 scripts/sapp/zf_sapp_usb.py verify-backup --backup-session ~/Documents/ZfSappBackups/<BACKUP>
python3 scripts/sapp/zf_sapp_usb.py flash-eg --eg <target.eg.bin> --backup-dir ~/Documents/ZfSappBackups --backup-session ~/Documents/ZfSappBackups/<BACKUP>
# Recovery only, without a backup. Use this for a half-written camera:
python3 scripts/sapp/zf_sapp_usb.py flash-eg --skip-backup --eg <backup.bin> --backup-dir ~/Documents/ZfSappBackups
# Back to Nikon's firmware. Makes a new backup first, so do not use it for a half-written camera:
python3 scripts/sapp/zf_sapp_usb.py restore-stock --backup-dir ~/Documents/ZfSappBackups
```

`flash-eg` and `restore-stock` only check as shown. Add `--apply` to write. Never press Ctrl+C during a write: the camera is then half-written, see [Recovery](../docs/recovery.md#the-write-stopped-halfway).

On Windows PowerShell:

```powershell
.\scripts\build-windows.ps1 -Stock Z_f_0301.bin -All -KeyJson C:\keys\your-key.json
.\scripts\build-windows.ps1 -Stock Z_f_0301.bin -ValidateKey -KeyJson C:\keys\zf-c301-key.json
.\scripts\build-windows.ps1 -RunTests
```
