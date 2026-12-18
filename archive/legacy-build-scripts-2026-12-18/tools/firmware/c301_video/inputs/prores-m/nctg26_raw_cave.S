/* Variant K: NCTG tag 0x26 = 2 (stock N-Log class) for RAW files, 4 (Log3G10) kept for H.265 / ProRes 422 / proxy.
 * Hook 0x406D164C (`mov w0,#1` in the 0x26 writer 0x406D1624, after w8 = {1,3,4}[tone]) -> b cave_tag26_raw.
 * Movie record [x0+0x20] = container class: 1..3 H.264/H.265 (tag 0x24 = 1), 4 ProRes 422, 5 ProRes RAW (0x24 = 0),
 * 6 N-RAW. Rule = z8log lg_tag26_tail (same writer, Z8 0x406D2D6C): class >= 5 keeps the stock RAW tone class.
 * Clip data (card NZF_0420..0424): 0x24 = 0 for aprh/apch, 1 for hvc1/NRAW/avc1; 0x25 = 12 for aprh and NRAW.
 * Only Log3G10 (4) is rewritten to 2; SDR 1 / HLG 3 unchanged. 0x27 then follows as 1 (cave_nctg27_ser).
 */
    .text
    .global _start
_start:
cave_tag26_raw:
    ldr  w9, [x0, #0x20]               /* container class */
    cmp  w9, #5
    b.lo 1f                            /* encoded MOV/MP4: keep */
    cmp  w8, #4
    b.ne 1f                            /* not Log3G10: keep */
    mov  w8, #2                        /* RAW: stock N-Log class */
1:  mov  w0, #1                        /* displaced instruction */
    b    RET_TAG26                     /* 0x406D1650: str w8,[x1,#0xb0]; ret */
code_end:
