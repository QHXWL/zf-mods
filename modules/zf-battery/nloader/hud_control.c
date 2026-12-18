/* Companion menu for the Nikon Zf C 3.01 Battery HUD. */
#include "hud_config.h"

static int battery_config_save(const struct nlr_api *api, int32_t on)
{
    char value = on ? '1' : '0';
    /* This app alone owns the file, whose whole record is a single byte. */
    int fd = api->fs_open(BATTERY_HUD_CONFIG, NLR_OPEN_WRITE);
    if (fd < 0)
        return fd;
    int written = api->fs_write(fd, &value, 1u);
    int closed = api->fs_close(fd);
    if (written != 1 || closed || battery_config_read(api) != on)
        return -NLR_API_EIO;
    return 0;
}

static void format_status(char *out, uint32_t cap, const char *status,
                          const char *suffix)
{
    const char *parts[] = {"Live status: ", status, suffix};
    uint32_t pos = 0;
    for (unsigned part = 0; part < sizeof(parts) / sizeof(parts[0]); ++part) {
        const char *s = parts[part];
        while (*s && pos + 1u < cap)
            out[pos++] = *s++;
    }
    out[pos] = '\0';
}

int32_t nlr_app_main(const struct nlr_api *api)
{
    if (!api || api->abi < BATTERY_HUD_ABI || !api->gui_resident_control)
        return 103;

    char status[BATTERY_HUD_STATUS_BYTES] = {0};
    int32_t on = api->gui_resident_control(BATTERY_HUD_GET, 0, status, sizeof(status));
    if (on < 0) {
        const char *rows[] = {"Enable the Battery HUD extension"};
        return api->ui_list("Battery display", rows, 1u, 0u) < 0 ? 103 : 0;
    }
    int32_t selected = 0;
    const char *suffix = "";
    for (;;) {
        char status_row[NLR_LIST_TEXT_MAX + 1u];
        format_status(status_row, sizeof(status_row), status, suffix);
        const char *rows[] = {
            on ? "Battery number: On" : "Battery number: Off", status_row
        };
        selected = api->ui_list("Battery display", rows, 2u, (uint32_t)selected);
        if (selected == NLR_LIST_BACK)
            return 0;
        if (selected < 0) {
            /* On a profile with no app lists, the app details' Settings
             * choice still supplies an explicit selection for this run. */
            int32_t setting = api->setting("show-battery");
            if (setting == 0 || setting == 1) {
                if (api->gui_resident_control(BATTERY_HUD_SET, setting, 0, 0) < 0)
                    return 103;
                if (battery_config_save(api, setting))
                    return 104;
            }
            return setting == 0 ? 106 : setting == 1 ? 105 : 107;
        }
        if (selected == 0) {
            on = api->gui_resident_control(BATTERY_HUD_SET, !on, 0, 0);
            if (on < 0)
                return 103;
            suffix = battery_config_save(api, on) ? " (save err)" : " (saved)";
            /* The toggle is live when the menu closes. The GUI tick may
             * still be consuming the previous snapshot in this turn. */
            status[0] = '\0';
            if (on)
                format_status(status, sizeof(status), "Standby", "");
        } else if (selected == 1) {
            on = api->gui_resident_control(BATTERY_HUD_GET, 0, status, sizeof(status));
            if (on < 0)
                return 103;
        } else {
            return 0;
        }
    }
}
