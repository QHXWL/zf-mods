/* zf_nraw_cave.S - Standalone N-RAW EL1 Cave (Slice 3 @ ZF_NRAW_VA = 0x4129F000, <= 124 KiB).
 *
 * Implements the full 5-family simultaneous N-RAW feature set on stock Nikon Zf C 3.01 + Fenestra SDK:
 *   1. 6K 3:2 Open Gate (6048x4032 / 6060x4040, E53=2, og_kind=6) 30/25/24p, High clamped 2.5 bpp
 *   2. 6K 16:9          (6048x3402 / 6060x3410, E53=6, og_kind=0) 30/25/24p, High unclamped 3.0 bpp
 *   3. 4K 3:2 Open Gate (4032x2688 / 4040x2692, E53=3, og_kind=3) 30/25/24p, 3.0/2.0/1.5/1.0 bpp
 *   4. 4.0K FX 16:9     (4032x2268 / 4040x2276, E53=4, og_kind=0) 30/25/24p, Z5II rates + Fine/Basic
 *   5. 4.0K DX 16:9     (3984x2240 / 3996x2248, E53=5, og_kind=0) 30/25/24p, Z5II rates + Fine/Basic
 *
 * Strict invariants:
 *   - Zero FP/SIMD instructions (CPACR_EL1 safe).
 *   - Zero writes to RO cave VA 0x4129F000..0x412BDFFF or 0x4128C000..0x4128FFFF from EL1;
 *     all mutable writes to Slice 3 or ZfVidHub address cave_rw_pa / hub_rw_pa (0x0Axxxxxxxx).
 *   - B-chained resource hooks (0x40338EE8 text, 0x40338A1C icon_idx, 0x40338AEC icon_val).
 *   - 100% ft=6-exclusive hooks for LV OSD (0x40425E2C), i-Menu tile (0x404E770C), and Subpage 0x4D.
 */

    .section .text, "ax", %progbits
    .balign 16

    /* Shared constants (must match common/zf_suite_abi.h) */
    .equ ZF_VIDHUB_VA,              0x4128c000
    .equ ZF_NRAW_VA,                0x4129f000
    .equ ZF_NRAW_MAGIC,             0x4e524157  /* "NRAW" */

    .equ ZF_VH_OFF_RW_PA,           0x0008
    .equ ZF_VH_OFF_OG_KIND,         0x0020
    .equ ZF_VH_OFF_NRAW_TIER,       0x0024

    /* Slice 3 mutable header offsets (written ONLY via cave_rw_pa) */
    .equ OFF_MAGIC,                 0x00
    .equ OFF_ENABLED,               0x04
    .equ OFF_CAVE_RW_PA,            0x08
    .equ OFF_HUB_RW_PA,             0x10
    .equ OFF_CHAIN_TEXT_NEXT,       0x18
    .equ OFF_CHAIN_ICON_IDX_NEXT,   0x20
    .equ OFF_CHAIN_ICON_VAL_NEXT,   0x28
    .equ OFF_STOCK_SAVED,           0x30

    /* Camera live RAM addresses */
    .equ MOVIE_WORK,                0x0a03308bf0
    .equ STATE_BLK,                 0x0a033099b0
    .equ GLOBAL_RATE_ROW,           0x0a03309b28
    .equ SNOR_CARRIER,              0x0a03e4e134
    .equ P1F1E,                     0x0a03e5c224  /* +0x3d8 = eff_ft */

    /* Stock EG functions / return sites are resolved via --defsym at link time */

    /* Virtual ID ranges */
    .equ TID_BASE,                  0x6000
    .equ TID_COUNT,                 25          /* 0x6000..0x6018 (0x6014..0x6015 empty -> pass) */
    .equ ICON_BASE,                 0x7150
    .equ ICON_COUNT,                72          /* 0x7150..0x7197 */

.macro LDX reg, val
    movz    \reg, #(\val & 0xffff)
    movk    \reg, #((\val >> 16) & 0xffff), lsl #16
    movk    \reg, #((\val >> 32) & 0xffff), lsl #32
.endm

.macro LDVA32 reg, val
    movz    \reg, #(\val & 0xffff)
    movk    \reg, #((\val >> 16) & 0xffff), lsl #16
.endm

.macro VH_RO reg
    LDVA32  \reg, ZF_VIDHUB_VA
.endm

.macro HDR_RO reg
    LDVA32  \reg, ZF_NRAW_VA
.endm

/* ============================================================================
 * 0. Mutable Slice 3 Header @ +0x0000 (64 B, written ONLY via cave_rw_pa)
 * ============================================================================ */
    .global zf_nraw_hdr
zf_nraw_hdr:
    .word   0                       /* +0x00 magic ("NRAW" after init) */
    .word   0                       /* +0x04 enabled (0=passthrough, 1=active) */
    .quad   0                       /* +0x08 cave_rw_pa */
    .quad   0                       /* +0x10 hub_rw_pa */
    .quad   0                       /* +0x18 chain_text_next */
    .quad   0                       /* +0x20 chain_icon_idx_next */
    .quad   0                       /* +0x28 chain_icon_val_next */
    .quad   0                       /* +0x30 reserved */
    .quad   0                       /* +0x38 reserved */

/* ============================================================================
 * 1. EL1 One-Shot Initializer:
 *      uint64_t zf_nraw_el1_init(uint64_t cave_rw_pa, uint64_t hub_rw_pa)
 *    Clones Video Shooting Menu rows + Subpage 0x4D header into Slice 3,
 *    applies all ZfVidHub + RW .data N-RAW tables, hydrates tier from SNOR,
 *    and cleans D-cache. Returns ZF_NRAW_MAGIC on success, 0 on bad args.
 * ============================================================================ */
    .balign 16
    .global zf_nraw_el1_init
    .type zf_nraw_el1_init, %function
zf_nraw_el1_init:
    stp     x19, x20, [sp, #-48]!
    stp     x21, x22, [sp, #16]
    stp     x23, x30, [sp, #32]

    /* Validate both PAs: 4-KiB aligned and inside 0x0Axxxxxxxx */
    tst     x0, #0xfff
    b.ne    .Linit_fail
    tst     x1, #0xfff
    b.ne    .Linit_fail
    lsr     x8, x0, #30
    cmp     x8, #0x28
    b.ne    .Linit_fail
    lsr     x8, x1, #30
    cmp     x8, #0x28
    b.ne    .Linit_fail

    mov     x19, x0                 /* x19 = cave_rw_pa */
    mov     x20, x1                 /* x20 = hub_rw_pa */
    HDR_RO  x21                     /* x21 = ZF_NRAW_VA */

    /* 1) Publish Slice 3 header */
    LDVA32  w8, ZF_NRAW_MAGIC
    str     w8, [x19, #OFF_MAGIC]
    mov     w8, #1
    str     w8, [x19, #OFF_ENABLED]
    str     x19, [x19, #OFF_CAVE_RW_PA]
    str     x20, [x19, #OFF_HUB_RW_PA]

    /* 2) Clone Video Shooting Menu rows (0x439E0688, 44*44 = 1936 B) -> nraw_vidmenu_rows */
    adrp    x14, nraw_vidmenu_rows
    add     x14, x14, :lo12:nraw_vidmenu_rows
    sub     x14, x14, x21
    add     x14, x19, x14           /* dst in cave_rw_pa */
    LDVA32  x15, 0x439e0688
    mov     w16, #1936
1:  ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    1b
    /* Patch row [9] (0x3030) tid -> 0x600F ("Video quality (N-RAW)") */
    sub     x14, x14, #1936
    mov     w8, #0x600f
    str     w8, [x14, #(9 * 44)]

    /* 3) Clone Subpage 0x4D header (0x439E40B8, 272 B) -> nraw_sub4d_hdr; patch +0x44 title -> 0x600F */
    adrp    x14, nraw_sub4d_hdr
    add     x14, x14, :lo12:nraw_sub4d_hdr
    sub     x14, x14, x21
    add     x14, x19, x14
    LDVA32  x15, 0x439e40b8
    mov     w16, #272
3:  ldr     w17, [x15], #4
    str     w17, [x14], #4
    subs    w16, w16, #4
    b.ne    3b
    sub     x14, x14, #272
    mov     w8, #0x600f
    strh    w8, [x14, #0x44]

    /* 4a) Snapshot live stock RW .data blocks into blk_*_off once before first apply */
    ldr     w8, [x19, #OFF_STOCK_SAVED]
    cbnz    w8, .Lblk_saved
    adrp    x12, nraw_block_ops
    add     x12, x12, :lo12:nraw_block_ops
4:  ldr     w13, [x12, #0x10]       /* len */
    cbz     w13, 6f
    ldr     x14, [x12, #0x00]       /* src = live stock dst_vma */
    ldr     w15, [x12, #0x0c]       /* off_off */
    add     x16, x19, x15, uxtw     /* dst = cave_rw_pa + off_off */
    mov     x0, x16
    mov     w1, w13
5:  ldr     w17, [x14], #4
    str     w17, [x16], #4
    subs    w13, w13, #4
    b.ne    5b
    bl      nraw_dcache_clean
    add     x12, x12, #24
    b       4b
6:  mov     w8, #1
    str     w8, [x19, #OFF_STOCK_SAVED]
.Lblk_saved:

    /* 4b) Apply scalar + block tables in ON mode (w0 = 1) */
    mov     x0, x20                 /* hub_rw_pa */
    mov     w1, #1                  /* mode = ON */
    bl      nraw_apply_tables

    /* 5) Hydrate tier from SNOR carrier 0x0A03E4E134 -> hub_rw_pa + ZF_VH_OFF_NRAW_TIER */
    bl      og_persist_hydrate

    /* 6) Clean D-cache over Slice 3 mutable header + cloned tables + ZfVidHub tables */
    mov     x0, x19
    mov     w1, #64
    bl      nraw_dcache_clean

    adrp    x0, nraw_vidmenu_rows
    add     x0, x0, :lo12:nraw_vidmenu_rows
    sub     x0, x0, x21
    add     x0, x19, x0
    mov     w1, #(1936 + 272 + 64)
    bl      nraw_dcache_clean

    mov     x0, x20
    mov     w1, #0x3000
    bl      nraw_dcache_clean

    LDVA32  w0, ZF_NRAW_MAGIC
    b       .Linit_ret

.Linit_fail:
    mov     x0, xzr
.Linit_ret:
    ldp     x23, x30, [sp, #32]
    ldp     x21, x22, [sp, #16]
    ldp     x19, x20, [sp], #48
    ret

/* ============================================================================
 * 2. EL1 Clean Restore (Off / Stock):
 *      uint64_t zf_nraw_el1_restore(uint64_t cave_rw_pa, uint64_t hub_rw_pa)
 *    Restores all ZfVidHub ft=6 entries + all RW .data tables to stock Zf C 3.01,
 *    clears enabled=0 (transparent B-chain passthrough), cleans D-cache.
 * ============================================================================ */
    .balign 16
    .global zf_nraw_el1_restore
    .type zf_nraw_el1_restore, %function
zf_nraw_el1_restore:
    stp     x19, x20, [sp, #-32]!
    stp     x21, x30, [sp, #16]

    tst     x0, #0xfff
    b.ne    .Lrest_fail
    tst     x1, #0xfff
    b.ne    .Lrest_fail
    lsr     x8, x0, #30
    cmp     x8, #0x28
    b.ne    .Lrest_fail
    lsr     x8, x1, #30
    cmp     x8, #0x28
    b.ne    .Lrest_fail

    mov     x19, x0                 /* cave_rw_pa */
    mov     x20, x1                 /* hub_rw_pa */

    /* Restore all scalar + block tables in OFF/stock mode (w1 = 0) */
    mov     x0, x20
    mov     w1, #0
    bl      nraw_apply_tables

    /* Mark enabled = 0 (transparent passthrough if B-chain still linked) */
    str     wzr, [x19, #OFF_ENABLED]

    mov     x0, x19
    mov     w1, #64
    bl      nraw_dcache_clean

    mov     x0, x20
    mov     w1, #0x3000
    bl      nraw_dcache_clean

    mov     x0, #1
    b       .Lrest_ret

.Lrest_fail:
    mov     x0, xzr
.Lrest_ret:
    ldp     x21, x30, [sp, #16]
    ldp     x19, x20, [sp], #32
    ret

/* ============================================================================
 * 3. EL1 Tier Setter (called from Fenestra UI to stay in sync with Subpage 0x4D & SNOR):
 *      uint64_t zf_nraw_el1_set_tier(uint64_t hub_rw_pa, uint32_t tier)
 * ============================================================================ */
    .balign 16
    .global zf_nraw_el1_set_tier
    .type zf_nraw_el1_set_tier, %function
zf_nraw_el1_set_tier:
    stp     x19, x30, [sp, #-16]!
    and     w2, w1, #3              /* w2 = tier 0..3 */
    cmp     w2, #2
    cset    w1, lo                  /* w1 = class: 1 for High/Fine, 0 for Normal/Basic */
    movz    w0, #0x0e58
    movk    w0, #0x0500, lsl #16    /* w0 = 0x05000E58 */
    bl      og_persist_commit
    ldp     x19, x30, [sp], #16
    ret

/* ============================================================================
 * Internal: nraw_dcache_clean(x0 = base, w1 = len)
 * ============================================================================ */
    .balign 16
nraw_dcache_clean:
    and     x2, x0, #~63
    add     x3, x0, w1, uxtw
1:  dc      cvau, x2
    add     x2, x2, #64
    cmp     x2, x3
    b.lo    1b
    dsb     ish
    ret

/* ============================================================================
 * Internal: nraw_apply_tables(x0 = hub_rw_pa, w1 = is_on [1=ON, 0=RESTORE])
 *
 * Scalar table format (nraw_scalar_ops, 32 B/entry, terminated by width==0):
 *   +0x00 u64 addr_or_off  (absolute VMA if (flags&1)==0, else hub_rw_pa + off)
 *   +0x08 u64 on_val
 *   +0x10 u64 off_val
 *   +0x18 u32 width        (2, 4, or 8; 0 = end)
 *   +0x1C u32 flags        (bit0: hub_rel, bit1: conditional-only-if-expected)
 *
 * Block table format (nraw_block_ops, 24 B/entry, terminated by len==0):
 *   +0x00 u64 dst_vma      (RW .data VMA)
 *   +0x08 u32 on_off       (offset from ZF_NRAW_VA to ON bytes)
 *   +0x0C u32 off_off      (offset from ZF_NRAW_VA to stock bytes)
 *   +0x10 u32 len          (multiple of 4; 0 = end)
 *   +0x14 u32 pad
 * ============================================================================ */
    .balign 16
nraw_apply_tables:
    mov     x9, x0                  /* x9 = hub_rw_pa */
    mov     w10, w1                 /* w10 = is_on */
    HDR_RO  x11                     /* x11 = ZF_NRAW_VA */

    /* ---- Scalar ops ---- */
    adrp    x12, nraw_scalar_ops
    add     x12, x12, :lo12:nraw_scalar_ops
.Lsc_loop:
    ldr     w13, [x12, #0x18]       /* width */
    cbz     w13, .Lsc_done
    ldr     x14, [x12, #0x00]       /* addr_or_off */
    ldr     w15, [x12, #0x1c]       /* flags */
    tst     w15, #1
    b.eq    1f
    add     x14, x9, x14            /* hub_rw_pa + off */
1:  ldr     x16, [x12, #0x08]       /* on_val */
    ldr     x17, [x12, #0x10]       /* off_val */
    /* Select target val (x0) and expected preimage (x1) for conditional flag */
    cbnz    w10, 2f
    mov     x0, x17                 /* restore: write off_val */
    mov     x1, x16                 /* expected if conditional: on_val */
    b       3f
2:  mov     x0, x16                 /* on: write on_val */
    mov     x1, x17                 /* expected if conditional: off_val */
3:  tst     w15, #2
    b.eq    .Lsc_write
    /* Conditional check */
    cmp     w13, #8
    b.eq    4f
    cmp     w13, #4
    b.eq    5f
    ldrh    w2, [x14]
    cmp     w2, w1
    b.ne    .Lsc_next
    b       .Lsc_write
4:  ldr     x2, [x14]
    cmp     x2, x1
    b.ne    .Lsc_next
    b       .Lsc_write
5:  ldr     w2, [x14]
    cmp     w2, w1
    b.ne    .Lsc_next
.Lsc_write:
    cmp     w13, #8
    b.eq    6f
    cmp     w13, #4
    b.eq    7f
    strh    w0, [x14]
    b       .Lsc_next
6:  str     x0, [x14]
    b       .Lsc_next
7:  str     w0, [x14]
.Lsc_next:
    add     x12, x12, #32
    b       .Lsc_loop
.Lsc_done:

    /* ---- Block copy ops ---- */
    adrp    x12, nraw_block_ops
    add     x12, x12, :lo12:nraw_block_ops
.Lbk_loop:
    ldr     w13, [x12, #0x10]       /* len */
    cbz     w13, .Lbk_done
    ldr     x14, [x12, #0x00]       /* dst_vma */
    cbnz    w10, 1f
    ldr     w15, [x12, #0x0c]       /* off_off */
    b       2f
1:  ldr     w15, [x12, #0x08]       /* on_off */
2:  add     x15, x11, x15, uxtw     /* src = ZF_NRAW_VA + off */
3:  ldr     w16, [x15], #4
    str     w16, [x14], #4
    subs    w13, w13, #4
    b.ne    3b
    add     x12, x12, #24
    b       .Lbk_loop
.Lbk_done:
    ret

/* ============================================================================
 * 4. B-Chained Resource Hooks (Text 0x40338EE8, Icon Idx 0x40338A1C, Icon Val 0x40338AEC)
 * ============================================================================ */

/* 4a. nraw_text_entry (B-chained from 0x40338EE8)
 *     w0 = lang (0..28), w1 = tid, x2 = &out_ptr, x3 = &out_len
 *     Handles 0x6000..0x6018 (except empty slots where va==0 -> miss). */
    .balign 16
    .global nraw_text_entry
nraw_text_entry:
    HDR_RO  x8
    ldr     w9, [x8, #OFF_ENABLED]
    cbz     w9, .Ltxt_miss
    mov     w9, #TID_BASE
    sub     w9, w1, w9
    cmp     w9, #TID_COUNT
    b.hs    .Ltxt_miss
    cmp     w0, #28
    mov     w10, #1                 /* fallback lang = English (1) */
    csel    w10, w0, w10, ls
    mov     w11, #TID_COUNT
    madd    w9, w10, w11, w9        /* slot = lang * 25 + (tid - 0x6000) */
    adrp    x10, nraw_text_idx
    add     x10, x10, :lo12:nraw_text_idx
    add     x10, x10, w9, uxtw #3   /* 8-B entry: {u32 str_va, u32 byte_len} */
    ldr     w11, [x10, #0]
    cbz     w11, .Ltxt_miss         /* empty slot (e.g. 0x6014/0x6015) -> chain */
    ldr     w12, [x10, #4]
    cbz     x2, 1f
    str     x11, [x2]
1:  cbz     x3, 2f
    str     w12, [x3]
2:  ret

.Ltxt_miss:
    ldr     x9, [x8, #OFF_CHAIN_TEXT_NEXT]
    cbz     x9, .Ltxt_stock
    br      x9
.Ltxt_stock:
    mov     x9, #0xf6a8             /* displaced instruction @ 0x40338EE8 */
    b       EXT_TEXT_STOCK_CONT     /* 0x40338EEC */

/* 4b. nraw_icon_idx (B-chained from 0x40338A1C)
 *     x0 = &icon_id, x1 = out_desc ({u16 kind@+0, u32 len@+4, u64 ptr@+16}) */
    .balign 16
    .global nraw_icon_idx
nraw_icon_idx:
    HDR_RO  x9
    ldr     w10, [x9, #OFF_ENABLED]
    cbz     w10, .Liidx_miss
    ldr     w8, [x0]
    mov     w10, #ICON_BASE
    sub     w10, w8, w10
    cmp     w10, #ICON_COUNT
    b.hs    .Liidx_miss
    adrp    x11, nraw_icon_descs
    add     x11, x11, :lo12:nraw_icon_descs
    add     x11, x11, w10, uxtw #4  /* 16-B entry: {u32 kind, u32 len, u64 va} */
    ldr     w12, [x11, #0]          /* kind = 0x100 */
    ldr     w13, [x11, #4]          /* len */
    ldr     x14, [x11, #8]          /* data_va */
    strh    w12, [x1, #0]
    str     w13, [x1, #4]
    str     x14, [x1, #0x10]
    ret

.Liidx_miss:
    ldr     x9, [x9, #OFF_CHAIN_ICON_IDX_NEXT]
    cbz     x9, .Liidx_stock
    br      x9
.Liidx_stock:
    mov     x9, #0x2678             /* displaced instruction @ 0x40338A1C */
    b       EXT_ICON_IDX_STOCK_CONT /* 0x40338A20 */

/* 4c. nraw_icon_val (B-chained from 0x40338AEC)
 *     w0 = icon_id, x1 = &out_len, x2 = &out_ptr */
    .balign 16
    .global nraw_icon_val
nraw_icon_val:
    HDR_RO  x8
    ldr     w9, [x8, #OFF_ENABLED]
    cbz     w9, .Lival_miss
    mov     w9, #ICON_BASE
    sub     w9, w0, w9
    cmp     w9, #ICON_COUNT
    b.hs    .Lival_miss
    adrp    x10, nraw_icon_descs
    add     x10, x10, :lo12:nraw_icon_descs
    add     x10, x10, w9, uxtw #4   /* 16-B entry: {u32 kind, u32 len, u64 va} */
    ldr     w11, [x10, #4]          /* len */
    ldr     x12, [x10, #8]          /* data_va */
    str     w11, [x1]
    str     x12, [x2]
    ret

.Lival_miss:
    ldr     x9, [x8, #OFF_CHAIN_ICON_VAL_NEXT]
    cbz     x9, .Lival_stock
    br      x9
.Lival_stock:
    mov     x8, #0x2678             /* displaced instruction @ 0x40338AEC */
    b       EXT_ICON_VAL_STOCK_CONT /* 0x40338AF0 */

/* ============================================================================
 * 5. N-RAW 4-Tier Rate Copy & Budget Engine (ALL 5 Families)
 *    - nraw_rate_copy: BL from 0x40D20418, 0x40D21798, 0x40D24674
 *    - nraw_budget:    BL from 0x40E4D770, 0x40E4D8E4
 * ============================================================================ */
    .balign 16
    .global nraw_rate_copy
nraw_rate_copy:
    stp     x19, x20, [sp, #-32]!
    str     x30, [sp, #16]
    mov     x19, x0                 /* req */
    mov     x20, x1                 /* row24 */

    bl      EXT_STOCK_COPY          /* uses repointed nraw_base_rate_tbl for stock High/Normal */

    ldr     w8, [x19, #0]           /* req.type */
    cmp     w8, #2                  /* 2 = N-RAW ONLY (never touch ProRes RAW type 1) */
    b.ne    .Lrc_done
    ldr     w9, [x19, #12]          /* quality class: 0=High, 1=Normal */
    cmp     w9, #1
    b.hi    .Lrc_done

    VH_RO   x12
    ldr     w12, [x12, #ZF_VH_OFF_NRAW_TIER]
    and     w12, w12, #3            /* tier 0..3 */

    ldr     w10, [x19, #4]          /* size_grp */
    cbz     w10, .Lrc_6k            /* size_grp == 0 -> 6K OG (og_kind==6) or 6K 16:9 */
    cmp     w10, #4                 /* size_grp == 4 -> 4K 3:2 OG */
    b.eq    .Lrc_4k_og

    /* ---- 4.0K FX (size_grp==1) or 4.0K DX (size_grp==2): Fine/Basic bps override ---- */
    sub     w10, w10, #1
    cmp     w10, #1
    b.hi    .Lrc_done
    ldr     w11, [x19, #8]          /* rate 0..6 */
    cmp     w11, #6
    b.hi    .Lrc_done
    cbnz    w9, 1f
    cmp     w12, #1                 /* High class + Fine */
    b.ne    .Lrc_done
    mov     w13, #0
    b       2f
1:  cmp     w12, #3                 /* Normal class + Basic */
    b.ne    .Lrc_done
    mov     w13, #1
2:  mov     w14, #7
    madd    w14, w10, w14, w11      /* idx = (size_grp-1)*7 + rate */
    adrp    x15, nraw_4k_fb_bps
    add     x15, x15, :lo12:nraw_4k_fb_bps
    add     x15, x15, w14, uxtw #4
    ldr     x16, [x15, w13, uxtw #3]
    cbz     x16, .Lrc_done
    str     x16, [x20, #16]
    b       .Lrc_done

    /* ---- 4K 3:2 OG (size_grp == 4): full 24-B row for all 4 tiers ---- */
.Lrc_4k_og:
    ldr     w11, [x19, #8]          /* rate: 4=30p, 5=25p, 6=24p */
    sub     w11, w11, #4
    cmp     w11, #2
    b.hi    .Lrc_done
    cbnz    w9, 1f
    cmp     w12, #2
    csel    w13, w12, wzr, lo
    b       2f
1:  cmp     w12, #2
    mov     w14, #2
    csel    w13, w12, w14, hs
2:  lsl     w8, w11, #2
    add     w8, w8, w13             /* idx 0..11 */
    mov     w15, #24
    mul     w8, w8, w15
    adrp    x16, nraw_4k_og_rows
    add     x16, x16, :lo12:nraw_4k_og_rows
    add     x16, x16, w8, uxtw
    ldp     x8, x9, [x16]
    ldr     x10, [x16, #16]
    stp     x8, x9, [x20]
    str     x10, [x20, #16]
    b       .Lrc_done

    /* ---- 6K (size_grp == 0): og_kind==6 -> 6K 3:2 OG (6060x4040, 2.5/2.0/1.5/1.0 bpp)
     *                          else       -> 6K 16:9   (6060x3410, Z5II H/N + Fine/Basic) ---- */
.Lrc_6k:
    ldr     w11, [x19, #8]          /* rate: 4=30p, 5=25p, 6=24p */
    sub     w11, w11, #4
    cmp     w11, #2
    b.hi    .Lrc_done
    VH_RO   x14
    ldr     w14, [x14, #ZF_VH_OFF_OG_KIND]
    cmp     w14, #6
    b.eq    .Lrc_6k_og

    /* 6K 16:9: override bps for Fine (cls=0, tier=1) and Basic (cls=1, tier=3) */
    cbnz    w9, 1f
    cmp     w12, #1
    b.ne    .Lrc_done
    mov     w13, #0
    b       2f
1:  cmp     w12, #3
    b.ne    .Lrc_done
    mov     w13, #1
2:  adrp    x15, nraw_6k_169_fb_bps
    add     x15, x15, :lo12:nraw_6k_169_fb_bps
    add     x15, x15, w11, uxtw #4
    ldr     x16, [x15, w13, uxtw #3]
    cbz     x16, .Lrc_done
    str     x16, [x20, #16]
    b       .Lrc_done

.Lrc_6k_og:
    /* 6K 3:2 OG: full 24-B row (6060x4040, 2.5/2.0/1.5/1.0 bpp) */
    cbnz    w9, 1f
    cmp     w12, #2
    csel    w13, w12, wzr, lo
    b       2f
1:  cmp     w12, #2
    mov     w14, #2
    csel    w13, w12, w14, hs
2:  lsl     w8, w11, #2
    add     w8, w8, w13             /* idx 0..11 */
    mov     w15, #24
    mul     w8, w8, w15
    adrp    x16, nraw_6k_og_rows
    add     x16, x16, :lo12:nraw_6k_og_rows
    add     x16, x16, w8, uxtw
    ldp     x8, x9, [x16]
    ldr     x10, [x16, #16]
    stp     x8, x9, [x20]
    str     x10, [x20, #16]

.Lrc_done:
    ldr     x30, [sp, #16]
    ldp     x19, x20, [sp], #32
    ret

/* nraw_budget(x0 = req, w1, x2 = out, x3) -> tail branch to EXT_STOCK_BUDGET (0x40E4DBD8)
 *   - req.type == 8 (N-RAW ONLY)
 *   - If coded dims == 6060x4040 (6K 3:2 OG): force [R+0xB8] = {8(2.5), 1(2.0), 7(1.5), 0(1.0)}[tier]
 *   - Else (incl. 6K 16:9 6060x3410): standard 4-tier remap keeping 3.0 bpp High (idx 2) unclamped! */
    .balign 16
    .global nraw_budget
nraw_budget:
    ldr     w8, [x0, #0]            /* req.type */
    cmp     w8, #8
    b.ne    .Lbud_tail

    /* Determine active coded dims offset: primary (+0x1A/+0x1C) if [x0+0x30]!=0 else secondary (+0x78/+0x7A) */
    ldr     x9, [x0, #0x30]
    cbnz    x9, 1f
    ldr     x9, [x0, #0x80]
    cbz     x9, .Lbud_tail
    ldrh    w13, [x0, #0x78]
    ldrh    w14, [x0, #0x7a]
    b       2f
1:  ldrh    w13, [x0, #0x1a]
    ldrh    w14, [x0, #0x1c]

2:  VH_RO   x10
    ldr     w10, [x10, #ZF_VH_OFF_NRAW_TIER]
    and     w10, w10, #3            /* tier 0..3 */

    /* Check for 6K 3:2 OG (6060 x 4040): MUST cap High at 2.5 bpp (idx 8) for IMBS 0x4F! */
    mov     w15, #6060
    cmp     w13, w15
    b.ne    .Lbud_std
    mov     w15, #4040
    cmp     w14, w15
    b.ne    .Lbud_std

    /* 6K 3:2 OG: idx = {8, 1, 7, 0}[tier] */
    movz    w12, #0x0108
    movk    w12, #0x0007, lsl #16
    lsl     w15, w10, #3
    lsr     w12, w12, w15
    and     w12, w12, #0xff
    str     w12, [x0, #0xb8]
    b       .Lbud_tail

.Lbud_std:
    ldr     w11, [x0, #0xb8]        /* current factor idx */
    mov     w12, w11
    cmp     w11, #2
    b.eq    .Lbud_high
    cmp     w11, #8
    b.eq    .Lbud_high
    cmp     w11, #7
    b.eq    .Lbud_norm
    cmp     w11, #1
    b.eq    .Lbud_stale_fine
    cmp     w11, #0
    b.eq    .Lbud_stale_basic
    b       .Lbud_tail

.Lbud_high:
    cmp     w10, #1
    b.ne    .Lbud_store
    mov     w12, #1                 /* Fine 2.0 bpp */
    b       .Lbud_store
.Lbud_norm:
    cmp     w10, #3
    b.ne    .Lbud_store
    mov     w12, #0                 /* Basic 1.0 bpp */
    b       .Lbud_store
.Lbud_stale_fine:
    cmp     w10, #1
    b.eq    .Lbud_store
    mov     w12, #2                 /* undo stale Fine -> High 3.0 bpp */
    b       .Lbud_store
.Lbud_stale_basic:
    cmp     w10, #3
    b.eq    .Lbud_store
    mov     w12, #7                 /* undo stale Basic -> Normal 1.5 bpp */
.Lbud_store:
    cmp     w12, w11
    b.eq    .Lbud_tail
    str     w12, [x0, #0xb8]
.Lbud_tail:
    b       EXT_STOCK_BUDGET

/* ============================================================================
 * 6. Native Subpage 0x4D (4-Tier Video Quality N-RAW Menu) + SNOR Persistence
 * ============================================================================ */

/* 6a. cave_quality_vis (B from 0x4057C9BC): show row 0x3030 strictly iff ft == 6 */
    .balign 16
    .global cave_quality_vis
cave_quality_vis:
    stp     x19, x30, [sp, #-32]!
    str     x20, [sp, #16]
    mov     x19, x0
    bl      EXT_HIDE_LIST
    movz    w0, #0x0e07
    movk    w0, #0x0600, lsl #16
    bl      EXT_PROP_GET
    cmp     w0, #6
    cset    w20, ne                 /* hidden unless ft == 6 (N-RAW) */
    mov     x0, x19
    mov     w1, #0x3030
    bl      EXT_FIND_ROW
    mov     w1, w0
    mov     w2, w20
    mov     x0, x19
    bl      EXT_SET_ROW_HIDDEN
    ldr     x20, [sp, #16]
    ldp     x19, x30, [sp], #32
    ret

/* 6b. cave_tier_cursor (BL from 0x40576834, 4 NOPs follow): w0 = GET(0x05000E58) -> w20 = cursor iid */
    .balign 16
    .global cave_tier_cursor
cave_tier_cursor:
    VH_RO   x10
    ldr     w9, [x10, #ZF_VH_OFF_NRAW_TIER]
    and     w9, w9, #3
    cbz     w0, 1f
    mov     w20, #0x3031            /* High quality */
    mov     w8, #0x33ae             /* Fine */
    cmp     w9, #1
    csel    w20, w8, w20, eq
    ret
1:  mov     w20, #0x3032            /* Normal */
    mov     w8, #0x33b3             /* Basic */
    cmp     w9, #3
    csel    w20, w8, w20, eq
    ret

/* 6c. cave_tier_commit (B from 0x405768B0): x8 = selected row, w0 = 0x05000E58 */
    .balign 16
    .global cave_tier_commit
cave_tier_commit:
    ldr     w8, [x8, #0x18]         /* row iid */
    mov     w9, #1
    mov     w11, #0x33ae
    cmp     w8, w11
    b.eq    1f
    mov     w9, #2
    mov     w11, #0x3032
    cmp     w8, w11
    b.eq    1f
    mov     w9, #3
    mov     w11, #0x33b3
    cmp     w8, w11
    b.eq    1f
    mov     w9, #0                  /* 0x3031 / default -> High */
1:  cmp     w9, #2
    cset    w1, lo                  /* w1 = 1 (High/Fine) or 0 (Normal/Basic) */
    mov     w2, w9                  /* w2 = tier 0..3 */
    b       og_persist_commit

/* 6d. cave_tier_text (BL from 0x4057CD50, replaces strb wzr, [sp, #0xc]): w8 = "HIGH"/"NORM" */
    .balign 16
    .global cave_tier_text
cave_tier_text:
    strb    wzr, [sp, #0xc]         /* displaced instruction */
    LDX     x10, P1F1E
    ldr     w10, [x10, #0x3d8]      /* eff_ft: only rewrite for N-RAW (ft==6) */
    cmp     w10, #6
    b.ne    2f
    VH_RO   x10
    ldr     w9, [x10, #ZF_VH_OFF_NRAW_TIER]
    and     w9, w9, #3
    movz    w11, #0x4948
    movk    w11, #0x4847, lsl #16   /* "HIGH" */
    cmp     w8, w11
    b.ne    1f
    cmp     w9, #1
    b.ne    2f
    movz    w8, #0x4946
    movk    w8, #0x454e, lsl #16    /* "FINE" */
    ret
1:  movz    w11, #0x4f4e
    movk    w11, #0x4d52, lsl #16   /* "NORM" */
    cmp     w8, w11
    b.ne    2f
    cmp     w9, #3
    b.ne    2f
    movz    w8, #0x4142
    movk    w8, #0x4353, lsl #16    /* "BASC" */
2:  ret

/* 6e. og_persist_commit(w0=0x05000E58, w1=class, w2=tier):
 *     Writes tier via hub_rw_pa + ZF_VH_OFF_NRAW_TIER (NEVER via RO VA!),
 *     calls prop_set, rolls back on refusal, writes SNOR v3 carrier + save,
 *     and runs og_tier_realign live CAS on 0x0A03309B38. */
    .balign 16
    .global og_persist_commit
og_persist_commit:
    stp     x19, x20, [sp, #-48]!
    stp     x21, x22, [sp, #16]
    stp     x23, x30, [sp, #32]

    mov     w19, w1                 /* class (1=High/Fine, 0=Normal/Basic) */
    and     w20, w2, #3             /* new tier 0..3 */
    VH_RO   x21
    ldr     w22, [x21, #ZF_VH_OFF_NRAW_TIER]
    ldr     x21, [x21, #ZF_VH_OFF_RW_PA]
    cbz     x21, .Lpc_ret0

    /* 1) Publish new tier to hub_rw_pa + ZF_VH_OFF_NRAW_TIER before prop_set */
    str     w20, [x21, #ZF_VH_OFF_NRAW_TIER]
    add     x8, x21, #ZF_VH_OFF_NRAW_TIER
    dc      cvau, x8
    dsb     ish

    bl      EXT_PROP_SET            /* prop_set(0x05000E58, class) */
    mov     w23, w0
    tbz     w23, #0, .Lpc_rollback

    /* 2) Save SNOR carrier 0x0A03E4E134 bytes 1..3 */
    mov     w0, w20
    bl      og_persist_store
    cbz     w0, .Lpc_realign
    bl      EXT_SNOR_SAVE

.Lpc_realign:
    eor     w0, w19, #1             /* state block quality: 0=High class, 1=Normal class */
    bl      og_tier_realign
    mov     w0, w23
    b       .Lpc_ret

.Lpc_rollback:
    str     w22, [x21, #ZF_VH_OFF_NRAW_TIER]
    add     x8, x21, #ZF_VH_OFF_NRAW_TIER
    dc      cvau, x8
    dsb     ish
    mov     w0, w23
    b       .Lpc_ret

.Lpc_ret0:
    mov     w0, wzr
.Lpc_ret:
    ldp     x23, x30, [sp, #32]
    ldp     x21, x22, [sp, #16]
    ldp     x19, x20, [sp], #48
    ret

/* Atomic store of tier (w0 = 0..3) into upper 24 bits of SNOR carrier 0x0A03E4E134 */
    .balign 16
og_persist_store:
    and     w0, w0, #3
    adr     x1, og_rec_hi_tbl
    ldr     w2, [x1, w0, uxtw #2]
    LDX     x3, SNOR_CARRIER
    mov     w6, #64
1:  subs    w6, w6, #1
    b.mi    .Lps_noop
    ldxr    w4, [x3]
    and     w5, w4, #0xff           /* byte 0 = Nikon bool */
    cmp     w5, #1
    b.hi    .Lps_clrex
    lsr     w7, w4, #8
    cbnz    w7, 2f
    cbz     w0, .Lps_clrex          /* leave stock empty SNOR untouched for tier 0 */
2:  cmp     w7, w2
    b.eq    .Lps_clrex
    orr     w5, w5, w2, lsl #8
    stxr    w8, w5, [x3]
    cbnz    w8, 1b
    mov     w0, #1
    ret
.Lps_clrex:
    clrex
.Lps_noop:
    mov     w0, #0
    ret

/* Hydrate tier from SNOR carrier 0x0A03E4E134 -> hub_rw_pa + ZF_VH_OFF_NRAW_TIER */
    .balign 16
    .global og_persist_hydrate
og_persist_hydrate:
    LDX     x1, SNOR_CARRIER
    ldr     w2, [x1]
    lsr     w2, w2, #8
    adr     x3, og_rec_hi_tbl
    mov     w4, #0
1:  ldr     w5, [x3, w4, uxtw #2]
    cmp     w2, w5
    b.eq    2f
    add     w4, w4, #1
    cmp     w4, #4
    b.lo    1b
    mov     w4, #0                  /* empty or unrecognized -> High (0) */
2:  VH_RO   x1
    ldr     x1, [x1, #ZF_VH_OFF_RW_PA]
    cbz     x1, 3f
    str     w4, [x1, #ZF_VH_OFF_NRAW_TIER]
    add     x1, x1, #ZF_VH_OFF_NRAW_TIER
    dc      cvau, x1
    dsb     ish
3:  ret

/* Hook at P-REINIT 0x40FD8EA4 (replaces bl 0x40FDD268); preserves w0 */
    .balign 16
    .global og_persist_reinit
og_persist_reinit:
    stp     x19, x30, [sp, #-16]!
    bl      EXT_REINIT_APPLY
    mov     w19, w0
    bl      og_persist_hydrate
    mov     w0, w19
    ldp     x19, x30, [sp], #16
    ret

/* Live same-class realign (High<->Fine / Normal<->Basic): CAS bps @ 0x0A03309B38 */
    .balign 16
og_tier_realign:
    stp     x19, x20, [sp, #-48]!
    stp     x21, x30, [sp, #16]
    sub     sp, sp, #48             /* [sp+0..15]=req, [sp+16..39]=row24 */

    mov     w19, w0
    LDX     x8, MOVIE_WORK
    ldr     w9, [x8]
    cbnz    w9, .Ltr_done

    LDX     x8, STATE_BLK
    ldr     w9, [x8, #0x6c]         /* type */
    cmp     w9, #2
    b.ne    .Ltr_done
    ldr     w10, [x8, #0x68]        /* quality */
    cmp     w10, w19
    b.ne    .Ltr_done
    ldr     w11, [x8, #0x60]        /* size_grp */
    ldr     w12, [x8, #0x64]        /* rate */

    stp     w9, w11, [sp, #0]
    stp     w12, w10, [sp, #8]
    mov     x0, sp
    add     x1, sp, #16
    bl      nraw_rate_copy

    LDX     x20, GLOBAL_RATE_ROW
    ldp     x8, x9, [sp, #16]
    ldp     x10, x11, [x20]
    cmp     x8, x10
    b.ne    .Ltr_done
    cmp     x9, x11
    b.ne    .Ltr_done

    ldr     x21, [sp, #32]
    add     x20, x20, #16           /* 0x0A03309B38 */
    mov     w12, #64
1:  subs    w12, w12, #1
    b.mi    .Ltr_done
    ldaxr   x8, [x20]
    cmp     x8, x21
    b.eq    2f
    stlxr   w9, x21, [x20]
    cbnz    w9, 1b
    b       .Ltr_done
2:  clrex
.Ltr_done:
    add     sp, sp, #48
    ldp     x21, x30, [sp, #16]
    ldp     x19, x20, [sp], #48
    ret

    .balign 4
og_rec_hi_tbl:
    .word   0x004ec000              /* tier 0: High   */
    .word   0x0052c400              /* tier 1: Fine   */
    .word   0x0076c800              /* tier 2: Normal */
    .word   0x006acc00              /* tier 3: Basic  */

/* ============================================================================
 * 7. ft=6-Exclusive LV OSD & i-Menu Tile Icon Hooks
 * ============================================================================ */

/* 7a. cave_nraw_lv_osd (B from 0x40425E2C — EXCLUSIVELY ft=6 arm!)
 *     In:  w0 = pair index (0..0x25)
 *     Out: x8 = pointer to {u16 osd_icon, u16 secondary_icon}, jumps to 0x40425E40.
 *     Maps all 5 families (6K OG, 6K 16:9, 4K OG, 4.0K FX, 4.0K DX) x 3 fps x 2 cls
 *     to our Slice 3 virtual icon pair table nraw_lv_osd_pairs (30 x 4 B):
 *       [0..5]   = 6K OG    (0x04..0x09 when og_kind==6)
 *       [6..11]  = 6K 16:9  (0x04..0x09 when og_kind!=6)
 *       [12..17] = 4K OG    (0x12..0x17 when og_kind==3)
 *       [18..23] = 4.0K FX  (0x12..0x17 when og_kind!=3)
 *       [24..29] = 4.0K DX  (0x1C..0x21) */
    .balign 16
    .global cave_nraw_lv_osd
cave_nraw_lv_osd:
    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]

    /* Check 6K range 0x04..0x09 */
    sub     w10, w0, #4
    cmp     w10, #6
    b.hs    1f
    cmp     w9, #6
    add     w11, w10, #6            /* 6K 16:9: 6..11 */
    csel    w10, w10, w11, eq       /* 6K OG:   0..5 */
    b       .Llv_hit

    /* Check 4K FX / 4K OG range 0x12..0x17 */
1:  sub     w10, w0, #0x12
    cmp     w10, #6
    b.hs    2f
    cmp     w9, #3
    add     w11, w10, #12           /* 4K OG:   12..17 */
    add     w10, w10, #18           /* 4.0K FX: 18..23 */
    csel    w10, w11, w10, eq
    b       .Llv_hit

    /* Check 4.0K DX range 0x1C..0x21 */
2:  sub     w10, w0, #0x1c
    cmp     w10, #6
    b.hs    .Llv_stock
    add     w10, w10, #24           /* 4.0K DX: 24..29 */

.Llv_hit:
    adrp    x8, nraw_lv_osd_pairs
    add     x8, x8, :lo12:nraw_lv_osd_pairs
    add     x8, x8, w10, uxtw #2
    b       EXT_LV_OSD_CONT         /* 0x40425E40 */

.Llv_stock:
    LDVA32  x8, 0x42a072a4
    add     x8, x8, w0, uxtw #2
    b       EXT_LV_OSD_CONT

/* 7b. cave_nraw_imenu_tile (B from 0x404E770C — EXCLUSIVELY ft=6 arm of 0x404E7680!)
 *     At 0x404E770C: x1 = ft6 master map (0x42A0760C High or 0x42A076A4 Normal),
 *     stack frame still active ([sp,#0x10]={x19,x30}, [sp]=x20, sp-=0x20).
 *     Calls 0x404E6C20(0x233E, x1, 0x13) -> w0 = stock tile_idx, then remaps into
 *     our 30 ft=6-exclusive 0x0A02878198 slots (zero overlap with ft=5 or ft=1..4!). */
    .balign 16
    .global cave_nraw_imenu_tile
cave_nraw_imenu_tile:
    mov     w2, #0x13
    mov     w0, #0x233e
    bl      EXT_TILE_LOOKUP         /* w0 = stock tile_idx */

    VH_RO   x9
    ldr     w9, [x9, #ZF_VH_OFF_OG_KIND]

    /* 6K: 0x04..0x09 -> [0..5] (OG) or [6..11] (16:9) */
    sub     w10, w0, #4
    cmp     w10, #6
    b.hs    1f
    cmp     w9, #6
    add     w11, w10, #6
    csel    w10, w10, w11, eq
    b       .Lti_map

    /* 4K FX / 4K OG: 0x12..0x17 -> [12..17] (OG) or [18..23] (FX) */
1:  sub     w10, w0, #0x12
    cmp     w10, #6
    b.hs    2f
    cmp     w9, #3
    add     w11, w10, #12
    add     w10, w10, #18
    csel    w10, w11, w10, eq
    b       .Lti_map

    /* 4.0K DX: 0x1C..0x21 -> [24..29] */
2:  sub     w10, w0, #0x1c
    cmp     w10, #6
    b.hs    .Lti_ret
    add     w10, w10, #24

.Lti_map:
    adrp    x11, nraw_imenu_tile_slots
    add     x11, x11, :lo12:nraw_imenu_tile_slots
    ldrb    w0, [x11, w10, uxtw]

.Lti_ret:
    ldp     x19, x30, [sp, #0x10]
    ldr     x20, [sp], #0x20
    ret

/* ============================================================================
 * 8. Static Read-Only Tables & Generated Data Blobs (included from zf_nraw_data.inc)
 * ============================================================================ */
    .balign 16
    .global cave_quality_rows
cave_quality_rows:
    .word   0x6010, 0xffff, 0xffff, 0, 0x101000, 0xffff, 0x3031, 0x20002, 0xffffffff, 0xffffffff, 2  /* High quality */
    .word   0x6012, 0xffff, 0xffff, 0, 0x101000, 0xffff, 0x33ae, 0x20002, 0xffffffff, 0xffffffff, 2  /* Fine */
    .word   0x6011, 0xffff, 0xffff, 0, 0x101000, 0xffff, 0x3032, 0x20002, 0xffffffff, 0xffffffff, 2  /* Normal */
    .word   0x6013, 0xffff, 0xffff, 0, 0x101000, 0xffff, 0x33b3, 0x20002, 0xffffffff, 0xffffffff, 2  /* Basic */

    .balign 8
    .global cave_quality_events
cave_quality_events:
    .quad   0x43a21028, 0x43a21028, 0x43a211e8, 0x43a211e8

    /* 30 ft=6-exclusive 0x0A02878198 slot indices (0 collision with ft=5 or ft=1..4!) */
    .balign 4
    .global nraw_imenu_tile_slots
nraw_imenu_tile_slots:
    /* [0..5]   6K 3:2 OG:  30H, 30N, 25H, 25N, 24H, 24N */
    .byte   0x04, 0x05, 0x06, 0x07, 0x08, 0x09
    /* [6..11]  6K 16:9:    30H, 30N, 25H, 25N, 24H, 24N (0x0F skipped -> ft=5 safe!) */
    .byte   0x0a, 0x0b, 0x0c, 0x0d, 0x0e, 0x10
    /* [12..17] 4K 3:2 OG:  30H, 30N, 25H, 25N, 24H, 24N */
    .byte   0x02, 0x03, 0x18, 0x19, 0x1a, 0x1b
    /* [18..23] 4.0K FX:    30H, 30N, 25H, 25N, 24H, 24N (0x13/15/17 skipped -> ft=5 safe!) */
    .byte   0x12, 0x00, 0x14, 0x01, 0x16, 0x26
    /* [24..29] 4.0K DX:    30H, 30N, 25H, 25N, 24H, 24N (0x1D/1F/21 skipped -> ft=5 safe!) */
    .byte   0x1c, 0x27, 0x1e, 0x29, 0x20, 0x2a
    .balign 8

    /* 4K 3:2 OG 24-B rate rows (3 fps x 4 tiers = 12 rows, 4040x2692) */
    .global nraw_4k_og_rows
nraw_4k_og_rows:
    /* 30p (30000/1001) */
    .word   0x0a840fc8, 30000, 1001, 1
    .quad   1010000000
    .word   0x0a840fc8, 30000, 1001, 1
    .quad    687000000
    .word   0x0a840fc8, 30000, 1001, 1
    .quad    524000000
    .word   0x0a840fc8, 30000, 1001, 1
    .quad    362000000
    /* 25p (25000/1000) */
    .word   0x0a840fc8, 25000, 1000, 1
    .quad    855000000
    .word   0x0a840fc8, 25000, 1000, 1
    .quad    584000000
    .word   0x0a840fc8, 25000, 1000, 1
    .quad    442000000
    .word   0x0a840fc8, 25000, 1000, 1
    .quad    312000000
    /* 24p (24000/1001) */
    .word   0x0a840fc8, 24000, 1001, 1
    .quad    819000000
    .word   0x0a840fc8, 24000, 1001, 1
    .quad    560000000
    .word   0x0a840fc8, 24000, 1001, 1
    .quad    429000000
    .word   0x0a840fc8, 24000, 1001, 1
    .quad    299000000

    /* 6K 3:2 OG 24-B rate rows (3 fps x 4 tiers = 12 rows, 6060x4040, 2.5/2.0/1.5/1.0 bpp) */
    .global nraw_6k_og_rows
nraw_6k_og_rows:
    /* 30p (30000/1001): 6060*4040*bpp*30000/1001 */
    .word   0x0fc817ac, 30000, 1001, 1
    .quad   1834345654              /* High (2.5 bpp cap) */
    .word   0x0fc817ac, 30000, 1001, 1
    .quad   1467476523              /* Fine (2.0 bpp) */
    .word   0x0fc817ac, 30000, 1001, 1
    .quad   1100607392              /* Normal (1.5 bpp) */
    .word   0x0fc817ac, 30000, 1001, 1
    .quad    733738261              /* Basic (1.0 bpp) */
    /* 25p (25000/1000) */
    .word   0x0fc817ac, 25000, 1000, 1
    .quad   1530150000              /* High (2.5 bpp cap) */
    .word   0x0fc817ac, 25000, 1000, 1
    .quad   1224120000              /* Fine (2.0 bpp) */
    .word   0x0fc817ac, 25000, 1000, 1
    .quad    918090000              /* Normal (1.5 bpp) */
    .word   0x0fc817ac, 25000, 1000, 1
    .quad    612060000              /* Basic (1.0 bpp) */
    /* 24p (24000/1001) */
    .word   0x0fc817ac, 24000, 1001, 1
    .quad   1467476523              /* High (2.5 bpp cap) */
    .word   0x0fc817ac, 24000, 1001, 1
    .quad   1173981218              /* Fine (2.0 bpp) */
    .word   0x0fc817ac, 24000, 1001, 1
    .quad    880485914              /* Normal (1.5 bpp) */
    .word   0x0fc817ac, 24000, 1001, 1
    .quad    586990609              /* Basic (1.0 bpp) */

    /* 6K 16:9 Fine (2.0 bpp) & Basic (1.0 bpp) bps overrides for 30p/25p/24p (6060x3410) */
    .global nraw_6k_169_fb_bps
nraw_6k_169_fb_bps:
    .quad   1238637362,  619318681  /* 30p */
    .quad   1033230000,  516615000  /* 25p */
    .quad    990909890,  495454945  /* 24p */

    /* 4.0K FX (4040x2276) & DX (3996x2248) Fine/Basic bps overrides (rates 0..6) */
    .global nraw_4k_fb_bps
nraw_4k_fb_bps:
    /* FX: 120p, 100p (0), 60p, 50p, 30p, 25p, 24p */
    .quad   0, 0
    .quad   0, 0
    .quad   1165000000,  614000000
    .quad    987000000,  527000000
    .quad    586000000,  311000000
    .quad    499000000,  269000000
    .quad    479000000,  258000000
    /* DX: 120p, 100p, 60p, 50p, 30p, 25p, 24p */
    .quad   2289000000, 1212000000
    .quad   1930000000, 1031000000
    .quad   1146000000,  607000000
    .quad    961000000,  512000000
    .quad    573000000,  304000000
    .quad    484000000,  259000000
    .quad    466000000,  251000000

    /* Mutable runtime-cloned buffers (written ONLY via cave_rw_pa inside zf_nraw_el1_init) */
    .balign 64
    .global nraw_vidmenu_rows
nraw_vidmenu_rows:
    .space  1936                    /* 44 x 44 B clone of 0x439E0688 */
    .balign 16
    .global nraw_sub4d_hdr
nraw_sub4d_hdr:
    .space  272                     /* 0x110 B clone of 0x439E40B8 */

    /* Generated tables, 29-language text pool, and 72 PNG blobs */
    .include "zf_nraw_data.inc"
