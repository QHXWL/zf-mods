/* Nikon Zf C 3.01 battery readout for NLoader. See ../NOTICE.md. */
#include "nlr.h"
#include "zf_battery_pins.h"

#define BATTERY_MAX_PERCENT 100u
#define BATTERY_EMPTY_RESULT 101
#define BATTERY_UNAVAILABLE_RESULT 102

#ifndef ZF_BATTERY_READ_PERCENT
#define ZF_BATTERY_READ_PERCENT() \
    (*(volatile const uint32_t *)(uintptr_t)ZF_BATTERY_PERCENT_ADDR)
#endif

int32_t nlr_app_main(const struct nlr_api *api)
{
    if (!api || api->abi < 4u)
        return -NLR_API_ENOSYS;

    const uint32_t first = ZF_BATTERY_READ_PERCENT();
    const uint32_t second = ZF_BATTERY_READ_PERCENT();
    const int valid = first == second && second <= BATTERY_MAX_PERCENT;

    char charge[sizeof("Charge: 100%")];
    const char *row = "Charge unavailable";
    if (valid) {
        unsigned pos = sizeof("Charge: ") - 1u;
        for (unsigned i = 0; i < pos; ++i)
            charge[i] = "Charge: "[i];
        if (second == 100u)
            charge[pos++] = '1';
        if (second >= 10u)
            charge[pos++] = (char)('0' + (second / 10u) % 10u);
        charge[pos++] = (char)('0' + second % 10u);
        charge[pos++] = '%';
        charge[pos] = '\0';
        row = charge;
    }

    if (api->ui_list && api->ui_list("Battery", &row, 1u, 0u) >= 0)
        return 0;

    /* The current Zf profile cannot open an SDK list. Its details screen
     * keeps a nonzero exit code as the result after the program returns. */
    if (!valid)
        return BATTERY_UNAVAILABLE_RESULT;
    return second ? (int32_t)second : BATTERY_EMPTY_RESULT;
}
