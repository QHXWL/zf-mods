<p align="right"><b>English</b> | <a href="opengate-dx.zh-CN.md">简体中文</a></p>

# Open Gate and DX Open Gate rows

- **Library features:** `12-open-gate` "Open gate rows, preview,
  playback and badges", `10-video-core` "Open gate and ProRes video
  core", `11-nraw` "N-RAW 6K and 4K"
- **Firmware:** 03.01.01 / 03.01.00 alternating (B-HWFIX3-r1),
  reference EG SHA-256 `5a138b27…376`
- **Status:** Implemented in firmware (lane 1, 232 patches).
  Static-verified. DX32 recording geometry is **UNVERIFIED** (below).

## Modes per codec

- **H.265 4K Open Gate:** lockup fixes — `frame_size 7→2` (×5 sites),
  aligned `hv_reg`/`hv_bld` lookups, pool `0x4F` veneer
  (`w1=4, blk=0xBB5600`), PAIR kind 8, J-MUX revert, Type `0x11`,
  ISP `0x40E41EA4` accepts `0xA00`. Full plan.aux/meta/ISP kind-8
  clones were skipped — record-start still carries hardware risk.
- **ProRes RAW Open Gate:** `4032x2688`, all 7 `size_code=4`
  backend hooks, ring size `0x24F8AC00`. See [prores-raw.md](prores-raw.md).
- **N-RAW 6K:** jt5 modes 10/12 restored (`11/13` fixed), OGKIND
  preservation, stock 6K 16:9 latch guard, TENC Slot-6 heights `0xFC8`.
  See [nraw.md](nraw.md).
- **DX32 rows (86-row `MODE_TAB` @`0x40954000`, desc @`0x40955000`):**
  tids `0x6150..0x6152` `[DX 3:2] 3984x2656; 30/25/24p` (ProRes RAW),
  `0x615A..0x615C` (N-RAW DX32); `0x6153/0x6154` `[DX] 3984x2240;
  60/50p`. Kind-9 latch at jt5 `0x40928024` (AF family `w0` preserved;
  `0x06000E65` SNOR video-boot deadlock fixed & cleared in stock modes).
- **N-RAW DX 60/50p:** the `0x6153/0x6154` DX 3984x2240 rows above;
  distinct from DX32 (`0x6150` range).

## Naming rule

- FX/DX Open Gate rows use `[3:2] 3840x2560` labels
  (tids `0x6140` / `0x6148`, already correct in base).
- DX Open Gate rows use `[DX 3:2] 3984x2656` (`0x6150..0x6152`,
  `0x615A..0x615C`). The `[3:2]` vs `[DX 3:2]` prefix is the
  area distinction; do not read `[3:2]` alone as DX.

## Limits

> **1:1 DX 3:2 at 60p is impossible on IMX410** (52.82 fps ceiling,
> 2900-line readout vs 2556-line 59.94p budget). Not attempted.
>
> **FHD Open Gate REMOVED:** rows deleted (no bounded Type-14
> backend); tids `0x6155..0x6159` are reserved but unbound.
>
> **DX32 hw196 window UNVERIFIED:** table-driven consumer unlocated;
> plan.aux/meta DX32 bodies not cloned. DX Open Gate recording
> geometry is the main hardware risk — menu rows are not proof.

## Icons / preview

- Five `.data` icon tables repointed (97 entries); ft5/ft7 icon
  fixes; slots `0x735D..65`. 3:2 AF geometry, EVF PB alloc
  `0x18D800`, and pitch idx0 hook landed in the same lane.
