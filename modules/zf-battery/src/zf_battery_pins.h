#ifndef ZF_BATTERY_PINS_H
#define ZF_BATTERY_PINS_H

#include <stdint.h>

/* Binary-verified Nikon Zf C 3.01 (EG load base 0x40160000) addresses, offsets,
 * fonts, palettes, and 16-byte function preimages for the native EXPEED-7 Live View
 * battery number HUD module (zf-battery.wlm).
 *
 * Verified via tools/verify_pins.py --eg /path/to/zf-c301.eg.bin.
 */

/* EL1 identity-mapped DRAM aperture on Zf C3.01 (1 GiB). */
#define ZF_RAM_APERTURE_BASE        UINT64_C(0x0a00000000)
#define ZF_RAM_APERTURE_BYTES       UINT32_C(0x40000000)
#define ZF_RAM_VALID_MIN            UINT64_C(0x0a02000000)
#define ZF_RAM_VALID_MAX            UINT64_C(0x0a3fff0000)

/* BatteryCheckService percentage telemetry (140-byte block @ 0x0A03C96F10). */
#define ZF_BATTERY_PERCENT_ADDR     UINT64_C(0x0a03c96f44)

/* Active view state (matches host/zf_c301_display_profile.py). */
#define ZF_CURRENT_VIEW_PTR_ADDR    UINT64_C(0x0a033749d0)
#define ZF_VIEW_ID_OFFSET           84u   /* 0x4039AE04: ldr w0, [x0, #84]  */
#define ZF_VIEW_STATE_OFFSET        208u  /* 0x4039ADC0: ldr w0, [x0, #208] */
#define ZF_SHOOTING_VIEW_ID         3u
#define ZF_SHOOTING_VIEW_ACTIVE     1u

/* Persistent hardware EVF vs Rear LCD flag read by 0x4039F1F0:
 *   *0x0A033768A8 == 0 -> 0x4039F1F0() returns 1 (Rear Monitor LCD)
 *   *0x0A033768A8 != 0 -> 0x4039F1F0() returns 4 (Electronic Viewfinder EVF)
 * Written at 0x403A06E4, 0x403A0714, 0x403A0734 (0=LCD), 0x403A0750 (1=EVF).
 */
#define ZF_EVF_ACTIVE_ADDR          UINT64_C(0x0a033768a8)

/* APPLV shooting HUD page, surfaces, pass iterator, and GUI object pool.
 * Verified at 0x4041CA8C..0x4041CBD8, 0x4041DA18, 0x4042234C, 0x4044CA20, and 0x429E7840:
 *   Pass 0 (target=1): 0x0A0341D808 — Rear Monitor LCD (720x480 / 480x720)
 *   Pass 1 (target=2): 0x0A0341D920 — External HDMI OSD (720x480 / 480x720)
 *   Pass 2 (target=4): 0x0A0341DA38 — Electronic Viewfinder EVF (1280x960 / 960x1280, 1280x900)
 * Note: *0x0A0341D3D9 is a transient pass iterator (0=LCD, 1=HDMI, 2=EVF) reset to 0
 * at the end of every frame/redraw (0x4044CA94 & 0x4042D2C4), and 0x4042D2C8 resets
 * stock sub0->parent back to 0x0A0341D808 even while EVF is active!
 */
#define ZF_APPLV_PAGE_PTR_ADDR      UINT64_C(0x0a0341db50)
#define ZF_APPLV_DEFAULT_SURF_OFF   24u   /* [applv_page + 24]: 0x0A0341D808 (LCD) or 0x0A0341DA38 (EVF) */
#define ZF_APPLV_POOL_PTR_OFF       72u   /* [applv_page + 72] = FxGuiPool * */
#define ZF_APPLV_LCD_SURFACE_ADDR   UINT64_C(0x0a0341d808) /* Pass 0: Rear LCD surface (target=1)  */
#define ZF_APPLV_HDMI_SURFACE_ADDR  UINT64_C(0x0a0341d920) /* Pass 1: HDMI OSD surface (target=2)  */
#define ZF_APPLV_EVF_SURFACE_ADDR   UINT64_C(0x0a0341da38) /* Pass 2: EVF OLED surface (target=4)  */
#define ZF_DISPLAY_OUTPUT_ADDR      UINT64_C(0x0a0341d3d9) /* Transient pass byte: 0=LCD,1=HDMI,2=EVF */

/* APPLV foreground layout mode & native UI page stack (verified at 0x429E8E30,
 * 0x4042DE90, 0x4042DF38, 0x4042CF30, 0x4044BD68..0x4044DC58, 0x403E49D4,
 * 0x4046F104, 0x40470800..0x40471290, and 0x40475D60..0x40475DD8):
 *   - *(uint32_t *)0x0A02834AF8:
 *       * 0  (ZF_APPLV_LAYOUT_NORMAL): normal Photo & Video Live View HUD (83 widgets,
 *            0x4042CF30(0)).
 *       * 9  (ZF_APPLV_LAYOUT_LV_ZOOM): State 17 Live View Zoom / Magnify HUD (14 widgets
 *            including battery 0x15 & 0x17 on clean 0x61D page, 0x4042CF30(5)).
 *       * 10 (ZF_APPLV_LAYOUT_MOVIE_REC): State 3 Movie Recording & post-REC standby HUD
 *            (8 widgets including REC lamp, timecode, audio meter, red border 0x2C, and
 *            battery 0x15 & 0x17 on clean 0x61D page, 0x4042CF30(1)).
 *       * 1..8, 11..13: modal overlays/dialogs (1/2 = button+dial overlay 0x6A4, 3 = State 9
 *            ISO/WB/AF/PicCtrl sub-menu 0x6A0 @ 0x0A03456C30, 11..13 = i-menu 0x6A2);
 *            14 = APPLV torn down. Calling 0x4042CF30 or 0x403A5A38 in modal modes wipes
 *            the secondary modal surface and causes menu + text flicker.
 *   - *(uint64_t *)0x0A03401C20 (ZF_PAGE_STACK_VEC_ADDR): active FxNativePage * stack
 *     vector (+0x00 u32 elem_bytes=8, +0x08 u32 count, +0x10 uint64_t *items). In clean
 *     Live View (modes 0, 9, 10), top-of-stack page has group == 5, page_id == 0x61D,
 *     child_modal (+0x08) == 0, and overlay_surface (+0x20) == 0.
 */
#define ZF_APPLV_LAYOUT_MODE_ADDR   UINT64_C(0x0a02834af8)
#define ZF_APPLV_STATE_ADDR         UINT64_C(0x0a034593f0) /* uint32_t: active APPLV state 0..35 (0x4046ECCC) */
#define ZF_APPLV_LAYOUT_NORMAL      0u
#define ZF_APPLV_LAYOUT_LV_ZOOM     9u
#define ZF_APPLV_LAYOUT_MOVIE_REC   10u
#define ZF_PAGE_STACK_VEC_ADDR      UINT64_C(0x0a03401c20)
#define ZF_PAGE_VEC_ELEM_SIZE_OFF   0u
#define ZF_PAGE_VEC_COUNT_OFF       8u
#define ZF_PAGE_VEC_ITEMS_OFF       16u
#define ZF_PAGE_GROUP_OFF           0u
#define ZF_PAGE_ID_OFF              2u
#define ZF_PAGE_CHILD_MODAL_OFF     8u
#define ZF_PAGE_OVERLAY_SURF_OFF    32u
#define ZF_PAGE_STRUCT_BYTES        96u   /* 0x60 B per FxNativePage */
#define ZF_LIVEVIEW_PAGE_GROUP      5u
#define ZF_LIVEVIEW_PAGE_ID         0x061du

static inline int zf_is_clean_liveview_layout_mode(uint32_t m) {
    return m == ZF_APPLV_LAYOUT_NORMAL ||
           m == ZF_APPLV_LAYOUT_LV_ZOOM ||
           m == ZF_APPLV_LAYOUT_MOVIE_REC;
}

/* Verified in 0x4042CF30(w0) @ 0x4042D0F4..0x4042D15C:
 *   w0 == 1 -> layout_mode 10 (Movie Recording HUD: 0x40470974 & 0x404711D8)
 *   w0 == 5 -> layout_mode 9  (Live View Zoom HUD:  0x40475DCC)
 *   w0 == 0 -> layout_mode 0  (Normal Photo/Video Live View HUD: 0x4046F208)
 */
static inline uint32_t zf_applv_redraw_arg_for_layout_mode(uint32_t m) {
    if (m == ZF_APPLV_LAYOUT_MOVIE_REC) return 1u;
    if (m == ZF_APPLV_LAYOUT_LV_ZOOM)   return 5u;
    return 0u;
}

/* Post-render true-OSD-clear & Movie-Recording shadow telemetry (verified across all
 * 139 callers of 0x403FA654 in Zf C 3.01: 0x4041E684, 0x40421558..0x4042158C,
 * 0x4042CFEC..0x4042D2AC, 0x404708D8..0x40470948, and 0x404711E0..0x40471248):
 *   When Movie Recording starts or stops in Video mode ([0x0A0341C9B0 + 0x20] == 1),
 *   Nikon clears the hardware OSD framebuffers via 0x403FA654 WITHOUT tearing down
 *   APPLV's FxGuiPool, leaving owned_obj->dirty == 0 (+60, cleared at 0x403308B4).
 *   IMPORTANT: Incremental updates (0x4042D3FC on shutter half-press State 5/6 @ 0x40470274
 *   and 0x4042D97C on 1 Hz movie timecode ticks) modify D068[+0x00], D068[+0x183] (flipped
 *   by 0x4042E964 @ 0x4047032C), and D068[+0x206] WITHOUT clearing the OSD! Only true
 *   0x403FA654 invariants (layout_mode, 0x0A0341C8E4 letterbox rects, 0x0A0341CF4E State 3
 *   flag, boolean D068[+0x02] >= 4, D068[+0x20] Photo/Movie, and D068[+0x1B6] red REC border)
 *   are hashed, and recovery re-commits owned_obj via 0x403A5A38 WITHOUT calling 0x4042CF30.
 */
#define ZF_APPLV_LETTERBOX_SHADOW_ADDR UINT64_C(0x0a0341c8e4)
#define ZF_APPLV_LIVE_STATE_ADDR       UINT64_C(0x0a0341c9b0)
#define ZF_APPLV_STATE3_REC_FLAG_ADDR  UINT64_C(0x0a0341cf4e)
#define ZF_APPLV_SHADOW_STATE_ADDR     UINT64_C(0x0a0341d068)

#define ZF_SHADOW_PROP230B_OFF         0x000u /* uint8_t: prop 0x230B (reads 0 across M/A/S/P/AUTO live) */
#define ZF_SHADOW_EXP_MODE_OFF         0x002u /* uint8_t: LIVE exposure mode P=0,S=1,A=2,M=3,AUTO=4      */
#define ZF_SHADOW_MOVIE_SEL_OFF        0x020u /* uint8_t: 0=Photo, 1=Movie                               */
#define ZF_SHADOW_POWER_SRC_OFF        0x178u /* uint8_t: power/monitor state                            */
#define ZF_SHADOW_DISP_INFO_OFF        0x184u /* uint8_t: DISP / Info-Off / HDMI clean state             */
#define ZF_SHADOW_BATT_BAR_OFF         0x197u /* uint8_t: battery bar icon index 0..6                    */
#define ZF_SHADOW_USB_PD_OFF           0x198u /* uint8_t: USB-PD active flag                             */
#define ZF_SHADOW_USB_PD_SUB1_OFF      0x199u /* uint8_t: USB-PD sub-state 1                             */
#define ZF_SHADOW_USB_PD_SUB2_OFF      0x19au /* uint8_t: USB-PD sub-state 2                             */
#define ZF_SHADOW_REC_BORDER_OFF       0x1b6u /* uint8_t: red recording frame (0 or 1)                   */
#define ZF_SHADOW_BATT_WARN_OFF        0x1e2u /* uint8_t: battery warning / redraw state                 */

#define ZF_EXP_MODE_P                  0u
#define ZF_EXP_MODE_S                  1u
#define ZF_EXP_MODE_A                  2u
#define ZF_EXP_MODE_M                  3u
#define ZF_EXP_MODE_AUTO               4u

#define ZF_OSD_LETTERBOX_BYTES         200u   /* 0x0A0341C8E4..0x0A0341C9AB                              */
#define ZF_OSD_SHADOW_A_BYTES          240u   /* 0x0A0341C8E4..0x0A0341C9D3 (<= 768 B)                   */
#define ZF_OSD_LIVE_PROP230B_A_OFF     0x0ccu /* 0x0A0341C9B0 - 0x0A0341C8E4 = C9B0[+0x00]               */
#define ZF_OSD_LIVE_EXP_MODE_A_OFF     0x0ceu /* 0x0A0341C9B2 - 0x0A0341C8E4 = C9B0[+0x02]               */
#define ZF_OSD_LIVE_MOVIE_A_OFF        0x0ecu /* 0x0A0341C9D0 - 0x0A0341C8E4 = C9B0[+0x20]               */
#define ZF_OSD_SHADOW_B_BYTES          766u   /* 0x0A0341CF4E..0x0A0341D24B (<= 768 B)                   */
#define ZF_OSD_D068_HEAD_B_OFF         0x11au /* 0x0A0341D068 - 0x0A0341CF4E                             */

/* Synchronous in-pass GUI pre-render port hook (verified at 0x40329110, 0x40329164, 0x40330594):
 *   - 0x0A0304EFE8 holds 0x40330628 (written once at GUI port init 0x40330594).
 *   - Called via 0x40329164(x0 = surface_or_obj) at the start of every 0x40400384 -> 0x4033105C
 *     surface render BEFORE 0x40334634 walks surface+0xC8 children.
 *   - 128-byte DRAM-cave stub at 0x4127C000 (unused, zero-filled DRAM code page in C 3.01) validates
 *     live APPLV pool slot 1199 == owned_obj, owned_obj->parent == x0, visible != 0, and
 *     anchor_obj->dirty != 0, then sets owned_obj->dirty (+0x3C) = 1 synchronously before
 *     tail-branching to 0x40330628.
 */
#define ZF_GUI_PRERENDER_PORT_ADDR     UINT64_C(0x0a0304efe8)
#define ZF_GUI_PRERENDER_STOCK_FN      UINT64_C(0x40330628)
#define ZF_BATTERY_CAVE_ADDR           UINT64_C(0x4127c000)
#define ZF_BATTERY_CAVE_BYTES          128u

/* FxGuiPool layout (0x403A0F94: total=1340, general=1200, ptrs @ +8). */
#define ZF_GUI_POOL_TOTAL_SLOTS     1340u
#define ZF_GUI_POOL_GENERAL_SLOTS   1200u
#define ZF_GUI_POOL_OUR_SLOT        1199u /* Highest general slot */

/* Dynamic HUD ASCII label table (300 x 24 B @ 0x0A0340A2A8; char buffers @ 0x0A03412598).
 * Slot 280 (< 299 clamp sentinel at 0x40400478) has zero static callers in Zf C3.01.
 */
#define ZF_HUD_LABEL_TABLE_ADDR     UINT64_C(0x0a0340a2a8)
#define ZF_HUD_LABEL_SLOT           280u
#define ZF_HUD_LABEL_SLOT_ADDR      (ZF_HUD_LABEL_TABLE_ADDR + (uint64_t)ZF_HUD_LABEL_SLOT * 24u)
#define ZF_HUD_LABEL_EXPECTED_BUF   (UINT64_C(0x0a03412598) + (uint64_t)ZF_HUD_LABEL_SLOT * 51u)

/* Stock Nikon Remaining-Photos ("[ 999 ]" wid 0x13.5 @ 0x4042BE60, style 0x0C in
 * 0x0A028332B8) tabular numeral fonts (family 21, w3=80%, out_px=2: uniform thin 2 px
 * black glyph outline), using their left-aligned h_align=1 twins + v_align=2 so Pass 1
 * (black stroke @ 0x402F7BE4) and Pass 2 (white fill @ 0x402F8AF8) share identical
 * (tx0 + 2.0, ty0 + 2.0) pen origins.
 * Verified in font table @ 0x437EECD0 + alignment table @ 0x437F52C0.
 */
#define ZF_FONT_NUM_28_LEFT         0x4adu /* 28 px LCD/EVF Remaining-Photos numerals (twin of 0x4AF) */
#define ZF_FONT_NUM_36_LEFT         0x4a4u /* 36 px large Remaining-Photos numerals (twin of 0x4A6)   */
#define ZF_FONT_NUM_22_LEFT         0x4b6u /* 22 px compact Remaining-Photos numerals                 */
#define ZF_FONT_NUM_20_LEFT         0x4b9u /* 20 px compact Remaining-Photos numerals                 */
#define ZF_FONT_NUM_18_LEFT         0x4bcu /* 18 px compact Remaining-Photos numerals (3-digit gap)   */
#define ZF_FONT_NUM_16_LEFT         0x4bfu /* 16 px fallback compact Remaining-Photos numerals        */

#define ZF_OBJ_TYPE_HUD_TEXT        2u     /* FxGuiText object type */
#define ZF_TEXT_KIND_DYNAMIC_SLOT   3u     /* 0x404001F0(obj, 3, slot) */
#define ZF_H_ALIGN_LEFT             1u     /* 0x429AD050[1] == 0 (zero horizontal pass desync) */
#define ZF_V_ALIGN_TOP              2u     /* 0x43EB210C[2] == 0 (zero vertical pass desync)   */

/* 160-byte (0xA0) FxGuiText init spec offsets consumed by 0x403FB9A4 -> 0x4033131C -> 0x403311E4.
 * Initializing directly via 0x403FB9A4 (instead of 0x4041D7D0, which copies pal[6] = 0x000000CC
 * dark grey box from 0x429F1A10 and inserts into LCD surface prematurely) guarantees pal[6]
 * never enters owned_obj for even a single frame!
 */
#define ZF_INIT_SPEC_BYTES          160u
#define ZF_SPEC_TYPE_OFF            0x04u  /* uint16_t: 2 (FxGuiText)         */
#define ZF_SPEC_TEXT_KIND_OFF       0x0cu  /* uint32_t: 3 (dynamic slot)      */
#define ZF_SPEC_RECT_OFF            0x10u  /* uint16_t[4]: initial {0,0,0,0}  */
#define ZF_SPEC_H_ALIGN_OFF         0x18u  /* uint32_t: 1 (ZF_H_ALIGN_LEFT)   */
#define ZF_SPEC_V_ALIGN_OFF         0x1cu  /* uint32_t: 2 (ZF_V_ALIGN_TOP)    */
#define ZF_SPEC_VISIBLE_OFF         0x20u  /* uint16_t: 0 (hidden)            */
#define ZF_SPEC_FG_MODE_OFF         0x24u  /* uint32_t: 0x1000                */
#define ZF_SPEC_FG_COLOR_OFF        0x28u  /* uint32_t: 0x3A / 0x1B           */
#define ZF_SPEC_BG_MODE_OFF         0x2cu  /* uint32_t: 0x1000 (no clear)     */
#define ZF_SPEC_BG_COLOR_OFF        0x30u  /* uint32_t: 0xFB (transparent)    */
#define ZF_SPEC_PARENT_OFF          0x60u  /* uint64_t: target FxGuiSurface * */

/* EXPEED-7 Live View battery widgets 0x15..0x1A (6 widgets x 5 sub-controls x 0x50 B).
 * Covers Photo & Video modes, Landscape & Portrait orientations, DISP pages, LCD, EVF, HDMI.
 *   sub 0: Type-13 compound container (88x32 on LCD, HDMI, & EVF)
 *   sub 1: battery shell icon (0x429E8010)
 *   sub 2: battery fill bars / state icon (0x429E8004)
 *   sub 3/4: optional USB Power Delivery icons (0x429E801C / 0x429E8026)
 */
#define ZF_BATTERY_WIDGETS_ADDR     UINT64_C(0x0a028369a0)
#define ZF_BATTERY_WIDGET_COUNT     6u
#define ZF_BATTERY_SUB_COUNT        5u
#define ZF_BATTERY_SUB_STRIDE       0x50u
#define ZF_BATTERY_WIDGET_STRIDE    (ZF_BATTERY_SUB_COUNT * ZF_BATTERY_SUB_STRIDE) /* 400 B */

/* Adjacent same-row left-neighbor widgets in 0x429E86C8 (.data sub-control arrays):
 *   - wid 0x14 (2 subs @ 0x0A02836900): Card Slot icon — EVF Photo (1100, 915, 1122, 955)
 *   - wid 0x2B (4 subs @ 0x0A0283C350): Left row icon — LCD Photo (540, 388, 576, 424) / (496, 388, 532, 424)
 *   - wid 0x30 (4 subs @ 0x0A0283CF80): Auto Scene Selector (AUTO mode) — LCD Photo (584, 388, 620, 424)
 *   - wid 0x33 (4 subs @ 0x0A0283D200): Auto Subject Detection (AUTO mode) — LCD Photo (584, 388, 620, 424)
 *   - wid 0x44 (2 subs @ 0x0A0283E880): Left row icon — LCD Photo (540, 388, 576, 424)
 */
#define ZF_NEIGHBOR_WID14_ADDR      UINT64_C(0x0a02836900)
#define ZF_NEIGHBOR_WID14_SUBS      2u
#define ZF_NEIGHBOR_WID2B_ADDR      UINT64_C(0x0a0283c350)
#define ZF_NEIGHBOR_WID2B_SUBS      4u
#define ZF_NEIGHBOR_WID30_ADDR      UINT64_C(0x0a0283cf80)
#define ZF_NEIGHBOR_WID30_SUBS      4u
#define ZF_NEIGHBOR_WID33_ADDR      UINT64_C(0x0a0283d200)
#define ZF_NEIGHBOR_WID33_SUBS      4u
#define ZF_NEIGHBOR_WID44_ADDR      UINT64_C(0x0a0283e880)
#define ZF_NEIGHBOR_WID44_SUBS      2u
#define ZF_NEIGHBOR_GROUP_COUNT     5u

/* Sub-control field offsets (within 0x50-byte sub-control record, verified at
 * 0x4041CD1C, 0x4041CFCC, and 0x4042B0E4..0x4042B100):
 *   +0x04: 720x480 / 480x720 Rear LCD & HDMI rect (pass < 2, layout table [0])
 *   +0x0C: 720x480 / 480x720 secondary rect       (layout table [1])
 *   +0x14: 1280x960 / 960x1280 / 1280x900 EVF rect (pass == 2, layout table [2] or [3])
 */
#define ZF_SUB_ACTIVE_OFF           1u    /* uint8_t: 1 when active in current layout */
#define ZF_SUB_BLINK_OFF            2u    /* uint8_t: 1 when 0x4041F5E0 blinks sub active on/off */
#define ZF_SUB_RECT_LCD_HDMI_OFF    4u    /* uint16_t[4]: x0, y0, x1, y1 (pass < 2: LCD/HDMI) */
#define ZF_SUB_RECT_SECONDARY_OFF   12u   /* uint16_t[4]: x0, y0, x1, y1 (table [1]) */
#define ZF_SUB_RECT_EVF_OFF         20u   /* uint16_t[4]: x0, y0, x1, y1 (pass == 2: EVF) */
#define ZF_SUB_OBJECT_PTR_OFF       64u   /* uint64_t: FxGuiObject * */

/* FxGuiObject field offsets (verified at 0x40330B04..0x403316F8). */
#define ZF_OBJ_TYPE_OFF             4u    /* uint16_t: 4=icon, 2=hud_text, 13=compound */
#define ZF_OBJ_ASSET_ID_OFF         8u    /* uint32_t: icon asset ID or label slot */
#define ZF_OBJ_RECT_OFF             16u   /* uint16_t[4]: live transformed screen bounds */
#define ZF_OBJ_VISIBLE_OFF          40u   /* uint8_t: 1 when visible */
#define ZF_OBJ_BG_MODE_OFF          52u   /* uint32_t: bg_mode (0=clear_rect, 0x1000=no_clear) */
#define ZF_OBJ_BG_COLOR_OFF         56u   /* uint32_t: bg_color palette index (0xFB=transparent) */
#define ZF_OBJ_DIRTY_OFF            60u   /* uint8_t: dirty flag cleared @ 0x403308B4 */
#define ZF_OBJ_PARENT_OFF           64u   /* uint64_t: parent FxGuiObject / FxGuiSurface * */
#define ZF_OBJ_LAYOUT_RECT_OFF      96u   /* uint16_t[4]: layout box bounds */

/* Battery bar icon IDs in 0x429E8004 (excludes AC adapter plug 0x0974). */
static inline int zf_is_battery_bar_icon(uint32_t icon_id) {
    return icon_id == 0x0973u || icon_id == 0x0969u || icon_id == 0x096bu ||
           icon_id == 0x096du || icon_id == 0x096fu || icon_id == 0x0971u;
}

static inline int zf_is_our_numeral_font(uint32_t font_id) {
    return font_id == ZF_FONT_NUM_28_LEFT ||
           font_id == ZF_FONT_NUM_36_LEFT ||
           font_id == ZF_FONT_NUM_22_LEFT ||
           font_id == ZF_FONT_NUM_20_LEFT ||
           font_id == ZF_FONT_NUM_18_LEFT ||
           font_id == ZF_FONT_NUM_16_LEFT;
}

/* Stock Zf shooting HUD foreground/background modes & palette IDs (verified at
 * 0x404242EC, 0x404244E4, 0x404246E4, 0x4042B334..0x4042B40C, and 0x437DE660):
 *   - fg_mode = 0x1000 (ZF_FG_MODE_DIRECT): stock exposure/remaining readout fg_mode.
 *   - bg_mode = 0x1000 (ZF_BG_MODE_NO_CLEAR) + pal[0xFB] (0x00000000): skips both
 *     0x403353A4 clear_rect and 0x40334AC8 fill_rect (even when visible == 0!) so
 *     zero background pixels are ever written in Photo or Video mode.
 *   - pal[0x3A] (0xFFFFFFFF): stock battery icon & text white on Rear LCD / HDMI (pass < 2).
 *   - pal[0x1B] (0xD2D2D2FF): stock battery icon & text white on OLED EVF (pass == 2).
 */
#define ZF_FG_MODE_DIRECT           0x1000u
#define ZF_BG_MODE_NO_CLEAR         0x1000u
#define ZF_PALETTE_WHITE_LCD_HDMI   0x3au   /* 58: 0xFFFFFFFF pure white (LCD & HDMI)      */
#define ZF_PALETTE_WHITE_EVF        0x1bu   /* 27: 0xD2D2D2FF OLED EVF white (pass == 2)   */
#define ZF_PALETTE_LOW_RED          0x35u   /* 53: 0xF04848FF stock <= 20% low-battery red */
#define ZF_PALETTE_TRANSPARENT      0xfbu   /* 251: 0x00000000 transparent (zero bg box!)  */

/* Native Zf C3.01 GUI function addresses (run exclusively on "original.ui").
 * Unconditional Plane-2 Live View OSD presentation (verified at 0x403FA654, 0x403F9D98,
 * 0x403FF640, and 0x40400384):
 *   - Hardware Plane 1 (plane_mask = 1u) is the Menu plane (0x0A224E0400).
 *   - Hardware Plane 2 (plane_mask = 2u) is the APPLV Live View HUD plane (0x0A22030400 LCD /
 *     0x0A22F46C00 EVF / HDMI), backing 0x0A0341D808, 0x0A0341D920, and 0x0A0341DA38.
 *   1. 0x40400384(target_surface, 0, 0) acquires GUI mutex 0x0A03408B68 and rasterizes dirty
 *      children of target_surface into its Plane-2 canvas with abort_cb = 0 (never aborting
 *      mid-draw on pending 0x800011 UI events).
 *   2. 0x403F9D98(0x403F9D34, 2u, present_mask) flushes Plane 2 ONLY (leaving Plane 1
 *      untouched) on present_mask (1u=LCD, 2u=HDMI, 4u=EVF) across M, A, S, P, and AUTO,
 *      bypassing 0x4041C72C's 0x404793DC() + Timer 0x18 early-return gates!
 */
#define ZF_OSD_PLANE_APPLV          2u

#define ZF_FN_POOL_SLOT_ADDR        UINT64_C(0x403a1060)
#define ZF_FN_INIT_TEXT_OBJ_ADDR    UINT64_C(0x403fb9a4)
#define ZF_FN_SURFACE_INSERT_ADDR   UINT64_C(0x40400714)
#define ZF_FN_SET_BOUNDS_ADDR       UINT64_C(0x40400208)
#define ZF_FN_LOAD_ASCII_SLOT_ADDR  UINT64_C(0x403fc878)
#define ZF_FN_BIND_LABEL_SLOT_ADDR  UINT64_C(0x404001f0)
#define ZF_FN_MEASURE_TEXT_ADDR     UINT64_C(0x40329284)
#define ZF_FN_SET_FG_COLOR_ADDR     UINT64_C(0x404005b0)
#define ZF_FN_SET_PARENT_ADDR       UINT64_C(0x404007f8)
#define ZF_FN_SET_VISIBLE_ADDR      UINT64_C(0x40400220)
#define ZF_FN_SET_DIRTY_ADDR        UINT64_C(0x403fb980)
#define ZF_FN_APPLV_REDRAW_ADDR     UINT64_C(0x4042cf30)
#define ZF_FN_SURFACE_RENDER_ADDR   UINT64_C(0x40400384)
#define ZF_FN_COMMIT_SUBMIT_ADDR    UINT64_C(0x403f9d98)
#define ZF_COMMIT_CB_ADDR           UINT64_C(0x403f9d34)

#define ZF_PREIMAGE_POOL_SLOT \
    { 0xf4u, 0x0fu, 0x1eu, 0xf8u, 0xf3u, 0x7bu, 0x01u, 0xa9u, 0x80u, 0x01u, 0x00u, 0xb4u, 0x13u, 0x04u, 0x40u, 0xf9u }
#define ZF_PREIMAGE_INIT_TEXT_OBJ \
    { 0x5eu, 0xd6u, 0xfcu, 0x17u, 0x4au, 0xdeu, 0xfcu, 0x17u, 0x8cu, 0xdfu, 0xfcu, 0x17u, 0xccu, 0xdfu, 0xfcu, 0x17u }
#define ZF_PREIMAGE_SURFACE_INSERT \
    { 0x60u, 0x00u, 0x00u, 0xb4u, 0x41u, 0x00u, 0x00u, 0xb4u, 0x0cu, 0xd0u, 0xfcu, 0x17u, 0xc0u, 0x03u, 0x5fu, 0xd6u }
#define ZF_PREIMAGE_SET_BOUNDS \
    { 0x70u, 0xc2u, 0xfcu, 0x17u, 0x87u, 0xc2u, 0xfcu, 0x17u, 0x90u, 0xc2u, 0xfcu, 0x17u, 0x96u, 0xc2u, 0xfcu, 0x17u }
#define ZF_PREIMAGE_LOAD_ASCII_SLOT \
    { 0xf6u, 0x0fu, 0x1du, 0xf8u, 0xf5u, 0x53u, 0x01u, 0xa9u, 0xf3u, 0x7bu, 0x02u, 0xa9u, 0xf3u, 0x03u, 0x02u, 0x2au }
#define ZF_PREIMAGE_BIND_LABEL_SLOT \
    { 0x5fu, 0xacu, 0x04u, 0x71u, 0x20u, 0x88u, 0x43u, 0x7au, 0x68u, 0x25u, 0x80u, 0x52u, 0x02u, 0x01u, 0x82u, 0x1au }
#define ZF_PREIMAGE_MEASURE_TEXT \
    { 0xf4u, 0x0fu, 0x1eu, 0xf8u, 0xf3u, 0x7bu, 0x01u, 0xa9u, 0xf4u, 0x03u, 0x00u, 0xaau, 0xf3u, 0x03u, 0x01u, 0xaau }
#define ZF_PREIMAGE_SET_FG_COLOR \
    { 0xf4u, 0x0fu, 0x1eu, 0xf8u, 0xf3u, 0x7bu, 0x01u, 0xa9u, 0xf3u, 0x03u, 0x01u, 0x2au, 0xe1u, 0x33u, 0x00u, 0x91u }
#define ZF_PREIMAGE_SET_PARENT \
    { 0x37u, 0xc2u, 0xfcu, 0x17u, 0x38u, 0xc2u, 0xfcu, 0x17u, 0xe8u, 0x37u, 0xfdu, 0x17u, 0xffu, 0x83u, 0x01u, 0xd1u }
#define ZF_PREIMAGE_SET_VISIBLE \
    { 0x21u, 0x00u, 0x00u, 0x12u, 0x9fu, 0xc2u, 0xfcu, 0x17u, 0xa9u, 0xc2u, 0xfcu, 0x17u, 0x21u, 0x00u, 0x00u, 0x12u }
#define ZF_PREIMAGE_SET_DIRTY \
    { 0x21u, 0x00u, 0x00u, 0x12u, 0x9bu, 0xd5u, 0xfcu, 0x17u, 0x03u, 0xbfu, 0xfcu, 0x17u, 0x71u, 0xbfu, 0xfcu, 0x17u }
#define ZF_PREIMAGE_APPLV_REDRAW \
    { 0xffu, 0xc3u, 0x01u, 0xd1u, 0xfcu, 0x6fu, 0x01u, 0xa9u, 0xfau, 0x67u, 0x02u, 0xa9u, 0xf8u, 0x5fu, 0x03u, 0xa9u }
#define ZF_PREIMAGE_SURFACE_RENDER \
    { 0xf6u, 0x0fu, 0x1du, 0xf8u, 0xf5u, 0x53u, 0x01u, 0xa9u, 0xf3u, 0x7bu, 0x02u, 0xa9u, 0xf3u, 0x03u, 0x02u, 0xaau }
#define ZF_PREIMAGE_COMMIT_SUBMIT \
    { 0xfcu, 0x0fu, 0x1au, 0xf8u, 0xfbu, 0x6bu, 0x01u, 0xa9u, 0xf9u, 0x63u, 0x02u, 0xa9u, 0xf7u, 0x5bu, 0x03u, 0xa9u }

#endif /* ZF_BATTERY_PINS_H */
