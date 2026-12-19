# Credits and distribution notice

zf-mods · Copyright (C) 2026 QHXWL.

Project material is licensed under [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](LICENSE) (`CC BY-NC-SA 4.0`) with the [additional commercial photography permission](EXCEPTIONS.md) granted by the relevant licensor. Those terms do not grant rights to Nikon firmware, trademarks or other third-party material.

## Upstream work

- [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra/tree/67ca45f4a6d49a095ddf7ddb1dccd5954a56c780) supplies the Zf link81 platform and SDK design. Its CC BY-NC-SA 4.0 terms and additional permission apply to its material. The integrated build adapts card polling, menu dispatch, the Setup layout and firmware version comparison. The SDK headers used by the separate module sources remain upstream.
- [WonderLantern/zf-qemu](https://github.com/WonderLantern/zf-qemu) supplies the experimental Zf machine model. The historical v0.2.0 menu screenshots are guest display captures from local emulation. They show Nikon's interface with the project's added controls.
- [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) by YCX81 supplies the optimized EXPEED 7 subject-detection weights (PCNNP 700, 740, 744 V4, 750 and 754, and the Auto-mode QDATA animal and vehicle V2 detectors) built into the firmware as feature `33-afmodels`. The same set is used by the card module [QHXWL/zf-afmodels](https://github.com/QHXWL/zf-afmodels). The upstream repository has no licence file; no independent ownership or relicensing of these weights is claimed.
- [RdWing/z63patch](https://github.com/RdWing/z63patch) and [XinmiaoZhao/NikonFirmwarePatch](https://github.com/XinmiaoZhao/NikonFirmwarePatch) informed EXPEED video, RAW and Log research, feature concepts and documentation.

## What the release distributes

The release contains Python scripts, stock-relative changes, layout information, tests and documentation. Users supply the original Nikon Zf C 3.01 update. Complete firmware images, private packaging material, flash dumps, personal card contents and build logs are excluded.

The integrated work draws on Zf, Z5II, Z6III and ZR research. Some recording tables, menu resources, glyphs and artwork have third-party origins. The 5.4K badges are Nikon's own ZR badges, and the 5.4K bitrates and ProRes data rates are the ZR's values. No independent ownership or relicensing of those materials is claimed. The separate historical module sources include their own icon generators, runtime checks and format descriptors. Their provenance and test results apply to those modules only.

## Independence and warranty

This project has no affiliation with or endorsement from Nikon Corporation, WonderLantern or the Fenestra authors. The software is provided **as is, without warranty**. Firmware changes can cause data loss, card corruption or camera failure. A successful build or emulator test does not establish camera compatibility. See [known limits](docs/known-limits.md).
