/* Quality-aware selection among existing Nikon/Z5II/Open Gate artwork IDs.
 * External return/call symbols are resolved by the checked two-pass linker. */
.macro LDX reg, v
    movz \reg, #(\v & 0xFFFF)
    movk \reg, #((\v >> 16) & 0xFFFF), lsl #16
    movk \reg, #((\v >> 32) & 0xFFFF), lsl #32
.endm

.macro QUALITY_REMAP reg
    mov  w17, wzr
    LDX  x12, 0x0A03E4DFE4
    ldr  w12, [x12]
    cmp  w12, #4
    b.eq .Lremap_422\@
    cmp  w12, #5
    b.ne .Lremap_done\@
    LDX  x13, 0x0A02BC5FE7
    ldrb w13, [x13]
    and  w13, w13, #1
    adr  x14, praw_quality_pairs
    b    .Lremap_loop\@
.Lremap_422\@:
    LDX  x13, 0x0A02BC5FE5
    ldrb w13, [x13]
    lsr  w13, w13, #1
    adr  x14, pr422_quality_pairs
.Lremap_loop\@:
    ldr  w15, [x14], #4
    cbz  w15, .Lremap_done\@
    and  w16, w15, #0xffff
    lsr  w15, w15, #16
    cmp  \reg, w16
    b.eq .Lremap_hit\@
    cmp  \reg, w15
    b.ne .Lremap_loop\@
.Lremap_hit\@:
    cmp  w13, #0
    csel \reg, w16, w15, ne
    mov  w17, #1
.Lremap_done\@:
.endm

.text
.global badge_icon_idx
badge_icon_idx:
    QUALITY_REMAP w8
    cbz  w17, 1f
    str  w8, [x0]
1:  smaddl x8, w8, w10, x9
    b    ICON_IDX_RESUME

.global badge_icon_val
badge_icon_val:
    QUALITY_REMAP w0
    cmp  w11, w8
    csel w11, w0, wzr, gt
    b    ICON_VAL_RESUME

.global badge_icon_indirect
badge_icon_indirect:
    QUALITY_REMAP w8
    cmp  w8, w9
    b    ICON_INDIRECT_RESUME

.global badge_menu_set_icon
badge_menu_set_icon:
    QUALITY_REMAP w1
    str  x20, [sp, #-0x20]!
    b    MENU_SET_RESUME

.global badge_praw_imenu
badge_praw_imenu:
    LDX  x8, 0x0A02BC5FE7
    ldrb w8, [x8]
    and  w8, w8, #1
    movz x0, #0x7f4c
    movk x0, #0x42a0, lsl #16
    adr  x9, praw_imenu_plain
    cmp  w8, #0
    csel x0, x0, x9, eq
    mov  w1, #6
    b    PRAW_IMENU_RESUME

.global badge_fs_menu_icons
badge_fs_menu_icons:
    cmp  w0, #6
    b.ne 10f
    b    FS_NRAW
10: cmp  w0, #5
    b.eq 1f
    cmp  w0, #4
    b.eq 2f
    b    FS_DONE
1:  adr  x23, praw_fs_menu_pairs
    mov  w22, #6
    b    3f
2:  adr  x23, pr422_fs_menu_pairs
    mov  w22, #9
3:  mov  w21, #0x4917
4:  mov  x0, x19
    ldp  w1, w20, [x23], #8
    mov  w2, w21
    bl   FIND_WIDGET
    cbz  x0, 5f
    mov  w1, w20
    bl   MENU_SET_ICON
5:  subs w22, w22, #1
    b.ne 4b
    b    FS_DONE

.balign 8
.global praw_quality_pairs
praw_quality_pairs:
    .hword 0x1630,0x162f, 0x162e,0x162d, 0x162c,0x162b
    .hword 0x163c,0x163b, 0x163a,0x1639, 0x1638,0x1637
    .hword 0x15e5,0x15e3, 0x15e6,0x15e4, 0x15e1,0x15df, 0x15e2,0x15e0
    .hword 0x15dd,0x15db, 0x15de,0x15dc, 0x15fd,0x15fb, 0x15fe,0x15fc
    .hword 0x15f9,0x15f7, 0x15fa,0x15f8, 0x15f5,0x15f3, 0x15f6,0x15f4
    .hword 0x1669,0x1642, 0x16d8,0x162a, 0x16d7,0x1629
    .hword 0x1619,0x1609, 0x161a,0x160a, 0x16d3,0x1601, 0x16d4,0x1602
    .hword 0x16d1,0x15ff, 0x16d2,0x1600
    .word 0

.global pr422_quality_pairs
pr422_quality_pairs:
    .hword 0x10f0,0x10ef, 0x10f2,0x10f1, 0x10f4,0x10f3
    .hword 0x1346,0x1263, 0x1347,0x1264
    .hword 0x114c,0x114b, 0x114e,0x114d
    .hword 0x0761,0x075f, 0x0762,0x0760, 0x0765,0x0763, 0x0766,0x0764
    .hword 0x0769,0x0767, 0x076a,0x0768, 0x0ac4,0x09fd, 0x0ac5,0x09ff
    .hword 0x0ac6,0x09fe, 0x0ac7,0x0a00, 0x0583,0x0585, 0x0584,0x0586
    .hword 0x0587,0x0589, 0x0588,0x058a, 0x0806,0x0804, 0x0807,0x0805
    .hword 0x080a,0x0808, 0x080b,0x0809, 0x0ce3,0x0ce4, 0x0ce5,0x0ce6
    .hword 0x0ce7,0x0ce8, 0x0ce9,0x0cea, 0x0ceb,0x0cec
    .word 0

.global praw_imenu_plain
praw_imenu_plain:
    .word 0,0x56, 1,0x58, 2,0x5a, 3,0x64, 4,0x66, 5,0x68

.balign 8
praw_fs_menu_pairs:
    .word 0x3020,0x1630, 0x3021,0x162e, 0x3022,0x162c
    .word 0x3023,0x163c, 0x3024,0x163a, 0x3025,0x1638
pr422_fs_menu_pairs:
    .word 0x2f7b,0x1347, 0x2f7c,0x1346, 0x2f7d,0x10f4
    .word 0x2f7e,0x10f2, 0x2f7f,0x10f0, 0x2f80,0x114e
    .word 0x2f81,0x114c, 0x2f82,0x0ceb, 0x2f83,0x0ce9
