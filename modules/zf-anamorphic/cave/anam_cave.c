/* anam_cave.c - Freestanding EL1 Anamorphic Desqueeze Cave for Nikon Zf C 3.01 (Slice 5: 0x412C8000..0x412CBFFF).
 *
 * Standalone EL1 cave for real-time Anamorphic Desqueeze + ZfVidHub composition:
 *   - Zero external module dependency; zero XIP/.rodata edits; zero FP/SIMD (-mgeneral-regs-only -mstrict-align).
 *   - Reads og_kind dynamically from ZfVidHub (0x4128C000) so 3:2 Open Gate (zf-nraw / zf-prores-raw)
 *     composes automatically: display_aspect = source_aspect * desqueeze_factor.
 *   - Registers dq_pb_fit_cb & dq_pb_prev_cb in ZfVidHub for guaranteed OG-before-DQ playback ordering.
 *   - STRICT MMU WRITE RULE: NEVER writes to 0x412Cxxxx VA (AP=RO); all EL1 state writes go through hdr->rw_pa!
 *
 * Also compiles on host with -DZF_ANAM_HOST for deterministic unit testing.
 */
#if defined(__GNUC__) && !defined(__clang__)
#pragma GCC optimize("Os")
#endif

#define ZF_FREESTANDING_CAVE 1
#include "../../common/zf_suite_abi.h"

#define ANAM_MAGIC          0x414e414du   /* 'ANAM' */

/* Verified stock Zf C 3.01 (stock Zf C 3.01) firmware addresses */
#define DQ_GLOBAL_WIN       UINT64_C(0x0a03cc0a00) /* global view window {u16 x0,y0,x1,y1} */
#define DQ_GUI_LV           UINT64_C(0x0a033765b8) /* GUI copy of LV object: +8..+0xF panel rect */
#define DQ_GUI_REFRESH      UINT64_C(0x4039ca48)   /* refreshes GUI LV copy, no args */
#define DQ_INSET            UINT64_C(0x447e3ebc)   /* lit-point inset s16[dev] (.rodata, read-only) */
#define DQ_PROP_MOVIE       ZF_FW_PROP_MOVIE       /* 0x0A03E5C3F8: prop 0x1F8C u32 (0 photo, 1 movie) */
#define DQ_LV_PTR           UINT64_C(0x0a03ccb180) /* pointer to live LV object (+0x168 flags, +0x1A8 canvas) */
#define DQ_NAV_TAB          UINT64_C(0x429e8998)   /* 16 navigator records x 32 B (+0 3:2, +0x18 16:9) */

#define DQ_FN_LV_WINDOW     UINT64_C(0x41147968)
#define DQ_FN_MEMCMP        UINT64_C(0x4123d440)
#define DQ_FN_CANVAS_SPEC   UINT64_C(0x4102a7c4)
#define DQ_FN_AF_RECT       UINT64_C(0x4038d5cc)
#define DQ_FN_TOUCH         UINT64_C(0x4044b72c)
#define DQ_FN_LIT           UINT64_C(0x403f5638)
#define DQ_FN_NAV_RECT      UINT64_C(0x40400208)
#define DQ_FN_MOV_PASP      UINT64_C(0x40ce69fc)
#define DQ_FN_H265_PARAM    UINT64_C(0x403006e8)

typedef struct AnamCaveHdr {
    uint32_t magic;           /* +0x00: ANAM_MAGIC once initialized by EL0 */
    uint32_t ratio;           /* +0x04: 0..7 (0=Off, 1=1.25x..7=2.00x) */
    uint32_t tag_files;       /* +0x08: 0..1 (pasp + H.265 VUI SAR) */
    uint32_t dq_state;        /* +0x0C: packed {y0n/2[8:0], y1n/2[17:9], hs/2[26:18], key[31:27]} */
    uint64_t rw_pa;           /* +0x10: linear RW DRAM PA of ZF_ANAM_CAVE_VA */
    uint64_t h265_chain_next; /* +0x18: 0 (stock) or previous BL target at 0x402FE308 */
    uint64_t reserved[4];     /* +0x20..+0x3F */
} AnamCaveHdr;

_Static_assert(sizeof(AnamCaveHdr) == 64u, "AnamCaveHdr must be 64 B");

#ifdef ZF_ANAM_HOST
/* Host test harness hooks */
extern AnamCaveHdr g_host_hdr;
extern uint32_t    g_host_og_kind;
extern uint32_t    g_host_movie;
extern uint8_t     host_r8(uint64_t a);
extern uint16_t    host_r16(uint64_t a);
extern uint32_t    host_r32(uint64_t a);
extern uint64_t    host_r64(uint64_t a);
extern void        host_w16(uint64_t a, uint16_t v);
extern void        host_w32(uint64_t a, uint32_t v);
extern void        host_w64(uint64_t a, uint64_t v);
extern uint64_t    host_call_lv_window(uint32_t out, uint32_t cls, uint32_t tbl, uint64_t w);
extern uint64_t    host_call_memcmp(uint64_t a, uint64_t b, uint64_t n);
extern uint64_t    host_call_canvas_spec(uint64_t lv, uint64_t sp);
extern uint64_t    host_call_af_rect(uint64_t out, uint64_t c, uint64_t z);
extern void        host_call_gui_refresh(void);
extern void        host_call_touch(uint64_t p);
extern uint64_t    host_call_lit(uint64_t bits, uint64_t rec, uint32_t n, uint64_t out);
extern uint64_t    host_call_nav_rect(uint64_t widget, uint64_t at);
extern uint64_t    host_call_mov_pasp(uint64_t dst, uint64_t tmpl, uint64_t len);
extern uint64_t    host_call_h265_param(uint64_t fn, uint64_t row, uint32_t w1, uint64_t x2, uint64_t p);

static inline const volatile AnamCaveHdr *anam_ro(void) { return &g_host_hdr; }
static inline volatile AnamCaveHdr *anam_rw(void)       { return &g_host_hdr; }
static inline uint32_t dq_og(void)                      { return g_host_og_kind != 0u; }
static inline uint32_t dq_movie(void)                   { return g_host_movie == 1u; }
static inline uint8_t  dq_r8(uint64_t a)                { return host_r8(a); }
static inline uint16_t dq_r16(uint64_t a)               { return host_r16(a); }
static inline uint32_t dq_r32(uint64_t a)               { return host_r32(a); }
static inline uint64_t dq_r64(uint64_t a)               { return host_r64(a); }
static inline void     dq_w16(uint64_t a, uint16_t v)   { host_w16(a, v); }
static inline void     dq_w32(uint64_t a, uint32_t v)   { host_w32(a, v); }
static inline void     dq_w64(uint64_t a, uint64_t v)   { host_w64(a, v); }
static inline void     dq_write_state(uint32_t st)      { g_host_hdr.dq_state = st; }
static inline uint32_t dq_read_state(void)              { return g_host_hdr.dq_state; }
#else
__attribute__((section(".hdr"), used))
const AnamCaveHdr anam_cave_hdr = { 0u, 0u, 0u, 0u, 0u, 0u, { 0u, 0u, 0u, 0u } };

static inline const volatile AnamCaveHdr *anam_ro(void) {
    return (const volatile AnamCaveHdr *)(uintptr_t)ZF_ANAM_CAVE_VA;
}

static inline volatile AnamCaveHdr *anam_rw(void) {
    const volatile AnamCaveHdr *ro = anam_ro();
    const uint64_t pa = ro->rw_pa;
    if (pa < ZF_DRAM_MIN || pa >= ZF_DRAM_MAX - ZF_ANAM_CAVE_BYTES) return (volatile AnamCaveHdr *)0;
    return (volatile AnamCaveHdr *)(uintptr_t)pa;
}

static inline uint32_t dq_og(void)    { return zf_vidhub_og_kind_el1() != 0u; }
static inline uint32_t dq_movie(void) { return *(const volatile uint32_t *)(uintptr_t)DQ_PROP_MOVIE == 1u; }
static inline uint8_t  dq_r8(uint64_t a)  { return *(const volatile uint8_t *)(uintptr_t)a; }
static inline uint16_t dq_r16(uint64_t a) { return *(const volatile uint16_t *)(uintptr_t)a; }
static inline uint32_t dq_r32(uint64_t a) { return *(const volatile uint32_t *)(uintptr_t)a; }
static inline uint64_t dq_r64(uint64_t a) { return *(const volatile uint64_t *)(uintptr_t)a; }
static inline void     dq_w16(uint64_t a, uint16_t v) { *(volatile uint16_t *)(uintptr_t)a = v; }
static inline void     dq_w32(uint64_t a, uint32_t v) { *(volatile uint32_t *)(uintptr_t)a = v; }
static inline void     dq_w64(uint64_t a, uint64_t v) { *(volatile uint64_t *)(uintptr_t)a = v; }

static inline void dq_write_state(uint32_t st) {
    volatile AnamCaveHdr *rw = anam_rw();
    if (rw) {
        rw->dq_state = st;
        __asm__ volatile("dmb ishst" ::: "memory");
    }
}

static inline uint32_t dq_read_state(void) {
    volatile AnamCaveHdr *rw = anam_rw();
    return rw ? rw->dq_state : 0u;
}
#endif

static const uint16_t dq_num[8] = { 100u, 125u, 130u, 133u, 150u, 160u, 180u, 200u };

static inline uint32_t dq_s(void) {
    const volatile AnamCaveHdr *ro = anam_ro();
    if (ro->magic != ANAM_MAGIC) return 0u;
    const uint32_t s = ro->ratio;
    return s < 8u ? s : 0u;
}

static inline uint32_t dq_tag(void) {
    const volatile AnamCaveHdr *ro = anam_ro();
    return (ro->magic == ANAM_MAGIC && ro->tag_files != 0u) ? 1u : 0u;
}

static inline uint32_t dq_key(void) {
    const uint32_t s = dq_s();
    return s ? (s | (dq_og() << 3u) | (dq_movie() << 4u)) : 0u;
}

#define DQ_KEY_OF(st) (((st) >> 27u) & 31u)

/* Nearest even of h*100/num, ties to even (matches z63 g7_window_rule & desqueeze.c). */
uint32_t dq_even(uint32_t h, uint32_t s) {
    if (s == 0u || s >= 8u) return h;
    const uint32_t d = 2u * (uint32_t)dq_num[s];
    const uint32_t sc = h * 100u;
    uint32_t q = sc / d;
    const uint32_t r = sc - q * d;
    if (2u * r > d || (2u * r == d && (q & 1u))) ++q;
    return 2u * q;
}

static int32_t dq_round(int32_t n, int32_t d) {
    const int32_t half = d / 2;
    return (n < 0 ? n - half : n + half) / d;
}

/* ============================================================================
 * 1. dq.lv_window (4 bl sites -> 0x41147968)
 * ============================================================================ */
uint64_t dq_lv_window_hook(uint32_t out, uint32_t cls, uint32_t tbl, uint64_t w) {
    const uint32_t cur_key = dq_key();
    const uint32_t old_st = dq_read_state();
#ifdef ZF_ANAM_HOST
    const uint64_t res = host_call_lv_window(out, cls, tbl, w);
#else
    typedef uint64_t (*fn4_t)(uint32_t, uint32_t, uint32_t, uint64_t);
    const uint64_t res = ((fn4_t)(uintptr_t)DQ_FN_LV_WINDOW)(out, cls, tbl, w);
#endif
    if (!w || (!cur_key && !DQ_KEY_OF(old_st))) return res;

    const uint32_t s = dq_s();
    const uint32_t og = dq_og();
    uint32_t y0 = dq_r16(w + 2u);
    uint32_t y1 = dq_r16(w + 6u);
    const uint32_t y0n = y0;
    const uint32_t y1n = y1;

    if ((uint32_t)res && s && dq_movie() && cls <= 1u && (cls == 1u || og) &&
        dq_r16(w + 4u) > dq_r16(w) && y1 > y0 && y1 <= 4320u) {
        const uint32_t h = y1 - y0;
        const uint32_t next = dq_even(h, s);
        if (next && next < h) {
            y0 += 2u * ((h - next) / 4u);
            dq_w16(w + 2u, (uint16_t)y0);
            dq_w16(w + 6u, (uint16_t)(y0 + next));
            y1 = y0 + next;
        }
    }

    if (w == DQ_GLOBAL_WIN && out <= 1u) {
        uint32_t st = cur_key << 27u;
        const uint32_t hs = y1 - y0;
        if (y1n <= 960u && !((y0n | y1n | hs) & 1u)) {
            st |= (y0n / 2u) | ((y1n / 2u) << 9u) | ((hs / 2u) << 18u);
        }
        dq_write_state(st);
    }
    return res;
}

/* ============================================================================
 * 2. dq.view_mask (1 bl site 0x40EF699C -> 0x4123D440 memcmp)
 * ============================================================================ */
uint64_t dq_view_mask_hook(uint64_t a, uint64_t b, uint64_t n) {
#ifdef ZF_ANAM_HOST
    const uint64_t res = host_call_memcmp(a, b, n);
#else
    typedef uint64_t (*fn3_t)(uint64_t, uint64_t, uint64_t);
    const uint64_t res = ((fn3_t)(uintptr_t)DQ_FN_MEMCMP)(a, b, n);
#endif
    if (DQ_KEY_OF(dq_read_state()) == dq_key()) return res;
    return (uint32_t)res ? res : 1u;
}

/* ============================================================================
 * 3. dq.canvas_spec (2 bl sites 0x41015F38, 0x40E5B2F4 -> 0x4102A7C4)
 * ============================================================================ */
uint64_t dq_canvas_spec_hook(uint64_t lv, uint64_t sp) {
#ifdef ZF_ANAM_HOST
    const uint64_t res = host_call_canvas_spec(lv, sp);
#else
    typedef uint64_t (*fn2_t)(uint64_t, uint64_t);
    const uint64_t res = ((fn2_t)(uintptr_t)DQ_FN_CANVAS_SPEC)(lv, sp);
#endif
    if (!dq_s() || !dq_movie() || !lv || !sp || !(dq_r8(lv + 0x168u) & 4u)) return res;
    const uint32_t x0 = dq_r16(lv + 0x1a8u);
    const uint32_t y0 = dq_r16(lv + 0x1aau);
    const uint32_t x1 = dq_r16(lv + 0x1acu);
    const uint32_t y1 = dq_r16(lv + 0x1aeu);
    if ((res & 1u) && x1 > x0 && y1 > y0 &&
        dq_r16(sp + 0x10u) == (uint16_t)(x1 - x0) &&
        (y1 - y0) < (uint32_t)dq_r16(sp + 0x12u)) {
        dq_w16(sp + 0x0eu, (uint16_t)(y1 - y0));
        dq_w16(sp + 0x12u, (uint16_t)(y1 - y0));
    }
    return res;
}

/* ============================================================================
 * Recorded Row Map Helpers (Panel LCD/EVF + HDMI 1920x1080 Canvas)
 * ============================================================================ */
typedef struct {
    uint32_t y0n, hn, y0s, hs;
} DqMap;

static int dq_map(DqMap *m) {
    const uint32_t st  = dq_read_state();
    const uint32_t y0n = (st & 0x1ffu) * 2u;
    const uint32_t y1n = ((st >> 9u) & 0x1ffu) * 2u;
    const uint32_t hs  = ((st >> 18u) & 0x1ffu) * 2u;
    if (y1n <= y0n || !hs || hs >= y1n - y0n) return 0;
    m->y0n = y0n;
    m->hn  = y1n - y0n;
    m->hs  = hs;
    m->y0s = y0n + 2u * ((m->hn - hs) / 4u);
    return (dq_r16(DQ_GUI_LV + 0x0au) == (uint16_t)m->y0s) &&
           (dq_r16(DQ_GUI_LV + 0x0eu) == (uint16_t)(m->y0s + hs));
}

static int dq_map_canvas(DqMap *m) {
    const uint32_t s = dq_s();
    const uint64_t lv = dq_r64(DQ_LV_PTR);
    if (!s || !lv || !dq_movie() || dq_og() || !(dq_r8(lv + 0x168u) & 4u)) return 0;
    m->y0n = 0u;
    m->hn  = 1080u;
    m->hs  = dq_even(1080u, s);
    if (!m->hs || m->hs >= m->hn) return 0;
    m->y0s = 2u * ((m->hn - m->hs) / 4u);
    return (dq_r16(lv + 0x1a8u + 2u) == (uint16_t)m->y0s) &&
           (dq_r16(lv + 0x1a8u + 6u) == (uint16_t)(m->y0s + m->hs));
}

/* ============================================================================
 * 4. dq.af_rect (3 panel sites + 1 per-device site 0x4038D814 -> 0x4038D5CC)
 * ============================================================================ */
uint64_t dq_af_rect_dev(uint64_t out, uint64_t c, uint64_t z, uint32_t dev) {
    DqMap m;
    if (dq_s() && c && z && dev <= 2u && (dev == 2u ? dq_map_canvas(&m) : dq_map(&m))) {
        uint16_t v[4];
        const int32_t y = (int32_t)m.y0s +
            dq_round(((int32_t)dq_r16(c + 2u) - (int32_t)m.y0n) * (int32_t)m.hs, (int32_t)m.hn);
        const uint32_t h = ((uint32_t)dq_r16(z + 2u) * m.hs + m.hn / 2u) / m.hn;
        v[0] = dq_r16(c);
        v[1] = (uint16_t)(y < 0 ? 0 : (y > 65535 ? 65535 : y));
        v[2] = dq_r16(z);
        v[3] = (uint16_t)(h < 2u ? 2u : h);
#ifdef ZF_ANAM_HOST
        return host_call_af_rect(out, (uint64_t)(uintptr_t)v, (uint64_t)(uintptr_t)(v + 2));
#else
        typedef uint64_t (*fn3_t)(uint64_t, uint64_t, uint64_t);
        return ((fn3_t)(uintptr_t)DQ_FN_AF_RECT)(out, (uint64_t)(uintptr_t)v, (uint64_t)(uintptr_t)(v + 2));
#endif
    }
#ifdef ZF_ANAM_HOST
    return host_call_af_rect(out, c, z);
#else
    typedef uint64_t (*fn3_t)(uint64_t, uint64_t, uint64_t);
    return ((fn3_t)(uintptr_t)DQ_FN_AF_RECT)(out, c, z);
#endif
}

uint64_t dq_af_rect_panel_hook(uint64_t out, uint64_t c, uint64_t z) {
    return dq_af_rect_dev(out, c, z, 0u);
}

#ifndef ZF_ANAM_HOST
/* Site 0x4038D814 (inside 0x4038D750): caller holds device index (0=LCD, 1=EVF, 2=HDMI) in callee-saved w19. */
__asm__(
    ".section .text, \"ax\", %progbits\n"
    ".balign 4\n"
    ".global dq_af_rect_dev_entry\n"
    ".type dq_af_rect_dev_entry, %function\n"
    "dq_af_rect_dev_entry:\n"
    "  mov w3, w19\n"
    "  b dq_af_rect_dev\n"
);
#endif

/* ============================================================================
 * 5. dq.touch (5 bl sites -> 0x4044B72C)
 * ============================================================================ */
void dq_touch_hook(uint64_t p) {
    DqMap m;
    if (dq_s() && p && dq_map(&m)) {
#ifdef ZF_ANAM_HOST
        host_call_gui_refresh();
#else
        typedef void (*fn0_t)(void);
        ((fn0_t)(uintptr_t)DQ_GUI_REFRESH)();
#endif
        if (dq_map(&m)) {
            uint16_t v[2];
            const int32_t y = (int32_t)m.y0n +
                dq_round(((int32_t)dq_r16(p + 2u) - (int32_t)m.y0s) * (int32_t)m.hn, (int32_t)m.hs);
            const int32_t lo = (int32_t)m.y0n;
            const int32_t hi = (int32_t)(m.y0n + m.hn - 1u);
            v[0] = dq_r16(p);
            v[1] = (uint16_t)(y < lo ? lo : (y > hi ? hi : y));
#ifdef ZF_ANAM_HOST
            host_call_touch((uint64_t)(uintptr_t)v);
#else
            typedef void (*fn1_t)(uint64_t);
            ((fn1_t)(uintptr_t)DQ_FN_TOUCH)((uint64_t)(uintptr_t)v);
#endif
            return;
        }
    }
#ifdef ZF_ANAM_HOST
    host_call_touch(p);
#else
    typedef void (*fn1_t)(uint64_t);
    ((fn1_t)(uintptr_t)DQ_FN_TOUCH)(p);
#endif
}

/* ============================================================================
 * 6. dq.lit (1 bl site 0x4038CBB4 -> 0x403F5638)
 * ============================================================================ */
uint64_t dq_lit_hook(uint64_t bits, uint64_t rec, uint32_t count, uint64_t out) {
#ifdef ZF_ANAM_HOST
    const uint64_t res = host_call_lit(bits, rec, count, out);
#else
    typedef uint64_t (*fn4_t)(uint64_t, uint64_t, uint32_t, uint64_t);
    const uint64_t res = ((fn4_t)(uintptr_t)DQ_FN_LIT)(bits, rec, count, out);
#endif
    if (!dq_s()) return res;
    DqMap m;
    uint32_t n = count;
    if (n > 0x12bu) n = 0x12bu;
    const uint32_t o = rec ? dq_r32(rec) : 9u;
    const uint32_t grid = (o == 1u) ? 1280u : 1024u;
    if ((res & 1u) && out && n && o <= 2u &&
        (uint32_t)(dq_r16(DQ_GUI_LV + 0x0cu) - dq_r16(DQ_GUI_LV + 8u)) == grid &&
        dq_map(&m)) {
        const int32_t hd = (int32_t)(dq_og() ? ((2u * grid + 1u) / 3u) : (grid * 9u / 16u));
        const int32_t h  = (int32_t)m.hs;
        const int32_t gap = h > hd ? (h - hd) : (hd - h);
        int32_t inset = (int16_t)dq_r16(DQ_INSET + 2u * o);
        if (gap > hd / 64) {
            inset = (inset + (inset < 0)) / 2;
            for (uint32_t k = 0u; k < n; ++k) {
                const uint64_t a = out + 8u * k;
                const int32_t y0 = (int16_t)dq_r16(a + 2u);
                const int32_t y1 = (int16_t)dq_r16(a + 6u);
                dq_w16(a + 2u, (uint16_t)(dq_round((y0 - inset) * h, hd) + inset));
                dq_w16(a + 6u, (uint16_t)(dq_round((y1 + inset) * h, hd) - inset));
            }
        }
    }
    return res;
}

/* ============================================================================
 * 7. dq.nav_rect (1 bl site 0x4041F060 -> 0x40400208)
 * ============================================================================ */
uint64_t dq_nav_rect_hook(uint64_t widget, uint64_t at) {
    if (dq_s() && at && !(at & 7u)) {
        DqMap m;
        const uint32_t og = dq_og();
        uint64_t rect = dq_r64(at);
        if (og) {
            uint64_t found = 0u;
            uint32_t n = 0u, bad = 0u;
            for (uint32_t k = 0u; k < 16u; ++k) {
                const uint64_t rec = DQ_NAV_TAB + 32u * k;
                if (dq_r64(rec + 0x18u) != rect) continue;
                const uint64_t v = dq_r64(rec);
                if (n && v != found) bad = 1u;
                found = v;
                ++n;
            }
            if (n && !bad) rect = found;
        }
        if (dq_map(&m)) {
            const uint32_t y0 = (uint32_t)(rect >> 16u) & 0xffffu;
            const uint32_t y1 = (uint32_t)(rect >> 48u);
            const uint32_t h  = (y1 > y0) ? (((y1 - y0) * m.hs + m.hn / 2u) / m.hn) : 0u;
            if (h && !(og && h > y1)) {
                rect = (rect & ~(UINT64_C(0xffff) << 16u)) | ((uint64_t)((y1 - h) & 0xffffu) << 16u);
            }
        }
        dq_w64(at, rect);
    }
#ifdef ZF_ANAM_HOST
    return host_call_nav_rect(widget, at);
#else
    typedef uint64_t (*fn2_t)(uint64_t, uint64_t);
    return ((fn2_t)(uintptr_t)DQ_FN_NAV_RECT)(widget, at);
#endif
}

/* ============================================================================
 * 8. ZfVidHub Playback Fit Callback (hub->hdr.dq_pb_fit_fn, runs AFTER OG/stock)
 *    Signature from zf_vidhub_el1.S: (orig_W, orig_H, orig_mode, orig_win, orig_res, fit_ret) -> fit_ret
 * ============================================================================ */
uint64_t dq_pb_fit_cb(uint32_t w, uint32_t h_media, uint32_t mode, uint64_t win, uint64_t res, uint64_t fit_ret) {
    (void)w;
    (void)mode;
    const uint32_t s = dq_s();
    if (s && h_media && win && res && dq_r8(res)) {
        const int32_t width = (int32_t)(int16_t)dq_r16(win + 0x0au) - (int32_t)(int16_t)dq_r16(win + 6u);
        const uint32_t n = dq_num[s];
        const uint32_t h = dq_r16(res + 4u);
        const uint32_t next = 8u * ((h * 100u + 4u * n) / (8u * n));
        if (width <= 1280 && next && next < h) {
            const int32_t y0 = (int32_t)(int16_t)dq_r16(res + 8u) + 2 * (int32_t)((h - next) / 4u);
            dq_w16(res + 4u, (uint16_t)next);
            dq_w16(res + 8u, (uint16_t)y0);
            dq_w16(res + 0x0cu, (uint16_t)(y0 + (int32_t)next));
        }
    }
    return fit_ret;
}

/* ============================================================================
 * 9. ZfVidHub Playback Preview Callback (hub->hdr.dq_pb_prev_fn, runs AFTER OG, BEFORE stock)
 *    Signature from zf_vidhub_el1.S: (req, src, flags) -> void
 * ============================================================================ */
void dq_pb_prev_cb(uint64_t q, uint64_t p, uint32_t flags) {
    (void)flags;
    const uint32_t s = dq_s();
    if (s && q && p &&
        dq_r32(q + 0x34u) == 2u && dq_r32(q + 0x50u) == 0u &&
        !dq_r32(p + 0x58u) && !dq_r32(p + 0x60u) &&
        dq_r32(p + 0x64u) == 0x04380780u && dq_r32(p + 0x68u) == 0x04380780u &&
        dq_r16(q + 0x3cu) <= 1280u) {
        const uint32_t h = dq_r16(q + 0x42u);
        const uint32_t next = dq_even(h, s);
        if (next && next < h) {
            dq_w16(q + 0x42u, (uint16_t)next);
            dq_w16(q + 0x32u, (uint16_t)(dq_r16(q + 0x32u) + 2u * ((h - next) / 4u)));
        }
    }
}

/* ============================================================================
 * 10. mov.pasp (2 bl sites 0x40CF0F3C, 0x40CF10A0 -> 0x40CE69FC)
 * ============================================================================ */
uint64_t mov_pasp_hook(uint64_t dst, uint64_t tmpl, uint64_t len) {
    const uint32_t s = dq_s();
    if (s && dq_tag() && dst) {
        uint8_t b[16];
        for (uint32_t i = 0u; i < 16u; ++i) b[i] = 0u;
        b[3]  = 16u;
        b[4]  = 'p'; b[5] = 'a'; b[6] = 's'; b[7] = 'p';
        b[10] = (uint8_t)(dq_num[s] >> 8u);
        b[11] = (uint8_t)(dq_num[s] & 0xffu);
        b[15] = 100u;
#ifdef ZF_ANAM_HOST
        return host_call_mov_pasp(dst, (uint64_t)(uintptr_t)b, len);
#else
        typedef uint64_t (*fn3_t)(uint64_t, uint64_t, uint64_t);
        return ((fn3_t)(uintptr_t)DQ_FN_MOV_PASP)(dst, (uint64_t)(uintptr_t)b, len);
#endif
    }
#ifdef ZF_ANAM_HOST
    return host_call_mov_pasp(dst, tmpl, len);
#else
    typedef uint64_t (*fn3_t)(uint64_t, uint64_t, uint64_t);
    return ((fn3_t)(uintptr_t)DQ_FN_MOV_PASP)(dst, tmpl, len);
#endif
}

/* ============================================================================
 * 11. h265.enc_param (1 bl site 0x402FE308 -> 0x403006E8, BL-chain safe with peer H.265 hooks)
 * ============================================================================ */
uint64_t h265_enc_param_hook(uint64_t row, uint32_t w1, uint64_t x2, uint64_t param220) {
    const uint64_t next = anam_ro()->h265_chain_next;
    const uint64_t fn = next ? next : DQ_FN_H265_PARAM;
#ifdef ZF_ANAM_HOST
    const uint64_t res = host_call_h265_param(fn, row, w1, x2, param220);
#else
    typedef uint64_t (*fn4_t)(uint64_t, uint32_t, uint64_t, uint64_t);
    const uint64_t res = ((fn4_t)(uintptr_t)fn)(row, w1, x2, param220);
#endif
    const uint32_t s = dq_s();
    if (s && dq_tag() && row && param220 && dq_r32(row) == 1u) {
        const uint64_t v = param220 + 0x180u;
        dq_w32(v + 0x10u, 1u);               /* aspect_ratio_info_present_flag = 1 */
        dq_w32(v + 0x30u, 255u);             /* EXTENDED_SAR */
        dq_w32(v + 0x34u, (uint32_t)dq_num[s]);
        dq_w32(v + 0x38u, 100u);
    }
    return res;
}
