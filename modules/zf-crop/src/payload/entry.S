/* zf-crop.wlm EL1 payload: DRAM cave header (0x41280000), stackless hooks,
 * call thunks, and front-end / Playback / LCD / AF geometry stubs for Nikon Zf C 3.01.
 *
 * All continuation and firmware target VAs are passed via --defsym from tools/generate_payload.py.
 * Mutable state lives in an escaped core.memory block whose VA is stored at zfcp_head+8 before upload.
 */
        .section .text.head, "ax"
        .global zfcp_head
zfcp_head:
        .word   0x5043465A              /* "ZFCP" */
        .word   ZFCP_PAYLOAD_VERSION
        .quad   0                       /* +0x08: struct zfcp_state *state_va (patched before upload) */
        .quad   ZFCP_RO_SHADOW_VA       /* +0x10: 0x4128B000 (32-bit-addressable RO shadow page) */
        .quad   0                       /* +0x18: reserved */

        .text

/* ---- Register-preserving call wrappers (for C callbacks) */
.macro SAVE_ALL
        sub     sp, sp, #0xb0
        stp     x29, x30, [sp, #0x00]
        stp     x0, x1, [sp, #0x10]
        stp     x2, x3, [sp, #0x20]
        stp     x4, x5, [sp, #0x30]
        stp     x6, x7, [sp, #0x40]
        stp     x8, x9, [sp, #0x50]
        stp     x10, x11, [sp, #0x60]
        stp     x12, x13, [sp, #0x70]
        stp     x14, x15, [sp, #0x80]
        mrs     x9, nzcv
        stp     x16, x17, [sp, #0x90]
        str     x9, [sp, #0xa0]
        ldr     x9, [sp, #0x58]
.endm

.macro RESTORE_ALL
        ldr     x9, [sp, #0xa0]
        msr     nzcv, x9
        ldp     x16, x17, [sp, #0x90]
        ldp     x14, x15, [sp, #0x80]
        ldp     x12, x13, [sp, #0x70]
        ldp     x10, x11, [sp, #0x60]
        ldp     x8, x9, [sp, #0x50]
        ldp     x6, x7, [sp, #0x40]
        ldp     x4, x5, [sp, #0x30]
        ldp     x2, x3, [sp, #0x20]
        ldp     x0, x1, [sp, #0x10]
        ldp     x29, x30, [sp, #0x00]
        add     sp, sp, #0xb0
.endm

/* ============================================================================
 * 1. Safety hooks: SYSCTL shutdown FX park (0x40D64E8C) & NCSET clamp (0x4083059C)
 * ============================================================================ */
        .global t_sysctl_rst
        .type t_sysctl_rst, %function
t_sysctl_rst:
        SAVE_ALL
        bl      el1_on_sysctl
        RESTORE_ALL
        mov     x19, x0                 /* displaced 0x40D64E8C */
        b       CONT_SYSCTL
        .size t_sysctl_rst, . - t_sysctl_rst

        .global s_ncset_clamp
        .type s_ncset_clamp, %function
s_ncset_clamp:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lnc_stock
        ldr     w9, [x8, #0x04]         /* state->enabled */
        cbz     w9, .Lnc_stock
        cmp     w0, #2
        b.eq    .Lnc_zero
        cmp     w0, #3
        b.ne    .Lnc_stock
.Lnc_zero:
        mov     w2, wzr
        b       CONT_NCSET
.Lnc_stock:
        mov     w2, w0                  /* displaced 0x4083059C */
        b       CONT_NCSET
        .size s_ncset_clamp, . - s_ncset_clamp

/* ============================================================================
 * 2. RAW / Bayer 1/4 & 1/8 stats hooks (0x41027DB4, 0x41027F70)
 * ============================================================================ */
        .global s_bayer_q4
        .type s_bayer_q4, %function
s_bayer_q4:
        b.eq    .Lq4_dx                 /* w9 == 1 -> stock DX */
        cmp     w9, #3
        b.eq    .Lq4_chk
        cmp     w9, #2
        b.ne    .Lq4_miss
.Lq4_chk:
        ldr     x11, zfcp_head + 8
        cbz     x11, .Lq4_miss
        ldr     w11, [x11, #0x04]
        cbz     w11, .Lq4_miss
        cmp     w9, #3
        b.eq    .Lq4_hx
        /* MX 2x: 3040/4 = 760 (0x2F8), 2032/4 = 508 (0x1FC) */
        mov     w8, #0x2f8
        mov     w9, #0x1fc
        mov     w11, #0x2f8
        movk    w11, #0x1fc, lsl #16
        b       BAYER_Q4_JOIN
.Lq4_hx:
        /* HX: 4672/4 = 1168 (0x490), 3120/4 = 780 (0x30C) */
        mov     w8, #0x490
        mov     w9, #0x30c
        mov     w11, #0x490
        movk    w11, #0x30c, lsl #16
        b       BAYER_Q4_JOIN
.Lq4_dx:
        b       BAYER_Q4_DX
.Lq4_miss:
        b       BAYER_Q4_MISS
        .size s_bayer_q4, . - s_bayer_q4

        .global s_bayer_q8
        .type s_bayer_q8, %function
s_bayer_q8:
        b.eq    .Lq8_dx                 /* w8 == 1 -> stock DX */
        cmp     w8, #3
        b.eq    .Lq8_chk
        cmp     w8, #2
        b.ne    .Lq8_miss
.Lq8_chk:
        ldr     x10, zfcp_head + 8
        cbz     x10, .Lq8_miss
        ldr     w10, [x10, #0x04]
        cbz     w10, .Lq8_miss
        cmp     w8, #3
        b.eq    .Lq8_hx
        /* MX 2x: 3040/8 = 380 (0x17C), 2032/8 = 254 (0xFE) */
        mov     w8, #0x17c
        mov     w9, #0xfe
        mov     w10, #0x17c
        movk    w10, #0xfe, lsl #16
        b       BAYER_Q8_JOIN
.Lq8_hx:
        /* HX: 4672/8 = 584 (0x248), 3120/8 = 390 (0x186) */
        mov     w8, #0x248
        mov     w9, #0x186
        mov     w10, #0x248
        movk    w10, #0x186, lsl #16
        b       BAYER_Q8_JOIN
.Lq8_dx:
        b       BAYER_Q8_DX
.Lq8_miss:
        b       BAYER_Q8_MISS
        .size s_bayer_q8, . - s_bayer_q8

/* Bayer 1/16 & 1/32 stats hooks ([x20+0x2828] != 0: 0x41027D84 & 0x41027EE0) */
        .global s_bayer_q16
        .type s_bayer_q16, %function
s_bayer_q16:
        b.eq    .Lq16_dx                /* w9 == 1 -> stock DX */
        cmp     w9, #3
        b.eq    .Lq16_chk
        cmp     w9, #2
        b.ne    .Lq16_miss
.Lq16_chk:
        ldr     x11, zfcp_head + 8
        cbz     x11, .Lq16_miss
        ldr     w11, [x11, #0x04]
        cbz     w11, .Lq16_miss
        cmp     w9, #3
        b.eq    .Lq16_hx
        /* MX 2x: (3040+15)>>4 = 190 (0xBE), (2032+15)>>4 = 127 (0x7F) */
        mov     w8, #0xbe
        mov     w9, #0x7f
        mov     w11, #0xbe
        movk    w11, #0x7f, lsl #16
        b       BAYER_Q4_JOIN
.Lq16_hx:
        /* HX: (4672+15)>>4 = 292 (0x124), (3120+15)>>4 = 195 (0xC3) */
        mov     w8, #0x124
        mov     w9, #0xc3
        mov     w11, #0x124
        movk    w11, #0xc3, lsl #16
        b       BAYER_Q4_JOIN
.Lq16_dx:
        b       BAYER_Q16_DX
.Lq16_miss:
        b       BAYER_Q4_MISS
        .size s_bayer_q16, . - s_bayer_q16

        .global s_bayer_q32
        .type s_bayer_q32, %function
s_bayer_q32:
        b.eq    .Lq32_dx                /* w8 == 1 -> stock DX */
        cmp     w8, #3
        b.eq    .Lq32_chk
        cmp     w8, #2
        b.ne    .Lq32_miss
.Lq32_chk:
        ldr     x10, zfcp_head + 8
        cbz     x10, .Lq32_miss
        ldr     w10, [x10, #0x04]
        cbz     w10, .Lq32_miss
        cmp     w8, #3
        b.eq    .Lq32_hx
        /* MX 2x: (3040+31)>>5 = 95 (0x5F), (2032+31)>>5 = 64 (0x40) */
        mov     w8, #0x5f
        mov     w9, #0x40
        mov     w10, #0x5f
        movk    w10, #0x40, lsl #16
        b       BAYER_Q8_JOIN
.Lq32_hx:
        /* HX: (4672+31)>>5 = 146 (0x92), (3120+31)>>5 = 98 (0x62) */
        mov     w8, #0x92
        mov     w9, #0x62
        mov     w10, #0x92
        movk    w10, #0x62, lsl #16
        b       BAYER_Q8_JOIN
.Lq32_dx:
        b       BAYER_Q32_DX
.Lq32_miss:
        b       BAYER_Q8_MISS
        .size s_bayer_q32, . - s_bayer_q32

/* Crop-origin JT stubs for 0x0A02B79640[3,2] (0x41028C30 -> 0x41028A20) */
.macro CROP_ORIG_STUB name, ox, oy
        .global \name
        .type \name, %function
\name:
        mov     w8, #\ox
        mov     w9, #\oy
        b       CONT_CROP_ORIG
        .size \name, . - \name
.endm
        CROP_ORIG_STUB s_crop_orig_hx, 696, 464
        CROP_ORIG_STUB s_crop_orig_mx, 1512, 1008

/* AF/PTP active-dimension JT stubs for shadowed 0x43EC5160[1,2] (0x407F6D74 -> 0x407F6DE0) */
.macro PTP_DIMS_STUB name, w, h
        .global \name
        .type \name, %function
\name:
        mov     w1, #\w
        mov     w2, #\h
        add     x0, sp, #0xc
        b       CONT_PTP_DIMS
        .size \name, . - \name
.endm
        PTP_DIMS_STUB s_ptp_dims_hx, 4656, 3104
        PTP_DIMS_STUB s_ptp_dims_mx, 3024, 2016

/* AE/AWB twin inline switches (0x40DFCF54 & 0x40DFDD04): map HX(3) -> 4 (FX), MX(2) -> 5 (DX) */
        .global s_ae_sw1
        .type s_ae_sw1, %function
s_ae_sw1:
        cbz     w1, .Lae1_fx
        cmp     w1, #3
        b.ne    .Lae1_stock
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lae1_stock
        ldr     w8, [x8, #0x04]
        cbz     w8, .Lae1_stock
.Lae1_fx:
        mov     w0, #4
        ret
.Lae1_stock:
        b       CONT_AE_SW1
        .size s_ae_sw1, . - s_ae_sw1

        .global s_ae_sw2
        .type s_ae_sw2, %function
s_ae_sw2:
        cmp     w1, #3
        b.ne    .Lae2_stock
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lae2_stock
        ldr     w8, [x8, #0x04]
        cbz     w8, .Lae2_stock
        mov     w20, #4
        b       AE_SW2_JOIN
.Lae2_stock:
        mov     w20, #5                 /* displaced 0x40DFDD04 */
        b       CONT_AE_SW2
        .size s_ae_sw2, . - s_ae_sw2

/* ============================================================================
 * 4. Live View source size, LCD/EVF sizes, BADA00/48/90, & AF
 * ============================================================================ */
        .global s_lv_src_size
        .type s_lv_src_size, %function
s_lv_src_size:
        b.ne    .Llvs_dx                /* stock DX {1, 5} */
.Llvs_custom:
        ldr     x9, zfcp_head + 8
        cbz     x9, .Llvs_ret
        ldr     w9, [x9, #0x04]
        cbz     w9, .Llvs_ret
        ldr     w9, [x0, #0x0c]         /* area */
        ldr     w10, [x0, #0x04]        /* readout_idx */
        cmp     w10, #2
        b.lo    .Llvs_still
        cmp     w10, #7
        b.ne    .Llvs_ret
        cmp     w9, #3
        b.eq    .Llvs_lv_hx
        cmp     w9, #2
        b.ne    .Llvs_ret
        mov     w8, #1008               /* MX 2x unified LV 1008x674 @ (506,334) */
        mov     w9, #674
        b       .Llvs_store
.Llvs_lv_hx:
        mov     w8, #1552               /* HX unified LV 1552x1034 @ (234,154) */
        mov     w9, #1034
        b       .Llvs_store
.Llvs_still:
        cmp     w9, #3
        b.eq    .Llvs_st_hx
        cmp     w9, #2
        b.ne    .Llvs_ret
        mov     w8, #3024
        mov     w9, #2016
        b       .Llvs_store
.Llvs_st_hx:
        mov     w8, #4656
        mov     w9, #3104
.Llvs_store:
        strh    w8, [x1]
        strh    w9, [x1, #2]
        ret
.Llvs_dx:
        b       CONT_LV_SRC_DX
.Llvs_ret:
        b       LV_SRC_RET
        .size s_lv_src_size, . - s_lv_src_size

/* HSFC ([x0,#20]==3) readout_idx==7 (0x410302CC) & readout_idx==1 (0x41030238) gates:
 * FX (w8==0) falls through to stock; custom areas {2,3} route to .Llvs_custom.
 */
        .global s_lv_src_hsfc_r7
        .type s_lv_src_hsfc_r7, %function
s_lv_src_hsfc_r7:
        cbnz    w8, .Llvs_custom
        b       CONT_LV_HSFC_R7
        .size s_lv_src_hsfc_r7, . - s_lv_src_hsfc_r7

        .global s_lv_src_hsfc_r1
        .type s_lv_src_hsfc_r1, %function
s_lv_src_hsfc_r1:
        cbnz    w8, .Llvs_custom
        b       CONT_LV_HSFC_R1
        .size s_lv_src_hsfc_r1, . - s_lv_src_hsfc_r1

/* LCD LV output for MX 2x (slot 2): 936x624 (exact stock hi-fps 3:2, <= 1008x672 -> zero ISP upscale) */
        .global s_lcd_2x
        .type s_lcd_2x, %function
s_lcd_2x:
        ldr     w8, [x0, #4]
        cmp     w8, #2
        b.lo    .Llcd2x_out
        cmp     w8, #8
        b.eq    .Llcd2x_out
        cmp     w8, #7
        b.ne    .Llcd2x_ret
.Llcd2x_out:
        mov     w8, #936
        mov     w9, #624
        strh    w8, [x1]
        strh    w9, [x1, #2]
.Llcd2x_ret:
        ret
        .size s_lcd_2x, . - s_lcd_2x

        .global s_evf_lv_size
        .type s_evf_lv_size, %function
s_evf_lv_size:
        b.eq    .Levf_11                /* w8 == 8 -> 852x852 */
        ldr     x9, zfcp_head + 8
        cbz     x9, .Levf_ret
        ldr     w9, [x9, #0x04]
        cbz     w9, .Levf_ret
        cmp     w8, #3
        b.eq    .Levf_32
        cmp     w8, #2
        b.ne    .Levf_ret
        mov     w8, #936                /* MX 2x EVF 936x624 (<= 1008x672 -> zero ISP upscale) */
        mov     w9, #624
        strh    w8, [x19]
        strh    w9, [x19, #2]
.Levf_ret:
        b       EVF_LV_RET
.Levf_11:
        b       CONT_EVF_11
.Levf_32:
        b       EVF_LV_32
        .size s_evf_lv_size, . - s_evf_lv_size

/* BADA00/BADA90 Photo LV (2020x1342) stubs for HX (3) and MX 2x (2) */
.macro BADA_LV_32 name, orig_off, w_src, h_src, lcd_w, lcd_h, evf_w, evf_h
        .global \name
        .type \name, %function
\name:
        movz    x0, #(ZFCP_RO_SHADOW_VA + ZFCP_RO_BADA_ORIG_OFF + \orig_off) & 0xffff
        movk    x0, #((ZFCP_RO_SHADOW_VA + ZFCP_RO_BADA_ORIG_OFF + \orig_off) >> 16) & 0xffff, lsl #16
        mov     w8, wzr
        mov     w9, wzr
        mov     w10, wzr
        mov     w12, wzr
        mov     w14, wzr
        mov     w11, wzr
        mov     w13, wzr
        mov     w20, wzr
        mov     w21, wzr
        mov     w22, #0x53e             /* 1342 */
        mov     w23, #0x7e4             /* 2020 */
        mov     w1, #\lcd_h
        mov     w17, #\lcd_w
        mov     w16, #\h_src
        mov     w15, #\w_src
        mov     w2, #\evf_h
        mov     w18, #\evf_w
        mov     w4, w17
        b       BADA_LV_TAIL_32
        .size \name, . - \name
.endm

        BADA_LV_32 s_bada_lv_hx, 0, 1552, 1034, 1296, 864, 1280, 852
        BADA_LV_32 s_bada_lv_mx, 8, 1008,  674,  936, 624,  936, 624

/* BADA48 Still (6064x4040) stubs for HX (3) and MX 2x (2) */
.macro BADA_STILL name, act_w, act_h, act_x0, act_y0
        .global \name
        .type \name, %function
\name:
        mov     w16, #4040
        mov     w15, #6064
        mov     w2, #\act_h
        mov     w8, wzr
        mov     w9, wzr
        mov     w10, wzr
        mov     w12, wzr
        mov     w14, wzr
        mov     w11, wzr
        mov     w13, wzr
        mov     w23, wzr
        mov     w22, wzr
        mov     w21, #\act_y0
        mov     w20, #\act_x0
        mov     w18, #\act_w
        mov     w4, #\act_w
        mov     w5, #\act_w
        mov     w17, w15
        mov     w1, w16
        mov     w3, w2
        b       BADA_STILL_TAIL
        .size \name, . - \name
.endm

        BADA_STILL s_bada_st_hx, 4656, 3104,  704,  468
        BADA_STILL s_bada_st_mx, 3024, 2016, 1520, 1012

/* MAX_JT stubs for C1/C2 wide-area max bounds (0x0A02B40608[3,2]) */
.macro MAX_JT_STUB name, nx, ny
        .global \name
        .type \name, %function
\name:
        mov     w8, #\nx
        mov     w9, #\ny
        strh    w8, [x1]
        strh    w9, [x1, #2]
        ret
        .size \name, . - \name
.endm

        MAX_JT_STUB s_max_hx, 17, 11
        MAX_JT_STUB s_max_mx, 11, 7

/* GUI AF mapper (0x40480180), IDX_FN (0x411478C0), POINTS_FN (0x411472F4), CORNER_FN (0x4114780C) */
        .global s_gui_af_lit
        .type s_gui_af_lit, %function
s_gui_af_lit:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lgl_stock
        ldr     w9, [x8, #0x04]
        cbz     w9, .Lgl_stock
        movz    x8, #0xc9b0
        movk    x8, #0x0341, lsl #16
        movk    x8, #0x000a, lsl #32
        ldrb    w9, [x8, #0x20]         /* 0 = Photo, non-zero = Movie */
        cbnz    w9, .Lgl_stock
        cmp     w0, #3
        b.eq    .Lgl_hx
        cmp     w0, #2
        b.ne    .Lgl_stock
        mov     w0, #9
        ldp     x19, x30, [sp], #0x10
        ret
.Lgl_hx:
        mov     w0, #8
        ldp     x19, x30, [sp], #0x10
        ret
.Lgl_stock:
        movz    x19, #0x13d0            /* displaced 0x40480180 */
        b       CONT_GUI_AF_LIT
        .size s_gui_af_lit, . - s_gui_af_lit

        .global s_af_gui_idx
        .type s_af_gui_idx, %function
s_af_gui_idx:
        ldrb    w9, [x0, #8]            /* displaced 0x411478C0 */
        cbnz    w9, .Lagi_stock
        ldr     w8, [x0, #4]
        sub     w10, w8, #8
        cmp     w10, #3
        b.hs    .Lagi_stock
        ldr     x10, zfcp_head + 8
        cbz     x10, .Lagi_stock
        ldr     w10, [x10, #0x04]
        cbz     w10, .Lagi_stock
        mov     w0, w8
        ret
.Lagi_stock:
        b       CONT_AF_GUI_IDX
        .size s_af_gui_idx, . - s_af_gui_idx

        .global s_points_cells
        .type s_points_cells, %function
s_points_cells:
        csel    x11, x9, x10, eq        /* stock cell pointer */
        sub     w12, w0, #8
        cmp     w12, #3
        b.hs    .Lpc_stock
        ldr     x9, zfcp_head + 8
        cbz     x9, .Lpc_stock
        ldr     w10, [x9, #0x04]
        cbz     w10, .Lpc_stock
        ldr     w10, [x21]              /* layout 0..8 */
        cmp     w10, #9
        b.hs    .Lpc_stock
        add     x9, x9, #0xc0           /* state->af_gui_cells */
        cbz     w8, .Lpc_tbl0
        add     x9, x9, #540            /* table 1 (A: [x21,#9] != 0) */
.Lpc_tbl0:
        mov     w11, #60
        umaddl  x9, w10, w11, x9        /* + layout * 60 */
        mov     w11, #20
        umaddl  x21, w12, w11, x9       /* + (w0 - 8) * 20 */
        b       CONT_POINTS_CELLS
.Lpc_stock:
        mov     x21, x11
        b       CONT_POINTS_CELLS
        .size s_points_cells, . - s_points_cells

        .global s_corner_cells
        .type s_corner_cells, %function
s_corner_cells:
        csel    x9, x10, x9, eq         /* displaced 0x4114780C */
        sub     w10, w0, #8
        cmp     w10, #3
        b.hs    .Lcc_stock
        cmp     w8, #9
        b.hs    .Lcc_stock
        ldr     x11, zfcp_head + 8
        cbz     x11, .Lcc_stock
        ldr     w14, [x11, #0x04]
        cbz     w14, .Lcc_stock
        add     x11, x11, #0xc0         /* state->af_gui_cells */
        cbz     w13, .Lcc_tbl0
        add     x11, x11, #540          /* table 1 (A: [x20,#9] != 0) */
.Lcc_tbl0:
        mov     w14, #60
        umaddl  x11, w8, w14, x11
        mov     w14, #20
        umaddl  x9, w10, w14, x11
.Lcc_stock:
        b       CONT_CORNER_CELLS
        .size s_corner_cells, . - s_corner_cells

/* Remaining 4 callers of 0x411478C0 (prevent OOB reads for custom indices 8/9/10) */
        .global s_af_cells_fn2
        .type s_af_cells_fn2, %function
s_af_cells_fn2:
        csel    x11, x8, x9, eq         /* stock cell pointer (displaced 0x41147548) */
        sub     w10, w0, #8
        cmp     w10, #3
        b.hs    .Laf2_stock
        ldr     x9, zfcp_head + 8
        cbz     x9, .Laf2_stock
        ldr     w8, [x9, #0x04]
        cbz     w8, .Laf2_stock
        ldr     w8, [x22]               /* layout 0..8 */
        cmp     w8, #9
        b.hs    .Laf2_stock
        add     x9, x9, #0xc0           /* state->af_gui_cells */
        cbz     w12, .Laf2_tbl0
        add     x9, x9, #540            /* table 1 (A: [x22,#9] != 0) */
.Laf2_tbl0:
        mov     w11, #60
        umaddl  x9, w8, w11, x9
        mov     w11, #20
        umaddl  x22, w10, w11, x9
        b       CONT_AF_CELLS_FN2
.Laf2_stock:
        mov     x22, x11
        b       CONT_AF_CELLS_FN2
        .size s_af_cells_fn2, . - s_af_cells_fn2

        .global s_af_cells_fn3
        .type s_af_cells_fn3, %function
s_af_cells_fn3:
        csel    x11, x10, x9, eq        /* stock cell pointer (displaced 0x41147614; preserves x8!) */
        sub     w10, w0, #8
        cmp     w10, #3
        b.hs    .Laf3_stock
        cmp     w8, #9
        b.hs    .Laf3_stock
        ldr     x9, zfcp_head + 8
        cbz     x9, .Laf3_stock
        ldr     w12, [x9, #0x04]
        cbz     w12, .Laf3_stock
        add     x9, x9, #0xc0
        cbz     w13, .Laf3_tbl0
        add     x9, x9, #540
.Laf3_tbl0:
        mov     w12, #60
        umaddl  x9, w8, w12, x9
        mov     w12, #20
        umaddl  x21, w10, w12, x9
        b       CONT_AF_CELLS_FN3
.Laf3_stock:
        mov     x21, x11
        b       CONT_AF_CELLS_FN3
        .size s_af_cells_fn3, . - s_af_cells_fn3

        .global s_af_cells_fn4
        .type s_af_cells_fn4, %function
s_af_cells_fn4:
        csel    x9, x10, x9, eq         /* displaced 0x41147728 (preserves x8, x12!) */
        sub     w10, w0, #8
        cmp     w10, #3
        b.hs    .Laf4_stock
        cmp     w8, #9
        b.hs    .Laf4_stock
        ldr     x11, zfcp_head + 8
        cbz     x11, .Laf4_stock
        ldr     w14, [x11, #0x04]
        cbz     w14, .Laf4_stock
        add     x11, x11, #0xc0
        cbz     w13, .Laf4_tbl0
        add     x11, x11, #540
.Laf4_tbl0:
        mov     w14, #60
        umaddl  x11, w8, w14, x11
        mov     w14, #20
        umaddl  x9, w10, w14, x11
.Laf4_stock:
        b       CONT_AF_CELLS_FN4
        .size s_af_cells_fn4, . - s_af_cells_fn4

        .global s_af_bitmask
        .type s_af_bitmask, %function
s_af_bitmask:
        sub     w9, w0, #8
        cmp     w9, #3
        b.hs    .Lafm_stock
        ldr     x10, zfcp_head + 8
        cbz     x10, .Lafm_stock
        ldr     w11, [x10, #0x04]
        cbz     w11, .Lafm_stock
        add     x10, x10, #0x4, lsl #12
        add     x10, x10, #0xfe0        /* &state->af_gui_masks[0][0] (+0x4FE0) */
        umaddl  x1, w9, w2, x10         /* w2 == 0x2c (44 B) */
        b       CONT_AF_BITMASK
.Lafm_stock:
        umaddl  x1, w0, w2, x8          /* displaced 0x411478A8 */
        b       CONT_AF_BITMASK
        .size s_af_bitmask, . - s_af_bitmask

/* ============================================================================
 * 5. Native Menus, 29-Language Virtual Strings, Clean-Room Icons, & DX Alert Blink
 * ============================================================================ */
        .global t_p43_entry
        .type t_p43_entry, %function
t_p43_entry:
        b       el1_p43_entry
        .size t_p43_entry, . - t_p43_entry

        .global t_p43_grey
        .type t_p43_grey, %function
t_p43_grey:
        stp     x19, x30, [sp, #-0x10]!
        mov     x19, x0                 /* menu_ctx */
        bl      FN_MENU_SET_GREY        /* displaced 0x405E85FC */
        mov     x0, x19
        bl      el1_p43_grey
        ldp     x19, x30, [sp], #0x10
        ret
        .size t_p43_grey, . - t_p43_grey

.macro P43_OK_STUB name, slot
        .global \name
        .type \name, %function
\name:
        mov     w1, #\slot
        b       el1_p43_commit
        .size \name, . - \name
.endm

        P43_OK_STUB t_p43_ok_fx,  0
        P43_OK_STUB t_p43_ok_hx,  3
        P43_OK_STUB t_p43_ok_dx,  1
        P43_OK_STUB t_p43_ok_mx,  2
        P43_OK_STUB t_p43_ok_11,  8
        P43_OK_STUB t_p43_ok_169, 4

        .global s_p26_icon
        .type s_p26_icon, %function
s_p26_icon:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lp26_stock
        ldr     w8, [x8, #0x04]
        cbz     w8, .Lp26_stock
        cmp     w0, #3
        b.eq    .Lp26_hx
        cmp     w0, #2
        b.ne    .Lp26_stock
        mov     w1, #0x7111
        b       P26_ICON_JOIN
.Lp26_hx:
        mov     w1, #0x7110
        b       P26_ICON_JOIN
.Lp26_stock:
        cmp     w0, #1                  /* displaced 0x405E6760 */
        b       CONT_P26_ICON
        .size s_p26_icon, . - s_p26_icon

        .global s_p42_icon
        .type s_p42_icon, %function
s_p42_icon:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lp42_stock
        ldr     w8, [x8, #0x04]
        cbz     w8, .Lp42_stock
        cmp     w0, #3
        b.eq    .Lp42_hx
        cmp     w0, #2
        b.ne    .Lp42_stock
        mov     w21, #0x7111
        b       P42_ICON_JOIN
.Lp42_hx:
        mov     w21, #0x7110
        b       P42_ICON_JOIN
.Lp42_stock:
        cmp     w0, #1                  /* displaced 0x405E8660 */
        b       CONT_P42_ICON
        .size s_p42_icon, . - s_p42_icon

        .global s_lms_menu
        .type s_lms_menu, %function
s_lms_menu:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Llms_stock
        ldr     w8, [x8, #0x04]
        cbz     w8, .Llms_stock
        cmp     w0, #3
        b.eq    .Llms_hx
        cmp     w0, #2
        b.ne    .Llms_stock
        mov     w23, #0x7206
        mov     w22, #0x7207
        mov     w20, #0x7208
        b       LMS_MENU_JOIN
.Llms_hx:
        mov     w23, #0x7203
        mov     w22, #0x7204
        mov     w20, #0x7205
        b       LMS_MENU_JOIN
.Llms_stock:
        cmp     w0, #8                  /* displaced 0x405E7D94 */
        b       CONT_LMS_MENU
        .size s_lms_menu, . - s_lms_menu

.macro LMS_ALT_STUB name, hx_tid, mx_tid, join_lbl, cont_lbl
        .global \name
        .type \name, %function
\name:
        ldr     x8, zfcp_head + 8
        cbz     x8, 1f
        ldr     w8, [x8, #0x04]
        cbz     w8, 1f
        cmp     w0, #3
        b.eq    2f
        cmp     w0, #2
        b.ne    1f
        mov     w21, #\mx_tid
        b       \join_lbl
2:      mov     w21, #\hx_tid
        b       \join_lbl
1:      cmp     w0, #8
        b       \cont_lbl
        .size \name, . - \name
.endm

        LMS_ALT_STUB s_lms_alt_l, 0x7203, 0x7206, LMS_ALT_L_JOIN, CONT_LMS_ALT_L
        LMS_ALT_STUB s_lms_alt_m, 0x7204, 0x7207, LMS_ALT_M_JOIN, CONT_LMS_ALT_M
        LMS_ALT_STUB s_lms_alt_s, 0x7205, 0x7208, LMS_ALT_S_JOIN, CONT_LMS_ALT_S

/* 29-language virtual string hook (0x40338EE8: movz x9, #0xf6a8; chains to link81/proresM B when present).
 * Strictly preserves all registers outside stock's {x8, x9, x10, NZCV} clobber set (miss touches only x8, x9, NZCV).
 */
        .global s_menu_text
        .type s_menu_text, %function
s_menu_text:
        movz    w8, #0x7200
        sub     w8, w1, w8
        cmp     w8, #12
        b.hs    .Lmt_miss
        ldr     x9, zfcp_head + 8
        cbz     x9, .Lmt_miss
        ldr     w10, [x9, #0x04]
        cbz     w10, .Lmt_miss
        cmp     w0, #28
        mov     w10, #1
        csel    w10, w0, w10, ls        /* lang = (w0 <= 28) ? w0 : 1 (EN) */
        stp     x11, x12, [sp, #-0x10]!
        mov     w11, #12
        umaddl  x10, w10, w11, x8       /* idx = lang * 12 + (tid - 0x7200) */
        add     x11, x9, #0x500         /* &state->str_idx[0][0] */
        add     x11, x11, x10, lsl #3   /* &str_idx[lang][tid] */
        ldp     w10, w12, [x11]         /* w10 = off, w12 = bytes */
        add     x9, x9, #0xfe0          /* &state->str_pool[0] (0x500 + 29*12*8) */
        add     x9, x9, w10, uxtw
        cbz     x2, 1f
        str     x9, [x2]
1:      cbz     x3, 2f
        str     w12, [x3]
2:      ldp     x11, x12, [sp], #0x10
        ret
.Lmt_miss:
        ldr     x9, zfcp_head + 8
        cbz     x9, .Lmt_stock
        ldr     x9, [x9, #0x20]         /* state->chain_menu_text */
        cbz     x9, .Lmt_stock
        br      x9
.Lmt_stock:
        movz    x9, #0xf6a8             /* displaced 0x40338EE8 */
        b       CONT_MENU_TEXT
        .size s_menu_text, . - s_menu_text

/* Clean-room virtual icon resolvers (0x40338A1C & 0x40338AEC) with dynamic B-chaining for zf-burst.
 * Strictly preserves all registers outside stock's {x8..x11, NZCV} clobber set (miss touches only x8, x9, NZCV)
 * and writes only the exact stock output fields ([x1+0], [x1+4], [x1+0x10]).
 */
        .global s_icon_idx
        .type s_icon_idx, %function
s_icon_idx:
        cbz     x0, .Lii_miss
        ldr     w8, [x0]                /* icon_id = *p_id */
        movz    w9, #0x7110
        sub     w8, w8, w9
        cmp     w8, #9
        b.hs    .Lii_miss
        ldr     x9, zfcp_head + 8
        cbz     x9, .Lii_miss
        ldr     w10, [x9, #0x04]
        cbz     w10, .Lii_miss
        cbz     x1, .Lii_ret
        add     x9, x9, #0x30           /* &state->icons[0] */
        add     x9, x9, w8, uxtw #4     /* 16-byte stride */
        ldrh    w10, [x9, #0]           /* 0x0100 */
        ldr     w11, [x9, #4]           /* png_bytes */
        ldr     x9, [x9, #8]            /* png_va */
        strh    w10, [x1, #0]
        str     w11, [x1, #4]
        str     x9, [x1, #0x10]
.Lii_ret:
        ret
.Lii_miss:
        ldr     x9, zfcp_head + 8
        cbz     x9, .Lii_stock
        ldr     x9, [x9, #0x10]         /* state->chain_icon_idx (e.g. zf-burst) */
        cbz     x9, .Lii_stock
        br      x9
.Lii_stock:
        movz    x9, #0x2678             /* displaced 0x40338A1C */
        b       CONT_ICON_IDX
        .size s_icon_idx, . - s_icon_idx

        .global s_icon_val
        .type s_icon_val, %function
s_icon_val:
        movz    w8, #0x7110
        sub     w8, w0, w8
        cmp     w8, #9
        b.hs    .Liv_miss
        ldr     x9, zfcp_head + 8
        cbz     x9, .Liv_miss
        ldr     w10, [x9, #0x04]
        cbz     w10, .Liv_miss
        add     x9, x9, #0x30           /* &state->icons[0] */
        add     x9, x9, w8, uxtw #4
        ldr     w10, [x9, #4]           /* png_bytes */
        ldr     x9, [x9, #8]            /* png_va */
        cbz     x1, 1f
        str     w10, [x1]
1:      cbz     x2, 2f
        str     x9, [x2]
2:      ret
.Liv_miss:
        ldr     x9, zfcp_head + 8
        cbz     x9, .Liv_stock
        ldr     x9, [x9, #0x18]         /* state->chain_icon_val (e.g. zf-burst) */
        cbz     x9, .Liv_stock
        br      x9
.Liv_stock:
        movz    x8, #0x2678             /* displaced 0x40338AEC */
        b       CONT_ICON_VAL
        .size s_icon_val, . - s_icon_val

/* Live View / EVF / LCD / DISP HUD badge (0x40426608: cmp x8, #6) */
        .global s_lv_osd_icon
        .type s_lv_osd_icon, %function
s_lv_osd_icon:
        ldr     x9, zfcp_head + 8
        cbz     x9, .Llvo_stock
        ldr     w9, [x9, #0x04]
        cbz     w9, .Llvo_stock
        movz    x9, #0xc9b0
        movk    x9, #0x0341, lsl #16
        movk    x9, #0x000a, lsl #32
        ldrb    w10, [x9, #0x20]        /* 0 = Photo LV, non-zero = Movie LV */
        cbnz    w10, .Llvo_stock
        cmp     x8, #5                  /* slot 3 (HX) -> 0x2307 == 5 */
        b.eq    .Llvo_hx
        cmp     x8, #2                  /* slot 2 (MX) -> 0x2307 == 2 */
        b.ne    .Llvo_stock
        mov     w3, #0x7114
        b       LV_OSD_JOIN
.Llvo_hx:
        mov     w3, #0x7113
        b       LV_OSD_JOIN
.Llvo_stock:
        cmp     x8, #6                  /* displaced 0x40426608 */
        b       CONT_LV_OSD_ICON
        .size s_lv_osd_icon, . - s_lv_osd_icon

/* Photo DX crop alert flashing (0x4043F62C: cmp w24, #6) -> flash HX/MX when 0x0200049B == 1 */
        .global s_dx_alert_blink
        .type s_dx_alert_blink, %function
s_dx_alert_blink:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Ldxa_stock
        ldr     w8, [x8, #0x04]
        cbz     w8, .Ldxa_stock
        ldrb    w8, [x19, #0x20]        /* 0 = Photo LV, 1 = Movie LV */
        cbnz    w8, .Ldxa_stock
        cmp     w24, #5                 /* HX (slot 3 -> 0x2307 == 5) */
        b.eq    .Ldxa_match
        cmp     w24, #2                 /* MX (slot 2 -> 0x2307 == 2) */
        b.eq    .Ldxa_match
.Ldxa_stock:
        cmp     w24, #6                 /* displaced 0x4043F62C */
        b       CONT_DX_ALERT
.Ldxa_match:
        b       DX_ALERT_MATCH
        .size s_dx_alert_blink, . - s_dx_alert_blink

/* Shared Playback SDR & HLG 28x28 icon switch (0x4065B940 & 0x4065B9F8) */
        .global s_pb_icon
        .type s_pb_icon, %function
s_pb_icon:
        ldr     x10, zfcp_head + 8
        cbz     x10, .Lpbi_stock
        ldr     w10, [x10, #0x04]
        cbz     w10, .Lpbi_stock
        cmp     w8, #3                  /* HX -> [pb+0x634] == 3 */
        b.eq    .Lpbi_hx
        cmp     w8, #2                  /* MX -> [pb+0x634] == 2 */
        b.ne    .Lpbi_stock
        mov     w1, #0x7117
        b       PB_ICON_JOIN
.Lpbi_hx:
        mov     w1, #0x7116
        b       PB_ICON_JOIN
.Lpbi_stock:
        ldr     x8, [x9, x8, lsl #3]    /* displaced 0x4065B940 / 0x4065B9F8 */
        br      x8
        .size s_pb_icon, . - s_pb_icon

/* ============================================================================
 * 6. Zero-Overflow i-Menu (0x0C), Fn Quick-Area, Info/Touch, Dial, & QA Staging
 *    State offsets (page +0x5000):
 *      +0x5068: imenu_icons[8]   +0x5078: imenu_texts[8]  +0x5098: imenu_map[8][2]
 *      +0x50D8: imenu_count      +0x50E0: fn_icons[8]     +0x50F0: fn_texts[8]
 *      +0x5110: fn_map[8][2]     +0x5150: qa_map[8][2]    +0x5190: qa_map_desc[4]
 *      +0x51B0: qa_item[6]
 * ============================================================================ */

/* Group A-1: i-menu sub-page 0x0C builder (0x404A4EC0 -> 0x404A50D0) */
        .global t_imenu_area_build
        .type t_imenu_area_build, %function
t_imenu_area_build:
        ldr     x9, zfcp_head + 8
        cbz     x9, .Limb_stock
        ldr     w8, [x9, #0x04]
        cbz     w8, .Limb_stock
        SAVE_ALL
        mov     w2, w0                  /* lim_169 */
        mov     w1, w19                 /* lim_11  */
        mov     w0, w20                 /* lim_dx  */
        bl      el1_imenu_area_build
        RESTORE_ALL
        b       IMENU_BUILD_JOIN
.Limb_stock:
        movz    x9, #0x3580             /* displaced 0x404A4EC0 */
        b       CONT_IMENU_BUILD
        .size t_imenu_area_build, . - t_imenu_area_build

/* Group A-2: i-menu option text callback (0x404A6EE0 -> 0x404A6EF0) */
        .global s_imenu_text_cb
        .type s_imenu_text_cb, %function
s_imenu_text_cb:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Limt_stock
        ldr     w9, [x8, #0x04]
        cbz     w9, .Limt_stock
        add     x8, x8, #0x5, lsl #12
        add     x8, x8, #0x078          /* &state->imenu_texts[0] */
        b       IMENU_TEXT_JOIN
.Limt_stock:
        movz    x8, #0x7678             /* displaced 0x404A6EE0 */
        b       CONT_IMENU_TEXT
        .size s_imenu_text_cb, . - s_imenu_text_cb

/* Group A-3: i-menu title text lookup (0x404A96F0 -> 0x404A986C) */
        .global s_imenu_title_text
        .type s_imenu_title_text, %function
s_imenu_title_text:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Limti_stock
        ldr     w9, [x8, #0x04]
        cbz     w9, .Limti_stock
        add     x8, x8, #0x5, lsl #12
        add     x8, x8, #0x078          /* &state->imenu_texts[0] */
        b       IMENU_TITLE_JOIN
.Limti_stock:
        movz    x8, #0x7678             /* displaced 0x404A96F0 */
        b       CONT_IMENU_TITLE
        .size s_imenu_title_text, . - s_imenu_title_text

/* Group A-4: i-menu C15/C30 grey-out callback (0x404A6F78) */
        .global s_imenu_grey_cb
        .type s_imenu_grey_cb, %function
s_imenu_grey_cb:
        ldr     x9, zfcp_head + 8
        cbz     x9, .Limg_stock
        ldr     w8, [x9, #0x04]
        cbz     w8, .Limg_stock
        add     x9, x9, #0x5, lsl #12
        add     x9, x9, #0x098          /* &state->imenu_map[0] */
        mov     w8, w19
        lsl     x8, x8, #3
        ldr     w8, [x9, x8]            /* ds_val */
        cmp     w8, #8
        b.eq    .Limg_yes
        cmp     w8, #4
        b.eq    .Limg_yes
        cmp     w8, #3
        b.eq    .Limg_yes
        cmp     w8, #2
        b.eq    .Limg_yes
        b       IMENU_GREY_NO
.Limg_yes:
        b       IMENU_GREY_YES
.Limg_stock:
        movz    x9, #0x60e0             /* displaced 0x404A6F78 */
        b       CONT_IMENU_GREY
        .size s_imenu_grey_cb, . - s_imenu_grey_cb

/* Group A-5: i-menu current-index lookup (0x404A81C4 -> 0x404A82D8) */
        .global s_imenu_cur_idx
        .type s_imenu_cur_idx, %function
s_imenu_cur_idx:
        ldr     x19, zfcp_head + 8
        cbz     x19, .Limc_stock
        ldr     w2, [x19, #0x04]
        cbz     w2, .Limc_stock
        ldrb    w2, [x20, #390]         /* current area byte */
        add     x19, x19, #0x5, lsl #12
        ldr     w20, [x19, #0x0d8]      /* state->imenu_count */
        add     x19, x19, #0x098        /* &state->imenu_map[0] */
        b       IMENU_CUR_JOIN
.Limc_stock:
        movz    x19, #0x60e0            /* displaced 0x404A81C4 */
        b       CONT_IMENU_CUR
        .size s_imenu_cur_idx, . - s_imenu_cur_idx

/* Group B-1: Fn / Info / Dial builder (0x404F425C) */
        .global t_fn_info_build
        .type t_fn_info_build, %function
t_fn_info_build:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lfnb_stock
        ldr     w9, [x8, #0x04]
        cbz     w9, .Lfnb_stock
        b       el1_fn_info_build
.Lfnb_stock:
        sub     sp, sp, #0x50           /* displaced 0x404F425C */
        b       CONT_FN_BUILD
        .size t_fn_info_build, . - t_fn_info_build

/* Group B-2: Fn current-index lookup (0x404F484C -> 0x404F4860) */
        .global s_fn_cur_idx
        .type s_fn_cur_idx, %function
s_fn_cur_idx:
        ldr     x20, zfcp_head + 8
        cbz     x20, .Lfnc_stock
        ldr     w1, [x20, #0x04]
        cbz     w1, .Lfnc_stock
        ldrb    w1, [x21]
        add     x20, x20, #0x5, lsl #12
        add     x20, x20, #0x110        /* &state->fn_map[0] */
        b       FN_CUR_JOIN
.Lfnc_stock:
        movz    x20, #0x77c0            /* displaced 0x404F484C */
        b       CONT_FN_CUR
        .size s_fn_cur_idx, . - s_fn_cur_idx

/* Group B-3: Fn dial step loop (0x404F499C -> 0x404F49B4) */
        .global s_fn_dial_loop
        .type s_fn_dial_loop, %function
s_fn_dial_loop:
        ldr     x27, zfcp_head + 8
        cbz     x27, .Lfndl_stock
        ldr     w26, [x27, #0x04]
        cbz     w26, .Lfndl_stock
        add     x27, x27, #0x5, lsl #12
        add     x27, x27, #0x110        /* &state->fn_map[0] */
        mov     w26, wzr
        mov     w25, w23
        b       FN_DIAL_LP_JOIN
.Lfndl_stock:
        movz    x27, #0x77c0            /* displaced 0x404F499C */
        b       CONT_FN_DIAL_LP
        .size s_fn_dial_loop, . - s_fn_dial_loop

/* Group B-4: Fn dial commit (0x404F4A00 -> 0x404F4A10) */
        .global s_fn_dial_set
        .type s_fn_dial_set, %function
s_fn_dial_set:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lfnds_stock
        ldr     w9, [x8, #0x04]
        cbz     w9, .Lfnds_stock
        add     x8, x8, #0x5, lsl #12
        add     x8, x8, #0x110          /* &state->fn_map[0] */
        b       FN_DIAL_SET_JOIN
.Lfnds_stock:
        movz    x8, #0x77c0             /* displaced 0x404F4A00 */
        b       CONT_FN_DIAL_SET
        .size s_fn_dial_set, . - s_fn_dial_set

/* Group B-5a: Fn disabled check map+count (0x404F4A8C -> 0x404F4AB0) */
        .global s_fn_is_dis
        .type s_fn_is_dis, %function
s_fn_is_dis:
        ldr     x20, zfcp_head + 8
        cbz     x20, .Lfnd_stock
        ldr     w1, [x20, #0x04]
        cbz     w1, .Lfnd_stock
        add     x20, x20, #0x5, lsl #12
        add     x20, x20, #0x110        /* &state->fn_map[0] */
        mov     w19, w0
        movz    x1, #0x7a6c
        movk    x1, #0x0346, lsl #16
        movk    x1, #0x000a, lsl #32
        ldrb    w1, [x1]                /* live fn_count (4..7) */
        mov     w3, #-1
        mov     w2, w19
        mov     x0, x20
        b       FN_DIS_JOIN
.Lfnd_stock:
        movz    x20, #0x77c0            /* displaced 0x404F4A8C */
        b       CONT_FN_DIS
        .size s_fn_is_dis, . - s_fn_is_dis

/* Group B-5b: Fn disabled C15/C30/PixelShift check for HX/MX (0x404F4AE4) */
        .global s_fn_is_dis_chk
        .type s_fn_is_dis_chk, %function
s_fn_is_dis_chk:
        cmp     w9, #3
        b.eq    .Lfndc_chk
        cmp     w9, #2
        b.ne    .Lfndc_stock
.Lfndc_chk:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lfndc_stock
        ldr     w8, [x8, #0x04]
        cbz     w8, .Lfndc_stock
        b       FN_DIS_RESTRICT
.Lfndc_stock:
        cmp     w9, #8                  /* displaced 0x404F4AE4 */
        b       CONT_FN_DIS_CHK
        .size s_fn_is_dis_chk, . - s_fn_is_dis_chk

/* Group B-6: Fn quick-area icons (0x4045DE34) & texts (0x4045DEB8) */
        .global s_fn_icons
        .type s_fn_icons, %function
s_fn_icons:
        ldr     x16, zfcp_head + 8
        cbz     x16, .Lfni_stock
        ldr     w17, [x16, #0x04]
        cbz     w17, .Lfni_stock
        add     x12, x16, #0x5, lsl #12
        add     x12, x12, #0x0e0        /* &state->fn_icons[0] */
        b       CONT_FN_ICONS
.Lfni_stock:
        movk    x12, #0x0, lsl #48      /* displaced 0x4045DE34 */
        b       CONT_FN_ICONS
        .size s_fn_icons, . - s_fn_icons

        .global s_fn_texts
        .type s_fn_texts, %function
s_fn_texts:
        ldr     x0, zfcp_head + 8
        cbz     x0, .Lfnt_stock
        ldr     w8, [x0, #0x04]
        cbz     w8, .Lfnt_stock
        add     x0, x0, #0x5, lsl #12
        add     x0, x0, #0x0f0          /* &state->fn_texts[0] */
        b       FN_TEXTS_JOIN
.Lfnt_stock:
        movz    x0, #0x7678             /* displaced 0x4045DEB8 */
        b       CONT_FN_TEXTS
        .size s_fn_texts, . - s_fn_texts

/* Group B-7: Info/Touch icons (0x40496CA8) & texts (0x40496D34) */
        .global s_info_icons
        .type s_info_icons, %function
s_info_icons:
        ldr     x16, zfcp_head + 8
        cbz     x16, .Lini_stock
        ldr     w17, [x16, #0x04]
        cbz     w17, .Lini_stock
        add     x12, x16, #0x5, lsl #12
        add     x12, x12, #0x0e0        /* &state->fn_icons[0] */
        b       CONT_INFO_ICONS
.Lini_stock:
        movk    x12, #0x0, lsl #48      /* displaced 0x40496CA8 */
        b       CONT_INFO_ICONS
        .size s_info_icons, . - s_info_icons

        .global s_info_texts
        .type s_info_texts, %function
s_info_texts:
        ldr     x20, zfcp_head + 8
        cbz     x20, .Lint_stock
        ldr     w9, [x20, #0x04]
        cbz     w9, .Lint_stock
        add     x20, x20, #0x5, lsl #12
        add     x20, x20, #0x0f0        /* &state->fn_texts[0] */
        b       INFO_TEXTS_JOIN
.Lint_stock:
        movz    x20, #0x7678            /* displaced 0x40496D34 */
        b       CONT_INFO_TEXTS
        .size s_info_texts, . - s_info_texts

/* Group B-8: Global Quick-Action OSD index (0x404F4FF4) — also fixes Bug A6 dial snap */
        .global s_qa_osd_idx
        .type s_qa_osd_idx, %function
s_qa_osd_idx:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Lqao_stock
        ldr     w9, [x8, #0x04]
        cbz     w9, .Lqao_stock
        b       el1_qa_osd_idx
.Lqao_stock:
        str     x30, [sp, #-16]!        /* displaced 0x404F4FF4 */
        b       CONT_QA_OSD
        .size s_qa_osd_idx, . - s_qa_osd_idx

/* Group B-9: Dynamic 0x43800528 item-descriptor substitution (10 sites).
 * Displaced instruction at every site is `ldr \reg, [x8, #8]`.
 * Uses only AAPCS64 IP0/IP1 (x16, x17) so x0..x15 and callee-saved regs stay untouched.
 */
.macro QA_ITEM_SUB name, reg, cont_sym
        .global \name
        .type \name, %function
\name:
        ldr     \reg, [x8, #8]
        movz    x16, #0xe7a0
        movk    x16, #0x437f, lsl #16
        cmp     \reg, x16
        b.ne    1f
        ldr     x16, zfcp_head + 8
        cbz     x16, 1f
        ldr     w17, [x16, #0x04]
        cbz     w17, 1f
        add     \reg, x16, #0x5, lsl #12
        add     \reg, \reg, #0x1b0      /* &state->qa_item[0] */
1:      b       \cont_sym
        .size \name, . - \name
.endm

        QA_ITEM_SUB s_qa_item_0, x20, CONT_QA_ITEM_0   /* 0x404E3E1C */
        QA_ITEM_SUB s_qa_item_1, x23, CONT_QA_ITEM_1   /* 0x404E6CD4 */
        QA_ITEM_SUB s_qa_item_2, x8,  CONT_QA_ITEM_2   /* 0x404E8DF0 */
        QA_ITEM_SUB s_qa_item_3, x28, CONT_QA_ITEM_3   /* 0x404EC358 */
        QA_ITEM_SUB s_qa_item_4, x19, CONT_QA_ITEM_4   /* 0x404ED5CC */
        QA_ITEM_SUB s_qa_item_5, x26, CONT_QA_ITEM_5   /* 0x404F1970 */
        QA_ITEM_SUB s_qa_item_6, x26, CONT_QA_ITEM_6   /* 0x404F1CAC */
        QA_ITEM_SUB s_qa_item_7, x22, CONT_QA_ITEM_7   /* 0x404F4D68 */
        QA_ITEM_SUB s_qa_item_8, x8,  CONT_QA_ITEM_8   /* 0x404F5314 */
        QA_ITEM_SUB s_qa_item_9, x19, CONT_QA_ITEM_9   /* 0x404E5ED0 (fallback) */

/* Group B-10: Live-View i-menu bar (0x404534C4, 0x4044F4C0/554/5D4, 0x404569B8/D0)
 *             and 12-tile i-menu grid icon override (0x404DE214).
 */
        .global t_lv_imenu_build
        .type t_lv_imenu_build, %function
t_lv_imenu_build:
        ldr     x8, zfcp_head + 8
        cbz     x8, .Llvb_stock
        ldr     w9, [x8, #0x04]
        cbz     w9, .Llvb_stock
        b       el1_lv_imenu_build
.Llvb_stock:
        sub     sp, sp, #0x80           /* displaced 0x404534C4 */
        b       CONT_LV_IMENU_BUILD
        .size t_lv_imenu_build, . - t_lv_imenu_build

        .global s_lv_imenu_text
        .type s_lv_imenu_text, %function
s_lv_imenu_text:
        ldr     x16, zfcp_head + 8
        cbz     x16, .Llvt_stock
        ldr     w17, [x16, #0x04]
        cbz     w17, .Llvt_stock
        add     x8, x16, #0x5, lsl #12
        add     x8, x8, #0x078          /* &state->imenu_texts[0] */
.Llvt_stock:
        b       CONT_LV_IMENU_TEXT      /* 0x4044F4C4 (displaced movk x8,#0,lsl#48 is no-op) */
        .size s_lv_imenu_text, . - s_lv_imenu_text

        .global s_lv_imenu_grey
        .type s_lv_imenu_grey, %function
s_lv_imenu_grey:
        ldr     x16, zfcp_head + 8
        cbz     x16, .Llvg_stock
        ldr     w17, [x16, #0x04]
        cbz     w17, .Llvg_stock
        add     x20, x16, #0x5, lsl #12
        add     x17, x20, #0x0d8
        add     x20, x20, #0x098        /* &state->imenu_map[0] */
        ldr     w1, [x17]               /* state->imenu_count */
        b       CONT_LV_IMENU_GREY
.Llvg_stock:
        mov     w1, #4                  /* displaced 0x4044F554 */
        b       CONT_LV_IMENU_GREY
        .size s_lv_imenu_grey, . - s_lv_imenu_grey

        .global s_lv_imenu_grey_chk
        .type s_lv_imenu_grey_chk, %function
s_lv_imenu_grey_chk:
        ldr     x16, zfcp_head + 8
        cbz     x16, .Llvgc_stock
        ldr     w17, [x16, #0x04]
        cbz     w17, .Llvgc_stock
        cmp     w20, #8
        b.eq    .Llvgc_yes
        cmp     w20, #4
        b.eq    .Llvgc_yes
        cmp     w20, #3                 /* HX */
        b.eq    .Llvgc_yes
        cmp     w20, #2                 /* MX */
        b.eq    .Llvgc_yes
        b       LV_IMENU_GREY_NO
.Llvgc_yes:
        b       LV_IMENU_GREY_YES
.Llvgc_stock:
        cmp     w20, #8                 /* displaced 0x4044F5D4 */
        b       CONT_LV_IMENU_GCHK
        .size s_lv_imenu_grey_chk, . - s_lv_imenu_grey_chk

        .global s_lv_imenu_sync_1
        .type s_lv_imenu_sync_1, %function
s_lv_imenu_sync_1:
        ldr     x16, zfcp_head + 8
        cbz     x16, .Llvs1_stock
        ldr     w17, [x16, #0x04]
        cbz     w17, .Llvs1_stock
        add     x21, x16, #0x5, lsl #12
        add     x17, x21, #0x0d8
        add     x21, x21, #0x098        /* &state->imenu_map[0] */
        ldr     w1, [x17]               /* state->imenu_count */
        b       CONT_LV_IMENU_SYNC1
.Llvs1_stock:
        mov     w1, #4                  /* displaced 0x404569B8 */
        b       CONT_LV_IMENU_SYNC1
        .size s_lv_imenu_sync_1, . - s_lv_imenu_sync_1

        .global s_lv_imenu_sync_2
        .type s_lv_imenu_sync_2, %function
s_lv_imenu_sync_2:
        ldr     x16, zfcp_head + 8
        cbz     x16, .Llvs2_stock
        ldr     w17, [x16, #0x04]
        cbz     w17, .Llvs2_stock
        add     x17, x16, #0x5, lsl #12
        ldr     w1, [x17, #0x0d8]       /* state->imenu_count */
        b       CONT_LV_IMENU_SYNC2
.Llvs2_stock:
        mov     w1, #4                  /* displaced 0x404569D0 */
        b       CONT_LV_IMENU_SYNC2
        .size s_lv_imenu_sync_2, . - s_lv_imenu_sync_2

        .global s_imenu_tile_icon
        .type s_imenu_tile_icon, %function
s_imenu_tile_icon:
        movz    x16, #0x5ae0
        movk    x16, #0x0287, lsl #16
        movk    x16, #0x000a, lsl #32
        cmp     x9, x16
        b.ne    .Lit_store
        ldr     x16, zfcp_head + 8
        cbz     x16, .Lit_store
        ldr     w17, [x16, #0x04]
        cbz     w17, .Lit_store
        add     x9, x16, #0x5, lsl #12
        add     x9, x9, #0x1e0          /* &state->qa_tile_icons[0] */
        mov     w8, #6
.Lit_store:
        str     x9, [x20, #8]           /* displaced 0x404DE214 */
        b       CONT_IMENU_TILE_ICON    /* 0x404DE218: str w8, [x20, #16] */
        .size s_imenu_tile_icon, . - s_imenu_tile_icon

        .global s_qa_scr_tbl
        .type s_qa_scr_tbl, %function
s_qa_scr_tbl:
        ldr     x9, zfcp_head + 8
        cbz     x9, .Lqst_done
        ldr     w10, [x9, #0x04]        /* state->enabled */
        cbz     w10, .Lqst_done
        ldr     x8, [x19]               /* original .rodata table ptr */
        and     w10, w8, #0xffff
        movz    w8, #0x3658
        cmp     w10, w8
        b.ne    .Lqst_chk_b84
        add     x9, x9, #0x5, lsl #12
        add     x9, x9, #0x300          /* &state->qa_scr_a84[0] (+0x5300) */
        str     x9, [x19]
        b       .Lqst_done
.Lqst_chk_b84:
        movz    w8, #0x3a08
        cmp     w10, w8
        b.ne    .Lqst_chk_a1
        add     x9, x9, #0x5, lsl #12
        add     x9, x9, #0x6b0          /* &state->qa_scr_b84[0] (+0x56B0) */
        str     x9, [x19]
        b       .Lqst_done
.Lqst_chk_a1:
        movz    w8, #0x3db8
        cmp     w10, w8
        b.ne    .Lqst_done
        add     x9, x9, #0x5, lsl #12
        add     x9, x9, #0xa60          /* &state->qa_scr_a1[0]  (+0x5A60) */
        str     x9, [x19]
.Lqst_done:
        ldp     x19, x30, [sp, #16]     /* displaced 0x404F6F00 */
        b       CONT_QA_SCR_TBL         /* 0x404F6F04 */
        .size s_qa_scr_tbl, . - s_qa_scr_tbl
