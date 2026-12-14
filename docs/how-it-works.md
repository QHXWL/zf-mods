<p align="right"><b>English</b> | <a href="how-it-works.zh-CN.md">简体中文</a></p>

# How `zf-mods` Works

The current release (`03.01.01` / `03.01.00` alternating, `B-HWFIX5-r1`) is a feature library applied straight to your stock firmware: `tools/firmware/library/build.py` writes one modded EG from the user's `eg2110_030100.bi`, then packages it. `22` feature files (`20-dual-slot`, `24-black-level`, and redundant `25-video-orientation` removed; `29-focal-length` added), one build, every feature — features share menus/tables and cannot be picked individually.

## 1. Feature records and the ops model (`zflib`)

Each `features/NN-*.json` file holds records
`[address, length, stock-hash, operations]`. Operations (`zflib.apply_ops`):

| Op | Meaning |
| --- | --- |
| `c` | copy `n` bytes from the user's stock firmware at a stock offset |
| `l` | literal bytes (this project's code/tables, stored as hex) |
| `z` | `n` zero bytes |
| `k` | keep stock (`n` bytes unchanged) |

**One writer per byte.** `apply_feature` refuses a record whose stock
preimage hash differs, and refuses any byte already claimed by another
record (a `written[]` bitmap). File order therefore does not change the
result, and `verify.py` re-checks independently: every byte differing from
stock is claimed exactly once, no claimed byte is missing.

**Stock-copy-only.** Bytes that already exist in stock are stored as `c`
(copy) or `k` (keep), never as stored stock bytes. The library contains no
stock Zf firmware data; it copies from the user's file at build time.
(Literal bytes are mostly this project's code; a minority matches Z6III/ZR
donor code/tables and Nikon glyph art — see the library README.)

## 2. EG address mapping

Records address the EG by virtual address (`zflib.off`/`va`):

- Code/XIP: `offset = VA - 0x40160000` for VA < `0xA0000000`.
- Data/DRAM: `offset = VA - 0x9FE091000` (e.g. VA `0x0A02808000` ↔ offset `0x4777000`).

Added code lives in Window-2 caves below `0x40A00000`. Invariants checked by the static audit and `tools/firmware/library/validation/` on `B-HWFIX5-r1` (`1,530` patches): 0 cross-lane overlaps, 0 intra-lane duplicate writes, 0 stores from cave code to read-only ranges (XIP code range and the RO-guard window `0x0A02BC6000..0x0A02BC9000`), 0 changed bytes in the `.wlm` range, 0 unsane `adrp` words in code patches, 0 discarded strings in the binary, and all orphaned base caves removed. Both `22-battery` and `29-focal-length` are native firmware code, not card modules.

`00-platform` also patches the two EG update version gates (`0x40FE9224` and `0x40FE9324`) from `strcmp(file, installed) > 0` to `strcmp(file, installed) != 0`, enabling `03.01.01` <-> `03.01.00` alternation and direct return to official `03.01.00` from `03.01.01`.

## 3. Build, version and CRC sealing

`build_eg` checks the stock EG SHA-256 (`0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8`), checks each of the `22` feature files' hashes against `library.json`, applies all features, then seals:

- Version: `build.py` defaults to `--version auto`, alternating between `03.01.01` and `03.01.00` via gitignored `local/.last_version` (starting at `03.01.01`; `--no-record-version` skips updating `local/.last_version`). `Ver.03.01.01` (or `Ver.03.01.00`) is written at the three file offsets (`0x14EAA8C`, `0x4A9A5B2`, `0x4B7A588`); no feature may write them.
- CRC: CRC-16/XMODEM over the image in the final 2 bytes; residue must be 0.

## 4. Packaging (`package.py`)

The update file is rebuilt from the user's package, never from stored bytes:

1. Verify package size (`107,820,261 B`) and SHA-256 (`bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`); decode the body with the user's XOR stream (`--stream` path only) and check `SHA1(body + k8) == digest` at `0x240` (`--k8` is the 8-byte digest suffix).
2. Swap the EG in at body offset `0x8E0D4`; relabel `eg2110_030101.bi` (or `eg2110_030100.bi`) at `0x70`; write the body CRC and zero the tail.
3. Recompute the digest `SHA1(body + k8)` (20 bytes at `0x240`) plus the 12-byte LCG-derived tail after it, re-XOR with the stream, and prepend the original header. Nothing here prints or stores key material.

## 5. Maintainer flow: extracting features

Code is developed and tested upstream (merge8 lanes, emulator), then frozen
into the library by `maint/extract.py` (numpy; maintainer-only, venv — see
[Building](building.md)):

1. Read the reference EG and the build history (`patches.json`).
2. Assign every differing byte to exactly one feature — its last writer in
   the history (range-based, log order).
3. Encode each record with `find_copies`/`encode`: runs present in stock
   become `c` copies, identical runs `k`, zero runs `z`, the rest `l`.
4. Regenerate `features/*.json` + `library.json`; then `verify.py` + tests.

Known deviation: `979` `.text` records remain split-word (padding blocked by
neighbouring-feature bytes). The build is byte-identical regardless; this is
flagged for a future minimality pass.

## 6. What verification does not prove

`verify.py` proves byte accounting only. Static audits prove the bytes and
invariants are where the patches claim. Multi-state QEMU gates prove
boot/shutter/menu behaviour on an emulator. None proves recording, sensor
timing, card bandwidth, camera update admission or installation — those need
the exact artifact on physical hardware.
