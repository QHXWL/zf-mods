#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "module.c"
#include "zf_sel_card_mock.h"

/* Simulated EL1 addresses inside ZF_RAM_VALID_MIN .. ZF_RAM_VALID_MAX */
#define SIM_VIEW_ADDR         UINT64_C(0x0a03380000)
#define SIM_PAGE_VEC_ADDR     UINT64_C(0x0a03401d00)
#define SIM_PAGE_ITEMS_ADDR   UINT64_C(0x0a03401d40)
#define SIM_STACK_PAGE_ADDR   UINT64_C(0x0a03401e00)
#define SIM_APPLV_PAGE_ADDR   UINT64_C(0x0a03402000)
#define SIM_SURFACE_LCD_ADDR  ZF_APPLV_LCD_SURFACE_ADDR
#define SIM_SURFACE_EVF_ADDR  ZF_APPLV_EVF_SURFACE_ADDR
#define SIM_SURFACE_HDMI_ADDR ZF_APPLV_HDMI_SURFACE_ADDR
#define SIM_POOL_ADDR         UINT64_C(0x0a05000000)
#define SIM_POOL_PTRS_ADDR    UINT64_C(0x0a05001000)
#define SIM_BARS_OBJ_ADDR     UINT64_C(0x0a05010000)
#define SIM_PD_OBJ_ADDR       UINT64_C(0x0a05010100)
#define SIM_CONT_OBJ_ADDR     UINT64_C(0x0a05010200)
#define SIM_OUR_OBJ_ADDR      UINT64_C(0x0a05020000)
#define SIM_EL1_SCRATCH_ADDR  UINT64_C(0x0a06000000)

#define HANDLE_RAM            UINT64_C(0x100)
#define HANDLE_MEM            UINT64_C(0x200)
#define HANDLE_TASKS          UINT64_C(0x300)
#define HANDLE_EL1_BUF        UINT64_C(0x400)
#define HANDLE_FN_BASE        UINT64_C(0x500)
#define HANDLE_TRANS          UINT64_C(0x600)
#define HANDLE_MACH           UINT64_C(0x700)
#define HANDLE_CAVE           UINT64_C(0x800)
#define SIM_CAVE_PA           UINT64_C(0x0a1127c000)

static FxServiceExchange exchange;
static FxServiceModule api;

/* Simulated firmware state */
static uint32_t sim_battery_samples[2] = { 87u, 87u };
static uint32_t sim_sample_toggle;
static uint32_t sim_view_id = ZF_SHOOTING_VIEW_ID;
static uint32_t sim_view_state = ZF_SHOOTING_VIEW_ACTIVE;
static uint64_t sim_view_ptr = SIM_VIEW_ADDR;
static uint32_t sim_layout_mode = ZF_APPLV_LAYOUT_NORMAL;
static uint32_t sim_applv_state;
static uint64_t sim_page_vec_ptr = SIM_PAGE_VEC_ADDR;
static uint32_t sim_page_stack_count = 1u;
static uint16_t sim_top_page_group = ZF_LIVEVIEW_PAGE_GROUP;
static uint16_t sim_top_page_id = ZF_LIVEVIEW_PAGE_ID;
static uint64_t sim_top_page_modal;
static uint64_t sim_top_page_overlay_surf;
static uint32_t sim_slab_reused_by_menu;
static uint64_t sim_applv_page_ptr = SIM_APPLV_PAGE_ADDR;
static uint64_t sim_page_default_surf = SIM_SURFACE_LCD_ADDR;
static uint64_t sim_slot_1199_ptr;
static uint8_t  sim_evf_byte;
static uint8_t  sim_output_byte;
static uint8_t  sim_neighbors[ZF_NEIGHBOR_GROUP_COUNT][4u * ZF_BATTERY_SUB_STRIDE];
static uint8_t  sim_widgets[ZF_BATTERY_WIDGET_COUNT][ZF_BATTERY_WIDGET_STRIDE];
static uint8_t  sim_bars_obj[104];
static uint8_t  sim_pd_obj[72];
static uint8_t  sim_cont_obj[104];
static uint8_t  sim_our_obj[280];
static uint8_t  sim_el1_scratch[EL1_SCRATCH_BYTES];
static uint8_t  sim_letterbox_shadow[ZF_OSD_LETTERBOX_BYTES];
static uint8_t  sim_c9b0_movie;
static uint8_t  sim_c9b0_exp_mode = ZF_EXP_MODE_M;
static uint8_t  sim_state3_rec_flag;
static uint8_t  sim_d068[0x33cu];
static uint32_t sim_offscreen_has_our_glyphs;
static uint32_t sim_hw_osd_has_our_glyphs;
static uint64_t sim_last_redraw_arg;

static uint32_t sim_label_len;
static uint32_t sim_label_font;
static uint64_t sim_label_buf_ptr = ZF_HUD_LABEL_EXPECTED_BUF;
static char     sim_label_chars[52];

/* Pending simulated UI task */
static uint64_t sim_task_ticket;
static uint32_t sim_task_pending;
static uint32_t sim_task_busy_polls_left;
static uint64_t sim_task_ret;
static uint32_t sim_ui_calls[FN_COUNT];
static uint16_t sim_last_bounds[4];
static uint32_t sim_last_fg_mode;
static uint32_t sim_last_fg_color;
static uint32_t sim_last_outline_mode;
static uint32_t sim_last_outline_color;
static uint32_t sim_last_h_align;
static uint32_t sim_last_v_align;
static uint32_t sim_last_visible;
static uint64_t sim_last_parent;
static uint64_t sim_last_dirty_target;
static uint64_t sim_last_committed_surface;
static uint32_t sim_last_present_plane_mask;
static uint32_t sim_last_present_surf_mask;
static uint32_t sim_obj_dirty_count;
static uint32_t sim_surf_dirty_count;

/* Queued UI input event */
static int         sim_has_ui_event;
static FxUiEvent   sim_ui_event;
static FxUiControl sim_controls[4];

/* Pre-render port hook & fault-injection state */
static int         sim_enable_port_hook;
static uint64_t    sim_prerender_port = ZF_GUI_PRERENDER_STOCK_FN;
static uint8_t     sim_cave_mem[ZF_BATTERY_CAVE_BYTES];
static uint32_t    sim_cave_upload_count;
static uint32_t    sim_port_restore_count;
static int         sim_fail_port_restore_left;
static int         sim_fail_ram_addr_once_active;
static uint64_t    sim_fail_ram_addr_once;
static int         sim_fail_ui_fn_once;        /* fn_idx + 1 to fail on FX_TASK_POST */
static int         sim_fail_mem_read_once;
static int         sim_fail_ui_put_once;
static int         sim_fail_mailbox_disarm_once;
static int         sim_record_port_restored_before_hide;
static int         sim_saw_hide_while_port_hooked;

static void put_u16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)((v >> 8) & 0xffu);
}

static void put_u32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xffu);
    p[1] = (uint8_t)((v >> 8) & 0xffu);
    p[2] = (uint8_t)((v >> 16) & 0xffu);
    p[3] = (uint8_t)((v >> 24) & 0xffu);
}

static void put_u64(uint8_t *p, uint64_t v) {
    put_u32(p, (uint32_t)(v & 0xffffffffu));
    put_u32(p + 4u, (uint32_t)(v >> 32));
}

/* Deterministic simulated iType stroked pixel width matching Zf family 21 @ 80% + 4 px stroke:
 *   28 px (0x4AD): 12 px/digit + 4 px stroke -> 1d=16, 2d=28, 3d=40
 *   36 px (0x4A4): 16 px/digit + 4 px stroke -> 1d=20, 2d=36, 3d=52
 *   22 px (0x4B6): 10 px/digit + 4 px stroke -> 1d=14, 2d=24, 3d=34
 *   20 px (0x4B9):  9 px/digit + 4 px stroke -> 1d=13, 2d=22, 3d=31
 *   18 px (0x4BC):  9 px/digit + 4 px stroke -> 1d=13, 2d=22, 3d=31
 *   16 px (0x4BF):  8 px/digit + 4 px stroke -> 1d=12, 2d=20, 3d=28
 */
static uint16_t sim_stroked_width(uint32_t font_id, uint32_t digits) {
    uint32_t adv = (font_id == ZF_FONT_NUM_36_LEFT) ? 16u :
                   (font_id == ZF_FONT_NUM_22_LEFT) ? 10u :
                   (font_id == ZF_FONT_NUM_20_LEFT) ? 9u  :
                   (font_id == ZF_FONT_NUM_18_LEFT) ? 9u  :
                   (font_id == ZF_FONT_NUM_16_LEFT) ? 8u  : 12u;
    return (uint16_t)(digits * adv + 4u);
}

static uint16_t sim_stroked_height(uint32_t font_id) {
    uint32_t h = (font_id == ZF_FONT_NUM_36_LEFT) ? 36u :
                 (font_id == ZF_FONT_NUM_22_LEFT) ? 22u :
                 (font_id == ZF_FONT_NUM_20_LEFT) ? 20u :
                 (font_id == ZF_FONT_NUM_18_LEFT) ? 18u :
                 (font_id == ZF_FONT_NUM_16_LEFT) ? 16u : 28u;
    return (uint16_t)(h + 4u);
}

static void configure_active_widget(uint32_t w_idx, uint32_t bar_icon_id,
                                    uint16_t cont_x0, uint16_t cont_x1,
                                    uint16_t bars_x0, uint16_t y0, uint16_t bars_x1, uint16_t y1,
                                    uint64_t page_surf, uint8_t evf_byte, uint8_t output_byte) {
    memset(sim_widgets, 0, sizeof(sim_widgets));
    memset(sim_bars_obj, 0, sizeof(sim_bars_obj));
    memset(sim_pd_obj, 0, sizeof(sim_pd_obj));
    memset(sim_cont_obj, 0, sizeof(sim_cont_obj));
    sim_page_default_surf = page_surf;
    sim_evf_byte = evf_byte;
    sim_output_byte = output_byte;

    uint8_t *w = sim_widgets[w_idx];
    uint8_t *sub0 = w + 0u * ZF_BATTERY_SUB_STRIDE;
    uint8_t *sub2 = w + 2u * ZF_BATTERY_SUB_STRIDE;
    sub0[ZF_SUB_ACTIVE_OFF] = 1u;
    sub2[ZF_SUB_ACTIVE_OFF] = 1u;
    put_u64(sub0 + ZF_SUB_OBJECT_PTR_OFF, SIM_CONT_OBJ_ADDR);
    put_u64(sub2 + ZF_SUB_OBJECT_PTR_OFF, SIM_BARS_OBJ_ADDR);
    uint32_t roff = (evf_byte != 0u || page_surf == SIM_SURFACE_EVF_ADDR || output_byte >= 2u)
                    ? ZF_SUB_RECT_EVF_OFF : ZF_SUB_RECT_LCD_HDMI_OFF;
    put_u16(sub0 + roff + 0u, cont_x0);
    put_u16(sub0 + roff + 2u, y0);
    put_u16(sub0 + roff + 4u, cont_x1);
    put_u16(sub0 + roff + 6u, y1);

    put_u16(sim_bars_obj + ZF_OBJ_TYPE_OFF, 4u);
    put_u32(sim_bars_obj + ZF_OBJ_ASSET_ID_OFF, bar_icon_id);
    put_u16(sim_bars_obj + ZF_OBJ_RECT_OFF + 0u, bars_x0);
    put_u16(sim_bars_obj + ZF_OBJ_RECT_OFF + 2u, y0);
    put_u16(sim_bars_obj + ZF_OBJ_RECT_OFF + 4u, bars_x1);
    put_u16(sim_bars_obj + ZF_OBJ_RECT_OFF + 6u, y1);
    sim_bars_obj[ZF_OBJ_VISIBLE_OFF] = 1u;
    put_u64(sim_bars_obj + ZF_OBJ_PARENT_OFF, SIM_CONT_OBJ_ADDR);

    /* Simulate real Zf hardware 0x4042D2C8 behavior: sub0->parent is ALWAYS reset to
     * SIM_SURFACE_LCD_ADDR (0x0A0341D808) after 0x4042CF30 even when EVF is active!
     */
    put_u16(sim_cont_obj + ZF_OBJ_TYPE_OFF, 13u);
    put_u16(sim_cont_obj + ZF_OBJ_RECT_OFF + 0u, cont_x0);
    put_u16(sim_cont_obj + ZF_OBJ_RECT_OFF + 2u, y0);
    put_u16(sim_cont_obj + ZF_OBJ_RECT_OFF + 4u, cont_x1);
    put_u16(sim_cont_obj + ZF_OBJ_RECT_OFF + 6u, y1);
    sim_cont_obj[ZF_OBJ_VISIBLE_OFF] = 1u;
    put_u64(sim_cont_obj + ZF_OBJ_PARENT_OFF, SIM_SURFACE_LCD_ADDR);
}

/* Simulate real Zf hardware dual-rect state where sub0 holds BOTH LCD (+4) and EVF (+20)
 * rects simultaneously, while 0x4042D2C4/0x4042D2C8 reset *0x0A0341D3D9=0 and
 * sub0->parent=0x0A0341D808, and Dual-Display Pass 1 left 720x480 coords in sub0->rect!
 */
static void configure_dual_lcd_evf_hardware_widget(
    uint32_t w_idx, uint32_t bar_icon_id,
    uint16_t lcd_x0, uint16_t lcd_y0, uint16_t lcd_x1, uint16_t lcd_y1,
    uint16_t evf_x0, uint16_t evf_y0, uint16_t evf_x1, uint16_t evf_y1,
    uint8_t evf_active) {
    memset(sim_widgets, 0, sizeof(sim_widgets));
    memset(sim_bars_obj, 0, sizeof(sim_bars_obj));
    memset(sim_pd_obj, 0, sizeof(sim_pd_obj));
    memset(sim_cont_obj, 0, sizeof(sim_cont_obj));
    sim_evf_byte = evf_active;
    sim_output_byte = 0u; /* Reset by 0x4044CA94 / 0x4042D2C4! */
    sim_page_default_surf = evf_active ? SIM_SURFACE_EVF_ADDR : SIM_SURFACE_LCD_ADDR;

    uint8_t *w = sim_widgets[w_idx];
    uint8_t *sub0 = w + 0u * ZF_BATTERY_SUB_STRIDE;
    uint8_t *sub2 = w + 2u * ZF_BATTERY_SUB_STRIDE;
    sub0[ZF_SUB_ACTIVE_OFF] = 1u;
    sub2[ZF_SUB_ACTIVE_OFF] = 1u;
    put_u64(sub0 + ZF_SUB_OBJECT_PTR_OFF, SIM_CONT_OBJ_ADDR);
    put_u64(sub2 + ZF_SUB_OBJECT_PTR_OFF, SIM_BARS_OBJ_ADDR);
    put_u16(sub0 + ZF_SUB_RECT_LCD_HDMI_OFF + 0u, lcd_x0);
    put_u16(sub0 + ZF_SUB_RECT_LCD_HDMI_OFF + 2u, lcd_y0);
    put_u16(sub0 + ZF_SUB_RECT_LCD_HDMI_OFF + 4u, lcd_x1);
    put_u16(sub0 + ZF_SUB_RECT_LCD_HDMI_OFF + 6u, lcd_y1);
    put_u16(sub0 + ZF_SUB_RECT_EVF_OFF + 0u, evf_x0);
    put_u16(sub0 + ZF_SUB_RECT_EVF_OFF + 2u, evf_y0);
    put_u16(sub0 + ZF_SUB_RECT_EVF_OFF + 4u, evf_x1);
    put_u16(sub0 + ZF_SUB_RECT_EVF_OFF + 6u, evf_y1);

    /* sub2->rect is (0,0,0,0) on Zf C3.01 hardware */
    put_u16(sim_bars_obj + ZF_OBJ_TYPE_OFF, 4u);
    put_u32(sim_bars_obj + ZF_OBJ_ASSET_ID_OFF, bar_icon_id);
    sim_bars_obj[ZF_OBJ_VISIBLE_OFF] = 1u;
    put_u64(sim_bars_obj + ZF_OBJ_PARENT_OFF, SIM_CONT_OBJ_ADDR);

    /* Intentionally put stale LCD rect + LCD parent in sim_cont_obj to prove EVF reads sub0+0x14! */
    put_u16(sim_cont_obj + ZF_OBJ_TYPE_OFF, 13u);
    put_u16(sim_cont_obj + ZF_OBJ_RECT_OFF + 0u, lcd_x0);
    put_u16(sim_cont_obj + ZF_OBJ_RECT_OFF + 2u, lcd_y0);
    put_u16(sim_cont_obj + ZF_OBJ_RECT_OFF + 4u, lcd_x1);
    put_u16(sim_cont_obj + ZF_OBJ_RECT_OFF + 6u, lcd_y1);
    sim_cont_obj[ZF_OBJ_VISIBLE_OFF] = 1u;
    put_u64(sim_cont_obj + ZF_OBJ_PARENT_OFF, SIM_SURFACE_LCD_ADDR);
}

static void configure_usb_pd_sub4(uint32_t w_idx, uint16_t px0, uint16_t py0, uint16_t px1, uint16_t py1) {
    uint8_t *sub4 = sim_widgets[w_idx] + 4u * ZF_BATTERY_SUB_STRIDE;
    sub4[ZF_SUB_ACTIVE_OFF] = 1u;
    put_u64(sub4 + ZF_SUB_OBJECT_PTR_OFF, SIM_PD_OBJ_ADDR);
    put_u16(sim_pd_obj + ZF_OBJ_TYPE_OFF, 4u);
    put_u16(sim_pd_obj + ZF_OBJ_RECT_OFF + 0u, px0);
    put_u16(sim_pd_obj + ZF_OBJ_RECT_OFF + 2u, py0);
    put_u16(sim_pd_obj + ZF_OBJ_RECT_OFF + 4u, px1);
    put_u16(sim_pd_obj + ZF_OBJ_RECT_OFF + 6u, py1);
    sim_pd_obj[ZF_OBJ_VISIBLE_OFF] = 1u;
}

static void clear_sim_neighbors(void) {
    memset(sim_neighbors, 0, sizeof(sim_neighbors));
}

static void configure_sim_neighbor_sub(uint32_t group_idx, uint32_t sub_idx, uint8_t active,
                                       uint16_t lx0, uint16_t ly0, uint16_t lx1, uint16_t ly1,
                                       uint16_t ex0, uint16_t ey0, uint16_t ex1, uint16_t ey1) {
    assert(group_idx < ZF_NEIGHBOR_GROUP_COUNT);
    assert(sub_idx < NEIGHBOR_GROUPS[group_idx].sub_count);
    uint8_t *sub = sim_neighbors[group_idx] + sub_idx * ZF_BATTERY_SUB_STRIDE;
    sub[ZF_SUB_ACTIVE_OFF] = active;
    put_u16(sub + ZF_SUB_RECT_LCD_HDMI_OFF + 0u, lx0);
    put_u16(sub + ZF_SUB_RECT_LCD_HDMI_OFF + 2u, ly0);
    put_u16(sub + ZF_SUB_RECT_LCD_HDMI_OFF + 4u, lx1);
    put_u16(sub + ZF_SUB_RECT_LCD_HDMI_OFF + 6u, ly1);
    put_u16(sub + ZF_SUB_RECT_EVF_OFF + 0u, ex0);
    put_u16(sub + ZF_SUB_RECT_EVF_OFF + 2u, ey0);
    put_u16(sub + ZF_SUB_RECT_EVF_OFF + 4u, ex1);
    put_u16(sub + ZF_SUB_RECT_EVF_OFF + 6u, ey1);
}

static void reset_all(void) {
    memset(&client, 0, sizeof(client));
    stage = 0u;
    startup_done = 0u;
    stopping = 0u;
    stop_hide_attempted = 0u;
    enabled = 1u;
    memset(&sel, 0, sizeof(sel));
    sel_have = 0u;
    sel_save_pending = 0u;
    ui_available = 0u;
    ui_capabilities = 0u;
    ram_handle = mem_handle = tasks_handle = trans_handle = mach_handle = cave_handle = 0u;
    el1_buf_handle = el1_buf_addr = pa_cave = 0u;
    port_hook_installed = 0u;
    restore_port_tries = 0u;
    restore_next_stage = 0u;
    mailbox_armed_val = mailbox_target_val = 0u;
    anchor_armed_val = anchor_target_val = 0u;
    mailbox_next_stage = 0u;
    memset(fn_handles, 0, sizeof(fn_handles));
    fn_cursor = 0u;
    next_sample_ms = next_poll_ms = 0u;
    sample_first = 0u;
    battery_pct = BATTERY_UNKNOWN;
    lv_clean_stack = lv_verified = slot_verified = hide_check_only = 0u;
    icon_found = 0u;
    conn_obs_until_ms = 0u;
    conn_obs_eff_out = 0u;
    conn_obs_movie_mode = 0u;
    conn_obs_is_portrait = 0u;
    memset(conn_obs_rect, 0, sizeof(conn_obs_rect));
    owned_pool = owned_obj = owned_label_buf = 0u;
    owned_surf_mask = 0u;
    owned_font = 0u;
    memset(owned_text, 0, sizeof(owned_text));
    owned_text_len = 0u;
    hud_visible = 0u;
    applied_surface = 0u;
    memset(applied_rect, 0, sizeof(applied_rect));
    applied_palette = 0u;
    applied_osd_sig = 0u;
    memset(canvas_painted, 0, sizeof(canvas_painted));
    memset(measure_cache, 0, sizeof(measure_cache));
    measure_cache_cursor = 0u;
    pending_apply = 0u;
    ui_op_count = ui_op_index = 0u;
    ui_ticket = 0u;
    memset(last_status_value, 0, sizeof(last_status_value));
    last_live_widget_id = 0u;
    last_live_x = last_live_y = last_live_w = 0u;
    sim_enable_port_hook = 0;
    sim_prerender_port = ZF_GUI_PRERENDER_STOCK_FN;
    memset(sim_cave_mem, 0, sizeof(sim_cave_mem));
    sim_cave_upload_count = 0u;
    sim_port_restore_count = 0u;
    sim_fail_port_restore_left = 0;
    sim_fail_ram_addr_once_active = 0;
    sim_fail_ram_addr_once = 0u;
    sim_fail_ui_fn_once = 0;
    sim_fail_mem_read_once = 0;
    sim_fail_ui_put_once = 0;
    sim_fail_mailbox_disarm_once = 0;
    sim_record_port_restored_before_hide = 0;
    sim_saw_hide_while_port_hooked = 0;

    sim_battery_samples[0] = sim_battery_samples[1] = 87u;
    sim_sample_toggle = 0u;
    sim_view_id = ZF_SHOOTING_VIEW_ID;
    sim_view_state = ZF_SHOOTING_VIEW_ACTIVE;
    sim_view_ptr = SIM_VIEW_ADDR;
    sim_layout_mode = ZF_APPLV_LAYOUT_NORMAL;
    sim_applv_state = 0u;
    sim_page_vec_ptr = SIM_PAGE_VEC_ADDR;
    sim_page_stack_count = 1u;
    sim_top_page_group = ZF_LIVEVIEW_PAGE_GROUP;
    sim_top_page_id = ZF_LIVEVIEW_PAGE_ID;
    sim_top_page_modal = 0u;
    sim_top_page_overlay_surf = 0u;
    sim_slab_reused_by_menu = 0u;
    sim_applv_page_ptr = SIM_APPLV_PAGE_ADDR;
    sim_page_default_surf = SIM_SURFACE_LCD_ADDR;
    sim_slot_1199_ptr = 0u;
    sim_evf_byte = 0u;
    sim_output_byte = 0u;
    sim_label_len = 0u;
    sim_label_font = 0u;
    sim_label_buf_ptr = ZF_HUD_LABEL_EXPECTED_BUF;
    memset(sim_label_chars, 0, sizeof(sim_label_chars));
    memset(sim_our_obj, 0, sizeof(sim_our_obj));
    memset(sim_el1_scratch, 0, sizeof(sim_el1_scratch));
    memset(sim_neighbors, 0, sizeof(sim_neighbors));
    memset(sim_letterbox_shadow, 0, sizeof(sim_letterbox_shadow));
    sim_c9b0_movie = 0u;
    sim_state3_rec_flag = 0u;
    memset(sim_d068, 0, sizeof(sim_d068));
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    sim_last_redraw_arg = 0xdeadbeefu;
    sim_task_ticket = 0u;
    sim_task_pending = 0u;
    sim_task_busy_polls_left = 0u;
    sim_task_ret = 0u;
    memset(sim_ui_calls, 0, sizeof(sim_ui_calls));
    memset(sim_last_bounds, 0, sizeof(sim_last_bounds));
    sim_last_fg_mode = sim_last_fg_color = 0u;
    sim_last_outline_mode = sim_last_outline_color = 0xdeadbeefu;
    sim_last_h_align = sim_last_v_align = sim_last_visible = 0u;
    sim_last_parent = sim_last_dirty_target = sim_last_committed_surface = 0u;
    sim_last_present_plane_mask = sim_last_present_surf_mask = 0u;
    sim_obj_dirty_count = sim_surf_dirty_count = 0u;
    sim_has_ui_event = 0;
    memset(sim_controls, 0, sizeof(sim_controls));

    /* Container is 628..716 (88 px), while visible sub2 battery icon is 664..716 (52 px)! */
    configure_active_widget(0u, 0x0971u, 628u, 716u, 664u, 394u, 716u, 426u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
}

static FxResult handle_ram_read(uint64_t addr, uint32_t bytes, uint8_t *out) {
    memset(out, 0, bytes);
    if (sim_fail_ram_addr_once_active && addr == sim_fail_ram_addr_once) {
        sim_fail_ram_addr_once_active = 0;
        return FX_STATE;
    }
    if (addr == ZF_BATTERY_PERCENT_ADDR && bytes == 4u) {
        uint32_t v = sim_battery_samples[sim_sample_toggle & 1u];
        ++sim_sample_toggle;
        put_u32(out, v);
        return FX_OK;
    }
    if (addr == ZF_CURRENT_VIEW_PTR_ADDR && bytes == 8u) {
        put_u64(out, sim_view_ptr);
        return FX_OK;
    }
    if (addr == SIM_VIEW_ADDR && bytes == 216u) {
        put_u32(out + ZF_VIEW_ID_OFFSET, sim_view_id);
        put_u32(out + ZF_VIEW_STATE_OFFSET, sim_view_state);
        return FX_OK;
    }
    if (addr == ZF_APPLV_LAYOUT_MODE_ADDR && bytes == 4u) {
        put_u32(out, sim_layout_mode);
        return FX_OK;
    }
    if (addr == ZF_APPLV_STATE_ADDR && bytes == 4u) {
        put_u32(out, sim_applv_state);
        return FX_OK;
    }
    if (addr == ZF_PAGE_STACK_VEC_ADDR && bytes == 8u) {
        put_u64(out, sim_page_vec_ptr);
        return FX_OK;
    }
    if (addr == SIM_PAGE_VEC_ADDR && bytes == 24u) {
        put_u32(out + ZF_PAGE_VEC_ELEM_SIZE_OFF, 8u);
        put_u32(out + 4u, 40u);
        put_u32(out + ZF_PAGE_VEC_COUNT_OFF, sim_page_stack_count);
        put_u64(out + ZF_PAGE_VEC_ITEMS_OFF, SIM_PAGE_ITEMS_ADDR);
        return FX_OK;
    }
    if (addr == SIM_PAGE_ITEMS_ADDR + (uint64_t)(sim_page_stack_count - 1u) * 8u && bytes == 8u) {
        put_u64(out, SIM_STACK_PAGE_ADDR);
        return FX_OK;
    }
    if (addr == SIM_STACK_PAGE_ADDR && bytes == 40u) {
        put_u16(out + ZF_PAGE_GROUP_OFF, sim_top_page_group);
        put_u16(out + ZF_PAGE_ID_OFF, sim_top_page_id);
        put_u64(out + ZF_PAGE_CHILD_MODAL_OFF, sim_top_page_modal);
        put_u64(out + ZF_PAGE_OVERLAY_SURF_OFF, sim_top_page_overlay_surf);
        return FX_OK;
    }
    if (addr == ZF_APPLV_PAGE_PTR_ADDR && bytes == 8u) {
        put_u64(out, sim_applv_page_ptr);
        return FX_OK;
    }
    if (addr == SIM_APPLV_PAGE_ADDR && bytes == 80u) {
        put_u64(out + ZF_APPLV_DEFAULT_SURF_OFF, sim_page_default_surf);
        put_u64(out + ZF_APPLV_POOL_PTR_OFF, SIM_POOL_ADDR);
        return FX_OK;
    }
    if (addr == SIM_POOL_ADDR && bytes == 24u) {
        put_u16(out + 0u, ZF_GUI_POOL_TOTAL_SLOTS);
        put_u16(out + 4u, ZF_GUI_POOL_GENERAL_SLOTS);
        put_u64(out + 8u, SIM_POOL_PTRS_ADDR);
        return FX_OK;
    }
    if (addr == SIM_POOL_PTRS_ADDR + (uint64_t)ZF_GUI_POOL_OUR_SLOT * 8u && bytes == 8u) {
        put_u64(out, sim_slot_1199_ptr);
        return FX_OK;
    }
    if (addr == SIM_OUR_OBJ_ADDR && bytes == 72u) {
        memcpy(out, sim_our_obj, 72u);
        return FX_OK;
    }
    if (addr == ZF_HUD_LABEL_SLOT_ADDR && bytes == 24u) {
        put_u32(out + 0u, sim_label_len);
        put_u64(out + 8u, sim_label_buf_ptr);
        put_u32(out + 16u, sim_label_font);
        return FX_OK;
    }
    if (addr == sim_label_buf_ptr && bytes == 8u) {
        memcpy(out, sim_label_chars, 8u);
        return FX_OK;
    }
    if (addr == ZF_APPLV_LETTERBOX_SHADOW_ADDR && bytes == ZF_OSD_SHADOW_A_BYTES) {
        memcpy(out, sim_letterbox_shadow, ZF_OSD_LETTERBOX_BYTES);
        out[ZF_OSD_LIVE_EXP_MODE_A_OFF] = sim_c9b0_exp_mode;
        out[ZF_OSD_LIVE_MOVIE_A_OFF] = sim_c9b0_movie;
        return FX_OK;
    }
    if (addr == ZF_APPLV_STATE3_REC_FLAG_ADDR && bytes == ZF_OSD_SHADOW_B_BYTES) {
        out[0] = sim_state3_rec_flag;
        memcpy(out + ZF_OSD_D068_HEAD_B_OFF, sim_d068, ZF_OSD_SHADOW_B_BYTES - ZF_OSD_D068_HEAD_B_OFF);
        return FX_OK;
    }
    if (addr == ZF_EVF_ACTIVE_ADDR && bytes == 1u) {
        out[0] = sim_evf_byte;
        return FX_OK;
    }
    if (addr == ZF_DISPLAY_OUTPUT_ADDR && bytes == 1u) {
        out[0] = sim_output_byte;
        return FX_OK;
    }
    for (uint32_t g = 0u; g < ZF_NEIGHBOR_GROUP_COUNT; ++g) {
        uint32_t g_bytes = NEIGHBOR_GROUPS[g].sub_count * ZF_BATTERY_SUB_STRIDE;
        if (addr == NEIGHBOR_GROUPS[g].addr && bytes == g_bytes) {
            memcpy(out, sim_neighbors[g], g_bytes);
            return FX_OK;
        }
    }
    if (addr >= ZF_BATTERY_WIDGETS_ADDR &&
        addr < ZF_BATTERY_WIDGETS_ADDR + (uint64_t)ZF_BATTERY_WIDGET_COUNT * ZF_BATTERY_WIDGET_STRIDE &&
        bytes == ZF_BATTERY_WIDGET_STRIDE) {
        uint32_t idx = (uint32_t)((addr - ZF_BATTERY_WIDGETS_ADDR) / ZF_BATTERY_WIDGET_STRIDE);
        memcpy(out, sim_widgets[idx], ZF_BATTERY_WIDGET_STRIDE);
        return FX_OK;
    }
    if (addr == SIM_BARS_OBJ_ADDR && bytes == 104u) {
        memcpy(out, sim_bars_obj, 104u);
        return FX_OK;
    }
    if (addr == SIM_PD_OBJ_ADDR && bytes == 72u) {
        memcpy(out, sim_pd_obj, 72u);
        return FX_OK;
    }
    if (addr == SIM_CONT_OBJ_ADDR && bytes == 104u) {
        memcpy(out, sim_cont_obj, 104u);
        return FX_OK;
    }
    return FX_BOUNDS;
}

static void execute_sim_ui_call(uint32_t fn_idx, const uint64_t a[8]) {
    assert(fn_idx < FN_COUNT);
    ++sim_ui_calls[fn_idx];
    sim_task_ret = 0u;

    if (fn_idx == FN_POOL_SLOT) {
        assert(a[0] == SIM_POOL_ADDR);
        assert(a[1] == 0u);
        assert(a[2] == ZF_GUI_POOL_OUR_SLOT);
        sim_slot_1199_ptr = SIM_OUR_OBJ_ADDR;
        sim_task_ret = SIM_OUR_OBJ_ADDR;
    } else if (fn_idx == FN_INIT_TEXT_OBJ) {
        assert(a[0] == SIM_OUR_OBJ_ADDR);
        assert(a[1] == SIM_EL1_SCRATCH_ADDR + SCRATCH_INIT_SPEC_OFF);
        const uint8_t *spec = sim_el1_scratch + SCRATCH_INIT_SPEC_OFF;
        assert(rd_u16(spec + ZF_SPEC_TYPE_OFF) == ZF_OBJ_TYPE_HUD_TEXT);
        assert(rd_u32(spec + ZF_SPEC_TEXT_KIND_OFF) == ZF_TEXT_KIND_DYNAMIC_SLOT);
        /* Verify initial rect is {0,0,0,0} and visible == 0 */
        for (uint32_t i = 0u; i < 4u; ++i) {
            assert(rd_u16(spec + ZF_SPEC_RECT_OFF + i * 2u) == 0u);
        }
        sim_last_h_align       = rd_u32(spec + ZF_SPEC_H_ALIGN_OFF);
        sim_last_v_align       = rd_u32(spec + ZF_SPEC_V_ALIGN_OFF);
        sim_last_visible       = rd_u16(spec + ZF_SPEC_VISIBLE_OFF);
        sim_last_fg_mode       = rd_u32(spec + ZF_SPEC_FG_MODE_OFF);
        sim_last_fg_color      = rd_u32(spec + ZF_SPEC_FG_COLOR_OFF);
        sim_last_outline_mode  = rd_u32(spec + ZF_SPEC_BG_MODE_OFF);
        sim_last_outline_color = rd_u32(spec + ZF_SPEC_BG_COLOR_OFF);
        sim_last_parent        = rd_u64(spec + ZF_SPEC_PARENT_OFF);
        /* pal[6] (0x000000CC grey box) must NEVER appear anywhere in init_spec! */
        assert(sim_last_outline_color == ZF_PALETTE_TRANSPARENT);
        assert(sim_last_outline_mode == ZF_BG_MODE_NO_CLEAR);
        assert(sim_last_visible == 0u);
        memset(sim_our_obj, 0, sizeof(sim_our_obj));
        put_u16(sim_our_obj + ZF_OBJ_TYPE_OFF, ZF_OBJ_TYPE_HUD_TEXT);
        sim_our_obj[ZF_OBJ_VISIBLE_OFF] = (uint8_t)sim_last_visible;
        put_u32(sim_our_obj + ZF_OBJ_BG_MODE_OFF, sim_last_outline_mode);
        put_u32(sim_our_obj + ZF_OBJ_BG_COLOR_OFF, sim_last_outline_color);
        sim_our_obj[ZF_OBJ_DIRTY_OFF] = 1u;
        put_u64(sim_our_obj + ZF_OBJ_PARENT_OFF, sim_last_parent);
    } else if (fn_idx == FN_SURFACE_INSERT) {
        assert(a[0] == SIM_SURFACE_LCD_ADDR ||
               a[0] == SIM_SURFACE_EVF_ADDR ||
               a[0] == SIM_SURFACE_HDMI_ADDR);
        assert(a[1] == SIM_OUR_OBJ_ADDR);
        /* Must have clean 0x1000 / 0xFB / hidden state BEFORE any surface insert! */
        assert(sim_last_fg_mode == ZF_FG_MODE_DIRECT);
        assert(sim_last_outline_mode == ZF_BG_MODE_NO_CLEAR);
        assert(sim_last_outline_color == ZF_PALETTE_TRANSPARENT);
        assert(sim_last_h_align == ZF_H_ALIGN_LEFT);
        assert(sim_last_v_align == ZF_V_ALIGN_TOP);
        assert(sim_last_visible == 0u);
    } else if (fn_idx == FN_SET_BOUNDS) {
        assert(a[0] == SIM_OUR_OBJ_ADDR);
        assert(a[1] == SIM_EL1_SCRATCH_ADDR || a[1] == SIM_EL1_SCRATCH_ADDR + 8u);
        uint32_t off = (uint32_t)(a[1] - SIM_EL1_SCRATCH_ADDR);
        for (uint32_t i = 0u; i < 4u; ++i) {
            sim_last_bounds[i] = rd_u16(sim_el1_scratch + off + i * 2u);
        }
        assert(sim_last_bounds[2] > sim_last_bounds[0]);
        assert(sim_last_bounds[3] > sim_last_bounds[1]);
    } else if (fn_idx == FN_LOAD_ASCII_SLOT) {
        assert(a[0] == SIM_EL1_SCRATCH_ADDR + 16u);
        assert(a[1] == ZF_HUD_LABEL_SLOT);
        assert(zf_is_our_numeral_font((uint32_t)a[2]));
        const char *str = (const char *)(sim_el1_scratch + 16u);
        size_t slen = strlen(str);
        assert(slen > 0u && slen <= 3u);
        assert(strchr(str, '%') == NULL); /* Never emit '%' */
        memset(sim_label_chars, 0, sizeof(sim_label_chars));
        memcpy(sim_label_chars, str, slen + 1u);
        sim_label_len = (uint32_t)slen;
        sim_label_font = (uint32_t)a[2];
    } else if (fn_idx == FN_BIND_LABEL_SLOT) {
        assert(a[0] == SIM_OUR_OBJ_ADDR);
        assert(a[1] == ZF_TEXT_KIND_DYNAMIC_SLOT);
        assert(a[2] == ZF_HUD_LABEL_SLOT);
    } else if (fn_idx == FN_MEASURE_TEXT) {
        assert(a[0] == SIM_OUR_OBJ_ADDR);
        assert(a[1] == SIM_EL1_SCRATCH_ADDR + 32u);
        assert(sim_last_visible == 0u); /* Must measure while hidden! */
        assert(sim_label_len >= 1u && sim_label_len <= 3u);
        put_u16(sim_el1_scratch + 32u, sim_stroked_width(sim_label_font, sim_label_len));
        put_u16(sim_el1_scratch + 34u, sim_stroked_height(sim_label_font));
    } else if (fn_idx == FN_SET_FG_COLOR) {
        assert(a[0] == SIM_OUR_OBJ_ADDR);
        sim_last_fg_color = (uint32_t)a[1];
    } else if (fn_idx == FN_SET_PARENT) {
        assert(a[0] == SIM_OUR_OBJ_ADDR);
        sim_last_parent = a[1];
        put_u64(sim_our_obj + ZF_OBJ_PARENT_OFF, sim_last_parent);
    } else if (fn_idx == FN_SET_VISIBLE) {
        assert(!sim_slab_reused_by_menu);
        assert(a[0] == SIM_OUR_OBJ_ADDR);
        sim_last_visible = (uint32_t)(a[1] & 1u);
        sim_our_obj[ZF_OBJ_VISIBLE_OFF] = (uint8_t)sim_last_visible;
    } else if (fn_idx == FN_SET_DIRTY) {
        sim_last_dirty_target = a[0];
        if (a[0] == SIM_OUR_OBJ_ADDR) {
            assert(!sim_slab_reused_by_menu);
            sim_our_obj[ZF_OBJ_DIRTY_OFF] = (uint8_t)(a[1] & 1u);
            if (a[1] == 1u) ++sim_obj_dirty_count;
        } else {
            assert(a[1] == 1u);
            assert(a[0] == SIM_SURFACE_LCD_ADDR ||
                   a[0] == SIM_SURFACE_EVF_ADDR ||
                   a[0] == SIM_SURFACE_HDMI_ADDR);
            ++sim_surf_dirty_count;
        }
    } else if (fn_idx == FN_APPLV_REDRAW) {
        assert(zf_is_clean_liveview_layout_mode(sim_layout_mode));
        assert(a[0] == zf_applv_redraw_arg_for_layout_mode(sim_layout_mode));
        assert(sim_last_visible == 0u); /* Must hide owned_obj BEFORE APPLV redraw wipes OSD! */
        assert(sim_view_id == ZF_SHOOTING_VIEW_ID && sim_view_state == ZF_SHOOTING_VIEW_ACTIVE);
        assert(sim_top_page_group == ZF_LIVEVIEW_PAGE_GROUP && sim_top_page_id == ZF_LIVEVIEW_PAGE_ID);
        assert(sim_top_page_modal == 0u && sim_top_page_overlay_surf == 0u);
        sim_last_redraw_arg = a[0];
        sim_output_byte = 0u;
        /* Simulate 0x403FA654 wiping OSD */
        sim_offscreen_has_our_glyphs = 0u;
        sim_hw_osd_has_our_glyphs = 0u;
    } else if (fn_idx == FN_SURFACE_RENDER) {
        assert(zf_is_clean_liveview_layout_mode(sim_layout_mode));
        assert(sim_top_page_group == ZF_LIVEVIEW_PAGE_GROUP && sim_top_page_id == ZF_LIVEVIEW_PAGE_ID);
        assert(sim_top_page_modal == 0u && sim_top_page_overlay_surf == 0u);
        uint64_t surf = a[0];
        assert(a[1] == 0u);
        assert(a[2] == 0u); /* abort_cb MUST be NULL so pending 0x800011 UI events never abort mid-draw! */
        assert(surf == SIM_SURFACE_LCD_ADDR ||
               surf == SIM_SURFACE_EVF_ADDR ||
               surf == SIM_SURFACE_HDMI_ADDR);
        assert(sim_last_visible == 1u);
        assert(sim_last_parent == surf);
        /* Simulate 0x40400384 -> 0x40334634: renders into Plane-2 offscreen canvas ONLY if
         * owned_obj->dirty != 0, then clears dirty = 0! Does NOT submit to hardware yet!
         */
        assert(sim_our_obj[ZF_OBJ_DIRTY_OFF] != 0u);
        sim_our_obj[ZF_OBJ_DIRTY_OFF] = 0u;
        sim_offscreen_has_our_glyphs = 1u;
        sim_last_committed_surface = surf;
    } else if (fn_idx == FN_COMMIT_SUBMIT) {
        /* Simulate 0x403F9D98(0x403F9D34, 2u, present_mask): unconditionally flushes Plane 2 ONLY! */
        assert(zf_is_clean_liveview_layout_mode(sim_layout_mode));
        assert(sim_top_page_group == ZF_LIVEVIEW_PAGE_GROUP && sim_top_page_id == ZF_LIVEVIEW_PAGE_ID);
        assert(sim_top_page_modal == 0u && sim_top_page_overlay_surf == 0u);
        assert(a[0] == ZF_COMMIT_CB_ADDR);
        assert(a[1] == ZF_OSD_PLANE_APPLV); /* MUST be Plane 2 (2u), NEVER Plane 1 (1u)! */
        assert(a[2] == SURF_MASK_LCD || a[2] == SURF_MASK_HDMI || a[2] == SURF_MASK_EVF);
        if (sim_last_visible != 0u) {
            assert(sim_offscreen_has_our_glyphs == 1u);
            assert(a[2] == surface_mask_bit(sim_last_committed_surface));
        }
        sim_last_present_plane_mask = (uint32_t)a[1];
        sim_last_present_surf_mask  = (uint32_t)a[2];
        sim_hw_osd_has_our_glyphs   = sim_offscreen_has_our_glyphs;
    }
}

static void dispatch_exchange(void) {
    FxServiceRequest *q = &exchange.request;
    FxServiceReply *r = &exchange.reply;
    memset(r, 0, sizeof(*r));
    r->sequence = q->sequence;
    r->result = FX_OK;

    if (card_handle(q, r)) return;   /* card.files (.SEL persistence) */
    if (q->operation == FX_S_PLATFORM) {
        uint32_t op = (uint32_t)q->arg[0];
        if (op == FX_BIND_DECLARE) {
            assert(q->bytes == sizeof(FxBindingInfo));
            r->value[0] = 1u;
            return;
        }
        if (op == FX_BIND_OPEN) {
            const char *name = (const char *)q->data;
            if (strcmp(name, "zf.bat.ram") == 0) { r->value[0] = HANDLE_RAM; return; }
            if (strcmp(name, "core.memory") == 0) { r->value[0] = HANDLE_MEM; return; }
            if (strcmp(name, "core.tasks") == 0) { r->value[0] = HANDLE_TASKS; return; }
            if (sim_enable_port_hook) {
                if (strcmp(name, "core.translation") == 0) { r->value[0] = HANDLE_TRANS; return; }
                if (strcmp(name, "core.machine") == 0) { r->value[0] = HANDLE_MACH; return; }
                if (strcmp(name, "zf.bat.cave") == 0) { r->value[0] = HANDLE_CAVE; return; }
            }
            for (uint32_t i = 0u; i < FN_COUNT; ++i) {
                if (strcmp(name, FN_SPECS[i].name) == 0) {
                    r->value[0] = HANDLE_FN_BASE + i;
                    return;
                }
            }
            r->result = FX_CAPABILITY;
            return;
        }
        if (op == FX_BIND_STORE && q->arg[1] == HANDLE_CAVE) {
            /* NEVER allow uploading cave bytes while the live port still points at the cave! */
            assert(sim_prerender_port != ZF_BATTERY_CAVE_ADDR);
            assert(q->arg[2] == 0u && q->arg[3] == ZF_BATTERY_CAVE_BYTES && q->bytes == ZF_BATTERY_CAVE_BYTES);
            memcpy(sim_cave_mem, q->data, ZF_BATTERY_CAVE_BYTES);
            ++sim_cave_upload_count;
            return;
        }
        if (op == FX_BIND_COPY) {
            assert(q->arg[1] == HANDLE_RAM);
            uint64_t addr = ZF_RAM_APERTURE_BASE + q->arg[2];
            uint32_t len = (uint32_t)q->arg[3];
            r->result = handle_ram_read(addr, len, r->data);
            if (r->result == FX_OK) r->bytes = len;
            return;
        }
        if (op == FX_BIND_CALL) {
            uint64_t h = q->arg[1];
            uint32_t sub = (uint32_t)q->arg[2];
            if (h == HANDLE_TRANS) {
                uint64_t a[8];
                memcpy(a, q->data, sizeof(a));
                if (a[0] == ZF_BATTERY_CAVE_ADDR || a[0] == SIM_CAVE_PA) {
                    r->value[0] = SIM_CAVE_PA;
                } else {
                    r->value[0] = UINT64_MAX;
                }
                return;
            }
            if (h == HANDLE_MACH) {
                FxMachineRequest mr;
                memcpy(&mr, q->data, sizeof(mr));
                if (sub == FX_MACHINE_READ) {
                    if (mr.address == ZF_GUI_PRERENDER_PORT_ADDR && mr.bytes == 8u) {
                        r->value[0] = sim_prerender_port;
                        return;
                    }
                    if (mr.address == ZF_BATTERY_CAVE_ADDR && mr.bytes == 4u) {
                        r->value[0] = rd_u32(sim_cave_mem);
                        return;
                    }
                    r->result = FX_BOUNDS;
                    return;
                }
                if (sub == FX_MACHINE_WRITE) {
                    if (mr.address == ZF_GUI_PRERENDER_PORT_ADDR && mr.bytes == 8u) {
                        if (mr.value == ZF_GUI_PRERENDER_STOCK_FN && sim_fail_port_restore_left > 0) {
                            --sim_fail_port_restore_left;
                            r->result = FX_STATE;
                            return;
                        }
                        sim_prerender_port = mr.value;
                        if (mr.value == ZF_GUI_PRERENDER_STOCK_FN) ++sim_port_restore_count;
                        return;
                    }
                    if (mr.address == SIM_EL1_SCRATCH_ADDR + SCRATCH_MAILBOX_OFF && mr.bytes == 8u) {
                        if (mr.value == 0u && sim_fail_mailbox_disarm_once) {
                            sim_fail_mailbox_disarm_once = 0;
                            r->result = FX_STATE;
                            return;
                        }
                        put_u64(sim_el1_scratch + SCRATCH_MAILBOX_OFF, mr.value);
                        return;
                    }
                    if (mr.address == SIM_EL1_SCRATCH_ADDR + SCRATCH_ANCHOR_OFF && mr.bytes == 8u) {
                        put_u64(sim_el1_scratch + SCRATCH_ANCHOR_OFF, mr.value);
                        return;
                    }
                    r->result = FX_BOUNDS;
                    return;
                }
                if (sub == FX_MACHINE_CLEAN || sub == FX_MACHINE_INSTRUCTIONS) {
                    return;
                }
            }
            if (h == HANDLE_MEM && sub == FX_MEMORY_ALLOCATE) {
                FxMemoryRequest mr;
                memcpy(&mr, q->data, sizeof(mr));
                assert(mr.bytes == EL1_SCRATCH_BYTES);
                r->value[0] = HANDLE_EL1_BUF;
                r->value[1] = SIM_EL1_SCRATCH_ADDR;
                r->value[2] = mr.bytes;
                return;
            }
            if (h == HANDLE_MEM && sub == FX_MEMORY_WRITE) {
                FxMemoryRequest mr;
                memcpy(&mr, q->data, sizeof(mr));
                assert(mr.handle == HANDLE_EL1_BUF);
                assert(mr.offset + mr.bytes <= EL1_SCRATCH_BYTES);
                assert(q->bytes == sizeof(mr) + mr.bytes);
                memcpy(sim_el1_scratch + mr.offset, q->data + sizeof(mr), mr.bytes);
                return;
            }
            if (h == HANDLE_MEM && sub == FX_MEMORY_READ) {
                if (sim_fail_mem_read_once) {
                    sim_fail_mem_read_once = 0;
                    r->result = FX_STATE;
                    return;
                }
                FxMemoryRequest mr;
                memcpy(&mr, q->data, sizeof(mr));
                assert(mr.handle == HANDLE_EL1_BUF);
                assert(mr.offset + mr.bytes <= EL1_SCRATCH_BYTES);
                assert(q->bytes == sizeof(mr));
                memcpy(r->data, sim_el1_scratch + mr.offset, mr.bytes);
                r->bytes = mr.bytes;
                return;
            }
            if (h == HANDLE_TASKS && sub == FX_TASK_POST) {
                assert(!sim_task_pending);
                FxTaskPost tp;
                memcpy(&tp, q->data, sizeof(tp));
                assert(strcmp(tp.context, "original.ui") == 0);
                assert(tp.call_bytes == 64u);
                assert(tp.binding >= HANDLE_FN_BASE && tp.binding < HANDLE_FN_BASE + FN_COUNT);
                uint32_t fn_idx = (uint32_t)(tp.binding - HANDLE_FN_BASE);
                if (sim_fail_ui_fn_once == (int)(fn_idx + 1u)) {
                    sim_fail_ui_fn_once = 0;
                    r->result = FX_STATE;
                    return;
                }
                if (sim_record_port_restored_before_hide && fn_idx == FN_SET_VISIBLE) {
                    uint64_t call_args_chk[8];
                    memcpy(call_args_chk, tp.call, 64u);
                    if (call_args_chk[1] == 0u && sim_prerender_port != ZF_GUI_PRERENDER_STOCK_FN) {
                        sim_saw_hide_while_port_hooked = 1;
                    }
                }
                uint64_t call_args[8];
                memcpy(call_args, tp.call, 64u);
                execute_sim_ui_call(fn_idx, call_args);
                sim_task_pending = 1u;
                sim_task_busy_polls_left = 1u; /* Exercise FX_BUSY retry path on every UI op! */
                r->value[0] = ++sim_task_ticket;
                return;
            }
            if (h == HANDLE_TASKS && sub == FX_TASK_FETCH) {
                assert(sim_task_pending && q->arg[3] == sim_task_ticket);
                if (sim_task_busy_polls_left > 0u) {
                    --sim_task_busy_polls_left;
                    r->result = FX_BUSY;
                    return;
                }
                sim_task_pending = 0u;
                r->value[0] = sim_task_ticket;
                r->value[1] = FX_OK;
                r->value[2] = sim_task_ret;
                return;
            }
        }
    } else if (q->operation == FX_S_UI) {
        uint32_t op = (uint32_t)q->arg[0];
        if (op == FX_UI_QUERY) {
            FxUiInfo info = { .abi = 1u, .bytes = sizeof(info), .capabilities = FX_UI_CAP_ROOT };
            memcpy(r->data, &info, sizeof(info));
            r->bytes = sizeof(info);
            return;
        }
        if (op == FX_UI_PUT) {
            if (sim_fail_ui_put_once) {
                sim_fail_ui_put_once = 0;
                r->result = FX_STATE;
                return;
            }
            FxUiControl c;
            memcpy(&c, q->data, sizeof(c));
            if (c.id < 4u) sim_controls[c.id] = c;
            return;
        }
        if (op == FX_UI_POLL) {
            if (sim_has_ui_event) {
                sim_has_ui_event = 0;
                memcpy(r->data, &sim_ui_event, sizeof(sim_ui_event));
                r->bytes = sizeof(sim_ui_event);
                return;
            }
            r->result = FX_EMPTY;
            return;
        }
    }
    r->result = FX_ARGUMENT;
}

static void pump_until_idle(uint64_t time_ms, uint32_t event) {
    uint64_t last_seq = exchange.request.sequence;
    for (uint32_t step = 0u; step < 520u; ++step) {
        memset(&api, 0, sizeof(api));
        api.base.abi = FX_ABI;
        api.base.bytes = sizeof(api);
        api.service_abi = FX_SERVICE_ABI;
        api.owner = 1u;
        api.generation = 1u;
        api.capabilities = 0x3f0000u;
        api.time_ms = time_ms;
        api.event = (step == 0u) ? event : FX_EVENT_TICK;
        api.exchange = &exchange;

        int rc = fenestra_module_entry(&api);
        assert(rc == 0);
        if (exchange.request.sequence == last_seq) {
            return;
        }
        last_seq = exchange.request.sequence;
        dispatch_exchange();
    }
    assert(0 && "pump_until_idle exceeded step limit");
}

int main(void) {
    reset_all();

    /* 1. Startup + initial poll: Photo Landscape lower-right (bars 664..716, y 394..426) @ 87 */
    pump_until_idle(0u, FX_EVENT_INIT);
    pump_until_idle(200u, FX_EVENT_TICK);
    assert(hud_visible == 1u);
    assert(sim_last_visible == 1u);
    assert(strcmp(sim_label_chars, "87") == 0);
    assert(sim_label_font == ZF_FONT_NUM_28_LEFT);
    assert(sim_last_h_align == ZF_H_ALIGN_LEFT);
    assert(sim_last_v_align == ZF_V_ALIGN_TOP);
    assert(sim_last_fg_mode == ZF_FG_MODE_DIRECT);
    assert(sim_last_outline_mode == ZF_BG_MODE_NO_CLEAR);
    assert(sim_last_outline_color == ZF_PALETTE_TRANSPARENT);
    assert(sim_last_fg_color == ZF_PALETTE_WHITE_LCD_HDMI);
    assert(sim_last_parent == SIM_SURFACE_LCD_ADDR);
    assert(sim_last_committed_surface == SIM_SURFACE_LCD_ADDR);
    /* 28 px font: "87" width = 28 px, gap = 1 px, y_nudge = 3 px -> tx0 = 635, tx1 = 667, y = 391..425 */
    assert(sim_last_bounds[0] == 635u && sim_last_bounds[1] == 391u);
    assert(sim_last_bounds[2] == 667u && sim_last_bounds[3] == 425u);
    assert(sim_ui_calls[FN_MEASURE_TEXT] == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == 0u);
    assert(sim_ui_calls[FN_SURFACE_INSERT] == 1u); /* Lazily registered in active LCD surface only! */
    assert(owned_surf_mask == SURF_MASK_LCD);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == 1u);
    assert(sim_ui_calls[FN_COMMIT_SUBMIT] == 1u);
    assert(sim_last_present_plane_mask == ZF_OSD_PLANE_APPLV);
    assert(sim_last_present_surf_mask == SURF_MASK_LCD);

    /* 1a. Real Zf hardware LCD case: sub2 rect is (0,0,0,0), using 88x32 sub0+0x04 (628..716) -> 628..660 */
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 394u, 716u, 426u,
                                           1138u, 919u, 1226u, 951u,
                                           0u /* Rear LCD */);
    pump_until_idle(350u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_MEASURE_TEXT] == 1u); /* Served from measure_cache! */
    assert(sim_ui_calls[FN_APPLV_REDRAW] == 1u);
    assert(sim_last_bounds[0] == 628u && sim_last_bounds[1] == 391u);
    assert(sim_last_bounds[2] == 660u && sim_last_bounds[3] == 425u);
    assert(sim_last_committed_surface == SIM_SURFACE_LCD_ADDR);

    /* 1b. Eye sensor switches Rear LCD -> EVF Landscape (1280x960)!
     * Verifies real Zf hardware conditions:
     *   - *0x0A033768A8 == 1 (EVF active), while *0x0A0341D3D9 == 0 (reset by 0x4044CA94!)
     *   - sub0->parent == 0x0A0341D808 (reset by 0x4042D2C8!) & sub0->rect holds stale 628..716
     *   - Reads EVF rect from sub0+0x14 (1138, 919, 1226, 951) -> trims to 1167..1226,
     *     tx0 = 1138, tx1 = 1170, y = 916..950, palette = 0x1B (OLED EVF white),
     *     inserts into 0x0A0341DA38, parents to 0x0A0341DA38, and commits 0x0A0341DA38!
     */
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 394u, 716u, 426u,
                                           1138u, 919u, 1226u, 951u,
                                           1u /* EVF active! */);
    pump_until_idle(500u, FX_EVENT_TICK);
    assert(hud_visible == 1u);
    assert(sim_last_parent == SIM_SURFACE_EVF_ADDR);
    assert(sim_last_committed_surface == SIM_SURFACE_EVF_ADDR);
    assert(sim_last_fg_color == ZF_PALETTE_WHITE_EVF);
    assert(sim_ui_calls[FN_SURFACE_INSERT] == 2u);
    assert(owned_surf_mask == (SURF_MASK_LCD | SURF_MASK_EVF));
    assert(sim_last_bounds[0] == 1138u && sim_last_bounds[1] == 916u);
    assert(sim_last_bounds[2] == 1170u && sim_last_bounds[3] == 950u);

    /* 1c. EVF Cropped / Video Landscape (1280x900: sub0+0x14 = 1138, 847, 1226, 879) */
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 444u, 716u, 476u,
                                           1138u, 847u, 1226u, 879u,
                                           1u /* EVF active! */);
    pump_until_idle(650u, FX_EVENT_TICK);
    assert(sim_last_parent == SIM_SURFACE_EVF_ADDR);
    assert(sim_last_committed_surface == SIM_SURFACE_EVF_ADDR);
    assert(sim_ui_calls[FN_SURFACE_INSERT] == 2u); /* No duplicate EVF surface_insert! */
    assert(sim_last_bounds[0] == 1138u && sim_last_bounds[1] == 844u);
    assert(sim_last_bounds[2] == 1170u && sim_last_bounds[3] == 878u);

    /* 1d. Eye sensor switches EVF -> Rear LCD Video (628, 444, 716, 476) without re-inserting! */
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 444u, 716u, 476u,
                                           1138u, 847u, 1226u, 879u,
                                           0u /* Back to Rear LCD! */);
    pump_until_idle(800u, FX_EVENT_TICK);
    assert(sim_last_parent == SIM_SURFACE_LCD_ADDR);
    assert(sim_last_committed_surface == SIM_SURFACE_LCD_ADDR);
    assert(sim_last_fg_color == ZF_PALETTE_WHITE_LCD_HDMI);
    assert(sim_ui_calls[FN_SURFACE_INSERT] == 2u); /* No duplicate LCD surface_insert! */
    assert(sim_last_bounds[0] == 628u && sim_last_bounds[1] == 441u);
    assert(sim_last_bounds[2] == 660u && sim_last_bounds[3] == 475u);

    /* 1e. USB-PD sub4 active on left of battery (628..660) -> unions to 628..716, anchor_r = 627! */
    configure_active_widget(0u, 0x0971u, 628u, 716u, 664u, 394u, 716u, 426u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    configure_usb_pd_sub4(0u, 628u, 394u, 660u, 426u);
    pump_until_idle(950u, FX_EVENT_TICK);
    assert(sim_last_bounds[0] == 599u && sim_last_bounds[2] == 631u);

    /* 2. Photo Landscape lower-left fallback (bars 2..54, y 396..428) -> right of icon, LEFT align! */
    configure_active_widget(0u, 0x0971u, 2u, 90u, 2u, 396u, 54u, 428u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    pump_until_idle(1150u, FX_EVENT_TICK);
    assert(hud_visible == 1u);
    assert(sim_label_font == ZF_FONT_NUM_28_LEFT);
    assert(sim_last_bounds[0] == 55u && sim_last_bounds[1] == 393u);
    assert(sim_last_bounds[2] == 87u && sim_last_bounds[3] == 427u);

    /* 3. Pool rebuild WHILE EYE IS AT EVF (sim_slot_1199_ptr = 0, evf_active = 1)!
     * Verifies owned_surf_mask resets cleanly, 0x403FB9A4 initializes owned_obj with
     * bg_color = 0xFB & parent = EVF, inserts into EVF, and later inserts into LCD too!
     */
    sim_slot_1199_ptr = 0u;
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 444u, 716u, 476u,
                                           1138u, 919u, 1226u, 951u,
                                           1u /* EVF active during pool rebuild! */);
    pump_until_idle(1350u, FX_EVENT_TICK);
    assert(hud_visible == 1u);
    assert(sim_ui_calls[FN_INIT_TEXT_OBJ] == 2u);
    assert(owned_surf_mask == SURF_MASK_EVF);
    assert(sim_last_outline_mode == ZF_BG_MODE_NO_CLEAR);
    assert(sim_last_outline_color == ZF_PALETTE_TRANSPARENT);
    assert(sim_last_parent == SIM_SURFACE_EVF_ADDR);
    assert(sim_last_committed_surface == SIM_SURFACE_EVF_ADDR);
    assert(sim_last_bounds[0] == 1138u && sim_last_bounds[1] == 916u);
    assert(sim_last_bounds[2] == 1170u && sim_last_bounds[3] == 950u);

    /* 3b. Low battery 20% in EVF -> red 0x35 + single APPLV_REDRAW + EVF commit! */
    uint32_t prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    sim_battery_samples[0] = sim_battery_samples[1] = 20u;
    pump_until_idle(2400u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "20") == 0);
    assert(sim_last_fg_color == ZF_PALETTE_LOW_RED);
    assert(sim_last_committed_surface == SIM_SURFACE_EVF_ADDR);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws + 1u);

    /* 4. Photo Portrait on LCD (bars 424..476, y 582..614 on 480x720) @ 100 -> 3-digit width = 40 px! */
    sim_battery_samples[0] = sim_battery_samples[1] = 100u;
    configure_active_widget(0u, 0x0971u, 388u, 476u, 424u, 582u, 476u, 614u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    pump_until_idle(3500u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "100") == 0);
    assert(sim_last_fg_color == ZF_PALETTE_WHITE_LCD_HDMI);
    assert(owned_surf_mask == (SURF_MASK_EVF | SURF_MASK_LCD));
    /* anchor_r = 424 - 1 = 423; "100" width = 40 -> tx0 = 383, tx1 = 427, y = 579..613 */
    assert(sim_last_bounds[0] == 383u && sim_last_bounds[1] == 579u);
    assert(sim_last_bounds[2] == 427u && sim_last_bounds[3] == 613u);

    /* 4b. Digit shrink 100 -> 99: wipes "100" via APPLV_REDRAW and tightens to 28 px! */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    sim_battery_samples[0] = sim_battery_samples[1] = 99u;
    pump_until_idle(4600u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "99") == 0);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws + 1u);
    assert(sim_last_bounds[0] == 395u && sim_last_bounds[2] == 427u);

    /* 5. Real EVF Portrait (960x1280: sub0+0x14 = 806..894, y 1118..1150) @ 9 -> 1-digit width = 16 px!
     * Trims 806..894 to 835..894 (59 px), anchor_r = 834, tx0 = 818, tx1 = 838, y = 1115..1149!
     */
    sim_battery_samples[0] = sim_battery_samples[1] = 9u;
    configure_dual_lcd_evf_hardware_widget(0u, 0x0969u,
                                           388u, 582u, 476u, 614u,
                                           806u, 1118u, 894u, 1150u,
                                           1u /* EVF Portrait! */);
    pump_until_idle(5700u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_last_parent == SIM_SURFACE_EVF_ADDR);
    assert(sim_last_committed_surface == SIM_SURFACE_EVF_ADDR);
    assert(strcmp(sim_label_chars, "9") == 0);
    assert(sim_last_fg_color == ZF_PALETTE_LOW_RED);
    assert(sim_last_bounds[0] == 818u && sim_last_bounds[1] == 1115u);
    assert(sim_last_bounds[2] == 838u && sim_last_bounds[3] == 1149u);

    /* 6a. Entering i-menu (layout_mode = 13, pool preserved) hides owned_obj ONCE
     *     WITHOUT calling FN_APPLV_REDRAW, FN_SURFACE_RENDER, or FN_COMMIT_SUBMIT, then stays idle!
     */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    uint32_t prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    uint32_t prev_submits = sim_ui_calls[FN_COMMIT_SUBMIT];
    sim_layout_mode = 13u;
    pump_until_idle(5850u, FX_EVENT_TICK);
    assert(hud_visible == 0u && sim_last_visible == 0u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits);
    assert(sim_ui_calls[FN_COMMIT_SUBMIT] == prev_submits);
    uint32_t prev_vis_calls = sim_ui_calls[FN_SET_VISIBLE];
    pump_until_idle(6020u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_SET_VISIBLE] == prev_vis_calls);

    /* 6b. Clicking into ISO adjustment sub-menu (layout_mode = 3, top_page = 0x6A0,
     *     0x4042D914 rebuilt pool freeing SIM_OUR_OBJ_ADDR to slab, and 0x4044DC1C ->
     *     0x4044DC30 toggles widget 0x18 on/off every frame): ZERO UI ops & ZERO flicker!
     */
    sim_layout_mode = 3u;
    sim_top_page_id = 0x06a0u;
    sim_slot_1199_ptr = 0u;
    sim_slab_reused_by_menu = 1u;
    configure_active_widget(3u, 0x0969u, 628u, 716u, 664u, 4u, 716u, 36u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    uint32_t prev_pool_calls = sim_ui_calls[FN_POOL_SLOT];
    pump_until_idle(6200u, FX_EVENT_TICK);
    assert(owned_obj == 0u && hud_visible == 0u);
    /* Simulate 0x4044DC1C hiding widget 0x18 mid-frame, then 0x4044DC30 re-showing it */
    sim_widgets[3][2u * ZF_BATTERY_SUB_STRIDE + ZF_SUB_ACTIVE_OFF] = 0u;
    sim_bars_obj[ZF_OBJ_VISIBLE_OFF] = 0u;
    pump_until_idle(6380u, FX_EVENT_TICK);
    sim_widgets[3][2u * ZF_BATTERY_SUB_STRIDE + ZF_SUB_ACTIVE_OFF] = 1u;
    sim_bars_obj[ZF_OBJ_VISIBLE_OFF] = 1u;
    pump_until_idle(6560u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_POOL_SLOT] == prev_pool_calls);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits);
    assert(sim_ui_calls[FN_COMMIT_SUBMIT] == prev_submits);

    /* 6c. Exiting ISO sub-menu back to Live View (layout_mode = 0, top_page = 0x61D) -> restores cleanly
     *     WITHOUT calling FN_APPLV_REDRAW (zero menu-exit flash!), then pushing & popping a modal overlay
     *     surface on 0x61D hides & restores cleanly with ZERO FN_APPLV_REDRAW!
     */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    sim_slab_reused_by_menu = 0u;
    sim_layout_mode = ZF_APPLV_LAYOUT_NORMAL;
    sim_top_page_id = ZF_LIVEVIEW_PAGE_ID;
    configure_active_widget(0u, 0x096fu, 628u, 716u, 664u, 394u, 716u, 426u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    pump_until_idle(6740u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_last_visible == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws); /* Zero flash on menu exit! */
    sim_top_page_overlay_surf = UINT64_C(0x0a03456c30);
    pump_until_idle(6920u, FX_EVENT_TICK);
    assert(hud_visible == 0u && sim_last_visible == 0u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    sim_top_page_overlay_surf = 0u;
    pump_until_idle(7100u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_last_visible == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws); /* Zero flash on overlay pop! */

    /* 6d. Entering Main MENU -> ISO sensitivity settings (view_id != 3, 0x403A1114 tore down
     *     APPLV pool & reused SIM_OUR_OBJ_ADDR slab slot for a Main MENU item): drops owned_obj
     *     locally WITHOUT calling FN_SET_VISIBLE/FN_SET_DIRTY on the reused menu item!
     */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    sim_view_id = 1u;
    sim_applv_page_ptr = 0u;
    sim_slot_1199_ptr = 0u;
    sim_slab_reused_by_menu = 1u;
    pump_until_idle(7280u, FX_EVENT_TICK);
    assert(owned_obj == 0u && hud_visible == 0u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    sim_slab_reused_by_menu = 0u;
    sim_view_id = ZF_SHOOTING_VIEW_ID;
    sim_applv_page_ptr = SIM_APPLV_PAGE_ADDR;

    /* 7. AC adapter icon (0x0974) while in Live View -> hides number AND calls FN_APPLV_REDRAW(0)! */
    configure_active_widget(0u, 0x096fu, 628u, 716u, 664u, 394u, 716u, 426u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    pump_until_idle(7460u, FX_EVENT_TICK);
    assert(hud_visible == 1u);
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    configure_active_widget(0u, 0x0974u, 628u, 716u, 664u, 394u, 716u, 426u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    pump_until_idle(7640u, FX_EVENT_TICK);
    assert(hud_visible == 0u && sim_last_visible == 0u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws + 1u);

    /* 8. External HDMI surface (0x0A0341D920, pass 1, 38 px tall custom container) -> 0x4A4 (36 px), 0x3A white! */
    sim_battery_samples[0] = sim_battery_samples[1] = 73u;
    configure_active_widget(0u, 0x096fu, 600u, 698u, 636u, 430u, 698u, 468u, SIM_SURFACE_HDMI_ADDR, 0u, 1u);
    pump_until_idle(8700u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_last_parent == SIM_SURFACE_HDMI_ADDR);
    assert(sim_last_committed_surface == SIM_SURFACE_HDMI_ADDR);
    assert(sim_hw_osd_has_our_glyphs == 1u);
    assert(strcmp(sim_label_chars, "73") == 0);
    assert(sim_label_font == ZF_FONT_NUM_36_LEFT);
    assert(sim_last_fg_color == ZF_PALETTE_WHITE_LCD_HDMI);
    assert(sim_last_bounds[0] == 599u && sim_last_bounds[2] == 639u);

    /* 8b. Video Mode on Rear Screen (LCD) Above-Battery Centered Placement + Steady Shutter Half-Press:
     *     - Strictly in Video mode on Rear Screen (cur_movie_mode == 1 && cur_eff_out == 0):
     *       Battery container is (628, 444, 716, 476), visible 59x32 bars = 657..716 (center = 686.5).
     *       "73" (mw = 28 px) renders ABOVE the battery (ty0 = 444 - 29 = 415, ty1 = 449) and
     *       CENTERED on 686.5 (tx0 = (657 + 716 + 1 - 28)/2 = 673, tx1 = 705), >= 55 px clear of
     *       Video ISO wid 0x12 (482, 428, 618, 476)!
     *     - Switching Video mode to EVF or HDMI keeps beside-the-battery placement (ONLY Video LCD is above!).
     *     - Steady shutter half-press (D068[+0x183] mvn, +0x02 < 4, +0x03..0x04, +0x206) while Exposure Mode
     *       D068[+0x00] = 0x08 (P mode) is unchanged causes ZERO FN_APPLV_REDRAW and ZERO FN_SURFACE_COMMIT!
     */
    sim_d068[ZF_SHADOW_EXP_MODE_OFF] = 0x08u; /* P mode (prop 0x230B = 0x08) */
    sim_c9b0_movie = 1u;
    sim_d068[ZF_SHADOW_MOVIE_SEL_OFF] = 1u;
    configure_dual_lcd_evf_hardware_widget(0u, 0x096fu,
                                           628u, 444u, 716u, 476u,
                                           1138u, 847u, 1226u, 879u,
                                           1u /* Video EVF -> MUST stay beside battery, NOT above! */);
    pump_until_idle(8900u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_last_parent == SIM_SURFACE_EVF_ADDR);
    assert(sim_last_bounds[0] == 1138u && sim_last_bounds[1] == 844u);
    assert(sim_last_bounds[2] == 1170u && sim_last_bounds[3] == 878u);

    /* Video HDMI -> MUST also stay beside battery, NOT above! */
    configure_active_widget(0u, 0x096fu, 628u, 716u, 657u, 444u, 716u, 476u, SIM_SURFACE_HDMI_ADDR, 0u, 1u);
    pump_until_idle(9100u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_last_parent == SIM_SURFACE_HDMI_ADDR);
    assert(sim_last_bounds[0] == 628u && sim_last_bounds[1] == 441u);
    assert(sim_last_bounds[2] == 660u && sim_last_bounds[3] == 475u);

    /* Video Rear Screen (LCD) -> ABOVE battery (ty0 = 418, ty1 = 452, clear of wid 0x13 y<=418) & CENTERED on 657..716! */
    configure_dual_lcd_evf_hardware_widget(0u, 0x096fu,
                                           628u, 444u, 716u, 476u,
                                           1138u, 847u, 1226u, 879u,
                                           0u /* Rear LCD Video standby */);
    sim_c9b0_exp_mode = ZF_EXP_MODE_P;
    sim_d068[ZF_SHADOW_PROP230B_OFF] = 0u;
    sim_d068[ZF_SHADOW_EXP_MODE_OFF] = ZF_EXP_MODE_P;
    pump_until_idle(9300u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_our_obj[ZF_OBJ_DIRTY_OFF] == 0u);
    assert(sim_last_parent == SIM_SURFACE_LCD_ADDR);
    assert(sim_last_bounds[0] == 673u && sim_last_bounds[1] == 415u);
    assert(sim_last_bounds[2] == 705u && sim_last_bounds[3] == 449u);

    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    /* Steady shutter half-press in P mode (C9B0/D068[+0x02] stays ZF_EXP_MODE_P) */
    sim_d068[0x003u] = 1u;
    sim_d068[0x004u] = 3u;
    sim_d068[0x183u] ^= 0xffu; /* 0x4042E964 mvn @ 0x4047032C */
    sim_d068[0x206u] = 0x15u;
    pump_until_idle(9500u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits);
    assert(sim_hw_osd_has_our_glyphs == 1u);
    /* Release half-press */
    sim_d068[0x183u] ^= 0xffu;
    sim_d068[0x206u] = 0u;
    pump_until_idle(9700u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits);

    /* 8c. State 16 Live View Zoom / Magnify (layout_mode = 9, clean 0x61D page):
     *     Transitioning into layout_mode = 9 re-commits WITHOUT calling FN_APPLV_REDRAW (zero flash!),
     *     and when battery % drops 73 -> 72 inside Zoom mode, erases via FN_APPLV_REDRAW(5)!
     */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    sim_layout_mode = ZF_APPLV_LAYOUT_LV_ZOOM; /* 9u */
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;            /* Nikon's 0x4042CF30(5) cleared OSD */
    pump_until_idle(9900u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws); /* Zero redundant OSD wipe! */
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits + 1u);

    /* Battery drops 73 -> 72 while staying in LV Zoom: calls FN_APPLV_REDRAW(5) once! */
    sim_battery_samples[0] = sim_battery_samples[1] = 72u;
    pump_until_idle(11000u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "72") == 0);
    assert(sim_last_redraw_arg == 5u);

    sim_layout_mode = ZF_APPLV_LAYOUT_NORMAL;  /* Back to normal Video standby */
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    pump_until_idle(11200u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws); /* Zero flash returning from Zoom! */

    /* 8d. Movie Recording starts in State 3 (layout_mode = 10, 0x0A0341CF4E = 1, prop 0x230C = 4,
     *     red border = 1, 0x403FA654 wipes OSD plane WITHOUT tearing down FxGuiPool while
     *     owned_obj->dirty == 0): re-commits surgically via FN_SURFACE_RENDER + FN_COMMIT_SUBMIT
     *     with ZERO FN_APPLV_REDRAW (zero start-record flash!), stays 0-op across 1 Hz timecode ticks,
     *     and uses FN_APPLV_REDRAW(1) only when battery % drops 72 -> 71 during recording!
     */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    sim_layout_mode = ZF_APPLV_LAYOUT_MOVIE_REC; /* 10u */
    sim_state3_rec_flag = 1u;
    sim_d068[ZF_SHADOW_REC_BORDER_OFF] = 1u;
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u; /* Wiped by Nikon's 0x403FA654 while FxGuiPool stays intact! */
    assert(sim_our_obj[ZF_OBJ_DIRTY_OFF] == 0u);
    pump_until_idle(11400u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);        /* ZERO start-record flash! */
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits + 1u); /* Surgical 1-widget commit! */

    /* Steady-state 1 Hz recording ticks (0x4042D97C incremental timecode): ZERO UI ops! */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    pump_until_idle(11600u, FX_EVENT_TICK);
    pump_until_idle(11800u, FX_EVENT_TICK);
    pump_until_idle(12400u, FX_EVENT_TICK);
    assert(sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits);

    /* Battery % ticks down 72 -> 71 during active Movie Recording: uses FN_APPLV_REDRAW(1)! */
    sim_battery_samples[0] = sim_battery_samples[1] = 71u;
    pump_until_idle(13500u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "71") == 0);
    assert(sim_last_redraw_arg == 1u);

    /* 8e. Movie-Record button pressed to STOP recording:
     *     Remains in State 3 (layout_mode == 10) while 0x0A0341CF4E -> 0, prop 0x230C -> 1,
     *     red border -> 0, and Nikon's 0x403FA654 wipes OSD without pool teardown:
     *     recovers via FN_SURFACE_RENDER + FN_COMMIT_SUBMIT with ZERO FN_APPLV_REDRAW,
     *     and recovers again with ZERO FN_APPLV_REDRAW when returning to State 0 (layout_mode == 0)!
     */
    sim_state3_rec_flag = 0u;
    sim_d068[ZF_SHADOW_REC_BORDER_OFF] = 0u;
    sim_d068[0x183u] ^= 0xffu;
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    pump_until_idle(13700u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws); /* ZERO stop-record flash! */
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits + 1u);
    pump_until_idle(13900u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits + 1u);

    /* State 3 -> State 0 return (layout_mode 10 -> 0 + OSD clear): recovers with ZERO flash! */
    sim_layout_mode = ZF_APPLV_LAYOUT_NORMAL;
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    pump_until_idle(14100u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits + 2u);

    /* 8f. In-place Video 16:9 letterbox bar clear (wid 0x27 @ 0x4041E684 -> 0x403FA654 updating
     *     0x0A0341C8E4 in layout_mode == 0 with identical pool, battery rect, and text):
     *     recovers via FN_SURFACE_RENDER + FN_COMMIT_SUBMIT with ZERO FN_APPLV_REDRAW!
     */
    sim_letterbox_shadow[4] ^= 0x1eu;
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    pump_until_idle(14300u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits + 1u);
    pump_until_idle(14500u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits + 1u);

    /* 8g. Dynamic label slot 280 cleared externally while owned_label_buf != 0: reloads cleanly! */
    sim_label_len = 0u;
    memset(sim_label_chars, 0, sizeof(sim_label_chars));
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    pump_until_idle(14700u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(strcmp(sim_label_chars, "71") == 0);

    /* 8h. Full Matrix Verification Across Photo & Video x Rear Screen (LCD) & Viewfinder (EVF)
     *     x Exposure Modes M (0x0B), A (0x0A), S (0x09), P (0x08), and AUTO (0x00):
     *     - Every mode flushes Plane 2 (plane_mask = 2u) directly via 0x403F9D98(0x403F9D34, 2, mask)
     *       (mask = 1u LCD, 4u EVF) without depending on 0x4041C72C / Timer 0x18 / wid 0x03!
     *     - In Photo AUTO (0x00) on Rear Screen (LCD), wid 0x30 (Auto Scene Selector) & wid 0x33
     *       (Auto Subject Detection) are active at (584, 388, 620, 424) (36x36 black backdrop):
     *         * 2-digit ("71"): uses 0x4B6 (22 px) at x = 632..660, y = 395..423 (strictly > 620!).
     *         * 3-digit ("100"): steps cleanly left of 584..620 -> x = 540..584 (tx1 <= 584!),
     *           and if wid 0x2B/0x44 (540, 388, 576, 424) is also active, steps to x = 496..540!
     *         * Hardware USB-PD (sub4[+1] == 1 with {0,0,0,0} child rect): preserves full 628..716
     *           battery compound AND steps cleanly left of 584..620 (x = 552..584)!
     *     - In Photo Viewfinder (EVF, 1280x960) with Card Slot wid 0x14 at (1100, 915, 1122, 955)
     *       and wid 0x30/0x33 at (1190, 858, 1226, 894) (above battery):
     *         * 2-digit ("71"): keeps 28 px (0x4AD) at x = 1138..1170 (> 1122!).
     *         * 3-digit ("100"): uses 22 px (0x4B6) at x = 1132..1170 (> 1122, clear of [ 999 ] 1083!).
     *     - In Video mode: Rear Screen (LCD) renders ABOVE & CENTERED across M, A, S, P, AUTO;
     *       Viewfinder (EVF) renders BESIDE battery across M, A, S, P, AUTO!
     */
    static const uint8_t all_modes[] = {
        ZF_EXP_MODE_M, ZF_EXP_MODE_A, ZF_EXP_MODE_S, ZF_EXP_MODE_P, ZF_EXP_MODE_AUTO
    };
    uint64_t t_dial = 14900u;

    for (uint32_t is_movie = 0u; is_movie <= 1u; ++is_movie) {
        for (uint32_t is_evf = 0u; is_evf <= 1u; ++is_evf) {
            sim_c9b0_movie = (uint8_t)is_movie;
            sim_d068[ZF_SHADOW_MOVIE_SEL_OFF] = (uint8_t)is_movie;
            configure_dual_lcd_evf_hardware_widget(
                0u, 0x096fu,
                628u, is_movie ? 444u : 394u, 716u, is_movie ? 476u : 426u,
                1138u, is_movie ? 847u : 919u, 1226u, is_movie ? 879u : 951u,
                (uint8_t)is_evf);

            for (uint32_t mi = 0u; mi < sizeof(all_modes); ++mi) {
                uint8_t mode = all_modes[mi];
                clear_sim_neighbors();
                if (!is_movie) {
                    /* Photo EVF always has Card Slot wid 0x14 at (1100, 915, 1122, 955) */
                    configure_sim_neighbor_sub(0u /* wid 0x14 */, 0u, 1u,
                                               694u, 432u, 716u, 472u,
                                               1100u, 915u, 1122u, 955u);
                }
                if (mode == ZF_EXP_MODE_AUTO) {
                    /* AUTO enables wid 0x30 (Auto Scene) & wid 0x33 (Subject Det) */
                    configure_sim_neighbor_sub(2u /* wid 0x30 */, 0u, 1u,
                                               584u, is_movie ? 382u : 388u, 620u, is_movie ? 418u : 424u,
                                               1190u, 858u, 1226u, 894u);
                    configure_sim_neighbor_sub(3u /* wid 0x33 */, 0u, 1u,
                                               584u, is_movie ? 382u : 388u, 620u, is_movie ? 418u : 424u,
                                               1190u, 858u, 1226u, 894u);
                }
                /* Real C3.01 live behavior: D068[+0x00] stays 0 in ALL modes;
                 * live exposure mode sits at C9B0/D068[+0x02] (P=0,S=1,A=2,M=3,AUTO=4).
                 * Models the worst-case "poll missed the D068 inversion window" transition!
                 */
                sim_d068[ZF_SHADOW_PROP230B_OFF] = 0u;
                sim_c9b0_exp_mode = mode;
                sim_d068[ZF_SHADOW_EXP_MODE_OFF] = mode;
                sim_offscreen_has_our_glyphs = 0u;
                sim_hw_osd_has_our_glyphs = 0u;
                pump_until_idle(t_dial, FX_EVENT_TICK);
                t_dial += 200u;

                assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
                assert(sim_last_present_plane_mask == ZF_OSD_PLANE_APPLV);
                assert(sim_last_present_surf_mask == (is_evf ? SURF_MASK_EVF : SURF_MASK_LCD));

                if (is_movie && !is_evf) {
                    /* Video Rear Screen ONLY: above (ty0 = 415) & centered on 657..716 */
                    assert(sim_last_bounds[0] == 673u && sim_last_bounds[1] == 415u);
                    assert(sim_last_bounds[2] == 705u && sim_last_bounds[3] == 449u);
                } else if (!is_movie && !is_evf && mode == ZF_EXP_MODE_AUTO) {
                    /* Photo Rear Screen AUTO ("71"): 22 px font inside 621..656, ZERO overlap with 584..620! */
                    assert(sim_label_font == ZF_FONT_NUM_22_LEFT);
                    assert(sim_last_bounds[0] == 632u && sim_last_bounds[2] == 660u);
                    assert(sim_last_bounds[0] > 620u);
                } else if (is_evf) {
                    /* Photo & Video EVF: beside battery in 28 px font, > 1122 */
                    assert(sim_label_font == ZF_FONT_NUM_28_LEFT);
                    assert(sim_last_bounds[0] == 1138u && sim_last_bounds[2] == 1170u);
                } else {
                    /* Photo Rear Screen M, A, S, P: beside battery in 28 px font */
                    assert(sim_label_font == ZF_FONT_NUM_28_LEFT);
                    assert(sim_last_bounds[0] == 628u && sim_last_bounds[2] == 660u);
                }
            }
        }
    }

    /* 8i. Photo AUTO (ZF_EXP_MODE_AUTO=4) 100% 3-digit & Hardware {0,0,0,0}-rect USB-PD Obstacle Avoidance: */
    sim_c9b0_movie = 0u;
    sim_d068[ZF_SHADOW_MOVIE_SEL_OFF] = 0u;
    sim_d068[ZF_SHADOW_PROP230B_OFF] = 0u;
    sim_c9b0_exp_mode = ZF_EXP_MODE_AUTO;
    sim_d068[ZF_SHADOW_EXP_MODE_OFF] = ZF_EXP_MODE_AUTO;
    sim_battery_samples[0] = sim_battery_samples[1] = 100u;
    clear_sim_neighbors();
    configure_sim_neighbor_sub(0u, 0u, 1u, 694u, 432u, 716u, 472u, 1100u, 915u, 1122u, 955u);
    configure_sim_neighbor_sub(2u, 0u, 1u, 584u, 388u, 620u, 424u, 1190u, 858u, 1226u, 894u);
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 394u, 716u, 426u,
                                           1138u, 919u, 1226u, 951u,
                                           0u /* Photo LCD */);
    pump_until_idle(t_dial + 1100u, FX_EVENT_TICK);
    t_dial += 1300u;
    assert(hud_visible == 1u && strcmp(sim_label_chars, "100") == 0);
    /* Active wid 0x30 (584..620) leaves 37 px to bx0=657 -> shrinks to 18 px (0x4BC) right beside icon! */
    assert(sim_label_font == ZF_FONT_NUM_18_LEFT);
    assert(sim_last_bounds[0] == 625u && sim_last_bounds[2] == 660u); /* Zero overlap with 584..620! */

    /* Photo EVF @ 100% with Card Slot (1100..1122): fits cleanly in 1123..1170 using 22 px (0x4B6)! */
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 394u, 716u, 426u,
                                           1138u, 919u, 1226u, 951u,
                                           1u /* Photo EVF */);
    pump_until_idle(t_dial, FX_EVENT_TICK);
    t_dial += 200u;
    assert(sim_label_font == ZF_FONT_NUM_22_LEFT);
    assert(sim_last_bounds[0] == 1132u && sim_last_bounds[2] == 1170u); /* > 1122 Card Slot! */

    /* Photo LCD AUTO @ 85% with real Zf hardware {0,0,0,0}-rect USB-PD (sub4[+1]=1):
     * Preserves 628..716 USB-PD slot AND steps left of active wid 0x30 (584..620) -> 552..584!
     */
    sim_battery_samples[0] = sim_battery_samples[1] = 85u;
    clear_sim_neighbors();
    configure_sim_neighbor_sub(2u, 0u, 1u, 584u, 388u, 620u, 424u, 1190u, 858u, 1226u, 894u);
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 394u, 716u, 426u,
                                           1138u, 919u, 1226u, 951u,
                                           0u /* Photo LCD */);
    sim_widgets[0][4u * ZF_BATTERY_SUB_STRIDE + ZF_SUB_ACTIVE_OFF] = 1u; /* sub4 active, rect = {0,0,0,0}! */
    pump_until_idle(t_dial + 1100u, FX_EVENT_TICK);
    t_dial += 1300u;
    assert(strcmp(sim_label_chars, "85") == 0);
    assert(sim_last_bounds[0] == 552u && sim_last_bounds[2] == 584u);

    /* Case B: Mode Dial Guide ON (State 9: layout_mode = 3, page = 0x21) when rotating into A (0x0A),
     * then dismissing Mode Guide back to State 0 in A mode -> presents Plane 2 cleanly!
     */
    clear_sim_neighbors();
    sim_widgets[0][4u * ZF_BATTERY_SUB_STRIDE + ZF_SUB_ACTIVE_OFF] = 0u;
    sim_applv_state = 9u;
    sim_layout_mode = 3u;
    sim_top_page_id = 0x0021u;
    pump_until_idle(t_dial, FX_EVENT_TICK);
    t_dial += 200u;
    assert(hud_visible == 0u && sim_last_visible == 0u);
    sim_applv_state = 0u;
    sim_layout_mode = ZF_APPLV_LAYOUT_NORMAL;
    sim_top_page_id = ZF_LIVEVIEW_PAGE_ID;
    sim_c9b0_exp_mode = ZF_EXP_MODE_A;
    sim_d068[ZF_SHADOW_EXP_MODE_OFF] = ZF_EXP_MODE_A;
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    pump_until_idle(t_dial, FX_EVENT_TICK);
    t_dial += 200u;
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);

    /* Case C: Connectivity icon (wid 0x30/0x33) 2000 ms blink hysteresis & clean AUTO layout:
     *   1. Within 2000 ms of wid 0x30 going inactive, hysteresis keeps compact 22 px (0x4B6) clear of 584..620.
     *   2. Once > 2000 ms elapses with no connectivity icon active, Photo LCD AUTO uses full 28 px (0x4AD)
     *      right beside the battery shell (628..660) with ZERO bogus empty hole!
     */
    clear_sim_neighbors();
    sim_c9b0_exp_mode = ZF_EXP_MODE_AUTO;
    sim_d068[ZF_SHADOW_EXP_MODE_OFF] = ZF_EXP_MODE_AUTO;
    sim_applv_state = 6u;
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    pump_until_idle(t_dial, FX_EVENT_TICK);
    t_dial += 200u;
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_label_font == ZF_FONT_NUM_22_LEFT);
    assert(sim_last_bounds[0] > 620u);
    /* Advance past 2000 ms hysteresis window -> full 28 px right next to battery shell! */
    t_dial += 2200u;
    pump_until_idle(t_dial, FX_EVENT_TICK);
    t_dial += 200u;
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_label_font == ZF_FONT_NUM_28_LEFT);
    assert(sim_last_bounds[0] == 628u && sim_last_bounds[2] == 660u);

    /* Case D: In-flight 0x404344E0 shadow inversion (D068 := ~C9B0) on a same-mode full wipe:
     *   1. While D068 is inverted, module defers (0 surface renders) and sets pending_wipe_recovery.
     *   2. Once stock finishes wiping and re-syncs D068 == C9B0 (same mode!), module recovers
     *      immediately with ZERO FN_APPLV_REDRAW!
     */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    sim_d068[ZF_SHADOW_PROP230B_OFF] = 0xffu;
    sim_d068[ZF_SHADOW_EXP_MODE_OFF] = (uint8_t)~sim_c9b0_exp_mode;
    sim_d068[ZF_SHADOW_MOVIE_SEL_OFF] = (uint8_t)~sim_c9b0_movie;
    sim_offscreen_has_our_glyphs = 0u;
    sim_hw_osd_has_our_glyphs = 0u;
    pump_until_idle(t_dial, FX_EVENT_TICK);
    t_dial += 50u;
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits); /* Deferred during inversion! */
    assert(pending_wipe_recovery == 1u);
    sim_d068[ZF_SHADOW_PROP230B_OFF] = 0u;
    sim_d068[ZF_SHADOW_EXP_MODE_OFF] = sim_c9b0_exp_mode;
    sim_d068[ZF_SHADOW_MOVIE_SEL_OFF] = sim_c9b0_movie;
    pump_until_idle(t_dial, FX_EVENT_TICK);
    t_dial += 200u;
    assert(hud_visible == 1u && sim_hw_osd_has_our_glyphs == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits + 1u);
    assert(pending_wipe_recovery == 0u);

    /* 9. FX_EVENT_STOP retires visible HUD object cleanly and flushes Plane 2! */
    pump_until_idle(t_dial + 300u, FX_EVENT_STOP);
    assert(stage == ST_STOPPED && hud_visible == 0u && sim_last_visible == 0u);

    /* 10. Pre-render port hook install, atomic anchor+mailbox arm, STOP restores port BEFORE hide,
     *     and retries transient restore errors (Bugs #1, #3, #10).
     */
    reset_all();
    sim_enable_port_hook = 1;
    sim_view_id = 1u; /* Not in Live View at boot -> hook installs with mailbox=0, anchor=0 */
    pump_until_idle(0u, FX_EVENT_INIT);
    assert(port_hook_installed == 1u);
    assert(sim_prerender_port == ZF_BATTERY_CAVE_ADDR);
    assert(sim_cave_upload_count == 1u);
    assert(rd_u64(sim_el1_scratch + SCRATCH_MAILBOX_OFF) == 0u);
    assert(rd_u64(sim_el1_scratch + SCRATCH_ANCHOR_OFF) == 0u);
    sim_view_id = ZF_SHOOTING_VIEW_ID;
    pump_until_idle(200u, FX_EVENT_TICK);
    assert(hud_visible == 1u);
    assert(rd_u64(sim_el1_scratch + SCRATCH_MAILBOX_OFF) == SIM_OUR_OBJ_ADDR);
    assert(rd_u64(sim_el1_scratch + SCRATCH_ANCHOR_OFF) == SIM_BARS_OBJ_ADDR);
    /* STOP with 2 transient port-restore failures: must retry, restore port BEFORE hide, then hide! */
    sim_fail_port_restore_left = 2;
    sim_record_port_restored_before_hide = 1;
    sim_saw_hide_while_port_hooked = 0;
    pump_until_idle(400u, FX_EVENT_STOP);
    assert(stage == ST_STOPPED && port_hook_installed == 0u);
    assert(sim_prerender_port == ZF_GUI_PRERENDER_STOCK_FN);
    assert(sim_saw_hide_while_port_hooked == 0);
    assert(hud_visible == 0u && sim_last_visible == 0u);

    /* 11. Reload within one boot while port STILL points at cave: MUST unhook port BEFORE cave upload!
     *     Also verify foreign non-zero cave occupant fails closed without overwriting cave or port!
     */
    reset_all();
    sim_enable_port_hook = 1;
    sim_prerender_port = ZF_BATTERY_CAVE_ADDR;
    put_u32(sim_cave_mem, STUB_FIRST_INSN);
    pump_until_idle(0u, FX_EVENT_INIT);
    assert(port_hook_installed == 1u);
    assert(sim_port_restore_count == 1u); /* Unhooked before upload (assert inside FX_BIND_STORE also verified!) */
    assert(sim_cave_upload_count == 1u);
    assert(sim_prerender_port == ZF_BATTERY_CAVE_ADDR);

    reset_all();
    sim_enable_port_hook = 1;
    put_u32(sim_cave_mem, 0xdeadbeefu); /* Foreign occupant in cave */
    pump_until_idle(0u, FX_EVENT_INIT);
    assert(port_hook_installed == 0u);
    assert(sim_cave_upload_count == 0u);
    assert(sim_prerender_port == ZF_GUI_PRERENDER_STOCK_FN);

    /* 12. Runtime menu toggle (ST_UI_ENABLE) failure must NOT kill module into ST_DISABLED (Bug #2)! */
    reset_all();
    sim_enable_port_hook = 1;
    pump_until_idle(0u, FX_EVENT_INIT);
    pump_until_idle(200u, FX_EVENT_TICK);
    assert(startup_done == 1u && hud_visible == 1u && port_hook_installed == 1u);
    sim_ui_event = (FxUiEvent){ .serial = 1u, .control = UI_ENABLE_ID, .event = FX_INPUT_CHANGE, .value = 0u };
    sim_has_ui_event = 1;
    sim_fail_ui_put_once = 1;
    pump_until_idle(400u, FX_EVENT_TICK);
    assert(stage != ST_DISABLED && stage != ST_STOPPED);
    pump_until_idle(600u, FX_EVENT_TICK);
    assert(hud_visible == 0u && sim_last_visible == 0u);

    /* 13. Partial UI op failure after UOP_SET_VISIBLE(1) + UOP_SURF_RENDER (COMMIT_SUBMIT fails):
     *     hud_visible stays 1, next measure hides before moving to x=0, and STOP hides cleanly (Bug #4)!
     */
    card_reset();
    reset_all();
    sim_view_id = 1u;
    pump_until_idle(0u, FX_EVENT_INIT);
    sim_view_id = ZF_SHOOTING_VIEW_ID;
    sim_fail_ui_fn_once = (int)(FN_COMMIT_SUBMIT + 1u);
    pump_until_idle(200u, FX_EVENT_TICK);
    assert(sim_fail_ui_fn_once == 0); /* Confirmed COMMIT_SUBMIT failed right after UOP_SET_VISIBLE(1) + UOP_SURF_RENDER! */
    assert(hud_visible == 1u && sim_last_visible == 1u);
    /* Battery changes to uncached "64": prepare_measure_sequence MUST hide before measuring (assert in FN_MEASURE_TEXT)! */
    sim_battery_samples[0] = sim_battery_samples[1] = 64u;
    pump_until_idle(1400u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "64") == 0);

    /* 14. Non-wiping overlay hide + battery % change while hidden: MUST erase old glyphs on return (Bug #5)! */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    sim_top_page_overlay_surf = UINT64_C(0x0a03456c30);
    pump_until_idle(1600u, FX_EVENT_TICK);
    assert(hud_visible == 0u && sim_last_visible == 0u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    sim_battery_samples[0] = sim_battery_samples[1] = 63u;
    sim_top_page_overlay_surf = 0u;
    pump_until_idle(2800u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "63") == 0);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws + 1u); /* Erased stale "64" before drawing "63"! */

    /* 15. Transient RAM read errors in ST_READ_APPLV_PTR / ST_READ_POOL_SLOT / ST_READ_OSD_SHADOW_A
     *     must NOT drop owned_obj ownership or flash the HUD with FN_APPLV_REDRAW (Bugs #6 & #7)!
     */
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    sim_fail_ram_addr_once_active = 1;
    sim_fail_ram_addr_once = ZF_APPLV_PAGE_PTR_ADDR;
    pump_until_idle(3000u, FX_EVENT_TICK);
    assert(owned_obj == SIM_OUR_OBJ_ADDR && hud_visible == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    sim_fail_ram_addr_once_active = 1;
    sim_fail_ram_addr_once = SIM_POOL_PTRS_ADDR + (uint64_t)ZF_GUI_POOL_OUR_SLOT * 8u;
    pump_until_idle(3200u, FX_EVENT_TICK);
    assert(owned_obj == SIM_OUR_OBJ_ADDR && hud_visible == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    sim_fail_ram_addr_once_active = 1;
    sim_fail_ram_addr_once = ZF_APPLV_LETTERBOX_SHADOW_ADDR;
    pump_until_idle(3400u, FX_EVENT_TICK);
    assert(owned_obj == SIM_OUR_OBJ_ADDR && hud_visible == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);

    /* 16. Low-battery blinking icon (0x0973, sub2[+2]==1, sub2[+1]==0, vis==0 during blink-off):
     *     keeps red battery number steady with ZERO 1 Hz FN_APPLV_REDRAW flashes (Bug #8)!
     */
    sim_battery_samples[0] = sim_battery_samples[1] = 2u;
    configure_active_widget(0u, 0x0973u, 628u, 716u, 664u, 394u, 716u, 426u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    pump_until_idle(4600u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "2") == 0 && sim_last_fg_color == ZF_PALETTE_LOW_RED);
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    /* Blink OFF phase: 0x4041F5E0 clears sub2[+1] and hides bars/container while sub2[+2] stays 1 */
    sim_widgets[0][2u * ZF_BATTERY_SUB_STRIDE + ZF_SUB_ACTIVE_OFF] = 0u;
    sim_widgets[0][2u * ZF_BATTERY_SUB_STRIDE + ZF_SUB_BLINK_OFF] = 1u;
    sim_bars_obj[ZF_OBJ_VISIBLE_OFF] = 0u;
    sim_cont_obj[ZF_OBJ_VISIBLE_OFF] = 0u;
    pump_until_idle(4800u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_last_visible == 1u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits);
    /* DISP Info-Off clears BOTH sub2[+1] and sub2[+2]: MUST still hide and erase cleanly! */
    sim_widgets[0][2u * ZF_BATTERY_SUB_STRIDE + ZF_SUB_BLINK_OFF] = 0u;
    pump_until_idle(5000u, FX_EVENT_TICK);
    assert(hud_visible == 0u && sim_last_visible == 0u);
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws + 1u);

    /* 17. Blinking connectivity icon (wid 0x30 toggling 1 -> 0 -> 1 within 2000 ms) must cause
     *     ZERO fast-path FN_SURFACE_RENDER overdraws (no OpenVG jagged-edge AA accumulation),
     *     and rotating Landscape -> Portrait must NOT apply stale landscape hysteresis rect (Bug #9)!
     */
    sim_battery_samples[0] = sim_battery_samples[1] = 85u;
    configure_dual_lcd_evf_hardware_widget(0u, 0x0971u,
                                           628u, 394u, 716u, 426u,
                                           1138u, 919u, 1226u, 951u, 0u);
    clear_sim_neighbors();
    configure_sim_neighbor_sub(2u, 0u, 1u, 584u, 388u, 620u, 424u, 1190u, 858u, 1226u, 894u);
    pump_until_idle(6200u, FX_EVENT_TICK);
    assert(hud_visible == 1u && sim_label_font == ZF_FONT_NUM_22_LEFT);
    prev_commits = sim_ui_calls[FN_SURFACE_RENDER];
    prev_redraws = sim_ui_calls[FN_APPLV_REDRAW];
    /* Blink OFF -> ON -> OFF within 2000 ms */
    configure_sim_neighbor_sub(2u, 0u, 0u, 584u, 388u, 620u, 424u, 1190u, 858u, 1226u, 894u);
    pump_until_idle(6400u, FX_EVENT_TICK);
    configure_sim_neighbor_sub(2u, 0u, 1u, 584u, 388u, 620u, 424u, 1190u, 858u, 1226u, 894u);
    pump_until_idle(6600u, FX_EVENT_TICK);
    configure_sim_neighbor_sub(2u, 0u, 0u, 584u, 388u, 620u, 424u, 1190u, 858u, 1226u, 894u);
    pump_until_idle(6800u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_SURFACE_RENDER] == prev_commits); /* ZERO overdraws during 1 Hz blink! */
    assert(sim_ui_calls[FN_APPLV_REDRAW] == prev_redraws);
    /* Rotate to Portrait while landscape hysteresis is still active: must NOT inherit landscape rect! */
    configure_active_widget(0u, 0x0971u, 388u, 476u, 424u, 582u, 476u, 614u, SIM_SURFACE_LCD_ADDR, 0u, 0u);
    pump_until_idle(7000u, FX_EVENT_TICK);
    assert(sim_label_font == ZF_FONT_NUM_28_LEFT);

    /* 18. ST_READ_MEASURED failure must NOT poison measure_cache with fallback width (Bug #11)! */
    sim_battery_samples[0] = sim_battery_samples[1] = 41u;
    sim_fail_mem_read_once = 1;
    pump_until_idle(8200u, FX_EVENT_TICK);
    assert(lookup_measured_width(ZF_FONT_NUM_28_LEFT, "41") == 0u);
    /* Next poll with working memory read caches the real measured width (28 px for 2 digits) */
    pump_until_idle(8400u, FX_EVENT_TICK);
    assert(lookup_measured_width(ZF_FONT_NUM_28_LEFT, "41") == 28u);

    /* 19. Disarm failure before mutation must abort safely without mutating owned_obj (Bug #10)! */
    reset_all();
    sim_enable_port_hook = 1;
    pump_until_idle(0u, FX_EVENT_INIT);
    pump_until_idle(200u, FX_EVENT_TICK);
    assert(hud_visible == 1u && rd_u64(sim_el1_scratch + SCRATCH_MAILBOX_OFF) == SIM_OUR_OBJ_ADDR);
    uint32_t prev_set_bounds = sim_ui_calls[FN_SET_BOUNDS];
    sim_battery_samples[0] = sim_battery_samples[1] = 86u;
    sim_fail_mailbox_disarm_once = 1;
    pump_until_idle(1400u, FX_EVENT_TICK);
    assert(sim_ui_calls[FN_SET_BOUNDS] == prev_set_bounds); /* Aborted without mutating while armed! */
    /* Retry on next poll succeeds cleanly */
    pump_until_idle(1600u, FX_EVENT_TICK);
    assert(hud_visible == 1u && strcmp(sim_label_chars, "86") == 0);
    pump_until_idle(1800u, FX_EVENT_STOP);
    assert(stage == ST_STOPPED && port_hook_installed == 0u && sim_prerender_port == ZF_GUI_PRERENDER_STOCK_FN);

    printf("OK: zf-battery host fixture passed all LCD + EVF + HDMI, Video-LCD above-centered, M/A/S/P/AUTO Plane-2 present, AUTO neighbor avoidance, Movie REC, zero-flash, port-hook, and fault-injection regression scenarios\n");
    return 0;
}
