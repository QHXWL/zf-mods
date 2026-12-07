/* zf-prores.wlm — Standalone Apple ProRes 422 4-Tier + 9-Mode Video Module for Nikon Zf C 3.01.
 *
 * Target: Stock Nikon Zf C 3.01 (stock Zf C 3.01) + Fenestra SDK (zero EG reflash required).
 * Cave Slice: Slice 1 (0x41294000..0x41296FFF, 12 KiB) + Shared ZfVidHub (Slice 0A, 0x4128C000).
 * Persistence: /FENESTRA/zfpr.sel ("zf-prores g=<0..3> e=<0..1>\n") via common/zf_sel.h.
 *
 * Features:
 *   - Enables native Video File Type row 0x3034 (ft=4) + all 9 built-in ProRes 422 modes
 *     (UHD 60/50/30/25/24p + FHD 120/100/60/50p) in Video Menu, i-Menu (widget 0xAC), Dial, DISP, PTP.
 *   - Resizes IMBS Mode 2 UHD ring buffer (180 -> 140 frames) to fit Zf DRAM plans.
 *   - Runtime 4-tier compression switcher inside Fenestra plugin menu ONLY (no Subpage 0x4D touch):
 *       0 = HQ (apch)    220/220 (~1028M / 128 MB/s at 4K30p)
 *       1 = 422 (apcn)   147/220 (~687M  /  86 MB/s at 4K30p)
 *       2 = LT (apcs)    102/220 (~476M  /  60 MB/s at 4K30p, V90 safe)
 *       3 = Proxy (apco)  45/220 (~210M  /  26 MB/s at 4K30p)
 *   - Anchor-hold grade latch at recording start (cave_type -> latched_grade via cave_rw_pa)
 *     so .MOV stsd always matches actual encoder compression even if tier changes mid-recording.
 *   - Explicit Enable/Disable switch in Fenestra UI for clean full restore to stock via Fenestra.
 */
#include "../common/zf_suite_abi.h"
#include "../common/zf_vidhub_init.h"
#include "zf_prores_payload.h"

enum {
    UI_PAGE_ID   = 1u,
    UI_ENABLE_ID = 2u,
    UI_GRADE_ID  = 3u,
    UI_MODE_ID   = 4u,
    UI_RATES_ID  = 5u,
    UI_STATUS_ID = 6u
};

#define GRADE_COUNT             4u
#define MOVIE_POLL_EVERY        16u
#define ZF_MOVIE_SETTINGS_ADDR  ZF_FW_E07_FT
#define ZF_MOVIE_SETTINGS_BYTES 0x210u  /* covers E07 (+0x000), E47 (+0x208), E48 (+0x20C) */
#define MOV_OFF_FT              0x000u
#define MOV_OFF_422_SIZE        0x208u
#define MOV_OFF_422_RATE        0x20cu
#define FT_PRORES_422           4u

/* Disjoint ZfVidHub offsets owned exclusively by zf-prores */
#define VH_FT3034_LABEL_OFF     (ZF_VH_OFF_FT_ROWS + 3u * 44u + 0u)
#define VH_FT3034_HELP_OFF      (ZF_VH_OFF_FT_ROWS + 3u * 44u + 4u)
#define VH_TONE_SDR_HELP_OFF    (ZF_VH_OFF_TONE_ROWS + 4u * 44u + 4u)
#define VH_TONE_LOG_HELP_OFF    (ZF_VH_OFF_TONE_ROWS + 5u * 44u + 4u)
#define VH_FS_SUB_FT4_OFF       (ZF_VH_OFF_FS_SUBTITLES + 4u)

#define STOCK_TID_DISABLE       0x0404u
#define STOCK_TID_HELP_H265     0x0919u
#define STOCK_TID_HELP_TONE     0x08a5u

static const char GRADE_LABELS[GRADE_COUNT][16] = {
    ZF_UI_STR("HQ (apch)"),
    ZF_UI_STR("422 (apcn)"),
    ZF_UI_STR("LT (apcs)"),
    ZF_UI_STR("Proxy (apco)")
};

static const uint32_t GRADE_SCALE_NUM[GRADE_COUNT] = { 220u, 147u, 102u, 45u };
static const char RATE_LABELS[9][6] = { "", "", "120p", "100p", "60p", "50p", "30p", "25p", "24p" };

static uint32_t prores422_hq_mibps(uint32_t size, uint32_t rate) {
    static const uint16_t uhd[9] = { 0u, 0u, 0u, 0u, 1960u, 1640u, 980u, 820u, 790u };
    static const uint16_t fhd[9] = { 0u, 0u, 980u, 820u, 490u, 410u, 0u, 0u, 0u };
    if (rate > 8u) return 0u;
    if (size == 2u) return uhd[rate];
    if (size == 1u) return fhd[rate];
    return 0u;
}

static uint32_t scaled_mibps(uint32_t hq_mibps, uint32_t grade) {
    const uint32_t num = GRADE_SCALE_NUM[grade < GRADE_COUNT ? grade : 0u];
    return (hq_mibps * num + 110u) / 220u;
}

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8u) | ((uint32_t)p[2] << 16u) | ((uint32_t)p[3] << 24u);
}

static void copy_str(char *dst, uint32_t cap, const char *src) {
    if (!dst || !cap) return;
    uint32_t i = 0u;
    while (src && src[i] && i + 1u < cap) { dst[i] = src[i]; ++i; }
    dst[i] = '\0';
}

static uint32_t append_str(char *dst, uint32_t pos, uint32_t cap, const char *src) {
    if (!dst || pos + 1u >= cap) return pos;
    while (src && *src && pos + 1u < cap) dst[pos++] = *src++;
    dst[pos] = '\0';
    return pos;
}

static uint32_t append_u32(char *dst, uint32_t pos, uint32_t cap, uint32_t val) {
    char d[12];
    uint32_t n = 0u;
    do { d[n++] = (char)('0' + (val % 10u)); val /= 10u; } while (val && n < (uint32_t)sizeof(d));
    while (n && pos + 1u < cap) dst[pos++] = d[--n];
    if (pos < cap) dst[pos] = '\0';
    return pos;
}

enum {
    ST_OPEN_TRANS = 0u,
    ST_OPEN_MACH,
    ST_DECL_MOVIE,
    ST_OPEN_MOVIE,
    ST_READ_MOVIE_BOOT,
    ST_SEL_LOAD,
    ST_IDLE_BOOT,
    ST_VIDHUB_ENSURE,
    ST_CAVE_XL_R,
    ST_CAVE_XL_W,
    ST_CAVE_UPLOAD,
    ST_CAVE_WR_RWPA,
    ST_CAVE_WR_STATE,
    ST_CAVE_CLN,
    ST_CAVE_ISYNC,
    ST_CHAIN_TEXT,
    ST_APPLY_IDLE_CHECK,
    ST_APPLY_HUB_WR,
    ST_APPLY_HUB_CLN,
    ST_APPLY_CAVE_EN,
    ST_APPLY_CAVE_EN_CLN,
    ST_APPLY_TEXT,
    ST_APPLY_ALIVE,
    ST_APPLY_PTP,
    ST_GRADE_CHECK_MW,
    ST_GRADE_WR_ACTIVE,
    ST_GRADE_WR_LATCH,
    ST_GRADE_CLN,
    ST_SEL_SAVE,
    ST_SEL_MAINT,
    ST_UI_QUERY,
    ST_UI_PAGE,
    ST_UI_ENABLE,
    ST_UI_GRADE,
    ST_UI_MODE,
    ST_UI_RATES,
    ST_UI_STATUS,
    ST_IDLE_POLL,
    ST_READ_MOVIE_POLL,
    ST_REFRESH_ENABLE,
    ST_REFRESH_GRADE,
    ST_REFRESH_MODE,
    ST_REFRESH_RATES,
    ST_REFRESH_STATUS,
    ST_DISABLED
};

static FxSdkClient client;
static uint32_t stage;
static uint32_t stopping;
static uint32_t ui_caps;
static uint32_t initial_ui_done;

static uint64_t trans_h;
static uint64_t mach_h;
static uint64_t movie_h;

static ZfSel sel;
static ZfIdleGate idle_gate;
static ZfVidHubInit vh_init;
static ZfVidHubAlive vh_alive;
static ZfVidHubPtpSync vh_ptp;
static ZfChainB ch_text;
static ZfPatchU32Dram p32;

static uint64_t cave_pa;
static uint64_t cave_page_pa[ZF_PRORES_CAVE_PAGES];
static uint32_t sub_idx;

static uint32_t enabled = 1u;       /* 1 = active, 0 = disabled (restored to stock) */
static uint32_t want_enabled = 1u;  /* requested enable state */
static uint32_t active_grade = 0u;  /* 0=HQ, 1=422, 2=LT, 3=Proxy */
static uint32_t hooks_live = 0u;    /* 1 if 19 .text patches are applied */
static uint32_t preflight_err = 0u;
static uint32_t busy_reject = 0u;
static uint32_t save_pending = 0u;
static uint32_t idle_polls = 0u;
static uint32_t boot_idle_retries = 0u;

static uint32_t movie_ok = 0u;
static uint32_t movie_ft = 0u;
static uint32_t movie_size = 0u;
static uint32_t movie_rate = 0u;

/* Hub write step descriptors (5 u32 entries in ZfVidHub owned by zf-prores) */
static uint32_t hub_wr_off(uint32_t idx) {
    switch (idx) {
    case 0u: return VH_FT3034_LABEL_OFF;
    case 1u: return VH_FT3034_HELP_OFF;
    case 2u: return VH_TONE_SDR_HELP_OFF;
    case 3u: return VH_TONE_LOG_HELP_OFF;
    default: return VH_FS_SUB_FT4_OFF;
    }
}

static uint32_t hub_wr_val(uint32_t idx, uint32_t en) {
    if (!en) return STOCK_TID_DISABLE;
    switch (idx) {
    case 0u: return ZF_PRORES_TID_FT;
    case 1u: return STOCK_TID_HELP_H265;
    case 2u: return STOCK_TID_HELP_TONE;
    case 3u: return STOCK_TID_HELP_TONE;
    default: return ZF_PRORES_TID_FT;
    }
}

static void start_sel_save(void) {
    char buf[ZF_SEL_TEXT_CAP];
    const uint32_t vals[2] = { active_grade & 3u, enabled ? 1u : 0u };
    const uint32_t n = zf_sel_put_kv(buf, (uint32_t)sizeof(buf), "zf-prores", "ge", vals, 2u);
    zf_sel_begin_save(&sel, buf, n);
    save_pending = 0u;
    stage = ST_SEL_SAVE;
}

static void begin_text_patch(uint32_t idx, uint32_t enable_flag) {
    const ZfProResTextPatch *pt = &zf_prores_text_patches[idx];
    if (enable_flag) {
        zf_patch_u32_dram_begin(&p32, (uint64_t)pt->va, pt->orig_w, pt->new_w);
    } else {
        zf_patch_u32_dram_begin(&p32, (uint64_t)pt->va, pt->new_w, pt->orig_w);
    }
}

static void format_mode_text(char *out, uint32_t cap) {
    uint32_t pos = 0u;
    out[0] = '\0';
    if (!movie_ok) { append_str(out, pos, cap, ZF_UI_STR("Unreadable")); return; }
    if (movie_ft != FT_PRORES_422) { append_str(out, pos, cap, ZF_UI_STR("Not ProRes 422")); return; }
    if (movie_size == 2u) pos = append_str(out, pos, cap, "3840x2160 ");
    else if (movie_size == 1u) pos = append_str(out, pos, cap, "1920x1080 ");
    else pos = append_str(out, pos, cap, "422 ");
    if (movie_rate >= 2u && movie_rate <= 8u) append_str(out, pos, cap, RATE_LABELS[movie_rate]);
    else append_str(out, pos, cap, "-");
}

static void format_rates_text(char *out, uint32_t cap) {
    uint32_t pos = 0u;
    out[0] = '\0';
    if (!movie_ok || movie_ft != FT_PRORES_422) { append_str(out, pos, cap, "-"); return; }
    const uint32_t mibps = scaled_mibps(prores422_hq_mibps(movie_size, movie_rate), active_grade);
    if (mibps == 0u) { append_str(out, pos, cap, "-"); return; }
    const uint64_t bps = (uint64_t)mibps * UINT64_C(1048576);
    const uint32_t mbps = (uint32_t)((bps + 500000u) / 1000000u);
    const uint32_t mbyte = (mbps + 4u) / 8u;
    pos = append_u32(out, pos, cap, mbps);
    pos = append_str(out, pos, cap, "M ");
    pos = append_u32(out, pos, cap, mbyte);
    pos = append_str(out, pos, cap, "MB ");
    if (mbyte <= 78u) append_str(out, pos, cap, "V90");
    else append_str(out, pos, cap, "UHS2");
}

static void format_status_text(char *out, uint32_t cap) {
    uint32_t pos = 0u;
    out[0] = '\0';
    if (preflight_err) {
        pos = append_str(out, pos, cap, ZF_UI_STR("Preflight Error"));
    } else if (busy_reject) {
        pos = append_str(out, pos, cap, ZF_UI_STR("Busy (Recording)"));
    } else if (!enabled) {
        pos = append_str(out, pos, cap, ZF_UI_STR("Disabled (Stock)"));
    } else if (hooks_live) {
        pos = append_str(out, pos, cap, ZF_UI_STR("Active: "));
        pos = append_str(out, pos, cap, GRADE_LABELS[active_grade < GRADE_COUNT ? active_grade : 0u]);
    } else {
        pos = append_str(out, pos, cap, ZF_UI_STR("Standby"));
    }
    append_str(out, pos, cap, zf_sel_save_suffix(&sel));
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
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("ProRes 422"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("422 Tiers and 9 Native Modes"));
    } else if (st == ST_UI_ENABLE || st == ST_REFRESH_ENABLE) {
        c.id = UI_ENABLE_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_SWITCH;
        c.value = enabled ? 1u : 0u;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Enable"));
        copy_str(c.text, (uint32_t)sizeof(c.text), enabled ? ZF_UI_STR("On (9 Modes)") : ZF_UI_STR("Off (Stock)"));
    } else if (st == ST_UI_GRADE || st == ST_REFRESH_GRADE) {
        c.id = UI_GRADE_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_CHOICE;
        c.option_count = GRADE_COUNT;
        c.value = active_grade < GRADE_COUNT ? active_grade : 0u;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Tier"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("ProRes 422 Profile"));
        for (uint32_t i = 0u; i < GRADE_COUNT; ++i) {
            copy_str(c.options[i], (uint32_t)sizeof(c.options[i]), GRADE_LABELS[i]);
        }
    } else if (st == ST_UI_MODE || st == ST_REFRESH_MODE) {
        c.id = UI_MODE_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Frame Size/Rate"));
        format_mode_text(c.text, (uint32_t)sizeof(c.text));
    } else if (st == ST_UI_RATES || st == ST_REFRESH_RATES) {
        c.id = UI_RATES_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Bit Rate"));
        format_rates_text(c.text, (uint32_t)sizeof(c.text));
    } else {
        c.id = UI_STATUS_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Status"));
        format_status_text(c.text, (uint32_t)sizeof(c.text));
    }
    return fx_sdk_ui(&client, api, &c);
}

static void finish_apply_step(void) {
    if (stopping) { stage = ST_DISABLED; return; }
    if (!initial_ui_done) { stage = ST_UI_QUERY; return; }
    stage = ST_REFRESH_ENABLE;
}

int fenestra_module_entry(const FxModuleServices *base) {
    if (!base || base->bytes != sizeof(FxServiceModule)) return 1;
    const FxServiceModule *api = (const FxServiceModule *)base;
    if (api->service_abi != FX_SERVICE_ABI) return 2;
    const uint32_t req = FX_SDK_MENU | FX_SDK_BINDING | FX_SDK_NATIVE;
    if ((api->capabilities & req) != req) return 0;

    if (api->event == FX_EVENT_STOP && !stopping) {
        stopping = 1u;
        want_enabled = 0u;
        if (!client.pending) {
            if (hooks_live && vh_init.ok && cave_pa) {
                sub_idx = 0u;
                stage = ST_APPLY_HUB_WR;
            } else {
                stage = ST_DISABLED;
                return 0;
            }
        }
    }

    if (client.pending) {
        FxServiceReply reply;
        const FxResult taken = fx_sdk_take(&client, api, &reply);
        if (taken == FX_BUSY) return 0;
        if (taken != FX_OK) { stage = ST_DISABLED; return 0; }
        if (reply.result != FX_BUSY) {
            switch (stage) {
            case ST_OPEN_TRANS:
                if (reply.result == FX_OK && reply.value[0]) {
                    trans_h = reply.value[0];
                    stage = ST_OPEN_MACH;
                } else {
                    preflight_err = 1u;
                    stage = ST_UI_QUERY;
                }
                break;
            case ST_OPEN_MACH:
                if (reply.result == FX_OK && reply.value[0]) {
                    mach_h = reply.value[0];
                    stage = ST_DECL_MOVIE;
                } else {
                    preflight_err = 1u;
                    stage = ST_UI_QUERY;
                }
                break;
            case ST_DECL_MOVIE:
                stage = (reply.result == FX_OK || reply.result == FX_STATE) ? ST_OPEN_MOVIE : ST_SEL_LOAD;
                if (stage == ST_SEL_LOAD) zf_sel_begin_load(&sel, ZF_SEL_BASE_PRORES);
                break;
            case ST_OPEN_MOVIE:
                if (reply.result == FX_OK && reply.value[0]) {
                    movie_h = reply.value[0];
                    stage = ST_READ_MOVIE_BOOT;
                } else {
                    zf_sel_begin_load(&sel, ZF_SEL_BASE_PRORES);
                    stage = ST_SEL_LOAD;
                }
                break;
            case ST_READ_MOVIE_BOOT:
                if (reply.result == FX_OK && reply.bytes == ZF_MOVIE_SETTINGS_BYTES) {
                    movie_ok = 1u;
                    movie_ft = le32(reply.data + MOV_OFF_FT);
                    movie_size = le32(reply.data + MOV_OFF_422_SIZE);
                    movie_rate = le32(reply.data + MOV_OFF_422_RATE);
                }
                zf_sel_begin_load(&sel, ZF_SEL_BASE_PRORES);
                stage = ST_SEL_LOAD;
                break;
            case ST_SEL_LOAD:
                if (!zf_sel_reply(&sel, &reply)) {
                    uint32_t g = 0u, e = 1u;
                    if (zf_sel_kv(&sel, "g", &g) && g < GRADE_COUNT) {
                        active_grade = g;
                        zf_sel_restored(&sel);
                    }
                    if (zf_sel_kv(&sel, "e", &e) && e <= 1u) {
                        enabled = e;
                        want_enabled = e;
                        zf_sel_restored(&sel);
                    }
                    zf_idle_gate_begin(&idle_gate);
                    stage = ST_IDLE_BOOT;
                }
                break;
            case ST_IDLE_BOOT:
                if (!zf_idle_gate_reply(&idle_gate, &reply)) {
                    if (idle_gate.is_idle) {
                        zf_vidhub_ensure_begin(&vh_init, ZF_MOD_PRORES);
                        stage = ST_VIDHUB_ENSURE;
                    } else if (++boot_idle_retries < 32u) {
                        zf_idle_gate_begin(&idle_gate);
                    } else {
                        preflight_err = 1u;
                        stage = ST_UI_QUERY;
                    }
                }
                break;
            case ST_VIDHUB_ENSURE:
                if (!zf_vidhub_ensure_reply(&vh_init, &reply)) {
                    if (vh_init.ok) {
                        sub_idx = 0u;
                        stage = ST_CAVE_XL_R;
                    } else {
                        preflight_err = 1u;
                        stage = ST_UI_QUERY;
                    }
                }
                break;
            case ST_CAVE_XL_R: {
                uint64_t pa = 0u;
                const uint64_t va = ZF_PRORES_CAVE_VA + (uint64_t)sub_idx * 0x1000u;
                if (!zf_pa_from_reply(&reply, va, &pa) ||
                    (sub_idx > 0u && pa != cave_page_pa[0] + (uint64_t)sub_idx * 0x1000u)) {
                    preflight_err = 1u;
                    stage = ST_UI_QUERY;
                } else {
                    cave_page_pa[sub_idx] = pa;
                    stage = ST_CAVE_XL_W;
                }
                break;
            }
            case ST_CAVE_XL_W:
                if (!zf_pa_from_reply(&reply, cave_page_pa[sub_idx], 0)) {
                    preflight_err = 1u;
                    stage = ST_UI_QUERY;
                } else if (++sub_idx < ZF_PRORES_CAVE_PAGES) {
                    stage = ST_CAVE_XL_R;
                } else {
                    cave_pa = cave_page_pa[0];
                    sub_idx = 0u;
                    stage = ST_CAVE_UPLOAD;
                }
                break;
            case ST_CAVE_UPLOAD:
                if (reply.result != FX_OK) {
                    preflight_err = 1u;
                    stage = ST_UI_QUERY;
                } else if (++sub_idx >= ZF_PRORES_PAYLOAD_QWORDS) {
                    stage = ST_CAVE_WR_RWPA;
                }
                break;
            case ST_CAVE_WR_RWPA:
                if (reply.result != FX_OK) { preflight_err = 1u; stage = ST_UI_QUERY; }
                else { sub_idx = 0u; stage = ST_CAVE_WR_STATE; }
                break;
            case ST_CAVE_WR_STATE:
                if (reply.result != FX_OK) { preflight_err = 1u; stage = ST_UI_QUERY; }
                else if (++sub_idx >= 3u) stage = ST_CAVE_CLN;
                break;
            case ST_CAVE_CLN:
                stage = ST_CAVE_ISYNC;
                break;
            case ST_CAVE_ISYNC:
                zf_chain_b_install_begin(
                    &ch_text,
                    ZF_HOOK_MENU_TEXT_VA,
                    ZF_HOOK_MENU_TEXT_ORIG,
                    ZF_PRORES_CAVE_VA + ZF_PRORES_OFF_TEXT_HANDLER,
                    cave_pa + ZF_PRORES_OFF_CHAIN_TEXT
                );
                stage = ST_CHAIN_TEXT;
                break;
            case ST_CHAIN_TEXT:
                if (!zf_chain_b_install_reply(&ch_text, &reply)) {
                    if (!ch_text.ok) {
                        preflight_err = 1u;
                        stage = ST_UI_QUERY;
                    } else if (want_enabled) {
                        sub_idx = 0u;
                        stage = ST_APPLY_HUB_WR;
                    } else {
                        enabled = 0u;
                        zf_vidhub_set_alive_begin(&vh_alive, vh_init.hub_pa, ZF_MOD_PRORES, 0u);
                        stage = ST_APPLY_ALIVE;
                    }
                }
                break;

            /* ---- Enable / Disable Transition (Idle-Gated) ---- */
            case ST_APPLY_IDLE_CHECK:
                if (!zf_idle_gate_reply(&idle_gate, &reply)) {
                    if (idle_gate.is_idle) {
                        busy_reject = 0u;
                        sub_idx = 0u;
                        stage = ST_APPLY_HUB_WR;
                    } else {
                        busy_reject = 1u;
                        want_enabled = enabled;
                        stage = ST_REFRESH_ENABLE;
                    }
                }
                break;
            case ST_APPLY_HUB_WR:
                if (reply.result != FX_OK) { preflight_err = 1u; finish_apply_step(); break; }
                if (++sub_idx >= 5u) stage = ST_APPLY_HUB_CLN;
                break;
            case ST_APPLY_HUB_CLN:
                stage = ST_APPLY_CAVE_EN;
                break;
            case ST_APPLY_CAVE_EN:
                stage = ST_APPLY_CAVE_EN_CLN;
                break;
            case ST_APPLY_CAVE_EN_CLN:
                sub_idx = want_enabled ? 0u : (ZF_PRORES_PATCH_COUNT - 1u);
                begin_text_patch(sub_idx, want_enabled);
                stage = ST_APPLY_TEXT;
                break;
            case ST_APPLY_TEXT:
                if (!zf_patch_u32_dram_reply(&p32, &reply)) {
                    if (!p32.ok) {
                        preflight_err = 1u;
                        finish_apply_step();
                        break;
                    }
                    if (want_enabled) {
                        if (++sub_idx < ZF_PRORES_PATCH_COUNT) {
                            begin_text_patch(sub_idx, 1u);
                            break;
                        }
                        hooks_live = 1u;
                        enabled = 1u;
                    } else {
                        if (sub_idx > 0u) {
                            --sub_idx;
                            begin_text_patch(sub_idx, 0u);
                            break;
                        }
                        hooks_live = 0u;
                        enabled = 0u;
                    }
                    zf_vidhub_set_alive_begin(&vh_alive, vh_init.hub_pa, ZF_MOD_PRORES, enabled ? 1u : 0u);
                    stage = ST_APPLY_ALIVE;
                }
                break;
            case ST_APPLY_ALIVE:
                if (!zf_vidhub_set_alive_reply(&vh_alive, &reply)) {
                    zf_vidhub_rebuild_ptp_begin(&vh_ptp, vh_init.hub_pa);
                    stage = ST_APPLY_PTP;
                }
                break;
            case ST_APPLY_PTP:
                if (!zf_vidhub_rebuild_ptp_reply(&vh_ptp, &reply)) {
                    if (!vh_ptp.ok) preflight_err = 1u;
                    finish_apply_step();
                }
                break;

            /* ---- Tier Grade Change (Anchor-Hold Safe Mid-Recording) ---- */
            case ST_GRADE_CHECK_MW: {
                const uint32_t rec = (reply.result == FX_OK && (uint32_t)reply.value[0] != 0u) ? 1u : 0u;
                sub_idx = rec; /* 0 = idle (update both active & latched), 1 = recording (active only) */
                stage = ST_GRADE_WR_ACTIVE;
                break;
            }
            case ST_GRADE_WR_ACTIVE:
                stage = (sub_idx == 0u) ? ST_GRADE_WR_LATCH : ST_GRADE_CLN;
                break;
            case ST_GRADE_WR_LATCH:
                stage = ST_GRADE_CLN;
                break;
            case ST_GRADE_CLN:
                stage = ST_REFRESH_GRADE;
                break;

            /* ---- Persistence ---- */
            case ST_SEL_SAVE:
                if (!zf_sel_reply(&sel, &reply)) stage = ST_REFRESH_STATUS;
                break;
            case ST_SEL_MAINT:
                if (!zf_sel_reply(&sel, &reply)) stage = ST_IDLE_POLL;
                break;

            /* ---- UI Setup & Event Loop ---- */
            case ST_UI_QUERY:
                if (reply.result == FX_OK && reply.bytes == sizeof(FxUiInfo)) {
                    FxUiInfo info;
                    for (uint32_t i = 0u; i < (uint32_t)sizeof(info); ++i) {
                        ((uint8_t *)&info)[i] = reply.data[i];
                    }
                    if (info.abi == 1u && info.bytes == sizeof(info)) ui_caps = info.capabilities;
                }
                stage = ST_UI_PAGE;
                break;
            case ST_UI_PAGE:   stage = ST_UI_ENABLE; break;
            case ST_UI_ENABLE: stage = ST_UI_GRADE; break;
            case ST_UI_GRADE:  stage = ST_UI_MODE; break;
            case ST_UI_MODE:   stage = ST_UI_RATES; break;
            case ST_UI_RATES:  stage = ST_UI_STATUS; break;
            case ST_UI_STATUS:
                initial_ui_done = 1u;
                stage = ST_IDLE_POLL;
                break;

            case ST_IDLE_POLL:
                if (stopping) {
                    if (hooks_live && vh_init.ok && cave_pa) {
                        want_enabled = 0u;
                        sub_idx = 0u;
                        stage = ST_APPLY_HUB_WR;
                    } else {
                        stage = ST_DISABLED;
                        return 0;
                    }
                    break;
                }
                if (reply.result != FX_OK && movie_h && ++idle_polls >= MOVIE_POLL_EVERY) {
                    idle_polls = 0u;
                    stage = ST_READ_MOVIE_POLL;
                    break;
                }
                if (reply.result == FX_OK && reply.bytes == sizeof(FxUiEvent)) {
                    FxUiEvent ev;
                    for (uint32_t i = 0u; i < (uint32_t)sizeof(ev); ++i) {
                        ((uint8_t *)&ev)[i] = reply.data[i];
                    }
                    if (ev.event == FX_INPUT_CHANGE && ev.control == UI_ENABLE_ID && !preflight_err && cave_pa) {
                        const uint32_t w = ev.value ? 1u : 0u;
                        if (w != enabled) {
                            want_enabled = w;
                            save_pending = 1u;
                            busy_reject = 0u;
                            zf_idle_gate_begin(&idle_gate);
                            stage = ST_APPLY_IDLE_CHECK;
                        }
                    } else if (ev.event == FX_INPUT_CHANGE && ev.control == UI_GRADE_ID && ev.value < GRADE_COUNT) {
                        if (ev.value != active_grade) {
                            active_grade = ev.value;
                            save_pending = 1u;
                            busy_reject = 0u;
                            stage = (cave_pa && mach_h) ? ST_GRADE_CHECK_MW : ST_REFRESH_GRADE;
                        }
                    }
                }
                break;

            case ST_READ_MOVIE_POLL: {
                uint32_t ok = 0u, ft = movie_ft, sz = movie_size, rt = movie_rate;
                if (reply.result == FX_OK && reply.bytes == ZF_MOVIE_SETTINGS_BYTES) {
                    ok = 1u;
                    ft = le32(reply.data + MOV_OFF_FT);
                    sz = le32(reply.data + MOV_OFF_422_SIZE);
                    rt = le32(reply.data + MOV_OFF_422_RATE);
                }
                const uint32_t changed = (ok != movie_ok || ft != movie_ft || sz != movie_size || rt != movie_rate);
                movie_ok = ok; movie_ft = ft; movie_size = sz; movie_rate = rt;
                stage = changed ? ST_REFRESH_MODE : ST_IDLE_POLL;
                break;
            }
            case ST_REFRESH_ENABLE: stage = ST_REFRESH_GRADE; break;
            case ST_REFRESH_GRADE:  stage = ST_REFRESH_MODE; break;
            case ST_REFRESH_MODE:   stage = ST_REFRESH_RATES; break;
            case ST_REFRESH_RATES:  stage = ST_REFRESH_STATUS; break;
            case ST_REFRESH_STATUS:
                if (save_pending && !stopping) {
                    start_sel_save();
                } else {
                    stage = ST_IDLE_POLL;
                }
                break;
            default:
                stage = ST_IDLE_POLL;
                break;
            }
        }
    }

    if (stage == ST_DISABLED || client.pending) return 0;

    switch (stage) {
    case ST_OPEN_TRANS:
        (void)fx_sdk_open(&client, api, "core.translation", 1u);
        break;
    case ST_OPEN_MACH:
        (void)fx_sdk_open(&client, api, "core.machine", 1u);
        break;
    case ST_DECL_MOVIE: {
        FxBindingInfo b;
        uint8_t *z = (uint8_t *)&b;
        for (uint32_t i = 0u; i < (uint32_t)sizeof(b); ++i) z[i] = 0u;
        b.kind = FX_BIND_TABLE; b.abi = FX_CALL_BYTES; b.version = 1u;
        b.flags = FX_BIND_READ; b.capabilities = FX_SDK_NATIVE;
        b.bytes = ZF_MOVIE_SETTINGS_BYTES; b.address = ZF_MOVIE_SETTINGS_ADDR;
        copy_str(b.name, (uint32_t)sizeof(b.name), "zf.c301.pr422.movie");
        (void)fx_sdk_declare(&client, api, &b);
        break;
    }
    case ST_OPEN_MOVIE:
        (void)fx_sdk_open(&client, api, "zf.c301.pr422.movie", 1u);
        break;
    case ST_READ_MOVIE_BOOT:
    case ST_READ_MOVIE_POLL:
        (void)fx_sdk_platform(&client, api, FX_BIND_COPY, movie_h, 0u, ZF_MOVIE_SETTINGS_BYTES, 0, 0u);
        break;
    case ST_SEL_LOAD:
    case ST_SEL_SAVE:
    case ST_SEL_MAINT:
        (void)zf_sel_submit(&sel, &client, api);
        break;
    case ST_IDLE_BOOT:
    case ST_APPLY_IDLE_CHECK:
        (void)zf_idle_gate_submit(&idle_gate, &client, api, mach_h);
        break;
    case ST_VIDHUB_ENSURE:
        (void)zf_vidhub_ensure_submit(&vh_init, &client, api, trans_h, mach_h);
        break;
    case ST_CAVE_XL_R:
        (void)zf_submit_xl_read(&client, api, trans_h, ZF_PRORES_CAVE_VA + (uint64_t)sub_idx * 0x1000u);
        break;
    case ST_CAVE_XL_W:
        (void)zf_submit_xl_write(&client, api, trans_h, cave_page_pa[sub_idx]);
        break;
    case ST_CAVE_UPLOAD:
        (void)zf_submit_mach_write(&client, api, mach_h, cave_pa + (uint64_t)sub_idx * 8u,
                                   zf_prores_payload_qwords[sub_idx], 8u);
        break;
    case ST_CAVE_WR_RWPA:
        (void)zf_submit_mach_write(&client, api, mach_h, cave_pa + ZF_PRORES_OFF_RW_PA, cave_pa, 8u);
        break;
    case ST_CAVE_WR_STATE: {
        const uint32_t offs[3] = { ZF_PRORES_OFF_ACTIVE_GRADE, ZF_PRORES_OFF_LATCHED_GRADE, ZF_PRORES_OFF_ENABLED };
        const uint32_t vals[3] = { active_grade & 3u, active_grade & 3u, want_enabled ? 1u : 0u };
        (void)zf_submit_mach_write(&client, api, mach_h, cave_pa + offs[sub_idx], vals[sub_idx], 4u);
        break;
    }
    case ST_CAVE_CLN:
        (void)zf_submit_mach_clean(&client, api, mach_h, cave_pa, ZF_PRORES_PAYLOAD_BYTES);
        break;
    case ST_CAVE_ISYNC:
        (void)zf_submit_mach_isync(&client, api, mach_h, ZF_PRORES_CAVE_VA, ZF_PRORES_ICACHE_BYTES);
        break;
    case ST_CHAIN_TEXT:
        (void)zf_chain_b_install_submit(&ch_text, &client, api, trans_h, mach_h);
        break;
    case ST_APPLY_HUB_WR:
        (void)zf_submit_mach_write(&client, api, mach_h, vh_init.hub_pa + hub_wr_off(sub_idx),
                                   hub_wr_val(sub_idx, want_enabled), 4u);
        break;
    case ST_APPLY_HUB_CLN:
        (void)zf_submit_mach_clean(&client, api, mach_h, vh_init.hub_pa + ZF_VH_OFF_FT_ROWS,
                                   (ZF_VH_OFF_FS_SUBTITLES + 48u) - ZF_VH_OFF_FT_ROWS);
        break;
    case ST_APPLY_CAVE_EN:
        (void)zf_submit_mach_write(&client, api, mach_h, cave_pa + ZF_PRORES_OFF_ENABLED, want_enabled ? 1u : 0u, 4u);
        break;
    case ST_APPLY_CAVE_EN_CLN:
        (void)zf_submit_mach_clean(&client, api, mach_h, cave_pa, 64u);
        break;
    case ST_APPLY_TEXT:
        (void)zf_patch_u32_dram_submit(&p32, &client, api, trans_h, mach_h);
        break;
    case ST_APPLY_ALIVE:
        (void)zf_vidhub_set_alive_submit(&vh_alive, &client, api, mach_h);
        break;
    case ST_APPLY_PTP:
        (void)zf_vidhub_rebuild_ptp_submit(&vh_ptp, &client, api, trans_h, mach_h);
        break;
    case ST_GRADE_CHECK_MW:
        (void)zf_submit_mach_read(&client, api, mach_h, ZF_FW_MOVIE_WORK, 4u);
        break;
    case ST_GRADE_WR_ACTIVE:
        (void)zf_submit_mach_write(&client, api, mach_h, cave_pa + ZF_PRORES_OFF_ACTIVE_GRADE, active_grade & 3u, 4u);
        break;
    case ST_GRADE_WR_LATCH:
        (void)zf_submit_mach_write(&client, api, mach_h, cave_pa + ZF_PRORES_OFF_LATCHED_GRADE, active_grade & 3u, 4u);
        break;
    case ST_GRADE_CLN:
        (void)zf_submit_mach_clean(&client, api, mach_h, cave_pa, 64u);
        break;
    case ST_UI_QUERY:
        (void)fx_sdk_ui_query(&client, api, 0u);
        break;
    case ST_UI_PAGE:
    case ST_UI_ENABLE:
    case ST_UI_GRADE:
    case ST_UI_MODE:
    case ST_UI_RATES:
    case ST_UI_STATUS:
    case ST_REFRESH_ENABLE:
    case ST_REFRESH_GRADE:
    case ST_REFRESH_MODE:
    case ST_REFRESH_RATES:
    case ST_REFRESH_STATUS:
        (void)submit_ui(api, stage);
        break;
    case ST_IDLE_POLL:
        if (initial_ui_done && !stopping && zf_sel_maint_pending(&sel)) {
            zf_sel_begin_maint(&sel);
            stage = ST_SEL_MAINT;
            (void)zf_sel_submit(&sel, &client, api);
            break;
        }
        (void)fx_sdk_events(&client, api);
        break;
    default:
        break;
    }
    return 0;
}
