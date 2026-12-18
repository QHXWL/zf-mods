/* fw4_caves.S: FW-W4 firmware code (T4 + T5, research/T4-evr.md §4/§7, research/T5-conflicts.md §5/§7).
 * Three sections, each in a zero, unreferenced fragment (tools/fw3/freespace.md; re-checked by merged/w4.py):
 *   .mux  0x401FFFAC  40 B  rule_mux_def  = default of slot 43 `rule.mux` (3 sites, one RW slot)
 *   .t5a  0x401FFFD4  40 B  t5_c5 / t5_c6 = size-deriver arms ft 5 / ft 6 (entered by `b` from 0x40E9F4AC / 0x40E9F4B4)
 *   .t5b  0x401E911C  40 B  t5_chk / t5_fb / t5_out
 * Externs (ld --defsym): HRZ 0x40EA9D20 (Hi-Res Zoom evaluator), PGET 0x403F6118 (prop GET), DPOST 0x40E9F354 (size-deriver
 * post-process). */
.include "zf_common.inc"

/* ---- slot 43 default.  Entered from veneer 43 (`mov w16,#0x158; b hk_tail; ldr x16,[tab+0x158]; br x16`) with x30 = the
 * site's return address, so x30 tells the three sites apart:  0x40EB82E8 (S1, e-VR fnA) and 0x40EB8A68 (S2, e-VR fnB) ->
 * the Hi-Res Zoom evaluator, anything else (0x403A8DD4 = S-T5 in the size-class helper 0x403A8D94) -> prop GET.
 * Clobbers w17 and NZCV only (both dead across a bl).  A module that passes through must reach this stub with x30 = the
 * site's LR (tail call; zf-core's PASS does), x0..x7 and sp exact (S1/S2 also pass 5 words on the caller's stack). */
.section .mux, "ax"
.global rule_mux_def
rule_mux_def:
    movz w17, #0x82E8
    movk w17, #0x40EB, lsl #16
    cmp  w30, w17
    b.eq 1f
    movz w17, #0x8A68
    movk w17, #0x40EB, lsl #16
    cmp  w30, w17
    b.eq 1f
    b    PGET
1:  b    HRZ

/* ---- T5 3.19 / 3.20: firmware-alone fallback in the effective-size deriver 0x40E9F330 (stock "unsupported combination ->
 * legal value" pattern, like its own DX-lens arm).  At the ft arms: w0 = ft (5/6), w1 = the saved size code (E54 / E53),
 * [sp+0x58] = the derived rate 0x04001F20 (callers store the 0x40E9F1E0 result there: 0x40E96C58/0x40E96F7C, 0x40EB86FC).
 * Leaf function, only w10/w11 are used (dead from the jt dispatch 0x40E9F44C..0x40E9F46C to the ret).
 *   ft 5, size 3 (ProRes RAW 4K OG)  and not (alive[OGPRORES] && praw_og bit0)                 -> size 4 (FX)
 *   ft 6, size 6 (N-RAW 6K)          and (rate not 6..8 or not (alive[NRAW6K] && nraw6k bit0))  -> size 4 (FX)
 * Cells (zfx_cells.h): alive[m] at +0x08+m, praw_og +0x0F, nraw6k +0x10 -> alive at CELLS+ft+4, feature at CELLS+ft+0x0A.
 * Cell block zero (no zf-core / module) = fallback.  Everything else returns the stock value unchanged. */
.section .t5a, "ax"
.global t5_c5, t5_c6
t5_c5:
    cmp  w1, #3
    b.ne t5_out
    b    t5_chk
t5_c6:
    cmp  w1, #6
    b.ne t5_out
    ldr  w10, [sp, #0x58]
    sub  w10, w10, #6
    cmp  w10, #2
    b.hi t5_fb
    b    t5_chk

.section .t5b, "ax"
.global t5_chk, t5_fb, t5_out
t5_chk:
    LDX  x11, CELLS
    add  x11, x11, w0, uxtw
    ldrb w10, [x11, #4]                /* alive[ft - 4]  (+0x09 / +0x0A) */
    cbz  w10, t5_fb
    ldrb w10, [x11, #0x0A]             /* praw_og +0x0F / nraw6k +0x10 */
    tbnz w10, #0, t5_out
t5_fb:
    mov  w1, #4
t5_out:
    b    DPOST
