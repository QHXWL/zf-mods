/* hh_release_stubs.S: H/H+ depth commit + readback for the v2 release lane.
 *
 * Linked at 0x408ED900: commit at +0x000, readback at +0x080.
 *
 * The checkable depth carrier is 0x06000412 (RAM 0x0A03E4AB4C, group 4
 * item 0x12, type 9, ROM default 0).  0x0600040B is not used: stock bank-3
 * readers (0x404E9638, 0x405EB570) already own that slot (ROM 0x158).
 *
 * The *applied* depth is the stock RAW compression property 0x06000409
 * (RAM 0x0A03E4AB28, ROM 3), whose stock writers are the RAW recording page
 * commit stubs 0x405F3430 (lossless=1), 0x405F3440 (HE*=3) and 0x405F3450
 * (HE=4).  The RAW pipeline reads it at 0x40856880 / 0x408568FC through
 * 0x40865248 and 0x40827584.  14-bit = lossless (1); 12-bit = high
 * efficiency (4).  Sync (carrier 4) never writes the compression property:
 * it mirrors the regular RAW recording setting.
 *
 * prop_set does not flush, so a committed row calls the stock synchronous
 * save entry 0x40FD920C (SNOR_SAVE).
 */
.section .text, "ax"
.global depth_commit, depth_summary

depth_commit:
    str  x19, [sp, #-0x20]!
    stp  x20, x30, [sp, #0x10]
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
    sub  w19, w8, w9
    cmp  w19, #3
    b.hi 9f
    add  w1, w19, #1
    mov  w0, #0x0412
    movk w0, #0x0600, lsl #16
    bl   prop_write
    cmp  w19, #3
    b.eq 8f
    mov  w1, #1
    cbz  w19, 7f
    mov  w1, #4
7:  mov  w0, #0x0409
    movk w0, #0x0600, lsl #16
    bl   prop_write
8:  bl   snor_save
9:  ldp  x20, x30, [sp, #0x10]
    ldr  x19, [sp], #0x20
    ret

/* Mirror the native current-item / checked-item protocol.  Carrier 1..4 maps
 * to item 0x46A1..0x46A4; unknown carriers fail closed to 0x46A1. */
.org 0x80
depth_summary:
    str  x20, [sp, #-0x20]!
    stp  x19, x30, [sp, #0x10]
    mov  x19, x0
    mov  w0, #0x0412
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
