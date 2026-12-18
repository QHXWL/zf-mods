/* FIX6 R79 @ 0x401EF0FC (68-B zero gap between Cave A end 0x401EF0FC and C3-TXT-POOL 0x401EF140).
 * research/wf-pipeline/79-rec-control.md §5. UI record task combination check, size arm 0
 * (jt 0x43EA76C0[0], only entry 0x4071F6E8): stock demands LV size [x28+0x14] == 7.
 * N-RAW OG keeps in.size S+4 = 0 on purpose (group 4 = OGROWS), and its LV size is 3.
 * Accept size 3 only when S.type [x21+0x20] == 6 (N-RAW) and og_kind == 3.
 * Live: x21 = S (0x0A04754B20), x28 = 0x0A0474D8B8. w8/w9/NZCV dead at both targets
 * (0x4071F750 reloads w8, 0x4071F76C rewrites x9; 0x4071F9BC sets w0/w1). */
.equ OGKIND, 0x0A02BC5FE0
.text
.global og_r79
og_r79:
    ldr  w8, [x28, #0x14]        /* displaced */
    cmp  w8, #7
    b.eq 2f                      /* stock rule unchanged */
    cmp  w8, #3
    b.ne 1f
    ldr  w9, [x21, #0x20]
    cmp  w9, #6
    b.ne 1f
    movz x9, #(OGKIND & 0xFFFF)
    movk x9, #((OGKIND >> 16) & 0xFFFF), lsl #16
    movk x9, #((OGKIND >> 32) & 0xFFFF), lsl #32
    ldr  w9, [x9]
    cmp  w9, #3
    b.eq 2f
1:  b    UIREC_FAIL
2:  b    UIREC_OK
.global og_r79_end
og_r79_end:
