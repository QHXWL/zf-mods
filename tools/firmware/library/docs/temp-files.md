# Working files moved out of the temporary folders

Moved on 2026-12-13 into `../local/`, which git ignores. It holds emulator output, screenshots and image
fragments that contain Nikon firmware data, and scripts with machine-specific paths. **Do not publish it.**

| Folder under `local/` | Contents |
| --- | --- |
| `scripts/emulator/` | menu, video and boot-check drivers (`gate.sh NAME IMAGE`, `start.sh`, `vm2.sh`) |
| `scripts/analysis/`, `scripts/lib/` | one-off firmware search and disassembly helpers |
| `scripts/lane-work/` | notes and scripts left by earlier fix lanes |
| `screenshots/`, `screenshots/harness/` | emulator screenshots |
| `images/` | candidate and probe images |
| `logs/` | emulator logs |
| `emulator/session/` | working folder of the scripts: `card/`, `out/` |
| `misc/` | scraps, including Zf files that were loose in the system temp folder |
| `docs/moves.tsv` | every move, old path and new path |

The old emulator runs (about 56 GB: earlier run state, run outputs and lane run folders) were deleted on
2026-12-13 at the user's request, so some `moves.tsv` entries no longer exist.

The emulator needs short socket paths, so `emulator/session/st` links to a folder in the system temp
directory. Only the state of the current run lives there, and it can be discarded.

Not moved: folders belonging to other projects or other sessions, and a few loose temp files that could not be
tied to this camera.
