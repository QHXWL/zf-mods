# Verifying

Two different checks exist. Do not confuse them:

1. **Candidate verification** (`toolkit/verify.py`) proves a built candidate
   matches its reviewed recipe byte for byte.
2. **Release verification** (`tools/release/check_release.py`) proves a
   release archive matches the trusted source tree and its manifests.

Neither check proves camera update admission, installation, or any
physical-camera behaviour.

## Verify a candidate

```sh
python3 -B toolkit/verify.py /path/to/Z_f_0301.bin \
  /new/output/final/Z_f_0301.fenestra-v2-compose-final-030102.research
```

With no selector the verifier checks the catalog default (the full final
route). Use the same `--presets` value you built with for any other
preset. A successful run prints `PASS` and checks, in order: catalog and
recipe integrity, the exact stock input identity, selection validity, the
reviewed output identity and file name, every declared changed window,
and every preserved byte outside those windows. The verifier imports
nothing from the builder; catalog and recipe handling are implemented
separately so a builder defect cannot mask itself.

You can also hash the candidate yourself and compare it with the expected
value in [Building](BUILDING.md#expected-outputs):

```sh
shasum -a 256 /new/output/final/Z_f_0301.fenestra-v2-compose-final-030102.research
# macOS; on Linux use: sha256sum <file>
```

Final-candidate identities to compare against: package
`88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa`, EG
`da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680`
(79,144,343 bytes), body
`21bb9aff6f8cb5dcbe2203fc6e2c34d679cabe3537b1b15e520ed2175bef587a`,
recipe `0bc22c5174bab91a4677e1e0e2d6f21b71bb88512cda4f5ef9c09f75b258a8e5`
(723 extents).

## Offline release verifier

The maintainer verifier (`tools/release/verify_v2.py`, shipped in the
source archive) additionally pins critical sites, black-level invariants
and — when the operator supplies the local package-digest inputs — the
package digest itself. For the final candidate its `compose-final`
profile passed every check including the digest check and stage identity.
The toolkit verifier above remains the user-facing byte-equivalence
check; do not read either result as camera evidence.

One older menu-integrity checker run against the final EG reports
141 pass / 19 info / 5 fail. Four findings are superseded log-lineage
checker expectations and one is the documented composed text-resolver
relocation; the findings are recorded as-is in
[Known limits](KNOWN-LIMITS.md) and were not masked by editing the EG.

## Host tests

```sh
python3 -B -m unittest discover -s tests/toolkit -v
```

The toolkit suite covers wrong stock input, corrupted recipes and outputs,
conflicting or blocked selections, non-overwriting behaviour, determinism,
and archive tampering. Tests that need the real stock package use synthetic
fixtures when it is absent.

## Check a release archive

Release archives are built by the maintainer tool
`tools/release/build_release.py` and checked with
`tools/release/check_release.py`:

```sh
python3 -B tools/release/check_release.py /path/to/release-directory
python3 -B tools/release/check_release.py /path/to/toolkit.zip --toolkit
```

A release directory check prints `PASS_LOCAL_DRAFT` for a draft and
`PASS_PUBLISHABLE` for the publishable route (hash-bound emulator boot
gate receipt for the exact EG plus a full offline-verifier PASS). It
verifies the source manifest, the toolkit manifest, the four-module card
archive, the detached `STARTUP-ZF.0` configuration, and
`SHA256SUMS.txt` against the trusted source. `PASS_PUBLISHABLE` means:
a consistent release whose exact EG passed the emulator boot gate and
offline verification. It is not a signed release and not camera evidence
of admission, installation, or recording.

## What verification does not prove

- That a camera update menu will admit the candidate.
- That the candidate installs or boots on a physical camera.
- That any menu row records correctly, at the claimed rate, grade, or
  colour mode.
- That an emulator result for one artifact applies to another build.

Evidence for those claims, where it exists at all, is recorded per artifact
in [Feature matrix](FEATURE-MATRIX.md).
