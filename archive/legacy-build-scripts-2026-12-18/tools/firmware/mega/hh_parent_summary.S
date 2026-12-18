/* hh_parent_summary.S: live "H/H+ RAW depth" value on Photo Shooting (v2).
 *
 * Installed in the page 0x1B (Photo Shooting) summary slot
 * 0x0A028EA338 = vtable[-1] of page handler block 0x0A028EA340.  That slot
 * holds the stock page row-value routine 0x405E6528 (registry entry
 * 0x449C8E60, +0x40 = 0x0A028EA340).  The same vtable[-1] shape is the
 * battery lane's checked Setup summary slot 0x0A028F0878 = vtable[-1] of
 * 0x0A028F0880 (page 0x2A1).
 *
 * The stub calls the stock routine first (so every stock row on page 0x1B
 * keeps its value), then updates only row item 0x46A0.  It reads the
 * checkable carrier 0x06000412 and shows the *applied* depth:
 *   carrier 1 (14-bit)  -> icon 0x0C0A, text 0x6031
 *   carrier 2 (12-bit)  -> icon 0x0C09, text 0x6032
 *   carrier 3 (Auto)    -> icon 0x0C07, text 0x6033
 *   carrier 4 (Sync)    -> icon follows the stock compression property
 *                          0x06000409 (1=lossless -> 0x0C0A, else 0x0C09),
 *                          text 0x6035
 *   unknown / 0         -> fail closed to the 14-bit entry.
 * The text ids resolve through the H/H+ text stub, which returns {ptr,
 * length} with the length excluding the terminator (trap 4).  The text branch
 * is guarded by the row's dynamic text context at +280, the same check stock
 * draw_toggle_summary (0x4051C4AC) makes; icon rows skip it.
 *
 * Regenerate:
 *   aarch64-elf-as -o /tmp/hp.o hh_parent_summary.S
 *   aarch64-elf-ld -Ttext=0x408EDA00 -e hh_parent_summary \
 *       --defsym=stock_summary=0x405E6528 --defsym=row_find=0x40514C00 \
 *       --defsym=prop_get=0x403F6118 --defsym=set_value=0x40400458 \
 *       --defsym=ICON_TABLE=0x408EDB00 --defsym=TEXT_TABLE=0x408EDB10 \
 *       -o /tmp/hp.elf /tmp/hp.o
 *   aarch64-elf-objcopy -O binary -j .text /tmp/hp.elf /tmp/hp.bin
 */

.section .text, "ax"
.global hh_parent_summary
hh_parent_summary:
    stp  x0, x1, [sp, #-0x50]!
    stp  x2, x3, [sp, #0x10]
    stp  x19, x30, [sp, #0x20]
    stp  x21, x22, [sp, #0x30]
    str  x23, [sp, #0x40]
    mov  x19, x0
    bl   stock_summary
    str  x0, [sp, #0x48]
    mov  w0, #0x0412
    movk w0, #0x0600, lsl #16
    bl   prop_get
    sub  w21, w0, #1
    cmp  w21, #3
    csel w21, w21, wzr, ls
    mov  w22, w21
    cmp  w0, #4
    b.ne 2f
    mov  w0, #0x0409
    movk w0, #0x0600, lsl #16
    bl   prop_get
    cmp  w0, #1
    mov  w22, #1
    b.ne 3f
    mov  w22, #0
3:
2:  mov  x0, x19
    mov  w1, #0x46a0
    mov  w2, #0x4917
    bl   row_find
    cbz  x0, 9f
    mov  x20, x0
    ldr  x10, =ICON_TABLE
    ldr  w1, [x10, w22, uxtw #2]
    mov  x0, x20
    bl   set_value
    ldr  x8, [x20, #280]
    cbz  x8, 9f
    ldr  x10, =TEXT_TABLE
    ldr  w11, [x10, w21, uxtw #2]
    str  w11, [x8, #8]
    orr  x12, x11, x11, lsl #32
    str  x12, [x8, #208]
    str  x12, [x8, #216]
    str  wzr, [x8, #224]
9:  ldr  x9, [sp, #0x48]
    ldp  x21, x22, [sp, #0x30]
    ldr  x23, [sp, #0x40]
    ldp  x19, x30, [sp, #0x20]
    ldp  x2, x3, [sp, #0x10]
    ldp  x0, x1, [sp], #0x50
    mov  x0, x9
    ret
