# How the stock merge works

[Features](<../README.md>) · [简体中文](<how-it-works.zh-CN.md>) · [Build guide](<building.md>)

## A single collection of changes

The release groups 2,177 changes into [22 feature files](<../tools/firmware/library/library.json>). Several controls share the same menu, icons, settings and recording logic. All groups are applied together. Mixing releases or removing one group can break other controls.

| Groups | Role |
|---|---|
| 00–01 | Fenestra link81, update version handling and the expanded language list |
| 10–15 | File types, movie sizes and rates, N-RAW, 3:2 recording, ProRes, grades and Log |
| 16–19 | Photo areas, burst and pre-release, H+ speed and Pixel Shift |
| 21–23 | Desqueeze, battery percentage and Log noise reduction |
| 26–29 | Card sound, subsecond intervals, translated text and focal length |
| 30–32 | Menu assembly, settings reset and shared runtime behavior |

## From stock to a verified update

1. The [merger](<../merge.py>) requires the exact size and SHA-256 of Nikon’s original update. It verifies the index and each feature file against a pinned hash.
2. Each record contains an address, length, a short hash of the original main firmware bytes and a difference mask. Applying the mask to the corresponding original package bytes produces the new bytes at that position. All reads use the original file. The builder checks bounds and rejects overlaps.
3. The selected version supplies fixed changes for the version strings, directory label and integrity fields. These small differences are specific to the two reviewed outputs. The tool cannot repackage arbitrary modifications.
4. The completed package must have the expected size and SHA-256. The script writes it in a new directory, reads it back and adds a receipt. It needs no private packaging inputs or network service.

Maintainers can also [check a decoded image](<../tools/firmware/library/README.md>). The layout records distinguish executable code from data. Validation checks the stock preimages, complete replay, control flow, menus, recording tables, capture settings and artwork. A matching hash identifies the bytes. It does not establish vendor approval or hardware compatibility.

## How settings interact

- **Video quality** changes meaning with file type. The N-RAW grade uses one byte of a shared setting, leaving ProRes and H.265 values intact. A separate Nikon field keeps the original starred and unstarred badge classes. An inconsistent older selection falls back to High or Normal.
- **Pixel Shift** uses Nikon’s capture sequence. During that sequence the accelerated H+ timing, high-speed RAW handling and custom audio paths step aside. The separate [merge page](<features/pixelshift.md>) reads completed NEFs.
- **My Menu and reset** use Nikon’s menu and settings system. The build extends Reset all settings to include the new controls. Recheck old shortcuts and saved selections. A card settings export may omit custom fields. Allow a normal shutdown before removing power.
