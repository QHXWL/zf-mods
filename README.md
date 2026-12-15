# Nikon Zf mods · v0.2.0

[简体中文](<README.zh-CN.md>) · [Build guide](<docs/building.md>) · [Known limits](<docs/known-limits.md>) · [Changes](<CHANGELOG.md>)

Build an experimental firmware update for the **Nikon Zf running C 3.01**. The camera gains 6K N-RAW, 3:2 Open Gate video, ProRes, extra photo crops, RAW pre-release capture and an in-camera Pixel Shift merge. The controls live in Nikon’s menus. No card modules are needed for these features.

**Research release.** A failed update can disable the camera. Recording can lose data. No physical camera has verified this release. Keep original files and independent backups. [Read the limits before using a card.](<docs/known-limits.md>)

## Build from the Nikon download

Extract the [release](<https://github.com/QHXWL/zf-mods/releases/tag/v0.2.0>). Put your original Nikon C 3.01 update beside [merge.py](<merge.py>). From that directory run one command with Python 3.9 or newer.

```sh
python3 merge.py Z_f_0301.bin
```

The command writes `build/03.01.01/Z_f_0301.bin` and a verification receipt. It runs offline using the Python standard library. Your input stays unchanged. It requires no separate keys, decoded firmware, dependencies or previous builds. If your installed version is already `03.01.01`, see [choosing a target](<docs/building.md>). The script never writes to a camera or SD card automatically.

## Video recording menu

**Video quality** and **Anamorphic desqueeze** now show their current values side by side with their labels. For example, set N-RAW to **Fine★** and the lens ratio to **1.33x**. Returning to the menu shows **FINE** and **1.33x** on adjacent rows.

| Video recording menu | N-RAW quality picker |
|---|---|
| ![Emulated Video menu showing FINE and 1.33x](<docs/images/v020-paired.png>) | ![Emulated quality menu with Fine selected](<docs/images/v020-savedgrade.png>) |

Both screens come from the 03.01.01 build running in QEMU.

| Choose | What changes |
|---|---|
| [N-RAW 12-bit](<docs/features/nraw.md>) | 20 size and rate combinations, including FX 6K and DX 4K up to 60p in 16:9. Choose High★, Fine★, Normal or Basic. |
| [Open Gate and DX](<docs/features/opengate-dx.md>) | Use the taller 3:2 frame at 24p, 25p or 30p. Check the guide for each codec’s active area and VR restrictions. |
| [ProRes 422](<docs/features/prores.md>) · [ProRes RAW](<docs/features/prores-raw.md>) | 422 HQ, 422, LT and Proxy, plus RAW HQ and Standard. |
| [H.265 bitrate](<docs/features/opengate-dx.md>) | Choose 100%, 80%, 60%, 40% or 20% of the base rate. |
| [Log curves and noise reduction](<docs/features/log.md>) | Add S-Log3 and Log3G10 alongside N-Log. Adjust High ISO NR for supported non-RAW Log modes. |
| [Anamorphic desqueeze](<docs/features/anamorphic.md>) | Preview seven lens factors from 1.25x to 2.00x, or choose Off. Check aspect metadata in your editor. |

## Photography

| Choose | What changes |
|---|---|
| [Image area](<docs/features/crop.md>) | Add APS-H, 4:3, 2.39:1 and 65:24. Control Auto DX crop for photos and video. |
| [C15/C30 speeds](<docs/features/burst.md>) | Assign two of 15, 20, 25 and 30 fps to the release selector. Use pre-release capture with RAW in supported modes. |
| [H+ fps](<docs/features/hplus-fps.md>) | Keep standard 14-bit operation or target 14–17 fps with 12-bit RAW. |
| [Pixel Shift](<docs/features/pixelshift.md>) | Merge eligible sequences in camera. During capture, Nikon’s sequence controls take priority over custom audio and accelerated burst settings. |
| [Interval timer](<docs/features/interval.md>) | Set intervals shorter than one second. |

## Displays, sounds and settings

- Show [battery percentage](<docs/features/battery.md>) and [live focal length](<docs/features/focal-length.md>) on the shooting display.
- Load a [custom shutter sound](<docs/features/shutter-sound.md>) from the card.
- Choose from the [expanded language list](<docs/features/localization.md>). New controls use native menus, My Menu integration and [settings reset](<docs/how-it-works.md>).

The release includes the Fenestra link81 platform. The separate [top display](<docs/features/topscreen.md>), [focus spoof](<docs/features/focus-spoof.md>) and [thermal control](<docs/features/overheat.md>) module sources are historical experiments outside this merge. Avoid loading duplicate card modules. N-RAW uses NEV. R3D NE is excluded.

## Reproduction and attribution

[How it works](<docs/how-it-works.md>) · [22 feature files](<tools/firmware/library/README.md>) · [Checksums](<RELEASE-HASHES.txt>) · [Credits](<NOTICE.md>) · [License](<LICENSE>) · [Commercial photography permission](<EXCEPTIONS.md>)

Independent research by QHXWL. Nikon and WonderLantern have not endorsed this release. Supply your own original Nikon update. The release distributes scripts and patch data only.
