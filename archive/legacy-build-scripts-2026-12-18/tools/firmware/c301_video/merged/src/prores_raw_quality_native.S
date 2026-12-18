/* Native ProRes RAW quality: state byte 0x0A02BC5FE7, 0 = HQ, 1 = Standard.
 * The six hook exits and playback stash sites retain the reviewed Variant I layout. */
.equ RATE_TBL, 0x42968000

.macro grade_addr reg
    movz \reg, #0x5fe7
    movk \reg, #0x02bc, lsl #16
    movk \reg, #0x000a, lsl #32
.endm
.macro stash_addr reg
    movz \reg, #0x5fe6
    movk \reg, #0x02bc, lsl #16
    movk \reg, #0x000a, lsl #32
.endm
.macro abs32 reg, sym
    movz \reg, #:abs_g0_nc:\sym
    movk \reg, #:abs_g1:\sym
.endm

.section .text, "ax"
.global _start
_start:
cave_rtype:
    grade_addr x9
    ldrb w9, [x9]
    ubfx w9, w9, #0, #1
    add  w9, w9, #4
    b    RET_TYPE
    .balign 16
cave_rtpl:
    grade_addr x1
    ldrb w1, [x1]
    tbnz w1, #0, 1f
    movz x1, #0x2a1a
    movk x1, #0x429b, lsl #16
    b    RET_TPL
1:  abs32 x1, aprn_tpl
    b    RET_TPL
    .balign 16
cave_rshoot:
    add  x9, x21, w22, uxtw #4
    ldr  w10, [x9]
    cmp  w10, #5
    b.ne 1f
    grade_addr x10
    ldrb w10, [x10]
    tbz  w10, #0, 1f
    abs32 x9, raw_entry
1:  b    RET_SHOOT
    .balign 16
cave_rrate:
    grade_addr x10
    ldrb w10, [x10]
    mov  w8, #0x18
    tbnz w10, #0, 1f
    movz x10, #0x4a00
    movk x10, #0x429b, lsl #16
    b    RET_RATE
1:  movz x10, #(RATE_TBL & 0xffff)
    movk x10, #(RATE_TBL >> 16), lsl #16
    b    RET_RATE
    .balign 16
cave_rparse:
    movz w8, #0x7268
    movk w8, #0x6170, lsl #16
    cmp  w0, w8
    b.eq 2f
    movz w8, #0x726e
    movk w8, #0x6170, lsl #16
    cmp  w0, w8
    b.eq 3f
    b    RET_PARSE_OTHER
2:  stash_addr x8
    ldrb w9, [x8]
    and  w9, w9, #0xffffffbf
    strb w9, [x8]
    b    RET_PARSE_RAW
3:  stash_addr x8
    ldrb w9, [x8]
    orr  w9, w9, #0x40
    strb w9, [x8]
    b    RET_PARSE_RAW
    .balign 16
cave_rplay:
    movz x10, #0xa8aa
    movk x10, #0x42a3, lsl #16
    mov  w8, #0x51
    movz w9, #0x5741
    stash_addr x11
    ldrb w11, [x11]
    tbnz w11, #6, 4f
    movk w9, #0x4820, lsl #16
    b    RET_PLAY
4:  mov  w8, wzr
    b    RET_PLAY
    .balign 16
cave_rtext:
    mov  w8, #0x6015
    cmp  w1, w8
    b.ne 9f
    grade_addr x9
    ldrb w9, [x9]
    tbz  w9, #0, 9f
    cmp  w0, #0x1c
    mov  w9, #1
    csel w9, w0, w9, ls
    abs32 x10, RAW_TXT_TBL
    add  x10, x10, w9, uxtw #4
    ldr  x11, [x10]
    ldr  w12, [x10, #8]
    cbz  x2, 1f
    str  x11, [x2]
1:  cbz  x3, 2f
    str  w12, [x3]
2:  ret
9:  b    TXT_CHAIN
code_end:

.section .rq_data, "a"
raw_entry:
    .quad 5
    .quad raw_name
raw_name:
    .asciz "ProRes RAW"
    .balign 16
aprn_tpl:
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
aprn_end:
