/* zf-crop.wlm -- APS-H (HX) and 2.0X (2X) still photo crop modes
 * for Nikon Zf C 3.01 (Fenestra v0.1.0+ / link81).
 *
 * Features:
 *   - Slot 3 (HX / APS-H, 1.30x, 3:2): 4656x3104 L / 3488x2328 M / 2320x1552 S (RAW 4672x3120)
 *   - Slot 2 (2X / 2.0X,  2.00x, 3:2): 3024x2016 L / 2256x1504 M / 1504x1008 S (RAW 3040x2032)
 *   - Full RAW (.NEF), SDR JPEG, 10-bit HLG HEIF, Photo Live View (LCD/EVF/HDMI), 273/299-pt AF,
 *     5-axis IBIS + Focus-Point VR, 3:2 Playback, 6-row native Page 43 menu, 6-option i-menu bar
 *     & Fn/Info quick-area, 29-language L/M/S labels, clean-room HX/2X PNG badges, and DX alert.
 *   - Coexists cleanly with zf-burst (dynamic B-chaining on 0x40338A1C / 0x40338AEC) and
 *     zf-topscreen (cave 0x41280000..0x4128BFFF with 4 KiB guard page at 0x4127F000).
 *   - 4-layer SNOR_USER / NCSET013.BIN boot-loop safety: parks 0x07000500 -> 0 (FX) on SYSCTL
 *     0x08/0x18 shutdown/sleep, clamps NCSET saves, persists user selection in /FENESTRA/zfcp.sel,
 *     and restores every patched instruction & RW .data table verbatim on "Off (stock)" or STOP.
 */
#include "fenestra_sdk.h"
#include "fenestra_machine.h"
#include "fenestra_translation.h"
#include "fenestra_resources.h"

#include "payload/zf_c301.h"
#include "payload/zfcp_state.h"
#include "icons_png.h"
#include "zf_crop_payload.h"

#define DRAM_MIN        UINT64_C(0x0a00000000)
#define DRAM_MAX        UINT64_C(0x0a40000000)
#define PA_MASK         UINT64_C(0x0000fffffffff000)
#define SEL_FILE        "zfcp.sel"
#define SEL_DIR         "A:\\FENESTRA\\"
#define PATH_BYTES      64u
#define SEL_BUF_CAP     64u
#define UPLOAD_CHUNK    512u
#define POLL_EVERY      4u
#define ICON_DEFER_POLLS 4u
#define NPRE            6u
#define NBUSY           6u
#define NAREAS          6u

static const uint64_t k_busy_va[NBUSY] = {
    ZF_BUSY_SHUTTER_FSM_VA,
    ZF_BUSY_OUTSTANDING_VA,
    ZF_BUSY_WRITER_JOB_VA,
    ZF_BUSY_S1_HALF_VA,
    ZF_BUSY_MOVIE_WORK_VA,
    ZF_BUSY_CAPTURE_WK_VA,
};
static const uint32_t k_busy_sz[NBUSY] = { 4u, 4u, 8u, 1u, 4u, 4u };

enum {
    UI_PAGE = 1u, UI_ENABLE, UI_AREA, UI_RESET, UI_STATUS,
    UI_LAST = UI_STATUS
};

static const uint64_t k_pre_va[NPRE] = {
    UINT64_C(0x403f6118), UINT64_C(0x403f611c),
    UINT64_C(0x402e6b78), UINT64_C(0x402e6ba0),
    UINT64_C(0x40e9f68c), UINT64_C(0x40e9f690),
};
static const uint32_t k_pre_val[NPRE] = {
    0x1432af0fu, 0x1432afd0u,
    0xf81e0ff4u, 0x941799b8u,
    0x7100211fu, 0x1a8883e0u,
};

/* UI_AREA choice order matching native Page 43 */
static const uint32_t k_area_slots[NAREAS] = {
    ZFCP_SLOT_FX, ZFCP_SLOT_HX, ZFCP_SLOT_DX, ZFCP_SLOT_MX,
    ZFCP_SLOT_1_1, ZFCP_SLOT_16_9,
};
static const char k_area_label[NAREAS][28] = {
    "FX (36x24)",
    "APS-H (HX, 1.3x)",
    "DX (24x16)",
    "2.0X (18x12)",
    "1:1 (24x24)",
    "16:9 (36x20)",
};
static const char k_en_label[2][28] = {
    "Off (stock)",
    "On (APS-H, 2.0X)",
};

static const uint32_t k_png_len[9] = {
    ZFCP_PNG_MENU_36X36_HX_BYTES, ZFCP_PNG_MENU_36X36_MX_BYTES, ZFCP_PNG_MENU_36X36_CX_BYTES,
    ZFCP_PNG_LV_36X32_HX_BYTES,   ZFCP_PNG_LV_36X32_MX_BYTES,   ZFCP_PNG_LV_36X32_CX_BYTES,
    ZFCP_PNG_PB_28X28_HX_BYTES,   ZFCP_PNG_PB_28X28_MX_BYTES,   ZFCP_PNG_PB_28X28_CX_BYTES,
};

static const uint8_t *png_blob(uint32_t i) {
    switch (i) {
    case 0u: return zfcp_png_menu_36x36_hx;
    case 1u: return zfcp_png_menu_36x36_mx;
    case 2u: return zfcp_png_menu_36x36_cx;
    case 3u: return zfcp_png_lv_36x32_hx;
    case 4u: return zfcp_png_lv_36x32_mx;
    case 5u: return zfcp_png_lv_36x32_cx;
    case 6u: return zfcp_png_pb_28x28_hx;
    case 7u: return zfcp_png_pb_28x28_mx;
    default: return zfcp_png_pb_28x28_cx;
    }
}

enum {
    ST_OPEN_MACH = 0u, ST_PRE,
    ST_DECL_GET, ST_OPEN_GET, ST_DECL_SET, ST_OPEN_SET,
    ST_OPEN_TRANS,
    ST_CAVE_XL, ST_CAVE_XLW,
    ST_TH_XL, ST_TH_XLW, ST_TH_RD,
    ST_CAVE_HDR0, ST_CAVE_HDR1, ST_REUSE_CHK,
    ST_OPEN_FILES, ST_OPEN_MEM, ST_ALLOC_PATH, ST_PATH_MAIN, ST_DECL_RM, ST_OPEN_RM,
    ST_ALLOC_STATE, ST_COPY_PNG, ST_COPY_ICONS, ST_WRITE_HDR,
    ST_DECL_PTAB, ST_OPEN_PTAB, ST_UP_PTAB, ST_CLEAN_STATE,
    ST_DECL_CAVE, ST_OPEN_CAVE, ST_UP_CAVE, ST_PATCH_ST_PTR, ST_CLEAN_CAVE, ST_SYNC_CAVE,
    ST_DECL_INIT, ST_OPEN_INIT, ST_DECL_REST, ST_OPEN_REST,
    ST_DECL_PATCH, ST_OPEN_PATCH, ST_DECL_UNPATCH, ST_OPEN_UNPATCH,
    ST_MAIN_OPEN, ST_MAIN_READ, ST_MAIN_CLOSE,
    /* Composite busy guard (2 consecutive all-zero sweeps before arm/disarm) */
    ST_BUSY_CHK,
    /* Apply / enable flow (single-call EL1 batch .text patching + LV re-plan) */
    ST_APPLY_INIT, ST_APPLY_EN_W, ST_APPLY_EN_C, ST_APPLY_PATCH,
    ST_APPLY_SET_AREA, ST_APPLY_LV_CHK, ST_APPLY_LV_REPLAN,
    /* Disable / Off (stock) / STOP flow (park FX -> 0x1F24 async drain -> batch unpatch -> restore) */
    ST_DIS_READ_AREA, ST_DIS_PARK_FX, ST_DIS_DRAIN_1F24,
    ST_DIS_EN_W, ST_DIS_EN_C, ST_DIS_UNPATCH, ST_DIS_RESTORE,
    /* UI & Poll */
    ST_UI_QUERY, ST_UI_ITEM, ST_IDLE,
    ST_POLL_AREA, ST_POLL_SEQ, ST_POLL_SET_AREA,
    ST_POLL_CH_RD, ST_POLL_CH_SET, ST_POLL_CH_SAV, ST_POLL_CH_CLN, ST_POLL_CH_W, ST_POLL_CH_WC, ST_POLL_CH_WS,
    /* .sel save */
    ST_SAVE_RM, ST_SAVE_OPEN, ST_SAVE_WRITE, ST_SAVE_CLOSE,
    ST_STOP_CLOSE_FILE, ST_DONE,
};

static FxSdkClient client;
static uint32_t stage, stopping, pre_i, idx, up_off, ui_caps, ui_i, idle;
static uint32_t pre_ok, crop_ok, caves_ready, reuse_state, have_main;
static uint32_t busy_i, busy_pass, busy_tries, busy_want_arm;
static uint32_t drain_i, drain_ok;
static uint32_t mod_on = 1u;          /* persistent e=<0|1> (default On) */
static uint32_t saved_area = 0u;      /* persistent a=<0..8> (default FX) */
static uint32_t live_area = 0u;       /* last polled DS 0x07000500 */
static uint32_t want_area = 0xffffffffu;
static uint32_t armed = 0u;           /* 1 while EL1 tables & .text hooks are live */
static uint32_t want_sync = 0u;       /* 1 when mod_on changed and needs apply/disable */
static uint32_t last_save_seq = 0u;
static uint32_t refresh_ui = 0u, save_pending = 0u, save_tries = 0u;
static uint32_t shown_sig = 0xffffffffu;
static const char *err_msg = 0;

static uint64_t mach_h, trans_h, files_h, file_h, mem_h;
static uint64_t get_h, set_h, rm_h, cave_h, ptab_h, init_h, rest_h, patch_h, unpatch_h;
static uint64_t path_buf, path_addr, state_buf, state_addr;
static uint64_t cave_pa, probe_pa, cave_hdr0;

static uint64_t text_pa[ZFCP_TEXT_PATCH_COUNT];
static uint32_t text_saved[ZFCP_TEXT_PATCH_COUNT];
static uint32_t text_cur[ZFCP_TEXT_PATCH_COUNT];
static uint64_t chain_targets[3]; /* [0]=icon_idx, [1]=icon_val, [2]=menu_text */
static uint32_t chain_hook_idx[2] = { 0xffffffffu, 0xffffffffu }; /* [0]=0x40338a1c, [1]=0x40338aec */
static uint32_t cwatch_k = 0u;
static uint32_t icon_defer = 0u;
static struct zfcp_icon_desc icon_stage[9];
static uint32_t png_off[9];

struct ptab_blob {
    uint32_t patch_count;
    uint32_t defer_idx0;
    uint32_t defer_idx1;
    uint32_t pad_patch;
    struct zfcp_patch_rec patches[ZFCP_TEXT_PATCH_COUNT];
};
static struct ptab_blob ptab_stage;

/* ---- Pure helpers */
static void zero_mem(void *p, uint32_t n) {
    for (uint32_t i = 0u; i < n; ++i) ((uint8_t *)p)[i] = 0u;
}

static void copy_str(char *d, uint32_t cap, const char *s) {
    uint32_t i = 0u;
    if (!cap) return;
    while (s && s[i] && i + 1u < cap) { d[i] = s[i]; ++i; }
    d[i] = '\0';
}

static uint32_t put_str(char *d, uint32_t p, uint32_t cap, const char *s) {
    while (s && *s && p + 1u < cap) d[p++] = *s++;
    if (p < cap) d[p] = '\0';
    return p;
}

static uint32_t sel_path(char *d, uint32_t cap, const char *name) {
    return put_str(d, put_str(d, 0u, cap, SEL_DIR), cap, name) + 1u;
}

static int is_custom_slot(uint32_t a) {
    return a == ZFCP_SLOT_MX || a == ZFCP_SLOT_HX;
}

static int is_valid_area(uint32_t a) {
    for (uint32_t i = 0u; i < NAREAS; ++i) if (k_area_slots[i] == a) return 1;
    return 0;
}

static uint32_t area_to_choice(uint32_t a) {
    for (uint32_t i = 0u; i < NAREAS; ++i) if (k_area_slots[i] == a) return i;
    return 0u;
}

static int pa_of(const FxServiceReply *rp, uint64_t va, uint64_t *out) {
    if (rp->result != FX_OK) return 0;
    const uint64_t par = rp->value[0];
    if (par == UINT64_MAX || (par & 1u)) return 0;
    const uint64_t pa = (par & PA_MASK) | (va & UINT64_C(0xfff));
    if (pa < DRAM_MIN || pa >= DRAM_MAX - 0x1000u) return 0;
    *out = pa;
    return 1;
}

static uint64_t decode_b_target(uint64_t pc, uint32_t insn) {
    int32_t imm26 = (int32_t)(insn << 6) >> 6;
    return (uint64_t)((int64_t)pc + (int64_t)imm26 * 4);
}

static int text_word_accept(uint32_t i, uint32_t w) {
    if (w == zfcp_text_orig[i] || w == zfcp_text_new[i]) return 1;
    if (zfcp_text_flags[i] == ZFCP_PF_CHAIN_B && (w & 0xfc000000u) == 0x14000000u) return 1;
    return 0;
}

static uint32_t sel_format(char *t, uint32_t cap) {
    uint32_t p = put_str(t, 0u, cap, "zf-crop e=");
    if (p + 1u < cap) t[p++] = (char)('0' + (mod_on ? 1u : 0u));
    p = put_str(t, p, cap, " a=");
    const uint32_t a = (mod_on && is_valid_area(saved_area)) ? saved_area : 0u;
    if (p + 1u < cap) t[p++] = (char)('0' + a);
    p = put_str(t, p, cap, "\n");
    return p;
}

static int sel_parse(const uint8_t *b, uint32_t n) {
    static const char tag[] = "zf-crop";
    for (uint32_t i = 0u; i + 1u < sizeof(tag); ++i) {
        if (i >= n || b[i] != (uint8_t)tag[i]) return 0;
    }
    int got_e = 0;
    uint32_t e = 1u, a = 0u;
    for (uint32_t i = sizeof(tag) - 1u; i + 2u < n; ++i) {
        if (b[i] == 'e' && b[i + 1u] == '=' && (b[i + 2u] == '0' || b[i + 2u] == '1')) {
            e = (uint32_t)(b[i + 2u] - '0');
            got_e = 1;
        } else if (b[i] == 'a' && b[i + 1u] == '=' && b[i + 2u] >= '0' && b[i + 2u] <= '8') {
            uint32_t cand = (uint32_t)(b[i + 2u] - '0');
            if (is_valid_area(cand)) a = cand;
        }
    }
    if (!got_e) return 0;
    mod_on = e;
    saved_area = e ? a : 0u;
    return 1;
}

static void build_icon_stage(void) {
    uint32_t off = 0u;
    for (uint32_t i = 0u; i < 9u; ++i) {
        png_off[i] = off;
        icon_stage[i].flags = 0x0100u;
        icon_stage[i].pad = 0u;
        icon_stage[i].bytes = k_png_len[i];
        icon_stage[i].va = state_addr + (uint64_t)offsetof(struct zfcp_state, png) + off;
        off = (off + k_png_len[i] + 7u) & ~7u;
    }
}

/* ---- SDK request wrappers */
static FxResult mach(const FxServiceModule *api, uint32_t op, uint64_t addr, uint64_t val, uint32_t bytes) {
    FxMachineRequest r = { .address = addr, .value = val, .bytes = bytes };
    return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_h, op, 0u, &r, (uint32_t)sizeof(r));
}

static FxResult mach_read(const FxServiceModule *api, uint64_t addr, uint32_t bytes) {
    return mach(api, FX_MACHINE_READ, addr, 0u, bytes);
}

static FxResult call2(const FxServiceModule *api, uint64_t h, uint64_t a0, uint64_t a1) {
    uint64_t args[8] = { a0, a1, 0u, 0u, 0u, 0u, 0u, 0u };
    return fx_sdk_platform(&client, api, FX_BIND_CALL, h, 0u, 0u, args, (uint32_t)sizeof(args));
}

static FxResult translate(const FxServiceModule *api, uint64_t va, uint32_t op) {
    return call2(api, trans_h, va, op);
}

static FxResult declare_fn(const FxServiceModule *api, const char *name, uint64_t addr) {
    FxBindingInfo bi;
    zero_mem(&bi, (uint32_t)sizeof(bi));
    copy_str(bi.name, (uint32_t)sizeof(bi.name), name);
    bi.kind = FX_BIND_FUNCTION;
    bi.abi = FX_CALL_U64_8;
    bi.version = 1u;
    bi.flags = FX_BIND_ESCAPE;
    bi.capabilities = FX_SDK_NATIVE;
    bi.address = addr;
    return fx_sdk_platform(&client, api, FX_BIND_DECLARE, 0u, 0u, 0u, &bi, (uint32_t)sizeof(bi));
}

static FxResult declare_table(const FxServiceModule *api, const char *name, uint64_t addr, uint32_t bytes) {
    FxBindingInfo bi;
    zero_mem(&bi, (uint32_t)sizeof(bi));
    copy_str(bi.name, (uint32_t)sizeof(bi.name), name);
    bi.kind = FX_BIND_TABLE;
    bi.abi = FX_CALL_BYTES;
    bi.version = 1u;
    bi.flags = FX_BIND_READ | FX_BIND_WRITE;
    bi.capabilities = FX_SDK_NATIVE;
    bi.bytes = bytes;
    bi.address = addr;
    return fx_sdk_platform(&client, api, FX_BIND_DECLARE, 0u, 0u, 0u, &bi, (uint32_t)sizeof(bi));
}

static FxResult file_op(const FxServiceModule *api, uint32_t op, uint32_t mode, const char *name,
                        uint64_t handle, uint32_t bytes, const char *tail, uint32_t tail_n) {
    uint8_t pkt[sizeof(FxFileRequest) + SEL_BUF_CAP];
    FxFileRequest fr;
    zero_mem(&fr, (uint32_t)sizeof(fr));
    fr.mode = mode; fr.handle = handle; fr.bytes = bytes;
    if (name) copy_str(fr.name, (uint32_t)sizeof(fr.name), name);
    if (tail_n > SEL_BUF_CAP) tail_n = SEL_BUF_CAP;
    for (uint32_t i = 0u; i < sizeof(fr); ++i) pkt[i] = ((const uint8_t *)&fr)[i];
    for (uint32_t i = 0u; i < tail_n; ++i) pkt[sizeof(fr) + i] = (uint8_t)tail[i];
    return fx_sdk_platform(&client, api, FX_BIND_CALL, files_h, op, 0u, pkt, (uint32_t)sizeof(fr) + tail_n);
}

static FxResult path_write(const FxServiceModule *api, const char *s, uint32_t n) {
    uint8_t pkt[sizeof(FxMemoryRequest) + PATH_BYTES];
    FxMemoryRequest mr = { .handle = path_buf, .offset = 0u, .bytes = n };
    for (uint32_t i = 0u; i < sizeof(mr); ++i) pkt[i] = ((const uint8_t *)&mr)[i];
    for (uint32_t i = 0u; i < n && i < PATH_BYTES; ++i) pkt[sizeof(mr) + i] = (uint8_t)s[i];
    return fx_sdk_platform(&client, api, FX_BIND_CALL, mem_h, FX_MEMORY_WRITE, 0u, pkt, (uint32_t)sizeof(mr) + n);
}

/* ---- UI rendering (all strings <= 27 chars, zero CJK-forbidden glyphs) */
static void status_text(char *s, uint32_t cap) {
    if (err_msg) { copy_str(s, cap, err_msg); return; }
    if (!crop_ok) { copy_str(s, cap, "Preflight guard (stock)"); return; }
    if (!mod_on || !armed) { copy_str(s, cap, "Off (stock FX)"); return; }
    if (live_area == ZFCP_SLOT_HX) copy_str(s, cap, "HX 4656x3104 (14.5M) live");
    else if (live_area == ZFCP_SLOT_MX) copy_str(s, cap, "2.0X 3024x2016 (6.1M) live");
    else if (live_area == ZFCP_SLOT_DX) copy_str(s, cap, "DX 3984x2656 (10.6M)");
    else if (live_area == ZFCP_SLOT_1_1) copy_str(s, cap, "1:1 4032x4032 (16.3M)");
    else if (live_area == ZFCP_SLOT_16_9) copy_str(s, cap, "16:9 6048x3400 (20.6M)");
    else copy_str(s, cap, "FX 6048x4032 (24.4M)");
}

static FxResult ui_item(const FxServiceModule *api, uint32_t id) {
    FxUiControl c = { .abi = FX_PLATFORM_ABI, .bytes = (uint32_t)sizeof(c), .id = id, .flags = FX_UI_VISIBLE | FX_UI_ENABLED };
    if (id == UI_PAGE) {
        c.kind = FX_UI_PAGE;
        if (ui_caps & FX_UI_CAP_ROOT) c.flags |= FX_UI_ROOT;
        copy_str(c.label, sizeof(c.label), "Photo crop");
        copy_str(c.text, sizeof(c.text), "APS-H and 2.0X crop modes");
    } else if (id == UI_ENABLE) {
        c.parent = UI_PAGE; c.kind = FX_UI_CHOICE; c.option_count = 2u; c.value = mod_on ? 1u : 0u;
        if (!crop_ok) c.flags &= ~(uint32_t)FX_UI_ENABLED;
        copy_str(c.label, sizeof(c.label), "Crop modes");
        copy_str(c.text, sizeof(c.text), "Menu, LV, AF, DX alert");
        copy_str(c.options[0], sizeof(c.options[0]), k_en_label[0]);
        copy_str(c.options[1], sizeof(c.options[1]), k_en_label[1]);
    } else if (id == UI_AREA) {
        c.parent = UI_PAGE; c.kind = FX_UI_CHOICE; c.option_count = NAREAS;
        c.value = area_to_choice(live_area);
        if (!crop_ok || !mod_on || !armed) c.flags &= ~(uint32_t)FX_UI_ENABLED;
        copy_str(c.label, sizeof(c.label), "Image area");
        copy_str(c.text, sizeof(c.text), "Still photo crop area");
        for (uint32_t k = 0u; k < NAREAS; ++k) copy_str(c.options[k], sizeof(c.options[k]), k_area_label[k]);
    } else if (id == UI_RESET) {
        c.parent = UI_PAGE; c.kind = FX_UI_ACTION;
        if (!set_h) c.flags &= ~(uint32_t)FX_UI_ENABLED;
        copy_str(c.label, sizeof(c.label), "Reset to FX");
        copy_str(c.text, sizeof(c.text), "Park area to stock FX");
    } else {
        c.parent = UI_PAGE; c.kind = FX_UI_ACTION;
        copy_str(c.label, sizeof(c.label), "Now");
        status_text(c.text, sizeof(c.text));
    }
    return fx_sdk_ui(&client, api, &c);
}

/* ---- State-machine navigation helpers */
static void to_ui_or_idle(void) {
    const uint32_t sig = (live_area & 0xfu) | ((mod_on & 1u) << 4) | ((armed & 1u) << 5) |
                         ((crop_ok & 1u) << 6) | (err_msg ? (1u << 7) : 0u);
    if (ui_i == 0u) { shown_sig = sig; stage = ST_UI_QUERY; return; }
    if (sig != shown_sig) { shown_sig = sig; refresh_ui = 1u; }
    stage = ST_IDLE;
}

static void build_ptab_stage(void) {
    ptab_stage.patch_count = ZFCP_TEXT_PATCH_COUNT;
    ptab_stage.defer_idx0 = chain_hook_idx[0];
    ptab_stage.defer_idx1 = chain_hook_idx[1];
    ptab_stage.pad_patch = 0u;
    for (uint32_t i = 0u; i < ZFCP_TEXT_PATCH_COUNT; ++i) {
        ptab_stage.patches[i].va = zfcp_text_va[i];
        ptab_stage.patches[i].pa = text_pa[i];
        ptab_stage.patches[i].new_w = zfcp_text_new[i];
        ptab_stage.patches[i].saved_w = text_saved[i];
    }
}

static void start_busy_guard(uint32_t want_arm) {
    busy_i = 0u;
    busy_pass = 0u;
    busy_tries = 0u;
    busy_want_arm = want_arm;
    stage = ST_BUSY_CHK;
}

static void begin_apply_or_disable(void) {
    if (!crop_ok || !caves_ready || !init_h || !rest_h || !patch_h || !unpatch_h) {
        want_sync = 0u;
        to_ui_or_idle();
        return;
    }
    if (mod_on && !stopping) {
        if (!armed) { start_busy_guard(1u); return; }
        want_sync = 0u;
        stage = get_h ? ST_POLL_AREA : ST_IDLE;
        if (stage == ST_IDLE) to_ui_or_idle();
    } else {
        if (armed) { start_busy_guard(0u); return; }
        want_sync = 0u;
        if (stopping) stage = ST_DONE; else to_ui_or_idle();
    }
}

static void to_stop(void) {
    if (file_h && files_h) { stage = ST_STOP_CLOSE_FILE; return; }
    if (armed && crop_ok && caves_ready && unpatch_h && rest_h) { start_busy_guard(0u); return; }
    stage = ST_DONE;
}

static int in_stop_flow(uint32_t st) {
    return st == ST_STOP_CLOSE_FILE || (st == ST_BUSY_CHK && !busy_want_arm) ||
           st == ST_DIS_READ_AREA || st == ST_DIS_PARK_FX || st == ST_DIS_DRAIN_1F24 ||
           st == ST_DIS_EN_W || st == ST_DIS_EN_C || st == ST_DIS_UNPATCH ||
           st == ST_DIS_RESTORE || st == ST_DONE;
}

static void fail_crop(const char *msg) {
    if (!err_msg) err_msg = msg;
    crop_ok = 0u;
}

static void advance(const FxServiceReply *rp) {
    const FxResult res = rp->result;
    uint64_t pa = 0u;
    switch (stage) {
    case ST_OPEN_MACH:
        if (res == FX_OK && rp->value[0]) { mach_h = rp->value[0]; pre_i = 0u; stage = ST_PRE; }
        else { fail_crop("no core.machine"); stage = ST_UI_QUERY; }
        break;
    case ST_PRE:
        if (res != FX_OK || (uint32_t)rp->value[0] != k_pre_val[pre_i]) {
            fail_crop("Wrong firmware, inactive"); stage = ST_UI_QUERY; break;
        }
        if (++pre_i < NPRE) break;
        pre_ok = 1u; stage = ST_DECL_GET;
        break;
    case ST_DECL_GET: stage = ST_OPEN_GET; break;
    case ST_OPEN_GET:
        if (res == FX_OK && rp->value[0]) get_h = rp->value[0]; else fail_crop("no DS get");
        stage = ST_DECL_SET;
        break;
    case ST_DECL_SET: stage = ST_OPEN_SET; break;
    case ST_OPEN_SET:
        if (res == FX_OK && rp->value[0]) set_h = rp->value[0]; else fail_crop("no DS set");
        stage = ST_OPEN_TRANS;
        break;
    case ST_OPEN_TRANS:
        if (res == FX_OK && rp->value[0]) { trans_h = rp->value[0]; idx = 0u; stage = ST_CAVE_XL; }
        else { fail_crop("no core.translation"); stage = ST_UI_QUERY; }
        break;

    /* Preflight all 12 cave pages (0x41280000..0x4128BFFF) contiguous & writable PA */
    case ST_CAVE_XL:
        if (!pa_of(rp, ZFCP_CAVE_VA_ADDR + (uint64_t)idx * 0x1000u, &probe_pa)) {
            fail_crop("cave translate fail"); stage = ST_UI_QUERY; break;
        }
        if (idx == 0u) cave_pa = probe_pa;
        else if (probe_pa != cave_pa + (uint64_t)idx * 0x1000u) {
            fail_crop("cave non-contig"); stage = ST_UI_QUERY; break;
        }
        stage = ST_CAVE_XLW;
        break;
    case ST_CAVE_XLW:
        if (!pa_of(rp, probe_pa, &pa) || pa != probe_pa) {
            fail_crop("cave PA RO"); stage = ST_UI_QUERY; break;
        }
        if (++idx < ZFCP_CAVE_TOTAL_PAGES) stage = ST_CAVE_XL;
        else { idx = 0u; stage = ST_TH_XL; }
        break;

    /* Preflight all .text patch sites */
    case ST_TH_XL:
        if (!pa_of(rp, zfcp_text_va[idx], &text_pa[idx])) {
            fail_crop("hook translate fail"); stage = ST_UI_QUERY; break;
        }
        stage = ST_TH_XLW;
        break;
    case ST_TH_XLW:
        if (!pa_of(rp, text_pa[idx], &pa) || pa != text_pa[idx]) {
            fail_crop("hook PA RO"); stage = ST_UI_QUERY; break;
        }
        stage = ST_TH_RD;
        break;
    case ST_TH_RD: {
        const uint32_t w = (uint32_t)rp->value[0];
        if (res != FX_OK || !text_word_accept(idx, w)) {
            fail_crop("hook word foreign"); stage = ST_UI_QUERY; break;
        }
        text_cur[idx] = w;
        /* Save pre-existing word (stock or another module's B hook) for clean restoration */
        text_saved[idx] = (w == zfcp_text_new[idx]) ? zfcp_text_orig[idx] : w;
        if (zfcp_text_va[idx] == UINT64_C(0x40338a1c)) chain_hook_idx[0] = idx;
        else if (zfcp_text_va[idx] == UINT64_C(0x40338aec)) chain_hook_idx[1] = idx;
        if (zfcp_text_flags[idx] == ZFCP_PF_CHAIN_B && w != zfcp_text_orig[idx] && w != zfcp_text_new[idx]) {
            const uint64_t tgt = decode_b_target(zfcp_text_va[idx], w);
            if (zfcp_text_va[idx] == UINT64_C(0x40338a1c)) chain_targets[0] = tgt;
            else if (zfcp_text_va[idx] == UINT64_C(0x40338aec)) chain_targets[1] = tgt;
            else if (zfcp_text_va[idx] == UINT64_C(0x40338ee8)) chain_targets[2] = tgt;
        }
        if (++idx < ZFCP_TEXT_PATCH_COUNT) stage = ST_TH_XL;
        else { crop_ok = 1u; stage = ST_CAVE_HDR0; }
        break;
    }

    /* Check if cave & escaped state are already resident from an earlier start */
    case ST_CAVE_HDR0:
        cave_hdr0 = (res == FX_OK) ? rp->value[0] : 0u;
        stage = ST_CAVE_HDR1;
        break;
    case ST_CAVE_HDR1: {
        const uint64_t exp0 = (uint64_t)ZFCP_CAVE_MAGIC | ((uint64_t)ZFCP_PAYLOAD_VERSION << 32);
        const uint64_t cand = (res == FX_OK) ? rp->value[0] : 0u;
        if (cave_hdr0 == exp0 && cand >= DRAM_MIN && cand < DRAM_MAX - ZFCP_STATE_BYTES && (cand & 7u) == 0u) {
            state_addr = cand;
            stage = ST_REUSE_CHK;
        } else {
            stage = ST_OPEN_FILES;
        }
        break;
    }
    case ST_REUSE_CHK:
        if (res == FX_OK && (uint32_t)rp->value[0] == ZFCP_STATE_MAGIC) {
            reuse_state = 1u;
            armed = (uint32_t)(rp->value[0] >> 32) ? 1u : 0u;
        } else {
            state_addr = 0u;
        }
        stage = ST_OPEN_FILES;
        break;

    /* Open files & core.memory, allocate path & state, copy icons, upload cave */
    case ST_OPEN_FILES:
        if (res == FX_OK && rp->value[0]) files_h = rp->value[0];
        stage = ST_OPEN_MEM;
        break;
    case ST_OPEN_MEM:
        if (res == FX_OK && rp->value[0]) { mem_h = rp->value[0]; stage = ST_ALLOC_PATH; }
        else { fail_crop("no core.memory"); stage = ST_UI_QUERY; }
        break;
    case ST_ALLOC_PATH:
        if (res == FX_OK && rp->value[0] && rp->value[1]) {
            path_buf = rp->value[0]; path_addr = rp->value[1];
            stage = ST_PATH_MAIN;
        } else {
            idx = 0u;
            stage = reuse_state ? ST_WRITE_HDR : ST_ALLOC_STATE;
        }
        break;
    case ST_PATH_MAIN:
        stage = ST_DECL_RM;
        break;
    case ST_DECL_RM:
        stage = ST_OPEN_RM;
        break;
    case ST_OPEN_RM:
        if (res == FX_OK && rp->value[0]) rm_h = rp->value[0];
        idx = 0u;
        stage = reuse_state ? ST_WRITE_HDR : ST_ALLOC_STATE;
        break;

    case ST_ALLOC_STATE:
        if (res == FX_OK && rp->value[0] && rp->value[1]) {
            state_buf = rp->value[0];
            state_addr = rp->value[1];
            build_icon_stage();
            idx = 0u;
            stage = ST_COPY_PNG;
        } else {
            fail_crop("state alloc fail"); stage = ST_UI_QUERY;
        }
        break;
    case ST_COPY_PNG:
        if (res != FX_OK) { fail_crop("png copy fail"); stage = ST_UI_QUERY; break; }
        if (++idx < 9u) break;
        stage = ST_COPY_ICONS;
        break;
    case ST_COPY_ICONS:
        if (res != FX_OK) { fail_crop("icon desc fail"); stage = ST_UI_QUERY; break; }
        idx = 0u;
        stage = ST_WRITE_HDR;
        break;
    case ST_WRITE_HDR:
        if (res != FX_OK) { fail_crop("state hdr fail"); stage = ST_UI_QUERY; break; }
        if (++idx < 4u) break; /* [0]=magic, [1]=chain_idx, [2]=chain_val, [3]=chain_txt */
        build_ptab_stage();
        stage = ST_DECL_PTAB;
        break;
    case ST_DECL_PTAB: stage = ST_OPEN_PTAB; break;
    case ST_OPEN_PTAB:
        if (res == FX_OK && rp->value[0]) { ptab_h = rp->value[0]; up_off = 0u; stage = ST_UP_PTAB; }
        else { fail_crop("ptab open fail"); stage = ST_UI_QUERY; }
        break;
    case ST_UP_PTAB:
        if (res != FX_OK) { fail_crop("ptab upload fail"); stage = ST_UI_QUERY; break; }
        up_off += UPLOAD_CHUNK;
        if (up_off >= (uint32_t)sizeof(ptab_stage)) stage = ST_CLEAN_STATE;
        break;
    case ST_CLEAN_STATE:
        stage = ST_DECL_CAVE;
        break;

    case ST_DECL_CAVE: stage = ST_OPEN_CAVE; break;
    case ST_OPEN_CAVE:
        if (res == FX_OK && rp->value[0]) { cave_h = rp->value[0]; up_off = 0u; stage = ST_UP_CAVE; }
        else { fail_crop("cave open fail"); stage = ST_UI_QUERY; }
        break;
    case ST_UP_CAVE:
        if (res != FX_OK) { fail_crop("cave upload fail"); stage = ST_UI_QUERY; break; }
        up_off += UPLOAD_CHUNK;
        if (up_off >= ZFCP_CAVE_CODE_BYTES) stage = ST_PATCH_ST_PTR;
        break;
    case ST_PATCH_ST_PTR:
        if (res != FX_OK) { fail_crop("cave state ptr fail"); stage = ST_UI_QUERY; break; }
        stage = ST_CLEAN_CAVE;
        break;
    case ST_CLEAN_CAVE: stage = ST_SYNC_CAVE; break;
    case ST_SYNC_CAVE:
        caves_ready = 1u;
        stage = ST_DECL_INIT;
        break;

    case ST_DECL_INIT: stage = ST_OPEN_INIT; break;
    case ST_OPEN_INIT:
        if (res == FX_OK && rp->value[0]) init_h = rp->value[0]; else fail_crop("init bind fail");
        stage = ST_DECL_REST;
        break;
    case ST_DECL_REST: stage = ST_OPEN_REST; break;
    case ST_OPEN_REST:
        if (res == FX_OK && rp->value[0]) rest_h = rp->value[0]; else fail_crop("restore bind fail");
        stage = ST_DECL_PATCH;
        break;
    case ST_DECL_PATCH: stage = ST_OPEN_PATCH; break;
    case ST_OPEN_PATCH:
        if (res == FX_OK && rp->value[0]) patch_h = rp->value[0]; else fail_crop("patch bind fail");
        stage = ST_DECL_UNPATCH;
        break;
    case ST_DECL_UNPATCH: stage = ST_OPEN_UNPATCH; break;
    case ST_OPEN_UNPATCH:
        if (res == FX_OK && rp->value[0]) unpatch_h = rp->value[0]; else fail_crop("unpatch bind fail");
        if (files_h) stage = ST_MAIN_OPEN;
        else begin_apply_or_disable();
        break;

    /* Read /FENESTRA/zfcp.sel */
    case ST_MAIN_OPEN:
        if (res == FX_OK && rp->value[0]) { file_h = rp->value[0]; have_main = 1u; stage = ST_MAIN_READ; }
        else begin_apply_or_disable();
        break;
    case ST_MAIN_READ:
        if (res == FX_OK && rp->bytes > 0u) (void)sel_parse(rp->data, rp->bytes);
        stage = ST_MAIN_CLOSE;
        break;
    case ST_MAIN_CLOSE:
        file_h = 0u;
        begin_apply_or_disable();
        break;

    /* Composite Idle/Busy Guard: require 2 consecutive all-zero sweeps across all 6 busy words */
    case ST_BUSY_CHK:
        if (res == FX_OK && rp->value[0] == 0u) {
            if (++busy_i >= NBUSY) {
                busy_i = 0u;
                if (++busy_pass >= 2u) {
                    stage = busy_want_arm ? ST_APPLY_INIT : ST_DIS_READ_AREA;
                }
            }
        } else {
            busy_i = 0u;
            busy_pass = 0u;
            if (++busy_tries >= (stopping ? 4u : 8u)) {
                if (stopping) {
                    stage = ST_DIS_READ_AREA;
                } else {
                    want_sync = 1u;
                    to_ui_or_idle();
                }
            }
        }
        break;

    /* Apply EL1 tables & install .text patches atomically in one EL1 call */
    case ST_APPLY_INIT:
        if (res != FX_OK || rp->value[0] != 0u) { fail_crop("el1 init fail"); to_ui_or_idle(); break; }
        stage = ST_APPLY_EN_W;
        break;
    case ST_APPLY_EN_W: stage = ST_APPLY_EN_C; break;
    case ST_APPLY_EN_C:
        /* Defer 0x40338A1C/AEC briefly when still stock at startup so sibling modules
         * (e.g. zf-burst) can pass stock preflight first, then we chain cleanly.
         */
        icon_defer = (chain_targets[0] == 0u && chain_targets[1] == 0u) ? ICON_DEFER_POLLS : 0u;
        stage = ST_APPLY_PATCH;
        break;
    case ST_APPLY_PATCH:
        if (res != FX_OK || rp->value[0] != 0u) { fail_crop("el1 patch fail"); to_ui_or_idle(); break; }
        for (uint32_t i = 0u; i < ZFCP_TEXT_PATCH_COUNT; ++i) {
            if (!(icon_defer && (i == chain_hook_idx[0] || i == chain_hook_idx[1]))) {
                text_cur[i] = zfcp_text_new[i];
            }
        }
        armed = 1u;
        want_sync = 0u;
        if (is_custom_slot(saved_area) && set_h) {
            want_area = saved_area;
            stage = ST_APPLY_SET_AREA;
        } else {
            stage = get_h ? ST_POLL_AREA : ST_IDLE;
            if (stage == ST_IDLE) to_ui_or_idle();
        }
        break;
    case ST_APPLY_SET_AREA:
        want_area = 0xffffffffu;
        stage = ST_APPLY_LV_CHK;
        break;
    case ST_APPLY_LV_CHK:
        if (res == FX_OK && (uint32_t)rp->value[0] == 5u) {
            stage = ST_APPLY_LV_REPLAN;
        } else {
            stage = get_h ? ST_POLL_AREA : ST_IDLE;
            if (stage == ST_IDLE) to_ui_or_idle();
        }
        break;
    case ST_APPLY_LV_REPLAN:
        stage = get_h ? ST_POLL_AREA : ST_IDLE;
        if (stage == ST_IDLE) to_ui_or_idle();
        break;

    /* Disable / Off (stock) / STOP: park FX -> drain 0x1F24 -> enabled=0 -> batch unpatch -> restore */
    case ST_DIS_READ_AREA:
        if (res == FX_OK && is_custom_slot((uint32_t)rp->value[0]) && set_h) stage = ST_DIS_PARK_FX;
        else { drain_i = 0u; drain_ok = 0u; stage = ST_DIS_DRAIN_1F24; }
        break;
    case ST_DIS_PARK_FX:
        live_area = ZFCP_SLOT_FX;
        drain_i = 0u;
        drain_ok = 0u;
        stage = ST_DIS_DRAIN_1F24;
        break;
    case ST_DIS_DRAIN_1F24:
        if (res == FX_OK && (uint32_t)rp->value[0] == 0u) {
            if (++drain_ok >= 2u) { stage = ST_DIS_EN_W; break; }
        } else {
            drain_ok = 0u;
        }
        if (++drain_i >= 32u) stage = ST_DIS_EN_W;
        break;
    case ST_DIS_EN_W: stage = ST_DIS_EN_C; break;
    case ST_DIS_EN_C:
        stage = ST_DIS_UNPATCH;
        break;
    case ST_DIS_UNPATCH:
        if (res == FX_OK && rp->value[0] == 0u) {
            for (uint32_t i = 0u; i < ZFCP_TEXT_PATCH_COUNT; ++i) text_cur[i] = text_saved[i];
        }
        stage = rest_h ? ST_DIS_RESTORE : ST_DONE;
        break;
    case ST_DIS_RESTORE:
        armed = 0u;
        want_sync = 0u;
        if (stopping) stage = ST_DONE;
        else { refresh_ui = 1u; to_ui_or_idle(); }
        break;

    /* UI registration & event loop */
    case ST_UI_QUERY:
        if (res == FX_OK && rp->bytes == sizeof(FxUiInfo)) {
            FxUiInfo info;
            for (uint32_t i = 0u; i < sizeof(info); ++i) ((uint8_t *)&info)[i] = rp->data[i];
            if (info.abi == 1u && info.bytes == sizeof(info)) ui_caps = info.capabilities;
        }
        ui_i = UI_PAGE;
        stage = ST_UI_ITEM;
        break;
    case ST_UI_ITEM:
        if (ui_i < UI_LAST) ++ui_i;
        else stage = ST_IDLE;
        break;
    case ST_IDLE:
        if (res == FX_OK && rp->bytes == sizeof(FxUiEvent)) {
            FxUiEvent ev;
            for (uint32_t i = 0u; i < sizeof(ev); ++i) ((uint8_t *)&ev)[i] = rp->data[i];
            if (ev.event == FX_INPUT_CHANGE) {
                if (ev.control == UI_ENABLE && ev.value <= 1u && ev.value != mod_on && crop_ok) {
                    mod_on = ev.value;
                    if (!mod_on) saved_area = 0u;
                    want_sync = 1u;
                    save_pending = files_h != 0u;
                    refresh_ui = 1u;
                    begin_apply_or_disable();
                    break;
                } else if (ev.control == UI_AREA && ev.value < NAREAS && crop_ok && mod_on && armed && set_h) {
                    const uint32_t ns = k_area_slots[ev.value];
                    if (is_custom_slot(ns)) icon_defer = 0u;
                    if (ns != live_area) {
                        want_area = ns;
                        saved_area = ns;
                        save_pending = files_h != 0u;
                        refresh_ui = 1u;
                        stage = ST_POLL_SET_AREA;
                        break;
                    }
                }
            } else if (ev.event == FX_INPUT_ACTIVATE) {
                if (ev.control == UI_RESET && set_h) {
                    want_area = ZFCP_SLOT_FX;
                    saved_area = ZFCP_SLOT_FX;
                    save_pending = files_h != 0u;
                    refresh_ui = 1u;
                    stage = ST_POLL_SET_AREA;
                    break;
                } else if (ev.control == UI_STATUS) {
                    refresh_ui = 1u;
                }
            }
        }
        if (++idle >= POLL_EVERY) {
            idle = 0u;
            if (want_sync) begin_apply_or_disable();
            else if (get_h) stage = ST_POLL_AREA;
        }
        break;

    /* Periodic poll: sync live 0x07000500 & EL1 Page 43 save_seq */
    case ST_POLL_AREA:
        if (res == FX_OK) {
            const uint32_t a = (uint32_t)rp->value[0];
            if (a != live_area) {
                live_area = a;
                if (mod_on && armed && is_valid_area(a) && a != saved_area) {
                    saved_area = a;
                    save_pending = files_h != 0u;
                }
                refresh_ui = 1u;
            }
        }
        stage = (state_addr && armed) ? ST_POLL_SEQ : ST_IDLE;
        if (stage == ST_IDLE) to_ui_or_idle();
        break;
    case ST_POLL_SEQ:
        if (res == FX_OK) {
            const uint32_t seq = (uint32_t)rp->value[0];
            const uint32_t la  = (uint32_t)(rp->value[0] >> 32);
            if (seq != last_save_seq) {
                last_save_seq = seq;
                if (mod_on && is_valid_area(la)) {
                    saved_area = la;
                    live_area = la;
                    save_pending = files_h != 0u;
                    refresh_ui = 1u;
                }
            }
        }
        if (mod_on && armed && chain_hook_idx[0] < ZFCP_TEXT_PATCH_COUNT) {
            if (icon_defer > 0u) --icon_defer;
            if (icon_defer == 0u) {
                cwatch_k = 0u;
                stage = ST_POLL_CH_RD;
            } else {
                to_ui_or_idle();
            }
        } else {
            to_ui_or_idle();
        }
        break;
    case ST_POLL_CH_RD: {
        const uint32_t ci = chain_hook_idx[cwatch_k];
        if (res == FX_OK && ci < ZFCP_TEXT_PATCH_COUNT) {
            const uint32_t w = (uint32_t)rp->value[0];
            if (w != zfcp_text_new[ci]) {
                if (w == zfcp_text_orig[ci]) {
                    chain_targets[cwatch_k] = 0u;
                    text_saved[ci] = w;
                    stage = ST_POLL_CH_SET;
                    break;
                }
                if ((w & 0xfc000000u) == 0x14000000u) {
                    const uint64_t tgt = decode_b_target(zfcp_text_va[ci], w);
                    const uint64_t own = decode_b_target(zfcp_text_va[ci], zfcp_text_new[ci]);
                    if (tgt != 0u && tgt != own) {
                        chain_targets[cwatch_k] = tgt;
                        text_saved[ci] = w;
                        stage = ST_POLL_CH_SET;
                        break;
                    }
                }
            }
        }
        if (++cwatch_k < 2u && chain_hook_idx[cwatch_k] < ZFCP_TEXT_PATCH_COUNT) stage = ST_POLL_CH_RD;
        else to_ui_or_idle();
        break;
    }
    case ST_POLL_CH_SET: stage = ST_POLL_CH_SAV; break;
    case ST_POLL_CH_SAV: stage = ST_POLL_CH_CLN; break;
    case ST_POLL_CH_CLN: stage = ST_POLL_CH_W; break;
    case ST_POLL_CH_W:
        if (res == FX_OK) text_cur[chain_hook_idx[cwatch_k]] = zfcp_text_new[chain_hook_idx[cwatch_k]];
        stage = ST_POLL_CH_WC;
        break;
    case ST_POLL_CH_WC: stage = ST_POLL_CH_WS; break;
    case ST_POLL_CH_WS:
        if (++cwatch_k < 2u && chain_hook_idx[cwatch_k] < ZFCP_TEXT_PATCH_COUNT) stage = ST_POLL_CH_RD;
        else to_ui_or_idle();
        break;
    case ST_POLL_SET_AREA:
        if (res == FX_OK && want_area != 0xffffffffu) live_area = want_area;
        want_area = 0xffffffffu;
        to_ui_or_idle();
        break;

    /* Persist /FENESTRA/zfcp.sel */
    case ST_SAVE_RM: stage = ST_SAVE_OPEN; break;
    case ST_SAVE_OPEN:
        if (res == FX_OK && rp->value[0]) { file_h = rp->value[0]; stage = ST_SAVE_WRITE; }
        else if (rm_h && ++save_tries < 3u) stage = ST_SAVE_RM;
        else { save_pending = 0u; stage = ST_IDLE; }
        break;
    case ST_SAVE_WRITE: stage = ST_SAVE_CLOSE; break;
    case ST_SAVE_CLOSE: file_h = 0u; have_main = 1u; save_pending = 0u; stage = ST_IDLE; break;

    case ST_STOP_CLOSE_FILE:
        file_h = 0u;
        to_stop();
        break;
    default:
        stage = ST_DONE;
        break;
    }
}

static void submit(const FxServiceModule *api) {
    switch (stage) {
    case ST_OPEN_MACH:  (void)fx_sdk_open(&client, api, "core.machine", 1u); break;
    case ST_PRE:        (void)mach_read(api, k_pre_va[pre_i], 4u); break;
    case ST_DECL_GET:   (void)declare_fn(api, "zf.crop.dsget", ZF_FN_PROP_GET); break;
    case ST_OPEN_GET:   (void)fx_sdk_open(&client, api, "zf.crop.dsget", 1u); break;
    case ST_DECL_SET:   (void)declare_fn(api, "zf.crop.dsset", ZF_FN_PROP_SET); break;
    case ST_OPEN_SET:   (void)fx_sdk_open(&client, api, "zf.crop.dsset", 1u); break;
    case ST_OPEN_TRANS: (void)fx_sdk_open(&client, api, "core.translation", 1u); break;

    case ST_CAVE_XL:    (void)translate(api, ZFCP_CAVE_VA_ADDR + (uint64_t)idx * 0x1000u, FX_TRANSLATE_EL1_READ); break;
    case ST_CAVE_XLW:   (void)translate(api, probe_pa, FX_TRANSLATE_EL1_WRITE); break;
    case ST_TH_XL:      (void)translate(api, zfcp_text_va[idx], FX_TRANSLATE_EL1_READ); break;
    case ST_TH_XLW:     (void)translate(api, text_pa[idx], FX_TRANSLATE_EL1_WRITE); break;
    case ST_TH_RD:      (void)mach_read(api, zfcp_text_va[idx], 4u); break;
    case ST_CAVE_HDR0:  (void)mach_read(api, ZFCP_CAVE_VA_ADDR, 8u); break;
    case ST_CAVE_HDR1:  (void)mach_read(api, ZFCP_CAVE_VA_ADDR + 8u, 8u); break;
    case ST_REUSE_CHK:  (void)mach_read(api, state_addr, 8u); break;

    case ST_OPEN_FILES: (void)fx_sdk_open(&client, api, "card.files", 1u); break;
    case ST_OPEN_MEM:   (void)fx_sdk_open(&client, api, "core.memory", 1u); break;
    case ST_ALLOC_PATH: (void)fx_sdk_memory_allocate(&client, api, mem_h, PATH_BYTES, 1u); break;
    case ST_PATH_MAIN:  { char t[32]; (void)path_write(api, t, sel_path(t, sizeof(t), SEL_FILE)); break; }
    case ST_DECL_RM:    (void)declare_fn(api, "zf.crop.rm", ZF_FN_CARD_REMOVE); break;
    case ST_OPEN_RM:    (void)fx_sdk_open(&client, api, "zf.crop.rm", 1u); break;

    case ST_ALLOC_STATE:(void)fx_sdk_memory_allocate(&client, api, mem_h, ZFCP_STATE_BYTES, 1u); break;
    case ST_COPY_PNG:
        (void)fx_sdk_memory_module(&client, api, mem_h, state_buf,
                                   (uint32_t)offsetof(struct zfcp_state, png) + png_off[idx],
                                   (void *)(uintptr_t)png_blob(idx), k_png_len[idx], 0u);
        break;
    case ST_COPY_ICONS:
        (void)fx_sdk_memory_module(&client, api, mem_h, state_buf,
                                   (uint32_t)offsetof(struct zfcp_state, icons),
                                   icon_stage, (uint32_t)sizeof(icon_stage), 0u);
        break;
    case ST_WRITE_HDR:
        if (idx == 0u) (void)mach(api, FX_MACHINE_WRITE, state_addr, ZFCP_STATE_MAGIC, 4u);
        else (void)mach(api, FX_MACHINE_WRITE, state_addr + 0x10u + 8u * (uint64_t)(idx - 1u), chain_targets[idx - 1u], 8u);
        break;
    case ST_DECL_PTAB:
        (void)declare_table(api, "zf.c301.crop.ptab",
                            state_addr + (uint64_t)offsetof(struct zfcp_state, patch_count),
                            (uint32_t)sizeof(ptab_stage));
        break;
    case ST_OPEN_PTAB:
        (void)fx_sdk_open(&client, api, "zf.c301.crop.ptab", 1u);
        break;
    case ST_UP_PTAB: {
        const uint32_t tot = (uint32_t)sizeof(ptab_stage);
        const uint32_t rem = tot - up_off;
        const uint32_t step = rem > UPLOAD_CHUNK ? UPLOAD_CHUNK : rem;
        (void)fx_sdk_platform(&client, api, FX_BIND_STORE, ptab_h, up_off, step,
                              ((const uint8_t *)&ptab_stage) + up_off, step);
        break;
    }
    case ST_CLEAN_STATE:
        (void)mach(api, FX_MACHINE_CLEAN, state_addr, 0u, ZFCP_STATE_BYTES);
        break;

    case ST_DECL_CAVE:  (void)declare_table(api, "zf.c301.crop.cave", cave_pa, ZFCP_CAVE_CODE_BYTES); break;
    case ST_OPEN_CAVE:  (void)fx_sdk_open(&client, api, "zf.c301.crop.cave", 1u); break;
    case ST_UP_CAVE: {
        const uint32_t rem = ZFCP_CAVE_CODE_BYTES - up_off;
        const uint32_t step = rem > UPLOAD_CHUNK ? UPLOAD_CHUNK : rem;
        (void)fx_sdk_platform(&client, api, FX_BIND_STORE, cave_h, up_off, step, zfcp_cave_code + up_off, step);
        break;
    }
    case ST_PATCH_ST_PTR:(void)mach(api, FX_MACHINE_WRITE, cave_pa + 8u, state_addr, 8u); break;
    case ST_CLEAN_CAVE: (void)mach(api, FX_MACHINE_CLEAN, cave_pa, 0u, ZFCP_CAVE_CODE_BYTES); break;
    case ST_SYNC_CAVE:  (void)mach(api, FX_MACHINE_INSTRUCTIONS, ZFCP_CAVE_VA_ADDR, 0u, ZFCP_CAVE_CODE_BYTES); break;

    case ST_DECL_INIT:    (void)declare_fn(api, "zf.crop.init", ZFCP_EL1_INIT_VA); break;
    case ST_OPEN_INIT:    (void)fx_sdk_open(&client, api, "zf.crop.init", 1u); break;
    case ST_DECL_REST:    (void)declare_fn(api, "zf.crop.restore", ZFCP_EL1_RESTORE_VA); break;
    case ST_OPEN_REST:    (void)fx_sdk_open(&client, api, "zf.crop.restore", 1u); break;
    case ST_DECL_PATCH:   (void)declare_fn(api, "zf.crop.patch", ZFCP_EL1_PATCH_VA); break;
    case ST_OPEN_PATCH:   (void)fx_sdk_open(&client, api, "zf.crop.patch", 1u); break;
    case ST_DECL_UNPATCH: (void)declare_fn(api, "zf.crop.unpatch", ZFCP_EL1_UNPATCH_VA); break;
    case ST_OPEN_UNPATCH: (void)fx_sdk_open(&client, api, "zf.crop.unpatch", 1u); break;

    case ST_MAIN_OPEN:  (void)file_op(api, FX_FILE_OPEN, FX_FILE_READ_ONLY, SEL_FILE, 0u, 0u, 0, 0u); break;
    case ST_MAIN_READ:  (void)file_op(api, FX_FILE_READ, 0u, 0, file_h, SEL_BUF_CAP, 0, 0u); break;
    case ST_MAIN_CLOSE:
    case ST_SAVE_CLOSE:
    case ST_STOP_CLOSE_FILE:
        (void)file_op(api, FX_FILE_CLOSE, 0u, 0, file_h, 0u, 0, 0u);
        break;

    case ST_BUSY_CHK:   (void)mach_read(api, k_busy_va[busy_i], k_busy_sz[busy_i]); break;

    case ST_APPLY_INIT: (void)call2(api, init_h, state_addr, cave_pa); break;
    case ST_APPLY_EN_W: (void)mach(api, FX_MACHINE_WRITE, state_addr + ZFCP_OFF_ENABLED, 1u, 4u); break;
    case ST_APPLY_EN_C:
    case ST_DIS_EN_C:   (void)mach(api, FX_MACHINE_CLEAN, state_addr, 0u, 64u); break;
    case ST_APPLY_PATCH:(void)call2(api, patch_h, state_addr, icon_defer ? 1u : 0u); break;
    case ST_APPLY_SET_AREA:
    case ST_POLL_SET_AREA:
        (void)call2(api, set_h, ZF_DS_STILL_AREA, want_area);
        break;
    case ST_APPLY_LV_CHK:
        (void)mach_read(api, ZF_LV_APPLIED_CLASS_VA, 4u);
        break;
    case ST_APPLY_LV_REPLAN:
        (void)mach(api, FX_MACHINE_WRITE, ZF_LV_APPLIED_CLASS_VA, UINT32_C(0xffffffff), 4u);
        break;

    case ST_DIS_READ_AREA: (void)call2(api, get_h, ZF_DS_STILL_AREA, 0u); break;
    case ST_DIS_PARK_FX:   (void)call2(api, set_h, ZF_DS_STILL_AREA, ZFCP_SLOT_FX); break;
    case ST_DIS_DRAIN_1F24:(void)mach_read(api, ZF_DS_EFF_AREA_ISP_VA, 4u); break;
    case ST_DIS_EN_W:      (void)mach(api, FX_MACHINE_WRITE, state_addr + ZFCP_OFF_ENABLED, 0u, 4u); break;
    case ST_DIS_UNPATCH:   (void)call2(api, unpatch_h, state_addr, 0u); break;
    case ST_DIS_RESTORE:   (void)call2(api, rest_h, state_addr, 0u); break;

    case ST_POLL_AREA:  (void)call2(api, get_h, ZF_DS_STILL_AREA, 0u); break;
    case ST_POLL_SEQ:   (void)mach_read(api, state_addr + ZFCP_OFF_SAVE_SEQ, 8u); break;
    case ST_POLL_CH_RD: (void)mach_read(api, zfcp_text_va[chain_hook_idx[cwatch_k]], 4u); break;
    case ST_POLL_CH_SET:(void)mach(api, FX_MACHINE_WRITE, state_addr + 0x10u + 8u * (uint64_t)cwatch_k, chain_targets[cwatch_k], 8u); break;
    case ST_POLL_CH_SAV: {
        const uint32_t ci = chain_hook_idx[cwatch_k];
        const uint64_t dst = state_addr + (uint64_t)offsetof(struct zfcp_state, patches) +
                             (uint64_t)ci * (uint64_t)sizeof(struct zfcp_patch_rec) +
                             (uint64_t)offsetof(struct zfcp_patch_rec, saved_w);
        (void)mach(api, FX_MACHINE_WRITE, dst, text_saved[ci], 4u);
        break;
    }
    case ST_POLL_CH_CLN:(void)mach(api, FX_MACHINE_CLEAN, state_addr, 0u, ZFCP_STATE_BYTES); break;
    case ST_POLL_CH_W:  (void)mach(api, FX_MACHINE_WRITE, text_pa[chain_hook_idx[cwatch_k]], zfcp_text_new[chain_hook_idx[cwatch_k]], 4u); break;
    case ST_POLL_CH_WC: (void)mach(api, FX_MACHINE_CLEAN, text_pa[chain_hook_idx[cwatch_k]], 0u, 4u); break;
    case ST_POLL_CH_WS: (void)mach(api, FX_MACHINE_INSTRUCTIONS, zfcp_text_va[chain_hook_idx[cwatch_k]], 0u, 4u); break;

    case ST_SAVE_RM:    (void)call2(api, rm_h, path_addr, 0u); break;
    case ST_SAVE_OPEN:  (void)file_op(api, FX_FILE_OPEN, FX_FILE_CREATE_EXCLUSIVE, SEL_FILE, 0u, 0u, 0, 0u); break;
    case ST_SAVE_WRITE: {
        char t[SEL_BUF_CAP];
        const uint32_t n = sel_format(t, sizeof(t));
        (void)file_op(api, FX_FILE_WRITE, 0u, 0, file_h, n, t, n);
        break;
    }

    case ST_UI_QUERY:   (void)fx_sdk_ui_query(&client, api, 0u); break;
    case ST_UI_ITEM:    (void)ui_item(api, ui_i); break;
    case ST_IDLE:
        if (refresh_ui) {
            refresh_ui = 0u;
            ui_i = UI_ENABLE;
            (void)ui_item(api, UI_ENABLE);
            stage = ST_UI_ITEM;
            break;
        }
        if (save_pending && files_h && (rm_h || !have_main)) {
            save_tries = 0u;
            stage = rm_h ? ST_SAVE_RM : ST_SAVE_OPEN;
            submit(api);
            break;
        }
        save_pending = 0u;
        (void)fx_sdk_events(&client, api);
        break;
    default: break;
    }
}

int fenestra_module_entry(const FxModuleServices *base) {
    if (!base || base->bytes != sizeof(FxServiceModule)) return 1;
    const FxServiceModule *api = (const FxServiceModule *)base;
    if (api->service_abi != FX_SERVICE_ABI) return 2;
    const uint32_t req = FX_SDK_MENU | FX_SDK_BINDING | FX_SDK_NATIVE;
    if ((api->capabilities & req) != req) return 0;
    if (api->event == FX_EVENT_STOP && !stopping) {
        stopping = 1u;
        if (!client.pending) { to_stop(); if (stage == ST_DONE) return 0; }
    }
    if (client.pending) {
        FxServiceReply reply;
        const FxResult taken = fx_sdk_take(&client, api, &reply);
        if (taken == FX_BUSY) return 0;
        if (taken != FX_OK) { stage = ST_DONE; return 0; }
        if (reply.result == FX_BUSY) return 0;
        advance(&reply);
        if (stopping && !in_stop_flow(stage)) to_stop();
    }
    if (stage == ST_DONE || client.pending) return 0;
    submit(api);
    return 0;
}
