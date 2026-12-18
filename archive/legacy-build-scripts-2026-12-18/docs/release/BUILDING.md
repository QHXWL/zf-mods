# Building

## Prerequisites

- Python 3.10 or later (`python3 --version`).
- Your own official Nikon Zf C 3.01 update package, unmodified:
  - Name: `Z_f_0301.bin`
  - Size: 107,820,261 bytes
  - SHA-256: `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`
- Enough free disk space for one output directory per build (each output
  file is the same size as the stock package).

No compiler, firmware download, or network access is needed for the preset
route. The toolkit ships reviewed sparse-delta recipes: replacement bytes
for merged changed windows, checked against the exact stock identity. Your
stock file is read only; it is never modified.

## Check the input

```sh
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin --check
```

`--check` is read-only. It validates the stock identity, prints the
catalog default with its expected output identity (package, EG and recipe
hashes), and lists the buildable presets and the blocked presets with
their reasons. A modified, truncated, or previously built input is
rejected here.

## Build the default full route (final candidate)

The catalog default is the full route: exact stock → 29-language unlock +
Fenestra v2 runtime (the default runtime base) + every composed stage
(video root, runtime deadline, star labels, bounded ProRes RAW stop,
battery HUD stage, still areas, log fixes, native burst, popup coverage,
tone badges, H/H+ depth/Sync, in-root badge/Log artwork, and a
tone-exposure revert to stock, plus the release cmp fix (20 stages
total; the tone exposure stages are net-reverted), applied
by the single reviewed recipe `fenestra-v2-compose-final`. The CLI and the
Mac app both default to it. The build prints the final hashes (package,
EG, input and recipe):

```sh
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin \
  --output /new/output/final
```

Explicit form (same result):

```sh
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin \
  --presets fenestra-v2-compose-final \
  --output /new/output/final
```

Expected final identities for this route:

| Item | Value |
| --- | --- |
| Output file | `Z_f_0301.fenestra-v2-compose-final-030102.research` (107,820,261 bytes) |
| Package SHA-256 | `88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa` |
| EG SHA-256 (79,144,343 bytes, identity `03.01.02`) | `da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680` |
| Body SHA-256 (107,819,653 bytes) | `21bb9aff6f8cb5dcbe2203fc6e2c34d679cabe3537b1b15e520ed2175bef587a` |
| Recipe SHA-256 | `0bc22c5174bab91a4677e1e0e2d6f21b71bb88512cda4f5ef9c09f75b258a8e5` (723 extents; delta 561,726 bytes, SHA-256 `228229b7467e02bfb6771a72d7b3219f72b2aeabafd346f91591864ff845106b`; 416,964 changed bytes) |

Stock-only apply reproduces the package above byte-for-byte. The same
stock input and preset always produce the same output bytes. Keep each
build in its own output directory: different presets can be compared by
their manifest contents and hashes.

## Build another preset

The output directory must not already exist. Each build writes a
`.research` candidate file, a `manifest.json`, and `SHA256SUMS.txt` into
the new directory.

Language unlock only:

```sh
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin \
  --presets language-29-only \
  --output /new/output/language-only
```

Fenestra v2 + 29 languages (runtime base only, no composed stages):

```sh
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin \
  --presets fenestra-v2-language \
  --output /new/output/fenestra-v2
```

Phase-1 video preset (Fenestra v2, 29 languages, and the baked
N-RAW/Open Gate, ProRes 422, ProRes RAW and Log3G10 paths):

```sh
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin \
  --presets fenestra-v2-video-phase1 \
  --output /new/output/phase1
```

Passing no `--presets` selects the catalog default,
`fenestra-v2-compose-final` (the full final route above). Selecting more
than one preset, or a blocked preset, is refused unless a reviewed
combination recipe exists in the catalog; currently none does.

## Expected outputs

| Preset | Output file name | Output SHA-256 | EG SHA-256 |
| --- | --- | --- | --- |
| `fenestra-v2-compose-final` (default, full route) | `Z_f_0301.fenestra-v2-compose-final-030102.research` | `88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa` | `da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680` |
| `language-29-only` | `Z_f_0301.language-29-030102.research` | `9bf65619af14a7afd9fdec34b9a2d5f72596c68dbcde483e62f983ad913b908a` | `497385d1d63165125dcc511514b14fa9e393661a43918bc844701ed45c395416` |
| `fenestra-v2-language` | `Z_f_0301.fenestra-v2-030102.research` | `22e62314970cd922d6f41af00286073451352fb1320bbc617751213908058211` | `e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9` |
| `fenestra-v2-video-phase1` | `Z_f_0301.fenestra-v2-video-phase1-030102.research` | `3a7041be5c9abd5167a66fcef8a29e1621c850f70545ca03182d7bb9b883a6a0` | `6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e` |

All outputs are 107,820,261 bytes with EG identity `03.01.02`.

## Blocked presets

The catalog marks the following selections **blocked as standalone
selections**; the builder refuses them with the recorded reason:
`nraw-open-gate`, `prores-422`, `prores-raw`, `log3g10`, `nloader`,
`fenestra-nloader`, `hplus-12bit`, `native-burst`, `per-format-log`, and
`still-crops`. See [Feature matrix](FEATURE-MATRIX.md). Note the
distinction: several of these groups are baked into the fixed default
full route as composed stages (with the unproven acceptance items listed
in [Known limits](KNOWN-LIMITS.md)), while selecting them on their own
remains blocked.

## Maintainer source-build route (separate, never the default)

A separate source-build route exists for maintainers producing new
candidates from checked source stages. It is **not** the user preset
route: it is reachable only by an explicit maintainer selection, needs
additional local repack inputs that are not part of a release, and its
outputs have no reviewed recipe until one is generated and catalogued.
Do not use it to reproduce the preset hashes above; use the commands on
this page. The one-command release orchestrator prints which route ran
and refuses the maintainer route for release admission.
