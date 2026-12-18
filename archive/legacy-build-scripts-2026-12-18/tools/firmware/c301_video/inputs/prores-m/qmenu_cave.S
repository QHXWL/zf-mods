/* Variant N — ProRes 422 quality in the camera's "Video quality" row (row 0x3030, subpage 0x4D).
   Linked at QM_VA (0x401E77A0, must end < 0x401E8000; free in M and in the Open Gate image).
   Mechanism = Open Gate Layer 1 (og_sliceC_cave.S / og_persist_cave.S, HW-verified), ProRes branch only:
   the row is shown only for file type 4 (ProRes 422); N-RAW (6) keeps the stock hidden row.

   State:
     grade byte  0x0A04D83FD0  bits 0..1 = 422 tier (0 HQ, 1 422, 2 LT, 3 Proxy), read by the baked tier caves
     settings word 0x0A03E4E134 (key 0x02000E25, SNOR page 0x0E; Open Gate's HW-verified carrier):
       byte 0 Nikon bool, bits 8..23 payload (z63patch v3: marker 0xC000, prores bits 0-1, nraw bits 10-11),
       bits 24..31 CRC-8(payload) (poly 7, init 0, low byte then high byte).

   External symbols (--defsym): EXT_PREV_TEXT, EXT_HIDE_LIST, EXT_PROP_GET, EXT_FIND_ROW, EXT_SET_ROW_HIDDEN,
   EXT_SNOR_SAVE, EXT_BOOT_REFRESH, EXT_REINIT_APPLY, QM_TXT_IDX, QM_COMMIT_RET (see build_zf_prores_qmenu.py). */
.section .text

.equ TID_FIRST, 0x6016             /* 0x6016 title, 0x6017..0x601A options */
.equ TID_COUNT, 5
.equ TID_SLOTS, 8                  /* + 3 file-type labels (grade 1..3) */

.macro GRADEPTR reg
    movz \reg, #0x3FD0
    movk \reg, #0x04D8, lsl #16
    movk \reg, #0x000A, lsl #32
.endm

.macro WORDPTR reg
    movz \reg, #0xE134
    movk \reg, #0x03E4, lsl #16
    movk \reg, #0x000A, lsl #32
.endm

/* ---- text: tids 0x6016..0x601A, else the chain M already had at 0x40338EE8 ---- */
.global qm_text_entry
qm_text_entry:                      /* w0=lang w1=tid x2=&ptr x3=&len */
    mov  w8, #0x6014                /* ProRes 422 file-type label follows the grade */
    cmp  w1, w8
    b.ne 5f
    GRADEPTR x10
    ldrb w8, [x10]
    ands w8, w8, #3
    b.eq 9f                         /* HQ: stock text */
    add  w8, w8, #(TID_COUNT - 1)   /* slots 5..7 */
    b    6f
5:  mov  w8, #TID_FIRST
    sub  w8, w1, w8
    cmp  w8, #TID_COUNT
    b.hs 9f
6:  cmp  w0, #28
    mov  w9, #1                     /* out-of-range language -> English */
    csel w9, w0, w9, ls
    mov  w10, #TID_SLOTS
    madd w8, w9, w10, w8
    movz x10, #(QM_TXT_IDX & 0xFFFF)
    movk x10, #((QM_TXT_IDX >> 16) & 0xFFFF), lsl #16
    add  x10, x10, w8, uxtw #3      /* {u32 va, u32 byte_len} */
    ldr  w11, [x10]
    ldr  w12, [x10, #4]
    cbz  x2, 1f
    str  x11, [x2]
1:  cbz  x3, 2f
    str  w12, [x3]
2:  ret
9:  b    EXT_PREV_TEXT

/* ---- row 0x3030 visibility: stock hide list, then hidden unless file type == 4 ---- */
.balign 16
.global qm_vis
qm_vis:                             /* replaces tail 'b 0x403BAFF0' @ 0x4057C9BC */
    stp  x19, x30, [sp, #-32]!
    str  x20, [sp, #16]
    mov  x19, x0
    bl   EXT_HIDE_LIST
    mov  w0, #0x0E07
    movk w0, #0x0600, lsl #16
    bl   EXT_PROP_GET
    cmp  w0, #4
    cset w20, ne
    mov  x0, x19
    mov  w1, #0x3030
    bl   EXT_FIND_ROW
    tbnz w0, #31, 1f                /* -1: row not on this page */
    mov  w1, w0
    mov  w2, w20
    mov  x0, x19
    bl   EXT_SET_ROW_HIDDEN
1:  ldr  x20, [sp, #16]
    ldp  x19, x30, [sp], #32
    ret

/* ---- subpage open: cursor on the current grade (row iid), w0 = GET(0x05000E58) ignored ---- */
.balign 16
.global qm_cursor
qm_cursor:                          /* bl from 0x40576834 (4 NOPs follow); out w20 = iid */
    GRADEPTR x10
    ldrb w9, [x10]
    and  w9, w9, #3
    adr  x10, qm_iids
    ldr  w20, [x10, w9, uxtw #2]
    ret

/* ---- parent summary (4-char field): file type 4 -> grade code, else stock ---- */
.balign 16
.global qm_summary
qm_summary:                         /* bl from 0x4057CD50 (replaces strb wzr,[sp,#0xc]); w8 = stock code */
    strb wzr, [sp, #0xc]            /* displaced instruction; only x9..x11 are free here (no calls) */
    movz x10, #0xDFE4               /* file type 0x06000E07 RAM slot 0x0A03E4DFE4 */
    movk x10, #0x03E4, lsl #16
    movk x10, #0x000A, lsl #32
    ldrb w9, [x10]
    cmp  w9, #4
    b.ne 1f
    GRADEPTR x10
    ldrb w9, [x10]
    and  w9, w9, #3
    adr  x10, qm_codes
    ldr  w8, [x10, w9, uxtw #2]
1:  ret

/* ---- settings word: decode (z63patch v2/v3, plain check) ----
   in w0 = word; out w0 = prores field (0..3) if valid, else 0; w1 = 1 valid record, 0 empty, -1 foreign */
.balign 16
.global qm_decode
qm_decode:
    lsr  w2, w0, #8
    cbz  w2, 8f                     /* EMPTY */
    and  w3, w2, #0xFFFF            /* payload */
    and  w4, w3, #0xE000
    cmp  w4, #0xA000
    mov  w5, #0xC000
    ccmp w4, w5, #4, ne             /* marker 0xA000 or 0xC000 */
    b.ne 7f
    lsr  w4, w3, #2
    and  w4, w4, #7
    cmp  w4, #5                     /* h265 < 5 */
    b.hs 7f
    lsr  w4, w3, #8
    and  w4, w4, #3
    cmp  w4, #3                     /* log < 3 */
    b.hs 7f
    tbnz w3, #12, 7f                /* open-gate bit: Zf has no bound records -> foreign */
    lsr  w7, w2, #16                /* stored check byte (word bits 24..31) */
    stp  x3, x30, [sp, #-16]!
    mov  w0, w3
    bl   qm_crc8                    /* clobbers w0-w2, w5, w6 */
    ldp  x3, x30, [sp], #16
    cmp  w0, w7
    b.ne 7f
    and  w0, w3, #3
    mov  w1, #1
    ret
7:  mov  w0, #0
    mov  w1, #-1
    ret
8:  mov  w0, #0
    mov  w1, #0
    ret

/* CRC-8 poly 7 init 0 over the 16-bit payload in w0 (low byte, then high byte) -> w0.
   Clobbers w0, w1, w2, w5, w6 only (callers keep w3, w4, w7). */
.balign 16
qm_crc8:
    mov  w1, #0
    mov  w6, #2
1:  and  w2, w0, #0xFF
    eor  w1, w1, w2
    mov  w5, #8
2:  lsl  w1, w1, #1
    tst  w1, #0x100
    mov  w2, #7
    csel w2, w2, wzr, ne
    eor  w1, w1, w2
    and  w1, w1, #0xFF
    subs w5, w5, #1
    b.ne 2b
    lsr  w0, w0, #8
    subs w6, w6, #1
    b.ne 1b
    mov  w0, w1
    ret

/* ---- store grade g (w0) into the prores field; keeps byte 0 and every other field.
   Returns w0 = 1 changed, 0 unchanged/refused. EMPTY + g == 0 writes nothing (stock SNOR stays identical). */
.balign 16
.global qm_store
qm_store:
    stp  x19, x20, [sp, #-32]!
    stp  x21, x30, [sp, #16]
    and  w19, w0, #3
    WORDPTR x20
    mov  w21, #64                   /* retry limit */
1:  subs w21, w21, #1
    b.mi 8f
    ldr  w0, [x20]
    and  w1, w0, #0xFF
    cmp  w1, #1
    b.hi 8f                         /* Nikon byte > 1: refuse */
    lsr  w2, w0, #8
    cbnz w2, 2f
    cbz  w19, 8f                    /* EMPTY and HQ: nothing to store */
    mov  w3, #0xC000                /* new v3 payload from EMPTY */
    b    3f
2:  str  w0, [sp, #-16]!
    bl   qm_decode
    ldr  w0, [sp], #16
    tbnz w1, #31, 8f                /* foreign: never overwrite */
    lsr  w3, w0, #8
    and  w3, w3, #0xFFFF
    and  w3, w3, #0x1FFF            /* v3 stays v3; v2 becomes v3 (Open Gate writes v3) */
    orr  w3, w3, #0xC000
    and  w4, w3, #3
    cmp  w4, w19
    b.eq 8f                         /* already this grade */
3:  and  w3, w3, #0xFFFFFFFC
    orr  w3, w3, w19
    str  w0, [sp, #-16]!
    mov  w0, w3
    bl   qm_crc8
    mov  w5, w0
    ldr  w0, [sp], #16
    and  w1, w0, #0xFF
    orr  w1, w1, w3, lsl #8
    orr  w1, w1, w5, lsl #24        /* new word */
    ldxr w4, [x20]
    cmp  w4, w0
    b.ne 4f                         /* changed under us: retry */
    stxr w6, w1, [x20]
    cbnz w6, 1b
    mov  w0, #1
    b    9f
4:  clrex
    b    1b
8:  mov  w0, #0
9:  ldp  x21, x30, [sp, #16]
    ldp  x19, x20, [sp], #32
    ret

/* ---- hydrate: grade bits 0..1 = prores field of a valid record, else 0 (HQ) ---- */
.balign 16
.global qm_hydrate
qm_hydrate:
    stp  x19, x30, [sp, #-16]!
    WORDPTR x1
    ldr  w0, [x1]
    bl   qm_decode
    GRADEPTR x1
    ldrb w2, [x1]
    and  w2, w2, #0xFC
    orr  w2, w2, w0
    strb w2, [x1]
    ldp  x19, x30, [sp], #16
    ret

.balign 16
.global qm_boot
qm_boot:                            /* bl from 0x40FD8A68 (was bl 0x40FDD178); keeps w0 */
    stp  x19, x30, [sp, #-16]!
    bl   EXT_BOOT_REFRESH
    mov  w19, w0
    bl   qm_hydrate
    mov  w0, w19
    ldp  x19, x30, [sp], #16
    ret

.balign 16
.global qm_reinit
qm_reinit:                          /* bl from 0x40FD8EA4 (was bl 0x40FDD268); keeps w0 */
    stp  x19, x30, [sp, #-16]!
    bl   EXT_REINIT_APPLY
    mov  w19, w0
    bl   qm_hydrate
    mov  w0, w19
    ldp  x19, x30, [sp], #16
    ret

/* ---- commit (T1-trace.md) ---- */
.include "qmenu_commit.inc"

/* ---- data ---- */
.balign 4
qm_iids:
    .word 0x3031, 0x33AE, 0x3032, 0x33B3          /* HQ, 422, LT, Proxy rows */
qm_codes:
    .ascii "HQ\0\0"
    .ascii "422\0"
    .ascii "LT\0\0"
    .ascii "PRXY"

.balign 8
.global qm_rows
qm_rows:                            /* 4 x 44 B subpage 0x4D rows (Open Gate layout), labels 0x6017..0x601A */
    .word 0x6017,0xffff,0xffff,0,0x101000,0xffff,0x3031,0x20002,0xffffffff,0xffffffff,2  /* ProRes 422 HQ */
    .word 0x6018,0xffff,0xffff,0,0x101000,0xffff,0x33AE,0x20002,0xffffffff,0xffffffff,2  /* ProRes 422 */
    .word 0x6019,0xffff,0xffff,0,0x101000,0xffff,0x3032,0x20002,0xffffffff,0xffffffff,2  /* ProRes 422 LT */
    .word 0x601A,0xffff,0xffff,0,0x101000,0xffff,0x33B3,0x20002,0xffffffff,0xffffffff,2  /* ProRes 422 Proxy */

.balign 8
.global qm_events
qm_events:
    .quad 0x43A21028, 0x43A21028, 0x43A211E8, 0x43A211E8

.global qm_end
qm_end:
