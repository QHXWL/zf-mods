# Using

This page lists the visible menu paths introduced or changed by the
buildable presets and by the four-module card layout. A path being listed
means the control exists in the candidate's menus; it does not mean the
mode is qualified for recording. Qualification status per row is in
[Feature matrix](FEATURE-MATRIX.md) and budgets are in
[Mode tables](MODE-TABLES.md).

No guide in this set instructs you to install a candidate on a camera. The
toolkit produces research-suffixed candidates and card archives only;
update admission and installation are separate, unproven steps. See
[Recovery](RECOVERY.md).

## Language unlock (all buildable presets)

- **Setup → Language**: 29 languages are offered instead of the
  region-limited stock list. The choice is stored in the camera's normal
  language setting.

## Fenestra v2 runtime (default full route, `fenestra-v2-language`, phase-1)

These presets include the Fenestra/WonderLantern v2 runtime fixes on top
of the language unlock (the final route also carries the runtime deadline
fix in its video root). The runtime is the base that Fenestra `.wlm`
modules load against; it does not by itself add the standalone research
modules to the card.

## Baked video paths (final preset and phase-1 preset)

The `fenestra-v2-compose-final` (default) and
`fenestra-v2-video-phase1` presets bake these groups into the firmware
candidate. They are part of those fixed presets; they cannot be selected
individually.

- **Video shooting menu → Video file type**: N-RAW, ProRes 422 and
  ProRes RAW rows in addition to stock types.
- **Video shooting menu → Frame size / frame rate**: the size and rate rows
  valid for the selected file type.
- **Video shooting menu → Image area**: FX, DX and 3:2 area choices where
  the selected file type supports them.
- **Video shooting menu → Video quality**:
  - N-RAW: High / Fine / Normal / Basic.
  - ProRes 422: HQ / 422 / LT / Proxy, in that label order.
  - ProRes RAW: HQ / Standard.
- **Video shooting menu → Tone Mode**: calibrated Log3G10 in the log
  position, with the Log3G10 badge. There is no per-format Tone Mode log
  submenu as a standalone selection in these presets; that selection is
  blocked, and tone-page reachability on the final candidate is
  classified hardware-verification-only (stock path, statically
  verified).
- Playback, proxy, and transfer behaviour follow the selected file type;
  per-row qualification is still owed (see the feature matrix).

## Composed stages in the final preset only

The default full route (`fenestra-v2-compose-final`, EG
`da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680`)
additionally composes these stages into the same candidate. Their bytes
are in the candidate; their exact-artifact acceptance is owed as noted:

- **Starred-tier labels**: star suffixes on the starred video tiers.
  Star pages PASS on predecessor EG `c3fd6908…57209` (emulator screenshots `r20-stars/66-q422stars.png`, `r20-stars/83-qprraw.png`, `r20-stars/97-qnraw.png`; file-type rows `r20-run1/31-fttop.png`); the starfix stage is byte-identical in this candidate (not re-captured on this EG).
- **ProRes RAW stop**: bounded stop finalisation behind the ProRes RAW
  rows. Exact-artifact buffer-full recording is still owed.
- **Battery HUD (firmware stage)**: battery percentage beside the stock
  indicator. ON is **proven in emulation on predecessor
  `6f7ce980…7dbe5`** (carrier 0x0A03E4E110 0→1, OCR + readback;
  LEFT → one DOWN → OK), carried by byte identity (battery window
  unchanged). Reopen-shows-ON and OFF→0 remain
  **hardware-verification-only** (MENU contact refused reopen after
  the proven ON). Bench: reopen menu shows ON/carrier 1, toggle back
  OFF/carrier 0, screenshot/readback-verified; cold-boot persistence
  on hardware is also unproven.
- **Still image areas**: APS-H / 2.39:1 / 65:24 still-area choices.
  Captured-file proof is still owed.
- **Native burst**: native burst release modes (C15/C20/C25/C30) and the
  pre-capture duration page. **Hardware-verification-only**: C20/C25
  are not reachable in the emulator harness and no screenshot exists
  on any image, although the Photo descriptor dump on this EG proves
  the Release mode row is present and wired (item at index 34, after
  Flash mode at 33; the emulator scroll stalled at 33 on input loss).
  Bench: Photo menu → Release mode → C20/C25 quick
  picker + nine-box i-menu screenshots, persistence on reopen, and a
  burst capture at the selected rate.
- **Burst popups**: popup coverage for the C20/C25 modes. Screenshot
  proof is still owed.
- **Tone badges / exposure**: badge logic is in the candidate and tone
  exposure is reverted to stock (no Tone row in the Video menu).
  Opening the tone page per format is **hardware-verification-only**
  (emulator input model cannot classify submenu state; stock path
  slot5/9 pf=0x10D → 0x10E verified statically, hook 0x4019AEC0
  intact). Bench: Video file type row → RIGHT/Tone mode soft key →
  tone page opens per format, selection persists on reopen and is
  reflected in a recording. Tone visual gates are still owed.
- **H/H+ depth**: H/H+ depth rows beside RAW recording, with Sync on the
  depth page (menu-page path only; these rows cannot be enrolled in
  My Menu). Page (four empty cells), Sync carrier and reopen PASS in
  emulation on predecessor `6f7ce980…7dbe5` (`r29/47-hh.png`,
  `r29/51-sync.png`, `r29/54-re.png`), transferred by byte identity
  (H/H+ window unchanged; row at descriptor index 12); the
  12-bit/14-bit legs were proven on r23.

## Four-module card layout

The card archive contains exactly:

```text
FENESTRA/demo-zf.wlm
FENESTRA/hello-zf.wlm
FENESTRA/zf-battery.wlm
FENESTRA/zf-topscreen.wlm
FENESTRA/STARTUP-ZF.0
```

| Module | SHA-256 |
| --- | --- |
| `demo-zf.wlm` | `c15a4ab59b8dc77a78f0b0212e2edb1914699680f84de244c252e1e721b1d5da` |
| `hello-zf.wlm` | `bfeed60b46eb7870aeefb2db99a52566da4d66300a756ed178febe72a2deb41d` |
| `zf-battery.wlm` | `5a3ffeed64ea15a780e202b50e06aef2d30d72fe9bcc8225e87299b97fb7d8a2` |
| `zf-topscreen.wlm` | `bdc983fcc0c8ff3a38c60cc684b4548fb1d78b26f45cd4ec8480a9e1f53c2cd0` |

The top-screen module above is 13,148 bytes. `STARTUP-ZF.0` is a checked
AUTO-only configuration. The archive contains no pre-armed activation
file. Back up any existing `FENESTRA` directory before replacing it, copy
without extended attributes, remove AppleDouble files, verify hashes on
the card, and eject cleanly. Staging a card is not installation evidence.

Module pages (Fenestra menu, English text):

- **Battery display** (`zf-battery`): **Battery number** On/Off. Shows a
  percentage beside the stock battery indicator in Live View/EVF/HDMI.
- **Top screen** (`zf-topscreen`): **Top display** — Aperture (stock),
  Battery %, Burst speed, or Shots left.
- `demo-zf` and `hello-zf` are the reference demo modules.

The card does not contain the standalone video, log, anamorphic, burst,
crop, focus, thermal, or loader modules, and it does not contain retired
suite modules. Those are not part of this release.

## Not exposed in this release

Independent per-format log submenus as a standalone selection, loader
applications, black-level controls, and dual-slot video modes are **not**
buildable selections in this release. Do not look for a standalone
selector for them in the menus of these artifacts; the composed final
stages listed above are fixed parts of the default preset, not separate
selections.
