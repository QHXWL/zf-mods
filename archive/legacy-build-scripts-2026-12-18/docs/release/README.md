# Nikon Zf C 3.01 patch toolkit — release guide

This toolkit builds research candidates for the Nikon Zf firmware C 3.01
from a stock update package that you supply yourself. It does not contain
Nikon firmware, modified firmware, key material, private repack inputs, or
private device or card data.

> **Status: publishable research candidate, not camera-certified.** The
> default full route below is offline-verified byte-for-byte against a
> reviewed recipe and passed a hash-bound emulator boot gate for its exact
> EG. That does not prove that a camera will accept, install, or run a
> candidate, and it does not prove that any recording mode works on camera.
> Read [Known limits](KNOWN-LIMITS.md) and [Recovery](RECOVERY.md) first.

This project is not affiliated with or endorsed by Nikon Corporation.

## Exact stock input

| Item | Value |
| --- | --- |
| File name | `Z_f_0301.bin` |
| Size | 107,820,261 bytes |
| SHA-256 | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |

Modified inputs, truncated files, and outputs from earlier builds are
rejected.

## Default full route (final candidate)

The catalog default — and the CLI and Mac app default — is the full route:
exact stock → 29-language unlock + Fenestra v2 runtime (the default
runtime base) + every composed stage, applied by one reviewed sparse
recipe (`fenestra-v2-compose-final`, 723 extents). Passing no selector
builds exactly this candidate and prints its final hashes.

| Item | Value |
| --- | --- |
| Preset | `fenestra-v2-compose-final` (catalog default) |
| Output name | `Z_f_0301.fenestra-v2-compose-final-030102.research` |
| Package SHA-256 (107,820,261 bytes) | `88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa` |
| EG SHA-256 (79,144,343 bytes, identity `03.01.02`) | `da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680` |
| Body SHA-256 (107,819,653 bytes) | `21bb9aff6f8cb5dcbe2203fc6e2c34d679cabe3537b1b15e520ed2175bef587a` |
| Recipe SHA-256 (`fenestra-v2-compose-final.json`) | `0bc22c5174bab91a4677e1e0e2d6f21b71bb88512cda4f5ef9c09f75b258a8e5` |
| Recipe delta | 561,726 bytes, SHA-256 `228229b7467e02bfb6771a72d7b3219f72b2aeabafd346f91591864ff845106b`; 416,964 changed bytes in 723 extents |

Stock-only apply of the shipped recipe reproduces the package above
byte-for-byte; a double-build repack produced identical package, body, EG
and repack receipts. Offline verification of the exact candidate passed
every check including the operator-supplied package-digest check, and the
emulator boot gate passed bound to this exact EG hash (gate bound to
`da8a2bae…97680` only — any new EG hash needs its own gate evidence).
This EG differs from predecessor `6f7ce980…7dbe5` by exactly 3 bytes
(the stage-20 `cmp w0,#9` fix plus CRC tail), so the H/H+ and battery
window proofs from that predecessor transfer by byte identity; star
pages PASS on `c3fd6908…57209` with the same starfix stage. Remaining
acceptance items are listed in [Known limits](KNOWN-LIMITS.md).

## Other buildable presets

Exactly one reviewed preset is selected per build. Arbitrary combinations
are not buildable; the tool refuses a selection that has no reviewed recipe.

| Preset | Contents | Output SHA-256 |
| --- | --- | --- |
| `language-29-only` | 29-language unlock only, without the Fenestra runtime | `9bf65619af14a7afd9fdec34b9a2d5f72596c68dbcde483e62f983ad913b908a` |
| `fenestra-v2-language` | Fenestra v2 runtime fixes plus the 29-language unlock | `22e62314970cd922d6f41af00286073451352fb1320bbc617751213908058211` |
| `fenestra-v2-video-phase1` | Fenestra v2 and 29 languages, plus baked N-RAW / Open Gate, ProRes 422, ProRes RAW and calibrated Log3G10 paths | `3a7041be5c9abd5167a66fcef8a29e1621c850f70545ca03182d7bb9b883a6a0` |

All outputs carry EG identity `03.01.02` and a `.research` file name
suffix; none ends in `.bin`. Everything else in the feature catalog is
**blocked as a standalone selection** and is listed as blocked in
[Feature matrix](FEATURE-MATRIX.md). Several blocked standalone groups are
baked into the default full route as composed stages with their own
unproven acceptance items; a blocked row is never presented as a working
standalone feature.

## Quick start

Python 3.10 or later is required. Run from the toolkit root:

```sh
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin --check

# Default full route (no selector needed; prints the final hashes):
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin \
  --output /new/output/final

python3 -B toolkit/verify.py /path/to/Z_f_0301.bin \
  /new/output/final/Z_f_0301.fenestra-v2-compose-final-030102.research
```

The output directory must not already exist; outputs are never overwritten.
See [Building](BUILDING.md) and [Verifying](VERIFYING.md) for details.

## Card layout

A separate four-module Fenestra card layout exists (see
[Using](USING.md#four-module-card-layout)). It contains exactly four
`.wlm` modules plus a checked `STARTUP-ZF.0` configuration and no pre-armed
activation file. Fenestra modules are not baked firmware features.

## Evidence levels

Every claim in these guides is labelled at one of six separate levels:
**source**, **host/static**, **emulator**, **physical camera on a named
artifact**, **normal update admission**, and **actual installation**. An
emulator menu result is not recording evidence. A result for an older
artifact does not transfer to a newly built package; the exact artifact
hash is part of the claim.

## Documents in this set

- [Building](BUILDING.md) — prerequisites, preset commands, expected hashes.
- [Verifying](VERIFYING.md) — independent verification and release checks.
- [Using](USING.md) — visible menu paths and the card layout.
- [Recovery and disabling](RECOVERY.md) — returning to stock behaviour.
- [Known limits](KNOWN-LIMITS.md) — what is blocked or unproven.
- [Mode tables](MODE-TABLES.md) — format and quality definitions.
- [Menu map](MENU-MAP.md) — where each control appears.
- [Feature matrix](FEATURE-MATRIX.md) — status per feature, row by row.
- [Changelog](CHANGELOG.md)
- [Attribution and licences](ATTRIBUTION.md)
- [Release manifest](RELEASE-MANIFEST.md) — what a release archive contains.
