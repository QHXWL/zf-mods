/* S2 proposal: ProRes RAW (ft=5) Z6III-parity caves. Linked at 0x401E91B0. */
    .text
    .balign 16
/* P4: wrapper for the aux/plan record. Hook 0x4102EA2C: b p4_aux_wrap (was b 0x401E8230).
 * w0 bit0 = (mode in {11,13,14} && spec.ft==5), computed by all 3 stock callers.
 * Z6III 0x4105D290: +8 = +0x1F6 = (w0 bit0 ? 64 : 1008). */
    .global p4_aux_wrap
p4_aux_wrap:
    stp  x19, x30, [sp, #-16]!
    and  w19, w0, #1
    ldr  x9, =0x401E8230          /* cave_sensor_aux_entry (unchanged) */
    blr  x9
    cbz  w19, 1f
    cbz  x0, 1f
    mov  w8, #64
    strh w8, [x0, #8]
    strh w8, [x0, #0x1f6]
1:  ldp  x19, x30, [sp], #16
    ret

/* P5: JT3 LV/BE 376-B record for modes 11/13. JT entries 0x44C7D230+8*{11,13} -> p5_jt3.
 * x8 = spec {mode, class(+4), rate(+8), ft(+0xC)}. Z6III 0x4105F8F0/0x4105FB04: pc5 records
 * equal pc6 records except u16 +0x22 = 272 (pc6 508). */
    .balign 16
    .global p5_jt3
p5_jt3:
    ldr  w9, [x8, #0xc]
    cmp  w9, #5
    b.ne 2f
    ldr  w9, [x8, #4]
    cmp  w9, #4
    b.eq 3f
    cmp  w9, #5
    b.eq 4f
    mov  x0, xzr
    ret
3:  adr  x0, p5_fx_pr_376
    ret
4:  adr  x0, p5_dx_pr_376
    ret
2:  ldr  x9, =0x401E8360          /* cave_jt3_primary376_raw (unchanged) */
    br   x9
    .ltorg
    .balign 8

p5_fx_pr_376:  .space 376         /* = Zf LMA 0x44A45D78 (VMA 0x0A02976D78), u16 +0x22 = 272 */
    .balign 8

p5_dx_pr_376:  .space 376         /* = z52_jt3_dx_376 @0x401E8DA0, u16 +0x22 = 272 */
    .global p45_end
p45_end:
