# Known limits

`zf-mods` is experimental research software. Review every limit below
before doing anything with a camera.

## Release status

- The default full-route candidate (`fenestra-v2-compose-final`: package
  `88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa`, EG
  `da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680`,
  body
  `21bb9aff6f8cb5dcbe2203fc6e2c34d679cabe3537b1b15e520ed2175bef587a`,
  recipe
  `0bc22c5174bab91a4677e1e0e2d6f21b71bb88512cda4f5ef9c09f75b258a8e5`,
  723 extents) is a **publishable research artifact**: exact-stock rebuild
  by the reviewed recipe, full offline verification PASS including the
  operator-supplied package-digest check (26 critical sites, black-level
  invariants, stage identity), and a hash-bound emulator boot gate PASS
  bound to this exact EG (compose-v2-r33 receipt gate: booted, MENU
  opened, Photo Shooting menu navigated to Flash mode, no faults), with
  no bypass. This EG also includes the stage-20 release cmp fix
  (`cmp w0,#9`, one byte at 0x405FD6B1 plus CRC tail): its diff vs the
  predecessor `6f7ce980…7dbe5` is exactly those 3 bytes, so every other
  window's bytes — including the H/H+ and battery windows — are
  identical to the predecessor proofs below. It has **not** passed
  camera admission, installation, hardware persistence, or physical
  recording gates. The composition receipt's separate final-composite
  flag remains false pending the parent gates below.
- The other buildable presets remain local integrity results only.

## Proven in emulation (this EG, or predecessor by byte identity)

- Boot gate **PASS bound to this EG**: the r33 gate statement records
  boot, MENU open, and Photo Shooting navigation to Flash mode with no
  faults (fuller frame/top-LCD evidence on the predecessor:
  frames 463→1077, MENU opens, DOWN redraws, top LCD 22→41, no
  unmapped/setup faults in the `r29/` run scans).
- H/H+ page **PASS (transfers by byte identity)**: proven on
  predecessor `6f7ce980…7dbe5` — page opens with four empty cells, Sync
  carrier set to 4, compression untouched, reopen shows the same page
  (`r29/47-hh.png`, `r29/51-sync.png`, `r29/54-re.png`; H/H+ row at
  descriptor index 12). The H/H+ window bytes are identical in this
  EG (the 3-byte diff is the cmp fix + CRC tail elsewhere), so the
  proof transfers. The 12-bit/14-bit legs were proven on r23.
- Battery toggle ON **PASS (transfers by byte identity)**: carrier
  `0x0A03E4E110` changed 0→1 with OCR + readback on predecessor
  `6f7ce980…7dbe5` (LEFT → one DOWN → OK, row directly after
  `Battery info`; `r29-battery2/15-bp.png`, `17-on.png`); the battery
  window bytes are unchanged by the 3-byte diff. Reopen-shows-ON and
  OFF→0 remain hardware-verification-only (gate 2).
- Star pages **PASS on predecessor EG `c3fd6908…57209`** (emulator
  screenshots `r20-stars/66-q422stars.png`, `r20-stars/83-qprraw.png`,
  `r20-stars/97-qnraw.png`; file-type rows `r20-run1/31-fttop.png`). The
  starfix stage is byte-identical in this candidate (stage extents
  verified identical); the pages were not re-captured on this EG, and
  physical recording on either artifact is still owed.

## Remaining gates on this exact EG

1. Tone-page reachability per format: **hardware-verification-only** (emulator input model cannot hold menu contact / classify submenu state). The stock path is
   verified statically (format-row slot 5/9, pf=0x10D → page 0x10E;
   tone hook 0x4019AEC0 intact; tone exposure is reverted to stock in
   this candidate, so there is no Tone row in the Video menu), but
   classifier state synthesis is insufficient to emit the format-row
   event in emulation.
   Bench procedure: Video shooting menu → Video file type → select a
   RAW format row (slot 5/9) → RIGHT / Tone mode soft key → tone page
   0x10E. Expected: the tone page opens for the selected format with
   its Log3G10 vs N-Log row/badges. Pass criteria: page opens per
   format; changing the tone selection shows in the page; reopening
   the tone page shows the saved selection; a recording made with the
   selection reflects it.
2. Battery reopen-shows-ON and OFF→0: **hardware-verification-only**
   (emulator input model cannot hold menu contact). Battery ON itself
   is proven on the predecessor and carried by byte identity (see
   above: carrier 0→1, OCR + readback); an
   earlier r29 attempt drifted to `Slot empty release lock`, and after
   the proven ON the MENU contact refused to reopen (carrier stayed
   1), so reopen-shows-ON and the OFF leg remain unproven here.
   Bench procedure: SETUP MENU → `Battery percentage` row (directly
   after `Battery info`); sequence LEFT → one DOWN → OK with the row
   highlight verified. Expected readbacks: row OFF/carrier 0 before
   (already proven ON leg: row ON/carrier 1 after OK); closing and
   reopening the menu still shows ON with carrier 1; toggling again
   returns row OFF with carrier 0. Pass criteria: reopen and OFF
   screenshot/readback on the exact artifact (cold-boot persistence
   is gate 5).
3. C20/C25 quick picker and nine-box i-menu: **hardware-verification-only** (emulator input model cannot hold menu contact / classify submenu state). No C20/C25
   screenshot exists on any image; the r29 session did not reach
   Release mode after battery navigation degraded. The clamp at Flash
   mode (index 33) is also reproduced on the stock control image in
   QEMU, so it is a harness limitation, not an image property — row
   and page bytes are correct. Row presence is proven on the
   predecessor EG (bytes unchanged here): the Photo Shooting descriptor (`0x0A028CFB10`, page 0x1B) has rows `0x408EC000`, events `0x408EC900`, count 50, with item `0x2C9E` (Release mode, label `0x03A3`) at index 34 immediately after Flash mode (index 33) — and H/H+ item `0x46A0` at index 12 after RAW recording. The emulator scroll stalled at index 33 due to input loss, not a missing row: the chain is wired. The remaining proof is the picker screenshot/commit on hardware.
   Bench procedure: Photo shooting menu → scroll to `Release mode`
   → select C20 (repeat for C25) → open the quick picker / i-menu.
   Expected: picker appears with the nine-box i-menu layout; the
   Custom Settings `Maximum shots per burst` chain is reachable.
   Pass criteria: picker and nine-box layout screenshots on the exact
   artifact; selection persists on reopen; a burst capture at the
   selected rate produces the mode's frame count (and the d3
   pre-capture duration page is reachable).
4. Burst / popup / stills visual captures on `da8a2bae…97680`.
5. Cold-boot persistence of settings/carriers, including battery
   persistence on hardware. (The boot-gate session on this EG was not
   an endurance run; no endurance claim is made for this hash.)
6. Camera admission / flashing and physical recording qualification
   (separate parent steps; nothing in this release performs them).

One older menu-integrity checker run on this EG lineage reports
141 pass / 19 info / 5 fail: four findings are superseded log-lineage
checker expectations and one is the documented composed text-resolver
relocation. The result is recorded as-is; the EG was not altered to
satisfy the older checker layout.

## Blocked selections

These catalog selections are blocked **as standalone selections** and
refuse to build: `nraw-open-gate`, `prores-422`, `prores-raw` and
`log3g10` preset selections; `nloader`; `fenestra-nloader`;
`hplus-12bit`; `native-burst` (d3 pre-capture and C15/C20/C25/C30 rows);
`per-format-log` (independent Tone Mode log submenus per file type); and
`still-crops`. Several of these groups are baked into the fixed default
full route as composed stages; that does not make the standalone
selections buildable, and their remaining acceptance items above remain
owed.

## Mode limits within the final and phase-1 presets

- The mode tables are implementation definitions and bitrate budgets, not
  blanket recording support. A defined row is not a qualified row.
- 6K N-RAW geometries are defined in the tables but are **not promoted**:
  no end-to-end recording, proxy, playback, or sustained-write evidence.
- High-rate DX N-RAW (50/60p) and DX full-HD high-frame-rate modes are not
  exposed as supported.
- ProRes 422 Open Gate, H.265 Open Gate, and 6K H.265 are not exposed.
- ProRes RAW buffer-full finalisation and stop behaviour are pinned
  source/static fixes in the candidate; an exact-artifact buffer-full
  recording is still required. ProRes RAW HQ bitrate is content- and
  card-dependent and can be buffer-limited on UHS-II SD media.
- Per-format log submenus, the S-Log3 asset family, and record-latched
  per-format persistence are not buildable selections. The presets carry
  the baked Log3G10 replacement; in the final candidate the tone
  exposure stages are net-reverted to stock and tone-page reachability
  is hardware-verification-only (gate 1 above).
- H/H+ depth rows in the final preset cannot be enrolled in My Menu
  (menu-page path only); the page/Sync/reopen path itself passes in
  emulation on this EG (see above).

## Black level

- The ProRes RAW black-pedestal correction is shipped in the video
  lineage and pinned byte-for-byte by the release verifier (hook, cave
  stub, companding knots, and stop-parity postimages in the patched
  profile; stock defaults in the others). It is depth-invariant: the same
  physical pedestal is 252 at 12-bit, 1008 at 14-bit, and 4032 at 16-bit,
  and one affine knot set maps the 16-bit value 4032 to the declared
  black 256 while keeping full white. Offline byte verification proves
  those bytes only — it does not prove the decoded black floor of a
  recording (see the bench items below).
- The following must **stay stock** and are asserted by the verifier:
  no override of the encoder black/white reference, no identity
  (uncorrected) knots in a patched profile, no thermal/temperature
  spoofing (it feeds ISP calibration), no zeroing of the MakerNote
  black field, and no per-ISO black offset. Stills, N-RAW and thermal
  black handling remain stock.
- Stills crop black (APS-H / 2.39:1 / 65:24) remains out of scope: the
  final preset's still areas run on the same full-frame readout (same
  pedestal, no per-crop black constant to patch), stills black handling
  stays stock, and no crop capture exists yet.
- Bench procedure, not a local proof: the non-HQ `aprn` black floor has
  never been measured (only HQ has a documented decode floor), and
  crop-mode dark frames have never been captured. Both need a lens-cap
  clip on the exact artifact with a decoded-floor check; the verifier's
  byte pins must not be read as a substitute for either measurement.

## Modules and card

- `zf-battery` and `zf-topscreen` are Fenestra modules (top-screen module
  13,148 bytes, SHA-256
  `bdc983fcc0c8ff3a38c60cc684b4548fb1d78b26f45cd4ec8480a9e1f53c2cd0`).
  The final firmware candidate separately carries a composed battery-HUD
  stage whose reopen/OFF persistence is unproven on this EG (gate 2
  above; the ON leg itself is proven — see Proven section).
- Standalone modules for video, log, anamorphic desqueeze, burst, crops,
  focus behaviour and thermal limits are research modules. They are not
  in the four-module card and their guides must not be read as release
  features. A retired multi-module suite is excluded: do not combine
  modules beyond the pinned four-module layout on the basis of this
  release.
- macOS AppleDouble (`._*`) files must be removed from the card; copy
  without extended attributes and verify on-card hashes before ejecting.
- Use a clean card without module files, and power-cycle, before any
  separately authorised firmware update.

## Evidence boundary

Emulator menu traces and host tests do not qualify encoded video, sensor
timing, card bandwidth, camera update admission, or installation. Physical
results belong to the exact artifact named in the result; a rebuild, even
a byte-identical-looking one, needs its own record. See
[Feature matrix](FEATURE-MATRIX.md).
