/* C3.01 H/H+ choice callbacks. Carrier 4 follows native RAW recording. */
.section .text, "ax"
.global depth_commit, depth_summary

depth_commit:
    ldr  x9, [x0]
    mov  w8, #44
    ldr  x10, [x9, #0x50]
    ldrh w11, [x9, #0x58]
    ldrh w9, [x9, #0x32]
    ldr  x10, [x10, #0x10]
    add  x9, x9, x11
    madd x8, x9, x8, x10
    ldr  w8, [x8, #0x18]
    mov  w9, #0x46a1
    sub  w8, w8, w9
    cmp  w8, #3
    b.hi 1f
    add  w1, w8, #1
    mov  w0, #0x040b
    movk w0, #0x0600, lsl #16
    b    prop_write
1:  ret

/* Replay the existing native current-item and checked-item protocol. */
.org 0x80
depth_summary:
    str  x20, [sp, #-0x20]!
    stp  x19, x30, [sp, #0x10]
    mov  x19, x0
    mov  w0, #0x040b
    movk w0, #0x0600, lsl #16
    bl   prop_read
    sub  w8, w0, #1
    cmp  w8, #3
    csel w8, w8, wzr, ls
    mov  w20, #0x46a1
    add  w20, w20, w8
    bl   current_gate
    cmp  w0, #1
    b.eq 1f
    mov  x0, x19
    mov  w1, w20
    bl   set_current
1:  mov  x0, x19
    mov  w1, w20
    mov  w2, #1
    ldp  x19, x30, [sp, #0x10]
    ldr  x20, [sp], #0x20
    b    set_checked
