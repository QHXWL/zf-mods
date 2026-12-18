#ifndef ZF_BATTERY_HUD_CONFIG_H
#define ZF_BATTERY_HUD_CONFIG_H

#include "nlr.h"

#define BATTERY_HUD_ABI 10u
#define BATTERY_HUD_STATUS_BYTES 48u
#define BATTERY_HUD_CONFIG "APPS/BATTERY.CFG"

enum {
    BATTERY_HUD_GET = 0,
    BATTERY_HUD_SET = 1
};

/* A missing or invalid file keeps the original module's default, On. */
static inline int32_t battery_config_read(const struct nlr_api *api)
{
    int fd = api->fs_open(BATTERY_HUD_CONFIG, NLR_OPEN_READ);
    if (fd < 0)
        return fd;
    char value = 0;
    int size = api->fs_seek(fd, 0, NLR_SEEK_END);
    int got = size == 1 && api->fs_seek(fd, 0, NLR_SEEK_SET) == 0
        ? api->fs_read(fd, &value, 1u) : -NLR_API_EIO;
    if (api->fs_close(fd) || got != 1 || (value != '0' && value != '1'))
        return -NLR_API_EIO;
    return value - '0';
}

#endif
