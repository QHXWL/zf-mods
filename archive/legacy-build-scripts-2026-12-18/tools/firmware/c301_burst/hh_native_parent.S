/* hh_native_parent.S: parent-row summary for "H/H+ RAW depth".
 *
 * Hooks the stock RAW recording page (page 0x34) current-value routine at
 * 0x405E7F90.  That routine is the one that reads Data Store 0x06000409 and
 * updates the selected compression row.  Our stub first updates the parent row
 * (item 0x46A0, on the same page) with a valid stock option icon chosen from
 * carrier 0x0600040B, then re-executes the replaced prologue and resumes stock
 * code at 0x405E7F9C.
 *
 * Only x30 and x0-x3 need saving across the inserted calls (x19-x23 are
 * callee-saved by the stock helpers), so the 0x40 frame keeps the whole stub
 * below 0x408D8000.
 *
 * Regenerate:
 *   aarch64-elf-as -o /tmp/hp.o hh_native_parent.S
 *   aarch64-elf-ld -Ttext=0x408D7F60 \
 *       --defsym stock_find_row=0x40514C00 --defsym stock_set_value=0x40400458 \
 *       --defsym stock_ds_read=0x403F6118 --defsym site_continue=0x405E7F9C \
 *       -o /tmp/hp.elf /tmp/hp.o
 *   aarch64-elf-objcopy -O binary -j .text /tmp/hp.elf /tmp/hp.bin
 */

.extern stock_find_row
.extern stock_set_value
.extern stock_ds_read
.extern site_continue

.section .text, "ax"
.global hh_parent_summary
hh_parent_summary:
    stp  x0, x1, [sp, #-0x40]!
    stp  x2, x3, [sp, #0x10]
    str  x30, [sp, #0x28]
    mov  w1, #0x46a0
    mov  w2, #0x4917
    bl   stock_find_row
    cbz  x0, 1f
    str  x0, [sp, #0x20]
    mov  w0, #0x40b
    movk w0, #0x600, lsl #16
    bl   stock_ds_read
    mov  w1, #0xc0b
    cmp  w0, #1
    b.eq 2f
    mov  w1, #0xc0c
    cmp  w0, #2
    b.eq 2f
    mov  w1, #0x14e3
    cmp  w0, #3
    b.eq 2f
    mov  w1, #0xc0b
2:  ldr  x0, [sp, #0x20]
    bl   stock_set_value
1:  ldr  x30, [sp, #0x28]
    ldp  x2, x3, [sp, #0x10]
    ldp  x0, x1, [sp], #0x40
    str  x20, [sp, #-0x20]!
    stp  x19, x30, [sp, #0x10]
    mov  x19, x0
    b    site_continue
