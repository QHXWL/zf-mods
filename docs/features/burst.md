<p align="right"><b>English</b> | <a href="burst.zh-CN.md">简体中文</a></p>

# Burst speeds and release modes

- **Library feature:** `17-burst` — "Burst speeds and release modes"
  (`tools/firmware/library/`)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (`lane 3`). Static- and QEMU-verified
  (`Photo[13]` cursor hover, drill-down, commit, 100% stock `CSM`, and the
  `C20`/`C25` + `C15`–`C30` menu paths).

## C20/C25 logos & C15–C30 RAW unlock

- **`C20`/`C25` logos restored:** in-place cave `0x409CFA30..50` writes
  `0x0A6D`/`0x1733` into `*id_io` for the `i`-Menu tiles, and
  `0x405E72B4 -> 0x409CFC50..8F` maps the Photo Shooting Menu summary to
  `0x1280` (`C20`) / `0x17E5` (`C25`), resuming at `0x405E72C0`.
- **`C15`–`C30` unlocked:** SDR gate `0x408D97AC -> 0x408D9848`; HLG stays
  locked; `CAP_UPDATE [69]/[279]` offered in SDR; i-Menu tiles `0x10`/`0x63`
  unlocked unless RAW-only; native `0x04001F0E` `L/M/S` publish with
  `[M+0x298]/[M+0x29C]` stamping. `Image quality`, `Image size` (`L/M/S`) and
  `RAW recording` are fully selectable in `C15/C30`.
- **`RAW recording` parity:** `.data 0x0A028EA920` (`PT[0x33].vec[3]`) points
  at stock `0x405E7FF8`, so the row behaves exactly as in `Single Shot`.

## C15/C30 speeds — regular Photo Shooting Menu style & 100% stock CSM

- **"C15/C30 speeds"** sits directly below `H+ fps` at **Photo Shooting Menu
  `photo[13]`** (count `51 -> 52`, item `0x33B1`, page `PT[0x68D]`), styled as a
  regular Photo menu item:
  - Full 90-record `0x3DC`-terminated event group `EVG_33B1` (`0x409D8500`)
    cloned from `photo[14]` (`arg -> 0x68D`), eliminating the `B-HWFIX3-r1`
    16-record cursor-hover lockup.
  - Subpage `PT[0x68D]` uses Photo menu page class `0x80001008`, Photo header
    template `0x43CABA28`, clean 6-slot `vec` (`0x409D9F00`), **no `d1` badge
    widget**, and **pure text-only option rows** (`flags = 0x00101000`,
    `icon = 0xFFFF`).
- **Custom Setting Menu (`CSM`) 100% stock:** `PT[0x183]` descriptor, `rows[96]`,
  `events[96]`, `PT[0x183].vec[0..5]`, `PT[0x3E9]`, and `My Menu cat[3]` are
  100% byte-for-byte stock (`f2` Custom controls and `g2` Custom controls
  (video) aligned). `C15/C30 speeds` is enrolled only in `My Menu cat[1]`
  (Photo Shooting Menu, relocated `CAT1_NEW` + `PT[0x3DD]`).
- Carrier semantics (`0x06001E57`): byte 0 selects C15 (`0/1/2 = 15/20/25 fps`),
  byte 1 selects C30 (`0/1/2 = 30/25/20 fps`); `0/0` is stock.

## Fixes preserved in 03.01.01 / 03.01.00

- **C15 25 fps halving fixed:** `(byte0 - 1) <= 1` at `0x408D95A0`.
- **HLG SDR gate restored:** real DS cells loaded via `0x408D8EA0` at
  `0x408D97E4/E8`, `0x408D98AC`, and `0x408D9808`.
- **Related:** 5-option `H+ fps` (`[frames]11` + `14–17 fps`), `H+`-only
  12/14-bit `RawAdBits`, and stock Zf 6-mode `Recall shooting functions`
  (`fn61`/`fn88`) are documented on [hplus-fps.md](hplus-fps.md).
