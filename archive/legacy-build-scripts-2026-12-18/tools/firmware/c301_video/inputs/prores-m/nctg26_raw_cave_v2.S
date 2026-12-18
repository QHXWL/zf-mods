/* Variant L: NCTG tag 0x26 = 2 (stock N-Log class) for RAW files only, keyed on the 12-bit depth tag.
 * Variant K keyed on container class >= 5, but the MP4 proxy of a ProRes RAW recording is also class >= 5
 * (card NZF_0432.MP4: 0x24 = 1, 0x25 = 8, 0x26 = 2), so the proxy lost its Log3G10 tag.
 * Here: S+0xAC = tag 0x25 value (bit depth, written by 0x406D15D0 before this writer: table {8,10,12,12}[rec+0x2C]).
 * Clip data: 0x25 = 12 for ProRes RAW MOV and N-RAW NEV, 10 for H.265 / ProRes 422, 8 for the MP4 proxy.
 * Hook 0x406D164C (`mov w0,#1` in the 0x26 writer, w8 = {1,3,4}[tone], x1 = S) -> b cave_tag26_raw.
 */
    .text
    .global _start
_start:
cave_tag26_raw:
    ldr  w9, [x1, #0xac]               /* tag 0x25 bit depth just written for this file */
    cmp  w9, #12
    b.ne 1f                            /* 8/10-bit (proxy, H.265, ProRes 422): keep */
    cmp  w8, #4
    b.ne 1f                            /* not Log3G10: keep */
    mov  w8, #2                        /* RAW: stock N-Log class */
1:  mov  w0, #1                        /* displaced instruction */
    b    RET_TAG26                     /* 0x406D1650: str w8,[x1,#0xb0]; ret */
code_end:
