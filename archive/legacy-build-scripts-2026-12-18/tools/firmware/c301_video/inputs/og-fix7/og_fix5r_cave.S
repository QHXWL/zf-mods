/* FIX5 record-abort discriminator cave @ 0x401EABA8 (Slice D tail, < 0x401EAC00)
 * R1a og_d22: 0x3B/0x22 (writer create status != 0) -> movie-task bit 0x800
 *             (UI reason 2) instead of 0x1000 (UI reason 3 "interrupted")
 * R1b og_d06: 0x3B/6 (card/time pre-check) -> upper bit 0x1000 (UI reason 1)
 *             instead of 0x4000 (UI reason 3)
 * Both only when effective props are (ft 6, size 3). Scratch x9,x10,x11,NZCV
 * (the next insn at both sites is `bl 0x40C002A0(x0, w1)`, so caller-saved
 * registers, NZCV and x30 are dead). */
.macro LDX reg, v
    movz \reg, #(\v & 0xFFFF)
    movk \reg, #((\v >> 16) & 0xFFFF), lsl #16
    movk \reg, #((\v >> 32) & 0xFFFF), lsl #32
.endm
.equ P1F1E, 0x0A03E5C224
.text
.global og_d22
og_d22:                      /* BL from 0x40D2486C (displaced mov w1,#0x1000) */
    mov  w1, #0x1000
    mov  w11, #0x800
    b    og_dsel
.global og_d06
og_d06:                      /* BL from 0x40D1F744 (displaced mov w1,#0x4000) */
    mov  w1, #0x4000
    mov  w11, #0x1000
og_dsel:
    LDX  x9, P1F1E
    ldr  w10, [x9, #0x3D8]
    cmp  w10, #6
    ldr  w10, [x9]
    ccmp w10, #3, #0, eq
    csel w1, w11, w1, eq
    ret
.global og_fix5r_end
og_fix5r_end:
