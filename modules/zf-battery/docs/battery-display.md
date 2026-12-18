<p align="right"><b>English</b> | <a href="battery-display.zh-CN.md">简体中文</a></p>

# Nikon Zf C 3.01 shooting HUD (`APPLV`) and `zf-battery`

Technical notes behind `zf-battery` (module id `zf-battery`, DRAM cave `0x4127C000`). Addresses are
EXPEED 7 virtual addresses in the Nikon Zf C 3.01 EG image (load base `0x40160000`; RW `.data` VMA
`0x0A02808000`). Every pinned function, table, font descriptor, and cave page is checked by
`tools/verify_pins.py --eg /path/to/zf-c301.eg.bin`.

## 1. Architecture overview

`APPLV` (`0x4041C9D0..0x4044DB34`) drives the Live View shooting HUD across all three outputs using
three `FxGuiSurface` instances listed at `0x429E7840`:

| Pass | Surface VA | Target mask | Display | Sub-control rect offset | Stock white palette |
|---:|---|---:|---|---|---|
| `0` | `0x0A0341D808` | `1` | Rear LCD (`720×480` / `480×720`) | `sub0 + 0x04` | `0x3A` (`0xFFFFFFFF`) |
| `1` | `0x0A0341D920` | `2` | External HDMI (`720×480` / `480×720`) | `sub0 + 0x04` | `0x3A` (`0xFFFFFFFF`) |
| `2` | `0x0A0341DA38` | `4` | EVF (`1280×960` / `960×1280`, `1280×900`) | `sub0 + 0x14` | `0x1B` (`0xD2D2D2FF`) |

Because `APPLV` resets `*0x0A0341D3D9 = 0` and stock `sub0->parent = 0x0A0341D808` at the end of
every frame/redraw, `zf-battery` resolves the active display from the persistent EVF flag
`*(uint8_t *)0x0A033768A8` (read by `0x4039F1F0`) and `[applv_page + 0x18]`.

### Native HUD text object

- Allocates `FxGuiPool` slot `1199` (`0x403A1060`) and unused dynamic HUD label slot `280`
  (`0x0A0340A2A8 + 280 * 24`).
- Initializes the `FxGuiText` object directly via `0x403FB9A4(obj, spec)` with `visible = 0`,
  `fg_mode = 0x1000`, `bg_mode = 0x1000` (skip `clear_rect`), `bg_color = 0xFB` (transparent
  `0x00000000`, skipping `fill_rect` even on hidden frames), `h_align = 1` (LEFT), and `v_align = 2`
  (TOP) before inserting it into the active surface.
- All 14 native GUI calls execute on `"original.ui"` via `core.tasks`.
- Renders into hardware Plane 2 via `0x40400384(surface, 0, 0)` and presents Plane 2 only via
  `0x403F9D98(0x403F9D34, 2, mask)` so Plane 1 (menus) is untouched.

## 2. Key EXPEED 7 addresses

| Item | Address | Notes |
|---|---|---|
| `BatteryCheckService` percent | `0x0A03C96F44` | `uint32_t` `0..100`, double-read equal once per second |
| Active view pointer | `0x0A033749D0` | Shooting Live View iff `+84 == 3` and `+208 == 1` |
| Persistent EVF flag | `0x0A033768A8` | `0` = LCD, non-zero = EVF (`0x4039F1F0`) |
| `APPLV` layout mode | `0x0A02834AF8` | Clean Live View: `0` (normal), `9` (LV zoom), `10` (movie REC) |
| `APPLV` state index | `0x0A034593F0` | Active state `0..35` (`0x4046ECCC`) |
| Native page stack vector | `0x0A03401C20` | Top page must be `(group=5, id=0x61D, modal=0, overlay=0)` |
| `APPLV` page pointer | `0x0A0341DB50` | `+0x18` default surface, `+0x48` `FxGuiPool *` |
| `APPLV` live / shadow state | `0x0A0341C9B0` / `0x0A0341D068` | `+0x02` live exposure mode (`P=0,S=1,A=2,M=3,AUTO=4`), `+0x20` Photo/Video |
| Battery widgets `0x15..0x1A` | `0x0A028369A0` | `6 × 5 × 0x50` B sub-controls (`+1` active, `+2` blink, `+4` LCD rect, `+20` EVF rect, `+64` obj ptr) |
| Battery bar icon table | `0x429E8004` | `{0x0973, 0x0969, 0x096B, 0x096D, 0x096F, 0x0971, 0x0974}` (`0x0974` = AC adapter, excluded) |
| GUI pre-render port | `0x0A0304EFE8` | Stock target `0x40330628`, called through trampoline `0x40329164` |
| DRAM cave | `0x4127C000` | 128 B (26 instructions + 3 `uint64_t` literals); zero-filled in stock C 3.01 |

## 3. Synchronous pre-render stub (`0x4127C000`, 128 B)

The `FxGuiSurface` walker (`0x40334634`) skips children whose `dirty` byte (`+0x3C`) is zero, so
stock Plane-2 wipes would erase our digits unless our object is re-dirtied inside the pass. On the
other hand, re-dirtying unconditionally on every 7.6–30 Hz AF/metering pass causes OpenVG `SRC_OVER`
alpha accumulation along anti-aliased outlines (stair-stepped edges).

The 26-instruction AArch64 stub replaces `*(uint64_t *)0x0A0304EFE8` (`0x40330628`) and sets
`owned_obj->dirty = 1` **only when all four guards hold**:

1. The 64-bit EL1 mailbox (`el1_buf_addr + 224`) holds a non-zero `owned_obj`.
2. Live `APPLV` pool slot `1199` (`[[[0x0A0341DB50]+0x48]+0x08]+0x2578`) still equals `owned_obj`
   (zero UAF across pool teardown).
3. `owned_obj->parent == x0` (rendering our parent surface) and `owned_obj->visible != 0`.
4. `anchor_obj->dirty != 0`, where `anchor_obj` (`el1_buf_addr + 232`) is the active battery bars
   `FxGuiObject *`.

The stub clobbers only `x9–x13`, `x16`, and NZCV (all proven dead across all 41 callers of
`0x40329164`), touches no stack, and tail-branches to `0x40330628`. Before uploading on a same-boot
reload, `zf-battery` restores `0x0A0304EFE8` back to `0x40330628` first and verifies the cave holds
either `0` or its own first instruction (`0x58000349`). On `FX_EVENT_STOP`, it disarms the mailbox
and restores `0x0A0304EFE8` **before** posting any `"original.ui"` hide operations (with up to 3
retries).

## 4. Typography and placement

Uses Nikon's Remaining-Photos (`[ 999 ]`, `wid 0x13.5`) tabular numerals (`family 21 @ 80%`,
`out_px = 2`, `h_align = 1` LEFT, `v_align = 2` TOP) so Pass-1 black stroke and Pass-2 fill share
exact pen origins:

- `0x4AD` (28 px, default), `0x4A4` (36 px for icons `>= 36 px` tall), `0x4B6` (22 px for compact
  icons or tight `32–43 px` 2-digit / `44–57 px` 3-digit neighbor gaps), `0x4BC` (18 px for 3-digit
  `"100"` in `32–43 px` gaps).
- Widths are measured live via `0x40329284` and cached (fallback estimates on read error are never
  cached).
- **Video on Rear LCD only:** centered above the visible battery bars (`ty0 = by0 - (font_h + 1)`)
  to stay clear of Video Auto-ISO (`wid 0x12`, `x <= 618`).
- **All other modes (Photo LCD, Photo/Video EVF, HDMI):** beside the battery icon, raised by
  `y_nudge = (3 * font_h + 14) / 28`, avoiding active left neighbors (`wid 0x14, 0x2B, 0x30, 0x33,
  0x44`) with orientation-aware 2000 ms blink hysteresis on connectivity icons (`wid 0x30/0x33`).
- **Low-battery blink handling:** when `sub2[+2]` (`blink_flag`) is set, the red percentage stays
  steady across the icon's 1 Hz blink-off half-cycles instead of flashing the HUD with `0x4042CF30`,
  while AC adapter (`0x0974`) and DISP Info-Off still hide cleanly.

## 5. DRAM cave map (coexistence)

`zf-battery` uses only 128 bytes at `0x4127C000`, which does not overlap any other Zf module:

| Module | DRAM cave |
|---|---|
| `zf-burst` (`zf-burst-precapture`) | `0x4126D000..0x41272FFF`, `0x41274000..0x41276FFF` |
| **`zf-battery`** | **`0x4127C000..0x4127C07F`** |
| `zf-topscreen` | `0x4127E000..0x4127EFFF` |
| `zf-crop` | `0x41280000..0x4128BFFF` |
