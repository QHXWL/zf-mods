/* zf-overheat.wlm -- Nikon Zf (C 3.01) uniform 80 C upper thermal limit module.
 *
 * Pure DRAM threshold table design (ZERO .text code hooks):
 *   - Read-only .text fingerprints (0x40C90924, 0x40C90A14, 0x40C90F20) verify C 3.01
 *     image identity; firmware .text is NEVER modified.
 *   - Once TEMPSRV finishes loading its factory parameters (0x0A02F74BCC low byte == 1),
 *     the module snapshots the 13 managed factory words from 0x0A02F74B38 into the
 *     persistent 4 KiB DRAM backup page at 0x412CC000 (magic "ZOH8" + count 13 written
 *     LAST with D-cache clean) so module restarts without power-off never lose the true
 *     factory values.
 *   - Writes only slots in 0x0A02F74B38 whose current value differs from the active mode's
 *     target, using naturally aligned 4-byte FX_MACHINE_WRITE:
 *       Mode 0 ("Off (Stock)"):     restores all 13 slots to factory snapshot.
 *       Mode 1 ("High: 80C Limit"): applies 80 C limit to SZ (L4 High), MAIN, and WiFi
 *                                   when Nikon Setup Menu Auto temperature cutout == High
 *                                   (DSID 0x1BEA == 1); restores all 13 slots to factory
 *                                   stock whenever Nikon Setup Menu == Standard (0).
 *       Mode 2 ("All: 80C Limit"):  applies 80 C limit to SZ (L3 Standard AND L4 High),
 *                                   MAIN, and WiFi regardless of Nikon Setup Menu.
 *   - FX_EVENT_STOP cleanly restores all 13 slots to the factory snapshot.
 *   - Lithium-ion battery thermal protection (0x0A0292DF00 / 0x40E7EEA8 / DSID 0x242E
 *     at 70 C / 65 C) is NEVER touched.
 *   - Mode selection persists in FENESTRA/zfoh.sel ("zf-overheat m=N") plus SELRAM_OFF
 *     (0x412CC1F8) across module restarts.
 */
#include "fenestra_sdk.h"
#include "fenestra_translation.h"
#include "fenestra_machine.h"
#include "fenestra_resources.h"
#include "zf_overheat_pins.h"

enum { UI_PAGE_ID = 1u, UI_MODE_ID = 2u, UI_STATUS_ID = 3u, UI_GUARD_ID = 4u };
enum { OH_OFF = 0u, OH_HIGH_80C = 1u, OH_ALL_80C = 2u, OH_MODE_COUNT = 3u };

#define POLL_MS         500u
#define ZF_DRAM_MIN     UINT64_C(0x0a00000000)
#define ZF_DRAM_MAX     UINT64_C(0x0a40000000)
#define ZF_PAR_PA_MASK  UINT64_C(0x0000fffffffff000)
#define SEL_FILE        "zfoh.sel"
#define SEL_DIR         "A:\\FENESTRA\\"
#define MEM_BYTES       64u

enum {
    POLL_LOADED = 0u,
    POLL_GATE,
    POLL_SZ,
    POLL_MAIN_ADC,
    POLL_MAIN_LUT,
    POLL_BATT_TEMP,
    POLL_BATT_FLAGS,
    POLL_COUNT
};

enum {
    ST_OPEN_TRANS = 0u, ST_OPEN_MACH,
    ST_PROBE_BACKUP, ST_PROBE_BACKUP_W, ST_PROBE_THRESH_W,
    ST_READ_PREFLIGHT, ST_READ_SELRAM,
    ST_OPEN_FILES, ST_RM_CHECK, ST_OPEN_MEM, ST_ALLOC, ST_PATH_MAIN, ST_DECL_RM, ST_OPEN_RM,
    ST_MAIN_OPEN, ST_MAIN_READ, ST_MAIN_CLOSE,
    ST_WRITE_SELRAM, ST_CLEAN_SELRAM,
    ST_READ_BACKUP_HDR, ST_READ_BACKUP_SLOT,
    ST_SAVE_RM, ST_SAVE_OPEN, ST_SAVE_WRITE, ST_SAVE_CLOSE, ST_STOP_CLOSE_FILE,
    ST_READ_COUNTDOWN, ST_READ_THRESH_SLOT,
    ST_SAVE_BACKUP_SLOT, ST_CLEAN_BACKUP_SLOTS, ST_SAVE_BACKUP_HDR, ST_CLEAN_BACKUP_HDR,
    ST_WRITE_THRESH,
    ST_UI_QUERY, ST_UI_PAGE, ST_UI_MODE, ST_UI_STATUS, ST_UI_GUARD,
    ST_IDLE, ST_EVENTS, ST_POLL, ST_SYNC_STATUS, ST_SYNC_GUARD,
    ST_DISABLED
};

static FxSdkClient client;
static uint32_t stage, stopping, stop_start, ui_caps, ui_done, preflight_err, sub_idx;
static uint64_t trans_handle, mach_handle, pa_backup, pa_thresh;
static uint32_t factory_snap[ZF_OH_SLOT_COUNT];
static uint32_t thresh_cur[ZF_OH_SLOT_COUNT];
static uint32_t snap_ready, tempsrv_ready, want_word;
static uint32_t oh_mode = OH_HIGH_80C;
static uint64_t next_poll_ms;

static uint64_t files_handle, file_handle, mem_handle, mem_buf, mem_addr, rm_handle;
static uint32_t sel_from_ram, have_main, rm_i, sel_tries;
static uint32_t save_pending, selram_pending, save_err, setup_selram;

static uint32_t poll_idx, main_adc;
static uint32_t gate_valid, gate_high;
static uint32_t sz_valid, main_valid, batt_temp_ok, batt_valid, batt_oh;
static int32_t sz_c, main_c, batt_c;
static uint32_t sync_guard_next, force_ui_sync;
static char last_status[32];
static char last_guard[32];

static void copy_str(char *d, uint32_t cap, const char *s) {
    uint32_t i = 0u;
    while (s && s[i] && i + 1u < cap) { d[i] = s[i]; ++i; }
    if (cap) d[i] = '\0';
}

static uint32_t append(char *d, uint32_t pos, uint32_t cap, const char *s) {
    while (s && *s && pos + 1u < cap) d[pos++] = *s++;
    if (cap) d[pos] = '\0';
    return pos;
}

static int str_eq(const char *a, const char *b) {
    uint32_t i = 0u;
    while (a[i] && b[i]) {
        if (a[i] != b[i]) return 0;
        ++i;
    }
    return a[i] == b[i];
}

static int32_t clamp_disp_c(int32_t v) {
    if (v < -99) return -99;
    if (v > 199) return 199;
    return v;
}

static uint32_t append_i32(char *d, uint32_t pos, uint32_t cap, int32_t v) {
    char tmp[12];
    uint32_t k = 0u;
    uint32_t u;
    if (v < 0) {
        if (pos + 1u < cap) d[pos++] = '-';
        u = (uint32_t)(-(v + 1)) + 1u;
    } else {
        u = (uint32_t)v;
    }
    do {
        tmp[k++] = (char)('0' + (u % 10u));
        u /= 10u;
    } while (u && k < sizeof(tmp));
    while (k && pos + 1u < cap) d[pos++] = tmp[--k];
    if (cap) d[pos] = '\0';
    return pos;
}

static int valid_dram_pa(uint64_t par, uint64_t va, uint64_t *out) {
    if (par == UINT64_MAX || (par & 1u)) return 0;
    uint64_t pa = (par & ZF_PAR_PA_MASK) | (va & UINT64_C(0xfff));
    if (pa < ZF_DRAM_MIN || pa >= ZF_DRAM_MAX - 0x1000u) return 0;
    *out = pa;
    return 1;
}

static int sanity_countdown_ok(uint32_t cd) {
    return cd >= ZF_OH_SANITY_CD_MIN && cd <= ZF_OH_SANITY_CD_MAX;
}

static int sanity_slots_ok(const uint32_t *slots) {
    uint32_t main_v = slots[ZF_OH_SLOT_MAIN_ACTIVE];
    uint32_t sz_v = slots[ZF_OH_SLOT_SZ_L4_PHOTO];
    return main_v >= ZF_OH_SANITY_MAIN_MIN && main_v <= ZF_OH_SANITY_MAIN_MAX &&
           sz_v >= ZF_OH_SANITY_SZ_MIN && sz_v <= ZF_OH_SANITY_SZ_MAX;
}

/* Sensor conversions (pure integer math, zero FP/NEON). */
static int32_t sz_q84_to_c(uint32_t word_4a98) {
    int16_t raw = (int16_t)(word_4a98 >> 16);
    return (int32_t)raw / 16;
}

static uint32_t main_adc_from_word(uint32_t word_4ab4) {
    uint32_t adc = (word_4ab4 >> 16) & 0xffffu;
    return adc > 1023u ? 1023u : adc;
}

static uint64_t main_lut_word_addr(uint32_t adc) {
    if (adc > 1023u) adc = 1023u;
    return ZF_OH_MAIN_LUT_VA + (uint64_t)((adc & ~1u) * 2u);
}

static int32_t main_q88_word_to_c(uint32_t lut_word, uint32_t adc) {
    int16_t q88 = (adc & 1u) ? (int16_t)(lut_word >> 16) : (int16_t)(lut_word & 0xffffu);
    return (int32_t)q88 / 256;
}

/* Single-file selection persistence: FENESTRA/zfoh.sel ("zf-overheat m=N\n"). */
static uint32_t sel_path(char *d, uint32_t cap, const char *name) {
    return append(d, append(d, 0u, cap, SEL_DIR), cap, name) + 1u;
}

static uint32_t sel_format(char *t, uint32_t cap) {
    uint32_t n = append(t, 0u, cap, "zf-overheat m=");
    if (n + 2u < cap) {
        t[n++] = (char)('0' + (oh_mode < OH_MODE_COUNT ? oh_mode : OH_HIGH_80C));
        t[n++] = '\n';
        t[n] = '\0';
    }
    return n;
}

static int sel_parse(const uint8_t *b, uint32_t n) {
    static const char tag[] = "zf-overheat";
    for (uint32_t i = 0u; i + 1u < sizeof(tag); ++i) {
        if (i >= n || b[i] != (uint8_t)tag[i]) return 0;
    }
    for (uint32_t i = (uint32_t)(sizeof(tag) - 1u); i + 2u < n; ++i) {
        if (b[i] == 'm' && b[i + 1u] == '=' &&
            b[i + 2u] >= '0' && b[i + 2u] < (uint8_t)('0' + OH_MODE_COUNT)) {
            oh_mode = (uint32_t)(b[i + 2u] - '0');
            return 1;
        }
    }
    return 0;
}

/* Desired threshold state for each of the 13 managed slots. */
static int limit_active(void) {
    if (stopping || preflight_err || !tempsrv_ready || !snap_ready) return 0;
    if (oh_mode == OH_ALL_80C) return 1;
    if (oh_mode == OH_HIGH_80C && gate_valid && gate_high) return 1;
    return 0;
}

static uint32_t slot_target(uint32_t idx) {
    if (idx >= ZF_OH_SLOT_COUNT) return 0u;
    if (!limit_active()) return factory_snap[idx];
    if (oh_mode == OH_HIGH_80C && zf_oh_slots[idx].mode2_only) return factory_snap[idx];
    return zf_oh_slots[idx].target_80c;
}

/* All UI strings strictly obey ZF_FONT.md (printable ASCII, no banned chars, <= 27 chars). */
static void status_text(char *out, uint32_t cap) {
    uint32_t p = 0u;
    if (!cap) return;
    out[0] = '\0';
    if (preflight_err) {
        (void)append(out, p, cap, "Preflight guard (stock)");
        return;
    }
    if (!tempsrv_ready) {
        (void)append(out, p, cap, "Waiting for TEMPSRV...");
        return;
    }
    if (oh_mode == OH_OFF) {
        p = append(out, p, cap, "Stock OFF ");
    } else if (limit_active()) {
        p = append(out, p, cap, "80C ACTIVE");
    } else {
        p = append(out, p, cap, "Std STOCK ");
    }
    p = append(out, p, cap, " SZ:");
    if (sz_valid) p = append_i32(out, p, cap, clamp_disp_c(sz_c));
    else p = append(out, p, cap, "--");
    p = append(out, p, cap, "C M:");
    if (main_valid) p = append_i32(out, p, cap, clamp_disp_c(main_c));
    else p = append(out, p, cap, "--");
    (void)append(out, p, cap, "C");
}

static void guard_text(char *out, uint32_t cap) {
    uint32_t p = 0u;
    if (!cap) return;
    out[0] = '\0';
    p = append(out, p, cap, "Bat:");
    if (batt_valid) p = append_i32(out, p, cap, clamp_disp_c(batt_c));
    else p = append(out, p, cap, "--");
    p = append(out, p, cap, "C ");
    if (batt_oh) {
        (void)append(out, p, cap, "OVERHEAT GUARD!");
    } else if (save_err) {
        (void)append(out, p, cap, "(70C on, no save)");
    } else {
        (void)append(out, p, cap, "(70C guard on)");
    }
}

static FxResult file_call(const FxServiceModule *api, uint32_t op, uint32_t mode, const char *name,
                          uint64_t handle, uint32_t bytes, const char *tail, uint32_t tail_n) {
    uint8_t pkt[sizeof(FxFileRequest) + 32u];
    FxFileRequest fr;
    for (uint32_t i = 0u; i < sizeof(fr); ++i) ((uint8_t *)&fr)[i] = 0u;
    fr.mode = mode;
    fr.handle = handle;
    fr.bytes = bytes;
    if (name) copy_str(fr.name, (uint32_t)sizeof(fr.name), name);
    if (tail_n > 32u) tail_n = 32u;
    for (uint32_t i = 0u; i < sizeof(fr); ++i) pkt[i] = ((const uint8_t *)&fr)[i];
    for (uint32_t i = 0u; i < tail_n; ++i) pkt[sizeof(fr) + i] = (uint8_t)tail[i];
    return fx_sdk_platform(&client, api, FX_BIND_CALL, files_handle, op, 0u, pkt, (uint32_t)sizeof(fr) + tail_n);
}

static FxResult machine(const FxServiceModule *api, uint32_t op, uint64_t addr, uint64_t val, uint32_t bytes) {
    FxMachineRequest r = { .address = addr, .value = val, .bytes = bytes, .reserved = 0u };
    return fx_sdk_platform(&client, api, FX_BIND_CALL, mach_handle, op, 0u, &r, sizeof(r));
}

static FxResult translate(const FxServiceModule *api, uint64_t addr, uint64_t mode) {
    const uint64_t a[8] = { addr, mode, 0u, 0u, 0u, 0u, 0u, 0u };
    return fx_sdk_platform(&client, api, FX_BIND_CALL, trans_handle, 0u, 0u, a, sizeof(a));
}

static FxResult submit_ui(const FxServiceModule *api, uint32_t st) {
    FxUiControl c = { .abi = FX_PLATFORM_ABI, .bytes = (uint32_t)sizeof(c),
                      .flags = FX_UI_VISIBLE | FX_UI_ENABLED };
    if (st == ST_UI_PAGE) {
        c.id = UI_PAGE_ID;
        c.kind = FX_UI_PAGE;
        if (ui_caps & FX_UI_CAP_ROOT) c.flags |= FX_UI_ROOT;
        copy_str(c.label, (uint32_t)sizeof(c.label), "Overheat 80C");
        copy_str(c.text, (uint32_t)sizeof(c.text), "80C uniform thermal limit");
    } else if (st == ST_UI_MODE) {
        c.id = UI_MODE_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_CHOICE;
        c.option_count = OH_MODE_COUNT;
        c.value = oh_mode;
        if (preflight_err) c.flags &= ~(uint32_t)FX_UI_ENABLED;
        copy_str(c.label, (uint32_t)sizeof(c.label), "Mode");
        copy_str(c.text, (uint32_t)sizeof(c.text), "Camera 80C, Bat 70C stock");
        copy_str(c.options[0], (uint32_t)sizeof(c.options[0]), "Off (Stock)");
        copy_str(c.options[1], (uint32_t)sizeof(c.options[1]), "High: 80C Limit");
        copy_str(c.options[2], (uint32_t)sizeof(c.options[2]), "All: 80C Limit");
    } else if (st == ST_UI_STATUS || st == ST_SYNC_STATUS) {
        c.id = UI_STATUS_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), "Status");
        status_text(c.text, (uint32_t)sizeof(c.text));
        copy_str(last_status, (uint32_t)sizeof(last_status), c.text);
    } else {
        c.id = UI_GUARD_ID;
        c.parent = UI_PAGE_ID;
        c.kind = FX_UI_ACTION;
        copy_str(c.label, (uint32_t)sizeof(c.label), "Guard");
        guard_text(c.text, (uint32_t)sizeof(c.text));
        copy_str(last_guard, (uint32_t)sizeof(last_guard), c.text);
    }
    return fx_sdk_ui(&client, api, &c);
}

/* Converge the 13 managed slots in 0x0A02F74B38 to target (only writing slots that differ). */
static int reconcile_next(void) {
    if (preflight_err || !mach_handle || !pa_thresh || !tempsrv_ready || !snap_ready) return 0;
    for (uint32_t i = 0u; i < ZF_OH_SLOT_COUNT; ++i) {
        uint32_t want = slot_target(i);
        if (thresh_cur[i] != want) {
            sub_idx = i;
            want_word = want;
            stage = ST_WRITE_THRESH;
            return 1;
        }
    }
    return 0;
}

static void after_reconcile(void) {
    if (stopping) { stage = ST_DISABLED; return; }
    if (!ui_done) { stage = ST_UI_QUERY; return; }
    sync_guard_next = 1u;
    stage = ST_SYNC_STATUS;
}

static void preflight_fail(void) {
    preflight_err = 1u;
    after_reconcile();
}

static void stop_continue(void) {
    if (!reconcile_next()) stage = ST_DISABLED;
}

static void begin_stop(void) {
    stopping = 1u;
    if (file_handle && files_handle) { stage = ST_STOP_CLOSE_FILE; return; }
    stop_continue();
}

static void sel_load_done(void) {
    file_handle = 0u;
    setup_selram = 1u;
    stage = ST_WRITE_SELRAM;
}

static uint64_t poll_addr(uint32_t idx) {
    switch (idx) {
    case POLL_LOADED:     return ZF_OH_PARAMS_LOADED_VA;
    case POLL_GATE:       return ZF_OH_DSID_1BEA_VA;
    case POLL_SZ:         return ZF_OH_SZ_AVG_WORD_VA;
    case POLL_MAIN_ADC:   return ZF_OH_MAIN_AVG_WORD_VA;
    case POLL_MAIN_LUT:   return main_lut_word_addr(main_adc);
    case POLL_BATT_TEMP:  return ZF_OH_BATT_TEMP_VA;
    case POLL_BATT_FLAGS: return ZF_OH_BATT_FLAGS_VA;
    default:              return ZF_OH_DSID_1BEA_VA;
    }
}

int fenestra_module_entry(const FxModuleServices *base) {
    if (!base || base->bytes != sizeof(FxServiceModule)) return 1;
    const FxServiceModule *api = (const FxServiceModule *)base;
    if (api->service_abi != FX_SERVICE_ABI) return 2;
    const uint32_t req = FX_SDK_MENU | FX_SDK_BINDING | FX_SDK_NATIVE;
    if ((api->capabilities & req) != req) return 0;

    const uint64_t now = api->time_ms;
    if (api->event == FX_EVENT_STOP && !stopping) { stopping = 1u; stop_start = 1u; }
    if (stop_start && !client.pending) { stop_start = 0u; begin_stop(); }

    if (client.pending) {
        FxServiceReply reply;
        FxResult taken = fx_sdk_take(&client, api, &reply);
        if (taken == FX_BUSY) return 0;
        if (taken != FX_OK) { stage = ST_DISABLED; return 0; }
        if (reply.result == FX_BUSY) return 0;
        const int ok = reply.result == FX_OK;

        switch (stage) {
        case ST_OPEN_TRANS:
            if (ok && reply.value[0]) { trans_handle = reply.value[0]; stage = ST_OPEN_MACH; }
            else preflight_fail();
            break;
        case ST_OPEN_MACH:
            if (ok && reply.value[0]) { mach_handle = reply.value[0]; stage = ST_PROBE_BACKUP; }
            else preflight_fail();
            break;
        case ST_PROBE_BACKUP:
            if (ok && valid_dram_pa(reply.value[0], ZF_OH_BACKUP_VA, &pa_backup)) stage = ST_PROBE_BACKUP_W;
            else { pa_backup = 0u; preflight_fail(); }
            break;
        case ST_PROBE_BACKUP_W: {
            uint64_t pa = 0u;
            if (ok && valid_dram_pa(reply.value[0], pa_backup, &pa) && pa == pa_backup) {
                stage = ST_PROBE_THRESH_W;
            } else {
                pa_backup = 0u;
                preflight_fail();
            }
            break;
        }
        case ST_PROBE_THRESH_W:
            if (ok && valid_dram_pa(reply.value[0], ZF_OH_THRESH_VA, &pa_thresh)) {
                sub_idx = 0u;
                stage = ST_READ_PREFLIGHT;
            } else {
                pa_thresh = 0u;
                preflight_fail();
            }
            break;
        case ST_READ_PREFLIGHT: {
            uint32_t w = (uint32_t)reply.value[0];
            if (!ok || w != zf_oh_preflight_vals[sub_idx]) {
                preflight_fail();
                break;
            }
            if (++sub_idx < ZF_OH_PREFLIGHT_COUNT) break;
            stage = ST_READ_SELRAM;
            break;
        }
        case ST_READ_SELRAM:
            if (ok && (uint32_t)reply.value[0] == ZF_OH_SELRAM_MAGIC &&
                (reply.value[0] >> 32) < OH_MODE_COUNT) {
                oh_mode = (uint32_t)(reply.value[0] >> 32);
                sel_from_ram = 1u;
            }
            stage = ST_OPEN_FILES;
            break;
        case ST_OPEN_FILES:
            if (ok && reply.value[0]) { files_handle = reply.value[0]; rm_i = 0u; stage = ST_RM_CHECK; }
            else sel_load_done();
            break;
        case ST_RM_CHECK:
            if (!ok || (uint32_t)reply.value[0] != zf_oh_rm_check_vals[rm_i]) stage = ST_MAIN_OPEN;
            else if (++rm_i >= ZF_OH_RM_CHECK_COUNT) stage = ST_OPEN_MEM;
            break;
        case ST_OPEN_MEM:
            if (ok && reply.value[0]) { mem_handle = reply.value[0]; stage = ST_ALLOC; }
            else stage = ST_MAIN_OPEN;
            break;
        case ST_ALLOC:
            if (ok && reply.value[0] && reply.value[1]) {
                mem_buf = reply.value[0];
                mem_addr = reply.value[1];
                stage = ST_PATH_MAIN;
            } else {
                stage = ST_MAIN_OPEN;
            }
            break;
        case ST_PATH_MAIN:
            stage = ok ? ST_DECL_RM : ST_MAIN_OPEN;
            break;
        case ST_DECL_RM:
            stage = ST_OPEN_RM;
            break;
        case ST_OPEN_RM:
            if (ok && reply.value[0]) rm_handle = reply.value[0];
            stage = ST_MAIN_OPEN;
            break;
        case ST_MAIN_OPEN:
            if (ok && reply.value[0]) { file_handle = reply.value[0]; stage = ST_MAIN_READ; }
            else sel_load_done();
            break;
        case ST_MAIN_READ:
            if (ok && reply.bytes > 0u && !sel_from_ram) (void)sel_parse(reply.data, reply.bytes);
            stage = ST_MAIN_CLOSE;
            break;
        case ST_MAIN_CLOSE:
            have_main = 1u;
            sel_load_done();
            break;
        case ST_WRITE_SELRAM:
            stage = ST_CLEAN_SELRAM;
            break;
        case ST_CLEAN_SELRAM:
            selram_pending = 0u;
            if (setup_selram) {
                setup_selram = 0u;
                if (stopping) stop_continue();
                else stage = ST_READ_BACKUP_HDR;
            } else {
                stage = ST_IDLE;
            }
            break;
        case ST_READ_BACKUP_HDR:
            if (ok && (uint32_t)reply.value[0] == ZF_OH_BACKUP_MAGIC &&
                (uint32_t)(reply.value[0] >> 32) == ZF_OH_SLOT_COUNT) {
                sub_idx = 0u;
                stage = ST_READ_BACKUP_SLOT;
            } else {
                after_reconcile();
            }
            break;
        case ST_READ_BACKUP_SLOT:
            if (!ok) { preflight_fail(); break; }
            factory_snap[sub_idx] = (uint32_t)reply.value[0];
            if (++sub_idx < ZF_OH_SLOT_COUNT) break;
            if (!sanity_slots_ok(factory_snap)) { preflight_fail(); break; }
            snap_ready = 1u;
            after_reconcile();
            break;
        case ST_SAVE_RM:
            stage = ST_SAVE_OPEN;
            break;
        case ST_SAVE_OPEN:
            if (ok && reply.value[0]) { file_handle = reply.value[0]; stage = ST_SAVE_WRITE; }
            else if (rm_handle && ++sel_tries < 3u) stage = ST_SAVE_RM;
            else { save_err = 1u; save_pending = 0u; stage = ST_SYNC_GUARD; }
            break;
        case ST_SAVE_WRITE:
            save_err = ok ? 0u : 1u;
            stage = ST_SAVE_CLOSE;
            break;
        case ST_SAVE_CLOSE:
            file_handle = 0u;
            have_main = 1u;
            save_pending = 0u;
            stage = ST_SYNC_GUARD;
            break;
        case ST_STOP_CLOSE_FILE:
            file_handle = 0u;
            stop_continue();
            break;
        case ST_READ_COUNTDOWN:
            if (!ok || !sanity_countdown_ok((uint32_t)reply.value[0])) {
                preflight_fail();
                break;
            }
            sub_idx = 0u;
            stage = ST_READ_THRESH_SLOT;
            break;
        case ST_READ_THRESH_SLOT:
            if (!ok) { preflight_fail(); break; }
            thresh_cur[sub_idx] = (uint32_t)reply.value[0];
            if (++sub_idx < ZF_OH_SLOT_COUNT) break;
            if (!sanity_slots_ok(thresh_cur)) { preflight_fail(); break; }
            if (snap_ready) {
                tempsrv_ready = 1u;
                poll_idx = POLL_GATE;
                stage = ST_POLL;
            } else {
                for (uint32_t i = 0u; i < ZF_OH_SLOT_COUNT; ++i) factory_snap[i] = thresh_cur[i];
                sub_idx = 0u;
                stage = ST_SAVE_BACKUP_SLOT;
            }
            break;
        case ST_SAVE_BACKUP_SLOT:
            if (!ok) { preflight_fail(); break; }
            if (++sub_idx < ZF_OH_SLOT_COUNT) break;
            stage = ST_CLEAN_BACKUP_SLOTS;
            break;
        case ST_CLEAN_BACKUP_SLOTS:
            if (!ok) { preflight_fail(); break; }
            stage = ST_SAVE_BACKUP_HDR;
            break;
        case ST_SAVE_BACKUP_HDR:
            if (!ok) { preflight_fail(); break; }
            stage = ST_CLEAN_BACKUP_HDR;
            break;
        case ST_CLEAN_BACKUP_HDR:
            if (!ok) { preflight_fail(); break; }
            snap_ready = 1u;
            tempsrv_ready = 1u;
            if (stopping) {
                stop_continue();
            } else {
                poll_idx = POLL_GATE;
                stage = ST_POLL;
            }
            break;
        case ST_WRITE_THRESH:
            if (ok) {
                thresh_cur[sub_idx] = want_word;
                if (stopping) stop_continue();
                else if (!reconcile_next()) after_reconcile();
            } else if (stopping) {
                stage = ST_DISABLED;
            } else {
                preflight_fail();
            }
            break;
        case ST_UI_QUERY:
            if (ok && reply.bytes == sizeof(FxUiInfo)) {
                FxUiInfo info;
                for (uint32_t i = 0u; i < sizeof(info); ++i) ((uint8_t *)&info)[i] = reply.data[i];
                if (info.abi == 1u && info.bytes == sizeof(info)) ui_caps = info.capabilities;
            }
            stage = ST_UI_PAGE;
            break;
        case ST_UI_PAGE:   stage = ST_UI_MODE; break;
        case ST_UI_MODE:   stage = ST_UI_STATUS; break;
        case ST_UI_STATUS: stage = ST_UI_GUARD; break;
        case ST_UI_GUARD:
            ui_done = 1u;
            next_poll_ms = 0u;
            stage = ST_IDLE;
            break;
        case ST_SYNC_STATUS:
            if (sync_guard_next) { sync_guard_next = 0u; stage = ST_SYNC_GUARD; }
            else stage = ST_IDLE;
            break;
        case ST_SYNC_GUARD:
            stage = ST_IDLE;
            break;
        case ST_EVENTS:
            stage = ST_IDLE;
            if (ok && reply.bytes == sizeof(FxUiEvent)) {
                FxUiEvent ev;
                for (uint32_t i = 0u; i < sizeof(ev); ++i) ((uint8_t *)&ev)[i] = reply.data[i];
                if (ev.event == FX_INPUT_CHANGE && ev.control == UI_MODE_ID &&
                    ev.value < OH_MODE_COUNT && !preflight_err) {
                    if (oh_mode != ev.value) {
                        oh_mode = ev.value;
                        selram_pending = 1u;
                        save_pending = files_handle != 0u;
                        if (!reconcile_next()) {
                            sync_guard_next = 1u;
                            stage = ST_SYNC_STATUS;
                        }
                    }
                } else if (ev.event == FX_INPUT_ACTIVATE &&
                           (ev.control == UI_STATUS_ID || ev.control == UI_GUARD_ID)) {
                    force_ui_sync = 1u;
                    next_poll_ms = 0u;
                }
            }
            break;
        case ST_POLL: {
            uint32_t w = (uint32_t)reply.value[0];
            if (poll_idx == POLL_LOADED) {
                if (ok && (w & 0xffu) == 1u) {
                    stage = ST_READ_COUNTDOWN;
                    break;
                }
                /* Early boot: factory thermal parameters not loaded yet; retry on next 500 ms tick. */
                poll_idx = POLL_GATE;
                break;
            }
            switch (poll_idx) {
            case POLL_GATE:
                gate_valid = ok ? 1u : 0u;
                if (ok) gate_high = (w == 1u) ? 1u : 0u;
                break;
            case POLL_SZ:
                sz_valid = ok ? 1u : 0u;
                if (ok) sz_c = sz_q84_to_c(w);
                break;
            case POLL_MAIN_ADC:
                if (ok) {
                    main_adc = main_adc_from_word(w);
                    main_valid = 1u;
                } else {
                    main_valid = 0u;
                }
                break;
            case POLL_MAIN_LUT:
                if (ok && main_valid) main_c = main_q88_word_to_c(w, main_adc);
                else main_valid = 0u;
                break;
            case POLL_BATT_TEMP:
                batt_temp_ok = ok ? 1u : 0u;
                if (ok) batt_c = (int32_t)w;
                break;
            case POLL_BATT_FLAGS:
                if (ok) {
                    batt_valid = (batt_temp_ok && (w & 0xffu) != 0u) ? 1u : 0u;
                    batt_oh = ((w >> 8) & 0xffu) != 0u ? 1u : 0u;
                } else {
                    batt_valid = 0u;
                    batt_oh = 0u;
                }
                break;
            default:
                break;
            }
            ++poll_idx;
            if (poll_idx == POLL_MAIN_LUT && !main_valid) ++poll_idx;
            if (poll_idx < POLL_COUNT) break;

            if (reconcile_next()) break;

            char cur_status[32], cur_guard[32];
            status_text(cur_status, (uint32_t)sizeof(cur_status));
            guard_text(cur_guard, (uint32_t)sizeof(cur_guard));
            const int st_diff = force_ui_sync || !str_eq(cur_status, last_status);
            const int gd_diff = force_ui_sync || !str_eq(cur_guard, last_guard);
            force_ui_sync = 0u;
            if (st_diff) {
                sync_guard_next = gd_diff ? 1u : 0u;
                stage = ST_SYNC_STATUS;
            } else if (gd_diff) {
                stage = ST_SYNC_GUARD;
            } else {
                stage = ST_IDLE;
            }
            break;
        }
        default:
            stage = ST_IDLE;
            break;
        }
        if (stop_start && !client.pending) { stop_start = 0u; begin_stop(); }
    }

    if (stage == ST_DISABLED || client.pending) return 0;

    if (stage == ST_IDLE) {
        if (reconcile_next()) {
            /* stage already set */
        } else if (!preflight_err && now >= next_poll_ms) {
            next_poll_ms = now + POLL_MS;
            poll_idx = tempsrv_ready ? POLL_GATE : POLL_LOADED;
            stage = ST_POLL;
        } else if (selram_pending && pa_backup) {
            stage = ST_WRITE_SELRAM;
        } else if (save_pending && files_handle && (rm_handle || !have_main)) {
            sel_tries = 0u;
            stage = rm_handle ? ST_SAVE_RM : ST_SAVE_OPEN;
        } else if (save_pending) {
            save_pending = 0u;
            save_err = 1u;
            stage = ST_SYNC_GUARD;
        } else {
            stage = ST_EVENTS;
        }
    }

    switch (stage) {
    case ST_OPEN_TRANS:     (void)fx_sdk_open(&client, api, "core.translation", 1u); break;
    case ST_OPEN_MACH:      (void)fx_sdk_open(&client, api, "core.machine", 1u); break;
    case ST_PROBE_BACKUP:   (void)translate(api, ZF_OH_BACKUP_VA, FX_TRANSLATE_EL1_READ); break;
    case ST_PROBE_BACKUP_W: (void)translate(api, pa_backup, FX_TRANSLATE_EL1_WRITE); break;
    case ST_PROBE_THRESH_W: (void)translate(api, ZF_OH_THRESH_VA, FX_TRANSLATE_EL1_WRITE); break;
    case ST_READ_PREFLIGHT: (void)machine(api, FX_MACHINE_READ, zf_oh_preflight_vas[sub_idx], 0u, 4u); break;
    case ST_READ_SELRAM:    (void)machine(api, FX_MACHINE_READ, ZF_OH_BACKUP_VA + ZF_OH_SELRAM_OFF, 0u, 8u); break;
    case ST_WRITE_SELRAM:
        (void)machine(api, FX_MACHINE_WRITE, pa_backup + ZF_OH_SELRAM_OFF,
                      (uint64_t)ZF_OH_SELRAM_MAGIC | ((uint64_t)oh_mode << 32), 8u);
        break;
    case ST_CLEAN_SELRAM:
        (void)machine(api, FX_MACHINE_CLEAN, pa_backup + ZF_OH_SELRAM_OFF, 0u, 8u);
        break;
    case ST_READ_BACKUP_HDR:
        (void)machine(api, FX_MACHINE_READ, ZF_OH_BACKUP_VA + ZF_OH_BACKUP_HDR_OFF, 0u, 8u);
        break;
    case ST_READ_BACKUP_SLOT:
        (void)machine(api, FX_MACHINE_READ,
                      ZF_OH_BACKUP_VA + ZF_OH_BACKUP_SLOTS_OFF + (uint64_t)sub_idx * 4u, 0u, 4u);
        break;
    case ST_OPEN_FILES:     (void)fx_sdk_open(&client, api, "card.files", 1u); break;
    case ST_RM_CHECK:       (void)machine(api, FX_MACHINE_READ, zf_oh_rm_check_vas[rm_i], 0u, 4u); break;
    case ST_OPEN_MEM:       (void)fx_sdk_open(&client, api, "core.memory", 1u); break;
    case ST_ALLOC:          (void)fx_sdk_memory_allocate(&client, api, mem_handle, MEM_BYTES, 1u); break;
    case ST_PATH_MAIN: {
        char t[32];
        const uint32_t n = sel_path(t, (uint32_t)sizeof(t), SEL_FILE);
        uint8_t pkt[sizeof(FxMemoryRequest) + 32u];
        const FxMemoryRequest r = { .handle = mem_buf, .bytes = n, .offset = 0u };
        for (uint32_t i = 0u; i < sizeof(r); ++i) pkt[i] = ((const uint8_t *)&r)[i];
        for (uint32_t i = 0u; i < n; ++i) pkt[sizeof(r) + i] = (uint8_t)t[i];
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, mem_handle, FX_MEMORY_WRITE, 0u, pkt, (uint32_t)sizeof(r) + n);
        break;
    }
    case ST_DECL_RM: {
        FxBindingInfo b = { .kind = FX_BIND_FUNCTION, .abi = FX_CALL_U64_8, .version = 1u,
                            .capabilities = FX_SDK_NATIVE, .address = ZF_OH_RM_ADDR };
        copy_str(b.name, (uint32_t)sizeof(b.name), "zf.overheat.rm");
        (void)fx_sdk_declare(&client, api, &b);
        break;
    }
    case ST_OPEN_RM:        (void)fx_sdk_open(&client, api, "zf.overheat.rm", 1u); break;
    case ST_SAVE_RM: {
        const uint64_t a[8] = { mem_addr, 0u, 0u, 0u, 0u, 0u, 0u, 0u };
        (void)fx_sdk_platform(&client, api, FX_BIND_CALL, rm_handle, 0u, 0u, a, sizeof(a));
        break;
    }
    case ST_MAIN_OPEN:
    case ST_SAVE_OPEN:
        (void)file_call(api, FX_FILE_OPEN,
                        stage == ST_SAVE_OPEN ? FX_FILE_CREATE_EXCLUSIVE : FX_FILE_READ_ONLY,
                        SEL_FILE, 0u, 0u, 0, 0u);
        break;
    case ST_MAIN_READ:      (void)file_call(api, FX_FILE_READ, 0u, 0, file_handle, 32u, 0, 0u); break;
    case ST_SAVE_WRITE: {
        char t[32];
        const uint32_t n = sel_format(t, (uint32_t)sizeof(t));
        (void)file_call(api, FX_FILE_WRITE, 0u, 0, file_handle, n, t, n);
        break;
    }
    case ST_MAIN_CLOSE:
    case ST_SAVE_CLOSE:
    case ST_STOP_CLOSE_FILE:
        (void)file_call(api, FX_FILE_CLOSE, 0u, 0, file_handle, 0u, 0, 0u);
        break;
    case ST_READ_COUNTDOWN:
        (void)machine(api, FX_MACHINE_READ, ZF_OH_THRESH_VA, 0u, 4u);
        break;
    case ST_READ_THRESH_SLOT:
        (void)machine(api, FX_MACHINE_READ, ZF_OH_THRESH_VA + zf_oh_slots[sub_idx].offset, 0u, 4u);
        break;
    case ST_SAVE_BACKUP_SLOT:
        (void)machine(api, FX_MACHINE_WRITE,
                      pa_backup + ZF_OH_BACKUP_SLOTS_OFF + (uint64_t)sub_idx * 4u,
                      factory_snap[sub_idx], 4u);
        break;
    case ST_CLEAN_BACKUP_SLOTS:
        (void)machine(api, FX_MACHINE_CLEAN,
                      pa_backup + ZF_OH_BACKUP_SLOTS_OFF, 0u, ZF_OH_SLOT_COUNT * 4u);
        break;
    case ST_SAVE_BACKUP_HDR:
        (void)machine(api, FX_MACHINE_WRITE, pa_backup + ZF_OH_BACKUP_HDR_OFF,
                      (uint64_t)ZF_OH_BACKUP_MAGIC | ((uint64_t)ZF_OH_SLOT_COUNT << 32), 8u);
        break;
    case ST_CLEAN_BACKUP_HDR:
        (void)machine(api, FX_MACHINE_CLEAN, pa_backup + ZF_OH_BACKUP_HDR_OFF, 0u, 8u);
        break;
    case ST_WRITE_THRESH:
        (void)machine(api, FX_MACHINE_WRITE,
                      ZF_OH_THRESH_VA + zf_oh_slots[sub_idx].offset, want_word, 4u);
        break;
    case ST_UI_QUERY:       (void)fx_sdk_ui_query(&client, api, 0u); break;
    case ST_UI_PAGE:
    case ST_UI_MODE:
    case ST_UI_STATUS:
    case ST_UI_GUARD:
    case ST_SYNC_STATUS:
    case ST_SYNC_GUARD:
        (void)submit_ui(api, stage);
        break;
    case ST_EVENTS:         (void)fx_sdk_events(&client, api); break;
    case ST_POLL:           (void)machine(api, FX_MACHINE_READ, poll_addr(poll_idx), 0u, 4u); break;
    default:                break;
    }
    return 0;
}

#ifdef ZF_OVERHEAT_HOST_TEST
static void zf_overheat_test_reset(void) {
    client.sequence = 0u;
    client.pending = 0u;
    stage = ST_OPEN_TRANS;
    stopping = stop_start = ui_caps = ui_done = preflight_err = sub_idx = 0u;
    trans_handle = mach_handle = pa_backup = pa_thresh = 0u;
    for (uint32_t i = 0u; i < ZF_OH_SLOT_COUNT; ++i) {
        factory_snap[i] = 0u;
        thresh_cur[i] = 0u;
    }
    snap_ready = tempsrv_ready = want_word = 0u;
    oh_mode = OH_HIGH_80C;
    next_poll_ms = 0u;
    files_handle = file_handle = mem_handle = mem_buf = mem_addr = rm_handle = 0u;
    sel_from_ram = have_main = rm_i = sel_tries = 0u;
    save_pending = selram_pending = save_err = setup_selram = 0u;
    poll_idx = main_adc = 0u;
    gate_valid = gate_high = 0u;
    sz_valid = main_valid = batt_temp_ok = batt_valid = batt_oh = 0u;
    sz_c = main_c = batt_c = 0;
    sync_guard_next = force_ui_sync = 0u;
    last_status[0] = '\0';
    last_guard[0] = '\0';
}
#endif
