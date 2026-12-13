<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known Limits & Hardware Status

`zf-mods` 03.01.06 (B-HWFIX2-r1) is experimental firmware research. Review
every limitation below before installing anything on a camera. Evidence
labels are kept separate: source, static, QEMU, hardware, update admission,
installation. No package in this repository is certified for flashing.

## Verification status for 03.01.06 (honest)

- **Static:** independent static trace on the pre-fix image: 53 PASS /
  1 blocking FAIL / 4 SKIP-CONFIRMED. The one defect — lane-3 D02 veneer
  tail looping to its own hook (RSF-menu path only) — was fixed (2 words),
  the candidate rebuilt to EG
  `69aa2e7132954d1f1fe57ba67238026a49c545f9a38e4be916ddb82af4556c16`, and
  `audit_static.py` + the x30 audit re-run PASS on the final EG.
- **Library checks:** `verify.py` PASS on the reference image; unit tests OK
  (24 features). Package `94e8e2fb…` built byte-identical EG.
- **QEMU:** boot + shutter gates PASS (0 exceptions, stock control compared)
  on the pre-D02-fix image `a0608605…`; the D02 delta is RSF-menu only and
  was closed by static trace, not by QEMU. Menu tour is partial: Live View
  clean (H+ badge renders), Setup menu in zh-TW with no missing-glyph boxes;
  the File Type submenu and the full tour (all pages × languages, Reset-all
  execution, RSF pages) were not completed.
- **Hardware / admission / installation:** 03.01.06 has **not** been flashed
  or tested on a camera by the team; the package is staged on the developer
  card only. The first camera test (03.01.03) froze in video and the battery
  overlay path was broken — those failures drove the B-HWFIX2 fixes.
- QEMU does not qualify recording, sensor timing, card bandwidth, camera
  update admission or flashing. Older artifacts' results do not transfer.

## Known limits (03.01.06)

1. **Backup slot mode inert.** The menu stores the choice, but recording
   stays stock single-slot. Overflow and Proxy (RAW dual-stream) recording
   are active; Backup recording is not.
2. **DX Open Gate `hw196` window unverified.** The DX window register write
   is unwritten (table-driven consumer unlocated) and `plan.aux`/`meta` DX32
   bodies are not cloned. DX Open Gate recording geometry is unverified on
   hardware — main DX32 hardware risk.
3. **FHD Open Gate removed.** FHD OG rows were deleted (no bounded Type-14
   backend); tids `0x6155–59` are reserved/unused.
4. **4:3 still capture geometry stays Movie-DX.** Slot-5 menu/LV gating is
   fixed, but still capture sizing was not changed (top hardware-QA risk).
5. **Shutter sound Tier-1 only.** SD-card WAV via the stock SoundTest path;
   the "All modes" tier and `CUSTOM_SOUND` picker are not exposed.
6. **BlackLevel SPI `0x2830` unverified on IMX410.** The SPI register address
   is outside the proven 12-bit space; the toggle exists — hardware-check
   advised before relying on it.
7. **Split-word library records (deviation).** 988 `.text` records remain
   split-word because padding was blocked by neighbouring-feature bytes.
   The build output is byte-identical regardless; flagged for a future
   minimality pass.

## Card modules

Fenestra `.wlm` modules (topscreen, afmodels, demo, hello) are separate card
modules, not baked features. `zf-battery.wlm` is retired — the battery HUD
is native in 03.01.06 firmware — and was moved to `fw-backup/` on the
developer card. Use a clean card without `/FENESTRA/*.wlm` (power-cycle)
before any separately authorized firmware update. Copy with
`COPYFILE_DISABLE=1`, remove AppleDouble (`._*`) files, hash-verify on card,
`sync` and eject; staging is not installation evidence.
