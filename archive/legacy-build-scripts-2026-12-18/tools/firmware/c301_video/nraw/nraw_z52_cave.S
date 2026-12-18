/*
 * Nikon Zf C3.01 -> Z5II-Exact N-RAW Cave Adapter v4 (nraw_z52_cave.S)
 * Assembled at VA 0x401E8000 (inside verified zero cave 0x401E8000..0x40200000).
 *
 * Strict invariants:
 * - Zero modifications to Fenestra link81 core (0x401A0000..0x401E7798).
 * - Zero runtime writes to RX .text (0x40168000..0x41646FCC).
 *   Heap-allocated 540-B FX auxiliary object pointer is cached atomically in
 *   unreferenced RW .data DRAM slot 0x0A02BC5FF0 (LMA 0x44C94FF0, below RO
 *   guard [0x0A02BC6000, 0x0A02BC9000)).
 */

.section .text
.balign 16

/* --------------------------------------------------------------------------
 * 1. Sensor 108-B Metadata Adapter (hooked from 0x4102EE64 via B)
 *    Original @ 0x4102EE64: sub sp, sp, #0x70 -> continues @ 0x4102EE68
 *    Matches Z5II 0x4103D43C..0x4103E168 (verified LMA delta 0x9BDE7D000).
 * -------------------------------------------------------------------------- */
.global cave_sensor_metadata_entry
cave_sensor_metadata_entry:
    ldr w9, [x0]
    cmp w9, #11
    b.eq .Lmeta_raw
    cmp w9, #13
    b.eq .Lmeta_raw
    sub sp, sp, #0x70
    ldr x9, =0x4102EE68
    br x9

.Lmeta_raw:
    mov x14, x1
    ldr w9, [x0, #4]
    cmp w9, #4
    b.eq .Lmeta_fx
    cmp w9, #5
    b.eq .Lmeta_dx
    mov w11, #13
.Lmeta_zero_loop:
    str xzr, [x14], #8
    subs w11, w11, #1
    b.ne .Lmeta_zero_loop
    str wzr, [x14]
    ret

.Lmeta_fx:
    adr x10, z52_fx_metadata_108
    b .Lmeta_copy
.Lmeta_dx:
    adr x10, z52_dx_metadata_108
.Lmeta_copy:
    mov w11, #6
.Lmeta_copy_loop:
    ldp x12, x13, [x10], #16
    stp x12, x13, [x14], #16
    subs w11, w11, #1
    b.ne .Lmeta_copy_loop
    ldr x12, [x10]
    str x12, [x14]
    ldr w12, [x10, #8]
    str w12, [x14, #8]
    ret

.balign 8
.global z52_fx_metadata_108
z52_fx_metadata_108:
    .hword 1920, 1080, 0, 0, 0, 0, 4032, 2268
    .hword 1920, 1080, 4, 10, 0, 0, 0, 0
    .hword 0, 0, 1920, 1080, 1920, 1080, 0, 0
    .hword 0, 0, 0, 0, 0, 0, 0, 0
    .hword 0, 0, 0, 0, 6064, 3432, 4040, 2288
    .hword 0, 0, 0, 0, 0, 0, 0, 0
    .hword 0, 0, 6064, 3432, 0, 0

.balign 8
.global z52_dx_metadata_108
z52_dx_metadata_108:
    .hword 1920, 1080, 0, 0, 0, 0, 3984, 2240
    .hword 1920, 1080, 8, 8, 0, 0, 0, 0
    .hword 0, 0, 1920, 1080, 1920, 1080, 0, 0
    .hword 0, 0, 0, 0, 0, 0, 0, 0
    .hword 0, 0, 0, 0, 4000, 2256, 4000, 2256
    .hword 0, 0, 0, 0, 0, 0, 0, 0
    .hword 0, 0, 4000, 2256, 0, 0

/* --------------------------------------------------------------------------
 * 2. Sensor Timing Helper Adapter (hooked from 0x4102EC30 via B)
 *    Original @ 0x4102EC30: mov w8, w0 -> continues @ 0x4102EC34
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_sensor_timing_entry
cave_sensor_timing_entry:
    cmp w0, #11
    b.eq .Ltiming_raw
    cmp w0, #13
    b.eq .Ltiming_raw
    mov w8, w0
    ldr x9, =0x4102EC34
    br x9
.Ltiming_raw:
    mov w8, w0
    ldr x9, =0x4102EC8C
    br x9

/* --------------------------------------------------------------------------
 * 3. Sensor Companion Mode Pair Adapter (hooked from 0x4102EC18 via B)
 *    Matches Z5II 0x4103D1EC: modes {11, 13} with class 4 -> (2, 3), else (1, 1)
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_sensor_mode_pair_entry
cave_sensor_mode_pair_entry:
    cmp w0, #11
    b.eq .Lpair_check_class
    cmp w0, #13
    b.ne .Lpair_ordinary
.Lpair_check_class:
    cmp w1, #4
    b.ne .Lpair_ordinary
    mov w8, #2
    mov w9, #3
    stp w8, w9, [x3]
    stp w8, w9, [x4]
    ret
.Lpair_ordinary:
    mov w8, #1
    mov w9, #1
    stp w8, w9, [x3]
    stp w8, w9, [x4]
    ret

/* --------------------------------------------------------------------------
 * 4. Sensor Mode Selector Adapter (hooked from 0x4102FDAC via B)
 *    Matches Z5II 0x4103E540..0x4103E5D4:
 *    When [x19,#0x370]==6:
 *      if [x19,#0x360] in {4,5}: return ([x19,#0xc] == 0) ? 13 : 11
 *      else: return 3
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_sensor_select_entry
cave_sensor_select_entry:
    ldr w1, [x19, #0x360]
    ldr w8, [x19, #0x370]
    cmp w8, #6
    b.ne .Lsel_ordinary
    and w8, w1, #0xfffffffe
    cmp w8, #4
    b.ne .Lsel_raw_invalid
    ldrb w8, [x19, #0xc]
    cmp w8, #0
    mov w0, #13
    mov w8, #11
    csel w0, w0, w8, eq
    ldp x19, x30, [sp], #0x10
    ret
.Lsel_raw_invalid:
    mov w0, #3
    ldp x19, x30, [sp], #0x10
    ret
.Lsel_ordinary:
    ldr x8, =0x4102FDB0
    br x8

/* --------------------------------------------------------------------------
 * 5. Sensor Auxiliary 540-B RW Object Adapter (hooked from 0x4102EA2C via B)
 *    Original @ 0x4102EA2C: stp x19, x30, [sp, #-0x10]! -> 0x4102EA30
 *    - FX (class 4): heap-backed RW 540-B buffer via 0x40D31898, cached
 *      atomically in RW .data 0x0A02BC5FF0 (zero RX writes, zero link81 edits).
 *    - DX (class 5): native RW buffer 0x0A02975A30 populated with 4000x2256.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_sensor_aux_entry
cave_sensor_aux_entry:
    ldr w8, [x2]
    cmp w8, #11
    b.eq .Laux_raw
    cmp w8, #13
    b.eq .Laux_raw
    stp x19, x30, [sp, #-0x10]!
    ldr x9, =0x4102EA30
    br x9

.Laux_raw:
    ldr w8, [x2, #4]
    cmp w8, #4
    b.eq .Laux_fx

    /* DX (class 5) or non-FX fallback */
    stp x19, x30, [sp, #-0x10]!
    ldr x19, =0x0A02975A30
    strh wzr, [x19, #406]
    strh wzr, [x19, #4]
    strh wzr, [x19]
    cmp w8, #5
    b.ne .Laux_dx_finish
    mov w8, #4000
    mov w9, #2256
    strh w8, [x19, #6]
    strh w9, [x19, #2]
    strh w8, [x19, #418]
    strh w9, [x19, #414]
    strh w9, [x19, #500]
    add x0, x19, #0x202
    ldr x1, =0x0A02BAE5B8
    mov w2, #16
    ldr x9, =0x4123D580
    blr x9
.Laux_dx_finish:
    mov w8, #1008
    strh w8, [x19, #8]
    strh w8, [x19, #502]
    mov x0, x19
    ldp x19, x30, [sp], #0x10
    ret

.Laux_fx:
    stp x19, x20, [sp, #-32]!
    str x30, [sp, #16]
    ldr x20, =0x0A02BC5FF0
    ldar x19, [x20]
    cbnz x19, .Laux_fx_refresh

    mov w0, #540
    mov w1, #0
    ldr x9, =0x40D31898
    blr x9
    cbz x0, .Laux_fx_fail
    mov x19, x0

    adr x1, z52_fx_aux_540
    mov w2, #540
    ldr x9, =0x4123D580
    blr x9

.Laux_fx_publish:
    ldaxr x9, [x20]
    cbnz x9, .Laux_fx_loser
    stlxr w10, x19, [x20]
    cbnz w10, .Laux_fx_publish
    b .Laux_fx_refresh

.Laux_fx_loser:
    mov x0, x19
    ldr x9, =0x40D318D8
    blr x9
    ldar x19, [x20]
    cbz x19, .Laux_fx_fail

.Laux_fx_refresh:
    add x0, x19, #0x202
    adr x1, z52_fx_aux_tail16
    mov w2, #16
    ldr x9, =0x4123D580
    blr x9
    mov w8, #1008
    strh w8, [x19, #8]
    strh w8, [x19, #502]
    mov x0, x19
    b .Laux_fx_ret

.Laux_fx_fail:
    mov x0, xzr

.Laux_fx_ret:
    ldr x30, [sp, #16]
    ldp x19, x20, [sp], #32
    ret

/* --------------------------------------------------------------------------
 * 6. JT3 Primary 376-B & JT4 CAPSVC 56-B Jump-Table Targets (modes 11, 13)
 *    Matches Z5II 0x4103F3E8 (JT3) and Z5II 0x4103F5F8 (JT4).
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_jt3_primary376_raw
cave_jt3_primary376_raw:
    ldr w8, [x8, #4]
    cmp w8, #4
    b.eq .Ljt3_fx
    cmp w8, #5
    b.eq .Ljt3_dx
    mov x0, xzr
    ret
.Ljt3_fx:
    ldr x0, =0x0A02976D78
    ret
.Ljt3_dx:
    adr x0, z52_jt3_dx_376
    ret

.balign 16
.global cave_jt4_capsvc56_raw
cave_jt4_capsvc56_raw:
    ldr w8, [x8, #4]
    cmp w8, #4
    b.eq .Ljt4_fx
    cmp w8, #5
    b.eq .Ljt4_dx
    mov x0, xzr
    ret
.Ljt4_fx:
    ldr x0, =0x0A02978970
    ret
.Ljt4_dx:
    adr x0, z52_jt4_dx_56
    ret

/* --------------------------------------------------------------------------
 * 7. Sensor/ISP Geometry Index Classifier (hooked from 0x4102FF80 via B)
 *    Original @ 0x4102FF80: ldr w8, [x19, #0x1c] -> continues @ 0x4102FF84
 *    Matches Z5II 0x4103E764..0x4103E7C0:
 *    When [x19,#0x28] == 4 (N-RAW): FX (w8==4) -> 2, DX (w8==5) -> 3.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_geom_idx_entry
cave_geom_idx_entry:
    ldr w8, [x19, #0x1c]
    ldr w9, [x19, #0x28]
    cmp w9, #4
    b.ne .Lgeom_idx_ordinary
    cmp w8, #4
    b.eq .Lgeom_idx_fx
    cmp w8, #5
    b.eq .Lgeom_idx_dx
.Lgeom_idx_ordinary:
    ldr x9, =0x4102FF84
    br x9
.Lgeom_idx_fx:
    mov w0, #2
    ldp x19, x30, [sp], #0x10
    ret
.Lgeom_idx_dx:
    mov w0, #3
    ldp x19, x30, [sp], #0x10
    ret

/* --------------------------------------------------------------------------
 * 8. Sensor/ISP Input Capture Size (hooked from 0x410300B8 via B)
 *    Matches Z5II 0x4103E8C0: FX RAW (geom_idx==2) -> 4040x2288;
 *    DX RAW (geom_idx==3) falls through to tblC[3] = 4000x2256 @ 0x410300C4.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_geom_in_entry
cave_geom_in_entry:
    ldrb w8, [x0]
    cbnz w8, .Lgeom_in_ret
    ldr w8, [x0, #0x14]
    cmp w8, #1
    b.ne .Lgeom_in_tbl
    ldr w8, [x0, #0x24]
    sub w8, w8, #3
    cmp w8, #1
    b.hi .Lgeom_in_tbl
    ldr w8, [x0, #4]
    cmp w8, #2
    b.ne .Lgeom_in_tbl
    mov w8, #0xfc8
    mov w9, #0x8f0
    strh w8, [x1]
    strh w9, [x1, #2]
.Lgeom_in_ret:
    ret
.Lgeom_in_tbl:
    ldr x9, =0x410300C4
    br x9

/* --------------------------------------------------------------------------
 * 9. D980 / TENC Pre-Crop RAW Dimension Producer (hooked from 0x410300F0 via B)
 *    Matches Z5II 0x4103E934:
 *    FX RAW (geom_idx==2) -> 4040x2276; DX RAW (geom_idx==3) -> 3996x2248;
 *    non-RAW delegates to cave_geom_in_entry (exact Z5II 0x4103E97C behavior).
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_geom_d980_entry
cave_geom_d980_entry:
    ldrb w8, [x0]
    cbnz w8, .Lgeom_d980_ret
    ldr w8, [x0, #0x14]
    cmp w8, #1
    b.ne cave_geom_in_entry
    ldr w8, [x0, #0x24]
    sub w8, w8, #3
    cmp w8, #1
    b.hi cave_geom_in_entry
    ldr w8, [x0, #4]
    cmp w8, #2
    b.eq .Lgeom_d980_fx
    cmp w8, #3
    b.eq .Lgeom_d980_dx
.Lgeom_d980_ret:
    ret
.Lgeom_d980_fx:
    mov w8, #0xfc8
    mov w9, #0x8e4
    strh w8, [x1]
    strh w9, [x1, #2]
    ret
.Lgeom_d980_dx:
    mov w8, #0xf9c
    mov w9, #0x8c8
    strh w8, [x1]
    strh w9, [x1, #2]
    ret

/* --------------------------------------------------------------------------
 * 10. Type-4 RAW 64-px Pitch Alignment Adapter (hooked from 0x407EA1B4 via B)
 *     Matches Z5II 0x407F8CB0..0x407F8CC4 (and w10, w9, #0xffc0).
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_raw_pitch_entry
cave_raw_pitch_entry:
    ldrh w9, [x19, #0x3c]
    str wzr, [sp, #0x104]
    add w10, w9, #0x3f
    and w10, w10, #0xffc0
    ldr x11, =0x407EA1C0
    br x11

/* --------------------------------------------------------------------------
 * 11. .NEV Active-Area Crop Margin Adapter (hooked from 0x40D21EC8 via B)
 *     FX (4040x2276 -> 4032x2268): margins (4, 4, 4, 4) = 0x0004000400040004
 *     DX (3996x2248 -> 3984x2240): margins (6, 4, 6, 4) = 0x0004000600040006
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_nev_crop_margin_entry
cave_nev_crop_margin_entry:
    mov w12, #0xfc8
    cmp w10, w12
    b.ne .Lcrop_dx
    mov w12, #0x8e4
    cmp w11, w12
    b.ne .Lcrop_dx
    ldr x10, =0x0004000400040004
    b .Lcrop_cont
.Lcrop_dx:
    ldr x10, =0x0004000600040006
.Lcrop_cont:
    mov x11, x8
    ldr x12, =0x40D21EE0
    br x12

/* --------------------------------------------------------------------------
 * 12. Dependent Property 512-Entry Chunk Loop (hooked from 0x410AA50C via B)
 *     Matches Z5II 0x410BA9F0 so >512 dependent updates do not fail.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_dependent_entry
cave_dependent_entry:
    stp x25, x24, [sp, #-64]!
    stp x23, x22, [sp, #16]
    stp x21, x20, [sp, #32]
    stp x19, x30, [sp, #48]
    mov w19, w2
    mov x20, x1
    mov x21, x0
    cbz w19, .Ldep_empty
    mov w22, wzr
    orr w24, wzr, #0x200
    mov w23, #-1
    mov w8, w19
.Ldep_loop:
    subs w25, w8, #0x200
    add x0, x21, w22, uxtw #2
    csel w2, w8, w24, cc
    add x1, x20, w22, uxtw #2
    ldr x9, =0x40FD9FC4
    blr x9
    cmn w0, #1
    b.eq .Ldep_error
    add w22, w22, #0x200
    mov w8, w25
    cmp w22, w19
    b.cc .Ldep_loop
    b .Ldep_return
.Ldep_empty:
    mov w0, wzr
    b .Ldep_return
.Ldep_error:
    mov w0, w23
.Ldep_return:
    ldp x19, x30, [sp, #48]
    ldp x21, x20, [sp, #32]
    ldp x23, x22, [sp, #16]
    ldp x25, x24, [sp], #64
    ret

/* --------------------------------------------------------------------------
 * 13. Stale-NVRAM N-RAW Default Sanitizer (hooked from 0x410A205C via B)
 *     - Thread-safe (no UI-only calls, no 0x06000E08/0x06000E09 writes that
 *       would alias Group 0x0E Movie Max ISO / Movie Auto ISO!).
 *     - When 0x06000E07 == 6 (N-RAW) succeeds (w0 != 0), ensures 0x05000E53
 *       is in {4, 5} and 0x05000E55 is in {6, 7, 8}, normalizing any stale
 *       Z8 NVRAM values to Z5II default FX 30p (4, 6).
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_property_entry
.global cave_original_setter
cave_property_entry:
    mov w9, #0xe07
    movk w9, #0x600, lsl #16
    cmp w0, w9
    b.ne cave_original_setter

    stp x19, x30, [sp, #-48]!
    stp x20, x21, [sp, #16]
    stp x22, x23, [sp, #32]
    mov w20, w1
    adr x21, cave_original_setter
    blr x21
    mov w19, w0
    cmp w20, #6
    b.ne .Lprop_ft_ret
    tbz w19, #0, .Lprop_ft_ret

    mov w0, #0xe53
    movk w0, #0x500, lsl #16
    ldr x9, =0x403F6118
    blr x9
    mov w22, w0

    mov w0, #0xe55
    movk w0, #0x500, lsl #16
    ldr x9, =0x403F6118
    blr x9
    mov w23, w0

.Lprop_ft_check_vals:
    sub w8, w22, #4
    cmp w8, #1
    b.hi .Lprop_ft_reset_defaults
    sub w8, w23, #6
    cmp w8, #2
    b.ls .Lprop_ft_ret

.Lprop_ft_reset_defaults:
    mov w0, #0xe53
    movk w0, #0x500, lsl #16
    mov w1, #4
    blr x21
    mov w0, #0xe55
    movk w0, #0x500, lsl #16
    mov w1, #6
    blr x21

.Lprop_ft_ret:
    mov w0, w19
    ldp x22, x23, [sp, #32]
    ldp x20, x21, [sp, #16]
    ldp x19, x30, [sp], #48
    ret

.balign 8
cave_original_setter:
    str x22, [sp, #-48]!
    ldr x9, =0x410A2060
    br x9

/* --------------------------------------------------------------------------
 * 13b. SET_MULTI Stale-NVRAM N-RAW Sanitizer (hooked @ 0x403F6148 via B)
 *      Menu OK / '>' Tone-Mode commits call SET_MULTI([0x06000E07, 0x04000E51],
 *      [6, tone], 2), bypassing single-property 0x410A205C! Ensures stale Z8
 *      NVRAM values (e.g. 6, 4 = 8.3K 60p) are normalized to FX 30p (4, 6)
 *      even on SET_MULTI commits.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_set_multi_entry
cave_set_multi_entry:
    stp x19, x30, [sp, #-48]!
    stp x20, x21, [sp, #16]
    stp x22, x23, [sp, #32]
    mov x19, x0
    mov x20, x1
    mov w21, w2
    ldr x9, =0x410A23A0
    blr x9
    mov w22, w0
    tbz w22, #0, .Lsm_ret
    cbz x19, .Lsm_ret
    cbz x20, .Lsm_ret
    cbz w21, .Lsm_ret
    mov w23, wzr
    mov w10, #0xe07
    movk w10, #0x600, lsl #16
.Lsm_scan:
    ldr w8, [x19, w23, uxtw #2]
    cmp w8, w10
    b.ne .Lsm_next
    ldr w9, [x20, w23, uxtw #2]
    cmp w9, #6
    b.eq .Lsm_sanitize
.Lsm_next:
    add w23, w23, #1
    cmp w23, w21
    b.cc .Lsm_scan
    b .Lsm_ret
.Lsm_sanitize:
    mov w19, w22
    adr x21, cave_original_setter
    mov w0, #0xe53
    movk w0, #0x500, lsl #16
    ldr x9, =0x403F6118
    blr x9
    mov w22, w0
    mov w0, #0xe55
    movk w0, #0x500, lsl #16
    ldr x9, =0x403F6118
    blr x9
    mov w23, w0
    b .Lprop_ft_check_vals
.Lsm_ret:
    mov w0, w22
    ldp x22, x23, [sp, #32]
    ldp x20, x21, [sp, #16]
    ldp x19, x30, [sp], #48
    ret

/* --------------------------------------------------------------------------
 * 14. Per-Frame .NEV NRFH / NRMT 0x0190000b Crop Margins (hooked @ 0x4106FB70)
 *     Matches Z5II 0x4107D548 -> 0x41158058:
 *     - FX (res_enum == 4, 4040x2276 -> 4032x2268): margins (4, 4, 4, 4)
 *     - DX/other (res_enum != 4, 3996x2248 -> 3984x2240): margins (6, 6, 4, 4)
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_nrmt_crop_entry
cave_nrmt_crop_entry:
    ldr w8, [x0, #0x360]
    cmp w8, #4
    mov w8, #6
    mov w9, #4
    csel w8, w9, w8, eq
    strb wzr, [x1]
    mov w0, #5
    strb w8, [x1, #1]
    strb w8, [x1, #2]
    strb w9, [x1, #3]
    strb w9, [x1, #4]
    ret

/* --------------------------------------------------------------------------
 * 15. Per-Frame .NEV MakerNote 0x0045 CropArea Left Margin (hooked @ 0x410707DC)
 *     Matches Z5II 0x4107E238..0x4107E300:
 *     - FX (res_enum == 4): (left=4, top=4, w=4032, h=2268)
 *     - DX (res_enum == 5): (left=6, top=4, w=3984, h=2240)
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_makernote_0045_entry
cave_makernote_0045_entry:
    ldr w10, [x0, #0x360]
    cmp w10, #4
    mov w10, #6
    mov w11, #4
    csel w10, w11, w10, eq
    ldr x11, =0x410707E0
    br x11

/* --------------------------------------------------------------------------
 * 16. Per-Frame .NEV NRMT 0x01900011 IMX410 Tone/White-Clip Curve (@ 0x4106FC00)
 *     Matches Z5II 0x4107D668 -> 0x4115808C (using Z5II 0x44897924 2x7x6B):
 *     - SDR (tone_mode == 0): row 0, col 0 -> (0x0FC1, 0x28C2, 0xF0CE)
 *     - N-Log (tone_mode == 2): row 1, col 0..6 scaled by 12*EV ISO (0x4B..0x5F)
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_nrmt_01900011_entry
cave_nrmt_01900011_entry:
    strb wzr, [x1]
    ldr w8, [x0, #0x3ac]
    cbz w8, .Lnrmt11_sdr
    cmp w8, #2
    b.eq .Lnrmt11_nlog
    mov w0, #1
    ret

.Lnrmt11_sdr:
    adr x8, z52_nrmt_01900011_84
    b .Lnrmt11_store

.Lnrmt11_nlog:
    stp x19, x20, [sp, #-32]!
    str x30, [sp, #16]
    mov x19, x1
    mov x20, x0
    ldr w8, [x20, #0x1bf8]
    ldr w9, [x20, #0x1bf4]
    bfi x9, x8, #32, #32
    str x9, [sp]
    mov x0, sp
    ldr x9, =0x40C7937C
    blr x9
    tbz w0, #0, .Lnrmt11_iso_default
    ldr x3, =0x43EA7672
    mov w0, #0x1f0d
    mov w4, #0x199
    mov x1, sp
    mov w2, #8
    ldr x9, =0x40FD94B4
    blr x9
    b .Lnrmt11_rescale

.Lnrmt11_iso_default:
    mov x8, #0x7800000000
    mov w9, #0x18
    orr x8, x9, x8
    str x8, [sp]

.Lnrmt11_rescale:
    mov w0, #12
    mov x1, sp
    ldr x9, =0x40C79398
    blr x9
    ldr w0, [sp, #4]
    mov x8, #0
    cmp w0, #0x5f
    b.gt .Lnrmt11_nlog_lookup
    mov x8, #1
    cmp w0, #0x5b
    b.gt .Lnrmt11_nlog_lookup
    mov x8, #2
    cmp w0, #0x57
    b.gt .Lnrmt11_nlog_lookup
    mov x8, #3
    cmp w0, #0x53
    b.gt .Lnrmt11_nlog_lookup
    mov x8, #4
    cmp w0, #0x4f
    b.gt .Lnrmt11_nlog_lookup
    mov x8, #5
    cmp w0, #0x4b
    cinc x8, x8, le

.Lnrmt11_nlog_lookup:
    adr x9, z52_nrmt_01900011_84
    add x9, x9, #0x2a
    mov w10, #6
    madd x8, x8, x10, x9
    mov x1, x19
    ldr x30, [sp, #16]
    ldp x19, x20, [sp], #32

.Lnrmt11_store:
    ldrh w9, [x8]
    ldrh w10, [x8, #2]
    ldrh w11, [x8, #4]
    lsr w12, w9, #8
    strb w12, [x1, #1]
    strb w9, [x1, #2]
    lsr w12, w10, #8
    strb w12, [x1, #3]
    strb w10, [x1, #4]
    lsr w12, w11, #8
    strb w12, [x1, #5]
    strb w11, [x1, #6]
    mov w0, #7
    ret

/* --------------------------------------------------------------------------
 * 17. 29-Language Z5II N-RAW Text Hook (hooked from 0x40338EE8 via B)
 *     Original @ 0x40338EE8: b 0x401DE7D0
 *     w0 = lang_id (0..28), w1 = text_id, x2 = out_ptr*, x3 = out_byte_len*
 *     Custom text IDs 0x6000..0x6008 are resolved from 0x401F0000 ([29][9] * 16B).
 *     All other text IDs jump directly to untouched link81 0x401DE7D0!
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_menu_text_entry
cave_menu_text_entry:
    mov w8, #0x6000
    sub w8, w1, w8
    cmp w8, #9
    b.hs .Ltext_fallback
    cmp w0, #28
    mov w9, #1
    csel w9, w0, w9, ls
    mov w10, #9
    madd w8, w9, w10, w8
    ldr x10, =0x401F0000
    add x10, x10, w8, uxtw #4
    ldr x11, [x10]
    ldr w12, [x10, #8]
    cbz x2, .Ltext_skip_ptr
    str x11, [x2]
.Ltext_skip_ptr:
    cbz x3, .Ltext_done
    str w12, [x3]
.Ltext_done:
    ret
.Ltext_fallback:
    ldr x9, =0x401DE7D0
    br x9

/* --------------------------------------------------------------------------
 * 18. MovieOptionInfo::get_info Missing-Proxy .MP4 Guard (hooked @ 0x406BE778)
 *     Original @ 0x406BE778: bl 0x406BED04 (with w19 = file_id, x20 = info*)
 *     Matches Z5II 0x406C8618..0x406C870C:
 *     - When compat_status [0x0A046A1390] == 0:
 *       - If ext_id in {5=MOV, 6=NEV} and codec in {5, 6} (RAW video),
 *         verifies companion .MP4 (ext_id=7) exists; if missing, clears
 *         is_playable=0 (0x406BAD70) and is_raw_proxy=0 (0x406BB69C).
 *       - If ext_id == 7 (.MP4) and is_raw_proxy!=0, verifies companion
 *         .MOV (5) or .NEV (6) exists; if missing, clears both flags.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_movie_opt_proxy_guard
cave_movie_opt_proxy_guard:
    sub sp, sp, #32
    str x30, [sp, #16]
    ldr x8, =0x0A046A1390
    ldr w8, [x8]
    cbnz w8, .Lproxy_guard_tail

    mov w0, w19
    ldr x9, =0x4087B970
    blr x9
    sub w8, w0, #5
    cmp w8, #1
    b.hi .Lproxy_guard_check_mp4

    ldr w8, [x20, #4]
    ubfx w8, w8, #20, #3
    sub w8, w8, #5
    cmp w8, #1
    b.hi .Lproxy_guard_tail

    mov w0, w19
    mov w1, #7
    ldr x9, =0x4087B948
    blr x9
    str w0, [sp, #12]
    add x0, sp, #12
    b .Lproxy_guard_test_exists

.Lproxy_guard_check_mp4:
    cmp w0, #7
    b.ne .Lproxy_guard_tail
    ldrb w8, [x20, #6]
    tbz w8, #7, .Lproxy_guard_tail

    mov w0, w19
    mov w1, #5
    ldr x9, =0x4087B948
    blr x9
    str w0, [sp, #8]
    add x0, sp, #8
    ldr x9, =0x4086AE1C
    blr x9
    tbnz w0, #0, .Lproxy_guard_tail

    mov w0, w19
    mov w1, #6
    ldr x9, =0x4087B948
    blr x9
    str w0, [sp, #4]
    add x0, sp, #4

.Lproxy_guard_test_exists:
    ldr x9, =0x4086AE1C
    blr x9
    tbnz w0, #0, .Lproxy_guard_tail

    mov x0, x20
    mov w1, wzr
    ldr x9, =0x406BAD70
    blr x9
    mov x0, x20
    mov w1, wzr
    ldr x9, =0x406BB69C
    blr x9

.Lproxy_guard_tail:
    mov x0, x20
    ldr x30, [sp, #16]
    add sp, sp, #32
    ldr x9, =0x406BED04
    br x9

/* --------------------------------------------------------------------------
 * 19. MediaFileService Partial Single-Extension Delete Cache Invalidation
 *     Hooked @ 0x40869C58 via BL (displaces: add x1, x20, #0x28).
 *     Matches Z5II 0x408763A0..0x408763C4: when w1==0 (e.g. MTP DeleteObject)
 *     deletes one movie sibling in {5=MOV, 6=NEV, 7=MP4} while another
 *     survives, invalidates cached movie summary bit ([entry+0x26] &= 0xFE).
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_partial_delete_fix
cave_partial_delete_fix:
    sub sp, sp, #32
    str x30, [sp, #16]
    mov w0, w22
    ldr x9, =0x4087B970
    blr x9
    sub w8, w0, #5
    cmp w8, #2
    b.hi .Lmfs_del_done
    str w0, [sp, #8]
    mov x0, x19
    ldr x9, =0x4087BDF0
    blr x9
    ldr w8, [sp, #8]
    cmp w8, w0
    add x8, x20, #0x28
    csel x0, x19, x8, lo
    ldr x9, =0x4087C334
    blr x9
.Lmfs_del_done:
    add x1, x20, #0x28
    ldr x30, [sp, #16]
    add sp, sp, #32
    ret

.ltorg

/* --------------------------------------------------------------------------
 * Read-only Z5II Sensor, Backend & NRMT Payloads (populated/verified by builder)
 * -------------------------------------------------------------------------- */
.balign 16
.global z52_fx_aux_540
z52_fx_aux_540:
    .zero 540

.balign 16
.global z52_fx_aux_tail16
z52_fx_aux_tail16:
    .zero 16

.balign 16
.global z52_jt3_dx_376
z52_jt3_dx_376:
    .zero 376

.balign 16
.global z52_jt4_dx_56
z52_jt4_dx_56:
    .zero 56

.balign 16
.global z52_backend_family3_484
z52_backend_family3_484:
    .zero 484

.balign 16
.global z52_nrmt_01900011_84
z52_nrmt_01900011_84:
    .zero 84

.balign 16
.global cave_code_end
cave_code_end:
