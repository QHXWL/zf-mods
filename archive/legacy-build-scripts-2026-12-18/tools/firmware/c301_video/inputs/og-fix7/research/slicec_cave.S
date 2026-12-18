/* Slice C cave @ 0x41380000..0x413FFFFF (research prototype, not linked into any EG)
   +0x000 cave_og_text_entry   +0x050 cave_quality_vis   +0x0A0 cave_tier_cursor
   +0x0E0 cave_tier_commit     +0x140 cave_tier_text     +0x400 quality page rows (4 x 44 B)
   +0x800 PTP size map #2 (gen.py)  +0x1000 text index (29 x 11 x 16 B)  +0x3000 string pool  +0x10000 PNG pool
   Tier byte (shared with Part-E): RW .data VMA 0x0A02BC5FE0 (LMA 0x44C94FE0), 0 High 1 Fine 2 Normal 3 Basic */
.section .text
.macro TIERPTR reg
    movz \reg, #0x5FE0
    movk \reg, #0x02BC, lsl #16
    movk \reg, #0x000A, lsl #32
.endm

.global cave_og_text_entry
cave_og_text_entry:            /* hooked from 0x40338EE8; w0=lang w1=tid x2=&ptr x3=&len */
    mov  w8, #0x6009
    sub  w8, w1, w8
    cmp  w8, #11                /* 0x6009..0x6013 */
    b.hs 1f
    cmp  w0, #28
    mov  w9, #1                 /* out-of-range lang -> English (1), same as nraw/log3g10 caves */
    csel w9, w0, w9, ls
    mov  w10, #11
    madd w8, w9, w10, w8
    movz x10, #0x1000
    movk x10, #0x4138, lsl #16  /* text index 0x41381000 */
    add  x10, x10, w8, uxtw #4
    ldr  x11, [x10]
    ldr  w12, [x10, #8]
    cbz  x2, 2f
    str  x11, [x2]
2:  cbz  x3, 3f
    str  w12, [x3]
3:  ret
1:  b    ext_log3g10_text       /* Log3G10 -> N-RAW 0x401E88A0 -> link81 0x401DE680 */

.org 0x50
.global cave_quality_vis
cave_quality_vis:              /* replaces tail 'b 0x403BAFF0' @ 0x4057C9BC; x0=menu x1=list w2=7 w3=0 */
    stp  x19, x30, [sp, #-32]!
    str  x20, [sp, #16]
    mov  x19, x0
    bl   ext_hide_list          /* stock hide list (still hides 0x3030) */
    mov  w0, #0xe07
    movk w0, #0x600, lsl #16
    bl   ext_prop_get           /* GET(0x06000E07) */
    cmp  w0, #6
    cset w20, ne                /* hidden unless file type == N-RAW */
    mov  x0, x19
    mov  w1, #0x3030
    bl   ext_find_row
    mov  w1, w0
    mov  w2, w20
    mov  x0, x19
    bl   ext_set_row_hidden
    ldr  x20, [sp, #16]
    ldp  x19, x30, [sp], #32
    ret

.org 0xA0
.global cave_tier_cursor
cave_tier_cursor:              /* bl from 0x40576834 (4 NOPs follow); in w0 = GET(0x05000E58); out w20 = cursor iid */
    TIERPTR x10
    ldrb w9, [x10]
    cbz  w0, 1f
    mov  w20, #0x3031           /* High class (stock: any value != 0) */
    mov  w8, #0x33AE
    cmp  w9, #1
    csel w20, w8, w20, eq       /* Fine */
    ret
1:  mov  w20, #0x3032           /* Normal class */
    mov  w8, #0x33B3
    cmp  w9, #3
    csel w20, w8, w20, eq       /* Basic */
    ret

.org 0xE0
.global cave_tier_commit
cave_tier_commit:              /* b from 0x405768B0; x8 = selected row, w0 = 0x05000E58 */
    ldr  w8, [x8, #0x18]        /* row iid */
    mov  w9, #1
    mov  w11, #0x33AE
    cmp  w8, w11
    b.eq 1f
    mov  w9, #2
    mov  w11, #0x3032
    cmp  w8, w11
    b.eq 1f
    mov  w9, #3
    mov  w11, #0x33B3
    cmp  w8, w11
    b.eq 1f
    mov  w9, #0                 /* 0x3031 / anything else -> High */
1:  TIERPTR x10
    strb w9, [x10]
    cmp  w9, #2
    cset w1, lo                 /* 0x05000E58 = 1 for High/Fine, 0 for Normal/Basic */
    b    ext_prop_set           /* tail call, same as stock 'b 0x403F611C' */

.org 0x140
.global cave_tier_text
cave_tier_text:                /* bl from 0x4057CD50 (replaces strb wzr,[sp,#0xc]); w8 = "HIGH"/"NORM" */
    strb wzr, [sp, #0xc]        /* displaced instruction; bl leaves sp unchanged */
    TIERPTR x10
    ldrb w9, [x10]
    movz w11, #0x4948
    movk w11, #0x4847, lsl #16  /* "HIGH" */
    cmp  w8, w11
    b.ne 1f
    cmp  w9, #1
    b.ne 2f
    movz w8, #0x4946
    movk w8, #0x454E, lsl #16   /* "FINE" */
    ret
1:  movz w11, #0x4F4E
    movk w11, #0x4D52, lsl #16  /* "NORM" */
    cmp  w8, w11
    b.ne 2f
    cmp  w9, #3
    b.ne 2f
    movz w8, #0x4142
    movk w8, #0x4353, lsl #16   /* "BASC" */
2:  ret

.org 0x400
.global cave_quality_rows      /* copies of stock rows 0x439E41C8/0x439E41F4, word0 = label, word6 = iid */
cave_quality_rows:
    .word 0x6010,0xffff,0xffff,0,0x101000,0xffff,0x3031,0x20002,0xffffffff,0xffffffff,2  /* High quality */
    .word 0x6012,0xffff,0xffff,0,0x101000,0xffff,0x33AE,0x20002,0xffffffff,0xffffffff,2  /* Fine */
    .word 0x6011,0xffff,0xffff,0,0x101000,0xffff,0x3032,0x20002,0xffffffff,0xffffffff,2  /* Normal */
    .word 0x6013,0xffff,0xffff,0,0x101000,0xffff,0x33B3,0x20002,0xffffffff,0xffffffff,2  /* Basic */
cave_quality_rows_end:
.global cave_quality_events    /* page record +0x18 = u64[count] per-row event-table pointers (NOT rows end).
                                  Stock array 0x439E4220 = {0x43A21028 (0x3031), 0x43A211E8 (0x3032)}; tables are byte-identical. */
cave_quality_events:
    .quad 0x43A21028, 0x43A21028, 0x43A211E8, 0x43A211E8   /* High, Fine, Normal, Basic */
