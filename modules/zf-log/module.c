/* zf-log.wlm — Standalone Unified Log Curves (G8) + View Assist (G9) + Icons (G3)
 * for Nikon Zf C 3.01 (Fenestra SDK, Slice 4: 0x412BE000..0x412C7FFF).
 *
 * Features:
 *   - Calibrated S-Log3 / S-Gamut3.Cine & RED Log3G10 / REDWideGamutRGB (IMX410 sum-1024 M1,
 *     Variant D RGB_LUT1/NLG/M2/CPXS)
 *   - Unified G9 View Assist (Variant D ZR mode-3 matrix + Curve-B 0xDD782D9D for Log3G10,
 *     calibrated Zf OLED matrix/curves for S-Log3) & per-clip Playback
 *   - Cross-Codec Interop: H.265 10-bit, ProRes 422 (incl. 0x40D1C8F4 udta/meta),
 *     ProRes RAW (Variant L depth-12 RAW NCTG 0x26=2), and N-RAW + 4K/6K Open Gate
 *   - Composable B-chained icon hooks (0x40338A1C / 0x40338AEC) & Tone Mode relabel (0x2F77/0x2F7A/0x3004)
 *   - Persisted in /FENESTRA/zflg.sel via zf_sel.h; cleanly self-disables on baked-Log3G10 EGs
 */
#include "../common/zf_suite_abi.h"
#include "../common/zf_vidhub_init.h"
#include "zf_log_payload.h"

enum {
    UI_PAGE_ID   = 1u,
    UI_MODE_ID   = 2u,
    UI_VA_ID     = 3u,
    UI_STATUS_ID = 4u
};

#define UPLOAD_CHUNK_BYTES   512u
#define ZF_VA_CB_WORD_ADDR   UINT64_C(0x0a02f84be4)
#define ZF_NCTG26_LUT_NLOG   UINT64_C(0x43e9e2cc)  /* Stock EG = 2u; baked-Log3G10 EG = 4u */

typedef struct {
    uint32_t magic;
    uint32_t live;
    uint32_t active_type;
    uint32_t va_enabled;
    uint32_t anchor_type;
    uint32_t anchor_init;
    uint32_t relabel_dirty;
    uint32_t pb_state;
    uint64_t rw_state_pa;
} ZfLogStateHead;

enum {
    STATUS_INIT          = 0u,
    STATUS_SLOG3_VA      = 1u,
    STATUS_SLOG3_NOVA    = 2u,
    STATUS_LOG3G10_VA    = 3u,
    STATUS_LOG3G10_NOVA  = 4u,
    STATUS_STOCK_OFF     = 5u,
    STATUS_BAKED_EG      = 6u,
    STATUS_PREFLIGHT_ERR = 7u
};

enum {
    ST_OPEN_TRANS = 0u,
    ST_OPEN_MACH,
    ST_IDLE_GATE,
    ST_VIDHUB_INIT,
    ST_SEL_LOAD,
    ST_CHECK_BAKED_EG,
    ST_PROBE_CAVE_R,
    ST_PROBE_CAVE_W,
    ST_PROBE_TEXT_R,
    ST_PROBE_TEXT_W,
    ST_READ_TEXT_INSNS,
    ST_PROBE_DATA_W,
    ST_READ_DATA_PTRS,
    ST_DECL_CAVE,
    ST_OPEN_CAVE,
    ST_UPLOAD_PAYLOAD,
    ST_CLEAN_CAVE_DCACHE,
    ST_SYNC_CODE_ICACHE,
    ST_DECL_INIT,
    ST_OPEN_INIT,
    ST_CALL_INIT,
    ST_CLEAN_CLONES_DCACHE,
    ST_SYNC_CAVE_ICACHE,
    ST_WRITE_STATE,
    ST_CLEAN_STATE,
    ST_CHAIN_ICON_IDX,
    ST_CHAIN_ICON_VAL,
    ST_INST_WRITE_TEXT,
    ST_INST_CLEAN_TEXT,
    ST_INST_SYNC_TEXT,
    ST_INST_WRITE_DATA,
    ST_INST_CLEAN_DATA,
    ST_REST_WRITE_DATA,
    ST_REST_CLEAN_DATA,
    ST_REST_WRITE_TEXT,
    ST_REST_CLEAN_TEXT,
    ST_REST_SYNC_TEXT,
    ST_VACB_READ,
    ST_VACB_WRITE,
    ST_VIDHUB_ALIVE,
    ST_SEL_SAVE,
    ST_UI_QUERY,
    ST_UI_PAGE,
    ST_UI_MODE,
    ST_UI_VA,
    ST_UI_STATUS,
    ST_IDLE_POLL,
    ST_SYNC_UI_MODE,
    ST_SYNC_UI_VA,
    ST_SYNC_UI_STATUS,
    ST_DISABLED
};

static FxSdkClient client;
static uint32_t stage;
static uint32_t stopping;
static uint32_t ui_caps;

static uint64_t trans_handle;
static uint64_t mach_handle;
static uint64_t cave_handle;
static uint64_t init_fn_handle;

static ZfIdleGate    idle_gate;
static ZfVidHubInit  vh_init;
static ZfVidHubAlive vh_alive;
static ZfSel         sel;
static ZfChainB      chain_b;

static uint64_t pa_cave;
static uint64_t text_pas[ZF_LOG_TEXT_HOOK_COUNT];

static uint32_t sub_idx;
static uint32_t upload_off;
static uint32_t active_type  = 2u; /* Default if no .sel: 2 = Log3G10 */
static uint32_t va_enabled   = 1u; /* Default if no .sel: 1 = View Assist Auto */
static uint32_t patch_action;      /* 0 = state-only, 1 = install, 2 = restore */
static uint32_t hooks_live;
static uint32_t icons_chained;
static uint32_t initial_ui_done;
static uint32_t need_sel_save;
static uint32_t status_code;
static uint32_t vacb_word_val;

static void copy_str(char *dst, uint32_t cap, const char *src) {
    if (!dst || !cap) return;
    uint32_t i = 0u;
    while (src && src[i] && i + 1u < cap) { dst[i] = src[i]; ++i; }
    dst[i] = '\0';
}

static void parse_sel_bytes(const uint8_t *buf, uint32_t n) {
    for (uint32_t i = 0u; i + 2u < n; ++i) {
        if (buf[i] == (uint8_t)'m' && buf[i + 1u] == (uint8_t)'=') {
            const uint8_t d = buf[i + 2u];
            if (d >= (uint8_t)'0' && d <= (uint8_t)'2') active_type = (uint32_t)(d - (uint8_t)'0');
        } else if (buf[i] == (uint8_t)'v' && buf[i + 1u] == (uint8_t)'=') {
            const uint8_t d = buf[i + 2u];
            if (d == (uint8_t)'0' || d == (uint8_t)'1') va_enabled = (uint32_t)(d - (uint8_t)'0');
        }
    }
}

static void update_status(void) {
    if (status_code == STATUS_BAKED_EG || status_code == STATUS_PREFLIGHT_ERR) return;
    if (!hooks_live || active_type == 0u) {
        status_code = STATUS_STOCK_OFF;
    } else if (active_type == 1u) {
        status_code = va_enabled ? STATUS_SLOG3_VA : STATUS_SLOG3_NOVA;
    } else {
        status_code = va_enabled ? STATUS_LOG3G10_VA : STATUS_LOG3G10_NOVA;
    }
}

static const char *status_label(void) {
    if (status_code == STATUS_SLOG3_VA)      return ZF_UI_STR("Active: S-Log3 + VA");
    if (status_code == STATUS_SLOG3_NOVA)    return ZF_UI_STR("Active: S-Log3 (VA Off)");
    if (status_code == STATUS_LOG3G10_VA)    return ZF_UI_STR("Active: Log3G10 + VA");
    if (status_code == STATUS_LOG3G10_NOVA)  return ZF_UI_STR("Active: Log3G10 (VA Off)");
    if (status_code == STATUS_STOCK_OFF)     return ZF_UI_STR("Off (Stock N-Log)");
    if (status_code == STATUS_BAKED_EG)      return ZF_UI_STR("Blocked (baked Log EG)");
    if (status_code == STATUS_PREFLIGHT_ERR) return ZF_UI_STR("Blocked (preflight error)");
    return ZF_UI_STR("Initializing...");
}

static FxResult submit_ui(const FxServiceModule *api, uint32_t st) {
    FxUiControl c = {
        .abi = FX_PLATFORM_ABI,
        .bytes = (uint32_t)sizeof(c),
        .flags = FX_UI_VISIBLE | FX_UI_ENABLED
    };
    const int blocked = (status_code == STATUS_BAKED_EG || status_code == STATUS_PREFLIGHT_ERR);
    if (st == ST_UI_PAGE) {
        c.id = UI_PAGE_ID;
        c.kind = FX_UI_PAGE;
        if (ui_caps & FX_UI_CAP_ROOT) c.flags |= FX_UI_ROOT;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Log Curves"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("S-Log3 and Log3G10 + View Assist"));
    } else if (st == ST_UI_MODE || st == ST_SYNC_UI_MODE) {
        c.id = UI_MODE_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_CHOICE;
        c.option_count = 3u;
        c.value = (active_type <= 2u) ? active_type : 0u;
        if (blocked) c.flags &= ~(uint32_t)FX_UI_ENABLED;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Log Mode"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Replaces N-Log curve and metadata"));
        copy_str(c.options[0], (uint32_t)sizeof(c.options[0]), ZF_UI_STR("Off (N-Log)"));
        copy_str(c.options[1], (uint32_t)sizeof(c.options[1]), ZF_UI_STR("S-Log3"));
        copy_str(c.options[2], (uint32_t)sizeof(c.options[2]), ZF_UI_STR("Log3G10"));
    } else if (st == ST_UI_VA || st == ST_SYNC_UI_VA) {
        c.id = UI_VA_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_CHOICE;
        c.option_count = 2u;
        c.value = va_enabled ? 0u : 1u; /* 0 = Auto, 1 = Off */
        if (blocked) c.flags &= ~(uint32_t)FX_UI_ENABLED;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("View Assist"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Live View and Playback LUT"));
        copy_str(c.options[0], (uint32_t)sizeof(c.options[0]), ZF_UI_STR("Auto"));
        copy_str(c.options[1], (uint32_t)sizeof(c.options[1]), ZF_UI_STR("Off"));
    } else {
        c.id = UI_STATUS_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Status"));
        copy_str(c.text, (uint32_t)sizeof(c.text), status_label());
    }
    return fx_sdk_ui(&client, api, &c);
}

static void start_sel_save(void) {
    char buf[24];
    const uint32_t vals[2] = { active_type, va_enabled };
    const uint32_t n = zf_sel_put_kv(buf, (uint32_t)sizeof(buf), "zf-log", "mv", vals, 2u);
    zf_sel_begin_save(&sel, buf, n);
    need_sel_save = 0u;
}

static void begin_stop_restore(void) {
    if (hooks_live && mach_handle && cave_handle) {
        patch_action = 2u;
        stage = ST_WRITE_STATE;
    } else {
        stage = ST_DISABLED;
    }
}

static void finish_vacb_step(void) {
    if (vh_init.ok && vh_init.hub_pa >= ZF_DRAM_MIN) {
        const uint8_t alive_v = (!stopping && hooks_live && active_type != 0u) ? 1u : 0u;
        zf_vidhub_set_alive_begin(&vh_alive, vh_init.hub_pa, ZF_MOD_LOG, alive_v);
        stage = ST_VIDHUB_ALIVE;
    } else if (stopping) {
        stage = ST_DISABLED;
    } else if (need_sel_save) {
        start_sel_save();
        stage = ST_SEL_SAVE;
    } else {
        stage = initial_ui_done ? ST_SYNC_UI_MODE : ST_UI_QUERY;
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
            begin_stop_restore();
            if (stage == ST_DISABLED) return 0;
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
                    trans_handle = reply.value[0];
                    stage = ST_OPEN_MACH;
                } else { status_code = STATUS_PREFLIGHT_ERR; stage = ST_UI_QUERY; }
                break;

            case ST_OPEN_MACH:
                if (reply.result == FX_OK && reply.value[0]) {
                    mach_handle = reply.value[0];
                    zf_idle_gate_begin(&idle_gate);
                    stage = ST_IDLE_GATE;
                } else { status_code = STATUS_PREFLIGHT_ERR; stage = ST_UI_QUERY; }
                break;

            case ST_IDLE_GATE:
                if (!zf_idle_gate_reply(&idle_gate, &reply)) {
                    if (!idle_gate.is_idle) {
                        zf_idle_gate_begin(&idle_gate); /* wait until camera is idle */
                    } else {
                        zf_vidhub_ensure_begin(&vh_init, ZF_MOD_LOG);
                        stage = ST_VIDHUB_INIT;
                    }
                }
                break;

            case ST_VIDHUB_INIT:
                if (!zf_vidhub_ensure_reply(&vh_init, &reply)) {
                    /* Proceed even if ZfVidHub failed on a non-stock image; baked-EG check catches it cleanly */
                    zf_sel_begin_load(&sel, ZF_SEL_BASE_LOG);
                    stage = ST_SEL_LOAD;
                }
                break;

            case ST_SEL_LOAD:
                if (!zf_sel_reply(&sel, &reply)) {
                    if (sel.seq && sel.rd_n) parse_sel_bytes(sel.rd, sel.rd_n);
                    stage = ST_CHECK_BAKED_EG;
                }
                break;

            case ST_CHECK_BAKED_EG:
                if (reply.result != FX_OK) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else if ((uint32_t)reply.value[0] != 2u) {
                    /* Baked Log3G10 EG has 4u at 0x43E9E2CC; cleanly self-disable! */
                    status_code = STATUS_BAKED_EG;
                    stage = ST_UI_QUERY;
                } else {
                    sub_idx = 0u;
                    stage = ST_PROBE_CAVE_R;
                }
                break;

            case ST_PROBE_CAVE_R: {
                uint64_t pa = 0u;
                const uint64_t va = ZF_LOG_CAVE_VA + (uint64_t)sub_idx * UINT64_C(0x1000);
                if (!zf_pa_from_reply(&reply, va, &pa) ||
                    (sub_idx > 0u && pa != pa_cave + (uint64_t)sub_idx * UINT64_C(0x1000))) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else {
                    if (sub_idx == 0u) pa_cave = pa;
                    if (++sub_idx >= ZF_LOG_PAYLOAD_PAGES) {
                        sub_idx = 0u;
                        stage = ST_PROBE_CAVE_W;
                    }
                }
                break;
            }

            case ST_PROBE_CAVE_W: {
                const uint64_t rw = pa_cave + (uint64_t)sub_idx * UINT64_C(0x1000);
                uint64_t pa = 0u;
                if (!zf_pa_from_reply(&reply, rw, &pa) || pa != rw) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else if (++sub_idx >= ZF_LOG_PAYLOAD_PAGES) {
                    sub_idx = 0u;
                    stage = ST_PROBE_TEXT_R;
                }
                break;
            }

            case ST_PROBE_TEXT_R: {
                uint64_t pa = 0u;
                if (!zf_pa_from_reply(&reply, (uint64_t)zf_log_text_hooks[sub_idx].va, &pa)) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else {
                    text_pas[sub_idx] = pa;
                    if (++sub_idx >= ZF_LOG_TEXT_HOOK_COUNT) {
                        sub_idx = 0u;
                        stage = ST_PROBE_TEXT_W;
                    }
                }
                break;
            }

            case ST_PROBE_TEXT_W: {
                uint64_t pa = 0u;
                if (!zf_pa_from_reply(&reply, text_pas[sub_idx], &pa) || pa != text_pas[sub_idx]) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else if (++sub_idx >= ZF_LOG_TEXT_HOOK_COUNT) {
                    sub_idx = 0u;
                    stage = ST_READ_TEXT_INSNS;
                }
                break;
            }

            case ST_READ_TEXT_INSNS: {
                const uint32_t cur = (uint32_t)reply.value[0];
                if (reply.result != FX_OK ||
                    (cur != zf_log_text_hooks[sub_idx].orig_w && cur != zf_log_text_hooks[sub_idx].new_w)) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else if (++sub_idx >= ZF_LOG_TEXT_HOOK_COUNT) {
                    sub_idx = 0u;
                    stage = ST_PROBE_DATA_W;
                }
                break;
            }

            case ST_PROBE_DATA_W: {
                const uint64_t vma = zf_log_data_hooks[sub_idx].vma;
                uint64_t pa = 0u;
                if (!zf_pa_from_reply(&reply, vma, &pa) || pa != vma) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else if (++sub_idx >= ZF_LOG_DATA_HOOK_COUNT) {
                    sub_idx = 0u;
                    stage = ST_READ_DATA_PTRS;
                }
                break;
            }

            case ST_READ_DATA_PTRS: {
                const uint64_t cur = reply.value[0];
                if (reply.result != FX_OK ||
                    (cur != zf_log_data_hooks[sub_idx].orig_v && cur != zf_log_data_hooks[sub_idx].new_v)) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else if (++sub_idx >= ZF_LOG_DATA_HOOK_COUNT) {
                    stage = ST_DECL_CAVE;
                }
                break;
            }

            case ST_DECL_CAVE:
                if (reply.result == FX_OK || reply.result == FX_STATE) stage = ST_OPEN_CAVE;
                else { status_code = STATUS_PREFLIGHT_ERR; stage = ST_UI_QUERY; }
                break;

            case ST_OPEN_CAVE:
                if (reply.result == FX_OK && reply.value[0]) {
                    cave_handle = reply.value[0];
                    upload_off = 0u;
                    stage = ST_UPLOAD_PAYLOAD;
                } else { status_code = STATUS_PREFLIGHT_ERR; stage = ST_UI_QUERY; }
                break;

            case ST_UPLOAD_PAYLOAD:
                if (reply.result != FX_OK) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = ST_UI_QUERY;
                } else {
                    const uint32_t rem = ZF_LOG_PAYLOAD_BYTES - upload_off;
                    const uint32_t step = rem < UPLOAD_CHUNK_BYTES ? rem : UPLOAD_CHUNK_BYTES;
                    upload_off += step;
                    if (upload_off >= ZF_LOG_PAYLOAD_BYTES) stage = ST_CLEAN_CAVE_DCACHE;
                }
                break;

            case ST_CLEAN_CAVE_DCACHE:
                stage = ST_SYNC_CODE_ICACHE;
                break;

            case ST_SYNC_CODE_ICACHE:
                stage = ST_DECL_INIT;
                break;

            case ST_DECL_INIT:
                if (reply.result == FX_OK || reply.result == FX_STATE) stage = ST_OPEN_INIT;
                else { status_code = STATUS_PREFLIGHT_ERR; stage = ST_UI_QUERY; }
                break;

            case ST_OPEN_INIT:
                if (reply.result == FX_OK && reply.value[0]) {
                    init_fn_handle = reply.value[0];
                    stage = ST_CALL_INIT;
                } else { status_code = STATUS_PREFLIGHT_ERR; stage = ST_UI_QUERY; }
                break;

            case ST_CALL_INIT:
                if (reply.result == FX_OK && (uint32_t)reply.value[0] == ZF_LOG_MAGIC_VAL) {
                    stage = ST_CLEAN_CLONES_DCACHE;
                } else { status_code = STATUS_PREFLIGHT_ERR; stage = ST_UI_QUERY; }
                break;

            case ST_CLEAN_CLONES_DCACHE:
                stage = ST_SYNC_CAVE_ICACHE;
                break;

            case ST_SYNC_CAVE_ICACHE:
                if (stopping) { stage = ST_DISABLED; return 0; }
                patch_action = (active_type != 0u) ? 1u : 0u;
                stage = ST_WRITE_STATE;
                break;

            case ST_WRITE_STATE:
                if (reply.result != FX_OK) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = initial_ui_done ? ST_SYNC_UI_STATUS : ST_UI_QUERY;
                } else {
                    stage = ST_CLEAN_STATE;
                }
                break;

            case ST_CLEAN_STATE:
                if (patch_action == 1u) {
                    if (!icons_chained) {
                        zf_chain_b_install_begin(&chain_b, ZF_HOOK_ICON_IDX_VA, ZF_HOOK_ICON_IDX_ORIG,
                                                 ZF_LOG_ICON_IDX_FN_VA, pa_cave + ZF_LOG_CHAIN_IDX_OFF);
                        stage = ST_CHAIN_ICON_IDX;
                    } else {
                        sub_idx = 0u;
                        stage = ST_INST_WRITE_TEXT;
                    }
                } else if (patch_action == 2u) {
                    sub_idx = ZF_LOG_DATA_HOOK_COUNT - 1u;
                    stage = ST_REST_WRITE_DATA;
                } else {
                    update_status();
                    stage = ST_VACB_READ;
                }
                break;

            case ST_CHAIN_ICON_IDX:
                if (!zf_chain_b_install_reply(&chain_b, &reply)) {
                    if (!chain_b.ok) {
                        status_code = STATUS_PREFLIGHT_ERR;
                        stage = initial_ui_done ? ST_SYNC_UI_STATUS : ST_UI_QUERY;
                    } else {
                        zf_chain_b_install_begin(&chain_b, ZF_HOOK_ICON_VAL_VA, ZF_HOOK_ICON_VAL_ORIG,
                                                 ZF_LOG_ICON_VAL_FN_VA, pa_cave + ZF_LOG_CHAIN_VAL_OFF);
                        stage = ST_CHAIN_ICON_VAL;
                    }
                }
                break;

            case ST_CHAIN_ICON_VAL:
                if (!zf_chain_b_install_reply(&chain_b, &reply)) {
                    if (!chain_b.ok) {
                        status_code = STATUS_PREFLIGHT_ERR;
                        stage = initial_ui_done ? ST_SYNC_UI_STATUS : ST_UI_QUERY;
                    } else {
                        icons_chained = 1u;
                        sub_idx = 0u;
                        stage = ST_INST_WRITE_TEXT;
                    }
                }
                break;

            case ST_INST_WRITE_TEXT:
                if (reply.result != FX_OK) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = initial_ui_done ? ST_SYNC_UI_STATUS : ST_UI_QUERY;
                } else { stage = ST_INST_CLEAN_TEXT; }
                break;
            case ST_INST_CLEAN_TEXT: stage = ST_INST_SYNC_TEXT; break;
            case ST_INST_SYNC_TEXT:
                if (++sub_idx < ZF_LOG_TEXT_HOOK_COUNT) {
                    stage = ST_INST_WRITE_TEXT;
                } else {
                    sub_idx = 0u;
                    stage = ST_INST_WRITE_DATA;
                }
                break;

            case ST_INST_WRITE_DATA:
                if (reply.result != FX_OK) {
                    status_code = STATUS_PREFLIGHT_ERR;
                    stage = initial_ui_done ? ST_SYNC_UI_STATUS : ST_UI_QUERY;
                } else { stage = ST_INST_CLEAN_DATA; }
                break;
            case ST_INST_CLEAN_DATA:
                if (++sub_idx < ZF_LOG_DATA_HOOK_COUNT) {
                    stage = ST_INST_WRITE_DATA;
                } else {
                    hooks_live = 1u;
                    update_status();
                    stage = ST_VACB_READ;
                }
                break;

            /* Restore: data descending, then text descending (G8_LV_ICON first!) */
            case ST_REST_WRITE_DATA: stage = ST_REST_CLEAN_DATA; break;
            case ST_REST_CLEAN_DATA:
                if (sub_idx > 0u) {
                    --sub_idx;
                    stage = ST_REST_WRITE_DATA;
                } else {
                    sub_idx = ZF_LOG_TEXT_HOOK_COUNT - 1u;
                    stage = ST_REST_WRITE_TEXT;
                }
                break;

            case ST_REST_WRITE_TEXT: stage = ST_REST_CLEAN_TEXT; break;
            case ST_REST_CLEAN_TEXT: stage = ST_REST_SYNC_TEXT; break;
            case ST_REST_SYNC_TEXT:
                if (sub_idx > 0u) {
                    --sub_idx;
                    stage = ST_REST_WRITE_TEXT;
                } else {
                    hooks_live = 0u;
                    update_status();
                    stage = ST_VACB_READ;
                }
                break;

            case ST_VACB_READ:
                if (reply.result == FX_OK) {
                    vacb_word_val = (uint32_t)reply.value[0];
                    stage = ST_VACB_WRITE;
                } else {
                    finish_vacb_step();
                }
                break;

            case ST_VACB_WRITE:
                finish_vacb_step();
                break;

            case ST_VIDHUB_ALIVE:
                if (!zf_vidhub_set_alive_reply(&vh_alive, &reply)) {
                    if (stopping) {
                        stage = ST_DISABLED;
                        return 0;
                    } else if (need_sel_save) {
                        start_sel_save();
                        stage = ST_SEL_SAVE;
                    } else {
                        stage = initial_ui_done ? ST_SYNC_UI_MODE : ST_UI_QUERY;
                    }
                }
                break;

            case ST_SEL_SAVE:
                if (!zf_sel_reply(&sel, &reply)) {
                    stage = initial_ui_done ? ST_SYNC_UI_MODE : ST_UI_QUERY;
                }
                break;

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

            case ST_UI_PAGE:   stage = ST_UI_MODE; break;
            case ST_UI_MODE:   stage = ST_UI_VA; break;
            case ST_UI_VA:     stage = ST_UI_STATUS; break;
            case ST_UI_STATUS:
                initial_ui_done = 1u;
                stage = ST_IDLE_POLL;
                break;

            case ST_SYNC_UI_MODE:   stage = ST_SYNC_UI_VA; break;
            case ST_SYNC_UI_VA:     stage = ST_SYNC_UI_STATUS; break;
            case ST_SYNC_UI_STATUS: stage = ST_IDLE_POLL; break;

            case ST_IDLE_POLL:
                if (stopping) {
                    begin_stop_restore();
                    if (stage == ST_DISABLED) return 0;
                    break;
                }
                if (reply.result == FX_OK && reply.bytes == sizeof(FxUiEvent)) {
                    FxUiEvent ev;
                    for (uint32_t i = 0u; i < (uint32_t)sizeof(ev); ++i) {
                        ((uint8_t *)&ev)[i] = reply.data[i];
                    }
                    const int blocked = (status_code == STATUS_BAKED_EG || status_code == STATUS_PREFLIGHT_ERR);
                    if (ev.event == FX_INPUT_CHANGE && !blocked && cave_handle && mach_handle) {
                        if (ev.control == UI_MODE_ID && ev.value <= 2u) {
                            const uint32_t want = ev.value;
                            if (want != active_type) {
                                active_type = want;
                                need_sel_save = 1u;
                                if (want == 0u && hooks_live)      patch_action = 2u;
                                else if (want != 0u && !hooks_live) patch_action = 1u;
                                else                                patch_action = 0u;
                                stage = ST_WRITE_STATE;
                            } else {
                                stage = ST_SYNC_UI_MODE;
                            }
                        } else if (ev.control == UI_VA_ID && ev.value <= 1u) {
                            const uint32_t want_va = (ev.value == 0u) ? 1u : 0u;
                            if (want_va != va_enabled) {
                                va_enabled = want_va;
                                need_sel_save = 1u;
                                patch_action = 0u;
                                stage = ST_WRITE_STATE;
                            } else {
                                stage = ST_SYNC_UI_VA;
                            }
                        }
                    }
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
    case ST_OPEN_TRANS:     (void)fx_sdk_open(&client, api, "core.translation", 1u); break;
    case ST_OPEN_MACH:      (void)fx_sdk_open(&client, api, "core.machine", 1u); break;
    case ST_IDLE_GATE:      (void)zf_idle_gate_submit(&idle_gate, &client, api, mach_handle); break;
    case ST_VIDHUB_INIT:    (void)zf_vidhub_ensure_submit(&vh_init, &client, api, trans_handle, mach_handle); break;
    case ST_SEL_LOAD:       (void)zf_sel_submit(&sel, &client, api); break;
    case ST_CHECK_BAKED_EG: (void)zf_submit_mach_read(&client, api, mach_handle, ZF_NCTG26_LUT_NLOG, 4u); break;
    case ST_PROBE_CAVE_R:
        (void)zf_submit_xl_read(&client, api, trans_handle, ZF_LOG_CAVE_VA + (uint64_t)sub_idx * UINT64_C(0x1000));
        break;
    case ST_PROBE_CAVE_W:
        (void)zf_submit_xl_write(&client, api, trans_handle, pa_cave + (uint64_t)sub_idx * UINT64_C(0x1000));
        break;
    case ST_PROBE_TEXT_R:
        (void)zf_submit_xl_read(&client, api, trans_handle, (uint64_t)zf_log_text_hooks[sub_idx].va);
        break;
    case ST_PROBE_TEXT_W:
        (void)zf_submit_xl_write(&client, api, trans_handle, text_pas[sub_idx]);
        break;
    case ST_READ_TEXT_INSNS:
        (void)zf_submit_mach_read(&client, api, mach_handle, (uint64_t)zf_log_text_hooks[sub_idx].va, 4u);
        break;
    case ST_PROBE_DATA_W:
        (void)zf_submit_xl_write(&client, api, trans_handle, zf_log_data_hooks[sub_idx].vma);
        break;
    case ST_READ_DATA_PTRS:
        (void)zf_submit_mach_read(&client, api, mach_handle, zf_log_data_hooks[sub_idx].vma, 8u);
        break;
    case ST_DECL_CAVE: {
        FxBindingInfo b = {
            .kind = FX_BIND_TABLE, .abi = FX_CALL_BYTES, .version = 1u,
            .flags = FX_BIND_READ | FX_BIND_WRITE, .capabilities = FX_SDK_NATIVE,
            .bytes = ZF_LOG_PAYLOAD_BYTES, .address = pa_cave
        };
        copy_str(b.name, (uint32_t)sizeof(b.name), "zf.c301.log.cave");
        (void)fx_sdk_declare(&client, api, &b);
        break;
    }
    case ST_OPEN_CAVE:
        (void)fx_sdk_open(&client, api, "zf.c301.log.cave", 1u);
        break;
    case ST_UPLOAD_PAYLOAD: {
        const uint32_t rem = ZF_LOG_PAYLOAD_BYTES - upload_off;
        const uint32_t step = rem < UPLOAD_CHUNK_BYTES ? rem : UPLOAD_CHUNK_BYTES;
        (void)fx_sdk_platform(&client, api, FX_BIND_STORE, cave_handle, upload_off, step,
                              zf_log_payload + upload_off, step);
        break;
    }
    case ST_CLEAN_CAVE_DCACHE:
        (void)zf_submit_mach_clean(&client, api, mach_handle, pa_cave, ZF_LOG_PAYLOAD_BYTES);
        break;
    case ST_SYNC_CODE_ICACHE:
        (void)zf_submit_mach_isync(&client, api, mach_handle, ZF_LOG_CAVE_VA, ZF_LOG_CODE_ICACHE_BYTES);
        break;
    case ST_DECL_INIT: {
        FxBindingInfo b = {
            .kind = FX_BIND_FUNCTION, .abi = FX_CALL_U64_8, .version = 1u,
            .capabilities = FX_SDK_NATIVE, .address = ZF_LOG_INIT_FN_VA
        };
        copy_str(b.name, (uint32_t)sizeof(b.name), "zf.c301.log.init");
        (void)fx_sdk_declare(&client, api, &b);
        break;
    }
    case ST_OPEN_INIT:
        (void)fx_sdk_open(&client, api, "zf.c301.log.init", 1u);
        break;
    case ST_CALL_INIT: {
        const uint64_t a[8] = { pa_cave, 0u, 0u, 0u, 0u, 0u, 0u, 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, init_fn_handle, 0u, 0u, a, (uint32_t)sizeof(a));
        break;
    }
    case ST_CLEAN_CLONES_DCACHE:
        (void)zf_submit_mach_clean(&client, api, mach_handle, pa_cave + ZF_LOG_CLONE_START_OFF, ZF_LOG_CLONE_SPAN_BYTES);
        break;
    case ST_SYNC_CAVE_ICACHE:
        (void)zf_submit_mach_isync(&client, api, mach_handle, ZF_LOG_CAVE_VA, ZF_LOG_ICACHE_BYTES);
        break;
    case ST_WRITE_STATE: {
        const uint32_t want_live = (!stopping && active_type != 0u && patch_action != 2u) ? 1u : 0u;
        const uint32_t want_type = want_live ? active_type : 0u;
        const ZfLogStateHead st_img = {
            .magic         = ZF_LOG_MAGIC_VAL,
            .live          = want_live,
            .active_type   = want_type,
            .va_enabled    = va_enabled ? 1u : 0u,
            .anchor_type   = want_type,
            .anchor_init   = 0u,
            .relabel_dirty = (want_live && want_type != 0u) ? 1u : 0u,
            .pb_state      = 0u,
            .rw_state_pa   = pa_cave
        };
        /* Write only +0x00..+0x27 so B-chain slots at +0x28/+0x30 are preserved! */
        (void)fx_sdk_platform(&client, api, FX_BIND_STORE, cave_handle, 0u,
                              (uint32_t)sizeof(st_img), &st_img, (uint32_t)sizeof(st_img));
        break;
    }
    case ST_CLEAN_STATE:
        (void)zf_submit_mach_clean(&client, api, mach_handle, pa_cave, 64u);
        break;
    case ST_CHAIN_ICON_IDX:
    case ST_CHAIN_ICON_VAL:
        (void)zf_chain_b_install_submit(&chain_b, &client, api, trans_handle, mach_handle);
        break;
    case ST_INST_WRITE_TEXT:
        (void)zf_submit_mach_write(&client, api, mach_handle, text_pas[sub_idx], zf_log_text_hooks[sub_idx].new_w, 4u);
        break;
    case ST_INST_CLEAN_TEXT:
        (void)zf_submit_mach_clean(&client, api, mach_handle, text_pas[sub_idx], 4u);
        break;
    case ST_INST_SYNC_TEXT:
        (void)zf_submit_mach_isync(&client, api, mach_handle, (uint64_t)zf_log_text_hooks[sub_idx].va, 4u);
        break;
    case ST_INST_WRITE_DATA:
        (void)zf_submit_mach_write(&client, api, mach_handle, zf_log_data_hooks[sub_idx].vma, zf_log_data_hooks[sub_idx].new_v, 8u);
        break;
    case ST_INST_CLEAN_DATA:
        (void)zf_submit_mach_clean(&client, api, mach_handle, zf_log_data_hooks[sub_idx].vma, 8u);
        break;
    case ST_REST_WRITE_DATA:
        (void)zf_submit_mach_write(&client, api, mach_handle, zf_log_data_hooks[sub_idx].vma, zf_log_data_hooks[sub_idx].orig_v, 8u);
        break;
    case ST_REST_CLEAN_DATA:
        (void)zf_submit_mach_clean(&client, api, mach_handle, zf_log_data_hooks[sub_idx].vma, 8u);
        break;
    case ST_REST_WRITE_TEXT:
        (void)zf_submit_mach_write(&client, api, mach_handle, text_pas[sub_idx], zf_log_text_hooks[sub_idx].orig_w, 4u);
        break;
    case ST_REST_CLEAN_TEXT:
        (void)zf_submit_mach_clean(&client, api, mach_handle, text_pas[sub_idx], 4u);
        break;
    case ST_REST_SYNC_TEXT:
        (void)zf_submit_mach_isync(&client, api, mach_handle, (uint64_t)zf_log_text_hooks[sub_idx].va, 4u);
        break;
    case ST_VACB_READ:
        (void)zf_submit_mach_read(&client, api, mach_handle, ZF_VA_CB_WORD_ADDR, 4u);
        break;
    case ST_VACB_WRITE:
        (void)zf_submit_mach_write(&client, api, mach_handle, ZF_VA_CB_WORD_ADDR,
                                   (vacb_word_val & ~UINT32_C(0xff00)) | UINT32_C(0xff00), 4u);
        break;
    case ST_VIDHUB_ALIVE:
        (void)zf_vidhub_set_alive_submit(&vh_alive, &client, api, mach_handle);
        break;
    case ST_SEL_SAVE:
        (void)zf_sel_submit(&sel, &client, api);
        break;
    case ST_UI_QUERY:
        (void)fx_sdk_ui_query(&client, api, 0u);
        break;
    case ST_UI_PAGE:
    case ST_UI_MODE:
    case ST_UI_VA:
    case ST_UI_STATUS:
    case ST_SYNC_UI_MODE:
    case ST_SYNC_UI_VA:
    case ST_SYNC_UI_STATUS:
        (void)submit_ui(api, stage);
        break;
    case ST_IDLE_POLL:
        (void)fx_sdk_events(&client, api);
        break;
    default:
        break;
    }
    return 0;
}
