/* Variant H: ProRes RAW quality switch (RAW HQ aprh <-> ProRes RAW aprn), baked, linked at 0x401FFE00.
 *
 * Research: build/zf-prores-raw-re-20261204/tier/T1-raw-quality.md (hook sites, type 5, template, labels) and
 * T2-aprn-format.md (aprn = same bitstream, FourCC/name differ; RAW ~ RAW HQ / 1.5).
 *
 * Switch: bit 2 of the zf-prores grade byte 0xA04D83FD0 (bits 0..1 = ProRes 422 tier, every tier-cave reader masks
 * with #3). Bit 2 clear (byte 0, no module) = RAW HQ, i.e. exactly today's output. Bit 2 set = ProRes RAW.
 * Record hooks (codec-1 / ProRes RAW only): TYPE, TPL, SHOOT, RATE. Playback hooks (always on, act only on aprn
 * files or ProRes RAW files): PARSE, PLAY. Stash 0xA04D83FD1 bit 6 = "last parsed ProRes RAW file is aprn".
 * Return addresses come from --defsym (RET_*).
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

.section .text, "ax"
.global _start
_start:
cave_rtype:                     /* +0x000  hook 0x40D21FCC (mov w9,#4): encoder type 4 = RAW HQ, 5 = RAW */
    grade_addr x9
    ldrb w9, [x9]
    ubfx w9, w9, #2, #1
    add  w9, w9, #4
    b    RET_TYPE               /* 0x40D21FD8: str w9,[x8,#0x18] */
    .balign 16
cave_rtpl:                      /* hook 0x40CF102C: stsd template, aprh (stock) or aprn */
    grade_addr x1
    ldrb w1, [x1]
    tbnz w1, #2, 1f
    movz x1, #0x2a1a
    movk x1, #0x429b, lsl #16   /* stock 0x429B2A1A */
    b    RET_TPL                /* 0x40CF103C */
1:  adr  x1, aprn_tpl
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
    adr  x9, raw_entry
1:  b    RET_SHOOT              /* 0x40503014; w10 and flags dead until the bl at 0x4050301C */
    .balign 16
cave_rrate:                     /* hook 0x40D21A90: RAW rate row copy (estimate/metadata only), scaled table */
    grade_addr x10
    ldrb w10, [x10]
    mov  w8, #0x18
    tbnz w10, #2, 1f
    movz x10, #0x4a00
    movk x10, #0x429b, lsl #16  /* stock 0x429B4A00 */
    b    RET_RATE               /* 0x40D21AA4: madd x8,x9,x8,x10 */
1:  movz x10, #(RATE_TBL & 0xffff)
    movk x10, #(RATE_TBL >> 16), lsl #16
    b    RET_RATE
    .balign 16
cave_rparse:                    /* hook 0x40CEC398 (FourCC > 'aprg'): accept aprn like aprh, remember which */
    movz w8, #0x7268
    movk w8, #0x6170, lsl #16   /* 'aprh' */
    cmp  w0, w8
    b.eq 2f
    movz w8, #0x726e
    movk w8, #0x6170, lsl #16   /* 'aprn' */
    cmp  w0, w8
    b.eq 3f
    b    RET_PARSE_OTHER        /* 0x40CEC3A8: avc1 / hvc1 / unsupported, as stock */
2:  stash_addr x8
    ldrb w9, [x8]
    and  w9, w9, #0xffffffbf
    strb w9, [x8]
    b    RET_PARSE_RAW          /* 0x40CEC418: descriptor {3,2} */
3:  stash_addr x8
    ldrb w9, [x8]
    orr  w9, w9, #0x40
    strb w9, [x8]
    b    RET_PARSE_RAW
    .balign 16
cave_rplay:                     /* hook 0x4065A048 (playback label case 5): "ProRes RAW HQ" or "ProRes RAW" */
    movz x10, #0xa8aa
    movk x10, #0x42a3, lsl #16
    mov  w8, #0x51
    movz w9, #0x5741
    stash_addr x11
    ldrb w11, [x11]
    tbnz w11, #6, 4f
    movk w9, #0x4820, lsl #16
    b    RET_PLAY               /* 0x4065A064; x11 rewritten at 0x4065A074 before any read */
4:  mov  w8, wzr
    b    RET_PLAY
    .balign 16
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
