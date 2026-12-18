/* R4 proposal (NOT built into any image): Open Gate 4K 3:2 frame-size icon remap.
 * OG FIX7 publishes the 0x233E master of FX 4.0K 16:9 for OG (cave_233e_s3 0x401EEEA8 add #0x1F), so every master-keyed
 * icon consumer resolves OG to the 16:9 twin index 0x12..0x17. These two hooks swap only the icon index while
 * og_kind (0x0A02BC5FE0) == 3, using the 6-byte map below (stock index -> impossible-format slot index):
 *   0x12 H30 -> 0x02 (0x1609/0x160A)   0x13 N30 -> 0x03 (0x1619/0x161A)
 *   0x14 H25 -> 0x18 (0x1601/0x1602)   0x15 N25 -> 0x19 (0x16D3/0x16D4)
 *   0x16 H24 -> 0x1A (0x15FF/0x1600)   0x17 N24 -> 0x1B (0x16D1/0x16D2)
 * Slot indices are < 0x22, where the LV pair table 0x42A072A4 and the i-menu tile state list 0x0A02878198 use the
 * same index space [V: research/R4-og-icons.md §3].
 *
 * Hook L (LV OSD frame-size item 0x21, fn 0x40425CE8):
 *   site 0x40425E3C  `add x8, x8, w0, uxtw #2` (8b204908) -> `b cave_og_icon_lv`
 *   in: x8 = pair base (per file type), w0 = pair index; out: same, then resume at 0x40425E40.
 *   x9..x12 are dead at the site (next writes: w0, w1, w3, w2, w4; x30 reload) [V disasm 0x40425E3C..0x40425E58].
 * Hook T (i-menu frame-size tile icon getter 0x404E7680):
 *   site 0x404E774C  `b 0x404E6C20` (tail call, 17fffd35) -> `b cave_og_icon_tile`
 *   in: w0 = 0x233E, x1 = master map, w2 = count, x30 = getter's caller; out: w0 = tile state index.
 *   Remap only for the two ft6 maps (0x42A0760C/0x42A076A4) so a stale og_kind can never touch ProRes/H.265 tiles.
 */
.text
.global cave_og_icon_lv
cave_og_icon_lv:
    mov   x9, #0x72a4
    movk  x9, #0x42a0, lsl #16           /* N-RAW (type 6) pair base 0x42A072A4 */
    cmp   x8, x9
    b.ne  1f
    mov   x10, #0x5fe0
    movk  x10, #0x02bc, lsl #16
    movk  x10, #0x000a, lsl #32          /* og_kind 0x0A02BC5FE0 */
    ldr   w10, [x10]
    cmp   w10, #3
    b.ne  1f
    sub   w11, w0, #0x12
    cmp   w11, #5
    b.hi  1f
    adr   x12, og_icon_idx_map
    ldrb  w0, [x12, w11, uxtw]
1:  stp   x8, x30, [sp, #-16]!           /* slot 35 ui.icon_idx(w0 idx, x1 table, w2 where=0 LV) -> idx */
    mov   x1, x8
    mov   w2, #0
    bl    HK_ICON_IDX                    /* veneer of slot 35; clobbers x16/x17 + AAPCS caller-saved */
    ldp   x8, x30, [sp], #16
    add   x8, x8, w0, sxtw #2            /* replaced instruction (uxtw -> sxtw, T2e): slot 35 may return a signed index relative to x1 */
    b     LV_RESUME                      /* 0x40425E40 */

.global cave_og_icon_tile
cave_og_icon_tile:
    stp   x29, x30, [sp, #-32]!
    mov   x29, sp
    str   x1, [sp, #16]                  /* keep the map pointer across the call */
    bl    TILE_LOOKUP                    /* 0x404E6C20(w0=0x233E, x1=map, w2=count) -> w0 index (0 = not found) */
    ldr   x1, [sp, #16]
    mov   x9, #0x760c
    movk  x9, #0x42a0, lsl #16           /* ft6 High map 0x42A0760C */
    cmp   x1, x9
    b.eq  3f
    mov   x9, #0x76a4
    movk  x9, #0x42a0, lsl #16           /* ft6 Normal map 0x42A076A4 */
    cmp   x1, x9
    b.ne  2f
3:  mov   x10, #0x5fe0
    movk  x10, #0x02bc, lsl #16
    movk  x10, #0x000a, lsl #32
    ldr   w10, [x10]
    cmp   w10, #3
    b.ne  2f
    sub   w11, w0, #0x12
    cmp   w11, #5
    b.hi  2f
    adr   x12, og_icon_idx_map
    ldrb  w0, [x12, w11, uxtw]
2:  mov   w2, #1                         /* slot 35 where = tile; x1 = map pointer, still live */
    bl    HK_ICON_IDX
    ldp   x29, x30, [sp], #32
    ret

.balign 4
.global og_icon_idx_map                  /* declared data: a later module may repoint entries (hookable) */
og_icon_idx_map:
    .byte 0x02, 0x03, 0x18, 0x19, 0x1A, 0x1B
    .balign 4
