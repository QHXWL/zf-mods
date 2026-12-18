/* S1 proposal: ProRes RAW HQ (ft=5) UI caves, placed at 0x401FFB00 (verified zero, unreferenced,
   inside cold-boot RX 0x401A0000..0x40200000, after the baked tiers cave which ends at 0x401FFAD0). */
.section .text

/* --- A. text: tid 0x6015 "ProRes RAW HQ 12-bit (MOV)" -> 29 x {u64 ptr,u32 len,u32 0} @ 0x42966EA0 --- */
.global cave_prores_raw_text
cave_prores_raw_text:                    /* 0x401FFB00, hook 0x40338EE8 */
    mov  w8, #0x6015
    cmp  w1, w8
    b.ne PRORES_TX
    cmp  w0, #0x1c
    mov  w9, #1
    csel w9, w0, w9, ls
    mov  x10, #0x6ea0
    movk x10, #0x4296, lsl #16
    add  x10, x10, w9, uxtw #4
    ldr  x11, [x10]
    ldr  w12, [x10, #8]
    cbz  x2, 1f
    str  x11, [x2]
1:  cbz  x3, 2f
    str  w12, [x3]
2:  ret

/* --- B. ft=5 stale-NVRAM sanitizer: 0x05000E54 (size) in {4,5}, 0x05000E56 (rate) in {6,7,8} else (4,6) --- */
.balign 16
ft5_sanitize:
    stp  x21, x30, [sp, #-32]!
    str  x22, [sp, #16]
    mov  w0, #0xe54
    movk w0, #0x500, lsl #16
    bl   GET
    mov  w21, w0
    mov  w0, #0xe56
    movk w0, #0x500, lsl #16
    bl   GET
    mov  w22, w0
    /* size and rate are fixed independently (audit U1 #7): keep a legal size/rate as is */
    sub  w8, w21, #4                 /* size: 4 = FX, 5 = DX */
    cmp  w8, #1
    b.ls 1f
    mov  w0, #0xe54
    movk w0, #0x500, lsl #16
    mov  w1, #4
    bl   SET
1:  sub  w8, w22, #6                 /* rate: 6 = 30p, 7 = 25p, 8 = 24p */
    cmp  w8, #2
    b.ls 2f
    mov  w0, #0xe56
    movk w0, #0x500, lsl #16
    mov  w1, #6
    bl   SET
2:  ldr  x22, [sp, #16]
    ldp  x21, x30, [sp], #32
    ret

/* --- C. wrapper for single-property setter hook (0x410A205C) --- */
.balign 16
.global ft5_prop_entry
ft5_prop_entry:
    mov  w9, #0xe07
    movk w9, #0x600, lsl #16
    cmp  w0, w9
    b.ne NRAW_PROP                       /* every other id: byte-identical old path */
    stp  x19, x30, [sp, #-32]!
    str  x20, [sp, #16]
    mov  w20, w1
    bl   NRAW_PROP                       /* original setter + N-RAW sanitizer, returns bool */
    mov  w19, w0
    cmp  w20, #5
    b.ne 9f
    tbz  w19, #0, 9f
    bl   ft5_sanitize
9:  mov  w0, w19
    ldr  x20, [sp, #16]
    ldp  x19, x30, [sp], #32
    ret

/* --- D. wrapper for SET_MULTI hook (0x403F6148) --- */
.balign 16
.global ft5_sm_entry
ft5_sm_entry:
    stp  x19, x30, [sp, #-48]!
    stp  x20, x21, [sp, #16]
    str  x22, [sp, #32]
    mov  x19, x0
    mov  x20, x1
    mov  w21, w2
    bl   NRAW_SM                         /* original SET_MULTI + N-RAW sanitizer */
    mov  w22, w0
    tbz  w22, #0, 9f
    cbz  x19, 9f
    cbz  x20, 9f
    cbz  w21, 9f
    mov  w8, wzr
    mov  w10, #0xe07
    movk w10, #0x600, lsl #16
1:  ldr  w9, [x19, w8, uxtw #2]
    cmp  w9, w10
    b.ne 2f
    ldr  w9, [x20, w8, uxtw #2]
    cmp  w9, #5
    b.ne 9f
    bl   ft5_sanitize
    b    9f
2:  add  w8, w8, #1
    cmp  w8, w21
    b.cc 1b
9:  mov  w0, w22
    ldr  x22, [sp, #32]
    ldp  x20, x21, [sp, #16]
    ldp  x19, x30, [sp], #48
    ret
