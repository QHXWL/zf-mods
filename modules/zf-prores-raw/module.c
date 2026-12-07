/* zf-prores-raw.wlm - Standalone ProRes RAW (Non-HQ aprn Default + HQ aprh + 4K 3:2 Open Gate)
 * for Stock Nikon Zf C 3.01 + Fenestra SDK (Slice 2: 0x41297000..0x4129EFFF, 32 KiB).
 *
 * Features:
 *   - 9 native video modes in BOTH Video Frame Size/Rate menu & i-Menu (widget 0xAE, count=9):
 *       * 6 built-in Z5II/Zf IMX410 RAW modes (0x3020..0x3025: FX 4032x2268 & DX 3984x2240 30/25/24p)
 *       * 3x 4K 3:2 Open Gate (0x301E/0x301F/0x3026: 4032x2688 / coded 4040x2692, E54=3, E56=6/7/8,
 *         crop {4,2,4,2}, IMBS Mode-3 ring 57 x 10,882,048 B = 591.5 MiB < 600 MiB)
 *   - Compression switch: Non-HQ (aprn, reg 0x400=5, tile scale 45) DEFAULT vs HQ (aprh, reg 0x400=4)
 *     with anchor-hold latch at rec start and persistence in /FENESTRA/zfrw.sel.
 *   - Affine IMX410 black-level knots (1008@14b -> 0x100), H1 per-frame prrf curve restore,
 *     H3 Z8 buffer-full stop parity, GainFactor 1.62/12.96, S3-P2 stale stride clear.
 *   - Stock in-body ProRes RAW icons (0x1644, 0x172E/172F) + pre-created 4K OG PNGs (0x7120..0x7128)
 *     via B-chained 0x40338A1C / 0x40338AEC (readers installed before producers, restored after).
 *   - Full multi-module composition via ZfVidHub + shared zf_raw_og_common (claim_slot=0).
 */
#include "../common/zf_suite_abi.h"
#include "../common/zf_vidhub_init.h"
#include "../common/zf_raw_og_init.h"
#include "zf_praw_payload.h"

enum {
    UI_PAGE_ID   = 1u,
    UI_ENABLE_ID = 2u,
    UI_MODE_ID   = 3u,
    UI_WARN_ID   = 4u,
    UI_STATUS_ID = 5u
};

#define PROP_FT_ID   0x06000e07u
#define PROP_E54_ID  0x05000e54u
#define PROP_E56_ID  0x05000e56u

#define PRAW_CAVE_PAGES_USED ((ZF_PRAW_CAVE_USED_BYTES + 0xfffu) >> 12)

/* Offsets inside Slice 2 control header (0x41297000) */
#define PRAW_OFF_CHAIN_TEXT  0x00u
#define PRAW_OFF_CHAIN_IIDX  0x08u
#define PRAW_OFF_CHAIN_IVAL  0x10u
#define PRAW_OFF_CAVE_RW_PA  0x18u
#define PRAW_OFF_WANT_HQ     0x20u
#define PRAW_OFF_LATCHED_HQ  0x24u
#define PRAW_OFF_PB_STASH    0x28u
#define PRAW_OFF_ENABLED     0x2cu

typedef struct {
    uint32_t off;
    uint32_t val;
    uint32_t stock;
} HubU32Edit;

/* ZfVidHub ft=5 shadow table edits (offsets into ZfVidHub @ hub_pa) */
static const HubU32Edit hub_u32_edits[] = {
    /* ft_rows[1] (0x3000): label 0x7310, help 0x7311 */
    { ZF_VH_OFF_FT_ROWS + 1u * 44u + 0u,  0x7310u, 0x0404u },
    { ZF_VH_OFF_FT_ROWS + 1u * 44u + 4u,  0x7311u, 0x0404u },
    /* tone_rows[2..3] (0x3003 SDR, 0x3004 N-Log): help 0x7312 */
    { ZF_VH_OFF_TONE_ROWS + 2u * 44u + 4u, 0x7312u, 0x0404u },
    { ZF_VH_OFF_TONE_ROWS + 3u * 44u + 4u, 0x7312u, 0x0404u },
    /* fs_rows[70..78] (0x301E..0x3026): 9 mode labels */
    { ZF_VH_OFF_FS_ROWS + 70u * 44u, 0x7313u, 0x0404u }, /* 0x301E: 4K OG 30p */
    { ZF_VH_OFF_FS_ROWS + 71u * 44u, 0x7314u, 0x0404u }, /* 0x301F: 4K OG 25p */
    { ZF_VH_OFF_FS_ROWS + 72u * 44u, 0x7316u, 0x0404u }, /* 0x3020: FX 4.0K 30p */
    { ZF_VH_OFF_FS_ROWS + 73u * 44u, 0x7317u, 0x0404u }, /* 0x3021: FX 4.0K 25p */
    { ZF_VH_OFF_FS_ROWS + 74u * 44u, 0x7318u, 0x0404u }, /* 0x3022: FX 4.0K 24p */
    { ZF_VH_OFF_FS_ROWS + 75u * 44u, 0x7319u, 0x0404u }, /* 0x3023: DX 4.0K 30p */
    { ZF_VH_OFF_FS_ROWS + 76u * 44u, 0x731au, 0x0404u }, /* 0x3024: DX 4.0K 25p */
    { ZF_VH_OFF_FS_ROWS + 77u * 44u, 0x731bu, 0x0404u }, /* 0x3025: DX 4.0K 24p */
    { ZF_VH_OFF_FS_ROWS + 78u * 44u, 0x7315u, 0x0404u }, /* 0x3026: 4K OG 24p */
    /* fs_commit[70, 71, 78] (0x301E/1F/26): rate=6/7/8, size=3 (4K OG), icon=0x7120..0x7122 */
    { ZF_VH_OFF_FS_COMMIT + 70u * 24u + 8u,  6u,      4u      },
    { ZF_VH_OFF_FS_COMMIT + 70u * 24u + 12u, 3u,      4u      },
    { ZF_VH_OFF_FS_COMMIT + 70u * 24u + 20u, 0x7120u, 0x1634u },
    { ZF_VH_OFF_FS_COMMIT + 71u * 24u + 8u,  7u,      5u      },
    { ZF_VH_OFF_FS_COMMIT + 71u * 24u + 12u, 3u,      4u      },
    { ZF_VH_OFF_FS_COMMIT + 71u * 24u + 20u, 0x7121u, 0x1632u },
    { ZF_VH_OFF_FS_COMMIT + 78u * 24u + 8u,  8u,      4u      },
    { ZF_VH_OFF_FS_COMMIT + 78u * 24u + 12u, 3u,      2u      },
    { ZF_VH_OFF_FS_COMMIT + 78u * 24u + 20u, 0x7122u, 0x1628u },
    /* fs_subtitles[5] (+0x2C): ft=5 subtitle -> 0x7310 */
    { ZF_VH_OFF_FS_SUBTITLES + 44u, 0x7310u, 0x0404u },
    /* fs_def1[3] ([ft-2]), fs_def2[4] ([ft-1]), fs_icon[3] ([ft-2]) */
    { ZF_VH_OFF_FS_DEF1 + 3u * 4u, 0x3020u, 0x301eu },
    { ZF_VH_OFF_FS_DEF2 + 4u * 4u, 0x3020u, 0x301eu },
    { ZF_VH_OFF_FS_ICON + 3u * 4u, 0x1630u, 0x1634u },
    /* imenu_ft_counts[4] ([ft-1]): 10 -> 9 */
    { ZF_VH_OFF_IMENU_COUNTS + 4u * 4u, 9u, 10u },
};
#define HUB_U32_COUNT ((uint32_t)(sizeof(hub_u32_edits) / sizeof(hub_u32_edits[0])))

enum {
    ST_INIT = 0u,
    ST_OPEN_MACH,
    ST_OPEN_TRANS,
    ST_DECL_PGET,
    ST_OPEN_PGET,
    ST_DECL_PSET,
    ST_OPEN_PSET,
    ST_SEL_LOAD,
    ST_IDLE_CHECK,
    ST_VH_ENSURE,
    ST_ROG_ENSURE,
    ST_CAVE_XL_R,
    ST_CAVE_XL_W,
    ST_CAVE_WR,
    ST_CAVE_HDR_PA,
    ST_CAVE_HDR_HQ,
    ST_CAVE_HDR_LHQ,
    ST_CAVE_HDR_EN,
    ST_CAVE_CLN,
    ST_CAVE_ISYNC,
    ST_CHAIN_TEXT,
    ST_CHAIN_IIDX,
    ST_CHAIN_IVAL,
    ST_HUB_U32_WR,
    ST_HUB_GREY_WR,
    ST_HUB_STEP_WR,
    ST_HUB_CLN,
    ST_INST_D64,
    ST_INST_D32_RD,
    ST_INST_D32_WR,
    ST_INST_D32_CLN,
    ST_INST_TEXT,
    ST_SAN_GET_E54,
    ST_SAN_SET_E54,
    ST_SAN_GET_E56,
    ST_SAN_SET_E56,
    ST_ALIVE_ON,
    ST_PTP_ON,
    /* Runtime HQ switch */
    ST_HQ_WR,
    ST_HQ_CLN,
    /* Teardown / Disable */
    ST_OFF_GET_FT,
    ST_OFF_SET_FT,
    ST_OFF_ALIVE,
    ST_OFF_PTP,
    ST_OFF_TEXT,
    ST_OFF_D32_WR,
    ST_OFF_D32_CLN,
    ST_OFF_D64,
    ST_OFF_HUB_U32,
    ST_OFF_HUB_GREY,
    ST_OFF_HUB_STEP,
    ST_OFF_HUB_CLN,
    ST_OFF_CAVE_DIS,
    ST_OFF_CAVE_CLN,
    /* Save & UI */
    ST_SEL_SAVE,
    ST_UI_QUERY,
    ST_UI_PAGE,
    ST_UI_ENABLE,
    ST_UI_MODE,
    ST_UI_WARN,
    ST_UI_STATUS,
    ST_IDLE_POLL,
    ST_DONE
};

static FxSdkClient    client;
static uint64_t       mach_h, trans_h, pget_h, pset_h;
static uint32_t       stage;
static uint32_t       sub_idx;
static uint32_t       want_enable = 1u;
static uint32_t       want_hq     = 0u; /* 0 = Non-HQ aprn (DEFAULT), 1 = HQ aprh */
static uint32_t       is_active   = 0u;
static uint32_t       cave_installed = 0u;
static uint32_t       stopping    = 0u;
static uint32_t       ui_caps     = 0u;
static uint32_t       ui_ready    = 0u;
static uint32_t       err_code    = 0u;
static uint64_t       cave_pa[PRAW_CAVE_PAGES_USED];

static ZfSel          sel;
static ZfIdleGate     idle_g;
static ZfVidHubInit   vh;
static ZfRawOgInit    rog;
static ZfVidHubAlive  vh_alive;
static ZfVidHubPtpSync vh_ptp;
static ZfChainB       ch_text, ch_iidx, ch_ival;
static ZfPatchU32Dram p32;
static ZfPatchDataU64 p64;

static void copy_str(char *dst, uint32_t cap, const char *src) {
    if (!cap) return;
    uint32_t i = 0u;
    while (src[i] && i + 1u < cap) { dst[i] = src[i]; ++i; }
    dst[i] = '\0';
}

static void parse_sel(const uint8_t *b, uint32_t n) {
    for (uint32_t i = 0u; i + 2u < n; ++i) {
        if (b[i + 1u] != '=' || (b[i + 2u] != '0' && b[i + 2u] != '1')) continue;
        if (b[i] == 'h') want_hq = (uint32_t)(b[i + 2u] - '0');
        else if (b[i] == 'e') want_enable = (uint32_t)(b[i + 2u] - '0');
    }
}

static void begin_sel_save(void) {
    char buf[24];
    const char tpl[] = "h=0 e=1\n";
    for (uint32_t i = 0u; i < 8u; ++i) buf[i] = tpl[i];
    buf[2] = (char)('0' + (want_hq & 1u));
    buf[6] = (char)('0' + (want_enable & 1u));
    zf_sel_begin_save(&sel, buf, 8u);
}

static FxResult submit_prop_get(const FxServiceModule *api, uint32_t prop_id) {
    const uint64_t a[8] = { prop_id, 0u, 0u, 0u, 0u, 0u, 0u, 0u };
    return fx_sdk_platform(&client, api, FX_BIND_CALL, pget_h, 0u, 0u, a, (uint32_t)sizeof(a));
}

static FxResult submit_prop_set(const FxServiceModule *api, uint32_t prop_id, uint32_t val) {
    const uint64_t a[8] = { prop_id, val, 0u, 0u, 0u, 0u, 0u, 0u };
    return fx_sdk_platform(&client, api, FX_BIND_CALL, pset_h, 0u, 0u, a, (uint32_t)sizeof(a));
}

static FxResult submit_decl_fn(const FxServiceModule *api, const char *name, uint64_t addr) {
    FxBindingInfo b;
    uint8_t *z = (uint8_t *)&b;
    for (uint32_t i = 0u; i < (uint32_t)sizeof(b); ++i) z[i] = 0u;
    b.kind = FX_BIND_FUNCTION;
    b.abi = FX_CALL_U64_8;
    b.version = 1u;
    b.capabilities = FX_SDK_NATIVE;
    b.address = addr;
    copy_str(b.name, (uint32_t)sizeof(b.name), name);
    return fx_sdk_declare(&client, api, &b);
}

static FxResult submit_ui(const FxServiceModule *api, uint32_t st) {
    FxUiControl c;
    uint8_t *z = (uint8_t *)&c;
    for (uint32_t i = 0u; i < (uint32_t)sizeof(c); ++i) z[i] = 0u;
    c.abi = FX_PLATFORM_ABI;
    c.bytes = (uint32_t)sizeof(c);
    c.flags = FX_UI_VISIBLE | FX_UI_ENABLED;
    if (st == ST_UI_PAGE) {
        c.id = UI_PAGE_ID;
        c.kind = FX_UI_PAGE;
        if (ui_caps & FX_UI_CAP_ROOT) c.flags |= FX_UI_ROOT;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("ProRes RAW"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Non-HQ aprn + 4K 3:2 Open Gate"));
        return fx_sdk_ui(&client, api, &c);
    }
    c.parent = UI_PAGE_ID;
    if (st == ST_UI_ENABLE) {
        c.id = UI_ENABLE_ID;
        c.kind = FX_UI_SWITCH;
        c.value = want_enable;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Enable"));
        copy_str(c.text, (uint32_t)sizeof(c.text), want_enable ? ZF_UI_STR("On") : ZF_UI_STR("Off"));
    } else if (st == ST_UI_MODE) {
        c.id = UI_MODE_ID;
        c.kind = FX_UI_CHOICE;
        c.value = want_hq;
        c.option_count = 2u;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Compression"));
        copy_str(c.options[0], (uint32_t)sizeof(c.options[0]), ZF_UI_STR("Non-HQ (aprn)"));
        copy_str(c.options[1], (uint32_t)sizeof(c.options[1]), ZF_UI_STR("HQ (aprh - Fast SD)"));
        copy_str(c.text, (uint32_t)sizeof(c.text), want_hq ? ZF_UI_STR("HQ (aprh - Fast SD)") : ZF_UI_STR("Non-HQ (aprn)"));
    } else if (st == ST_UI_WARN) {
        c.id = UI_WARN_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Notice"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("HQ exceeds most V90 SD speeds"));
    } else {
        c.id = UI_STATUS_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Status"));
        if (err_code == 1u) copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Busy - wait idle"));
        else if (err_code != 0u) copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Init error"));
        else if (!is_active) copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Disabled"));
        else if (want_hq) copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Active: HQ aprh (9 modes)"));
        else copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Active: Non-HQ aprn (9 modes)"));
    }
    return fx_sdk_ui(&client, api, &c);
}

static void start_disable_sequence(void) {
    if (!is_active) {
        stage = stopping ? ST_DONE : ST_UI_ENABLE;
        return;
    }
    stage = ST_OFF_GET_FT;
}

static void start_enable_sequence(void) {
    err_code = 0u;
    zf_idle_gate_begin(&idle_g);
    stage = ST_IDLE_CHECK;
}

static void handle_reply(const FxServiceReply *rp) {
    switch (stage) {
    case ST_OPEN_MACH:
        if (!rp || rp->result != FX_OK || !rp->value[0]) { err_code = 2u; stage = ST_UI_QUERY; return; }
        mach_h = rp->value[0];
        stage = ST_OPEN_TRANS;
        return;
    case ST_OPEN_TRANS:
        if (!rp || rp->result != FX_OK || !rp->value[0]) { err_code = 3u; stage = ST_UI_QUERY; return; }
        trans_h = rp->value[0];
        stage = ST_DECL_PGET;
        return;
    case ST_DECL_PGET:
        stage = ST_OPEN_PGET;
        return;
    case ST_OPEN_PGET:
        if (!rp || rp->result != FX_OK || !rp->value[0]) { err_code = 4u; stage = ST_UI_QUERY; return; }
        pget_h = rp->value[0];
        stage = ST_DECL_PSET;
        return;
    case ST_DECL_PSET:
        stage = ST_OPEN_PSET;
        return;
    case ST_OPEN_PSET:
        if (!rp || rp->result != FX_OK || !rp->value[0]) { err_code = 5u; stage = ST_UI_QUERY; return; }
        pset_h = rp->value[0];
        zf_sel_begin_load(&sel, ZF_SEL_BASE_PRAW);
        stage = ST_SEL_LOAD;
        return;
    case ST_SEL_LOAD:
        if (zf_sel_reply(&sel, rp)) return;
        if (sel.rd_n) parse_sel(sel.rd, sel.rd_n);
        if (want_enable) start_enable_sequence();
        else stage = ST_UI_QUERY;
        return;
    case ST_IDLE_CHECK:
        if (zf_idle_gate_reply(&idle_g, rp)) return;
        if (!idle_g.is_idle) { err_code = 1u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        zf_vidhub_ensure_begin(&vh, ZF_MOD_PRAW);
        stage = ST_VH_ENSURE;
        return;
    case ST_VH_ENSURE:
        if (zf_vidhub_ensure_reply(&vh, rp)) return;
        if (!vh.ok) { err_code = 6u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        zf_vidhub_ensure_raw_og_begin(&rog, vh.hub_pa, 0u);
        stage = ST_ROG_ENSURE;
        return;
    case ST_ROG_ENSURE:
        if (zf_vidhub_ensure_raw_og_reply(&rog, rp)) return;
        if (!rog.ok) { err_code = 7u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        if (cave_installed) {
            /* Re-enable: NEVER re-upload cave over live B-chain slots (+0x00..+0x17)! */
            stage = ST_CAVE_HDR_HQ;
            return;
        }
        sub_idx = 0u;
        stage = ST_CAVE_XL_R;
        return;
    case ST_CAVE_XL_R:
        if (!zf_pa_from_reply(rp, ZF_PRAW_CAVE_VA + (uint64_t)sub_idx * 0x1000u, &cave_pa[sub_idx])) {
            err_code = 8u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return;
        }
        if (sub_idx > 0u && cave_pa[sub_idx] != cave_pa[0] + (uint64_t)sub_idx * 0x1000u) {
            err_code = 9u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return;
        }
        stage = ST_CAVE_XL_W;
        return;
    case ST_CAVE_XL_W:
        if (!zf_pa_from_reply(rp, cave_pa[sub_idx], 0)) {
            err_code = 10u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return;
        }
        if (++sub_idx < PRAW_CAVE_PAGES_USED) { stage = ST_CAVE_XL_R; return; }
        sub_idx = 0u;
        stage = ST_CAVE_WR;
        return;
    case ST_CAVE_WR: {
        if (!rp || rp->result != FX_OK) { err_code = 11u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        const uint32_t byte_off = sub_idx * 4u;
        const uint64_t dst_pa = cave_pa[byte_off >> 12] + (byte_off & 0xfffu);
        const uint32_t step = (sub_idx + 1u < ZF_PRAW_CAVE_WORDS && ((byte_off & 0xfffu) <= 0xff8u) && ((dst_pa & 7u) == 0u)) ? 2u : 1u;
        sub_idx += step;
        if (sub_idx < ZF_PRAW_CAVE_WORDS) return;
        stage = ST_CAVE_HDR_PA;
        return;
    }
    case ST_CAVE_HDR_PA:  stage = ST_CAVE_HDR_HQ;  return;
    case ST_CAVE_HDR_HQ:  stage = ST_CAVE_HDR_LHQ; return;
    case ST_CAVE_HDR_LHQ: stage = ST_CAVE_HDR_EN;  return;
    case ST_CAVE_HDR_EN:  stage = ST_CAVE_CLN;     return;
    case ST_CAVE_CLN:
        if (cave_installed) {
            sub_idx = 0u;
            stage = ST_HUB_U32_WR;
            return;
        }
        stage = ST_CAVE_ISYNC;
        return;
    case ST_CAVE_ISYNC:
        /* Install B-chain readers BEFORE producers! */
        zf_chain_b_install_begin(&ch_text, ZF_HOOK_MENU_TEXT_VA, ZF_HOOK_MENU_TEXT_ORIG,
                                 ZF_PRAW_FN_TEXT_CHAIN_VA, cave_pa[0] + PRAW_OFF_CHAIN_TEXT);
        stage = ST_CHAIN_TEXT;
        return;
    case ST_CHAIN_TEXT:
        if (zf_chain_b_install_reply(&ch_text, rp)) return;
        if (!ch_text.ok) { err_code = 12u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        zf_chain_b_install_begin(&ch_iidx, ZF_HOOK_ICON_IDX_VA, ZF_HOOK_ICON_IDX_ORIG,
                                 ZF_PRAW_FN_IIDX_CHAIN_VA, cave_pa[0] + PRAW_OFF_CHAIN_IIDX);
        stage = ST_CHAIN_IIDX;
        return;
    case ST_CHAIN_IIDX:
        if (zf_chain_b_install_reply(&ch_iidx, rp)) return;
        if (!ch_iidx.ok) { err_code = 13u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        zf_chain_b_install_begin(&ch_ival, ZF_HOOK_ICON_VAL_VA, ZF_HOOK_ICON_VAL_ORIG,
                                 ZF_PRAW_FN_IVAL_CHAIN_VA, cave_pa[0] + PRAW_OFF_CHAIN_IVAL);
        stage = ST_CHAIN_IVAL;
        return;
    case ST_CHAIN_IVAL:
        if (zf_chain_b_install_reply(&ch_ival, rp)) return;
        if (!ch_ival.ok) { err_code = 14u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        cave_installed = 1u;
        sub_idx = 0u;
        stage = ST_HUB_U32_WR;
        return;
    case ST_HUB_U32_WR:
        if (++sub_idx < HUB_U32_COUNT) return;
        stage = ST_HUB_GREY_WR;
        return;
    case ST_HUB_GREY_WR:
        stage = ST_HUB_STEP_WR;
        return;
    case ST_HUB_STEP_WR:
        stage = ST_HUB_CLN;
        return;
    case ST_HUB_CLN:
        sub_idx = 0u;
        zf_patch_data_u64_begin(&p64, zf_praw_data64_patches[0].vma,
                                zf_praw_data64_patches[0].orig_v, zf_praw_data64_patches[0].new_v);
        stage = ST_INST_D64;
        return;
    case ST_INST_D64: {
        if (zf_patch_data_u64_reply(&p64, rp)) return;
        if (!p64.ok) { err_code = 15u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        const uint32_t n = (uint32_t)(sizeof(zf_praw_data64_patches) / sizeof(zf_praw_data64_patches[0]));
        if (++sub_idx < n) {
            zf_patch_data_u64_begin(&p64, zf_praw_data64_patches[sub_idx].vma,
                                    zf_praw_data64_patches[sub_idx].orig_v, zf_praw_data64_patches[sub_idx].new_v);
            return;
        }
        sub_idx = 0u;
        stage = ST_INST_D32_RD;
        return;
    }
    case ST_INST_D32_RD: {
        if (!rp || rp->result != FX_OK) { err_code = 16u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        const uint32_t cur = (uint32_t)rp->value[0];
        const ZfPrawData32Patch *d = &zf_praw_data32_patches[sub_idx];
        if (cur != d->orig_v && cur != d->new_v) { err_code = 17u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        if (cur == d->new_v) {
            const uint32_t n = (uint32_t)(sizeof(zf_praw_data32_patches) / sizeof(zf_praw_data32_patches[0]));
            if (++sub_idx < n) return;
            sub_idx = 0u;
            zf_patch_u32_dram_begin(&p32, zf_praw_text_patches[0].va,
                                    zf_praw_text_patches[0].orig_w, zf_praw_text_patches[0].new_w);
            stage = ST_INST_TEXT;
            return;
        }
        stage = ST_INST_D32_WR;
        return;
    }
    case ST_INST_D32_WR:
        stage = ST_INST_D32_CLN;
        return;
    case ST_INST_D32_CLN: {
        const uint32_t n = (uint32_t)(sizeof(zf_praw_data32_patches) / sizeof(zf_praw_data32_patches[0]));
        if (++sub_idx < n) { stage = ST_INST_D32_RD; return; }
        sub_idx = 0u;
        zf_patch_u32_dram_begin(&p32, zf_praw_text_patches[0].va,
                                zf_praw_text_patches[0].orig_w, zf_praw_text_patches[0].new_w);
        stage = ST_INST_TEXT;
        return;
    }
    case ST_INST_TEXT: {
        if (zf_patch_u32_dram_reply(&p32, rp)) return;
        if (!p32.ok) { err_code = 18u; stage = ui_ready ? ST_UI_STATUS : ST_UI_QUERY; return; }
        const uint32_t n = (uint32_t)(sizeof(zf_praw_text_patches) / sizeof(zf_praw_text_patches[0]));
        if (++sub_idx < n) {
            zf_patch_u32_dram_begin(&p32, zf_praw_text_patches[sub_idx].va,
                                    zf_praw_text_patches[sub_idx].orig_w, zf_praw_text_patches[sub_idx].new_w);
            return;
        }
        stage = ST_SAN_GET_E54;
        return;
    }
    case ST_SAN_GET_E54: {
        const uint32_t e54 = (rp && rp->result == FX_OK) ? (uint32_t)rp->value[0] : 4u;
        if (e54 < 3u || e54 > 5u) stage = ST_SAN_SET_E54;
        else stage = ST_SAN_GET_E56;
        return;
    }
    case ST_SAN_SET_E54:
        stage = ST_SAN_GET_E56;
        return;
    case ST_SAN_GET_E56: {
        const uint32_t e56 = (rp && rp->result == FX_OK) ? (uint32_t)rp->value[0] : 6u;
        if (e56 < 6u || e56 > 8u) stage = ST_SAN_SET_E56;
        else { zf_vidhub_set_alive_begin(&vh_alive, vh.hub_pa, ZF_MOD_PRAW, 1u); stage = ST_ALIVE_ON; }
        return;
    }
    case ST_SAN_SET_E56:
        zf_vidhub_set_alive_begin(&vh_alive, vh.hub_pa, ZF_MOD_PRAW, 1u);
        stage = ST_ALIVE_ON;
        return;
    case ST_ALIVE_ON:
        if (zf_vidhub_set_alive_reply(&vh_alive, rp)) return;
        zf_vidhub_rebuild_ptp_begin(&vh_ptp, vh.hub_pa);
        stage = ST_PTP_ON;
        return;
    case ST_PTP_ON:
        if (zf_vidhub_rebuild_ptp_reply(&vh_ptp, rp)) return;
        is_active = 1u;
        stage = ui_ready ? ST_UI_ENABLE : ST_UI_QUERY;
        return;

    /* Runtime Non-HQ / HQ switch */
    case ST_HQ_WR:
        stage = ST_HQ_CLN;
        return;
    case ST_HQ_CLN:
        begin_sel_save();
        stage = ST_SEL_SAVE;
        return;

    /* Safe disable / STOP sequence (producers restored BEFORE readers!) */
    case ST_OFF_GET_FT:
        if (rp && rp->result == FX_OK && (uint32_t)rp->value[0] == 5u) stage = ST_OFF_SET_FT;
        else { zf_vidhub_set_alive_begin(&vh_alive, vh.hub_pa, ZF_MOD_PRAW, 0u); stage = ST_OFF_ALIVE; }
        return;
    case ST_OFF_SET_FT:
        zf_vidhub_set_alive_begin(&vh_alive, vh.hub_pa, ZF_MOD_PRAW, 0u);
        stage = ST_OFF_ALIVE;
        return;
    case ST_OFF_ALIVE:
        if (zf_vidhub_set_alive_reply(&vh_alive, rp)) return;
        zf_vidhub_rebuild_ptp_begin(&vh_ptp, vh.hub_pa);
        stage = ST_OFF_PTP;
        return;
    case ST_OFF_PTP:
        if (zf_vidhub_rebuild_ptp_reply(&vh_ptp, rp)) return;
        sub_idx = 0u;
        zf_patch_u32_dram_begin(&p32, zf_praw_text_patches[0].va,
                                zf_praw_text_patches[0].new_w, zf_praw_text_patches[0].orig_w);
        stage = ST_OFF_TEXT;
        return;
    case ST_OFF_TEXT: {
        if (zf_patch_u32_dram_reply(&p32, rp)) return;
        const uint32_t n = (uint32_t)(sizeof(zf_praw_text_patches) / sizeof(zf_praw_text_patches[0]));
        if (++sub_idx < n) {
            zf_patch_u32_dram_begin(&p32, zf_praw_text_patches[sub_idx].va,
                                    zf_praw_text_patches[sub_idx].new_w, zf_praw_text_patches[sub_idx].orig_w);
            return;
        }
        sub_idx = 0u;
        stage = ST_OFF_D32_WR;
        return;
    }
    case ST_OFF_D32_WR:
        stage = ST_OFF_D32_CLN;
        return;
    case ST_OFF_D32_CLN: {
        const uint32_t n = (uint32_t)(sizeof(zf_praw_data32_patches) / sizeof(zf_praw_data32_patches[0]));
        if (++sub_idx < n) { stage = ST_OFF_D32_WR; return; }
        sub_idx = 0u;
        zf_patch_data_u64_begin(&p64, zf_praw_data64_patches[0].vma,
                                zf_praw_data64_patches[0].new_v, zf_praw_data64_patches[0].orig_v);
        stage = ST_OFF_D64;
        return;
    }
    case ST_OFF_D64: {
        if (zf_patch_data_u64_reply(&p64, rp)) return;
        const uint32_t n = (uint32_t)(sizeof(zf_praw_data64_patches) / sizeof(zf_praw_data64_patches[0]));
        if (++sub_idx < n) {
            zf_patch_data_u64_begin(&p64, zf_praw_data64_patches[sub_idx].vma,
                                    zf_praw_data64_patches[sub_idx].new_v, zf_praw_data64_patches[sub_idx].orig_v);
            return;
        }
        sub_idx = 0u;
        stage = ST_OFF_HUB_U32;
        return;
    }
    case ST_OFF_HUB_U32:
        if (++sub_idx < HUB_U32_COUNT) return;
        stage = ST_OFF_HUB_GREY;
        return;
    case ST_OFF_HUB_GREY:
        stage = ST_OFF_HUB_STEP;
        return;
    case ST_OFF_HUB_STEP:
        stage = ST_OFF_HUB_CLN;
        return;
    case ST_OFF_HUB_CLN:
        stage = ST_OFF_CAVE_DIS;
        return;
    case ST_OFF_CAVE_DIS:
        stage = ST_OFF_CAVE_CLN;
        return;
    case ST_OFF_CAVE_CLN:
        is_active = 0u;
        if (stopping) { stage = ST_DONE; return; }
        begin_sel_save();
        stage = ST_SEL_SAVE;
        return;

    case ST_SEL_SAVE:
        if (zf_sel_reply(&sel, rp)) return;
        stage = ST_UI_ENABLE;
        return;

    case ST_UI_QUERY:
        if (rp && rp->result == FX_OK && rp->bytes >= (uint32_t)sizeof(FxUiInfo)) {
            FxUiInfo info;
            for (uint32_t i = 0u; i < (uint32_t)sizeof(info); ++i) ((uint8_t *)&info)[i] = rp->data[i];
            ui_caps = info.capabilities;
        }
        stage = ST_UI_PAGE;
        return;
    case ST_UI_PAGE:   stage = ST_UI_ENABLE; return;
    case ST_UI_ENABLE: stage = ST_UI_MODE;   return;
    case ST_UI_MODE:   stage = ST_UI_WARN;   return;
    case ST_UI_WARN:   stage = ST_UI_STATUS; return;
    case ST_UI_STATUS:
        ui_ready = 1u;
        stage = ST_IDLE_POLL;
        return;

    case ST_IDLE_POLL: {
        if (stopping) { start_disable_sequence(); return; }
        if (!rp || rp->result != FX_OK || rp->bytes != sizeof(FxUiEvent)) return;
        FxUiEvent ev;
        for (uint32_t i = 0u; i < (uint32_t)sizeof(ev); ++i) ((uint8_t *)&ev)[i] = rp->data[i];
        if (ev.event == FX_INPUT_CHANGE) {
            if (ev.control == UI_ENABLE_ID) {
                const uint32_t nv = ev.value ? 1u : 0u;
                if (nv != want_enable) {
                    want_enable = nv;
                    if (want_enable) start_enable_sequence();
                    else start_disable_sequence();
                }
            } else if (ev.control == UI_MODE_ID) {
                const uint32_t nhq = ev.value ? 1u : 0u;
                if (nhq != want_hq) {
                    want_hq = nhq;
                    if (is_active) stage = ST_HQ_WR;
                    else { begin_sel_save(); stage = ST_SEL_SAVE; }
                }
            }
        }
        return;
    }
    default:
        return;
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
        if (!client.pending) {
            start_disable_sequence();
            if (stage == ST_DONE) return 0;
        }
    }

    if (stage == ST_INIT) {
        stage = ST_OPEN_MACH;
    } else if (client.pending) {
        FxServiceReply rp;
        FxResult taken = fx_sdk_take(&client, api, &rp);
        if (taken == FX_BUSY) return 0;
        if (taken != FX_OK) { stage = ST_DONE; return 0; }
        if (rp.result != FX_BUSY) handle_reply(&rp);
    }

    switch (stage) {
    case ST_OPEN_MACH:  (void)fx_sdk_open(&client, api, "core.machine", 1u); break;
    case ST_OPEN_TRANS: (void)fx_sdk_open(&client, api, "core.translation", 1u); break;
    case ST_DECL_PGET:  (void)submit_decl_fn(api, "zf.praw.pget", ZF_FW_PROP_GET); break;
    case ST_OPEN_PGET:  (void)fx_sdk_open(&client, api, "zf.praw.pget", 1u); break;
    case ST_DECL_PSET:  (void)submit_decl_fn(api, "zf.praw.pset", ZF_FW_PROP_SET); break;
    case ST_OPEN_PSET:  (void)fx_sdk_open(&client, api, "zf.praw.pset", 1u); break;
    case ST_SEL_LOAD:
    case ST_SEL_SAVE:   (void)zf_sel_submit(&sel, &client, api); break;
    case ST_IDLE_CHECK: (void)zf_idle_gate_submit(&idle_g, &client, api, mach_h); break;
    case ST_VH_ENSURE:  (void)zf_vidhub_ensure_submit(&vh, &client, api, trans_h, mach_h); break;
    case ST_ROG_ENSURE: (void)zf_vidhub_ensure_raw_og_submit(&rog, &client, api, trans_h, mach_h); break;
    case ST_CAVE_XL_R:  (void)zf_submit_xl_read(&client, api, trans_h, ZF_PRAW_CAVE_VA + (uint64_t)sub_idx * 0x1000u); break;
    case ST_CAVE_XL_W:  (void)zf_submit_xl_write(&client, api, trans_h, cave_pa[sub_idx]); break;
    case ST_CAVE_WR: {
        const uint32_t byte_off = sub_idx * 4u;
        const uint64_t dst_pa = cave_pa[byte_off >> 12] + (byte_off & 0xfffu);
        if (sub_idx + 1u < ZF_PRAW_CAVE_WORDS && ((byte_off & 0xfffu) <= 0xff8u) && ((dst_pa & 7u) == 0u)) {
            const uint64_t q = (uint64_t)zf_praw_cave_words[sub_idx] | ((uint64_t)zf_praw_cave_words[sub_idx + 1u] << 32u);
            (void)zf_submit_mach_write(&client, api, mach_h, dst_pa, q, 8u);
        } else {
            (void)zf_submit_mach_write(&client, api, mach_h, dst_pa, zf_praw_cave_words[sub_idx], 4u);
        }
        break;
    }
    case ST_CAVE_HDR_PA:  (void)zf_submit_mach_write(&client, api, mach_h, cave_pa[0] + PRAW_OFF_CAVE_RW_PA, cave_pa[0], 8u); break;
    case ST_CAVE_HDR_HQ:  (void)zf_submit_mach_write(&client, api, mach_h, cave_pa[0] + PRAW_OFF_WANT_HQ, want_hq, 4u); break;
    case ST_CAVE_HDR_LHQ: (void)zf_submit_mach_write(&client, api, mach_h, cave_pa[0] + PRAW_OFF_LATCHED_HQ, want_hq, 4u); break;
    case ST_CAVE_HDR_EN:  (void)zf_submit_mach_write(&client, api, mach_h, cave_pa[0] + PRAW_OFF_ENABLED, 1u, 4u); break;
    case ST_CAVE_CLN:     (void)zf_submit_mach_clean(&client, api, mach_h, cave_pa[0], ZF_PRAW_CAVE_USED_BYTES); break;
    case ST_CAVE_ISYNC:   (void)zf_submit_mach_isync(&client, api, mach_h, ZF_PRAW_CAVE_VA, ZF_PRAW_CAVE_USED_BYTES); break;
    case ST_CHAIN_TEXT:   (void)zf_chain_b_install_submit(&ch_text, &client, api, trans_h, mach_h); break;
    case ST_CHAIN_IIDX:   (void)zf_chain_b_install_submit(&ch_iidx, &client, api, trans_h, mach_h); break;
    case ST_CHAIN_IVAL:   (void)zf_chain_b_install_submit(&ch_ival, &client, api, trans_h, mach_h); break;
    case ST_HUB_U32_WR:
        (void)zf_submit_mach_write(&client, api, mach_h, vh.hub_pa + hub_u32_edits[sub_idx].off, hub_u32_edits[sub_idx].val, 4u);
        break;
    case ST_HUB_GREY_WR:
        (void)zf_submit_mach_write(&client, api, mach_h, vh.hub_pa + ZF_VH_OFF_IMENU_GREY + 4u * 8u, ZF_PRAW_GREY_TBL_VA, 8u);
        break;
    case ST_HUB_STEP_WR:
        (void)zf_submit_mach_write(&client, api, mach_h, vh.hub_pa + ZF_VH_OFF_W_STEP_AE + 8u, 9u, 2u);
        break;
    case ST_HUB_CLN:
        (void)zf_submit_mach_clean(&client, api, mach_h, vh.hub_pa, ZF_VIDHUB_BYTES);
        break;
    case ST_INST_D64:
    case ST_OFF_D64:
        (void)zf_patch_data_u64_submit(&p64, &client, api, mach_h);
        break;
    case ST_INST_D32_RD:
        (void)zf_submit_mach_read(&client, api, mach_h, zf_praw_data32_patches[sub_idx].vma, 4u);
        break;
    case ST_INST_D32_WR:
        (void)zf_submit_mach_write(&client, api, mach_h, zf_praw_data32_patches[sub_idx].vma, zf_praw_data32_patches[sub_idx].new_v, 4u);
        break;
    case ST_INST_D32_CLN:
    case ST_OFF_D32_CLN:
        (void)zf_submit_mach_clean(&client, api, mach_h, zf_praw_data32_patches[sub_idx].vma, 4u);
        break;
    case ST_INST_TEXT:
    case ST_OFF_TEXT:
        (void)zf_patch_u32_dram_submit(&p32, &client, api, trans_h, mach_h);
        break;
    case ST_SAN_GET_E54:  (void)submit_prop_get(api, PROP_E54_ID); break;
    case ST_SAN_SET_E54:  (void)submit_prop_set(api, PROP_E54_ID, 4u); break;
    case ST_SAN_GET_E56:  (void)submit_prop_get(api, PROP_E56_ID); break;
    case ST_SAN_SET_E56:  (void)submit_prop_set(api, PROP_E56_ID, 6u); break;
    case ST_ALIVE_ON:
    case ST_OFF_ALIVE:    (void)zf_vidhub_set_alive_submit(&vh_alive, &client, api, mach_h); break;
    case ST_PTP_ON:
    case ST_OFF_PTP:      (void)zf_vidhub_rebuild_ptp_submit(&vh_ptp, &client, api, trans_h, mach_h); break;
    case ST_HQ_WR:        (void)zf_submit_mach_write(&client, api, mach_h, cave_pa[0] + PRAW_OFF_WANT_HQ, want_hq, 4u); break;
    case ST_HQ_CLN:       (void)zf_submit_mach_clean(&client, api, mach_h, cave_pa[0] + PRAW_OFF_WANT_HQ, 4u); break;
    case ST_OFF_GET_FT:   (void)submit_prop_get(api, PROP_FT_ID); break;
    case ST_OFF_SET_FT:   (void)submit_prop_set(api, PROP_FT_ID, 2u); break;
    case ST_OFF_D32_WR:
        (void)zf_submit_mach_write(&client, api, mach_h, zf_praw_data32_patches[sub_idx].vma, zf_praw_data32_patches[sub_idx].orig_v, 4u);
        break;
    case ST_OFF_HUB_U32:
        (void)zf_submit_mach_write(&client, api, mach_h, vh.hub_pa + hub_u32_edits[sub_idx].off, hub_u32_edits[sub_idx].stock, 4u);
        break;
    case ST_OFF_HUB_GREY:
        (void)zf_submit_mach_write(&client, api, mach_h, vh.hub_pa + ZF_VH_OFF_IMENU_GREY + 4u * 8u, UINT64_C(0x437fd77c), 8u);
        break;
    case ST_OFF_HUB_STEP:
        (void)zf_submit_mach_write(&client, api, mach_h, vh.hub_pa + ZF_VH_OFF_W_STEP_AE + 8u, 10u, 2u);
        break;
    case ST_OFF_HUB_CLN:
        (void)zf_submit_mach_clean(&client, api, mach_h, vh.hub_pa, ZF_VIDHUB_BYTES);
        break;
    case ST_OFF_CAVE_DIS:
        (void)zf_submit_mach_write(&client, api, mach_h, cave_pa[0] + PRAW_OFF_ENABLED, 0u, 4u);
        break;
    case ST_OFF_CAVE_CLN:
        (void)zf_submit_mach_clean(&client, api, mach_h, cave_pa[0] + PRAW_OFF_ENABLED, 4u);
        break;
    case ST_UI_QUERY:     (void)fx_sdk_ui_query(&client, api, 0u); break;
    case ST_UI_PAGE:
    case ST_UI_ENABLE:
    case ST_UI_MODE:
    case ST_UI_WARN:
    case ST_UI_STATUS:    (void)submit_ui(api, stage); break;
    case ST_IDLE_POLL:    (void)fx_sdk_events(&client, api); break;
    case ST_DONE:
    default:
        break;
    }
    return 0;
}
