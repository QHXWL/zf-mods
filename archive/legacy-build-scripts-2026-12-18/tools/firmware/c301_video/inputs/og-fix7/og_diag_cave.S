/* ============================================================================
 * Layer 2 FIX cave @ 0x401EDE20  (Nikon Zf C3.01, Layer 2 4K 3:2 Open Gate)
 *
 *   Window 0x401EDE20 .. 0x401EE000 (480 B). Stock = zero; base/L2 = zero after
 *   the base-build PNG that ends at 0x401EDE13 (IEND).
 *
 *   History: DIAG1 (JT3/JT4 x BE family ladder) all locked up; DIAG2/FIX2
 *   added the sensor-type fix with a tier ladder; HW (2026-12-04): OG LV works
 *   at tier 0 = sensor type 17 + still JT3/JT4 records + BE family 3.
 *   FIX3 collapses the ladder to that (16-FIX-PLAN-v2 §2.5 top row):
 *     - og_stype: OG always requests type 17 (no tier term),
 *     - JT3/JT4 pointers back to Slice A og_jt3/og_jt4 (builder),
 *     - DIAG-FAM hook removed (stock `mov w22,#3`).
 *   The tier byte is again only the Layer 1 bitrate tier.
 * ==========================================================================*/
.macro LDX reg, v
    movz \reg, #(\v & 0xFFFF)
    movk \reg, #((\v >> 16) & 0xFFFF), lsl #16
    movk \reg, #((\v >> 32) & 0xFFFF), lsl #32
.endm
.equ OGKIND, 0x0A02BC5FE0

.text

/* Sensor request type: B from 0x4113423C (displaced `mov w0,#9`, followed by
 * `ret` at 0x41134240). Leaf selector 0x4113412C, class 5 (movie), sub not in
 * 3..6. x0 = desc (dead), x8/x9/x10 dead scratch, NZCV dead (all 17 callers
 * compare w0 afresh). Gate = og_kind latch only (never *0x0A03CCB180).
 * og_kind == 3 -> type 17 (sensor mode 21: 6064x4040, OB 182, drive 153,
 * same 6.528 us line timing as type 9; HW-proven LV 2026-12-04). */
.global og_stype
og_stype:
    LDX  x9, OGKIND
    ldr  w9, [x9]
    mov  w0, #9                    /* stock */
    cmp  w9, #3
    b.ne 1f
    mov  w0, #17
1:  ret

/* FIX2 F3 - N-RAW buffer-headroom guard: B from 0x40D26218 (displaced
 * `ldr w10,[x21,#0x60]`; next 0x40D2621C `cmp w10,#3; b.hi 0x40D2632C`).
 * Size group 4 (4K 3:2 OG, only producer E53=3) skipped the guard; map it to
 * group 1 (4K FX row 0x429B4D00; rates 4..6 give 800 in rows 0 and 1 alike).
 * Uses w10 only; flags are redefined at 0x40D2621C. Groups 0..3 unchanged. */
.global og_hdrm
og_hdrm:
    ldr  w10, [x21, #0x60]
    cmp  w10, #4
    b.ne 1f
    mov  w10, #1
1:  b    HDRM_RET                  /* 0x40D2621C */

/* ==========================================================================
 * FIX4 (2026-12-04): og_kind writers decide from the LV *effective* format
 * properties instead of the lv_state object they are handed (i-menu lag:
 * reports 29/30/32/33). REC fixes for the OG record abort (reports 36/38/39).
 *   P1F1E = slot of LV prop 0x04001F1E (effective movie size; lv+0x360 source)
 *   P2112 = P1F1E + 0x3D8, slot of LV prop 0x2112 (effective ft; lv+0x370 src)
 * Hooks: A-SEL 0x4102FDAC -> og_select4, D-H10a 0x40EED5F8 -> og_cls1_4,
 *        REC-2 0x40D221EC -> og_rec_latch. FIX3 og_select/og_cls1 become dead.
 * All og_kind writes stay frozen while MOVIE_WORK != 0.
 * ==========================================================================*/
.equ MOVIE_WORK, 0x0A03308BF0
.equ P1F1E,      0x0A03E5C224
.equ MOVPAR,     0x0A03308C10

/* B from 0x4102FDAC (stock 0x4102FDA4: stp x19,x30,[sp,#-16]!; mov x19,x0).
 * og_kind = (props (6,3) && object ft 6) ? 3 : 0 (r33 C3). Plan return is
 * still decided from the object, exactly as FIX3 og_select.
 * Scratch x0,x1,x8..x14,NZCV (x13 dead after EXT_SEL, r33-bytes). */
.balign 4
.global og_select4
og_select4:
    LDX  x10, MOVIE_WORK
    ldr  w11, [x10]
    cbnz w11, 1f
    LDX  x12, P1F1E
    ldr  w13, [x12, #0x3D8]        /* effective ft */
    cmp  w13, #6
    ldr  w13, [x12]                /* effective size */
    ccmp w13, #3, #0, eq
    ldr  w13, [x19, #0x370]        /* object ft */
    ccmp w13, #6, #0, eq
    mov  w13, #3
    csel w13, w13, wzr, eq
    LDX  x12, OGKIND
    str  w13, [x12]
1:  ldr  w8, [x19, #0x370]
    cmp  w8, #6
    b.ne 2f
    ldr  w1, [x19, #0x360]
    cmp  w1, #3
    b.ne 2f
    ldrb w9, [x19, #0xC]
    mov  w0, #11
    mov  w14, #13
    cmp  w9, #0
    csel w0, w14, w0, eq           /* ([x19+0xC]==0) ? 13 : 11 */
    ldp  x19, x30, [sp], #16
    ret
2:  b    EXT_SEL                   /* 0x401E81E0 z52 selector */

/* B from 0x40EED5F8 (displaced `ldr w8,[x9,w8,sxtw #2]`, x19 = lv_state).
 * Same register set as FIX3 og_cls1: w8, x9(in), w15, x16, w17, NZCV.
 * REC-1': a movie build with +4 or +0x14 set (plan 0x13/0/0x14, no og_select)
 * KEEPS og_kind while the effective props are (6,3), else writes 0. */
.balign 4
.global og_cls1_4
og_cls1_4:
    mov  w17, w8
    LDX  x16, MOVIE_WORK
    ldr  w16, [x16]
    cbnz w16, 3f
    mov  w15, wzr
    ldr  w16, [x19]                /* mode 1 = movie */
    cmp  w16, #1
    b.ne 2f
    ldr  w16, [x19, #4]
    cbnz w16, 4f
    ldrb w16, [x19, #0x14]
    cbnz w16, 4f
    LDX  x16, P1F1E
    ldr  w15, [x16, #0x3D8]
    cmp  w15, #6
    ldr  w15, [x16]
    ccmp w15, #3, #0, eq
    mov  w15, #3
    csel w15, w15, wzr, eq
2:  LDX  x16, OGKIND
    str  w15, [x16]
3:  ldr  w8, [x9, w17, sxtw #2]    /* displaced AF class table load */
    cmp  w17, #2
    b.ne 1f
    LDX  x16, OGKIND
    ldr  w16, [x16]
    cbz  w16, 1f
    mov  w8, wzr                   /* OG + area 4 -> class 0 */
1:  b    CLS1_RET                  /* 0x40EED604 */
4:  LDX  x16, P1F1E                /* keep path */
    ldr  w15, [x16, #0x3D8]
    cmp  w15, #6
    ldr  w15, [x16]
    ccmp w15, #3, #0, eq
    mov  w15, wzr
    b.eq 3b                        /* props OG: keep og_kind */
    b    2b                        /* else store 0 */

/* REC-2': B from 0x40D221EC (displaced `str w19,[x22]` = MOVIE_WORK := 1;
 * x9/x10/NZCV dead after bl 0x40CA41C8). N-RAW params && props (6,3) ->
 * og_kind := 3 just before the freeze engages. Returns to 0x40D221F0. */
.balign 4
.global og_rec_latch
og_rec_latch:
    LDX  x9, MOVPAR
    ldr  w10, [x9, #0x6c]
    cmp  w10, #2
    b.ne 1f
    LDX  x9, P1F1E
    ldr  w10, [x9, #0x3D8]
    cmp  w10, #6
    ldr  w10, [x9]
    ccmp w10, #3, #0, eq
    b.ne 1f
    LDX  x9, OGKIND
    mov  w10, #3
    str  w10, [x9]
1:  str  w19, [x22]
    b    REC_RET                   /* 0x40D221F0 */

.global og_diag_end
og_diag_end:
