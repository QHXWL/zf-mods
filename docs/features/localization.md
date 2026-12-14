<p align="right"><b>English</b> | <a href="localization.zh-CN.md">简体中文</a></p>

# Localization dispatcher (mod texts)

- **Library feature:** `28-localization` — "Trilingual + 29-language
  mod texts" (`tools/firmware/library/`). Distinct from stock
  `01-language` "All menu languages".
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (lane 7, 202 tids, 399 unique
  strings). Static-verified; glyph-verified in code. Full menu tour in
  all languages was not completed (static trace only).

## Dispatcher

- `0x40338EE8 → b 0x409F9000`: frameless-leaf binary-search
  dispatcher in cave `0x409F9000`, strings at `0x43E32400`.
- Modes:
  - **mode 0** — fixed/custom mode-label tids (incl. `0x6150..0x615E`
    video-mode labels and polymorphic `Video quality` `0x600F..0x6014`).
  - **mode 1** — 4-slot trilingual + JA-KO tids: EN / zh-CN (blob2) /
    zh-TW (blob0) / JA-KO (incl. live `Pixel shift merge` status
    `0x6104` and `P-FOCAL` strings `0x60C1`/`0x60C2`).
  - **mode 2** — **29-language Z8 donor strings** (provenance: Z8
    `eg2070_031200.bi`). CK pool applies `例如→比如`.
  - **mode 3** — stock aliases (stock tid EN text asserted against
    the DB before aliasing).
  - **mode 4** — tail-jumps to preserved base handlers.
- **`B-HWFIX3-r1` updates:** added polymorphic `Video quality`
  (`0x600F..0x6014`), live `Pixel shift merge` status (`0x6104`), and
  `P-FOCAL` trilingual strings (`0x60C1`/`0x60C2`); removed
  `20-dual-slot` and `24-black-level` strings (`202` tids, `399`
  unique strings).
- **Glyph-verified 100% in code against `localization.db` (0 dropped
  slots)**; a failing zh/mode2 slot falls back rather than rendering
  missing glyphs.
- **Stock fonts untouched.** Fix `0x401E9A8C → b 0x401DE7D0`;
  ft2/3 title `0x600F→0x6185` via stub.

## Reserved tids

- `0x6150–0x615E` are reserved for video modes (DX32/FHD label
  range). `0x6155–0x6159` (FHD Open Gate) are intentionally
  **unbound** in 03.01.01 / 03.01.00 because lane 1 removed the FHD rows.
- `0x615D/0x615E` spares were pattern-completed; lane 1 does not
  consume them as new rows (modes already exist as rows 65–67).

## Note

- Chinese-Korean CK text uses `比如` where the Z8 donor had
  `例如` (CK `例如→比如` applied in lane 7). This is a donor-text
  correction, not a translation-policy change for other pools.
