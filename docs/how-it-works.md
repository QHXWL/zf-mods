<p align="right"><b>English</b> | <a href="how-it-works.zh-CN.md">简体中文</a></p>

# How `zf-mods` Works

The current build (03.01.06, B-HWFIX2-r1) is a feature library applied straight to your stock firmware: `tools/firmware/library/build.py` writes one modded EG from the user's `eg2110_030100.bi`, then packages it. 24 feature files, one build, every feature — features share menus/tables and cannot be picked individually.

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

Added code lives in Window-2 caves below `0x40A00000`. Invariants checked by the static audit on B-HWFIX2-r1: 0 stores from cave code to read-only ranges (XIP code range and the RO-guard window `0x0A02BC6000..0x0A02BC9000`), 0 changed bytes in the `.wlm` range, 0 unsane `adrp` words in code patches. The battery HUD is native firmware code now (`22-battery`), not a card module.

## 3. Build, version and CRC sealing

`build_eg` checks the stock EG SHA-256, checks each feature file's hash
against `library.json`, applies all features, then seals:

- Version: `Ver.03.01.06` written at the three file offsets
  (`0x14EAA8C`, `0x4A9A5B2`, `0x4B7A588`); no feature may write them.
- CRC: CRC-16/XMODEM over the image in the final 2 bytes; residue must be 0.

## 4. Packaging (`package.py`)

The update file is rebuilt from the user's package, never from stored bytes:

1. Verify package size/SHA-256; decode the body with the user's XOR stream
   (`--stream` path only) and check `SHA1(body + k8) == digest` at `0x240`
   (`--k8` is the 8-byte digest suffix).
2. Swap the EG in at body offset `0x8E0D4`; relabel `eg2110_030106.bi` at
   `0x70`; write the body CRC and zero the tail.
3. Recompute the digest `SHA1(body + k8)` (20 bytes at `0x240`) plus the
   12-byte LCG-derived tail after it, re-XOR with the stream, and prepend
   the original header. Nothing here prints or stores key material.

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

Known deviation: 988 `.text` records remain split-word (padding blocked by
neighbouring-feature bytes). The build is byte-identical regardless; this is
flagged for a future minimality pass.

## 6. What verification does not prove

`verify.py` proves byte accounting only. Static audits prove the bytes are
where the patches claim. QEMU proves boot/menu behaviour on an emulator.
None proves recording, sensor timing, card bandwidth, camera update
admission or installation — those need the exact artifact on hardware.
