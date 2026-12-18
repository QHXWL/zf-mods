/* Variant I: RAW quality switch v2 = variant H (prores_raw_quality_cave.S) + camera-menu text for ProRes RAW.
 *
 * Same six hooks and behaviour as H. Changes:
 *  - data (codec record, name, aprn template) moved to .rodata 0x42968200 (section .rq_data), so the RX page keeps
 *    room for the text wrapper; addresses built with movz/movk instead of adr.
 *  - cave_rtext: new front of the text lookup hook 0x40338EE8 (S1 chain 0x6015 -> 0x6014 -> Log3G10 -> link81).
 *    tid 0x6015 ("ProRes RAW HQ 12-bit (MOV)", file-type menu) with grade bit 2 set -> 29-language table RAW_TXT_TBL
 *    ("ProRes RAW 12-bit (MOV)"); anything else -> b TXT_CHAIN (0x401FFB00), registers untouched.
 * Switch: bit 2 of the zf-prores grade byte 0xA04D83FD0 (0 = RAW HQ = today's behaviour). Stash 0xA04D83FD1 bit 6.
 */
.equ RATE_TBL, 0x42968000

.macro grade_addr reg
    movz \reg, #0x3fd0
    movk \reg, #0x04d8, lsl #16
    movk \reg, #0x000a, lsl #32
.endm
.macro stash_addr reg
    movz \reg, #0x3fd1
    movk \reg, #0x04d8, lsl #16
    movk \reg, #0x000a, lsl #32
.endm
.macro abs32 reg, sym
    movz \reg, #:abs_g0_nc:\sym
    movk \reg, #:abs_g1:\sym
.endm

.section .text, "ax"
.global _start
_start:
cave_rtype:                     /* hook 0x40D21FCC (mov w9,#4): encoder type 4 = RAW HQ, 5 = RAW */
    grade_addr x9
    ldrb w9, [x9]
    ubfx w9, w9, #2, #1
    add  w9, w9, #4
    b    RET_TYPE
    .balign 16
cave_rtpl:                      /* hook 0x40CF102C: stsd template aprh (stock) / aprn */
    grade_addr x1
    ldrb w1, [x1]
    tbnz w1, #2, 1f
    movz x1, #0x2a1a
    movk x1, #0x429b, lsl #16
    b    RET_TPL
1:  abs32 x1, aprn_tpl
    b    RET_TPL
    .balign 16
cave_rshoot:                    /* hook 0x40503010: shooting-display codec name, key 5 -> "ProRes RAW" */
    add  x9, x21, w22, uxtw #4
    ldr  w10, [x9]
    cmp  w10, #5
    b.ne 1f
    grade_addr x10
    ldrb w10, [x10]
    tbz  w10, #2, 1f
    abs32 x9, raw_entry
1:  b    RET_SHOOT
    .balign 16
cave_rrate:                     /* hook 0x40D21A90: RAW rate row copy, 2/3 table when RAW */
    grade_addr x10
    ldrb w10, [x10]
    mov  w8, #0x18
    tbnz w10, #2, 1f
    movz x10, #0x4a00
    movk x10, #0x429b, lsl #16
    b    RET_RATE
1:  movz x10, #(RATE_TBL & 0xffff)
    movk x10, #(RATE_TBL >> 16), lsl #16
    b    RET_RATE
    .balign 16
cave_rparse:                    /* hook 0x40CEC398 (FourCC > 'aprg'): accept aprn like aprh, stash bit 6 = aprn */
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
cave_rplay:                     /* hook 0x4065A048 (playback label case 5) */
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
cave_rtext:                     /* hook 0x40338EE8: w0 = language, w1 = tid, x2 = &ptr, x3 = &len */
    mov  w8, #0x6015
    cmp  w1, w8
    b.ne 9f
    grade_addr x9
    ldrb w9, [x9]
    tbz  w9, #2, 9f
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
raw_entry:                      /* shooting-display codec record {key 5, name} */
    .quad 5
    .quad raw_name
raw_name:
    .asciz "ProRes RAW"
    .balign 16
aprn_tpl:                       /* 0x56 B: copy of 0x429B2A1A with FourCC aprn and name "Apple ProRes RAW" */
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
