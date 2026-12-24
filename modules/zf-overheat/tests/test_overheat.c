/* Host unit test for zf-overheat.wlm (80 C uniform thermal limit, no camera/emulator).
 *
 * Build & run:
 *   cc -std=c11 -Wall -Wextra -Werror -DZF_OVERHEAT_HOST_TEST \
 *      -I src -I /path/to/Fenestra/include \
 *      -o /tmp/test_overheat tests/test_overheat.c && /tmp/test_overheat
 */
#define ZF_OVERHEAT_HOST_TEST 1
#include <stdio.h>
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

/* ZF_FONT.md: printable ASCII [0x20..0x7E] excluding the 17 CJK-missing glyphs, <= 27 chars. */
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

/* Stock Nikon Zf C 3.01 factory thermal threshold values for the 13 managed slots. */
static const uint32_t k_stock_snor[ZF_OH_SLOT_COUNT] = {
    135u,    /* [0]  +0x04 MAIN active/LV trip (84.40 C) */
    135u,    /* [1]  +0x08 MAIN standby trip (84.40 C) */
    157u,    /* [2]  +0x0C MAIN boot lockout (77.90 C) */
    174u,    /* [3]  +0x10 WiFi trip (73.50 C) */
    202u,    /* [4]  +0x14 WiFi release (67.10 C) */
    0x0490u, /* [5]  +0x30 SZ Photo L4 High rise (73.00 C) */
    0x0490u, /* [6]  +0x34 SZ Video L4 High rise (73.00 C) */
    0x0440u, /* [7]  +0x50 SZ Photo L4 High fall (68.00 C) */
    0x0440u, /* [8]  +0x54 SZ Video L4 High fall (68.00 C) */
    0x0440u, /* [9]  +0x28 SZ Photo L3 Std rise (68.00 C) */
    0x0440u, /* [10] +0x2C SZ Video L3 Std rise (68.00 C) */
    0x0410u, /* [11] +0x48 SZ Photo L3 Std fall (65.00 C) */
    0x0410u, /* [12] +0x4C SZ Video L3 Std fall (65.00 C) */
};

static const uint32_t k_mode1_high_want[ZF_OH_SLOT_COUNT] = {
    150u, 150u, 168u, 150u, 172u,
    0x0500u, 0x0500u, 0x04b0u, 0x04b0u,
    0x0440u, 0x0440u, 0x0410u, 0x0410u,
};

static const uint32_t k_mode2_all_want[ZF_OH_SLOT_COUNT] = {
    150u, 150u, 168u, 150u, 172u,
    0x0500u, 0x0500u, 0x04b0u, 0x04b0u,
    0x0500u, 0x0500u, 0x04b0u, 0x04b0u,
};

/* ---- Lightweight mock Fenestra runtime for end-to-end state-machine testing ---- */
#define MOCK_PA_BACKUP  UINT64_C(0x0a012cc000)

typedef struct {
    uint64_t time_ms;
    uint32_t params_loaded;
    uint32_t countdown;
    uint32_t thresh_dram[37];
    uint32_t dsid_1bea;
    uint32_t sz_word;
    uint32_t main_word;
    uint32_t main_lut_word;
    int32_t  batt_temp;
    uint32_t batt_flags;
    uint8_t  backup_page[0x1000];

    uint32_t thresh_writes;
    uint32_t text_writes;
    uint32_t icache_syncs;
    uint32_t dcache_cleans;
    uint32_t hdr_written_before_slots;
    uint32_t slots_written_mask;

    int has_event;
    FxUiEvent next_event;

    FxServiceExchange ex;
    uint32_t last_seq;

    char ui_status[32];
    char ui_guard[32];
} MockEnv;

static MockEnv g_env;

static void mock_env_init(void) {
    memset(&g_env, 0, sizeof(g_env));
    g_env.params_loaded = 0u;
    g_env.countdown = 30u;
    g_env.thresh_dram[0] = 30u;
    for (uint32_t i = 0u; i < ZF_OH_SLOT_COUNT; ++i) {
        g_env.thresh_dram[zf_oh_slots[i].offset / 4u] = k_stock_snor[i];
    }
    g_env.dsid_1bea = 0u;
    g_env.sz_word = 0x02b00000u;       /* +43 C */
    g_env.main_word = 0x01900000u;     /* ADC 400 */
    g_env.main_lut_word = 0x29002900u; /* +41 C */
    g_env.batt_temp = 32;
    g_env.batt_flags = 0x0001u;        /* valid=1, oh=0 */
}

static uint64_t mock_read_mem(uint64_t addr, uint32_t bytes, int *ok) {
    *ok = 1;
    for (uint32_t i = 0u; i < ZF_OH_PREFLIGHT_COUNT; ++i) {
        if (addr == zf_oh_preflight_vas[i] && bytes == 4u) return zf_oh_preflight_vals[i];
    }
    for (uint32_t i = 0u; i < ZF_OH_RM_CHECK_COUNT; ++i) {
        if (addr == zf_oh_rm_check_vas[i] && bytes == 4u) return zf_oh_rm_check_vals[i];
    }
    if (addr == ZF_OH_PARAMS_LOADED_VA && bytes == 4u) return g_env.params_loaded;
    if (addr == ZF_OH_DSID_1BEA_VA && bytes == 4u) return g_env.dsid_1bea;
    if (addr == ZF_OH_SZ_AVG_WORD_VA && bytes == 4u) return g_env.sz_word;
    if (addr == ZF_OH_MAIN_AVG_WORD_VA && bytes == 4u) return g_env.main_word;
    if (addr >= ZF_OH_MAIN_LUT_VA && addr < ZF_OH_MAIN_LUT_VA + 2048u && bytes == 4u) return g_env.main_lut_word;
    if (addr == ZF_OH_BATT_TEMP_VA && bytes == 4u) return (uint32_t)g_env.batt_temp;
    if (addr == ZF_OH_BATT_FLAGS_VA && bytes == 4u) return g_env.batt_flags;
    if (addr >= ZF_OH_THRESH_VA && addr < ZF_OH_THRESH_VA + sizeof(g_env.thresh_dram) &&
        ((addr - ZF_OH_THRESH_VA) & 3u) == 0u && bytes == 4u) {
        return g_env.thresh_dram[(addr - ZF_OH_THRESH_VA) / 4u];
    }
    if (addr >= ZF_OH_BACKUP_VA && addr + bytes <= ZF_OH_BACKUP_VA + sizeof(g_env.backup_page)) {
        uint64_t v = 0u;
        memcpy(&v, &g_env.backup_page[addr - ZF_OH_BACKUP_VA], bytes);
        return v;
    }
    *ok = 0;
    return 0u;
}

static int mock_write_mem(uint64_t addr, uint64_t val, uint32_t bytes) {
    if (addr >= UINT64_C(0x40160000) && addr < UINT64_C(0x412cc000)) {
        ++g_env.text_writes;
        return 0;
    }
    if (addr >= ZF_OH_THRESH_VA && addr < ZF_OH_THRESH_VA + sizeof(g_env.thresh_dram) &&
        ((addr - ZF_OH_THRESH_VA) & 3u) == 0u && bytes == 4u) {
        g_env.thresh_dram[(addr - ZF_OH_THRESH_VA) / 4u] = (uint32_t)val;
        ++g_env.thresh_writes;
        return 1;
    }
    if (addr >= MOCK_PA_BACKUP && addr + bytes <= MOCK_PA_BACKUP + sizeof(g_env.backup_page)) {
        uint64_t off = addr - MOCK_PA_BACKUP;
        if (off >= ZF_OH_BACKUP_SLOTS_OFF && off < ZF_OH_BACKUP_SLOTS_OFF + ZF_OH_SLOT_COUNT * 4u) {
            uint32_t idx = (uint32_t)((off - ZF_OH_BACKUP_SLOTS_OFF) / 4u);
            g_env.slots_written_mask |= (1u << idx);
        }
        if (off == ZF_OH_BACKUP_HDR_OFF) {
            if (g_env.slots_written_mask != ((1u << ZF_OH_SLOT_COUNT) - 1u)) {
                g_env.hdr_written_before_slots = 1u;
            }
        }
        memcpy(&g_env.backup_page[off], &val, bytes);
        return 1;
    }
    return 0;
}

static void mock_dispatch_exchange(void) {
    const FxServiceRequest *req = &g_env.ex.request;
    FxServiceReply *rep = &g_env.ex.reply;
    if (req->sequence == 0u || req->sequence == g_env.last_seq) return;
    g_env.last_seq = req->sequence;

    memset(rep, 0, sizeof(*rep));
    rep->sequence = req->sequence;
    rep->result = FX_OK;

    if (req->operation == FX_S_PLATFORM) {
        uint64_t op = req->arg[0];
        uint64_t handle = req->arg[1];
        uint64_t subop = req->arg[2];
        if (op == FX_BIND_OPEN) {
            const char *name = (const char *)req->data;
            if (strcmp(name, "core.translation") == 0) rep->value[0] = 10u;
            else if (strcmp(name, "core.machine") == 0) rep->value[0] = 20u;
            else rep->result = FX_STATE;
        } else if (op == FX_BIND_CALL && handle == 10u) {
            uint64_t a[8];
            memcpy(a, req->data, sizeof(a));
            if (a[0] == ZF_OH_BACKUP_VA && a[1] == FX_TRANSLATE_EL1_READ) rep->value[0] = MOCK_PA_BACKUP;
            else if (a[0] == MOCK_PA_BACKUP && a[1] == FX_TRANSLATE_EL1_WRITE) rep->value[0] = MOCK_PA_BACKUP;
            else if (a[0] == ZF_OH_THRESH_VA && a[1] == FX_TRANSLATE_EL1_WRITE) rep->value[0] = ZF_OH_THRESH_VA & UINT64_C(0x0000fffffffff000);
            else rep->value[0] = UINT64_MAX;
        } else if (op == FX_BIND_CALL && handle == 20u) {
            FxMachineRequest mr;
            memcpy(&mr, req->data, sizeof(mr));
            if (subop == FX_MACHINE_READ) {
                int ok = 0;
                rep->value[0] = mock_read_mem(mr.address, mr.bytes, &ok);
                if (!ok) rep->result = FX_ARGUMENT;
            } else if (subop == FX_MACHINE_WRITE) {
                if (!mock_write_mem(mr.address, mr.value, mr.bytes)) rep->result = FX_ARGUMENT;
            } else if (subop == FX_MACHINE_CLEAN) {
                ++g_env.dcache_cleans;
            } else if (subop == FX_MACHINE_INSTRUCTIONS) {
                ++g_env.icache_syncs;
            } else {
                rep->result = FX_ARGUMENT;
            }
        } else {
            rep->result = FX_ARGUMENT;
        }
    } else if (req->operation == FX_S_UI) {
        uint64_t op = req->arg[0];
        if (op == FX_UI_QUERY) {
            FxUiInfo info = { .abi = 1u, .bytes = (uint32_t)sizeof(info), .capabilities = FX_UI_CAP_ROOT };
            memcpy(rep->data, &info, sizeof(info));
            rep->bytes = (uint32_t)sizeof(info);
        } else if (op == FX_UI_PUT) {
            FxUiControl c;
            memcpy(&c, req->data, sizeof(c));
            if (c.id == UI_STATUS_ID) copy_str(g_env.ui_status, (uint32_t)sizeof(g_env.ui_status), c.text);
            if (c.id == UI_GUARD_ID) copy_str(g_env.ui_guard, (uint32_t)sizeof(g_env.ui_guard), c.text);
        } else if (op == FX_UI_POLL) {
            if (g_env.has_event) {
                memcpy(rep->data, &g_env.next_event, sizeof(g_env.next_event));
                rep->bytes = (uint32_t)sizeof(g_env.next_event);
                g_env.has_event = 0;
            }
        }
    } else {
        rep->result = FX_ARGUMENT;
    }
}

static void mock_step_until_idle(uint32_t max_steps, uint32_t event) {
    FxServiceModule api;
    memset(&api, 0, sizeof(api));
    api.base.abi = FX_PLATFORM_ABI;
    api.base.bytes = (uint32_t)sizeof(api);
    api.service_abi = FX_SERVICE_ABI;
    api.capabilities = FX_SDK_MENU | FX_SDK_BINDING | FX_SDK_NATIVE;
    api.time_ms = g_env.time_ms;
    api.exchange = &g_env.ex;
    api.event = event;

    for (uint32_t i = 0u; i < max_steps; ++i) {
        api.time_ms = g_env.time_ms;
        fenestra_module_entry(&api.base);
        api.event = FX_EVENT_TICK;
        mock_dispatch_exchange();
        if (stage == ST_DISABLED) break;
        if (stage == ST_EVENTS && !g_env.has_event) {
            /* Let ST_EVENTS consume its empty reply so stage settles to ST_IDLE */
            fenestra_module_entry(&api.base);
            mock_dispatch_exchange();
            if (stage == ST_EVENTS && !g_env.has_event) break;
        }
    }
}

static int dram_slots_match(const uint32_t *want) {
    for (uint32_t i = 0u; i < ZF_OH_SLOT_COUNT; ++i) {
        if (g_env.thresh_dram[zf_oh_slots[i].offset / 4u] != want[i]) return 0;
    }
    return 1;
}

int main(void) {
    /* 1. SZ Q8.4 -> integer C (upper 16 bits of 0x0A02F74A98) */
    check("sz +38.0C (0x0260)",    sz_q84_to_c(0x02601234u) == 38);
    check("sz +59.3125C (0x03B5)", sz_q84_to_c(0x03b50000u) == 59);
    check("sz +80.0C (0x0500)",    sz_q84_to_c(0x0500ffffu) == 80);
    check("sz 0.0C (0x0000)",      sz_q84_to_c(0x0000ffffu) == 0);
    check("sz -0.5C (0xFFF8)",     sz_q84_to_c(0xfff80000u) == 0);
    check("sz -1.0C (0xFFF0)",     sz_q84_to_c(0xfff00000u) == -1);
    check("sz -25.0C (0xFE70)",    sz_q84_to_c(0xfe700000u) == -25);

    /* 2. MAIN 10-bit ADC -> 4-byte aligned LUT word -> Q8.8 integer C */
    check("main adc 0",       main_adc_from_word(0x00009999u) == 0u);
    check("main adc 150",     main_adc_from_word(0x00961111u) == 150u);
    check("main adc 1023",    main_adc_from_word(0x03ff0000u) == 1023u);
    check("main adc clamp",   main_adc_from_word(0x0fff0000u) == 1023u);
    check("lut addr 0",       main_lut_word_addr(0u) == UINT64_C(0x41669270));
    check("lut addr 150",     main_lut_word_addr(150u) == UINT64_C(0x4166939c));
    check("lut addr 1023",    main_lut_word_addr(1023u) == UINT64_C(0x41669a6c));
    check("lut addr aligned", (main_lut_word_addr(1023u) & 3u) == 0u && (main_lut_word_addr(150u) & 3u) == 0u);
    check("lut[150] +79C",    main_q88_word_to_c(0x00004fccu, 150u) == 79);
    check("lut[168] +75C",    main_q88_word_to_c(0x00004b00u, 168u) == 75);
    check("lut[135] +84C",    main_q88_word_to_c(0x54660000u, 135u) == 84);
    check("lut -1.0C",        main_q88_word_to_c(0xff000000u, 1u) == -1);

    /* 3. .sel path, format, and parse */
    {
        char p[32], buf[32];
        uint32_t pn = sel_path(p, (uint32_t)sizeof(p), SEL_FILE);
        check("sel_path", strcmp(p, "A:\\FENESTRA\\zfoh.sel") == 0 && pn == 21u && pn <= MEM_BYTES);
        for (uint32_t m = 0u; m < OH_MODE_COUNT; ++m) {
            oh_mode = m;
            uint32_t n = sel_format(buf, (uint32_t)sizeof(buf));
            oh_mode = 99u;
            int ok = sel_parse((const uint8_t *)buf, n);
            check("sel roundtrip", ok && oh_mode == m);
        }
        oh_mode = OH_HIGH_80C;
        check("sel reject wrong tag", !sel_parse((const uint8_t *)"zf-topscreen m=2\n", 17u) && oh_mode == OH_HIGH_80C);
        check("sel reject bad mode",  !sel_parse((const uint8_t *)"zf-overheat m=3\n", 16u) && oh_mode == OH_HIGH_80C);
        check("sel reject short",     !sel_parse((const uint8_t *)"zf-overheat m=", 14u) && oh_mode == OH_HIGH_80C);
    }

    /* 4. Static UI strings + dynamic status_text / guard_text (ZF_FONT.md + <= 27 chars) */
    check_ui_str("module_id", "zf-overheat");
    check_ui_str("page_label", "Overheat 80C");
    check_ui_str("page_text", "80C uniform thermal limit");
    check_ui_str("mode_label", "Mode");
    check_ui_str("mode_text", "Camera 80C, Bat 70C stock");
    check_ui_str("opt0", "Off (Stock)");
    check_ui_str("opt1", "High: 80C Limit");
    check_ui_str("opt2", "All: 80C Limit");
    check_ui_str("status_label", "Status");
    check_ui_str("guard_label", "Guard");

    {
        char s[64];
        zf_overheat_test_reset();
        preflight_err = 1u;
        status_text(s, (uint32_t)sizeof(s));
        check("status preflight", strcmp(s, "Preflight guard (stock)") == 0);
        check_ui_str("status_preflight", s);

        zf_overheat_test_reset();
        tempsrv_ready = 0u;
        status_text(s, (uint32_t)sizeof(s));
        check("status waiting", strcmp(s, "Waiting for TEMPSRV...") == 0);
        check_ui_str("status_waiting", s);

        tempsrv_ready = 1u; snap_ready = 1u;
        oh_mode = OH_OFF; sz_valid = 1u; sz_c = 43; main_valid = 1u; main_c = 41;
        status_text(s, (uint32_t)sizeof(s));
        check("status off", strcmp(s, "Stock OFF  SZ:43C M:41C") == 0);
        check_ui_str("status_off", s);

        oh_mode = OH_HIGH_80C; gate_valid = 1u; gate_high = 1u;
        status_text(s, (uint32_t)sizeof(s));
        check("status active", strcmp(s, "80C ACTIVE SZ:43C M:41C") == 0);
        check_ui_str("status_active", s);

        gate_high = 0u;
        status_text(s, (uint32_t)sizeof(s));
        check("status std stock", strcmp(s, "Std STOCK  SZ:43C M:41C") == 0);
        check_ui_str("status_std_stock", s);

        oh_mode = OH_ALL_80C; gate_high = 0u;
        status_text(s, (uint32_t)sizeof(s));
        check("status mode2 active", strcmp(s, "80C ACTIVE SZ:43C M:41C") == 0);
        check_ui_str("status_mode2", s);

        sz_valid = 1u; sz_c = -120; main_valid = 1u; main_c = 250;
        status_text(s, (uint32_t)sizeof(s));
        check("status extreme clamp", strcmp(s, "80C ACTIVE SZ:-99C M:199C") == 0);
        check_ui_str("status_extreme", s);

        batt_valid = 1u; batt_c = 32; batt_oh = 0u; save_err = 0u;
        guard_text(s, (uint32_t)sizeof(s));
        check("guard normal", strcmp(s, "Bat:32C (70C guard on)") == 0);
        check_ui_str("guard_normal", s);

        batt_valid = 0u;
        guard_text(s, (uint32_t)sizeof(s));
        check("guard invalid batt", strcmp(s, "Bat:--C (70C guard on)") == 0);
        check_ui_str("guard_invalid", s);

        batt_valid = 1u; batt_c = 71; batt_oh = 1u;
        guard_text(s, (uint32_t)sizeof(s));
        check("guard overheat", strcmp(s, "Bat:71C OVERHEAT GUARD!") == 0);
        check_ui_str("guard_overheat", s);

        batt_oh = 0u; save_err = 1u; batt_c = 105;
        guard_text(s, (uint32_t)sizeof(s));
        check("guard save_err", strcmp(s, "Bat:105C (70C on, no save)") == 0);
        check_ui_str("guard_save_err", s);
    }

    /* 5. Sanity checks & DRAM PA translation */
    check("sanity cd ok",   sanity_countdown_ok(30u) && sanity_countdown_ok(1u) && sanity_countdown_ok(300u));
    check("sanity cd bad",  !sanity_countdown_ok(0u) && !sanity_countdown_ok(301u));
    check("sanity stock",   sanity_slots_ok(k_stock_snor));
    check("sanity mode2",   sanity_slots_ok(k_mode2_all_want));
    {
        uint32_t bad[ZF_OH_SLOT_COUNT];
        memcpy(bad, k_stock_snor, sizeof(bad));
        bad[ZF_OH_SLOT_MAIN_ACTIVE] = 49u;
        check("sanity main low", !sanity_slots_ok(bad));
        bad[ZF_OH_SLOT_MAIN_ACTIVE] = 135u;
        bad[ZF_OH_SLOT_SZ_L4_PHOTO] = 0x01ffu;
        check("sanity sz low", !sanity_slots_ok(bad));
    }
    {
        uint64_t pa = 0u;
        check("dram pa valid",    valid_dram_pa(UINT64_C(0x0a012cc000), UINT64_C(0x412cc014), &pa) && pa == UINT64_C(0x0a012cc014));
        check("dram pa fault",    !valid_dram_pa(UINT64_C(0x0a012cc001), UINT64_C(0x412cc000), &pa));
        check("dram pa max",      !valid_dram_pa(UINT64_MAX, UINT64_C(0x412cc000), &pa));
        check("dram pa low oob",  !valid_dram_pa(UINT64_C(0x00412cc000), UINT64_C(0x412cc000), &pa));
        check("dram pa high oob", !valid_dram_pa(UINT64_C(0x0a3ffff000), UINT64_C(0x412cc000), &pa));
    }

    /* 6. End-to-end state machine: early boot -> Mode 1 Std/High -> Mode 2 Std/High -> Mode 0 -> restart -> STOP */
    {
        mock_env_init();
        zf_overheat_test_reset();

        /* 6a. Early boot: params_loaded == 0 -> stays in "Waiting for TEMPSRV...", no fault, no writes */
        g_env.params_loaded = 0u;
        g_env.dsid_1bea = 1u; /* High */
        g_env.time_ms = 100u;
        mock_step_until_idle(200u, FX_EVENT_INIT);
        check("early boot no fault",      preflight_err == 0u && tempsrv_ready == 0u);
        check("early boot status",        strcmp(g_env.ui_status, "Waiting for TEMPSRV...") == 0);
        check("early boot zero writes",   g_env.thresh_writes == 0u && g_env.text_writes == 0u);

        /* 6b. Next 500 ms tick: TEMPSRV finishes loading factory params (params_loaded = 1) */
        g_env.params_loaded = 1u;
        g_env.time_ms = 700u;
        mock_step_until_idle(300u, FX_EVENT_TICK);
        check("loaded ready",             tempsrv_ready == 1u && snap_ready == 1u && preflight_err == 0u);
        check("backup hdr written last",  g_env.hdr_written_before_slots == 0u);
        check("mode1+High exact 13",      dram_slots_match(k_mode1_high_want));
        check("mode1+High status",        strcmp(g_env.ui_status, "80C ACTIVE SZ:43C M:41C") == 0);
        check("zero text/icache ops",     g_env.text_writes == 0u && g_env.icache_syncs == 0u && g_env.dcache_cleans > 0u);

        /* 6c. Steady-state 500 ms tick: ZERO redundant threshold writes */
        uint32_t writes_before = g_env.thresh_writes;
        g_env.time_ms = 1300u;
        mock_step_until_idle(200u, FX_EVENT_TICK);
        check("steady state 0 writes",    g_env.thresh_writes == writes_before);

        /* 6d. Nikon Setup Menu toggled High -> Standard (Mode 1 + Std => restores all 13 stock) */
        g_env.dsid_1bea = 0u;
        g_env.time_ms = 1900u;
        mock_step_until_idle(200u, FX_EVENT_TICK);
        check("mode1+Std restores stock", dram_slots_match(k_stock_snor));
        check("mode1+Std status",         strcmp(g_env.ui_status, "Std STOCK  SZ:43C M:41C") == 0);

        /* 6e. Switch UI Mode 1 -> Mode 2 (All: 80C Limit) while Nikon Setup Menu == Standard */
        g_env.has_event = 1;
        g_env.next_event = (FxUiEvent){ .event = FX_INPUT_CHANGE, .control = UI_MODE_ID, .value = OH_ALL_80C };
        g_env.time_ms = 2000u;
        mock_step_until_idle(200u, FX_EVENT_TICK);
        check("mode2+Std exact 13",       dram_slots_match(k_mode2_all_want));
        check("mode2+Std status",         strcmp(g_env.ui_status, "80C ACTIVE SZ:43C M:41C") == 0);

        /* 6f. Nikon Setup Menu toggled Standard -> High while in Mode 2 (stays all 13 at 80C) */
        g_env.dsid_1bea = 1u;
        g_env.time_ms = 2600u;
        mock_step_until_idle(200u, FX_EVENT_TICK);
        check("mode2+High exact 13",      dram_slots_match(k_mode2_all_want));

        /* 6g. Switch UI Mode 2 -> Mode 0 (Off (Stock)) -> restores all 13 stock */
        g_env.has_event = 1;
        g_env.next_event = (FxUiEvent){ .event = FX_INPUT_CHANGE, .control = UI_MODE_ID, .value = OH_OFF };
        g_env.time_ms = 2700u;
        mock_step_until_idle(200u, FX_EVENT_TICK);
        check("mode0 restores stock",     dram_slots_match(k_stock_snor));
        check("mode0 status",             strcmp(g_env.ui_status, "Stock OFF  SZ:43C M:41C") == 0);

        /* 6h. Re-activate Mode 2, then simulate module restart WITHOUT power-off:
         * DRAM still has 80C values in 0x0A02F74B38 and "ZOH8"+13 snapshot in 0x412CC000. */
        g_env.has_event = 1;
        g_env.next_event = (FxUiEvent){ .event = FX_INPUT_CHANGE, .control = UI_MODE_ID, .value = OH_ALL_80C };
        g_env.time_ms = 2800u;
        mock_step_until_idle(200u, FX_EVENT_TICK);
        check("pre-restart mode2 live",   dram_slots_match(k_mode2_all_want));

        /* Restart module (reset module globals, keep DRAM + backup page intact) */
        zf_overheat_test_reset();
        memset(&g_env.ex, 0, sizeof(g_env.ex));
        g_env.last_seq = 0u;
        g_env.time_ms = 3400u;
        mock_step_until_idle(300u, FX_EVENT_INIT);
        check("restart restores mode2",   oh_mode == OH_ALL_80C && snap_ready == 1u && tempsrv_ready == 1u);
        check("restart keeps true stock", memcmp(factory_snap, k_stock_snor, sizeof(k_stock_snor)) == 0);
        check("restart keeps mode2 live", dram_slots_match(k_mode2_all_want));

        /* 6i. FX_EVENT_STOP restores true factory values (NOT the 80C values!) */
        g_env.time_ms = 3500u;
        mock_step_until_idle(200u, FX_EVENT_STOP);
        check("stop stage disabled",      stage == ST_DISABLED);
        check("stop restores true stock", dram_slots_match(k_stock_snor));
        check("end-to-end 0 text writes", g_env.text_writes == 0u && g_env.icache_syncs == 0u);
    }

    /* 7. Alignment & layout invariants */
    check("backup va",      ZF_OH_BACKUP_VA == UINT64_C(0x412cc000));
    check("thresh va",      ZF_OH_THRESH_VA == UINT64_C(0x0a02f74b38));
    check("slot count",     ZF_OH_SLOT_COUNT == 13u);
    check("addrs aligned",  (ZF_OH_PARAMS_LOADED_VA & 3u) == 0u &&
                            (ZF_OH_THRESH_VA & 3u) == 0u &&
                            (ZF_OH_DSID_1BEA_VA & 3u) == 0u &&
                            (ZF_OH_SZ_AVG_WORD_VA & 3u) == 0u &&
                            (ZF_OH_MAIN_AVG_WORD_VA & 3u) == 0u &&
                            (ZF_OH_MAIN_LUT_VA & 3u) == 0u &&
                            (ZF_OH_BATT_TEMP_VA & 3u) == 0u &&
                            (ZF_OH_BATT_FLAGS_VA & 3u) == 0u);
    for (uint32_t i = 0u; i < ZF_OH_SLOT_COUNT; ++i) {
        if ((zf_oh_slots[i].offset & 3u) != 0u || zf_oh_slots[i].offset >= 37u * 4u) {
            check("slot offset valid", 0);
        }
    }
    check("all 13 slot offsets aligned", 1);

    printf("%s (%d failures)\n", fails ? "FAIL" : "PASS", fails);
    return fails != 0;
}
