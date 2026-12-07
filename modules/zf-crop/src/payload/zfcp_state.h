/* Shared EL0/EL1 state block for zf-crop.wlm (allocated in escaped core.memory).
 * Keep all fields naturally aligned and fixed-size so assembly in entry.S can
 * index header fields via compile-time offsets.
 */
#ifndef ZFCP_STATE_H
#define ZFCP_STATE_H

#include <stdint.h>

#define ZFCP_CAVE_MAGIC     UINT32_C(0x5043465a)  /* "ZFCP" */
#define ZFCP_STATE_MAGIC    UINT32_C(0x5453435a)  /* "ZCST" */

#define ZFCP_N_CUSTOM       2u   /* 0 = HX (APS-H, slot 3), 1 = MX (2x 3:2, slot 2) */
#define ZFCP_P43_ROWS       6u   /* FX, HX, DX, MX, 1:1, 16:9 */
#define ZFCP_P43_ROW_U32S   11u  /* 44 bytes per row */
#define ZFCP_P43_EV_BYTES   576u /* 18 x 32 bytes per event table */
#define ZFCP_STR_POOL_CAP   16384u
#define ZFCP_PNG_CAP        3072u
#define ZFCP_MAX_PATCHES    144u

struct zfcp_patch_rec {
    uint64_t va;
    uint64_t pa;
    uint32_t new_w;
    uint32_t saved_w;
};

struct zfcp_icon_desc {
    uint16_t flags;     /* 0x0100 */
    uint16_t pad;
    uint32_t bytes;     /* PNG byte length */
    uint64_t va;        /* VA of PNG bytes inside state->png */
};

struct zfcp_str_entry {
    uint32_t off;       /* byte offset into state->str_pool */
    uint32_t bytes;     /* byte length (UTF-16LE, excluding NUL) */
};

/* Offsets used by entry.S (verified by _Static_assert in crop.c and module.c):
 *   +0x00: magic (u32)
 *   +0x04: enabled (u32: 0 = stock passthrough, 1 = active)
 *   +0x08: save_seq (u32: incremented by EL1 Page 43 OK handler on user selection)
 *   +0x0C: last_area (u32: last area committed via Page 43 OK handler)
 *   +0x10: chain_icon_idx (u64: previous B target at 0x40338A1C, 0 = stock)
 *   +0x18: chain_icon_val (u64: previous B target at 0x40338AEC, 0 = stock)
 *   +0x20: chain_menu_text (u64: previous B target at 0x40338EE8, 0 = stock)
 *   +0x28: tables_applied (u32: 1 once zfcp_el1_init populated RW .data & backup)
 *   +0x2C: reserved (u32)
 *   +0x30: icons[9] (9 x 16 B = 144 B, ends +0xC0)
 *   +0xC0: af_gui_cells[2][9][3][10] (2 tables A/B x 9 layouts x 3 crops x 20 B = 1080 B, ends +0x4F8)
 *   +0x4F8: pad_u64 (8 B -> +0x500)
 *   +0x500: str_idx[29][12] (29 x 12 x 8 B = 2784 B, ends +0xFE0)
 */
#define ZFCP_OFF_ENABLED         0x04u
#define ZFCP_OFF_SAVE_SEQ        0x08u
#define ZFCP_OFF_LAST_AREA       0x0cu
#define ZFCP_OFF_CHAIN_ICON_IDX  0x10u
#define ZFCP_OFF_CHAIN_ICON_VAL  0x18u
#define ZFCP_OFF_CHAIN_MENU_TXT  0x20u
#define ZFCP_OFF_ICONS           0x30u
#define ZFCP_OFF_AF_GUI_CELLS    0xc0u
#define ZFCP_OFF_STR_IDX         0x500u
#define ZFCP_OFF_AF_GUI_MASKS    0x4fe0u
#define ZFCP_OFF_IMENU_ICONS     0x5068u
#define ZFCP_OFF_IMENU_TEXTS     0x5078u
#define ZFCP_OFF_IMENU_MAP       0x5098u
#define ZFCP_OFF_IMENU_COUNT     0x50d8u
#define ZFCP_OFF_FN_ICONS        0x50e0u
#define ZFCP_OFF_FN_TEXTS        0x50f0u
#define ZFCP_OFF_FN_MAP          0x5110u
#define ZFCP_OFF_QA_MAP          0x5150u
#define ZFCP_OFF_QA_MAP_DESC     0x5190u
#define ZFCP_OFF_QA_ITEM         0x51b0u
#define ZFCP_OFF_QA_TILE_ICONS   0x51e0u
#define ZFCP_OFF_QA_TILE_TEXTS   0x5270u
#define ZFCP_OFF_QA_SCR_A84      0x5300u
#define ZFCP_OFF_QA_SCR_B84      0x56b0u
#define ZFCP_OFF_QA_SCR_A1       0x5a60u

/* 24-byte 12-tile i-menu grid icon/text lookup entry (matches 0x0A02875AE0 / 0x0A0287B1C0) */
struct zfcp_qa_tile_ent {
    uint32_t key;
    uint32_t typ;
    uint32_t val;
    uint32_t pad;
    uint64_t ptr;
};

/* Native 6-box single-row i-menu sub-bar descriptor tree (0x46be..c3 / 0x47b3..b8, w1=1, cnt=16) */
struct zfcp_qa_bar {
    uint8_t  subs[16u * 16u];  /* 16 x 16 B sub-slot array ([0]=text, [3..8]=6 boxes, [15]=footer) */
    uint64_t p2[6][5];         /* 6 x 40 B box wrapper structs ([1] -> &desc[k]) */
    uint8_t  desc[6][0x38];    /* 6 x 56 B widget descriptors (wid, arr, cnt, bss ptrs) */
};

struct zfcp_rw_backup {
    uint32_t raw[ZFCP_N_CUSTOM][3];
    uint32_t jpeg_lms[ZFCP_N_CUSTOM][3];
    uint32_t window[ZFCP_N_CUSTOM][3];
    uint32_t origin[ZFCP_N_CUSTOM];
    uint32_t qraw[ZFCP_N_CUSTOM];
    uint32_t qjpeg[ZFCP_N_CUSTOM];
    uint32_t jpeg_out[ZFCP_N_CUSTOM][6];
    uint32_t crop[ZFCP_N_CUSTOM][6];
    uint32_t display_col2[8];
    uint32_t rawout[ZFCP_N_CUSTOM][10];
    uint32_t t1[ZFCP_N_CUSTOM][18];
    uint64_t isp_k0[ZFCP_N_CUSTOM];
    uint64_t isp_s0[ZFCP_N_CUSTOM];
    uint64_t isp_k1[ZFCP_N_CUSTOM];
    uint64_t isp_s1[ZFCP_N_CUSTOM];
    uint64_t isp_k1_alt[ZFCP_N_CUSTOM];
    uint64_t isp_s1_alt[ZFCP_N_CUSTOM];
    uint64_t bada00[ZFCP_N_CUSTOM];
    uint64_t bada48[ZFCP_N_CUSTOM];
    uint64_t bada90[ZFCP_N_CUSTOM];
    uint64_t badca0[ZFCP_N_CUSTOM];
    uint64_t badcf0[ZFCP_N_CUSTOM];
    uint64_t lcd_lv_jt[ZFCP_N_CUSTOM];
    uint32_t blackout[ZFCP_N_CUSTOM];
    uint32_t area_class[ZFCP_N_CUSTOM];
    uint32_t af_cmp_map_5;
    uint64_t max_jt[ZFCP_N_CUSTOM];
    uint32_t lit_af_map[ZFCP_N_CUSTOM];
    uint16_t dist_9428[ZFCP_N_CUSTOM];
    uint16_t dist_f1d0[ZFCP_N_CUSTOM];
    uint16_t dist_f1e2[ZFCP_N_CUSTOM];
    uint16_t dist_f1f4[ZFCP_N_CUSTOM];
    int16_t  af_multi_0[77][ZFCP_N_CUSTOM][14];
    int16_t  af_single_0[9][ZFCP_N_CUSTOM][14];
    uint64_t p43_rows_ptr;
    uint64_t p43_evptr_ptr;
    uint16_t p43_count;
    uint16_t pad_bk;
    uint32_t lv_mode_map_3;
    uint64_t p43_vt_entry;
    /* v0.2 newly patched RW .data tables */
    uint64_t crop_orig_jt[ZFCP_N_CUSTOM];
    uint64_t af_dims_jt_1;
    uint32_t sensor_timing[ZFCP_N_CUSTOM];
    uint64_t sapp_mode_jt[ZFCP_N_CUSTOM];
    uint32_t ae_area_cls[ZFCP_N_CUSTOM];
    uint32_t af_gui_map_rw[ZFCP_N_CUSTOM];
    uint32_t roi_bounds_1;
    uint32_t photo_dis_flag[2];
    uint32_t pad_bk3;
    uint64_t qa_tile_desc_arr[10];
    uint32_t qa_tile_desc_cnt[10];
    uint64_t qa_bar_ent_ptr[3];
    uint64_t ae_scene_jt_2;
};

struct zfcp_state {
    uint32_t magic;                             /* +0x000 */
    uint32_t enabled;                           /* +0x004 */
    uint32_t save_seq;                          /* +0x008 */
    uint32_t last_area;                         /* +0x00C */
    uint64_t chain_icon_idx;                    /* +0x010 */
    uint64_t chain_icon_val;                    /* +0x018 */
    uint64_t chain_menu_text;                   /* +0x020 */
    uint32_t tables_applied;                    /* +0x028 */
    uint32_t reserved0;                         /* +0x02C */

    struct zfcp_icon_desc icons[9];             /* +0x030 (144 B) */
    int16_t af_gui_cells[2][9][3][10];          /* +0x0C0 (1080 B) */
    uint64_t pad_align;                         /* +0x4F8 */

    struct zfcp_str_entry str_idx[29][12];      /* +0x500 (2784 B) */
    uint8_t  str_pool[ZFCP_STR_POOL_CAP];       /* +0xFE0 (16384 B, ends +0x4FE0) */
    uint32_t af_gui_masks[3][11];               /* +0x4FE0 (3 x 44 B = 132 B, 23x13 AF bitmasks) */
    uint32_t pad_masks;                         /* +0x5064 (align to 8 B -> +0x5068) */

    /* Zero-overflow i-menu (0x0C), Fn quick-area, Info/Touch, & QA descriptor shadows */
    uint16_t imenu_icons[8];                    /* +0x5068 (16 B) */
    uint32_t imenu_texts[8];                    /* +0x5078 (32 B) */
    uint32_t imenu_map[8][2];                   /* +0x5098 (64 B) */
    uint32_t imenu_count;                       /* +0x50D8 (4 B) */
    uint32_t pad_imenu;                         /* +0x50DC (4 B) */
    uint16_t fn_icons[8];                       /* +0x50E0 (16 B) */
    uint32_t fn_texts[8];                       /* +0x50F0 (32 B) */
    uint32_t fn_map[8][2];                      /* +0x5110 (64 B) */
    uint32_t qa_map[8][2];                      /* +0x5150 (64 B) */
    uint64_t qa_map_desc[4];                    /* +0x5190 (32 B: [0..1] Photo, [2..3] Movie) */
    uint64_t qa_item[6];                        /* +0x51B0 (48 B: clone of 0x437FE7A0) */
    struct zfcp_qa_tile_ent qa_tile_icons[6];   /* +0x51E0 (144 B: 12-tile i-menu icons) */
    struct zfcp_qa_tile_ent qa_tile_texts[6];   /* +0x5270 (144 B: 12-tile i-menu labels) */
    uint32_t qa_scr_a84[118 * 2];               /* +0x5300 (944 B: 0x42A03658 shadow, 84 -> 0x624) */
    uint32_t qa_scr_b84[118 * 2];               /* +0x56B0 (944 B: 0x42A03A08 shadow, 84 -> 0x66A) */
    uint32_t qa_scr_a1[64 * 2];                 /* +0x5A60 (512 B: 0x42A03DB8 shadow,  1 -> 0x624) */
    struct zfcp_qa_bar qa_bar[3];               /* 3 x 832 B: 6-box single-row sub-bars (A1, A84, B84) */

    uint8_t  png[ZFCP_PNG_CAP];                 /* 3072 B */

    /* Synthesized Still & LV ISP blocks (0-diff formulas) + dedicated BADCA0/BADCF0 */
    uint32_t k0[ZFCP_N_CUSTOM][94];             /* 2 x 376 B */
    uint32_t s0[ZFCP_N_CUSTOM][14];             /* 2 x 56 B */
    uint8_t  k1[ZFCP_N_CUSTOM][0x178];          /* 2 x 376 B */
    uint16_t s1[ZFCP_N_CUSTOM][28];             /* 2 x 56 B */
    uint16_t badca0[ZFCP_N_CUSTOM][8];          /* 2 x 7 u16 (+1 pad u16) Still ISP ROI */
    uint16_t badcf0[ZFCP_N_CUSTOM][8];          /* 2 x 7 u16 (+1 pad u16) LV ISP ROI */

    /* Native Page 43 6-row menu structures */
    uint32_t p43_rows[ZFCP_P43_ROWS][ZFCP_P43_ROW_U32S];
    uint64_t p43_evptr[ZFCP_P43_ROWS];
    uint8_t  p43_events[ZFCP_P43_ROWS][ZFCP_P43_EV_BYTES];

    /* Single-call EL1 batch .text patch table (eliminates torn MOVZ+MOVK SMP window) */
    uint32_t patch_count;
    uint32_t defer_idx0;
    uint32_t defer_idx1;
    uint32_t pad_patch;
    struct zfcp_patch_rec patches[ZFCP_MAX_PATCHES];

    /* Full verbatim RW .data backup for 100% clean Off (stock) / STOP */
    struct zfcp_rw_backup backup;
};

#define ZFCP_STATE_BYTES ((uint32_t)sizeof(struct zfcp_state))

#endif /* ZFCP_STATE_H */
