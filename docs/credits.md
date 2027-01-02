<p align="right"><b>English</b> | <a href="credits.zh-CN.md">简体中文</a></p>

# Credits, Legal & Safety

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

## Safety and responsibility

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

- **What protects you:** the app and `scripts/merge.py` check every input file by size and SHA-256. The SD card file changes only one of Nikon's five firmware parts. Over USB, every written block is read back and compared.
- **What does not:** if the camera no longer starts and you have neither a SAPP card nor a backup, only Nikon's service may be able to help.
- **What is never written:** the start-up code of the camera (bootloader). The settings and factory calibration (SNOR) are written only by the separate [advanced recovery](recovery.md#advanced-recovery-snor--eg), from a backup of the same camera.

## Credits and legal

Full attribution and license notices for every public upstream project that makes `zf-mods` possible (see also [NOTICE.md](../NOTICE.md)):

- **Project & Integration:** Built by **QHXWL**. Copyright (C) 2026 QHXWL. Licensed under [CC BY-NC-SA 4.0](../LICENSE) with the [commercial photography permission](../EXCEPTIONS.md). Developer notes live in [scripts/library/README.md](../scripts/library/README.md).
- **Fenestra Runtime & SDK:** [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra) supplies the Nikon Zf `link81` runtime, card-module loader, and SDK design (`CC BY-NC-SA 4.0` with additional commercial photography permission).
- **Keyless USB SAPP Flashing & Recovery (`SAPPLED.BIN`):** [AnyZcam/ZFlashKit](https://github.com/AnyZcam/ZFlashKit), [AnyZcam/ZFlashCore](https://github.com/AnyZcam/ZFlashCore), and [AnyZcam/ZFlashCli](https://github.com/AnyZcam/ZFlashCli) by **AnyZcam** (CC BY-NC-SA 4.0) supply the keyless USB SAPP bootloader protocol, `sapp` host CLI, and clean upstream `v0.2.1` (`a4e9eb9`) `--dev-extract` (`PAYLOAD_DEV_EXTRACT=1`) build (`SAPPLED.BIN`, SHA-256 `f5e90f13be9b2013ad640a120ca506704381459377ed7a6ce532a9742629d2f5`, `324,028` B) bundled in `ZfFirmwareRepacker` and released alongside `zf-mods` for fast unit-diff NOR flashing (`nor-hash` `0x33` / `nor-push` `0x3a`), 128 MiB backup/readback (`nor-pull` `0x34`), and emergency recovery.
- **Full-System Emulation:** [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) supplies the experimental Nikon Zf QEMU machine model used for boot, menu, display, and hardware-safety verification.
- **EXPEED 7 Firmware & Log Research:** [RdWing/z63patch](https://github.com/RdWing/z63patch) and [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch) informed EXPEED 7 video, RAW, and Log engineering, feature concepts, and documentation.
- **Face Priority AF Reference (`50-face-priority`):** [BCLWC/Z502-Patch](https://github.com/BCLWC/Z502-Patch) by **BCLWC** served as the reference for Face Priority AF integration and design.
- [YCX81/z8-extended](https://github.com/YCX81/z8-extended) by **YCX81** provided the reference for Single-point AF subject detection (`47-spaf-subject-detection`) and AI AF tuning (`51-ai-af`). The `v0.5.8-beta3` Phase 2 upgrades to Face priority AF (`50-face-priority`) and AI AF tuning also draw on this work.
- **Default Bird 744 AF Weights (`E7.5-preview`):** Retrained EXPEED 7 bird-detection weights by **Hayes** — [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview) ([CC BY-NC-SA 4.0](https://github.com/NNIIYYYX/e7.5-preview/blob/main/LICENSE); repackaged unmodified into Nikon Zf `C 3.01` NOR job 744 container and selectable in `ZfFirmwareRepacker`).
- **Optimized EXPEED 7 Subject-Detection Weights:** People, Animal, Bird (`V4`/`V3_CAL`/`V3`/`V2`), Vehicle, Airplane, Auto Animal, and Auto Vehicle weights from [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) by **YCX81** (CC BY-NC-SA 4.0 with a permission for commercial photography, same model set as [QHXWL/zf-afmodels](https://github.com/QHXWL/zf-afmodels)).
- **Standalone Keyboard Reference:** QWERTY keyboard module also published standalone as [QHXWL/zf-keyboard](https://github.com/QHXWL/zf-keyboard).
- **Independence & Warranty:** Not affiliated with or endorsed by Nikon Corporation, WonderLantern/Fenestra, AnyZcam, Sony, RED, Apple, or Adobe. Contains zero Nikon firmware, zero decrypted/modified images, and zero key material. Provided **as is, without warranty of any kind**. See [Known limits](known-limits.md).
