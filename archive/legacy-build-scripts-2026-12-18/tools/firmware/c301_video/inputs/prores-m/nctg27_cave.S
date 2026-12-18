/* Variant J: NCTG tag 0x27 (ZR parity), chained after the tag-0x26 serializer.
 * Source: build/zf-prores-raw-re-20261204/nctg/N1-nctg-0x27.md §4.2.
 * Installed by repointing .data VMA 0xA02979318 (LMA 0x44A48318; tag-0x26 descriptor +0x20)
 * from 0x406D3D88 (generic serializer) to cave_nctg27_ser.
 * Called from 0x406D0DF4 as fn(x0=S, x1=&off, x2=&len, x3=desc26); returns w0 bit 0 = continue.
 * 0x27 value from the 0x26 value just written: 3 (HLG) -> 2, 4 (Log3G10) -> 3, else 1 = ZR {1,2,1,3}[tone].
 * The value lives on this frame only; struct S and every other reader are untouched.
 */
    .text
    .global _start
_start:
cave_nctg27_ser:
    stp  x29, x30, [sp, #-0x40]!
    stp  x1, x2, [sp, #0x10]
    str  x3, [sp, #0x20]
    bl   ext_nctg_ser_generic          /* emit tag 0x26 exactly as stock */
    tbz  w0, #0, 1f                    /* stock failure -> propagate 0 */
    ldr  x8, [sp, #0x20]
    ldr  x8, [x8, #8]                  /* desc26 value ptr = S+0xB0 */
    ldrh w8, [x8]                      /* 0x26 value as serialized (1/3/4) */
    sub  w9, w8, #1                    /* 3->2 (HLG), 4->3 (Log3G10) */
    cmp  w8, #3
    ccmp w8, #4, #4, ne                /* Z = (v==3 || v==4) */
    csinc w9, w9, wzr, eq              /* else 1 (SDR / N-Log / unknown) */
    strh w9, [sp, #0x38]
    movz x8, #0x27, lsl #16            /* {grp 0, tag 0x27, type 3, count 1} */
    movk x8, #3, lsl #32
    movk x8, #1, lsl #48
    add  x9, sp, #0x38
    stp  x8, x9, [sp, #0x28]           /* synthetic descriptor at sp+0x28 */
    ldp  x1, x2, [sp, #0x10]
    add  x3, sp, #0x28
    bl   ext_nctg_ser_generic          /* emit tag 0x27; returns 1 */
1:  ldp  x29, x30, [sp], #0x40
    ret
code_end:
