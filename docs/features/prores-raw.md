<p align="right"><b>English</b> | <a href="prores-raw.zh-CN.md">简体中文</a></p>

# ProRes RAW (12-bit)

- **Library features:** `10-video-core` "Open gate and ProRes video
  core", `12-open-gate` "Open gate rows, preview, playback and badges"
- **Firmware:** 03.01.01 / 03.01.00 alternating (`B-HWFIX5-r1`),
  reference EG SHA-256 `e8479c3f…71e`
- **Status:** Implemented in firmware (lane 1). Static- and QEMU-verified
  (Open Gate menus, `P★/P` vs `O★/OG` logos, `i`-Menu); recording on a real
  camera is still owed. Canonical Open Gate/DX row map:
  [opengate-dx.md](opengate-dx.md).

## Modes in 03.01.01 / 03.01.00

- **4K 3:2 Open Gate:** `4032x2688` active / `4040x2692` coded,
  30p/25p/24p. All seven `size_code=4` backend hooks implemented;
  `B-HWFIX3-r1` fixes ring size `0x24F8AC00`.
- **4.0K FX 16:9:** `4032x2268` / `4040x2276`, 30p/25p/24p.
- **4.0K DX 16:9:** `3984x2240` / `3996x2248`, 30p/25p/24p,
  stock margins `{6,4,6,4}`.
- **DX32 Open Gate (`[DX 3:2] 3984x2656`, tids `0x6150..0x6152`):**
  kind-9 gated backends (AF family `w0` preserved; the 1-byte SNOR
  `0x06000E65` encode/decode removes the video-boot hydrate window), `0xA0F000`
  × 59 ring, rate rows in the lane-1 cave. See the DX32 warning below.
- **Pipeline:** `kind 8/9` Open Gate paths are wired through
  `plan.aux/meta`, `geom.scaler/isp_in/d980/active`, `prores.ring` and
  `og_icls`; `LK1/LK2/MAT` `og_kind` matching commits/clears via
  `0x404E518C`/`0x404EF0E4`.

## Grades and caveats

- HQ★ (`aprh`) / Standard (`aprn`) are selected in the **native
  Video quality row**; Standard is the default. The module-era
  Fenestra plugin switch is historical `.wlm` documentation.
- Card speed still applies: UHS-II SD sustains Standard far better
  than HQ. Treat HQ as short-clip oriented (module-era warning,
  unchanged by this firmware lane).
- **DX32 hw196 window UNVERIFIED:** the table-driven consumer was
  not located; DX Open Gate recording geometry may fall back to
  stock plan 11/13 FE geometry. **FHD Open Gate rows removed.**
- 1:1 DX 3:2 at 60p is impossible on IMX410 (52.82 fps ceiling);
  see [opengate-dx.md](opengate-dx.md). Black-level/stop parity
  hooks from the module era are not re-asserted for this firmware.
