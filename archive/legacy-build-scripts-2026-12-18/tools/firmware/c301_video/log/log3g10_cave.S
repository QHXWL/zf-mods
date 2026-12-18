/*
 * Nikon Zf C3.01 (N-RAW z52 v4 + Fenestra 03.01.01) -> Official ZR 2.00 RED Log3G10 Drop-In Cave
 * Assembled at VA 0x401E9800 (inside verified zero-filled gap 0x401E91B0..0x401EB000
 * after nraw_z52_cave.S 0x401E8000..0x401E91B0).
 *
 * Strict invariants:
 *   1. Zero modifications to Fenestra link81 core (0x401A0000..0x401E7798).
 *   2. Zero modifications to nraw_z52 cave code (0x401E8000..0x401E91B0),
 *      nraw_z52 PNG cave (0x401EB000..0x401EDE14), or nraw_z52 text cave (0x401F0000..0x401FA32D).
 *   3. Zero modifications to WonderLantern .wlm hook region (0x41267000..0x41278FFF).
 *   4. Zero runtime stores to RX/RO .text/.rodata (0x40168000..0x448D62E0).
 *   5. All branches back to stock .text / nraw_z52 use direct PC-relative B/BL.
 */

.section .text
.balign 16

/* --------------------------------------------------------------------------
 * 1. 29-Language Menu / Help / Warning Text Resolver (hooked @ 0x40338EE8)
 *    Preimage @ 0x40338EE8 in zf-nraw-z52: b 0x401E88A0 (nraw_z52 cave_menu_text_entry)
 *    Inputs: w0 = lang_id (0..28), w1 = text_id, x2 = out_ptr*, x3 = out_byte_len*
 *    Intercepts the 4 "N-Log" text IDs across all 29 languages:
 *      slot 0: 0x0648 -> "Log3G10" (from ZR 2.00 0x0A63)
 *      slot 1: 0x08A5 -> H.265 Tone mode '?' help ("N-Log" -> "Log3G10")
 *      slot 2: 0x0AA9 -> HDMI 8-bit fallback notice ("N-Log" -> "Log3G10")
 *      slot 3: 0x6008 -> N-RAW Tone mode '?' help ("N-Log" -> "Log3G10")
 *    All other text IDs chain directly to nraw_z52 @ 0x401E88A0 (which handles
 *    0x6000..0x6007 and chains to untouched link81 @ 0x401DE7D0).
 * -------------------------------------------------------------------------- */
.global cave_menu_text_entry
cave_menu_text_entry:
    mov w8, #0x0648
    cmp w1, w8
    b.eq .Ltxt_slot0
    mov w8, #0x08a5
    cmp w1, w8
    b.eq .Ltxt_slot1
    mov w8, #0x0aa9
    cmp w1, w8
    b.eq .Ltxt_slot2
    mov w8, #0x6008
    cmp w1, w8
    b.eq .Ltxt_slot3
    b ext_nraw_text

.Ltxt_slot0:
    mov w8, #0
    b .Ltxt_lookup
.Ltxt_slot1:
    mov w8, #1
    b .Ltxt_lookup
.Ltxt_slot2:
    mov w8, #2
    b .Ltxt_lookup
.Ltxt_slot3:
    mov w8, #3

.Ltxt_lookup:
    cmp w0, #28
    mov w9, #1
    csel w9, w0, w9, ls
    lsl w9, w9, #2
    add w8, w9, w8
    ldr x10, =0x401FA340
    add x10, x10, w8, uxtw #4
    ldr x11, [x10]
    ldr w12, [x10, #8]
    cbz x2, .Ltxt_skip_ptr
    str x11, [x2]
.Ltxt_skip_ptr:
    cbz x3, .Ltxt_done
    str w12, [x3]
.Ltxt_done:
    ret

/* --------------------------------------------------------------------------
 * 2. NCTG MakerNote Tag 0x0031 Color Gamut (was mislabelled 0x0027) Writer (hooked @ 0x406D1658)
 *    Original @ 0x406D1658: ldr w8, [x0, #0x44] -> continues @ 0x406D165C
 *    Matches ZR 2.00 0x40707F80..0x40707FD4:
 *      When [x0,#0x44] != 0 && [x0,#0xEC] == 0 (movie) && [x0,#0x30] == 2 (Log3G10):
 *        writes w8 = 3 (REDWideGamutRGB) to [x1, #0xB4] and returns 1.
 *      Preserves Stills, SDR (1 = BT.709), and HLG (2 = BT.2020) unchanged.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_nctg_gamut
cave_nctg_gamut:
    ldr w8, [x0, #0x44]
    cbz w8, .Lgamut_orig
    ldrb w9, [x0, #0xec]
    cbnz w9, .Lgamut_orig
    ldr w9, [x0, #0x30]
    cmp w9, #2
    b.ne .Lgamut_orig
    mov w8, #3
    mov w0, #1
    str w8, [x1, #0xb4]
    ret
.Lgamut_orig:
    b ext_nctg_gamut_cont

/* --------------------------------------------------------------------------
 * 3. In-Camera Video Playback NCTG Tag 0x0026 Parser Wrapper
 *    Repointed from NCTG Descriptor 17 fn_ptr @ .data VMA 0x0A02979328
 *    (stock target: 0x406CE688).
 *    On-card .MOV/.NEV NCTG Tag 0x0026 is official Nikon/RED value 4 (Log3G10).
 *    During in-camera Playback parsing, normalizes PB_INFO+0x1CD0 (**[x4+8])
 *    from 4 -> 2 so all 7+ Zf Playback View Assist, HDMI, OSD badge, and
 *    Shooting Data checks recognize Log3G10 clips natively.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_nctg26_parse
cave_nctg26_parse:
    ldrb w9, [x2, #8]
    cbnz w9, .Lnctg26_dryrun
    ldrb w9, [x2, #9]
    cbnz w9, .Lnctg26_dryrun

    stp x19, x30, [sp, #-16]!
    mov x19, x4
    bl ext_nctg26_orig
    cbz w0, .Lnctg26_ret
    cbz x19, .Lnctg26_ret
    ldr x9, [x19, #8]
    cbz x9, .Lnctg26_ret
    ldr w10, [x9]
    cmp w10, #4
    b.ne .Lnctg26_ret
    mov w10, #2
    str w10, [x9]
.Lnctg26_ret:
    ldp x19, x30, [sp], #16
    ret

.Lnctg26_dryrun:
    b ext_nctg26_orig

/* --------------------------------------------------------------------------
 * 4. H.265 VUI / Encoder ColorSpace Adapter (hooked @ 0x40D0BD80)
 *    For ToneMode w8 == 1 (Log3G10), sets ColorSpace w10 = 0 (BT.709 matrix=1)
 *    with VideoRange = 1 (Full) and Transfer = 1 (Unspecified=2), matching
 *    our BT.709 full-range ISP M2+CPXS encoding while keeping HLG (w8 == 2)
 *    at w10 = 1 (BT.2020) and SDR (w8 == 0) at w10 = 0.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_h265_vui
cave_h265_vui:
    ldr w10, [x24, #0xcc]
    ldr w8, [x24, #0xc0]
    cmp w10, #0
    cset w10, ne
    cmp w8, #1
    csel w10, wzr, w10, eq
    cmp w8, #2
    stp w9, w10, [x21, #0x44]
    b ext_h265_vui_cont

/* --------------------------------------------------------------------------
 * 5. QuickTime .MOV stsd colr Selector Hooks (@ 0x403539F0 & @ 0x40353A34)
 *    Maps Transfer [sp, #0x70] == 1 (Log3G10) -> w0 = 2 (2/2/1/full),
 *    while preserving SDR -> w0 = 0 (1/1/1) and HLG -> w0 = 1 (9/18/9/full).
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_stsd_colr_a
cave_stsd_colr_a:
    ldr w8, [sp, #0x30]
    cmp w8, #1
    cset w0, eq
    ldr w8, [sp, #0x70]
    cmp w8, #1
    mov w8, #2
    csel w0, w8, w0, eq
    ldr w8, [sp, #0x4c]
    b ext_stsd_colr_a_cont

.balign 16
.global cave_stsd_colr_b
cave_stsd_colr_b:
    ldr w9, [sp, #0x34]
    cmp w9, #1
    cset w0, eq
    ldr w9, [sp, #0x70]
    cmp w9, #1
    mov w9, #2
    csel w0, w9, w0, eq
    ldr w9, [sp, #0x34]
    ldr w8, [x24, #0x488]
    b ext_stsd_colr_b_cont

/* --------------------------------------------------------------------------
 * 6. QuickTime .MOV colr Atom Builders (@ 0x4034ED08 nclc & @ 0x4034ED54 nclx)
 *    Serves exact ZR 2.00 0x42BB7164 (nclc 2/2/1, 10 B) and 0x42BB7184
 *    (nclx 2/2/1/0x80 full-range, 11 B) when w0 == 2, delegating w0 == 0 (SDR)
 *    and w0 == 1 (HLG 9/18/9) to untouched stock code & .rodata.
 * -------------------------------------------------------------------------- */
.balign 16
.global cave_colr_nclc
cave_colr_nclc:
    cmp w0, #2
    b.eq .Lnclc_221
    cbz w0, .Lnclc_sdr
    b ext_nclc_cont
.Lnclc_sdr:
    b ext_nclc_sdr
.Lnclc_221:
    adr x8, cave_atom_nclc_221
    mov w9, #10
    str x8, [x1]
    str w9, [x2]
    ret

.balign 16
.global cave_colr_nclx
cave_colr_nclx:
    cmp w0, #2
    b.eq .Lnclx_221
    cbz w0, .Lnclx_sdr
    b ext_nclx_cont
.Lnclx_sdr:
    b ext_nclx_sdr
.Lnclx_221:
    adr x8, cave_atom_nclx_221_full
    mov w9, #11
    str x8, [x1]
    str w9, [x2]
    ret

/* --------------------------------------------------------------------------
 * Read-Only Constants in Cave (QuickTime colr atoms & ASCII "Log3G10\0")
 * -------------------------------------------------------------------------- */
.balign 8
.global cave_atom_nclc_221
cave_atom_nclc_221:
    .byte 0x6e, 0x63, 0x6c, 0x63, 0x00, 0x02, 0x00, 0x02, 0x00, 0x01

.balign 8
.global cave_atom_nclx_221_full
cave_atom_nclx_221_full:
    .byte 0x6e, 0x63, 0x6c, 0x78, 0x00, 0x02, 0x00, 0x02, 0x00, 0x01, 0x80

.balign 8
.global cave_str_log3g10_ascii
cave_str_log3g10_ascii:
    .asciz "Log3G10"

.balign 16
.ltorg
