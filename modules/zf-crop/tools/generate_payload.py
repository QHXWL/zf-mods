#!/usr/bin/env python3
"""Generate src/zf_crop_payload.h for zf-crop.wlm (Nikon Zf C 3.01).

Compiles and links src/payload/{entry.S, crop.c} into the DRAM .text cave:
  - Code cave:      0x41280000 .. 0x4128AFFF (44 KiB max)
  - RO shadow page: 0x4128B000 .. 0x4128BFFF (4 KiB fixed 32-bit-addressable shadow tables)
  - Guard page:     0x4127F000 .. 0x4127FFFF (untouched above zf-topscreen 0x4127E000)

When --eg <path> is given (your own decrypted Zf C 3.01 EG payload), verifies:
  - every .text hook/patch site's stock instruction word (or valid idempotent TATTR clamp);
  - every firmware callee entry word;
  - cave range 0x41280000..0x4128BFFF is 100% zero;
  - zero overlap with zf-topscreen, zf-burst (except dynamic B-chaining at 0x40338A1C/AEC),
    and Fenestra link81 (except dynamic B-chaining at 0x40338EE8);
  - zero FP/SIMD instructions inside the compiled cave.
"""
from __future__ import annotations

import argparse
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

PAYLOAD_VERSION = 3
TEXT_BASE = 0x40160000
DATA_VMA = 0x0A02808000
DATA_OFF = 0x04777000

CAVE_VA = 0x41280000
CAVE_TOTAL = 0xC000       # 48 KiB (12 x 4 KiB pages)
CAVE_CODE_MAX = 0xB000    # 44 KiB for code
RO_SHADOW_VA = 0x4128B000

# Fixed offsets inside RO_SHADOW_VA (must match src/payload/zf_c301.h)
RO_EXIF_VA       = RO_SHADOW_VA + 0x0000
RO_DECODE_VA     = RO_SHADOW_VA + 0x0080
RO_PB_CLS_VA     = RO_SHADOW_VA + 0x0100
RO_PB_JT1_VA     = RO_SHADOW_VA + 0x0140
RO_PB_JT2_VA     = RO_SHADOW_VA + 0x0180
RO_PB_JT3_VA     = RO_SHADOW_VA + 0x01C0
RO_PB_JT4_VA     = RO_SHADOW_VA + 0x0210
RO_PB_JT5_VA     = RO_SHADOW_VA + 0x0260
RO_PB_JT6_VA     = RO_SHADOW_VA + 0x02B0
RO_PB_JT7_VA     = RO_SHADOW_VA + 0x0300
RO_PB_JT8_VA     = RO_SHADOW_VA + 0x0380
RO_AF_GUI_MAP_VA = RO_SHADOW_VA + 0x0440
RO_PTP_DIMS_VA   = RO_SHADOW_VA + 0x0480

DEFAULTS = {
    "ZFCP_PAYLOAD_VERSION": PAYLOAD_VERSION,
    "ZFCP_RO_SHADOW_VA":    RO_SHADOW_VA,
    "ZFCP_RO_BADA_ORIG_OFF": 0x0400,
    # Continuations & firmware targets
    "CONT_SYSCTL":       0x40D64E90,
    "CONT_NCSET":        0x408305A0,
    "BAYER_Q4_DX":       0x41027DB8,
    "BAYER_Q4_MISS":     0x41027EA8,
    "BAYER_Q4_JOIN":     0x41027E40,
    "BAYER_Q8_DX":       0x41027F74,
    "BAYER_Q8_MISS":     0x41027FB0,
    "BAYER_Q8_JOIN":     0x41027FFC,
    "BAYER_Q16_DX":      0x41027D88,
    "BAYER_Q32_DX":      0x41027EE4,
    "CONT_CROP_ORIG":    0x41028A20,
    "CONT_PTP_DIMS":     0x407F6DE0,
    "CONT_AE_SW1":       0x40DFCF58,
    "CONT_AE_SW2":       0x40DFDD08,
    "AE_SW2_JOIN":       0x40DFDD2C,
    "CONT_LV_SRC_DX":    0x41030294,
    "LV_SRC_RET":        0x410301B4,
    "CONT_LV_HSFC_R7":   0x410302D0,
    "CONT_LV_HSFC_R1":   0x4103023C,
    "CONT_EVF_11":       0x410308BC,
    "EVF_LV_32":         0x4103085C,
    "EVF_LV_RET":        0x41030814,
    "BADA_LV_TAIL_32":   0x4102F8A8,
    "BADA_STILL_TAIL":   0x4102F844,
    "CONT_GUI_AF_LIT":   0x40480184,
    "CONT_AF_GUI_IDX":   0x411478C4,
    "CONT_POINTS_CELLS": 0x411472F8,
    "CONT_CORNER_CELLS": 0x41147810,
    "CONT_AF_CELLS_FN2": 0x4114754C,
    "CONT_AF_CELLS_FN3": 0x41147618,
    "CONT_AF_CELLS_FN4": 0x4114772C,
    "CONT_AF_BITMASK":   0x411478AC,
    "FN_MENU_SET_GREY":  0x403BA948,
    "CONT_P26_ICON":     0x405E6764,
    "P26_ICON_JOIN":     0x405E6784,
    "CONT_P42_ICON":     0x405E8664,
    "P42_ICON_JOIN":     0x405E8684,
    "CONT_LMS_MENU":     0x405E7D98,
    "LMS_MENU_JOIN":     0x405E7DE8,
    "CONT_LMS_ALT_L":    0x405F2838,
    "LMS_ALT_L_JOIN":    0x405F2868,
    "CONT_LMS_ALT_M":    0x405F28D8,
    "LMS_ALT_M_JOIN":    0x405F2908,
    "CONT_LMS_ALT_S":    0x405F2978,
    "LMS_ALT_S_JOIN":    0x405F29A8,
    "CONT_MENU_TEXT":    0x40338EEC,
    "CONT_ICON_IDX":     0x40338A20,
    "CONT_ICON_VAL":     0x40338AF0,
    "CONT_LV_OSD_ICON":  0x4042660C,
    "LV_OSD_JOIN":       0x4042662C,
    "CONT_DX_ALERT":     0x4043F630,
    "DX_ALERT_MATCH":    0x4043F63C,
    "PB_ICON_JOIN":      0x4065BA1C,
    # Phase 2: Zero-overflow i-menu, Fn, Info/Touch, Dial, & QA staging
    "CONT_IMENU_BUILD":  0x404A4EC4,
    "IMENU_BUILD_JOIN":  0x404A50D0,
    "CONT_IMENU_TEXT":   0x404A6EE4,
    "IMENU_TEXT_JOIN":   0x404A6EF0,
    "CONT_IMENU_TITLE":  0x404A96F4,
    "IMENU_TITLE_JOIN":  0x404A986C,
    "CONT_IMENU_GREY":   0x404A6F7C,
    "IMENU_GREY_YES":    0x404A6F64,
    "IMENU_GREY_NO":     0x404A6FA4,
    "CONT_IMENU_CUR":    0x404A81C8,
    "IMENU_CUR_JOIN":    0x404A82D8,
    "CONT_FN_BUILD":     0x404F4260,
    "CONT_FN_CUR":       0x404F4850,
    "FN_CUR_JOIN":       0x404F4860,
    "CONT_FN_DIAL_LP":   0x404F49A0,
    "FN_DIAL_LP_JOIN":   0x404F49B4,
    "CONT_FN_DIAL_SET":  0x404F4A04,
    "FN_DIAL_SET_JOIN":  0x404F4A10,
    "CONT_FN_DIS":       0x404F4A90,
    "FN_DIS_JOIN":       0x404F4AB0,
    "CONT_FN_DIS_CHK":   0x404F4AE8,
    "FN_DIS_RESTRICT":   0x404F4AF0,
    "CONT_FN_ICONS":     0x4045DE38,
    "CONT_FN_TEXTS":     0x4045DEBC,
    "FN_TEXTS_JOIN":     0x4045DEC8,
    "CONT_INFO_ICONS":   0x40496CAC,
    "CONT_INFO_TEXTS":   0x40496D38,
    "INFO_TEXTS_JOIN":   0x40496D44,
    "CONT_QA_OSD":       0x404F4FF8,
    "CONT_QA_ITEM_0":    0x404E3E20,
    "CONT_QA_ITEM_1":    0x404E6CD8,
    "CONT_QA_ITEM_2":    0x404E8DF4,
    "CONT_QA_ITEM_3":    0x404EC35C,
    "CONT_QA_ITEM_4":    0x404ED5D0,
    "CONT_QA_ITEM_5":    0x404F1974,
    "CONT_QA_ITEM_6":    0x404F1CB0,
    "CONT_QA_ITEM_7":    0x404F4D6C,
    "CONT_QA_ITEM_8":    0x404F5318,
    "CONT_QA_ITEM_9":    0x404E5ED4,
    "CONT_LV_IMENU_BUILD": 0x404534C8,
    "CONT_LV_IMENU_TEXT":  0x4044F4C4,
    "CONT_LV_IMENU_GREY":  0x4044F558,
    "CONT_LV_IMENU_GCHK":  0x4044F5D8,
    "LV_IMENU_GREY_YES":   0x4044F5E4,
    "LV_IMENU_GREY_NO":    0x4044F5E8,
    "CONT_LV_IMENU_SYNC1": 0x404569BC,
    "CONT_LV_IMENU_SYNC2": 0x404569D4,
    "CONT_IMENU_TILE_ICON": 0x404DE218,
    "CONT_QA_SCR_TBL":      0x404F6F04,
}


def enc_movz64(rd: int, imm16: int) -> int:
    return 0xD2800000 | ((imm16 & 0xFFFF) << 5) | (rd & 31)


def enc_movk64_lsl16(rd: int, imm16: int) -> int:
    return 0xF2A00000 | ((imm16 & 0xFFFF) << 5) | (rd & 31)


def enc_branch(src: int, dst: int, link: bool) -> int:
    diff = dst - src
    assert diff % 4 == 0, f"unaligned branch {src:#x} -> {dst:#x}"
    imm = diff // 4
    assert -(1 << 25) <= imm < (1 << 25), f"branch out of range {src:#x} -> {dst:#x}"
    return (0x94000000 if link else 0x14000000) | (imm & 0x03FFFFFF)


# Flags stored per hook entry for EL0 module.c preflight/chaining:
FLAG_NONE       = 0
FLAG_CHAIN_B    = 1  # accept stock OR existing unconditional B target (save target for chaining!)
FLAG_IDEMPOTENT = 2  # accept stock OR already-patched idempotent word (e.g. TATTR clamp)

# Ordered 0..N-1: install 0 -> N-1 (safety & resolvers first, UI/menus last); restore N-1 -> 0.
# Tuple: (name, va, orig_u32, kind, sym_or_val, flags)
#   kind: "B", "BL", "RAW"
TEXT_PATCHES: list[tuple[str, int, int, str, str | int, int]] = [
    # 1. Safety hooks (FIRST)
    ("sysctl_shutdown_rst", 0x40D64E8C, 0xAA0003F3, "B",   "t_sysctl_rst",     FLAG_NONE),
    ("ncset_save_clamp",    0x4083059C, 0x2A0003E2, "B",   "s_ncset_clamp",    FLAG_NONE),
    # 2. Virtual icon & string resolvers + 8 idempotent TATTR clamps
    ("icon_res_idx",        0x40338A1C, 0xD284CF09, "B",   "s_icon_idx",       FLAG_CHAIN_B),
    ("icon_res_val",        0x40338AEC, 0xD284CF08, "B",   "s_icon_val",       FLAG_CHAIN_B),
    ("menu_text_get_chain", 0x40338EE8, 0xD29ED509, "B",   "s_menu_text",      FLAG_CHAIN_B),
    ("tattr_clamp_0",       0x40338F6C, 0xB940010B, "RAW", 0x528176CB,         FLAG_IDEMPOTENT),
    ("tattr_clamp_1",       0x40339034, 0xB9400108, "RAW", 0x528176C8,         FLAG_IDEMPOTENT),
    ("tattr_clamp_2",       0x40339070, 0xB940010A, "RAW", 0x528176CA,         FLAG_IDEMPOTENT),
    ("tattr_clamp_3",       0x40339134, 0xB940010A, "RAW", 0x528176CA,         FLAG_IDEMPOTENT),
    ("tattr_clamp_4",       0x40339228, 0xB9400108, "RAW", 0x528176C8,         FLAG_IDEMPOTENT),
    ("tattr_clamp_5",       0x40339280, 0xB9400108, "RAW", 0x528176C8,         FLAG_IDEMPOTENT),
    ("tattr_clamp_6",       0x40339324, 0xB940010A, "RAW", 0x528176CA,         FLAG_IDEMPOTENT),
    ("tattr_clamp_7",       0x403393E8, 0xB940010A, "RAW", 0x528176CA,         FLAG_IDEMPOTENT),
    # 3. RAW / Bayer (1/4, 1/8, 1/16, 1/32) / EXIF / Slot-6 L-M-S & Grab-Bit metadata / AE switches
    ("bayer_stats_q4",      0x41027DB4, 0x540007A1, "B",   "s_bayer_q4",       FLAG_NONE),
    ("bayer_stats_q8",      0x41027F70, 0x54000201, "B",   "s_bayer_q8",       FLAG_NONE),
    ("bayer_stats_q16",     0x41027D84, 0x54000921, "B",   "s_bayer_q16",      FLAG_NONE),
    ("bayer_stats_q32",     0x41027EE0, 0x54000681, "B",   "s_bayer_q32",      FLAG_NONE),
    ("exif_crop_lo",        0x406E076C, 0xD281E28A, "RAW", enc_movz64(10, RO_EXIF_VA & 0xFFFF),        FLAG_NONE),
    ("exif_crop_hi",        0x406E0770, 0xF2A87D4A, "RAW", enc_movk64_lsl16(10, RO_EXIF_VA >> 16),     FLAG_NONE),
    ("ae_metering_sw1",     0x40DFCF54, 0x34000281, "B",   "s_ae_sw1",         FLAG_NONE),
    ("ae_metering_sw2",     0x40DFDD04, 0x528000B4, "B",   "s_ae_sw2",         FLAG_NONE),
    # 4. Playback 3:2 class table (6 sites), 8 preview JTs, & SDR/HLG icons
    ("pb_cls_1_lo",         0x407DC250, 0xD289D008, "RAW", enc_movz64(8, RO_PB_CLS_VA & 0xFFFF),       FLAG_NONE),
    ("pb_cls_1_hi",         0x407DC254, 0xF2A87D88, "RAW", enc_movk64_lsl16(8, RO_PB_CLS_VA >> 16),    FLAG_NONE),
    ("pb_cls_2_lo",         0x407DCAF0, 0xD289D00A, "RAW", enc_movz64(10, RO_PB_CLS_VA & 0xFFFF),      FLAG_NONE),
    ("pb_cls_2_hi",         0x407DCAF4, 0xF2A87D8A, "RAW", enc_movk64_lsl16(10, RO_PB_CLS_VA >> 16),   FLAG_NONE),
    ("pb_cls_3_lo",         0x407DDB30, 0xD289D009, "RAW", enc_movz64(9, RO_PB_CLS_VA & 0xFFFF),       FLAG_NONE),
    ("pb_cls_3_hi",         0x407DDB34, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PB_CLS_VA >> 16),    FLAG_NONE),
    ("pb_cls_4_lo",         0x407E8A84, 0xD289D009, "RAW", enc_movz64(9, RO_PB_CLS_VA & 0xFFFF),       FLAG_NONE),
    ("pb_cls_4_hi",         0x407E8A88, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PB_CLS_VA >> 16),    FLAG_NONE),
    ("pb_cls_5_lo",         0x407EC5FC, 0xD289D009, "RAW", enc_movz64(9, RO_PB_CLS_VA & 0xFFFF),       FLAG_NONE),
    ("pb_cls_5_hi",         0x407EC600, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PB_CLS_VA >> 16),    FLAG_NONE),
    ("pb_cls_6_lo",         0x407EEA68, 0xD289D009, "RAW", enc_movz64(9, RO_PB_CLS_VA & 0xFFFF),       FLAG_NONE),
    ("pb_cls_6_hi",         0x407EEA6C, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PB_CLS_VA >> 16),    FLAG_NONE),
    ("pb_jt_1_lo",          0x407E38F4, 0xD289190C, "RAW", enc_movz64(12, RO_PB_JT1_VA & 0xFFFF),      FLAG_NONE),
    ("pb_jt_1_hi",          0x407E38F8, 0xF2A87D8C, "RAW", enc_movk64_lsl16(12, RO_PB_JT1_VA >> 16),   FLAG_NONE),
    ("pb_jt_2_lo",          0x407E392C, 0xD289120C, "RAW", enc_movz64(12, RO_PB_JT2_VA & 0xFFFF),      FLAG_NONE),
    ("pb_jt_2_hi",          0x407E3930, 0xF2A87D8C, "RAW", enc_movk64_lsl16(12, RO_PB_JT2_VA >> 16),   FLAG_NONE),
    ("pb_jt_3_lo",          0x407E3B90, 0xD289200A, "RAW", enc_movz64(10, RO_PB_JT3_VA & 0xFFFF),      FLAG_NONE),
    ("pb_jt_3_hi",          0x407E3B94, 0xF2A87D8A, "RAW", enc_movk64_lsl16(10, RO_PB_JT3_VA >> 16),   FLAG_NONE),
    ("pb_jt_4_lo",          0x407E3FB4, 0xD2895309, "RAW", enc_movz64(9, RO_PB_JT4_VA & 0xFFFF),       FLAG_NONE),
    ("pb_jt_4_hi",          0x407E3FB8, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PB_JT4_VA >> 16),    FLAG_NONE),
    ("pb_jt_5_lo",          0x407E3FE0, 0xD2894A09, "RAW", enc_movz64(9, RO_PB_JT5_VA & 0xFFFF),       FLAG_NONE),
    ("pb_jt_5_hi",          0x407E3FE4, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PB_JT5_VA >> 16),    FLAG_NONE),
    ("pb_jt_6_lo",          0x407E59A0, 0xD289690A, "RAW", enc_movz64(10, RO_PB_JT6_VA & 0xFFFF),      FLAG_NONE),
    ("pb_jt_6_hi",          0x407E59A4, 0xF2A87D8A, "RAW", enc_movk64_lsl16(10, RO_PB_JT6_VA >> 16),   FLAG_NONE),
    ("pb_jt_7_lo",          0x407E8364, 0xD2898F09, "RAW", enc_movz64(9, RO_PB_JT7_VA & 0xFFFF),       FLAG_NONE),
    ("pb_jt_7_hi",          0x407E8368, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PB_JT7_VA >> 16),    FLAG_NONE),
    ("pb_jt_8_lo",          0x407E8568, 0xD2898109, "RAW", enc_movz64(9, RO_PB_JT8_VA & 0xFFFF),       FLAG_NONE),
    ("pb_jt_8_hi",          0x407E856C, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PB_JT8_VA >> 16),    FLAG_NONE),
    ("pb_sdr_icon_switch",  0x4065B940, 0xF8687928, "B",   "s_pb_icon",        FLAG_NONE),
    ("pb_hlg_icon_switch",  0x4065B9F8, 0xF8687928, "B",   "s_pb_icon",        FLAG_NONE),
    # 5. Live View & AF
    ("lv_src_size_gate",    0x41030290, 0x54FFF920, "B",   "s_lv_src_size",    FLAG_NONE),
    ("lv_src_hsfc_r7",      0x410302CC, 0x35FFF748, "B",   "s_lv_src_hsfc_r7", FLAG_NONE),
    ("lv_src_hsfc_r1",      0x41030238, 0x35FFFBE8, "B",   "s_lv_src_hsfc_r1", FLAG_NONE),
    ("evf_lv_size_branch",  0x410308B8, 0x54FFFAE1, "B",   "s_evf_lv_size",    FLAG_NONE),
    ("af_cls_area2_32",     0x40EEFD84, 0x2A1703E8, "RAW", 0x52800008,         FLAG_NONE),
    ("af_mx_mask_0",        0x40EEFDA4, 0x52800EAA, "RAW", 0x52800EEA,         FLAG_NONE),
    ("af_mx_mask_1",        0x40EF30DC, 0x52801D49, "RAW", 0x52801DC9,         FLAG_NONE),
    ("af_mx_mask_2",        0x40EF77B0, 0x52801D4B, "RAW", 0x52801DCB,         FLAG_NONE),
    ("af_mx_mask_3",        0x40EF78DC, 0x52801D4B, "RAW", 0x52801DCB,         FLAG_NONE),
    ("af_mx_mask_4",        0x40EF7C7C, 0x52800EAA, "RAW", 0x52800EEA,         FLAG_NONE),
    ("af_mx_mask_5",        0x40EF861C, 0x52801D4A, "RAW", 0x52801DCA,         FLAG_NONE),
    ("af_gui_map_ro_lo",    0x407F6EB4, 0xD28A3808, "RAW", enc_movz64(8, RO_AF_GUI_MAP_VA & 0xFFFF),   FLAG_NONE),
    ("af_gui_map_ro_hi",    0x407F6EB8, 0xF2A87D88, "RAW", enc_movk64_lsl16(8, RO_AF_GUI_MAP_VA >> 16), FLAG_NONE),
    ("af_ptp_dims_lo",      0x407F6D8C, 0xD28A2C09, "RAW", enc_movz64(9, RO_PTP_DIMS_VA & 0xFFFF),     FLAG_NONE),
    ("af_ptp_dims_hi",      0x407F6D90, 0xF2A87D89, "RAW", enc_movk64_lsl16(9, RO_PTP_DIMS_VA >> 16),  FLAG_NONE),
    ("gui_af_lit_map",      0x40480180, 0xD2827A13, "B",   "s_gui_af_lit",     FLAG_NONE),
    ("af_gui_idx_fn",       0x411478C0, 0x39402009, "B",   "s_af_gui_idx",     FLAG_NONE),
    ("points_fn_cells",     0x411472F4, 0x9A8A0135, "B",   "s_points_cells",   FLAG_NONE),
    ("corner_fn_cells",     0x4114780C, 0x9A890149, "B",   "s_corner_cells",   FLAG_NONE),
    ("af_cells_fn2",        0x41147548, 0x9A890116, "B",   "s_af_cells_fn2",   FLAG_NONE),
    ("af_cells_fn3",        0x41147614, 0x9A890155, "B",   "s_af_cells_fn3",   FLAG_NONE),
    ("af_cells_fn4",        0x41147728, 0x9A890149, "B",   "s_af_cells_fn4",   FLAG_NONE),
    ("af_bitmask",          0x411478A8, 0x9BA22001, "B",   "s_af_bitmask",     FLAG_NONE),
    # 6. Native Menus, L/M/S Labels, LV HUD Icon, DX Crop Alert Blink, & i-Menu/Fn/Info/QA (LAST)
    ("p43_c15_c30_grey",    0x405E85FC, 0x97F748D3, "BL",  "t_p43_grey",       FLAG_NONE),
    ("parent_p26_icon",     0x405E6760, 0x7100041F, "B",   "s_p26_icon",       FLAG_NONE),
    ("parent_p42_icon",     0x405E8660, 0x7100041F, "B",   "s_p42_icon",       FLAG_NONE),
    ("lms_menu_hook",       0x405E7D94, 0x7100201F, "B",   "s_lms_menu",       FLAG_NONE),
    ("lms_alt_l_hook",      0x405F2834, 0x7100201F, "B",   "s_lms_alt_l",      FLAG_NONE),
    ("lms_alt_m_hook",      0x405F28D4, 0x7100201F, "B",   "s_lms_alt_m",      FLAG_NONE),
    ("lms_alt_s_hook",      0x405F2974, 0x7100201F, "B",   "s_lms_alt_s",      FLAG_NONE),
    ("lv_osd_icon_lookup",  0x40426608, 0xF100191F, "B",   "s_lv_osd_icon",    FLAG_NONE),
    ("dx_alert_blink",      0x4043F62C, 0x71001B1F, "B",   "s_dx_alert_blink", FLAG_NONE),
    # Group A: i-menu sub-page 0x0C (5 hooks)
    ("imenu_area_build",    0x404A4EC0, 0xD286B009, "B",   "t_imenu_area_build", FLAG_NONE),
    ("imenu_text_cb",       0x404A6EE0, 0xD28ECF08, "B",   "s_imenu_text_cb",  FLAG_NONE),
    ("imenu_title_text",    0x404A96F0, 0xD28ECF08, "B",   "s_imenu_title_text", FLAG_NONE),
    ("imenu_grey_cb",       0x404A6F78, 0xD28C1C09, "B",   "s_imenu_grey_cb",  FLAG_NONE),
    ("imenu_cur_idx",       0x404A81C4, 0xD28C1C13, "B",   "s_imenu_cur_idx",  FLAG_NONE),
    # Group B: Fn Quick-Area, Info/Touch, Dial, & 10 dynamic 0x43800528 QA item-descriptor sites
    ("fn_info_build",       0x404F425C, 0xD10143FF, "B",   "t_fn_info_build",  FLAG_NONE),
    ("fn_cur_idx",          0x404F484C, 0xD28EF814, "B",   "s_fn_cur_idx",     FLAG_NONE),
    ("fn_dial_loop",        0x404F499C, 0xD28EF81B, "B",   "s_fn_dial_loop",   FLAG_NONE),
    ("fn_dial_set",         0x404F4A00, 0xD28EF808, "B",   "s_fn_dial_set",    FLAG_NONE),
    ("fn_is_dis",           0x404F4A8C, 0xD28EF814, "B",   "s_fn_is_dis",      FLAG_NONE),
    ("fn_is_dis_chk",       0x404F4AE4, 0x7100213F, "B",   "s_fn_is_dis_chk",  FLAG_NONE),
    ("fn_quick_icons",      0x4045DE34, 0xF2E0000C, "B",   "s_fn_icons",       FLAG_NONE),
    ("fn_quick_texts",      0x4045DEB8, 0xD28ECF00, "B",   "s_fn_texts",       FLAG_NONE),
    ("info_touch_icons",    0x40496CA8, 0xF2E0000C, "B",   "s_info_icons",     FLAG_NONE),
    ("info_touch_texts",    0x40496D34, 0xD28ECF14, "B",   "s_info_texts",     FLAG_NONE),
    ("qa_osd_idx",          0x404F4FF4, 0xF81F0FFE, "B",   "s_qa_osd_idx",     FLAG_NONE),
    ("qa_item_0",           0x404E3E1C, 0xF9400514, "B",   "s_qa_item_0",      FLAG_NONE),
    ("qa_item_1",           0x404E6CD4, 0xF9400517, "B",   "s_qa_item_1",      FLAG_NONE),
    ("qa_item_2",           0x404E8DF0, 0xF9400508, "B",   "s_qa_item_2",      FLAG_NONE),
    ("qa_item_3",           0x404EC358, 0xF940051C, "B",   "s_qa_item_3",      FLAG_NONE),
    ("qa_item_4",           0x404ED5CC, 0xF9400513, "B",   "s_qa_item_4",      FLAG_NONE),
    ("qa_item_5",           0x404F1970, 0xF940051A, "B",   "s_qa_item_5",      FLAG_NONE),
    ("qa_item_6",           0x404F1CAC, 0xF940051A, "B",   "s_qa_item_6",      FLAG_NONE),
    ("qa_item_7",           0x404F4D68, 0xF9400516, "B",   "s_qa_item_7",      FLAG_NONE),
    ("qa_item_8",           0x404F5314, 0xF9400508, "B",   "s_qa_item_8",      FLAG_NONE),
    ("qa_item_9_fb",        0x404E5ED0, 0xF9400513, "B",   "s_qa_item_9",      FLAG_NONE),
    # Group C: Live-View i-menu bar (6 hooks) & 12-tile i-menu grid icon override (1 hook)
    ("lv_imenu_build",      0x404534C4, 0xD10203FF, "B",   "t_lv_imenu_build", FLAG_NONE),
    ("lv_imenu_text",       0x4044F4C0, 0xF2E00008, "B",   "s_lv_imenu_text",  FLAG_NONE),
    ("lv_imenu_grey",       0x4044F554, 0x321E03E1, "B",   "s_lv_imenu_grey",  FLAG_NONE),
    ("lv_imenu_grey_chk",   0x4044F5D4, 0x7100229F, "B",   "s_lv_imenu_grey_chk", FLAG_NONE),
    ("lv_imenu_sync_1",     0x404569B8, 0x321E03E1, "B",   "s_lv_imenu_sync_1", FLAG_NONE),
    ("lv_imenu_sync_2",     0x404569D0, 0x321E03E1, "B",   "s_lv_imenu_sync_2", FLAG_NONE),
    ("imenu_tile_icon",     0x404DE214, 0xF9000689, "B",   "s_imenu_tile_icon", FLAG_NONE),
    ("qa_scr_tbl",          0x404F6F00, 0xA9417BF3, "B",   "s_qa_scr_tbl",      FLAG_NONE),
]

CALLEE_PREFLIGHT = [
    (0x403F6118, 0x1432AF0F),  # prop_get
    (0x403F611C, 0x1432AFD0),  # prop_set
    (0x40400BF0, 0x140ACE10),  # lv_imenu_lim_get
    (0x402E6B78, 0xF81E0FF4),  # card remove
    (0x402E6BA0, 0x941799B8),  # card remove inner BL
    (0x40E9F68C, 0x7100211F),  # Rule Engine 0x40E9F4B8 Photo area pass-through cmp w8, #8
    (0x40E9F690, 0x1A8883E0),  # csel w0, wzr, w8, hi
]

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD_DIR = ROOT / "src" / "payload"
OUT_HDR = ROOT / "src" / "zf_crop_payload.h"

LINKER_SCRIPT = f"""
MEMORY {{
    CAVE (rx) : ORIGIN = {CAVE_VA:#x}, LENGTH = {CAVE_CODE_MAX:#x}
}}
SECTIONS {{
    .cave_text {CAVE_VA:#x} : ALIGN(8) {{
        KEEP(*(.text.head))
        entry.o(.text .text.*)
        crop.o(.text .text.*)
        . = ALIGN(8);
    }} > CAVE

    .cave_ro : ALIGN(8) {{
        entry.o(.rodata .rodata.*)
        crop.o(.rodata .rodata.*)
        . = ALIGN(8);
    }} > CAVE

    .bad_rw (NOLOAD) : {{
        *(.data .data.* .bss .bss.* COMMON .got .got.* .plt .plt.* .rela.*)
    }}
    ASSERT(SIZEOF(.bad_rw) == 0, "writable or dynamic sections forbidden in EL1 cave")
}}
"""


def build_cave(gcc: str, prefix: str) -> tuple[bytes, dict[str, int]]:
    cflags = [
        gcc, "-std=c11", "-Os", "-Wall", "-Wextra", "-Werror", "-Wconversion", "-Wshadow",
        "-ffreestanding", "-fno-builtin", "-mgeneral-regs-only", "-ffixed-x18", "-mstrict-align",
        "-mno-outline-atomics", "-fno-stack-protector", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
        "-fno-pic", "-fno-pie", "-ffunction-sections", "-fdata-sections",
        "-I", str(PAYLOAD_DIR),
    ]
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        entry_o, crop_o = t / "entry.o", t / "crop.o"
        ld_path, elf_path, bin_path = t / "cave.ld", t / "cave.elf", t / "cave.bin"

        as_defs = [
            f"--defsym={k}={DEFAULTS[k]:#x}"
            for k in ("ZFCP_PAYLOAD_VERSION", "ZFCP_RO_SHADOW_VA", "ZFCP_RO_BADA_ORIG_OFF")
        ]
        subprocess.run([f"{prefix}as", *as_defs, "-o", str(entry_o), str(PAYLOAD_DIR / "entry.S")], check=True)
        subprocess.run([*cflags, "-c", str(PAYLOAD_DIR / "crop.c"), "-o", str(crop_o)], check=True)

        ld_path.write_text(LINKER_SCRIPT, encoding="utf-8")
        ld_defs = [f"--defsym={k}={v:#x}" for k, v in DEFAULTS.items()]
        roots = sorted(
            {val for _, _, _, kind, val, _ in TEXT_PATCHES if kind in ("B", "BL")}
            | {"zfcp_el1_init", "zfcp_el1_restore", "zfcp_el1_patch_text", "zfcp_el1_unpatch_text"}
        )
        ld_undefs = [f"--undefined={sym}" for sym in roots]
        subprocess.run(
            [f"{prefix}ld", "-m", "aarch64elf", "--gc-sections", "-T", str(ld_path), *ld_defs,
             *ld_undefs, "-e", "zfcp_head", "entry.o", "crop.o", "-o", str(elf_path)],
            cwd=t, check=True,
        )
        subprocess.run([f"{prefix}objcopy", "-O", "binary", "-j", ".cave_text", "-j", ".cave_ro", str(elf_path), str(bin_path)], check=True)

        # Verify zero FP/SIMD instructions in executable .cave_text (skip 32-byte zfcp_head data header)
        dis = subprocess.check_output([f"{prefix}objdump", "-d", "-j", ".cave_text", f"--start-address={CAVE_VA + 32:#x}", str(elf_path)], text=True)
        for line in dis.splitlines():
            parts = line.split("\t")
            if len(parts) >= 3:
                mnem = parts[2].strip().split()[0] if parts[2].strip() else ""
                ops = parts[3] if len(parts) >= 4 else ""
                if mnem.startswith("f") or any(tok.startswith(("v", "q", "d", "s")) and len(tok) >= 2 and tok[1].isdigit() for tok in ops.replace(",", " ").replace("[", " ").replace("]", " ").split()):
                    raise AssertionError(f"forbidden FP/SIMD instruction in cave: {line}")

        nm_out = subprocess.check_output([f"{prefix}nm", "-n", str(elf_path)], text=True)
        syms: dict[str, int] = {}
        for line in nm_out.splitlines():
            parts = line.split()
            if len(parts) == 3:
                syms[parts[2]] = int(parts[0], 16)

        cave = bin_path.read_bytes()
        assert 32 <= len(cave) <= CAVE_CODE_MAX and len(cave) % 8 == 0, f"bad cave size {len(cave)}"
        return cave, syms


def verify_eg(eg_path: Path) -> None:
    eg = eg_path.read_bytes()
    r_text = lambda va: struct.unpack_from("<I", eg, va - TEXT_BASE)[0]
    for name, va, orig, kind, val, flags in TEXT_PATCHES:
        got = r_text(va)
        if flags == FLAG_IDEMPOTENT and kind == "RAW":
            assert got in (orig, val), f"{eg_path.name}: {name} @ {va:#x}: got {got:#010x}, expected {orig:#010x} or {val:#010x}"
        elif flags == FLAG_CHAIN_B:
            assert got == orig or (got & 0xFC000000) == 0x14000000, (
                f"{eg_path.name}: {name} @ {va:#x}: got {got:#010x}, expected {orig:#010x} or B"
            )
        else:
            assert got == orig, f"{eg_path.name}: {name} @ {va:#x}: got {got:#010x}, expected {orig:#010x}"
    for va, orig in CALLEE_PREFLIGHT:
        got = r_text(va)
        assert got == orig, f"{eg_path.name}: callee @ {va:#x}: got {got:#010x}, expected {orig:#010x}"
    assert eg[CAVE_VA - TEXT_BASE : CAVE_VA - TEXT_BASE + CAVE_TOTAL] == bytes(CAVE_TOTAL), (
        f"{eg_path.name}: cave [0x41280000, 0x4128C000) non-zero"
    )
    # Explicit collision guard against zf-topscreen, link81, and zf-burst non-chain hooks
    # (0x40338A1C, 0x40338AEC, and 0x40338EE8 use dynamic FLAG_CHAIN_B B-chaining)
    hook_vas = {va for _, va, _, _, _, _ in TEXT_PATCHES}
    forbidden = {0x40FE1698, 0x408851E8, 0x40338EF8, 0x40338F48, 0x40428C98, 0x41020940, 0x41021730}
    assert hook_vas.isdisjoint(forbidden), f"hook collision: {hook_vas & forbidden}"


def format_bytes(name: str, data: bytes) -> str:
    lines = [f"static const uint8_t {name}[{len(data)}u] __attribute__((aligned(8))) = {{"]
    for off in range(0, len(data), 16):
        chunk = ", ".join(f"0x{b:02x}u" for b in data[off : off + 16])
        lines.append(f"    {chunk},")
    lines.append("};")
    return "\n".join(lines)


def render_header(cave: bytes, syms: dict[str, int]) -> tuple[str, list[dict]]:
    rows = []
    spec = []
    for name, va, orig, kind, val, flags in TEXT_PATCHES:
        if kind in ("B", "BL"):
            assert isinstance(val, str)
            dst = syms[val]
            patched = enc_branch(va, dst, kind == "BL")
            desc = f"{kind.lower()} {val} @ 0x{dst:x}"
        else:
            assert isinstance(val, int)
            patched = val
            desc = f"raw 0x{patched:08x}"
        rows.append((name, va, orig, patched, flags, desc))
        spec.append({"name": name, "va": f"0x{va:08x}", "orig": f"0x{orig:08x}", "new": f"0x{patched:08x}", "flags": flags})

    out = [
        "/* Auto-generated by tools/generate_payload.py -- DO NOT EDIT.",
        " * Clean-room EL1 cave payload and DRAM .text patch table for Nikon Zf C 3.01.",
        " */",
        "#ifndef ZF_CROP_PAYLOAD_H",
        "#define ZF_CROP_PAYLOAD_H",
        "",
        "#include <stdint.h>",
        "",
        f"#define ZFCP_PAYLOAD_VERSION   {PAYLOAD_VERSION}u",
        f"#define ZFCP_CAVE_VA_ADDR      UINT64_C(0x{CAVE_VA:08x})",
        f"#define ZFCP_CAVE_TOTAL_PAGES  {CAVE_TOTAL // 0x1000}u",
        f"#define ZFCP_CAVE_CODE_BYTES   {len(cave)}u",
        f"#define ZFCP_EL1_INIT_VA       UINT64_C(0x{syms['zfcp_el1_init']:08x})",
        f"#define ZFCP_EL1_RESTORE_VA    UINT64_C(0x{syms['zfcp_el1_restore']:08x})",
        f"#define ZFCP_EL1_PATCH_VA      UINT64_C(0x{syms['zfcp_el1_patch_text']:08x})",
        f"#define ZFCP_EL1_UNPATCH_VA    UINT64_C(0x{syms['zfcp_el1_unpatch_text']:08x})",
        f"#define ZFCP_TEXT_PATCH_COUNT  {len(rows)}u",
        "",
        f"#define ZFCP_PF_NONE           {FLAG_NONE}u",
        f"#define ZFCP_PF_CHAIN_B        {FLAG_CHAIN_B}u",
        f"#define ZFCP_PF_IDEMPOTENT     {FLAG_IDEMPOTENT}u",
        "",
        "static const uint64_t zfcp_text_va[ZFCP_TEXT_PATCH_COUNT] = {",
    ]
    for name, va, *_ in rows:
        out.append(f"    UINT64_C(0x{va:08x}), /* {name} */")
    out.append("};")
    out.append("static const uint32_t zfcp_text_orig[ZFCP_TEXT_PATCH_COUNT] = {")
    for name, _, orig, *_ in rows:
        out.append(f"    UINT32_C(0x{orig:08x}), /* {name} */")
    out.append("};")
    out.append("static const uint32_t zfcp_text_new[ZFCP_TEXT_PATCH_COUNT] = {")
    for name, _, _, patched, _, desc in rows:
        out.append(f"    UINT32_C(0x{patched:08x}), /* {name}: {desc} */")
    out.append("};")
    out.append("static const uint8_t zfcp_text_flags[ZFCP_TEXT_PATCH_COUNT] = {")
    out.append("    " + ", ".join(f"{fl}u" for *_, fl, _ in rows))
    out.append("};")
    out.append("")
    out.append(format_bytes("zfcp_cave_code", cave))
    out.append("")
    out.append("#endif /* ZF_CROP_PAYLOAD_H */")
    out.append("")
    return "\n".join(out), spec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--eg", action="append", default=[], type=Path,
                    help="decrypted Zf C 3.01 EG payload to verify against (repeatable)")
    ap.add_argument("--gcc", default="aarch64-linux-gnu-gcc", help="AArch64 GCC compiler")
    ap.add_argument("--binutils-prefix", default="aarch64-linux-gnu-", help="prefix for as/ld/objcopy/nm/objdump")
    ap.add_argument("--check", action="store_true", help="fail if src/zf_crop_payload.h would change")
    ap.add_argument("--dump-spec", type=Path, help="optional JSON path to dump patch table")
    args = ap.parse_args()

    for eg_path in args.eg:
        verify_eg(eg_path)
        print(f"verified EG: {eg_path.name} ({len(TEXT_PATCHES)} .text sites + {len(CALLEE_PREFLIGHT)} callees + 48 KiB zero cave)")

    cave, syms = build_cave(args.gcc, args.binutils_prefix)
    hdr, spec = render_header(cave, syms)

    if args.dump_spec:
        args.dump_spec.parent.mkdir(parents=True, exist_ok=True)
        args.dump_spec.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

    if args.check:
        if not OUT_HDR.exists() or OUT_HDR.read_text(encoding="utf-8") != hdr:
            sys.stderr.write("error: src/zf_crop_payload.h is out of date\n")
            return 1
        print(f"ok: cave {len(cave)} / {CAVE_CODE_MAX} B ({len(TEXT_PATCHES)} .text patches)")
        return 0

    OUT_HDR.write_text(hdr, encoding="utf-8")
    print(f"generated {OUT_HDR.relative_to(ROOT)}: cave {len(cave)} / {CAVE_CODE_MAX} B, "
          f"init=0x{syms['zfcp_el1_init']:08x}, restore=0x{syms['zfcp_el1_restore']:08x}, "
          f"{len(TEXT_PATCHES)} .text patches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
