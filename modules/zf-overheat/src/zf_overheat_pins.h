/* Firmware pins and 80 C thermal limit table for zf-overheat.wlm (Nikon Zf C 3.01).
 *
 * Pure DRAM threshold table design (ZERO .text code hooks):
 *   - Read-only .text fingerprint words verify C 3.01 image identity; never written.
 *   - Live TEMPSRV threshold table at 0x0A02F74B38 (37 x u32 RW DRAM .bss) holds the
 *     13 managed thermal threshold slots across MAIN PCB NTC, WiFi NTC, and SZ sensor.
 *   - Persistent backup / RAM mirror page at 0x412CC000 (4 KiB DRAM-backed zero page)
 *     snapshots the camera's live factory words once so module restarts without
 *     power-off never lose the true factory defaults.
 *   - Lithium-ion battery thermal protection (0x0A0292DF00 / 0x40E7EEA8 / DSID 0x242E
 *     at 70 C / 65 C) is NEVER touched.
 */
#ifndef ZF_OVERHEAT_PINS_H
#define ZF_OVERHEAT_PINS_H

#include <stdint.h>

/* Read-only .text preflight fingerprints (4-byte aligned, NEVER written). */
#define ZF_OH_PREFLIGHT_COUNT        3u
static const uint64_t zf_oh_preflight_vas[ZF_OH_PREFLIGHT_COUNT] = {
    UINT64_C(0x40c90924), /* tempsrv_load_params  */
    UINT64_C(0x40c90a14), /* tempsrv_check_limit  */
    UINT64_C(0x40c90f20), /* tempsrv_get_sz_level */
};
static const uint32_t zf_oh_preflight_vals[ZF_OH_PREFLIGHT_COUNT] = {
    UINT32_C(0xa9bf7bf3),
    UINT32_C(0xf81e0ff4),
    UINT32_C(0x7100041f),
};

/* Card-remove wrapper preflight for single-file FENESTRA/zfoh.sel persistence. */
#define ZF_OH_RM_ADDR                UINT64_C(0x402e6b78)
#define ZF_OH_RM_CHECK_COUNT         2u
static const uint64_t zf_oh_rm_check_vas[ZF_OH_RM_CHECK_COUNT] = {
    UINT64_C(0x402e6b78),
    UINT64_C(0x402e6ba0),
};
static const uint32_t zf_oh_rm_check_vals[ZF_OH_RM_CHECK_COUNT] = {
    UINT32_C(0xf81e0ff4),
    UINT32_C(0x941799b8),
};

/* Live TEMPSRV & telemetry DRAM addresses (all 4-byte aligned). */
#define ZF_OH_PARAMS_LOADED_VA       UINT64_C(0x0a02f74bcc) /* low byte == 1 once factory params loaded */
#define ZF_OH_THRESH_VA              UINT64_C(0x0a02f74b38) /* 37 x u32 RW DRAM .bss threshold table */
#define ZF_OH_DSID_1BEA_VA           UINT64_C(0x0a03e50918) /* u32: 0=Standard, 1=High */
#define ZF_OH_SZ_AVG_WORD_VA         UINT64_C(0x0a02f74a98) /* high int16 Q8.4 */
#define ZF_OH_MAIN_AVG_WORD_VA       UINT64_C(0x0a02f74ab4) /* high u16 10-bit ADC */
#define ZF_OH_MAIN_LUT_VA            UINT64_C(0x41669270)   /* 1024 x int16 Q8.8 */
#define ZF_OH_BATT_TEMP_VA           UINT64_C(0x0a03c97274) /* int32 C */
#define ZF_OH_BATT_FLAGS_VA          UINT64_C(0x0a03c97278) /* b0=valid, b1=overheat */

/* Persistent backup / RAM mirror page (4 KiB DRAM-backed zero page, data only). */
#define ZF_OH_BACKUP_VA              UINT64_C(0x412cc000)
#define ZF_OH_BACKUP_MAGIC           UINT32_C(0x38484f5a)   /* "ZOH8" */
#define ZF_OH_BACKUP_HDR_OFF         0x000u                 /* u32 magic + u32 count (13) */
#define ZF_OH_BACKUP_SLOTS_OFF       0x008u                 /* 13 x u32 (+0x008..+0x03B) */
#define ZF_OH_BACKUP_CLEAN_BYTES     0x040u                 /* covers +0x000..+0x03F */
#define ZF_OH_SELRAM_OFF             0x1f8u                 /* u32 "OHSL" | (mode << 32) */
#define ZF_OH_SELRAM_MAGIC           UINT32_C(0x4c53484f)   /* "OHSL" */

/* Sanity check bounds on 0x0A02F74B38 before snapshotting / writing. */
#define ZF_OH_SANITY_CD_MIN          1u
#define ZF_OH_SANITY_CD_MAX          300u
#define ZF_OH_SANITY_MAIN_MIN        50u
#define ZF_OH_SANITY_MAIN_MAX        500u
#define ZF_OH_SANITY_SZ_MIN          0x0200u
#define ZF_OH_SANITY_SZ_MAX          0x0800u

/* 13 managed threshold slots in 0x0A02F74B38 (uniform 80 C upper limit). */
#define ZF_OH_SLOT_COUNT             13u
#define ZF_OH_SLOT_MAIN_ACTIVE       0u
#define ZF_OH_SLOT_SZ_L4_PHOTO       5u

typedef struct {
    uint32_t offset;      /* byte offset from ZF_OH_THRESH_VA (4-byte aligned) */
    uint32_t target_80c;  /* 80 C uniform upper limit value */
    uint32_t mode2_only;  /* 0 = Mode 1 (High) & Mode 2 (All); 1 = Mode 2 (All) only */
} ZfOhSlot;

static const ZfOhSlot zf_oh_slots[ZF_OH_SLOT_COUNT] = {
    /* MAIN PCB NTC (Ch 0, cur_adc <= thresh, LUT 0x41669270) */
    { 0x04u, 150u,    0u }, /* [0]  MAIN active/LV trip:  79.80 C (stock 135 = 84.40 C) */
    { 0x08u, 150u,    0u }, /* [1]  MAIN standby trip:    79.80 C (stock 135 = 84.40 C) */
    { 0x0cu, 168u,    0u }, /* [2]  MAIN boot lockout:    75.00 C (stock 157 = 77.90 C) */
    /* WiFi NTC (Ch 1, cur_adc <= thresh) */
    { 0x10u, 150u,    0u }, /* [3]  WiFi trip:            79.80 C (stock 174 = 73.50 C) */
    { 0x14u, 172u,    0u }, /* [4]  WiFi release:         74.00 C (stock 202 = 67.10 C) */
    /* SZ Image Sensor Board (Ch 2, Q8.4 C * 16) -- L4 High */
    { 0x30u, 0x0500u, 0u }, /* [5]  SZ Photo L4 High rise: 80.00 C (stock 0x0490 = 73.00 C) */
    { 0x34u, 0x0500u, 0u }, /* [6]  SZ Video L4 High rise: 80.00 C (stock 0x0490 = 73.00 C) */
    { 0x50u, 0x04b0u, 0u }, /* [7]  SZ Photo L4 High fall: 75.00 C (stock 0x0440 = 68.00 C) */
    { 0x54u, 0x04b0u, 0u }, /* [8]  SZ Video L4 High fall: 75.00 C (stock 0x0440 = 68.00 C) */
    /* SZ Image Sensor Board (Ch 2, Q8.4 C * 16) -- L3 Standard (Mode 2 only) */
    { 0x28u, 0x0500u, 1u }, /* [9]  SZ Photo L3 Std rise:  80.00 C in Mode 2 (stock 0x0440 = 68.00 C) */
    { 0x2cu, 0x0500u, 1u }, /* [10] SZ Video L3 Std rise:  80.00 C in Mode 2 (stock 0x0440 = 68.00 C) */
    { 0x48u, 0x04b0u, 1u }, /* [11] SZ Photo L3 Std fall:  75.00 C in Mode 2 (stock 0x0410 = 65.00 C) */
    { 0x4cu, 0x04b0u, 1u }, /* [12] SZ Video L3 Std fall:  75.00 C in Mode 2 (stock 0x0410 = 65.00 C) */
};

_Static_assert(ZF_OH_BACKUP_SLOTS_OFF + ZF_OH_SLOT_COUNT * 4u <= ZF_OH_BACKUP_CLEAN_BYTES,
               "backup slots must fit inside clean range");
_Static_assert(ZF_OH_BACKUP_CLEAN_BYTES <= ZF_OH_SELRAM_OFF && ZF_OH_SELRAM_OFF + 8u <= 0x1000u,
               "SELRAM must not overlap backup snapshot and must fit inside 4 KiB page");

#endif /* ZF_OVERHEAT_PINS_H */
