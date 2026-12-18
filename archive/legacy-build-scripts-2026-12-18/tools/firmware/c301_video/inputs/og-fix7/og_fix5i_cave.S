/* FIX5 i-menu cave @ 0x401EA648 (free tail after SNOR persist cave; < 0x401EA800)
 * Spec 44 §2 with the 45-verify-fix5-cause corrections:
 * I1 og_stype5 : sensor type. Not recording AND plan class [0x0A03CCB174]==8
 *                (N-RAW movie): effective props (ft 6, size 3) decide.
 *                Otherwise og_kind decides (== FIX4 og_stype, keeps the C3
 *                hardening for non-N-RAW plans and the record freeze).
 * I2 og_icls   : equal-plan-class branch 0x40F43750 of LV handler 0x40F42D38
 *                (route B: copy-back 0x40F43598 makes the compare "equal").
 *                Force the class-change route (applier 0x40F4A598 ->
 *                0x40FFE660) when props say OG and the sensor is still on a
 *                16:9 movie type (9, 0xA..0xD). 16:9 direction OFF (FIX4 HW
 *                proves i-menu OG->16:9 correct).
 * I3 og_idif   : contingent, not hooked.
 */
.macro LDX reg, v
    movz \reg, #(\v & 0xFFFF)
    movk \reg, #((\v >> 16) & 0xFFFF), lsl #16
    movk \reg, #((\v >> 32) & 0xFFFF), lsl #32
.endm
.equ OGKIND,     0x0A02BC5FE0
.equ MOVIE_WORK, 0x0A03308BF0
.equ P1F1E,      0x0A03E5C224      /* eff. size; +0x3D8 = eff. ft (0x2112) */
.equ SREQ,       0x0A02ADA888      /* sensor request word, low32 = type   */
.equ PLANCLS,    0x0A03CCB174      /* LV plan class (8 = N-RAW movie)     */
.text

/* I1: B from 0x4113423C (stock `mov w0,#9`; next 0x41134240 ret).
 * Leaf has no frame/BL: x30 = caller LR, our ret == stock ret.
 * Scratch x8,x9,x10, NZCV (as FIX4 og_stype).                           */
.global og_stype5
og_stype5:
    LDX  x9, MOVIE_WORK
    ldr  w10, [x9]
    cbnz w10, 4f                 /* recording: frozen og_kind (FIX4) */
    LDX  x9, PLANCLS
    ldr  w10, [x9]
    cmp  w10, #8
    b.ne 4f                      /* not N-RAW plan: og_kind (FIX4) */
    LDX  x9, P1F1E
    ldr  w10, [x9, #0x3D8]
    cmp  w10, #6
    ldr  w10, [x9]
    ccmp w10, #3, #0, eq
    b    og_e53s              /* FIX6 F6-S: props not (6,3) -> E53 slot */
4:  LDX  x9, OGKIND
    ldr  w8, [x9]
    cmp  w8, #3
og_stype_sel:
2:  mov  w0, #9
    b.ne 3f
    mov  w0, #0x11
3:  ret

/* og_flip: BL from og_icls (x30 dead there). Uses x10,x11,x12, NZCV.
 * w11 = 1 (and og_kind := 3) when not recording, eff ft 6, eff size 3 and
 * sensor type in {9, 0xA, 0xB, 0xC, 0xD}; else w11 = 0.                 */
og_flip:
    LDX  x10, MOVIE_WORK
    ldr  w11, [x10]
    cbnz w11, 9f
    LDX  x10, P1F1E
    ldr  w11, [x10, #0x3D8]
    cmp  w11, #6
    b.ne 9f
    ldr  w11, [x10]
    cmp  w11, #3
    b.ne og_e53f              /* FIX6 F6-F: props size != 3 -> E53 slot */
og_flip_sreq:
    LDX  x10, SREQ
    ldr  w12, [x10]
    sub  w12, w12, #9
    cmp  w12, #4
    b.hi 9f                      /* not a 16:9 movie read-out */
    mov  w11, #3
    LDX  x10, OGKIND
    str  w11, [x10]
    mov  w11, #1
    ret
og_flip_no:
9:  mov  w11, wzr
    ret

/* I2: B from 0x40F43750 (displaced `b.ne 0x40F439C0`; flags from
 * 0x40F4374C cmp w9,w0). Live: x0 (new class), x8, x9, x20. x10..x12 and
 * NZCV dead on both continuations (r44 §2.4, r45 bytes §3).             */
.global og_icls
og_icls:
    b.eq 1f
    b    ICLS_NE                 /* stock: class changed */
1:  cmp  w0, #8
    b.ne 8f
    ldr  w10, [x20, #0x370]
    cmp  w10, #6
    b.ne 8f
    bl   og_flip
    cbz  w11, 8f
    b    ICLS_NE                 /* force re-plan + sensor request */
8:  b    ICLS_EQ                 /* stock light path */

.global og_fix5i_end
og_fix5i_end:

/* ---------------- FIX6 (research/wf-pipeline/77-lv-control.md §6.1/§6.3) ----------------
 * F6 "E53 intent": OG intent = props size==3 OR E53 slot==3. E53 (0x0A03E4E21C) is written
 * synchronously by the setter 0x40FDC570; the props lag one change (FIX5 HW).
 * og_e53s @ 0x401EA75C: from og_stype5; x9 = P1F1E, flags = (ft6 && size3). Scratch x8,x10,NZCV.
 * og_e53f @ 0x401EA780: from og_flip; scratch x11,x12,NZCV; back to the SREQ check or the no-arm. */
.equ E53SLOT,    0x0A03E4E21C
.equ FTSLOT,     0x0A03E5C5FC      /* = P1F1E + 0x3D8 (eff. ft) */
.global og_e53s
og_e53s:
    b.eq  og_stype_sel
    ldr   w10, [x9, #0x3d8]
    cmp   w10, #6
    LDX   x8, E53SLOT
    ldr   w8, [x8]
    ccmp  w8, #3, #0, eq
    b     og_stype_sel
.global og_e53f
og_e53f:
    LDX   x12, E53SLOT
    ldr   w11, [x12]
    cmp   w11, #3
    b.ne  og_flip_no
    b     og_flip_sreq

/* F6-D/FIX7 og_afe @ 0x401EA79C: D-H8 og_afa_join (Cave D) area-4 exit lands here.
 * Not recording and N-RAW movie LV plan (class 8): the window follows the synchronous E53 slot both ways
 *   (E53==3 -> 3:2, else 16:9). FIX6 used og_kind first, which lags on i-menu OG->16:9
 *   (window stayed 3:2 over a 16:9 read-out until the next switch, HW 2026-12-04).
 * Recording or other ft: og_kind decides (FIX6/stock-L2 rule). Scratch x16, NZCV. */
.global og_afe
og_afe:
    LDX  x16, MOVIE_WORK
    ldr  w16, [x16]
    cbnz w16, 2f
    LDX  x16, PLANCLS              /* applied LV plan class: 8 = N-RAW movie LV (photo/H.265 -> og_kind rule) */
    ldr  w16, [x16]
    cmp  w16, #8
    b.ne 2f
    LDX  x16, E53SLOT
    ldr  w16, [x16]
    cmp  w16, #3
    b.eq AFA_OG
    b    AFA_KEEP
2:  LDX  x16, OGKIND
    ldr  w16, [x16]
    cbz  w16, AFA_KEEP
    b    AFA_OG
.global og_fix6_end
og_fix6_end:
