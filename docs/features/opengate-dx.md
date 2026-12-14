<p align="right"><b>English</b> | <a href="opengate-dx.zh-CN.md">简体中文</a></p>

# Open Gate and DX Open Gate rows

- **Library features:** `12-open-gate` "Open gate rows, preview,
  playback and badges", `10-video-core` "Open gate and ProRes video
  core", `11-nraw` "N-RAW 6K and 4K"
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (`lane 1`, 660 patches).
  Static- and QEMU-verified across menus, `i`-Menu, and Movie Live View HUD.
  DX32 recording geometry remains hardware-unverified (below).

## Full Open Gate pipeline

- **`kind 6/8/9`:** the `hw5_lane1_zfcore_og.py` cave (4,704 B @`0x40973000`)
  removes the `kind 8` killers/vetoes and wires `lv.readout`, `sensor.jt5`,
  `plan.aux/meta`, `geom.scaler/isp_in/d980/active`, `af.family`, `be.pool48`,
  `prores.ring`, `E2`, `NCTG`, `og_icls` and the N-RAW
  `n6k_select6 11/13` + `geom.bayer {1,1}` + `JT3_OG` + `E54SLOT` paths.
- **`6K30` logos:** LV HUD pair table `0x42A072B4..CB` now serves the 16:9
  `P★/P` pairs, so `tab6` swapping is no longer a no-op, and
  `0x733D/8`, `0x733C/7`, `0x733B/6` are appended to the relocated `ft=6`
  `QMAP` (`0x40948310`). `6K 16:9` displays `P★/P`; `6K 3:2` Open Gate
  displays `O★/OG`.
- **1-byte SNOR `0x06000E65`:** `bl SNOR_SAVE` restored at `0x409F4128`; the
  DX 3:2 byte encodes `0x10|clamp_ft` and `lane1_ogkind_body` decodes the kind
  from byte 0 plus live size/rate, so cold boot resolves `kind 6/9` with no
  hydrate window.
- **`ft=2/3` `12 -> 15` and `ft=4` `9 -> 12` FX 3:2 modes:** relocated tables
  (`0x40957000..0x40959000`), widened banner/badge/greyout/DISP/strip tables,
  cloned tile widgets, and all pointer/count sites repointed; `ft=4` `QMAP`
  moves to `0x40958800`.
- **Summary/commit:** 22-row `PT[0x100]` @`0x40948000`, `LK1/LK2/MAT`
  `og_kind` matching, and `0x404E518C`/`0x404EF0E4` commit/clear.

## Modes per codec

- **H.265 & ProRes 422 4K Open Gate (`[3:2] 3840x2560`):** FX/DX switchable via
  `Choose image area`; lockup fixes (`frame_size 7→2` ×5 sites, aligned
  `hv_reg`/`hv_bld`, pool `0x4F` veneer, PAIR kind 8, Type `0x11`, ISP
  `0x40E41EA4` `0xA00`).
- **ProRes RAW Open Gate (`4032x2688`):** all 7 `size_code=4` backend hooks,
  ring size `0x24F8AC00`. See [prores-raw.md](prores-raw.md).
- **N-RAW 6K (`6048x4032`):** jt5 modes `10/12`, `OGKIND` preservation, stock
  6K 16:9 latch guard, TENC Slot-6 heights `0xFC8`. See [nraw.md](nraw.md).
- **DX 3:2 Open Gate (`[DX 3:2] 3984x2656; 30/25/24p`):** 86-row `MODE_TAB`
  @`0x40954000`, tids `0x6150..0x6152` (ProRes RAW `MODE_TAB[80..82]`) and
  `0x615A..0x615C` (N-RAW `MODE_TAB[83..85]`), plus `0x6153/0x6154` N-RAW
  `[DX] 3984x2240; 60/50p`.

## Custom `OG` (`O`) & `O★` (`Ostar`) badges + `[DX]` crop badge on DX 3:2

- All 15 `DX 3:2` custom icons (`0x735D..0x736B`, `64×32` + `72×36`, `wbits=11`)
  and all 4 display surfaces (`PT[0x10E]` Frame size/frame rate rows, `PT[0x100]`
  summary, `i`-Menu `64×32` tile, and Movie Live View `68×36` HUD on LCD & EVF)
  render custom Open Gate **`O★`** (`Ostar`) and **`OG`** (`O`) badges instead of
  stock `2160p` or `P★`/`P` badges.
- `lane1_commit_dx32` (`0x409F40E4`) latches `0x06000E65` (`kind = 9`) on menu
  commit, `lane1_233e_dx32` (`0x406A9530`) routes `DX 3:2` RAW (`30/25/24p`)
  through `MAP9` / `.Llvh_tab9`, and `lane1_area_dx32` (`0x40E9F564`) displays
  the **`[DX]`** crop badge (`area = 5`) instead of `[2.3x]` (`area = 7`).

## Limits

> **1:1 DX 3:2 at 60p is impossible on IMX410** (52.82 fps ceiling). Not attempted.
>
> **FHD Open Gate REMOVED:** rows deleted (`0x6155..0x6159` unbound).
>
> **DX32 hw196 window UNVERIFIED:** `plan.aux`/`meta` DX32 bodies not cloned;
> DX Open Gate recording geometry is the main hardware check.
