<p align="right"><b>English</b> | <a href="opengate-dx.zh-CN.md">简体中文</a></p>

# Open Gate and DX Open Gate rows

- **Library features:** `12-open-gate` "Open gate rows, preview,
  playback and badges", `10-video-core` "Open gate and ProRes video
  core", `11-nraw` "N-RAW 6K and 4K"
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX4-r1`),
  reference EG SHA-256 `90377ec0…206`
- **Status:** Implemented in firmware (`lane 1`, 299 patches).
  Static- and QEMU-verified across menus, `i`-Menu, and Movie Live View HUD.
  DX32 recording geometry remains hardware-unverified (below).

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
