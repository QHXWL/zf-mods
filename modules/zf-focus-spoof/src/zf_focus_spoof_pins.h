/* Nikon Zf C 3.01 runtime pins for zf-focus-spoof.wlm. */
#ifndef ZF_FOCUS_SPOOF_PINS_H
#define ZF_FOCUS_SPOOF_PINS_H
#include <stdint.h>

#define ZF_FS_HOOK_COUNT      2u

/* Verified read-write / read-only .bss telemetry & session slots (identity PA == VA). */
#define ZF_FS_CFG_ADDR        UINT64_C(0x0a04d83fe8) /* RW u16 session config (byte1 = lv60_lock) */
#define ZF_FS_LENSTYPE_ADDR   UINT64_C(0x0a03922a28) /* RO u32 AfLensQue lens_type */
#define ZF_FS_AFGEAR_ADDR     UINT64_C(0x0a038e4c9c) /* RO u32 CAfGearChange af_lv_gear */
#define ZF_FS_LVPS_ADDR       UINT64_C(0x0a03cc1e00) /* RO u32 LiveViewDisplayControl powersave stage */
#define ZF_FS_LENSPOSI_ADDR   UINT64_C(0x0a0297bd64) /* RO u32 MlLens LENSPOSI stream status */

/* Verified CMODX-atomic Stage-1 Photo LV idle framerate hooks in LiveViewDisplayControl (0x40EED15C).
 *   [0] 0x40EEF7D0: [x19,#0x4c] in 3..6 (CL/C30/CH+/CH), Stage-1 idle: mov w8, #6 -> mov w8, #4
 *   [1] 0x40EEE570: [x19,#0x4c] not in 3..6 (S/Quiet/Timer), Stage-1 idle: mov w8, #6 -> mov w8, #4
 * Note: 0x40EEF84C (0x1A8B0108, csel w8, w8, w11, eq) is left strictly stock to preserve
 * active shutter-down CL/CH continuous burst blackout pacing. */
static const uint64_t zf_fs_hook_vas[ZF_FS_HOOK_COUNT] = {
    UINT64_C(0x40eef7d0), /* PHOTOLV_IDLE_30HZ */
    UINT64_C(0x40eee570), /* PHOTOLV_IDLE_30HZ_ALT */
};

static const uint32_t zf_fs_hook_orig[ZF_FS_HOOK_COUNT] = {
    UINT32_C(0x321f07e8), /* mov w8, #6 (29.97 fps) */
    UINT32_C(0x321f07e8), /* mov w8, #6 (29.97 fps) */
};

static const uint32_t zf_fs_hook_new[ZF_FS_HOOK_COUNT] = {
    UINT32_C(0x52800088), /* mov w8, #4 (59.94 fps) */
    UINT32_C(0x52800088), /* mov w8, #4 (59.94 fps) */
};

#endif
