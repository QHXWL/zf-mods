    .text
    .balign 4
    .global battery_text
battery_text:
    mov     w8, #0x60c0
    cmp     w1, w8
    b.eq    1f
    b       previous_text
1:
    adr     x8, label
    mov     w9, #36
    str     x8, [x2]
    str     w9, [x3]
    ret

    .global stock_compound_render
stock_compound_render:
    sub     sp, sp, #0xc0
    b       continue_compound

    .section .rodata
    .balign 2
label:
    .hword  'B', 'a', 't', 't', 'e', 'r', 'y', ' ', 'p'
    .hword  'e', 'r', 'c', 'e', 'n', 't', 'a', 'g', 'e', 0
