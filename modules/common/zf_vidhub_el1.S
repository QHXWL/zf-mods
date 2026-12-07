/* zf_vidhub_el1.S - EL1 helper code inside ZfVidHub (linked at ZF_VIDHUB_VA + ZF_VH_OFF_CODE = 0x4128EB80).
 *
 * Strictly general-purpose registers only (NO FP/SIMD, CPACR_EL1 safe).
 * Provides:
 *   1. zf_vh_el1_clone_tables(uint64_t hub_rw_pa) -> uint64_t (0x5A465648 on success, 0 on bounds error)
 *      Invoked once via Fenestra FX_CALL_U64_8 during zf_vidhub_ensure(). Clones all 18 shared ROM
 *      tables into DRAM via hub_rw_pa, wires i_widgets[168..170] -> w_desc_ac/ad/ae -> w_step_ac/ad/ae,
 *      seeds stock 3-entry PTP 0xD0A0 tables, and cleans D-cache to PoU.
 *   2. zf_vh_pb_fit_entry     (hooked at 0x40714EF4: stp x23, x22, [sp, #-0x30]!)
 *   3. zf_vh_stock_pb_fit     (executes displaced prologue + branches to 0x40714EF8)
 *   4. zf_vh_pb_preview_entry (hooked at 0x407E94B8: sub sp, sp, #0x1f0)
 *   5. zf_vh_stock_pb_preview (executes displaced prologue + branches to 0x407E94BC)
 */

    .section .text, "ax", %progbits
    .balign 16

    .equ ZF_VIDHUB_VA,          0x4128c000
    .equ ZF_VIDHUB_MAGIC,       0x5a465648
    .equ ZF_VH_OFF_MAGIC,       0x0000
    .equ ZF_VH_OFF_VERSION,     0x0004
    .equ ZF_VH_OFF_RW_PA,       0x0008
    .equ ZF_VH_OFF_OG_PB_FIT,   0x0048
    .equ ZF_VH_OFF_DQ_PB_FIT,   0x0050
    .equ ZF_VH_OFF_OG_PB_PREV,  0x0058
    .equ ZF_VH_OFF_DQ_PB_PREV,  0x0060
    .equ ZF_VH_OFF_PTP_COUNT,   0x006c

    .equ ZF_VH_OFF_PTP_ENUM,    0x1b80
    .equ ZF_VH_OFF_PTP_MAP,     0x1ba0
    .equ ZF_VH_OFF_I_WIDGETS,   0x1c00
    .equ ZF_VH_OFF_W_DESC_AC,   0x2a40
    .equ ZF_VH_OFF_W_DESC_AD,   0x2a78
    .equ ZF_VH_OFF_W_DESC_AE,   0x2ab0
    .equ ZF_VH_OFF_W_STEP_AC,   0x2b00
    .equ ZF_VH_OFF_W_STEP_AD,   0x2b20
    .equ ZF_VH_OFF_W_STEP_AE,   0x2b40
    .equ ZF_VH_OFF_CODE,        0x2b80

/* ----------------------------------------------------------------------------
 * zf_vh_el1_clone_tables(uint64_t hub_rw_pa)
 * ---------------------------------------------------------------------------- */
    .global zf_vh_el1_clone_tables
    .type zf_vh_el1_clone_tables, %function
zf_vh_el1_clone_tables:
    /* Validate hub_rw_pa in [0x0A00000000, 0x0A40000000 - 0x4000), 4-KiB aligned */
    tst     x0, #0xfff
    b.ne    .Lclone_fail
    lsr     x8, x0, #30
    cmp     x8, #0x28               /* 0x28 << 30 == 0x0A00000000 */
    b.ne    .Lclone_fail

    mov     x11, x0                 /* x11 = hub_rw_pa */

    /* Walk descriptor table: { u32 hub_off, u32 bytes, u32 rom_va } */
    adr     x9, .Lclone_desc_tbl
    adr     x10, .Lclone_desc_end
1:  cmp     x9, x10
    b.hs    3f
    ldp     w12, w13, [x9], #8      /* w12 = hub_off, w13 = byte_len (multiple of 4) */
    ldr     w14, [x9], #4           /* x14 = zero-extended 32-bit ROM VA */
    add     x15, x11, x12           /* x15 = dst RW PA */
2:  cbz     w13, 1b
    ldr     w16, [x14], #4
    str     w16, [x15], #4
    sub     w13, w13, #4
    b       2b

3:  /* Wire i_widgets[168..170] (+0x1C00 + 0xA88/0xA98/0xAA8 = +0x2688/0x2698/0x26A8) -> w_desc_ac/ad/ae VAs */
    movz    x12, #(ZF_VIDHUB_VA & 0xffff)
    movk    x12, #((ZF_VIDHUB_VA >> 16) & 0xffff), lsl #16

    add     x13, x11, #0x2000
    add     x15, x12, #0x2000
    add     x14, x15, #0xa40        /* ZF_VH_OFF_W_DESC_AC = 0x2A40 */
    str     x14, [x13, #0x688]      /* i_widgets[168].desc */
    add     x14, x15, #0xa78        /* ZF_VH_OFF_W_DESC_AD = 0x2A78 */
    str     x14, [x13, #0x698]      /* i_widgets[169].desc */
    add     x14, x15, #0xab0        /* ZF_VH_OFF_W_DESC_AE = 0x2AB0 */
    str     x14, [x13, #0x6a8]      /* i_widgets[170].desc */

    /* Wire w_desc_ac/ad/ae[+8] (+0x2A48/0x2A80/0x2AB8) -> w_step_ac/ad/ae VAs */
    add     x14, x15, #0xb00        /* ZF_VH_OFF_W_STEP_AC = 0x2B00 */
    str     x14, [x13, #0xa48]      /* w_desc_ac + 8 */
    add     x14, x15, #0xb20        /* ZF_VH_OFF_W_STEP_AD = 0x2B20 */
    str     x14, [x13, #0xa80]      /* w_desc_ad + 8 */
    add     x14, x15, #0xb40        /* ZF_VH_OFF_W_STEP_AE = 0x2B40 */
    str     x14, [x13, #0xab8]      /* w_desc_ae + 8 */

    /* Seed stock 3-entry PTP 0xD0A0 enum (+0x1B80) & map (+0x1BA0), ptp_count = 3 */
    mov     w14, #0x1b80
    add     x13, x11, x14
    mov     w14, #0x0801            /* MP4 = 1 */
    movz    w15, #0x0800
    movk    w15, #0x0001, lsl #16   /* 0x00010800 = H.265 8-bit = 2 */
    movz    w16, #0x0a00
    movk    w16, #0x0001, lsl #16   /* 0x00010A00 = H.265 10-bit = 3 */
    stp     w14, w15, [x13, #0x00]
    stp     w16, wzr, [x13, #0x08]
    stp     xzr, xzr, [x13, #0x10]

    mov     w17, #1
    stp     w14, w17, [x13, #0x20]
    mov     w17, #2
    stp     w15, w17, [x13, #0x28]
    mov     w17, #3
    stp     w16, w17, [x13, #0x30]
    stp     xzr, xzr, [x13, #0x38]
    stp     xzr, xzr, [x13, #0x48]
    str     xzr,      [x13, #0x58]

    /* Header metadata (magic stays 0 until EL0 finishes all .text/.data repoints) */
    mov     w14, #1
    str     w14, [x11, #ZF_VH_OFF_VERSION]
    str     x11, [x11, #ZF_VH_OFF_RW_PA]
    mov     w14, #3
    str     w14, [x11, #ZF_VH_OFF_PTP_COUNT]

    /* Clean D-cache to PoU across [hub_rw_pa, hub_rw_pa + ZF_VH_OFF_CODE) */
    mov     x13, x11
    mov     w14, #ZF_VH_OFF_CODE
    add     x14, x11, x14
4:  dc      cvau, x13
    add     x13, x13, #64
    cmp     x13, x14
    b.lo    4b
    dsb     ish

    movz    w0, #(ZF_VIDHUB_MAGIC & 0xffff)
    movk    w0, #((ZF_VIDHUB_MAGIC >> 16) & 0xffff), lsl #16
    ret

.Lclone_fail:
    mov     x0, xzr
    ret

/* ----------------------------------------------------------------------------
 * Ordered Playback Fit Dispatcher (hooked via B from 0x40714EF4)
 *   Signature: pb_fit(w0=W, w1=H, w2=mode, x3=win, x4=res) -> x0
 *   Order:
 *     1) res = og_pb_fit_fn ? og_pb_fit_fn(w0,w1,w2,x3,x4) : zf_vh_stock_pb_fit(w0,w1,w2,x3,x4)
 *     2) if dq_pb_fit_fn: res = dq_pb_fit_fn(orig_w0,orig_w1,orig_w2,orig_x3,orig_x4, res)
 * ---------------------------------------------------------------------------- */
    .balign 16
    .global zf_vh_pb_fit_entry
    .type zf_vh_pb_fit_entry, %function
zf_vh_pb_fit_entry:
    movz    x9, #(ZF_VIDHUB_VA & 0xffff)
    movk    x9, #((ZF_VIDHUB_VA >> 16) & 0xffff), lsl #16
    ldr     w10, [x9, #ZF_VH_OFF_MAGIC]
    movz    w11, #(ZF_VIDHUB_MAGIC & 0xffff)
    movk    w11, #((ZF_VIDHUB_MAGIC >> 16) & 0xffff), lsl #16
    cmp     w10, w11
    b.ne    zf_vh_stock_pb_fit

    ldp     x10, x11, [x9, #ZF_VH_OFF_OG_PB_FIT]
    orr     x12, x10, x11
    cbz     x12, zf_vh_stock_pb_fit

    stp     x29, x30, [sp, #-0x50]!
    mov     x29, sp
    stp     x19, x20, [sp, #0x10]
    stp     x0,  x1,  [sp, #0x20]
    stp     x2,  x3,  [sp, #0x30]
    str     x4,       [sp, #0x40]
    mov     x20, x9                 /* x20 = ZF_VIDHUB_VA */

    cbz     x10, 1f
    blr     x10                     /* og_pb_fit_fn calls zf_vh_stock_pb_fit */
    b       2f
1:  bl      zf_vh_stock_pb_fit
2:  mov     x19, x0                 /* save fit return value */

    ldr     x11, [x20, #ZF_VH_OFF_DQ_PB_FIT]
    cbz     x11, 3f
    ldp     x0,  x1,  [sp, #0x20]
    ldp     x2,  x3,  [sp, #0x30]
    ldr     x4,       [sp, #0x40]
    mov     x5,  x19
    blr     x11
    mov     x19, x0
3:  mov     x0,  x19
    ldp     x19, x20, [sp, #0x10]
    ldp     x29, x30, [sp], #0x50
    ret

    .balign 16
    .global zf_vh_stock_pb_fit
    .type zf_vh_stock_pb_fit, %function
zf_vh_stock_pb_fit:
    stp     x23, x22, [sp, #-0x30]!
    b       EXT_PB_FIT_CONT         /* 0x40714EF8 */

/* ----------------------------------------------------------------------------
 * Ordered Playback Paused-Preview Dispatcher (hooked via B from 0x407E94B8)
 *   Signature: pb_preview(x0=req, x1=src, w2=flags) -> x0
 *   Order:
 *     1) if og_pb_prev_fn: og_pb_prev_fn(x0, x1, w2)   [expands 16:9 proxy req -> 3:2 in place]
 *     2) if dq_pb_prev_fn: dq_pb_prev_fn(x0, x1, w2)   [squeezes height in place AFTER OG]
 *     3) tail to zf_vh_stock_pb_preview
 * ---------------------------------------------------------------------------- */
    .balign 16
    .global zf_vh_pb_preview_entry
    .type zf_vh_pb_preview_entry, %function
zf_vh_pb_preview_entry:
    movz    x9, #(ZF_VIDHUB_VA & 0xffff)
    movk    x9, #((ZF_VIDHUB_VA >> 16) & 0xffff), lsl #16
    ldr     w10, [x9, #ZF_VH_OFF_MAGIC]
    movz    w11, #(ZF_VIDHUB_MAGIC & 0xffff)
    movk    w11, #((ZF_VIDHUB_MAGIC >> 16) & 0xffff), lsl #16
    cmp     w10, w11
    b.ne    zf_vh_stock_pb_preview

    ldp     x10, x11, [x9, #ZF_VH_OFF_OG_PB_PREV]
    orr     x12, x10, x11
    cbz     x12, zf_vh_stock_pb_preview

    stp     x29, x30, [sp, #-0x40]!
    mov     x29, sp
    stp     x19, x20, [sp, #0x10]
    stp     x0,  x1,  [sp, #0x20]
    str     x2,       [sp, #0x30]
    mov     x20, x9

    cbz     x10, 1f
    blr     x10
1:  ldr     x11, [x20, #ZF_VH_OFF_DQ_PB_PREV]
    cbz     x11, 2f
    ldp     x0,  x1,  [sp, #0x20]
    ldr     x2,       [sp, #0x30]
    blr     x11
2:  ldp     x0,  x1,  [sp, #0x20]
    ldr     x2,       [sp, #0x30]
    ldp     x19, x20, [sp, #0x10]
    ldp     x29, x30, [sp], #0x40
    /* fall through to zf_vh_stock_pb_preview */

    .balign 16
    .global zf_vh_stock_pb_preview
    .type zf_vh_stock_pb_preview, %function
zf_vh_stock_pb_preview:
    sub     sp, sp, #0x1f0
    b       EXT_PB_PREV_CONT        /* 0x407E94BC */

    .global zf_vh_code_only_end
zf_vh_code_only_end:

    .balign 4
.Lclone_desc_tbl:
    .word 0x0100, 440,  0x439e2968      /* ft_rows */
    .word 0x02c0, 396,  0x439e2d4c      /* tone_rows */
    .word 0x0460, 3520, 0x439e3074      /* fs_rows */
    .word 0x1220, 1920, 0x42a1d700      /* fs_commit */
    .word 0x19a0, 228,  0x42a1df70      /* menu_rows */
    .word 0x1a90, 48,   0x42a1d6d0      /* fs_subtitles */
    .word 0x1ac0, 32,   0x42a1f990      /* fs_def1 */
    .word 0x1ae0, 32,   0x42a1fa10      /* fs_def2 */
    .word 0x1b00, 32,   0x42a1fa30      /* fs_icon */
    .word 0x1b20, 32,   0x42a04780      /* imenu_ft_counts */
    .word 0x1b40, 64,   0x42a047d0      /* imenu_grey_ptrs */
    .word 0x1c00, 3648, 0x43800528      /* i_widgets */
    .word 0x2a40, 56,   0x437ffaa8      /* w_desc_ac */
    .word 0x2a78, 56,   0x437ffae0      /* w_desc_ad */
    .word 0x2ab0, 56,   0x437ffb18      /* w_desc_ae */
    .word 0x2b00, 32,   0x43802068      /* w_step_ac */
    .word 0x2b20, 32,   0x438020c0      /* w_step_ad */
    .word 0x2b40, 32,   0x43802168      /* w_step_ae */
.Lclone_desc_end:

    .global zf_vh_el1_end
zf_vh_el1_end:
