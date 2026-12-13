<p align="right"><b>English</b> | <a href="hplus-fps.zh-CN.md">简体中文</a></p>

# H+ fps and Recall Shooting Functions

- **Library feature:** `18-hplus-fps` — "H+ fps and RAW depth"
  (`tools/firmware/library/`; renamed from 18-raw-depth, history kept)
- **Firmware:** 03.01.01 / 03.01.00 alternating (B-HWFIX3-r1),
  reference EG SHA-256 `5a138b27…376`
- **Status:** Implemented in firmware (lane 3). Static-verified;
  QEMU boot/shutter gates pass. RSF menu path was covered by the
  post-verification D02 tail fix (below), not by a QEMU menu tour.

## "H+ fps" — 14–17

- Page at Photo menu `photo[12]` (`PT[0x61B]`, count 2→4), title tid
  `0x6030` "H+ fps" (served by the localization dispatcher).
- DSID `0x06001E36` (item−`0x46A1` ∈ 0..3, items `0x46A1..0x46A4`).
- Icons 14/15/16/17 fps: `10BF / 1493 / 735B / 735C`
  (tids `0x6031/0x6032/0x6033/0x6035`; `0x6034` is the help tid).
- `[H+]` icon `0x17D8` is **untouched**.
- **Pacing:** `{71, 66, 62, 58}` ms iff H+ with 12-bit
  (`w0==1 && w1==2 && w3==0`, clamp index 0..3); otherwise the
  stock table load. Single/CL/H pacing is byte-identical stock.

## Recall Shooting Functions D01–D11 (summary)

- **D01 ISO ladder:** 34-entry in-place rewrite (capacity exact,
  no growth; synthetic 64/80 rows eliminated). ISO **64000 =
  APEX 344** on the stock grid @`0x44C20AFC` (384 is Hi1.7).
  Finder simulation resolves the 64000 badge in p588/p780.
- **D02/p597 clean:** the veneer tail at `0x409D825C` originally
  branched to its own hook (infinite loop on p597/p789). Fixed
  post-verification to replay `sub sp,#0x80` and branch to
  `0x4051FAB8`; carried forward in `B-HWFIX3-r1` (`5a138b27…376`).
- **Bird/Airplane icons:** p788 already had 7 rows incl. Bird and
  Airplane subjects in base — no patch needed.
- **ExpComp dial override (D09):** veneer at `0x40E9AC58` forces
  the dial value when `w5!=0 && (w6&8)!=0`, preserving NZCV flags
  for the live `ccmp`; WR-clone tids untouched.
- **D04 limitation:** `[ptrB+0x178]` @`0x4051E2B4` **skipped** —
  on the fallback path `x8` is unset, so the load would dereference
  an undefined register. The hard-coded `0x32E4` cursor fallback
  is left as-is.
