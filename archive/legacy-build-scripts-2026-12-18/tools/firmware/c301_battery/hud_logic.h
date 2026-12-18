/* Pure decision logic for the firmware-owned battery percentage overlay.
 *
 * This header is compiled twice:
 *   - into native.c for the camera (AArch64, freestanding), and
 *   - into the host regression test (tests/test_build.py) with plain cc.
 *
 * Keep every function free of side effects and of any absolute address so the
 * host build can exercise exactly the same code the camera runs.
 */
#ifndef ZF_C301_BATTERY_HUD_LOGIC_H
#define ZF_C301_BATTERY_HUD_LOGIC_H

#include <stdbool.h>
#include <stdint.h>

/* "100%" plus the terminating NUL. */
#define ZF_BATTERY_LABEL_BYTES 5u

/* The Setup toggle stores 1 for ON, matching the stock ON/OFF rows. */
static inline bool zf_battery_toggle_enabled(uint32_t carrier)
{
    return carrier == 1u;
}

/* BatteryCheckService.percent is a uint32 0..100. Two equal reads reject a
 * torn update. 0 is a valid reading (empty/unknown pack), not an error. */
static inline bool zf_battery_sample_ok(uint32_t first, uint32_t second)
{
    return first == second && first <= 100u;
}

/* The overlay replaces the stock battery glyph, so the anchor must be at least
 * as large as the widest label. The stock LCD/HDMI glyph box is 88x32 and the
 * bars-only footprint is 58x32; both pass. */
static inline bool zf_battery_rect_ok(int32_t x0, int32_t y0, int32_t x1, int32_t y1)
{
    return x1 >= x0 + 40 && y1 >= y0 + 18;
}

/* Writes "NN%" (or "100%") and returns the character count excluding the NUL.
 * Returns 0 and writes nothing for an out-of-range sample. */
static inline unsigned zf_battery_label(char out[ZF_BATTERY_LABEL_BYTES], uint32_t percent)
{
    unsigned n = 0;

    if (percent > 100u)
        return 0;
    if (percent == 100u)
        out[n++] = '1';
    if (percent >= 10u)
        out[n++] = (char)('0' + (percent / 10u) % 10u);
    out[n++] = (char)('0' + percent % 10u);
    out[n++] = '%';
    out[n] = 0;
    return n;
}

#endif /* ZF_C301_BATTERY_HUD_LOGIC_H */
