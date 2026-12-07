/* zf_raw_og_common.S - Shared RAW + 3:2 Open Gate EL1 Cave (Slice 0B @ ZF_RAW_OG_VA = 0x41290000).
 *
 * Shared idempotently by BOTH zf-prores-raw.wlm (ft=5) and zf-nraw.wlm (ft=6):
 *   - Zero FP/SIMD instructions (CPACR_EL1 safe).
 *   - Zero writes via RO cave VA 0x4128xxxx/0x4129xxxx; all EL1 writes address hub->hdr.rw_pa + offset.
 *   - Unified sensor/ISP/BE/JT/OMIT/R_Fix2/BE_LV/FIX6-R79/og_afe (with R1 H3 ft anti-bleed guard!)
 *     + Slice-D 29-site LV/AF/Magnify/Grid + Slice-B2 3:2 Playback + TENC/NCTG/NRMT/MTP/Sanitizer.
 *   - Simultaneous support for:
 *       * ProRes RAW (ft=5): 4.0K FX (E54=4), 4.0K DX (E54=5), 4K 3:2 OG (E54=3, og_kind=3)
 *       * N-RAW      (ft=6): 6K 3:2 OG (E53=2, og_kind=6), 6K 16:9 (E53=6, og_kind=0),
 *                            4K 3:2 OG (E53=3, og_kind=3), 4.0K FX (E53=4), 4.0K DX (E53=5)
 */

    .section .text, "ax", %progbits
    .balign 16

    /* ZfVidHub constants (must match zf_suite_abi.h) */
    .equ ZF_VIDHUB_VA,              0x4128c000
    .equ ZF_VIDHUB_MAGIC,           0x5a465648
    .equ ZF_RAW_OG_MAGIC,           0x524f4731
    .equ ZF_MOD_PRAW,               1
    .equ ZF_MOD_NRAW,               2

    .equ ZF_VH_OFF_MAGIC,           0x0000
    .equ ZF_VH_OFF_RW_PA,           0x0008
    .equ ZF_VH_OFF_ALIVE,           0x0018
    .equ ZF_VH_OFF_OG_KIND,         0x0020
    .equ ZF_VH_OFF_NRAW_TIER,       0x0024
    .equ ZF_VH_OFF_RAW_OG_MAGIC,    0x0028
    .equ ZF_VH_OFF_RAW_OG_RW_PA,    0x0030
    .equ ZF_VH_OFF_FX_AUX_PTR,      0x0038
    .equ ZF_VH_OFF_OG_AUX4K_PTR,    0x0040
    .equ ZF_VH_OFF_OG_PB_FIT,       0x0048
    .equ ZF_VH_OFF_OG_PB_PREV,      0x0058
    .equ ZF_VH_OFF_LAST_RAW_SIG,    0x0068

    /* Camera live RAM addresses */
    .equ MOVIE_WORK,                0x0a03308bf0
    .equ MOVPAR,                    0x0a03308c10
    .equ PLANCLS,                   0x0a03ccb174
    .equ SREQ,                      0x0a02ada888
    .equ P1F1E,                     0x0a03e5c224    /* +0x000 eff_size, +0x3D8 eff_ft */
    .equ E53SLOT,                   0x0a03e4e21c
    .equ E54SLOT,                   0x0a03e4e220
    .equ AUX_REC_RW,                0x0a02975a30
    .equ BLK_OG_VMA,                0x0a02bae588
    .equ BLK_169_VMA,               0x0a02bae5a8
    .equ BLK_DX_VMA,                0x0a02bae5b8
    .equ JT2_OG_VMA,                0x0a02975cc4
    .equ JT3_OG_VMA,                0x0a02976330
    .equ JT3_FX_VMA,                0x0a02976d78
    .equ JT4_OG_VMA,                0x0a029787e8
    .equ JT4_FX_VMA,                0x0a02978970
    .equ PB_CUR_REC,                0x0a047322b8
    .equ COMPAT_STATUS,             0x0a046a1390
    .equ AF_KIND_TBL,               0x0a02b72020
    .equ RTAB0_SRC_VMA,             0x0a029754b0
    .equ RTAB1_SRC_VMA,             0x0a02975db0

.macro LDX reg, val
    movz    \reg, #(\val & 0xffff)
    movk    \reg, #((\val >> 16) & 0xffff), lsl #16
    movk    \reg, #((\val >> 32) & 0xffff), lsl #32
.endm

.macro VH_RO reg
    movz    \reg, #(ZF_VIDHUB_VA & 0xffff)
    movk    \reg, #((ZF_VIDHUB_VA >> 16) & 0xffff), lsl #16
.endm

.macro OG_PRED fail
    VH_RO   x16
    ldr     w16, [x16, #ZF_VH_OFF_OG_KIND]
    cbz     w16, \fail
.endm

/* ============================================================================
 * 0. EL1 One-Shot Runtime Table Initializer
 *    uint64_t zf_raw_og_el1_init(uint64_t raw_og_rw_pa, uint64_t hub_rw_pa)
 * ============================================================================ */
    .global zf_raw_og_el1_init
    .type zf_raw_og_el1_init, %function
zf_raw_og_el1_init:
    tst     x0, #0xfff
    b.ne    .Lrog_fail
    tst     x1, #0xfff
    b.ne    .Lrog_fail
    lsr     x8, x0, #30
    cmp     x8, #0x28
    b.ne    .Lrog_fail
    lsr     x8, x1, #30
    cmp     x8, #0x28
    b.ne    .Lrog_fail

    mov     x11, x0                 /* x11 = raw_og_rw_pa */
    mov     x12, x1                 /* x12 = hub_rw_pa */
    adr     x13, zf_raw_og_el1_init /* x13 = ZF_RAW_OG_VA base (4-KiB aligned @ +0x0000) */

    /* 1) Clone Zf FX JT3 (0x0A02976D78, 376 B) -> p5_fx_pr_376 and stamp +0x22 = 272 */
    adr     x14, p5_fx_pr_376
    sub     x14, x14, x13
    add     x14, x11, x14
    LDX     x15, JT3_FX_VMA
    mov     w16, #376
1:  ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    1b
    sub     x14, x14, #376
    mov     w17, #272
    strh    w17, [x14, #0x22]

    /* 2) Clone R_Fix2 tables: r_tab0 (0x0A029754B0, 9 rows) & r_tab1 (0x0A02975DB0, 8 rows) */
    adr     x14, r_tab0
    sub     x14, x14, x13
    add     x14, x11, x14
    LDX     x15, RTAB0_SRC_VMA
    mov     w16, #0x580
2:  ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    2b
    sub     x14, x14, #0x580
    mov     w16, #9
    mov     w17, #16
3:  strh    w17, [x14, #2]
    add     x14, x14, #0x58
    subs    w16, w16, #1
    b.ne    3b

    adr     x14, r_tab1
    sub     x14, x14, x13
    add     x14, x11, x14
    LDX     x15, RTAB1_SRC_VMA
    mov     w16, #0x580
4:  ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    4b
    sub     x14, x14, #0x580
    mov     w16, #8
    mov     w17, #16
5:  strh    w17, [x14, #2]
    add     x14, x14, #0x58
    subs    w16, w16, #1
    b.ne    5b

    /* 3) Clone 6x48=288 B TENC ring JTs (0x429A5870..0x429A598F) + patch slot-9 (+0x18) */
    adr     x14, raw_og_tenc_ring_jts
    sub     x14, x14, x13
    add     x14, x11, x14
    movz    x15, #0x5870
    movk    x15, #0x429a, lsl #16
    mov     w16, #288
6:  ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    6b
    sub     x14, x14, #288
    /* Table order @ 0x429A5870 + k*0x30:
     *   k=0 (5870 -> +0x18 = 5888 C-RING0): 0x40CB3B9C
     *   k=1 (58A0 -> +0x18 = 58B8 C-RING1): 0x40CB3BCC
     *   k=2 (58D0 -> +0x18 = 58E8 C-RING2): 0x40CB3B10
     *   k=3 (5900 -> +0x18 = 5918 C-RING3): 0x40CB3C08
     *   k=4 (5930 -> +0x18 = 5948 C-RING4): 0x40CB3C40
     *   k=5 (5960 -> +0x18 = 5978 C-RING5): 0x40CB3B5C */
    adr     x15, .Ltenc_ring_s9_vals
    mov     w16, #6
7:  ldr     w17, [x15], #4
    str     x17, [x14, #0x18]
    add     x14, x14, #0x30
    subs    w16, w16, #1
    b.ne    7b

    /* 4) Clone NCTG desc21 (64B), desc22 (64B), proxy (40B), and 0x233E (56B) jump tables */
    adr     x14, raw_og_nctg_desc21_jt
    sub     x14, x14, x13
    add     x14, x11, x14
    movz    x15, #0xe120
    movk    x15, #0x43e9, lsl #16
    mov     w16, #64
8:  ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    8b
    sub     x14, x14, #64
    adr     x17, cave_nctg_desc21_m2
    str     x17, [x14, #0x10]       /* jt[2] */
    movz    x17, #0x17b4
    movk    x17, #0x406d, lsl #16
    str     x17, [x14, #0x18]       /* jt[3] */

    adr     x14, raw_og_nctg_desc22_jt
    sub     x14, x14, x13
    add     x14, x11, x14
    movz    x15, #0xe160
    movk    x15, #0x43e9, lsl #16
    mov     w16, #64
9:  ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    9b
    sub     x14, x14, #64
    movz    x17, #0x188c
    movk    x17, #0x406d, lsl #16
    str     x17, [x14, #0x18]       /* jt[3] */

    adr     x14, raw_og_nctg_proxy_jt
    sub     x14, x14, x13
    add     x14, x11, x14
    movz    x15, #0xe1a0
    movk    x15, #0x43e9, lsl #16
    mov     w16, #40
10: ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    10b
    sub     x14, x14, #40
    adr     x17, og_nctg_proxy_mode2
    str     x17, [x14, #0x00]       /* jt[0] = mode 2 */
    adr     x17, og_nctg_proxy_mode3
    str     x17, [x14, #0x08]       /* jt[1] = mode 3 */

    adr     x14, raw_og_233e_jt
    sub     x14, x14, x13
    add     x14, x11, x14
    movz    x15, #0x60e0
    movk    x15, #0x43e9, lsl #16
    mov     w16, #56
11: ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    11b
    sub     x14, x14, #56
    adr     x17, cave_233e_s2
    str     x17, [x14, #0x10]       /* jt[2] = size 2 */
    adr     x17, cave_233e_s3
    str     x17, [x14, #0x18]       /* jt[3] = size 3 */

    /* 5) Register raw_og_rw_pa + playback callbacks in ZfVidHub */
    str     x11, [x12, #ZF_VH_OFF_RAW_OG_RW_PA]
    adr     x17, og_pb_fit_cb
    str     x17, [x12, #ZF_VH_OFF_OG_PB_FIT]
    adr     x17, og_pb_prev_cb
    str     x17, [x12, #ZF_VH_OFF_OG_PB_PREV]

    /* Clean D-cache across Slice 0B (16 KiB) + Hub Header (256 B) */
    mov     x14, x11
    add     x15, x11, #0x4000
12: dc      cvau, x14
    add     x14, x14, #64
    cmp     x14, x15
    b.lo    12b

    dc      cvau, x12
    add     x14, x12, #64
    dc      cvau, x14
    add     x14, x12, #128
    dc      cvau, x14
    add     x14, x12, #192
    dc      cvau, x14
    dsb     ish

    movz    w0, #(ZF_RAW_OG_MAGIC & 0xffff)
    movk    w0, #((ZF_RAW_OG_MAGIC >> 16) & 0xffff), lsl #16
    ret

.Lrog_fail:
    mov     x0, xzr
    ret

/* ============================================================================
 * Internal Helper: zf_raw_og_eval_eff
 *   Returns w0 = og_kind (0, 3, or 6) from effective props (P1F1E + synchronous
 *   E53SLOT/E54SLOT when not DX-lens forced) and module alive[] flags, plus
 *   w1 = (eff_ft << 8) | sync_size.
 *   Clobbers: x8, x9, x10, w0, w1, NZCV.
 * ============================================================================ */
    .balign 16
zf_raw_og_eval_eff:
    LDX     x8, P1F1E
    ldr     w9, [x8, #0x3d8]        /* eff_ft */
    ldr     w10, [x8]               /* eff_size (== 5 when DX lens forces crop) */
    and     w1, w10, #0xff
    orr     w1, w1, w9, lsl #8
    VH_RO   x8
    cmp     w9, #6
    b.eq    .Leval_ft6
    cmp     w9, #5
    b.ne    .Leval_zero
    ldrb    w8, [x8, #(ZF_VH_OFF_ALIVE + ZF_MOD_PRAW)]
    cbz     w8, .Leval_zero
    cmp     w10, #5                 /* DX-lens forced size 5 wins */
    b.eq    .Leval_zero
    LDX     x8, E54SLOT
    ldr     w8, [x8]
    sub     w0, w8, #3
    cmp     w0, #2                  /* legal E54 in 3..5 */
    csel    w10, w8, w10, ls
    and     w1, w10, #0xff
    orr     w1, w1, w9, lsl #8
    cmp     w10, #3
    b.ne    .Leval_zero
    mov     w0, #3
    ret
.Leval_ft6:
    ldrb    w8, [x8, #(ZF_VH_OFF_ALIVE + ZF_MOD_NRAW)]
    cbz     w8, .Leval_zero
    cmp     w10, #5                 /* DX-lens forced size 5 wins */
    b.eq    .Leval_zero
    LDX     x8, E53SLOT
    ldr     w8, [x8]
    sub     w0, w8, #2
    cmp     w0, #4                  /* legal E53 in 2..6 */
    csel    w10, w8, w10, ls
    and     w1, w10, #0xff
    orr     w1, w1, w9, lsl #8
    cmp     w10, #3
    b.eq    .Leval_3
    cmp     w10, #2
    b.ne    .Leval_zero
    mov     w0, #6
    ret
.Leval_3:
    mov     w0, #3
    ret
.Leval_zero:
    mov     w0, wzr
    ret

/* ============================================================================
 * 1. 1F1E Effective-Size Deriver Fallbacks (B from 0x40E9F4AC / 0x40E9F4B4)
 * ============================================================================ */
    .balign 16
    .global t5_c5
    .global t5_c6
t5_c5:
    cmp     w1, #3
    b.ne    .Lt5_out
    VH_RO   x11
    ldrb    w10, [x11, #(ZF_VH_OFF_ALIVE + ZF_MOD_PRAW)]
    cbnz    w10, .Lt5_out
    mov     w1, #4
    b       .Lt5_out

t5_c6:
    VH_RO   x11
    ldrb    w10, [x11, #(ZF_VH_OFF_ALIVE + ZF_MOD_NRAW)]
    cmp     w1, #3
    b.ne    1f
    cbz     w10, .Lt5_fb
    b       .Lt5_out
1:  cmp     w1, #2
    b.eq    2f
    cmp     w1, #6
    b.ne    .Lt5_out
2:  cbz     w10, .Lt5_fb
    ldr     w10, [sp, #0x58]        /* derived rate 0x04001F20 */
    sub     w10, w10, #6
    cmp     w10, #2
    b.ls    .Lt5_out
.Lt5_fb:
    mov     w1, #4
.Lt5_out:
    b       EXT_DPOST               /* 0x40E9F354 */

/* ============================================================================
 * 2. Sensor Mode Selector + og_kind Latch (B from 0x4102FDAC)
 * ============================================================================ */
    .balign 16
    .global og_select4
og_select4:
    mov     x14, x30                /* preserve caller LR across bl zf_raw_og_eval_eff */
    LDX     x10, MOVIE_WORK
    ldr     w11, [x10]
    cbnz    w11, 1f
    bl      zf_raw_og_eval_eff      /* w0 = og_kind, w1 = sig */
    lsr     w12, w1, #8             /* eff_ft */
    ldr     w13, [x19, #0x370]      /* obj ft */
    cmp     w12, w13
    csel    w0, w0, wzr, eq
    VH_RO   x12
    ldr     x12, [x12, #ZF_VH_OFF_RW_PA]
    cbz     x12, 1f
    str     w0, [x12, #ZF_VH_OFF_OG_KIND]
    str     w1, [x12, #ZF_VH_OFF_LAST_RAW_SIG]
    dc      cvau, x12
    add     x13, x12, #64
    dc      cvau, x13
    dsb     ish
1:  mov     x30, x14
    ldr     w8, [x19, #0x370]       /* obj ft */
    ldr     w1, [x19, #0x360]       /* obj size */
    cmp     w8, #5
    b.eq    .Lsel_ft5
    cmp     w8, #6
    b.ne    .Lsel_ordinary
    /* ft == 6: legal sizes are 2..6 */
    sub     w9, w1, #2
    cmp     w9, #4
    b.hi    .Lsel_raw_invalid
    b       .Lsel_raw_ok
.Lsel_ft5:
    /* ft == 5: legal sizes are 3..5 */
    sub     w9, w1, #3
    cmp     w9, #2
    b.hi    .Lsel_raw_invalid
.Lsel_raw_ok:
    ldrb    w8, [x19, #0x0c]
    cmp     w8, #0
    mov     w0, #13
    mov     w8, #11
    csel    w0, w0, w8, eq
    ldp     x19, x30, [sp], #0x10
    ret
.Lsel_raw_invalid:
    mov     w0, #3
    ldp     x19, x30, [sp], #0x10
    ret
.Lsel_ordinary:
    b       EXT_SEL_ORD             /* 0x4102FDB0 */

/* ============================================================================
 * 3. Sensor Auxiliary 540-B RW Object Dispatcher (B from 0x4102EA2C)
 *    w0 bit0 = ProRes RAW flag (ft=5), x2 = spec {+0 mode, +4 area, +8 rate, +0xC ft}
 * ============================================================================ */
    .balign 16
    .global aux_dispatch
aux_dispatch:
    ldr     w8, [x2]                /* spec.mode */
    cmp     w8, #11
    b.eq    .Laux_raw_mode
    cmp     w8, #13
    b.eq    .Laux_raw_mode
    tbz     w0, #0, .Laux_stock_entry
    /* ProRes RAW non-11/13 (e.g. mode 14): call stock body, then stamp +8/+0x1F6 = 64 */
    stp     x19, x30, [sp, #-16]!
    bl      .Laux_stock_entry
    cbz     x0, 1f
    mov     w8, #64
    strh    w8, [x0, #8]
    strh    w8, [x0, #0x1f6]
1:  ldp     x19, x30, [sp], #16
    ret
.Laux_stock_entry:
    stp     x19, x30, [sp, #-0x10]!
    b       EXT_AUX_CONT            /* 0x4102EA30 */

.Laux_raw_mode:
    ldr     w8, [x2, #4]            /* spec.area */
    cmp     w8, #4
    b.ne    .Laux_dx_or_other

    /* FX area 4: check N-RAW 6K (og_kind==6 -> 6K OG, or ft==6 && size==6 -> 6K 16:9) */
    VH_RO   x9
    ldr     w10, [x9, #ZF_VH_OFF_OG_KIND]
    tbnz    w0, #0, .Laux_fx_not_6k /* ft=5 is never 6K */
    cmp     w10, #6
    b.eq    .Laux_6k_og
    cbnz    w10, .Laux_fx_not_6k
    LDX     x11, P1F1E
    ldr     w12, [x11, #0x3d8]
    cmp     w12, #6
    b.ne    .Laux_fx_not_6k
    ldr     w12, [x11]
    cmp     w12, #5                 /* DX-lens forced size 5 -> never 6K */
    b.eq    .Laux_fx_not_6k
    cmp     w12, #6
    b.eq    .Laux_6k_169
    LDX     x11, E53SLOT
    ldr     w12, [x11]              /* synchronous E53 == 6 on 4K FX -> 6K 16:9 transition */
    cmp     w12, #6
    b.eq    .Laux_6k_169

.Laux_fx_not_6k:
    cmp     w10, #3
    b.eq    .Laux_4k_og
    b       .Laux_4k_fx

    /* ---- 6K 3:2 OG (6064x4040, BLK_OG, 1008) ---- */
.Laux_6k_og:
    mov     w12, #4040
    LDX     x13, BLK_OG_VMA
    b       .Laux_stamp_1to1
    /* ---- 6K 16:9 (6064x3432, BLK_169, 1008) ---- */
.Laux_6k_169:
    mov     w12, #3432
    LDX     x13, BLK_169_VMA
.Laux_stamp_1to1:
    LDX     x9, AUX_REC_RW
    strh    wzr, [x9]
    strh    wzr, [x9, #4]
    strh    wzr, [x9, #0x196]
    mov     w11, #6064
    strh    w11, [x9, #6]
    strh    w11, [x9, #0x1a2]
    strh    w12, [x9, #2]
    strh    w12, [x9, #0x19e]
    strh    w12, [x9, #0x1f4]
    ldp     x14, x15, [x13]
    add     x16, x9, #0x202
    stp     x14, x15, [x16]
    mov     w11, #1008
    strh    w11, [x9, #8]
    strh    w11, [x9, #0x1f6]
    mov     x0, x9
    ret

    /* ---- 4K 3:2 OG (private 540-B heap block @ og_aux4k_ptr, rows 4038, H 2692) ---- */
.Laux_4k_og:
    stp     x19, x20, [sp, #-32]!
    stp     x21, x30, [sp, #16]
    and     w21, w0, #1             /* save ProRes RAW flag */
    ldr     x20, [x9, #ZF_VH_OFF_RW_PA]
    cbz     x20, .Laux_heap_null
    add     x20, x20, #ZF_VH_OFF_OG_AUX4K_PTR
    ldar    x19, [x20]
    cbnz    x19, .Laux_4k_og_fill

    mov     w0, #540
    mov     w1, #0
    bl      EXT_RTOS_ALLOC          /* 0x40D31898 */
    cbz     x0, .Laux_heap_null
    mov     x19, x0
    adr     x1, raw_fx_aux_540
    mov     w2, #540
    bl      EXT_MEMCPY              /* 0x4123D580 */
1:  ldaxr   x9, [x20]
    cbnz    x9, 2f
    stlxr   w10, x19, [x20]
    cbnz    w10, 1b
    b       .Laux_4k_og_fill
2:  mov     x0, x19
    bl      EXT_RTOS_FREE           /* 0x40D318D8 */
    ldar    x19, [x20]
    cbz     x19, .Laux_heap_null

.Laux_4k_og_fill:
    mov     w8, #4038
    strh    w8, [x19, #2]
    strh    w8, [x19, #0x19e]
    mov     w8, #2692
    strh    w8, [x19, #0x1f4]
    LDX     x1, BLK_OG_VMA
    ldp     x10, x11, [x1]
    add     x0, x19, #0x202
    stp     x10, x11, [x0]
    b       .Laux_heap_tail

    /* ---- 4.0K FX 16:9 (private 540-B heap block @ fx_aux_ptr) ---- */
.Laux_4k_fx:
    stp     x19, x20, [sp, #-32]!
    stp     x21, x30, [sp, #16]
    and     w21, w0, #1
    ldr     x20, [x9, #ZF_VH_OFF_RW_PA]
    cbz     x20, .Laux_heap_null
    add     x20, x20, #ZF_VH_OFF_FX_AUX_PTR
    ldar    x19, [x20]
    cbnz    x19, .Laux_4k_fx_fill

    mov     w0, #540
    mov     w1, #0
    bl      EXT_RTOS_ALLOC
    cbz     x0, .Laux_heap_null
    mov     x19, x0
    adr     x1, raw_fx_aux_540
    mov     w2, #540
    bl      EXT_MEMCPY
1:  ldaxr   x9, [x20]
    cbnz    x9, 2f
    stlxr   w10, x19, [x20]
    cbnz    w10, 1b
    b       .Laux_4k_fx_fill
2:  mov     x0, x19
    bl      EXT_RTOS_FREE
    ldar    x19, [x20]
    cbz     x19, .Laux_heap_null

.Laux_4k_fx_fill:
    adr     x1, raw_fx_aux_tail16
    ldp     x10, x11, [x1]
    add     x0, x19, #0x202
    stp     x10, x11, [x0]

.Laux_heap_tail:
    cmp     w21, #0
    mov     w8, #64
    mov     w9, #1008
    csel    w8, w8, w9, ne
    strh    w8, [x19, #8]
    strh    w8, [x19, #0x1f6]
    mov     x0, x19
    ldp     x21, x30, [sp, #16]
    ldp     x19, x20, [sp], #32
    ret

.Laux_heap_null:
    mov     x0, xzr
    ldp     x21, x30, [sp, #16]
    ldp     x19, x20, [sp], #32
    ret

    /* ---- 4.0K DX (area 5) or non-FX fallback ---- */
.Laux_dx_or_other:
    LDX     x9, AUX_REC_RW
    strh    wzr, [x9, #406]
    strh    wzr, [x9, #4]
    strh    wzr, [x9]
    cmp     w8, #5
    b.ne    1f
    mov     w10, #4000
    mov     w11, #2256
    strh    w10, [x9, #6]
    strh    w11, [x9, #2]
    strh    w10, [x9, #418]
    strh    w11, [x9, #414]
    strh    w11, [x9, #500]
    LDX     x12, BLK_DX_VMA
    ldp     x13, x14, [x12]
    add     x15, x9, #0x202
    stp     x13, x14, [x15]
1:  tst     w0, #1
    mov     w10, #64
    mov     w11, #1008
    csel    w10, w10, w11, ne
    strh    w10, [x9, #8]
    strh    w10, [x9, #502]
    mov     x0, x9
    ret

/* ============================================================================
 * 4. Sensor 108-B Metadata Adapter (B from 0x4102EE64)
 * ============================================================================ */
    .balign 16
    .global og_meta
og_meta:
    ldr     w9, [x0]                /* spec.mode */
    cmp     w9, #11
    b.eq    .Lmeta_raw
    cmp     w9, #13
    b.eq    .Lmeta_raw
    sub     sp, sp, #0x70
    b       EXT_META_CONT           /* 0x4102EE68 */

.Lmeta_raw:
    ldr     w9, [x0, #4]            /* spec.area */
    cmp     w9, #4
    b.eq    .Lmeta_fx_family
    cmp     w9, #5
    b.eq    .Lmeta_dx
    mov     x14, x1
    mov     w11, #13
1:  str     xzr, [x14], #8
    subs    w11, w11, #1
    b.ne    1b
    str     wzr, [x14]
    ret

.Lmeta_dx:
    adr     x10, raw_dx_metadata_108
    b       .Lmeta_copy_108

.Lmeta_fx_family:
    adr     x10, raw_fx_metadata_108
    mov     x14, x1
    mov     w11, #6
1:  ldp     x12, x13, [x10], #16
    stp     x12, x13, [x14], #16
    subs    w11, w11, #1
    b.ne    1b
    ldr     x12, [x10]
    str     x12, [x14]
    ldr     w12, [x10, #8]
    str     w12, [x14, #8]

    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #3
    b.eq    .Lmeta_4k_og
    cmp     w9, #6
    b.eq    .Lmeta_6k_og

    /* Check N-RAW 6K 16:9 (ft==6 && sync size==6) */
    ldr     w10, [x0, #0x0c]        /* spec.ft */
    cmp     w10, #6
    b.ne    .Lmeta_done
    LDX     x10, P1F1E
    ldr     w11, [x10, #0x3d8]
    cmp     w11, #6
    b.ne    .Lmeta_done
    ldr     w11, [x10]
    cmp     w11, #5
    b.eq    .Lmeta_done
    cmp     w11, #6
    b.eq    1f
    LDX     x10, E53SLOT
    ldr     w11, [x10]
    cmp     w11, #6
    b.ne    .Lmeta_done
1:

    /* 6K 16:9 overrides */
    mov     w11, #6048
    strh    w11, [x1, #0x0c]
    mov     w11, #3402
    strh    w11, [x1, #0x0e]
    mov     w11, #8
    strh    w11, [x1, #0x14]
    mov     w11, #14
    strh    w11, [x1, #0x16]
    mov     w11, #6064
    mov     w12, #3432
    strh    w11, [x1, #0x48]
    strh    w12, [x1, #0x4a]
    strh    w11, [x1, #0x4c]
    strh    w12, [x1, #0x4e]
    strh    w11, [x1, #0x64]
    strh    w12, [x1, #0x66]
.Lmeta_done:
    ret

.Lmeta_4k_og:
    mov     w11, #4032
    strh    w11, [x1, #0x0c]
    mov     w11, #2688
    strh    w11, [x1, #0x0e]
    mov     w11, #4
    strh    w11, [x1, #0x14]
    mov     w11, #2
    strh    w11, [x1, #0x16]
    mov     w11, #6064
    mov     w12, #4040
    strh    w11, [x1, #0x48]
    strh    w12, [x1, #0x4a]
    mov     w13, #4040
    strh    w13, [x1, #0x4c]
    mov     w13, #2692
    strh    w13, [x1, #0x4e]
    strh    w11, [x1, #0x64]
    strh    w12, [x1, #0x66]
    b       .Lmeta_af_tail

.Lmeta_6k_og:
    mov     w11, #6048
    strh    w11, [x1, #0x0c]
    mov     w11, #4032
    strh    w11, [x1, #0x0e]
    mov     w11, #8
    strh    w11, [x1, #0x14]
    mov     w11, #4
    strh    w11, [x1, #0x16]
    mov     w11, #6064
    mov     w12, #4040
    strh    w11, [x1, #0x48]
    strh    w12, [x1, #0x4a]
    strh    w11, [x1, #0x4c]
    strh    w12, [x1, #0x4e]
    strh    w11, [x1, #0x64]
    strh    w12, [x1, #0x66]

.Lmeta_af_tail:
    movz    x12, #0x08d0
    movk    x12, #0x4102, lsl #16
    cmp     x30, x12
    b.eq    1f
    movz    x12, #0x15ec
    movk    x12, #0x4102, lsl #16
    cmp     x30, x12
    b.ne    .Lmeta_done
1:  mov     w12, #1280
    strh    w12, [x1, #0x02]
    strh    w12, [x1, #0x12]
    strh    w12, [x1, #0x26]
    strh    w12, [x1, #0x2a]
    ret

.Lmeta_copy_108:
    mov     x14, x1
    mov     w11, #6
1:  ldp     x12, x13, [x10], #16
    stp     x12, x13, [x14], #16
    subs    w11, w11, #1
    b.ne    1b
    ldr     x12, [x10]
    str     x12, [x14]
    ldr     w12, [x10, #8]
    str     w12, [x14, #8]
    ret

/* ============================================================================
 * 5. Sensor Companion Mode Pair & Timing/AF Family (0x4102EC18 / 0x4102EC30)
 * ============================================================================ */
    .balign 16
    .global og_pair
og_pair:
    cmp     w0, #11
    b.eq    1f
    cmp     w0, #13
    b.ne    .Lpair_11
1:  cmp     w1, #4
    b.ne    .Lpair_11
    /* 6K OG (og_kind==6) or 6K 16:9 (ft==6 && eff_size==6) uses 1:1 readout */
    VH_RO   x8
    ldr     w9, [x8, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #6
    b.eq    .Lpair_11
    cbnz    w9, .Lpair_23
    LDX     x8, P1F1E
    ldr     w9, [x8, #0x3d8]
    cmp     w9, #6
    b.ne    .Lpair_23
    ldr     w9, [x8]
    cmp     w9, #5
    b.eq    .Lpair_23
    cmp     w9, #6
    b.eq    .Lpair_11
    LDX     x8, E53SLOT
    ldr     w9, [x8]
    cmp     w9, #6
    b.eq    .Lpair_11
.Lpair_23:
    mov     w8, #2
    mov     w9, #3
    stp     w8, w9, [x3]
    stp     w8, w9, [x4]
    ret
.Lpair_11:
    mov     w8, #1
    mov     w9, #1
    stp     w8, w9, [x3]
    stp     w8, w9, [x4]
    ret

    .balign 16
    .global og_af_family
og_af_family:
    cmp     w1, #4
    b.ne    1f
    sub     w8, w0, #10
    cmp     w8, #3
    b.hi    1f
    OG_PRED 1f
    mov     w0, wzr
    ret
1:  cmp     w0, #11
    b.eq    2f
    cmp     w0, #13
    b.eq    2f
    mov     w8, w0
    b       EXT_TIMING_ORD          /* 0x4102EC34 */
2:  mov     w8, w0
    b       EXT_TIMING_RAW          /* 0x4102EC8C */

/* ============================================================================
 * 6. Sensor Jump-Table Targets JT1, JT2, JT3 (p5_jt3), JT4 & R_Fix2 Getters
 * ============================================================================ */
    .balign 16
    .global og_jt1
og_jt1:
    ldr     w9, [x8, #4]
    cmp     w9, #4
    b.ne    1f
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #3
    b.ne    1f
    adr     x0, og_jt1_rec
    ret
1:  b       EXT_JT1_RAW             /* 0x4102FAAC */

    .balign 16
    .global og_jt2
og_jt2:
    ldr     w9, [x0, #4]
    cmp     w9, #4
    b.ne    1f
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #3
    b.ne    1f
    LDX     x0, JT2_OG_VMA          /* 0x0A02975CC4 */
    ret
1:  b       EXT_JT2_RAW             /* 0x4102FBD4 */

    .balign 16
    .global p5_jt3
p5_jt3:
    ldr     w9, [x8, #4]            /* area */
    VH_RO   x10
    ldr     w10, [x10, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #4
    b.ne    1f
    cmp     w10, #3
    b.ne    1f
    LDX     x0, JT3_OG_VMA          /* 0x0A02976330: BOTH ft=5 & ft=6 4K OG */
    ret
1:  ldr     w10, [x8, #0x0c]        /* spec.ft */
    cmp     w10, #5
    b.eq    .Ljt3_ft5
    cmp     w9, #4
    b.eq    .Ljt3_ft6_fx
    cmp     w9, #5
    b.eq    .Ljt3_ft6_dx
    mov     x0, xzr
    ret
.Ljt3_ft6_fx:
    LDX     x0, JT3_FX_VMA
    ret
.Ljt3_ft6_dx:
    adr     x0, raw_jt3_dx_376
    ret
.Ljt3_ft5:
    cmp     w9, #4
    b.eq    2f
    cmp     w9, #5
    b.eq    3f
    mov     x0, xzr
    ret
2:  adr     x0, p5_fx_pr_376
    ret
3:  adr     x0, p5_dx_pr_376
    ret

    .balign 16
    .global og_jt4
og_jt4:
    ldr     w9, [x8, #4]
    cmp     w9, #4
    b.eq    1f
    cmp     w9, #5
    b.eq    2f
    mov     x0, xzr
    ret
1:  VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #3
    b.ne    3f
    LDX     x0, JT4_OG_VMA          /* 0x0A029787E8 */
    ret
3:  LDX     x0, JT4_FX_VMA          /* 0x0A02978970 */
    ret
2:  adr     x0, raw_jt4_dx_56
    ret

    .balign 16
    .global r_get0
r_get0:
    adr     x8, r_tab0
    mov     w0, #16
    str     x8, [x1]
    ret

    .balign 16
    .global r_get1
r_get1:
    adr     x8, r_tab1
    mov     w0, #16
    str     x8, [x1]
    ret

/* ============================================================================
 * 7. Sensor/ISP/D980 Geometry Quartet + Readout Readers
 * ============================================================================ */
    .balign 16
    .global cave_geom_idx
cave_geom_idx:
    ldr     w8, [x19, #0x1c]        /* area */
    ldr     w9, [x19, #0x28]        /* codec: 3=ProRes RAW, 4=N-RAW */
    sub     w9, w9, #3
    cmp     w9, #1
    b.hi    1f
    cmp     w8, #4
    b.eq    2f
    cmp     w8, #5
    b.eq    3f
1:  b       EXT_GEOM_IDX_CONT       /* 0x4102FF84 */
2:  mov     w0, #2
    ldp     x19, x30, [sp], #0x10
    ret
3:  mov     w0, #3
    ldp     x19, x30, [sp], #0x10
    ret

    .balign 16
    .global og_ac_reader
og_ac_reader:
    ldr     w8, [x0, #0x24]
    sub     w8, w8, #3
    cmp     w8, #1
    b.hi    .Lacr_stock
    ldr     w8, [x0, #4]
    cmp     w8, #2
    b.ne    .Lacr_stock
    ldr     w8, [x0, #0x20]
    sub     w8, w8, #2              /* size 2 (6K OG) or 3 (4K OG) */
    cmp     w8, #1
    b.hi    .Lacr_stock
    VH_RO   x8
    ldr     w8, [x8, #ZF_VH_OFF_OG_KIND]
    cbz     w8, .Lacr_stock
    ldr     w10, [x0, #8]
    cbz     w10, 2f
    movz    w8, #6104
    movz    w9, #4222
    b       3f
2:  movz    w8, #6064
    movz    w9, #4040
3:  strh    w8, [x1]
    strh    w9, [x1, #2]
    ret
.Lacr_stock:
    ldp     w11, w10, [x0, #4]
    b       EXT_ACRDR_RET           /* 0x4103004C */

    .balign 16
    .global og_b_reader
og_b_reader:
    ldr     w9, [x0, #0x24]
    sub     w9, w9, #3
    cmp     w9, #1
    b.hi    .Lbr_stock
    ldr     w9, [x0, #4]
    cmp     w9, #2
    b.ne    .Lbr_stock
    ldr     w9, [x0, #0x20]
    sub     w9, w9, #2              /* size 2 or 3 */
    cmp     w9, #1
    b.hi    .Lbr_stock
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cbz     w9, .Lbr_stock
    movz    w8, #6064
    movz    w9, #4040
    strh    w8, [x1]
    strh    w9, [x1, #2]
    ret
.Lbr_stock:
    mov     x8, #0xde34
    b       EXT_BRDR_RET            /* 0x41030090 */

    .balign 16
    .global og_omit2
og_omit2:
    ldrb    w8, [x0]
    cbnz    w8, .Lomit_ret
    ldr     w8, [x0, #0x14]
    cmp     w8, #1
    b.ne    .Lomit2_tbl
    ldr     w8, [x0, #0x24]
    sub     w8, w8, #3
    cmp     w8, #1
    b.hi    .Lomit2_tbl
    ldr     w8, [x0, #4]
    cmp     w8, #2
    b.ne    .Lomit2_tbl
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #3
    b.eq    .Lomit_4k_og
    cmp     w9, #6
    b.eq    .Lomit_6k_og
    ldr     w8, [x0, #0x24]
    cmp     w8, #4
    b.ne    1f
    ldr     w8, [x0, #0x20]
    cmp     w8, #6
    b.eq    .Lomit_6k_169
1:  movz    w8, #4040
    movz    w9, #2288
    strh    w8, [x1]
    strh    w9, [x1, #2]
.Lomit_ret:
    ret
.Lomit2_tbl:
    b       EXT_OMIT2_TBL           /* 0x410300C4 */

    .balign 16
    .global og_omit3
og_omit3:
    ldrb    w8, [x0]
    cbnz    w8, .Lomit_ret
    ldr     w8, [x0, #0x14]
    cmp     w8, #1
    b.ne    og_omit2
    ldr     w8, [x0, #0x24]
    sub     w8, w8, #3
    cmp     w8, #1
    b.hi    og_omit2
    ldr     w8, [x0, #4]
    cmp     w8, #3
    b.eq    .Lomit3_dx
    cmp     w8, #2
    b.ne    .Lomit_ret
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #3
    b.eq    .Lomit_4k_og
    cmp     w9, #6
    b.eq    .Lomit_6k_og
    ldr     w8, [x0, #0x24]
    cmp     w8, #4
    b.ne    1f
    ldr     w8, [x0, #0x20]
    cmp     w8, #6
    b.eq    .Lomit_6k_169
1:  movz    w8, #4040
    movz    w9, #2276
    strh    w8, [x1]
    strh    w9, [x1, #2]
    ret
.Lomit3_dx:
    movz    w8, #3996
    movz    w9, #2248
    strh    w8, [x1]
    strh    w9, [x1, #2]
    ret
.Lomit_4k_og:
    movz    w8, #4040
    movz    w9, #2692
    strh    w8, [x1]
    strh    w9, [x1, #2]
    ret
.Lomit_6k_og:
    movz    w8, #6060
    movz    w9, #4040
    strh    w8, [x1]
    strh    w9, [x1, #2]
    ret
.Lomit_6k_169:
    movz    w8, #6060
    movz    w9, #3410
    strh    w8, [x1]
    strh    w9, [x1, #2]
    ret

    .balign 16
    .global og_omit4
og_omit4:
    VH_RO   x8
    ldr     w8, [x8, #ZF_VH_OFF_OG_KIND]
    cmp     w8, #3
    b.eq    1f
    cmp     w8, #6
    b.eq    2f
    ldr     w8, [x0, #0x24]
    cmp     w8, #4
    b.ne    .Lomit4_fx
    ldr     w8, [x0, #0x20]
    cmp     w8, #6
    b.ne    .Lomit4_fx
    movz    w9, #6048
    movz    w10, #3402
    movz    w8, #3466
    b       EXT_OMIT4_OG            /* 0x4103027C */
1:  movz    w9, #4032
    movz    w10, #2688
    movz    w8, #3466
    b       EXT_OMIT4_OG
2:  movz    w9, #6048
    movz    w10, #4032
    movz    w8, #3466
    b       EXT_OMIT4_OG
.Lomit4_fx:
    b       EXT_OMIT4_NO            /* 0x41030270 */

/* ============================================================================
 * 8. og_stype5, og_icls (equal-class re-plan), og_afe (R1 H3 guard) & Slice-D
 * ============================================================================ */
    .balign 16
    .global og_stype5
og_stype5:
    LDX     x9, MOVIE_WORK
    ldr     w10, [x9]
    cbnz    w10, .Lstype_latched
    LDX     x9, PLANCLS
    ldr     w10, [x9]
    cmp     w10, #8
    b.ne    .Lstype_latched

    LDX     x9, P1F1E
    ldr     w10, [x9, #0x3d8]       /* eff_ft */
    VH_RO   x8
    cmp     w10, #6
    b.eq    .Lstype_ft6
    cmp     w10, #5
    b.ne    .Lstype_9
    ldrb    w8, [x8, #(ZF_VH_OFF_ALIVE + ZF_MOD_PRAW)]
    cbz     w8, .Lstype_9
    ldr     w10, [x9]               /* eff_size (== 5 when DX lens forces crop) */
    cmp     w10, #5
    b.eq    .Lstype_9
    LDX     x9, E54SLOT
    ldr     w10, [x9]
    cmp     w10, #3
    b.eq    .Lstype_17
    b       .Lstype_9

.Lstype_ft6:
    ldrb    w8, [x8, #(ZF_VH_OFF_ALIVE + ZF_MOD_NRAW)]
    cbz     w8, .Lstype_9
    ldr     w10, [x9]               /* eff_size */
    sub     w10, w10, #2
    cmp     w10, #1
    b.ls    .Lstype_17              /* eff_size in {2, 3} */
    LDX     x9, E53SLOT
    ldr     w10, [x9]               /* F6 synchronous E53 intent */
    sub     w10, w10, #2
    cmp     w10, #1
    b.ls    .Lstype_17
    b       .Lstype_9

.Lstype_latched:
    VH_RO   x9
    ldr     w8, [x9, #ZF_VH_OFF_OG_KIND]
    cbnz    w8, .Lstype_17
.Lstype_9:
    mov     w0, #9
    ret
.Lstype_17:
    mov     w0, #0x11
    ret

    /* I2: Equal-plan-class re-plan detector @ 0x40F43750 */
    .balign 16
    .global og_icls
og_icls:
    b.eq    1f
    b       EXT_ICLS_NE             /* 0x40F439C0: class changed */
1:  cmp     w0, #8
    b.ne    .Licls_eq
    LDX     x10, MOVIE_WORK
    ldr     w11, [x10]
    cbnz    w11, .Licls_eq

    ldr     w10, [x20, #0x370]      /* obj ft */
    sub     w11, w10, #5
    cmp     w11, #1
    b.hi    .Licls_eq               /* only ft 5/6 */

    /* Determine synchronous target (ft, size) and desired og_kind */
    VH_RO   x12
    mov     w11, wzr                /* desired og_kind */
    cmp     w10, #6
    b.eq    .Licls_ft6
    /* ft == 5 */
    ldrb    w11, [x12, #(ZF_VH_OFF_ALIVE + ZF_MOD_PRAW)]
    cbz     w11, .Licls_eq
    LDX     x11, P1F1E
    ldr     w11, [x11]              /* eff_size (== 5 when DX-lens forced) */
    cmp     w11, #5
    b.eq    5f
    LDX     x11, E54SLOT
    ldr     w11, [x11]              /* synchronous E54 (3=4K OG, 4=4K FX, 5=4K DX) */
5:  mov     w10, #0x500
    orr     w10, w10, w11           /* cur_sig = 0x500 | sync_size */
    cmp     w10, #0x503
    mov     w11, #3
    csel    w11, w11, wzr, eq
    b       .Licls_check

.Licls_ft6:
    ldrb    w11, [x12, #(ZF_VH_OFF_ALIVE + ZF_MOD_NRAW)]
    cbz     w11, .Licls_eq
    LDX     x11, P1F1E
    ldr     w11, [x11]              /* eff_size */
    cmp     w11, #5                 /* DX-lens forced size 5 wins */
    b.eq    2f
    LDX     x11, E53SLOT
    ldr     w11, [x11]              /* synchronous E53 */
2:  mov     w10, #0x600
    orr     w10, w10, w11           /* cur_sig = 0x600 | size */
    mov     w11, wzr
    cmp     w10, #0x603
    b.ne    3f
    mov     w11, #3
    b       .Licls_check
3:  cmp     w10, #0x602
    b.ne    .Licls_check
    mov     w11, #6

.Licls_check:
    /* Compare cur_sig against last_raw_sig AND check SREQ vs desired og_kind */
    ldr     w12, [x12, #ZF_VH_OFF_LAST_RAW_SIG]
    cmp     w10, w12
    b.ne    .Licls_force

    LDX     x12, SREQ
    ldr     w12, [x12]
    cbz     w11, 4f
    /* Want OG (0x11): if SREQ is still 9..13, force re-plan */
    sub     w12, w12, #9
    cmp     w12, #4
    b.ls    .Licls_force
    b       .Licls_eq
4:  /* Want 16:9: if SREQ is still 0x11, force re-plan */
    cmp     w12, #0x11
    b.ne    .Licls_eq

.Licls_force:
    VH_RO   x12
    ldr     x12, [x12, #ZF_VH_OFF_RW_PA]
    cbz     x12, .Licls_eq
    str     w11, [x12, #ZF_VH_OFF_OG_KIND]
    str     w10, [x12, #ZF_VH_OFF_LAST_RAW_SIG]
    dc      cvau, x12
    add     x11, x12, #64
    dc      cvau, x11
    dsb     ish
    b       EXT_ICLS_NE             /* 0x40F439C0: force sensor + BE re-plan */

.Licls_eq:
    b       EXT_ICLS_EQ             /* 0x40F43754 */

    /* ---- Slice-D 29-site LV / AF / Magnify / Lit / Grid Handlers ---- */
    .balign 16
    .global og_af_fwd_crop
og_af_fwd_crop:
    cmp     w1, #4
    b.ne    1f
    OG_PRED 1f
    cmp     w12, w12
    b       EXT_FWD_RET             /* 0x41020944 */
1:  cmp     w12, #4
    b       EXT_FWD_RET

    .balign 16
    .global og_af_inv_crop
og_af_inv_crop:
    cmp     w14, #4
    b.ne    1f
    OG_PRED 1f
    cmp     w15, w15
    b       EXT_INV_RET             /* 0x41021734 */
1:  cmp     w15, #4
    b       EXT_INV_RET

    .balign 16
    .global og_disp_size
og_disp_size:
    cmp     w0, #4
    b.ne    1f
    cmp     w1, #2
    b.ne    1f
    OG_PRED 1f
    mov     w0, wzr
1:  b       EXT_DISP_FN             /* 0x4102C68C */

    .balign 16
    .global og_zoom_entry
og_zoom_entry:
    OG_PRED 1f
    and     w2, w2, #0xfffffffe
1:  stp     x23, x22, [sp, #-0x30]!
    b       EXT_ZOOM_RET            /* 0x4038FC28 */

    .balign 16
    .global og_zoom_movie_get
og_zoom_movie_get:
    stp     x29, x30, [sp, #-16]!
    bl      EXT_PROP_GET            /* 0x403F6118 */
    cmp     w0, #1
    b.ne    1f
    OG_PRED 1f
    mov     w0, #2
1:  ldp     x29, x30, [sp], #16
    ret

    .balign 16
    .global og_prop_get_1f24
og_prop_get_1f24:
    stp     x29, x30, [sp, #-16]!
    bl      EXT_PROP_GET
    cmp     w0, #4
    b.ne    1f
    OG_PRED 1f
    mov     w0, wzr
1:  ldp     x29, x30, [sp], #16
    ret

    /* D-H8 + og_afe with R1 H3 ft anti-bleed guard! (scratch: x16, NZCV only) */
    .balign 16
    .global og_afa_join
og_afa_join:
    cmp     w8, #4
    b.ne    og_afa_keep
    LDX     x16, MOVIE_WORK
    ldr     w16, [x16]
    cbnz    w16, .Lafe_latched
    LDX     x16, PLANCLS
    ldr     w16, [x16]
    cmp     w16, #8
    b.ne    .Lafe_latched
    LDX     x16, P1F1E
    ldr     w16, [x16, #0x3d8]      /* eff_ft */
    cmp     w16, #6
    b.eq    .Lafe_ft6
    cmp     w16, #5
    b.ne    og_afa_keep             /* R1 H3 guard: ft 1..4 NEVER bleed! */
    VH_RO   x16
    ldrb    w16, [x16, #(ZF_VH_OFF_ALIVE + ZF_MOD_PRAW)]
    cbz     w16, og_afa_keep
    LDX     x16, P1F1E
    ldr     w16, [x16]
    cmp     w16, #5                 /* DX-lens forced 5 -> 16:9 */
    b.eq    og_afa_keep
    LDX     x16, E54SLOT
    ldr     w16, [x16]
    cmp     w16, #3
    b.eq    og_afa_og
    b       og_afa_keep
.Lafe_ft6:
    VH_RO   x16
    ldrb    w16, [x16, #(ZF_VH_OFF_ALIVE + ZF_MOD_NRAW)]
    cbz     w16, og_afa_keep
    LDX     x16, P1F1E
    ldr     w16, [x16]
    cmp     w16, #5                 /* DX-lens forced 5 -> 16:9 */
    b.eq    og_afa_keep
    LDX     x16, E53SLOT
    ldr     w16, [x16]
    sub     w16, w16, #2
    cmp     w16, #1
    b.ls    og_afa_og               /* E53 in {2, 3} -> 3:2 */
    b       og_afa_keep
.Lafe_latched:
    OG_PRED og_afa_keep
og_afa_og:
    mov     w8, wzr
og_afa_keep:
    str     w8, [sp, #0x88]
    b       EXT_AFA_RET             /* 0x40EF523C */

    .balign 16
    .global og_lit1
og_lit1:
    mov     w17, w8
    ldr     w8, [x9, w8, sxtw #2]
    cmp     w17, #3
    b.ne    1f
    cmp     w8, #4
    b.ne    1f
    OG_PRED 1f
    mov     w8, wzr
1:  b       EXT_LIT1_RET            /* 0x40EF1528 */

    .balign 16
    .global og_lit2
og_lit2:
    mov     w17, w8
    ldr     w8, [x9, w8, sxtw #2]
    cmp     w17, #3
    b.ne    1f
    cmp     w8, #4
    b.ne    1f
    OG_PRED 1f
    mov     w8, wzr
1:  b       EXT_LIT2_RET            /* 0x40EF3E08 */

    /* D-H10a: AF class + early og_kind sync from effective props (x19 = lv_state) */
    .balign 16
    .global og_cls1_4
og_cls1_4:
    mov     w17, w8
    LDX     x16, MOVIE_WORK
    ldr     w16, [x16]
    cbnz    w16, 3f
    mov     w15, wzr
    ldr     w16, [x19]              /* mode 1 == movie */
    cmp     w16, #1
    b.ne    2f
    /* Compute eff og_kind into w15 using only w15/x16 */
    LDX     x16, P1F1E
    ldr     w15, [x16, #0x3d8]      /* eff_ft */
    cmp     w15, #6
    b.eq    .Lcls1_ft6
    cmp     w15, #5
    b.ne    .Lcls1_zero
    VH_RO   x16
    ldrb    w15, [x16, #(ZF_VH_OFF_ALIVE + ZF_MOD_PRAW)]
    cbz     w15, .Lcls1_zero
    LDX     x16, P1F1E
    ldr     w15, [x16]
    cmp     w15, #5
    b.eq    .Lcls1_zero
    LDX     x16, E54SLOT
    ldr     w15, [x16]
    cmp     w15, #3
    mov     w15, #3
    csel    w15, w15, wzr, eq
    b       .Lcls1_apply
.Lcls1_ft6:
    VH_RO   x16
    ldrb    w15, [x16, #(ZF_VH_OFF_ALIVE + ZF_MOD_NRAW)]
    cbz     w15, .Lcls1_zero
    LDX     x16, P1F1E
    ldr     w15, [x16]
    cmp     w15, #5
    b.eq    .Lcls1_zero
    LDX     x16, E53SLOT
    ldr     w15, [x16]
    cmp     w15, #3
    b.ne    4f
    mov     w15, #3
    b       .Lcls1_apply
4:  cmp     w15, #2
    mov     w15, #6
    csel    w15, w15, wzr, eq
    b       .Lcls1_apply
.Lcls1_zero:
    mov     w15, wzr
.Lcls1_apply:
    /* REC-1': if [x19+4]!=0 or [x19+0x14]!=0, keep non-zero og_kind when eff props are OG */
    ldr     w16, [x19, #4]
    cbnz    w16, 5f
    ldrb    w16, [x19, #0x14]
    cbz     w16, 2f
5:  cbnz    w15, 3f                 /* eff props OG -> keep existing og_kind */
2:  VH_RO   x16
    ldr     x16, [x16, #ZF_VH_OFF_RW_PA]
    cbz     x16, 3f
    str     w15, [x16, #ZF_VH_OFF_OG_KIND]
    dc      cvau, x16
    dsb     ish
3:  ldr     w8, [x9, w17, sxtw #2]
    cmp     w17, #2
    b.ne    1f
    OG_PRED 1f
    mov     w8, wzr
1:  b       EXT_CLS1_RET            /* 0x40EED604 */

    .balign 16
    .global og_cls2_af
og_cls2_af:
    ldr     w8, [x8, w9, sxtw #2]
    cmp     w9, #2
    b.ne    1f
    OG_PRED 1f
    mov     w8, wzr
1:  b       EXT_CLS2_AF_RET         /* 0x40EF9CA4 */

    .balign 16
    .global og_af_grid
og_af_grid:
    stp     x29, x30, [sp, #-0x60]!
    mov     x29, sp
    stp     x19, x20, [sp, #0x10]
    mov     x19, x0
    mov     x20, x1
    ldr     w16, [x0, #0x0c]
    cmp     w16, #4
    b.ne    8f
    ldr     w16, [x0]
    and     w16, w16, #0xfffffffe
    cmp     w16, #0x0c
    b.ne    4f
    ldr     w16, [x0, #8]
    sub     w16, w16, #1
    cmp     w16, #0x4b
    b.hi    4f
    LDX     x17, AF_KIND_TBL
    ldr     x16, [x17, w16, sxtw #3]
    cmp     x16, #8
    b.hi    8f
4:  OG_PRED 8f
    ldp     x16, x17, [x19]
    stp     x16, x17, [sp, #0x20]
    ldr     x16, [x19, #0x10]
    str     x16, [sp, #0x30]
    ldr     w16, [x19, #0x18]
    str     w16, [sp, #0x38]
    str     wzr, [sp, #0x2c]
    add     x0, sp, #0x20
    add     x1, sp, #0x40
    bl      EXT_GRID_FN             /* 0x40F07DA8 */
    ldp     x16, x17, [sp, #0x40]
    orr     x16, x16, x17
    ldr     x17, [sp, #0x50]
    orr     x16, x16, x17
    ldr     w17, [sp, #0x58]
    orr     x16, x16, x17
    cbz     x16, 8f
    add     x0, sp, #0x20
    mov     x1, x20
    bl      EXT_GRID_FN
    b       9f
8:  mov     x0, x19
    mov     x1, x20
    bl      EXT_GRID_FN
9:  ldp     x19, x20, [sp, #0x10]
    ldp     x29, x30, [sp], #0x60
    ret

/* ============================================================================
 * 9. Recording / TENC / Classifiers / NCTG / NRMT / Proxy SPS
 * ============================================================================ */
    /* FIX6-R79 @ 0x4071F6E8: accept (size 3, S.type in {5,6}, og_kind==3) and (size 2, S.type==6, og_kind==6) */
    .balign 16
    .global og_r79
og_r79:
    ldr     w8, [x28, #0x14]
    cmp     w8, #7
    b.eq    2f
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cmp     w8, #3
    b.ne    3f
    cmp     w9, #3
    b.ne    1f
    ldr     w9, [x21, #0x20]
    sub     w9, w9, #5
    cmp     w9, #1
    b.ls    2f                      /* S.type in {5, 6} */
    b       1f
3:  cmp     w8, #2
    b.ne    1f
    cmp     w9, #6
    b.ne    1f
    ldr     w9, [x21, #0x20]
    cmp     w9, #6
    b.eq    2f
1:  b       EXT_UIREC_FAIL          /* 0x4071F9BC */
2:  b       EXT_UIREC_OK            /* 0x4071F750 */

    /* FIX4-REC2 @ 0x40D221EC: re-latch og_kind right before MOVIE_WORK := 1 */
    .balign 16
    .global og_rec_latch
og_rec_latch:
    LDX     x9, MOVPAR
    ldr     w10, [x9, #0x6c]        /* 1 = ProRes RAW, 2 = N-RAW */
    LDX     x9, P1F1E
    cmp     w10, #2
    b.eq    .Lrl_nraw
    cmp     w10, #1
    b.ne    .Lrl_done
    ldr     w10, [x9, #0x3d8]
    cmp     w10, #5
    b.ne    .Lrl_done
    ldr     w10, [x9]
    cmp     w10, #3
    b.ne    .Lrl_done
    LDX     x9, E54SLOT
    ldr     w10, [x9]
    cmp     w10, #3
    b.ne    .Lrl_done
    mov     w10, #3
    b       .Lrl_store
.Lrl_nraw:
    ldr     w10, [x9, #0x3d8]
    cmp     w10, #6
    b.ne    .Lrl_done
    ldr     w10, [x9]
    cmp     w10, #3
    b.eq    .Lrl_store              /* w10 == 3 */
    cmp     w10, #2
    b.ne    .Lrl_done
    mov     w10, #6
.Lrl_store:
    VH_RO   x9
    ldr     x9, [x9, #ZF_VH_OFF_RW_PA]
    cbz     x9, .Lrl_done
    str     w10, [x9, #ZF_VH_OFF_OG_KIND]
    dc      cvau, x9
    dsb     ish
.Lrl_done:
    str     w19, [x22]
    b       EXT_REC_RET             /* 0x40D221F0 */

    /* FIX5-R1b @ 0x40D1F744 (BL): pre-check abort reason 0x1000 instead of 0x4000 on OG */
    .balign 16
    .global og_d06
og_d06:
    mov     w1, #0x4000
    VH_RO   x9
    ldr     w10, [x9, #ZF_VH_OFF_OG_KIND]
    cbz     w10, 1f
    mov     w1, #0x1000
1:  ret

    /* FIX2-F3 @ 0x40D26218: N-RAW buffer-headroom guard maps group 4 (4K OG) -> group 1 */
    .balign 16
    .global og_hdrm
og_hdrm:
    ldr     w10, [x21, #0x60]
    cmp     w10, #4
    b.ne    1f
    mov     w10, #1
1:  b       EXT_HDRM_RET            /* 0x40D2621C */

    /* C-TENCSEL @ 0x40712D4C: 2688 -> slot 9, 3402 / 4032 -> slot 6 (0x40712D50) */
    .balign 16
    .global og_tenc_slot_select
og_tenc_slot_select:
    cmp     w8, #2688
    b.ne    1f
    mov     w8, #9
    b       EXT_TENC_SLOT9          /* 0x40712DCC */
1:  cmp     w8, #3402
    b.eq    2f
    cmp     w8, #4032
    b.eq    2f
    b       EXT_TENC_NEXT           /* 0x40712DC8 */
2:  b       EXT_TENC_3402           /* 0x40712D50: mov w8,#6; b 0x40712DCC */

    /* Dynamic TENC slot 6..9 Producers / Reverse / HW / Stride-Lines (6K 16:9 + 6K OG simultaneous!) */
    .balign 16
    .global cave_tenc_p1_h6         /* B from 0x40CFD9BC (x10 already 6060) */
cave_tenc_p1_h6:
    VH_RO   x11
    ldr     w11, [x11, #ZF_VH_OFF_OG_KIND]
    cmp     w11, #6
    mov     w11, #4040
    mov     w12, #3410
    csel    w11, w11, w12, eq
    b       EXT_TENC_P1_CONT        /* 0x40CFD9C0 */

    .balign 16
    .global cave_tenc_p2_s6         /* B from 0x40CFA6C8 */
cave_tenc_p2_s6:
    VH_RO   x8
    ldr     w8, [x8, #ZF_VH_OFF_OG_KIND]
    cmp     w8, #6
    mov     w8, #4040
    mov     w9, #3410
    csel    w8, w8, w9, eq
    mov     w9, #6060
    b       EXT_TENC_P2_CONT        /* 0x40CFA6F4 */

    .balign 16
    .global cave_tenc_rev_s6        /* B from 0x40D059FC (w0 == 6060 verified) */
cave_tenc_rev_s6:
    mov     w8, #3410
    cmp     w1, w8
    b.eq    1f
    mov     w8, #4040
    cmp     w1, w8
    b.eq    1f
    b       EXT_TENC_REV_NEXT       /* 0x40D05A10 */
1:  b       EXT_TENC_REV_HIT        /* 0x40D05A08: mov w0,#6; ret */

    .balign 16
    .global cave_tenc_hw_s6         /* B from 0x40CB4090 (w10=6060, x11=jt target) */
cave_tenc_hw_s6:
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cmp     w9, #6
    mov     w9, #4040
    mov     w12, #3410
    csel    w9, w9, w12, eq
    br      x11

    .balign 16
    .global cave_tenc_stride_lines  /* B from 0x40CFDC90 (w8 = slot - 6 in 0..3) */
cave_tenc_stride_lines:
    cbnz    w8, 1f
    mov     w9, #9104               /* slot 6 stride */
    VH_RO   x10
    ldr     w10, [x10, #ZF_VH_OFF_OG_KIND]
    cmp     w10, #6
    mov     w8, #4040
    mov     w10, #3410
    csel    w8, w8, w10, eq
    b       EXT_TENC_STRIDE_MUL     /* 0x40CFDCC4: mul w8, w8, w9 */
1:  cmp     w8, #1
    b.ne    2f
    mov     w9, #6000               /* slot 7 DX */
    mov     w8, #2248
    b       EXT_TENC_STRIDE_MUL
2:  mov     w9, #6064               /* slot 8 FX (w8==2) or slot 9 4K OG (w8==3) */
    cmp     w8, #2
    mov     w8, #2276
    mov     w10, #2692
    csel    w8, w8, w10, eq
    b       EXT_TENC_STRIDE_MUL

    /* C-P07-REC @ 0x406CDDD8: recorder height validator */
    .balign 16
    .global og_rec_validate
og_rec_validate:
    cmp     w9, #4032
    b.ne    1f
    mov     w9, wzr                 /* size_grp 0 (6K) */
    b       EXT_REC_VAL_HIT         /* 0x406CDE90 */
1:  cmp     w9, #2688
    b.ne    2f
    mov     w9, #4                  /* size_grp 4 (4K OG) */
    b       EXT_REC_VAL_HIT
2:  cmp     w9, #0x8c0              /* DX 2240 */
    b       EXT_REC_VAL_RET         /* 0x406CDDDC */

    /* P-07 @ 0x407EA1B4: Type-4 RAW 64-px pitch alignment */
    .balign 16
    .global cave_raw_pitch
cave_raw_pitch:
    ldrh    w9, [x19, #0x3c]
    str     wzr, [sp, #0x104]
    add     w10, w9, #0x3f
    and     w10, w10, #0xffc0
    b       EXT_RAW_PITCH_CONT      /* 0x407EA1C0 */

    /* P-08b @ 0x407ADE20 (6048 x 3402|4032) & C-P09 @ 0x407ADE40 (4032 x 2268|2688) */
    .balign 16
    .global og_cls2_6k
og_cls2_6k:
    cmp     w8, #3402
    b.eq    1f
    cmp     w8, #4032
    b.eq    1f
    b       EXT_CLS2_6K_NE          /* 0x407ADE2C */
1:  b       EXT_CLS2_6K_EQ          /* 0x407ADD8C */

    .balign 16
    .global og_cls2_4k
og_cls2_4k:
    cmp     w9, #2268
    b.eq    1f
    cmp     w9, #2688
    b.eq    1f
    b       EXT_CLS2_4K_NE          /* 0x407ADE48 */
1:  b       EXT_CLS2_4K_EQ          /* 0x407ADD48 */

    /* P-10 @ 0x40D21EC8: .NEV active-area crop margin */
    .balign 16
    .global cave_nev_crop_margin
cave_nev_crop_margin:
    mov     w12, #4040
    cmp     w10, w12
    b.ne    .Lnev_crop_6_4
    mov     w12, #2276
    cmp     w11, w12
    b.eq    .Lnev_crop_4_4
    mov     w12, #2692
    cmp     w11, w12
    b.ne    .Lnev_crop_6_4
    movz    w10, #4
    movk    w10, #2, lsl #16
    b       .Lnev_crop_dup
.Lnev_crop_4_4:
    movz    w10, #4
    movk    w10, #4, lsl #16
    b       .Lnev_crop_dup
.Lnev_crop_6_4:
    movz    w10, #6
    movk    w10, #4, lsl #16
.Lnev_crop_dup:
    orr     x10, x10, x10, lsl #32
    mov     x11, x8
    b       EXT_NEV_CROP_CONT       /* 0x40D21EE0 */

    /* D-NRMTCROP @ 0x4106FB70: NRMT 0x0190000b per-frame crop margins */
    .balign 16
    .global og_nrmt_crop
og_nrmt_crop:
    ldr     w8, [x0, #0x360]
    mov     w9, #6
    mov     w10, #4
    cmp     w8, #4
    b.ne    1f
    mov     w9, #4
    b       2f
1:  cmp     w8, #3
    b.ne    2f
    mov     w9, #4
    mov     w10, #2
2:  strb    wzr, [x1]
    strb    w9,  [x1, #1]
    strb    w9,  [x1, #2]
    strb    w10, [x1, #3]
    strb    w10, [x1, #4]
    mov     w0, #5
    ret

    /* D-0045 @ 0x410707A8 (replaces XIP 0x43EA7500/7520 load + 0x410707DC) */
    .balign 16
    .global og_0045
og_0045:
    ldr     w10, [x0, #0x360]       /* size 2..6 */
    cmp     w10, #2
    b.eq    .L0045_6k_og
    cmp     w10, #3
    b.eq    .L0045_4k_og
    cmp     w10, #4
    b.eq    .L0045_4k_fx
    cmp     w10, #5
    b.eq    .L0045_4k_dx
    cmp     w10, #6
    b.eq    .L0045_6k_169
    mov     w10, #6
    mov     w12, #4
    mov     w9, wzr
    mov     w8, wzr
    b       .L0045_emit
.L0045_6k_og:
    mov     w10, #6
    mov     w12, #4
    movz    w9, #6048
    movz    w8, #4032
    b       .L0045_emit
.L0045_4k_og:
    mov     w10, #4
    mov     w12, #2
    movz    w9, #4032
    movz    w8, #2688
    b       .L0045_emit
.L0045_4k_fx:
    mov     w10, #4
    mov     w12, #4
    movz    w9, #4032
    movz    w8, #2268
    b       .L0045_emit
.L0045_4k_dx:
    mov     w10, #6
    mov     w12, #4
    movz    w9, #3984
    movz    w8, #2240
    b       .L0045_emit
.L0045_6k_169:
    mov     w10, #6
    mov     w12, #4
    movz    w9, #6048
    movz    w8, #3402
.L0045_emit:
    strb    w10, [x1, #8]
    strb    wzr, [x1, #9]
    strb    w12, [x1, #0x0a]
    strb    wzr, [x1, #0x0b]
    strb    w9,  [x1, #0x0c]
    lsr     w9,  w9, #8
    strb    w9,  [x1, #0x0d]
    strb    w8,  [x1, #0x0e]
    lsr     w8,  w8, #8
    strb    w8,  [x1, #0x0f]
    mov     w0, #0x10
    ret

    /* P-12h @ 0x4106FC00: NRMT 0x01900011 IMX410 SDR/N-Log white-clip curve */
    .balign 16
    .global cave_nrmt_01900011
cave_nrmt_01900011:
    strb    wzr, [x1]
    ldr     w8, [x0, #0x3ac]
    cbz     w8, .Lnrmt11_sdr
    cmp     w8, #2
    b.eq    .Lnrmt11_nlog
    mov     w0, #1
    ret
.Lnrmt11_sdr:
    adr     x8, raw_nrmt_01900011_84
    b       .Lnrmt11_store
.Lnrmt11_nlog:
    stp     x19, x20, [sp, #-32]!
    str     x30, [sp, #16]
    mov     x19, x1
    mov     x20, x0
    ldr     w8, [x20, #0x1bf8]
    ldr     w9, [x20, #0x1bf4]
    bfi     x9, x8, #32, #32
    str     x9, [sp]
    mov     x0, sp
    bl      EXT_NRMT_ISO_CHK        /* 0x40C7937C */
    tbz     w0, #0, 1f
    movz    x3, #0x7672
    movk    x3, #0x43ea, lsl #16
    mov     w0, #0x1f0d
    mov     w4, #0x199
    mov     x1, sp
    mov     w2, #8
    bl      EXT_NRMT_LOG_ERR        /* 0x40FD94B4 */
    b       2f
1:  mov     x8, #0x7800000000
    mov     w9, #0x18
    orr     x8, x9, x8
    str     x8, [sp]
2:  mov     w0, #12
    mov     x1, sp
    bl      EXT_NRMT_ISO_SCALE      /* 0x40C79398 */
    ldr     w0, [sp, #4]
    mov     x8, #0
    cmp     w0, #0x5f
    b.gt    3f
    mov     x8, #1
    cmp     w0, #0x5b
    b.gt    3f
    mov     x8, #2
    cmp     w0, #0x57
    b.gt    3f
    mov     x8, #3
    cmp     w0, #0x53
    b.gt    3f
    mov     x8, #4
    cmp     w0, #0x4f
    b.gt    3f
    mov     x8, #5
    cmp     w0, #0x4b
    cinc    x8, x8, le
3:  adr     x9, raw_nrmt_01900011_84
    add     x9, x9, #0x2a
    mov     w10, #6
    madd    x8, x8, x10, x9
    mov     x1, x19
    ldr     x30, [sp, #16]
    ldp     x19, x20, [sp], #32
.Lnrmt11_store:
    ldrh    w9,  [x8]
    ldrh    w10, [x8, #2]
    ldrh    w11, [x8, #4]
    lsr     w12, w9, #8
    strb    w12, [x1, #1]
    strb    w9,  [x1, #2]
    lsr     w12, w10, #8
    strb    w12, [x1, #3]
    strb    w10, [x1, #4]
    lsr     w12, w11, #8
    strb    w12, [x1, #5]
    strb    w11, [x1, #6]
    mov     w0, #7
    ret

    /* NCTG W/H mode-2 guard (0x406D14A4 / 0x406D1524): UHD 3840x2160 vs N-RAW 6K OG 6048x4032 */
    .balign 16
    .global cave_nctg_w2
cave_nctg_w2:
    ldr     w8, [x0, #0x24]
    cmp     w8, #4
    movz    w8, #6048
    movz    w9, #3840
    csel    w8, w8, w9, eq
    b       EXT_NCTG_W_RET          /* 0x406D1474 */

    .balign 16
    .global cave_nctg_h2
cave_nctg_h2:
    ldr     w8, [x0, #0x24]
    cmp     w8, #4
    movz    w8, #4032
    movz    w9, #2160
    csel    w8, w8, w9, eq
    b       EXT_NCTG_H_RET          /* 0x406D14F4 */

    .balign 16
cave_nctg_desc21_m2:
    ldr     w8, [x0, #0x24]
    cmp     w8, #4
    b.ne    1f
    b       EXT_NCTG_D21_RAW        /* 0x406D17B4 (ret 0) */
1:  b       EXT_NCTG_D21_UHD        /* 0x406D17E0 */

    .balign 16
og_nctg_proxy_mode2:
    VH_RO   x8
    ldr     w8, [x8, #ZF_VH_OFF_OG_KIND]
    cmp     w8, #6
    b.eq    1f
    b       EXT_NCTG_PROXY_UHD      /* 0x406D19E0 */
1:  movz    w8, #6048
    movz    w9, #4032
    b       EXT_NCTG_PROXY_RET      /* 0x406D1A14 */

    .balign 16
og_nctg_proxy_mode3:
    movz    w8, #4032
    movz    w9, #2688
    b       EXT_NCTG_PROXY_RET      /* 0x406D1A14 */

    /* NCTG crop fn @ .data 0x0A02979C10: stamp 6064x4040 only when og_kind!=0 && mode in {2,3} */
    .balign 16
    .global og_nctg_crop
og_nctg_crop:
    stp     x0, x1, [sp, #-32]!
    str     x30, [sp, #16]
    bl      EXT_NCTG_CROP_STOCK     /* 0x406D2260 */
    mov     w2, w0
    ldp     x3, x1, [sp]
    cmp     w2, #1
    b.ne    1f
    ldrb    w8, [x3, #0xec]
    cbnz    w8, 1f
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cbz     w9, 1f
    ldr     w8, [x3, #0x0c]
    sub     w8, w8, #2
    cmp     w8, #1                  /* mode 2 (6K OG) or mode 3 (4K OG) */
    b.hi    1f
    add     x4, x1, #0x342
    mov     w8, #11
    strh    w8, [x4]
    movz    w8, #6064
    strh    w8, [x4, #2]
    strh    w8, [x4, #6]
    movz    w8, #4040
    strh    w8, [x4, #4]
    strh    w8, [x4, #8]
    strh    wzr, [x4, #0x0a]
    strh    wzr, [x4, #0x0c]
1:  mov     w0, w2
    ldr     x30, [sp, #16]
    add     sp, sp, #32
    ret

    /* Proxy SPS 27:32 SAR @ 0x403510A4 / 0x403525B4 */
    .balign 16
    .global og_proxy_sps
og_proxy_sps:
    cmp     w2, #24
    b.ne    1f
    ldr     w8, [x0]
    sub     w8, w8, #1
    cmp     w8, #1
    b.hi    1f
    ldr     w8, [x0, #0x518]
    movz    w9, #1920
    cmp     w8, w9
    b.ne    1f
    ldr     w8, [x0, #0x51c]
    movz    w9, #1080
    cmp     w8, w9
    b.ne    1f
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]
    cbz     w9, 1f
    adr     x1, og_sps_repl
1:  b       EXT_SPS_WRITER          /* 0x40CF026C */

    /* 0x233E deriver arms for size 2 (6K OG when ft==6) & size 3 (4K OG when ft in {5,6}) */
    .balign 16
cave_233e_s2:
    cmp     w20, #6
    b.ne    1f
    b       EXT_233E_S6             /* 0x406A9644: N-RAW 6K arm */
1:  b       EXT_233E_S2_STOCK       /* 0x406A95A0: UHD arm */

    .balign 16
cave_233e_s3:
    cmp     w20, #5
    b.ne    3f
    b       EXT_233E_S4_STOCK       /* 0x406A95E4: ProRes RAW 4K FX arm */
3:  cmp     w20, #6
    b.ne    1f
    sub     w9, w22, #6
    cmp     w9, #3
    b.hs    2f
    lsl     w9, w9, #1
    add     w9, w9, #0x1f
    cmp     w8, #1
    cinc    w27, w9, ne
2:  b       EXT_233E_RET            /* 0x406A9858 */
1:  sub     w8, w22, #6
    add     w9, w22, #4
    cmp     w8, #3
    csel    w27, w9, w27, lo
    b       EXT_233E_RET

/* ============================================================================
 * 10. Slice-B2 Playback (og_file for BOTH ft=5 & ft=6 + ZfVidHub Callbacks)
 * ============================================================================ */
    /* og_file(w0 = media_id) -> w0 = 6 (6K OG), 4 (4K OG), or 0 */
    .balign 16
    .global og_file
og_file:
    stp     x29, x30, [sp, #-0x30]!
    mov     x29, sp
    stp     xzr, xzr, [sp, #0x10]
    str     wzr, [sp, #0x20]
    add     x1, sp, #0x10
    add     x2, sp, #0x18
    bl      EXT_PB_LOOKUP           /* 0x407E3E24 */
    tbz     w0, #0, 2f
    ldr     x8, [sp, #0x18]
    cbz     x8, 2f
    ldr     w10, [x8, #4]
    ubfx    w10, w10, #20, #3       /* file kind: 5 = ProRes RAW, 6 = N-RAW */
    sub     w10, w10, #5
    cmp     w10, #1
    b.hi    2f
    ldrh    w10, [x8, #0x0c]
    ldrh    w11, [x8, #0x0e]
    mov     w12, #6048
    cmp     w10, w12
    b.ne    1f
    mov     w12, #4032
    cmp     w11, w12
    b.ne    2f
    mov     w9, #6
    str     w9, [sp, #0x20]
    b       2f
1:  mov     w12, #4032
    cmp     w10, w12
    b.ne    2f
    mov     w12, #2688
    cmp     w11, w12
    b.ne    2f
    mov     w9, #4
    str     w9, [sp, #0x20]
2:  ldr     x0, [sp, #0x10]
    cbz     x0, 3f
    bl      EXT_PB_RELEASE          /* 0x408696A0 */
3:  ldr     w0, [sp, #0x20]
    ldp     x29, x30, [sp], #0x30
    ret

    /* Registered at hub->hdr.og_pb_fit_fn; tails to zf_vh_stock_pb_fit */
    .balign 16
    .global og_pb_fit_cb
og_pb_fit_cb:
    cbnz    w2, 9f
    cbz     w1, 9f
    lsl     w8, w0, #1
    add     w9, w1, w1, lsl #1
    subs    w8, w8, w9
    cneg    w8, w8, mi
    cmp     w8, #4
    b.hi    .Lfit_proxy
    mov     w2, #1
    b       9f
.Lfit_proxy:
    cmp     w0, #1920
    b.ne    9f
    cmp     w1, #1080
    b.ne    9f
    stp     x29, x30, [sp, #-0x40]!
    mov     x29, sp
    stp     x0, x1, [sp, #0x10]
    stp     x2, x3, [sp, #0x20]
    str     x4,     [sp, #0x30]
    LDX     x8, PB_CUR_REC
    ldr     w0, [x8]
    bl      og_file
    mov     w8, w0
    ldp     x0, x1, [sp, #0x10]
    ldp     x2, x3, [sp, #0x20]
    ldr     x4,     [sp, #0x30]
    ldp     x29, x30, [sp], #0x40
    cbz     w8, 9f
    mov     w0, #3
    mov     w1, #2
    mov     w2, #1
9:  b       EXT_VH_STOCK_PB_FIT     /* zf_vh_stock_pb_fit @ 0x4128EC60 */

    /* Registered at hub->hdr.og_pb_prev_fn; mutates req in-place and returns to ZfVidHub */
    .balign 16
    .global og_pb_prev_cb
og_pb_prev_cb:
    stp     x29, x30, [sp, #-0x30]!
    mov     x29, sp
    stp     x0, x1, [sp, #0x10]
    cbz     x0, 9f
    cbz     x1, 9f
    ldr     w8, [x0, #0x50]
    cbnz    w8, 9f
    ldr     w8, [x0, #0x34]
    cmp     w8, #2
    b.ne    3f
    ldr     w9, [x0, #0x3c]
    mov     w10, #1024
    movk    w10, #682, lsl #16
    cmp     w9, w10
    b.ne    9f
    ldrh    w9, [x0, #0x30]
    cbnz    w9, 9f
    ldrh    w9, [x0, #0x40]
    cmp     w9, #1024
    b.ne    9f
    mov     w11, #1920
    movk    w11, #1080, lsl #16
    b       5f
3:  cmp     w8, #8
    b.ne    9f
    ldrb    w9, [x0, #0x48]
    cmp     w9, #1
    b.ne    9f
    ldrh    w9, [x0, #0x4a]
    cmp     w9, #8
    b.ne    9f
    ldrh    w9, [x0, #0x40]
    ldrh    w10, [x0, #0x42]
    cbz     w9, 9f
    cbz     w10, 9f
    lsl     w9, w9, #1
    add     w10, w10, w10, lsl #1
    sub     w9, w9, w10
    add     w9, w9, #2
    cmp     w9, #4
    b.hi    9f
    mov     w11, #640
    movk    w11, #360, lsl #16
5:  ldr     w9, [x1, #0x58]
    cbnz    w9, 9f
    ldr     w9, [x1, #0x60]
    cbnz    w9, 9f
    ldr     w9, [x1, #0x64]
    cmp     w9, w11
    b.ne    9f
    ldr     w9, [x1, #0x68]
    cmp     w9, w11
    b.ne    9f
    str     w8, [sp, #0x20]
    ldr     w0, [x1]
    bl      og_file
    cbz     w0, 9f
    ldr     x0, [sp, #0x10]
    ldr     w8, [sp, #0x20]
    cmp     w8, #2
    b.ne    6f
    str     wzr, [x0, #0x30]
    mov     w9, #1024
    movk    w9, #682, lsl #16
    str     w9, [x0, #0x40]
    b       9f
6:  strb    wzr, [x0, #0x48]
9:  ldp     x29, x30, [sp], #0x30
    ret

    .balign 16
    .global cave_pb_class
cave_pb_class:
    and     w9, w1, #0xffff
    and     w8, w0, #0xffff
    mov     w10, #6048
    cmp     w8, w10
    b.ne    1f
    mov     w10, #4032
    cmp     w9, w10
    b.eq    6f
1:  mov     w10, #6060
    cmp     w8, w10
    b.ne    2f
    mov     w10, #4040
    cmp     w9, w10
    b.eq    6f
2:  mov     w10, #4032
    cmp     w8, w10
    b.ne    3f
    mov     w10, #2688
    cmp     w9, w10
    b.eq    4f
3:  mov     w10, #4040
    cmp     w8, w10
    b.ne    7f
    mov     w10, #2692
    cmp     w9, w10
    b.eq    4f
7:  cmp     w9, #0x8c0
    mov     w9, #0xf90
    ccmp    w8, w9, #0, eq
    mov     w8, #5
    csinc   w0, w8, wzr, eq
    ret
6:  mov     w0, #6
    ret
4:  mov     w0, #4
    ret

    .balign 16
    .global cave_pb_carve
cave_pb_carve:
    ldrh    w9,  [sp, #0x30]
    ldrh    w10, [sp, #0x36]
    mul     w9, w9, w10
    add     w9, w9, #0xfff
    and     w9, w9, #0xfffff000
    cmp     w9, w27
    b.ls    3f
    stp     x29, x30, [sp, #-0x40]!
    mov     x29, sp
    stp     x0, x1, [sp, #0x10]
    stp     x2, x9, [sp, #0x20]
    ldr     w8, [x25, #0x48]
    add     w8, w8, #4
    madd    w2, w8, w9, w23
    str     w2, [sp, #0x30]
    bl      EXT_PB_ALLOC            /* 0x410173B8 */
    cbz     x0, 1f
    ldr     x8, [x0, #8]
    ldr     w8, [x8, #8]
    ldr     w9, [sp, #0x30]
    cmp     w8, w9
    b.lo    4f
    ldr     x9, [sp, #0x28]
    mov     w27, w9
    b       2f
1:  ldp     x0, x1, [sp, #0x10]
    ldr     x2, [sp, #0x20]
    bl      EXT_PB_ALLOC
    cbz     x0, 2f
4:  ldrh    w9, [sp, #0x70]
    udiv    w10, w27, w9
    and     w10, w10, #0xfffe
    strh    w10, [sp, #0x76]
    strh    w10, [sp, #0x7a]
2:  ldp     x29, x30, [sp], #0x40
    ret
3:  b       EXT_PB_ALLOC

    .balign 16
    .global cave_pb_cls
cave_pb_cls:
    stp     x29, x30, [sp, #-0x20]!
    mov     x29, sp
    str     x0, [sp, #0x10]
    bl      EXT_PB_CLASS            /* 0x407A4F80 */
    b       .Lcls_post

    .balign 16
    .global cave_pb_cls_t
cave_pb_cls_t:
    stp     x29, x30, [sp, #-0x20]!
    mov     x29, sp
    str     x0, [sp, #0x10]
    bl      EXT_PB_CLASS_T          /* 0x407A500C */
.Lcls_post:
    cmp     w0, #1
    b.ne    9f
    str     x0, [sp, #0x18]
    ldr     x8, [sp, #0x10]
    cbz     x8, 8f
    ldr     w0, [x8]
    bl      og_file
    cbz     w0, 8f
    mov     x0, xzr
    b       9f
8:  ldr     x0, [sp, #0x18]
9:  ldp     x29, x30, [sp], #0x20
    ret

/* ============================================================================
 * 11. MovieOptionInfo Proxy Guard, Partial-Delete Fix, 512-Chunk & ft=5/6 Sanitizer
 * ============================================================================ */
    .balign 16
    .global cave_movie_opt_proxy_guard
cave_movie_opt_proxy_guard:
    sub     sp, sp, #32
    str     x30, [sp, #16]
    LDX     x8, COMPAT_STATUS
    ldr     w8, [x8]
    cbnz    w8, .Lpguard_tail

    mov     w0, w19
    bl      EXT_MFS_GET_EXT         /* 0x4087B970 */
    sub     w8, w0, #5
    cmp     w8, #1
    b.hi    .Lpguard_mp4

    ldr     w8, [x20, #4]
    ubfx    w8, w8, #20, #3
    sub     w8, w8, #5
    cmp     w8, #1
    b.hi    .Lpguard_tail

    mov     w0, w19
    mov     w1, #7
    bl      EXT_MFS_SIBLING         /* 0x4087B948 */
    str     w0, [sp, #12]
    add     x0, sp, #12
    b       .Lpguard_exists

.Lpguard_mp4:
    cmp     w0, #7
    b.ne    .Lpguard_tail
    ldrb    w8, [x20, #6]
    tbz     w8, #7, .Lpguard_tail

    mov     w0, w19
    mov     w1, #5
    bl      EXT_MFS_SIBLING
    str     w0, [sp, #8]
    add     x0, sp, #8
    bl      EXT_MFS_EXISTS          /* 0x4086AE1C */
    tbnz    w0, #0, .Lpguard_tail

    mov     w0, w19
    mov     w1, #6
    bl      EXT_MFS_SIBLING
    str     w0, [sp, #4]
    add     x0, sp, #4

.Lpguard_exists:
    bl      EXT_MFS_EXISTS
    tbnz    w0, #0, .Lpguard_tail

    mov     x0, x20
    mov     w1, wzr
    bl      EXT_MOI_SET_PLAY        /* 0x406BAD70 */
    mov     x0, x20
    mov     w1, wzr
    bl      EXT_MOI_SET_PROXY       /* 0x406BB69C */

.Lpguard_tail:
    mov     x0, x20
    ldr     x30, [sp, #16]
    add     sp, sp, #32
    b       EXT_MOI_TAIL            /* 0x406BED04 */

    .balign 16
    .global cave_partial_delete_fix
cave_partial_delete_fix:
    sub     sp, sp, #32
    str     x30, [sp, #16]
    mov     w0, w22
    bl      EXT_MFS_GET_EXT
    sub     w8, w0, #5
    cmp     w8, #2
    b.hi    1f
    str     w0, [sp, #8]
    mov     x0, x19
    bl      EXT_MFS_GET_PRIMARY     /* 0x4087BDF0 */
    ldr     w8, [sp, #8]
    cmp     w8, w0
    add     x8, x20, #0x28
    csel    x0, x19, x8, lo
    bl      EXT_MFS_INVAL_SUMMARY   /* 0x4087C334 */
1:  add     x1, x20, #0x28
    ldr     x30, [sp, #16]
    add     sp, sp, #32
    ret

    .balign 16
    .global cave_dependent_entry
cave_dependent_entry:
    stp     x25, x24, [sp, #-64]!
    stp     x23, x22, [sp, #16]
    stp     x21, x20, [sp, #32]
    stp     x19, x30, [sp, #48]
    mov     w19, w2
    mov     x20, x1
    mov     x21, x0
    cbz     w19, 2f
    mov     w22, wzr
    orr     w24, wzr, #0x200
    mov     w23, #-1
    mov     w8, w19
1:  subs    w25, w8, #0x200
    add     x0, x21, w22, uxtw #2
    csel    w2, w8, w24, cc
    add     x1, x20, w22, uxtw #2
    bl      EXT_DEP_CHUNK_FN        /* 0x40FD9FC4 */
    cmn     w0, #1
    b.eq    3f
    add     w22, w22, #0x200
    mov     w8, w25
    cmp     w22, w19
    b.cc    1b
    b       4f
2:  mov     w0, wzr
    b       4f
3:  mov     w0, w23
4:  ldp     x19, x30, [sp, #48]
    ldp     x21, x20, [sp, #32]
    ldp     x23, x22, [sp, #16]
    ldp     x25, x24, [sp], #64
    ret

    /* Unified ft=5 (ProRes RAW) + ft=6 (N-RAW) Stale-NVRAM Sanitizer */
    .balign 16
cave_sanitize_ft5_ft6:
    stp     x19, x30, [sp, #-32]!
    stp     x20, x21, [sp, #16]
    cmp     w0, #5
    b.eq    .Lsan_ft5
    cmp     w0, #6
    b.ne    .Lsan_done

    /* ft == 6: E53 legal in {2,3,4,5,6} (when NRAW alive; else {4,5}), E55 legal in {6,7,8} */
    mov     w0, #0x0e53
    movk    w0, #0x0500, lsl #16
    bl      EXT_PROP_GET
    mov     w19, w0
    mov     w0, #0x0e55
    movk    w0, #0x0500, lsl #16
    bl      EXT_PROP_GET
    mov     w20, w0

    VH_RO   x21
    ldrb    w21, [x21, #(ZF_VH_OFF_ALIVE + ZF_MOD_NRAW)]
    cbz     w21, 1f
    sub     w8, w19, #2
    cmp     w8, #4                  /* 2..6 */
    b.ls    2f
    b       3f
1:  sub     w8, w19, #4
    cmp     w8, #1                  /* 4..5 */
    b.ls    2f
3:  mov     w0, #0x0e53
    movk    w0, #0x0500, lsl #16
    mov     w1, #4
    bl      cave_original_setter
2:  sub     w8, w20, #6
    cmp     w8, #2                  /* 6..8 */
    b.ls    .Lsan_done
    mov     w0, #0x0e55
    movk    w0, #0x0500, lsl #16
    mov     w1, #6
    bl      cave_original_setter
    b       .Lsan_done

.Lsan_ft5:
    /* ft == 5: E54 legal in {3,4,5} (when PRAW alive; else {4,5}), E56 legal in {6,7,8} */
    mov     w0, #0x0e54
    movk    w0, #0x0500, lsl #16
    bl      EXT_PROP_GET
    mov     w19, w0
    mov     w0, #0x0e56
    movk    w0, #0x0500, lsl #16
    bl      EXT_PROP_GET
    mov     w20, w0

    VH_RO   x21
    ldrb    w21, [x21, #(ZF_VH_OFF_ALIVE + ZF_MOD_PRAW)]
    cbz     w21, 1f
    sub     w8, w19, #3
    cmp     w8, #2                  /* 3..5 */
    b.ls    2f
    b       3f
1:  sub     w8, w19, #4
    cmp     w8, #1                  /* 4..5 */
    b.ls    2f
3:  mov     w0, #0x0e54
    movk    w0, #0x0500, lsl #16
    mov     w1, #4
    bl      cave_original_setter
2:  sub     w8, w20, #6
    cmp     w8, #2                  /* 6..8 */
    b.ls    .Lsan_done
    mov     w0, #0x0e56
    movk    w0, #0x0500, lsl #16
    mov     w1, #6
    bl      cave_original_setter

.Lsan_done:
    ldp     x20, x21, [sp, #16]
    ldp     x19, x30, [sp], #32
    ret

    .balign 16
    .global cave_property_entry
cave_property_entry:
    mov     w9, #0x0e07
    movk    w9, #0x0600, lsl #16
    cmp     w0, w9
    b.ne    cave_original_setter
    stp     x19, x30, [sp, #-32]!
    str     x20, [sp, #16]
    mov     w20, w1
    bl      cave_original_setter
    mov     w19, w0
    tbz     w19, #0, 1f
    sub     w8, w20, #5
    cmp     w8, #1
    b.hi    1f
    mov     w0, w20
    bl      cave_sanitize_ft5_ft6
1:  mov     w0, w19
    ldr     x20, [sp, #16]
    ldp     x19, x30, [sp], #32
    ret

    .balign 8
cave_original_setter:
    str     x22, [sp, #-48]!
    b       EXT_PROP_SET_CONT       /* 0x410A2060 */

    .balign 16
    .global cave_set_multi_entry
cave_set_multi_entry:
    stp     x19, x30, [sp, #-48]!
    stp     x20, x21, [sp, #16]
    stp     x22, x23, [sp, #32]
    mov     x19, x0
    mov     x20, x1
    mov     w21, w2
    bl      EXT_SET_MULTI_BODY      /* 0x410A23A0 */
    mov     w22, w0
    tbz     w22, #0, .Lsm_done
    cbz     x19, .Lsm_done
    cbz     x20, .Lsm_done
    cbz     w21, .Lsm_done
    mov     w23, wzr
    mov     w10, #0x0e07
    movk    w10, #0x0600, lsl #16
1:  ldr     w8, [x19, w23, uxtw #2]
    cmp     w8, w10
    b.ne    2f
    ldr     w0, [x20, w23, uxtw #2]
    sub     w9, w0, #5
    cmp     w9, #1
    b.hi    2f
    bl      cave_sanitize_ft5_ft6
    b       .Lsm_done
2:  add     w23, w23, #1
    cmp     w23, w21
    b.cc    1b
.Lsm_done:
    mov     w0, w22
    ldp     x22, x23, [sp, #32]
    ldp     x20, x21, [sp, #16]
    ldp     x19, x30, [sp], #48
    ret

    .global zf_raw_og_code_only_end
zf_raw_og_code_only_end:

/* ============================================================================
 * 12. Read-Only & Cloned Data Tables inside Slice 0B (ZF_RAW_OG_VA)
 * ============================================================================ */
    .balign 4
.Ltenc_ring_s9_vals:
    .word 0x40cb3b9c, 0x40cb3bcc, 0x40cb3b10, 0x40cb3c08, 0x40cb3c40, 0x40cb3b5c

    .balign 8
raw_fx_metadata_108:
    .hword 1920, 1080, 0, 0, 0, 0, 4032, 2268
    .hword 1920, 1080, 4, 10, 0, 0, 0, 0
    .hword 0, 0, 1920, 1080, 1920, 1080, 0, 0
    .hword 0, 0, 0, 0, 0, 0, 0, 0
    .hword 0, 0, 0, 0, 6064, 3432, 4040, 2288
    .hword 0, 0, 0, 0, 0, 0, 0, 0
    .hword 0, 0, 6064, 3432, 0, 0

    .balign 8
raw_dx_metadata_108:
    .hword 1920, 1080, 0, 0, 0, 0, 3984, 2240
    .hword 1920, 1080, 8, 8, 0, 0, 0, 0
    .hword 0, 0, 1920, 1080, 1920, 1080, 0, 0
    .hword 0, 0, 0, 0, 0, 0, 0, 0
    .hword 0, 0, 0, 0, 4000, 2256, 4000, 2256
    .hword 0, 0, 0, 0, 0, 0, 0, 0
    .hword 0, 0, 4000, 2256, 0, 0

    .balign 4
og_jt1_rec:
    .short 0x0001, 0x17b0, 0x0d00, 0x0003, 0x0099
    .short 0x000c, 0x000c, 0x000c, 0x0200, 0x0700

    .balign 4
og_sps_repl:
    .byte 0x67,0x64,0x00,0x2a,0xac,0xd3,0x01,0xe0
    .byte 0x08,0x9f,0x97,0xff,0x00,0x1b,0x00,0x20
    .byte 0x6e,0x02,0x02,0x02,0x0f,0x1c,0x31,0x96

    /* NRMT per-frame coded W, H, float-W tables indexed by (size - 2) for size = 2..6:
     *   [0] size=2 (6K OG):   6060 x 4040, 6060.0f (0x45BD6000)
     *   [1] size=3 (4K OG):   4040 x 2692, 4040.0f (0x457C8000)
     *   [2] size=4 (4.0K FX): 4040 x 2276, 4040.0f (0x457C8000)
     *   [3] size=5 (4.0K DX): 3996 x 2248, 3996.0f (0x4579C000)
     *   [4] size=6 (6K 16:9): 6060 x 3410, 6060.0f (0x45BD6000) */
    .balign 8
    .global raw_og_nrmt_w_tbl
raw_og_nrmt_w_tbl:
    .word 6060, 4040, 4040, 3996, 6060

    .balign 8
    .global raw_og_nrmt_h_tbl
raw_og_nrmt_h_tbl:
    .word 4040, 2692, 2276, 2248, 3410

    .balign 8
    .global raw_og_nrmt_f_tbl
raw_og_nrmt_f_tbl:
    .word 0x45bd6000, 0x457c8000, 0x457c8000, 0x4579c000, 0x45bd6000

    /* Movie size maps #1 (0x408277B0, 8 x {u16 H, u16 W, u32 code}) & #2 (0x40850DE4, 8 x {u32 (W<<16)|H, u32 code}) */
    .balign 8
    .global raw_og_size_map1
raw_og_size_map1:
    .hword 4032, 6048 ; .word 2     /* 6K 3:2 OG */
    .hword 3402, 6048 ; .word 6     /* 6K 16:9 */
    .hword 2688, 4032 ; .word 3     /* 4K 3:2 OG */
    .hword 2268, 4032 ; .word 4     /* 4.0K FX */
    .hword 2240, 3984 ; .word 5     /* 4.0K DX */
    .hword 2160, 3840 ; .word 2     /* UHD */
    .hword 1080, 1920 ; .word 1     /* FHD */
    .hword  720, 1280 ; .word 0     /* HD */

    .balign 8
    .global raw_og_ptp_size_map2
raw_og_ptp_size_map2:
    .word (6048 << 16) | 4032, 2
    .word (6048 << 16) | 3402, 6
    .word (4032 << 16) | 2688, 3
    .word (4032 << 16) | 2268, 4
    .word (3984 << 16) | 2240, 5
    .word (3840 << 16) | 2160, 2
    .word (1920 << 16) | 1080, 1
    .word (1280 << 16) |  720, 0

    /* Z5II Sensor, Backend & NRMT blobs (injected & SHA-verified by zf_vidhub_raw_og.py) */
    .balign 16
    .global raw_fx_aux_540
raw_fx_aux_540:         .zero 540

    .balign 16
    .global raw_fx_aux_tail16
raw_fx_aux_tail16:      .zero 16

    .balign 16
    .global raw_jt3_dx_376
raw_jt3_dx_376:         .zero 376

    .balign 16
    .global p5_dx_pr_376
p5_dx_pr_376:           .zero 376

    .balign 16
    .global raw_jt4_dx_56
raw_jt4_dx_56:          .zero 56

    .balign 16
    .global raw_backend_family3_484
raw_backend_family3_484:.zero 484

    .balign 16
    .global raw_nrmt_01900011_84
raw_nrmt_01900011_84:   .zero 84

    /* Runtime-cloned Zf tables (populated in DRAM by zf_raw_og_el1_init) */
    .balign 16
    .global p5_fx_pr_376
p5_fx_pr_376:           .zero 376

    .balign 16
    .global raw_og_tenc_ring_jts
raw_og_tenc_ring_jts:   .zero 288

    .balign 16
    .global raw_og_nctg_desc21_jt
raw_og_nctg_desc21_jt:  .zero 64

    .balign 16
    .global raw_og_nctg_desc22_jt
raw_og_nctg_desc22_jt:  .zero 64

    .balign 16
    .global raw_og_nctg_proxy_jt
raw_og_nctg_proxy_jt:   .zero 40

    .balign 16
    .global raw_og_233e_jt
raw_og_233e_jt:         .zero 56

    .balign 16
    .global r_tab0
r_tab0:                 .zero 0x580

    .balign 16
    .global r_tab1
r_tab1:                 .zero 0x580

    .balign 16
    .global zf_raw_og_end
zf_raw_og_end:
