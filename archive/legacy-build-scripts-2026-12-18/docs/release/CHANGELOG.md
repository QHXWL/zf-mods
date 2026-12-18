# Changelog

## Unreleased — C 3.01 research integration

### Final composed candidate (default full route)

- The catalog, CLI and Mac app default is now the full final route,
  `fenestra-v2-compose-final`: exact stock → Fenestra v2 runtime (the
  default runtime base) + 29-language unlock + every composed stage
  (video root, runtime deadline, star labels, bounded ProRes RAW stop,
  battery HUD stage, still areas, log fixes, native burst, burst popups,
  tone badges, H/H+ depth/Sync, in-root badge/Log artwork, and a
  tone-exposure revert to stock plus the release cmp fix (20 stages), applied by
  one reviewed sparse recipe.
- Final identities: package SHA-256
  `88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa`
  (107,820,261 bytes,
  `Z_f_0301.fenestra-v2-compose-final-030102.research`); EG SHA-256
  `da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680`
  (79,144,343 bytes, identity `03.01.02`); body SHA-256
  `21bb9aff6f8cb5dcbe2203fc6e2c34d679cabe3537b1b15e520ed2175bef587a`;
  recipe SHA-256
  `0bc22c5174bab91a4677e1e0e2d6f21b71bb88512cda4f5ef9c09f75b258a8e5`
  (723 extents, delta 561,726 bytes SHA-256
  `228229b7467e02bfb6771a72d7b3219f72b2aeabafd346f91591864ff845106b`,
  416,964 changed bytes).
- Double-build repack byte-identical (package, body, EG, receipts);
  stock-only recipe apply reproduces the package byte-for-byte. Offline
  verifier PASS on every check including the operator-supplied
  package-digest check; hash-bound emulator boot gate PASS for this
  exact EG. Toolkit suite and firmware compose/menu subset passed on
  these artifacts (see the release registry for counts).
- Star pages PASS on predecessor EG `c3fd6908…57209` (emulator screenshots `r20-stars/66-q422stars.png`, `r20-stars/83-qprraw.png`, `r20-stars/97-qnraw.png`; file-type rows `r20-run1/31-fttop.png`), with the starfix stage byte-identical in this candidate. Boot gate PASS bound to this EG (r33 receipt). Supersedes the `6f7ce980…` candidate by exactly 3 bytes (stage-20 `cmp w0,#9` fix + CRC tail), so the H/H+ and battery proofs from that predecessor transfer by byte identity (windows unchanged).
- Remaining gates on this exact EG: tone-page reachability is hardware-verification-only (stock path, statically verified; exposure reverted to stock), battery reopen/OFF proven on r23 only, C20/C25 picker/i-menu screenshots owed, burst/popup/stills visual captures on this EG owed, cold-boot persistence, and camera admission/flashing plus physical recording — see [Known limits](KNOWN-LIMITS.md). One older
  menu-integrity checker run reports 141 pass / 19 info / 5 fail
  (superseded expectations + documented resolver relocation), recorded
  as-is.

### Base

- Exact stock input pinned: Nikon Zf C 3.01, 107,820,261 bytes, SHA-256
  `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`.
- Fenestra/WonderLantern v2 runtime fixes plus the 29-language unlock at EG
  identity `03.01.02` (`fenestra-v2-language`, package SHA-256
  `22e62314970cd922d6f41af00286073451352fb1320bbc617751213908058211`).
- The language unlock is also available on its own
  (`language-29-only`, package SHA-256
  `9bf65619af14a7afd9fdec34b9a2d5f72596c68dbcde483e62f983ad913b908a`).

### Integration

- Added the fixed phase-1 preset (`fenestra-v2-video-phase1`, package
  SHA-256
  `3a7041be5c9abd5167a66fcef8a29e1621c850f70545ca03182d7bb9b883a6a0`):
  Fenestra v2 and 29 languages plus baked N-RAW/Open Gate, ProRes 422,
  ProRes RAW and calibrated Log3G10 paths, reproduced from exact stock by
  a reviewed sparse recipe.
- Corrected the ProRes 422 label order to HQ / 422 / LT / Proxy with the
  matching star mapping.
- Kept the ProRes RAW black-pedestal correction and its stop-request
  finalisation path as source/static fixes; exact-artifact recordings
  through both paths remain owed.
- `zf-battery` and `zf-topscreen` remain independent Fenestra modules in
  the four-module card layout. The final top-screen module is 13,148
  bytes, SHA-256
  `bdc983fcc0c8ff3a38c60cc684b4548fb1d78b26f45cd4ec8480a9e1f53c2cd0`.

### Release engineering

- Stock-to-preset builder with non-overwriting output directories, and an
  independent verifier that imports nothing from the builder.
- Deterministic source and toolkit archives with manifests and
  `SHA256SUMS.txt`; a four-module card archive with a checked startup
  configuration and no pre-armed activation file.
- Blocked standalone selections refuse to build with their recorded
  reasons; composed stages stand only inside the fixed final preset.

### Verification status

Local byte integrity, full offline verification, and the hash-bound
emulator boot gate pass on the final artifact. Camera admission,
installation, hardware persistence, and physical recording qualification
are still owed and are not claimed by this release.
