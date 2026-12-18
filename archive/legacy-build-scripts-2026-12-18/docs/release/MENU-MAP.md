# Menu map

Visible paths only. A row is behaviourally complete only when reopening
shows the saved value and the display or recording path reflects it.
"Older artifact" evidence never completes a row for a different build.

## Buildable presets

| Control | Visible path | Presets | Notes |
| --- | --- | --- | --- |
| Language | Setup → Language | All four | 29 languages instead of the region-limited stock list |
| Fenestra v2 runtime | (base runtime, no menu row of its own) | Final (default), `fenestra-v2-language`, phase-1 | Hosts Fenestra modules loaded from the card; final route also carries the in-root runtime deadline fix |
| Video file type | Video shooting menu → Video file type | Final, phase-1 | Adds N-RAW, ProRes 422, ProRes RAW rows to the stock types |
| Frame size / frame rate | Video shooting menu → Frame size / frame rate | Final, phase-1 | Rows valid for the selected file type; see mode tables |
| Image area | Video shooting menu → Image area | Final, phase-1 | FX / DX / 3:2 where the file type supports them |
| Video quality (N-RAW) | Video shooting menu → Video quality | Final, phase-1 | High / Fine / Normal / Basic |
| Video quality (ProRes 422) | Video shooting menu → Video quality | Final, phase-1 | HQ / 422 / LT / Proxy, in that order; star page PASS on predecessor `c3fd6908…57209` (same byte-identical starfix stage; `r20-stars/66-q422stars.png`) |
| Video quality (ProRes RAW) | Video shooting menu → Video quality | Final, phase-1 | HQ / Standard; star page PASS on predecessor `c3fd6908…57209` (same byte-identical starfix stage; `r20-stars/83-qprraw.png`) |
| Tone Mode / Log | Video shooting menu → Tone Mode | Final, phase-1 | Calibrated Log3G10 with badge; no standalone per-format log submenu selection; tone-page reachability hardware-verification-only |

## Composed stages (final preset only)

| Control | Visible path | Notes |
| --- | --- | --- |
| Native burst modes | Photo menu → Release mode (idx34, after Flash mode idx33; C15/C20/C25/C30 rows), quick picker / i-menu, pre-capture duration page | Row presence proven by descriptor dump on predecessor (bytes unchanged; QEMU clamp at idx33 reproduced on stock control = harness limitation, row/page bytes correct); picker/commit **hardware-verification-only**, no screenshot on any image. Bench: picker + 9-box screenshots, persistence on reopen, burst capture |
| Burst popups | C20/C25 popup pages | Implemented in candidate; screenshot proof owed |
| H/H+ depth | RAW quality area → depth rows and Sync on the depth page (descriptor idx12) | Page (four empty cells), Sync carrier and reopen PASS on predecessor, transferred by byte identity (HH window unchanged); 12/14-bit legs r23-proven; not enrolable in My Menu (menu-page path only) |
| Still image areas | Still image area selection (APS-H / 2.39:1 / 65:24) | Implemented in candidate; captured-file proof owed |
| Tone badges | Video file type format row (slot5/9) → RIGHT/Tone mode soft key → tone page 0x10E | Badge logic in candidate, exposure reverted to stock (no Tone row); **hardware-verification-only** (classifier state synthesis insufficient); bench: page opens per format, selection persists on reopen, reflected in recording |
| Battery HUD (firmware stage) | SETUP MENU → Battery percentage (directly after Battery info); percentage beside stock indicator | ON **emulator PASS** on predecessor (carrier 0→1 OCR+readback), carried by byte identity; reopen/OFF **hardware-verification-only** (MENU contact). Bench: reopen ON/1 → toggle OFF/0 |
| Starred-tier labels | Star suffixes on starred-tier label strings | Implemented in candidate; star pages PASS on predecessor `c3fd6908…57209` (same byte-identical starfix stage; `r20-stars/66-q422stars.png`, `r20-stars/83-qprraw.png`, `r20-stars/97-qnraw.png`) |

## Four-module card pages

| Control | Visible path | Notes |
| --- | --- | --- |
| Battery number | Fenestra menu → Battery display → Battery number (On/Off) | `zf-battery.wlm`; percentage beside the stock indicator |
| Top display mode | Fenestra menu → Top screen → Top display | `zf-topscreen.wlm`; Aperture (stock) / Battery % / Burst speed / Shots left |
| Demo / hello modules | Fenestra module list | Reference modules `demo-zf`, `hello-zf` |

The card layout exposes no other module pages.

## Not exposed in this release

The following are absent as buildable standalone selections, even where
composed stages or research candidates exist elsewhere:

- Independent per-format Tone Mode → Log submenus as a selection.
- Loader applications.
- Still black-level controls.
- Dual-slot RAW video modes.
- Standalone module pages for video, log, anamorphic, crop, focus, or
  thermal modules.

## Traces still owed

For each changed native page in the final candidate, the release record
still needs: parent and neighbouring rows, open → change/cancel/confirm →
reopen showing the saved value, the same selection through the i-menu,
command dial, and supported transfer paths, and — for recording rows — the
selected value at the encoder and in the resulting file, all on the exact
artifact. Existing screenshots in the source tree are historical evidence
for older artifacts, not proof for a current build. The specific unproven
items on the final EG are enumerated in [Known limits](KNOWN-LIMITS.md).
