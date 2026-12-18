/* Shared native Subpage 0x4D quality menu for ProRes 422, ProRes RAW and N-RAW.
 * Carrier 0x02000E25 @ 0x0A03E4E134: byte 0 is preserved; bits 0..1 ProRes 422,
 * bits 10..11 N-RAW, bit 12 ProRes RAW Standard, CRC-8 in bits 24..31.
 * RAW commits pass synthetic values 2/3 at shift 12 so the existing two-bit store
 * preserves marker bit 13 while encoding RAW bit 12 as 0/1.
 */

.macro LIT reg, sym
    ldr  \reg, \sym
.endm
.macro QLIT reg, sym
    ldr  \reg, \sym
.endm
.macro POOLPTR reg, off
    movz \reg, #((QM_POOL + \off) & 0xFFFF)
    movk \reg, #(((QM_POOL + \off) >> 16) & 0xFFFF), lsl #16
.endm

.section .text, "ax"
.global qm_text_entry
qm_text_entry:
    mov  w8, #0x600F
    sub  w8, w1, w8
    cmp  w8, #5
    b.lo 1f
    mov  w9, #0x6014
    cmp  w1, w9
    b.ne 9f
    LIT  x10, qm_lit_grade
    ldrb w9, [x10]
    ands w9, w9, #3
    b.eq 9f
    add  w8, w9, #4
    b    2f
1:  LIT  x10, qm_lit_ft
    ldrb w9, [x10]
    cmp  w9, #4
    b.eq 2f
    b    qm_raw_text
2:  cmp  w0, #28
    mov  w9, #1
    csel w9, w0, w9, ls
    add  w8, w8, w9, lsl #3
    POOLPTR x10, 0x20
    add  x10, x10, w8, uxtw #3
    ldr  w11, [x10]
    ldr  w12, [x10, #4]
    cbz  x2, 3f
    str  x11, [x2]
3:  cbz  x3, 4f
    str  w12, [x3]
4:  ret
9:  b    CAVE_OG_TEXT

.global qm_decode
qm_decode:
    lsr  w2, w0, #8
    cbz  w2, 8f
    and  w3, w2, #0xFFFF
    and  w4, w3, #0xE000
    cmp  w4, #0xA000
    mov  w5, #0xC000
    ccmp w4, w5, #4, ne
    b.ne 7f
    ubfx w4, w3, #2, #3
    cmp  w4, #5
    b.hs 7f
    ubfx w4, w3, #8, #2
    cmp  w4, #3
    b.hs 7f
    lsr  w7, w2, #16
    stp  x3, x30, [sp, #-16]!
    mov  w0, w3
    bl   qm_crc8
    ldp  x3, x30, [sp], #16
    cmp  w0, w7
    b.ne 7f
    mov  w0, w3
    mov  w1, #1
    ret
7:  mov  w0, #0
    mov  w1, #-1
    ret
8:  mov  w0, #0
    mov  w1, #0
    ret

.section .qr, "ax"
.global qm_cursor
qm_cursor:
    stp  x0, x30, [sp, #-16]!
    bl   qm_prepare_rows
    ldp  x0, x30, [sp], #16
    QLIT x10, qr_lit_ft
    ldrb w9, [x10]
    cmp  w9, #4
    b.eq 1f
    b    qm_cursor_dispatch
1:  QLIT x10, qr_lit_grade
    ldrb w9, [x10]
    and  w9, w9, #3
    POOLPTR x10, 0
    ldr  w20, [x10, w9, uxtw #2]
    ret

.section .qf2, "ax"
.global qm_crc8
qm_crc8:
    rev16 w0, w0
    mov  w1, #0
    mov  w5, #16
1:  lsr  w2, w1, #7
    ubfx w3, w0, #15, #1
    eor  w2, w2, w3
    neg  w2, w2
    and  w2, w2, #7
    eor  w1, w2, w1, lsl #1
    and  w1, w1, #0xFF
    lsl  w0, w0, #1
    subs w5, w5, #1
    b.ne 1b
    mov  w0, w1
    ret

.section .qf3, "ax"
.global qm_commit
qm_commit:
    LIT  x10, qm_lit_ft
    ldrb w9, [x10]
    cmp  w9, #4
    b.eq 1f
    b    qm_commit_dispatch
1:  ldr  w8, [x8, #0x18]
    LIT  x9, qm_lit_movie
    ldr  w9, [x9]
    cbnz w9, 8f
    POOLPTR x10, 0
    mov  w11, #0
1:  ldr  w12, [x10, w11, uxtw #2]
    cmp  w8, w12
    b.eq 2f
    add  w11, w11, #1
    cmp  w11, #4
    b.lo 1b
8:  ret
2:  str  x30, [sp, #-16]!
    LIT  x10, qm_lit_grade
    strb w11, [x10]
    mov  w0, w11
    mov  w1, #0
    bl   qm_store
    cbz  w0, 3f
    bl   EXT_SNOR_SAVE
3:  ldr  x30, [sp], #16
    ret

.section .qf4, "ax"
.global qm_summary
qm_summary:
    LIT  x10, qm_lit_ft
    ldrb w9, [x10]
    cmp  w9, #4
    b.eq 1f
    b    qm_summary_dispatch
1:  strb wzr, [sp, #0xc]
    LIT  x10, qm_lit_grade
    ldrb w9, [x10]
    and  w9, w9, #3
    POOLPTR x10, 0x10
    ldr  w8, [x10, w9, uxtw #2]
    ret

.section .qr, "ax"
.global qm_store
qm_store:
    stp  x19, x20, [sp, #-64]!
    stp  x21, x22, [sp, #16]
    stp  x23, x24, [sp, #32]
    str  x30, [sp, #48]
    and  w19, w0, #3
    mov  w22, w1
    mov  w6, #3
    cmp  w22, #12
    b.ne 10f
    mov  w6, #1
10: QLIT x20, qr_lit_word
    mov  w21, #64
1:  subs w21, w21, #1
    b.mi 8f
    ldr  w23, [x20]
    and  w1, w23, #0xFF
    cmp  w1, #1
    b.hi 8f
    mov  w0, w23
    bl   qm_decode
    tbnz w1, #31, 8f
    and  w0, w0, #0x1FFF
    orr  w0, w0, #0xC000
    lsr  w2, w0, w22
    and  w2, w2, w6
    cmp  w2, w19
    b.eq 8f
    lsl  w2, w6, w22
    bic  w0, w0, w2
    lsl  w2, w19, w22
    orr  w24, w0, w2
    mov  w0, w24
    bl   qm_crc8
    and  w1, w23, #0xFF
    orr  w1, w1, w24, lsl #8
    orr  w1, w1, w0, lsl #24
    ldxr w2, [x20]
    cmp  w2, w23
    b.ne 4f
    stxr w3, w1, [x20]
    cbnz w3, 1b
    mov  w0, #1
    b    9f
4:  clrex
    b    1b
8:  mov  w0, #0
9:  ldr  x30, [sp, #48]
    ldp  x23, x24, [sp, #32]
    ldp  x21, x22, [sp, #16]
    ldp  x19, x20, [sp], #64
    ret

.section .qf5, "ax"
.word 0
qm_lit_ft:      .quad 0x0A03E4DFE4
qm_lit_grade:   .quad 0x0A02BC5FE5
qm_lit_word:    .quad 0x0A03E4E134
qm_lit_movie:   .quad 0x0A03308BF0
qm_lit_raw:     .quad 0x0A02BC5FE7

.section .qr, "ax"
qm_cursor_dispatch:
    cmp  w9, #5
    b.eq qm_raw_cursor
    b    CAVE_TIER_CURSOR
qm_commit_dispatch:
    cmp  w9, #5
    b.eq qm_raw_commit
    b    CAVE_TIER_COMMIT
qm_summary_dispatch:
    cmp  w9, #5
    b.eq qm_raw_summary
    b    CAVE_TIER_TEXT

.global qm_raw_text
qm_raw_text:
    cmp  w9, #5
    b.ne 9f
    cmp  w8, #1
    b.eq 1f
    cmp  w8, #3
    b.eq 2f
    cbz  w8, 3f
    mov  w9, #2
    b    4f
1:  mov  w9, #0
    b    4f
2:  mov  w9, #1
    b    4f
3:  cmp  w0, #28
    mov  w9, #1
    csel w9, w0, w9, ls
    add  w9, w9, #3
4:  add  w10, w9, w9, lsl #1
    lsl  w10, w10, #1
    movz x11, #(0x408D4900 & 0xFFFF)
    movk x11, #(0x408D4900 >> 16), lsl #16
    add  x10, x11, w10, uxtw
    ldr  w11, [x10]
    ldrh w12, [x10, #4]
    cbz  x2, 5f
    str  x11, [x2]
5:  cbz  x3, 6f
    str  w12, [x3]
6:  ret
9:  b    CAVE_OG_TEXT

.global qm_prepare_rows
qm_prepare_rows:
    stp  x21, x22, [sp, #-32]!
    str  x30, [sp, #16]
    QLIT x10, qr_lit_ft
    ldrb w22, [x10]
    mov  x0, x19
    mov  w1, #0x3032
    bl   EXT_FIND_ROW
    tbnz w0, #31, 1f
    mov  w1, w0
    cmp  w22, #5
    cset w2, eq
    mov  x0, x19
    bl   EXT_SET_ROW_HIDDEN
1:  mov  x0, x19
    mov  w1, #0x33B3
    bl   EXT_FIND_ROW
    tbnz w0, #31, 2f
    mov  w1, w0
    cmp  w22, #5
    cset w2, eq
    mov  x0, x19
    bl   EXT_SET_ROW_HIDDEN
2:  ldr  x30, [sp, #16]
    ldp  x21, x22, [sp], #32
    ret

.global qm_raw_cursor
qm_raw_cursor:
    QLIT x10, qr_lit_raw
    ldrb w9, [x10]
    and  w9, w9, #1
    mov  w20, #0x3031
    mov  w8, #0x33AE
    cmp  w9, #0
    csel w20, w8, w20, ne
    ret

.global qm_hydrate
qm_hydrate:
    str  x30, [sp, #-16]!
    QLIT x1, qr_lit_word
    ldr  w0, [x1]
    bl   qm_decode
    mov  w7, w1
    ubfx w1, w0, #10, #2
    QLIT x2, qr_lit_grade
    strb w1, [x2, #-1]
    and  w1, w0, #3
    strb w1, [x2]
    cmp  w7, #1
    ubfx w1, w0, #12, #1
    mov  w3, #1
    csel w1, w1, w3, eq
    QLIT x2, qr_lit_raw
    strb w1, [x2]
    ldr  x30, [sp], #16
    ret

.global qm_raw_commit
qm_raw_commit:
    ldr  w8, [x8, #0x18]
    QLIT x9, qr_lit_movie
    ldr  w9, [x9]
    cbnz w9, 8f
    mov  w10, #0x3031
    cmp  w8, w10
    b.eq 1f
    mov  w10, #0x33AE
    cmp  w8, w10
    b.ne 8f
    mov  w11, #1
    b    2f
1:  mov  w11, #0
2:  str  x30, [sp, #-16]!
    QLIT x10, qr_lit_raw
    strb w11, [x10]
    mov  w0, w11
    mov  w1, #12
    bl   qm_store
    cbz  w0, 3f
    bl   EXT_SNOR_SAVE
3:  ldr  x30, [sp], #16
    ret
8:  ret

.global qm_raw_summary
qm_raw_summary:
    strb wzr, [sp, #0xc]
    QLIT x10, qr_lit_raw
    ldrb w9, [x10]
    and  w9, w9, #1
    movz w8, #0x5148
    movz w11, #0x5453
    movk w11, #0x0044, lsl #16
    cmp  w9, #0
    csel w8, w11, w8, ne
    ret

.balign 8
qr_lit_ft:      .quad 0x0A03E4DFE4
qr_lit_grade:   .quad 0x0A02BC5FE5
qr_lit_word:    .quad 0x0A03E4E134
qr_lit_movie:   .quad 0x0A03308BF0
qr_lit_raw:     .quad 0x0A02BC5FE7
