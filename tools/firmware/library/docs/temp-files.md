# Local files and release boundaries

[Library guide](<../README.md>) · [Build instructions](<../../../../docs/building.md>)

Keep the original update separate from generated files. Both use the name `Z_f_0301.bin`. The default command puts the result and its receipt under `build/03.01.01/`. The alternate target uses `build/03.01.00/`. These directories are ignored by Git. Choose `--out` for a new build if one already exists.

The package merger has no saved version preference. The older maintainer command can use `local/.last_version` when `--version auto` is selected. That value records a previous build on this computer. It cannot identify the software installed on a camera.

Keep private material outside releases, including original or rebuilt firmware, decoded bodies, packaging inputs, flash images, card copies, build traces with original bytes, logs and camera identifiers. Never upload those files with an issue. For a build failure, share only the script version, platform, command with private paths removed, input SHA-256 and error text.

The release archive contains the Python tools, stock-relative records, layout, tests, documentation and licensing files. It can be checked by extracting into an empty directory, building both target versions and comparing the results with [the reference hashes](<../../../../RELEASE-HASHES.txt>).
