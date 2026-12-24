# Credits and distribution notice

zf-mods · Copyright (C) 2026 QHXWL.

Project material is licensed under [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](LICENSE) (`CC BY-NC-SA 4.0`) with the [additional commercial photography permission](EXCEPTIONS.md) granted by the relevant licensor. Those terms do not grant rights to Nikon firmware, trademarks or other third-party material.

## Upstream work

- [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra/tree/67ca45f4a6d49a095ddf7ddb1dccd5954a56c780) supplies the Zf link81 platform and SDK design. Its CC BY-NC-SA 4.0 terms and additional permission apply to its material. The integrated build adapts card polling, menu dispatch, the Setup layout and firmware version comparison. The SDK headers used by the separate module sources remain upstream.
- [AnyZcam/ZFlashKit](https://github.com/AnyZcam/ZFlashKit), [AnyZcam/ZFlashCore](https://github.com/AnyZcam/ZFlashCore), and [AnyZcam/ZFlashCli](https://github.com/AnyZcam/ZFlashCli) by **AnyZcam** supply the keyless USB SAPP bootloader protocol, `sapp` host CLI, and `SAPPLED.BIN` (a build of the unmodified ZFlashCore v0.2.1 source, `a4e9eb9`, with its own `--dev-extract` option, SHA-256 `f5e90f13be9b2013ad640a120ca506704381459377ed7a6ce532a9742629d2f5`, 324,028 bytes) under CC BY-NC-SA 4.0. The `sapp` CLI is revision `5ef61fa3aa4a` with local changes in `ops.go`. They are bundled in `zf-mods`, `ZfFirmwareRepacker.app`, and release assets for direct NOR flashing and emergency recovery.
- [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) supplies the experimental Zf machine model. The historical v0.2.0 menu screenshots are guest display captures from local emulation. They show Nikon's interface with the project's added controls.
- [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview) by **Hayes** supplies the retrained EXPEED 7 bird-detection weights (`PCNNP744_E75_PREVIEW.BIN`, job 744) used as the default Bird AF model in `33-afmodels` and selectable in `ZfFirmwareRepacker`. Licensed under [CC BY-NC-SA 4.0](https://github.com/NNIIYYYX/e7.5-preview/blob/main/LICENSE) (commercial use is not permitted; all derivatives must carry the same licence). Per upstream `NOTICE`: *Based on E7.5-preview by Hayes (https://github.com/NNIIYYYX/e7.5-preview). Changes: the 1,543,726-byte weight body (`ca275b00…eda5`) is embedded unmodified into the Nikon Zf C 3.01 job 744 NOR container (`0x423800B0`) and packaged as an XOR diff in `zf-mods` / `ZfFirmwareRepacker`.*
- [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) by **YCX81** supplies the optimized EXPEED 7 subject-detection weights (PCNNP 700, 740, 750 and 754, the Auto-mode QDATA animal and vehicle V2 detectors, and the selectable Bird 744 V4/V3_CAL/V3/V2, Vehicle CAL, and Auto V1/CAL variants) built into `33-afmodels` and selectable in `ZfFirmwareRepacker`. The same set is used by the card module [QHXWL/zf-afmodels](https://github.com/QHXWL/zf-afmodels). Copyright (c) 2026 YCX81, licensed under [CC BY-NC-SA 4.0](https://github.com/YCX81/expeed7-models/blob/main/LICENSE) with a [permission for commercial photography](https://github.com/YCX81/expeed7-models/blob/main/EXCEPTIONS.md). The weights are packed into the camera's firmware layout. Their notices are in `app/embedded/licenses/`. `app/embedded/stock-repair.zlib` also holds one of YCX81's published files for each of the seven subjects (`PCNNP700`, `PCNNP740`, `PCNNP744_V4`, `PCNNP750`, `PCNNP754`, `QDATA_ANI_V2`, `QDATA_VEH_V2`). The app uses them to bring back Nikon's original model in a camera that holds an unknown one. They are encrypted with a key made from the user's own C 3.01 firmware, so that the app alone gives no Nikon data. The same files are openly available from [the author](https://github.com/YCX81/expeed7-models) under the licence above.
- [RdWing/z63patch](https://github.com/RdWing/z63patch) and [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch) informed EXPEED video, RAW and Log research, feature concepts and documentation.

## What the release distributes

The release contains Python scripts, stock-relative changes, layout information, tests and documentation. Users supply the original Nikon Zf C 3.01 update. Complete firmware images, private packaging material, flash dumps, personal card contents and build logs are excluded.

The integrated work draws on Zf, Z5II, Z6III and ZR research. Some recording tables, menu resources, glyphs and artwork have third-party origins. The 5.4K badges are Nikon's own ZR badges, and the 5.4K bitrates and ProRes data rates are the ZR's values. No independent ownership or relicensing of those materials is claimed. The separate historical module sources include their own icon generators, runtime checks and format descriptors. Their provenance and test results apply to those modules only.

## Independence and warranty

This project has no affiliation with or endorsement from Nikon Corporation, WonderLantern or the Fenestra authors. The software is provided **as is, without warranty**. Firmware changes can cause data loss, card corruption or camera failure. A successful build or emulator test does not establish camera compatibility. See [known limits](docs/known-limits.md).

## Fonts in the desktop app

- [Inter](https://github.com/rsms/inter), copyright 2016 The Inter Project Authors, SIL Open Font License 1.1. The app contains a subset in two weights.
- [Hack](https://github.com/source-foundry/Hack), copyright 2018 Source Foundry Authors, MIT License, and Bitstream Vera, copyright 2003 Bitstream Inc.
- Noto Emoji (SIL Open Font License 1.1), Ubuntu (Ubuntu Font Licence) and emoji-icon-font (MIT) come with the egui library.

Chinese and Japanese text uses the fonts of the operating system. The licence texts of Inter and Hack are in `app/embedded/licenses/`.
