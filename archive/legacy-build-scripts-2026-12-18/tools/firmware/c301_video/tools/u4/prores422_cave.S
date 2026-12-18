.section .text
.global cave_prores_text

/*
 * 29-language UI text resolver hook at 0x401FF400 (chained before Log3G10 0x401E9800).
 * Signature: void resolve_text(uint32_t lang, uint32_t tid, uint16_t **out_ptr, uint32_t *out_bytes)
 *   - Handles tid 0x6014 ("ProRes 422 HQ 10-bit (MOV)" cloned from Z6III tid 0x0711)
 *     via [29] x 16B descriptor table at 0x42966680 ({u64 ptr, u32 bytes, u32 0}).
 *   - All other tids fall through to ext_log3g10_text (0x401E9800).
 */
cave_prores_text:
    mov  w8, #0x6014
    cmp  w1, w8
    b.eq .Lhit_prores
    b    ext_log3g10_text

.Lhit_prores:
    cmp  w0, #0x1c
    mov  w9, #1
    csel w9, w0, w9, ls
    mov  x10, #0x6680
    movk x10, #0x4296, lsl #16
    add  x10, x10, w9, uxtw #4
    ldr  x11, [x10]
    ldr  w12, [x10, #8]
    cbz  x2, .Lskip_ptr
    str  x11, [x2]
.Lskip_ptr:
    cbz  x3, .Lskip_len
    str  w12, [x3]
.Lskip_len:
    ret
