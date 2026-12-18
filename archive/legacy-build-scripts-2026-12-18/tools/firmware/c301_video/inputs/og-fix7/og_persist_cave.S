/* Layer 1 — SNOR Persistence Cave @ 0x401EA400 (MUST stay < 0x401EA800; Log3G10 trampoline at 0x401EA800..0x401EA828!)
   Carrier: Zf single-bank movie-settings page 0x0E bool padding:
     Key 0x02000E25 -> 4-byte RAM slot 0x0A03E4E134 (byte 0 = Nikon bool, bytes 1..3 = v3 CRC-8 tier record).
   v3 records (upper 24 bits):
     tier 0 (High)   : 0x004EC000
     tier 1 (Fine)   : 0x0052C400
     tier 2 (Normal) : 0x0076C800
     tier 3 (Basic)  : 0x006ACC00
*/
.section .text

.macro LOAD_TIER_ADDR reg
    movz \reg, #0x5FE4
    movk \reg, #0x02BC, lsl #16
    movk \reg, #0x000A, lsl #32
.endm

.macro LOAD_CARRIER_ADDR reg
    movz \reg, #0xE134
    movk \reg, #0x03E4, lsl #16
    movk \reg, #0x000A, lsl #32
.endm

/* Entry at +0x000 (0x401EA400): called via tail branch from cave_tier_commit
   Inputs: w0 = 0x05000E58, w1 = class (1=High/Fine, 0=Normal/Basic), w2 = tier (0..3)
   Returns: w0 = prop_set result
*/
.global og_persist_commit
og_persist_commit:
    stp  x19, x20, [sp, #-48]!
    stp  x21, x22, [sp, #16]
    stp  x23, x30, [sp, #32]

    mov  w19, w1                    /* class (1=High/Fine, 0=Normal/Basic) */
    and  w20, w2, #3                /* new tier (0..3) */
    LOAD_TIER_ADDR x21
    ldrb w22, [x21]                 /* old tier for rollback */

    /* 1. Publish new tier BEFORE prop_set broadcast (Audit 3 L-2) */
    strb w20, [x21]
    bl   EXT_PROP_SET               /* w0 = prop_set(0x05000E58, class) */
    mov  w23, w0                    /* save prop_set return value */
    tbz  w23, #0, .Lrollback        /* refused -> roll back RAM tier */

    /* 2. Store v3 record into carrier 0x0A03E4E134 bytes 1..3 (preserve byte 0) */
    mov  w0, w20
    bl   og_persist_store           /* returns w0 = 1 if carrier word changed, else 0 */
    cbz  w0, .Lrealign
    bl   EXT_SNOR_SAVE              /* synchronous SNOR record 0x10 save */

.Lrealign:
    eor  w0, w19, #1                /* expected quality in state block: 0=High class, 1=Normal class */
    bl   og_tier_realign
    mov  w0, w23
    b    .Lcommit_ret

.Lrollback:
    strb w22, [x21]
    mov  w0, w23

.Lcommit_ret:
    ldp  x23, x30, [sp, #32]
    ldp  x21, x22, [sp, #16]
    ldp  x19, x20, [sp], #48
    ret

/* Atomic store of tier (w0 = 0..3) into upper 24 bits of 0x0A03E4E134.
   Returns w0 = 1 if modified, 0 if unchanged / refused. */
.balign 16
.global og_persist_store
og_persist_store:
    and  w0, w0, #3
    adr  x1, og_rec_hi_tbl
    ldr  w2, [x1, w0, uxtw #2]      /* target upper24 */
    LOAD_CARRIER_ADDR x3
    mov  w6, #64                    /* retry limit */
.Lstore_retry:
    subs w6, w6, #1
    b.mi .Lstore_noop
    ldxr w4, [x3]
    and  w5, w4, #0xFF              /* byte 0 = Nikon bool */
    cmp  w5, #1
    b.hi .Lstore_clrex              /* refuse if byte 0 > 1 */
    lsr  w7, w4, #8                 /* current upper24 */
    cbnz w7, .Lstore_not_empty
    cbz  w0, .Lstore_clrex          /* EMPTY + tier 0 -> leave stock SNOR byte-identical */
.Lstore_not_empty:
    cmp  w7, w2
    b.eq .Lstore_clrex              /* already matches */
    orr  w5, w5, w2, lsl #8         /* new 32-bit word */
    stxr w8, w5, [x3]
    cbnz w8, .Lstore_retry
    mov  w0, #1
    ret
.Lstore_clrex:
    clrex
.Lstore_noop:
    mov  w0, #0
    ret

/* Decode upper 24 bits of 0x0A03E4E134 -> store tier (0..3) to 0x0A02BC5FE4 */
.balign 16
.global og_persist_hydrate
og_persist_hydrate:
    LOAD_CARRIER_ADDR x1
    ldr  w2, [x1]
    lsr  w2, w2, #8                 /* upper 24 bits */
    adr  x3, og_rec_hi_tbl
    mov  w4, #0
.Lhyd_loop:
    ldr  w5, [x3, w4, uxtw #2]
    cmp  w2, w5
    b.eq .Lhyd_found
    add  w4, w4, #1
    cmp  w4, #4
    b.lo .Lhyd_loop
    mov  w4, #0                     /* EMPTY or corrupt -> tier 0 (High) */
.Lhyd_found:
    LOAD_TIER_ADDR x1
    strb w4, [x1]
    ret

/* Hook at P-BOOT 0x40FD8A68 (replaces bl 0x40FDD178); preserves w0 return value */
.balign 16
.global og_persist_boot
og_persist_boot:
    stp  x19, x30, [sp, #-16]!
    bl   EXT_BOOT_REFRESH
    mov  w19, w0
    bl   og_persist_hydrate
    mov  w0, w19
    ldp  x19, x30, [sp], #16
    ret

/* Hook at P-REINIT 0x40FD8EA4 (replaces bl 0x40FDD268); preserves w0 return value */
.balign 16
.global og_persist_reinit
og_persist_reinit:
    stp  x19, x30, [sp, #-16]!
    bl   EXT_REINIT_APPLY
    mov  w19, w0
    bl   og_persist_hydrate
    mov  w0, w19
    ldp  x19, x30, [sp], #16
    ret

/* Live same-class realign (High<->Fine / Normal<->Basic)
   w0 = expected quality in state block (0=High class, 1=Normal class) */
.balign 16
.global og_tier_realign
og_tier_realign:
    stp  x19, x20, [sp, #-64]!
    stp  x21, x30, [sp, #16]
    /* sp+32..sp+47: req (16 B), sp+48..sp+71? wait: allocate 80 B so req+row fit cleanly! */
    sub  sp, sp, #48                /* [sp+0..15]=req, [sp+16..39]=row (24 B) */

    mov  w19, w0
    /* 1. Abort if MOVIE_WORK (0x0A03308BF0) != 0 */
    movz x8, #0x8BF0
    movk x8, #0x0330, lsl #16
    movk x8, #0x000A, lsl #32
    ldr  w9, [x8]
    cbnz w9, .Lrealign_done

    /* 2. Inspect state block 0x0A033099B0 (+0x6C type==2, +0x60 size, +0x64 rate, +0x68 quality) */
    movz x8, #0x99B0
    movk x8, #0x0330, lsl #16
    movk x8, #0x000A, lsl #32
    ldr  w9, [x8, #0x6C]
    cmp  w9, #2
    b.ne .Lrealign_done
    ldr  w10, [x8, #0x68]
    cmp  w10, w19
    b.ne .Lrealign_done
    ldr  w11, [x8, #0x60]           /* size */
    ldr  w12, [x8, #0x64]           /* rate */

    /* Build req = {type=2, size, rate, quality} at [sp] */
    stp  w9, w11, [sp, #0]
    stp  w12, w10, [sp, #8]
    mov  x0, sp
    add  x1, sp, #16
    bl   EXT_OG_NRAW_COPY           /* rebuild 24-B row at [sp+16] */

    /* 3. Compare first 16 B with global N-RAW rate row 0x0A03309B28; CAS bps at +16 (0x0A03309B38) */
    movz x20, #0x9B28
    movk x20, #0x0330, lsl #16
    movk x20, #0x000A, lsl #32
    ldp  x8, x9, [sp, #16]
    ldp  x10, x11, [x20]
    cmp  x8, x10
    b.ne .Lrealign_done
    cmp  x9, x11
    b.ne .Lrealign_done

    ldr  x21, [sp, #32]             /* new bps */
    add  x20, x20, #16              /* &global_row.bps (0x0A03309B38) */
    mov  w12, #64
.Lcas_loop:
    subs w12, w12, #1
    b.mi .Lrealign_done
    ldaxr x8, [x20]
    cmp  x8, x21
    b.eq .Lcas_clrex
    stlxr w9, x21, [x20]
    cbnz w9, .Lcas_loop
    b    .Lrealign_done
.Lcas_clrex:
    clrex

.Lrealign_done:
    add  sp, sp, #48
    ldp  x21, x30, [sp, #16]
    ldp  x19, x20, [sp], #64
    ret

.balign 4
og_rec_hi_tbl:
    .word 0x004EC000                /* tier 0: High   */
    .word 0x0052C400                /* tier 1: Fine   */
    .word 0x0076C800                /* tier 2: Normal */
    .word 0x006ACC00                /* tier 3: Basic  */
