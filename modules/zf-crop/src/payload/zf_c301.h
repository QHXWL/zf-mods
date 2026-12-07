/* Nikon Zf C 3.01 verified addresses for zf-crop.wlm.
 * Every VA here resides in DRAM-remapped .text [0x40200000, 0x41600000),
 * RW .data [0x0A02808000, 0x0A02BC6000), or .bss (zero NOR-XIP / MMU-RO writes).
 */
#ifndef ZFCP_ZF_C301_H
#define ZFCP_ZF_C301_H

#include <stdint.h>

/* ---- DRAM RX cave (48 KiB: 0x41280000 .. 0x4128BFFF, guard page 0x4127F000) */
#define ZFCP_CAVE_VA            UINT64_C(0x41280000)
#define ZFCP_CAVE_BYTES         0x0000c000u
#define ZFCP_RO_SHADOW_OFF      0x0000b000u
#define ZFCP_RO_SHADOW_VA       (ZFCP_CAVE_VA + ZFCP_RO_SHADOW_OFF)

/* Fixed offsets inside 4 KiB 32-bit-addressable RO shadow page (0x4128B000) */
#define ZFCP_RO_EXIF_OFF        0x0000u   /* 20 x u32 (80 B) */
#define ZFCP_RO_DECODE_OFF      0x0080u   /* 25 x u32 (100 B) */
#define ZFCP_RO_PB_CLS_OFF      0x0100u   /*  9 x u32 (36 B) */
#define ZFCP_RO_PB_JT1_OFF      0x0140u   /*  7 x u64 (56 B) <- 0x43EC48C8 */
#define ZFCP_RO_PB_JT2_OFF      0x0180u   /*  7 x u64 (56 B) <- 0x43EC4890 */
#define ZFCP_RO_PB_JT3_OFF      0x01c0u   /*  9 x u64 (72 B) <- 0x43EC4900 */
#define ZFCP_RO_PB_JT4_OFF      0x0210u   /*  9 x u64 (72 B) <- 0x43EC4A98 */
#define ZFCP_RO_PB_JT5_OFF      0x0260u   /*  9 x u64 (72 B) <- 0x43EC4A50 */
#define ZFCP_RO_PB_JT6_OFF      0x02b0u   /*  9 x u64 (72 B) <- 0x43EC4B48 */
#define ZFCP_RO_PB_JT7_OFF      0x0300u   /* 14 x u64 (112 B) <- 0x43EC4C78 */
#define ZFCP_RO_PB_JT8_OFF      0x0380u   /* 14 x u64 (112 B) <- 0x43EC4C08 */
#define ZFCP_RO_BADA_ORIG_OFF   0x0400u   /*  6 x u64 (48 B) {u16 ox, u16 oy, 0, 0} */
#define ZFCP_RO_AF_GUI_MAP_OFF  0x0440u   /*  9 x u32 (36 B) <- 0x43EC51C0 */
#define ZFCP_RO_PTP_DIMS_OFF    0x0480u   /*  7 x u64 (56 B) <- 0x43EC5160 */
#define ZFCP_RO_SHADOW_USED     0x04c0u

/* ---- Live busy-guard & LV re-plan addresses (verified Zf C 3.01) */
#define ZF_BUSY_SHUTTER_FSM_VA  UINT64_C(0x0a03ccb9f0)  /* u32: 0 = idle */
#define ZF_BUSY_OUTSTANDING_VA  UINT64_C(0x0a03ccba18)  /* u32: 0 = idle */
#define ZF_BUSY_WRITER_JOB_VA   UINT64_C(0x0a03c967f8)  /* u64: 0 = idle */
#define ZF_BUSY_S1_HALF_VA      UINT64_C(0x0a0341c9ef)  /* u8:  0 = idle */
#define ZF_BUSY_MOVIE_WORK_VA   UINT64_C(0x0a03308bf0)  /* u32: 0 = idle */
#define ZF_BUSY_CAPTURE_WK_VA   UINT64_C(0x0a0474d52c)  /* u32: 0 = idle */
#define ZF_LV_APPLIED_CLASS_VA  UINT64_C(0x0a03ccb174)  /* u32: write -1 to force LV re-plan */

/* ---- Data Store property IDs & live RAM slots (verified Zf C 3.01) */
#define ZF_DS_STILL_AREA        UINT32_C(0x07000500)
#define ZF_DS_STILL_AREA_VA     UINT64_C(0x0a03e4af88)
#define ZF_DS_EFF_AREA_ISP      UINT32_C(0x00001f24)
#define ZF_DS_EFF_AREA_ISP_VA   UINT64_C(0x0a03e5c248)
#define ZF_DS_EFF_AREA_GUI      UINT32_C(0x00001f9e)
#define ZF_DS_EFF_AREA_GUI_VA   UINT64_C(0x0a03e5c430)
#define ZF_DS_LV_OSD_AREA       UINT32_C(0x00002307)
#define ZF_DS_LV_OSD_AREA_VA    UINT64_C(0x0a03e5c650)
#define ZF_DS_DX_ALERT_PHOTO    UINT32_C(0x0200049b)
#define ZF_LV_HUD_STATE_VA      UINT64_C(0x0a0341c9b0)

/* Custom still image-area slots (0% conflict with Movie {4, 5, 7} or HSFC) */
#define ZFCP_SLOT_FX            0u
#define ZFCP_SLOT_DX            1u
#define ZFCP_SLOT_MX            2u   /* 2x:    3:2, 3024x2016, LV 0x2307=2, PB=2 */
#define ZFCP_SLOT_HX            3u   /* APS-H: 3:2, 4656x3104, LV 0x2307=5, PB=3 */
#define ZFCP_SLOT_16_9          4u
#define ZFCP_SLOT_1_1           8u

/* Virtual IDs (disjoint from link81 and zf-burst 0x7020..25) */
#define ZFCP_VID_ICON_BASE      0x7110u  /* 0x7110..0x7118 (HX/MX icons) */
#define ZFCP_VID_TEXT_BASE      0x7200u  /* 0x7200..0x720B (strings x 29 langs) */
#define ZFCP_VID_TEXT_COUNT     12u
#define ZFCP_LANG_COUNT         29u

/* Page 43 unused widget item IDs (zero hits across all EGs) */
#define ZFCP_ITEM_FX            0x2acbu
#define ZFCP_ITEM_HX            0x2ac9u  /* reused stock hidden row 2 */
#define ZFCP_ITEM_DX            0x28adu
#define ZFCP_ITEM_MX            0x2b17u
#define ZFCP_ITEM_1_1           0x2acau
#define ZFCP_ITEM_16_9          0x2b3fu

/* ---- Firmware functions called from EL1 cave / EL0 */
#define ZF_FN_PROP_GET          UINT64_C(0x403f6118)
#define ZF_FN_PROP_SET          UINT64_C(0x403f611c)
#define ZF_FN_CARD_REMOVE       UINT64_C(0x402e6b78)
#define ZF_FN_MENU_TOUCH_CHECK  UINT64_C(0x403b6ca4)
#define ZF_FN_MENU_FIND_ROW     UINT64_C(0x403b8358)
#define ZF_FN_MENU_SET_CURSOR   UINT64_C(0x403b8b30)
#define ZF_FN_MENU_SET_RADIO    UINT64_C(0x403b8ba0)
#define ZF_FN_MENU_SET_HIDDEN   UINT64_C(0x403bae00)
#define ZF_FN_MENU_RESTRICT     UINT64_C(0x403a755c)
#define ZF_FN_MENU_SET_GREY     UINT64_C(0x403ba948)
#define ZF_FN_LCD_32            UINT64_C(0x41030768)
#define ZF_FN_P43_STOCK_ENTRY   UINT64_C(0x405e86e4)
#define ZF_FN_FN_LOAD_LIMITS    UINT64_C(0x404f4438)
#define ZF_FN_LV_IMENU_LIM      UINT64_C(0x40400bf0)
#define ZF_FN_AF_DIMS_LMS       UINT64_C(0x40efcca4)
#define ZF_FN_SAPP_MODE_7       UINT64_C(0x4113417c)
#define ZF_FN_AE_SCENE_DX       UINT64_C(0x40d8ce90)

/* ---- Stock .rodata source tables (read-only! cloned at runtime into cave/heap) */
#define ZF_RO_EXIF_CROP         UINT64_C(0x43ea0f14)
#define ZF_RO_DECODE_TAB        UINT64_C(0x43ebf058)
#define ZF_RO_PB_CLS            UINT64_C(0x43ec4e80)
#define ZF_RO_PB_JT1            UINT64_C(0x43ec48c8)
#define ZF_RO_PB_JT2            UINT64_C(0x43ec4890)
#define ZF_RO_PB_JT3            UINT64_C(0x43ec4900)
#define ZF_RO_PB_JT4            UINT64_C(0x43ec4a98)
#define ZF_RO_PB_JT5            UINT64_C(0x43ec4a50)
#define ZF_RO_PB_JT6            UINT64_C(0x43ec4b48)
#define ZF_RO_PB_JT7            UINT64_C(0x43ec4c78)
#define ZF_RO_PB_JT8            UINT64_C(0x43ec4c08)
#define ZF_RO_AF_GUI_MAP        UINT64_C(0x43ec51c0)
#define ZF_RO_PTP_DIMS_JT       UINT64_C(0x43ec5160)
#define ZF_RO_QA_AREA_ITEM      UINT64_C(0x437fe7a0)
#define ZF_RO_QA_AREA_DESC      UINT64_C(0x438013d8)
#define ZF_RO_P43_ROWS          UINT64_C(0x43bb3974)
#define ZF_RO_P43_EVPTR         UINT64_C(0x43bb3a50)
#define ZF_RO_P43_EV_BASE       UINT64_C(0x43c0f878)  /* 1:1 row 18 x 32 B template */

/* Stock Playback JT 4:3 / 3:2 target addresses */
#define ZF_PB_JT1_32            UINT64_C(0x407e3b48)
#define ZF_PB_JT2_43            UINT64_C(0x407e3b38)
#define ZF_PB_JT2_32            UINT64_C(0x407e3b48)
#define ZF_PB_JT3_32            UINT64_C(0x407e3bc8)
#define ZF_PB_JT4_32            UINT64_C(0x407e4004)
#define ZF_PB_JT5_32            UINT64_C(0x407e4010)
#define ZF_PB_JT6_43            UINT64_C(0x407e5a78)
#define ZF_PB_JT6_32            UINT64_C(0x407e5a5c)
#define ZF_PB_JT7_43            UINT64_C(0x407e85d4)
#define ZF_PB_JT7_32            UINT64_C(0x407e85f8)
#define ZF_PB_JT8_43            UINT64_C(0x407e88d0)
#define ZF_PB_JT8_32            UINT64_C(0x407e88f4)

/* ---- RW .data tables (all strictly inside [0x0A02808000, 0x0A02BC6000)) */
#define ZF_DATA_P43_DESC        UINT64_C(0x0a028d0070)
#define ZF_DATA_P43_VT_ENTRY    UINT64_C(0x0a028ea958)

#define ZF_DATA_PTR_RAW         UINT64_C(0x0a02975188)
#define ZF_DATA_PTR_JPEG_LMS    UINT64_C(0x0a029751d0)
#define ZF_DATA_PTR_WINDOW      UINT64_C(0x0a02975218)
#define ZF_DATA_PTR_QRAW        UINT64_C(0x0a02975260)
#define ZF_DATA_PTR_QJPEG       UINT64_C(0x0a029752a8)
#define ZF_DATA_PTR_JPEG_OUT    UINT64_C(0x0a029752f0)
#define ZF_DATA_PTR_CROP0       UINT64_C(0x0a02975338)
#define ZF_DATA_PTR_DISPLAY     UINT64_C(0x0a029753c8)
#define ZF_DATA_ORIGIN          UINT64_C(0x0a02bab318)

#define ZF_DATA_FX_K1_TPL       UINT64_C(0x0a02977c28)
#define ZF_DATA_FX_K1_ALT       UINT64_C(0x0a02977938)
#define ZF_DATA_FX_S1_ALT       UINT64_C(0x0a02978b30)
#define ZF_DATA_DX_K1_ALT       UINT64_C(0x0a02977ab0)
#define ZF_DATA_DX_S1_ALT       UINT64_C(0x0a02978b68)

#define ZF_DATA_AF_GUI_A        UINT64_C(0x0a02ae0cf0)
#define ZF_DATA_AF_GUI_B        UINT64_C(0x0a02ae1290)
#define ZF_DATA_PHOTO_DIS_FLAG  UINT64_C(0x0a02ae69c0)
#define ZF_DATA_BLACKOUT        UINT64_C(0x0a02ae7700)
#define ZF_DATA_LV_MODE_MAP     UINT64_C(0x0a02ae8200)
#define ZF_DATA_ROI_BOUNDS      UINT64_C(0x0a02ae8970)
#define ZF_DATA_DIST_9428       UINT64_C(0x0a02ae9428)
#define ZF_DATA_DIST_F1D0       UINT64_C(0x0a02aef1d0)
#define ZF_DATA_DIST_F1E2       UINT64_C(0x0a02aef1e2)
#define ZF_DATA_DIST_F1F4       UINT64_C(0x0a02aef1f4)
#define ZF_DATA_SENSOR_TIMING   UINT64_C(0x0a02aef250)
#define ZF_DATA_AF_GUI_MAP_RW   UINT64_C(0x0a02af0110)
#define ZF_DATA_AE_SCENE_JT     UINT64_C(0x0a02af4b80)
#define ZF_DATA_AE_AREA_CLS     UINT64_C(0x0a02b04390)

#define ZF_DATA_RAW_ALT         UINT64_C(0x0a02b3be60)
#define ZF_DATA_RAWOUT          UINT64_C(0x0a02b3be84)
#define ZF_DATA_T1              UINT64_C(0x0a02b3bfec)
#define ZF_DATA_MAX_JT          UINT64_C(0x0a02b40608)

#define ZF_DATA_AF_DIMS_JT      UINT64_C(0x0a02b63d58)
#define ZF_DATA_AF_CMP_MAP      UINT64_C(0x0a02b64370)
#define ZF_DATA_AREA_CLASS      UINT64_C(0x0a02b64390)
#define ZF_DATA_LIT_AF_MAP      UINT64_C(0x0a02b675e0)
#define ZF_DATA_AF_MULTI_0      UINT64_C(0x0a02b67680)
#define ZF_DATA_AF_SINGLE_0     UINT64_C(0x0a02b70e18)
#define ZF_DATA_CROP_ORIG_JT    UINT64_C(0x0a02b79640)

#define ZF_DATA_BADA00          UINT64_C(0x0a02bada00)
#define ZF_DATA_BADA48          UINT64_C(0x0a02bada48)
#define ZF_DATA_BADA90          UINT64_C(0x0a02bada90)
#define ZF_DATA_BADCA0          UINT64_C(0x0a02badca0)
#define ZF_DATA_BADCF0          UINT64_C(0x0a02badcf0)
#define ZF_DATA_LCD_LV_JT       UINT64_C(0x0a02baddc0)

#define ZF_DATA_ISP_K0          UINT64_C(0x0a02bae3b0)
#define ZF_DATA_ISP_K1_ALT      UINT64_C(0x0a02bae400)
#define ZF_DATA_ISP_K1          UINT64_C(0x0a02bae450)
#define ZF_DATA_ISP_S0          UINT64_C(0x0a02bae4a0)
#define ZF_DATA_ISP_S1_ALT      UINT64_C(0x0a02bae4f0)
#define ZF_DATA_ISP_S1          UINT64_C(0x0a02bae540)
#define ZF_DATA_SAPP_MODE_JT    UINT64_C(0x0a02bafbb0)

/* ---- 12-tile i-menu grid icon, subtitle-text, & 6-box bar RW .data descriptors */
#define ZF_DATA_QA_TILE_ICON_ARR UINT64_C(0x0a02875ae0)  /* stock 4 x 24 B icon table */
#define ZF_DATA_QA_TILE_ICONS_A  UINT64_C(0x0a0287b220)  /* 4 descriptors, stride 0x38 */
#define ZF_DATA_QA_TILE_ICONS_B  UINT64_C(0x0a0289d0b0)  /* 4 descriptors, stride 0x38 */
#define ZF_DATA_QA_TILE_TEXT_A   UINT64_C(0x0a0287b178)  /* subtitle text descriptor A */
#define ZF_DATA_QA_TILE_TEXT_B   UINT64_C(0x0a0289d068)  /* subtitle text descriptor B */
#define ZF_DATA_QA_BAR_ENT_A1    UINT64_C(0x0a02867468)  /* Table A item_id=1 (24 B) */
#define ZF_DATA_QA_BAR_ENT_A84   UINT64_C(0x0a02867c00)  /* Table A item_id=84 (24 B, LV i-menu) */
#define ZF_DATA_QA_BAR_ENT_B84   UINT64_C(0x0a02874d30)  /* Table B item_id=84 (24 B) */
#define ZF_DATA_QA_BAR_TPL_A     UINT64_C(0x0a02880530)  /* Table A 6-box desc tpl (0x46be..c3) */
#define ZF_DATA_QA_BAR_TPL_B     UINT64_C(0x0a028a0930)  /* Table B 6-box desc tpl (0x47b3..b8) */
#define ZF_DATA_QA_BAR_BTN_A     UINT64_C(0x0a028793e8)  /* Table A 6-box p2[4] button descs (stride 0x30) */
#define ZF_DATA_QA_BAR_BTN_B     UINT64_C(0x0a0289d190)  /* Table B 6-box p2[4] button descs (stride 0x30) */
#define ZF_RO_QA_SCR_A84         UINT64_C(0x42a03658)    /* 118 x 8 B LV Photo A item_id -> screen_id (84->0x622) */
#define ZF_RO_QA_SCR_B84         UINT64_C(0x42a03a08)    /* 118 x 8 B EVF/Info B item_id -> screen_id (84->0x668) */
#define ZF_RO_QA_SCR_A1          UINT64_C(0x42a03db8)    /*  64 x 8 B Photo Info A item_id -> screen_id (1->0x622) */
#define ZF_FN_FN_INFO_BUILD      UINT64_C(0x404f425c)    /* Fn/Info/i-menu area list builder */

/* ---- i-Menu & Fn/Info .bss staging addresses */
#define ZF_BSS_LV_IMENU_CUR_AREA UINT64_C(0x0a0341cac1)  /* 0x0A0341C9B0 + 273 (u8) */
#define ZF_BSS_LV_IMENU_DESC     UINT64_C(0x0a03457018)  /* 40 B Live-View i-menu list desc */
#define ZF_BSS_IMENU_CUR_AREA    UINT64_C(0x0a03463706)  /* 0x0A03463580 + 390 (u8) */
#define ZF_BSS_IMENU_LIST_DESC   UINT64_C(0x0a03465310)  /* 40 B Info i-menu list desc */
#define ZF_BSS_IMENU_GREY_IDX    UINT64_C(0x0a034659d0)  /* u32 */
#define ZF_BSS_FN_COUNT          UINT64_C(0x0a03467a6c)  /* u8 */
#define ZF_BSS_FN_GREY_IDX       UINT64_C(0x0a03467a70)  /* u32 */
#define ZF_BSS_FN_LIM_DX         UINT64_C(0x0a03467aac)  /* u32 */
#define ZF_BSS_FN_LIM_11         UINT64_C(0x0a03467ab0)  /* u32 */
#define ZF_BSS_FN_LIM_169        UINT64_C(0x0a03467ab4)  /* u32 */

#endif /* ZFCP_ZF_C301_H */
