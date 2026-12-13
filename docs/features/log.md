<p align="right"><b>English</b> | <a href="log.zh-CN.md">简体中文</a></p>

# Log curves, High ISO NR and black level

- **Library features:** `15-log` "Log3G10 and S-Log3", `23-log-nr`
  "High ISO NR in Log", `24-black-level` "Stills black level flicker fix"
- **Firmware:** 03.01.06 (B-HWFIX2-r1), candidate SHA-256 `69aa2e71…c16`
- **Status:** Implemented in firmware (lane 6). Static-verified.
  Colour rendering and the black-level register are hardware-owed.

<p align="center"><img src="../images/log3g10-tone-mode.png" width="460" alt="Log3G10 tone mode row"></p>

## Log icons and labels

- ZR Log3G10 PNG copied verbatim to icon `0x7358` (108×36).
- Generated S-Log3 `0x7359` and N-Log `0x735A` wordmarks (108×36, ct0),
  rendered at 3× with box-blur AA.
- Raise bound `cmp #0x57→#0x66` (`0x40980008/88`); HUD swap hook at
  `0x40752F6C`; builder subbadge mode=1 at four sites; `NCTG` typo fix.
- File-type naming follows each clip's curve (Log3G10 / S-Log3 / N-Log);
  playback label hook at `0x4065AB58` (label port, PB_INFO-gated).

## High ISO NR in Log (G12) — implemented, static-verified

- Menu row offers **Off / Low / Normal / High** (hook `0x40EED7D0`
  `cmp #2→#3`, plus NR/TDNR/header-copy hooks).
- Tables derived at build time in lane 6: 83 dedup tables,
  131,632 B, total cave 138,168 B at `0x4296C000`
  (TDNR `f0306384…`, FIXED `228471ef…`, EXT `9778b6d6…`).
- Derivation replaces Zf stock columns where ZR Log ≠ ZR SDR,
  reproducing the G12 dossier layout exactly. Not hardware-tested.

## Black level (G13)

- SPI packets: PKT header at `0x409C1000` (`0x08302881` FAST /
  `0x01302881` SLOW), seven hooks including DISPATCH(4)-last order.
- Menu: PT[0x633] "Stills black level" (tids `0x61A3/0x61A4`, items
  `0x5B33/34`, DSID `0x06001E39`), plus CSM-d row `0x32C2` patched
  in place.
- **Unverified note:** IMX410 register `0x2830` is in a 12-bit SPI
  address space (`&0xFFF = 0x0830` aliasing to be checked). The header
  words are isolated for a one-word swap if hardware shows otherwise.
