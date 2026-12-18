/* ============================================================================
 * Layer 2 Slice A cave  @ 0x401EE540   (Nikon Zf C3.01, N-RAW z52 + Log3G10 base)
 *
 *   4K 3:2 Open Gate (4032x2688, coded 4040x2692, og_kind == 3) ONLY.
 *   6K 3:2 / TENC slot 6 are intentionally left for Layer 3 (not touched here).
 *
 *   Replaces / extends Layer-1 `og_quality_cave.S` at the SAME base 0x401EE540.
 *   Link:  aarch64-elf-ld -Ttext 0x401EE540  (with --defsym values, see JSON).
 *   Budget: whole image MUST end <= 0x401EF800 (0x12C0 B) so the relocated
 *           SPI-NOR XIP text pool keeps 0x401EF800..0x401F0000 free.
 *
 *   og_nraw_copy MUST stay at +0x000 (0x401EE540): og_persist_cave.S calls it
 *   as EXT_OG_NRAW_COPY = 0x401EE540.  Everything else is address-free; the
 *   patch table (layer2_sliceA_patches.json) resolves each hook from `nm`.
 *
 *   Shared cave-owned RW state (.data pad, zero in base, no xref):
 *     0x0A02BC5FE0  u32  og_kind   (0 none / 3 4K-OG)   writer: og_select only
 *     0x0A02BC5FE4  u32  tier      (0 High 1 Fine 2 Normal 3 Basic)  writer: Slice C menu
 *     0x0A02BC5FE8  u64  og_aux4k_ptr  private 4K aux heap object (C-1 fix)
 *   MOVIE_WORK (recording-busy): 0x0A03308BF0 (freezes og_kind while != 0).
 *
 *   Evidence: every `before`/address below was re-read from base
 *     build/zf-nraw-z52-log3g10-20261202/zf-nraw-z52-log3g10.eg.bin
 *     (sha256 c6f08a8e..., v4).  See layer2_sliceA_patches.json + the Python
 *     check for the machine-verified table.  Routines whose *after* behaviour
 *     is reconstructed from the deleted v5-v12 design chain (slice-A, audit-1,
 *     audit-5, fresh-re-2, followup-1) are marked [RECON].
 * ==========================================================================*/
.section .text

/* ---- cave-owned RW addresses ------------------------------------------- */
.macro OGKIND reg                 /* 0x0A02BC5FE0 */
    movz \reg, #0x5FE0
    movk \reg, #0x02BC, lsl #16
    movk \reg, #0x000A, lsl #32
.endm
.macro TIERB reg                  /* 0x0A02BC5FE4 */
    movz \reg, #0x5FE4
    movk \reg, #0x02BC, lsl #16
    movk \reg, #0x000A, lsl #32
.endm
.macro AUX4K reg                  /* 0x0A02BC5FE8 */
    movz \reg, #0x5FE8
    movk \reg, #0x02BC, lsl #16
    movk \reg, #0x000A, lsl #32
.endm
.macro MOVIEWK reg                /* 0x0A03308BF0 */
    movz \reg, #0x8BF0
    movk \reg, #0x0330, lsl #16
    movk \reg, #0x000A, lsl #32
.endm

/* ==========================================================================
 * 1.  og_nraw_copy  @ +0x000 (0x401EE540)  -- REQUIRED FIXED OFFSET
 *     req: +0 type(2=N-RAW) +4 size_grp +8 rate +0xC quality(0 High /1 Norm)
 *     Layer-1 16:9 FX/DX Fine/Basic override  +  4K 3:2 (size_grp==4) 4 tiers.
 *     size_grp for 4K 3:2 VERIFIED == 4 (followup-1 §3: E53 3 -> group 4, rate
 *     4/5/6, stock returns row 0 so the cave must ALWAYS overwrite *row).
 * ==========================================================================*/
.global og_nraw_copy
og_nraw_copy:
    stp  x19, x20, [sp, #-32]!
    str  x30, [sp, #16]
    mov  x19, x0                    /* req  */
    mov  x20, x1                    /* row24 */

    bl   EXT_STOCK_COPY             /* populate stock 24-B row first (0x40D21834) */

    ldr  w8, [x19, #0]              /* type */
    cmp  w8, #2
    b.ne .Lcpy_done
    ldr  w9, [x19, #12]             /* quality 0 High / 1 Normal */
    cmp  w9, #1
    b.hi .Lcpy_done
    ldr  w10, [x19, #4]             /* size_grp */

    cmp  w10, #4                    /* 4K 3:2 ? */
    b.ne .Lcpy_16x9

    /* ---- 4K 3:2 (4040x2692) : write the full 24-B OGROWS row ---- */
    ldr  w11, [x19, #8]             /* rate */
    sub  w11, w11, #4               /* 30p/25p/24p = 4/5/6 -> 0/1/2 */
    cmp  w11, #2
    b.hi .Lcpy_done
    TIERB x12
    ldrb w12, [x12]                 /* tier 0..3 */
    /* consistency: High class (w9==0) -> {0,1}; Normal class -> {2,3} */
    cbnz w9, .Lcpy_norm4k
    cmp  w12, #2
    csel w13, w12, wzr, lo          /* High: t = (tier<2)?tier:0 */
    b    .Lcpy_have_t
.Lcpy_norm4k:
    cmp  w12, #2
    mov  w14, #2
    csel w13, w12, w14, hs          /* Normal: t = (tier>=2)?tier:2 */
.Lcpy_have_t:
    lsl  w8, w11, #2                /* (rate-4)*4 */
    add  w8, w8, w13               /* idx 0..11 */
    mov  w15, #24
    mul  w8, w8, w15               /* byte offset */
    adr  x16, og_4k_rows
    add  x16, x16, w8, uxtw
    ldp  x8, x9, [x16]             /* 24-B row: dims|num|den|flags | bps(u64) */
    ldr  x10, [x16, #16]
    stp  x8, x9, [x20]
    str  x10, [x20, #16]
    b    .Lcpy_done

    /* ---- Layer-1 16:9 FX(1)/DX(2) Fine/Basic bps override ---- */
.Lcpy_16x9:
    sub  w10, w10, #1               /* FX->0, DX->1 */
    cmp  w10, #1
    b.hi .Lcpy_done
    ldr  w11, [x19, #8]             /* rate 0..6 */
    cmp  w11, #6
    b.hi .Lcpy_done
    TIERB x12
    ldrb w12, [x12]
    cbnz w9, .Lcpy_norm16
    cmp  w12, #1                    /* High class: override only tier==1 (Fine) */
    b.ne .Lcpy_done
    mov  w13, #0                    /* Fine column */
    b    .Lcpy_lookup
.Lcpy_norm16:
    cmp  w12, #3                    /* Normal class: override only tier==3 (Basic) */
    b.ne .Lcpy_done
    mov  w13, #1                    /* Basic column */
.Lcpy_lookup:
    mov  w14, #7
    madd w14, w10, w14, w11         /* idx = grp01*7 + rate */
    adr  x15, og_fine_basic_bps
    add  x15, x15, w14, uxtw #4     /* 16-B entries {u64 fine, u64 basic} */
    ldr  x16, [x15, w13, uxtw #3]
    cbz  x16, .Lcpy_done            /* 0 = unsupported rate */
    str  x16, [x20, #16]            /* override row.bps only */

.Lcpy_done:
    ldr  x30, [sp, #16]
    ldp  x19, x20, [sp], #32
    ret

/* ==========================================================================
 * 2.  og_nraw_budget   (Layer-1 4-tier remap + 64-bit pointer check, L-3 fix)
 *     tail-branches to EXT_STOCK_BUDGET (0x40E4DBD8).  No 6K cap here (4K only).
 * ==========================================================================*/
.balign 16
.global og_nraw_budget
og_nraw_budget:
    ldr  w8, [x0, #0]               /* req.type */
    cmp  w8, #8                     /* Zf movie N-RAW type == 8 */
    b.ne .Lbud_tail
    ldr  x9, [x0, #0x30]            /* L-3 fix: 64-bit present check (was ldr w9) */
    cbnz x9, .Lbud_active
    ldr  x9, [x0, #0x80]
    cbz  x9, .Lbud_tail
.Lbud_active:
    TIERB x10
    ldrb w10, [x10]                 /* tier 0..3 */
    ldr  w11, [x0, #0xB8]           /* factor idx */
    mov  w12, w11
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

/* ==========================================================================
 * 3.  og_select   (B from 0x4102FDAC; stock already did stp x19,x30,[sp,#-16]!
 *                  and mov x19,x0 ; x19 = LV/sensor ctx)
 *   ft==6 && size==3 (4K 3:2): og_kind=3 (iff MOVIE_WORK==0); return 13/11.
 *   every non-OG path AND out-of-range exit: clear og_kind (iff MOVIE_WORK==0)
 *   then chain to z52 cave_sensor_select_entry 0x401E81E0  (fixes L-7 + Rank-3).
 * ==========================================================================*/
.balign 16
.global og_select
og_select:
    ldr  w8, [x19, #0x370]          /* ft */
    cmp  w8, #6
    b.ne .Lsel_clear                /* non N-RAW -> clear + chain */
    ldr  w1, [x19, #0x360]          /* size */
    cmp  w1, #3
    b.ne .Lsel_clear                /* 4/5/6/invalid -> clear + chain (z52) */
    /* --- 4K 3:2 : set og_kind=3 (frozen during recording) --- */
    MOVIEWK x10
    ldr  w11, [x10]
    cbnz w11, .Lsel_4k_ret
    OGKIND x12
    mov  w13, #3
    str  w13, [x12]
.Lsel_4k_ret:
    ldrb w9, [x19, #0xC]
    mov  w0, #11
    mov  w14, #13
    cmp  w9, #0
    csel w0, w14, w0, eq            /* ([x19+0xC]==0) ? 13 : 11 */
    ldp  x19, x30, [sp], #16
    ret
.Lsel_clear:
    MOVIEWK x10
    ldr  w11, [x10]
    cbnz w11, .Lsel_chain
    OGKIND x12
    str  wzr, [x12]                 /* clear og_kind unconditionally on non-OG */
.Lsel_chain:
    b    EXT_SEL                     /* 0x401E81E0 : z52 handles ft!=6 and sizes 4/5 */

/* ==========================================================================
 * 5.  og_aux   (B from 0x4102EA2C; plan in x2)   [RECON: audit-1 C-1 fixed]
 *   4K-OG (og_kind==3): private heap copy of the Z5II 2:3-resizer template
 *   0x401E8B70 cached at 0x0A02BC5FE8 (NEVER the shared 0x0A02975A30), with
 *   input rows 4038 (0xFC6) at +0x02 AND +0x19E (VERIFIED F2: 2692*3/2=4038
 *   exact; 4040 was the pre-fix bug), +0x1F4=2692, 16-B OG_BLOCK_OPEN
 *   (0x0A02BAE588) at +0x202, +8/+0x1F6 = 1008.  Non-OG -> chain z52 0x401E8230.
 * ==========================================================================*/
.balign 16
.global og_aux
og_aux:
    ldr  w8, [x2]                   /* plan mode */
    cmp  w8, #0xB
    b.eq 1f
    cmp  w8, #0xD
    b.ne .Laux_chain
1:  ldr  w8, [x2, #4]               /* plan area */
    cmp  w8, #4
    b.ne .Laux_chain
    OGKIND x9
    ldr  w9, [x9]
    cmp  w9, #3                     /* Layer 2: 4K only */
    b.ne .Laux_chain

    stp  x19, x20, [sp, #-32]!
    str  x30, [sp, #16]
    AUX4K x20                       /* &og_aux4k_ptr */
    ldar x19, [x20]
    cbnz x19, .Laux_fill
    mov  w0, #0x21C
    mov  w1, #0
    bl   EXT_ALLOC                  /* 0x40D31898(540,0) */
    cbz  x0, .Laux_null
    mov  x19, x0
    movz x1, #0x8B70
    movk x1, #0x401E, lsl #16       /* z52_fx_aux_540 template 0x401E8B70 */
    mov  w2, #0x21C
    mov  x0, x19
    bl   EXT_MEMCPY                 /* 0x4123D580 */
    mov  w8, #4038
    strh w8, [x19, #2]
    strh w8, [x19, #0x19E]
    mov  w8, #2692
    strh w8, [x19, #0x1F4]
.Laux_cas:
    ldaxr x9, [x20]
    cbnz x9, .Laux_lost
    stlxr w10, x19, [x20]
    cbnz w10, .Laux_cas
    b    .Laux_fill
.Laux_lost:
    mov  x0, x19
    bl   EXT_FREE                   /* 0x40D318D8 : lost the race, free ours */
    ldar x19, [x20]
    cbz  x19, .Laux_null
.Laux_fill:
    mov  w8, #4038
    strh w8, [x19, #2]
    strh w8, [x19, #0x19E]
    mov  w8, #2692
    strh w8, [x19, #0x1F4]
    movz x1, #0xE588
    movk x1, #0x02BA, lsl #16
    movk x1, #0x000A, lsl #32       /* OG_BLOCK_OPEN 0x0A02BAE588 */
    ldp  x10, x11, [x1]
    add  x0, x19, #0x202
    stp  x10, x11, [x0]             /* 16-B drive block */
    mov  w8, #1008
    strh w8, [x19, #8]
    strh w8, [x19, #0x1F6]
    mov  x0, x19
    ldr  x30, [sp, #16]
    ldp  x19, x20, [sp], #32
    ret
.Laux_null:
    mov  x0, xzr                    /* same NULL contract as z52 FX path */
    ldr  x30, [sp, #16]
    ldp  x19, x20, [sp], #32
    ret
.Laux_chain:
    b    EXT_AUX                     /* 0x401E8230 */

/* ==========================================================================
 * 6.  og_meta   (B from 0x4102EE64; x0=plan, x1=dst 108-B descriptor,
 *                x30=caller LR)   [RECON: slice-A A.4 + audit-5 D5-H1]
 *   4K-OG: copy FX 108-B template 0x401E8088 then override 4K dims; AF tail
 *   sets plane heights [x1+0x02/0x12/0x26/0x2A]=1280 only for the two AF
 *   transform callers (LR 0x410208D0 fwd / 0x410215EC inv).
 * ==========================================================================*/
.balign 16
.global og_meta
og_meta:
    ldr  w8, [x0]
    cmp  w8, #0xB
    b.eq 1f
    cmp  w8, #0xD
    b.ne .Lmeta_chain
1:  ldr  w8, [x0, #4]
    cmp  w8, #4
    b.ne .Lmeta_chain
    OGKIND x9
    ldr  w9, [x9]
    cmp  w9, #3
    b.ne .Lmeta_chain
    /* copy FX 108-B template (0x401E8088) -> [x1] (27 words) */
    movz x10, #0x8088
    movk x10, #0x401E, lsl #16
    mov  x12, #0
.Lmeta_cpy:
    ldr  w11, [x10, x12]
    str  w11, [x1, x12]
    add  x12, x12, #4
    cmp  x12, #108
    b.lo .Lmeta_cpy
    /* 4K 3:2 overrides */
    mov  w11, #4032
    strh w11, [x1, #0x0C]           /* active W */
    mov  w11, #2688
    strh w11, [x1, #0x0E]           /* active H */
    mov  w11, #4
    strh w11, [x1, #0x14]           /* crop x = 4 */
    mov  w11, #2
    strh w11, [x1, #0x16]           /* crop y = 2 */
    mov  w11, #6064
    strh w11, [x1, #0x48]           /* readout W */
    mov  w11, #4040
    strh w11, [x1, #0x4A]           /* readout H */
    mov  w11, #4040
    strh w11, [x1, #0x4C]           /* ISP input W */
    mov  w11, #2692
    strh w11, [x1, #0x4E]           /* ISP input H */
    mov  w11, #6064
    strh w11, [x1, #0x64]
    mov  w11, #4040
    strh w11, [x1, #0x66]
    /* D5-H1 AF-plane tail (only for the two AF transform callers) */
    movz x12, #0x08D0
    movk x12, #0x4102, lsl #16
    cmp  x30, x12
    b.eq .Lmeta_af
    movz x12, #0x15EC
    movk x12, #0x4102, lsl #16
    cmp  x30, x12
    b.ne .Lmeta_ret
.Lmeta_af:
    mov  w12, #1280
    strh w12, [x1, #0x02]
    strh w12, [x1, #0x12]
    strh w12, [x1, #0x26]
    strh w12, [x1, #0x2A]
.Lmeta_ret:
    ret
.Lmeta_chain:
    b    EXT_META                    /* 0x401E8000 */

/* ==========================================================================
 * 4.  GUARD_LIVE_OG consumers (gate on plan mode 11/13, area 4, og_kind 3;
 *     NEVER read *0x0A03CCB180).  4K keeps FX ratios / full-3:2 readout.
 * ==========================================================================*/

/* og_pair (B from 0x4102EC18; w0 mode,w1 area,w2 rate) [RECON]
 * 4K-OG ratio stays FX (2,3) == z52 pair's area-4 result, so chain either way. */
.balign 16
.global og_pair
og_pair:
    b    EXT_PAIR                     /* 0x401E81A0 : FX (2,3) for 4K; 6K (1,1) is Layer 3 */

/* og_ac_reader (B from 0x41030048; leaf fn(x0=struct, x1=out_u16_pair); displaced ldp w11,w10,[x0,#4])
 * size 3/6 full 3:2: w10!=0 -> Table A (6104,4222), w10==0 -> Table C (6064,4040). */
.balign 16
.global og_ac_reader
og_ac_reader:
    ldr  w8,  [x0, #0x24]           /* codec 3/4 = RAW */
    sub  w8,  w8, #3
    cmp  w8,  #1
    b.hi .Lacr_stock
    ldr  w8,  [x0, #4]              /* geom_idx */
    cmp  w8,  #2
    b.ne .Lacr_stock
    ldr  w8,  [x0, #0x20]           /* size */
    cmp  w8,  #3                    /* Layer 2: 4K 3:2 only (size 6 = Layer 3, not built) */
    b.ne .Lacr_stock
    OGKIND x8                       /* F0.2: answer only while og_kind == 3 */
    ldr  w8,  [x8]
    cmp  w8,  #3
    b.ne .Lacr_stock
    ldr  w10, [x0, #8]              /* 0 -> Table C (6064x4040), !=0 -> Table A (6104x4222) */
    cbz  w10, 2f
    movz w8,  #6104
    movz w9,  #4222
    b    3f
2:  movz w8,  #6064
    movz w9,  #4040
3:  strh w8,  [x1]
    strh w9,  [x1, #2]
    ret
.Lacr_stock:
    ldp  w11, w10, [x0, #4]         /* displaced instruction */
    b    EXT_ACRDR_RET

/* og_b_reader (B from 0x4103008C; leaf fn(x0=struct, x1=out_u16_pair); displaced mov x8,#0xde34)
 * size 3/6 -> Table B (6064,4040). */
.balign 16
.global og_b_reader
og_b_reader:
    ldr  w9,  [x0, #0x24]
    sub  w9,  w9, #3
    cmp  w9,  #1
    b.hi .Lbr_stock
    ldr  w9,  [x0, #4]
    cmp  w9,  #2
    b.ne .Lbr_stock
    ldr  w9,  [x0, #0x20]
    cmp  w9,  #3                    /* Layer 2: 4K 3:2 only */
    b.ne .Lbr_stock
    OGKIND x9                       /* F0.2: answer only while og_kind == 3 */
    ldr  w9,  [x9]
    cmp  w9,  #3
    b.ne .Lbr_stock
    movz w8,  #6064
    movz w9,  #4040
    strh w8,  [x1]
    strh w9,  [x1, #2]
    ret
.Lbr_stock:
    mov  x8,  #0xde34               /* displaced instruction */
    b    EXT_BRDR_RET

/* og_omit2 (B from 0x410300B8; repoints z52 0x401E8400; leaf fn(x0=struct, x1=out_u16_pair))
 * Matches z52 ABI: check [x0]==0, [x0,#20]==1 (movie), [x0,#36] in {3,4} (RAW), [x0,#4]==2 (FX),
 * og_kind==3 -> write (4040, 2692) to [x1]/[x1,#2]; else chain z52 0x401E8400. */
.balign 16
.global og_omit2
og_omit2:
    ldrb w8, [x0]
    cbnz w8, .Lomit2_ret
    ldr  w8, [x0, #20]
    cmp  w8, #1
    b.ne .Lomit2_chain
    ldr  w8, [x0, #36]
    sub  w8, w8, #3
    cmp  w8, #1
    b.hi .Lomit2_chain
    ldr  w8, [x0, #4]
    cmp  w8, #2
    b.ne .Lomit2_chain
    OGKIND x9
    ldr  w9, [x9]
    cmp  w9, #3
    b.ne .Lomit2_chain
    movz w8, #0xFC8                 /* 4040 */
    movz w9, #0xA84                 /* 2692 */
    strh w8, [x1]
    strh w9, [x1, #2]
.Lomit2_ret:
    ret
.Lomit2_chain:
    b    EXT_OMIT2                  /* 0x401E8400 */

/* og_omit3 (B from 0x410300F0; repoints z52 0x401E8450; leaf fn(x0=struct, x1=out_u16_pair)) */
.balign 16
.global og_omit3
og_omit3:
    ldrb w8, [x0]
    cbnz w8, .Lomit3_ret
    ldr  w8, [x0, #20]
    cmp  w8, #1
    b.ne .Lomit3_chain
    ldr  w8, [x0, #36]
    sub  w8, w8, #3
    cmp  w8, #1
    b.hi .Lomit3_chain
    ldr  w8, [x0, #4]
    cmp  w8, #2
    b.ne .Lomit3_chain
    OGKIND x9
    ldr  w9, [x9]
    cmp  w9, #3
    b.ne .Lomit3_chain
    movz w8, #0xFC8                 /* 4040 */
    movz w9, #0xA84                 /* 2692 */
    strh w8, [x1]
    strh w9, [x1, #2]
.Lomit3_ret:
    ret
.Lomit3_chain:
    b    EXT_OMIT3                  /* 0x401E8450 */

/* og_omit4 (B from 0x41030264; replaces NOP; stock sets w9=4032, w10=2268, w8=3466 then 0x4103027C) */
.balign 16
.global og_omit4
og_omit4:
    OGKIND x8
    ldr  w8, [x8]
    cmp  w8, #3
    b.ne .Lomit4_stock
    movz w9,  #4032
    movz w10, #2688
    movz w8,  #3466                 /* 0xD8A, required at 0x4103027C -> 0x4103032C */
    b    EXT_OMIT4_OG               /* 0x4103027C */
.Lomit4_stock:
    b    EXT_OMIT4_NO               /* 0x41030270 */

/* og_jt1..4 : sensor jump-table handlers for plan modes 11/13.
 * CRITICAL: MUST gate on area == 4 AND og_kind == 3; otherwise regular 16:9 N-RAW (og_kind==0)
 * MUST chain to stock/z52!
 *   JT1/JT3/JT4: plan pointer in x8 (+4 = area)
 *   JT2        : plan pointer in x0 (+4 = area) */
.macro RET_VMA reg, lo, mid         /* build 0x000A_<mid>_<lo> */
    movz \reg, #\lo
    movk \reg, #\mid, lsl #16
    movk \reg, #0x000A, lsl #32
.endm

.balign 16
.global og_jt1                      /* plan in x8 */
og_jt1:
    ldr  w9, [x8, #4]               /* area */
    cmp  w9, #4
    b.ne .Ljt1_chain
    OGKIND x9
    ldr  w9, [x9]
    cmp  w9, #3
    b.ne .Ljt1_chain
    adr  x0, og_jt1_rec             /* 20-B OG sensor-settings record */
    ret
.Ljt1_chain:
    b    EXT_JT1                    /* z52 default 0x4102FAAC */

.balign 16
.global og_jt2                      /* plan in x0 */
og_jt2:
    ldr  w9, [x0, #4]               /* area */
    cmp  w9, #4
    b.ne .Ljt2_chain
    OGKIND x9
    ldr  w9, [x9]
    cmp  w9, #3
    b.ne .Ljt2_chain
    RET_VMA x0, 0x5CC4, 0x0297      /* 0x0A02975CC4 photo area-0 full 3:2 FRONTEND */
    ret
.Ljt2_chain:
    b    EXT_JT2                    /* z52 default 0x4102FBD4 */

.balign 16
.global og_jt3                      /* plan in x8 */
og_jt3:
    ldr  w9, [x8, #4]               /* area */
    cmp  w9, #4
    b.ne .Ljt3_chain
    OGKIND x9
    ldr  w9, [x9]
    cmp  w9, #3
    b.ne .Ljt3_chain
    RET_VMA x0, 0x6330, 0x0297      /* 0x0A02976330 : Zf-native mode-0 BE_LV record */
    ret
.Ljt3_chain:
    b    EXT_JT3                    /* z52 default 0x401E8360 */

.balign 16
.global og_jt4                      /* plan in x8 */
og_jt4:
    ldr  w9, [x8, #4]               /* area */
    cmp  w9, #4
    b.ne .Ljt4_chain
    OGKIND x9
    ldr  w9, [x9]
    cmp  w9, #3
    b.ne .Ljt4_chain
    RET_VMA x0, 0x87E8, 0x0297      /* 0x0A029787E8 : JT4 mode-0 area-0 CAPSVC (3:2 twin) */
    ret
.Ljt4_chain:
    b    EXT_JT4                    /* z52 default 0x401E8390 */

/* ==========================================================================
 * 8.  og_tenc_slot_select  (B from 0x40712D4C, replaces b.ne 0x40712DC8)
 *   The site is preceded by `cmp w8,#0xD4A` (3402) at 0x40712D48.  We MUST
 *   preserve the Layer-1 3402->slot6 fall-through (0x40712D50) — overwriting
 *   it is the exact regression that broke 16:9 in the deleted v12
 *   (fresh-re-2 §3.9-3: "add, never replace").  New: 2688 (0xA80) -> slot 9.
 * ==========================================================================*/
.balign 16
.global og_tenc_slot_select
og_tenc_slot_select:
    cmp  w8, #0xA80                 /* 2688 = 4K-OG active height -> slot 9 */
    b.ne 1f
    mov  w8, #9
    b    EXT_TENC_SLOT9             /* 0x40712DCC */
1:  cmp  w8, #0xD4A                 /* 3402 -> preserve Layer-1 slot 6 path */
    b.ne 2f
    b    EXT_TENC_3402              /* 0x40712D50 : mov w8,#6 ; b 0x40712DCC */
2:  b    EXT_TENC_NEXT              /* 0x40712DC8 : original b.ne target */

/* ==========================================================================
 * 9.  Recording / metadata / proxy / 233E
 * ==========================================================================*/

/* og_rec_validate (B from 0x406CDDD8; mid-function! w9 = height [x20+0xA6])
 * 4032 -> w9=0, b 0x406CDE90 ; 2688 -> w9=4 (FIX2 F1), b 0x406CDE90 ; else replay cmp w9,#0x8C0 + b 0x406CDDDC */
.balign 16
.global og_rec_validate
og_rec_validate:
    cmp  w9, #4032
    b.ne 1f
    mov  w9, wzr
    b    EXT_REC_HIT                /* 0x406CDE90 */
1:  cmp  w9, #2688
    b.ne 2f
    mov  w9, #4                     /* FIX2 F1: size group 4 (OGROWS) for the NCTG bitrate; was #3 = 6K 60p row 0 */
    b    EXT_REC_HIT                /* 0x406CDE90 */
2:  cmp  w9, #0x8C0                 /* displaced stock compare */
    b    EXT_REC_RET                /* 0x406CDDDC */

/* og_crop (B from 0x40D21EC8) : dead for N-RAW (type 2 branches away). Keep the
 * stock behaviour by replaying the original target 0x401E84E0 (L-1). */
.balign 16
.global og_crop
og_crop:
    b    EXT_CROP_STOCK             /* 0x401E84E0 */

/* og_cls2 / AC-P09b (B from 0x407ADE40; w9 = height) [RECON]
 * w9==0x8DC(2268) || w9==0xA80(2688) -> b 0x407ADD48 ; else b 0x407ADE48 */
.balign 16
.global og_cls2
og_cls2:
    cmp  w9, #0x8DC
    b.eq 1f
    cmp  w9, #0xA80
    b.ne 2f
1:  b    EXT_CLS2_EQ               /* 0x407ADD48 */
2:  b    EXT_CLS2_NE               /* 0x407ADE48 */

/* og_nrmt_crop (B from 0x4106FB70; x0=ctx, x1=rec) out = 00 a a b b, w0=5 [RECON]
 * size 3 -> 00 04 04 02 02 ; size 4 -> 00 04 04 04 04 ; else 00 06 06 04 04 */
.balign 16
.global og_nrmt_crop
og_nrmt_crop:
    ldr  w8, [x0, #0x360]
    mov  w9, #6
    mov  w10, #4
    cmp  w8, #4
    b.ne 1f
    mov  w9, #4
    b    2f
1:  cmp  w8, #3
    b.ne 2f
    mov  w9, #4
    mov  w10, #2
2:  strb wzr, [x1]
    strb w9,  [x1, #1]
    strb w9,  [x1, #2]
    strb w10, [x1, #3]
    strb w10, [x1, #4]
    mov  w0, #5
    ret

/* og_0045 (B from 0x410707DC; w9=tbl W, w8=tbl H, x1=rec, hdr already written) [RECON]
 * size 3 -> (4,2,4032,2688) ; size 6 -> (6,4,6048,4032) ; else resume 0x410707E0 */
.balign 16
.global og_0045
og_0045:
    ldr  w10, [x0, #0x360]
    cmp  w10, #3
    b.eq 3f
    cmp  w10, #6
    b.eq 4f
    cmp  w10, #4
    mov  w10, #6
    mov  w11, #4
    csel w10, w11, w10, eq          /* == old cave (FX 16:9) */
    b    EXT_0045_RESUME            /* 0x410707E0 */
3:  mov  w10, #4
    mov  w12, #2
    movz w9, #4032
    movz w8, #2688
    b    5f
4:  mov  w10, #6
    mov  w12, #4
    movz w9, #6048
    movz w8, #4032
5:  strb w10, [x1, #8]
    strb wzr, [x1, #9]
    strb w12, [x1, #0xA]
    strb wzr, [x1, #0xB]
    strb w9,  [x1, #0xC]
    lsr  w9,  w9, #8
    strb w9,  [x1, #0xD]
    strb w8,  [x1, #0xE]
    lsr  w8,  w8, #8
    strb w8,  [x1, #0xF]
    mov  w0, #0x10
    ret

/* og_nctg_proxy_mode3 (ptr from 0x43E9E1A0[1]) 4032x2688 then b 0x406D1A14 [RECON] */
.balign 16
.global og_nctg_proxy_mode3
og_nctg_proxy_mode3:
    movz w8, #4032
    movz w9, #2688
    b    EXT_NCTG_PROXY_RET         /* 0x406D1A14 : strh w8,[x1,#0x102]; w9,[x1,#0x104] */

/* og_nctg_crop (fn ptr at desc 0x0A02979C10) [RECON Part D §4]
 *   call stock 0x406D2260, then if result==1 && [x0,#0xEC]==0 && [x0,#0xC] in {3,6}
 *   write crop {11,6064,4040,6064,4040,0,0} at x1+0x342. */
.balign 16
.global og_nctg_crop
og_nctg_crop:
    stp  x0, x1, [sp, #-32]!
    str  x30, [sp, #16]
    bl   EXT_NCTG_CROP_STOCK        /* 0x406D2260 */
    mov  w2, w0                     /* stock result */
    ldr  x3, [sp, #0]              /* x0 (ctx) */
    ldr  x1, [sp, #8]             /* x1 (rec) */
    cmp  w2, #1
    b.ne .Lnctg_ret
    ldrb w8, [x3, #0xEC]
    cbnz w8, .Lnctg_ret
    ldr  w8, [x3, #0xC]
    cmp  w8, #3
    b.eq 1f
    cmp  w8, #6
    b.ne .Lnctg_ret
1:  add  x4, x1, #0x342
    mov  w8, #11
    strh w8, [x4]
    movz w8, #6064
    strh w8, [x4, #2]
    movz w8, #4040
    strh w8, [x4, #4]
    movz w8, #6064
    strh w8, [x4, #6]
    movz w8, #4040
    strh w8, [x4, #8]
    strh wzr, [x4, #0xA]
    strh wzr, [x4, #0xC]
.Lnctg_ret:
    mov  w0, w2
    ldr  x30, [sp, #16]
    add  sp, sp, #32
    ret

/* og_proxy_sps (BL from 0x403510A4 / 0x403525B4) [RECON Part D §5]
 *   swap x1 for the 27:32-SAR SPS only when w2==24, [x0] in {1,2},
 *   [x0+0x518]==1920, [x0+0x51C]==1080, og_kind!=0 ; then tail 0x40CF026C. */
.balign 16
.global og_proxy_sps
og_proxy_sps:
    cmp  w2, #24
    b.ne .Lsps_tail
    ldr  w8, [x0]
    sub  w8, w8, #1
    cmp  w8, #1
    b.hi .Lsps_tail                 /* [x0] not 1 or 2 */
    ldr  w8, [x0, #0x518]
    movz w9, #1920
    cmp  w8, w9
    b.ne .Lsps_tail
    ldr  w8, [x0, #0x51C]
    movz w9, #1080
    cmp  w8, w9
    b.ne .Lsps_tail
    OGKIND x9
    ldr  w9, [x9]
    cbz  w9, .Lsps_tail             /* not an OG recording */
    adr  x1, og_sps_repl            /* 24-B SAR 27:32 SPS */
.Lsps_tail:
    b    EXT_SPS_WRITER             /* 0x40CF026C */

/* cave_233e_s3 (ptr from table 0x43E960E0[3] at 0x43E960F8) [VERIFIED followup-1 §1.2]
 *   w20 ft, w21 size, w22 rate(E55 6/7/8), w8 selector(High==1), w27 out.
 *   (6,3) -> 0x17/0x19/0x1B High, 0x18/0x1A/0x1C Normal; else stock case-3 body. */
.balign 16
.global cave_233e_s3
cave_233e_s3:
    cmp  w20, #6                    /* ft gate: non-N-RAW keeps stock */
    b.ne 1f
    sub  w9, w22, #6                /* rate 6/7/8 -> 0/1/2 */
    cmp  w9, #3
    b.hs 2f                         /* other rates: keep w27 */
    lsl  w9, w9, #1
    /* F0.3: stock size-4 (4K) masters for 30/25/24p are 0x1F/0x21/0x23
     * (0x406A9798/0x406A97A4/0x406A97B0). The old #0x17 base announced
     * 0x17/0x19/0x1B = stock 4K 120p/100p/60p for OG 30p/25p/24p. */
    add  w9, w9, #0x1F              /* 0x1F/0x21/0x23 */
    cmp  w8, #1                     /* High == 1 */
    cinc w27, w9, ne                /* Normal -> 0x20/0x22/0x24 */
2:  b    EXT_233E_RET               /* 0x406A9858 */
1:  sub  w8, w22, #6                /* stock case-3 body (ft != 6) */
    add  w9, w22, #4
    cmp  w8, #3
    csel w27, w9, w27, lo
    b    EXT_233E_RET

/* ==========================================================================
 *  rodata (RX cave data)
 * ==========================================================================*/
.balign 8
/* 16:9 Fine/Basic bps (Layer 1): size_grp 1 FX (rows 0..6), 2 DX (rows 7..13).
 * 14 x {u64 fine, u64 basic}, rates 120,100,60,50,30,25,24. (unchanged.) */
og_fine_basic_bps:
    .quad 0, 0
    .quad 0, 0
    .quad 1165000000, 614000000
    .quad  987000000, 527000000
    .quad  586000000, 311000000
    .quad  499000000, 269000000
    .quad  479000000, 258000000
    .quad 2289000000, 1212000000
    .quad 1930000000, 1031000000
    .quad 1146000000,  607000000
    .quad  961000000,  512000000
    .quad  573000000,  304000000
    .quad  484000000,  259000000
    .quad  466000000,  251000000

/* 4K 3:2 OGROWS : 3 rates (30p,25p,24p) x 4 tiers (High,Fine,Normal,Basic).
 * 24-B row {u32 dims(4040|2692<<16), u32 num, u32 den, u32 flags=1, u64 bps}.
 * dims 4040|2692<<16 = 0x0A840FC8.  idx = (rate-4)*4 + tier. (slice-A §5.)   */
.balign 8
og_4k_rows:
    /* 30p (num 30000 / den 1001) */
    .word 0x0A840FC8, 30000, 1001, 1
    .quad 1010000000                 /* High  */
    .word 0x0A840FC8, 30000, 1001, 1
    .quad  687000000                 /* Fine  */
    .word 0x0A840FC8, 30000, 1001, 1
    .quad  524000000                 /* Normal*/
    .word 0x0A840FC8, 30000, 1001, 1
    .quad  362000000                 /* Basic */
    /* 25p (num 25000 / den 1000) */
    .word 0x0A840FC8, 25000, 1000, 1
    .quad  855000000
    .word 0x0A840FC8, 25000, 1000, 1
    .quad  584000000
    .word 0x0A840FC8, 25000, 1000, 1
    .quad  442000000
    .word 0x0A840FC8, 25000, 1000, 1
    .quad  312000000
    /* 24p (num 24000 / den 1001) */
    .word 0x0A840FC8, 24000, 1001, 1
    .quad  819000000
    .word 0x0A840FC8, 24000, 1001, 1
    .quad  560000000
    .word 0x0A840FC8, 24000, 1001, 1
    .quad  429000000
    .word 0x0A840FC8, 24000, 1001, 1
    .quad  299000000

/* og_jt1 20-B OG sensor-settings record (slice-A §A.2):
 * 0100 b017 000d 0300 9900 0c00 0c00 0c00 0002 0007  (little-endian u16s) */
.balign 4
og_jt1_rec:
    .short 0x0001, 0x17b0, 0x0d00, 0x0003, 0x0099
    .short 0x000c, 0x000c, 0x000c, 0x0200, 0x0700

/* 24-B proxy SPS, VUI aspect_ratio_idc=255, SAR 27:32 (z63 sar[], Part D §5) */
.balign 4
og_sps_repl:
    .byte 0x67,0x64,0x00,0x2a,0xac,0xd3,0x01,0xe0
    .byte 0x08,0x9f,0x97,0xff,0x00,0x1b,0x00,0x20
    .byte 0x6e,0x02,0x02,0x02,0x0f,0x1c,0x31,0x96

.global og_sliceA_cave_end
og_sliceA_cave_end:
