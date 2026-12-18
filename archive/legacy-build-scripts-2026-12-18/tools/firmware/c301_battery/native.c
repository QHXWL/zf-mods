/* Native C3.01 settings and APPLV callbacks. Runs inside the Nikon UI task. */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "hud_logic.h"
#include "zf_battery_pins.h"

#define SETUP_ITEM 0x5b00
/* Dormant vendor NVM slot (group 0x0E item 0x1C), chosen by the persistence and
   bug audits and verified here: the property resolver ignores bits[16:31], so
   every bank alias shares the RAM word.
     - 0x06000E5E was aliased by stock 0x07000E5E (prop_get 0x4058605C,
       prop_set 0x40586A34) - a live bank-7 video setting.
     - 0x06000E62 sits in the stock video mirror block (items 0x5E..0x63).
     - 0x06000E64 appears in the .data settings id tables.
   0x0E1C has zero validated-layer references, zero id literals under any bank,
   zero u16 tag fields and ROM default 0.  Descriptor 0x43DC76C8 is
   {type 9, size 4, value 0x0A03E4E110, aux 0x43DEA430}; group 0x0E flags 1
   means the word is serialised in main SNOR record 0x10.  Stock ON/OFF rows
   store 1 for ON. */
#define CARRIER_ID 0x06000e1c
#define CARRIER_ADDR UINT64_C(0x0a03e4e110)

#define LCD_SURFACE UINT64_C(0x0a0341d808)
#define HDMI_SURFACE UINT64_C(0x0a0341d920)
#define EVF_SURFACE UINT64_C(0x0a0341da38)

extern uint32_t prop_get(uint32_t id);
extern void prop_set(uint32_t id, uint32_t value);
/* 0x40FD920C: synchronous SNOR save.  prop_set only writes the RAM slot and
   appends to the property journal; the settings task flushes on its own
   schedule (menu exit / shutdown).  The other v2 carriers call this entry
   right after prop_set so the value reaches SNOR without relying on that. */
extern void snor_save(void);
extern uintptr_t stock_setup_summary(void *page);
extern void *row_text(void *page, unsigned item, unsigned child);
extern void draw_toggle_summary(void *text, unsigned enabled);
extern void redraw_selected_toggle(void *page, unsigned enabled);
extern unsigned stock_compound_render(void *obj, void *clip);
extern void load_ascii_slot(const char *text, unsigned slot, unsigned font);
extern void init_text(void *obj, const void *spec);
extern void bind_label(void *obj, unsigned kind, unsigned slot);
extern unsigned draw_text(void *obj, void *clip);
extern void destroy_text(void *obj);

static bool enabled(void)
{
    /* Read the property's value storage directly. This runs inside the
       30-60 Hz compound-render pass for every object, so it must not call
       prop_get() (that lookup stalled the UI task and blocked the menu).
       The registry record at 0x43DC7D00 binds 0x06000E5E to this address. */
    return zf_battery_toggle_enabled(*(volatile const uint32_t *)CARRIER_ADDR);
}

void battery_commit(void **event)
{
    /* The inherited Setup tab (donor row 15, "Save focus position") resolves
       the current row's item through the 0x42A0B604 item->property map.
       0x5B00 is not in that map, so the stock 0x4051C630 handler returned
       without a write. Write the carrier through the property API, force the
       synchronous SNOR save, then run the same row redraw the stock toggle
       uses.

       prop_set() writes the RAM slot and appends to the property journal; it
       does not flush.  The audit's G-B1 gate is exactly this: without
       snor_save() the value only survives if some later menu-exit/shutdown
       save-all runs.  Calling 0x40FD920C here makes the commit itself durable
       (same pattern as qm_commit/og_persist_commit in the v2 image). */
    uint32_t value = prop_get(CARRIER_ID) == 1u ? 0u : 1u;
    prop_set(CARRIER_ID, value);
    snor_save();
    if (event && *event)
        redraw_selected_toggle(*event, value);
}

uintptr_t battery_setup_summary(void *page)
{
    uintptr_t result = stock_setup_summary(page);
    void *text = row_text(page, SETUP_ITEM, 0x4917);
    if (text)
        draw_toggle_summary(text, enabled());
    return result;
}

struct rect {
    uint16_t x0, y0, x1, y1;
};

/* 0x403fb9a4 accepts a detached, 160-byte construction spec. */
struct text_spec {
    uint32_t id, type, asset, kind;
    struct rect bounds;
    uint32_t h_align, v_align, visible;
    uint32_t fg_mode, fg_color, bg_mode, bg_color;
    uint32_t reserved[11];
    uintptr_t parent;
    uint64_t trailing[7];
};
_Static_assert(sizeof(struct text_spec) == ZF_INIT_SPEC_BYTES, "FxGuiText spec size");
_Static_assert(offsetof(struct text_spec, parent) == ZF_SPEC_PARENT_OFF, "FxGuiText parent offset");

/* Widget 0x15..0x1A in 0x0A028369A0. Sub 0 is the type-13 compound container
 * that the surface walker renders; subs 1/2 are the shell and bars icons, and
 * sub 0's object is the only one whose parent is the target surface.
 *
 * The previous anchor required a live bars icon (sub 2 active, type 4, asset in
 * the battery-bar set). When the pack status is not qualified -- exactly the
 * QEMU stand-in case -- the container can still render while the bars icon is
 * absent, and that test rejected the only usable object. The container itself
 * is the anchor now. */
static unsigned battery_anchor(const void *obj)
{
    for (unsigned i = 0; i < ZF_BATTERY_WIDGET_COUNT; ++i) {
        uintptr_t sub = ZF_BATTERY_WIDGETS_ADDR + i * ZF_BATTERY_WIDGET_STRIDE;
        if (*(const void **)(sub + ZF_SUB_OBJECT_PTR_OFF) == obj)
            return i;
    }
    return ZF_BATTERY_WIDGET_COUNT;
}

/* USB Power Delivery badges occupy subs 3/4 of the same widget. Leave the
 * stock layout alone while either is shown; overlaying digits there would
 * collide with the plug glyphs. */
static bool battery_pd_shown(unsigned widget)
{
    uintptr_t base = ZF_BATTERY_WIDGETS_ADDR + widget * ZF_BATTERY_WIDGET_STRIDE;
    return *(const uint8_t *)(base + 3 * ZF_BATTERY_SUB_STRIDE + ZF_SUB_ACTIVE_OFF) != 0 ||
           *(const uint8_t *)(base + 4 * ZF_BATTERY_SUB_STRIDE + ZF_SUB_ACTIVE_OFF) != 0;
}

unsigned battery_compound_render(void *obj, void *clip)
{
    uint8_t *object = obj;
    if (!enabled() || clip || !object[ZF_OBJ_DIRTY_OFF] || !object[ZF_OBJ_VISIBLE_OFF])
        return stock_compound_render(obj, clip);

    uintptr_t parent = *(uintptr_t *)(object + ZF_OBJ_PARENT_OFF);
    if (parent != LCD_SURFACE && parent != HDMI_SURFACE && parent != EVF_SURFACE)
        return stock_compound_render(obj, clip);

    unsigned widget = battery_anchor(obj);
    if (widget == ZF_BATTERY_WIDGET_COUNT || battery_pd_shown(widget))
        return stock_compound_render(obj, clip);

    /* Stock data source, read directly: BatteryCheckService.percent. Two equal
       reads reject a torn update; this never calls prop_get(). */
    const volatile uint32_t *charge = (const volatile uint32_t *)ZF_BATTERY_PERCENT_ADDR;
    uint32_t first = *charge;
    uint32_t second = *charge;
    if (!zf_battery_sample_ok(first, second))
        return stock_compound_render(obj, clip);

    const struct rect *bounds = (const struct rect *)(object + ZF_OBJ_RECT_OFF);
    if (!zf_battery_rect_ok(bounds->x0, bounds->y0, bounds->x1, bounds->y1))
        return stock_compound_render(obj, clip);

    char label[ZF_BATTERY_LABEL_BYTES];
    if (zf_battery_label(label, first) == 0)
        return stock_compound_render(obj, clip);

    struct text_spec spec = {
        .type = ZF_OBJ_TYPE_HUD_TEXT,
        .bounds = *bounds,
        .h_align = ZF_H_ALIGN_LEFT,
        .v_align = ZF_V_ALIGN_TOP,
        .visible = 1,
        .fg_mode = 0x1000,
        .fg_color = first <= 20 ? ZF_PALETTE_LOW_RED :
                    parent == EVF_SURFACE ? ZF_PALETTE_WHITE_EVF : ZF_PALETTE_WHITE_LCD_HDMI,
        /* bg_mode 0 lets the stock text renderer run clear_rect with the
           transparent palette entry before the glyphs. The stock HUD redraws
           changing numbers in place with no box, so that path is the same
           erase used here; the frame with a real anchor must confirm that a
           value change (e.g. 87% -> 86%) leaves no ghost. */
        .bg_mode = 0,
        .bg_color = ZF_PALETTE_TRANSPARENT,
        .parent = parent,
    };
    /* Keep the temporary object outside the native pool and child list.
       Destroy its dynamic text context after the synchronous stock draw. */
    _Alignas(16) uint8_t text[280] = {0};
    load_ascii_slot(label, ZF_HUD_LABEL_SLOT, ZF_FONT_NUM_18_LEFT);
    init_text(text, &spec);
    bind_label(text, ZF_TEXT_KIND_DYNAMIC_SLOT, ZF_HUD_LABEL_SLOT);
    text[ZF_OBJ_DIRTY_OFF] = 1;
    unsigned result = draw_text(text, NULL);
    destroy_text(text);

    /* The stock compound render is deliberately not called: the label replaces
       the battery glyph and its children. Re-dirty the container so the next
       pass clears and redraws the digits as the percentage changes. */
    object[ZF_OBJ_DIRTY_OFF] = 1;
    return result;
}
