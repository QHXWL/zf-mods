# Local files and release boundaries

[Developer notes](../README.md) · [Building](../../../../docs/building.md)

Keep your original Nikon download separate from generated builds. Both use the filename `Z_f_0301.bin`. By default `merge.py` writes into `build/03.01.01/`, and `--version 03.01.00` writes into `build/03.01.00/`. The `build/` folder is ignored by Git. Pass a new `--out` directory if the target folder already exists.

`merge.py` does not store any version preference on disk. The lower-level maintainer tool `build.py` can read `local/.last_version` when run with `--version auto`; that file only remembers what was last built on your computer and cannot know what is installed on a camera.

Keep private and proprietary material outside this repository and any issue reports:

- Original or rebuilt Nikon firmware files (`Z_f_0301.bin`), decoded bodies or EG images.
- Private packaging material (`stream`, `k8`), flash dumps, card copies, build traces with original firmware bytes, or camera identifiers.

When reporting a build failure, share only the release version, operating system, Python version, command (with private paths removed), input SHA-256 and error output.

You can check a clean release archive by extracting it into an empty directory, building both `03.01.01` and `03.01.00`, and comparing them against [RELEASE-HASHES.txt](../../../../RELEASE-HASHES.txt).
