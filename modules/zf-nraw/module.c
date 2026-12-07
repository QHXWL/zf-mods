/* zf-nraw.wlm — Standalone 5-Family Simultaneous N-RAW Module for Nikon Zf C 3.01 + Fenestra SDK.
 *
 * Adds full N-RAW 12-bit (.NEV) video recording & playback with ZERO EG firmware reflash:
 *   1. 6K 3:2 Open Gate (6048x4032 / 6060x4040, E53=2, og_kind=6) 30/25/24p, High clamped 2.5 bpp
 *   2. 6K 16:9          (6048x3402 / 6060x3410, E53=6, og_kind=0) 30/25/24p, High unclamped 3.0 bpp
 *   3. 4K 3:2 Open Gate (4032x2688 / 4040x2692, E53=3, og_kind=3) 30/25/24p, 3.0/2.0/1.5/1.0 bpp
 *   4. 4.0K FX 16:9     (4032x2268 / 4040x2276, E53=4, og_kind=0) 30/25/24p, Z5II rates + Fine/Basic
 *   5. 4.0K DX 16:9     (3984x2240 / 3996x2248, E53=5, og_kind=0) 30/25/24p, Z5II rates + Fine/Basic
 *
 * Native Nikon Camera Menus:
 *   - Video file type (0x2FFF): "N-RAW 12-bit (NEV)" (29 languages + localized ? help)
 *   - Frame size/frame rate (15 simultaneous rows in main menu + 15-tile 3x5 i-Menu + DISP + PTP)
 *   - Native 4-tier Video quality (N-RAW) Subpage 0x4D: High / Fine / Normal / Basic + SNOR persist
 *
 * Strict invariants:
 *   - Zero relocations, zero FP/SIMD, zero ZF_FONT.md banned glyphs.
 *   - Reader-first install / Producer-first clean stock restore; switches ft 6 -> 2 on Off/STOP.
 *   - Composes cleanly with zf-prores, zf-prores-raw, zf-log, zf-anamorphic via ZfVidHub + B-chaining.
 */
#define ZF_SEL_ONE_FILE 1

#include "../common/zf_suite_abi.h"
#include "../common/zf_sel.h"
#include "../common/zf_vidhub_init.h"
#include "../common/zf_raw_og_init.h"
#include "zf_nraw_payload.h"

#define ZF_FW_MEMCPY_VA  UINT64_C(0x4123D580)
#define ZF_STAGE_BYTES   4096u

enum {
    UI_PAGE_ID   = 1u,
    UI_ENABLE_ID = 2u,
    UI_TIER_ID   = 3u,
    UI_MODES_ID  = 4u,
    UI_STATUS_ID = 5u
};

enum {
    NR_ST_BOOT = 0u,
    NR_ST_OPEN_TRANS,
    NR_ST_OPEN_MACH,
    NR_ST_OPEN_MEM,
    NR_ST_DECL_PGET,
    NR_ST_OPEN_PGET,
    NR_ST_DECL_PSET,
    NR_ST_OPEN_PSET,
    NR_ST_DECL_MEMCPY,
    NR_ST_OPEN_MEMCPY,
    NR_ST_SEL_LOAD,
    NR_ST_UI_QUERY,
    NR_ST_UI_PUT,

    /* Install pipeline */
    NR_ST_INST_IDLE,
    NR_ST_INST_VH,
    NR_ST_INST_ROG,
    NR_ST_INST_ALLOC_STAGE,
    NR_ST_INST_XL_R,
    NR_ST_INST_XL_W,
    NR_ST_INST_STAGE_COPY,
    NR_ST_INST_MEMCPY_PAGE,
    NR_ST_INST_CLEAN_PAGE,
    NR_ST_INST_ISYNC_CAVE,
    NR_ST_INST_FREE_STAGE,
    NR_ST_INST_DECL_FN,
    NR_ST_INST_OPEN_FN,
    NR_ST_INST_CHAIN_B,
    NR_ST_INST_EL1_INIT,
    NR_ST_INST_TEXT,
    NR_ST_INST_APPLY_TIER,
    NR_ST_INST_READ_TIER,
    NR_ST_INST_CHK_FT,
    NR_ST_INST_CHK_SZ,
    NR_ST_INST_CHK_RT,
    NR_ST_INST_SAN_SZ,
    NR_ST_INST_SAN_RT,
    NR_ST_INST_ALIVE,
    NR_ST_INST_PTP,

    /* Live Tier Update */
    NR_ST_TIER_CALL,

    /* Clean Off / Stock Restore pipeline */
    NR_ST_REST_IDLE,
    NR_ST_REST_CHK_FT,
    NR_ST_REST_SET_FT2,
    NR_ST_REST_REPLAN,
    NR_ST_REST_ALIVE,
    NR_ST_REST_PTP,
    NR_ST_REST_TEXT,
    NR_ST_REST_EL1,

    /* Save selection & Idle UI polling */
    NR_ST_SEL_SAVE,
    NR_ST_POLL_TIER,
    NR_ST_IDLE_POLL,
    NR_ST_DISABLED
};

static const char TIER_LABELS[4][8] = {
    ZF_UI_STR("High"),
    ZF_UI_STR("Fine"),
    ZF_UI_STR("Normal"),
    ZF_UI_STR("Basic")
};

typedef struct {
    FxSdkClient   client;
    uint32_t      stage;
    uint32_t      ui_caps;
    uint32_t      ui_step;
    uint32_t      ui_published;
    uint32_t      stopping;
    uint32_t      installed;
    uint32_t      cave_uploaded;
    uint32_t      want_on;
    uint32_t      tier;           /* 0=High, 1=Fine, 2=Normal, 3=Basic */
    uint32_t      sel_has_tier;
    uint32_t      need_save;
    uint32_t      busy_retry;
    uint32_t      err_code;
    uint32_t      poll_div;
    uint32_t      sub_idx;
    uint32_t      fn_idx;
    uint32_t      san_size;

    uint64_t      trans_h;
    uint64_t      mach_h;
    uint64_t      mem_h;
    uint64_t      pget_h;
    uint64_t      pset_h;
    uint64_t      memcpy_h;
    uint64_t      el1_init_h;
    uint64_t      el1_rest_h;
    uint64_t      el1_tier_h;

    uint64_t      stage_buf_h;
    uint64_t      stage_buf_va;

    uint64_t      hub_pa;
    uint64_t      cave_pa[ZF_NRAW_PAYLOAD_PAGES];

    /* 3 B-chain states: [0]=text(0x40338EE8), [1]=icon_idx(0x40338A1C), [2]=icon_val(0x40338AEC) */
    ZfChainB      chains[3];

    ZfSel         sel;
    ZfIdleGate    idle;
    ZfVidHubInit  vh;
    ZfRawOgInit   rog;
    ZfVidHubAlive alive;
    ZfVidHubPtpSync ptp;
    ZfPatchU32Dram p32;
} ZfNrawState;

static ZfNrawState g;

static void copy_str(char *dst, uint32_t cap, const char *src) {
    uint32_t i = 0u;
    if (!cap) return;
    while (src[i] && i + 1u < cap) {
        dst[i] = src[i];
        ++i;
    }
    dst[i] = '\0';
}

static void zero_bytes(void *p, uint32_t n) {
    uint8_t *b = (uint8_t *)p;
    for (uint32_t i = 0u; i < n; ++i) b[i] = 0u;
}

static void format_status(char *out, uint32_t cap) {
    const char *base;
    if (g.err_code) {
        base = ZF_UI_STR("Error");
    } else if (g.busy_retry) {
        base = ZF_UI_STR("Busy");
    } else if (g.installed) {
        base = ZF_UI_STR("Active");
    } else if (g.want_on) {
        base = ZF_UI_STR("Ready");
    } else {
        base = ZF_UI_STR("Off");
    }
    uint32_t p = zf_sel_put_str(out, 0u, cap, base);
    const char *suf = zf_sel_save_suffix(&g.sel);
    if (suf[0]) (void)zf_sel_put_str(out, p, cap, suf);
}

static FxResult submit_ui_item(const FxServiceModule *api, uint32_t item) {
    FxUiControl c;
    zero_bytes(&c, (uint32_t)sizeof(c));
    c.abi = FX_PLATFORM_ABI;
    c.bytes = (uint32_t)sizeof(c);
    c.flags = FX_UI_VISIBLE | FX_UI_ENABLED;

    if (item == 0u) {
        c.id = UI_PAGE_ID;
        c.kind = FX_UI_PAGE;
        if (g.ui_caps & FX_UI_CAP_ROOT) c.flags |= FX_UI_ROOT;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("N-RAW"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("12-bit NEV and Open Gate"));
    } else if (item == 1u) {
        c.id = UI_ENABLE_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_SWITCH;
        c.value = g.want_on ? 1u : 0u;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Enable N-RAW"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("15 modes in native Nikon menus"));
    } else if (item == 2u) {
        c.id = UI_TIER_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_CHOICE;
        c.option_count = 4u;
        c.value = g.tier & 3u;
        if (!g.installed) c.flags &= ~(uint32_t)FX_UI_ENABLED;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Tier"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("Synced with native Video menu"));
        for (uint32_t i = 0u; i < 4u; ++i) {
            copy_str(c.options[i], (uint32_t)sizeof(c.options[i]), TIER_LABELS[i]);
        }
    } else if (item == 3u) {
        c.id = UI_MODES_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Modes"));
        copy_str(c.text, (uint32_t)sizeof(c.text), ZF_UI_STR("6K OG, 6K 16:9, 4K OG, 4K FX/DX"));
    } else {
        c.id = UI_STATUS_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), ZF_UI_STR("Status"));
        format_status(c.text, (uint32_t)sizeof(c.text));
    }
    return fx_sdk_ui(&g.client, api, &c);
}

static FxResult submit_decl_fn(const FxServiceModule *api, const char *name, uint64_t addr) {
    FxBindingInfo b;
    zero_bytes(&b, (uint32_t)sizeof(b));
    b.kind = FX_BIND_FUNCTION;
    b.abi = FX_CALL_U64_8;
    b.version = 1u;
    b.capabilities = FX_SDK_NATIVE;
    b.address = addr;
    copy_str(b.name, (uint32_t)sizeof(b.name), name);
    return fx_sdk_declare(&g.client, api, &b);
}

static FxResult submit_call2(const FxServiceModule *api, uint64_t fn_h, uint64_t a0, uint64_t a1) {
    const uint64_t a[8] = { a0, a1, 0u, 0u, 0u, 0u, 0u, 0u };
    return fx_sdk_platform(&g.client, api, FX_BIND_CALL, fn_h, 0u, 0u, a, (uint32_t)sizeof(a));
}

static FxResult submit_call3(const FxServiceModule *api, uint64_t fn_h, uint64_t a0, uint64_t a1, uint64_t a2) {
    const uint64_t a[8] = { a0, a1, a2, 0u, 0u, 0u, 0u, 0u };
    return fx_sdk_platform(&g.client, api, FX_BIND_CALL, fn_h, 0u, 0u, a, (uint32_t)sizeof(a));
}

static void start_chain_b(uint32_t idx) {
    if (idx == 0u) {
        zf_chain_b_install_begin(&g.chains[0], 0x40338EE8u, 0xD29ED509u,
                                 ZF_NRAW_SYM_TEXT_ENTRY, g.cave_pa[0] + ZF_NRAW_OFF_CHAIN_TEXT);
    } else if (idx == 1u) {
        zf_chain_b_install_begin(&g.chains[1], 0x40338A1Cu, 0xD284CF09u,
                                 ZF_NRAW_SYM_ICON_IDX, g.cave_pa[0] + ZF_NRAW_OFF_CHAIN_IIDX);
    } else {
        zf_chain_b_install_begin(&g.chains[2], 0x40338AECu, 0xD284CF08u,
                                 ZF_NRAW_SYM_ICON_VAL, g.cave_pa[0] + ZF_NRAW_OFF_CHAIN_IVAL);
    }
}

static void begin_save_sel(void) {
    char buf[ZF_SEL_TEXT_CAP];
    const uint32_t vals[2] = { g.want_on ? 1u : 0u, g.tier & 3u };
    const uint32_t n = zf_sel_put_kv(buf, (uint32_t)sizeof(buf), "zf-nraw", "mt", vals, 2u);
    zf_sel_begin_save(&g.sel, buf, n);
    g.need_save = 0u;
    g.stage = NR_ST_SEL_SAVE;
}

static void enter_ui_refresh_or_idle(void) {
    if (g.stopping) {
        g.stage = NR_ST_DISABLED;
        return;
    }
    if (g.need_save) {
        begin_save_sel();
        return;
    }
    g.ui_step = g.ui_published ? 1u : 0u;
    g.stage = NR_ST_UI_PUT;
}

static void begin_install_flow(void) {
    g.err_code = 0u;
    g.busy_retry = 0u;
    zf_idle_gate_begin(&g.idle);
    g.stage = NR_ST_INST_IDLE;
}

static void begin_restore_flow(void) {
    g.err_code = 0u;
    g.busy_retry = 0u;
    if (!g.installed) {
        enter_ui_refresh_or_idle();
        return;
    }
    zf_idle_gate_begin(&g.idle);
    g.stage = NR_ST_REST_IDLE;
}

static void fail_to_ui(uint32_t code) {
    g.err_code = code;
    g.want_on = g.installed;
    enter_ui_refresh_or_idle();
}

static void handle_reply(const FxServiceReply *rp) {
    if (g.stage == NR_ST_SEL_LOAD) {
        if (zf_sel_reply(&g.sel, rp)) return;
        g.want_on = 1u;
        g.tier = 0u;
        g.sel_has_tier = 0u;
        uint32_t v = 0u;
        if (zf_sel_kv(&g.sel, "m", &v)) g.want_on = (v != 0u) ? 1u : 0u;
        if (zf_sel_kv(&g.sel, "t", &v) && v < 4u) { g.tier = v; g.sel_has_tier = 1u; }
        g.stage = NR_ST_UI_QUERY;
        return;
    }
    if (g.stage == NR_ST_SEL_SAVE) {
        if (zf_sel_reply(&g.sel, rp)) return;
        g.ui_step = g.ui_published ? 1u : 0u;
        g.stage = NR_ST_UI_PUT;
        return;
    }

    switch (g.stage) {
    case NR_ST_OPEN_TRANS:
        if (rp->result != FX_OK || !rp->value[0]) { g.stage = NR_ST_DISABLED; return; }
        g.trans_h = rp->value[0];
        g.stage = NR_ST_OPEN_MACH;
        return;
    case NR_ST_OPEN_MACH:
        if (rp->result != FX_OK || !rp->value[0]) { g.stage = NR_ST_DISABLED; return; }
        g.mach_h = rp->value[0];
        g.stage = NR_ST_OPEN_MEM;
        return;
    case NR_ST_OPEN_MEM:
        if (rp->result != FX_OK || !rp->value[0]) { g.stage = NR_ST_DISABLED; return; }
        g.mem_h = rp->value[0];
        g.stage = NR_ST_DECL_PGET;
        return;
    case NR_ST_DECL_PGET:
        g.stage = NR_ST_OPEN_PGET;
        return;
    case NR_ST_OPEN_PGET:
        if (rp->result != FX_OK || !rp->value[0]) { g.stage = NR_ST_DISABLED; return; }
        g.pget_h = rp->value[0];
        g.stage = NR_ST_DECL_PSET;
        return;
    case NR_ST_DECL_PSET:
        g.stage = NR_ST_OPEN_PSET;
        return;
    case NR_ST_OPEN_PSET:
        if (rp->result != FX_OK || !rp->value[0]) { g.stage = NR_ST_DISABLED; return; }
        g.pset_h = rp->value[0];
        g.stage = NR_ST_DECL_MEMCPY;
        return;
    case NR_ST_DECL_MEMCPY:
        g.stage = NR_ST_OPEN_MEMCPY;
        return;
    case NR_ST_OPEN_MEMCPY:
        if (rp->result != FX_OK || !rp->value[0]) { g.stage = NR_ST_DISABLED; return; }
        g.memcpy_h = rp->value[0];
        zf_sel_begin_load(&g.sel, "zfnr");
        g.stage = NR_ST_SEL_LOAD;
        return;

    case NR_ST_UI_QUERY: {
        g.ui_caps = 0u;
        if (rp->result == FX_OK && rp->bytes >= (uint32_t)sizeof(FxUiInfo)) {
            FxUiInfo info;
            uint8_t *dst = (uint8_t *)&info;
            for (uint32_t i = 0u; i < (uint32_t)sizeof(info); ++i) dst[i] = rp->data[i];
            g.ui_caps = info.capabilities;
        }
        g.ui_step = 0u;
        g.stage = NR_ST_UI_PUT;
        return;
    }
    case NR_ST_UI_PUT:
        if (++g.ui_step < 5u) return;
        if (!g.ui_published) {
            g.ui_published = 1u;
            if (g.want_on && !g.installed && !g.stopping && !g.err_code) {
                begin_install_flow();
                return;
            }
        }
        g.stage = g.stopping ? NR_ST_DISABLED : NR_ST_IDLE_POLL;
        return;

    /* ---- Install pipeline ---- */
    case NR_ST_INST_IDLE:
        if (zf_idle_gate_reply(&g.idle, rp)) return;
        if (!g.idle.is_idle) {
            g.busy_retry = 1u;
            enter_ui_refresh_or_idle();
            return;
        }
        zf_vidhub_ensure_begin(&g.vh, ZF_MOD_NRAW);
        g.stage = NR_ST_INST_VH;
        return;
    case NR_ST_INST_VH:
        if (zf_vidhub_ensure_reply(&g.vh, rp)) return;
        if (!g.vh.ok) { fail_to_ui(10u); return; }
        g.hub_pa = g.vh.hub_pa;
        zf_vidhub_ensure_raw_og_begin(&g.rog, g.hub_pa, 1u);
        g.stage = NR_ST_INST_ROG;
        return;
    case NR_ST_INST_ROG:
        if (zf_vidhub_ensure_raw_og_reply(&g.rog, rp)) return;
        if (!g.rog.ok) { fail_to_ui(11u); return; }
        if (g.cave_uploaded) {
            /* Slice 3 + B-chains already installed once in this boot; re-enable cleanly without touching B-chains */
            g.stage = NR_ST_INST_EL1_INIT;
            return;
        }
        g.stage = NR_ST_INST_ALLOC_STAGE;
        return;
    case NR_ST_INST_ALLOC_STAGE:
        if (rp->result != FX_OK || !rp->value[0] || !rp->value[1]) { fail_to_ui(12u); return; }
        g.stage_buf_h = rp->value[0];
        g.stage_buf_va = rp->value[1];
        g.sub_idx = 0u;
        g.stage = NR_ST_INST_XL_R;
        return;
    case NR_ST_INST_XL_R: {
        const uint64_t va = ZF_NRAW_CAVE_VA + (uint64_t)g.sub_idx * 0x1000u;
        if (rp->result != FX_OK || !zf_pa_from_reply(rp, va, &g.cave_pa[g.sub_idx])) {
            fail_to_ui(13u);
            return;
        }
        g.stage = NR_ST_INST_XL_W;
        return;
    }
    case NR_ST_INST_XL_W:
        if (rp->result != FX_OK || !zf_pa_from_reply(rp, g.cave_pa[g.sub_idx], 0)) {
            fail_to_ui(14u);
            return;
        }
        g.stage = NR_ST_INST_STAGE_COPY;
        return;
    case NR_ST_INST_STAGE_COPY:
        if (rp->result != FX_OK) { fail_to_ui(15u); return; }
        g.stage = NR_ST_INST_MEMCPY_PAGE;
        return;
    case NR_ST_INST_MEMCPY_PAGE:
        if (rp->result != FX_OK) { fail_to_ui(16u); return; }
        g.stage = NR_ST_INST_CLEAN_PAGE;
        return;
    case NR_ST_INST_CLEAN_PAGE:
        if (rp->result != FX_OK) { fail_to_ui(17u); return; }
        if (++g.sub_idx < ZF_NRAW_PAYLOAD_PAGES) {
            g.stage = NR_ST_INST_XL_R;
            return;
        }
        g.stage = NR_ST_INST_ISYNC_CAVE;
        return;
    case NR_ST_INST_ISYNC_CAVE:
        if (rp->result != FX_OK) { fail_to_ui(18u); return; }
        g.stage = NR_ST_INST_FREE_STAGE;
        return;
    case NR_ST_INST_FREE_STAGE:
        g.stage_buf_h = 0u;
        g.stage_buf_va = 0u;
        g.fn_idx = 0u;
        g.stage = NR_ST_INST_DECL_FN;
        return;
    case NR_ST_INST_DECL_FN:
        g.stage = NR_ST_INST_OPEN_FN;
        return;
    case NR_ST_INST_OPEN_FN:
        if (rp->result != FX_OK || !rp->value[0]) { fail_to_ui(19u); return; }
        if (g.fn_idx == 0u) g.el1_init_h = rp->value[0];
        else if (g.fn_idx == 1u) g.el1_rest_h = rp->value[0];
        else g.el1_tier_h = rp->value[0];
        if (++g.fn_idx < 3u) {
            g.stage = NR_ST_INST_DECL_FN;
            return;
        }
        /* Reader-first: install 3 B-chains before populating virtual IDs */
        g.sub_idx = 0u;
        start_chain_b(0u);
        g.stage = NR_ST_INST_CHAIN_B;
        return;
    case NR_ST_INST_CHAIN_B:
        if (zf_chain_b_install_reply(&g.chains[g.sub_idx], rp)) return;
        if (!g.chains[g.sub_idx].ok) { fail_to_ui(20u + g.sub_idx); return; }
        if (++g.sub_idx < 3u) {
            start_chain_b(g.sub_idx);
            return;
        }
        g.cave_uploaded = 1u;
        g.stage = NR_ST_INST_EL1_INIT;
        return;
    case NR_ST_INST_EL1_INIT:
        if (rp->result != FX_OK || (uint32_t)rp->value[0] != ZF_NRAW_MAGIC) {
            fail_to_ui(25u);
            return;
        }
        g.sub_idx = 0u;
        zf_patch_u32_dram_begin(&g.p32, zf_nraw_text_patches[0].va,
                                zf_nraw_text_patches[0].orig_w, zf_nraw_text_patches[0].new_w);
        g.stage = NR_ST_INST_TEXT;
        return;
    case NR_ST_INST_TEXT:
        if (zf_patch_u32_dram_reply(&g.p32, rp)) return;
        if (!g.p32.ok) { fail_to_ui(30u); return; }
        if (++g.sub_idx < ZF_NRAW_TEXT_PATCH_COUNT) {
            zf_patch_u32_dram_begin(&g.p32, zf_nraw_text_patches[g.sub_idx].va,
                                    zf_nraw_text_patches[g.sub_idx].orig_w,
                                    zf_nraw_text_patches[g.sub_idx].new_w);
            return;
        }
        g.stage = g.sel_has_tier ? NR_ST_INST_APPLY_TIER : NR_ST_INST_READ_TIER;
        return;
    case NR_ST_INST_APPLY_TIER:
        g.stage = NR_ST_INST_CHK_FT;
        return;
    case NR_ST_INST_READ_TIER:
        if (rp->result == FX_OK) g.tier = (uint32_t)rp->value[0] & 3u;
        g.stage = NR_ST_INST_CHK_FT;
        return;
    case NR_ST_INST_CHK_FT:
        if (rp->result == FX_OK && (uint32_t)rp->value[0] == 6u) {
            g.stage = NR_ST_INST_CHK_SZ;
            return;
        }
        zf_vidhub_set_alive_begin(&g.alive, g.hub_pa, ZF_MOD_NRAW, 1u);
        g.stage = NR_ST_INST_ALIVE;
        return;
    case NR_ST_INST_CHK_SZ:
        g.san_size = (rp->result == FX_OK) ? (uint32_t)rp->value[0] : 0u;
        g.stage = NR_ST_INST_CHK_RT;
        return;
    case NR_ST_INST_CHK_RT: {
        const uint32_t rt = (rp->result == FX_OK) ? (uint32_t)rp->value[0] : 0u;
        const int sz_ok = (g.san_size >= 2u && g.san_size <= 6u);
        const int rt_ok = (rt >= 6u && rt <= 8u);
        if (!sz_ok || !rt_ok) {
            g.stage = NR_ST_INST_SAN_SZ;
            return;
        }
        zf_vidhub_set_alive_begin(&g.alive, g.hub_pa, ZF_MOD_NRAW, 1u);
        g.stage = NR_ST_INST_ALIVE;
        return;
    }
    case NR_ST_INST_SAN_SZ:
        g.stage = NR_ST_INST_SAN_RT;
        return;
    case NR_ST_INST_SAN_RT:
        zf_vidhub_set_alive_begin(&g.alive, g.hub_pa, ZF_MOD_NRAW, 1u);
        g.stage = NR_ST_INST_ALIVE;
        return;
    case NR_ST_INST_ALIVE:
        if (zf_vidhub_set_alive_reply(&g.alive, rp)) return;
        zf_vidhub_rebuild_ptp_begin(&g.ptp, g.hub_pa);
        g.stage = NR_ST_INST_PTP;
        return;
    case NR_ST_INST_PTP:
        if (zf_vidhub_rebuild_ptp_reply(&g.ptp, rp)) return;
        g.installed = 1u;
        g.want_on = 1u;
        enter_ui_refresh_or_idle();
        return;

    /* ---- Live Tier Change ---- */
    case NR_ST_TIER_CALL:
        g.need_save = 1u;
        enter_ui_refresh_or_idle();
        return;

    /* ---- Clean Off / Stock Restore pipeline ---- */
    case NR_ST_REST_IDLE:
        if (zf_idle_gate_reply(&g.idle, rp)) return;
        if (!g.idle.is_idle) {
            g.busy_retry = 1u;
            g.want_on = 1u;
            enter_ui_refresh_or_idle();
            return;
        }
        g.stage = NR_ST_REST_CHK_FT;
        return;
    case NR_ST_REST_CHK_FT:
        if (rp->result == FX_OK && (uint32_t)rp->value[0] == 6u) {
            g.stage = NR_ST_REST_SET_FT2;
            return;
        }
        zf_vidhub_set_alive_begin(&g.alive, g.hub_pa, ZF_MOD_NRAW, 0u);
        g.stage = NR_ST_REST_ALIVE;
        return;
    case NR_ST_REST_SET_FT2:
        g.stage = NR_ST_REST_REPLAN;
        return;
    case NR_ST_REST_REPLAN:
        zf_vidhub_set_alive_begin(&g.alive, g.hub_pa, ZF_MOD_NRAW, 0u);
        g.stage = NR_ST_REST_ALIVE;
        return;
    case NR_ST_REST_ALIVE:
        if (zf_vidhub_set_alive_reply(&g.alive, rp)) return;
        zf_vidhub_rebuild_ptp_begin(&g.ptp, g.hub_pa);
        g.stage = NR_ST_REST_PTP;
        return;
    case NR_ST_REST_PTP:
        if (zf_vidhub_rebuild_ptp_reply(&g.ptp, rp)) return;
        /* Producer-first restore: restore all 65 .text patches first */
        g.sub_idx = ZF_NRAW_TEXT_PATCH_COUNT;
        --g.sub_idx;
        zf_patch_u32_dram_begin(&g.p32, zf_nraw_text_patches[g.sub_idx].va,
                                zf_nraw_text_patches[g.sub_idx].new_w,
                                zf_nraw_text_patches[g.sub_idx].orig_w);
        g.stage = NR_ST_REST_TEXT;
        return;
    case NR_ST_REST_TEXT:
        if (zf_patch_u32_dram_reply(&g.p32, rp)) return;
        if (g.sub_idx > 0u) {
            --g.sub_idx;
            zf_patch_u32_dram_begin(&g.p32, zf_nraw_text_patches[g.sub_idx].va,
                                    zf_nraw_text_patches[g.sub_idx].new_w,
                                    zf_nraw_text_patches[g.sub_idx].orig_w);
            return;
        }
        g.stage = NR_ST_REST_EL1;
        return;
    case NR_ST_REST_EL1:
        /* zf_nraw_el1_restore already restored all ZfVidHub/RW .data tables and set enabled=0 + dc cvau,
         * leaving all 3 B-chain nodes as 3-insn transparent passthroughs (safe with peer chained modules). */
        g.installed = 0u;
        enter_ui_refresh_or_idle();
        return;

    /* ---- Live Tier Poll & UI Event Poll ---- */
    case NR_ST_POLL_TIER:
        if (rp->result == FX_OK) {
            const uint32_t live_t = (uint32_t)rp->value[0] & 3u;
            if (live_t != g.tier) {
                g.tier = live_t;
                g.ui_step = 2u;
                g.stage = NR_ST_UI_PUT;
                return;
            }
        }
        g.stage = NR_ST_IDLE_POLL;
        return;

    case NR_ST_IDLE_POLL:
        if (rp->result == FX_OK && rp->bytes >= sizeof(FxUiEvent)) {
            FxUiEvent ev;
            const uint8_t *src = rp->data;
            uint8_t *dst = (uint8_t *)&ev;
            for (uint32_t i = 0u; i < (uint32_t)sizeof(ev); ++i) dst[i] = src[i];
            if (ev.event == FX_INPUT_CHANGE && ev.control == UI_ENABLE_ID) {
                const uint32_t next_on = ev.value ? 1u : 0u;
                if (next_on != g.want_on) {
                    g.want_on = next_on;
                    g.need_save = 1u;
                    if (g.want_on) begin_install_flow();
                    else begin_restore_flow();
                    return;
                }
            } else if (ev.event == FX_INPUT_CHANGE && ev.control == UI_TIER_ID) {
                const uint32_t next_t = ev.value & 3u;
                if (g.installed && next_t != g.tier) {
                    g.tier = next_t;
                    g.stage = NR_ST_TIER_CALL;
                    return;
                }
            }
        }
        if (g.installed && ((++g.poll_div & 7u) == 0u)) {
            g.stage = NR_ST_POLL_TIER;
        }
        return;

    default:
        break;
    }
}

static void submit_current(const FxServiceModule *api) {
    if (g.stage == NR_ST_SEL_LOAD || g.stage == NR_ST_SEL_SAVE) {
        (void)zf_sel_submit(&g.sel, &g.client, api);
        return;
    }

    switch (g.stage) {
    case NR_ST_OPEN_TRANS:
        (void)fx_sdk_open(&g.client, api, "core.translation", 1u);
        break;
    case NR_ST_OPEN_MACH:
        (void)fx_sdk_open(&g.client, api, "core.machine", 1u);
        break;
    case NR_ST_OPEN_MEM:
        (void)fx_sdk_open(&g.client, api, "core.memory", 1u);
        break;
    case NR_ST_DECL_PGET:
        (void)submit_decl_fn(api, "zf.nraw.pget", ZF_FW_PROP_GET);
        break;
    case NR_ST_OPEN_PGET:
        (void)fx_sdk_open(&g.client, api, "zf.nraw.pget", 1u);
        break;
    case NR_ST_DECL_PSET:
        (void)submit_decl_fn(api, "zf.nraw.pset", ZF_FW_PROP_SET);
        break;
    case NR_ST_OPEN_PSET:
        (void)fx_sdk_open(&g.client, api, "zf.nraw.pset", 1u);
        break;
    case NR_ST_DECL_MEMCPY:
        (void)submit_decl_fn(api, "zf.nraw.mcpy", ZF_FW_MEMCPY_VA);
        break;
    case NR_ST_OPEN_MEMCPY:
        (void)fx_sdk_open(&g.client, api, "zf.nraw.mcpy", 1u);
        break;

    case NR_ST_UI_QUERY:
        (void)fx_sdk_ui_query(&g.client, api, 0u);
        break;
    case NR_ST_UI_PUT:
        (void)submit_ui_item(api, g.ui_step);
        break;

    /* ---- Install pipeline ---- */
    case NR_ST_INST_IDLE:
        (void)zf_idle_gate_submit(&g.idle, &g.client, api, g.mach_h);
        break;
    case NR_ST_INST_VH:
        (void)zf_vidhub_ensure_submit(&g.vh, &g.client, api, g.trans_h, g.mach_h);
        break;
    case NR_ST_INST_ROG:
        (void)zf_vidhub_ensure_raw_og_submit(&g.rog, &g.client, api, g.trans_h, g.mach_h);
        break;
    case NR_ST_INST_ALLOC_STAGE:
        (void)fx_sdk_memory_allocate(&g.client, api, g.mem_h, ZF_STAGE_BYTES, 1u);
        break;
    case NR_ST_INST_XL_R:
        (void)zf_submit_xl_read(&g.client, api, g.trans_h, ZF_NRAW_CAVE_VA + (uint64_t)g.sub_idx * 0x1000u);
        break;
    case NR_ST_INST_XL_W:
        (void)zf_submit_xl_write(&g.client, api, g.trans_h, g.cave_pa[g.sub_idx]);
        break;
    case NR_ST_INST_STAGE_COPY: {
        const uint32_t off = g.sub_idx * ZF_STAGE_BYTES;
        uint32_t chunk = ZF_NRAW_PAYLOAD_SIZE - off;
        if (chunk > ZF_STAGE_BYTES) chunk = ZF_STAGE_BYTES;
        (void)fx_sdk_memory_module(&g.client, api, g.mem_h, g.stage_buf_h, 0u,
                                   (void *)(uintptr_t)(zf_nraw_cave_bin + off), chunk, 0u);
        break;
    }
    case NR_ST_INST_MEMCPY_PAGE: {
        const uint32_t off = g.sub_idx * ZF_STAGE_BYTES;
        uint32_t chunk = ZF_NRAW_PAYLOAD_SIZE - off;
        if (chunk > ZF_STAGE_BYTES) chunk = ZF_STAGE_BYTES;
        (void)submit_call3(api, g.memcpy_h, g.cave_pa[g.sub_idx], g.stage_buf_va, chunk);
        break;
    }
    case NR_ST_INST_CLEAN_PAGE: {
        const uint32_t off = g.sub_idx * ZF_STAGE_BYTES;
        uint32_t chunk = ZF_NRAW_PAYLOAD_SIZE - off;
        if (chunk > ZF_STAGE_BYTES) chunk = ZF_STAGE_BYTES;
        (void)zf_submit_mach_clean(&g.client, api, g.mach_h, g.cave_pa[g.sub_idx], chunk);
        break;
    }
    case NR_ST_INST_ISYNC_CAVE:
        (void)zf_submit_mach_isync(&g.client, api, g.mach_h, ZF_NRAW_CAVE_VA, ZF_NRAW_PAYLOAD_SIZE);
        break;
    case NR_ST_INST_FREE_STAGE:
        (void)fx_sdk_memory_release(&g.client, api, g.mem_h, g.stage_buf_h, 1u);
        break;
    case NR_ST_INST_DECL_FN:
        if (g.fn_idx == 0u) (void)submit_decl_fn(api, "zf.nraw.init", ZF_NRAW_SYM_EL1_INIT);
        else if (g.fn_idx == 1u) (void)submit_decl_fn(api, "zf.nraw.rest", ZF_NRAW_SYM_EL1_RESTORE);
        else (void)submit_decl_fn(api, "zf.nraw.tier", ZF_NRAW_SYM_EL1_SET_TIER);
        break;
    case NR_ST_INST_OPEN_FN:
        if (g.fn_idx == 0u) (void)fx_sdk_open(&g.client, api, "zf.nraw.init", 1u);
        else if (g.fn_idx == 1u) (void)fx_sdk_open(&g.client, api, "zf.nraw.rest", 1u);
        else (void)fx_sdk_open(&g.client, api, "zf.nraw.tier", 1u);
        break;
    case NR_ST_INST_CHAIN_B:
        (void)zf_chain_b_install_submit(&g.chains[g.sub_idx], &g.client, api, g.trans_h, g.mach_h);
        break;
    case NR_ST_INST_EL1_INIT:
        (void)submit_call2(api, g.el1_init_h, g.cave_pa[0], g.hub_pa);
        break;
    case NR_ST_INST_TEXT:
        (void)zf_patch_u32_dram_submit(&g.p32, &g.client, api, g.trans_h, g.mach_h);
        break;
    case NR_ST_INST_APPLY_TIER:
        (void)submit_call2(api, g.el1_tier_h, g.hub_pa, g.tier & 3u);
        break;
    case NR_ST_INST_READ_TIER:
        (void)zf_submit_mach_read(&g.client, api, g.mach_h, ZF_VIDHUB_VA + ZF_VH_OFF_NRAW_TIER, 4u);
        break;
    case NR_ST_INST_CHK_FT:
        (void)submit_call2(api, g.pget_h, 0x06000E07u, 0u);
        break;
    case NR_ST_INST_CHK_SZ:
        (void)submit_call2(api, g.pget_h, 0x05000E53u, 0u);
        break;
    case NR_ST_INST_CHK_RT:
        (void)submit_call2(api, g.pget_h, 0x05000E55u, 0u);
        break;
    case NR_ST_INST_SAN_SZ:
        (void)submit_call2(api, g.pset_h, 0x05000E53u, 4u);
        break;
    case NR_ST_INST_SAN_RT:
        (void)submit_call2(api, g.pset_h, 0x05000E55u, 6u);
        break;
    case NR_ST_INST_ALIVE:
        (void)zf_vidhub_set_alive_submit(&g.alive, &g.client, api, g.mach_h);
        break;
    case NR_ST_INST_PTP:
        (void)zf_vidhub_rebuild_ptp_submit(&g.ptp, &g.client, api, g.trans_h, g.mach_h);
        break;

    /* ---- Live Tier Change ---- */
    case NR_ST_TIER_CALL:
        (void)submit_call2(api, g.el1_tier_h, g.hub_pa, g.tier & 3u);
        break;

    /* ---- Clean Off / Stock Restore ---- */
    case NR_ST_REST_IDLE:
        (void)zf_idle_gate_submit(&g.idle, &g.client, api, g.mach_h);
        break;
    case NR_ST_REST_CHK_FT:
        (void)submit_call2(api, g.pget_h, 0x06000E07u, 0u);
        break;
    case NR_ST_REST_SET_FT2:
        (void)submit_call2(api, g.pset_h, 0x06000E07u, 2u);
        break;
    case NR_ST_REST_REPLAN:
        (void)zf_submit_mach_write(&g.client, api, g.mach_h, ZF_FW_PLANCLS, UINT32_C(0xFFFFFFFF), 4u);
        break;
    case NR_ST_REST_ALIVE:
        (void)zf_vidhub_set_alive_submit(&g.alive, &g.client, api, g.mach_h);
        break;
    case NR_ST_REST_PTP:
        (void)zf_vidhub_rebuild_ptp_submit(&g.ptp, &g.client, api, g.trans_h, g.mach_h);
        break;
    case NR_ST_REST_TEXT:
        (void)zf_patch_u32_dram_submit(&g.p32, &g.client, api, g.trans_h, g.mach_h);
        break;
    case NR_ST_REST_EL1:
        (void)submit_call2(api, g.el1_rest_h, g.cave_pa[0], g.hub_pa);
        break;

    /* ---- Live Poll ---- */
    case NR_ST_POLL_TIER:
        (void)zf_submit_mach_read(&g.client, api, g.mach_h, ZF_VIDHUB_VA + ZF_VH_OFF_NRAW_TIER, 4u);
        break;
    case NR_ST_IDLE_POLL:
        (void)fx_sdk_events(&g.client, api);
        break;
    default:
        break;
    }
}

__attribute__((visibility("default")))
int fenestra_module_entry(const FxModuleServices *base) {
    if (!base || base->bytes != sizeof(FxServiceModule)) return 1;
    const FxServiceModule *api = (const FxServiceModule *)base;
    if (api->service_abi != FX_SERVICE_ABI) return 2;
    const uint32_t req = FX_SDK_MENU | FX_SDK_BINDING | FX_SDK_NATIVE;
    if ((api->capabilities & req) != req) return 0;

    if (g.stage == NR_ST_BOOT) {
        g.stage = NR_ST_OPEN_TRANS;
    }

    if (api->event == FX_EVENT_STOP && !g.stopping) {
        g.stopping = 1u;
        if (!g.client.pending) {
            begin_restore_flow();
            if (g.stage == NR_ST_DISABLED) return 0;
        }
    }

    if (g.client.pending) {
        FxServiceReply rp;
        const FxResult taken = fx_sdk_take(&g.client, api, &rp);
        if (taken == FX_BUSY) return 0;
        if (taken != FX_OK) {
            g.stage = NR_ST_DISABLED;
            return 0;
        }
        if (rp.result != FX_BUSY) {
            handle_reply(&rp);
        }
        if (g.stopping && g.stage == NR_ST_IDLE_POLL) {
            begin_restore_flow();
        }
    }

    if (!g.client.pending && g.stage != NR_ST_DISABLED) {
        submit_current(api);
    }
    return 0;
}
