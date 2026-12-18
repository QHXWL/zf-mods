/* Layer 1 — 4-Tier N-RAW Quality Bitrate Cave @ 0x401EE540 (zero Open Gate hooks!)
   - og_nraw_copy   : BL hooks 0x40D20418, 0x40D21798, 0x40D24674 -> stock 0x40D21834
   - og_nraw_budget : BL hooks 0x40E4D770, 0x40E4D8E4             -> stock 0x40E4DBD8

   Shared RW tier byte: 0x0A02BC5FE4 (0=High 3.0bpp, 1=Fine 2.0bpp, 2=Normal 1.5bpp, 3=Basic 1.0bpp)
*/
.section .text

/* og_nraw_copy(x0=req, x1=row24)
   req: +0=type (2=N-RAW), +4=size_grp (1=FX 4040x2276, 2=DX 3996x2248), +8=rate (0..6), +12=quality (0=High, 1=Normal)
*/
.global og_nraw_copy
og_nraw_copy:
    stp  x19, x20, [sp, #-32]!
    str  x30, [sp, #16]
    mov  x19, x0                    /* req */
    mov  x20, x1                    /* row24 */

    bl   EXT_STOCK_COPY             /* populate stock row24 first */

    ldr  w8, [x19, #0]              /* type */
    cmp  w8, #2
    b.ne .Lcpy_done
    ldr  w9, [x19, #12]             /* quality: 0=High, 1=Normal */
    cmp  w9, #1
    b.hi .Lcpy_done

    /* Only override 16:9 FX (size_grp==1) and DX (size_grp==2), rate 0..6 */
    ldr  w10, [x19, #4]             /* size_grp */
    sub  w10, w10, #1
    cmp  w10, #1
    b.hi .Lcpy_done
    ldr  w11, [x19, #8]             /* rate 0..6 */
    cmp  w11, #6
    b.hi .Lcpy_done

    /* Read live tier byte 0x0A02BC5FE4 */
    movz x12, #0x5FE4
    movk x12, #0x02BC, lsl #16
    movk x12, #0x000A, lsl #32
    ldrb w12, [x12]

    /* High class (w9==0): override only if tier==1 (Fine -> col 0)
       Normal class (w9==1): override only if tier==3 (Basic -> col 1) */
    cbnz w9, .Lcpy_norm
    cmp  w12, #1
    b.ne .Lcpy_done
    mov  w13, #0                    /* Fine column */
    b    .Lcpy_lookup
.Lcpy_norm:
    cmp  w12, #3
    b.ne .Lcpy_done
    mov  w13, #1                    /* Basic column */

.Lcpy_lookup:
    /* idx = size_grp_01 * 7 + rate (0..13); entry = 16 B {u64 fine, u64 basic} */
    mov  w14, #7
    madd w14, w10, w14, w11
    adr  x15, og_fine_basic_bps
    add  x15, x15, w14, uxtw #4
    ldr  x16, [x15, w13, uxtw #3]
    cbz  x16, .Lcpy_done            /* 0 = unsupported rate (FX 120p/100p) */
    str  x16, [x20, #16]            /* override row24.bps */

.Lcpy_done:
    ldr  x30, [sp, #16]
    ldp  x19, x20, [sp], #32
    ret

/* og_nraw_budget(x0=req, w1, x2=out, x3) -> tail branch to EXT_STOCK_BUDGET
   For N-RAW type==8, remap factor index at [req+0xB8]:
     2 or 8 (High)  -> 1 (Fine 2.0 bpp) if tier == 1
     7      (Norm)  -> 0 (Basic 1.0 bpp) if tier == 3
     1      (stale) -> 2 (High 3.0 bpp) if tier != 1
     0      (stale) -> 7 (Norm 1.5 bpp) if tier != 3
*/
.balign 16
.global og_nraw_budget
og_nraw_budget:
    ldr  w8, [x0, #0]               /* req.type */
    cmp  w8, #8
    b.ne .Lbud_tail

    /* Verify primary [req+0x30] or secondary [req+0x80] present (64-bit check, fixes audit-1 L-3) */
    ldr  x9, [x0, #0x30]
    cbnz x9, .Lbud_active
    ldr  x9, [x0, #0x80]
    cbz  x9, .Lbud_tail

.Lbud_active:
    movz x10, #0x5FE4
    movk x10, #0x02BC, lsl #16
    movk x10, #0x000A, lsl #32
    ldrb w10, [x10]                 /* tier 0..3 */

    ldr  w11, [x0, #0xB8]           /* current factor idx */
    mov  w12, w11                   /* new idx */

    cmp  w11, #2
    b.eq .Lbud_high
    cmp  w11, #8
    b.eq .Lbud_high
    cmp  w11, #7
    b.eq .Lbud_norm
    cmp  w11, #1
    b.eq .Lbud_stale_fine
    cmp  w11, #0
    b.eq .Lbud_stale_basic
    b    .Lbud_tail

.Lbud_high:
    cmp  w10, #1
    b.ne .Lbud_store
    mov  w12, #1                    /* Fine 2.0 bpp */
    b    .Lbud_store

.Lbud_norm:
    cmp  w10, #3
    b.ne .Lbud_store
    mov  w12, #0                    /* Basic 1.0 bpp */
    b    .Lbud_store

.Lbud_stale_fine:
    cmp  w10, #1
    b.eq .Lbud_store
    mov  w12, #2                    /* undo stale Fine -> High */
    b    .Lbud_store

.Lbud_stale_basic:
    cmp  w10, #3
    b.eq .Lbud_store
    mov  w12, #7                    /* undo stale Basic -> Normal */

.Lbud_store:
    cmp  w12, w11
    b.eq .Lbud_tail
    str  w12, [x0, #0xB8]

.Lbud_tail:
    b    EXT_STOCK_BUDGET

/* 14 x {u64 fine_bps, u64 basic_bps} for size_grp 1 (FX 4040x2276) & 2 (DX 3996x2248), rates 0..6 */
.balign 8
og_fine_basic_bps:
    /* FX 4040x2276: 120p, 100p (0=unsupported), 60p, 50p, 30p, 25p, 24p */
    .quad 0, 0
    .quad 0, 0
    .quad 1165000000, 614000000
    .quad  987000000, 527000000
    .quad  586000000, 311000000
    .quad  499000000, 269000000
    .quad  479000000, 258000000
    /* DX 3996x2248: 120p, 100p, 60p, 50p, 30p, 25p, 24p */
    .quad 2289000000, 1212000000
    .quad 1930000000, 1031000000
    .quad 1146000000,  607000000
    .quad  961000000,  512000000
    .quad  573000000,  304000000
    .quad  484000000,  259000000
    .quad  466000000,  251000000
