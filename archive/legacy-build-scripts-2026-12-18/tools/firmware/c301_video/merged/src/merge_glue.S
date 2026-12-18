/* merge_glue.S: shared glue of the merged build, linked at 0x401FFCE0 (168 B; the hook veneers moved to hooks_v2.S, HOOKS-PLAN §4.1).
 * Externs (ld --defsym): AFA_OG 0x401EA9A8, AFA_KEEP 0x401EA9AC (OG og_afa_og / og_afa_keep).
 * Layout: og_afe +0x00 (120), r_get0 +0x78, r_get1 +0x90. */
.include "zf_common.inc"
.text

/* og_afe (FIX7 + ft-6 gate): D-H8 og_afa_join area-4 exit (CAVE-D 0x401EA994 `b og_afe`). Scratch x16, NZCV.
 * Not recording and N-RAW movie LV plan (class 8) and effective ft == 6: window follows the synchronous E53 slot
 * (E53==3 -> 3:2 else 16:9). Otherwise og_kind decides (FIX6/stock-L2 rule). ft 5 (ProRes RAW) is never OG here. */
.global og_afe
og_afe:
    LDX  x16, MOVIE_WORK
    ldr  w16, [x16]
    cbnz w16, 2f
    LDX  x16, PLANCLS
    ldr  w16, [x16]
    cmp  w16, #8
    b.ne 2f
    LDX  x16, FTSLOT
    ldr  w16, [x16]
    cmp  w16, #6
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

/* ProRes RAW record-table getters (hooks 0x4102EA08 / 0x41030B8C): x8 = table VMA, w0 = 16 rows, [x1] = ptr. */
.global r_get0
r_get0:
    LDX  x8, RTAB0
    mov  w0, #16
    str  x8, [x1]
    ret
.global r_get1
r_get1:
    LDX  x8, RTAB1
    mov  w0, #16
    str  x8, [x1]
    ret
