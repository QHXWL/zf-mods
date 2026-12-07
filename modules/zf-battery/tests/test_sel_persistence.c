/* .SEL persistence scenarios for zf-battery.  Reuses the full battery fixture (simulated firmware + services) and
 * replaces its main. */
#define main zf_battery_fixture_main
#include "test_battery_module.c"
#undef main

static void toggle(uint64_t t, uint32_t on) {
    sim_ui_event = (FxUiEvent){ .serial = t, .control = UI_ENABLE_ID, .event = FX_INPUT_CHANGE, .value = on };
    sim_has_ui_event = 1;
    pump_until_idle(t, FX_EVENT_TICK);
    pump_until_idle(t + 200u, FX_EVENT_TICK);
    assert(!sim_has_ui_event);
}

static void boot(void) {
    reset_all();
    pump_until_idle(0u, FX_EVENT_INIT);
    pump_until_idle(200u, FX_EVENT_TICK);
}

static int status_is(const char *t) { return strcmp(sim_controls[UI_STATUS_ID].text, t) == 0; }
static int status_ends(const char *t) {
    size_t a = strlen(sim_controls[UI_STATUS_ID].text), b = strlen(t);
    return a >= b && strcmp(sim_controls[UI_STATUS_ID].text + a - b, t) == 0;
}

int main(void) {
    /* A. no .SEL -> default unchanged (on), HUD drawn, no file */
    card_reset();
    boot();
    assert(enabled == 1u && sel_have == 0u && sim_controls[UI_ENABLE_ID].value == 1u && card_count() == 0u);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "87") == 0);
    assert(!strstr(sim_controls[UI_STATUS_ID].text, "save"));

    /* B. .SEL on=0 -> restored before the first menu publish and the first poll: no HUD work at all */
    card_reset();
    card_put("zfbt0000.sel", "zf-battery x=1 on=0\n");
    boot();
    assert(sel_have == 1u && enabled == 0u && sel.seq == 1u);
    assert(sim_controls[UI_ENABLE_ID].value == 0u && status_is("Disabled"));
    assert(hud_visible == 0u && sim_ui_calls[FN_SURFACE_RENDER] == 0u && sim_ui_calls[FN_INIT_TEXT_OBJ] == 0u);

    /* C. user change -> new file with the next sequence, "(saved)", HUD comes up */
    toggle(400u, 1u);
    assert(enabled == 1u && card_text("zfbt0001.sel") && strcmp(card_text("zfbt0001.sel"), "zf-battery on=1\n") == 0);
    assert(sel.seq == 2u && sel.save_state == ZF_SEL_SAVED && card_open_count() == 0u);
    pump_until_idle(800u, FX_EVENT_TICK);
    assert(hud_visible == 1u && status_ends(" (saved)"));
    toggle(1000u, 0u);
    assert(strcmp(card_text("zfbt0002.sel"), "zf-battery on=0\n") == 0 && status_is("Disabled (saved)"));

    /* D. module restart: no RAM session value exists for this module -> the newest file applies */
    boot();
    assert(enabled == 0u && sel.seq == 3u && sim_controls[UI_ENABLE_ID].value == 0u);

    /* E. many files -> newest wins, next save = newest + 1 */
    card_reset();
    for (uint32_t k = 0u; k <= 0x1fu; ++k) {
        char nm[16];
        snprintf(nm, sizeof(nm), "zfbt%04x.sel", k);
        card_put(nm, k == 0x1fu ? "zf-battery on=0\n" : "zf-battery on=1\n");
    }
    boot();
    assert(enabled == 0u && sel.seq == 0x20u && card_probe_opens <= 16u);
    toggle(400u, 1u);
    assert(strcmp(card_text("zfbt0020.sel"), "zf-battery on=1\n") == 0);

    /* F. save error (create refused) -> "(save err)", switch still applied */
    card_reset();
    boot();
    card_fail_create = 1;
    toggle(400u, 0u);
    assert(enabled == 0u && sel.save_state == ZF_SEL_SAVE_ERR && card_count() == 0u && status_is("Disabled (save err)"));
    card_fail_create = 0;

    /* G. no card at start -> default; save fails; card inserted -> saved as zfbt0000 */
    card_reset();
    card_present = 0;
    boot();
    assert(enabled == 1u && sel.files_h == 0u);
    toggle(400u, 0u);
    assert(status_is("Disabled (save err)"));
    card_present = 1;
    toggle(800u, 1u);
    toggle(1200u, 0u);
    assert(strcmp(card_text("zfbt0000.sel"), "zf-battery on=1\n") == 0 && strcmp(card_text("zfbt0001.sel"), "zf-battery on=0\n") == 0);
    assert(status_is("Disabled (saved)"));

    /* H. STOP during idle still restores the port hook (save path does not interfere) */
    pump_until_idle(2000u, FX_EVENT_STOP);
    pump_until_idle(2200u, FX_EVENT_TICK);
    assert(stage == ST_STOPPED && port_hook_installed == 0u);
    printf("PASS zf-battery .SEL persistence\n");
    return 0;
}
