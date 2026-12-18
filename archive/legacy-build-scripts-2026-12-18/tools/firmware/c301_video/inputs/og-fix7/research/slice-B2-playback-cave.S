/* Slice B v2 playback cave, linked at 0x41340000 (research draft; not applied).
 * Moved away from 0x41280000..0x41283FFF (Slice A), 0x41300000..0x41300FFF (Slice D), 0x41380000.. (Slice C). */
.text
/* ---- 0x41340000: 8 BL sites of fit 0x40714EF4 ---- */
.global cave_pb_fit
cave_pb_fit:
    cbnz w2, 1f
    cbz  w1, 1f
    lsl  w8, w0, #1
    add  w9, w1, w1, lsl #1
    subs w8, w8, w9
    cneg w8, w8, mi
    cmp  w8, #4
    b.hi PB_PROXY                  /* FIX7 PB: not 3:2 -> 1920x1080 OG-proxy check (og_fixpb_cave.S) */
    mov  w2, #1
1:  b    STOCK_FIT

/* ---- B from 0x407EA83C: tail of leaf classifier 0x407EA774 (coded + active 3:2) ---- */
.balign 64
.global cave_pb_class
cave_pb_class:
    and  w9, w1, #0xffff
    and  w8, w0, #0xffff
    mov  w10, #6048
    cmp  w8, w10
    b.ne 1f
    mov  w10, #4032
    cmp  w9, w10
    b.eq 6f
1:  mov  w10, #6060
    cmp  w8, w10
    b.ne 2f
    mov  w10, #4040
    cmp  w9, w10
    b.eq 6f
2:  mov  w10, #4032
    cmp  w8, w10
    b.ne 3f
    mov  w10, #2688
    cmp  w9, w10
    b.eq 4f
3:  mov  w10, #4040
    cmp  w8, w10
    b.ne 7f
    mov  w10, #2692
    cmp  w9, w10
    b.eq 4f
7:  cmp  w9, #0x8c0
    mov  w9, #0xf90
    ccmp w8, w9, #0, eq
    mov  w8, #5
    csinc w0, w8, wzr, eq
    ret
6:  mov  w0, #6
    ret
4:  mov  w0, #4
    ret

/* ---- BL from 0x407ED21C: playback slot carve with cap-aware fallback (Audit 2 FIX-H1) ---- */
.balign 64
.global cave_pb_carve
cave_pb_carve:
    ldrh w9, [sp, #0x30]
    ldrh w10, [sp, #0x36]
    mul  w9, w9, w10
    add  w9, w9, #0xfff
    and  w9, w9, #0xfffff000
    cmp  w9, w27
    b.ls 3f
    stp  x29, x30, [sp, #-0x40]!
    mov  x29, sp
    stp  x0, x1, [sp, #0x10]
    stp  x2, x9, [sp, #0x20]
    ldr  w8, [x25, #0x48]
    add  w8, w8, #4                 /* (S+4)*slot: S-4 normal + 4 double */
    madd w2, w8, w9, w23            /* + W23 (== stock formula when slot == 0x01761000) */
    str  w2, [sp, #0x30]
    bl   STOCK_ALLOC
    cbz  x0, 1f
    ldr  x8, [x0, #8]
    ldr  w8, [x8, #8]               /* actual allocated block length (as 0x41017408) */
    ldr  w9, [sp, #0x30]
    cmp  w8, w9
    b.lo 4f                         /* allocator capped -> keep stock slot, clamp height */
    ldr  x9, [sp, #0x28]
    mov  w27, w9                    /* enlarged slot accepted (normal + double) */
    b    2f
1:  ldp  x0, x1, [sp, #0x10]
    ldr  x2, [sp, #0x20]
    bl   STOCK_ALLOC                /* fallback to stock allocation */
    cbz  x0, 2f
4:  ldrh w9, [sp, #0x70]            /* caller [sp+0x30]: stride (frame is 0x40) */
    udiv w10, w27, w9               /* lines that fit in a stock slot */
    and  w10, w10, #0xfffe
    strh w10, [sp, #0x76]           /* caller [sp+0x36] */
    strh w10, [sp, #0x7a]           /* caller [sp+0x3a] */
2:  ldp  x29, x30, [sp], #0x40
    ret
3:  b    STOCK_ALLOC

/* ---- og_file(w0 = media id) -> w0 = 6 / 4 / 0 ---- */
.balign 64
og_file:
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    stp  xzr, xzr, [sp, #0x10]
    str  wzr, [sp, #0x20]
    add  x1, sp, #0x10              /* &file  (0x407E3E24 x1) */
    add  x2, sp, #0x18              /* &info  (0x407E3E24 x2) */
    bl   STOCK_LOOKUP
    tbz  w0, #0, 2f
    ldr  x8, [sp, #0x18]
    cbz  x8, 2f
    ldr  w10, [x8, #4]
    ubfx w10, w10, #20, #3          /* file kind (0x406BB664) */
    cmp  w10, #6
    b.ne 2f
    ldrh w10, [x8, #0xc]
    ldrh w11, [x8, #0xe]
    mov  w12, #6048
    cmp  w10, w12
    b.ne 1f
    mov  w12, #4032
    cmp  w11, w12
    b.ne 2f
    mov  w9, #6
    str  w9, [sp, #0x20]
    b    2f
1:  mov  w12, #4032
    cmp  w10, w12
    b.ne 2f
    mov  w12, #2688
    cmp  w11, w12
    b.ne 2f
    mov  w9, #4
    str  w9, [sp, #0x20]
2:  ldr  x0, [sp, #0x10]
    cbz  x0, 3f
    bl   STOCK_RELEASE
3:  ldr  w0, [sp, #0x20]
    ldp  x29, x30, [sp], #0x30
    ret

/* ---- 15 BL sites of 0x407A4F80 / 2 BL sites of 0x407A500C: class 1 -> 0 for OG N-RAW ---- */
.balign 64
.global cave_pb_cls
cave_pb_cls:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x0, [sp, #0x10]
    bl   STOCK_CLASS
    b    cls_post
.balign 16
.global cave_pb_cls_t
cave_pb_cls_t:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x0, [sp, #0x10]
    bl   STOCK_CLASS_T
cls_post:
    cmp  w0, #1
    b.ne 9f
    str  x0, [sp, #0x18]
    ldr  x8, [sp, #0x10]
    cbz  x8, 8f
    ldr  w0, [x8]                   /* image +0 = media id */
    bl   og_file
    cbz  w0, 8f
    mov  x0, xzr
    b    9f
8:  ldr  x0, [sp, #0x18]
9:  ldp  x29, x30, [sp], #0x20
    ret

/* ---- 17 BL sites of preview 0x407E94B8 (pre): request x0, source x1, w2 ---- */
.balign 64
.global cave_pb_preview
cave_pb_preview:
    stp  x29, x30, [sp, #-0x40]!
    mov  x29, sp
    stp  x0, x1, [sp, #0x10]
    str  x2, [sp, #0x20]
    cbz  x0, 9f
    cbz  x1, 9f
    ldr  w8, [x0, #0x50]
    cbnz w8, 9f
    ldr  w8, [x0, #0x34]
    cmp  w8, #2
    b.ne 3f
    ldr  w9, [x0, #0x3c]
    mov  w10, #1024
    movk w10, #682, lsl #16
    cmp  w9, w10
    b.ne 9f
    ldrh w9, [x0, #0x30]
    cbnz w9, 9f
    ldrh w9, [x0, #0x40]
    cmp  w9, #1024
    b.ne 9f
    mov  w11, #1920
    movk w11, #1080, lsl #16
    b    5f
3:  cmp  w8, #8
    b.ne 9f
    ldrb w9, [x0, #0x48]
    cmp  w9, #1
    b.ne 9f
    ldrh w9, [x0, #0x4a]
    cmp  w9, #8
    b.ne 9f
    ldrh w9, [x0, #0x40]
    ldrh w10, [x0, #0x42]
    cbz  w9, 9f
    cbz  w10, 9f
    lsl  w9, w9, #1
    add  w10, w10, w10, lsl #1
    sub  w9, w9, w10
    add  w9, w9, #2
    cmp  w9, #4
    b.hi 9f
    mov  w11, #640
    movk w11, #360, lsl #16
5:  ldr  w9, [x1, #0x58]
    cbnz w9, 9f
    ldr  w9, [x1, #0x60]
    cbnz w9, 9f
    ldr  w9, [x1, #0x64]
    cmp  w9, w11
    b.ne 9f
    ldr  w9, [x1, #0x68]
    cmp  w9, w11
    b.ne 9f
    str  w8, [sp, #0x28]
    ldr  w0, [x1]                   /* source +0 = media id */
    bl   og_file
    cbz  w0, 9f
    ldr  x0, [sp, #0x10]
    ldr  w8, [sp, #0x28]
    cmp  w8, #2
    b.ne 6f
    str  wzr, [x0, #0x30]           /* origin (0,0) */
    mov  w9, #1024
    movk w9, #682, lsl #16
    str  w9, [x0, #0x40]            /* 1024 x 682 */
    b    9f
6:  strb wzr, [x0, #0x48]           /* clear 3:2 crop of the 16:9 raster */
9:  ldp  x0, x1, [sp, #0x10]
    ldr  x2, [sp, #0x20]
    ldp  x29, x30, [sp], #0x40
    b    STOCK_PREVIEW
