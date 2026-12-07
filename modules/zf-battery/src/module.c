/* Native EXPEED-7 Live View & EVF battery number module for Nikon Zf C 3.01 (zf-battery.wlm).
 *
 * Built against WonderLantern/Fenestra v0.1.0-2-g67ca45f, target zf-c301.
 * Drives a native FxGuiText object inside EXPEED 7's APPLV shooting HUD across
 * Rear LCD, Electronic Viewfinder (EVF), and External HDMI:
 *
 *   - Reads BatteryCheckService percentage @ 0x0A03C96F44 (accepts two equal
 *     reads in 0..100 every 1000 ms).
 *   - Detects active hardware display via *(uint8_t *)0x0A033768A8 (read by
 *     0x4039F1F0: 0=LCD -> pass 0 @ 0x0A0341D808; !=0=EVF -> pass 2 @ 0x0A0341DA38)
 *     and [applv_page + 24], avoiding reliance on *0x0A0341D3D9 (reset to 0 at
 *     0x4044CA94 / 0x4042D2C4) or sub0->parent (reset to 0x0A0341D808 at 0x4042D2C8).
 *   - Anchors to the active shooting battery widget (0x15..0x1A @ 0x0A028369A0),
 *     reading sub0+0x14 (1280x960 / 960x1280 / 1280x900 EVF bounds) when EVF is
 *     active and sub0+0x04 (720x480 / 480x720 LCD/HDMI bounds) otherwise, trimmed
 *     to the 59x32 visible battery icon footprint (or unioned with USB-PD sub4).
 *     Excludes AC-adapter glyph 0x0974.
 *   - Displays bare digits ("100", "85", "9" — no '%' sign) snuggled tight next
 *     to the visible battery icon using Nikon's Remaining-Photos ("[ 999 ]" wid
 *     0x13.5, style 0x0C) tabular numeral typeface (family 21 @ 80%, out_px=2:
 *     0x4AD 28 px, 0x4A4 36 px, 0x4B6 22 px, 0x4BC 18 px) with h_align=1, v_align=2,
 *     y_nudge centerline alignment, stock palette (0x3A white on LCD/HDMI, 0x1B OLED
 *     white on EVF, 0x35 red <= 20%), and zero-grey-box 0x403FB9A4 initialization
 *     (bg_mode=0x1000, bg_color=0xFB), rendered into Plane 2 via 0x40400384 and
 *     flushed unconditionally on Plane 2 via 0x403F9D98(0x403F9D34, 2, mask).
 *
 * Remembered selection (zf_sel.h): /FENESTRA/zfbtNNNN.sel, newest wins, text `zf-battery on=N`.
 *   - Scanned first (ST_SEL_LOAD, before any binding, allocation or firmware access) and applied to `enabled` before the
 *     first menu publish and the first poll cycle, i.e. through the existing enable path.  The module keeps no RAM session
 *     value across a restart (`enabled` is module .data, re-initialised on every load; the port hook is restored on STOP),
 *     so the newest file always applies.  No file -> default unchanged (on).
 *   - Every user change of "Battery number" saves a new file; "Live status" then ends in "(saved)" / "(save err)".
 */
#include "fenestra_tasks_sdk.h"
#include "fenestra_translation.h"
#include "fenestra_machine.h"
#include "zf_battery_pins.h"
#include "zf_sel.h"

/* Timing & buffer constants */
#define POLL_PERIOD_MS         150u
#define SAMPLE_PERIOD_MS       1000u
#define BATTERY_UNKNOWN        UINT32_MAX
#define EL1_SCRATCH_BYTES      256u
#define SCRATCH_FAST_BYTES     40u
#define SCRATCH_INIT_SPEC_OFF  64u
#define SCRATCH_FULL_BYTES     (SCRATCH_INIT_SPEC_OFF + ZF_INIT_SPEC_BYTES) /* 224 B */
#define SCRATCH_MAILBOX_OFF    224u /* u64 owned_obj for synchronous pre-render hook (0 = disarmed) */
#define SCRATCH_ANCHOR_OFF     232u /* u64 anchor_obj (battery bars) whose dirty byte gates re-dirty */
#define MAILBOX_UNKNOWN        UINT64_MAX
#define CONN_HYSTERESIS_MS     2000u
#define ZF_PAR_PA_MASK         UINT64_C(0x0000fffffffff000)
#define MEASURE_CACHE_SLOTS    8u
#define MAX_NEIGHBOR_RECTS     12u
#define RESTORE_PORT_MAX_TRIES 3u
#define STUB_FIRST_INSN        UINT32_C(0x58000349)

_Static_assert(SCRATCH_FULL_BYTES <= SCRATCH_MAILBOX_OFF &&
               SCRATCH_MAILBOX_OFF + 16u <= EL1_SCRATCH_BYTES,
               "EL1 scratch mailbox/anchor overlaps init spec or exceeds buffer");

/* Per-surface registration & present bitmask for owned_obj */
#define SURF_MASK_LCD          1u
#define SURF_MASK_HDMI         2u
#define SURF_MASK_EVF          4u
#define SURF_SLOT_COUNT        3u

/* Fenestra menu control IDs */
enum {
    UI_PAGE_ID   = 1u,
    UI_ENABLE_ID = 2u,
    UI_STATUS_ID = 3u
};

/* Declared native GUI function indices */
enum {
    FN_POOL_SLOT = 0u,
    FN_INIT_TEXT_OBJ,
    FN_SURFACE_INSERT,
    FN_SET_BOUNDS,
    FN_LOAD_ASCII_SLOT,
    FN_BIND_LABEL_SLOT,
    FN_MEASURE_TEXT,
    FN_SET_FG_COLOR,
    FN_SET_PARENT,
    FN_SET_VISIBLE,
    FN_SET_DIRTY,
    FN_APPLV_REDRAW,
    FN_SURFACE_RENDER,
    FN_COMMIT_SUBMIT,
    FN_COUNT
};

/* Queued UI task micro-ops executed sequentially on "original.ui" */
enum {
    UOP_ALLOC_SLOT = 0u,
    UOP_INIT_TEXT_OBJ,
    UOP_SURFACE_INSERT,
    UOP_SET_BOUNDS,
    UOP_LOAD_ASCII_SLOT,
    UOP_BIND_LABEL_SLOT,
    UOP_MEASURE_TEXT,
    UOP_SET_FG_COLOR,
    UOP_SET_PARENT,
    UOP_SET_VISIBLE,
    UOP_OBJ_DIRTY,
    UOP_SURF_DIRTY,
    UOP_APPLV_REDRAW,
    UOP_SURF_RENDER,
    UOP_COMMIT_SUBMIT
};

typedef struct {
    uint32_t kind;
    uint32_t fn_index;
    uint64_t args[4];
} UiMicroOp;

#define MAX_UI_OPS 24u

/* State machine stages */
enum {
    ST_SEL_LOAD = 0u,   /* newest .SEL scan + read (first stage) */
    ST_DECL_RAM,
    ST_OPEN_RAM,
    ST_DECL_FN,
    ST_OPEN_FN,
    ST_OPEN_MEM,
    ST_ALLOC_EL1,
    ST_OPEN_TASKS,
    ST_OPEN_TRANS,
    ST_OPEN_MACH,
    ST_PROBE_CAVE_READ,
    ST_PROBE_CAVE_WRITE,
    ST_READ_PORT_ORIG,
    ST_UNHOOK_PORT_RELOAD,
    ST_READ_CAVE_ORIG,
    ST_DECL_CAVE,
    ST_OPEN_CAVE,
    ST_UPLOAD_CAVE,
    ST_CLEAN_CAVE,
    ST_SYNC_CAVE,
    ST_INSTALL_PORT_HOOK,
    ST_UI_QUERY,
    ST_UI_PAGE,
    ST_UI_ENABLE,
    ST_UI_STATUS,
    ST_IDLE,
    ST_POLL_EVENTS,
    ST_SAMPLE_1,
    ST_SAMPLE_2,
    ST_READ_VIEW_PTR,
    ST_READ_VIEW_HDR,
    ST_READ_LAYOUT_MODE,
    ST_READ_APPLV_STATE,
    ST_READ_PAGE_STACK_PTR,
    ST_READ_PAGE_STACK_VEC,
    ST_READ_TOP_PAGE_PTR,
    ST_READ_TOP_PAGE,
    ST_READ_APPLV_PTR,
    ST_READ_APPLV_PAGE,
    ST_READ_POOL,
    ST_READ_POOL_SLOT,
    ST_READ_OWNED_OBJ,
    ST_READ_LABEL_SLOT,
    ST_READ_LABEL_BUF,
    ST_READ_OSD_SHADOW_A,
    ST_READ_OSD_SHADOW_B,
    ST_READ_EVF_BYTE,
    ST_READ_OUTPUT_BYTE,
    ST_SCAN_NEIGHBORS,
    ST_SCAN_WIDGET,
    ST_READ_BARS_OBJ,
    ST_READ_PD_OBJ,
    ST_READ_CONT_OBJ,
    ST_WRITE_SCRATCH,
    ST_POST_UI_OP,
    ST_FETCH_UI_OP,
    ST_READ_MEASURED,
    ST_WRITE_ANCHOR,
    ST_WRITE_MAILBOX,
    ST_RESTORE_PORT_HOOK,
    ST_UPDATE_STATUS,
    ST_SEL_SAVE,        /* save a new .SEL after a user change, then refresh the status row */
    ST_STOPPED,
    ST_DISABLED
};

typedef struct {
    char name[28];
    uint64_t address;
    uint8_t preimage[16];
} FnDeclSpec;

static const FnDeclSpec FN_SPECS[FN_COUNT] = {
    [FN_POOL_SLOT]       = { "zf.bat.pool_slot",       ZF_FN_POOL_SLOT_ADDR,       ZF_PREIMAGE_POOL_SLOT },
    [FN_INIT_TEXT_OBJ]   = { "zf.bat.init_text_obj",   ZF_FN_INIT_TEXT_OBJ_ADDR,   ZF_PREIMAGE_INIT_TEXT_OBJ },
    [FN_SURFACE_INSERT]  = { "zf.bat.surface_insert",  ZF_FN_SURFACE_INSERT_ADDR,  ZF_PREIMAGE_SURFACE_INSERT },
    [FN_SET_BOUNDS]      = { "zf.bat.set_bounds",      ZF_FN_SET_BOUNDS_ADDR,      ZF_PREIMAGE_SET_BOUNDS },
    [FN_LOAD_ASCII_SLOT] = { "zf.bat.load_ascii_slot", ZF_FN_LOAD_ASCII_SLOT_ADDR, ZF_PREIMAGE_LOAD_ASCII_SLOT },
    [FN_BIND_LABEL_SLOT] = { "zf.bat.bind_label_slot", ZF_FN_BIND_LABEL_SLOT_ADDR, ZF_PREIMAGE_BIND_LABEL_SLOT },
    [FN_MEASURE_TEXT]    = { "zf.bat.measure_text",    ZF_FN_MEASURE_TEXT_ADDR,    ZF_PREIMAGE_MEASURE_TEXT },
    [FN_SET_FG_COLOR]    = { "zf.bat.set_fg_color",    ZF_FN_SET_FG_COLOR_ADDR,    ZF_PREIMAGE_SET_FG_COLOR },
    [FN_SET_PARENT]      = { "zf.bat.set_parent",      ZF_FN_SET_PARENT_ADDR,      ZF_PREIMAGE_SET_PARENT },
    [FN_SET_VISIBLE]     = { "zf.bat.set_visible",     ZF_FN_SET_VISIBLE_ADDR,     ZF_PREIMAGE_SET_VISIBLE },
    [FN_SET_DIRTY]       = { "zf.bat.set_dirty",       ZF_FN_SET_DIRTY_ADDR,       ZF_PREIMAGE_SET_DIRTY },
    [FN_APPLV_REDRAW]    = { "zf.bat.applv_redraw",    ZF_FN_APPLV_REDRAW_ADDR,    ZF_PREIMAGE_APPLV_REDRAW },
    [FN_SURFACE_RENDER]  = { "zf.bat.surface_render",  ZF_FN_SURFACE_RENDER_ADDR,  ZF_PREIMAGE_SURFACE_RENDER },
    [FN_COMMIT_SUBMIT]   = { "zf.bat.commit_submit",   ZF_FN_COMMIT_SUBMIT_ADDR,   ZF_PREIMAGE_COMMIT_SUBMIT },
};

typedef struct {
    uint64_t addr;
    uint32_t sub_count;
} NeighborGroupSpec;

static const NeighborGroupSpec NEIGHBOR_GROUPS[ZF_NEIGHBOR_GROUP_COUNT] = {
    { ZF_NEIGHBOR_WID14_ADDR, ZF_NEIGHBOR_WID14_SUBS },
    { ZF_NEIGHBOR_WID2B_ADDR, ZF_NEIGHBOR_WID2B_SUBS },
    { ZF_NEIGHBOR_WID30_ADDR, ZF_NEIGHBOR_WID30_SUBS },
    { ZF_NEIGHBOR_WID33_ADDR, ZF_NEIGHBOR_WID33_SUBS },
    { ZF_NEIGHBOR_WID44_ADDR, ZF_NEIGHBOR_WID44_SUBS }
};

typedef struct {
    uint32_t font;
    char     text[8];
    uint16_t width;
} MeasureCacheEntry;

typedef struct {
    uint32_t painted;
    uint16_t rect[4];
    uint32_t font;
    char     text[8];
    uint32_t text_len;
    uint32_t palette;
    uint64_t osd_sig;
} CanvasPaintedState;

static FxSdkClient client;
static uint32_t stage;
static uint32_t startup_done;
static uint32_t stopping;
static uint32_t stop_hide_attempted;
static uint32_t enabled = 1u;
static uint32_t ui_available;
static uint32_t ui_capabilities;

/* Handles */
static uint64_t ram_handle;
static uint64_t mem_handle;
static uint64_t tasks_handle;
static uint64_t trans_handle;
static uint64_t mach_handle;
static uint64_t cave_handle;
static uint64_t pa_cave;
static uint32_t port_hook_installed;
static uint32_t restore_port_tries;
static uint32_t restore_next_stage;
static uint64_t mailbox_armed_val;
static uint64_t mailbox_target_val;
static uint64_t anchor_armed_val;
static uint64_t anchor_target_val;
static uint32_t mailbox_next_stage;
static uint64_t fn_handles[FN_COUNT];
static uint64_t el1_buf_handle;
static uint64_t el1_buf_addr;
static uint32_t fn_cursor;

/* Sampled battery state */
static uint64_t next_sample_ms;
static uint64_t next_poll_ms;
static uint32_t sample_first;
static uint32_t battery_pct = BATTERY_UNKNOWN;

/* Live shooting HUD inspection temporaries */
static uint32_t lv_clean_stack;       /* 1 when view==3/1, layout in {0,9,10}, top_page==clean 0x61D */
static uint32_t lv_verified;          /* 1 when lv_clean_stack && APPLV page/pool valid              */
static uint32_t slot_verified;        /* 1 when cur_pool_ptr==owned_pool && slot_1199==owned_obj     */
static uint32_t hide_check_only;      /* 1 when checking pool ownership solely to retire/hide        */
static uint64_t cur_view_ptr;
static uint32_t cur_layout_mode;
static uint32_t cur_applv_state;
static uint64_t cur_page_vec_ptr;
static uint64_t cur_page_items_ptr;
static uint32_t cur_page_count;
static uint64_t cur_top_page_ptr;
static uint64_t cur_applv_page;
static uint64_t cur_default_surface;
static uint64_t cur_pool_ptr;
static uint64_t cur_pool_ptrs;
static uint64_t cur_slot_1199;
static uint8_t  cur_owned_vis;
static uint8_t  cur_owned_corrupt;
static uint64_t cur_owned_parent;
static uint32_t cur_label_len;
static uint32_t cur_label_font;
static uint64_t cur_label_buf;
static uint32_t cur_label_empty;
static uint8_t  cur_movie_mode;       /* 1 when [0x0A0341C9B0/D068 + 0x20] == 1 (Video mode) */
static uint8_t  cur_live_prop230b;    /* C9B0[+0x00]: live prop 0x230B low byte */
static uint8_t  cur_live_exp_mode;    /* C9B0[+0x02]: live exposure mode P=0,S=1,A=2,M=3,AUTO=4 */
static uint8_t  cur_live_movie_byte;  /* C9B0[+0x20]: raw live Photo(0)/Movie(1) byte */
static uint8_t  cur_exp_mode;         /* Authoritative exposure mode for current poll */
static uint32_t pending_wipe_recovery;/* 1 when a D068 == ~C9B0 stock wipe was observed in flight */
static uint32_t inv_defer_count;      /* Consecutive inversion deferrals (capped at 20) */
static uint64_t osd_sig_running;
static uint64_t cur_osd_sig;
static uint8_t  cur_evf_byte;
static uint8_t  cur_output_byte;
static uint32_t cur_eff_out;          /* 0=LCD (0x0A0341D808), 1=HDMI (0x0A0341D920), 2=EVF (0x0A0341DA38) */
static uint64_t cur_resolved_surface;
static uint32_t neighbor_cursor;
static uint32_t cur_neighbor_count;
static uint16_t cur_neighbor_rects[MAX_NEIGHBOR_RECTS][4];
static uint64_t conn_obs_until_ms;
static uint32_t conn_obs_eff_out;
static uint8_t  conn_obs_movie_mode;
static uint8_t  conn_obs_is_portrait;
static uint16_t conn_obs_rect[4];
static uint32_t widget_cursor;
static uint64_t cand_bars_ptr;
static uint64_t cand_pd_ptr;
static uint64_t cand_cont_ptr;
static uint32_t cand_bars_blinking;
static uint32_t cand_pd_active;
static uint32_t cand_pd_rect_valid;
static uint16_t cand_bars_sub_rect[4];
static uint16_t cand_cont_lcd_rect[4];
static uint16_t cand_cont_evf_rect[4];
static uint16_t cand_bars_rect[4];
static uint16_t cand_pd_rect[4];

/* Active detected battery icon geometry */
static uint32_t icon_found;
static uint32_t icon_pd_active;
static uint32_t active_widget_id;
static uint64_t active_surface;
static uint64_t active_bars_ptr;
static uint16_t icon_rect[4];
static uint16_t icon_bars_only_x[2];
static uint32_t icon_from_container; /* 1 when sub2 rect was empty and we used 88x32 sub0 */

/* Owned HUD object & applied state */
static uint64_t owned_pool;
static uint64_t owned_obj;
static uint32_t owned_surf_mask;
static uint64_t owned_label_buf;
static uint32_t owned_font;
static char     owned_text[8];
static uint32_t owned_text_len;
static uint32_t hud_visible;
static uint64_t applied_surface;
static uint16_t applied_rect[4];
static uint32_t applied_palette;
static uint64_t applied_osd_sig;
static CanvasPaintedState canvas_painted[SURF_SLOT_COUNT];

/* Stroked pixel-width cache populated via native FN_MEASURE_TEXT (0x40329284) */
static MeasureCacheEntry measure_cache[MEASURE_CACHE_SLOTS];
static uint32_t          measure_cache_cursor;

/* Pending target state for current UI sequence (1=show/update, 2=hide/retire, 3=measure) */
static uint32_t pending_apply;
static uint16_t target_rect[4];
static uint16_t measure_rect[4];
static uint32_t target_bx0;
static uint32_t target_bx1;
static uint32_t target_bw;
static uint32_t target_bat_x0;
static uint32_t target_bat_x1;
static uint32_t target_place_above;
static uint32_t target_ty0;
static uint32_t target_ty1;
static uint32_t target_surf_w;
static uint32_t target_font_h;
static uint32_t target_gap;
static uint32_t target_palette;
static uint32_t target_font;
static uint64_t target_surface;
static char     target_text[8];
static uint32_t target_text_len;

static UiMicroOp ui_ops[MAX_UI_OPS];
static uint32_t  ui_op_count;
static uint32_t  ui_op_index;
static uint64_t  ui_ticket;

/* Cached menu status string & last active Live View telemetry */
static char     last_status_value[48];

static ZfSel    sel;
static uint32_t sel_have;         /* 1 if the newest .SEL held a valid selection */
static uint32_t sel_save_pending;
static uint32_t last_live_widget_id;
static uint16_t last_live_x;
static uint16_t last_live_y;
static uint16_t last_live_w;

static uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)((uint32_t)p[0] | ((uint32_t)p[1] << 8));
}

static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint64_t rd_u64(const uint8_t *p) {
    return (uint64_t)rd_u32(p) | ((uint64_t)rd_u32(p + 4u) << 32);
}

static void wr_u16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)((v >> 8) & 0xffu);
}

static void wr_u32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)((v >> 8) & 0xffu);
    p[2] = (uint8_t)((v >> 16) & 0xffu);
    p[3] = (uint8_t)((v >> 24) & 0xffu);
}

static void wr_u64(uint8_t *p, uint64_t v) {
    wr_u32(p + 0u, (uint32_t)(v & 0xffffffffu));
    wr_u32(p + 4u, (uint32_t)(v >> 32));
}

static uint32_t surface_mask_bit(uint64_t surf) {
    if (surf == ZF_APPLV_EVF_SURFACE_ADDR) return SURF_MASK_EVF;
    if (surf == ZF_APPLV_HDMI_SURFACE_ADDR) return SURF_MASK_HDMI;
    return SURF_MASK_LCD;
}

static uint32_t surface_slot_index(uint64_t surf) {
    if (surf == ZF_APPLV_EVF_SURFACE_ADDR) return 2u;
    if (surf == ZF_APPLV_HDMI_SURFACE_ADDR) return 1u;
    return 0u;
}

static void clear_canvas_painted_all(void) {
    for (uint32_t i = 0u; i < SURF_SLOT_COUNT; ++i) {
        canvas_painted[i].painted = 0u;
    }
}

#define FNV1A_64_OFFSET UINT64_C(0xcbf29ce484222325)
#define FNV1A_64_PRIME  UINT64_C(0x00000100000001b3)

static uint64_t fnv1a_u8(uint64_t h, uint8_t b) {
    return (h ^ (uint64_t)b) * FNV1A_64_PRIME;
}

static uint64_t fnv1a_bytes(uint64_t h, const uint8_t *p, uint32_t n) {
    for (uint32_t i = 0u; i < n; ++i) {
        h = (h ^ (uint64_t)p[i]) * FNV1A_64_PRIME;
    }
    return h;
}

static uint64_t fnv1a_u32(uint64_t h, uint32_t v) {
    h = fnv1a_u8(h, (uint8_t)(v & 0xffu));
    h = fnv1a_u8(h, (uint8_t)((v >> 8) & 0xffu));
    h = fnv1a_u8(h, (uint8_t)((v >> 16) & 0xffu));
    return fnv1a_u8(h, (uint8_t)((v >> 24) & 0xffu));
}

static void reset_owned_state(void) {
    /* Note: Dynamic HUD label slot 280 (0x0A0340BCE8) is persistent global BSS and is
     * NOT cleared when APPLV rebuilds FxGuiPool (0x4041EAF4); preserve owned_label_buf /
     * owned_font / owned_text / owned_text_len so we still recognize our own text across
     * pool rebuilds (while cur_label_empty handles external clears).
     */
    owned_obj = 0u;
    owned_pool = 0u;
    owned_surf_mask = 0u;
    hud_visible = 0u;
    cur_owned_vis = 0u;
    cur_owned_parent = 0u;
    applied_surface = 0u;
    applied_osd_sig = 0u;
    anchor_armed_val = MAILBOX_UNKNOWN;
    clear_canvas_painted_all();
}

static int ram_aligned_ok(uint64_t addr, uint32_t bytes, uint64_t align_mask) {
    if ((addr & align_mask) != 0u) return 0;
    if (addr < ZF_RAM_VALID_MIN || bytes > 0x01000000u) return 0;
    return addr <= ZF_RAM_VALID_MAX - (uint64_t)bytes;
}

static FxResult read_ram(const FxServiceModule *api, uint64_t addr, uint32_t bytes) {
    if (addr < ZF_RAM_APERTURE_BASE || bytes > FX_SERVICE_BYTES) return FX_BOUNDS;
    uint64_t off = addr - ZF_RAM_APERTURE_BASE;
    if (off > ZF_RAM_APERTURE_BYTES || bytes > ZF_RAM_APERTURE_BYTES - (uint32_t)off) return FX_BOUNDS;
    return fx_sdk_platform(&client, api, FX_BIND_COPY, ram_handle, off, bytes, 0, 0u);
}

static void copy_str(char *dst, uint32_t cap, const char *src) {
    if (!cap) return;
    uint32_t i = 0u;
    while (i + 1u < cap && src[i]) {
        dst[i] = src[i];
        ++i;
    }
    dst[i] = '\0';
}

static uint32_t append_str(char *dst, uint32_t pos, uint32_t cap, const char *src) {
    while (pos + 1u < cap && *src) {
        dst[pos++] = *src++;
    }
    if (pos < cap) dst[pos] = '\0';
    return pos;
}

static uint32_t append_u32(char *dst, uint32_t pos, uint32_t cap, uint32_t val) {
    char tmp[12];
    uint32_t n = 0u;
    if (val == 0u) {
        tmp[n++] = '0';
    } else {
        while (val > 0u && n < sizeof(tmp)) {
            tmp[n++] = (char)('0' + (val % 10u));
            val /= 10u;
        }
    }
    while (n > 0u && pos + 1u < cap) {
        dst[pos++] = tmp[--n];
    }
    if (pos < cap) dst[pos] = '\0';
    return pos;
}

static int str_eq(const char *a, const char *b, uint32_t max_len) {
    for (uint32_t i = 0u; i < max_len; ++i) {
        if (a[i] != b[i]) return 0;
        if (a[i] == '\0') return 1;
    }
    return 1;
}

/* Bare camera numeral string ("100", "85", "9") — no '%' sign. */
static uint32_t format_battery_text(uint32_t pct, char out[8]) {
    uint32_t n = 0u;
    if (pct >= 100u) {
        out[n++] = '1';
        out[n++] = '0';
        out[n++] = '0';
    } else {
        if (pct >= 10u) out[n++] = (char)('0' + (pct / 10u));
        out[n++] = (char)('0' + (pct % 10u));
    }
    out[n] = '\0';
    return n;
}

static uint16_t lookup_measured_width(uint32_t font, const char *text) {
    for (uint32_t i = 0u; i < MEASURE_CACHE_SLOTS; ++i) {
        if (measure_cache[i].width != 0u &&
            measure_cache[i].font == font &&
            str_eq(measure_cache[i].text, text, sizeof(measure_cache[i].text))) {
            return measure_cache[i].width;
        }
    }
    return 0u;
}

static void store_measured_width(uint32_t font, const char *text, uint16_t width) {
    for (uint32_t i = 0u; i < MEASURE_CACHE_SLOTS; ++i) {
        if (measure_cache[i].width != 0u &&
            measure_cache[i].font == font &&
            str_eq(measure_cache[i].text, text, sizeof(measure_cache[i].text))) {
            measure_cache[i].width = width;
            return;
        }
    }
    MeasureCacheEntry *dst = &measure_cache[measure_cache_cursor % MEASURE_CACHE_SLOTS];
    ++measure_cache_cursor;
    dst->font = font;
    copy_str(dst->text, (uint32_t)sizeof(dst->text), text);
    dst->width = width;
}

static void sel_load_done(void) {
    uint32_t on = 0u;
    if (sel.rd_n && zf_sel_kv(&sel, "on", &on) && on <= 1u) {
        sel_have = 1u;
        enabled = on;
        zf_sel_restored(&sel);
    }
}

static uint32_t sel_format(char *out, uint32_t cap) {
    uint32_t p = zf_sel_put_str(out, 0u, cap, "zf-battery on=");
    p = zf_sel_put_u32(out, p, cap, enabled ? 1u : 0u);
    return zf_sel_put_str(out, p, cap, "\n");
}

static void build_status_value_core(char *out, uint32_t cap);
static void build_status_value(char *out, uint32_t cap) {
    if (!cap) return;
    build_status_value_core(out, cap);
    uint32_t n = 0u;
    while (n < cap && out[n]) ++n;
    if (n < cap) copy_str(out + n, cap - n, zf_sel_save_suffix(&sel));
}

static void build_status_value_core(char *out, uint32_t cap) {
    uint32_t pos = 0u;
    if (!cap) return;
    out[0] = '\0';
    if (!enabled) {
        copy_str(out, cap, "Disabled");
        return;
    }
    if (battery_pct <= 100u) {
        pos = append_u32(out, pos, cap, battery_pct);
    } else {
        pos = append_str(out, pos, cap, "--");
    }
    if (hud_visible && icon_found) {
        uint32_t w = (applied_rect[2] > applied_rect[0]) ? ((uint32_t)applied_rect[2] - (uint32_t)applied_rect[0]) : 0u;
        pos = append_str(out, pos, cap, " - w");
        pos = append_u32(out, pos, cap, active_widget_id);
        pos = append_str(out, pos, cap, " (");
        pos = append_u32(out, pos, cap, applied_rect[0]);
        pos = append_str(out, pos, cap, ",");
        pos = append_u32(out, pos, cap, applied_rect[1]);
        pos = append_str(out, pos, cap, ") w:");
        (void)append_u32(out, pos, cap, w);
    } else if (last_live_widget_id != 0u) {
        pos = append_str(out, pos, cap, " - w");
        pos = append_u32(out, pos, cap, last_live_widget_id);
        pos = append_str(out, pos, cap, " (");
        pos = append_u32(out, pos, cap, last_live_x);
        pos = append_str(out, pos, cap, ",");
        pos = append_u32(out, pos, cap, last_live_y);
        pos = append_str(out, pos, cap, ") w:");
        (void)append_u32(out, pos, cap, last_live_w);
    } else {
        (void)append_str(out, pos, cap, " - Standby");
    }
}

static void push_ui_op(uint32_t kind, uint32_t fn_index, uint64_t a0, uint64_t a1, uint64_t a2) {
    if (ui_op_count < MAX_UI_OPS) {
        ui_ops[ui_op_count++] = (UiMicroOp){
            .kind = kind,
            .fn_index = fn_index,
            .args = { a0, a1, a2, 0u }
        };
    }
}

static void push_initial_object_setup(void) {
    /* Atomic zero-grey-box initialization via 0x403FB9A4(owned_obj, el1_spec):
     *   1. Allocate pool slot 1199 (not in any surface yet)
     *   2. Initialize directly from our clean 160-byte spec with visible=0, rect={0,0,0,0},
     *      fg_mode=0x1000, fg_color=target_palette, bg_mode=0x1000, bg_color=0xFB,
     *      h_align=1, v_align=2, parent=target_surface — pal[6] (0x000000CC dark grey box)
     *      NEVER enters owned_obj!
     *   3. Clear dirty flag (0x403FB980(owned_obj, 0)) before surface insertion
     *   4. Insert lazily into target_surface (tracked via owned_surf_mask so inactive
     *      dual-display surfaces cannot clear owned_obj->dirty before target_surface commits)
     */
    push_ui_op(UOP_ALLOC_SLOT, FN_POOL_SLOT, cur_pool_ptr, 0u, ZF_GUI_POOL_OUR_SLOT);
    push_ui_op(UOP_INIT_TEXT_OBJ, FN_INIT_TEXT_OBJ, 0u, el1_buf_addr + SCRATCH_INIT_SPEC_OFF, 0u);
    push_ui_op(UOP_SURFACE_INSERT, FN_SURFACE_INSERT, target_surface, 0u, 0u);
    /* SURFACE_INSERT (0x4033474C) sets dirty=1; clear it immediately while still hidden. */
    push_ui_op(UOP_OBJ_DIRTY, FN_SET_DIRTY, 0u, 0u, 0u);
}

/* Authoritatively resolve active APPLV pass & FxGuiSurface:
 *   - Pass 2 (EVF @ 0x0A0341DA38): *0x0A033768A8 != 0 (0x4039F1F0() == 4), OR
 *     [applv_page + 24] == 0x0A0341DA38, OR transient *0x0A0341D3D9 >= 2.
 *   - Pass 1 (HDMI @ 0x0A0341D920): [applv_page + 24] == 0x0A0341D920, OR
 *     transient *0x0A0341D3D9 == 1.
 *   - Pass 0 (LCD @ 0x0A0341D808): Rear Monitor LCD.
 */
static void resolve_active_display_output(void) {
    if (cur_evf_byte != 0u ||
        cur_default_surface == ZF_APPLV_EVF_SURFACE_ADDR ||
        cur_output_byte >= 2u) {
        cur_eff_out = 2u;
        cur_resolved_surface = ZF_APPLV_EVF_SURFACE_ADDR;
    } else if (cur_default_surface == ZF_APPLV_HDMI_SURFACE_ADDR ||
               cur_output_byte == 1u) {
        cur_eff_out = 1u;
        cur_resolved_surface = ZF_APPLV_HDMI_SURFACE_ADDR;
    } else {
        cur_eff_out = 0u;
        cur_resolved_surface = ZF_APPLV_LCD_SURFACE_ADDR;
    }
}

static void add_neighbor_rect(uint16_t nx0, uint16_t ny0, uint16_t nx1, uint16_t ny1);

static void compute_expeed7_target_state(uint64_t now_ms) {
    uint32_t bx0 = icon_rect[0], by0 = icon_rect[1], bx1 = icon_rect[2], by1 = icon_rect[3];
    uint32_t bw = bx1 - bx0;
    uint32_t bh = by1 - by0;
    uint32_t surf_w, surf_h;
    if (cur_eff_out == 2u || bx1 > 720u || by1 > 720u) {
        if (by1 > 960u) { surf_w = 960u; surf_h = 1280u; }
        else            { surf_w = 1280u; surf_h = 960u; }
    } else {
        if (by1 > 480u) { surf_w = 480u; surf_h = 720u; }
        else            { surf_w = 720u; surf_h = 480u; }
    }

    /* Connectivity widgets wid 0x30/0x33 (network/USB/airplane/BT) can blink at ~1 Hz
     * while active. Retain their last active rect for 2000 ms only when output, Photo/Video
     * mode, and orientation match so Portrait <-> Landscape rotation never inherits a stale rect.
     */
    uint8_t cur_is_portrait = (surf_h > surf_w) ? 1u : 0u;
    if (conn_obs_until_ms != 0u &&
        now_ms < conn_obs_until_ms &&
        conn_obs_eff_out == cur_eff_out &&
        conn_obs_movie_mode == cur_movie_mode &&
        conn_obs_is_portrait == cur_is_portrait) {
        add_neighbor_rect(conn_obs_rect[0], conn_obs_rect[1],
                          conn_obs_rect[2], conn_obs_rect[3]);
    }

    /* Compute the visible battery icon's own horizontal span [bat_x0, bat_x1]
     * (excluding any 29 px USB-PD sub3/sub4 slot on the left of the 88x32 container).
     * IMPORTANT: On Zf hardware, sub3/sub4 inside FxGuiCompound carry {0,0,0,0} rects,
     * so whenever icon_pd_active != 0 we MUST keep the full 88x32 container bx0!
     */
    uint32_t bat_x0 = icon_bars_only_x[0];
    uint32_t bat_x1 = icon_bars_only_x[1];
    if (icon_from_container) {
        uint32_t icon_w = (59u * bh + 16u) / 32u;
        if (bw > icon_w) {
            if (bx0 + (bw / 2u) < (surf_w / 2u)) {
                bat_x0 = bx0;
                bat_x1 = bx0 + icon_w;
            } else {
                bat_x0 = bx1 - icon_w;
                bat_x1 = bx1;
            }
            if (!icon_pd_active && !cand_pd_rect_valid) {
                bx0 = bat_x0;
                bx1 = bat_x1;
                bw  = bx1 - bx0;
            }
        } else {
            bat_x0 = bx0;
            bat_x1 = bx1;
        }
    }

    target_text_len = format_battery_text(battery_pct, target_text);

    /* Match stock 32 px battery icon footprint using Remaining-Photos ("[ 999 ]" wid
     * 0x13.5, style 0x0C) tabular numerals:
     *   - 28 px (0x4AD) for 32 px battery icon on LCD & EVF (28 + 4 = 32 px stroked!)
     *   - 36 px (0x4A4) for >= 36 px tall battery container
     *   - 22 px (0x4B6) for <= 26 px compact container OR tight same-row neighbor gap
     *     (e.g. Photo AUTO mode on LCD where wid 0x30/0x33 sits at 584..620 leaving
     *      37 px to bx0 = 657, or 3-digit "100" on Photo EVF with Card Slot at 1100..1122).
     * Placement rules:
     *   1. Video mode on Rear Screen ONLY (cur_movie_mode != 0 && cur_eff_out == 0):
     *      Render ABOVE the battery icon, horizontally centered on [bat_x0, bat_x1]
     *      (avoids Video Auto-ISO readout 0x1E89/0x1E8C at x = 482..618 expanding over
     *      left-of-battery text on shutter half-press; sits cleanly at y = 415..445
     *      between [00:29:59] y = 384..416 and battery shell top y = 447).
     *   2. All other modes (Photo LCD, Photo EVF, Video EVF, Photo/Video HDMI):
     *      Render beside the battery icon, vertically aligned with the battery icon
     *      horizontal centerline via y_nudge, avoiding any active same-row badge boxes.
     */
    target_font_h = (bh >= 36u) ? 36u : ((bh <= 26u) ? 22u : 28u);
    target_font   = (target_font_h == 36u) ? ZF_FONT_NUM_36_LEFT :
                    (target_font_h == 22u) ? ZF_FONT_NUM_22_LEFT : ZF_FONT_NUM_28_LEFT;
    target_gap    = 1u;

    uint32_t stroked_h   = target_font_h + 4u;
    uint32_t above_shift = target_font_h + 1u; /* Stroked baseline ends ~2 px above shell top (by0 + 3) */
    target_place_above   = (cur_movie_mode != 0u && cur_eff_out == 0u && by0 >= above_shift) ? 1u : 0u;
    if (target_place_above) {
        target_ty0 = by0 - above_shift;
    } else {
        uint32_t y_nudge   = (3u * target_font_h + 14u) / 28u;
        uint32_t center_2y = by0 + by1;
        uint32_t base_ty0  = (center_2y >= stroked_h) ? ((center_2y - stroked_h) / 2u) : 0u;
        target_ty0         = (base_ty0 >= y_nudge) ? (base_ty0 - y_nudge) : 0u;
    }
    target_ty1 = (target_ty0 + stroked_h + 2u <= surf_h) ? (target_ty0 + stroked_h + 2u) : surf_h;

    if (!target_place_above &&
        target_font_h == 28u &&
        (bx0 + (bw / 2u) >= (surf_w / 2u))) {
        uint32_t nearest_left_x1 = 0u;
        int has_left_obs = 0;
        for (uint32_t i = 0u; i < cur_neighbor_count; ++i) {
            uint32_t ny0 = cur_neighbor_rects[i][1];
            uint32_t nx1 = cur_neighbor_rects[i][2];
            uint32_t ny1 = cur_neighbor_rects[i][3];
            if (ny1 > target_ty0 + 2u && ny0 + 2u < target_ty1 && nx1 <= bx0) {
                if (!has_left_obs || nx1 > nearest_left_x1) {
                    nearest_left_x1 = nx1;
                    has_left_obs = 1;
                }
            }
        }
        if (has_left_obs) {
            uint32_t avail_w = bx0 - nearest_left_x1;
            /* Real 0x40329284 measure_text width for 2-digit 28 px is ~38 px (+4 slack = 42 px).
             * Shrink to compact 22 px (0x4B6) or 18 px (0x4BC) when an active connectivity or
             * card-slot neighbor narrows the gap to [32, 57] px so digits stay snuggled beside
             * the battery icon instead of jumping far left.
             */
            uint32_t shrink_h = 0u;
            uint32_t shrink_f = 0u;
            if (target_text_len <= 2u && avail_w >= 32u && avail_w < 44u) {
                shrink_h = 22u;
                shrink_f = ZF_FONT_NUM_22_LEFT;
            } else if (target_text_len >= 3u && avail_w >= 44u && avail_w < 58u) {
                shrink_h = 22u;
                shrink_f = ZF_FONT_NUM_22_LEFT;
            } else if (target_text_len >= 3u && avail_w >= 32u && avail_w < 44u) {
                shrink_h = 18u;
                shrink_f = ZF_FONT_NUM_18_LEFT;
            }
            if (shrink_h != 0u) {
                target_font_h = shrink_h;
                target_font   = shrink_f;
                stroked_h     = target_font_h + 4u;
                uint32_t y_nudge   = (3u * target_font_h + 14u) / 28u;
                uint32_t center_2y = by0 + by1;
                uint32_t base_ty0  = (center_2y >= stroked_h) ? ((center_2y - stroked_h) / 2u) : 0u;
                target_ty0         = (base_ty0 >= y_nudge) ? (base_ty0 - y_nudge) : 0u;
                target_ty1         = (target_ty0 + stroked_h + 2u <= surf_h) ? (target_ty0 + stroked_h + 2u) : surf_h;
            }
        }
    }

    target_bx0    = bx0;
    target_bx1    = bx1;
    target_bw     = bw;
    target_bat_x0 = bat_x0;
    target_bat_x1 = bat_x1;
    target_surf_w = surf_w;

    measure_rect[0] = 0u;
    measure_rect[1] = (uint16_t)target_ty0;
    measure_rect[2] = 160u;
    measure_rect[3] = (uint16_t)target_ty1;

    if (battery_pct <= 20u) {
        target_palette = ZF_PALETTE_LOW_RED;
    } else if (cur_eff_out == 2u) {
        target_palette = ZF_PALETTE_WHITE_EVF;
    } else {
        target_palette = ZF_PALETTE_WHITE_LCD_HDMI;
    }
    target_surface = active_surface;
}

static void finalize_target_rect(uint16_t measured_w) {
    /* +4 px horizontal slack guarantees box_w > stroked_w so 0x402F853C never scales
     * horizontally and 0x402F7DE4 never shifts Pass 1 relative to Pass 2.
     * With h_align=1 (LEFT), stroked ink spans [tx0, tx0 + measured_w].
     */
    uint32_t mw = (uint32_t)measured_w;
    uint32_t tx0, tx1;
    if (target_place_above) {
        uint32_t center_2x = target_bat_x0 + target_bat_x1;
        tx0 = (center_2x + 1u > mw) ? ((center_2x + 1u - mw) / 2u) : 0u;
        if (tx0 + mw + 4u > target_surf_w) {
            tx0 = (target_surf_w > mw + 4u) ? (target_surf_w - mw - 4u) : 0u;
        }
        tx1 = tx0 + mw + 4u;
        if (tx1 > target_surf_w) tx1 = target_surf_w;
    } else if (target_bx0 + (target_bw / 2u) < (target_surf_w / 2u)) {
        tx0 = target_bx1 + target_gap;
        tx1 = tx0 + mw + 4u;
        if (tx1 > target_surf_w) tx1 = target_surf_w;
    } else {
        uint32_t anchor_r = (target_bx0 > target_gap) ? (target_bx0 - target_gap) : 0u;
        tx0 = (anchor_r > mw) ? (anchor_r - mw) : 0u;
        tx1 = tx0 + mw + 4u;
        for (uint32_t pass = 0u; pass < cur_neighbor_count; ++pass) {
            int moved = 0;
            for (uint32_t i = 0u; i < cur_neighbor_count; ++i) {
                uint32_t nx0 = cur_neighbor_rects[i][0];
                uint32_t ny0 = cur_neighbor_rects[i][1];
                uint32_t nx1 = cur_neighbor_rects[i][2];
                uint32_t ny1 = cur_neighbor_rects[i][3];
                if (ny1 > target_ty0 + 2u && ny0 + 2u < target_ty1 &&
                    tx0 < nx1 + 2u && tx1 > nx0) {
                    anchor_r = (nx0 > 4u) ? (nx0 - 4u) : 0u;
                    tx0 = (anchor_r > mw) ? (anchor_r - mw) : 0u;
                    tx1 = tx0 + mw + 4u;
                    moved = 1;
                }
            }
            if (!moved) break;
        }
        if (tx1 > target_surf_w) tx1 = target_surf_w;
    }
    target_rect[0] = (uint16_t)tx0;
    target_rect[1] = (uint16_t)target_ty0;
    target_rect[2] = (uint16_t)tx1;
    target_rect[3] = (uint16_t)target_ty1;
}

static int valid_dram_pa(uint64_t par, uint64_t va, uint64_t *out_pa) {
    if (par == UINT64_MAX || (par & 1u) != 0u) return 0;
    uint64_t pa = (par & ZF_PAR_PA_MASK) | (va & UINT64_C(0xfff));
    if (pa < ZF_RAM_VALID_MIN || pa >= ZF_RAM_VALID_MAX) return 0;
    *out_pa = pa;
    return 1;
}

static void add_neighbor_rect(uint16_t nx0, uint16_t ny0, uint16_t nx1, uint16_t ny1) {
    if (nx1 <= nx0 || ny1 <= ny0) return;
    for (uint32_t k = 0u; k < cur_neighbor_count; ++k) {
        if (cur_neighbor_rects[k][0] == nx0 &&
            cur_neighbor_rects[k][1] == ny0 &&
            cur_neighbor_rects[k][2] == nx1 &&
            cur_neighbor_rects[k][3] == ny1) {
            return;
        }
    }
    if (cur_neighbor_count < MAX_NEIGHBOR_RECTS) {
        cur_neighbor_rects[cur_neighbor_count][0] = nx0;
        cur_neighbor_rects[cur_neighbor_count][1] = ny0;
        cur_neighbor_rects[cur_neighbor_count][2] = nx1;
        cur_neighbor_rects[cur_neighbor_count][3] = ny1;
        ++cur_neighbor_count;
    }
}

static void sync_mailbox_then(uint64_t val, uint32_t next_st) {
    if (!port_hook_installed || el1_buf_handle == 0u) {
        stage = next_st;
        return;
    }
    if (val != 0u && active_bars_ptr == 0u) {
        /* Never arm the stub without a live anchor_obj in the current pool. */
        val = 0u;
    }
    if (val == 0u) {
        if (mailbox_armed_val != 0u) {
            mailbox_target_val = 0u;
            mailbox_next_stage = next_st;
            stage = ST_WRITE_MAILBOX;
            return;
        }
        stage = next_st;
        return;
    }
    /* Arming (val != 0): write anchor_obj (+232) BEFORE arming mailbox (+224) so the
     * stub never observes a live owned_obj with a stale or zero anchor_obj.
     */
    if (anchor_armed_val != active_bars_ptr) {
        anchor_target_val = active_bars_ptr;
        mailbox_target_val = val;
        mailbox_next_stage = next_st;
        stage = ST_WRITE_ANCHOR;
        return;
    }
    if (mailbox_armed_val != val) {
        mailbox_target_val = val;
        mailbox_next_stage = next_st;
        stage = ST_WRITE_MAILBOX;
        return;
    }
    stage = next_st;
}

static void restore_port_then(uint32_t next_st) {
    if (port_hook_installed && mach_handle != 0u) {
        restore_port_tries = 0u;
        restore_next_stage = next_st;
        sync_mailbox_then(0u, ST_RESTORE_PORT_HOOK);
    } else {
        stage = next_st;
    }
}

static void finish_stop_or_restore(void) {
    restore_port_then(ST_STOPPED);
}

static void fail_startup_or_disable(void) {
    restore_port_then(ST_DISABLED);
}

static int canvas_matches_target(const CanvasPaintedState *cp) {
    return cp->rect[0] == target_rect[0] &&
           cp->rect[1] == target_rect[1] &&
           cp->rect[2] == target_rect[2] &&
           cp->rect[3] == target_rect[3] &&
           cp->font == target_font &&
           cp->palette == target_palette &&
           cp->text_len == target_text_len &&
           str_eq(cp->text, target_text, sizeof(cp->text));
}

static void reset_poll_cycle_flags(void) {
    icon_found = 0u;
    icon_pd_active = 0u;
    active_bars_ptr = 0u;
    cand_bars_blinking = 0u;
    lv_clean_stack = 0u;
    lv_verified = 0u;
    slot_verified = 0u;
    hide_check_only = 0u;
    cur_owned_vis = 0u;
    cur_owned_corrupt = 0u;
    cur_owned_parent = 0u;
    cur_label_empty = 0u;
    cur_neighbor_count = 0u;
}

static void prepare_hide_if_needed(void) {
    ui_op_count = 0u;
    ui_op_index = 0u;
    pending_apply = 0u;
    hide_check_only = 0u;
    if (stopping && port_hook_installed && mach_handle != 0u) {
        /* On STOP, disarm & restore 0x0A0304EFE8 FIRST (fast EL1 write, independent of
         * original.ui) so the stop deadline can never leave the port pointed at the cave.
         */
        restore_port_then(ST_IDLE);
        return;
    }
    if (owned_obj != 0u && (hud_visible || cur_owned_vis != 0u)) {
        if (!slot_verified) {
            /* APPLV's FxGuiPool was torn down or replaced (0x403A1114 releases the 280 B
             * slab slot in 0x0A02831548 back to the global allocator, where active menus
             * reuse the same address!). Reset local state without touching owned_obj.
             */
            reset_owned_state();
        } else {
            if (stopping) stop_hide_attempted = 1u;
            pending_apply = 2u;
            push_ui_op(UOP_SET_VISIBLE, FN_SET_VISIBLE, owned_obj, 0u, 0u);
            push_ui_op(UOP_OBJ_DIRTY, FN_SET_DIRTY, owned_obj, 0u, 0u);
            if (lv_verified) {
                /* Clean Shooting Live View (layout_mode in {0, 9, 10}, clean 0x61D page):
                 * Photo DISP Info-Off (0x4042D3FC), AC adapter 0x0974, or module disable
                 * hides battery icons WITHOUT calling 0x403FA654, so 0x4042CF30(redraw_arg)
                 * + Plane-2 0x403F9D98 flush erases our bg_mode=0x1000 digits cleanly.
                 * NEVER call 0x4042CF30 or 0x403F9D98 when a modal sub-menu, i-menu, or
                 * ISO adjustment dialog is open (lv_verified == 0)!
                 */
                uint32_t redraw_arg = zf_applv_redraw_arg_for_layout_mode(cur_layout_mode);
                uint64_t flush_surf = (applied_surface != 0u) ? applied_surface : cur_resolved_surface;
                push_ui_op(UOP_APPLV_REDRAW, FN_APPLV_REDRAW, redraw_arg, 0u, 0u);
                if (flush_surf != 0u) {
                    push_ui_op(UOP_COMMIT_SUBMIT, FN_COMMIT_SUBMIT,
                               ZF_COMMIT_CB_ADDR, ZF_OSD_PLANE_APPLV, surface_mask_bit(flush_surf));
                }
            }
            sync_mailbox_then(0u, ST_POST_UI_OP);
            return;
        }
    }
    if (stopping) {
        finish_stop_or_restore();
        return;
    }
    char next_stat[48];
    build_status_value(next_stat, (uint32_t)sizeof(next_stat));
    if (ui_available && !str_eq(next_stat, last_status_value, 48u)) {
        sync_mailbox_then(0u, ST_UPDATE_STATUS);
    } else {
        sync_mailbox_then(0u, ST_IDLE);
    }
}

static void begin_hide_or_idle(void) {
    if (owned_obj != 0u && !slot_verified) {
        hide_check_only = 1u;
        stage = ST_READ_APPLV_PTR;
        return;
    }
    prepare_hide_if_needed();
}

static void prepare_measure_sequence(void) {
    ui_op_count = 0u;
    ui_op_index = 0u;
    pending_apply = 3u;

    const CanvasPaintedState *cp = &canvas_painted[surface_slot_index(target_surface)];
    int canvas_dirty_here = (cp->painted != 0u) && (hud_visible != 0u || cur_osd_sig == cp->osd_sig);

    if (owned_obj == 0u) {
        push_initial_object_setup();
    } else if (cur_owned_corrupt) {
        push_ui_op(UOP_INIT_TEXT_OBJ, FN_INIT_TEXT_OBJ, owned_obj, el1_buf_addr + SCRATCH_INIT_SPEC_OFF, 0u);
        push_ui_op(UOP_OBJ_DIRTY, FN_SET_DIRTY, owned_obj, 0u, 0u);
    } else if (hud_visible || cur_owned_vis != 0u || canvas_dirty_here) {
        if (hud_visible || cur_owned_vis != 0u) {
            push_ui_op(UOP_SET_VISIBLE, FN_SET_VISIBLE, owned_obj, 0u, 0u);
        }
        if ((hud_visible && target_surface == applied_surface) ||
            (canvas_dirty_here &&
             (cp->font != target_font || cp->text_len != target_text_len ||
              !str_eq(cp->text, target_text, sizeof(cp->text))))) {
            uint32_t redraw_arg = zf_applv_redraw_arg_for_layout_mode(cur_layout_mode);
            push_ui_op(UOP_APPLV_REDRAW, FN_APPLV_REDRAW, redraw_arg, 0u, 0u);
        }
    }

    push_ui_op(UOP_SET_BOUNDS, FN_SET_BOUNDS, owned_obj, el1_buf_addr + 8u, 0u);
    push_ui_op(UOP_LOAD_ASCII_SLOT, FN_LOAD_ASCII_SLOT, el1_buf_addr + 16u, ZF_HUD_LABEL_SLOT, target_font);
    push_ui_op(UOP_BIND_LABEL_SLOT, FN_BIND_LABEL_SLOT, owned_obj, ZF_TEXT_KIND_DYNAMIC_SLOT, ZF_HUD_LABEL_SLOT);
    push_ui_op(UOP_MEASURE_TEXT, FN_MEASURE_TEXT, owned_obj, el1_buf_addr + 32u, 0u);

    sync_mailbox_then(0u, ST_WRITE_SCRATCH);
}

static void prepare_apply_or_idle(void) {
    if (stopping || !enabled || battery_pct > 100u || !icon_found) {
        prepare_hide_if_needed();
        return;
    }

    int same_geom_and_text =
        (target_rect[0] == applied_rect[0]) &&
        (target_rect[1] == applied_rect[1]) &&
        (target_rect[2] == applied_rect[2]) &&
        (target_rect[3] == applied_rect[3]) &&
        (target_font == owned_font) &&
        (target_text_len == owned_text_len) &&
        str_eq(target_text, owned_text, sizeof(owned_text));

    int same_surface    = (target_surface == applied_surface);
    int osd_was_cleared = (cur_osd_sig != applied_osd_sig) || (pending_wipe_recovery != 0u);

    int already_applied = (owned_obj != 0u) && hud_visible &&
        !cur_owned_corrupt &&
        (cur_owned_vis != 0u) &&
        (cur_owned_parent == target_surface) &&
        !cur_label_empty &&
        !osd_was_cleared &&
        same_surface &&
        (target_palette == applied_palette) &&
        same_geom_and_text;

    if (already_applied) {
        char next_stat[48];
        build_status_value(next_stat, (uint32_t)sizeof(next_stat));
        if (ui_available && !str_eq(next_stat, last_status_value, 48u)) {
            sync_mailbox_then(owned_obj, ST_UPDATE_STATUS);
        } else {
            sync_mailbox_then(owned_obj, ST_IDLE);
        }
        return;
    }

    ui_op_count = 0u;
    ui_op_index = 0u;
    pending_apply = 1u;

    /* Fast zero-blink OSD-clear / Plane-2 recovery:
     * When owned_obj already holds the exact bounds, ASCII label slot, font, palette,
     * and parent surface (e.g. after 0x4042CF30 wiped Plane 2 on Exposure Mode dial
     * rotation M <-> A <-> S <-> P <-> AUTO, Movie REC start/stop, State 0 <-> 6/7, or
     * battery/neighbor redraw), re-rasterize into Plane 2 (0x40400384) and flush Plane 2
     * directly to hardware (0x403F9D98) WITHOUT toggling visible=0 or wiping OSD!
     */
    if (owned_obj != 0u &&
        hud_visible &&
        !cur_owned_corrupt &&
        same_surface &&
        same_geom_and_text &&
        (target_palette == applied_palette) &&
        !cur_label_empty &&
        (cur_owned_parent == target_surface) &&
        ((owned_surf_mask & surface_mask_bit(target_surface)) != 0u)) {
        if (cur_owned_vis == 0u) {
            push_ui_op(UOP_SET_VISIBLE, FN_SET_VISIBLE, owned_obj, 1u, 0u);
        }
        push_ui_op(UOP_OBJ_DIRTY, FN_SET_DIRTY, owned_obj, 1u, 0u);
        push_ui_op(UOP_SURF_DIRTY, FN_SET_DIRTY, target_surface, 1u, 0u);
        push_ui_op(UOP_SURF_RENDER, FN_SURFACE_RENDER, target_surface, 0u, 0u);
        push_ui_op(UOP_COMMIT_SUBMIT, FN_COMMIT_SUBMIT,
                   ZF_COMMIT_CB_ADDR, ZF_OSD_PLANE_APPLV, surface_mask_bit(target_surface));
        stage = ST_POST_UI_OP;
        return;
    }

    if (owned_obj == 0u) {
        push_initial_object_setup();
    } else {
        if (cur_owned_corrupt) {
            push_ui_op(UOP_INIT_TEXT_OBJ, FN_INIT_TEXT_OBJ, owned_obj, el1_buf_addr + SCRATCH_INIT_SPEC_OFF, 0u);
            push_ui_op(UOP_OBJ_DIRTY, FN_SET_DIRTY, owned_obj, 0u, 0u);
        }
        /* CRITICAL ZERO-FLASH & ZERO-GHOST RULE:
         * FN_APPLV_REDRAW (0x4042CF30) calls 0x403FA654(2, 7), wiping the Plane-2 canvas.
         * Never call it on same-geometry OSD-clear recovery (M<->A<->S<->P, Movie REC
         * start/stop) or surface switches (EVF <-> LCD). ALWAYS call it when our own
         * text/font/bounds/palette actually changed on a surface that still carries our
         * old bg_mode=0x1000 glyphs (either live visible or painted before a non-wiping
         * overlay hide with matching osd_sig).
         */
        const CanvasPaintedState *cp = &canvas_painted[surface_slot_index(target_surface)];
        int canvas_dirty_here = (cp->painted != 0u) && (hud_visible != 0u || cur_osd_sig == cp->osd_sig);
        int need_erase_old_glyphs =
            (hud_visible && same_surface && (!same_geom_and_text || target_palette != applied_palette)) ||
            (canvas_dirty_here && !canvas_matches_target(cp));
        if (need_erase_old_glyphs) {
            uint32_t redraw_arg = zf_applv_redraw_arg_for_layout_mode(cur_layout_mode);
            push_ui_op(UOP_SET_VISIBLE, FN_SET_VISIBLE, owned_obj, 0u, 0u);
            push_ui_op(UOP_APPLV_REDRAW, FN_APPLV_REDRAW, redraw_arg, 0u, 0u);
        } else if (hud_visible || cur_owned_vis != 0u) {
            /* Hide in RAM while mutating bounds/slot/palette/surface across UI ticks
             * (especially before lazy UOP_SURFACE_INSERT into a new display surface!),
             * WITHOUT calling UOP_APPLV_REDRAW so the hardware OSD never flashes!
             */
            push_ui_op(UOP_SET_VISIBLE, FN_SET_VISIBLE, owned_obj, 0u, 0u);
        }
        if ((owned_surf_mask & surface_mask_bit(target_surface)) == 0u) {
            push_ui_op(UOP_SURFACE_INSERT, FN_SURFACE_INSERT, target_surface, owned_obj, 0u);
        }
    }

    push_ui_op(UOP_SET_BOUNDS, FN_SET_BOUNDS, owned_obj, el1_buf_addr, 0u);
    push_ui_op(UOP_LOAD_ASCII_SLOT, FN_LOAD_ASCII_SLOT, el1_buf_addr + 16u, ZF_HUD_LABEL_SLOT, target_font);
    push_ui_op(UOP_BIND_LABEL_SLOT, FN_BIND_LABEL_SLOT, owned_obj, ZF_TEXT_KIND_DYNAMIC_SLOT, ZF_HUD_LABEL_SLOT);
    push_ui_op(UOP_SET_FG_COLOR, FN_SET_FG_COLOR, owned_obj, target_palette, 0u);
    push_ui_op(UOP_SET_PARENT, FN_SET_PARENT, owned_obj, target_surface, 0u);
    push_ui_op(UOP_SET_VISIBLE, FN_SET_VISIBLE, owned_obj, 1u, 0u);
    push_ui_op(UOP_OBJ_DIRTY, FN_SET_DIRTY, owned_obj, 1u, 0u);
    push_ui_op(UOP_SURF_DIRTY, FN_SET_DIRTY, target_surface, 1u, 0u);
    /* Unconditional Plane-2 render + hardware presentation:
     *   1. FN_SURFACE_RENDER (0x40400384(target_surface, 0, 0)) rasterizes owned_obj into
     *      target_surface's Plane-2 canvas with abort_cb = 0 and records its damage rect.
     *   2. FN_COMMIT_SUBMIT (0x403F9D98(0x403F9D34, 2u, present_mask)) flushes Plane 2 ONLY
     *      immediately across AUTO, P, S, A, and M on LCD (1), HDMI (2), and EVF (4)!
     */
    push_ui_op(UOP_SURF_RENDER, FN_SURFACE_RENDER, target_surface, 0u, 0u);
    push_ui_op(UOP_COMMIT_SUBMIT, FN_COMMIT_SUBMIT,
               ZF_COMMIT_CB_ADDR, ZF_OSD_PLANE_APPLV, surface_mask_bit(target_surface));

    sync_mailbox_then(0u, ST_WRITE_SCRATCH);
}

static FxResult submit_stage_request(const FxServiceModule *api) {
    if (stage == ST_SEL_LOAD) {
        if (sel.op == ZF_SEL_OP_IDLE) zf_sel_begin_load(&sel, "zfbt");
        return zf_sel_submit(&sel, &client, api);
    }
    if (stage == ST_SEL_SAVE) {
        return zf_sel_submit(&sel, &client, api);
    }
    if (stage == ST_DECL_RAM) {
        FxBindingInfo b = {
            .name = "zf.bat.ram",
            .kind = FX_BIND_TABLE,
            .abi = FX_CALL_BYTES,
            .version = 1u,
            .flags = FX_BIND_READ,
            .capabilities = FX_SDK_NATIVE,
            .bytes = ZF_RAM_APERTURE_BYTES,
            .address = ZF_RAM_APERTURE_BASE
        };
        return fx_sdk_declare(&client, api, &b);
    }
    if (stage == ST_OPEN_RAM) {
        return fx_sdk_open(&client, api, "zf.bat.ram", 1u);
    }
    if (stage == ST_DECL_FN) {
        const FnDeclSpec *sp = &FN_SPECS[fn_cursor];
        FxBindingInfo b = {
            .kind = FX_BIND_FUNCTION,
            .abi = FX_CALL_U64_8,
            .version = 1u,
            .flags = FX_BIND_ESCAPE,
            .capabilities = FX_SDK_NATIVE,
            .bytes = 0u,
            .address = sp->address
        };
        copy_str(b.name, sizeof(b.name), sp->name);
        for (uint32_t i = 0u; i < 16u; ++i) b.original[i] = sp->preimage[i];
        return fx_sdk_declare(&client, api, &b);
    }
    if (stage == ST_OPEN_FN) {
        return fx_sdk_open(&client, api, FN_SPECS[fn_cursor].name, 1u);
    }
    if (stage == ST_OPEN_MEM) {
        return fx_sdk_open(&client, api, "core.memory", 1u);
    }
    if (stage == ST_ALLOC_EL1) {
        return fx_sdk_memory_allocate(&client, api, mem_handle, EL1_SCRATCH_BYTES, 1u);
    }
    if (stage == ST_OPEN_TASKS) {
        return fx_sdk_open(&client, api, "core.tasks", 1u);
    }
    if (stage == ST_OPEN_TRANS) {
        return fx_sdk_open(&client, api, "core.translation", 1u);
    }
    if (stage == ST_OPEN_MACH) {
        return fx_sdk_open(&client, api, "core.machine", 1u);
    }
    if (stage == ST_PROBE_CAVE_READ) {
        const uint64_t a[8] = { ZF_BATTERY_CAVE_ADDR, FX_TRANSLATE_EL1_READ, 0u, 0u, 0u, 0u, 0u, 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, trans_handle, 0u, 0u, a, sizeof(a));
    }
    if (stage == ST_PROBE_CAVE_WRITE) {
        const uint64_t a[8] = { pa_cave, FX_TRANSLATE_EL1_WRITE, 0u, 0u, 0u, 0u, 0u, 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, trans_handle, 0u, 0u, a, sizeof(a));
    }
    if (stage == ST_READ_PORT_ORIG) {
        FxMachineRequest r = { .address = ZF_GUI_PRERENDER_PORT_ADDR, .value = 0u, .bytes = 8u, .reserved = 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_READ, 0u, &r, sizeof(r));
    }
    if (stage == ST_UNHOOK_PORT_RELOAD) {
        FxMachineRequest r = { .address = ZF_GUI_PRERENDER_PORT_ADDR, .value = ZF_GUI_PRERENDER_STOCK_FN, .bytes = 8u, .reserved = 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_WRITE, 0u, &r, sizeof(r));
    }
    if (stage == ST_READ_CAVE_ORIG) {
        FxMachineRequest r = { .address = ZF_BATTERY_CAVE_ADDR, .value = 0u, .bytes = 4u, .reserved = 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_READ, 0u, &r, sizeof(r));
    }
    if (stage == ST_DECL_CAVE) {
        FxBindingInfo b = {
            .name = "zf.bat.cave",
            .kind = FX_BIND_TABLE,
            .abi = FX_CALL_BYTES,
            .version = 1u,
            .flags = FX_BIND_READ | FX_BIND_WRITE,
            .capabilities = FX_SDK_NATIVE,
            .bytes = ZF_BATTERY_CAVE_BYTES,
            .address = pa_cave
        };
        return fx_sdk_declare(&client, api, &b);
    }
    if (stage == ST_OPEN_CAVE) {
        return fx_sdk_open(&client, api, "zf.bat.cave", 1u);
    }
    if (stage == ST_UPLOAD_CAVE) {
        /* 26-instruction AArch64 synchronous pre-render re-dirty stub + 3 u64 literals (128 B):
         *   - Validates live APPLV pool slot 1199 == owned_obj (zero UAF across pool teardown)
         *   - Gates owned_obj->dirty = 1 on anchor_obj->dirty != 0 (anchor_obj = battery bars
         *     FxGuiObject* at mailbox+8), so owned_obj re-rasterizes ONLY on genuine Plane-2
         *     wipes / dial switches / battery redraws instead of every 7.6-30 Hz AF/metering
         *     pass (eliminates OpenVG outline coverage alpha accumulation / jagged edges).
         */
        static const uint32_t stub_insns[26] = {
            0x58000349u, 0xb40002e9u, 0xf940012au, 0xb40002aau,
            0x5800034cu, 0xf940018cu, 0xb400024cu, 0xf940258cu,
            0xb400020cu, 0xf940058cu, 0xb40001ccu, 0xf952bd8cu,
            0xeb0a019fu, 0x54000161u, 0xf940214bu, 0xeb00017fu,
            0x54000101u, 0x3940a14bu, 0x340000cbu, 0xf940052du,
            0xb400008du, 0x3940f1adu, 0x3400004du, 0x3900f14bu,
            0x58000090u, 0xd61f0200u
        };
        uint8_t cave_buf[ZF_BATTERY_CAVE_BYTES];
        for (uint32_t i = 0u; i < ZF_BATTERY_CAVE_BYTES; ++i) cave_buf[i] = 0u;
        for (uint32_t i = 0u; i < 26u; ++i) wr_u32(cave_buf + i * 4u, stub_insns[i]);
        wr_u64(cave_buf + 0x68u, el1_buf_addr + SCRATCH_MAILBOX_OFF);
        wr_u64(cave_buf + 0x70u, ZF_GUI_PRERENDER_STOCK_FN);
        wr_u64(cave_buf + 0x78u, ZF_APPLV_PAGE_PTR_ADDR);
        return fx_sdk_platform(&client, api, FX_BIND_STORE, cave_handle, 0u, ZF_BATTERY_CAVE_BYTES,
                               cave_buf, ZF_BATTERY_CAVE_BYTES);
    }
    if (stage == ST_CLEAN_CAVE) {
        FxMachineRequest r = { .address = pa_cave, .value = 0u, .bytes = ZF_BATTERY_CAVE_BYTES, .reserved = 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_CLEAN, 0u, &r, sizeof(r));
    }
    if (stage == ST_SYNC_CAVE) {
        FxMachineRequest r = { .address = ZF_BATTERY_CAVE_ADDR, .value = 0u, .bytes = ZF_BATTERY_CAVE_BYTES, .reserved = 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_INSTRUCTIONS, 0u, &r, sizeof(r));
    }
    if (stage == ST_INSTALL_PORT_HOOK) {
        FxMachineRequest r = { .address = ZF_GUI_PRERENDER_PORT_ADDR, .value = ZF_BATTERY_CAVE_ADDR, .bytes = 8u, .reserved = 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_WRITE, 0u, &r, sizeof(r));
    }
    if (stage == ST_WRITE_ANCHOR) {
        /* Single-copy atomic 64-bit store of anchor_obj (battery bars FxGuiObject*) at +232. */
        anchor_armed_val = MAILBOX_UNKNOWN;
        FxMachineRequest r = {
            .address = el1_buf_addr + SCRATCH_ANCHOR_OFF,
            .value = anchor_target_val,
            .bytes = 8u,
            .reserved = 0u
        };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_WRITE, 0u, &r, sizeof(r));
    }
    if (stage == ST_WRITE_MAILBOX) {
        /* Single-copy atomic 64-bit store with dmb sy / dsb sy (avoids fx_memcpy byte tearing). */
        mailbox_armed_val = MAILBOX_UNKNOWN;
        FxMachineRequest r = {
            .address = el1_buf_addr + SCRATCH_MAILBOX_OFF,
            .value = mailbox_target_val,
            .bytes = 8u,
            .reserved = 0u
        };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_WRITE, 0u, &r, sizeof(r));
    }
    if (stage == ST_RESTORE_PORT_HOOK) {
        FxMachineRequest r = { .address = ZF_GUI_PRERENDER_PORT_ADDR, .value = ZF_GUI_PRERENDER_STOCK_FN, .bytes = 8u, .reserved = 0u };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_WRITE, 0u, &r, sizeof(r));
    }
    if (stage == ST_UI_QUERY) {
        return fx_sdk_ui_query(&client, api, 0u);
    }
    if (stage == ST_UI_PAGE || stage == ST_UI_ENABLE ||
        stage == ST_UI_STATUS || stage == ST_UPDATE_STATUS) {
        FxUiControl c = {
            .abi = FX_PLATFORM_ABI,
            .bytes = (uint32_t)sizeof(c),
            .flags = FX_UI_VISIBLE | FX_UI_ENABLED
        };
        if (stage == ST_UI_PAGE) {
            c.id = UI_PAGE_ID;
            c.parent = 0u;
            c.kind = FX_UI_PAGE;
            if (ui_capabilities & FX_UI_CAP_ROOT) c.flags |= FX_UI_ROOT;
            copy_str(c.label, (uint32_t)sizeof(c.label), "Battery display");
        } else if (stage == ST_UI_ENABLE) {
            c.id = UI_ENABLE_ID;
            c.parent = UI_PAGE_ID;
            c.kind = FX_UI_SWITCH;
            c.value = enabled ? 1u : 0u;
            copy_str(c.label, (uint32_t)sizeof(c.label), "Battery number");
        } else {
            c.id = UI_STATUS_ID;
            c.parent = UI_PAGE_ID;
            c.kind = FX_UI_ACTION;
            copy_str(c.label, (uint32_t)sizeof(c.label), "Live status");
            build_status_value(c.text, (uint32_t)sizeof(c.text));
            copy_str(last_status_value, (uint32_t)sizeof(last_status_value), c.text);
        }
        return fx_sdk_ui(&client, api, &c);
    }
    if (stage == ST_POLL_EVENTS) {
        return fx_sdk_events(&client, api);
    }
    if (stage == ST_SAMPLE_1 || stage == ST_SAMPLE_2) {
        return read_ram(api, ZF_BATTERY_PERCENT_ADDR, 4u);
    }
    if (stage == ST_READ_VIEW_PTR) {
        return read_ram(api, ZF_CURRENT_VIEW_PTR_ADDR, 8u);
    }
    if (stage == ST_READ_VIEW_HDR) {
        return read_ram(api, cur_view_ptr, 216u);
    }
    if (stage == ST_READ_LAYOUT_MODE) {
        return read_ram(api, ZF_APPLV_LAYOUT_MODE_ADDR, 4u);
    }
    if (stage == ST_READ_APPLV_STATE) {
        return read_ram(api, ZF_APPLV_STATE_ADDR, 4u);
    }
    if (stage == ST_READ_PAGE_STACK_PTR) {
        return read_ram(api, ZF_PAGE_STACK_VEC_ADDR, 8u);
    }
    if (stage == ST_READ_PAGE_STACK_VEC) {
        return read_ram(api, cur_page_vec_ptr, 24u);
    }
    if (stage == ST_READ_TOP_PAGE_PTR) {
        return read_ram(api, cur_page_items_ptr + (uint64_t)(cur_page_count - 1u) * 8u, 8u);
    }
    if (stage == ST_READ_TOP_PAGE) {
        return read_ram(api, cur_top_page_ptr, 40u);
    }
    if (stage == ST_READ_APPLV_PTR) {
        return read_ram(api, ZF_APPLV_PAGE_PTR_ADDR, 8u);
    }
    if (stage == ST_READ_APPLV_PAGE) {
        return read_ram(api, cur_applv_page, 80u);
    }
    if (stage == ST_READ_POOL) {
        return read_ram(api, cur_pool_ptr, 24u);
    }
    if (stage == ST_READ_POOL_SLOT) {
        return read_ram(api, cur_pool_ptrs + (uint64_t)ZF_GUI_POOL_OUR_SLOT * 8u, 8u);
    }
    if (stage == ST_READ_OWNED_OBJ) {
        return read_ram(api, owned_obj, 72u);
    }
    if (stage == ST_READ_LABEL_SLOT) {
        return read_ram(api, ZF_HUD_LABEL_SLOT_ADDR, 24u);
    }
    if (stage == ST_READ_LABEL_BUF) {
        return read_ram(api, cur_label_buf, 8u);
    }
    if (stage == ST_READ_OSD_SHADOW_A) {
        return read_ram(api, ZF_APPLV_LETTERBOX_SHADOW_ADDR, ZF_OSD_SHADOW_A_BYTES);
    }
    if (stage == ST_READ_OSD_SHADOW_B) {
        return read_ram(api, ZF_APPLV_STATE3_REC_FLAG_ADDR, ZF_OSD_SHADOW_B_BYTES);
    }
    if (stage == ST_READ_EVF_BYTE) {
        return read_ram(api, ZF_EVF_ACTIVE_ADDR, 1u);
    }
    if (stage == ST_READ_OUTPUT_BYTE) {
        return read_ram(api, ZF_DISPLAY_OUTPUT_ADDR, 1u);
    }
    if (stage == ST_SCAN_NEIGHBORS) {
        const NeighborGroupSpec *ng = &NEIGHBOR_GROUPS[neighbor_cursor];
        return read_ram(api, ng->addr, ng->sub_count * ZF_BATTERY_SUB_STRIDE);
    }
    if (stage == ST_SCAN_WIDGET) {
        uint64_t w_addr = ZF_BATTERY_WIDGETS_ADDR + (uint64_t)widget_cursor * ZF_BATTERY_WIDGET_STRIDE;
        return read_ram(api, w_addr, ZF_BATTERY_WIDGET_STRIDE);
    }
    if (stage == ST_READ_BARS_OBJ) {
        return read_ram(api, cand_bars_ptr, 104u);
    }
    if (stage == ST_READ_PD_OBJ) {
        return read_ram(api, cand_pd_ptr, 72u);
    }
    if (stage == ST_READ_CONT_OBJ) {
        return read_ram(api, cand_cont_ptr, 104u);
    }
    if (stage == ST_WRITE_SCRATCH) {
        uint32_t need_spec = (owned_obj == 0u || cur_owned_corrupt != 0u) ? 1u : 0u;
        uint32_t write_len = need_spec ? SCRATCH_FULL_BYTES : SCRATCH_FAST_BYTES;
        uint8_t pkt[sizeof(FxMemoryRequest) + SCRATCH_FULL_BYTES];
        for (uint32_t i = 0u; i < sizeof(pkt); ++i) pkt[i] = 0u;
        FxMemoryRequest req = {
            .handle = el1_buf_handle,
            .bytes = write_len,
            .offset = 0u
        };
        const uint8_t *rp = (const uint8_t *)&req;
        for (uint32_t i = 0u; i < sizeof(req); ++i) pkt[i] = rp[i];
        uint8_t *payload = pkt + sizeof(req);
        wr_u16(payload + 0u, target_rect[0]);
        wr_u16(payload + 2u, target_rect[1]);
        wr_u16(payload + 4u, target_rect[2]);
        wr_u16(payload + 6u, target_rect[3]);
        wr_u16(payload + 8u, measure_rect[0]);
        wr_u16(payload + 10u, measure_rect[1]);
        wr_u16(payload + 12u, measure_rect[2]);
        wr_u16(payload + 14u, measure_rect[3]);
        for (uint32_t i = 0u; i < sizeof(target_text) && i < 15u; ++i) {
            payload[16u + i] = (uint8_t)target_text[i];
        }
        if (need_spec) {
            uint8_t *spec = payload + SCRATCH_INIT_SPEC_OFF;
            wr_u16(spec + ZF_SPEC_TYPE_OFF,      ZF_OBJ_TYPE_HUD_TEXT);
            wr_u32(spec + ZF_SPEC_TEXT_KIND_OFF, ZF_TEXT_KIND_DYNAMIC_SLOT);
            wr_u32(spec + ZF_SPEC_H_ALIGN_OFF,   ZF_H_ALIGN_LEFT);
            wr_u32(spec + ZF_SPEC_V_ALIGN_OFF,   ZF_V_ALIGN_TOP);
            wr_u16(spec + ZF_SPEC_VISIBLE_OFF,   0u);
            wr_u32(spec + ZF_SPEC_FG_MODE_OFF,   ZF_FG_MODE_DIRECT);
            wr_u32(spec + ZF_SPEC_FG_COLOR_OFF,  target_palette);
            wr_u32(spec + ZF_SPEC_BG_MODE_OFF,   ZF_BG_MODE_NO_CLEAR);
            wr_u32(spec + ZF_SPEC_BG_COLOR_OFF,  ZF_PALETTE_TRANSPARENT);
            wr_u64(spec + ZF_SPEC_PARENT_OFF,    target_surface);
        }
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mem_handle, FX_MEMORY_WRITE, 0u,
                               pkt, (uint32_t)sizeof(req) + write_len);
    }
    if (stage == ST_POST_UI_OP) {
        UiMicroOp *op = &ui_ops[ui_op_index];
        uint64_t call_args[8] = { op->args[0], op->args[1], op->args[2], op->args[3], 0u, 0u, 0u, 0u };
        if (op->kind == UOP_SURFACE_INSERT) {
            if (call_args[1] == 0u) call_args[1] = owned_obj;
        } else if (op->kind != UOP_ALLOC_SLOT &&
                   op->kind != UOP_LOAD_ASCII_SLOT &&
                   op->kind != UOP_SURF_DIRTY &&
                   op->kind != UOP_APPLV_REDRAW &&
                   op->kind != UOP_SURF_RENDER &&
                   op->kind != UOP_COMMIT_SUBMIT &&
                   call_args[0] == 0u) {
            call_args[0] = owned_obj;
        }
        return fx_sdk_task_post(&client, api, tasks_handle, fn_handles[op->fn_index], call_args, 64u);
    }
    if (stage == ST_FETCH_UI_OP) {
        return fx_sdk_task(&client, api, tasks_handle, FX_TASK_FETCH, ui_ticket);
    }
    if (stage == ST_READ_MEASURED) {
        FxMemoryRequest req = {
            .handle = el1_buf_handle,
            .bytes = 4u,
            .offset = 32u
        };
        return fx_sdk_platform(&client, api, FX_BIND_CALL, mem_handle, FX_MEMORY_READ, 0u, &req, (uint32_t)sizeof(req));
    }
    return FX_STATE;
}

static void check_ownership_reset_if_stale(void) {
    if (owned_obj != 0u && (cur_pool_ptr != owned_pool || cur_slot_1199 != owned_obj)) {
        reset_owned_state();
    }
}

static int label_slot_owned_by_us(const uint8_t buf8[8]) {
    cur_label_empty = 0u;
    if (cur_label_buf != ZF_HUD_LABEL_EXPECTED_BUF && !ram_aligned_ok(cur_label_buf, 16u, 0u)) {
        return 0;
    }
    if (cur_label_len == 0u && buf8[0] == 0u) {
        cur_label_empty = 1u;
        return 1;
    }
    if (owned_label_buf == 0u || cur_label_buf != owned_label_buf) {
        return 0;
    }
    if (cur_label_len != owned_text_len ||
        cur_label_font != owned_font ||
        !zf_is_our_numeral_font(cur_label_font)) {
        return 0;
    }
    for (uint32_t i = 0u; i <= owned_text_len && i < 8u; ++i) {
        if (buf8[i] != (uint8_t)owned_text[i]) return 0;
    }
    return 1;
}

static void extract_obj_rect(const uint8_t *obj104, const uint16_t fallback_sub[4], uint16_t out[4]) {
    uint16_t rx0 = rd_u16(obj104 + ZF_OBJ_RECT_OFF + 0u);
    uint16_t ry0 = rd_u16(obj104 + ZF_OBJ_RECT_OFF + 2u);
    uint16_t rx1 = rd_u16(obj104 + ZF_OBJ_RECT_OFF + 4u);
    uint16_t ry1 = rd_u16(obj104 + ZF_OBJ_RECT_OFF + 6u);
    if (rx1 <= rx0 || ry1 <= ry0) {
        rx0 = rd_u16(obj104 + ZF_OBJ_LAYOUT_RECT_OFF + 0u);
        ry0 = rd_u16(obj104 + ZF_OBJ_LAYOUT_RECT_OFF + 2u);
        rx1 = rd_u16(obj104 + ZF_OBJ_LAYOUT_RECT_OFF + 4u);
        ry1 = rd_u16(obj104 + ZF_OBJ_LAYOUT_RECT_OFF + 6u);
    }
    if (rx1 <= rx0 || ry1 <= ry0) {
        rx0 = fallback_sub[0];
        ry0 = fallback_sub[1];
        rx1 = fallback_sub[2];
        ry1 = fallback_sub[3];
    }
    out[0] = rx0;
    out[1] = ry0;
    out[2] = rx1;
    out[3] = ry1;
}

static int rect_compatible_with_sub(const uint16_t r[4], const uint16_t sub[4]) {
    if (r[2] <= r[0] || r[3] <= r[1]) return 0;
    if (sub[2] <= sub[0] || sub[3] <= sub[1]) return 1;
    uint32_t min_x = (sub[0] > 16u) ? ((uint32_t)sub[0] - 16u) : 0u;
    uint32_t max_x = (uint32_t)sub[2] + 16u;
    uint32_t min_y = (sub[1] > 16u) ? ((uint32_t)sub[1] - 16u) : 0u;
    uint32_t max_y = (uint32_t)sub[3] + 16u;
    return ((uint32_t)r[0] >= min_x && (uint32_t)r[2] <= max_x &&
            (uint32_t)r[1] >= min_y && (uint32_t)r[3] <= max_y);
}

int fenestra_module_entry(FxServiceModule *api) {
    if (!api || api->base.abi != FX_ABI || api->base.bytes < sizeof(*api) ||
        api->service_abi != FX_SERVICE_ABI || !api->exchange) {
        return FX_ARGUMENT;
    }
    if (api->event == FX_EVENT_STOP) stopping = 1u;
    if (stage == ST_DISABLED || stage == ST_STOPPED) return 0;

    uint64_t time_ms = api->time_ms;

    /* 1. Harvest pending reply if one is in flight. */
    if (client.pending) {
        FxServiceReply reply;
        FxResult r = fx_sdk_take(&client, api, &reply);
        if (r == FX_BUSY) return 0;
        if (r != FX_OK) {
            if (!startup_done) {
                fail_startup_or_disable();
            } else if (stage == ST_RESTORE_PORT_HOOK) {
                if (++restore_port_tries >= RESTORE_PORT_MAX_TRIES) {
                    port_hook_installed = 0u;
                    stage = restore_next_stage;
                }
            } else {
                uint32_t was_hide = (pending_apply == 2u) ? 1u : 0u;
                pending_apply = 0u;
                if (stopping && (was_hide || stop_hide_attempted)) finish_stop_or_restore();
                else                                               stage = ST_IDLE;
            }
            if (stage == ST_STOPPED || stage == ST_DISABLED) return 0;
            return 0;
        }

        if (stage == ST_SEL_LOAD) {
            if (!zf_sel_reply(&sel, &reply)) {
                sel_load_done();
                stage = ST_DECL_RAM;
            }
        } else if (stage == ST_SEL_SAVE) {
            if (!zf_sel_reply(&sel, &reply)) {
                if (stopping) stage = ST_IDLE;
                else          stage = ui_available ? ST_UPDATE_STATUS : ST_IDLE;
            }
        } else if (stage == ST_DECL_RAM) {
            if (reply.result != FX_OK) { fail_startup_or_disable(); return 0; }
            stage = ST_OPEN_RAM;
        } else if (stage == ST_OPEN_RAM) {
            if (reply.result != FX_OK) { fail_startup_or_disable(); return 0; }
            ram_handle = reply.value[0];
            fn_cursor = 0u;
            stage = ST_DECL_FN;
        } else if (stage == ST_DECL_FN) {
            if (reply.result != FX_OK) { fail_startup_or_disable(); return 0; }
            ++fn_cursor;
            if (fn_cursor >= FN_COUNT) {
                fn_cursor = 0u;
                stage = ST_OPEN_FN;
            }
        } else if (stage == ST_OPEN_FN) {
            if (reply.result != FX_OK) { fail_startup_or_disable(); return 0; }
            fn_handles[fn_cursor++] = reply.value[0];
            if (fn_cursor >= FN_COUNT) {
                stage = ST_OPEN_MEM;
            }
        } else if (stage == ST_OPEN_MEM) {
            if (reply.result != FX_OK) { fail_startup_or_disable(); return 0; }
            mem_handle = reply.value[0];
            stage = ST_ALLOC_EL1;
        } else if (stage == ST_ALLOC_EL1) {
            if (reply.result != FX_OK || !reply.value[1]) {
                fail_startup_or_disable();
                return 0;
            }
            el1_buf_handle = reply.value[0];
            el1_buf_addr = reply.value[1];
            stage = ST_OPEN_TASKS;
        } else if (stage == ST_OPEN_TASKS) {
            if (reply.result != FX_OK) { fail_startup_or_disable(); return 0; }
            tasks_handle = reply.value[0];
            /* Require 8-byte alignment for atomic 64-bit FX_MACHINE_WRITE mailbox updates. */
            stage = (((el1_buf_addr + SCRATCH_MAILBOX_OFF) & 7u) == 0u) ? ST_OPEN_TRANS : ST_UI_QUERY;
        } else if (stage == ST_OPEN_TRANS) {
            if (reply.result == FX_OK && reply.value[0]) {
                trans_handle = reply.value[0];
                stage = ST_OPEN_MACH;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_OPEN_MACH) {
            if (reply.result == FX_OK && reply.value[0]) {
                mach_handle = reply.value[0];
                stage = ST_PROBE_CAVE_READ;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_PROBE_CAVE_READ) {
            uint64_t pa = 0u;
            if (reply.result == FX_OK && valid_dram_pa(reply.value[0], ZF_BATTERY_CAVE_ADDR, &pa)) {
                pa_cave = pa;
                stage = ST_PROBE_CAVE_WRITE;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_PROBE_CAVE_WRITE) {
            uint64_t pa = 0u;
            if (reply.result == FX_OK && valid_dram_pa(reply.value[0], pa_cave, &pa) && pa == pa_cave) {
                stage = ST_READ_PORT_ORIG;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_READ_PORT_ORIG) {
            if (reply.result == FX_OK && reply.value[0] == ZF_GUI_PRERENDER_STOCK_FN) {
                stage = ST_READ_CAVE_ORIG;
            } else if (reply.result == FX_OK && reply.value[0] == ZF_BATTERY_CAVE_ADDR) {
                /* Reload within one boot: restore stock port BEFORE uploading new cave bytes! */
                stage = ST_UNHOOK_PORT_RELOAD;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_UNHOOK_PORT_RELOAD) {
            stage = (reply.result == FX_OK) ? ST_READ_CAVE_ORIG : ST_UI_QUERY;
        } else if (stage == ST_READ_CAVE_ORIG) {
            uint32_t w0 = (uint32_t)reply.value[0];
            if (reply.result == FX_OK && (w0 == 0u || w0 == STUB_FIRST_INSN)) {
                stage = ST_DECL_CAVE;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_DECL_CAVE) {
            if (reply.result == FX_OK || reply.result == FX_STATE) {
                stage = ST_OPEN_CAVE;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_OPEN_CAVE) {
            if (reply.result == FX_OK && reply.value[0]) {
                cave_handle = reply.value[0];
                stage = ST_UPLOAD_CAVE;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_UPLOAD_CAVE) {
            stage = (reply.result == FX_OK) ? ST_CLEAN_CAVE : ST_UI_QUERY;
        } else if (stage == ST_CLEAN_CAVE) {
            stage = (reply.result == FX_OK) ? ST_SYNC_CAVE : ST_UI_QUERY;
        } else if (stage == ST_SYNC_CAVE) {
            if (reply.result == FX_OK) {
                /* Explicitly zero EL1 anchor (+232) and mailbox (+224) BEFORE swapping 0x0A0304EFE8! */
                anchor_target_val = 0u;
                mailbox_target_val = 0u;
                mailbox_next_stage = ST_INSTALL_PORT_HOOK;
                stage = ST_WRITE_ANCHOR;
            } else {
                stage = ST_UI_QUERY;
            }
        } else if (stage == ST_INSTALL_PORT_HOOK) {
            if (reply.result == FX_OK) {
                port_hook_installed = 1u;
                mailbox_armed_val = 0u;
                anchor_armed_val = 0u;
            }
            stage = ST_UI_QUERY;
        } else if (stage == ST_UI_QUERY) {
            if (reply.result == FX_OK) {
                if (reply.bytes == sizeof(FxUiInfo)) {
                    FxUiInfo info;
                    uint8_t *dst = (uint8_t *)&info;
                    for (uint32_t i = 0u; i < sizeof(info); ++i) dst[i] = reply.data[i];
                    if (info.abi == 1u && info.bytes == sizeof(info)) {
                        ui_capabilities = info.capabilities;
                    }
                }
                ui_available = 1u;
                stage = ST_UI_PAGE;
            } else {
                ui_available = 0u;
                stage = ST_IDLE;
            }
        } else if (stage == ST_UI_PAGE) {
            stage = (reply.result == FX_OK) ? ST_UI_ENABLE : ST_IDLE;
            if (reply.result != FX_OK) ui_available = 0u;
        } else if (stage == ST_UI_ENABLE) {
            stage = (reply.result == FX_OK) ? ST_UI_STATUS : ST_IDLE;
        } else if (stage == ST_UI_STATUS) {
            stage = ST_IDLE;
        } else if (stage == ST_POLL_EVENTS) {
            reset_poll_cycle_flags();
            if (reply.result == FX_OK && reply.bytes >= sizeof(FxUiEvent)) {
                FxUiEvent ev;
                const uint8_t *src = reply.data;
                uint8_t *dst = (uint8_t *)&ev;
                for (uint32_t i = 0u; i < sizeof(ev); ++i) dst[i] = src[i];
                if (ev.control == UI_ENABLE_ID &&
                    (ev.event == FX_INPUT_CHANGE || ev.event == FX_INPUT_ACTIVATE)) {
                    uint32_t want = (ev.value != 0) ? 1u : 0u;
                    if (want != enabled) sel_save_pending = 1u;
                    enabled = want;
                    next_poll_ms = 0u;
                    stage = ST_UI_ENABLE;
                }
            } else {
                if (stopping || !enabled) {
                    if (owned_obj != 0u && hud_visible) {
                        stage = ST_READ_VIEW_PTR;
                    } else {
                        prepare_hide_if_needed();
                    }
                } else if (battery_pct == BATTERY_UNKNOWN || time_ms >= next_sample_ms) {
                    stage = ST_SAMPLE_1;
                } else {
                    stage = ST_READ_VIEW_PTR;
                }
            }
        } else if (stage == ST_SAMPLE_1) {
            if (reply.result == FX_OK && reply.bytes == 4u) {
                sample_first = rd_u32(reply.data);
                stage = ST_SAMPLE_2;
            } else {
                battery_pct = BATTERY_UNKNOWN;
                if (owned_obj != 0u && hud_visible) {
                    stage = ST_READ_VIEW_PTR;
                } else {
                    prepare_hide_if_needed();
                }
            }
        } else if (stage == ST_SAMPLE_2) {
            next_sample_ms = time_ms + SAMPLE_PERIOD_MS;
            if (reply.result == FX_OK && reply.bytes == 4u) {
                uint32_t second = rd_u32(reply.data);
                if (second == sample_first && second <= 100u) {
                    battery_pct = second;
                } else {
                    battery_pct = BATTERY_UNKNOWN;
                }
            } else {
                battery_pct = BATTERY_UNKNOWN;
            }
            if (stopping || !enabled || battery_pct > 100u) {
                if (owned_obj != 0u && hud_visible) {
                    stage = ST_READ_VIEW_PTR;
                } else {
                    prepare_hide_if_needed();
                }
            } else {
                stage = ST_READ_VIEW_PTR;
            }
        } else if (stage == ST_READ_VIEW_PTR) {
            reset_poll_cycle_flags();
            if (reply.result == FX_OK && reply.bytes == 8u) {
                cur_view_ptr = rd_u64(reply.data);
                if (ram_aligned_ok(cur_view_ptr, 216u, 7u)) {
                    stage = ST_READ_VIEW_HDR;
                } else {
                    begin_hide_or_idle();
                }
            } else {
                begin_hide_or_idle();
            }
        } else if (stage == ST_READ_VIEW_HDR) {
            if (reply.result == FX_OK && reply.bytes == 216u &&
                rd_u32(reply.data + ZF_VIEW_ID_OFFSET) == ZF_SHOOTING_VIEW_ID &&
                rd_u32(reply.data + ZF_VIEW_STATE_OFFSET) == ZF_SHOOTING_VIEW_ACTIVE) {
                stage = ST_READ_LAYOUT_MODE;
            } else {
                begin_hide_or_idle();
            }
        } else if (stage == ST_READ_LAYOUT_MODE) {
            if (reply.result == FX_OK && reply.bytes == 4u) {
                cur_layout_mode = rd_u32(reply.data);
                if (zf_is_clean_liveview_layout_mode(cur_layout_mode)) {
                    stage = ST_READ_APPLV_STATE;
                } else {
                    /* Sub-menu / i-menu / ISO adjustment dialog / modal overlay active! */
                    begin_hide_or_idle();
                }
            } else {
                begin_hide_or_idle();
            }
        } else if (stage == ST_READ_APPLV_STATE) {
            if (reply.result == FX_OK && reply.bytes == 4u) {
                cur_applv_state = rd_u32(reply.data);
                stage = ST_READ_PAGE_STACK_PTR;
            } else {
                begin_hide_or_idle();
            }
        } else if (stage == ST_READ_PAGE_STACK_PTR) {
            if (reply.result == FX_OK && reply.bytes == 8u) {
                cur_page_vec_ptr = rd_u64(reply.data);
                if (ram_aligned_ok(cur_page_vec_ptr, 24u, 7u)) {
                    stage = ST_READ_PAGE_STACK_VEC;
                } else {
                    begin_hide_or_idle();
                }
            } else {
                begin_hide_or_idle();
            }
        } else if (stage == ST_READ_PAGE_STACK_VEC) {
            if (reply.result == FX_OK && reply.bytes == 24u) {
                uint32_t elem_sz = rd_u32(reply.data + ZF_PAGE_VEC_ELEM_SIZE_OFF);
                cur_page_count = rd_u32(reply.data + ZF_PAGE_VEC_COUNT_OFF);
                cur_page_items_ptr = rd_u64(reply.data + ZF_PAGE_VEC_ITEMS_OFF);
                if (elem_sz == 8u && cur_page_count >= 1u && cur_page_count <= 64u &&
                    ram_aligned_ok(cur_page_items_ptr, cur_page_count * 8u, 7u)) {
                    stage = ST_READ_TOP_PAGE_PTR;
                } else {
                    begin_hide_or_idle();
                }
            } else {
                begin_hide_or_idle();
            }
        } else if (stage == ST_READ_TOP_PAGE_PTR) {
            if (reply.result == FX_OK && reply.bytes == 8u) {
                cur_top_page_ptr = rd_u64(reply.data);
                if (ram_aligned_ok(cur_top_page_ptr, ZF_PAGE_STRUCT_BYTES, 7u)) {
                    stage = ST_READ_TOP_PAGE;
                } else {
                    begin_hide_or_idle();
                }
            } else {
                begin_hide_or_idle();
            }
        } else if (stage == ST_READ_TOP_PAGE) {
            if (reply.result == FX_OK && reply.bytes == 40u &&
                rd_u16(reply.data + ZF_PAGE_GROUP_OFF) == ZF_LIVEVIEW_PAGE_GROUP &&
                rd_u16(reply.data + ZF_PAGE_ID_OFF) == ZF_LIVEVIEW_PAGE_ID &&
                rd_u64(reply.data + ZF_PAGE_CHILD_MODAL_OFF) == 0u &&
                rd_u64(reply.data + ZF_PAGE_OVERLAY_SURF_OFF) == 0u) {
                lv_clean_stack = 1u;
                stage = ST_READ_APPLV_PTR;
            } else {
                begin_hide_or_idle();
            }
        } else if (stage == ST_READ_APPLV_PTR) {
            if (reply.result == FX_OK && reply.bytes == 8u) {
                cur_applv_page = rd_u64(reply.data);
                if (ram_aligned_ok(cur_applv_page, 80u, 7u)) {
                    stage = ST_READ_APPLV_PAGE;
                } else {
                    reset_owned_state();
                    prepare_hide_if_needed();
                }
            } else {
                /* Transient RAM read failure: preserve owned_obj ownership and retry next poll. */
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_APPLV_PAGE) {
            if (reply.result == FX_OK && reply.bytes == 80u) {
                cur_default_surface = rd_u64(reply.data + ZF_APPLV_DEFAULT_SURF_OFF);
                cur_pool_ptr = rd_u64(reply.data + ZF_APPLV_POOL_PTR_OFF);
                if (ram_aligned_ok(cur_default_surface, 280u, 7u) &&
                    ram_aligned_ok(cur_pool_ptr, 24u, 7u)) {
                    stage = ST_READ_POOL;
                } else {
                    reset_owned_state();
                    prepare_hide_if_needed();
                }
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_POOL) {
            if (reply.result == FX_OK && reply.bytes == 24u) {
                if (rd_u16(reply.data + 0u) == ZF_GUI_POOL_TOTAL_SLOTS &&
                    rd_u16(reply.data + 4u) == ZF_GUI_POOL_GENERAL_SLOTS) {
                    cur_pool_ptrs = rd_u64(reply.data + 8u);
                    if (ram_aligned_ok(cur_pool_ptrs, ZF_GUI_POOL_TOTAL_SLOTS * 8u, 7u)) {
                        if (lv_clean_stack) lv_verified = 1u;
                        stage = ST_READ_POOL_SLOT;
                    } else {
                        reset_owned_state();
                        prepare_hide_if_needed();
                    }
                } else {
                    reset_owned_state();
                    prepare_hide_if_needed();
                }
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_POOL_SLOT) {
            if (reply.result == FX_OK && reply.bytes == 8u) {
                cur_slot_1199 = rd_u64(reply.data);
                check_ownership_reset_if_stale();
                if (owned_obj != 0u) {
                    slot_verified = 1u;
                }
                if (hide_check_only || stopping || !enabled || battery_pct > 100u) {
                    prepare_hide_if_needed();
                } else if (owned_obj == 0u && cur_slot_1199 != 0u) {
                    /* Slot 1199 occupied by another owner; stay non-invasive. */
                    prepare_hide_if_needed();
                } else if (owned_obj != 0u) {
                    stage = ST_READ_OWNED_OBJ;
                } else {
                    /* Pool was torn down or fresh: disarm EL1 mailbox immediately before continuing. */
                    sync_mailbox_then(0u, ST_READ_LABEL_SLOT);
                }
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_OWNED_OBJ) {
            if (reply.result == FX_OK && reply.bytes == 72u) {
                uint16_t obj_type = rd_u16(reply.data + ZF_OBJ_TYPE_OFF);
                uint32_t bg_mode  = rd_u32(reply.data + ZF_OBJ_BG_MODE_OFF);
                uint32_t bg_color = rd_u32(reply.data + ZF_OBJ_BG_COLOR_OFF);
                cur_owned_vis = reply.data[ZF_OBJ_VISIBLE_OFF];
                cur_owned_parent = rd_u64(reply.data + ZF_OBJ_PARENT_OFF);
                cur_owned_corrupt = (obj_type != ZF_OBJ_TYPE_HUD_TEXT ||
                                     bg_mode != ZF_BG_MODE_NO_CLEAR ||
                                     bg_color != ZF_PALETTE_TRANSPARENT) ? 1u : 0u;
                stage = ST_READ_LABEL_SLOT;
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_LABEL_SLOT) {
            if (reply.result == FX_OK && reply.bytes == 24u) {
                cur_label_len = rd_u32(reply.data + 0u);
                cur_label_buf = rd_u64(reply.data + 8u);
                cur_label_font = rd_u32(reply.data + 16u);
                if (ram_aligned_ok(cur_label_buf, 16u, 0u)) {
                    stage = ST_READ_LABEL_BUF;
                } else {
                    prepare_hide_if_needed();
                }
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_LABEL_BUF) {
            if (reply.result != FX_OK || reply.bytes != 8u) {
                stage = ST_IDLE;
            } else if (label_slot_owned_by_us(reply.data)) {
                stage = ST_READ_OSD_SHADOW_A;
            } else {
                prepare_hide_if_needed();
            }
        } else if (stage == ST_READ_OSD_SHADOW_A) {
            if (reply.result == FX_OK && reply.bytes == ZF_OSD_SHADOW_A_BYTES) {
                uint64_t h = fnv1a_u32(FNV1A_64_OFFSET, cur_layout_mode);
                h = fnv1a_u32(h, cur_applv_state);
                osd_sig_running = fnv1a_bytes(h, reply.data, ZF_OSD_LETTERBOX_BYTES);
                cur_live_prop230b = reply.data[ZF_OSD_LIVE_PROP230B_A_OFF];
                cur_live_exp_mode = reply.data[ZF_OSD_LIVE_EXP_MODE_A_OFF];
                cur_live_movie_byte = reply.data[ZF_OSD_LIVE_MOVIE_A_OFF];
                cur_movie_mode = (cur_live_movie_byte == 1u) ? 1u : 0u;
                stage = ST_READ_OSD_SHADOW_B;
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_OSD_SHADOW_B) {
            if (reply.result == FX_OK && reply.bytes == ZF_OSD_SHADOW_B_BYTES) {
                const uint8_t *d068 = reply.data + ZF_OSD_D068_HEAD_B_OFF;
                uint8_t d068_exp = d068[ZF_SHADOW_EXP_MODE_OFF];
                uint8_t d068_movie = d068[ZF_SHADOW_MOVIE_SEL_OFF];
                /* Detect stock 0x404344E0 shadow inversion (D068 := ~C9B0) using relative XORs
                 * only (never an absolute == 0xFF check), plus in-flight Photo <-> Video switches
                 * (C9B0[+0x20] != D068[+0x20] precedes 0x4041EAF4 pool teardown), capped at 20.
                 */
                int shadow_inv =
                    ((uint8_t)(d068_exp ^ cur_live_exp_mode) == 0xffu) ||
                    ((uint8_t)(d068_movie ^ cur_live_movie_byte) == 0xffu) ||
                    ((uint8_t)(d068[ZF_SHADOW_PROP230B_OFF] ^ cur_live_prop230b) == 0xffu) ||
                    (d068_movie != cur_live_movie_byte && (cur_live_movie_byte <= 1u && d068_movie <= 1u));
                if (shadow_inv && inv_defer_count < 20u) {
                    ++inv_defer_count;
                    pending_wipe_recovery = 1u;
                    next_poll_ms = time_ms + 33u;
                    stage = ST_IDLE;
                } else {
                    inv_defer_count = 0u;
                    cur_exp_mode = cur_live_exp_mode;
                    cur_movie_mode = (cur_live_movie_byte == 1u ||
                                      cur_layout_mode == ZF_APPLV_LAYOUT_MOVIE_REC) ? 1u : 0u;
                    uint64_t h = fnv1a_u8(osd_sig_running, reply.data[0]);       /* 0x0A0341CF4E State 3 flag */
                    h = fnv1a_u8(h, d068[ZF_SHADOW_PROP230B_OFF]);               /* +0x00 prop 0x230B */
                    h = fnv1a_u8(h, d068_exp);                                   /* +0x02 raw D068 exp mode (P0/S1/A2/M3/AUTO4) */
                    h = fnv1a_u8(h, cur_live_exp_mode);                          /* C9B0[+0x02] live exp mode */
                    h = fnv1a_u8(h, d068_movie);                                 /* +0x20 Photo/Movie */
                    h = fnv1a_u8(h, d068[ZF_SHADOW_POWER_SRC_OFF]);              /* +0x178 monitor/power */
                    h = fnv1a_u8(h, d068[ZF_SHADOW_DISP_INFO_OFF]);              /* +0x184 DISP / Info-Off */
                    h = fnv1a_u8(h, d068[ZF_SHADOW_BATT_BAR_OFF]);               /* +0x197 battery bar step */
                    h = fnv1a_u8(h, d068[ZF_SHADOW_USB_PD_OFF]);                 /* +0x198 USB-PD flag */
                    h = fnv1a_u8(h, d068[ZF_SHADOW_USB_PD_SUB1_OFF]);            /* +0x199 USB-PD sub 1 */
                    h = fnv1a_u8(h, d068[ZF_SHADOW_USB_PD_SUB2_OFF]);            /* +0x19A USB-PD sub 2 */
                    h = fnv1a_u8(h, d068[ZF_SHADOW_REC_BORDER_OFF]);             /* +0x1B6 REC border */
                    cur_osd_sig = fnv1a_u8(h, d068[ZF_SHADOW_BATT_WARN_OFF]);    /* +0x1E2 battery warn */
                    stage = ST_READ_EVF_BYTE;
                }
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_EVF_BYTE) {
            if (reply.result == FX_OK && reply.bytes == 1u) {
                cur_evf_byte = reply.data[0];
                stage = ST_READ_OUTPUT_BYTE;
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_OUTPUT_BYTE) {
            if (reply.result == FX_OK && reply.bytes == 1u) {
                cur_output_byte = reply.data[0];
                resolve_active_display_output();
                neighbor_cursor = 0u;
                cur_neighbor_count = 0u;
                stage = ST_SCAN_NEIGHBORS;
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_SCAN_NEIGHBORS) {
            const NeighborGroupSpec *ng = &NEIGHBOR_GROUPS[neighbor_cursor];
            uint32_t exp_bytes = ng->sub_count * ZF_BATTERY_SUB_STRIDE;
            if (reply.result == FX_OK && reply.bytes == exp_bytes) {
                uint32_t r_off = (cur_eff_out == 2u) ? ZF_SUB_RECT_EVF_OFF : ZF_SUB_RECT_LCD_HDMI_OFF;
                for (uint32_t s = 0u; s < ng->sub_count; ++s) {
                    const uint8_t *sub = reply.data + s * ZF_BATTERY_SUB_STRIDE;
                    uint8_t act = (sub[ZF_SUB_ACTIVE_OFF] == 1u) ? 1u : 0u;
                    if (act != 0u) {
                        uint16_t nx0 = rd_u16(sub + r_off + 0u);
                        uint16_t ny0 = rd_u16(sub + r_off + 2u);
                        uint16_t nx1 = rd_u16(sub + r_off + 4u);
                        uint16_t ny1 = rd_u16(sub + r_off + 6u);
                        add_neighbor_rect(nx0, ny0, nx1, ny1);
                        if ((neighbor_cursor == 2u || neighbor_cursor == 3u) &&
                            nx1 > nx0 && ny1 > ny0) {
                            conn_obs_until_ms = time_ms + CONN_HYSTERESIS_MS;
                            conn_obs_eff_out = cur_eff_out;
                            conn_obs_movie_mode = cur_movie_mode;
                            conn_obs_is_portrait = (cur_eff_out == 2u)
                                ? ((ny1 > 960u) ? 1u : 0u)
                                : ((ny1 > 480u) ? 1u : 0u);
                            conn_obs_rect[0] = nx0;
                            conn_obs_rect[1] = ny0;
                            conn_obs_rect[2] = nx1;
                            conn_obs_rect[3] = ny1;
                        }
                    }
                }
                ++neighbor_cursor;
                if (neighbor_cursor >= ZF_NEIGHBOR_GROUP_COUNT) {
                    widget_cursor = 0u;
                    stage = ST_SCAN_WIDGET;
                }
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_SCAN_WIDGET) {
            if (reply.result == FX_OK && reply.bytes == ZF_BATTERY_WIDGET_STRIDE) {
                const uint8_t *sub0 = reply.data + 0u * ZF_BATTERY_SUB_STRIDE;
                const uint8_t *sub2 = reply.data + 2u * ZF_BATTERY_SUB_STRIDE;
                const uint8_t *sub3 = reply.data + 3u * ZF_BATTERY_SUB_STRIDE;
                const uint8_t *sub4 = reply.data + 4u * ZF_BATTERY_SUB_STRIDE;
                cand_cont_ptr = rd_u64(sub0 + ZF_SUB_OBJECT_PTR_OFF);
                cand_bars_ptr = rd_u64(sub2 + ZF_SUB_OBJECT_PTR_OFF);
                cand_pd_ptr   = rd_u64(sub4 + ZF_SUB_OBJECT_PTR_OFF);
                cand_pd_active = (sub3[ZF_SUB_ACTIVE_OFF] == 1u || sub4[ZF_SUB_ACTIVE_OFF] == 1u) ? 1u : 0u;
                cand_bars_blinking = (sub2[ZF_SUB_ACTIVE_OFF] != 1u && sub2[ZF_SUB_BLINK_OFF] == 1u) ? 1u : 0u;
                uint32_t r_off = (cur_eff_out == 2u) ? ZF_SUB_RECT_EVF_OFF : ZF_SUB_RECT_LCD_HDMI_OFF;
                for (uint32_t i = 0u; i < 4u; ++i) {
                    cand_cont_lcd_rect[i] = rd_u16(sub0 + ZF_SUB_RECT_LCD_HDMI_OFF + i * 2u);
                    cand_cont_evf_rect[i] = rd_u16(sub0 + ZF_SUB_RECT_EVF_OFF + i * 2u);
                    cand_bars_sub_rect[i] = rd_u16(sub2 + r_off + i * 2u);
                }
                if ((sub2[ZF_SUB_ACTIVE_OFF] == 1u || sub2[ZF_SUB_BLINK_OFF] == 1u) &&
                    ram_aligned_ok(cand_bars_ptr, 104u, 7u) &&
                    ram_aligned_ok(cand_cont_ptr, 104u, 7u)) {
                    stage = ST_READ_BARS_OBJ;
                } else {
                    ++widget_cursor;
                    if (widget_cursor >= ZF_BATTERY_WIDGET_COUNT) {
                        prepare_hide_if_needed();
                    }
                }
            } else {
                stage = ST_IDLE;
            }
        } else if (stage == ST_READ_BARS_OBJ) {
            int ok = 0;
            if (reply.result == FX_OK && reply.bytes == 104u) {
                uint16_t obj_type = rd_u16(reply.data + ZF_OBJ_TYPE_OFF);
                uint32_t asset_id = rd_u32(reply.data + ZF_OBJ_ASSET_ID_OFF);
                uint8_t  vis      = reply.data[ZF_OBJ_VISIBLE_OFF];
                if ((vis != 0u || cand_bars_blinking != 0u) &&
                    obj_type == 4u &&
                    zf_is_battery_bar_icon(asset_id)) {
                    extract_obj_rect(reply.data, cand_bars_sub_rect, cand_bars_rect);
                    ok = 1;
                }
            }
            if (ok) {
                cand_pd_rect_valid = 0u;
                if (cand_pd_active && ram_aligned_ok(cand_pd_ptr, 72u, 7u)) {
                    stage = ST_READ_PD_OBJ;
                } else {
                    stage = ST_READ_CONT_OBJ;
                }
            } else {
                ++widget_cursor;
                if (widget_cursor >= ZF_BATTERY_WIDGET_COUNT) {
                    prepare_hide_if_needed();
                } else {
                    stage = ST_SCAN_WIDGET;
                }
            }
        } else if (stage == ST_READ_PD_OBJ) {
            if (reply.result == FX_OK && reply.bytes == 72u &&
                reply.data[ZF_OBJ_VISIBLE_OFF] != 0u) {
                uint16_t px0 = rd_u16(reply.data + ZF_OBJ_RECT_OFF + 0u);
                uint16_t py0 = rd_u16(reply.data + ZF_OBJ_RECT_OFF + 2u);
                uint16_t px1 = rd_u16(reply.data + ZF_OBJ_RECT_OFF + 4u);
                uint16_t py1 = rd_u16(reply.data + ZF_OBJ_RECT_OFF + 6u);
                if (px1 > px0 && py1 > py0 &&
                    (uint32_t)(px1 - px0) <= 64u && (uint32_t)(py1 - py0) <= 96u) {
                    cand_pd_rect[0] = px0;
                    cand_pd_rect[1] = py0;
                    cand_pd_rect[2] = px1;
                    cand_pd_rect[3] = py1;
                    cand_pd_rect_valid = 1u;
                }
            }
            stage = ST_READ_CONT_OBJ;
        } else if (stage == ST_READ_CONT_OBJ) {
            int valid_geom = 0;
            if (reply.result == FX_OK && reply.bytes == 104u &&
                (reply.data[ZF_OBJ_VISIBLE_OFF] != 0u || cand_bars_blinking != 0u)) {
                uint64_t cont_parent = rd_u64(reply.data + ZF_OBJ_PARENT_OFF);
                if (ram_aligned_ok(cont_parent, 280u, 7u)) {
                    const uint16_t *pref_sub = (cur_eff_out == 2u) ? cand_cont_evf_rect : cand_cont_lcd_rect;
                    uint16_t rx0, ry0, rx1, ry1;
                    uint16_t bars_only_x0, bars_only_x1;
                    uint32_t from_cont = 0u;
                    if (rect_compatible_with_sub(cand_bars_rect, pref_sub)) {
                        rx0 = cand_bars_rect[0];
                        ry0 = cand_bars_rect[1];
                        rx1 = cand_bars_rect[2];
                        ry1 = cand_bars_rect[3];
                        bars_only_x0 = rx0;
                        bars_only_x1 = rx1;
                        if (cand_pd_rect_valid && rect_compatible_with_sub(cand_pd_rect, pref_sub)) {
                            if (cand_pd_rect[0] < rx0) rx0 = cand_pd_rect[0];
                            if (cand_pd_rect[1] < ry0) ry0 = cand_pd_rect[1];
                            if (cand_pd_rect[2] > rx1) rx1 = cand_pd_rect[2];
                            if (cand_pd_rect[3] > ry1) ry1 = cand_pd_rect[3];
                        } else {
                            cand_pd_rect_valid = 0u;
                            if (cand_pd_active && pref_sub[2] > pref_sub[0] && pref_sub[0] < rx0) {
                                rx0 = pref_sub[0];
                            }
                        }
                    } else {
                        cand_pd_rect_valid = 0u;
                        if (pref_sub[2] > pref_sub[0] && pref_sub[3] > pref_sub[1]) {
                            rx0 = pref_sub[0];
                            ry0 = pref_sub[1];
                            rx1 = pref_sub[2];
                            ry1 = pref_sub[3];
                        } else {
                            uint16_t cont_rect[4];
                            extract_obj_rect(reply.data, pref_sub, cont_rect);
                            rx0 = cont_rect[0];
                            ry0 = cont_rect[1];
                            rx1 = cont_rect[2];
                            ry1 = cont_rect[3];
                        }
                        bars_only_x0 = rx0;
                        bars_only_x1 = rx1;
                        from_cont = 1u;
                    }
                    if (rx1 > rx0 && ry1 > ry0) {
                        uint32_t bw = (uint32_t)rx1 - (uint32_t)rx0;
                        uint32_t bh = (uint32_t)ry1 - (uint32_t)ry0;
                        if (bw >= 12u && bw <= 160u && bh >= 12u && bh <= 96u) {
                            icon_found = 1u;
                            icon_pd_active = cand_pd_active;
                            icon_from_container = from_cont;
                            active_widget_id = 0x15u + widget_cursor;
                            active_surface = cur_resolved_surface;
                            active_bars_ptr = cand_bars_ptr;
                            icon_rect[0] = rx0;
                            icon_rect[1] = ry0;
                            icon_rect[2] = rx1;
                            icon_rect[3] = ry1;
                            icon_bars_only_x[0] = bars_only_x0;
                            icon_bars_only_x[1] = bars_only_x1;
                            valid_geom = 1;
                        }
                    }
                }
            }
            if (valid_geom) {
                compute_expeed7_target_state(time_ms);
                uint16_t cached_w = lookup_measured_width(target_font, target_text);
                if (cached_w != 0u) {
                    finalize_target_rect(cached_w);
                    prepare_apply_or_idle();
                } else {
                    prepare_measure_sequence();
                }
            } else {
                ++widget_cursor;
                if (widget_cursor >= ZF_BATTERY_WIDGET_COUNT) {
                    prepare_hide_if_needed();
                } else {
                    stage = ST_SCAN_WIDGET;
                }
            }
        } else if (stage == ST_WRITE_SCRATCH) {
            if (reply.result != FX_OK) {
                pending_apply = 0u;
                stage = ST_IDLE;
            } else {
                stage = ST_POST_UI_OP;
            }
        } else if (stage == ST_POST_UI_OP) {
            if (reply.result != FX_OK) {
                uint32_t was_hide = (pending_apply == 2u) ? 1u : 0u;
                pending_apply = 0u;
                if (stopping && (was_hide || stop_hide_attempted)) finish_stop_or_restore();
                else                                               stage = ST_IDLE;
            } else {
                ui_ticket = reply.value[0];
                stage = ST_FETCH_UI_OP;
            }
        } else if (stage == ST_FETCH_UI_OP) {
            if (reply.result == FX_BUSY) {
                /* Still queued/running on original.ui; FX_BUSY paces one tick. */
            } else if (reply.result != FX_OK || reply.value[1] != FX_OK) {
                uint32_t was_hide = (pending_apply == 2u) ? 1u : 0u;
                pending_apply = 0u;
                if (stopping && (was_hide || stop_hide_attempted)) finish_stop_or_restore();
                else                                               stage = ST_IDLE;
            } else {
                UiMicroOp *done_op = &ui_ops[ui_op_index];
                if (done_op->kind == UOP_ALLOC_SLOT) {
                    uint64_t alloc_obj = reply.value[2];
                    if (!ram_aligned_ok(alloc_obj, 280u, 7u)) {
                        pending_apply = 0u;
                        stage = ST_IDLE;
                        return 0;
                    }
                    owned_obj = alloc_obj;
                    owned_pool = cur_pool_ptr;
                    owned_surf_mask = 0u;
                    applied_surface = target_surface;
                } else if (done_op->kind == UOP_INIT_TEXT_OBJ) {
                    cur_owned_corrupt = 0u;
                    hud_visible = 0u;
                    cur_owned_vis = 0u;
                } else if (done_op->kind == UOP_SURFACE_INSERT) {
                    owned_surf_mask |= surface_mask_bit(done_op->args[0]);
                } else if (done_op->kind == UOP_SET_BOUNDS && done_op->args[1] == el1_buf_addr) {
                    for (uint32_t i = 0u; i < 4u; ++i) applied_rect[i] = target_rect[i];
                } else if (done_op->kind == UOP_SET_FG_COLOR) {
                    applied_palette = (uint32_t)done_op->args[1];
                } else if (done_op->kind == UOP_SET_PARENT) {
                    cur_owned_parent = done_op->args[1];
                    applied_surface = done_op->args[1];
                } else if (done_op->kind == UOP_SET_VISIBLE) {
                    if (done_op->args[1] != 0u) {
                        hud_visible = 1u;
                        cur_owned_vis = 1u;
                    } else {
                        hud_visible = 0u;
                        cur_owned_vis = 0u;
                    }
                } else if (done_op->kind == UOP_APPLV_REDRAW) {
                    hud_visible = 0u;
                    clear_canvas_painted_all();
                } else if (done_op->kind == UOP_SURF_RENDER) {
                    CanvasPaintedState *cp = &canvas_painted[surface_slot_index(done_op->args[0])];
                    cp->painted = 1u;
                    for (uint32_t i = 0u; i < 4u; ++i) cp->rect[i] = target_rect[i];
                    cp->font = target_font;
                    copy_str(cp->text, (uint32_t)sizeof(cp->text), target_text);
                    cp->text_len = target_text_len;
                    cp->palette = target_palette;
                    cp->osd_sig = cur_osd_sig;
                } else if (done_op->kind == UOP_LOAD_ASCII_SLOT) {
                    owned_font = target_font;
                    copy_str(owned_text, sizeof(owned_text), target_text);
                    owned_text_len = target_text_len;
                    owned_label_buf = cur_label_buf;
                    cur_label_empty = 0u;
                }
                ++ui_op_index;
                if (ui_op_index < ui_op_count) {
                    stage = ST_POST_UI_OP;
                } else if (pending_apply == 3u) {
                    pending_apply = 0u;
                    stage = ST_READ_MEASURED;
                } else {
                    if (pending_apply == 1u) {
                        hud_visible = 1u;
                        cur_owned_vis = 1u;
                        cur_owned_parent = target_surface;
                        applied_surface = target_surface;
                        applied_palette = target_palette;
                        applied_osd_sig = cur_osd_sig;
                        pending_wipe_recovery = 0u;
                        for (uint32_t i = 0u; i < 4u; ++i) applied_rect[i] = target_rect[i];
                        last_live_widget_id = active_widget_id;
                        last_live_x = target_rect[0];
                        last_live_y = target_rect[1];
                        last_live_w = (target_rect[2] > target_rect[0]) ?
                                      (uint16_t)(target_rect[2] - target_rect[0]) : 0u;
                    } else if (pending_apply == 2u) {
                        hud_visible = 0u;
                        cur_owned_vis = 0u;
                    }
                    pending_apply = 0u;
                    if (stopping) {
                        if (port_hook_installed && mach_handle != 0u) {
                            restore_port_then(ST_IDLE);
                        } else if (owned_obj != 0u && (hud_visible || cur_owned_vis != 0u) && !stop_hide_attempted) {
                            slot_verified = 1u;
                            lv_verified = 0u;
                            prepare_hide_if_needed();
                        } else {
                            finish_stop_or_restore();
                        }
                        if (stage == ST_STOPPED) return 0;
                    } else {
                        uint64_t want_mb = (hud_visible && owned_obj != 0u) ? owned_obj : 0u;
                        char next_stat[48];
                        build_status_value(next_stat, (uint32_t)sizeof(next_stat));
                        if (ui_available && !str_eq(next_stat, last_status_value, 48u)) {
                            sync_mailbox_then(want_mb, ST_UPDATE_STATUS);
                        } else {
                            sync_mailbox_then(want_mb, ST_IDLE);
                        }
                    }
                }
            }
        } else if (stage == ST_WRITE_ANCHOR) {
            if (reply.result == FX_OK) {
                anchor_armed_val = anchor_target_val;
                if (mailbox_armed_val != mailbox_target_val ||
                    mailbox_next_stage == ST_INSTALL_PORT_HOOK) {
                    stage = ST_WRITE_MAILBOX;
                } else {
                    stage = mailbox_next_stage;
                }
            } else if (mailbox_next_stage == ST_INSTALL_PORT_HOOK) {
                /* Fail closed: never install port hook if pre-zeroing anchor failed. */
                stage = ST_UI_QUERY;
            } else {
                stage = mailbox_next_stage;
            }
        } else if (stage == ST_WRITE_MAILBOX) {
            if (reply.result == FX_OK) {
                mailbox_armed_val = mailbox_target_val;
                stage = mailbox_next_stage;
            } else if (mailbox_next_stage == ST_INSTALL_PORT_HOOK) {
                /* Fail closed: never install port hook if pre-zeroing mailbox failed. */
                stage = ST_UI_QUERY;
            } else if (mailbox_target_val == 0u &&
                       (mailbox_next_stage == ST_WRITE_SCRATCH || mailbox_next_stage == ST_POST_UI_OP)) {
                /* Fail closed: never mutate/hide owned_obj while the stub mailbox may still be armed. */
                pending_apply = 0u;
                stage = ST_IDLE;
            } else {
                stage = mailbox_next_stage;
            }
        } else if (stage == ST_RESTORE_PORT_HOOK) {
            if (reply.result == FX_OK || ++restore_port_tries >= RESTORE_PORT_MAX_TRIES) {
                port_hook_installed = 0u;
                stage = restore_next_stage;
                if (stage == ST_STOPPED || stage == ST_DISABLED) return 0;
            }
        } else if (stage == ST_READ_MEASURED) {
            uint32_t fallback_w = (target_text_len * target_font_h) / 2u + 6u;
            uint16_t valid_w = (uint16_t)fallback_w;
            int measured_ok = 0;
            if (reply.result == FX_OK && reply.bytes == 4u) {
                uint16_t mw = rd_u16(reply.data + 0u);
                if (mw >= 8u && mw <= 140u) {
                    valid_w = mw;
                    measured_ok = 1;
                }
            }
            if (measured_ok) {
                store_measured_width(target_font, target_text, valid_w);
            }
            finalize_target_rect(valid_w);
            prepare_apply_or_idle();
        } else if (stage == ST_UPDATE_STATUS) {
            stage = ST_IDLE;
        }
    }

    if (stage == ST_STOPPED || stage == ST_DISABLED) return 0;
    /* A user change reached idle (switch + status republished): remember it (new .SEL), then refresh the status row. */
    if (stage == ST_IDLE && sel_save_pending && !stopping && !client.pending) {
        startup_done = 1u;
        char t[ZF_SEL_TEXT_CAP];
        uint32_t n = sel_format(t, (uint32_t)sizeof(t));
        sel_save_pending = 0u;
        zf_sel_begin_save(&sel, t, n);
        stage = ST_SEL_SAVE;
    }
    if (stopping && !startup_done && stage != ST_RESTORE_PORT_HOOK &&
        !(stage == ST_WRITE_MAILBOX && mailbox_next_stage == ST_RESTORE_PORT_HOOK)) {
        finish_stop_or_restore();
        if (stage == ST_STOPPED) return 0;
    }

    /* If STOP arrived after pool-slot verification (mid-widget-scan), pivot immediately. */
    if (stopping && pending_apply != 2u && stage >= ST_READ_OWNED_OBJ && stage < ST_WRITE_SCRATCH) {
        prepare_hide_if_needed();
        if (stage == ST_STOPPED) return 0;
    }

    /* 2. Kick off a new poll cycle when waking from ST_IDLE. */
    if (stage == ST_IDLE) {
        startup_done = 1u;
        if (stopping) {
            reset_poll_cycle_flags();
            if (port_hook_installed && mach_handle != 0u) {
                restore_port_then(ST_IDLE);
            } else if (owned_obj != 0u && (hud_visible || cur_owned_vis != 0u) && !stop_hide_attempted) {
                stage = ST_READ_VIEW_PTR;
            } else {
                finish_stop_or_restore();
                if (stage == ST_STOPPED) return 0;
            }
        } else if (time_ms < next_poll_ms && api->event != FX_EVENT_ACTION) {
            return 0;
        } else {
            next_poll_ms = time_ms + POLL_PERIOD_MS;
            reset_poll_cycle_flags();
            if (ui_available) {
                stage = ST_POLL_EVENTS;
            } else if (enabled && (battery_pct == BATTERY_UNKNOWN || time_ms >= next_sample_ms)) {
                stage = ST_SAMPLE_1;
            } else if (enabled || (owned_obj != 0u && (hud_visible || cur_owned_vis != 0u))) {
                stage = ST_READ_VIEW_PTR;
            } else {
                return 0;
            }
        }
    }

    if (stage == ST_IDLE) return 0;

    FxResult sub = submit_stage_request(api);
    if (sub != FX_OK && stage == ST_SEL_LOAD) {   /* no card.files request possible: defaults, go on */
        sel.op = ZF_SEL_OP_IDLE;
        stage = ST_DECL_RAM;
        return 0;
    }
    if (sub != FX_OK && stage == ST_SEL_SAVE) {
        sel.op = ZF_SEL_OP_IDLE;
        sel.save_state = ZF_SEL_SAVE_ERR;
        stage = stopping ? ST_IDLE : (ui_available ? ST_UPDATE_STATUS : ST_IDLE);
        return 0;
    }
    if (sub != FX_OK) {
        if (!startup_done) {
            fail_startup_or_disable();
        } else if (stage == ST_RESTORE_PORT_HOOK) {
            if (++restore_port_tries >= RESTORE_PORT_MAX_TRIES) {
                port_hook_installed = 0u;
                stage = restore_next_stage;
            }
        } else {
            uint32_t was_hide = (pending_apply == 2u) ? 1u : 0u;
            pending_apply = 0u;
            if (stopping && (was_hide || stop_hide_attempted)) finish_stop_or_restore();
            else                                               stage = ST_IDLE;
        }
    }
    return 0;
}
