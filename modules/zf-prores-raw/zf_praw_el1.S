/* zf_praw_el1.S - EL1 Cave for Standalone zf-prores-raw.wlm (Slice 2: 0x41297000..0x4129EFFF).
 *
 * Pure AArch64 integer instructions only (ZERO FP/SIMD; CPACR_EL1 safe).
 * Mutable state at +0x00..+0x3F is read via RO VA (ADR/PC-rel) and written ONLY via
 * [cave_rw_pa + offset] (linear RW DRAM PA alias; never STR to 0x4129xxxx VA!).
 */
.equ ZF_VIDHUB_VA,      0x4128c000
.equ ZF_VH_OFF_MAGIC,   0x0000
.equ ZF_VH_OFF_OG_KIND, 0x0020
.equ ZF_VIDHUB_MAGIC_LO, 0x5648
.equ ZF_VIDHUB_MAGIC_HI, 0x5a46

.equ OFF_CHAIN_TEXT,    0x00
.equ OFF_CHAIN_IIDX,    0x08
.equ OFF_CHAIN_IVAL,    0x10
.equ OFF_CAVE_RW_PA,    0x18
.equ OFF_WANT_HQ,       0x20
.equ OFF_LATCHED_HQ,    0x24
.equ OFF_PB_STASH,      0x28
.equ OFF_ENABLED,       0x2c

.equ PRAW_CNT_VA_LO,    0x60cc
.equ PRAW_CNT_VA_MID,   0x0475
.equ PRAW_CNT_VA_HI,    0x000a
.equ PRAW_OG_PF,        10882048    /* 0x00A60C00 */
.equ PRAW_OG_N,         57
.equ PRAW_OG_TOTAL,     620276736   /* 57 * 10882048 = 0x24F8AC00 */

.macro load_vh_base reg
    movz \reg, #(ZF_VIDHUB_VA & 0xffff)
    movk \reg, #(ZF_VIDHUB_VA >> 16), lsl #16
.endm

.macro abs32 reg, sym
    movz \reg, #:abs_g0_nc:\sym
    movk \reg, #:abs_g1:\sym
.endm

.section .text, "ax"
.global _start
_start:
/* ---- Mutable Control Header (0x41297000..0x4129707F, 128 B) ---- */
hdr_base:
    .quad 0                         /* +0x00 chain_next_text (0x40338EE8) */
    .quad 0                         /* +0x08 chain_next_icon_idx (0x40338A1C) */
    .quad 0                         /* +0x10 chain_next_icon_val (0x40338AEC) */
    .quad 0                         /* +0x18 cave_rw_pa (linear RW PA of 0x41297000) */
    .word 0                         /* +0x20 want_hq: 0 = Non-HQ aprn (default), 1 = HQ aprh */
    .word 0                         /* +0x24 latched_hq: anchor-hold copy latched at rec start */
    .word 0                         /* +0x28 pb_stash: bit 6 = 1 for aprn, 0 for aprh */
    .word 1                         /* +0x2C enabled: 1 = active, 0 = pass-through */
    .fill 80, 1, 0                  /* +0x30..+0x7F reserved */

/* ============================================================================
 * 1. cave_rtype (hook 0x40D21FCC: mov w9, #4 -> b cave_rtype; ret 0x40D21FD8)
 *    Reads want_hq, latches into latched_hq via cave_rw_pa, emits type 5 (aprn)
 *    or type 4 (aprh).
 * ============================================================================ */
    .balign 16
.global cave_rtype
cave_rtype:
    adr  x10, hdr_base
    ldr  w11, [x10, #OFF_WANT_HQ]
    and  w11, w11, #1
    ldr  x12, [x10, #OFF_CAVE_RW_PA]
    cbz  x12, 1f
    str  w11, [x12, #OFF_LATCHED_HQ]
    dc   cvau, x12
    dsb  ish
1:  mov  w9, #5
    sub  w9, w9, w11                /* want_hq=0 -> 5 (aprn); want_hq=1 -> 4 (aprh) */
    b    RET_TYPE

/* ============================================================================
 * 2. cave_rtpl (hook 0x40CF102C: mov x1, #0x2a1a -> b cave_rtpl; ret 0x40CF103C)
 *    Reads latched_hq (anchor-hold): 0 -> aprn_tpl, 1 -> stock 0x429B2A1A (aprh).
 * ============================================================================ */
    .balign 16
.global cave_rtpl
cave_rtpl:
    adr  x10, hdr_base
    ldr  w11, [x10, #OFF_LATCHED_HQ]
    cbnz w11, 1f
    abs32 x1, aprn_tpl
    b    RET_TPL
1:  movz x1, #0x2a1a
    movk x1, #0x429b, lsl #16
    b    RET_TPL

/* ============================================================================
 * 3. cave_s3p1_crop (hook 0x40D21F60: mov x11, #0x4e20 -> b; ret 0x40D21F80)
 *    w11 = coded H:
 *      2276 (0x8E4, FX 16:9)  -> {4,4,4,4} (4032x2268)
 *      2692 (0xA84, 4K OG)    -> {4,2,4,2} (4032x2688, 3:2 Open Gate)
 *      else (2248, DX 16:9)   -> {6,4,6,4} (3984x2240)
 *    Also runs displaced 0x40D21F70..7C before returning to 0x40D21F80.
 * ============================================================================ */
    .balign 16
.global cave_s3p1_crop
cave_s3p1_crop:
    cmp  w11, #0x8e4
    b.eq 1f
    cmp  w11, #0xa84
    b.eq 2f
    /* DX 3996x2248 -> {6, 4, 6, 4} = 0x0004000600040006 */
    movz x11, #0x0006
    movk x11, #0x0004, lsl #16
    movk x11, #0x0006, lsl #32
    movk x11, #0x0004, lsl #48
    b    3f
1:  /* FX 4040x2276 -> {4, 4, 4, 4} = 0x0004000400040004 */
    movz x11, #0x0004
    movk x11, #0x0004, lsl #16
    movk x11, #0x0004, lsl #32
    movk x11, #0x0004, lsl #48
    b    3f
2:  /* 4K 3:2 OG 4040x2692 -> {4, 2, 4, 2} = 0x0002000400020004 */
    movz x11, #0x0004
    movk x11, #0x0002, lsl #16
    movk x11, #0x0004, lsl #32
    movk x11, #0x0002, lsl #48
3:  add  w13, w10, #0x1f            /* displaced 0x40D21F70 */
    ldr  w10, [x23, #0x70]          /* displaced 0x40D21F74 */
    mov  x12, x8                    /* displaced 0x40D21F78 */
    b    RET_S3P1

/* ============================================================================
 * 4. cave_rrate_entry (hook 0x40D21A78: sub sp, sp, #0x20 -> b; ret 0x40D21A7C)
 *    x0 = req (+4 size_code, +8 rate_code), x1 = out row24.
 *    If ZfVidHub.hdr.og_kind == 3 && size_code == 4 && rate_code in {4,5,6}:
 *      copy 24-B 4K OG rate row (aprn or aprh per want_hq) and return immediately!
 * ============================================================================ */
    .balign 16
.global cave_rrate_entry
cave_rrate_entry:
    load_vh_base x9
    ldr  w10, [x9, #ZF_VH_OFF_MAGIC]
    movz w11, #ZF_VIDHUB_MAGIC_LO
    movk w11, #ZF_VIDHUB_MAGIC_HI, lsl #16
    cmp  w10, w11
    b.ne 9f
    ldr  w10, [x9, #ZF_VH_OFF_OG_KIND]
    cmp  w10, #3
    b.ne 9f
    ldr  w10, [x0, #4]              /* size_code == 4 for E54=3 */
    cmp  w10, #4
    b.ne 9f
    ldr  w10, [x0, #8]              /* rate_code: 4=30p, 5=25p, 6=24p */
    sub  w10, w10, #4
    cmp  w10, #2
    b.hi 9f
    adr  x11, hdr_base
    ldr  w12, [x11, #OFF_WANT_HQ]
    abs32 x9, og_rate_rows_aprn
    abs32 x11, og_rate_rows_hq
    cmp  w12, #0
    csel x9, x9, x11, eq
    mov  w12, #24
    madd x9, x10, x12, x9
    ldp  x10, x11, [x9]
    ldr  x12, [x9, #16]
    stp  x10, x11, [x1]
    str  x12, [x1, #16]
    ret
9:  sub  sp, sp, #0x20
    b    RET_RRATE_ENTRY

/* ============================================================================
 * 5. cave_rrate_tbl (hook 0x40D21A90: mov x10, #0x4a00 -> b; ret 0x40D21AA4)
 *    Selects 20-row Z5II/Z6III table: aprn (2/3 bps) when want_hq==0, else hq.
 * ============================================================================ */
    .balign 16
.global cave_rrate_tbl
cave_rrate_tbl:
    adr  x10, hdr_base
    ldr  w11, [x10, #OFF_WANT_HQ]
    abs32 x10, raw_rate_tbl_aprn
    abs32 x12, raw_rate_tbl_hq
    cmp  w11, #0
    csel x10, x10, x12, eq
    mov  w8, #0x18
    b    RET_RRATE_TBL

/* ============================================================================
 * 6. cave_raw_ring (hook 0x40728F54: sub sp, sp, #0x30 -> b; ret 0x40728F58)
 *    For 4K 3:2 OG (og_kind == 3) & region 13 ([x0+0x14] == 13):
 *      PRAW_CNT = 57, PRAW_PF = 10,882,048, return 620,276,736 (591.5 MiB < 600 MiB).
 * ============================================================================ */
    .balign 16
.global cave_raw_ring
cave_raw_ring:
    load_vh_base x9
    ldr  w10, [x9, #ZF_VH_OFF_MAGIC]
    movz w11, #ZF_VIDHUB_MAGIC_LO
    movk w11, #ZF_VIDHUB_MAGIC_HI, lsl #16
    cmp  w10, w11
    b.ne 9f
    ldr  w10, [x9, #ZF_VH_OFF_OG_KIND]
    cmp  w10, #3
    b.ne 9f
    ldr  w10, [x0, #0x14]           /* alloc region */
    cmp  w10, #13
    b.ne 9f
    movz x9, #PRAW_CNT_VA_LO
    movk x9, #PRAW_CNT_VA_MID, lsl #16
    movk x9, #PRAW_CNT_VA_HI, lsl #32
    mov  w10, #PRAW_OG_N
    str  w10, [x9]                  /* PRAW_CNT @ 0x0A047560CC = 57 */
    movz w11, #(PRAW_OG_PF & 0xffff)
    movk w11, #(PRAW_OG_PF >> 16), lsl #16
    str  w11, [x9, #4]              /* PRAW_PF  @ 0x0A047560D0 = 10,882,048 */
    movz w0, #(PRAW_OG_TOTAL & 0xffff)
    movk w0, #(PRAW_OG_TOTAL >> 16), lsl #16
    ret
9:  sub  sp, sp, #0x30
    b    RET_RAW_RING

/* ============================================================================
 * 7. cave_h1_prrf (hook 0x40D24E50: ldrb w10, [x0, #0x4f] -> b; ret 0x40D24E54)
 *    Variant F H1: restore BE default companding curve in frame+0x50..0x5F + dc civac.
 * ============================================================================ */
    .balign 16
.global cave_h1_prrf
cave_h1_prrf:
    movz x9, #0x0002, lsl #16
    movk x9, #0x0004, lsl #32
    movk x9, #0x0008, lsl #48
    movz x10, #0x0010
    movk x10, #0x0020, lsl #16
    movk x10, #0x0040, lsl #32
    movk x10, #0x0080, lsl #48
    stp  x9, x10, [x0, #0x50]
    add  x9, x0, #0x50
    dc   civac, x9
    add  x9, x0, #0x5f
    dc   civac, x9
    dsb  sy
    ldrb w10, [x0, #0x4f]
    b    RET_H1

/* ============================================================================
 * 8. cave_rshoot (hook 0x40503010: add x9, x21, w22, uxtw #4 -> b; ret 0x40503014)
 *    Shooting-display codec name: key 5 -> "ProRes RAW" when want_hq==0 (else stock HQ).
 * ============================================================================ */
    .balign 16
.global cave_rshoot
cave_rshoot:
    add  x9, x21, w22, uxtw #4
    ldr  w10, [x9]
    cmp  w10, #5
    b.ne 1f
    adr  x10, hdr_base
    ldr  w11, [x10, #OFF_WANT_HQ]
    cbnz w11, 1f
    abs32 x9, raw_shoot_entry
1:  b    RET_SHOOT

/* ============================================================================
 * 9. cave_rparse (hook 0x40CEC398: mov w8, #0x7268 -> b)
 *    Playback FourCC parser: accept aprh (bit6=0) and aprn (bit6=1) -> RET_PARSE_RAW.
 * ============================================================================ */
    .balign 16
.global cave_rparse
cave_rparse:
    movz w8, #0x7268
    movk w8, #0x6170, lsl #16       /* 'aprh' */
    cmp  w0, w8
    b.eq 2f
    movz w8, #0x726e
    movk w8, #0x6170, lsl #16       /* 'aprn' */
    cmp  w0, w8
    b.eq 3f
    b    RET_PARSE_OTHER
2:  adr  x10, hdr_base
    ldr  x8, [x10, #OFF_CAVE_RW_PA]
    cbz  x8, 4f
    ldr  w9, [x8, #OFF_PB_STASH]
    and  w9, w9, #0xffffffbf
    str  w9, [x8, #OFF_PB_STASH]
    dc   cvau, x8
    dsb  ish
4:  b    RET_PARSE_RAW
3:  adr  x10, hdr_base
    ldr  x8, [x10, #OFF_CAVE_RW_PA]
    cbz  x8, 5f
    ldr  w9, [x8, #OFF_PB_STASH]
    orr  w9, w9, #0x40
    str  w9, [x8, #OFF_PB_STASH]
    dc   cvau, x8
    dsb  ish
5:  b    RET_PARSE_RAW

/* ============================================================================
 * 10. cave_rplay (hook 0x4065A048: mov x10, #0xa8aa -> b; ret 0x4065A064)
 *     Playback label case 5: "ProRes RAW" when pb_stash bit 6 set, else "ProRes RAW HQ".
 * ============================================================================ */
    .balign 16
.global cave_rplay
cave_rplay:
    movz x10, #0xa8aa
    movk x10, #0x42a3, lsl #16
    mov  w8, #0x51
    movz w9, #0x5741
    adr  x11, hdr_base
    ldr  w11, [x11, #OFF_PB_STASH]
    tbnz w11, #6, 1f
    movk w9, #0x4820, lsl #16
    b    RET_PLAY
1:  mov  w8, wzr
    b    RET_PLAY

/* ============================================================================
 * 11. cave_text_chain (dynamic B-chain at 0x40338EE8)
 *     w0 = lang, w1 = tid, x2 = &ptr, x3 = &len.
 *     Handles tid 0x7310..0x731B (12 entries).
 *       0x7310 is dynamic: want_hq==0 -> "ProRes RAW 12-bit (MOV)",
 *                          want_hq==1 -> "ProRes RAW HQ 12-bit (MOV)" (slot 12).
 * ============================================================================ */
    .balign 16
.global cave_text_chain
cave_text_chain:
    adr  x10, hdr_base
    ldr  w8, [x10, #OFF_ENABLED]
    cbz  w8, 9f
    movz w8, #0x7310
    sub  w9, w1, w8
    cmp  w9, #11
    b.hi 9f
    cbnz w9, 1f
    ldr  w11, [x10, #OFF_WANT_HQ]
    cbz  w11, 1f
    mov  w9, #12                    /* slot 12 = "ProRes RAW HQ 12-bit (MOV)" */
1:  abs32 x10, text_desc_tbl
    add  x10, x10, w9, uxtw #4
    ldr  x11, [x10]
    ldr  w12, [x10, #8]
    cbz  x2, 2f
    str  x11, [x2]
2:  cbz  x3, 3f
    str  w12, [x3]
3:  ret
9:  ldr  x9, [x10, #OFF_CHAIN_TEXT]
    cbz  x9, 10f
    br   x9
10: movz x9, #0xf6a8                /* displaced stock 0x40338EE8 */
    b    RET_TEXT_STOCK

/* ============================================================================
 * 12. cave_icon_idx_chain (dynamic B-chain at 0x40338A1C)
 *     x0 = u32 *id_ptr, x1 = IconDesc24 *out_desc (2 args only; NO x2!).
 *     Writes u16 0x100 @ [x1,#0], u32 len @ [x1,#4], u64 ptr @ [x1,#0x10].
 *     Handles icon_id 0x7120..0x7128 (9 embedded 4K OG PNGs).
 * ============================================================================ */
    .balign 16
.global cave_icon_idx_chain
cave_icon_idx_chain:
    adr  x10, hdr_base
    ldr  w9, [x10, #OFF_ENABLED]
    cbz  w9, 9f
    ldr  w8, [x0]
    movz w9, #0x7120
    sub  w9, w8, w9
    cmp  w9, #8
    b.hi 9f
    abs32 x10, icon_desc_tbl
    add  x10, x10, w9, uxtw #4
    ldr  x8, [x10]                  /* png ptr */
    ldr  w9, [x10, #8]              /* png len */
    mov  w11, #0x100
    strh w11, [x1, #0]
    str  w9, [x1, #4]
    str  x8, [x1, #0x10]
    ret
9:  ldr  x9, [x10, #OFF_CHAIN_IIDX]
    cbz  x9, 10f
    br   x9
10: movz x9, #0x2678                /* displaced stock 0x40338A1C */
    b    RET_IIDX_STOCK

/* ============================================================================
 * 13. cave_icon_val_chain (dynamic B-chain at 0x40338AEC)
 *     w0 = u32 icon_id, x1 = u32 *out_len, x2 = u64 *out_ptr.
 * ============================================================================ */
    .balign 16
.global cave_icon_val_chain
cave_icon_val_chain:
    adr  x10, hdr_base
    ldr  w9, [x10, #OFF_ENABLED]
    cbz  w9, 9f
    movz w9, #0x7120
    sub  w9, w0, w9
    cmp  w9, #8
    b.hi 9f
    abs32 x10, icon_desc_tbl
    add  x10, x10, w9, uxtw #4
    ldr  x8, [x10]                  /* png ptr */
    ldr  w9, [x10, #8]              /* png len */
    str  w9, [x1]
    str  x8, [x2]
    ret
9:  ldr  x8, [x10, #OFF_CHAIN_IVAL]
    cbz  x8, 10f
    br   x8
10: movz x8, #0x2678                /* displaced stock 0x40338AEC */
    b    RET_IVAL_STOCK

    .balign 16
.global code_end
code_end:

/* ============================================================================
 * Data Tables in Slice 2 (populated/verified by generate_payload.py)
 * ============================================================================ */
.section .rodata.praw, "a"
    .balign 16
.global raw_shoot_entry
raw_shoot_entry:
    .quad 5
    .quad raw_shoot_name
raw_shoot_name:
    .asciz "ProRes RAW"

    .balign 16
.global aprn_tpl
aprn_tpl:                           /* 0x56 B: aprn / "Apple ProRes RAW" */
    .byte 0x00,0x00,0x00,0x56
    .ascii "aprn"
    .byte 0,0,0,0,0,0,0,1, 0,0,0,0
    .ascii "appl"
    .byte 0,0,0,0, 0,0,3,0xff, 0,0,0,0
    .byte 0,0x48,0,0, 0,0x48,0,0, 0,0,0,0, 0,1
    .byte 16
    .ascii "Apple ProRes RAW"
    .fill 15,1,0
    .byte 0x00,0x18,0xff,0xff

    .balign 16
.global affine_knots
affine_knots:                       /* 16 B: IMX410 1008@14b -> 0x100 affine knots */
    .hword 3791, 4273, 4756, 5720, 7650, 11509, 19227, 34663

    .balign 16
.global imbs_counts
imbs_counts:                        /* 16 B: Z6III RAW ring counts {0, 68, 69, 75} */
    .word 0, 68, 69, 75

    .balign 16
.global imenu_grey_tbl
imenu_grey_tbl:                     /* 9 x u32: FX 16:9 [0..2], DX [3..5], 4K OG [6..8] */
    .word 0xa4, 0xa5, 0xa6, 0x211, 0x211, 0x211, 0xa4, 0xa5, 0xa6

    .balign 16
.global imenu_mode_tbl
imenu_mode_tbl:                     /* 9 x 24 B = 216 B (populated by generate_payload.py) */
    .space 216

    .balign 16
.global imenu_badge_map
imenu_badge_map:                    /* 9 x 8 B = 72 B (populated by generate_payload.py) */
    .space 72

    .balign 16
.global raw_rate_tbl_aprn
raw_rate_tbl_aprn:                  /* 20 x 24 B = 480 B (2/3 scaled) */
    .space 480

    .balign 16
.global raw_rate_tbl_hq
raw_rate_tbl_hq:                    /* 20 x 24 B = 480 B (full HQ) */
    .space 480

    .balign 16
.global og_rate_rows_aprn
og_rate_rows_aprn:                  /* 3 x 24 B = 72 B (4040x2692 30/25/24p aprn) */
    .space 72

    .balign 16
.global og_rate_rows_hq
og_rate_rows_hq:                    /* 3 x 24 B = 72 B (4040x2692 30/25/24p aprh) */
    .space 72

    .balign 16
.global text_desc_tbl
text_desc_tbl:                      /* 13 x 16 B = 208 B ({u64 ptr, u32 len, u32 0}) */
    .space 208

    .balign 16
.global icon_desc_tbl
icon_desc_tbl:                      /* 9 x 16 B = 144 B ({u64 ptr, u32 len, u32 0}) */
    .space 144

    .balign 16
.global payload_tail
payload_tail:
