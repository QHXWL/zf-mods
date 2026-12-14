<p align="right"><b>English</b> | <a href="nraw.zh-CN.md">简体中文</a></p>

# N-RAW 6K and 4K

- **Library features:** `11-nraw` "N-RAW 6K and 4K", `12-open-gate`
  "Open gate rows, preview, playback and badges"
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (lanes 1–2). Static- and QEMU-verified
  (menus, `6K30` `P★/P` vs `O★/OG` logos, `i`-Menu); recording on a real
  camera is still owed. See [opengate-dx.md](opengate-dx.md) for the full
  Open Gate/DX row map.

<p align="center"><img src="../images/nraw-opengate-frame-size.png" width="460" alt="N-RAW Open Gate frame size menu"></p>

## Modes in 03.01.01 / 03.01.00

- **6K Open Gate (3:2):** jt5 modes 10/12 restored (`B-HWFIX3-r1`),
  OGKIND preservation, stock 6K 16:9 latch guard, TENC Slot-6 heights
  `0xFC8`. Active `6048x4032`, coded `6060x4040`.
- **6K 16:9:** active `6048x3402`, coded `6060x3410`. `6K 16:9` shows
  `P★/P`, while the `6K 3:2` Open Gate mode swaps to `O★/OG` via the appended
  `ft=6` `QMAP` pairs.
- **4K Open Gate (3:2):** active `4032x2688`, coded `4040x2692`.
- **4.0K FX 16:9:** active `4032x2268`, coded `4040x2276`.
- **4.0K DX 16:9:** active `3984x2240`, coded `3996x2248`
  (stock margins `{6,4,6,4}` — verified, not `{8,8,8,8}`).
- Rates are 30p/25p/24p for the 6K and 4K rows above. The DX
  3984x2240 60/50p labels (tids `0x6153/0x6154`) exist as descs
  3017/3018; see opengate-dx.md.

## DX Open Gate (DX32) — new rows

- DX32 mode rows in the 86-row `MODE_TAB` at `0x40954000`
  (N-RAW tids `0x615A..0x615C`, label `[DX 3:2] 3984x2656`).
- DX32 backends: size `0xA0F000` × 59 ring, TENC Slot-7 height
  2664, TDEC accepts `(3996,2664)`, scaler 2656, PBKIND/PBCLASS.
- Image-area unlock and kind-9 carrier latch via jt5 at
  `0x40928024` (no stock carrier writer exists — proven by scan).
  `B-HWFIX5-r1` preserves AF family `w0` and replaces the legacy
  `0x06000E65` full-word hydrate with a 1-byte encode (`0x10|clamp_ft`) /
  byte-0 kind decode in `lane1_ogkind_body`, so cold boot resolves `kind 6/9`
  with no hydrate window and the stock SNOR deadlock stays cleared.
- **FX 3:2 row expansion:** `ft=2/3` grew `12 -> 15` and `ft=4` `9 -> 12`
  modes (relocated tables `0x40957000..0x40959000`, cloned tiles, repointed
  counts). The `ft=2/3` `QMAP` O★/OG swap pairs are not added, so the three
  new H.265 tiles keep the `O★` strip icon in Normal/Basic tiers.

## Recording caveats

- **DX32 hw196 window is UNVERIFIED** (table-driven consumer
  unlocated). DX Open Gate recording geometry is the main hardware
  risk on this page; do not treat the menu rows as proof of capture.
- FHD Open Gate rows were **removed** (no bounded Type-14 backend).
- Quality tiers (High/Fine/Normal/Basic) are via the native Video
  quality row; the module-era 2.5/3.0 bpp clamp notes are historical
  module documentation, not re-asserted here.
- Cross-link: [opengate-dx.md](opengate-dx.md) is the canonical row
  map; this page does not duplicate it.
