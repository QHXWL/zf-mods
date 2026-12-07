/* zf_anamorphic.c - Standalone Anamorphic Desqueeze Module for Nikon Zf C 3.01 (zf-anamorphic.wlm).
 *
 * Slice 5 DRAM cave: ZF_ANAM_CAVE_VA = 0x412C8000..0x412CBFFF (16 KiB, 4 pages).
 * Persistence: /FENESTRA/zfdq.sel (via zf_sel.h, ZF_SEL_ONE_FILE; reads legacy ZFDQnnnn.SEL too).
 * Composition:
 *   - Initializes shared ZfVidHub (0x4128C000) idempotently via zf_vidhub_ensure_*().
 *   - Reads hub->hdr.og_kind dynamically (0=16:9, 3=4K 3:2 OG, 6=6K 3:2 OG) for 3:2 Open Gate x Anamorphic.
 *   - Registers dq_pb_fit_cb & dq_pb_prev_cb on ZfVidHub (guaranteed OG-before-DQ playback in any load order).
 *   - BL-chains 0x402FE308 (h265.enc_param) safely with peer H.265 hooks when File Aspect Tag is enabled.
 *   - Zero ZF_FONT.md banned glyphs (no lowercase 'q', no 'j', no '_').
 */
#include "../common/zf_suite_abi.h"
#include "../common/zf_vidhub_init.h"
#include "zf_anam_payload.h"

#define RATIO_COUNT          8u
#define UPLOAD_CHUNK_BYTES   512u
#define DIRECT_PATCH_COUNT   (uint32_t)(sizeof(zf_anam_text_patches) / sizeof(zf_anam_text_patches[0]))

enum {
    UI_PAGE_ID   = 1u,
    UI_RATIO_ID  = 2u,
    UI_TAG_ID    = 3u,
    UI_STATUS_ID = 4u
};

enum {
    ST_INIT = 0u,
    ST_OPEN_TRANS,
    ST_OPEN_MACH,
    ST_SEL_LOAD,
    ST_UI_QUERY,
    ST_UI_PAGE,
    ST_UI_RATIO,
    ST_UI_TAG,
    ST_UI_STATUS,
    ST_IDLE_GATE,
    ST_VIDHUB_ENSURE,
    ST_CAVE_XL_R,
    ST_CAVE_XL_W,
    ST_DECL_CAVE,
    ST_OPEN_CAVE,
    ST_UPLOAD_CAVE,
    ST_HDR_RWPA,
    ST_HDR_RATIO,
    ST_HDR_TAG,
    ST_HDR_MAGIC,
    ST_CAVE_CLN,
    ST_CAVE_ISYNC,
    ST_PATCH_DIRECT,
    ST_H265_XL_R,
    ST_H265_XL_W,
    ST_H265_RD,
    ST_H265_CHAIN_WR,
    ST_H265_CHAIN_CLN,
    ST_H265_SITE_WR,
    ST_H265_SITE_CLN,
    ST_H265_SITE_ISYNC,
    ST_REG_PB_FIT,
    ST_REG_PB_PREV,
    ST_REG_PB_CLN,
    ST_SET_ALIVE,
    ST_SYNC_RATIO,
    ST_SYNC_TAG,
    ST_SYNC_CLN,
    ST_SEL_SAVE,
    ST_SEL_MAINT,
    ST_REFRESH_STATUS,
    ST_POLL,
    ST_STOP_RATIO,
    ST_STOP_TAG,
    ST_STOP_CAVE_CLN,
    ST_STOP_PB_FIT,
    ST_STOP_PB_PREV,
    ST_STOP_PB_CLN,
    ST_STOP_ALIVE,
    ST_DONE
};

/* 2D fixed char array: zero pointer relocations */
static const char RATIO_LABELS[RATIO_COUNT][8] = {
    "Off", "1.25x", "1.30x", "1.33x", "1.50x", "1.60x", "1.80x", "2.00x"
};

static FxSdkClient   g_client;
static uint32_t      g_stage = ST_INIT;
static uint64_t      g_trans_h;
static uint64_t      g_mach_h;
static uint64_t      g_cave_h;
static uint32_t      g_ui_caps;
static uint32_t      g_ui_ready;

static uint32_t      g_ratio;       /* 0..7 (0 = Off) */
static uint32_t      g_tag_files;   /* 0..1 */
static uint32_t      g_armed;       /* 1 once cave + hooks + ZfVidHub callbacks are live */
static uint32_t      g_failed;      /* 1 if setup failed */
static uint32_t      g_cfg_dirty;
static uint32_t      g_sel_dirty;
static uint32_t      g_stop_req;

static uint32_t      g_sub_idx;
static uint32_t      g_upload_off;
static uint64_t      g_cave_pa;
static uint64_t      g_cave_pages[ZF_ANAM_CAVE_PAGES];

static uint64_t      g_h265_pa;
static uint64_t      g_h265_chain_next;

static ZfSel         g_sel;
static ZfIdleGate    g_idle;
static ZfVidHubInit  g_vh;
static ZfVidHubAlive g_alive;
static ZfPatchU32Dram g_p32;

static void copy_str(char *dst, uint32_t cap, const char *src) {
    uint32_t i = 0u;
    if (!cap) return;
    while (src && src[i] != '\0' && i + 1u < cap) {
        dst[i] = src[i];
        ++i;
    }
    dst[i] = '\0';
}

static void append_str(char *dst, uint32_t cap, const char *src) {
    uint32_t i = 0u;
    if (!cap) return;
    while (i + 1u < cap && dst[i] != '\0') ++i;
    while (src && *src != '\0' && i + 1u < cap) dst[i++] = *src++;
    dst[i] = '\0';
}

static void parse_sel_bytes(const uint8_t *b, uint32_t n) {
    uint32_t q = 8u, t = 2u;
    for (uint32_t i = 0u; i + 2u < n; ++i) {
        if (b[i + 1u] != '=' || b[i + 2u] < '0' || b[i + 2u] > '9') continue;
        if (b[i] == 'q') {
            q = (uint32_t)(b[i + 2u] - '0');
            /* Legacy w4/w5 format "q=0Nt=M": N is the saved ratio */
            if (q == 0u && i + 4u < n &&
                b[i + 3u] >= '0' && b[i + 3u] <= '9' && b[i + 4u] == 't') {
                q = (uint32_t)(b[i + 3u] - '0');
            }
        } else if (b[i] == 't') {
            t = (uint32_t)(b[i + 2u] - '0');
        }
    }
    if (q < RATIO_COUNT) g_ratio = q;
    if (t <= 1u) g_tag_files = t;
}

static void fill_status_text(char *dst, uint32_t cap) {
    if (g_failed) {
        copy_str(dst, cap, ZF_UI_STR("Setup failed"));
    } else if (!g_armed) {
        copy_str(dst, cap, (g_stage == ST_IDLE_GATE) ? ZF_UI_STR("Waiting for idle") : ZF_UI_STR("Initializing..."));
    } else if (g_ratio == 0u) {
        copy_str(dst, cap, ZF_UI_STR("Off"));
    } else {
        copy_str(dst, cap, ZF_UI_STR("Active at next movie view"));
    }
    if (g_sel.save_state == ZF_SEL_SAVED) {
        append_str(dst, cap, ZF_UI_STR(" (saved)"));
    } else if (g_sel.save_state == ZF_SEL_SAVE_ERR) {
        append_str(dst, cap, ZF_UI_STR(" (save err)"));
    }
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
        if (g_ui_caps & FX_UI_CAP_ROOT) c.flags |= FX_UI_ROOT;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Anamorphic"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Anamorphic lens view, all video"));
    } else if (st == ST_UI_RATIO) {
        c.id = UI_RATIO_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_CHOICE;
        c.option_count = RATIO_COUNT;
        c.value = g_ratio < RATIO_COUNT ? g_ratio : 0u;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Ratio"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Live view, AF, touch, playback"));
        for (uint32_t k = 0u; k < RATIO_COUNT; ++k) {
            copy_str(c.options[k], (uint32_t)sizeof(c.options[k]), RATIO_LABELS[k]);
        }
    } else if (st == ST_UI_TAG) {
        c.id = UI_TAG_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_SWITCH;
        c.value = g_tag_files ? 1u : 0u;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("File Aspect Tag"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("pasp and H.265 SAR"));
    } else {
        c.id = UI_STATUS_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Status"));
        fill_status_text(c.text, (uint32_t)sizeof(c.text));
    }
    return fx_sdk_ui(&g_client, api, &c);
}

static void fail_setup(void) {
    g_failed = 1u;
    g_stage = g_ui_ready ? ST_REFRESH_STATUS : ST_POLL;
}

static void start_stop_sequence(void) {
    g_stop_req = 0u;
    if (!g_armed) {
        g_stage = ST_DONE;
        return;
    }
    g_ratio = 0u;
    g_tag_files = 0u;
    g_stage = ST_STOP_RATIO;
}

static void handle_reply(const FxServiceReply *rp) {
    switch (g_stage) {
    case ST_OPEN_TRANS:
        if (rp->result == FX_OK && rp->value[0]) {
            g_trans_h = rp->value[0];
            g_stage = ST_OPEN_MACH;
        } else {
            fail_setup();
        }
        break;

    case ST_OPEN_MACH:
        if (rp->result == FX_OK && rp->value[0]) {
            g_mach_h = rp->value[0];
            zf_sel_begin_load(&g_sel, ZF_SEL_BASE_ANAM);
            g_stage = ST_SEL_LOAD;
        } else {
            fail_setup();
        }
        break;

    case ST_SEL_LOAD:
        if (!zf_sel_reply(&g_sel, rp)) {
            if (g_sel.rd_n > 0u) {
                parse_sel_bytes(g_sel.rd, g_sel.rd_n);
                zf_sel_restored(&g_sel);
            }
            g_stage = ST_UI_QUERY;
        }
        break;

    case ST_UI_QUERY:
        if (rp->result == FX_OK && rp->bytes >= (uint32_t)sizeof(FxUiInfo)) {
            FxUiInfo info;
            uint8_t *dst = (uint8_t *)&info;
            for (uint32_t i = 0u; i < (uint32_t)sizeof(info); ++i) dst[i] = rp->data[i];
            g_ui_caps = info.capabilities;
        }
        g_stage = ST_UI_PAGE;
        break;

    case ST_UI_PAGE:  g_stage = ST_UI_RATIO; break;
    case ST_UI_RATIO: g_stage = ST_UI_TAG; break;
    case ST_UI_TAG:   g_stage = ST_UI_STATUS; break;

    case ST_UI_STATUS:
        g_ui_ready = 1u;
        zf_idle_gate_begin(&g_idle);
        g_stage = ST_IDLE_GATE;
        break;

    case ST_IDLE_GATE:
        if (!zf_idle_gate_reply(&g_idle, rp)) {
            if (g_idle.is_idle) {
                zf_vidhub_ensure_begin(&g_vh, ZF_MOD_ANAM);
                g_stage = ST_VIDHUB_ENSURE;
            } else {
                /* Retry idle gate cleanly on next tick */
                zf_idle_gate_begin(&g_idle);
            }
        }
        break;

    case ST_VIDHUB_ENSURE:
        if (!zf_vidhub_ensure_reply(&g_vh, rp)) {
            if (!g_vh.ok) {
                fail_setup();
            } else {
                g_sub_idx = 0u;
                g_stage = ST_CAVE_XL_R;
            }
        }
        break;

    case ST_CAVE_XL_R: {
        const uint64_t va = ZF_ANAM_CAVE_VA + (uint64_t)g_sub_idx * 0x1000u;
        if (!zf_pa_from_reply(rp, va, &g_cave_pages[g_sub_idx])) {
            fail_setup();
            break;
        }
        if (g_sub_idx > 0u && g_cave_pages[g_sub_idx] != g_cave_pages[0] + (uint64_t)g_sub_idx * 0x1000u) {
            fail_setup();
            break;
        }
        g_stage = ST_CAVE_XL_W;
        break;
    }

    case ST_CAVE_XL_W:
        if (!zf_pa_from_reply(rp, g_cave_pages[g_sub_idx], 0)) {
            fail_setup();
            break;
        }
        if (++g_sub_idx < ZF_ANAM_CAVE_PAGES) {
            g_stage = ST_CAVE_XL_R;
        } else {
            g_cave_pa = g_cave_pages[0];
            g_stage = ST_DECL_CAVE;
        }
        break;

    case ST_DECL_CAVE:
        g_stage = ST_OPEN_CAVE;
        break;

    case ST_OPEN_CAVE:
        if (rp->result == FX_OK && rp->value[0]) {
            g_cave_h = rp->value[0];
            g_upload_off = 0u;
            g_stage = ST_UPLOAD_CAVE;
        } else {
            fail_setup();
        }
        break;

    case ST_UPLOAD_CAVE:
        if (rp->result != FX_OK) {
            fail_setup();
            break;
        }
        g_upload_off += UPLOAD_CHUNK_BYTES;
        if (g_upload_off >= ZF_ANAM_PAYLOAD_BYTES) {
            g_stage = ST_HDR_RWPA;
        }
        break;

    case ST_HDR_RWPA:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_HDR_RATIO;
        break;

    case ST_HDR_RATIO:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_HDR_TAG;
        break;

    case ST_HDR_TAG:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_HDR_MAGIC;
        break;

    case ST_HDR_MAGIC:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_CAVE_CLN;
        break;

    case ST_CAVE_CLN:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_CAVE_ISYNC;
        break;

    case ST_CAVE_ISYNC:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_sub_idx = 0u;
        zf_patch_u32_dram_begin(&g_p32, zf_anam_text_patches[0].va,
                                zf_anam_text_patches[0].orig_w, zf_anam_text_patches[0].new_w);
        g_stage = ST_PATCH_DIRECT;
        break;

    case ST_PATCH_DIRECT:
        if (!zf_patch_u32_dram_reply(&g_p32, rp)) {
            if (!g_p32.ok) {
                fail_setup();
                break;
            }
            if (++g_sub_idx < DIRECT_PATCH_COUNT) {
                zf_patch_u32_dram_begin(&g_p32, zf_anam_text_patches[g_sub_idx].va,
                                        zf_anam_text_patches[g_sub_idx].orig_w,
                                        zf_anam_text_patches[g_sub_idx].new_w);
            } else {
                g_stage = ST_H265_XL_R;
            }
        }
        break;

    case ST_H265_XL_R:
        if (!zf_pa_from_reply(rp, ZF_ANAM_H265_SITE_VA, &g_h265_pa)) {
            fail_setup();
            break;
        }
        g_stage = ST_H265_XL_W;
        break;

    case ST_H265_XL_W:
        if (!zf_pa_from_reply(rp, g_h265_pa, 0)) {
            fail_setup();
            break;
        }
        g_stage = ST_H265_RD;
        break;

    case ST_H265_RD: {
        if (rp->result != FX_OK) { fail_setup(); break; }
        const uint32_t cur = (uint32_t)rp->value[0];
        if (cur == ZF_ANAM_H265_NEW_W) {
            g_stage = ST_REG_PB_FIT;
        } else if (cur == ZF_ANAM_H265_ORIG_W) {
            g_h265_chain_next = 0u;
            g_stage = ST_H265_CHAIN_WR;
        } else if (zf_is_bl_insn(cur)) {
            g_h265_chain_next = zf_dec_b_target(ZF_ANAM_H265_SITE_VA, cur);
            g_stage = ST_H265_CHAIN_WR;
        } else {
            /* Foreign instruction at 0x402FE308: skip H.265 SAR hook cleanly */
            g_stage = ST_REG_PB_FIT;
        }
        break;
    }

    case ST_H265_CHAIN_WR:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_H265_CHAIN_CLN;
        break;

    case ST_H265_CHAIN_CLN:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_H265_SITE_WR;
        break;

    case ST_H265_SITE_WR:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_H265_SITE_CLN;
        break;

    case ST_H265_SITE_CLN:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_H265_SITE_ISYNC;
        break;

    case ST_H265_SITE_ISYNC:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_REG_PB_FIT;
        break;

    case ST_REG_PB_FIT:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_REG_PB_PREV;
        break;

    case ST_REG_PB_PREV:
        if (rp->result != FX_OK) { fail_setup(); break; }
        g_stage = ST_REG_PB_CLN;
        break;

    case ST_REG_PB_CLN:
        if (rp->result != FX_OK) { fail_setup(); break; }
        zf_vidhub_set_alive_begin(&g_alive, g_vh.hub_pa, ZF_MOD_ANAM, 1u);
        g_stage = ST_SET_ALIVE;
        break;

    case ST_SET_ALIVE:
        if (!zf_vidhub_set_alive_reply(&g_alive, rp)) {
            if (!g_alive.ok) {
                fail_setup();
            } else {
                g_armed = 1u;
                g_stage = ST_REFRESH_STATUS;
            }
        }
        break;

    case ST_SYNC_RATIO:
        g_stage = ST_SYNC_TAG;
        break;

    case ST_SYNC_TAG:
        g_stage = ST_SYNC_CLN;
        break;

    case ST_SYNC_CLN:
        g_cfg_dirty = 0u;
        g_stage = ST_REFRESH_STATUS;
        break;

    case ST_SEL_SAVE:
        if (!zf_sel_reply(&g_sel, rp)) {
            g_sel_dirty = 0u;
            g_stage = ST_REFRESH_STATUS;
        }
        break;

    case ST_SEL_MAINT:
        if (!zf_sel_reply(&g_sel, rp)) {
            g_stage = ST_POLL;
        }
        break;

    case ST_REFRESH_STATUS:
        g_stage = ST_POLL;
        break;

    case ST_POLL:
        if (rp->result == FX_OK && rp->bytes == sizeof(FxUiEvent)) {
            FxUiEvent ev;
            for (uint32_t i = 0u; i < (uint32_t)sizeof(ev); ++i) {
                ((uint8_t *)&ev)[i] = rp->data[i];
            }
            if (ev.event == FX_INPUT_CHANGE && ev.control == UI_RATIO_ID) {
                if (ev.value < RATIO_COUNT && ev.value != g_ratio) {
                    g_ratio = ev.value;
                    g_cfg_dirty = 1u;
                    g_sel_dirty = 1u;
                    g_sel.save_state = ZF_SEL_SAVE_NONE;
                }
            } else if (ev.event == FX_INPUT_CHANGE && ev.control == UI_TAG_ID) {
                const uint32_t nt = ev.value ? 1u : 0u;
                if (nt != g_tag_files) {
                    g_tag_files = nt;
                    g_cfg_dirty = 1u;
                    g_sel_dirty = 1u;
                    g_sel.save_state = ZF_SEL_SAVE_NONE;
                }
            }
        }
        break;

    case ST_STOP_RATIO:    g_stage = ST_STOP_TAG; break;
    case ST_STOP_TAG:      g_stage = ST_STOP_CAVE_CLN; break;
    case ST_STOP_CAVE_CLN: g_stage = ST_STOP_PB_FIT; break;
    case ST_STOP_PB_FIT:   g_stage = ST_STOP_PB_PREV; break;
    case ST_STOP_PB_PREV:  g_stage = ST_STOP_PB_CLN; break;
    case ST_STOP_PB_CLN:
        zf_vidhub_set_alive_begin(&g_alive, g_vh.hub_pa, ZF_MOD_ANAM, 0u);
        g_stage = ST_STOP_ALIVE;
        break;
    case ST_STOP_ALIVE:
        if (!zf_vidhub_set_alive_reply(&g_alive, rp)) {
            g_armed = 0u;
            g_stage = ST_DONE;
        }
        break;

    default:
        break;
    }
}

int fenestra_module_entry(const FxModuleServices *base) {
    if (!base || base->bytes != sizeof(FxServiceModule)) return 1;
    const FxServiceModule *api = (const FxServiceModule *)base;
    if (api->service_abi != FX_SERVICE_ABI) return 2;
    const uint32_t req = FX_SDK_MENU | FX_SDK_BINDING | FX_SDK_NATIVE;
    if ((api->capabilities & req) != req) return 0;

    if (api->event == FX_EVENT_STOP && !g_stop_req) {
        g_stop_req = 1u;
        if (!g_client.pending) start_stop_sequence();
    }

    if (g_client.pending) {
        FxServiceReply rp;
        const FxResult tr = fx_sdk_take(&g_client, api, &rp);
        if (tr == FX_BUSY) return 0;
        if (tr == FX_OK) handle_reply(&rp);
    }

    if (g_stop_req && !g_client.pending && g_stage == ST_POLL) {
        start_stop_sequence();
    }

    if (g_stage == ST_INIT) {
        g_stage = ST_OPEN_TRANS;
    }

    if (g_stage == ST_POLL) {
        if (g_cfg_dirty && g_armed) {
            g_stage = ST_SYNC_RATIO;
        } else if (g_sel_dirty) {
            char buf[ZF_SEL_TEXT_CAP];
            const uint32_t vals[2] = { g_ratio, g_tag_files };
            const uint32_t n = zf_sel_put_kv(buf, (uint32_t)sizeof(buf), "zf-anamorphic", "qt", vals, 2u);
            zf_sel_begin_save(&g_sel, buf, n);
            g_stage = ST_SEL_SAVE;
        } else if (zf_sel_maint_pending(&g_sel)) {
            zf_sel_begin_maint(&g_sel);
            g_stage = ST_SEL_MAINT;
        }
    }

    switch (g_stage) {
    case ST_OPEN_TRANS:
        (void)fx_sdk_open(&g_client, api, "core.translation", 1u);
        break;
    case ST_OPEN_MACH:
        (void)fx_sdk_open(&g_client, api, "core.machine", 1u);
        break;
    case ST_SEL_LOAD:
    case ST_SEL_SAVE:
    case ST_SEL_MAINT:
        (void)zf_sel_submit(&g_sel, &g_client, api);
        break;
    case ST_UI_QUERY:
        (void)fx_sdk_ui_query(&g_client, api, 0u);
        break;
    case ST_UI_PAGE:
    case ST_UI_RATIO:
    case ST_UI_TAG:
    case ST_UI_STATUS:
    case ST_REFRESH_STATUS:
        (void)submit_ui(api, g_stage);
        break;
    case ST_IDLE_GATE:
        (void)zf_idle_gate_submit(&g_idle, &g_client, api, g_mach_h);
        break;
    case ST_VIDHUB_ENSURE:
        (void)zf_vidhub_ensure_submit(&g_vh, &g_client, api, g_trans_h, g_mach_h);
        break;
    case ST_CAVE_XL_R:
        (void)zf_submit_xl_read(&g_client, api, g_trans_h, ZF_ANAM_CAVE_VA + (uint64_t)g_sub_idx * 0x1000u);
        break;
    case ST_CAVE_XL_W:
        (void)zf_submit_xl_write(&g_client, api, g_trans_h, g_cave_pages[g_sub_idx]);
        break;
    case ST_DECL_CAVE: {
        FxBindingInfo b;
        uint8_t *z = (uint8_t *)&b;
        for (uint32_t i = 0u; i < (uint32_t)sizeof(b); ++i) z[i] = 0u;
        b.kind = FX_BIND_TABLE;
        b.abi = FX_CALL_BYTES;
        b.version = 1u;
        b.flags = FX_BIND_READ | FX_BIND_WRITE;
        b.capabilities = FX_SDK_NATIVE;
        b.bytes = ZF_ANAM_PAYLOAD_BYTES;
        b.address = g_cave_pa;
        copy_str(b.name, (uint32_t)sizeof(b.name), "zf.c301.anam.cave");
        (void)fx_sdk_declare(&g_client, api, &b);
        break;
    }
    case ST_OPEN_CAVE:
        (void)fx_sdk_open(&g_client, api, "zf.c301.anam.cave", 1u);
        break;
    case ST_UPLOAD_CAVE: {
        uint32_t step = ZF_ANAM_PAYLOAD_BYTES - g_upload_off;
        if (step > UPLOAD_CHUNK_BYTES) step = UPLOAD_CHUNK_BYTES;
        (void)fx_sdk_platform(&g_client, api, FX_BIND_STORE, g_cave_h, g_upload_off, step,
                              zf_anam_payload + g_upload_off, step);
        break;
    }
    case ST_HDR_RWPA:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_cave_pa + ZF_ANAM_OFF_RW_PA, g_cave_pa, 8u);
        break;
    case ST_HDR_RATIO:
    case ST_SYNC_RATIO:
    case ST_STOP_RATIO:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_cave_pa + ZF_ANAM_OFF_RATIO, g_ratio, 4u);
        break;
    case ST_HDR_TAG:
    case ST_SYNC_TAG:
    case ST_STOP_TAG:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_cave_pa + ZF_ANAM_OFF_TAG_FILES, g_tag_files, 4u);
        break;
    case ST_HDR_MAGIC:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_cave_pa + ZF_ANAM_OFF_MAGIC, ZF_ANAM_MAGIC, 4u);
        break;
    case ST_CAVE_CLN:
        (void)zf_submit_mach_clean(&g_client, api, g_mach_h, g_cave_pa, ZF_ANAM_PAYLOAD_BYTES);
        break;
    case ST_CAVE_ISYNC:
        (void)zf_submit_mach_isync(&g_client, api, g_mach_h, ZF_ANAM_CAVE_VA, ZF_ANAM_PAYLOAD_BYTES);
        break;
    case ST_SYNC_CLN:
    case ST_STOP_CAVE_CLN:
        (void)zf_submit_mach_clean(&g_client, api, g_mach_h, g_cave_pa, 64u);
        break;
    case ST_PATCH_DIRECT:
        (void)zf_patch_u32_dram_submit(&g_p32, &g_client, api, g_trans_h, g_mach_h);
        break;
    case ST_H265_XL_R:
        (void)zf_submit_xl_read(&g_client, api, g_trans_h, ZF_ANAM_H265_SITE_VA);
        break;
    case ST_H265_XL_W:
        (void)zf_submit_xl_write(&g_client, api, g_trans_h, g_h265_pa);
        break;
    case ST_H265_RD:
        (void)zf_submit_mach_read(&g_client, api, g_mach_h, ZF_ANAM_H265_SITE_VA, 4u);
        break;
    case ST_H265_CHAIN_WR:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_cave_pa + ZF_ANAM_OFF_H265_CHAIN, g_h265_chain_next, 8u);
        break;
    case ST_H265_CHAIN_CLN:
        (void)zf_submit_mach_clean(&g_client, api, g_mach_h, g_cave_pa + ZF_ANAM_OFF_H265_CHAIN, 8u);
        break;
    case ST_H265_SITE_WR:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_h265_pa, ZF_ANAM_H265_NEW_W, 4u);
        break;
    case ST_H265_SITE_CLN:
        (void)zf_submit_mach_clean(&g_client, api, g_mach_h, g_h265_pa, 4u);
        break;
    case ST_H265_SITE_ISYNC:
        (void)zf_submit_mach_isync(&g_client, api, g_mach_h, ZF_ANAM_H265_SITE_VA, 4u);
        break;
    case ST_REG_PB_FIT:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_vh.hub_pa + ZF_VH_OFF_DQ_PB_FIT_FN, ZF_ANAM_CB_PB_FIT_VA, 8u);
        break;
    case ST_REG_PB_PREV:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_vh.hub_pa + ZF_VH_OFF_DQ_PB_PREV_FN, ZF_ANAM_CB_PB_PREV_VA, 8u);
        break;
    case ST_STOP_PB_FIT:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_vh.hub_pa + ZF_VH_OFF_DQ_PB_FIT_FN, 0u, 8u);
        break;
    case ST_STOP_PB_PREV:
        (void)zf_submit_mach_write(&g_client, api, g_mach_h, g_vh.hub_pa + ZF_VH_OFF_DQ_PB_PREV_FN, 0u, 8u);
        break;
    case ST_REG_PB_CLN:
    case ST_STOP_PB_CLN:
        (void)zf_submit_mach_clean(&g_client, api, g_mach_h, g_vh.hub_pa + 0x40u, 64u);
        break;
    case ST_SET_ALIVE:
    case ST_STOP_ALIVE:
        (void)zf_vidhub_set_alive_submit(&g_alive, &g_client, api, g_mach_h);
        break;
    case ST_POLL:
        (void)fx_sdk_events(&g_client, api);
        break;
    default:
        break;
    }
    return 0;
}
