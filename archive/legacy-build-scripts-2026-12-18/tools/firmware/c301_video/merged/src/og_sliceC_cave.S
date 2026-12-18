/* Layer 1 — Slice C cave @ 0x401E9A40 (strictly < 0x401EA400)
   - cave_og_text_entry : hooks 0x40338EE8; resolves 0x6009..0x6013 from 0x40196000 (SPI-NOR XIP, outside VPU!)
   - cave_quality_vis   : hooks 0x4057C9BC; shows row 0x3030 iff file type == 6 (N-RAW) or 4 (ProRes 422, merged/src/qmenu.S)
   - cave_tier_cursor   : hooks 0x40576834; maps (0x05000E58, tier@0x0A02BC5FE4) -> cursor iid
   - cave_tier_commit   : hooks 0x405768B0; maps row iid -> tier, tail-branches to og_persist_commit @ 0x401EA400
   - cave_tier_text     : hooks 0x4057CD50; rewrites "HIGH"->"FINE" (tier==1) / "NORM"->"BASC" (tier==3)
   - cave_quality_rows  : 4 x 44 B subpage 0x4D row descriptors
   - cave_quality_events: 4 x 8 B per-row event-table pointers (followup-3 fix)

   Shared RW scratch:
     0x0A02BC5FE0 : og_kind (u32, Layer 2/3)
     0x0A02BC5FE4 : tier    (u8 in u32 slot: 0=High, 1=Fine, 2=Normal, 3=Basic)
*/
.section .text

.ifndef TEXT_IDX_VA
.equ TEXT_IDX_VA,        0x401FF400   /* merged build: as --defsym TEXT_IDX_VA=0x448D62E0 */
.endif

.macro TIERPTR reg
    movz \reg, #0x5FE4
    movk \reg, #0x02BC, lsl #16
    movk \reg, #0x000A, lsl #32
.endm

.global cave_og_text_entry
cave_og_text_entry:                 /* hooked from 0x40338EE8; w0=lang w1=tid x2=&ptr x3=&len */
    mov  w8, #0x6009
    sub  w8, w1, w8
    cmp  w8, #11                    /* 0x6009..0x6013 */
    b.hs 1f
    cmp  w0, #28
    mov  w9, #1                     /* out-of-range lang -> English (1) */
    csel w9, w0, w9, ls
    mov  w10, #11
    madd w8, w9, w10, w8
    movz x10, #(TEXT_IDX_VA & 0xFFFF)
    movk x10, #((TEXT_IDX_VA >> 16) & 0xFFFF), lsl #16
    add  x10, x10, w8, uxtw #3      /* compact 8-B entry: {u32 va_str, u32 byte_len} */
    ldr  w11, [x10]                 /* zero-extends 32-bit XIP VA -> 64-bit x11 */
    ldr  w12, [x10, #4]
    cbz  x2, 2f
    str  x11, [x2]
2:  cbz  x3, 3f
    str  w12, [x3]
3:  ret
1:  b    EXT_LOG3G10_TEXT           /* Log3G10 -> N-RAW 0x401E88A0 -> link81 0x401DE7D0 */

.balign 16
.global cave_quality_vis
cave_quality_vis:                   /* replaces tail 'b 0x403BAFF0' @ 0x4057C9BC; x0=menu x1=list w2=7 w3=0 */
    stp  x19, x30, [sp, #-32]!
    str  x20, [sp, #16]
    mov  x19, x0
    bl   EXT_HIDE_LIST              /* stock hide list */
    mov  w0, #0x0E07
    movk w0, #0x0600, lsl #16
    bl   EXT_PROP_GET               /* GET(0x06000E07) */
    sub  w8, w0, #4
    cmp  w8, #2                     /* ft 4/5/6: ProRes 422, ProRes RAW, N-RAW */
    cset w20, hi                    /* hidden for every other file type */
    mov  x0, x19
    mov  w1, #0x3030
    bl   EXT_FIND_ROW
    mov  w1, w0
    mov  w2, w20
    mov  x0, x19
    bl   EXT_SET_ROW_HIDDEN
    ldr  x20, [sp, #16]
    ldp  x19, x30, [sp], #32
    ret

.balign 16
.global cave_tier_cursor
cave_tier_cursor:                   /* bl from 0x40576834 (4 NOPs follow); in w0=GET(0x05000E58), out w20=cursor iid */
    TIERPTR x10
    ldrb w9, [x10]
    cbz  w0, 1f
    mov  w20, #0x3031               /* High class */
    mov  w8, #0x33AE
    cmp  w9, #1
    csel w20, w8, w20, eq           /* Fine */
    ret
1:  mov  w20, #0x3032               /* Normal class */
    mov  w8, #0x33B3
    cmp  w9, #3
    csel w20, w8, w20, eq           /* Basic */
    ret

.balign 16
.global cave_tier_commit
cave_tier_commit:                   /* b from 0x405768B0; x8=selected row, w0=0x05000E58 */
    ldr  w8, [x8, #0x18]            /* row iid */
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
    mov  w9, #0                     /* 0x3031 / default -> High */
1:  cmp  w9, #2
    cset w1, lo                     /* w1 = 1 for High/Fine, 0 for Normal/Basic */
    mov  w2, w9                     /* w2 = tier (0..3) for og_persist_commit */
    b    EXT_PERSIST_COMMIT         /* publish + prop_set(0x05000E58, w1) + rollback + SNOR save + realign */

.balign 16
.global cave_tier_text
cave_tier_text:                     /* bl from 0x4057CD50 (replaces strb wzr,[sp,#0xc]); w8="HIGH"/"NORM" */
    strb wzr, [sp, #0xc]            /* displaced instruction */
    TIERPTR x10
    ldrb w9, [x10]
    movz w11, #0x4948
    movk w11, #0x4847, lsl #16      /* "HIGH" */
    cmp  w8, w11
    b.ne 1f
    cmp  w9, #1
    b.ne 2f
    movz w8, #0x4946
    movk w8, #0x454E, lsl #16       /* "FINE" */
    ret
1:  movz w11, #0x4F4E
    movk w11, #0x4D52, lsl #16      /* "NORM" */
    cmp  w8, w11
    b.ne 2f
    cmp  w9, #3
    b.ne 2f
    movz w8, #0x4142
    movk w8, #0x4353, lsl #16       /* "BASC" */
2:  ret

.balign 16
.global cave_quality_rows
cave_quality_rows:
    .word 0x6010,0xffff,0xffff,0,0x101000,0xffff,0x3031,0x20002,0xffffffff,0xffffffff,2  /* High quality */
    .word 0x6012,0xffff,0xffff,0,0x101000,0xffff,0x33AE,0x20002,0xffffffff,0xffffffff,2  /* Fine */
    .word 0x6011,0xffff,0xffff,0,0x101000,0xffff,0x3032,0x20002,0xffffffff,0xffffffff,2  /* Normal */
    .word 0x6013,0xffff,0xffff,0,0x101000,0xffff,0x33B3,0x20002,0xffffffff,0xffffffff,2  /* Basic */

.global cave_quality_events
cave_quality_events:
    .quad 0x43A21028, 0x43A21028, 0x43A211E8, 0x43A211E8
