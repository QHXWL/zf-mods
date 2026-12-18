/* Variant M: ProRes RAW (non-HQ, aprn, encoder type 5) is the fixed firmware default; no RAW HQ switch.
 * Same hooks, data layout and playback handling as variant I/L (prores_raw_quality_cave_v2.S), but the grade-byte
 * bit 2 test is gone: TYPE always 5, TPL always aprn, SHOOT key 5 always "ProRes RAW", RATE always the 2/3 table,
 * menu text tid 0x6015 always "ProRes RAW 12-bit (MOV)". Playback still tells aprh (old RAW HQ clips) from aprn
 * files by FourCC (stash 0xA04D83FD1 bit 6). Camera clip NZF_0432 proved type 5 encodes (tile scale 45 vs 15).
 * cave_rtype starts with `mov w9,#5` (0x528000a9): zf-prores.wlm reads 0x401FFE00 to detect this firmware.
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
cave_rtype:                     /* hook 0x40D21FCC (mov w9,#4): encoder type 5 = ProRes RAW (fixed) */
    mov  w9, #5
    b    RET_TYPE
    .balign 16
cave_rtpl:                      /* hook 0x40CF102C: stsd template aprn (fixed) */
    abs32 x1, aprn_tpl
    b    RET_TPL
    .balign 16
cave_rshoot:                    /* hook 0x40503010: shooting-display codec name, key 5 -> "ProRes RAW" */
    add  x9, x21, w22, uxtw #4
    ldr  w10, [x9]
    cmp  w10, #5
    b.ne 1f
    abs32 x9, raw_entry
1:  b    RET_SHOOT
    .balign 16
cave_rrate:                     /* hook 0x40D21A90: RAW rate row copy, 2/3 table (fixed) */
    mov  w8, #0x18
    movz x10, #(RATE_TBL & 0xffff)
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
