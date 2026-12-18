/* FIX7 PB (research/wf-fix7/93-pb-proxy-fit.md): 3:2 play box for the 1920x1080 MP4 proxy of an open-gate N-RAW clip.
 * Linked at 0x401FFDF8. Reached only from cave_pb_fit 0x401E91DC (b.hi), i.e. with
 * w2 == 0 (caller mode), w1 != 0 and |2W-3H| > 4. Entry: w0=W w1=H w2=0 x3=window x4=result,
 * x30 = return address in the fit caller (cave_pb_fit was entered by BL and tail-branches). */
.text
.global cave_pb_fit_proxy
cave_pb_fit_proxy:
    cmp  w0, #1920
    b.ne 9f
    cmp  w1, #1080
    b.ne 9f
    stp  x29, x30, [sp, #-0x40]!
    mov  x29, sp
    stp  x0, x1, [sp, #0x10]
    stp  x2, x3, [sp, #0x20]
    str  x4, [sp, #0x30]
    mov  x8, #0x22b8
    movk x8, #0x473, lsl #16
    movk x8, #0xa, lsl #32          /* 0xA047322B8 current playback record (+0 media id) */
    ldr  w0, [x8]
    bl   OG_FILE                    /* 6 / 4 for an open-gate N-RAW file, else 0 */
    mov  w8, w0
    ldp  x0, x1, [sp, #0x10]
    ldp  x2, x3, [sp, #0x20]
    ldr  x4, [sp, #0x30]
    ldp  x29, x30, [sp], #0x40
    cbz  w8, 9f
    mov  w0, #3                     /* z63patch g7_pb_fit args (3, 2, 1): 3:2 ratio, 3:2 box */
    mov  w1, #2
    mov  w2, #1
9:  b    STOCK_FIT
