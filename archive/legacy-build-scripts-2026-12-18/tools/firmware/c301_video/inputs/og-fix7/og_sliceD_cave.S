/* ===========================================================================
 * Layer 2 Slice D cave — Open Gate N-RAW 3:2 Live View / AF / Magnify / Lit / Grid
 * Nikon Zf C3.01, base EG build zf-nraw-z52-log3g10-20261202 (sha256 c6f08a8e…c0f3).
 *
 * Linked at 0x401EA840 with `aarch64-elf-ld -Ttext 0x401EA840 --defsym …`.
 * HARD BUDGET: window 0x401EA840 .. 0x401EB000  ->  total <= 0x7C0 (1984 B).
 * The window is confirmed all-zero in the base EG (1984 B, verified this build).
 *
 * Covers the 4K 3:2 Open Gate slice (4032x2688, size==3, og_kind==3) and the
 * 6K slice (size==6, og_kind==6) with one og_kind-keyed predicate.
 *
 * ---- Design (per research/fresh-re-3-lv-photo-af-zoom.md §5) ---------------
 *  §5.2  Unified, race-free OG_PRED: EVERY hook keys ONLY on the one-shot latch
 *        og_kind (0x0A02BC5FE0), written synchronously by og_select. We NEVER
 *        read *0x0A03CCB180's ft/size fields — those belong to a subsystem that
 *        commits its object asynchronously (§4), which is what made the old
 *        GUARD_LIVE_OG race crash instantly. Scratch register: x16 only.
 *  §5.1  og_disp_size: hook the SINGLE fallback caller 0x4102A734 (bl leaf),
 *        gated (w0==4 && w1==2) + OG_PRED -> area 0 (1024x680 3:2), then tail
 *        b to the stock leaf 0x4102C68C (z63 parity). 0x4102B2E8 / 0x40EEE390
 *        are deliberately NOT hooked.
 *  §5.3  og_af_family: require area 4 AND plan type in {10,11,12,13} (the N-RAW
 *        movie plan types; 10/12 = 6K-equiv, 11/13 = 4K-equiv) AND og_kind != 0.
 *        The type gate stops a stale og_kind from reaching Photo AF (Audit 5
 *        D5-C1) while still admitting the 6K 10/12 arm.
 *
 * AF grid adapter (og_af_grid, Audit 5 §4 D5-H2) probes the area-0 3:2 record via
 * the stock grid fn 0x40F07DA8 and falls back to the stock area-4 record when the
 * area-0 record is all-zero.
 *
 * Every mid-function B adapter re-executes the displaced word and touches only
 * x16/x17 (+ NZCV / the one value register it is meant to override).
 * =========================================================================== */

    .macro OG_PRED fail
    movz x16, #0x5fe0
    movk x16, #0x02bc, lsl #16
    movk x16, #0x000a, lsl #32     /* x16 = &og_kind (0x0A02BC5FE0) */
    ldr  w16, [x16]                /* og_kind: 0 = not Open Gate, 3 = 4K, 6 = 6K */
    cbz  w16, \fail                /* written synchronously by og_select (no async race) */
    .endm

    .text

/* H1: B from 0x41020940 (displaced `cmp w12,#4`); w1 = plan area, w12 = w1-4.
 * OG + area 4 -> C=1 so `b.hs 0x41020970` at 0x41020944 skips the 16:9 crop. */
    .global og_af_fwd_crop
og_af_fwd_crop:
    cmp  w1, #4
    b.ne 1f
    OG_PRED 1f
    cmp  w12, w12                  /* Z=1,C=1 -> b.hs taken -> no 16:9 crop */
    b    FWD_RET
1:  cmp  w12, #4                   /* stock compare */
    b    FWD_RET

/* H2: B from 0x41021730 (displaced `cmp w15,#4`); w14 = plan area, w15 = w14-4. */
    .global og_af_inv_crop
og_af_inv_crop:
    cmp  w14, #4
    b.ne 1f
    OG_PRED 1f
    cmp  w15, w15                  /* C=1 -> b.hs 0x41021748 taken -> no 16:9 crop */
    b    INV_RET
1:  cmp  w15, #4
    b    INV_RET

/* H3: B from 0x4102EC30 (fn entry; displaced `b 0x401E8170`); w0 = plan type, w1 = area.
 * Family 0 ((0,0)/(1,1)) only for area 4 + N-RAW movie plan type {10,11,12,13}
 * + og_kind != 0; otherwise tail to the nraw timing cave. (fresh-re-3 §5.3) */
    .global og_af_family
og_af_family:
    cmp  w1, #4
    b.ne 1f
    cmp  w0, #10                   /* 6K-equivalent arm (og_kind==6) */
    b.eq 2f
    cmp  w0, #11                   /* 4K-equivalent arm (og_kind==3) */
    b.eq 2f
    cmp  w0, #12                   /* 6K-equivalent arm */
    b.eq 2f
    cmp  w0, #13                   /* 4K-equivalent arm */
    b.ne 1f
2:  OG_PRED 1f                     /* og_kind != 0 */
    mov  w0, wzr                   /* family 0 */
    ret                            /* caller's x30 (fn-entry hook) */
1:  b    NRAW_TIMING               /* stock: nraw cave_sensor_timing_entry 0x401E8170 */

/* H4: BL from the SINGLE fallback caller 0x4102A734 (displaced `bl 0x4102C68C`);
 * w0 = area, w1 = row. OG + (area 4, row 2) -> area 0 (3:2 1024x680), then tail
 * b to the stock leaf. b (not bl) keeps x30 = 0x4102A738, so the leaf's own ret
 * returns to the caller. (fresh-re-3 §5.1, z63 single-caller parity) */
    .global og_disp_size
og_disp_size:
    cmp  w0, #4
    b.ne 1f
    cmp  w1, #2
    b.ne 1f
    OG_PRED 1f
    mov  w0, wzr                   /* area 0 row 2 = 1024x680 (3:2) */
1:  b    DISP_FN                   /* stock display-size leaf 0x4102C68C */

/* H5: B from 0x4038FC24 (fn entry; displaced `stp x23,x22,[sp,#-0x30]!`); w2 flag.
 * OG -> clear bit 0 so the magnify-bounds selector takes the stock 3:2 rows. */
    .global og_zoom_entry
og_zoom_entry:
    OG_PRED 1f
    and  w2, w2, #0xfffffffe       /* w21!=0 path: choose 3:2 rows */
1:  stp  x23, x22, [sp, #-0x30]!
    b    ZOOM_RET

/* H6: BL from 0x4038FC48 (displaced `bl 0x403F6118`, w0 = prop 0x1F8C = movie?).
 * OG + movie(1) -> return 2 so the w21==0 path also selects the 3:2 rows. */
    .global og_zoom_movie_get
og_zoom_movie_get:
    stp  x29, x30, [sp, #-16]!
    bl   PROP_GET
    cmp  w0, #1
    b.ne 1f
    OG_PRED 1f
    mov  w0, #2                    /* w22 != 1 -> 3:2 rows */
1:  ldp  x29, x30, [sp], #16
    ret

/* H7a-e: BL from the 5 magnify/navigator 0x1F24 getter calls (displaced
 * `bl 0x403F6118`). OG + area 4 -> area 0 for the magnify size lookup. */
    .global og_prop_get_1f24
og_prop_get_1f24:
    stp  x29, x30, [sp, #-16]!
    bl   PROP_GET
    cmp  w0, #4
    b.ne 1f
    OG_PRED 1f
    mov  w0, wzr
1:  ldp  x29, x30, [sp], #16
    ret

/* H8: B from 0x40EF5238 (displaced `str w8,[sp,#0x88]`); w8 = AF local area.
 * Join of the 0x1F24 getter and the override producer; OG + area 4 -> 0. */
    .global og_afa_join
og_afa_join:
    cmp  w8, #4
    b.ne 1f
    b    AFA_EXT                   /* FIX7: area 4 -> og_afe decides (E53 when N-RAW idle, else og_kind) */
    nop
    nop
    nop
    nop                            /* layout kept: og_afa_og stays at 0x401EA9A8 */
    .global og_afa_og
og_afa_og:
    mov  w8, wzr
    .global og_afa_keep
og_afa_keep:
1:  str  w8, [sp, #0x88]
    b    AFA_RET

/* H9a: B from 0x40EF145C (displaced `ldr w8,[x9,w8,sxtw #2]`); lit table load.
 * index = area-1; OG + index 3 (area 4) + value 4 (16:9) -> 0 (photo 3:2). */
    .global og_lit1
og_lit1:
    mov  w17, w8                   /* save index */
    ldr  w8, [x9, w8, sxtw #2]
    cmp  w17, #3
    b.ne 1f
    cmp  w8, #4
    b.ne 1f
    OG_PRED 1f
    mov  w8, wzr
1:  b    LIT1_RET

/* H9b: B from 0x40EF3DFC (displaced `ldr w8,[x9,w8,sxtw #2]`). */
    .global og_lit2
og_lit2:
    mov  w17, w8
    ldr  w8, [x9, w8, sxtw #2]
    cmp  w17, #3
    b.ne 1f
    cmp  w8, #4
    b.ne 1f
    OG_PRED 1f
    mov  w8, wzr
1:  b    LIT2_RET

/* H10a: B from 0x40EED5F8 (displaced `ldr w8,[x9,w8,sxtw #2]`); AF class table.
 * First sync og_kind (0x0A02BC5FE0) from the NEW lv_state (x19) being built (iff MOVIE_WORK==0),
 * because lv_state construction runs BEFORE og_select (0x4102FDAC) on mode switches!
 * index = area-2; OG + index 2 (area 4) -> class 0. */
    .global og_cls1
og_cls1:
    mov  w17, w8
    /* Sync og_kind from live x19 (new lv_state) iff MOVIE_WORK (0x0A03308BF0) == 0 */
    movz x16, #0x8bf0
    movk x16, #0x0330, lsl #16
    movk x16, #0x000a, lsl #32
    ldr  w16, [x16]
    cbnz w16, 3f
    mov  w15, wzr
    ldr  w16, [x19, #0x000]        /* mode: 1 == movie */
    cmp  w16, #1
    b.ne 2f
    ldr  w16, [x19, #0x004]
    cbnz w16, 2f
    ldrb w16, [x19, #0x014]
    cbnz w16, 2f
    ldr  w16, [x19, #0x370]        /* file type: 6 == N-RAW */
    cmp  w16, #6
    b.ne 2f
    ldr  w16, [x19, #0x360]        /* size: 3 == 4K 3:2 */
    cmp  w16, #3
    b.ne 2f
    mov  w15, #3
2:  movz x16, #0x5fe0
    movk x16, #0x02bc, lsl #16
    movk x16, #0x000a, lsl #32
    str  w15, [x16]
3:  ldr  w8, [x9, w17, sxtw #2]
    cmp  w17, #2
    b.ne 1f
    OG_PRED 1f
    mov  w8, wzr
1:  b    CLS1_RET

/* H10b: B from 0x40EF9CA0 (displaced `ldr w8,[x8,w9,sxtw #2]`); base x8, index w9. */
    .global og_cls2
og_cls2:
    ldr  w8, [x8, w9, sxtw #2]
    cmp  w9, #2
    b.ne 1f
    OG_PRED 1f
    mov  w8, wzr
1:  b    CLS2_RET

/* H11 (D5-H2): BL from the 13 callers of the AF-grid record loader 0x40F07DA8
 * (x0 = req, x1 = out). OG + area 4 + z63 kind<=8 rule -> probe the area-0 (3:2)
 * record; if that record is all-zero, fall back to the stock area-4 record.
 * (Audit 5 §4 D5-H2.) 0x40F07DA8 reads only req+0..+0x13 and writes only *out,
 * so the on-stack req copy is safe. */
    .global og_af_grid
og_af_grid:
    stp  x29, x30, [sp, #-0x60]!
    mov  x29, sp
    stp  x19, x20, [sp, #0x10]
    mov  x19, x0                   /* req */
    mov  x20, x1                   /* out */
    ldr  w16, [x0, #0xc]           /* area */
    cmp  w16, #4
    b.ne 8f
    ldr  w16, [x0]                 /* z63 kind<=8 rule: (req[0]&~1)==0xC */
    and  w16, w16, #0xfffffffe
    cmp  w16, #0xc
    b.ne 4f
    ldr  w16, [x0, #8]
    sub  w16, w16, #1
    cmp  w16, #0x4b                /* 76-entry kind table bound */
    b.hi 4f
    movz x17, #0x2020
    movk x17, #0x02b7, lsl #16
    movk x17, #0x000a, lsl #32     /* x17 = 0x0A02B72020 */
    ldr  x16, [x17, w16, sxtw #3]
    cmp  x16, #8
    b.hi 8f                        /* kind > 8 -> stock */
4:  OG_PRED 8f
    ldp  x16, x17, [x19]           /* copy req (0x1C bytes), area := 0 */
    stp  x16, x17, [sp, #0x20]
    ldr  x16, [x19, #0x10]
    str  x16, [sp, #0x30]
    ldr  w16, [x19, #0x18]
    str  w16, [sp, #0x38]
    str  wzr, [sp, #0x2c]          /* req[+0xC] area -> 0 */
    add  x0, sp, #0x20
    add  x1, sp, #0x40
    bl   GRID                      /* probe area-0 record */
    ldp  x16, x17, [sp, #0x40]
    orr  x16, x16, x17
    ldr  x17, [sp, #0x50]
    orr  x16, x16, x17
    ldr  w17, [sp, #0x58]
    orr  x16, x16, x17
    cbz  x16, 8f                   /* area-0 record all-zero -> stock */
    add  x0, sp, #0x20             /* re-emit area-0 record into the real out */
    mov  x1, x20
    bl   GRID
    b    9f
8:  mov  x0, x19                   /* stock path */
    mov  x1, x20
    bl   GRID
9:  ldp  x19, x20, [sp, #0x10]
    ldp  x29, x30, [sp], #0x60
    ret

    .global og_sliceD_end
og_sliceD_end:
