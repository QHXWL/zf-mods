# Zf C3.01 patch toolkit

Stock-to-preset builder for Nikon Zf firmware C 3.01. The user supplies the exact
stock update package; the toolkit ships only reviewed sparse-delta recipes
(replacement bytes for merged changed windows) and applies them, then verifies
the result with an independent verifier.

No Nikon firmware, stock bytes, key material, XOR stream, or private card image
is included in this repository or the toolkit archive.

## Layout

- `patch.py` — build CLI (`--check` read-only inspection; `--presets … --output …`
  builds). Never overwrites: the output directory must not already exist.
- `verify.py` — independent verifier. Imports nothing from the builder; catalog
  and recipe parsing are re-implemented. Checks recipe integrity, input/output
  identity, the requested selection, every changed window, and every preserved
  byte.
- `zfpatch/` — builder library (`catalog.py`, `recipe.py`, `builder.py`).
- `../presets/catalog.json` — feature catalog, preset statuses (buildable or
  blocked with reasons), conflict rules, reviewed output identities.
- `../presets/recipes/` — reviewed sparse-delta recipes and delta blobs.

## Usage

```sh
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin --check
# No selector: builds the catalog default (full final route) and prints
# the final package / EG / recipe hashes.
python3 -B toolkit/patch.py /path/to/Z_f_0301.bin \
  --output /new/empty/path
python3 -B toolkit/verify.py /path/to/Z_f_0301.bin \
  /new/empty/path/Z_f_0301.fenestra-v2-compose-final-030102.research
```

The input must be the exact stock package
(`SHA-256 bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`,
107,820,261 bytes). Modified inputs are rejected.

The CLI and Mac app default to `fenestra-v2-compose-final` — the full final
route: Fenestra v2 runtime (the default runtime base) + 29-language unlock +
all composed stages, from exact stock via the reviewed recipe. It builds
package `88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa`
(EG `da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680`,
recipe `0bc22c5174bab91a4677e1e0e2d6f21b71bb88512cda4f5ef9c09f75b258a8e5`).
Pass `--presets language-29-only` to explicitly choose the language unlock by
itself, or `--presets fenestra-v2-language` for the runtime base alone. An
explicit selection replaces the default and must match a reviewed preset or
combination.

## Evidence scope

Outputs keep a research suffix and never end in `.bin`. A successful build and
verification proves local byte/integrity equivalence to the reviewed candidate
only. It is not QEMU behavior evidence, camera update-menu admission, flashing
safety, or physical feature evidence.

The default `fenestra-v2-compose-final` preset reproduces the final composed
candidate above (body SHA-256
`21bb9aff6f8cb5dcbe2203fc6e2c34d679cabe3537b1b15e520ed2175bef587a`). The
`fenestra-v2-language` preset reproduces the pinned Fenestra v2 candidate
(`SHA-256 22e62314970cd922d6f41af00286073451352fb1320bbc617751213908058211`,
EG `e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9`,
identity `03.01.02`). The independent `language-29-only` preset reproduces package
`9bf65619af14a7afd9fdec34b9a2d5f72596c68dbcde483e62f983ad913b908a` and EG
`497385d1d63165125dcc511514b14fa9e393661a43918bc844701ed45c395416` without Fenestra.

The source CLI `tools/firmware/build_stock.py --stock … --output-dir …` also
builds the default (full final route) with stock alone. Its explicit
`--preset video-research` branch is the separate maintainer source-build
route: it requires additional local repack inputs that are not part of a
release. Keep those inputs private; maintainers supply them explicitly and
they are never shipped. Each build requires a fresh output directory.
NLoader and Fenestra+NLoader fail explicitly until their runtime relocation and
startup/menu coexistence are implemented. Standalone video/colour selections
remain blocked on the feature and exact-candidate gates in the catalog; no
recipe is invented. Several groups are composed into the default final preset
with their exact-artifact acceptance items still owed.

## Architecture and attribution

Clean-room implementation informed by the pinned reference architectures; see
`NOTICE.md`.
