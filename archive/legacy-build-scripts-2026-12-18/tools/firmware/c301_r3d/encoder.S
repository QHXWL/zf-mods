/* C3.01 R3D NE exposure stage -- donor-badge + ft16-fix variant.
 *
 * Derived from the checked lane source and the asset-apply-r1 donor
 * variant (encoder_donor.S).  Changes from the clean-room lane source:
 *
 *   - Parent-summary badge: the ft7 slot (0x42A1FA68) carries the ZR 2.00
 *     native donor number 0x1B6D (72x36).  Fill 0x1B6B (64x32) and outline
 *     0x1B6C (68x36) are served by the same two accessor stubs; the
 *     clean-room virtual number 0x7120 is retained as fallback only.
 *   - Audit R-2 (ft16 picker leak): r3d_ft16_branch routes ft6/ft7 to the
 *     N-RAW list in builder 0x404E7680, and r3d_ft16_table is the checked
 *     7-entry cave copy of 0x42A02F80 with a key-7 N-RAW record.  All
 *     other hooks (bpp, alignment, ft writer, text) are as in the lane.
 *
 * Every other file type and text id replays the displaced instruction or
 * chains to the phase-1 text trampoline, so stock behaviour is untouched.
 * No writer/container hook exists here (audit R-1): selecting ft7 does
 * not record NR3D/.R3D in this stage.
 */
.arch armv8-a
.text
.global r3d_bpp
r3d_bpp:
    cmp w9, #7
    b.ne 1f
    b bpp_high                       // Firmware sets index 2, then stores it
1:  cmp w9, #6                       // Displaced instruction, with stock flags
    b bpp_after_cmp

.balign 16
.global r3d_alignment
r3d_alignment:
    cmp w8, #7
    b.ne 1f
    mov x8, x11                      // x11 holds the existing 0x5ff
    b alignment_done
1:  cmp w8, #6                       // Displaced instruction, with stock flags
    b alignment_after_cmp

.balign 16
.global r3d_ft_writer
r3d_ft_writer:
    sub  w8, w21, #6                 // new file type in w21
    cmp  w8, #1
    b.hi 1f                          // 0 or 8+ keeps the stock reject
    movz w0, #0xe51                  // 0x04000E51, the N-RAW settings record
    movk w0, #0x400, lsl #16
    b    ft6_continue
1:  b    ft_reject

.balign 16
.global r3d_text
r3d_text:
    movz w8, #0x6020                 // R3D row label text id
    cmp  w1, w8
    b.eq 4f
    add  w8, w8, #1                  // R3D row help text id
    cmp  w1, w8
    b.eq 5f
    b text_fallback                  // phase-1 ProRes label hook
4:  cmp  w0, #0x1c                   // language index, 0..28
    mov  w9, #1
    csel w9, w0, w9, ls              // out of range falls back to English
    adrp x10, r3d_label_table
    add  x10, x10, :lo12:r3d_label_table
    add  x10, x10, x9, lsl #4
    b    6f
5:  adrp x10, r3d_help_record
    add  x10, x10, :lo12:r3d_help_record
6:  ldr  x11, [x10]
    ldr  w12, [x10, #8]
    cbz  x2, 7f
    str  x11, [x2]
7:  cbz  x3, 8f
    str  w12, [x3]
8:  ret

/* Audit R-2: frame-size/i-menu picker list branch for builder 0x404E7680.
 *
 * Stock at 0x404E76DC: `cmp w19,#6` / `b.ne generic`, reached only when
 * w19 (ft) != 5.  ft7 therefore took the generic H.264-era list.  This
 * stub maps (ft-6) unsigned <= 1 (ft6 or ft7) to the N-RAW list at
 * 0x404E76E4 and everything else to the generic list at 0x404E772C.
 * w8 is dead at the hook site (the table-index add consumed it; w0 holds
 * the third-prop value, w19 the ft).  The conditional branch is local
 * because the N-RAW site is outside b.cond range; the trampolines are
 * unconditional branches ( +/-128 MiB).
 */
.balign 16
.global r3d_ft16_branch
r3d_ft16_branch:
    sub  w8, w19, #6
    cmp  w8, #1
    b.ls 1f
    b    ft16_generic
1:  b    ft16_nraw

/* Parent-summary badge for ft7 (donor variant).
 *
 * 0x4057CFAC is `cmp w8,#5` / 0x4057CFB0 `b.hi`, with w8 = ft-1, so only
 * ft1..ft6 index the badge table at 0x42A1FA50.  The build widens that
 * compare to #6 and writes the ft7 slot (0x42A1FA68) with the ZR native
 * number 0x1B6D (atlas: ZR ft-summary table at 0x42C30AB0).  The number
 * itself is served here because both icon-number accessors clamp to the
 * stock table count before reading a descriptor.  Fill (0x1B6B) and
 * outline (0x1B6C) are served the same way; the clean-room virtual number
 * 0x7120 remains as fallback only.
 */
.balign 16
.global r3d_icon_idx
r3d_icon_idx:                        // x0 = &number, x1 = out record
    cbz  x0, .Lidx_miss
    ldr  w8, [x0]
    movz w9, #0x1B6D                 // ZR ft7 / menu72 badge number
    cmp  w8, w9
    b.eq .Lidx_ft7
    movz w9, #0x1B6B                 // ZR fill badge number
    cmp  w8, w9
    b.eq .Lidx_fill
    movz w9, #0x1B6C                 // ZR outline badge number
    cmp  w8, w9
    b.eq .Lidx_outline
    movz w9, #0x7120                 // clean-room fallback badge number
    cmp  w8, w9
    b.eq .Lidx_clean
    b    .Lidx_miss
.Lidx_ft7:
    // Absolute descriptor address as movz/movk so the host interpreter can
    // execute this stub (adrp/add is not modelled in fwq).
    movz x9, #:abs_g0_nc:r3d_icon_rec
    movk x9, #:abs_g1_nc:r3d_icon_rec
    movk x9, #:abs_g2_nc:r3d_icon_rec
    movk x9, #:abs_g3:r3d_icon_rec
    b    .Lidx_serve
.Lidx_fill:
    movz x9, #:abs_g0_nc:r3d_fill_rec
    movk x9, #:abs_g1_nc:r3d_fill_rec
    movk x9, #:abs_g2_nc:r3d_fill_rec
    movk x9, #:abs_g3:r3d_fill_rec
    b    .Lidx_serve
.Lidx_outline:
    movz x9, #:abs_g0_nc:r3d_outline_rec
    movk x9, #:abs_g1_nc:r3d_outline_rec
    movk x9, #:abs_g2_nc:r3d_outline_rec
    movk x9, #:abs_g3:r3d_outline_rec
    b    .Lidx_serve
.Lidx_clean:
    movz x9, #:abs_g0_nc:r3d_clean_rec
    movk x9, #:abs_g1_nc:r3d_clean_rec
    movk x9, #:abs_g2_nc:r3d_clean_rec
    movk x9, #:abs_g3:r3d_clean_rec
.Lidx_serve:
    ldrh w10, [x9]
    ldr  w11, [x9, #4]
    ldr  x12, [x9, #8]
    strh w10, [x1]
    str  w11, [x1, #4]
    str  x12, [x1, #0x10]
    ret
.Lidx_miss:
    mov  x9, #0x2678                // displaced instruction
    b    icon_idx_next

.balign 16
.global r3d_icon_val
r3d_icon_val:                        // w0 = number, x1 = &bytes, x2 = &png
    movz w9, #0x1B6D                 // ZR ft7 / menu72 badge number
    cmp  w0, w9
    b.eq .Lval_ft7
    movz w9, #0x1B6B                 // ZR fill badge number
    cmp  w0, w9
    b.eq .Lval_fill
    movz w9, #0x1B6C                 // ZR outline badge number
    cmp  w0, w9
    b.eq .Lval_outline
    movz w9, #0x7120                 // clean-room fallback badge number
    cmp  w0, w9
    b.eq .Lval_clean
    b    .Lval_miss
.Lval_ft7:
    movz x9, #:abs_g0_nc:r3d_icon_rec
    movk x9, #:abs_g1_nc:r3d_icon_rec
    movk x9, #:abs_g2_nc:r3d_icon_rec
    movk x9, #:abs_g3:r3d_icon_rec
    b    .Lval_serve
.Lval_fill:
    movz x9, #:abs_g0_nc:r3d_fill_rec
    movk x9, #:abs_g1_nc:r3d_fill_rec
    movk x9, #:abs_g2_nc:r3d_fill_rec
    movk x9, #:abs_g3:r3d_fill_rec
    b    .Lval_serve
.Lval_outline:
    movz x9, #:abs_g0_nc:r3d_outline_rec
    movk x9, #:abs_g1_nc:r3d_outline_rec
    movk x9, #:abs_g2_nc:r3d_outline_rec
    movk x9, #:abs_g3:r3d_outline_rec
    b    .Lval_serve
.Lval_clean:
    movz x9, #:abs_g0_nc:r3d_clean_rec
    movk x9, #:abs_g1_nc:r3d_clean_rec
    movk x9, #:abs_g2_nc:r3d_clean_rec
    movk x9, #:abs_g3:r3d_clean_rec
.Lval_serve:
    ldr  w10, [x9, #4]
    ldr  x9, [x9, #8]
    cbz  x1, .Lval_no_len
    str  w10, [x1]
.Lval_no_len:
    cbz  x2, .Lval_done
    str  x9, [x2]
.Lval_done:
    ret
.Lval_miss:
    mov  x8, #0x2678                // displaced instruction
    b    icon_val_next

.section .rodata.r3d, "a"
.balign 8
.global r3d_icon_rec
r3d_icon_rec:                        // 16-byte descriptor, ZR ft7 (0x1B6D) donor
    .hword 0x0100
    .hword 0
    .word r3d_icon_png_len
    .quad r3d_icon_png
.balign 8
.global r3d_icon_png
r3d_icon_png:
    .incbin "r3d-badge.png"
.set r3d_icon_png_len, . - r3d_icon_png

.balign 8
.global r3d_fill_rec
r3d_fill_rec:                        // 16-byte descriptor, ZR fill (0x1B6B) donor
    .hword 0x0100
    .hword 0
    .word r3d_fill_png_len
    .quad r3d_fill_png
.balign 8
.global r3d_fill_png
r3d_fill_png:
    .incbin "r3d-fill.png"
.set r3d_fill_png_len, . - r3d_fill_png

.balign 8
.global r3d_outline_rec
r3d_outline_rec:                     // 16-byte descriptor, ZR outline (0x1B6C) donor
    .hword 0x0100
    .hword 0
    .word r3d_outline_png_len
    .quad r3d_outline_png
.balign 8
.global r3d_outline_png
r3d_outline_png:
    .incbin "r3d-outline.png"
.set r3d_outline_png_len, . - r3d_outline_png

.balign 8
.global r3d_clean_rec
r3d_clean_rec:                       // 16-byte descriptor, clean-room fallback (0x7120)
    .hword 0x0100
    .hword 0
    .word r3d_clean_png_len
    .quad r3d_clean_png
.balign 8
.global r3d_clean_png
r3d_clean_png:
    .incbin "r3d-clean.png"
.set r3d_clean_png_len, . - r3d_clean_png

.balign 8
.global r3d_help_record
r3d_help_record:
    .quad r3d_help
    .long r3d_help_len
    .long 0
r3d_help:
    .incbin "r3d-help.bin"
.set r3d_help_len, . - r3d_help

.balign 8
.global r3d_stsd
r3d_stsd:
    .incbin "nr3d-stsd.bin"
.global r3d_extension
r3d_extension:
    .asciz "R3D"

/* Audit R-2: checked 7-entry cave copy of stock table 0x42A02F80.
 * Entries 0..5 are byte-identical to stock; entry 6 is ft7's own record
 * (key 7, N-RAW property ids as ft6).  16-byte stride, key first. */
.balign 16
.global r3d_ft16_table
r3d_ft16_table:
    .word 1, 0x07000E02, 0x07000E04, 0x06000E06
    .word 4, 0x07000E47, 0x07000E48, 0x06000E06
    .word 5, 0x05000E54, 0x05000E56, 0x06000E06
    .word 6, 0x05000E53, 0x05000E55, 0x05000E58
    .word 3, 0x07000E45, 0x07000E46, 0x06000E06
    .word 2, 0x07000E43, 0x07000E44, 0x06000E06
    .word 7, 0x05000E53, 0x05000E55, 0x05000E58

.include "r3d-labels.S"
