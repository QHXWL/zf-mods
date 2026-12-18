/* In-place rewrites for the ProRes RAW (ft=5) build. Each section is linked at its own VA
 * (see build_zf_prores_raw.py: INPLACE). Literal-pool words are unchanged N-RAW cave words. */

/* S2-P1: cave_sensor_select_entry @0x401E81E0 (80 B). ft in {5,6} -> sensor modes 13 (REC) / 11 (LV),
 * as Z6III 0x4105E708. Was ft == 6 only. Literal 0x401E8A50 = 0x4102FDB0 (stock continuation). */
.section .p1, "ax"
p1:
    ldr  w1, [x19, #0x360]
    ldr  w8, [x19, #0x370]
    sub  w8, w8, #5
    cmp  w8, #1
    b.hi 1f
    and  w8, w1, #0xfffffffe
    cmp  w8, #4
    mov  w0, #3
    b.ne 2f
    ldrb w8, [x19, #0xc]
    cmp  w8, #0
    mov  w0, #13
    mov  w8, #11
    csel w0, w0, w8, eq
2:  ldp  x19, x30, [sp], #0x10
    ret
1:  ldr  x8, p1 + (0x401E8A50 - 0x401E81E0)
    br   x8
    nop
    nop

/* S2-P2: cave_geom_idx_entry @0x401E83C0 (64 B). Raw codec in {3,4} -> geom FX 2 / DX 3, as Z6III
 * 0x4105E9F4. Was codec == 4 only. Literal 0x401E8AA0 = 0x4102FF84. */
.section .p2, "ax"
p2:
    ldr  w8, [x19, #0x1c]
    ldr  w9, [x19, #0x28]
    sub  w9, w9, #3
    cmp  w9, #1
    b.hi 1f
    sub  w9, w8, #4
    cmp  w9, #1
    b.hi 1f
    sub  w0, w8, #2
    ldp  x19, x30, [sp], #0x10
    ret
1:  ldr  x9, p2 + (0x401E8AA0 - 0x401E83C0)
    br   x9
    nop
    nop
    nop

/* S3-P1: codec-1 (ProRes RAW) start-block crop margins @0x40D21F60 (32 B). w11 = H (from 0x40D21E3C).
 * H == 2276 (FX 4040x2276) -> {4,4,4,4}, else {6,4,6,4} (= old constant 0x429B4E20), as Z6III 0x41189690. */
.section .s3p1, "ax"
    cmp  w11, #0x8e4
    mov  x11, #0x0004000400040004
    mov  x14, #0x0000000200000002
    csel x14, xzr, x14, eq
    add  x11, x11, x14
    add  w13, w10, #0x1f
    ldr  w10, [x23, #0x70]
    mov  x12, x8

/* S3-P2: 0x40D21EFC (4 B). cbnz w9 (never taken: only codec 0 reaches here) -> clear block+4 stride
 * so a ProRes 422 start never inherits the RAW Bayer stride. */
.section .s3p2, "ax"
    strh wzr, [x8, #4]
