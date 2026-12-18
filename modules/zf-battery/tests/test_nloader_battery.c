#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "nlr.h"

static uint32_t samples[2];
static unsigned reads;
static int32_t list_result;
static char shown[32];

static uint32_t read_fixture(void)
{
    assert(reads < 2);
    return samples[reads++];
}

#define ZF_BATTERY_READ_PERCENT() read_fixture()
#include "../nloader/battery.c"

static int32_t show_list(const char *title, const char *const *rows,
                         uint32_t count, uint32_t selected)
{
    assert(!strcmp(title, "Battery"));
    assert(count == 1 && selected == 0);
    snprintf(shown, sizeof(shown), "%s", rows[0]);
    return list_result;
}

static void run(uint32_t first, uint32_t second, int32_t ui_result,
                int32_t exit_code, const char *label)
{
    const struct nlr_api api = {.abi = 4u, .ui_list = show_list};
    samples[0] = first;
    samples[1] = second;
    reads = 0;
    list_result = ui_result;
    shown[0] = '\0';
    assert(nlr_app_main(&api) == exit_code);
    assert(reads == 2);
    assert(!strcmp(shown, label));
}

int main(void)
{
    const struct nlr_api old_api = {.abi = 2u};
    assert(nlr_app_main(NULL) == -NLR_API_ENOSYS);
    assert(nlr_app_main(&old_api) == -NLR_API_ENOSYS);
    assert(reads == 0);

    for (uint32_t percent = 0; percent <= 100; ++percent) {
        char label[24];
        snprintf(label, sizeof(label), "Charge: %u%%", (unsigned)percent);
        run(percent, percent, NLR_LIST_BACK, 0, label);
        run(percent, percent, -NLR_API_ENOSYS, percent ? (int32_t)percent : 101, label);
    }
    run(54, 55, NLR_LIST_BACK, 0, "Charge unavailable");
    run(54, 55, -NLR_API_ENOSYS, 102, "Charge unavailable");
    run(101, 101, -NLR_API_ENOSYS, 102, "Charge unavailable");
    puts("NLoader battery app tests passed");
}
