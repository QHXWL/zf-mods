/* zf-crop.wlm EL1 C logic: 0-diff ISP/RAWOUT/T1/AF/RO-shadow/Page-43 builders,
 * 29-language UTF-16LE formatter, and runtime Page 43 / SYSCTL callbacks.
 *
 * Built freestanding with -mgeneral-regs-only -ffixed-x18 -fno-builtin (zero FP/SIMD,
 * zero writable .data/.bss in the cave). All firmware bytes are read from live memory
 * at runtime; zero Nikon binary bytes are embedded here.
 */
#include <stddef.h>
#include <stdint.h>

#include "zf_c301.h"
#include "zfcp_state.h"

_Static_assert(offsetof(struct zfcp_state, enabled)         == ZFCP_OFF_ENABLED,        "enabled offset");
_Static_assert(offsetof(struct zfcp_state, save_seq)        == ZFCP_OFF_SAVE_SEQ,       "save_seq offset");
_Static_assert(offsetof(struct zfcp_state, last_area)       == ZFCP_OFF_LAST_AREA,      "last_area offset");
_Static_assert(offsetof(struct zfcp_state, chain_icon_idx)  == ZFCP_OFF_CHAIN_ICON_IDX, "chain_icon_idx offset");
_Static_assert(offsetof(struct zfcp_state, chain_icon_val)  == ZFCP_OFF_CHAIN_ICON_VAL, "chain_icon_val offset");
_Static_assert(offsetof(struct zfcp_state, chain_menu_text) == ZFCP_OFF_CHAIN_MENU_TXT, "chain_menu_text offset");
_Static_assert(offsetof(struct zfcp_state, icons)           == ZFCP_OFF_ICONS,          "icons offset");
_Static_assert(offsetof(struct zfcp_state, af_gui_cells)    == ZFCP_OFF_AF_GUI_CELLS,   "af_gui_cells offset");
_Static_assert(offsetof(struct zfcp_state, str_idx)         == ZFCP_OFF_STR_IDX,        "str_idx offset");
_Static_assert(offsetof(struct zfcp_state, str_pool)        == 0x0fe0u,                 "str_pool offset");
_Static_assert(offsetof(struct zfcp_state, af_gui_masks)    == ZFCP_OFF_AF_GUI_MASKS,   "af_gui_masks offset");
_Static_assert(offsetof(struct zfcp_state, imenu_icons)     == ZFCP_OFF_IMENU_ICONS,    "imenu_icons offset");
_Static_assert(offsetof(struct zfcp_state, imenu_texts)     == ZFCP_OFF_IMENU_TEXTS,    "imenu_texts offset");
_Static_assert(offsetof(struct zfcp_state, imenu_map)       == ZFCP_OFF_IMENU_MAP,      "imenu_map offset");
_Static_assert(offsetof(struct zfcp_state, imenu_count)     == ZFCP_OFF_IMENU_COUNT,    "imenu_count offset");
_Static_assert(offsetof(struct zfcp_state, fn_icons)        == ZFCP_OFF_FN_ICONS,       "fn_icons offset");
_Static_assert(offsetof(struct zfcp_state, fn_texts)        == ZFCP_OFF_FN_TEXTS,       "fn_texts offset");
_Static_assert(offsetof(struct zfcp_state, fn_map)          == ZFCP_OFF_FN_MAP,         "fn_map offset");
_Static_assert(offsetof(struct zfcp_state, qa_map)          == ZFCP_OFF_QA_MAP,         "qa_map offset");
_Static_assert(offsetof(struct zfcp_state, qa_map_desc)     == ZFCP_OFF_QA_MAP_DESC,    "qa_map_desc offset");
_Static_assert(offsetof(struct zfcp_state, qa_item)         == ZFCP_OFF_QA_ITEM,        "qa_item offset");
_Static_assert(offsetof(struct zfcp_state, qa_tile_icons)   == ZFCP_OFF_QA_TILE_ICONS,  "qa_tile_icons offset");
_Static_assert(offsetof(struct zfcp_state, qa_tile_texts)   == ZFCP_OFF_QA_TILE_TEXTS,  "qa_tile_texts offset");
_Static_assert(offsetof(struct zfcp_state, qa_scr_a84)      == ZFCP_OFF_QA_SCR_A84,     "qa_scr_a84 offset");
_Static_assert(offsetof(struct zfcp_state, qa_scr_b84)      == ZFCP_OFF_QA_SCR_B84,     "qa_scr_b84 offset");
_Static_assert(offsetof(struct zfcp_state, qa_scr_a1)       == ZFCP_OFF_QA_SCR_A1,      "qa_scr_a1 offset");

/* Cave header defined in entry.S */
extern const uint64_t zfcp_head[];

/* Assembly stub addresses defined in entry.S */
extern void s_crop_orig_hx(void);
extern void s_crop_orig_mx(void);
extern void s_ptp_dims_hx(void);
extern void s_ptp_dims_mx(void);
extern void s_lcd_2x(void);
extern void s_max_hx(void);
extern void s_max_mx(void);
extern void s_bada_lv_hx(void);
extern void s_bada_lv_mx(void);
extern void s_bada_st_hx(void);
extern void s_bada_st_mx(void);
extern void t_p43_entry(void);
extern void t_p43_ok_fx(void);
extern void t_p43_ok_hx(void);
extern void t_p43_ok_dx(void);
extern void t_p43_ok_mx(void);
extern void t_p43_ok_11(void);
extern void t_p43_ok_169(void);

static inline struct zfcp_state *get_state(void) {
    return (struct zfcp_state *)(uintptr_t)zfcp_head[1];
}

static inline uint32_t pk16(uint32_t lo, uint32_t hi) {
    return (lo & 0xffffu) | ((hi & 0xffffu) << 16);
}

static void mem_copy(void *dst, const void *src, uint32_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    for (uint32_t i = 0u; i < n; ++i) d[i] = s[i];
}

static void mem_zero(void *dst, uint32_t n) {
    uint8_t *d = (uint8_t *)dst;
    for (uint32_t i = 0u; i < n; ++i) d[i] = 0u;
}

void *memcpy(void *dst, const void *src, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    for (size_t i = 0u; i < n; ++i) d[i] = s[i];
    return dst;
}

void *memset(void *dst, int c, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    for (size_t i = 0u; i < n; ++i) d[i] = (uint8_t)c;
    return dst;
}

static void dcache_clean_range(uint64_t addr, uint32_t bytes) {
    uint64_t p = addr & ~UINT64_C(63);
    const uint64_t end = addr + (uint64_t)bytes;
    while (p < end) {
        __asm__ volatile("dc cvac, %0" :: "r"(p) : "memory");
        p += 64u;
    }
    __asm__ volatile("dsb sy" ::: "memory");
}

/* ============================================================================
 * 1. Locked Crop Specifications (index 0 = HX slot 3, 1 = MX slot 2, 2 = CX slot 6)
 * ============================================================================ */
struct crop_spec {
    uint32_t slot;
    uint32_t raw_w, raw_h;
    uint32_t ox, oy;
    uint32_t cx, cy;
    uint32_t lms[3][2];
    uint32_t qraw_w, qraw_h;
    uint32_t qjpg_w, qjpg_h;
    uint32_t is_43;
    uint32_t exif_factor;
    uint16_t dist_9428;
    uint16_t dist_f1d0;
    uint16_t dist_f1f4;
    /* Photo LV k1/s1 parameters */
    uint16_t lv_w, lv_ox, lv_h, lv_oy, lv_wp, lv_hp;
    uint16_t nx0, ny0, gbw0, gbh_half, gbh0, gbw1, gbh1;
    uint16_t ow0, oh0, ow1, oh1, ow2, oh2;
    /* BADA00/90 LV origin */
    uint16_t bada_ox, bada_oy;
    /* AF grids */
    uint16_t af_single_nx, af_single_ny;
    uint16_t af_wide_nx, af_wide_ny;
    uint32_t lit_idx;
};

static const struct crop_spec k_specs[ZFCP_N_CUSTOM] = {
    /* 0: APS-H (HX, slot 3, 3:2, ~1.30x) */
    {
        .slot = ZFCP_SLOT_HX,
        .raw_w = 4672u, .raw_h = 3120u, .ox = 696u, .oy = 460u, .cx = 8u, .cy = 8u,
        .lms = { { 4656u, 3104u }, { 3488u, 2328u }, { 2320u, 1552u } },
        .qraw_w = 1168u, .qraw_h = 780u, .qjpg_w = 1164u, .qjpg_h = 776u,
        .is_43 = 0u, .exif_factor = 13u,
        .dist_9428 = 2272u, .dist_f1d0 = 3153u, .dist_f1f4 = 3142u,
        .lv_w = 1552u, .lv_ox = 234u, .lv_h = 1034u, .lv_oy = 154u, .lv_wp = 1552u, .lv_hp = 1032u,
        .nx0 = 30u, .ny0 = 20u, .gbw0 = 50u, .gbh_half = 24u, .gbh0 = 50u, .gbw1 = 24u, .gbh1 = 24u,
        .ow0 = 176u, .oh0 = 118u, .ow1 = 640u, .oh1 = 426u, .ow2 = 384u, .oh2 = 256u,
        .bada_ox = 234u, .bada_oy = 154u,
        .af_single_nx = 29u, .af_single_ny = 17u, .af_wide_nx = 17u, .af_wide_ny = 11u,
        .lit_idx = 8u,
    },
    /* 1: 2x Crop (MX badge, slot 2, 3:2, exact 2.00x) */
    {
        .slot = ZFCP_SLOT_MX,
        .raw_w = 3040u, .raw_h = 2032u, .ox = 1512u, .oy = 1004u, .cx = 8u, .cy = 8u,
        .lms = { { 3024u, 2016u }, { 2256u, 1504u }, { 1504u, 1008u } },
        .qraw_w = 760u, .qraw_h = 508u, .qjpg_w = 756u, .qjpg_h = 504u,
        .is_43 = 0u, .exif_factor = 20u,
        .dist_9428 = 2272u, .dist_f1d0 = 2048u, .dist_f1f4 = 2044u,
        .lv_w = 1008u, .lv_ox = 506u, .lv_h = 674u, .lv_oy = 334u, .lv_wp = 1008u, .lv_hp = 672u,
        .nx0 = 30u, .ny0 = 20u, .gbw0 = 32u, .gbh_half = 16u, .gbh0 = 32u, .gbw1 = 16u, .gbh1 = 16u,
        .ow0 = 176u, .oh0 = 118u, .ow1 = 640u, .oh1 = 426u, .ow2 = 384u, .oh2 = 256u,
        .bada_ox = 506u, .bada_oy = 334u,
        .af_single_nx = 19u, .af_single_ny = 11u, .af_wide_nx = 11u, .af_wide_ny = 7u,
        .lit_idx = 9u,
    },
};

/* Dedicated 7 x u16 Still BADCA0 (6064x4040) & LV BADCF0 (2020x1342) ISP sub-window structs.
 * Exact invariants verified against stock FX/DX/1:1/16:9:
 *   x_left + x_span + w_box == 6064 (Still) / 2020 (LV), y_top + h_box/2 == 2020 (Still) / 670 (LV).
 */
static const uint16_t k_badca0[ZFCP_N_CUSTOM][7] = {
    { 0u,  706u, 1252u, 3758u, 1600u, 1536u, 3032u }, /* HX (slot 3) */
    { 0u, 1522u, 1508u, 3518u, 1024u, 1024u, 3032u }, /* MX 2x (slot 2) */
};
static const uint16_t k_badcf0[ZFCP_N_CUSTOM][7] = {
    { 0u,  236u,  414u, 1272u,  512u,  512u, 1010u }, /* HX (slot 3) */
    { 0u,  508u,  510u, 1192u,  320u,  320u, 1010u }, /* MX 2x (slot 2) */
};

/* ============================================================================
 * 2. Zero-Diff Mathematical Table Synthesizers
 * ============================================================================ */
static void compute_rawout(uint32_t w, uint32_t h, uint32_t out[10]) {
    const uint32_t r12 = (((w * 12u) / 8u) + 31u) & ~31u;
    const uint32_t r14 = (((w * 14u) / 8u) + 31u) & ~31u;
    const uint32_t raw12 = r12 * h;
    const uint32_t raw14 = r14 * h;
    const uint32_t he_star = (((((w * 5u) / 8u) + 31u) & ~31u) * h + 511u) & ~511u;
    const uint32_t he      = (((((w * 3u) / 8u) + 31u) & ~31u) * h + 511u) & ~511u;
    out[0] = (raw12 + 511u) & ~511u;
    out[1] = out[0];
    out[2] = ((uint32_t)(((uint64_t)raw12 * 7u) / 10u) + 511u) & ~511u;
    out[3] = he_star;
    out[4] = he;
    out[5] = (raw14 + 511u) & ~511u;
    out[6] = out[5];
    out[7] = ((uint32_t)(((uint64_t)raw14 * 26u) / 35u) + 511u) & ~511u;
    out[8] = he_star;
    out[9] = he;
}

static void compute_t1_row(const uint32_t lms[3][2], uint32_t out[18]) {
    static const uint32_t nums[2] = { 13u, 18u };
    uint32_t o = 0u;
    for (uint32_t p = 0u; p < 2u; ++p) {
        for (uint32_t i = 0u; i < 3u; ++i) {
            const uint32_t rw = (lms[i][0] + 31u) & ~31u;
            const uint32_t mb = (rw / 16u) * lms[i][1];
            const uint32_t u = (mb * nums[p] + 639u) / 640u;
            out[o++] = 512u * u;
            out[o++] = 512u * ((u + 1u) / 2u);
            out[o++] = 512u * ((u + 3u) / 4u);
        }
    }
}

static void write_srec(uint32_t *dst, uint32_t iw, uint32_t ih, uint32_t dw, uint32_t dh) {
    dst[0] = 0u;
    dst[1] = 0u;
    dst[2] = pk16((iw * 128u) / dw, (ih * 128u) / dh);
    dst[3] = 0u;
    dst[4] = pk16(dw, dh);
}

static void build_still_s0_k0(const struct crop_spec *sp, uint32_t k[94], uint32_t s[14]) {
    static const uint32_t k10_22[13] = { 1u, 1u, 0u, 0u, 1u, 1u, 0u, 1u, 2u, 0u, 1u, 3u, 0u };
    static const uint32_t k42_62[21] = {
        1u, 2u, 3u, 4u, 5u, 0u, 3u, 0u, 0u, 0u, 3u, 0u, 0u, 2u, 0u, 1u, 2u, 2u, 0u, 1u, 2u
    };
    const uint32_t W = sp->lms[0][0], H = sp->lms[0][1];
    const uint32_t x0 = sp->ox + sp->cx, y0 = sp->oy + sp->cy;
    const uint32_t y_dec = (H <= 3200u) ? 1u : 0u;
    const uint32_t nx2 = 30u, ny2 = 20u;
    const uint32_t g1_w = W / 2u, g1_h = y_dec ? (H / 2u) : H;
    const uint32_t Wp = ((W / 2u) - 8u) & ~7u;
    const uint32_t Hp = (H / 2u) & ~15u;
    const uint32_t bw2 = (Wp / (2u * nx2)) * 2u;
    const uint32_t bh2 = (Hp / (2u * ny2)) * 2u;
    const uint32_t xs2 = (Wp - nx2 * bw2) / 2u;
    const uint32_t ys2 = (Hp - ny2 * bh2) / 2u;
    const uint32_t nx1 = nx2, ny1 = ny2, bw1 = bw2;
    const uint32_t bh1 = y_dec ? bh2 : ((g1_h / (2u * ny1)) * 2u);
    const uint32_t xs1 = (g1_w - nx1 * bw1) / 2u;
    const uint32_t ys1 = (g1_h - ny1 * bh1) / 2u;
    const uint32_t nx3 = 2u * nx2, ny3 = 2u * ny2;
    const uint32_t bw3 = (bw2 / 2u) & ~1u, bh3 = (bh2 / 2u) & ~1u;
    const uint32_t xs3 = (Wp - nx3 * bw3) / 2u, ys3 = (Hp - ny3 * bh3) / 2u;
    const uint32_t area2 = bw2 * bh2, area3 = bw3 * bh3;
    uint32_t w24 = 0u, w26 = 0u;
    while ((1u << (24u - w24)) / area2 > 4096u) ++w24;
    const uint32_t w23 = (1u << (24u - w24)) / area2;
    while ((1u << (22u - w26)) / area3 > 1024u) ++w26;
    const uint32_t w25 = (1u << (22u - w26)) / area3;

    const uint32_t d0w = sp->is_43 ? 160u : 176u;
    const uint32_t d0h = sp->is_43 ? 120u : 118u;
    const uint32_t d1w = sp->is_43 ? 640u : ((W >= 4600u) ? 720u : 640u);
    const uint32_t d1h = sp->is_43 ? 480u : ((W >= 4600u) ? 480u : 426u);
    const uint32_t d2w = 384u; /* % 64 == 0 NNIN/scaler stride invariant across all stock modes */
    const uint32_t d2h = 256u;

    const uint32_t nxp_v = (Wp > 2048u) ? (524288u / Wp) : (262144u / Wp);
    const uint32_t nxp_s = (Wp > 2048u) ? 2u : 3u;
    const uint32_t nyp_v = (Hp > 2048u) ? (524288u / Hp) : (262144u / Hp);
    const uint32_t nyp_s = (Hp > 2048u) ? 2u : 3u;

    mem_zero(k, 94u * 4u);
    k[0] = pk16(W, x0);
    k[1] = pk16(H, y0);
    k[2] = 0x00010001u | (y_dec << 8);
    k[3] = 0x02590211u;
    k[4] = pk16(156u, xs1);
    k[5] = pk16(ys1, bw1);
    k[6] = pk16(bh1, bw1);
    k[7] = pk16(bh1, (ny1 << 8) | nx1);
    k[8] = 0x01fc0101u;
    k[9] = 0x01010100u;
    for (uint32_t i = 0u; i < 13u; ++i) k[10u + i] = k10_22[i];
    k[23] = w23; k[24] = w24;
    k[25] = w25; k[26] = w26;
    k[27] = w25; k[28] = w26;
    k[29] = w25; k[30] = w26;
    k[31] = pk16(xs2, ys2);
    k[32] = pk16(bw2, bh2);
    k[33] = pk16((ny2 << 8) | nx2, xs3);
    k[34] = pk16(ys3, bw3);
    k[35] = pk16(bh3, (ny3 << 8) | nx3);
    k[36] = pk16(xs3, ys3);
    k[37] = pk16(bw3, bh3);
    k[38] = pk16((ny3 << 8) | nx3, xs3);
    k[39] = pk16(ys3, bw3);
    k[40] = pk16(bh3, (ny3 << 8) | nx3);
    k[41] = 0x01010100u;
    for (uint32_t i = 0u; i < 21u; ++i) k[42u + i] = k42_62[i];
    write_srec(&k[63], Wp, Hp, d0w, d0h);
    write_srec(&k[68], Wp, Hp, d1w, d1h);
    write_srec(&k[73], Wp, Hp, d2w, d2h);
    k[78] = 0u; k[79] = 0u;
    k[80] = pk16((Wp * 128u) / d2w, (Hp * 128u) / d2h);
    k[81] = pk16(d2w, d2h);
    k[82] = pk16(384u, 256u);
    write_srec(&k[83], Wp, Hp, d2w, d2h);
    k[88] = pk16(0u, Wp);
    k[89] = pk16(0u, Hp);
    k[90] = pk16(0u, nxp_v);
    k[91] = nxp_s;
    k[92] = nyp_v;
    k[93] = nyp_s;

    s[0]  = pk16(6064u, 4040u);
    s[1]  = pk16(x0, y0);
    s[2]  = pk16(g1_w, g1_h);
    s[3]  = pk16(Wp, Hp);
    s[4]  = pk16(nx1 * bw1, ny1 * bh1);
    s[5]  = pk16(nx2 * bw2, ny2 * bh2);
    s[6]  = pk16(nx3, ny3);
    s[7]  = pk16(d0w, d0h);
    s[8]  = pk16(d1w, d1h);
    s[9]  = pk16(d2w, d2h);
    s[10] = pk16(384u, 256u);
    s[11] = pk16(d2w, d2h);
    s[12] = pk16(Wp, Hp);
    s[13] = pk16(W, H);
}

static inline void put_u16_le(uint8_t *buf, uint32_t off, uint16_t v) {
    buf[off]     = (uint8_t)(v & 0xffu);
    buf[off + 1] = (uint8_t)(v >> 8);
}

static inline void put_u32_le(uint8_t *buf, uint32_t off, uint32_t v) {
    buf[off]     = (uint8_t)(v & 0xffu);
    buf[off + 1] = (uint8_t)((v >> 8) & 0xffu);
    buf[off + 2] = (uint8_t)((v >> 16) & 0xffu);
    buf[off + 3] = (uint8_t)(v >> 24);
}

static void build_lv_k1_s1(const uint8_t *fx_k1_tpl, const struct crop_spec *sp,
                           uint8_t k[0x178], uint16_t s[28]) {
    mem_copy(k, fx_k1_tpl, 0x178u);
    const uint32_t W = sp->lv_w, ox = sp->lv_ox, H = sp->lv_h, oy = sp->lv_oy;
    const uint32_t Wp = sp->lv_wp, Hp = sp->lv_hp;
    const uint32_t nx0 = sp->nx0, ny0 = sp->ny0;
    const uint32_t gbw0 = sp->gbw0, gbh_half = sp->gbh_half, gbh0 = sp->gbh0;
    const uint32_t gbw1 = sp->gbw1, gbh1 = sp->gbh1;
    const uint32_t gx0 = ((W - nx0 * gbw0) / 2u) & ~1u;
    const uint32_t s1_5 = (Hp / 2u) & ~7u;
    const uint32_t g0_hh = ny0 * gbh_half;
    const uint32_t gy_half = (s1_5 > g0_hh) ? (((s1_5 - g0_hh) / 2u) & ~1u) : 0u;
    const uint32_t gy0 = ((Hp - ny0 * gbh0) / 2u) & ~1u;

    put_u16_le(k, 0x000u, (uint16_t)W);
    put_u16_le(k, 0x002u, (uint16_t)ox);
    put_u16_le(k, 0x004u, (uint16_t)H);
    put_u16_le(k, 0x006u, (uint16_t)oy);
    put_u16_le(k, 0x012u, (uint16_t)gx0);
    put_u16_le(k, 0x014u, (uint16_t)gy_half);
    put_u16_le(k, 0x016u, (uint16_t)gbw0);
    put_u16_le(k, 0x018u, (uint16_t)gbh_half);
    put_u16_le(k, 0x01au, (uint16_t)gbw0);
    put_u16_le(k, 0x01cu, (uint16_t)gbh_half);
    put_u16_le(k, 0x01eu, (uint16_t)((ny0 << 8) | nx0));

    const uint32_t area0 = gbw0 * gbh0;
    uint32_t shft0 = 0u;
    while (((1u << (24u - shft0)) / area0) >= 4096u) ++shft0;
    put_u16_le(k, 0x05cu, (uint16_t)((1u << (24u - shft0)) / area0));
    put_u32_le(k, 0x060u, shft0);

    put_u16_le(k, 0x07cu, (uint16_t)gx0);
    put_u16_le(k, 0x07eu, (uint16_t)gy0);
    put_u16_le(k, 0x080u, (uint16_t)gbw0);
    put_u16_le(k, 0x082u, (uint16_t)gbh0);
    put_u16_le(k, 0x084u, (uint16_t)((ny0 << 8) | nx0));

    const uint32_t nx1 = 2u * nx0, ny1 = 2u * ny0;
    const uint32_t gx1 = ((W - nx1 * gbw1) / 2u) & ~1u;
    const uint32_t gy1 = ((Hp - ny1 * gbh1) / 2u) & ~1u;
    const uint32_t area1 = gbw1 * gbh1;
    uint32_t shft1 = 0u;
    while (((1u << (22u - shft1)) / area1) > 1024u) ++shft1;
    const uint16_t mant1 = (uint16_t)((1u << (22u - shft1)) / area1);
    static const uint32_t moffs[3] = { 0x064u, 0x06cu, 0x074u };
    static const uint32_t goffs[3] = { 0x086u, 0x090u, 0x09au };
    for (uint32_t i = 0u; i < 3u; ++i) {
        put_u16_le(k, moffs[i], mant1);
        put_u32_le(k, moffs[i] + 4u, shft1);
        put_u16_le(k, goffs[i] + 0u, (uint16_t)gx1);
        put_u16_le(k, goffs[i] + 2u, (uint16_t)gy1);
        put_u16_le(k, goffs[i] + 4u, (uint16_t)gbw1);
        put_u16_le(k, goffs[i] + 6u, (uint16_t)gbh1);
        put_u16_le(k, goffs[i] + 8u, (uint16_t)((ny1 << 8) | nx1));
    }

    put_u16_le(k, 0x104u, (uint16_t)((Wp * 128u) / sp->ow0));
    put_u16_le(k, 0x106u, (uint16_t)((Hp * 128u) / sp->oh0));
    put_u16_le(k, 0x10cu, sp->ow0);
    put_u16_le(k, 0x10eu, sp->oh0);

    put_u16_le(k, 0x118u, (uint16_t)((Wp * 128u) / sp->ow1));
    put_u16_le(k, 0x11au, (uint16_t)((Hp * 128u) / sp->oh1));
    put_u16_le(k, 0x120u, sp->ow1);
    put_u16_le(k, 0x122u, sp->oh1);

    put_u16_le(k, 0x12cu, (uint16_t)((Wp * 128u) / sp->ow2));
    put_u16_le(k, 0x12eu, (uint16_t)((Hp * 128u) / sp->oh2));
    put_u16_le(k, 0x134u, sp->ow2);
    put_u16_le(k, 0x136u, sp->oh2);
    put_u16_le(k, 0x138u, 0u);

    put_u16_le(k, 0x140u, (uint16_t)((Wp * 128u) / sp->ow2));
    put_u16_le(k, 0x142u, (uint16_t)((Hp * 128u) / 256u));
    put_u16_le(k, 0x144u, sp->ow2);
    put_u16_le(k, 0x146u, 256u);
    put_u16_le(k, 0x148u, 384u);
    put_u16_le(k, 0x14au, 256u);

    put_u16_le(k, 0x15cu, sp->ow2);
    put_u16_le(k, 0x15eu, sp->oh2);
    put_u16_le(k, 0x162u, (uint16_t)Wp);
    put_u16_le(k, 0x166u, (uint16_t)Hp);
    put_u16_le(k, 0x16au, (uint16_t)((1u << 18) / Wp));
    put_u32_le(k, 0x16cu, 3u);
    put_u16_le(k, 0x170u, (uint16_t)((1u << 18) / Hp));
    put_u32_le(k, 0x174u, 3u);

    s[0]  = 2020u; s[1]  = 1342u;
    s[2]  = (uint16_t)ox; s[3] = (uint16_t)oy;
    s[4]  = (uint16_t)Wp; s[5] = (uint16_t)((Hp / 2u) & ~7u);
    s[6]  = (uint16_t)Wp; s[7] = (uint16_t)Hp;
    s[8]  = (uint16_t)(nx0 * gbw0); s[9]  = (uint16_t)(ny0 * gbh_half);
    s[10] = (uint16_t)(nx0 * gbw0); s[11] = (uint16_t)(ny0 * gbh0);
    s[12] = (uint16_t)nx1; s[13] = (uint16_t)ny1;
    s[14] = sp->ow0; s[15] = sp->oh0;
    s[16] = sp->ow1; s[17] = sp->oh1;
    s[18] = sp->ow2; s[19] = sp->oh2;
    s[20] = 384u;    s[21] = 256u;
    s[22] = sp->ow2; s[23] = sp->oh2;
    s[24] = (uint16_t)Wp; s[25] = (uint16_t)Hp;
    s[26] = (uint16_t)W;  s[27] = (uint16_t)H;
}

/* ============================================================================
 * 3. AF Grid & AF GUI Cell Builders (normalized [0..6048, 0..4032] space)
 * ============================================================================ */
struct af_crop_geom {
    int32_t x0, y0, x1, y1;
    int32_t base_bw, base_bh;
    int32_t step_x, step_y;
    int32_t max_nx, max_ny;
    int32_t s_x0, s_y0, s_x1, s_y1;
    int32_t s_bw, s_bh, s_sx, s_sy;
    int32_t s_nx, s_ny;
};

static const struct af_crop_geom k_af_geom[ZFCP_N_CUSTOM] = {
    /* 0: HX (3:2, 1.30x): wide 17x11, single 29x17 */
    {
        .x0 = 360, .y0 = 280, .x1 = 5688, .y1 = 3752,
        .base_bw = 342, .base_bh = 374, .step_x = 310, .step_y = 342,
        .max_nx = 17, .max_ny = 11,
        .s_x0 = 608, .s_y0 = 384, .s_x1 = 5440, .s_y1 = 3648,
        .s_bw = 192, .s_bh = 208, .s_sx = 160, .s_sy = 176,
        .s_nx = 29, .s_ny = 17,
    },
    /* 1: MX 2x (3:2, 2.00x): wide 11x7, single 19x11 */
    {
        .x0 = 478, .y0 = 404, .x1 = 5570, .y1 = 3628,
        .base_bw = 492, .base_bh = 488, .step_x = 460, .step_y = 456,
        .max_nx = 11, .max_ny = 7,
        .s_x0 = 576, .s_y0 = 416, .s_x1 = 5472, .s_y1 = 3616,
        .s_bw = 288, .s_bh = 320, .s_sx = 256, .s_sy = 288,
        .s_nx = 19, .s_ny = 11,
    },
};

static void fill_af_rec(int16_t out[14], int32_t x0, int32_t y0, int32_t x1, int32_t y1,
                        int32_t bw, int32_t bh, int32_t sx, int32_t sy, int32_t nx, int32_t ny) {
    out[0] = (int16_t)x0; out[1] = (int16_t)y0;
    out[2] = (int16_t)x1; out[3] = (int16_t)y1;
    out[4] = (int16_t)bw; out[5] = (int16_t)bh;
    out[6] = 16;          out[7] = 16;
    out[8] = (int16_t)sx; out[9] = (int16_t)sy;
    out[10] = (int16_t)nx; out[11] = 0;
    out[12] = (int16_t)ny; out[13] = 0;
}

static void build_af_grids_and_gui(struct zfcp_state *st) {
    /* 1. AF_MULTI_0 (77 sets x 9 areas x 14 i16) */
    for (uint32_t set = 0u; set < 77u; ++set) {
        const volatile int16_t *fx = (const volatile int16_t *)(uintptr_t)(ZF_DATA_AF_MULTI_0 + set * 0xfcu);
        const int32_t cw = 21 - (int32_t)fx[10] + 1;
        const int32_t ch = 13 - (int32_t)fx[12] + 1;
        for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
            const uint32_t slot = k_specs[ci].slot;
            volatile int16_t *dst = (volatile int16_t *)(uintptr_t)(ZF_DATA_AF_MULTI_0 + set * 0xfcu + slot * 0x1cu);
            if (!st->tables_applied) {
                for (uint32_t k = 0u; k < 14u; ++k) st->backup.af_multi_0[set][ci][k] = dst[k];
            }
            const struct af_crop_geom *g = &k_af_geom[ci];
            int16_t rec[14];
            if (cw >= 1 && ch >= 1 && cw <= g->max_nx && ch <= g->max_ny) {
                fill_af_rec(rec, g->x0, g->y0, g->x1, g->y1,
                            g->base_bw + (cw - 1) * g->step_x,
                            g->base_bh + (ch - 1) * g->step_y,
                            g->step_x, g->step_y,
                            g->max_nx - (cw - 1), g->max_ny - (ch - 1));
            } else {
                mem_zero(rec, sizeof(rec));
            }
            for (uint32_t k = 0u; k < 14u; ++k) dst[k] = rec[k];
        }
    }

    /* 2. AF_SINGLE_0 (9 sets x 9 areas x 14 i16) */
    for (uint32_t set = 0u; set < 9u; ++set) {
        const volatile int16_t *fx = (const volatile int16_t *)(uintptr_t)(ZF_DATA_AF_SINGLE_0 + set * 0xfcu);
        const int32_t fx_nx = (int32_t)fx[10];
        const int32_t fx_ny = (int32_t)fx[12];
        for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
            const uint32_t slot = k_specs[ci].slot;
            volatile int16_t *dst = (volatile int16_t *)(uintptr_t)(ZF_DATA_AF_SINGLE_0 + set * 0xfcu + slot * 0x1cu);
            if (!st->tables_applied) {
                for (uint32_t k = 0u; k < 14u; ++k) st->backup.af_single_0[set][ci][k] = dst[k];
            }
            const struct af_crop_geom *g = &k_af_geom[ci];
            int16_t rec[14];
            if (fx_nx == 0 || fx_ny == 0) {
                mem_zero(rec, sizeof(rec));
            } else if (set == 0u) {
                fill_af_rec(rec, g->s_x0, g->s_y0, g->s_x1, g->s_y1,
                            g->s_bw, g->s_bh, g->s_sx, g->s_sy, g->s_nx, g->s_ny);
            } else {
                const int32_t cw = (fx_nx <= 21) ? (21 - fx_nx + 1) : 1;
                const int32_t ch = (fx_ny <= 13) ? (13 - fx_ny + 1) : 1;
                if (cw >= 1 && ch >= 1 && cw <= g->max_nx && ch <= g->max_ny) {
                    const int32_t bw = (set == 7u) ? 308 : (g->base_bw + (cw - 1) * g->step_x);
                    const int32_t bh = (set == 7u) ? 308 : (g->base_bh + (ch - 1) * g->step_y);
                    fill_af_rec(rec, g->x0, g->y0, g->x1, g->y1,
                                bw, bh, g->step_x, g->step_y,
                                g->max_nx - (cw - 1), g->max_ny - (ch - 1));
                } else {
                    mem_zero(rec, sizeof(rec));
                }
            }
            for (uint32_t k = 0u; k < 14u; ++k) dst[k] = rec[k];
        }
    }

    /* 3. AF_GUI_CELLS (table 0 = B [0x0A02AE1290], table 1 = A [0x0A02AE0CF0]; 9 layouts x 3 crops) */
    static const uint64_t tbl_va[2] = { ZF_DATA_AF_GUI_B, ZF_DATA_AF_GUI_A };
    for (uint32_t t = 0u; t < 2u; ++t) {
        for (uint32_t lay = 0u; lay < 9u; ++lay) {
            const volatile int16_t *fx = (const volatile int16_t *)(uintptr_t)(tbl_va[t] + lay * 0xa0u);
            const int32_t fx_w = (int32_t)fx[2] - (int32_t)fx[0];
            const int32_t fx_h = (int32_t)fx[3] - (int32_t)fx[1];
            for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
                const int32_t nx = (int32_t)k_specs[ci].af_wide_nx;
                const int32_t ny = (int32_t)k_specs[ci].af_wide_ny;
                const int32_t eff_w = k_specs[ci].is_43 ? (((fx_w * 8) / 9) & ~1) : fx_w;
                const int32_t cw = (eff_w > 0 && nx > 0) ? ((eff_w / nx) & ~1) : 0;
                const int32_t ch = (fx_h > 0 && ny > 0) ? ((fx_h / ny) & ~1) : 0;
                const int32_t used_w = cw * nx;
                const int32_t used_h = ch * ny;
                const int32_t x0 = (eff_w > used_w) ? ((eff_w - used_w) / 2) : 0;
                const int32_t y0 = (fx_h > used_h) ? ((fx_h - used_h) / 2) : 0;
                int16_t *d = st->af_gui_cells[t][lay][ci];
                d[0] = (int16_t)x0;
                d[1] = (int16_t)y0;
                d[2] = (int16_t)(x0 + used_w);
                d[3] = (int16_t)(y0 + used_h);
                d[4] = (int16_t)cw;
                d[5] = (int16_t)ch;
                d[6] = (int16_t)nx;
                d[7] = 0;
                d[8] = (int16_t)ny;
                d[9] = 0;
            }
        }
    }

    /* 4. AF_GUI_MASKS (23x13 = 299-pt bitmask + count at w[10], matching 0x447E3D5C layout) */
    for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
        uint32_t *m = st->af_gui_masks[ci];
        mem_zero(m, 11u * 4u);
        const uint32_t nx = k_specs[ci].af_wide_nx;
        const uint32_t ny = k_specs[ci].af_wide_ny;
        const uint32_t x0 = (23u - nx) / 2u;
        const uint32_t y0 = (13u - ny) / 2u;
        for (uint32_t y = y0; y < y0 + ny; ++y) {
            for (uint32_t x = x0; x < x0 + nx; ++x) {
                const uint32_t bit = y * 23u + x;
                m[bit >> 5] |= (1u << (bit & 31u));
            }
        }
        m[10] = nx * ny;
    }
}

/* ============================================================================
 * 4. 29-Language UTF-16LE String Formatter (0x7200..0x720B -> state->str_pool)
 * ============================================================================ */
struct lang_fmt {
    uint8_t mul;      /* 0='x', 1=0x00D7('×'), 2=" × ", 3=" x " */
    uint8_t thou;     /* 0=none, 1='.', 2=' ', 3=',' */
    uint8_t dec;      /* 0='.', 1=',' */
    uint8_t semi;     /* 0="; ", 1=" ; ", 2=": ", 3=", ", 4=";" (tight), 5=AR RTL */
    uint8_t unit;     /* 0=" M", 1="M", 2=" М"(Cyrillic), 3=" mln", 4=AR */
};

/* Exact 29-language formatting rules matching stock Zf strings 0x050A & 0x07EF */
static const struct lang_fmt k_lang_fmt[ZFCP_LANG_COUNT] = {
    { 1u, 0u, 0u, 0u, 0u }, /*  0 JA: ×, "; XX.X M" */
    { 1u, 0u, 0u, 0u, 0u }, /*  1 EN: ×, "; XX.X M" */
    { 0u, 0u, 1u, 0u, 0u }, /*  2 DE */
    { 0u, 0u, 1u, 1u, 0u }, /*  3 FR: " ; XX,X M" */
    { 0u, 1u, 1u, 0u, 0u }, /*  4 ES: '.' thousands */
    { 0u, 0u, 1u, 0u, 0u }, /*  5 IT */
    { 2u, 2u, 1u, 2u, 0u }, /*  6 SV: " × ", ' ' thou, ": XX,X M" */
    { 0u, 0u, 1u, 0u, 0u }, /*  7 NL */
    { 0u, 0u, 0u, 0u, 1u }, /*  8 ZH-S: "; XX.XM" */
    { 0u, 0u, 0u, 0u, 0u }, /*  9 ZH-T */
    { 0u, 3u, 0u, 0u, 1u }, /* 10 KO: ',' thou, "; XX.XM" */
    { 3u, 0u, 1u, 0u, 2u }, /* 11 RU: " x ", Cyrillic М */
    { 0u, 0u, 0u, 0u, 0u }, /* 12 PT-BR */
    { 0u, 0u, 1u, 0u, 0u }, /* 13 PT-PT */
    { 0u, 0u, 1u, 0u, 0u }, /* 14 DA */
    { 0u, 0u, 1u, 0u, 3u }, /* 15 PL: " mln" */
    { 0u, 2u, 1u, 0u, 0u }, /* 16 FI: ' ' thou */
    { 0u, 0u, 1u, 0u, 0u }, /* 17 NO */
    { 1u, 0u, 1u, 0u, 0u }, /* 18 CS */
    { 1u, 0u, 1u, 0u, 0u }, /* 19 TR */
    { 0u, 0u, 1u, 0u, 0u }, /* 20 EL */
    { 3u, 0u, 1u, 0u, 0u }, /* 21 HU */
    { 3u, 0u, 1u, 3u, 0u }, /* 22 RO: ", XX,X M" */
    { 0u, 0u, 1u, 0u, 0u }, /* 23 ID */
    { 3u, 0u, 1u, 0u, 2u }, /* 24 UK: " x ", Cyrillic М */
    { 0u, 0u, 0u, 0u, 0u }, /* 25 TH */
    { 0u, 0u, 1u, 0u, 0u }, /* 26 VI */
    { 0u, 0u, 1u, 0u, 0u }, /* 27 HI */
    { 0u, 0u, 0u, 5u, 4u }, /* 28 AR: RTL */
};

static uint32_t u16_put(uint8_t *pool, uint32_t off, uint16_t ch) {
    if (off + 2u <= ZFCP_STR_POOL_CAP) {
        pool[off]     = (uint8_t)(ch & 0xffu);
        pool[off + 1] = (uint8_t)(ch >> 8);
        return off + 2u;
    }
    return off;
}

static uint32_t u16_puts(uint8_t *pool, uint32_t off, const char *s) {
    while (*s) off = u16_put(pool, off, (uint16_t)(uint8_t)*s++);
    return off;
}

static uint32_t u16_put_num(uint8_t *pool, uint32_t off, uint32_t v, uint8_t thou) {
    char d[10];
    uint32_t n = 0u;
    do { d[n++] = (char)('0' + (v % 10u)); v /= 10u; } while (v && n < 10u);
    for (uint32_t i = n; i > 0u; --i) {
        if (thou && i < n && (i % 3u) == 0u) {
            const uint16_t sep = (thou == 1u) ? (uint16_t)'.' : (thou == 2u) ? (uint16_t)' ' : (uint16_t)',';
            off = u16_put(pool, off, sep);
        }
        off = u16_put(pool, off, (uint16_t)(uint8_t)d[i - 1u]);
    }
    return off;
}

static uint32_t u16_put_mul(uint8_t *pool, uint32_t off, uint8_t mul) {
    if (mul == 1u) return u16_put(pool, off, 0x00d7u);
    if (mul == 2u) { off = u16_put(pool, off, ' '); off = u16_put(pool, off, 0x00d7u); return u16_put(pool, off, ' '); }
    if (mul == 3u) return u16_puts(pool, off, " x ");
    return u16_put(pool, off, 'x');
}

static void build_29lang_strings(struct zfcp_state *st) {
    /* Align '(' column with stock FX / DX / 1:1 / 16:9 across all 29 languages:
     *   - L00 (JA, col 6):              "APS-H ", "2.0X  "
     *   - L08/L09/L10 (ZH-S/ZH-T/KO c5):"APS-H",  "2.0X "
     *   - Other langs (proportional):   "APS-H ", "2.0X "
     */
    static const char *const k_row_ja[ZFCP_N_CUSTOM]   = { "APS-H ", "2.0X  " };
    static const char *const k_row_cjk5[ZFCP_N_CUSTOM] = { "APS-H",  "2.0X "  };
    static const char *const k_row_prop[ZFCP_N_CUSTOM] = { "APS-H ", "2.0X "  };
    static const uint16_t k_row_mm[ZFCP_N_CUSTOM][2]   = { { 28u, 19u }, { 18u, 12u } };
    static const uint16_t k_mp10[ZFCP_N_CUSTOM][3] = {
        { 145u, 81u, 36u },  /* HX: 14.5, 8.1, 3.6 M */
        {  61u, 34u, 15u },  /* MX 2x: 6.1, 3.4, 1.5 M */
    };

    uint32_t pos = 0u;
    for (uint32_t lang = 0u; lang < ZFCP_LANG_COUNT; ++lang) {
        const struct lang_fmt *f = &k_lang_fmt[lang];
        const char *const *row_names = (lang == 0u) ? k_row_ja
            : (lang >= 8u && lang <= 10u) ? k_row_cjk5 : k_row_prop;
        /* 0..1: Page 43 row names ("APS-H (28×19)", "M43  (17×13)") */
        for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
            const uint32_t start = pos;
            if (f->semi == 5u) pos = u16_put(st->str_pool, pos, 0x202bu); /* RLE */
            pos = u16_puts(st->str_pool, pos, row_names[ci]);
            if (f->semi == 5u) pos = u16_put(st->str_pool, pos, 0x200fu); /* RLM */
            pos = u16_put(st->str_pool, pos, '(');
            pos = u16_put_num(st->str_pool, pos, k_row_mm[ci][0], 0u);
            pos = u16_put_mul(st->str_pool, pos, (f->mul == 1u) ? 1u : (f->mul == 3u) ? 3u : 0u);
            pos = u16_put_num(st->str_pool, pos, k_row_mm[ci][1], 0u);
            pos = u16_put(st->str_pool, pos, ')');
            st->str_idx[lang][ci].off   = start;
            st->str_idx[lang][ci].bytes = pos - start;
            pos = u16_put(st->str_pool, pos, 0u);
        }
        /* 3..8: L/M/S pixel + MP labels (HX: 3..5, MX: 6..8) */
        for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
            for (uint32_t sz = 0u; sz < 3u; ++sz) {
                const uint32_t tid = 3u + ci * 3u + sz;
                const uint32_t start = pos;
                const uint32_t w = k_specs[ci].lms[sz][0];
                const uint32_t h = k_specs[ci].lms[sz][1];
                const uint32_t mp = k_mp10[ci][sz];
                if (f->semi == 5u) pos = u16_put(st->str_pool, pos, 0x202bu);
                pos = u16_put_num(st->str_pool, pos, w, f->thou);
                pos = u16_put_mul(st->str_pool, pos, f->mul);
                pos = u16_put_num(st->str_pool, pos, h, f->thou);
                if (f->semi == 0u) pos = u16_puts(st->str_pool, pos, "; ");
                else if (f->semi == 1u) pos = u16_puts(st->str_pool, pos, " ; ");
                else if (f->semi == 2u) pos = u16_puts(st->str_pool, pos, ": ");
                else if (f->semi == 3u) pos = u16_puts(st->str_pool, pos, ", ");
                else { pos = u16_put(st->str_pool, pos, 0x061bu); pos = u16_put(st->str_pool, pos, ' '); }
                pos = u16_put_num(st->str_pool, pos, mp / 10u, 0u);
                pos = u16_put(st->str_pool, pos, f->dec ? (uint16_t)',' : (uint16_t)'.');
                pos = u16_put(st->str_pool, pos, (uint16_t)('0' + (mp % 10u)));
                if (f->unit == 0u) pos = u16_puts(st->str_pool, pos, " M");
                else if (f->unit == 1u) pos = u16_put(st->str_pool, pos, 'M');
                else if (f->unit == 2u) { pos = u16_put(st->str_pool, pos, ' '); pos = u16_put(st->str_pool, pos, 0x041cu); }
                else if (f->unit == 3u) pos = u16_puts(st->str_pool, pos, " mln");
                else {
                    pos = u16_put(st->str_pool, pos, ' ');
                    pos = u16_put(st->str_pool, pos, 0x0645u);
                    pos = u16_put(st->str_pool, pos, 0x064au);
                    pos = u16_put(st->str_pool, pos, 0x062cu);
                    pos = u16_put(st->str_pool, pos, 0x0627u);
                }
                st->str_idx[lang][tid].off   = start;
                st->str_idx[lang][tid].bytes = pos - start;
                pos = u16_put(st->str_pool, pos, 0u);
            }
        }
    }
}

/* ============================================================================
 * 5. Shadow .rodata Tables (Written to PA = cave_pa + 0xB000, Read at 0x4128B000)
 * ============================================================================ */
static void build_ro_shadows(uint64_t cave_pa) {
    uint8_t *ro = (uint8_t *)(uintptr_t)(cave_pa + ZFCP_RO_SHADOW_OFF);
    mem_zero(ro, ZFCP_RO_SHADOW_USED);

    /* 1. EXIF crop factor table (copy 20 x u32 from 0x43EA0F14, patch slots 2/3) */
    uint32_t *exif = (uint32_t *)(void *)(ro + ZFCP_RO_EXIF_OFF);
    mem_copy(exif, (const void *)(uintptr_t)ZF_RO_EXIF_CROP, 80u);
    /* Pairs (factor, area_slot): [2]=(11,2) -> (20,2); [3]=(12,3) -> (13,3) */
    exif[2 * 2] = 20u;
    exif[3 * 2] = 13u;

    /* 3. Playback area->class table (copy 9 x u32 from 0x43EC4E80: [2]=0, [3]=0 -> 3:2) */
    uint32_t *cls = (uint32_t *)(void *)(ro + ZFCP_RO_PB_CLS_OFF);
    mem_copy(cls, (const void *)(uintptr_t)ZF_RO_PB_CLS, 36u);
    cls[2] = 0u;
    cls[3] = 0u;

    /* 4. Eight Playback preview jump tables (copied from stock .rodata, slot 2 -> stock 3:2) */
    uint64_t *jt1 = (uint64_t *)(void *)(ro + ZFCP_RO_PB_JT1_OFF);
    mem_copy(jt1, (const void *)(uintptr_t)ZF_RO_PB_JT1, 7u * 8u);
    jt1[0] = ZF_PB_JT1_32;                       /* area 2 -> 3:2 */

    uint64_t *jt2 = (uint64_t *)(void *)(ro + ZFCP_RO_PB_JT2_OFF);
    mem_copy(jt2, (const void *)(uintptr_t)ZF_RO_PB_JT2, 7u * 8u);
    jt2[0] = ZF_PB_JT2_32;                       /* area 2 -> 3:2 */

    uint64_t *jt3 = (uint64_t *)(void *)(ro + ZFCP_RO_PB_JT3_OFF);
    mem_copy(jt3, (const void *)(uintptr_t)ZF_RO_PB_JT3, 9u * 8u);
    jt3[2] = ZF_PB_JT3_32;

    uint64_t *jt4 = (uint64_t *)(void *)(ro + ZFCP_RO_PB_JT4_OFF);
    mem_copy(jt4, (const void *)(uintptr_t)ZF_RO_PB_JT4, 9u * 8u);
    jt4[2] = ZF_PB_JT4_32;

    uint64_t *jt5 = (uint64_t *)(void *)(ro + ZFCP_RO_PB_JT5_OFF);
    mem_copy(jt5, (const void *)(uintptr_t)ZF_RO_PB_JT5, 9u * 8u);
    jt5[2] = ZF_PB_JT5_32;

    uint64_t *jt6 = (uint64_t *)(void *)(ro + ZFCP_RO_PB_JT6_OFF);
    mem_copy(jt6, (const void *)(uintptr_t)ZF_RO_PB_JT6, 9u * 8u);
    jt6[2] = ZF_PB_JT6_32;

    uint64_t *jt7 = (uint64_t *)(void *)(ro + ZFCP_RO_PB_JT7_OFF);
    mem_copy(jt7, (const void *)(uintptr_t)ZF_RO_PB_JT7, 14u * 8u);
    jt7[3] = ZF_PB_JT7_32;                       /* fcode 3 = slot 2 (MX 2x) -> 3:2 */

    uint64_t *jt8 = (uint64_t *)(void *)(ro + ZFCP_RO_PB_JT8_OFF);
    mem_copy(jt8, (const void *)(uintptr_t)ZF_RO_PB_JT8, 14u * 8u);
    jt8[3] = ZF_PB_JT8_32;

    /* 5. BADA00/90 LV 8-byte origin structs {u16 ox, u16 oy, 0, 0} */
    uint64_t *orig = (uint64_t *)(void *)(ro + ZFCP_RO_BADA_ORIG_OFF);
    orig[0] = (uint64_t)pk16(k_specs[0].bada_ox, k_specs[0].bada_oy); /* HX: (234, 154) */
    orig[1] = (uint64_t)pk16(k_specs[1].bada_ox, k_specs[1].bada_oy); /* MX: (506, 334) */

    /* 6. AF/Subject-Detect GUI map (copy 9 x u32 from 0x43EC51C0: [3]=8, [2]=9) */
    uint32_t *af_gui = (uint32_t *)(void *)(ro + ZFCP_RO_AF_GUI_MAP_OFF);
    mem_copy(af_gui, (const void *)(uintptr_t)ZF_RO_AF_GUI_MAP, 36u);
    af_gui[ZFCP_SLOT_HX] = 8u;
    af_gui[ZFCP_SLOT_MX] = 9u;

    /* 7. AF/PTP active-dimension JT (copy 7 x u64 from 0x43EC5160, indexed by area - 1) */
    uint64_t *ptp = (uint64_t *)(void *)(ro + ZFCP_RO_PTP_DIMS_OFF);
    mem_copy(ptp, (const void *)(uintptr_t)ZF_RO_PTP_DIMS_JT, 7u * 8u);
    ptp[ZFCP_SLOT_MX - 1u] = (uint64_t)(uintptr_t)&s_ptp_dims_mx;
    ptp[ZFCP_SLOT_HX - 1u] = (uint64_t)(uintptr_t)&s_ptp_dims_hx;

    dcache_clean_range(cave_pa + ZFCP_RO_SHADOW_OFF, ZFCP_RO_SHADOW_USED);
}

/* ============================================================================
 * 6. Native Page 43 ("Choose image area") 6-Row Builder
 * ============================================================================ */
static void build_page43(struct zfcp_state *st) {
    /* Stock 5 rows at 0x43BB3974: [0]=FX, [1]=DX, [2]=hidden(2), [3]=1:1, [4]=16:9 */
    const uint32_t *stock_rows = (const uint32_t *)(uintptr_t)ZF_RO_P43_ROWS;
    const uint8_t  *ev_tpl     = (const uint8_t  *)(uintptr_t)ZF_RO_P43_EV_BASE;

    /* Order: FX(0), APS-H(3), DX(1), M43(2), 1:1(8), 16:9(4) */
    mem_copy(st->p43_rows[0], &stock_rows[0 * 11u], 44u); /* FX */
    mem_copy(st->p43_rows[1], &stock_rows[0 * 11u], 44u); /* APS-H template */
    mem_copy(st->p43_rows[2], &stock_rows[1 * 11u], 44u); /* DX */
    mem_copy(st->p43_rows[3], &stock_rows[0 * 11u], 44u); /* M43 template */
    mem_copy(st->p43_rows[4], &stock_rows[3 * 11u], 44u); /* 1:1 */
    mem_copy(st->p43_rows[5], &stock_rows[4 * 11u], 44u); /* 16:9 */

    /* Custom row fields: [0]=text_id, [1]=0xFFFF, [4]=flags(0x00101001), [5]=icon_id, [6]=item_id */
    st->p43_rows[1][0] = ZFCP_VID_TEXT_BASE + 0u;
    st->p43_rows[1][4] = 0x00101001u;
    st->p43_rows[1][5] = ZFCP_VID_ICON_BASE + 0u; /* HX 36x36 */
    st->p43_rows[1][6] = ZFCP_ITEM_HX;

    st->p43_rows[3][0] = ZFCP_VID_TEXT_BASE + 1u;
    st->p43_rows[3][4] = 0x00101001u;
    st->p43_rows[3][5] = ZFCP_VID_ICON_BASE + 1u; /* MX 36x36 */
    st->p43_rows[3][6] = ZFCP_ITEM_MX;

    /* Clone 18x32 B event table for all 6 rows and patch the 3 OK handlers (events 0x2AF, 0x2B4, 0x2D7; fn @ +0x08) */
    const uint64_t ok_fns[ZFCP_P43_ROWS] = {
        (uint64_t)(uintptr_t)&t_p43_ok_fx,
        (uint64_t)(uintptr_t)&t_p43_ok_hx,
        (uint64_t)(uintptr_t)&t_p43_ok_dx,
        (uint64_t)(uintptr_t)&t_p43_ok_mx,
        (uint64_t)(uintptr_t)&t_p43_ok_11,
        (uint64_t)(uintptr_t)&t_p43_ok_169,
    };
    for (uint32_t r = 0u; r < ZFCP_P43_ROWS; ++r) {
        mem_copy(st->p43_events[r], ev_tpl, ZFCP_P43_EV_BYTES);
        for (uint32_t e = 0u; e < 18u; ++e) {
            uint64_t *rec = (uint64_t *)(void *)(st->p43_events[r] + e * 32u);
            if (rec[0] == 0x2afu || rec[0] == 0x2b4u || rec[0] == 0x2d7u) {
                rec[1] = ok_fns[r];
            }
        }
        st->p43_evptr[r] = (uint64_t)(uintptr_t)st->p43_events[r];
    }
}

/* ============================================================================
 * 6b. Zero-Overflow 6-Option i-Menu, Fn Quick-Area, Info/Touch, & QA Builders
 * ============================================================================ */
struct ui_area_opt {
    uint32_t ds_val;
    uint16_t icon_id;
    uint16_t pad;
    uint32_t text_id;
};

static const struct ui_area_opt k_ui_area_opts[6] = {
    { ZFCP_SLOT_FX,   0x084cu, 0u, 0x04ceu },                                  /* FX */
    { ZFCP_SLOT_HX,   ZFCP_VID_ICON_BASE + 3u, 0u, ZFCP_VID_TEXT_BASE + 0u },  /* HX 36x32 */
    { ZFCP_SLOT_DX,   0x084bu, 0u, 0x02f6u },                                  /* DX */
    { ZFCP_SLOT_MX,   ZFCP_VID_ICON_BASE + 4u, 0u, ZFCP_VID_TEXT_BASE + 1u },  /* MX 36x32 */
    { ZFCP_SLOT_1_1,  0x0848u, 0u, 0x04cfu },                                  /* 1:1 */
    { ZFCP_SLOT_16_9, 0x084au, 0u, 0x050au },                                  /* 16:9 */
};

static uint32_t fill_ui_area_list(uint16_t icons[8], uint32_t texts[8], uint32_t map[8][2],
                                  uint32_t cur, uint32_t lim_dx, uint32_t lim_11, uint32_t lim_169,
                                  uint32_t *out_grey_idx) {
    for (uint32_t i = 0u; i < 8u; ++i) {
        icons[i] = 0u;
        texts[i] = 0u;
        map[i][0] = 0xau;
        map[i][1] = 0u;
    }
    uint32_t n = 0u;
    uint32_t grey = 6u;
    for (uint32_t i = 0u; i < 6u; ++i) {
        const struct ui_area_opt *o = &k_ui_area_opts[i];
        int keep = 1;
        int is_lim_grey = 0;
        if (o->ds_val == ZFCP_SLOT_DX) {
            keep = (lim_dx == 1u || cur == ZFCP_SLOT_DX);
            is_lim_grey = (lim_dx == 0u && cur == ZFCP_SLOT_DX);
        } else if (o->ds_val == ZFCP_SLOT_1_1) {
            keep = (lim_11 == 1u || cur == ZFCP_SLOT_1_1);
            is_lim_grey = (lim_11 == 0u && cur == ZFCP_SLOT_1_1);
        } else if (o->ds_val == ZFCP_SLOT_16_9) {
            keep = (lim_169 == 1u || cur == ZFCP_SLOT_16_9);
            is_lim_grey = (lim_169 == 0u && cur == ZFCP_SLOT_16_9);
        }
        if (!keep) continue;
        icons[n] = o->icon_id;
        texts[n] = o->text_id;
        map[n][0] = o->ds_val;
        map[n][1] = n;
        if (is_lim_grey) grey = n;
        ++n;
    }
    *out_grey_idx = grey;
    return n;
}

void el1_fn_info_build(uint8_t *out_count);

static void build_qa_tables(struct zfcp_state *st) {
    /* 6-entry global Quick-Action ds_val -> ui_idx table (matches Page 43 & s_qa_osd_idx) */
    for (uint32_t i = 0u; i < 8u; ++i) {
        st->qa_map[i][0] = 0xau;
        st->qa_map[i][1] = 0u;
    }
    for (uint32_t i = 0u; i < 6u; ++i) {
        st->qa_map[i][0] = k_ui_area_opts[i].ds_val;
        st->qa_map[i][1] = i;
    }
    /* Clone 32-byte 0x438013D8 descriptor: [0..1] Photo (6 entries), [2..3] Movie verbatim */
    mem_copy(st->qa_map_desc, (const void *)(uintptr_t)ZF_RO_QA_AREA_DESC, 32u);
    st->qa_map_desc[0] = (uint64_t)(uintptr_t)st->qa_map;
    st->qa_map_desc[1] = 6u;
    /* Clone 48-byte 0x437FE7A0 item descriptor with [+8] -> &st->qa_map_desc */
    mem_copy(st->qa_item, (const void *)(uintptr_t)ZF_RO_QA_AREA_ITEM, 48u);
    st->qa_item[1] = (uint64_t)(uintptr_t)st->qa_map_desc;

    /* 6-entry 12-tile i-menu grid icon & subtitle-text tables (matches 0x0A02875AE0 / 0x0A0287B1C0) */
    for (uint32_t i = 0u; i < 6u; ++i) {
        st->qa_tile_icons[i].key = i;
        st->qa_tile_icons[i].typ = 1u;
        st->qa_tile_icons[i].val = (uint32_t)k_ui_area_opts[i].icon_id;
        st->qa_tile_icons[i].pad = 0u;
        st->qa_tile_icons[i].ptr = 0u;
        st->qa_tile_texts[i].key = i;
        st->qa_tile_texts[i].typ = 2u;
        st->qa_tile_texts[i].val = k_ui_area_opts[i].text_id;
        st->qa_tile_texts[i].pad = 0u;
        st->qa_tile_texts[i].ptr = 0u;
    }

    /* Clone 3 item_id -> screen_id tables (.rodata 0x42A03658/A08/DB8) and redirect
     * Choose image area (id=84, id=1) from 4-box screen (0x622/0x668) -> native 6-box (0x624/0x66A)
     */
    mem_copy(st->qa_scr_a84, (const void *)(uintptr_t)ZF_RO_QA_SCR_A84, 118u * 8u);
    for (uint32_t i = 0u; i < 118u; ++i) {
        if (st->qa_scr_a84[2u * i] == 84u) st->qa_scr_a84[2u * i + 1u] = 0x624u;
    }
    mem_copy(st->qa_scr_b84, (const void *)(uintptr_t)ZF_RO_QA_SCR_B84, 118u * 8u);
    for (uint32_t i = 0u; i < 118u; ++i) {
        if (st->qa_scr_b84[2u * i] == 84u) st->qa_scr_b84[2u * i + 1u] = 0x66au;
    }
    mem_copy(st->qa_scr_a1, (const void *)(uintptr_t)ZF_RO_QA_SCR_A1, 64u * 8u);
    for (uint32_t i = 0u; i < 64u; ++i) {
        if (st->qa_scr_a1[2u * i] == 1u) st->qa_scr_a1[2u * i + 1u] = 0x624u;
    }

    /* Pre-populate default 6-entry imenu & live Fn/i-menu count (0x0A03467A6C = 6) */
    uint32_t grey = 6u;
    st->imenu_count = fill_ui_area_list(st->imenu_icons, st->imenu_texts, st->imenu_map, 0u, 1u, 1u, 1u, &grey);
    uint8_t fn_cnt = 0u;
    el1_fn_info_build(&fn_cnt);
}

static const uint64_t k_qa_tile_descs[10] = {
    ZF_DATA_QA_TILE_ICONS_A + 0x00u,
    ZF_DATA_QA_TILE_ICONS_A + 0x38u,
    ZF_DATA_QA_TILE_ICONS_A + 0x70u,
    ZF_DATA_QA_TILE_ICONS_A + 0xa8u,
    ZF_DATA_QA_TILE_ICONS_B + 0x00u,
    ZF_DATA_QA_TILE_ICONS_B + 0x38u,
    ZF_DATA_QA_TILE_ICONS_B + 0x70u,
    ZF_DATA_QA_TILE_ICONS_B + 0xa8u,
    ZF_DATA_QA_TILE_TEXT_A,
    ZF_DATA_QA_TILE_TEXT_B,
};

static const uint64_t k_qa_bar_ents[3] = {
    ZF_DATA_QA_BAR_ENT_A1,
    ZF_DATA_QA_BAR_ENT_A84,
    ZF_DATA_QA_BAR_ENT_B84,
};

static const uint64_t k_qa_bar_tpls[3] = {
    ZF_DATA_QA_BAR_TPL_A,
    ZF_DATA_QA_BAR_TPL_A,
    ZF_DATA_QA_BAR_TPL_B,
};

static const uint64_t k_qa_bar_btns[3] = {
    ZF_DATA_QA_BAR_BTN_A,
    ZF_DATA_QA_BAR_BTN_A,
    ZF_DATA_QA_BAR_BTN_B,
};

static void build_qa_6box_bar(struct zfcp_state *st, uint32_t b, uint64_t orig_sub_ptr) {
    struct zfcp_qa_bar *bar = &st->qa_bar[b];
    mem_zero(bar, (uint32_t)sizeof(*bar));
    /* [0]: subtitle text widget from stock entry; [15]: footer widget from stock sub[15] */
    mem_copy(&bar->subs[0u], (const void *)(uintptr_t)orig_sub_ptr, 16u);
    mem_copy(&bar->subs[15u * 16u], (const void *)(uintptr_t)(orig_sub_ptr + 15u * 16u), 16u);
    const uint64_t tpl_base = k_qa_bar_tpls[b];
    const uint64_t btn_base = k_qa_bar_btns[b];
    for (uint32_t k = 0u; k < 6u; ++k) {
        mem_copy(bar->desc[k], (const void *)(uintptr_t)(tpl_base + (uint64_t)k * 0x38u), 0x38u);
        *(uint64_t *)(void *)(bar->desc[k] + 0x08u) = (uint64_t)(uintptr_t)st->qa_tile_icons;
        *(uint32_t *)(void *)(bar->desc[k] + 0x10u) = 6u;
        bar->p2[k][1] = (uint64_t)(uintptr_t)bar->desc[k];
        bar->p2[k][4] = btn_base + (uint64_t)k * 0x30u;
        uint8_t *se = &bar->subs[(3u + k) * 16u];
        *(uint64_t *)(void *)(se + 0x00u) = (uint64_t)(uintptr_t)bar->p2[k];
        se[8] = 1u;
    }
}

/* ============================================================================
 * 7. EL1 Init & Restore Entry Points (Called Once from EL0 via FX_BIND_FUNCTION)
 * ============================================================================ */
uint64_t zfcp_el1_init(uint64_t state_va, uint64_t cave_pa) {
    struct zfcp_state *st = (struct zfcp_state *)(uintptr_t)state_va;
    if (!st || st->magic != ZFCP_STATE_MAGIC || !cave_pa) return 1u;

    /* 1. Build RO shadow tables in cave + 29-language strings + Page 43 + i-Menu/Fn/QA structures */
    build_ro_shadows(cave_pa);
    build_29lang_strings(st);
    build_page43(st);
    build_qa_tables(st);

    /* 2. Synthesize Still k0/s0, LV k1/s1, and dedicated 7 x u16 BADCA0/BADCF0 ISP ROI blocks */
    const uint8_t *fx_k1 = (const uint8_t *)(uintptr_t)ZF_DATA_FX_K1_TPL;
    for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
        build_still_s0_k0(&k_specs[ci], st->k0[ci], st->s0[ci]);
        build_lv_k1_s1(fx_k1, &k_specs[ci], st->k1[ci], st->s1[ci]);
        for (uint32_t j = 0u; j < 7u; ++j) {
            st->badca0[ci][j] = k_badca0[ci][j];
            st->badcf0[ci][j] = k_badcf0[ci][j];
        }
        st->badca0[ci][7] = 0u;
        st->badcf0[ci][7] = 0u;
    }

    /* 3. Back up & populate all RW .data tables */
    const int do_bk = (st->tables_applied == 0u);
    const uint64_t bada_lv_fn[ZFCP_N_CUSTOM] = {
        (uint64_t)(uintptr_t)&s_bada_lv_hx,
        (uint64_t)(uintptr_t)&s_bada_lv_mx,
    };
    const uint64_t bada_st_fn[ZFCP_N_CUSTOM] = {
        (uint64_t)(uintptr_t)&s_bada_st_hx,
        (uint64_t)(uintptr_t)&s_bada_st_mx,
    };
    const uint64_t max_fn[ZFCP_N_CUSTOM] = {
        (uint64_t)(uintptr_t)&s_max_hx,
        (uint64_t)(uintptr_t)&s_max_mx,
    };
    const uint64_t lcd_fn[ZFCP_N_CUSTOM] = {
        ZF_FN_LCD_32,
        (uint64_t)(uintptr_t)&s_lcd_2x,
    };
    const uint64_t crop_orig_fn[ZFCP_N_CUSTOM] = {
        (uint64_t)(uintptr_t)&s_crop_orig_hx,
        (uint64_t)(uintptr_t)&s_crop_orig_mx,
    };
    const uint32_t ae_cls_val[ZFCP_N_CUSTOM] = { 0u, 1u }; /* HX->FX(0), MX->DX(1) */

    for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
        const struct crop_spec *sp = &k_specs[ci];
        const uint32_t s = sp->slot;
        const uint32_t raw_pk = pk16(sp->raw_w, sp->raw_h);
        const uint32_t jpg_l  = pk16(sp->lms[0][0], sp->lms[0][1]);
        const uint32_t jpg_m  = pk16(sp->lms[1][0], sp->lms[1][1]);
        const uint32_t jpg_s  = pk16(sp->lms[2][0], sp->lms[2][1]);
        const uint32_t crop_pk = pk16(sp->cx, sp->cy);

        volatile uint32_t *p_raw  = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_RAW + 8u * s));
        volatile uint32_t *p_lms  = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_JPEG_LMS + 8u * s));
        volatile uint32_t *p_win  = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_WINDOW + 8u * s));
        volatile uint32_t *p_qraw = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_QRAW + 8u * s));
        volatile uint32_t *p_qjpg = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_QJPEG + 8u * s));
        volatile uint32_t *p_jout = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_JPEG_OUT + 8u * s));
        volatile uint32_t *p_crop = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_CROP0 + 8u * s));
        volatile uint32_t *p_orig = (volatile uint32_t *)(uintptr_t)(ZF_DATA_ORIGIN + 4u * s);
        volatile uint32_t *p_ro   = (volatile uint32_t *)(uintptr_t)(ZF_DATA_RAWOUT + 0x28u * s);
        volatile uint32_t *p_t1   = (volatile uint32_t *)(uintptr_t)(ZF_DATA_T1 + 72u * s);

        if (do_bk) {
            for (uint32_t i = 0u; i < 3u; ++i) { st->backup.raw[ci][i] = p_raw[i]; st->backup.jpeg_lms[ci][i] = p_lms[i]; st->backup.window[ci][i] = p_win[i]; }
            st->backup.origin[ci] = *p_orig;
            st->backup.qraw[ci]   = *p_qraw;
            st->backup.qjpeg[ci]  = *p_qjpg;
            for (uint32_t i = 0u; i < 6u; ++i) { st->backup.jpeg_out[ci][i] = p_jout[i]; st->backup.crop[ci][i] = p_crop[i]; }
            for (uint32_t i = 0u; i < 10u; ++i) st->backup.rawout[ci][i] = p_ro[i];
            for (uint32_t i = 0u; i < 18u; ++i) st->backup.t1[ci][i] = p_t1[i];
            st->backup.isp_k0[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K0 + 8u * s);
            st->backup.isp_s0[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S0 + 8u * s);
            st->backup.isp_k1[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K1 + 8u * s);
            st->backup.isp_s1[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S1 + 8u * s);
            st->backup.isp_k1_alt[ci] = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K1_ALT + 8u * s);
            st->backup.isp_s1_alt[ci] = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S1_ALT + 8u * s);
            st->backup.bada00[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA00 + 8u * s);
            st->backup.bada48[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA48 + 8u * s);
            st->backup.bada90[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA90 + 8u * s);
            st->backup.badca0[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADCA0 + 8u * s);
            st->backup.badcf0[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADCF0 + 8u * s);
            st->backup.lcd_lv_jt[ci]  = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_LCD_LV_JT + 8u * s);
            st->backup.blackout[ci]   = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_BLACKOUT + 4u * (s - 2u));
            st->backup.area_class[ci] = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AREA_CLASS + 4u * (s - 2u));
            st->backup.max_jt[ci]     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_MAX_JT + 8u * s);
            st->backup.lit_af_map[ci] = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_LIT_AF_MAP + 4u * (s - 1u));
            st->backup.dist_9428[ci]  = *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_9428 + 2u * s);
            st->backup.dist_f1d0[ci]  = *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1D0 + 2u * s);
            st->backup.dist_f1e2[ci]  = *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1E2 + 2u * s);
            st->backup.dist_f1f4[ci]  = *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1F4 + 2u * s);
            st->backup.crop_orig_jt[ci]  = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_CROP_ORIG_JT + 8u * s);
            st->backup.sensor_timing[ci] = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_SENSOR_TIMING + 4u * s);
            st->backup.sapp_mode_jt[ci]  = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_SAPP_MODE_JT + 8u * s);
            st->backup.ae_area_cls[ci]   = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AE_AREA_CLS + 4u * s);
            st->backup.af_gui_map_rw[ci] = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AF_GUI_MAP_RW + 4u * s);
        }

        p_raw[0] = raw_pk; p_raw[1] = raw_pk; p_raw[2] = raw_pk;
        p_lms[0] = jpg_l;  p_lms[1] = jpg_m;  p_lms[2] = jpg_s;
        p_win[0] = raw_pk; p_win[1] = 0u;     p_win[2] = 0u;
        *p_orig  = pk16(sp->ox, sp->oy);
        *p_qraw  = pk16(sp->qraw_w, sp->qraw_h);
        *p_qjpg  = pk16(sp->qjpg_w, sp->qjpg_h);
        p_jout[0] = jpg_l; p_jout[1] = jpg_l; p_jout[2] = jpg_l;
        p_jout[3] = 0u;    p_jout[4] = 0u;    p_jout[5] = 0u;
        p_crop[0] = crop_pk; p_crop[1] = crop_pk; p_crop[2] = crop_pk;
        p_crop[3] = 0u;      p_crop[4] = 0u;      p_crop[5] = 0u;

        uint32_t ro_row[10], t1_row[18];
        compute_rawout(sp->raw_w, sp->raw_h, ro_row);
        compute_t1_row(sp->lms, t1_row);
        for (uint32_t i = 0u; i < 10u; ++i) p_ro[i] = ro_row[i];
        for (uint32_t i = 0u; i < 18u; ++i) p_t1[i] = t1_row[i];

        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K0 + 8u * s)     = (uint64_t)(uintptr_t)st->k0[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S0 + 8u * s)     = (uint64_t)(uintptr_t)st->s0[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K1 + 8u * s)     = (uint64_t)(uintptr_t)st->k1[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S1 + 8u * s)     = (uint64_t)(uintptr_t)st->s1[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K1_ALT + 8u * s) = ZF_DATA_FX_K1_ALT;
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S1_ALT + 8u * s) = ZF_DATA_FX_S1_ALT;

        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA00 + 8u * s)     = bada_lv_fn[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA48 + 8u * s)     = bada_st_fn[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA90 + 8u * s)     = bada_lv_fn[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADCA0 + 8u * s)     = (uint64_t)(uintptr_t)st->badca0[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADCF0 + 8u * s)     = (uint64_t)(uintptr_t)st->badcf0[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_LCD_LV_JT + 8u * s)  = lcd_fn[ci];

        const uint32_t cls_val = sp->is_43 ? 3u : 0u;
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_BLACKOUT + 4u * (s - 2u))   = cls_val;
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AREA_CLASS + 4u * (s - 2u)) = cls_val;
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_MAX_JT + 8u * s)            = max_fn[ci];
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_LIT_AF_MAP + 4u * (s - 1u)) = sp->lit_idx;

        *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_9428 + 2u * s) = sp->dist_9428;
        *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1D0 + 2u * s) = sp->dist_f1d0;
        *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1E2 + 2u * s) = sp->dist_f1d0;
        *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1F4 + 2u * s) = sp->dist_f1f4;

        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_CROP_ORIG_JT + 8u * s)  = crop_orig_fn[ci];
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_SENSOR_TIMING + 4u * s) = 8600u;
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_SAPP_MODE_JT + 8u * s)  = ZF_FN_SAPP_MODE_7;
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AE_AREA_CLS + 4u * s)   = ae_cls_val[ci];
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AF_GUI_MAP_RW + 4u * s) = sp->lit_idx;
    }

    /* DISPLAY 8x9 (col 2 = stock 3:2 from col 0; slot 6 untouched) */
    for (uint32_t r = 0u; r < 8u; ++r) {
        volatile uint32_t *row = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_DISPLAY + 8u * r));
        if (do_bk) st->backup.display_col2[r] = row[2];
        row[2] = row[0];
    }

    /* Scalar RW .data fixes: AF_CMP_MAP[5], LV_MODE_MAP[3], AF_DIMS_JT[1], ROI_BOUNDS[1], AE_SCENE_JT[2], PHOTO_DIS_FLAG[2,3] */
    if (do_bk) {
        st->backup.af_cmp_map_5      = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AF_CMP_MAP + 4u * 5u);
        st->backup.lv_mode_map_3     = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_LV_MODE_MAP + 4u * 3u);
        st->backup.af_dims_jt_1      = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_AF_DIMS_JT + 8u * 1u);
        st->backup.roi_bounds_1      = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_ROI_BOUNDS + 4u * 1u);
        st->backup.ae_scene_jt_2     = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_AE_SCENE_JT + 8u * 2u);
        st->backup.photo_dis_flag[0] = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_PHOTO_DIS_FLAG + 4u * 2u);
        st->backup.photo_dis_flag[1] = *(volatile uint32_t *)(uintptr_t)(ZF_DATA_PHOTO_DIS_FLAG + 4u * 3u);
    }
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AF_CMP_MAP + 4u * 5u)      = 0u;
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_LV_MODE_MAP + 4u * 3u)     = 0u;
    *(volatile uint64_t *)(uintptr_t)(ZF_DATA_AF_DIMS_JT + 8u * 1u)      = ZF_FN_AF_DIMS_LMS;
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_ROI_BOUNDS + 4u * 1u)      = ZFCP_SLOT_HX;
    *(volatile uint64_t *)(uintptr_t)(ZF_DATA_AE_SCENE_JT + 8u * 2u)     = ZF_FN_AE_SCENE_DX;
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_PHOTO_DIS_FLAG + 4u * 2u)  = 0u;
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_PHOTO_DIS_FLAG + 4u * 3u)  = 0u;

    /* AF_MULTI_0 (77 sets), AF_SINGLE_0 (9 sets), & AF_GUI_CELLS */
    build_af_grids_and_gui(st);

    /* Page 43 descriptor (0x0A028D0070) & vtable entry (0x0A028EA958) */
    if (do_bk) {
        st->backup.p43_rows_ptr  = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x00u);
        st->backup.p43_evptr_ptr = *(volatile uint64_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x08u);
        st->backup.p43_count     = *(volatile uint16_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x10u);
        st->backup.p43_vt_entry  = *(volatile uint64_t *)(uintptr_t)ZF_DATA_P43_VT_ENTRY;
    }
    *(volatile uint64_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x00u) = (uint64_t)(uintptr_t)st->p43_rows;
    *(volatile uint64_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x08u) = (uint64_t)(uintptr_t)st->p43_evptr;
    *(volatile uint16_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x10u) = (uint16_t)ZFCP_P43_ROWS;
    *(volatile uint64_t *)(uintptr_t)ZF_DATA_P43_VT_ENTRY       = (uint64_t)(uintptr_t)&t_p43_entry;

    /* 12-tile i-menu grid icon (8 descs) & subtitle text (2 descs) RW .data descriptors */
    for (uint32_t i = 0u; i < 10u; ++i) {
        const uint64_t d = k_qa_tile_descs[i];
        if (do_bk) {
            st->backup.qa_tile_desc_arr[i] = *(volatile uint64_t *)(uintptr_t)(d + 0x08u);
            st->backup.qa_tile_desc_cnt[i] = *(volatile uint32_t *)(uintptr_t)(d + 0x10u);
        }
        const uint64_t arr = (i < 8u) ? (uint64_t)(uintptr_t)st->qa_tile_icons
                                      : (uint64_t)(uintptr_t)st->qa_tile_texts;
        *(volatile uint64_t *)(uintptr_t)(d + 0x08u) = arr;
        *(volatile uint32_t *)(uintptr_t)(d + 0x10u) = 6u;
    }

    /* Upgrade 4-box i-menu sub-bars (Table A id=1/84, Table B id=84) to native 6-box single row */
    for (uint32_t b = 0u; b < 3u; ++b) {
        const uint64_t ent = k_qa_bar_ents[b];
        if (do_bk) st->backup.qa_bar_ent_ptr[b] = *(volatile uint64_t *)(uintptr_t)(ent + 0x08u);
        build_qa_6box_bar(st, b, st->backup.qa_bar_ent_ptr[b]);
        *(volatile uint64_t *)(uintptr_t)(ent + 0x08u) = (uint64_t)(uintptr_t)st->qa_bar[b].subs;
    }

    st->tables_applied = 1u;
    dcache_clean_range(state_va, ZFCP_STATE_BYTES);
    __asm__ volatile("dsb sy" ::: "memory");
    return 0u;
}

uint64_t zfcp_el1_restore(uint64_t state_va) {
    struct zfcp_state *st = (struct zfcp_state *)(uintptr_t)state_va;
    if (!st || st->magic != ZFCP_STATE_MAGIC || !st->tables_applied) return 0u;

    /* 1. Restore Page 43 & 12-tile i-menu descriptors first so UI returns to stock 4 options */
    *(volatile uint64_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x00u) = st->backup.p43_rows_ptr;
    *(volatile uint64_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x08u) = st->backup.p43_evptr_ptr;
    *(volatile uint16_t *)(uintptr_t)(ZF_DATA_P43_DESC + 0x10u) = st->backup.p43_count;
    *(volatile uint64_t *)(uintptr_t)ZF_DATA_P43_VT_ENTRY       = st->backup.p43_vt_entry;
    for (uint32_t b = 0u; b < 3u; ++b) {
        const uint64_t ent = k_qa_bar_ents[b];
        *(volatile uint64_t *)(uintptr_t)(ent + 0x08u) = st->backup.qa_bar_ent_ptr[b];
    }
    for (uint32_t i = 0u; i < 10u; ++i) {
        const uint64_t d = k_qa_tile_descs[i];
        *(volatile uint64_t *)(uintptr_t)(d + 0x08u) = st->backup.qa_tile_desc_arr[i];
        *(volatile uint32_t *)(uintptr_t)(d + 0x10u) = st->backup.qa_tile_desc_cnt[i];
    }

    /* 2. Restore AF_MULTI_0 & AF_SINGLE_0 */
    for (uint32_t set = 0u; set < 77u; ++set) {
        for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
            volatile int16_t *dst = (volatile int16_t *)(uintptr_t)(ZF_DATA_AF_MULTI_0 + set * 0xfcu + k_specs[ci].slot * 0x1cu);
            for (uint32_t k = 0u; k < 14u; ++k) dst[k] = st->backup.af_multi_0[set][ci][k];
        }
    }
    for (uint32_t set = 0u; set < 9u; ++set) {
        for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
            volatile int16_t *dst = (volatile int16_t *)(uintptr_t)(ZF_DATA_AF_SINGLE_0 + set * 0xfcu + k_specs[ci].slot * 0x1cu);
            for (uint32_t k = 0u; k < 14u; ++k) dst[k] = st->backup.af_single_0[set][ci][k];
        }
    }

    /* 3. Restore DISPLAY, AF_CMP_MAP, LV_MODE_MAP, AF_DIMS_JT, ROI_BOUNDS, PHOTO_DIS_FLAG */
    for (uint32_t r = 0u; r < 8u; ++r) {
        volatile uint32_t *row = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_DISPLAY + 8u * r));
        row[2] = st->backup.display_col2[r];
    }
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AF_CMP_MAP + 4u * 5u)      = st->backup.af_cmp_map_5;
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_LV_MODE_MAP + 4u * 3u)     = st->backup.lv_mode_map_3;
    *(volatile uint64_t *)(uintptr_t)(ZF_DATA_AF_DIMS_JT + 8u * 1u)      = st->backup.af_dims_jt_1;
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_ROI_BOUNDS + 4u * 1u)      = st->backup.roi_bounds_1;
    *(volatile uint64_t *)(uintptr_t)(ZF_DATA_AE_SCENE_JT + 8u * 2u)     = st->backup.ae_scene_jt_2;
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_PHOTO_DIS_FLAG + 4u * 2u)  = st->backup.photo_dis_flag[0];
    *(volatile uint32_t *)(uintptr_t)(ZF_DATA_PHOTO_DIS_FLAG + 4u * 3u)  = st->backup.photo_dis_flag[1];

    /* 4. Restore per-slot RW .data tables */
    for (uint32_t ci = 0u; ci < ZFCP_N_CUSTOM; ++ci) {
        const uint32_t s = k_specs[ci].slot;
        volatile uint32_t *p_raw  = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_RAW + 8u * s));
        volatile uint32_t *p_lms  = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_JPEG_LMS + 8u * s));
        volatile uint32_t *p_win  = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_WINDOW + 8u * s));
        volatile uint32_t *p_qraw = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_QRAW + 8u * s));
        volatile uint32_t *p_qjpg = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_QJPEG + 8u * s));
        volatile uint32_t *p_jout = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_JPEG_OUT + 8u * s));
        volatile uint32_t *p_crop = (volatile uint32_t *)(uintptr_t)(*(const volatile uint64_t *)(uintptr_t)(ZF_DATA_PTR_CROP0 + 8u * s));
        volatile uint32_t *p_orig = (volatile uint32_t *)(uintptr_t)(ZF_DATA_ORIGIN + 4u * s);
        volatile uint32_t *p_ro   = (volatile uint32_t *)(uintptr_t)(ZF_DATA_RAWOUT + 0x28u * s);
        volatile uint32_t *p_t1   = (volatile uint32_t *)(uintptr_t)(ZF_DATA_T1 + 72u * s);

        for (uint32_t i = 0u; i < 3u; ++i) { p_raw[i] = st->backup.raw[ci][i]; p_lms[i] = st->backup.jpeg_lms[ci][i]; p_win[i] = st->backup.window[ci][i]; }
        *p_orig = st->backup.origin[ci];
        *p_qraw = st->backup.qraw[ci];
        *p_qjpg = st->backup.qjpeg[ci];
        for (uint32_t i = 0u; i < 6u; ++i) { p_jout[i] = st->backup.jpeg_out[ci][i]; p_crop[i] = st->backup.crop[ci][i]; }
        for (uint32_t i = 0u; i < 10u; ++i) p_ro[i] = st->backup.rawout[ci][i];
        for (uint32_t i = 0u; i < 18u; ++i) p_t1[i] = st->backup.t1[ci][i];

        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K0 + 8u * s)     = st->backup.isp_k0[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S0 + 8u * s)     = st->backup.isp_s0[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K1 + 8u * s)     = st->backup.isp_k1[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S1 + 8u * s)     = st->backup.isp_s1[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_K1_ALT + 8u * s) = st->backup.isp_k1_alt[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_ISP_S1_ALT + 8u * s) = st->backup.isp_s1_alt[ci];

        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA00 + 8u * s)     = st->backup.bada00[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA48 + 8u * s)     = st->backup.bada48[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADA90 + 8u * s)     = st->backup.bada90[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADCA0 + 8u * s)     = st->backup.badca0[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_BADCF0 + 8u * s)     = st->backup.badcf0[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_LCD_LV_JT + 8u * s)  = st->backup.lcd_lv_jt[ci];

        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_BLACKOUT + 4u * (s - 2u))   = st->backup.blackout[ci];
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AREA_CLASS + 4u * (s - 2u)) = st->backup.area_class[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_MAX_JT + 8u * s)            = st->backup.max_jt[ci];
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_LIT_AF_MAP + 4u * (s - 1u)) = st->backup.lit_af_map[ci];

        *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_9428 + 2u * s) = st->backup.dist_9428[ci];
        *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1D0 + 2u * s) = st->backup.dist_f1d0[ci];
        *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1E2 + 2u * s) = st->backup.dist_f1e2[ci];
        *(volatile uint16_t *)(uintptr_t)(ZF_DATA_DIST_F1F4 + 2u * s) = st->backup.dist_f1f4[ci];

        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_CROP_ORIG_JT + 8u * s)  = st->backup.crop_orig_jt[ci];
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_SENSOR_TIMING + 4u * s) = st->backup.sensor_timing[ci];
        *(volatile uint64_t *)(uintptr_t)(ZF_DATA_SAPP_MODE_JT + 8u * s)  = st->backup.sapp_mode_jt[ci];
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AE_AREA_CLS + 4u * s)   = st->backup.ae_area_cls[ci];
        *(volatile uint32_t *)(uintptr_t)(ZF_DATA_AF_GUI_MAP_RW + 4u * s) = st->backup.af_gui_map_rw[ci];
    }

    st->tables_applied = 0u;
    /* Rebuild stock 4-option Fn/i-menu table & ZF_BSS_FN_COUNT (0x0A03467A6C = 4) */
    uint8_t fn_cnt = 0u;
    ((void (*)(uint8_t *))(uintptr_t)ZF_FN_FN_INFO_BUILD)(&fn_cnt);
    dcache_clean_range(state_va, ZFCP_STATE_BYTES);
    __asm__ volatile("dsb sy" ::: "memory");
    return 0u;
}

/* ============================================================================
 * 7b. Single-Call EL1 Batch .text Patcher (Eliminates Torn MOVZ+MOVK Window)
 * ============================================================================ */
static inline void patch_insn_word(uint64_t va, uint64_t pa, uint32_t word) {
    *(volatile uint32_t *)(uintptr_t)pa = word;
    __asm__ volatile("dc cvau, %0" :: "r"(pa) : "memory");
    __asm__ volatile("dc cvau, %0" :: "r"(va) : "memory");
    __asm__ volatile("dsb ish" ::: "memory");
    __asm__ volatile("ic ivau, %0" :: "r"(va) : "memory");
}

uint64_t zfcp_el1_patch_text(uint64_t state_va, uint64_t skip_deferred) {
    struct zfcp_state *st = (struct zfcp_state *)(uintptr_t)state_va;
    if (!st || st->magic != ZFCP_STATE_MAGIC || st->patch_count > ZFCP_MAX_PATCHES) return 1u;
    const uint32_t n = st->patch_count;
    for (uint32_t i = 0u; i < n; ++i) {
        if (skip_deferred && (i == st->defer_idx0 || i == st->defer_idx1)) continue;
        const struct zfcp_patch_rec *r = &st->patches[i];
        patch_insn_word(r->va, r->pa, r->new_w);
    }
    __asm__ volatile("dsb ish\nisb" ::: "memory");
    return 0u;
}

uint64_t zfcp_el1_unpatch_text(uint64_t state_va) {
    struct zfcp_state *st = (struct zfcp_state *)(uintptr_t)state_va;
    if (!st || st->magic != ZFCP_STATE_MAGIC || st->patch_count > ZFCP_MAX_PATCHES) return 1u;
    for (uint32_t i = st->patch_count; i > 0u; --i) {
        const struct zfcp_patch_rec *r = &st->patches[i - 1u];
        patch_insn_word(r->va, r->pa, r->saved_w);
    }
    __asm__ volatile("dsb ish\nisb" ::: "memory");
    return 0u;
}

/* ============================================================================
 * 8. Runtime EL1 Callbacks (SYSCTL shutdown safety & Page 43 UI)
 * ============================================================================ */
void el1_on_sysctl(void *msg) {
    struct zfcp_state *st = get_state();
    if (!st || !st->enabled || !msg) return;
    const int32_t cmd = *(const volatile int32_t *)((const uint8_t *)msg + 0x20u);
    if (cmd != 0x08 && cmd != 0x18) return;
    const uint32_t cur = *(const volatile uint32_t *)(uintptr_t)ZF_DS_STILL_AREA_VA;
    if (cur == ZFCP_SLOT_MX || cur == ZFCP_SLOT_HX) {
        typedef uint32_t (*prop_set_fn)(uint32_t, uint32_t);
        ((prop_set_fn)(uintptr_t)ZF_FN_PROP_SET)(ZF_DS_STILL_AREA, ZFCP_SLOT_FX);
    }
}

void el1_p43_entry(void *menu_ctx) {
    struct zfcp_state *st = get_state();
    if (!st || !st->enabled) {
        typedef void (*stock_fn)(void *);
        ((stock_fn)(uintptr_t)ZF_FN_P43_STOCK_ENTRY)(menu_ctx);
        return;
    }
    typedef uint32_t (*prop_get_fn)(uint32_t);
    typedef uint32_t (*touch_chk_fn)(void);
    typedef uint32_t (*find_row_fn)(void *, uint32_t);
    typedef void (*set_hidden_fn)(void *, uint32_t, uint32_t);
    typedef void (*set_cursor_fn)(void *, uint32_t);
    typedef void (*set_radio_fn)(void *, uint32_t, uint32_t);
    const uint32_t area = ((prop_get_fn)(uintptr_t)ZF_FN_PROP_GET)(ZF_DS_STILL_AREA);
    uint32_t item = ZFCP_ITEM_FX;
    if (area == ZFCP_SLOT_HX)        item = ZFCP_ITEM_HX;
    else if (area == ZFCP_SLOT_DX)   item = ZFCP_ITEM_DX;
    else if (area == ZFCP_SLOT_MX)   item = ZFCP_ITEM_MX;
    else if (area == ZFCP_SLOT_1_1)  item = ZFCP_ITEM_1_1;
    else if (area == ZFCP_SLOT_16_9) item = ZFCP_ITEM_16_9;
    /* Keep reused stock item 0x2AC9 (HX) explicitly visible */
    const uint32_t hx_row = ((find_row_fn)(uintptr_t)ZF_FN_MENU_FIND_ROW)(menu_ctx, ZFCP_ITEM_HX);
    ((set_hidden_fn)(uintptr_t)ZF_FN_MENU_SET_HIDDEN)(menu_ctx, hx_row, 0u);
    if (((touch_chk_fn)(uintptr_t)ZF_FN_MENU_TOUCH_CHECK)() != 1u) {
        ((set_cursor_fn)(uintptr_t)ZF_FN_MENU_SET_CURSOR)(menu_ctx, item);
    }
    ((set_radio_fn)(uintptr_t)ZF_FN_MENU_SET_RADIO)(menu_ctx, item, 1u);
}

void el1_p43_grey(void *menu_ctx) {
    struct zfcp_state *st = get_state();
    if (!st || !st->enabled || !menu_ctx) return;
    typedef uint32_t (*restrict_fn)(uint32_t, void *);
    typedef void (*set_grey_fn)(void *, uint32_t, uint32_t);
    const uint32_t grey = ((restrict_fn)(uintptr_t)ZF_FN_MENU_RESTRICT)(0x19u, menu_ctx) & 1u;
    set_grey_fn set_grey = (set_grey_fn)(uintptr_t)ZF_FN_MENU_SET_GREY;
    set_grey(menu_ctx, ZFCP_ITEM_HX, grey);
    set_grey(menu_ctx, ZFCP_ITEM_MX, grey);
}

void el1_p43_commit(void *menu_ctx, uint32_t slot) {
    (void)menu_ctx;
    typedef uint32_t (*prop_set_fn)(uint32_t, uint32_t);
    ((prop_set_fn)(uintptr_t)ZF_FN_PROP_SET)(ZF_DS_STILL_AREA, slot);
    struct zfcp_state *st = get_state();
    if (st && st->magic == ZFCP_STATE_MAGIC) {
        st->last_area = slot;
        st->save_seq += 1u;
    }
}

void el1_lv_imenu_build(void) {
    struct zfcp_state *st = get_state();
    if (!st || st->magic != ZFCP_STATE_MAGIC) return;
    typedef uint32_t (*lim_get_fn)(uint32_t);
    lim_get_fn lim_get = (lim_get_fn)(uintptr_t)ZF_FN_LV_IMENU_LIM;
    const uint32_t lim_dx  = lim_get(0x06001426u);
    const uint32_t lim_11  = lim_get(0x06001428u);
    const uint32_t lim_169 = lim_get(0x06001429u);
    const uint32_t cur = *(const volatile uint8_t *)(uintptr_t)ZF_BSS_LV_IMENU_CUR_AREA;
    uint32_t grey = 6u;
    const uint32_t n = fill_ui_area_list(st->imenu_icons, st->imenu_texts, st->imenu_map,
                                         cur, lim_dx, lim_11, lim_169, &grey);
    st->imenu_count = n;
    uint32_t cur_idx = 0u;
    for (uint32_t i = 0u; i < n; ++i) {
        if (st->imenu_map[i][0] == cur) {
            cur_idx = st->imenu_map[i][1];
            break;
        }
    }
    volatile uint8_t *desc = (volatile uint8_t *)(uintptr_t)ZF_BSS_LV_IMENU_DESC;
    *(volatile uint32_t *)(void *)(desc + 0x00u) = n;
    *(volatile uint32_t *)(void *)(desc + 0x04u) = 1u;
    *(volatile uint32_t *)(void *)(desc + 0x08u) = cur_idx;
    *(volatile uint8_t  *)(void *)(desc + 0x0cu) = 1u;
    *(volatile uint64_t *)(void *)(desc + 0x18u) = (uint64_t)(uintptr_t)st->imenu_icons;
    *(volatile uint64_t *)(void *)(desc + 0x20u) = 0u;
}

void el1_imenu_area_build(uint32_t lim_dx, uint32_t lim_11, uint32_t lim_169) {
    struct zfcp_state *st = get_state();
    if (!st || st->magic != ZFCP_STATE_MAGIC) return;
    const uint32_t cur = *(const volatile uint8_t *)(uintptr_t)ZF_BSS_IMENU_CUR_AREA;
    uint32_t grey = 6u;
    const uint32_t n = fill_ui_area_list(st->imenu_icons, st->imenu_texts, st->imenu_map,
                                         cur, lim_dx, lim_11, lim_169, &grey);
    st->imenu_count = n;
    *(volatile uint32_t *)(uintptr_t)ZF_BSS_IMENU_GREY_IDX = grey;
    volatile uint8_t *desc = (volatile uint8_t *)(uintptr_t)ZF_BSS_IMENU_LIST_DESC;
    *(volatile uint32_t *)(void *)(desc + 0x00u) = n;
    *(volatile uint32_t *)(void *)(desc + 0x04u) = 1u;
    *(volatile uint32_t *)(void *)(desc + 0x08u) = 0u;
    *(volatile uint8_t  *)(void *)(desc + 0x0cu) = 1u;
    *(volatile uint64_t *)(void *)(desc + 0x18u) = (uint64_t)(uintptr_t)st->imenu_icons;
    *(volatile uint64_t *)(void *)(desc + 0x20u) = 0u;
}

void el1_fn_info_build(uint8_t *out_count) {
    struct zfcp_state *st = get_state();
    if (!st || st->magic != ZFCP_STATE_MAGIC || !out_count) return;
    typedef void (*load_lim_fn)(void);
    typedef uint32_t (*prop_get_fn)(uint32_t);
    ((load_lim_fn)(uintptr_t)ZF_FN_FN_LOAD_LIMITS)();
    const uint32_t cur     = ((prop_get_fn)(uintptr_t)ZF_FN_PROP_GET)(ZF_DS_STILL_AREA);
    const uint32_t lim_dx  = *(const volatile uint32_t *)(uintptr_t)ZF_BSS_FN_LIM_DX;
    const uint32_t lim_11  = *(const volatile uint32_t *)(uintptr_t)ZF_BSS_FN_LIM_11;
    const uint32_t lim_169 = *(const volatile uint32_t *)(uintptr_t)ZF_BSS_FN_LIM_169;
    uint32_t grey = 6u;
    const uint32_t n = fill_ui_area_list(st->fn_icons, st->fn_texts, st->fn_map,
                                         cur, lim_dx, lim_11, lim_169, &grey);
    *(volatile uint32_t *)(uintptr_t)ZF_BSS_FN_GREY_IDX = grey;
    *out_count = (uint8_t)n;
    *(volatile uint8_t *)(uintptr_t)ZF_BSS_FN_COUNT = (uint8_t)n;
}

uint32_t el1_qa_osd_idx(void) {
    typedef uint32_t (*prop_get_fn)(uint32_t);
    const uint32_t osd = ((prop_get_fn)(uintptr_t)ZF_FN_PROP_GET)(ZF_DS_LV_OSD_AREA);
    switch (osd) {
    case 0u: return 0u; /* FX */
    case 5u: return 1u; /* HX (slot 3 -> 0x2307 == 5) */
    case 1u: return 2u; /* DX */
    case 2u: return 3u; /* MX (slot 2 -> 0x2307 == 2) */
    case 3u: return 4u; /* 1:1 */
    case 4u: return 5u; /* 16:9 */
    default: return 0u;
    }
}
