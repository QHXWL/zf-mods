/* hooks_v2.S: block HK, linked at layout.hk_va with a checked relocation trampoline.
 *   veneers 0..36 (8 B each: mov w16,#8*i ; b hk_tail) | hk_tail | hk_id | okf_id | okf_sel/cls/rec/icls | og_0045_g | veneers 37..41
 * Externs (ld --defsym): ICLS_EQ 0x40F43754, ICLS_NE 0x40F439C0 (og_icls exits), OG45_6K 0x401EED5C (og_0045 size-6 arm),
 * OG45_RESUME 0x410707E0.  The veneer count and layout are asserted by merged/hooks.py against merged/slots.py. */
.include "zf_common.inc"
.text
.global hk_veneers, hk_tail, hk_id, okf_id, okf_sel, okf_cls, okf_rec, okf_icls, og_0045_g

/* x16/x17 are the only registers used; x0..x15, x18, x30, NZCV are untouched. */
hk_veneers:
.set hk_i, 0
.rept 37
    mov  w16, #(8 * hk_i)
    b    hk_tail
.set hk_i, hk_i + 1
.endr

hk_tail:
    LDX  x17, HOOKTAB
    ldr  x16, [x17, x16]
    br   x16

hk_id:                                 /* default of ui.icon_idx */
    ret

okf_id:                                /* default of og.classify: return the firmware decision unchanged */
    mov  w0, w2
    ret

/* og.classify call stubs: u32 slot(u32 ctx, void *obj, u32 fw_kind) -> og_kind (R6 okf_proto.S, §4.2). */
/* ctx 0: og_select4, BL from 0x401EDEA4 (was `str w13,[x12]`). w13 = FIX7 decision, x19 = LV object. */
okf_sel:
    stp  x29, x30, [sp, #-16]!
    mov  w2, w13
    mov  x1, x19
    mov  w0, #0
    bl   hk_veneers
    LDX  x12, OGKIND
    str  w0, [x12]
    ldp  x29, x30, [sp], #16
    ret
/* ctx 1: og_cls1_4, BL from 0x401EDF48 (was `str w15,[x16]`). x9, w17 live after; w15 = FIX7 decision. */
okf_cls:
    stp  x29, x30, [sp, #-32]!
    stp  x9, x17, [sp, #16]
    mov  w2, w15
    mov  x1, x19
    mov  w0, #1
    bl   hk_veneers
    LDX  x16, OGKIND
    str  w0, [x16]
    ldp  x9, x17, [sp, #16]
    ldp  x29, x30, [sp], #32
    ret
/* ctx 2: og_rec_latch, BL from 0x401EDFE8 (was `str w19,[x22]` = MOVIE_WORK := 1). obj = NULL, decision = og_kind. */
okf_rec:
    stp  x29, x30, [sp, #-16]!
    LDX  x9, OGKIND
    ldr  w2, [x9]
    mov  x1, xzr
    mov  w0, #2
    bl   hk_veneers
    LDX  x9, OGKIND
    str  w0, [x9]
    str  w19, [x22]                    /* displaced: MOVIE_WORK := 1 */
    ldp  x29, x30, [sp], #16
    ret
/* ctx 3: og_icls exit `8:` (word at 0x401EA758 becomes `b okf_icls`). Live: x0, x8, x9, x30; x20 = lv.
 * Result != 0 -> class-change route, else the stock exit. */
okf_icls:
    stp  x0, x8, [sp, #-32]!
    stp  x9, x30, [sp, #16]
    mov  x1, x20
    mov  w2, wzr
    mov  w0, #3
    bl   hk_veneers
    mov  w10, w0
    ldp  x9, x30, [sp, #16]
    ldp  x0, x8, [sp], #32
    cbnz w10, 1f
    b    ICLS_EQ
1:  b    ICLS_NE

/* og_0045 (b.eq at 0x401EED30, size 6): 6048x4032 only for og_kind 6; otherwise the stock size-6 table values. */
og_0045_g:
    LDX  x10, OGKIND
    ldr  w10, [x10]
    cmp  w10, #6
    b.eq og45_6k_trampoline
    mov  w10, #6
    b    OG45_RESUME

/* veneers of slots 37 (lv.readout) and 38..41 (pc.frames/submit/ring_free/write), outside the contiguous run: same form. */
.global hk_veneer37
hk_veneer37:
.set hk_i, 37
.rept 5
    mov  w16, #(8 * hk_i)
    b    hk_tail
.set hk_i, hk_i + 1
.endr
og45_6k_trampoline:
    b OG45_6K
