/* Standalone host unit tests for zf-focus-spoof.wlm (no camera or emulator required).
 *
 * Build & run:
 *   cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined \
 *      -I src -I /path/to/Fenestra/include \
 *      -o test_focus_spoof tests/test_focus_spoof.c && ./test_focus_spoof
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "module.c"

static int fails;

static void check(const char *name, int cond) {
    if (!cond) {
        ++fails;
        printf("FAIL %s\n", name);
    } else {
        printf("ok   %s\n", name);
    }
}

/* Camera UI font safety: printable ASCII excluding the 17 CJK-missing glyphs, <= 27 chars. */
static int is_zf_font_safe(const char *s, size_t max_len) {
    static const char banned[] = "$&'<=?@\\^_`jq{|}~";
    size_t len = strlen(s);
    if (len > max_len) return 0;
    for (size_t i = 0; i < len; ++i) {
        unsigned char c = (unsigned char)s[i];
        if (c < 0x20u || c > 0x7eu) return 0;
        if (strchr(banned, (int)c) != NULL) return 0;
    }
    return 1;
}

static void check_ui_str(const char *name, const char *s) {
    int ok = is_zf_font_safe(s, 27u);
    if (!ok) {
        ++fails;
        printf("FAIL ui_font %-24s len=%zu \"%s\"\n", name, strlen(s), s);
    } else {
        printf("ok   ui_font %-24s len=%zu \"%s\"\n", name, strlen(s), s);
    }
}

/* ---- Lightweight Fenestra mock runtime ---- */
#define MOCK_PA_DELTA   UINT64_C(0x09d5a00000)
#define MOCK_TRANS_H    UINT64_C(0x101)
#define MOCK_MACH_H     UINT64_C(0x102)
#define MOCK_CARD_H     UINT64_C(0x103)
#define MOCK_MEM_H      UINT64_C(0x104)
#define MOCK_RM_H       UINT64_C(0x105)
#define MOCK_MEM_ADDR   UINT64_C(0x0a20001000)
#define MAX_FILES       32
#define MAX_PROBES      64

typedef struct {
    int used;
    char name[64];
    uint8_t data[64];
    uint32_t len;
} MockFile;

typedef struct {
    int open;
    int file_idx;
    uint32_t pos;
    int writable;
} MockHandle;

typedef struct {
    uint64_t va;
    uint64_t mode;
} MockProbe;

typedef struct {
    FxServiceExchange ex;
    uint32_t last_seq;

    uint32_t hook_mem[ZF_FS_HOOK_COUNT];
    uint32_t hook_clean[ZF_FS_HOOK_COUNT];
    uint32_t hook_icache[ZF_FS_HOOK_COUNT];
    uint32_t hook_writes;
    uint16_t cfg_word;
    uint32_t lenstype;
    uint32_t afgear;
    uint32_t lvps;
    uint32_t lensposi;

    MockProbe probes[MAX_PROBES];
    int probe_n;
    int unprobed_access;
    int bad_cache_order;

    MockFile files[MAX_FILES];
    MockHandle handles[16];
    int card_writes;
    int fail_rm_probe;
    int fail_create_main;
    int fail_next_clean;
    int fail_next_hook_write;

    uint8_t mem_buf[64];
    int mem_live;
    int mem_allocs;
    int mem_reclaims;

    FxUiControl last_ui[8];
    int poll_count;
    int have_ev;
    FxUiEvent next_ev;
    int ui_font_violations;
} MockEnv;

static MockEnv G;

static void reset_all(void) {
    memset(&G, 0, sizeof(G));
    for (uint32_t i = 0u; i < ZF_FS_HOOK_COUNT; ++i) {
        G.hook_mem[i] = zf_fs_hook_orig[i];
        G.hook_clean[i] = 1u;
        G.hook_icache[i] = 1u;
    }
    G.lenstype = 8u;
    G.afgear = 4u;
    G.lvps = 1u;
    G.lensposi = 0x51u;

    memset(&client, 0, sizeof(client));
    stage = ST_SEL_LOAD;
    stopping = 0u;
    stop_rescan_needed = 0u;
    ui_caps = 0u;
    trans_handle = 0u;
    mach_handle = 0u;
    memset(hook_pas, 0, sizeof(hook_pas));
    memset(cur_insns, 0, sizeof(cur_insns));
    sub_idx = 0u;
    inflight_hook_val = 0u;
    inflight_cfg_val = 0u;
    lv60_lock = 0u;
    cfg_loaded_nz = 0u;
    bss_ok = 0u;
    ready = 0u;
    preflight_err = 0u;
    recon_err = 0u;
    hook_dirty_mask = 0u;
    initial_ui_done = 0u;
    obs_lenstype = 0u;
    obs_afgear = 0u;
    obs_lvps = 0u;
    obs_lensposi = 0u;
    memset(&sel, 0, sizeof(sel));
    sel_have = 0u;
    sel_lv60 = 0u;
    sel_applied = 0u;
    sel_save_pending = 0u;
}

static int find_file(const char *name) {
    for (int i = 0; i < MAX_FILES; ++i) {
        if (G.files[i].used && strcmp(G.files[i].name, name) == 0) return i;
    }
    return -1;
}

static void add_file(const char *name, const char *text) {
    int idx = find_file(name);
    if (idx < 0) {
        for (int i = 0; i < MAX_FILES; ++i) {
            if (!G.files[i].used) { idx = i; break; }
        }
    }
    if (idx < 0) abort();
    G.files[idx].used = 1;
    snprintf(G.files[idx].name, sizeof(G.files[idx].name), "%s", name);
    size_t n = strlen(text);
    if (n > sizeof(G.files[idx].data)) n = sizeof(G.files[idx].data);
    memcpy(G.files[idx].data, text, n);
    G.files[idx].len = (uint32_t)n;
}

static int remove_file_by_dos_path(const char *path) {
    const char *base = strrchr(path, '\\');
    base = base ? (base + 1) : path;
    int idx = find_file(base);
    if (idx < 0) return -1;
    G.files[idx].used = 0;
    return 0;
}

static void record_probe(uint64_t va, uint64_t mode) {
    if (G.probe_n < MAX_PROBES) {
        G.probes[G.probe_n].va = va;
        G.probes[G.probe_n].mode = mode;
        ++G.probe_n;
    }
}

static int was_probed(uint64_t va, uint64_t mode) {
    for (int i = 0; i < G.probe_n; ++i) {
        if (G.probes[i].va == va && G.probes[i].mode == mode) return 1;
    }
    return 0;
}

static void dispatch_exchange(void) {
    const FxServiceRequest *req = &G.ex.request;
    FxServiceReply *rep = &G.ex.reply;
    if (req->sequence == 0u || req->sequence == G.last_seq) return;
    G.last_seq = req->sequence;

    memset(rep, 0, sizeof(*rep));
    rep->sequence = req->sequence;
    rep->result = FX_OK;

    if (req->operation == FX_S_UI) {
        uint64_t op = req->arg[0];
        if (op == FX_UI_QUERY) {
            FxUiInfo info;
            memset(&info, 0, sizeof(info));
            info.abi = 1u;
            info.bytes = (uint32_t)sizeof(info);
            info.capabilities = FX_UI_CAP_ROOT;
            memcpy(rep->data, &info, sizeof(info));
            rep->bytes = (uint32_t)sizeof(info);
        } else if (op == FX_UI_PUT) {
            FxUiControl c;
            memcpy(&c, req->data, sizeof(c));
            if (c.id < 8u) G.last_ui[c.id] = c;
            if (!is_zf_font_safe(c.label, 27u) || !is_zf_font_safe(c.text, 27u)) {
                ++G.ui_font_violations;
            }
            for (uint32_t i = 0u; i < c.option_count && i < 4u; ++i) {
                if (!is_zf_font_safe(c.options[i], 27u)) ++G.ui_font_violations;
            }
        } else if (op == FX_UI_POLL) {
            ++G.poll_count;
            if (G.have_ev) {
                memcpy(rep->data, &G.next_ev, sizeof(G.next_ev));
                rep->bytes = (uint32_t)sizeof(G.next_ev);
                G.have_ev = 0;
            }
        }
    } else if (req->operation == FX_S_PLATFORM) {
        uint64_t op = req->arg[0];
        uint64_t handle = req->arg[1];
        uint64_t subop = req->arg[2];
        if (op == FX_BIND_OPEN) {
            const char *name = (const char *)req->data;
            if (strcmp(name, "core.translation") == 0) rep->value[0] = MOCK_TRANS_H;
            else if (strcmp(name, "core.machine") == 0) rep->value[0] = MOCK_MACH_H;
            else if (strcmp(name, "card.files") == 0) rep->value[0] = MOCK_CARD_H;
            else if (strcmp(name, "core.memory") == 0) rep->value[0] = MOCK_MEM_H;
            else if (strncmp(name, "zf.sel.rm.", 10) == 0) rep->value[0] = MOCK_RM_H;
            else rep->result = FX_STATE;
        } else if (op == FX_BIND_DECLARE) {
            rep->result = FX_OK;
        } else if (op == FX_BIND_CALL) {
            if (handle == MOCK_TRANS_H) {
                uint64_t a[8];
                memcpy(a, req->data, sizeof(a));
                uint64_t va = a[0];
                uint64_t mode = a[1];
                record_probe(va, mode);
                if (G.fail_rm_probe && (va == ZF_SEL_RM_ADDR || va == ZF_SEL_RM_BL)) {
                    rep->value[0] = 1u; /* PAR_EL1 fault */
                } else if (va >= UINT64_C(0x40000000) && va < UINT64_C(0x42000000)) {
                    uint64_t pa = va + MOCK_PA_DELTA;
                    rep->value[0] = pa & ZF_PAR_PA_MASK;
                } else if (va >= ZF_DRAM_MIN && va < ZF_DRAM_MAX) {
                    rep->value[0] = va & ZF_PAR_PA_MASK;
                } else {
                    rep->value[0] = 1u;
                }
            } else if (handle == MOCK_MACH_H) {
                FxMachineRequest m;
                memcpy(&m, req->data, sizeof(m));
                if (subop == FX_MACHINE_READ) {
                    if (!was_probed(m.address, FX_TRANSLATE_EL1_READ) &&
                        !was_probed(m.address, FX_TRANSLATE_EL1_WRITE)) {
                        ++G.unprobed_access;
                    }
                    if (m.address == ZF_SEL_RM_ADDR) rep->value[0] = UINT32_C(0xf81e0ff4);
                    else if (m.address == ZF_SEL_RM_BL) rep->value[0] = UINT32_C(0x941799b8);
                    else if (m.address == ZF_FS_CFG_ADDR) rep->value[0] = G.cfg_word;
                    else if (m.address == ZF_FS_LENSTYPE_ADDR) rep->value[0] = G.lenstype;
                    else if (m.address == ZF_FS_AFGEAR_ADDR) rep->value[0] = G.afgear;
                    else if (m.address == ZF_FS_LVPS_ADDR) rep->value[0] = G.lvps;
                    else if (m.address == ZF_FS_LENSPOSI_ADDR) rep->value[0] = G.lensposi;
                    else {
                        int found = 0;
                        for (uint32_t i = 0u; i < ZF_FS_HOOK_COUNT; ++i) {
                            if (m.address == zf_fs_hook_vas[i]) {
                                rep->value[0] = G.hook_mem[i];
                                found = 1;
                            }
                        }
                        if (!found) rep->result = FX_IO;
                    }
                } else if (subop == FX_MACHINE_WRITE) {
                    if (!was_probed(m.address, FX_TRANSLATE_EL1_WRITE)) ++G.unprobed_access;
                    if (m.address == ZF_FS_CFG_ADDR) {
                        G.cfg_word = (uint16_t)m.value;
                    } else {
                        int found = 0;
                        for (uint32_t i = 0u; i < ZF_FS_HOOK_COUNT; ++i) {
                            if (m.address == zf_fs_hook_vas[i] + MOCK_PA_DELTA) {
                                found = 1;
                                if (G.fail_next_hook_write) {
                                    G.fail_next_hook_write = 0;
                                    rep->result = FX_IO;
                                } else {
                                    G.hook_mem[i] = (uint32_t)m.value;
                                    G.hook_clean[i] = 0u;
                                    G.hook_icache[i] = 0u;
                                    ++G.hook_writes;
                                }
                            }
                        }
                        if (!found) rep->result = FX_IO;
                    }
                } else if (subop == FX_MACHINE_CLEAN) {
                    int found = 0;
                    for (uint32_t i = 0u; i < ZF_FS_HOOK_COUNT; ++i) {
                        if (m.address == zf_fs_hook_vas[i] + MOCK_PA_DELTA) {
                            found = 1;
                            if (G.fail_next_clean) {
                                G.fail_next_clean = 0;
                                rep->result = FX_IO;
                            } else {
                                G.hook_clean[i] = 1u;
                            }
                        }
                    }
                    if (!found) rep->result = FX_IO;
                } else if (subop == FX_MACHINE_INSTRUCTIONS) {
                    int found = 0;
                    for (uint32_t i = 0u; i < ZF_FS_HOOK_COUNT; ++i) {
                        if (m.address == zf_fs_hook_vas[i]) {
                            found = 1;
                            if (!G.hook_clean[i]) ++G.bad_cache_order;
                            G.hook_icache[i] = 1u;
                        }
                    }
                    if (!found) rep->result = FX_IO;
                }
            } else if (handle == MOCK_MEM_H) {
                FxMemoryRequest mr;
                memcpy(&mr, req->data, sizeof(mr));
                if (subop == FX_MEMORY_ALLOCATE) {
                    ++G.mem_allocs;
                    ++G.mem_live;
                    rep->value[0] = 1u;
                    rep->value[1] = MOCK_MEM_ADDR;
                } else if (subop == FX_MEMORY_WRITE) {
                    if (mr.bytes <= sizeof(G.mem_buf)) {
                        memcpy(G.mem_buf, req->data + sizeof(mr), mr.bytes);
                    }
                } else if (subop == FX_MEMORY_RECLAIM) {
                    ++G.mem_reclaims;
                    if (G.mem_live > 0) --G.mem_live;
                }
            } else if (handle == MOCK_RM_H) {
                int rc = remove_file_by_dos_path((const char *)G.mem_buf);
                rep->value[0] = (rc == 0) ? 0u : 1u;
            } else if (handle == MOCK_CARD_H) {
                FxFileRequest fr;
                memcpy(&fr, req->data, sizeof(fr));
                if (subop == FX_FILE_OPEN) {
                    if (fr.mode == FX_FILE_CREATE_EXCLUSIVE) {
                        if (G.fail_create_main && strcmp(fr.name, "zffs.sel") == 0) {
                            rep->result = FX_IO;
                        } else if (find_file(fr.name) >= 0) {
                            rep->result = FX_IO;
                        } else {
                            add_file(fr.name, "");
                            int fi = find_file(fr.name);
                            int hi = -1;
                            for (int i = 1; i < 16; ++i) if (!G.handles[i].open) { hi = i; break; }
                            if (hi < 0) { rep->result = FX_IO; }
                            else {
                                G.handles[hi].open = 1;
                                G.handles[hi].file_idx = fi;
                                G.handles[hi].pos = 0u;
                                G.handles[hi].writable = 1;
                                rep->value[0] = (uint64_t)hi;
                                ++G.card_writes;
                            }
                        }
                    } else {
                        int fi = find_file(fr.name);
                        if (fi < 0) {
                            rep->result = FX_IO;
                        } else {
                            int hi = -1;
                            for (int i = 1; i < 16; ++i) if (!G.handles[i].open) { hi = i; break; }
                            if (hi < 0) { rep->result = FX_IO; }
                            else {
                                G.handles[hi].open = 1;
                                G.handles[hi].file_idx = fi;
                                G.handles[hi].pos = 0u;
                                G.handles[hi].writable = 0;
                                rep->value[0] = (uint64_t)hi;
                            }
                        }
                    }
                } else if (subop == FX_FILE_READ) {
                    uint64_t hi = fr.handle;
                    if (hi == 0u || hi >= 16u || !G.handles[hi].open) {
                        rep->result = FX_IO;
                    } else {
                        MockFile *f = &G.files[G.handles[hi].file_idx];
                        uint32_t rem = (G.handles[hi].pos < f->len) ? (f->len - G.handles[hi].pos) : 0u;
                        uint32_t n = (fr.bytes < rem) ? fr.bytes : rem;
                        if (n) memcpy(rep->data, f->data + G.handles[hi].pos, n);
                        G.handles[hi].pos += n;
                        rep->bytes = n;
                    }
                } else if (subop == FX_FILE_WRITE) {
                    uint64_t hi = fr.handle;
                    if (hi == 0u || hi >= 16u || !G.handles[hi].open || !G.handles[hi].writable) {
                        rep->result = FX_IO;
                    } else {
                        MockFile *f = &G.files[G.handles[hi].file_idx];
                        uint32_t n = fr.bytes;
                        if (G.handles[hi].pos + n > sizeof(f->data)) n = (uint32_t)sizeof(f->data) - G.handles[hi].pos;
                        memcpy(f->data + G.handles[hi].pos, req->data + sizeof(fr), n);
                        G.handles[hi].pos += n;
                        if (G.handles[hi].pos > f->len) f->len = G.handles[hi].pos;
                        rep->value[0] = n;
                    }
                } else if (subop == FX_FILE_CLOSE) {
                    uint64_t hi = fr.handle;
                    if (hi > 0u && hi < 16u) G.handles[hi].open = 0;
                }
            }
        }
    }
}

static int step_once(uint32_t ev) {
    FxServiceModule api;
    memset(&api, 0, sizeof(api));
    api.base.abi = FX_PLATFORM_ABI;
    api.base.bytes = (uint32_t)sizeof(api);
    api.service_abi = FX_SERVICE_ABI;
    api.capabilities = FX_SDK_MENU | FX_SDK_BINDING | FX_SDK_NATIVE;
    api.exchange = &G.ex;
    api.event = ev;

    int rc = fenestra_module_entry(&api.base);
    dispatch_exchange();
    return rc;
}

static void run_until_poll(int max_steps) {
    int empty_polls = 0;
    for (int i = 0; i < max_steps; ++i) {
        int had_ev = G.have_ev;
        int prev_polls = G.poll_count;
        step_once(FX_EVENT_TICK);
        if (G.poll_count > prev_polls) {
            if (!had_ev && !G.have_ev && stage == ST_IDLE_POLL) {
                ++empty_polls;
                if (empty_polls >= 2) return;
            }
        }
    }
}

static void send_choice(uint32_t val) {
    memset(&G.next_ev, 0, sizeof(G.next_ev));
    G.next_ev.event = FX_INPUT_CHANGE;
    G.next_ev.control = UI_LV60_ID;
    G.next_ev.value = val;
    G.have_ev = 1;
    run_until_poll(120);
}

static void send_activate(uint32_t ctrl) {
    memset(&G.next_ev, 0, sizeof(G.next_ev));
    G.next_ev.event = FX_INPUT_ACTIVATE;
    G.next_ev.control = ctrl;
    G.have_ev = 1;
    run_until_poll(80);
}

static void run_stop(int max_steps) {
    for (int i = 0; i < max_steps; ++i) {
        step_once(FX_EVENT_STOP);
        if (stage == ST_DISABLED && !client.pending) return;
    }
}

int main(void) {
    /* 1. Fresh boot -> toggle On -> no-op toggle -> toggle Off -> STOP */
    reset_all();
    run_until_poll(120);
    check("boot_ready", ready == 1u && preflight_err == 0u && lv60_lock == 0u);
    check("boot_no_unprobed_access", G.unprobed_access == 0);
    check("boot_no_hook_writes", G.hook_writes == 0u);
    check("boot_status_off", strcmp(G.last_ui[UI_STATUS_ID].text, "Off (0/2) 30Hz") == 0);
    check("boot_lens_native_z", strcmp(G.last_ui[UI_LENS_ID].text, "Native Z G4 Idle LP:On") == 0);

    send_choice(1u);
    check("toggle_on_hooks", G.hook_mem[0] == zf_fs_hook_new[0] && G.hook_mem[1] == zf_fs_hook_new[1]);
    check("toggle_on_caches", G.hook_clean[0] && G.hook_clean[1] && G.hook_icache[0] && G.hook_icache[1] && G.bad_cache_order == 0);
    check("toggle_on_cfg", G.cfg_word == 0x0100u);
    check("toggle_on_status", strcmp(G.last_ui[UI_STATUS_ID].text, "On (2/2) 60Hz (saved)") == 0);
    check("toggle_on_sel_file", find_file("zffs.sel") >= 0 &&
          strncmp((const char *)G.files[find_file("zffs.sel")].data, "zf-focus-spoof lv=1\n", 20) == 0);
    check("toggle_on_zero_leak", G.mem_allocs == G.mem_reclaims && G.mem_live == 0);

    int writes_before = G.card_writes;
    send_choice(1u);
    check("noop_toggle_no_sd_write", G.card_writes == writes_before);

    /* 2. Telemetry decoding including lens_type == 2 -> No Lens */
    G.lenstype = 2u; G.afgear = 2u; G.lvps = 0u; G.lensposi = 1u;
    send_activate(UI_LENS_ID);
    check("lens_type_2_no_lens", strcmp(G.last_ui[UI_LENS_ID].text, "No Lens G2 Act LP:Off") == 0);

    G.lenstype = 4u; G.afgear = 4u; G.lvps = 2u; G.lensposi = 0x51u;
    send_activate(UI_LENS_ID);
    check("lens_type_4_ftz", strcmp(G.last_ui[UI_LENS_ID].text, "FTZ F-AF G4 Eco LP:On") == 0);

    G.lenstype = 14u; G.afgear = 5u; G.lvps = 1u; G.lensposi = 0x51u;
    send_activate(UI_LENS_ID);
    check("lens_type_14_zpz", strcmp(G.last_ui[UI_LENS_ID].text, "Z PZ G5 Idle LP:On") == 0);

    G.lenstype = 9u; G.afgear = 2u; G.lvps = 1u; G.lensposi = 0u;
    send_activate(UI_LENS_ID);
    check("lens_type_9_manual", strcmp(G.last_ui[UI_LENS_ID].text, "Manual G2 Idle LP:Off") == 0);

    /* 3. Clean FX_EVENT_STOP restores both hooks and clears cfg */
    run_stop(60);
    check("stop_restores_hooks", G.hook_mem[0] == zf_fs_hook_orig[0] && G.hook_mem[1] == zf_fs_hook_orig[1]);
    check("stop_clears_cfg", G.cfg_word == 0u && stage == ST_DISABLED);

    /* 4. Mid-reconcile CLEAN failure suppresses .SEL save and reports Sync err */
    reset_all();
    run_until_poll(120);
    G.fail_next_clean = 1;
    writes_before = G.card_writes;
    send_choice(1u);
    check("clean_err_no_sel_save", G.card_writes == writes_before && recon_err == 1u);
    check("clean_err_status", strncmp(G.last_ui[UI_STATUS_ID].text, "Sync err (", 10) == 0);
    send_choice(1u);
    check("clean_err_retry_recovers", recon_err == 0u && hooks_in_sync(1u) && G.card_writes == writes_before + 1);

    /* 5. STOP during hook write error honors stop_rescan_needed and restores hook[0] */
    reset_all();
    run_until_poll(120);
    memset(&G.next_ev, 0, sizeof(G.next_ev));
    G.next_ev.event = FX_INPUT_CHANGE;
    G.next_ev.control = UI_LV60_ID;
    G.next_ev.value = 1u;
    G.have_ev = 1;
    /* Advance until hook[0] ICACHE sync is in flight, then fail hook[1] WRITE */
    for (int i = 0; i < 60 && !(stage == ST_RECON_SYNC_HOOK && sub_idx == 0u); ++i) {
        step_once(FX_EVENT_TICK);
    }
    G.fail_next_hook_write = 1;
    step_once(FX_EVENT_TICK); /* finishes hook[0] sync and submits hook[1] WRITE (gets FX_IO) */
    run_stop(60);             /* delivers FX_EVENT_STOP while hook[1] write reply is pending */
    check("stop_rescan_restores_hook0", G.hook_mem[0] == zf_fs_hook_orig[0] && G.hook_mem[1] == zf_fs_hook_orig[1]);

    /* 6. Legacy migration failure clears migrate (no livelock) */
    reset_all();
    add_file("zffs0000.sel", "zf-focus-spoof m=2 lv=1\n");
    G.fail_create_main = 1;
    run_until_poll(160);
    check("migration_loaded_legacy", lv60_lock == 1u && G.hook_mem[0] == zf_fs_hook_new[0]);
    /* Poll again to verify migration attempt fails cleanly and returns to ST_IDLE_POLL without livelock */
    int p_before = G.poll_count;
    run_until_poll(160);
    check("migration_err_no_livelock", G.poll_count > p_before && sel.migrate == 0u && stage == ST_IDLE_POLL);
    check("migration_err_zero_leak", G.mem_allocs == G.mem_reclaims && G.mem_live == 0);

    /* 7. Translation probe failure disables rm_h and falls back to append-only numbered .sel */
    reset_all();
    G.fail_rm_probe = 1;
    run_until_poll(120);
    check("rm_probe_fail_disables_rm", sel.rm_h == 0u && G.unprobed_access == 0);
    send_choice(1u);
    send_choice(0u);
    check("rm_fallback_numbered_file", find_file("zffs0000.sel") >= 0);

    /* 8. Empty zffs.sel does not set main_ok and preserves legacy backup if rewrite fails */
    reset_all();
    add_file("zffs.sel", "");
    add_file("zffs0000.sel", "zf-focus-spoof lv=1\n");
    G.fail_create_main = 1;
    run_until_poll(160);
    check("empty_main_preserves_legacy", lv60_lock == 1u && find_file("zffs0000.sel") >= 0);

    /* 9. Preflight guard refuses writes on mismatched instruction */
    reset_all();
    G.hook_mem[0] = UINT32_C(0xdeadbeef);
    run_until_poll(120);
    check("preflight_guard_blocks", preflight_err == 1u && ready == 0u && G.hook_writes == 0u);
    check("preflight_guard_status", strcmp(G.last_ui[UI_STATUS_ID].text, "Preflight guard (stock)") == 0);

    /* 10. UI string font safety sweep */
    check("zero_runtime_ui_font_violations", G.ui_font_violations == 0);
    check_ui_str("page_label", "Focus Spoof");
    check_ui_str("page_text", "60Hz LV idle + AF info");
    check_ui_str("lv_label", "Photo LV standby");
    check_ui_str("lv_text", "Locks 30Hz idle to 59.94Hz");
    check_ui_str("opt_off", "Off (30Hz Idle)");
    check_ui_str("opt_on", "On (60Hz Idle)");
    check_ui_str("status_off_err", "Off (0/2) 30Hz (save err)");
    check_ui_str("status_on_err", "On (2/2) 60Hz (save err)");
    check_ui_str("status_guard", "Preflight guard (stock)");
    check_ui_str("lens_max", "FTZ F-AF G5 Idle LP:Off");

    printf("\nSUMMARY: %d failure(s)\n", fails);
    return fails ? 1 : 0;
}
