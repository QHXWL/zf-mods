/* zf_suite_abi.h - Master ABI, DRAM Cave Map & Shared Helpers for the Nikon Zf C 3.01 Video/Log WLM Suite.
 *
 * Target: Stock Nikon Zf C 3.01 (stock firmware C 3.01)
 * Runtime: Fenestra SDK (entry_abi=1, zero relocations, -mgeneral-regs-only, EL0 non-blocking state machine).
 *
 * Usable in BOTH:
 *   1. EL0 Fenestra SDK modules (#include "fenestra_sdk.h" before or let zf_suite_abi.h include it unless ZF_FREESTANDING_CAVE=1)
 *   2. EL1 freestanding cave C translation units (#define ZF_FREESTANDING_CAVE 1 before #include "zf_suite_abi.h")
 */
#ifndef ZF_SUITE_ABI_H
#define ZF_SUITE_ABI_H

#include <stdint.h>
#include <stddef.h>

#if !defined(ZF_FREESTANDING_CAVE) || (ZF_FREESTANDING_CAVE == 0)
#ifndef ZF_SEL_ONE_FILE
#define ZF_SEL_ONE_FILE 1
#endif
#include "fenestra_sdk.h"
#include "fenestra_machine.h"
#include "fenestra_translation.h"
#include "fenestra_resources.h"
#include "zf_sel.h"
#endif

/* ============================================================================
 * 1. Canonical Module Roster, Filenames (<id>.wlm, <=15 chars, no j/q/_) & .sel
 * ============================================================================ */
enum {
    ZF_MOD_PRORES = 0u,     /* zf-prores.wlm     (9 chars)  -> /FENESTRA/zfpr.sel */
    ZF_MOD_PRAW   = 1u,     /* zf-prores-raw.wlm (13 chars) -> /FENESTRA/zfrw.sel */
    ZF_MOD_NRAW   = 2u,     /* zf-nraw.wlm       (7 chars)  -> /FENESTRA/zfnr.sel (+ SNOR 0x02000E25) */
    ZF_MOD_LOG    = 3u,     /* zf-log.wlm        (6 chars)  -> /FENESTRA/zflg.sel */
    ZF_MOD_ANAM   = 4u,     /* zf-anamorphic.wlm (13 chars) -> /FENESTRA/zfdq.sel */
    ZF_MOD_COUNT  = 5u
};

#define ZF_ACTIVE_PRORES    (1u << ZF_MOD_PRORES)
#define ZF_ACTIVE_PRAW      (1u << ZF_MOD_PRAW)
#define ZF_ACTIVE_NRAW      (1u << ZF_MOD_NRAW)
#define ZF_ACTIVE_LOG       (1u << ZF_MOD_LOG)
#define ZF_ACTIVE_ANAM      (1u << ZF_MOD_ANAM)

#define ZF_SEL_BASE_PRORES  "zfpr"
#define ZF_SEL_BASE_PRAW    "zfrw"
#define ZF_SEL_BASE_NRAW    "zfnr"
#define ZF_SEL_BASE_LOG     "zflg"
#define ZF_SEL_BASE_ANAM    "zfdq"

/* Tag UI-facing strings with ZF_UI_STR("...") so suite_build.py checks ZF_FONT.md glyphs */
#define ZF_UI_STR(s)        (s)

/* ============================================================================
 * 2. Master DRAM Cave Allocation Map (0x4128C000..0x412CBFFF — 64 pg = 256 KiB)
 *    100% zero in stock Zf C 3.01; zero overlap with shipped 0x41267000..0x4128BFFF.
 * ============================================================================ */
#define ZF_SUITE_CAVE_BASE_VA   UINT64_C(0x4128c000)
#define ZF_SUITE_CAVE_END_VA    UINT64_C(0x412cc000)
#define ZF_SUITE_CAVE_BYTES     0x00040000u     /* 256 KiB (64 x 4 KiB pages) */

/* Slice 0A: Shared ZfVidHub (header + cloned ROM tables + playback dispatchers) */
#define ZF_VIDHUB_VA            UINT64_C(0x4128c000)
#define ZF_VIDHUB_BYTES         0x00004000u     /* 16 KiB (4 pages: 0x4128C000..0x4128FFFF) */
#define ZF_VIDHUB_PAGES         4u

/* Slice 0B: Shared RAW + 4K/6K OG sensor/ISP/BE/JT/OMIT/R_Fix2/og_afe pipeline */
#define ZF_RAW_OG_VA            UINT64_C(0x41290000)
#define ZF_RAW_OG_BYTES         0x00004000u     /* 16 KiB (4 pages: 0x41290000..0x41293FFF) */
#define ZF_RAW_OG_PAGES         4u

/* Slice 1: zf-prores.wlm (ProRes 422 4-tier + native 9 modes + anchor-hold) */
#define ZF_PRORES_CAVE_VA       UINT64_C(0x41294000)
#define ZF_PRORES_CAVE_BYTES    0x00003000u     /* 12 KiB (3 pages: 0x41294000..0x41296FFF) */
#define ZF_PRORES_CAVE_PAGES    3u

/* Slice 2: zf-prores-raw.wlm (ProRes RAW aprn/aprh + 6 Z5II modes + 3x 4K OG) */
#define ZF_PRAW_CAVE_VA         UINT64_C(0x41297000)
#define ZF_PRAW_CAVE_BYTES      0x00008000u     /* 32 KiB (8 pages: 0x41297000..0x4129EFFF) */
#define ZF_PRAW_CAVE_PAGES      8u

/* Slice 3: zf-nraw.wlm (15 native N-RAW modes: 6K OG, 6K 16:9, 4K OG, 4K FX/DX + 4-tier) */
#define ZF_NRAW_CAVE_VA         UINT64_C(0x4129f000)
#define ZF_NRAW_CAVE_BYTES      0x0001f000u     /* 124 KiB (31 pages: 0x4129F000..0x412BDFFF) */
#define ZF_NRAW_CAVE_PAGES      31u

/* Slice 4: zf-log.wlm (Unified G8 Log + G9 View Assist + G3 Icons + Variant D/G/J/L) */
#define ZF_LOG_CAVE_VA          UINT64_C(0x412be000)
#define ZF_LOG_CAVE_BYTES       0x0000a000u     /* 40 KiB (10 pages: 0x412BE000..0x412C7FFF) */
#define ZF_LOG_CAVE_PAGES       10u

/* Slice 5: zf-anamorphic.wlm (Anamorphic Desqueeze 1.25x..2.00x + pasp/VUI SAR) */
#define ZF_ANAM_CAVE_VA         UINT64_C(0x412c8000)
#define ZF_ANAM_CAVE_BYTES      0x00004000u     /* 16 KiB (4 pages: 0x412C8000..0x412CBFFF) */
#define ZF_ANAM_CAVE_PAGES      4u

_Static_assert(ZF_VIDHUB_VA + ZF_VIDHUB_BYTES == ZF_RAW_OG_VA, "Slice 0A -> 0B contiguous");
_Static_assert(ZF_RAW_OG_VA + ZF_RAW_OG_BYTES == ZF_PRORES_CAVE_VA, "Slice 0B -> 1 contiguous");
_Static_assert(ZF_PRORES_CAVE_VA + ZF_PRORES_CAVE_BYTES == ZF_PRAW_CAVE_VA, "Slice 1 -> 2 contiguous");
_Static_assert(ZF_PRAW_CAVE_VA + ZF_PRAW_CAVE_BYTES == ZF_NRAW_CAVE_VA, "Slice 2 -> 3 contiguous");
_Static_assert(ZF_NRAW_CAVE_VA + ZF_NRAW_CAVE_BYTES == ZF_LOG_CAVE_VA, "Slice 3 -> 4 contiguous");
_Static_assert(ZF_LOG_CAVE_VA + ZF_LOG_CAVE_BYTES == ZF_ANAM_CAVE_VA, "Slice 4 -> 5 contiguous");
_Static_assert(ZF_ANAM_CAVE_VA + ZF_ANAM_CAVE_BYTES == ZF_SUITE_CAVE_END_VA, "Slice 5 -> 256 KiB end");

/* ============================================================================
 * 3. Disjoint Virtual Text IDs (0x40338EE8) & Icon IDs (0x40338A1C / 0x40338AEC)
 *    Non-overlapping with zf-crop (tid 0x7100..0x710B, icon 0x7110..0x7118)
 *    and zf-burst (icon 0x7020..0x7025).
 * ============================================================================ */
#define ZF_TID_NRAW_BASE        0x6000u     /* 0x6000..0x601F (32 tids: Z5II + 4K/6K OG + 6K 16:9 + Subpage 0x4D) */
#define ZF_TID_NRAW_END         0x6020u
#define ZF_TID_PRORES_BASE      0x7300u     /* 0x7300..0x730F (16 tids: ProRes 422 10-bit MOV + help) */
#define ZF_TID_PRORES_END       0x7310u
#define ZF_TID_PRAW_BASE        0x7310u     /* 0x7310..0x732F (32 tids: ProRes RAW / HQ + 9 mode labels + help) */
#define ZF_TID_PRAW_END         0x7330u

#define ZF_ICON_LOG_BASE        0x7015u     /* 0x7015..0x7018 (4 PNGs: S-Log3 & Log3G10 fill/outline) */
#define ZF_ICON_LOG_END         0x7019u
#define ZF_ICON_PRAW_BASE       0x7120u     /* 0x7120..0x714F (48 PNGs: ft=5 4K OG + Z5II 4.0K badges) */
#define ZF_ICON_PRAW_END        0x7150u
#define ZF_ICON_NRAW_BASE       0x7150u     /* 0x7150..0x71AF (96 PNGs: ft=6 4K OG + 6K OG + 6K 16:9 + 4.0K badges) */
#define ZF_ICON_NRAW_END        0x71b0u

/* ============================================================================
 * 4. Firmware Address & Preimage Constants (Verified on stock Zf C 3.01)
 * ============================================================================ */
#define ZF_DRAM_MIN             UINT64_C(0x0a00000000)
#define ZF_DRAM_MAX             UINT64_C(0x0a40000000)
#define ZF_PAR_PA_MASK          UINT64_C(0x0000fffffffff000)

/* Forbidden RW .data RTOS MMU RO-guard window — NEVER write! */
#define ZF_DATA_RO_GUARD_LO     UINT64_C(0x0a02bc6000)
#define ZF_DATA_RO_GUARD_HI     UINT64_C(0x0a02bc9000)
#define ZF_DATA_RW_MIN          UINT64_C(0x0a02808000)
#define ZF_DATA_RW_MAX          UINT64_C(0x0a02bc6000)
#define ZF_BSS_RW_MIN           UINT64_C(0x0a02c0d000)
#define ZF_BSS_RW_MAX           UINT64_C(0x0a04d84000)

/* Live idle-gate & camera state globals */
#define ZF_FW_MOVIE_WORK        UINT64_C(0x0a03308bf0)  /* u32: != 0 while movie recording active */
#define ZF_FW_CAPTURE_WORK      UINT64_C(0x0a0474d52c)  /* u32: != 0 while still capture active */
#define ZF_FW_MOVIE_OUTSTANDING UINT64_C(0x0a03308ce0)
#define ZF_FW_PLANCLS           UINT64_C(0x0a03ccb174)  /* u32: LV plan class (8 = RAW movie; -1 forces rebuild) */
#define ZF_FW_SREQ              UINT64_C(0x0a02ada888)  /* u32: sensor request type (9..13 = 16:9, 0x11 = 3:2 OG) */
#define ZF_FW_P1F1E             UINT64_C(0x0a03e5c224)  /* u32: derived effective movie size (0x04001F1E) */
#define ZF_FW_FTSLOT            UINT64_C(0x0a03e5c5fc)  /* u32: derived effective file type (P1F1E + 0x3D8) */
#define ZF_FW_PROP_MOVIE        UINT64_C(0x0a03e5c3f8)  /* u32: prop 0x1F8C (0 = photo LV, 1 = movie LV) */

/* Group 0x0E movie settings RAM image */
#define ZF_FW_E07_FT            UINT64_C(0x0a03e4dfe4)  /* 0x06000E07 Video file type (1..6) */
#define ZF_FW_E25_SNOR_CARRIER  UINT64_C(0x0a03e4e134)  /* 0x02000E25 SNOR carrier (N-RAW 4-tier bytes 1..3) */
#define ZF_FW_E47_PR422_SIZE    UINT64_C(0x0a03e4e1ec)  /* 0x05000E47 ProRes 422 size */
#define ZF_FW_E48_PR422_RATE    UINT64_C(0x0a03e4e1f0)  /* 0x05000E48 ProRes 422 rate */
#define ZF_FW_E53_NRAW_SIZE     UINT64_C(0x0a03e4e21c)  /* 0x05000E53 N-RAW size (2=6K OG, 3=4K OG, 4=FX, 5=DX, 6=6K 16:9) */
#define ZF_FW_E54_PRAW_SIZE     UINT64_C(0x0a03e4e220)  /* 0x05000E54 ProRes RAW size (3=4K OG, 4=FX, 5=DX) */
#define ZF_FW_E55_NRAW_RATE     UINT64_C(0x0a03e4e224)  /* 0x05000E55 N-RAW rate (6=30p, 7=25p, 8=24p) */
#define ZF_FW_E56_PRAW_RATE     UINT64_C(0x0a03e4e228)  /* 0x05000E56 ProRes RAW rate (6=30p, 7=25p, 8=24p) */
#define ZF_FW_E58_NRAW_QUAL     UINT64_C(0x0a03e4e230)  /* 0x05000E58 N-RAW quality class (1=High/Fine, 0=Norm/Basic) */

/* Shared firmware functions & dynamic B-chain hook sites */
#define ZF_FW_PROP_GET          UINT64_C(0x403f6118)
#define ZF_FW_PROP_SET          UINT64_C(0x403f611c)
#define ZF_FW_CARD_REMOVE       UINT64_C(0x402e6b78)
#define ZF_FW_RTOS_ALLOC        UINT64_C(0x40d31898)
#define ZF_FW_RTOS_FREE         UINT64_C(0x40d318d8)
#define ZF_FW_MEMCPY            UINT64_C(0x4123d580)

#define ZF_HOOK_ICON_IDX_VA     UINT64_C(0x40338a1c)
#define ZF_HOOK_ICON_IDX_ORIG   0xd284cf09u             /* mov x9, #0x2678 -> cont 0x40338a20 */
#define ZF_HOOK_ICON_IDX_CONT   UINT64_C(0x40338a20)

#define ZF_HOOK_ICON_VAL_VA     UINT64_C(0x40338aec)
#define ZF_HOOK_ICON_VAL_ORIG   0xd284cf08u             /* mov x8, #0x2678 -> cont 0x40338af0 */
#define ZF_HOOK_ICON_VAL_CONT   UINT64_C(0x40338af0)

#define ZF_HOOK_MENU_TEXT_VA    UINT64_C(0x40338ee8)
#define ZF_HOOK_MENU_TEXT_ORIG  0xd29ed509u             /* mov x9, #0xf6a8 (Fenestra runtime hooks here when language pack active) */
#define ZF_HOOK_MENU_TEXT_CONT  UINT64_C(0x40338eec)

/* Ordered playback prologue hook sites owned by ZfVidHub */
#define ZF_HOOK_PB_FIT_VA       UINT64_C(0x40714ef4)
#define ZF_HOOK_PB_FIT_ORIG     0xa9bd5bf7u             /* stp x23, x22, [sp, #-0x30]! -> cont 0x40714ef8 */
#define ZF_HOOK_PB_FIT_CONT     UINT64_C(0x40714ef8)

#define ZF_HOOK_PB_PREV_VA      UINT64_C(0x407e94b8)
#define ZF_HOOK_PB_PREV_ORIG    0xd107c3ffu             /* sub sp, sp, #0x1f0 -> cont 0x407e94bc */
#define ZF_HOOK_PB_PREV_CONT    UINT64_C(0x407e94bc)

/* ============================================================================
 * 5. Shared ZfVidHub Layout at ZF_VIDHUB_VA (0x4128C000)
 *    IMPORTANT MMU RULE:
 *      - EL1 reads work directly via ZF_VIDHUB_VA (0x4128C000, 32-bit VA, AP=RO, PXN=0).
 *      - EL1 writes MUST go through hub->hdr.rw_pa + offset (linear RW DRAM PA alias)!
 *      - EL0 writes go through FX_MACHINE_WRITE / FX_BIND_STORE on hub_pa + offset.
 * ============================================================================ */
#define ZF_VIDHUB_MAGIC         0x5a465648u     /* 'ZFVH' */
#define ZF_VIDHUB_VERSION       1u
#define ZF_RAW_OG_MAGIC         0x524f4731u     /* 'ROG1' */

/* Fixed byte offsets inside ZfVidHub (used by AArch64 assembly & _Static_assert) */
#define ZF_VH_OFF_MAGIC         0x0000u
#define ZF_VH_OFF_VERSION       0x0004u
#define ZF_VH_OFF_RW_PA         0x0008u
#define ZF_VH_OFF_CLAIM         0x0010u
#define ZF_VH_OFF_ALIVE         0x0018u
#define ZF_VH_OFF_OG_KIND       0x0020u
#define ZF_VH_OFF_NRAW_TIER     0x0024u
#define ZF_VH_OFF_RAW_OG_MAGIC  0x0028u
#define ZF_VH_OFF_RAW_OG_CLAIM  0x002cu
#define ZF_VH_OFF_RAW_OG_RW_PA  0x0030u
#define ZF_VH_OFF_FX_AUX_PTR    0x0038u
#define ZF_VH_OFF_OG_AUX4K_PTR  0x0040u
#define ZF_VH_OFF_OG_PB_FIT_FN  0x0048u
#define ZF_VH_OFF_DQ_PB_FIT_FN  0x0050u
#define ZF_VH_OFF_OG_PB_PREV_FN 0x0058u
#define ZF_VH_OFF_DQ_PB_PREV_FN 0x0060u
#define ZF_VH_OFF_LAST_RAW_SIG  0x0068u
#define ZF_VH_OFF_PTP_COUNT     0x006cu
#define ZF_VH_OFF_CHAIN_CLAIM   0x0080u     /* 8-B Burns-Lamport lock for zf_chain_b_install */

#define ZF_VH_OFF_FT_ROWS       0x0100u     /* 440 B cloned from 0x439E2968 (.data 0x0A028C3780) */
#define ZF_VH_OFF_TONE_ROWS     0x02c0u     /* 396 B cloned from 0x439E2D4C (.data 0x0A028C37D0) */
#define ZF_VH_OFF_FS_ROWS       0x0460u     /* 3520 B cloned from 0x439E3074 (.data 0x0A028C3820) */
#define ZF_VH_OFF_FS_COMMIT     0x1220u     /* 1920 B cloned from 0x42A1D700 (3 .text loaders) */
#define ZF_VH_OFF_MENU_ROWS     0x19a0u     /* 228 B cloned from 0x42A1DF70 (2 .text loaders) */
#define ZF_VH_OFF_FS_SUBTITLES  0x1a90u     /* 48 B cloned from 0x42A1D6D0 (1 .text loader) */
#define ZF_VH_OFF_FS_DEF1       0x1ac0u     /* 32 B cloned from 0x42A1F990 */
#define ZF_VH_OFF_FS_DEF2       0x1ae0u     /* 32 B cloned from 0x42A1FA10 */
#define ZF_VH_OFF_FS_ICON       0x1b00u     /* 32 B cloned from 0x42A1FA30 */
#define ZF_VH_OFF_IMENU_COUNTS  0x1b20u     /* 32 B cloned from 0x42A04780 */
#define ZF_VH_OFF_IMENU_GREY    0x1b40u     /* 64 B cloned from 0x42A047D0 */
#define ZF_VH_OFF_PTP_ENUM      0x1b80u     /* 32 B (up to 8 u32 PTP 0xD0A0 enum codes) */
#define ZF_VH_OFF_PTP_MAP       0x1ba0u     /* 64 B (up to 8 x {u32 ptp_code, u32 ft} pairs) */
#define ZF_VH_OFF_I_WIDGETS     0x1c00u     /* 3648 B cloned from 0x43800528 (27 .text loaders) */
#define ZF_VH_OFF_W_DESC_AC     0x2a40u     /* 56 B cloned from 0x437FFAA8 (ft=4 0xAC) */
#define ZF_VH_OFF_W_DESC_AD     0x2a78u     /* 56 B cloned from 0x437FFAE0 (ft=6 0xAD) */
#define ZF_VH_OFF_W_DESC_AE     0x2ab0u     /* 56 B cloned from 0x437FFB18 (ft=5 0xAE) */
#define ZF_VH_OFF_W_STEP_AC     0x2b00u     /* 32 B cloned from 0x43802068 (+8 u16 count = 9) */
#define ZF_VH_OFF_W_STEP_AD     0x2b20u     /* 32 B cloned from 0x438020C0 (+8 u16 count = 19 -> 15) */
#define ZF_VH_OFF_W_STEP_AE     0x2b40u     /* 32 B cloned from 0x43802168 (+8 u16 count = 10 -> 9) */
#define ZF_VH_OFF_CODE          0x2b80u     /* 1152 B EL1 table cloner + ordered playback dispatchers */

typedef struct ZfVidHubHdr {
    uint32_t magic;             /* +0x00: ZF_VIDHUB_MAGIC (published last) */
    uint32_t version;           /* +0x04: ZF_VIDHUB_VERSION (1) */
    uint64_t rw_pa;             /* +0x08: linear RW DRAM PA of ZF_VIDHUB_VA */
    uint8_t  claim[8];          /* +0x10: Burns-Lamport hub install claim bytes (1 byte/module) */
    uint8_t  alive[8];          /* +0x18: per-module active byte (zero cross-module RMW!) */
    uint32_t og_kind;           /* +0x20: 0 = 16:9/none, 3 = 4K 3:2 OG, 6 = 6K 3:2 OG */
    uint32_t nraw_tier;         /* +0x24: N-RAW tier 0..3 (High/Fine/Normal/Basic) */
    uint32_t raw_og_magic;      /* +0x28: ZF_RAW_OG_MAGIC once Slice 0B is live */
    uint8_t  raw_og_claim[4];   /* +0x2C: [0]=PRAW, [1]=NRAW Burns-Lamport claim for Slice 0B */
    uint64_t raw_og_rw_pa;      /* +0x30: linear RW DRAM PA of ZF_RAW_OG_VA */
    uint64_t fx_aux_ptr;        /* +0x38: 540-B Z5II 2:3 FX aux heap block */
    uint64_t og_aux4k_ptr;      /* +0x40: 540-B 4K OG 2:3 aux heap block */
    uint64_t og_pb_fit_fn;      /* +0x48: pre-callback for 0x40714EF4 (RAW/OG 3:2 fit) */
    uint64_t dq_pb_fit_fn;      /* +0x50: post-callback for 0x40714EF4 (Anamorphic squeeze) */
    uint64_t og_pb_prev_fn;     /* +0x58: pre-callback #1 for 0x407E94B8 (OG runs FIRST) */
    uint64_t dq_pb_prev_fn;     /* +0x60: pre-callback #2 for 0x407E94B8 (DQ runs SECOND) */
    uint32_t last_raw_sig;      /* +0x68: latched (ft<<8)|size for equal-class re-plan */
    uint32_t ptp_count;         /* +0x6C: active PTP 0xD0A0 count (3..6) */
    uint8_t  reserved[144];     /* +0x70..+0xFF */
} ZfVidHubHdr;

typedef struct ZfVidHub {
    ZfVidHubHdr hdr;                        /* +0x0000 (256 B) */
    uint32_t    ft_rows[10 * 11];           /* +0x0100 (440 B) */
    uint32_t    pad_ft[2];                  /* +0x02B8 (8 B) */
    uint32_t    tone_rows[9 * 11];          /* +0x02C0 (396 B) */
    uint32_t    pad_tone[5];                /* +0x044C (20 B) */
    uint32_t    fs_rows[80 * 11];           /* +0x0460 (3520 B) */
    uint32_t    fs_commit[80 * 6];          /* +0x1220 (1920 B) */
    uint32_t    menu_rows[19 * 3];          /* +0x19A0 (228 B) */
    uint32_t    pad_mrows[3];               /* +0x1A84 (12 B) */
    uint32_t    fs_subtitles[12];           /* +0x1A90 (48 B) */
    uint32_t    fs_def1[8];                 /* +0x1AC0 (32 B) */
    uint32_t    fs_def2[8];                 /* +0x1AE0 (32 B) */
    uint32_t    fs_icon[8];                 /* +0x1B00 (32 B) */
    uint32_t    imenu_ft_counts[8];         /* +0x1B20 (32 B) */
    uint64_t    imenu_grey_ptrs[8];         /* +0x1B40 (64 B) */
    uint32_t    ptp_enum[8];                /* +0x1B80 (32 B) */
    uint32_t    ptp_map[16];                /* +0x1BA0 (64 B) */
    uint32_t    pad_ptp[8];                 /* +0x1BE0 (32 B) */
    uint64_t    i_widgets[228 * 2];         /* +0x1C00 (3648 B) */
    uint8_t     w_desc_ac[56];              /* +0x2A40 (56 B) */
    uint8_t     w_desc_ad[56];              /* +0x2A78 (56 B) */
    uint8_t     w_desc_ae[56];              /* +0x2AB0 (56 B) */
    uint8_t     pad_wdesc[24];              /* +0x2AE8 (24 B) */
    uint8_t     w_step_ac[32];              /* +0x2B00 (32 B) */
    uint8_t     w_step_ad[32];              /* +0x2B20 (32 B) */
    uint8_t     w_step_ae[32];              /* +0x2B40 (32 B) */
    uint8_t     pad_wstep[32];              /* +0x2B60 (32 B) */
    uint8_t     code[1152];                 /* +0x2B80..+0x2FFF */
    uint8_t     spare_page[4096];           /* +0x3000..+0x3FFF */
} ZfVidHub;

_Static_assert(sizeof(ZfVidHubHdr) == 0x100u, "ZfVidHubHdr must be 256 B");
_Static_assert(offsetof(ZfVidHub, hdr.og_kind) == ZF_VH_OFF_OG_KIND, "og_kind offset");
_Static_assert(offsetof(ZfVidHub, hdr.og_pb_fit_fn) == ZF_VH_OFF_OG_PB_FIT_FN, "og_pb_fit_fn offset");
_Static_assert(offsetof(ZfVidHub, hdr.dq_pb_prev_fn) == ZF_VH_OFF_DQ_PB_PREV_FN, "dq_pb_prev_fn offset");
_Static_assert(offsetof(ZfVidHub, ft_rows) == ZF_VH_OFF_FT_ROWS, "ft_rows offset");
_Static_assert(offsetof(ZfVidHub, tone_rows) == ZF_VH_OFF_TONE_ROWS, "tone_rows offset");
_Static_assert(offsetof(ZfVidHub, fs_rows) == ZF_VH_OFF_FS_ROWS, "fs_rows offset");
_Static_assert(offsetof(ZfVidHub, fs_commit) == ZF_VH_OFF_FS_COMMIT, "fs_commit offset");
_Static_assert(offsetof(ZfVidHub, menu_rows) == ZF_VH_OFF_MENU_ROWS, "menu_rows offset");
_Static_assert(offsetof(ZfVidHub, fs_subtitles) == ZF_VH_OFF_FS_SUBTITLES, "fs_subtitles offset");
_Static_assert(offsetof(ZfVidHub, fs_def1) == ZF_VH_OFF_FS_DEF1, "fs_def1 offset");
_Static_assert(offsetof(ZfVidHub, imenu_ft_counts) == ZF_VH_OFF_IMENU_COUNTS, "imenu_ft_counts offset");
_Static_assert(offsetof(ZfVidHub, imenu_grey_ptrs) == ZF_VH_OFF_IMENU_GREY, "imenu_grey_ptrs offset");
_Static_assert(offsetof(ZfVidHub, ptp_enum) == ZF_VH_OFF_PTP_ENUM, "ptp_enum offset");
_Static_assert(offsetof(ZfVidHub, ptp_map) == ZF_VH_OFF_PTP_MAP, "ptp_map offset");
_Static_assert(offsetof(ZfVidHub, i_widgets) == ZF_VH_OFF_I_WIDGETS, "i_widgets offset");
_Static_assert(offsetof(ZfVidHub, w_desc_ac) == ZF_VH_OFF_W_DESC_AC, "w_desc_ac offset");
_Static_assert(offsetof(ZfVidHub, w_step_ac) == ZF_VH_OFF_W_STEP_AC, "w_step_ac offset");
_Static_assert(offsetof(ZfVidHub, code) == ZF_VH_OFF_CODE, "code offset");
_Static_assert(sizeof(ZfVidHub) == ZF_VIDHUB_BYTES, "ZfVidHub must match 16 KiB slice");

/* EL1 read-only & RW accessors (safe when magic == ZF_VIDHUB_MAGIC) */
static inline const volatile ZfVidHub *zf_vidhub_ro(void) {
    return (const volatile ZfVidHub *)(uintptr_t)ZF_VIDHUB_VA;
}

static inline volatile ZfVidHub *zf_vidhub_rw(void) {
    const volatile ZfVidHub *ro = zf_vidhub_ro();
    if (ro->hdr.magic != ZF_VIDHUB_MAGIC) return (volatile ZfVidHub *)0;
    uint64_t pa = ro->hdr.rw_pa;
    if (pa < ZF_DRAM_MIN || pa >= ZF_DRAM_MAX - ZF_VIDHUB_BYTES) return (volatile ZfVidHub *)0;
    return (volatile ZfVidHub *)(uintptr_t)pa;
}

static inline uint32_t zf_vidhub_active_mask_el1(void) {
    const volatile ZfVidHub *ro = zf_vidhub_ro();
    if (ro->hdr.magic != ZF_VIDHUB_MAGIC) return 0u;
    uint32_t m = 0u;
    for (uint32_t i = 0u; i < ZF_MOD_COUNT; ++i) {
        if (ro->hdr.alive[i]) m |= (1u << i);
    }
    return m;
}

static inline uint32_t zf_vidhub_og_kind_el1(void) {
    const volatile ZfVidHub *ro = zf_vidhub_ro();
    return (ro->hdr.magic == ZF_VIDHUB_MAGIC) ? ro->hdr.og_kind : 0u;
}

/* ============================================================================
 * 6. Pure AArch64 Instruction & PA Helpers (Zero Relocations)
 * ============================================================================ */
static inline int zf_valid_dram_pa(uint64_t par, uint64_t va, uint64_t *pa_out) {
    if (par == UINT64_MAX || (par & 1u) != 0u) return 0;
    const uint64_t pa = (par & ZF_PAR_PA_MASK) | (va & UINT64_C(0xfff));
    if (pa < ZF_DRAM_MIN || pa >= ZF_DRAM_MAX - 0x1000u) return 0;
    if (pa >= ZF_DATA_RO_GUARD_LO && pa < ZF_DATA_RO_GUARD_HI) return 0;
    if (pa_out) *pa_out = pa;
    return 1;
}

static inline int zf_valid_rw_data_vma(uint64_t vma, uint32_t bytes) {
    if (!bytes || vma > UINT64_MAX - bytes) return 0;
    if (vma >= ZF_DATA_RW_MIN && vma + bytes <= ZF_DATA_RW_MAX) return 1;
    if (vma >= ZF_BSS_RW_MIN && vma + bytes <= ZF_BSS_RW_MAX) return 1;
    return 0;
}

static inline int zf_is_b_insn(uint32_t insn) {
    return (insn & 0xfc000000u) == 0x14000000u;
}

static inline int zf_is_bl_insn(uint32_t insn) {
    return (insn & 0xfc000000u) == 0x94000000u;
}

static inline uint64_t zf_dec_b_target(uint64_t pc, uint32_t insn) {
    const int32_t imm26 = (int32_t)(insn << 6) >> 6;
    return (uint64_t)((int64_t)pc + (int64_t)imm26 * 4);
}

static inline uint32_t zf_enc_branch(uint64_t src_va, uint64_t dst_va, int link) {
    const int64_t delta = (int64_t)dst_va - (int64_t)src_va;
    if ((delta & 3) != 0 || delta < -(INT64_C(1) << 27) || delta >= (INT64_C(1) << 27)) return 0u;
    const uint32_t op = link ? 0x94000000u : 0x14000000u;
    return op | ((uint32_t)(delta >> 2) & 0x03ffffffu);
}

static inline uint32_t zf_enc_b(uint64_t src_va, uint64_t dst_va)  { return zf_enc_branch(src_va, dst_va, 0); }
static inline uint32_t zf_enc_bl(uint64_t src_va, uint64_t dst_va) { return zf_enc_branch(src_va, dst_va, 1); }

static inline uint32_t zf_enc_movz_x(uint32_t rd, uint32_t imm16) {
    return 0xd2800000u | ((imm16 & 0xffffu) << 5) | (rd & 0x1fu);
}

static inline uint32_t zf_enc_movk_x(uint32_t rd, uint32_t imm16, uint32_t shift) {
    const uint32_t hw = (shift >> 4) & 3u;
    return 0xf2800000u | (hw << 21) | ((imm16 & 0xffffu) << 5) | (rd & 0x1fu);
}

static inline uint32_t zf_enc_movz_w(uint32_t rd, uint32_t imm16) {
    return 0x52800000u | ((imm16 & 0xffffu) << 5) | (rd & 0x1fu);
}

/* ============================================================================
 * 7. EL0 Non-Blocking Fenestra SDK Helpers (1 request per module entry)
 * ============================================================================ */
#if !defined(ZF_FREESTANDING_CAVE) || (ZF_FREESTANDING_CAVE == 0)

static inline int zf_pa_from_reply(const FxServiceReply *rp, uint64_t va, uint64_t *pa_out) {
    if (!rp || rp->result != FX_OK) return 0;
    return zf_valid_dram_pa(rp->value[0], va, pa_out);
}

static inline FxResult zf_submit_xl_read(FxSdkClient *c, const FxServiceModule *api, uint64_t trans_h, uint64_t va) {
    const uint64_t a[8] = { va, FX_TRANSLATE_EL1_READ, 0u, 0u, 0u, 0u, 0u, 0u };
    return fx_sdk_platform(c, api, FX_BIND_CALL, trans_h, 0u, 0u, a, (uint32_t)sizeof(a));
}

static inline FxResult zf_submit_xl_write(FxSdkClient *c, const FxServiceModule *api, uint64_t trans_h, uint64_t pa_or_va) {
    const uint64_t a[8] = { pa_or_va, FX_TRANSLATE_EL1_WRITE, 0u, 0u, 0u, 0u, 0u, 0u };
    return fx_sdk_platform(c, api, FX_BIND_CALL, trans_h, 0u, 0u, a, (uint32_t)sizeof(a));
}

static inline FxResult zf_submit_mach_read(FxSdkClient *c, const FxServiceModule *api, uint64_t mach_h, uint64_t addr, uint32_t bytes) {
    const FxMachineRequest r = { .address = addr, .value = 0u, .bytes = bytes, .reserved = 0u };
    return fx_sdk_platform(c, api, FX_BIND_CALL, mach_h, FX_MACHINE_READ, 0u, &r, (uint32_t)sizeof(r));
}

static inline FxResult zf_submit_mach_write(FxSdkClient *c, const FxServiceModule *api, uint64_t mach_h, uint64_t addr, uint64_t val, uint32_t bytes) {
    if (addr >= ZF_DATA_RO_GUARD_LO && addr < ZF_DATA_RO_GUARD_HI) return FX_BOUNDS;
    const FxMachineRequest r = { .address = addr, .value = val, .bytes = bytes, .reserved = 0u };
    return fx_sdk_platform(c, api, FX_BIND_CALL, mach_h, FX_MACHINE_WRITE, 0u, &r, (uint32_t)sizeof(r));
}

static inline FxResult zf_submit_mach_clean(FxSdkClient *c, const FxServiceModule *api, uint64_t mach_h, uint64_t pa, uint32_t bytes) {
    const FxMachineRequest r = { .address = pa, .value = 0u, .bytes = bytes, .reserved = 0u };
    return fx_sdk_platform(c, api, FX_BIND_CALL, mach_h, FX_MACHINE_CLEAN, 0u, &r, (uint32_t)sizeof(r));
}

static inline FxResult zf_submit_mach_isync(FxSdkClient *c, const FxServiceModule *api, uint64_t mach_h, uint64_t va, uint32_t bytes) {
    const FxMachineRequest r = { .address = va, .value = 0u, .bytes = bytes, .reserved = 0u };
    return fx_sdk_platform(c, api, FX_BIND_CALL, mach_h, FX_MACHINE_INSTRUCTIONS, 0u, &r, (uint32_t)sizeof(r));
}

static inline FxResult zf_submit_mach_barrier(FxSdkClient *c, const FxServiceModule *api, uint64_t mach_h) {
    const FxMachineRequest r = { .address = 0u, .value = 0u, .bytes = 0u, .reserved = 0u };
    return fx_sdk_platform(c, api, FX_BIND_CALL, mach_h, FX_MACHINE_BARRIER, 0u, &r, (uint32_t)sizeof(r));
}

/* ---- Idle Gate: verifies MOVIE_WORK == 0 && CAPTURE_WORK == 0 ---- */
enum { ZF_IDLE_OP_DONE = 0u, ZF_IDLE_OP_MOVIE, ZF_IDLE_OP_CAPTURE };

typedef struct {
    uint32_t op;
    uint32_t is_idle;   /* 1 when both MOVIE_WORK == 0 and CAPTURE_WORK == 0 */
} ZfIdleGate;

static inline void zf_idle_gate_begin(ZfIdleGate *g) {
    g->op = ZF_IDLE_OP_MOVIE;
    g->is_idle = 0u;
}

static inline FxResult zf_idle_gate_submit(const ZfIdleGate *g, FxSdkClient *c, const FxServiceModule *api, uint64_t mach_h) {
    if (g->op == ZF_IDLE_OP_MOVIE)   return zf_submit_mach_read(c, api, mach_h, ZF_FW_MOVIE_WORK, 4u);
    if (g->op == ZF_IDLE_OP_CAPTURE) return zf_submit_mach_read(c, api, mach_h, ZF_FW_CAPTURE_WORK, 4u);
    return FX_STATE;
}

/* Returns 1 = submit again, 0 = finished (check g->is_idle). */
static inline int zf_idle_gate_reply(ZfIdleGate *g, const FxServiceReply *rp) {
    if (!rp || rp->result != FX_OK) { g->op = ZF_IDLE_OP_DONE; g->is_idle = 0u; return 0; }
    if (g->op == ZF_IDLE_OP_MOVIE) {
        if ((uint32_t)rp->value[0] != 0u) { g->op = ZF_IDLE_OP_DONE; g->is_idle = 0u; return 0; }
        g->op = ZF_IDLE_OP_CAPTURE;
        return 1;
    }
    if (g->op == ZF_IDLE_OP_CAPTURE) {
        g->is_idle = ((uint32_t)rp->value[0] == 0u) ? 1u : 0u;
        g->op = ZF_IDLE_OP_DONE;
        return 0;
    }
    g->op = ZF_IDLE_OP_DONE;
    return 0;
}

/* ---- Resumable Single-Word DRAM .text Patch Helper (zf_patch_u32_dram) ---- */
enum {
    ZF_P32_IDLE = 0u, ZF_P32_XL_R, ZF_P32_XL_W, ZF_P32_RD, ZF_P32_WR, ZF_P32_CLN, ZF_P32_ISYNC
};

typedef struct {
    uint32_t op;
    uint32_t ok;
    uint64_t va, pa;
    uint32_t expected_w;
    uint32_t new_w;
    uint32_t saved_w;
} ZfPatchU32Dram;

static inline void zf_patch_u32_dram_begin(ZfPatchU32Dram *p, uint64_t va, uint32_t expected_w, uint32_t new_w) {
    p->op = ZF_P32_XL_R; p->ok = 0u; p->va = va; p->pa = 0u;
    p->expected_w = expected_w; p->new_w = new_w; p->saved_w = 0u;
}

static inline FxResult zf_patch_u32_dram_submit(const ZfPatchU32Dram *p, FxSdkClient *c, const FxServiceModule *api,
                                                uint64_t trans_h, uint64_t mach_h) {
    switch (p->op) {
    case ZF_P32_XL_R:  return zf_submit_xl_read(c, api, trans_h, p->va);
    case ZF_P32_XL_W:  return zf_submit_xl_write(c, api, trans_h, p->pa);
    case ZF_P32_RD:    return zf_submit_mach_read(c, api, mach_h, p->va, 4u);
    case ZF_P32_WR:    return zf_submit_mach_write(c, api, mach_h, p->pa, p->new_w, 4u);
    case ZF_P32_CLN:   return zf_submit_mach_clean(c, api, mach_h, p->pa, 4u);
    case ZF_P32_ISYNC: return zf_submit_mach_isync(c, api, mach_h, p->va, 4u);
    default:           return FX_STATE;
    }
}

/* Returns 1 = submit again, 0 = finished (check p->ok). */
static inline int zf_patch_u32_dram_reply(ZfPatchU32Dram *p, const FxServiceReply *rp) {
    if (!rp || rp->result != FX_OK) { p->op = ZF_P32_IDLE; return 0; }
    switch (p->op) {
    case ZF_P32_XL_R:
        if (!zf_pa_from_reply(rp, p->va, &p->pa)) { p->op = ZF_P32_IDLE; return 0; }
        p->op = ZF_P32_XL_W; return 1;
    case ZF_P32_XL_W:
        if (!zf_pa_from_reply(rp, p->pa, 0)) { p->op = ZF_P32_IDLE; return 0; }
        p->op = ZF_P32_RD; return 1;
    case ZF_P32_RD: {
        const uint32_t cur = (uint32_t)rp->value[0];
        if (cur != p->expected_w && cur != p->new_w) { p->op = ZF_P32_IDLE; return 0; }
        p->saved_w = cur;
        if (cur == p->new_w) { p->ok = 1u; p->op = ZF_P32_IDLE; return 0; }
        p->op = ZF_P32_WR; return 1;
    }
    case ZF_P32_WR:    p->op = ZF_P32_CLN; return 1;
    case ZF_P32_CLN:   p->op = ZF_P32_ISYNC; return 1;
    case ZF_P32_ISYNC: p->ok = 1u; p->op = ZF_P32_IDLE; return 0;
    default:           p->op = ZF_P32_IDLE; return 0;
    }
}

/* ---- Resumable RW .data 64-bit Pointer Patch Helper (zf_patch_data_u64) ---- */
enum { ZF_P64_IDLE = 0u, ZF_P64_RD, ZF_P64_WR, ZF_P64_CLN };

typedef struct {
    uint32_t op;
    uint32_t ok;
    uint64_t vma;
    uint64_t expected_v;
    uint64_t new_v;
    uint64_t saved_v;
} ZfPatchDataU64;

static inline void zf_patch_data_u64_begin(ZfPatchDataU64 *p, uint64_t vma, uint64_t expected_v, uint64_t new_v) {
    p->op = zf_valid_rw_data_vma(vma, 8u) ? ZF_P64_RD : ZF_P64_IDLE;
    p->ok = 0u; p->vma = vma; p->expected_v = expected_v; p->new_v = new_v; p->saved_v = 0u;
}

static inline FxResult zf_patch_data_u64_submit(const ZfPatchDataU64 *p, FxSdkClient *c, const FxServiceModule *api, uint64_t mach_h) {
    switch (p->op) {
    case ZF_P64_RD:  return zf_submit_mach_read(c, api, mach_h, p->vma, 8u);
    case ZF_P64_WR:  return zf_submit_mach_write(c, api, mach_h, p->vma, p->new_v, 8u);
    case ZF_P64_CLN: return zf_submit_mach_clean(c, api, mach_h, p->vma, 8u);
    default:         return FX_STATE;
    }
}

static inline int zf_patch_data_u64_reply(ZfPatchDataU64 *p, const FxServiceReply *rp) {
    if (!rp || rp->result != FX_OK) { p->op = ZF_P64_IDLE; return 0; }
    switch (p->op) {
    case ZF_P64_RD: {
        const uint64_t cur = rp->value[0];
        if (p->expected_v != 0u && cur != p->expected_v && cur != p->new_v) { p->op = ZF_P64_IDLE; return 0; }
        p->saved_v = cur;
        if (cur == p->new_v) { p->ok = 1u; p->op = ZF_P64_IDLE; return 0; }
        p->op = ZF_P64_WR; return 1;
    }
    case ZF_P64_WR:  p->op = ZF_P64_CLN; return 1;
    case ZF_P64_CLN: p->ok = 1u; p->op = ZF_P64_IDLE; return 0;
    default:         p->op = ZF_P64_IDLE; return 0;
    }
}

/* ---- Dynamic B-Chain Installer (zf_chain_b_install) ----
 * Safely hooks a shared B-chainable site (e.g. 0x40338EE8, 0x40338A1C, 0x40338AEC):
 *   1. Serializes concurrent installs across all 5 modules via Burns-Lamport lock at
 *      hub_pa + ZF_VH_OFF_CHAIN_CLAIM (eliminates boot-tick lost-update races).
 *   2. Tracks linked_site_va / linked_handler_va persistently so repeated calls on an
 *      already-chained handler NEVER create a cycle (A <-> B) or overwrite chain_slot_rw_pa.
 *   3. Translates site_va -> site_pa and reads current 32-bit instruction at site_va.
 *   4. Writes chain_target (8-B) to chain_slot_rw_pa + D-cache clean BEFORE writing B <handler_va> to site_pa!
 */
enum {
    ZF_CHB_IDLE = 0u,
    ZF_CHB_HUB_XL_R, ZF_CHB_HUB_XL_W,
    ZF_CHB_LOCK_SET, ZF_CHB_LOCK_READ, ZF_CHB_LOCK_YIELD,
    ZF_CHB_XL_R, ZF_CHB_XL_W, ZF_CHB_RD,
    ZF_CHB_SLOT_WR, ZF_CHB_SLOT_CLN, ZF_CHB_SITE_WR, ZF_CHB_SITE_CLN, ZF_CHB_SITE_ISYNC,
    ZF_CHB_REL_CLAIM
};

typedef struct {
    uint32_t op;
    uint32_t ok;
    uint32_t my_slot;
    uint32_t wait_spins;
    uint64_t hub_pa;
    uint64_t site_va;
    uint64_t site_pa;
    uint64_t handler_va;
    uint64_t chain_slot_rw_pa;  /* 8-byte aligned RW DRAM PA where handler reads uint64_t chain_target */
    uint64_t chain_target;      /* 0 = stock displaced insn, else previous B target VA */
    uint32_t stock_orig_w;
    uint32_t our_b_w;
    uint32_t saved_site_w;
    uint32_t final_ok;
    uint64_t linked_site_va;    /* persistent across re-calls: prevents A <-> B cycle */
    uint64_t linked_handler_va;
} ZfChainB;

static inline uint32_t zf_chain_slot_for_va(uint64_t va) {
    if (va >= ZF_PRORES_CAVE_VA && va < ZF_PRORES_CAVE_VA + ZF_PRORES_CAVE_BYTES) return 0u;
    if (va >= ZF_PRAW_CAVE_VA   && va < ZF_PRAW_CAVE_VA   + ZF_PRAW_CAVE_BYTES)   return 1u;
    if (va >= ZF_NRAW_CAVE_VA   && va < ZF_NRAW_CAVE_VA   + ZF_NRAW_CAVE_BYTES)   return 2u;
    if (va >= ZF_LOG_CAVE_VA    && va < ZF_LOG_CAVE_VA    + ZF_LOG_CAVE_BYTES)    return 3u;
    if (va >= ZF_ANAM_CAVE_VA   && va < ZF_ANAM_CAVE_VA   + ZF_ANAM_CAVE_BYTES)   return 4u;
    return 5u;
}

static inline void zf_chain_b_install_begin(ZfChainB *ch, uint64_t site_va, uint32_t stock_orig_w,
                                            uint64_t handler_va, uint64_t chain_slot_rw_pa) {
    ch->our_b_w = zf_enc_b(site_va, handler_va);
    ch->my_slot = zf_chain_slot_for_va(handler_va);
    ch->wait_spins = 0u;
    ch->hub_pa = 0u;
    ch->op = (ch->our_b_w != 0u && (chain_slot_rw_pa & 7u) == 0u) ? ZF_CHB_HUB_XL_R : ZF_CHB_IDLE;
    ch->ok = 0u;
    ch->final_ok = 0u;
    ch->site_va = site_va;
    ch->site_pa = 0u;
    ch->handler_va = handler_va;
    ch->chain_slot_rw_pa = chain_slot_rw_pa;
    ch->chain_target = 0u;
    ch->stock_orig_w = stock_orig_w;
    ch->saved_site_w = 0u;
    /* NOTE: linked_site_va & linked_handler_va intentionally preserved across re-calls! */
}

static inline FxResult zf_chain_b_install_submit(const ZfChainB *ch, FxSdkClient *c, const FxServiceModule *api,
                                                 uint64_t trans_h, uint64_t mach_h) {
    const uint64_t claim_pa = ch->hub_pa + ZF_VH_OFF_CHAIN_CLAIM;
    switch (ch->op) {
    case ZF_CHB_HUB_XL_R:   return zf_submit_xl_read(c, api, trans_h, ZF_VIDHUB_VA);
    case ZF_CHB_HUB_XL_W:   return zf_submit_xl_write(c, api, trans_h, ch->hub_pa);
    case ZF_CHB_LOCK_SET:   return zf_submit_mach_write(c, api, mach_h, claim_pa + ch->my_slot, 1u, 1u);
    case ZF_CHB_LOCK_READ:  return zf_submit_mach_read(c, api, mach_h, claim_pa, 8u);
    case ZF_CHB_LOCK_YIELD: return zf_submit_mach_write(c, api, mach_h, claim_pa + ch->my_slot, 0u, 1u);
    case ZF_CHB_XL_R:       return zf_submit_xl_read(c, api, trans_h, ch->site_va);
    case ZF_CHB_XL_W:       return zf_submit_xl_write(c, api, trans_h, ch->site_pa);
    case ZF_CHB_RD:         return zf_submit_mach_read(c, api, mach_h, ch->site_va, 4u);
    case ZF_CHB_SLOT_WR:    return zf_submit_mach_write(c, api, mach_h, ch->chain_slot_rw_pa, ch->chain_target, 8u);
    case ZF_CHB_SLOT_CLN:   return zf_submit_mach_clean(c, api, mach_h, ch->chain_slot_rw_pa, 8u);
    case ZF_CHB_SITE_WR:    return zf_submit_mach_write(c, api, mach_h, ch->site_pa, ch->our_b_w, 4u);
    case ZF_CHB_SITE_CLN:   return zf_submit_mach_clean(c, api, mach_h, ch->site_pa, 4u);
    case ZF_CHB_SITE_ISYNC: return zf_submit_mach_isync(c, api, mach_h, ch->site_va, 4u);
    case ZF_CHB_REL_CLAIM:  return zf_submit_mach_write(c, api, mach_h, claim_pa + ch->my_slot, 0u, 1u);
    default:                return FX_STATE;
    }
}

static inline int zf_chain_b_install_reply(ZfChainB *ch, const FxServiceReply *rp) {
    if (!rp || rp->result != FX_OK) {
        if (ch->hub_pa != 0u && ch->op >= ZF_CHB_LOCK_READ && ch->op < ZF_CHB_REL_CLAIM) {
            ch->final_ok = 0u;
            ch->op = ZF_CHB_REL_CLAIM;
            return 1;
        }
        ch->op = ZF_CHB_IDLE;
        return 0;
    }
    switch (ch->op) {
    case ZF_CHB_HUB_XL_R:
        if (!zf_pa_from_reply(rp, ZF_VIDHUB_VA, &ch->hub_pa)) { ch->op = ZF_CHB_IDLE; return 0; }
        ch->op = ZF_CHB_HUB_XL_W; return 1;
    case ZF_CHB_HUB_XL_W:
        if (!zf_pa_from_reply(rp, ch->hub_pa, 0)) { ch->op = ZF_CHB_IDLE; return 0; }
        ch->op = ZF_CHB_LOCK_SET; return 1;
    case ZF_CHB_LOCK_SET:
        ch->op = ZF_CHB_LOCK_READ; return 1;
    case ZF_CHB_LOCK_READ: {
        const uint64_t claims = rp->value[0];
        for (uint32_t j = 0u; j < ch->my_slot; ++j) {
            if (((claims >> (j * 8u)) & 0xffu) != 0u) {
                if (++ch->wait_spins > 32768u) { ch->final_ok = 0u; ch->op = ZF_CHB_REL_CLAIM; return 1; }
                ch->op = ZF_CHB_LOCK_YIELD;
                return 1;
            }
        }
        for (uint32_t j = ch->my_slot + 1u; j < 8u; ++j) {
            if (((claims >> (j * 8u)) & 0xffu) != 0u) {
                if (++ch->wait_spins > 32768u) { ch->final_ok = 0u; ch->op = ZF_CHB_REL_CLAIM; return 1; }
                ch->op = ZF_CHB_LOCK_READ;
                return 1;
            }
        }
        ch->op = ZF_CHB_XL_R;
        return 1;
    }
    case ZF_CHB_LOCK_YIELD:
        ch->op = ZF_CHB_LOCK_SET; return 1;
    case ZF_CHB_XL_R:
        if (!zf_pa_from_reply(rp, ch->site_va, &ch->site_pa)) { ch->final_ok = 0u; ch->op = ZF_CHB_REL_CLAIM; return 1; }
        ch->op = ZF_CHB_XL_W; return 1;
    case ZF_CHB_XL_W:
        if (!zf_pa_from_reply(rp, ch->site_pa, 0)) { ch->final_ok = 0u; ch->op = ZF_CHB_REL_CLAIM; return 1; }
        ch->op = ZF_CHB_RD; return 1;
    case ZF_CHB_RD: {
        const uint32_t cur = (uint32_t)rp->value[0];
        ch->saved_site_w = cur;
        if (cur == ch->our_b_w) {
            ch->linked_site_va = ch->site_va;
            ch->linked_handler_va = ch->handler_va;
            ch->final_ok = 1u;
            ch->op = ZF_CHB_REL_CLAIM;
            return 1;
        }
        if (ch->linked_site_va == ch->site_va && ch->linked_handler_va == ch->handler_va && zf_is_b_insn(cur)) {
            /* Already linked behind another module — never re-link or create A <-> B cycle! */
            ch->final_ok = 1u;
            ch->op = ZF_CHB_REL_CLAIM;
            return 1;
        }
        if (zf_is_b_insn(cur)) {
            ch->chain_target = zf_dec_b_target(ch->site_va, cur);
        } else if (cur == ch->stock_orig_w) {
            ch->chain_target = 0u;
        } else {
            ch->final_ok = 0u;
            ch->op = ZF_CHB_REL_CLAIM;
            return 1;
        }
        ch->op = ZF_CHB_SLOT_WR; return 1;
    }
    case ZF_CHB_SLOT_WR:    ch->op = ZF_CHB_SLOT_CLN; return 1;
    case ZF_CHB_SLOT_CLN:   ch->op = ZF_CHB_SITE_WR; return 1;
    case ZF_CHB_SITE_WR:    ch->op = ZF_CHB_SITE_CLN; return 1;
    case ZF_CHB_SITE_CLN:   ch->op = ZF_CHB_SITE_ISYNC; return 1;
    case ZF_CHB_SITE_ISYNC:
        ch->linked_site_va = ch->site_va;
        ch->linked_handler_va = ch->handler_va;
        ch->final_ok = 1u;
        ch->op = ZF_CHB_REL_CLAIM;
        return 1;
    case ZF_CHB_REL_CLAIM:
        ch->ok = ch->final_ok;
        ch->op = ZF_CHB_IDLE;
        return 0;
    default:
        ch->op = ZF_CHB_IDLE;
        return 0;
    }
}

#endif /* !ZF_FREESTANDING_CAVE */

#endif /* ZF_SUITE_ABI_H */
