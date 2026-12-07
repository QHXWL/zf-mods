/* zf-focus-spoof — Photo LV 60 Hz Idle Lock & AF Telemetry for Nikon Zf C 3.01 (zf-focus-spoof.wlm).
 *
 * On Nikon Zf C 3.01, full-width Photo Live View runs on the non-stacked IMX410 sensor at
 * 59.94 Hz (af_lv_gear = 4), while LiveViewDisplayControl (0x40EED15C) drops hands-off framing
 * to 29.97 Hz (code 6, af_lv_gear = 2) once the Stage-1 idle timer expires (0x0A03CC1E00: 0 -> 1).
 *
 * This cave-free module patches only the two verified, CMODX-atomic Stage-1 idle defaults:
 *   [0] 0x40EEF7D0 ([x19,#0x4c] in 3..6, CL/C30/CH+/CH): mov w8, #6 -> mov w8, #4
 *   [1] 0x40EEE570 ([x19,#0x4c] not in 3..6, S/Quiet/Timer): mov w8, #6 -> mov w8, #4
 *
 * Preserved strictly stock:
 *   - 0x40EEF84C (csel w8, w8, w11, eq, guarded by 0x0A03CC2BE8): active CL/CH burst pacing only.
 *   - Stage-2 Deep Eco (15 Hz), Standby Timer, Movie LV, Menu/Playback, Thermal protection.
 *
 * Remembered selection (ZF_SEL_ONE_FILE, zf_sel.h): /FENESTRA/zffs.sel
 *   - Saves `zf-focus-spoof lv=N`; parser accepts any `<id> ... lv=N`.
 *   - Applied only when no RAM session exists (cfg word 0 and both hook words stock).
 */
#include "fenestra_sdk.h"
#include "fenestra_translation.h"
#include "fenestra_machine.h"
#include "zf_focus_spoof_pins.h"
#define ZF_SEL_ONE_FILE
#include "zf_sel.h"

enum {
    UI_PAGE_ID   = 1u,
    UI_LV60_ID   = 2u,
    UI_LENS_ID   = 3u,
    UI_STATUS_ID = 4u
};

#define LV60_OPT_COUNT 2u
#define BSS_ADDR_COUNT 5u

#define ZF_DRAM_MIN    UINT64_C(0x0a00000000)
#define ZF_DRAM_MAX    UINT64_C(0x0a40000000)
#define ZF_PAR_PA_MASK UINT64_C(0x0000fffffffff000)

static const uint64_t BSS_ADDRS[BSS_ADDR_COUNT] = {
    ZF_FS_CFG_ADDR,      /* [0] RW u16 session config (byte1 = lv60_lock) */
    ZF_FS_LENSTYPE_ADDR, /* [1] RO u32 AfLensQue lens_type */
    ZF_FS_AFGEAR_ADDR,   /* [2] RO u32 CAfGearChange af_lv_gear */
    ZF_FS_LVPS_ADDR,     /* [3] RO u32 LiveViewDisplayControl lv_powersave_stage */
    ZF_FS_LENSPOSI_ADDR  /* [4] RO u32 MlLens LENSPOSI stream status */
};

enum {
    ST_SEL_LOAD = 0u,
    ST_OPEN_TRANS,
    ST_OPEN_MACH,
    ST_PROBE_BSS,
    ST_READ_CFG,
    ST_PROBE_HOOK_VAS,
    ST_PROBE_HOOK_WRITE,
    ST_READ_HOOK_INSNS,
    ST_RECON_WRITE_HOOK,
    ST_RECON_CLEAN_HOOK,
    ST_RECON_SYNC_HOOK,
    ST_RECON_WRITE_CFG,
    ST_READ_LENSTYPE,
    ST_READ_AFGEAR,
    ST_READ_LVPS,
    ST_READ_LENSPOSI,
    ST_UI_QUERY,
    ST_UI_PAGE,
    ST_UI_LV60,
    ST_UI_LENS,
    ST_UI_STATUS,
    ST_IDLE_POLL,
    ST_SYNC_LV60,
    ST_REFRESH_LENS,
    ST_REFRESH_STATUS,
    ST_SEL_SAVE,
    ST_DISABLED
};

static FxSdkClient client;
static uint32_t stage;
static uint32_t stopping;
static uint32_t stop_rescan_needed;
static uint32_t ui_caps;

static uint64_t trans_handle;
static uint64_t mach_handle;

static uint64_t hook_pas[ZF_FS_HOOK_COUNT];
static uint32_t cur_insns[ZF_FS_HOOK_COUNT];
static uint32_t sub_idx;
static uint32_t inflight_hook_val;
static uint32_t inflight_cfg_val;

static uint32_t lv60_lock;        /* 0 = Stock 30Hz Idle, 1 = Lock 60Hz Idle */
static uint32_t cfg_loaded_nz;    /* 1 if session cfg in .bss was non-zero */
static uint32_t bss_ok;           /* 1 if all 5 .bss addresses passed AT S1E1R/W */
static uint32_t ready;            /* 1 if both hook VAs/PAs & preimages passed preflight */
static uint32_t preflight_err;    /* 1 if any translation or preimage check failed */
static uint32_t recon_err;        /* 1 if any hook write/clean/icache failed */
static uint32_t hook_dirty_mask;  /* bit i set after WRITE OK, cleared after ICACHE SYNC OK */
static uint32_t initial_ui_done;

static uint32_t obs_lenstype;
static uint32_t obs_afgear;
static uint32_t obs_lvps;
static uint32_t obs_lensposi;

static ZfSel    sel;
static uint32_t sel_have;         /* 1 if loaded .SEL held a valid selection */
static uint32_t sel_lv60;
static uint32_t sel_applied;      /* 1 if boot selection came from .SEL (no RAM session) */
static uint32_t sel_save_pending;

static void sel_load_done(void) {
    uint32_t lv = 0u;
    if (sel.rd_n && zf_sel_kv(&sel, "lv", &lv) && lv <= 1u) {
        sel_have = 1u;
        sel_lv60 = lv;
        zf_sel_restored(&sel);
    }
}

static uint32_t sel_format(char *out, uint32_t cap) {
    uint32_t p = zf_sel_put_str(out, 0u, cap, "zf-focus-spoof");
    p = zf_sel_put_str(out, p, cap, " lv=");
    p = zf_sel_put_u32(out, p, cap, lv60_lock);
    return zf_sel_put_str(out, p, cap, "\n");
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
    do { d[n++] = (char)('0' + (val % 10u)); val /= 10u; } while (val && n < sizeof(d));
    while (n && pos + 1u < cap) dst[pos++] = d[--n];
    if (pos < cap) dst[pos] = '\0';
    return pos;
}

static int valid_dram_pa(uint64_t par, uint64_t va, uint64_t *out_pa) {
    if (par == UINT64_MAX || (par & 1u) != 0u) return 0;
    uint64_t pa = (par & ZF_PAR_PA_MASK) | (va & UINT64_C(0xfff));
    if (pa < ZF_DRAM_MIN || pa >= ZF_DRAM_MAX - 0x1000u) return 0;
    *out_pa = pa;
    return 1;
}

static uint32_t desired_insn(uint32_t idx, uint32_t lv60) {
    return lv60 ? zf_fs_hook_new[idx] : zf_fs_hook_orig[idx];
}

static uint32_t count_live_hooks(void) {
    uint32_t n = 0u;
    for (uint32_t i = 0u; i < ZF_FS_HOOK_COUNT; ++i) {
        if (cur_insns[i] == zf_fs_hook_new[i]) ++n;
    }
    return n;
}

static int hook_needs_sync(uint32_t idx, uint32_t lv60) {
    return cur_insns[idx] != desired_insn(idx, lv60) || (hook_dirty_mask & (1u << idx)) != 0u;
}

static int hooks_in_sync(uint32_t lv60) {
    if (recon_err || hook_dirty_mask != 0u) return 0;
    for (uint32_t i = 0u; i < ZF_FS_HOOK_COUNT; ++i) {
        if (cur_insns[i] != desired_insn(i, lv60)) return 0;
    }
    return 1;
}

static uint32_t post_reconcile_stage(void) {
    return (mach_handle && bss_ok) ? ST_READ_LENSTYPE : (initial_ui_done ? ST_SYNC_LV60 : ST_UI_QUERY);
}

static void advance_after_hooks(void) {
    if (bss_ok && (stopping ? cfg_loaded_nz : (lv60_lock != 0u || cfg_loaded_nz))) {
        stage = ST_RECON_WRITE_CFG;
        return;
    }
    if (stopping) {
        stage = ST_DISABLED;
        return;
    }
    stage = post_reconcile_stage();
}

static void start_reconcile_or_telemetry(void) {
    uint32_t want_lv60 = stopping ? 0u : lv60_lock;
    if (!stopping) recon_err = 0u;
    if (ready && mach_handle && !preflight_err) {
        for (uint32_t i = 0u; i < ZF_FS_HOOK_COUNT; ++i) {
            if (hook_needs_sync(i, want_lv60)) {
                sub_idx = i;
                stage = ST_RECON_WRITE_HOOK;
                return;
            }
        }
        advance_after_hooks();
        return;
    }
    if (stopping) {
        stage = ST_DISABLED;
        return;
    }
    stage = post_reconcile_stage();
}

static void format_lens_text(char *out, uint32_t cap) {
    uint32_t pos = 0u;
    out[0] = '\0';
    if (!bss_ok) {
        append_str(out, pos, cap, "Telemetry unavailable");
        return;
    }
    if (obs_lenstype == 8u) {
        pos = append_str(out, pos, cap, "Native Z");
    } else if (obs_lenstype == 14u) {
        pos = append_str(out, pos, cap, "Z PZ");
    } else if (obs_lenstype >= 3u && obs_lenstype <= 6u) {
        pos = append_str(out, pos, cap, "FTZ F-AF");
    } else if (obs_lenstype == 1u || (obs_lenstype >= 9u && obs_lenstype <= 11u)) {
        pos = append_str(out, pos, cap, "Manual");
    } else if (obs_lenstype == 2u || obs_lenstype == 0u) {
        pos = append_str(out, pos, cap, "No Lens");
    } else {
        pos = append_str(out, pos, cap, "Lens ");
        pos = append_u32(out, pos, cap, obs_lenstype);
    }

    if (obs_afgear == 2u) {
        pos = append_str(out, pos, cap, " G2");
    } else if (obs_afgear == 4u) {
        pos = append_str(out, pos, cap, " G4");
    } else if (obs_afgear == 5u) {
        pos = append_str(out, pos, cap, " G5");
    } else {
        pos = append_str(out, pos, cap, " G");
        pos = append_u32(out, pos, cap, obs_afgear);
    }

    if (obs_lvps == 0u) {
        pos = append_str(out, pos, cap, " Act ");
    } else if (obs_lvps == 1u) {
        pos = append_str(out, pos, cap, " Idle ");
    } else if (obs_lvps == 2u) {
        pos = append_str(out, pos, cap, " Eco ");
    } else {
        pos = append_str(out, pos, cap, " PS");
        pos = append_u32(out, pos, cap, obs_lvps);
        pos = append_str(out, pos, cap, " ");
    }

    append_str(out, pos, cap, (obs_lensposi == 0x51u) ? "LP:On" : "LP:Off");
}

static void format_status_text(char *out, uint32_t cap) {
    uint32_t pos = 0u;
    out[0] = '\0';
    if (preflight_err || !ready) {
        append_str(out, pos, cap, "Preflight guard (stock)");
        return;
    }
    uint32_t live = count_live_hooks();
    if (!hooks_in_sync(lv60_lock)) {
        pos = append_str(out, pos, cap, "Sync err (");
        pos = append_u32(out, pos, cap, live);
        pos = append_str(out, pos, cap, "/");
        pos = append_u32(out, pos, cap, ZF_FS_HOOK_COUNT);
        append_str(out, pos, cap, ")");
        return;
    }
    if (lv60_lock == 0u && live == 0u) {
        pos = append_str(out, pos, cap, "Off (0/2) 30Hz");
        append_str(out, pos, cap, zf_sel_save_suffix(&sel));
        return;
    }
    pos = append_str(out, pos, cap, "On (");
    pos = append_u32(out, pos, cap, live);
    pos = append_str(out, pos, cap, "/");
    pos = append_u32(out, pos, cap, ZF_FS_HOOK_COUNT);
    pos = append_str(out, pos, cap, ") 60Hz");
    append_str(out, pos, cap, zf_sel_save_suffix(&sel));
}

static FxResult submit_ui(const FxServiceModule *api, uint32_t st) {
    FxUiControl c = {
        .abi = FX_PLATFORM_ABI,
        .bytes = (uint32_t)sizeof(c),
        .flags = FX_UI_VISIBLE | FX_UI_ENABLED
    };
    if (st == ST_UI_PAGE) {
        c.id = UI_PAGE_ID;
        c.kind = FX_UI_PAGE;
        if (ui_caps & FX_UI_CAP_ROOT) c.flags |= FX_UI_ROOT;
        copy_str(c.label, (uint32_t)sizeof(c.label), "Focus Spoof");
        copy_str(c.text, (uint32_t)sizeof(c.text), "60Hz LV idle + AF info");
    } else if (st == ST_UI_LV60 || st == ST_SYNC_LV60) {
        c.id = UI_LV60_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_CHOICE;
        c.option_count = LV60_OPT_COUNT;
        c.value = lv60_lock ? 1u : 0u;
        if (preflight_err || !ready) c.flags &= ~(uint32_t)FX_UI_ENABLED;
        copy_str(c.label, (uint32_t)sizeof(c.label), "Photo LV standby");
        copy_str(c.text, (uint32_t)sizeof(c.text), "Locks 30Hz idle to 59.94Hz");
        copy_str(c.options[0], (uint32_t)sizeof(c.options[0]), "Off (30Hz Idle)");
        copy_str(c.options[1], (uint32_t)sizeof(c.options[1]), "On (60Hz Idle)");
    } else if (st == ST_UI_LENS || st == ST_REFRESH_LENS) {
        c.id = UI_LENS_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), "Mounted lens");
        format_lens_text(c.text, (uint32_t)sizeof(c.text));
    } else {
        c.id = UI_STATUS_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), "Status");
        format_status_text(c.text, (uint32_t)sizeof(c.text));
    }
    return fx_sdk_ui(&client, api, &c);
}

int fenestra_module_entry(const FxModuleServices *base) {
    if (!base || base->bytes != sizeof(FxServiceModule)) return 1;
    const FxServiceModule *api = (const FxServiceModule *)base;
    if (api->service_abi != FX_SERVICE_ABI) return 2;
    const uint32_t req = FX_SDK_MENU | FX_SDK_BINDING | FX_SDK_NATIVE;
    if ((api->capabilities & req) != req) return 0;

    if (api->event == FX_EVENT_STOP && !stopping) {
        stopping = 1u;
        sel_save_pending = 0u;
        if (client.pending) {
            stop_rescan_needed = 1u;
            if (stage == ST_SEL_LOAD || stage == ST_SEL_SAVE) {
                sel.aborting = 1u;
                sel.migrate = 0u;
                sel.leg_n = 0u;
            }
        } else {
            if ((stage == ST_SEL_LOAD || stage == ST_SEL_SAVE) && zf_sel_abort(&sel)) {
                /* Wait for 1-2 cleanup RPCs (close file / reclaim buffer) before disabling/restoring. */
            } else {
                start_reconcile_or_telemetry();
                if (stage == ST_DISABLED) return 0;
            }
        }
    }

    if (client.pending) {
        FxServiceReply reply;
        FxResult taken = fx_sdk_take(&client, api, &reply);
        if (taken == FX_BUSY) return 0;
        if (taken != FX_OK) { stage = ST_DISABLED; return 0; }
        if (reply.result != FX_BUSY) {
            switch (stage) {
            case ST_SEL_LOAD:
                if (!zf_sel_reply(&sel, &reply)) {
                    if (stopping) { stage = ST_DISABLED; return 0; }
                    sel_load_done();
                    stage = ST_OPEN_TRANS;
                }
                break;
            case ST_SEL_SAVE:
                if (!zf_sel_reply(&sel, &reply)) {
                    if (stopping) {
                        stop_rescan_needed = 0u;
                        start_reconcile_or_telemetry();
                        if (stage == ST_DISABLED) return 0;
                    } else {
                        stage = ST_REFRESH_STATUS;
                    }
                }
                break;
            case ST_OPEN_TRANS:
                if (stopping) { stage = ST_DISABLED; return 0; }
                if (reply.result == FX_OK && reply.value[0]) {
                    trans_handle = reply.value[0];
                    stage = ST_OPEN_MACH;
                } else {
                    preflight_err = 1u;
                    stage = ST_UI_QUERY;
                }
                break;
            case ST_OPEN_MACH:
                if (stopping) { stage = ST_DISABLED; return 0; }
                if (reply.result == FX_OK && reply.value[0]) {
                    mach_handle = reply.value[0];
                    sub_idx = 0u;
                    stage = ST_PROBE_BSS;
                } else {
                    preflight_err = 1u;
                    stage = ST_UI_QUERY;
                }
                break;
            case ST_PROBE_BSS: {
                if (stopping) { stage = ST_DISABLED; return 0; }
                uint64_t pa = 0u;
                uint64_t expected = BSS_ADDRS[sub_idx];
                if (reply.result != FX_OK || !valid_dram_pa(reply.value[0], expected, &pa) || pa != expected) {
                    bss_ok = 0u;
                    sub_idx = 0u;
                    stage = ST_PROBE_HOOK_VAS;
                } else {
                    ++sub_idx;
                    if (sub_idx >= BSS_ADDR_COUNT) {
                        bss_ok = 1u;
                        stage = ST_READ_CFG;
                    }
                }
                break;
            }
            case ST_READ_CFG:
                if (stopping) { stage = ST_DISABLED; return 0; }
                if (reply.result == FX_OK) {
                    uint16_t raw = (uint16_t)reply.value[0];
                    uint32_t lv = (uint32_t)((raw >> 8) & 0xffu);
                    if (lv == 1u && (raw & 0xffu) < 4u) {
                        lv60_lock = 1u;
                        cfg_loaded_nz = 1u;
                    }
                }
                sub_idx = 0u;
                stage = ST_PROBE_HOOK_VAS;
                break;
            case ST_PROBE_HOOK_VAS: {
                if (stopping) { stage = ST_DISABLED; return 0; }
                uint64_t pa = 0u;
                if (reply.result != FX_OK || !valid_dram_pa(reply.value[0], zf_fs_hook_vas[sub_idx], &pa)) {
                    preflight_err = 1u;
                    stage = bss_ok ? ST_READ_LENSTYPE : ST_UI_QUERY;
                } else {
                    hook_pas[sub_idx] = pa;
                    ++sub_idx;
                    if (sub_idx >= ZF_FS_HOOK_COUNT) {
                        sub_idx = 0u;
                        stage = ST_PROBE_HOOK_WRITE;
                    }
                }
                break;
            }
            case ST_PROBE_HOOK_WRITE: {
                if (stopping) { stage = ST_DISABLED; return 0; }
                uint64_t pa = 0u;
                if (reply.result != FX_OK || !valid_dram_pa(reply.value[0], hook_pas[sub_idx], &pa) || pa != hook_pas[sub_idx]) {
                    preflight_err = 1u;
                    stage = bss_ok ? ST_READ_LENSTYPE : ST_UI_QUERY;
                } else {
                    ++sub_idx;
                    if (sub_idx >= ZF_FS_HOOK_COUNT) {
                        sub_idx = 0u;
                        stage = ST_READ_HOOK_INSNS;
                    }
                }
                break;
            }
            case ST_READ_HOOK_INSNS: {
                uint32_t insn = (uint32_t)reply.value[0];
                if (reply.result != FX_OK ||
                    (insn != zf_fs_hook_orig[sub_idx] && insn != zf_fs_hook_new[sub_idx])) {
                    preflight_err = 1u;
                    if (stopping) { stage = ST_DISABLED; return 0; }
                    stage = bss_ok ? ST_READ_LENSTYPE : ST_UI_QUERY;
                } else {
                    cur_insns[sub_idx] = insn;
                    ++sub_idx;
                    if (sub_idx >= ZF_FS_HOOK_COUNT) {
                        ready = 1u;
                        if (!cfg_loaded_nz) {
                            if (count_live_hooks() != 0u) {
                                lv60_lock = 1u;
                            } else if (sel_have) {
                                lv60_lock = sel_lv60;
                                sel_applied = 1u;
                            }
                        }
                        stop_rescan_needed = 0u;
                        start_reconcile_or_telemetry();
                        if (stage == ST_DISABLED) return 0;
                    } else if (stopping) {
                        stage = ST_DISABLED;
                        return 0;
                    }
                }
                break;
            }

            case ST_RECON_WRITE_HOOK:
                if (reply.result == FX_OK) {
                    cur_insns[sub_idx] = inflight_hook_val;
                    hook_dirty_mask |= (1u << sub_idx);
                    stage = ST_RECON_CLEAN_HOOK;
                } else if (stopping) {
                    if (stop_rescan_needed) {
                        stop_rescan_needed = 0u;
                        start_reconcile_or_telemetry();
                        if (stage == ST_DISABLED) return 0;
                        break;
                    }
                    uint32_t next_i = sub_idx + 1u;
                    while (next_i < ZF_FS_HOOK_COUNT && !hook_needs_sync(next_i, 0u)) {
                        ++next_i;
                    }
                    if (next_i < ZF_FS_HOOK_COUNT) {
                        sub_idx = next_i;
                        stage = ST_RECON_WRITE_HOOK;
                    } else {
                        advance_after_hooks();
                        if (stage == ST_DISABLED) return 0;
                    }
                } else {
                    recon_err = 1u;
                    sel_save_pending = 0u;
                    stage = post_reconcile_stage();
                }
                break;
            case ST_RECON_CLEAN_HOOK:
                if (reply.result == FX_OK || stopping) {
                    stage = ST_RECON_SYNC_HOOK;
                } else {
                    recon_err = 1u;
                    sel_save_pending = 0u;
                    stage = post_reconcile_stage();
                }
                break;
            case ST_RECON_SYNC_HOOK: {
                if (reply.result == FX_OK) {
                    hook_dirty_mask &= ~(1u << sub_idx);
                }
                if (stop_rescan_needed) {
                    stop_rescan_needed = 0u;
                    start_reconcile_or_telemetry();
                    if (stage == ST_DISABLED) return 0;
                    break;
                }
                if (reply.result != FX_OK && !stopping) {
                    recon_err = 1u;
                    sel_save_pending = 0u;
                    stage = post_reconcile_stage();
                    break;
                }
                uint32_t wl = stopping ? 0u : lv60_lock;
                uint32_t next_i = sub_idx + 1u;
                while (next_i < ZF_FS_HOOK_COUNT && !hook_needs_sync(next_i, wl)) {
                    ++next_i;
                }
                if (next_i < ZF_FS_HOOK_COUNT) {
                    sub_idx = next_i;
                    stage = ST_RECON_WRITE_HOOK;
                } else {
                    advance_after_hooks();
                    if (stage == ST_DISABLED) return 0;
                }
                break;
            }
            case ST_RECON_WRITE_CFG:
                if (reply.result == FX_OK) {
                    cfg_loaded_nz = (inflight_cfg_val != 0u) ? 1u : 0u;
                }
                if (stop_rescan_needed) {
                    stop_rescan_needed = 0u;
                    start_reconcile_or_telemetry();
                    if (stage == ST_DISABLED) return 0;
                    break;
                }
                if (stopping) {
                    stage = ST_DISABLED;
                    return 0;
                }
                stage = post_reconcile_stage();
                break;

            case ST_READ_LENSTYPE:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                if (reply.result == FX_OK) obs_lenstype = (uint32_t)reply.value[0];
                stage = ST_READ_AFGEAR;
                break;
            case ST_READ_AFGEAR:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                if (reply.result == FX_OK) obs_afgear = (uint32_t)reply.value[0];
                stage = ST_READ_LVPS;
                break;
            case ST_READ_LVPS:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                if (reply.result == FX_OK) obs_lvps = (uint32_t)reply.value[0];
                stage = ST_READ_LENSPOSI;
                break;
            case ST_READ_LENSPOSI:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                if (reply.result == FX_OK) obs_lensposi = (uint32_t)reply.value[0];
                stage = initial_ui_done ? ST_SYNC_LV60 : ST_UI_QUERY;
                break;

            case ST_UI_QUERY:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                if (reply.result == FX_OK && reply.bytes == sizeof(FxUiInfo)) {
                    FxUiInfo info;
                    for (uint32_t i = 0u; i < sizeof(info); ++i) {
                        ((uint8_t *)&info)[i] = reply.data[i];
                    }
                    if (info.abi == 1u && info.bytes == sizeof(info)) {
                        ui_caps = info.capabilities;
                    }
                }
                stage = ST_UI_PAGE;
                break;
            case ST_UI_PAGE:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                stage = ST_UI_LV60;
                break;
            case ST_UI_LV60:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                stage = ST_UI_LENS;
                break;
            case ST_UI_LENS:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                stage = ST_UI_STATUS;
                break;
            case ST_UI_STATUS:
                initial_ui_done = 1u;
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                stage = ST_IDLE_POLL;
                break;

            case ST_SYNC_LV60:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                stage = ST_REFRESH_LENS;
                break;
            case ST_REFRESH_LENS:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                stage = ST_REFRESH_STATUS;
                break;
            case ST_REFRESH_STATUS:
                if (stopping) { stop_rescan_needed = 0u; start_reconcile_or_telemetry(); if (stage == ST_DISABLED) return 0; break; }
                stage = ST_IDLE_POLL;
                break;

            case ST_IDLE_POLL:
                if (stopping) {
                    stop_rescan_needed = 0u;
                    start_reconcile_or_telemetry();
                    if (stage == ST_DISABLED) return 0;
                    break;
                }
                if (reply.result == FX_OK && reply.bytes == sizeof(FxUiEvent)) {
                    FxUiEvent ev;
                    for (uint32_t i = 0u; i < sizeof(ev); ++i) {
                        ((uint8_t *)&ev)[i] = reply.data[i];
                    }
                    if (ev.event == FX_INPUT_CHANGE && ev.control == UI_LV60_ID && !preflight_err && ready) {
                        if (ev.value < LV60_OPT_COUNT && (ev.value != lv60_lock || !hooks_in_sync(lv60_lock))) {
                            lv60_lock = ev.value;
                            sel_save_pending = 1u;
                            start_reconcile_or_telemetry();
                        }
                    } else if (ev.event == FX_INPUT_ACTIVATE &&
                               (ev.control == UI_LENS_ID || ev.control == UI_STATUS_ID)) {
                        stage = (mach_handle && bss_ok) ? ST_READ_LENSTYPE : ST_REFRESH_LENS;
                    }
                }
                break;

            default:
                stage = ST_IDLE_POLL;
                break;
            }
            if (stage == ST_IDLE_POLL && sel_save_pending && !stopping) {
                char t[ZF_SEL_TEXT_CAP];
                uint32_t n = sel_format(t, (uint32_t)sizeof(t));
                sel_save_pending = 0u;
                zf_sel_begin_save(&sel, t, n);
                stage = ST_SEL_SAVE;
            } else if (stage == ST_IDLE_POLL && !stopping && zf_sel_maint_pending(&sel)) {
                zf_sel_begin_maint(&sel);
                stage = ST_SEL_SAVE;
            }
        }
    }

    if (stage == ST_DISABLED || client.pending) return 0;

    switch (stage) {
    case ST_SEL_LOAD:
        if (sel.op == ZF_SEL_OP_IDLE) zf_sel_begin_load(&sel, "zffs");
        (void)zf_sel_submit(&sel, &client, api);
        break;
    case ST_SEL_SAVE:
        (void)zf_sel_submit(&sel, &client, api);
        break;
    case ST_OPEN_TRANS:
        (void)fx_sdk_open(&client, api, "core.translation", 1u);
        break;
    case ST_OPEN_MACH:
        (void)fx_sdk_open(&client, api, "core.machine", 1u);
        break;
    case ST_PROBE_BSS: {
        uint64_t mode = (sub_idx == 0u) ? FX_TRANSLATE_EL1_WRITE : FX_TRANSLATE_EL1_READ;
        const uint64_t a[8] = { BSS_ADDRS[sub_idx], mode, 0u, 0u, 0u, 0u, 0u, 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, trans_handle, 0u, 0u, a, sizeof(a));
        break;
    }
    case ST_READ_CFG: {
        FxMachineRequest r = { .address = ZF_FS_CFG_ADDR, .value = 0u, .bytes = 2u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_READ, 0u, &r, sizeof(r));
        break;
    }
    case ST_PROBE_HOOK_VAS: {
        const uint64_t a[8] = { zf_fs_hook_vas[sub_idx], FX_TRANSLATE_EL1_READ, 0u, 0u, 0u, 0u, 0u, 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, trans_handle, 0u, 0u, a, sizeof(a));
        break;
    }
    case ST_PROBE_HOOK_WRITE: {
        const uint64_t a[8] = { hook_pas[sub_idx], FX_TRANSLATE_EL1_WRITE, 0u, 0u, 0u, 0u, 0u, 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, trans_handle, 0u, 0u, a, sizeof(a));
        break;
    }
    case ST_READ_HOOK_INSNS: {
        FxMachineRequest r = { .address = zf_fs_hook_vas[sub_idx], .value = 0u, .bytes = 4u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_READ, 0u, &r, sizeof(r));
        break;
    }

    case ST_RECON_WRITE_HOOK: {
        uint32_t wl = stopping ? 0u : lv60_lock;
        uint32_t want = desired_insn(sub_idx, wl);
        inflight_hook_val = want;
        FxMachineRequest r = { .address = hook_pas[sub_idx], .value = want, .bytes = 4u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_WRITE, 0u, &r, sizeof(r));
        break;
    }
    case ST_RECON_CLEAN_HOOK: {
        FxMachineRequest r = { .address = hook_pas[sub_idx], .value = 0u, .bytes = 4u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_CLEAN, 0u, &r, sizeof(r));
        break;
    }
    case ST_RECON_SYNC_HOOK: {
        FxMachineRequest r = { .address = zf_fs_hook_vas[sub_idx], .value = 0u, .bytes = 4u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_INSTRUCTIONS, 0u, &r, sizeof(r));
        break;
    }
    case ST_RECON_WRITE_CFG: {
        uint64_t cfg = stopping ? 0u : (uint64_t)((lv60_lock & 1u) << 8);
        inflight_cfg_val = (uint32_t)cfg;
        FxMachineRequest r = { .address = ZF_FS_CFG_ADDR, .value = cfg, .bytes = 2u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_WRITE, 0u, &r, sizeof(r));
        break;
    }

    case ST_READ_LENSTYPE: {
        FxMachineRequest r = { .address = ZF_FS_LENSTYPE_ADDR, .value = 0u, .bytes = 4u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_READ, 0u, &r, sizeof(r));
        break;
    }
    case ST_READ_AFGEAR: {
        FxMachineRequest r = { .address = ZF_FS_AFGEAR_ADDR, .value = 0u, .bytes = 4u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_READ, 0u, &r, sizeof(r));
        break;
    }
    case ST_READ_LVPS: {
        FxMachineRequest r = { .address = ZF_FS_LVPS_ADDR, .value = 0u, .bytes = 4u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_READ, 0u, &r, sizeof(r));
        break;
    }
    case ST_READ_LENSPOSI: {
        FxMachineRequest r = { .address = ZF_FS_LENSPOSI_ADDR, .value = 0u, .bytes = 4u, .reserved = 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, FX_MACHINE_READ, 0u, &r, sizeof(r));
        break;
    }

    case ST_UI_QUERY:
        (void)fx_sdk_ui_query(&client, api, 0u);
        break;
    case ST_UI_PAGE:
    case ST_UI_LV60:
    case ST_UI_LENS:
    case ST_UI_STATUS:
    case ST_SYNC_LV60:
    case ST_REFRESH_LENS:
    case ST_REFRESH_STATUS:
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
