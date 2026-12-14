<p align="right"><b>English</b> | <a href="hplus-fps.zh-CN.md">简体中文</a></p>

# H+ fps and Recall Shooting Functions

- **Library feature:** `18-hplus-fps` — "H+ fps and RAW depth"
  (`tools/firmware/library/`; renamed from 18-raw-depth, history kept)
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (`lane 3`). Static- and QEMU-verified
  (`PT[0x61B]` 5-row UI/icons, `H+ 14–17 fps` deflicker auto-off, and
  `CSM f2 -> fn61/fn88` 6-mode `p598`/`p790`).

## 5-Option "H+ fps" (`Standard (14-bit)` `[frames]11` + `14–17 fps`)

- Page at Photo Shooting Menu `photo[12]` (`PT[0x61B]`, 5 rows), title tid
  `0x6030` (`H+ fps` / `H+连拍速度` / `H+連拍速度`).
- DSID `0x06001E36` (`item − 0x46A1 ∈ 0..4`, items `0x46A1..0x46A5`, factory
  default `0`):
  - **Option `0` (`0x6036` / `0x46A1`):** `Standard (14-bit)` (`标准 (14位)` /
    `標準 (14位元)`), menu icon `0x734F` = stock Nikon **`[frames]11`** (`0x0DB5`
    re-encoded at `wbits=11` with pure `0x00` transparent background), keeping
    stock 14-bit RAW at stock ~11 fps pacing.
  - **Options `1..4` (`0x6031/0x6032/0x6033/0x6035`, `0x46A2..0x46A5`):**
    `14 / 15 / 16 / 17 fps` with pure `0x00` transparent-background `72×36`
    `wbits=11` menu icons `0x10BF / 0x1493 / 0x735B / 0x735C`, selecting 12-bit
    RAW in `H+` with `{71, 66, 62, 58}` ms frame pacing.
- Live View `[frames]H+` badge (`0x17D8`) is **100% untouched**.
- **`H+ 14–17 fps` deflicker:** Options `1..4` grey out `Photo flicker
  reduction` and force `DSID 0x1F6E = 0`; Option `0` leaves it enabled.
  `asm/lane3_deflicker.S` @`0x409DAF00` (344 B) hooks `0x403ADC18` (scoped to
  `0x42CE9660`), `0x40EB41E8`, `0x40EB4634`, and `0x408ED950`; the gate is
  `H+` (`rel_a == 1 && rel_b == 0 && rel == 2`) with the option `∈ 1..4`.
- **`H+`-only 12/14-bit `RawAdBits` (`0x0600040A`):** only **`H+`**
  (`rel_a == 1 && rel_b == 2`) switches between 14-bit (`1`, Option `0`) and
  12-bit (`0`, Options `1..4`). `Single`, `Self-timer`, `Continuous L`,
  `Continuous H`, and `C15`/`C30` are forced to 14-bit through the stock tail
  `0x4019C2D0`; the H+ fps option DSID is never consulted outside `H+`.
  Guard `asm/lane3_rawguard.S` @`0x409DB180` (hook `0x4019C264`) returns with
  no `PROPSET` while a Pixel Shift / Interval / Focus Shift sequencer is
  active; `asm/lane3_rawstop.S` @`0x409DB200` calls `0x40F643EC` before any
  `RawAdBits` `PROPSET`. A whole-image xref proves the 12-bit selector
  `[0x4019C268, 0x4019C2D0)` is reachable only from `0x409DB1CC` (enforced in
  `verify_all_rows` §1e and `validate_code_and_pointers`).
- **Caller-1-safe pacing (`0x408D7D00`):** validates `x8 − x9 == 8` (immune to
  Caller 1 `w0 = 0x200` clobber) and applies `{71, 66, 62, 58}` ms only for
  `H+` Options `1..4` in 12-bit RAW; `Single`/`CL`/`CH` and Option `0` are
  byte-identical stock.

## Recall Shooting Functions (`fn61` & `fn88`) — Stock Zf Engine + All 6 Zf Release Modes

- Reuses Nikon Zf's compiled-in stock RSF state machine and subpages (`p553`,
  `p582..p600`, `p774..p792`) with minimal modification.
- **All 6 Zf non-timer release modes (`p598` & `p790`):** lists Nikon Zf's
  6 release modes instead of Z8 release modes:
  1. `Single frame` (`0x34A0`)
  2. `Continuous L` (`0x34A1` -> drills into `p600` `7..1 fps`)
  3. `Continuous H` (`0x34A2`, direct commit, `0x00101001`)
  4. `Continuous H (extended)` (`H+`, `0x3AF7`, `[frames]H+` `0x17D8`)
  5. `C15` (`0x34A3`, `[frames]15` `0x1493`)
  6. `C30` (`0x34A4`, `[frames]30` `0x1280`)
- **D01–D09 Zf adaptations:** 34-entry Zf ISO ladder (`ISO 64000 = APEX 344`),
  `D02` `p597`/`p789` subject-motion widget hide (`0x4051FAB4 -> 0x409D8200`),
  `D03` Bird/Airplane subject icons (`0x4051D768 -> 0x409D8300`), `D04` 73-row
  shutter ladder, and `D09` exposure-compensation dial veneer (`0x40E9AC58 ->
  0x409D83C0`).
