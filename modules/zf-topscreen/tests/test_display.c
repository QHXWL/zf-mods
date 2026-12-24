/* Host unit test of the top-display logic in src/module.c (no camera, no emulator).
 *
 *   cc -std=c11 -w -I src -I /path/to/Fenestra/include -o test_display tests/test_display.c && ./test_display
 *
 * Covers battery, burst, RAW-depth and shots-left formatting, the optional-input fallback matrix
 * (stock, legacy zf-burst, native burst candidate, missing carrier, missing/invalid interval
 * table), C15/C30 speed carrier 0x06001E57 (byte0/byte1), H/H+ 12/14-bit, the final depth carrier 0x06000412 with Sync (4)
 * resolved live from stock RAW compression 0x06000409, menu focus, the translation gate and
 * the address bounds. The test never reads firmware memory: it feeds the same u32 words the
 * module reads.
 */
#include <stdio.h>
#include <string.h>
#include "module.c"

static int fails;
static void chk(const char *name, uint64_t mb, unsigned l, unsigned r, unsigned dot) {
    unsigned L = (mb >> 32) & 0xff, R = (mb >> 40) & 0xff, D = (mb >> 48) & 0xff;
    int ok = (uint32_t)mb == ZF_TOPBATT_MAGIC_SHOW && L == l && R == r && D == dot;
    if (!ok) fails++;
    printf("%-4s %-38s %02x %02x dot%u\n", ok ? "ok" : "FAIL", name, L, R, D);
}
static void ok1(const char *name, int c) { if (!c) { ++fails; printf("FAIL %s\n", name); } else printf("ok   %s\n", name); }

/* ---- burst/table helpers ------------------------------------------------- */
static const uint16_t native12_ms[2][2][3] = {
    { { 71u, 71u, 71u }, { 144u, 121u, 152u } },
    { { 62u, 62u, 62u }, { 89u, 89u, 120u } }
};
static void table(const uint16_t t[2][2][3]) {
    for (uint32_t e = 0u; e < 2u; ++e)
        for (uint32_t c = 0u; c < 2u; ++c)
            for (uint32_t w = 0u; w < 3u; ++w)
                burst_rd[BR_IV0 + ZF_IV_INDEX(w, e, c)] = t[e][c][w];
}
static void table_stock(void) { table(ch_stock_ms); }
static void inputs(uint32_t rel, uint32_t tim, uint32_t sub, uint32_t cl, uint32_t sh, uint32_t raw,
                   uint32_t tone, uint32_t dly, uint32_t adbits, uint32_t crate, uint32_t carrier) {
    for (uint32_t i = 0u; i < BR_COUNT; ++i) burst_rd[i] = UINT32_MAX;
    burst_rd[BR_REL] = rel; burst_rd[BR_TIMER] = tim; burst_rd[BR_SUB] = sub; burst_rd[BR_CL] = cl;
    burst_rd[BR_SHUT] = sh; burst_rd[BR_RAW] = raw; burst_rd[BR_TONE] = tone; burst_rd[BR_DELAY] = dly;
    burst_rd[BR_ADBITS] = adbits; burst_rd[BR_FLICKER] = 0u; burst_rd[BR_PHOTO_MOVIE] = 0u;
    burst_rd[BR_CRATE] = crate; burst_rd[BR_CARRIER] = carrier;
    burst_rd[BR_RAWCOMP] = UINT32_MAX;   /* Sync source unread unless a case sets it */
}
static void code(const char *name, uint32_t c, unsigned l, unsigned r, unsigned dot) {
    flash_off = 0; chk(name, mailbox_burst(c), l, r, dot);
}
/* Stock/neutral burst table: rel=1, timer=0, raw and bit depth supplied by the case. */
static void burst14(const char *name, uint32_t sub, uint32_t sh, uint32_t raw, uint32_t adbits,
                    uint32_t crate, uint32_t carrier, unsigned l, unsigned r, unsigned dot) {
    inputs(1u, 0u, sub, 0u, sh, raw, 0u, 0u, adbits, crate, carrier);
    table_stock();
    code(name, burst_from_reads(), l, r, dot);
}
static void shots(const char *n, uint32_t rem, uint32_t buf, uint32_t half, unsigned l, unsigned r, unsigned dot) {
    burst_rd[SH_REMAIN] = rem; burst_rd[SH_BUFFER] = buf; burst_rd[SH_HALF] = half;
    chk(n, mailbox_shots(shots_from_reads()), l, r, dot);
}
int main(void) {
    const unsigned B = 0xff, D = 0x65;
    char lbl[64];

    /* ---- stock C3.01: speed carrier 0 (stock 15/30), no depth carrier, stock table ---- */
    inputs(0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("S", burst_from_reads(), D, D, 0);
    inputs(1u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("CL 1", burst_from_reads(), B, 1, 0);
    inputs(1u, 0u, 0u, 6u, 0u, 0u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("CL 7", burst_from_reads(), B, 7, 0);
    burst14("CH NEF mech 7.0", 1u, 0u, 1u, 1u, 0u, 0u, 7, 0, 1);
    burst14("CH NEF efcs 8.2", 1u, 1u, 1u, 1u, 0u, 0u, 8, 2, 1);
    burst14("CH NEF elec 6.5", 1u, 2u, 1u, 1u, 0u, 0u, 6, 5, 1);
    burst14("CH JPG mech 7.8", 1u, 0u, 0u, 1u, 0u, 0u, 7, 8, 1);
    burst14("CH JPG efcs 9.4", 1u, 1u, 0u, 1u, 0u, 0u, 9, 4, 1);
    burst14("CH JPG elec 10", 1u, 2u, 0u, 1u, 0u, 0u, 1, 0, 0);
    burst14("H+ NEF mech 11", 2u, 0u, 1u, 1u, 0u, 0u, 1, 1, 0);
    burst14("H+ NEF efcs 11", 2u, 1u, 1u, 1u, 0u, 0u, 1, 1, 0);
    burst14("H+ NEF elec 8.3", 2u, 2u, 1u, 1u, 0u, 0u, 8, 3, 1);
    burst14("H+ JPG mech 14", 2u, 0u, 0u, 1u, 0u, 0u, 1, 4, 0);
    burst14("H+ JPG elec 15", 2u, 2u, 0u, 1u, 0u, 0u, 1, 5, 0);
    inputs(1u, 0u, 2u, 0u, 2u, 0u, 1u, 0u, 1u, 0u, 0u); table_stock();
    code("H+ JPG elec HLG 10", burst_from_reads(), 1, 0, 0);
    inputs(1u, 0u, 2u, 0u, 1u, 1u, 1u, 0u, 1u, 0u, 0u); table_stock();
    code("H+ NEF efcs HLG 8.2", burst_from_reads(), 8, 2, 1);
    burst14("C15 stock", 6u, 0u, 0u, 1u, 0u, 0u, 1, 5, 0);
    burst14("C30 stock", 3u, 0u, 0u, 1u, 0u, 0u, 3, 0, 0);
    inputs(1u, 1u, 1u, 0u, 0u, 0u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("timer 2", burst_from_reads(), B, 2, 0);
    inputs(0u, 1u, 0u, 0u, 0u, 0u, 0u, 3u, 1u, 0u, 0u); table_stock();
    code("timer 20", burst_from_reads(), 2, 0, 0);
    inputs(1u, 1u, 1u, 0u, 0u, 0u, 0u, 9u, 1u, 0u, 0u); table_stock();
    code("timer bad delay", burst_from_reads(), D, D, 0);
    inputs(1u, 0u, 9u, 0u, 0u, 0u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("sub 9", burst_from_reads(), D, D, 0);
    inputs(1u, 0u, 1u, 0u, 7u, 0u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("shut 7", burst_from_reads(), D, D, 0);
    inputs(UINT32_MAX, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("unread release", burst_from_reads(), D, D, 0);

    /* ---- H/H+ 12-bit: native carrier, shadow table, legacy RawAdBits, stock table ---- */
    inputs(1u, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u); table(native12_ms);
    code("H 12-bit legacy 71 -> 14", burst_from_reads(), 1, 4, 0);
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 2u); table(native12_ms);
    code("H+ 12-bit carrier 62 -> 16", burst_from_reads(), 1, 6, 0);
    inputs(1u, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 2u); table(native12_ms);
    code("H 12-bit carrier 71 -> 14", burst_from_reads(), 1, 4, 0);
    inputs(1u, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 1u); table_stock();
    code("H 14-bit carrier 144 -> 7.0", burst_from_reads(), 7, 0, 1);
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 1u); table_stock();
    code("H+ 14-bit carrier 89 -> 11", burst_from_reads(), 1, 1, 0);
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u); table_stock();
    code("H+ 12-bit stock 71 -> 14", burst_from_reads(), 1, 4, 0);
    inputs(1u, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u); table_stock();
    code("H 12-bit stock 128 -> 7.8", burst_from_reads(), 7, 8, 1);
    inputs(1u, 0u, 2u, 0u, 0u, 0u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("H+ JPG 12-bit 71 -> 14", burst_from_reads(), 1, 4, 0);

    /* ---- REL3 speed carrier 0x06001E57: byte0=C15 (0=15,1=20,2=25 fps), byte1=C30
     *      (0=30,1=25,2=20 fps); byte>2 clamps to stock. No C20/C25 release modes
     *      (0x06000205 stays sub 6=C15 / 3=C30); each mode uses only its own byte. ---- */
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0000u, 0u); table_stock();
    code("crate {0,0} C15 -> 15", burst_from_reads(), 1, 5, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0000u, 0u); table_stock();
    code("crate {0,0} C30 -> 30", burst_from_reads(), 3, 0, 0);
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0001u, 0u); table_stock();
    code("crate {1,0} C15 -> 20", burst_from_reads(), 2, 0, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0001u, 0u); table_stock();
    code("crate {1,0} C30 -> 30 (own byte)", burst_from_reads(), 3, 0, 0);
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0100u, 0u); table_stock();
    code("crate {0,1} C15 -> 15 (own byte)", burst_from_reads(), 1, 5, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0100u, 0u); table_stock();
    code("crate {0,1} C30 -> 25", burst_from_reads(), 2, 5, 0);
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0002u, 0u); table_stock();
    code("crate {2,0} C15 -> 25", burst_from_reads(), 2, 5, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0002u, 0u); table_stock();
    code("crate {2,0} C30 -> 30 (own byte)", burst_from_reads(), 3, 0, 0);
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0200u, 0u); table_stock();
    code("crate {0,2} C15 -> 15 (own byte)", burst_from_reads(), 1, 5, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0200u, 0u); table_stock();
    code("crate {0,2} C30 -> 20", burst_from_reads(), 2, 0, 0);
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0101u, 0u); table_stock();
    code("crate {1,1} C15 -> 20", burst_from_reads(), 2, 0, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0101u, 0u); table_stock();
    code("crate {1,1} C30 -> 25", burst_from_reads(), 2, 5, 0);
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0003u, 0u); table_stock();
    code("crate {3,0} C15 -> 15 (clamp)", burst_from_reads(), 1, 5, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, 0x0300u, 0u); table_stock();
    code("crate {0,3} C30 -> 30 (clamp)", burst_from_reads(), 3, 0, 0);
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, 0x00ffu, 0u); table_stock();
    code("crate {FF,0} C15 -> 15 (clamp)", burst_from_reads(), 1, 5, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, 0xff00u, 0u); table_stock();
    code("crate {0,FF} C30 -> 30 (clamp)", burst_from_reads(), 3, 0, 0);
    inputs(1u, 0u, 6u, 0u, 0u, 1u, 0u, 0u, 1u, UINT32_MAX, 0u); table_stock();
    code("crate unread C15 -> 15 (clamp)", burst_from_reads(), 1, 5, 0);
    inputs(1u, 0u, 3u, 0u, 0u, 1u, 0u, 0u, 1u, UINT32_MAX, 0u); table_stock();
    code("crate unread C30 -> 30 (clamp)", burst_from_reads(), 3, 0, 0);

    /* ---- legacy zf-burst rates (missing carrier, custom intervals) ---- */
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u); table_stock();
    burst_rd[BR_IV0 + ZF_IV_INDEX(0u, 1u, 0u)] = 66u;      /* H+ 12-bit mech */
    code("H+ 12-bit 66 ms -> 15", burst_from_reads(), 1, 5, 0);
    burst_rd[BR_IV0 + ZF_IV_INDEX(0u, 1u, 0u)] = 58u;
    code("H+ 12-bit 58 ms -> 17", burst_from_reads(), 1, 7, 0);
    inputs(1u, 0u, 2u, 0u, 1u, 1u, 0u, 0u, 0u, 0u, 0u); table_stock();
    burst_rd[BR_IV0 + ZF_IV_INDEX(1u, 1u, 0u)] = 62u;
    code("H+ efcs 12-bit 62 ms -> 16", burst_from_reads(), 1, 6, 0);
    inputs(1u, 0u, 2u, 0u, 2u, 1u, 0u, 0u, 0u, 0u, 0u); table_stock();
    burst_rd[BR_IV0 + ZF_IV_INDEX(2u, 1u, 0u)] = 58u;
    code("H+ elec 12-bit 58 ms -> 17", burst_from_reads(), 1, 7, 0);

    inputs(1u, 0u, 2u, 0u, 0u, 1u, UINT32_MAX, 0u, 1u, 0u, 0u); table_stock();
    code("unknown H+ tone -> --", burst_from_reads(), D, D, 0);
    inputs(1u, 0u, 2u, 0u, UINT32_MAX, 1u, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("unknown shutter -> --", burst_from_reads(), D, D, 0);
    inputs(1u, 0u, 2u, 0u, 0u, UINT32_MAX, 0u, 0u, 1u, 0u, 0u); table_stock();
    code("unknown RAW state -> --", burst_from_reads(), D, D, 0);

    /* ---- invalid / missing table: documented stock and 12-bit fallbacks ---- */
    inputs(1u, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u);
    code("H 12-bit table missing -> 14", burst_from_reads(), 1, 4, 0);
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u);
    code("H+ 12-bit table missing -> 16", burst_from_reads(), 1, 6, 0);
    inputs(1u, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 0u);
    code("H 14-bit table missing -> 7.0", burst_from_reads(), 7, 0, 1);
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 0u);
    code("H+ 14-bit table missing -> 11", burst_from_reads(), 1, 1, 0);
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, UINT32_MAX, 0u, 0u);
    code("depth unknown table missing -> 11", burst_from_reads(), 1, 1, 0);
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u); table_stock();
    burst_rd[BR_IV0] = 0u;
    code("table word 0 -> 16 fallback", burst_from_reads(), 1, 6, 0);
    table_stock(); burst_rd[BR_IV0] = 5000u;
    code("table word 5000 -> 16 fallback", burst_from_reads(), 1, 6, 0);

    /* ---- invalid carrier values fall back to RawAdBits; zero means absent ---- */
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 5u); table_stock();
    code("carrier 5 ignored -> 14-bit 11", burst_from_reads(), 1, 1, 0);
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u); table_stock();
    burst_rd[BR_IV0 + ZF_IV_INDEX(0u, 1u, 0u)] = 62u;
    code("carrier 0 + RawAdBits 0 -> 16", burst_from_reads(), 1, 6, 0);

    /* ---- final carrier 4 = Sync: resolves live from RAW compression, never stale ---- */
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 4u); table_stock();
    burst_rd[BR_RAWCOMP] = 1u;   /* lossless; legacy RawAdBits 0 would stale-show 12-bit */
    code("H+ Sync comp1 lossless -> 11", burst_from_reads(), 1, 1, 0);
    burst_rd[BR_ADBITS] = 1u; burst_rd[BR_RAWCOMP] = 4u;   /* HE; legacy 1 would stale-show 14-bit */
    code("H+ Sync comp4 HE stock12 71 -> 14", burst_from_reads(), 1, 4, 0);
    burst_rd[BR_RAWCOMP] = 3u;   /* HE* */
    code("H+ Sync comp3 HE* stock12 71 -> 14", burst_from_reads(), 1, 4, 0);
    burst_rd[BR_RAWCOMP] = UINT32_MAX;
    code("H+ Sync comp unread -> stock 11", burst_from_reads(), 1, 1, 0);
    burst_rd[BR_SUB] = 1u; burst_rd[BR_RAWCOMP] = 1u;
    code("H Sync comp1 -> 7.0", burst_from_reads(), 7, 0, 1);
    burst_rd[BR_RAWCOMP] = 4u;
    code("H Sync comp4 HE stock12 128 -> 7.8", burst_from_reads(), 7, 8, 1);

    /* ---- flicker reduction cap (unchanged) ---- */
    inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u); table_stock();
    burst_rd[BR_IV0 + ZF_IV_INDEX(0u, 1u, 0u)] = 58u;
    burst_rd[BR_FLICKER] = 1u;
    code("H+ mech 58 ms flicker -> 15", burst_from_reads(), 1, 5, 0);
    burst_rd[BR_IV0 + ZF_IV_INDEX(2u, 1u, 0u)] = 58u;
    burst_rd[BR_SHUT] = 2u;
    code("H+ elec 58 ms flicker -> 17", burst_from_reads(), 1, 7, 0);
    burst_rd[BR_FLICKER] = UINT32_MAX;
    burst_rd[BR_SHUT] = 0u;
    code("flicker unread -> no cap 17", burst_from_reads(), 1, 7, 0);

    /* ---- 12/14-bit display state (new mode) ---- */
    inputs(1u, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 0u); table_stock();
    ok1("depth 14-bit carrier 1", burst_depth() == 14u);
    chk("depth mailbox 14", mailbox_depth(), 1, 4, 0);
    burst_rd[BR_CARRIER] = 2u;
    ok1("depth 12-bit carrier 2", burst_depth() == 12u);
    chk("depth mailbox 12", mailbox_depth(), 1, 2, 0);
    burst_rd[BR_CARRIER] = 3u; burst_rd[BR_SUB] = 1u;
    ok1("depth Auto H -> 12", burst_depth() == 12u);
    burst_rd[BR_SUB] = 0u;
    ok1("depth Auto CL -> 14", burst_depth() == 14u);
    burst_rd[BR_CARRIER] = 3u; burst_rd[BR_SUB] = 6u;
    ok1("depth Auto C15 -> 12", burst_depth() == 12u);
    burst_rd[BR_CARRIER] = 3u; burst_rd[BR_SUB] = 9u;
    ok1("depth Auto unknown mode -> unknown", burst_depth() == 0u);
    /* Sync (4): live RAW-compression resolution, in both directions, never stale #156 */
    burst_rd[BR_CARRIER] = 4u; burst_rd[BR_SUB] = 1u; burst_rd[BR_ADBITS] = 0u; burst_rd[BR_RAWCOMP] = 1u;
    ok1("depth Sync comp1 lossless -> 14 (not stale 12)", burst_depth() == 14u);
    chk("depth Sync mailbox 14", mailbox_depth(), 1, 4, 0);
    burst_rd[BR_ADBITS] = 1u; burst_rd[BR_RAWCOMP] = 4u;
    ok1("depth Sync comp4 HE -> 12 (not stale 14)", burst_depth() == 12u);
    chk("depth Sync mailbox 12", mailbox_depth(), 1, 2, 0);
    burst_rd[BR_RAWCOMP] = 3u;
    ok1("depth Sync comp3 HE* -> 12", burst_depth() == 12u);
    burst_rd[BR_RAWCOMP] = UINT32_MAX;
    ok1("depth Sync comp unread -> unknown", burst_depth() == 0u);
    chk("depth Sync mailbox unknown", mailbox_depth(), D, D, 0);
    burst_rd[BR_RAWCOMP] = 2u;
    ok1("depth Sync comp2 invalid -> unknown", burst_depth() == 0u);
    burst_rd[BR_RAWCOMP] = 1u;
    ok1("depth Sync comp1 again -> 14", burst_depth() == 14u);
    burst_rd[BR_CARRIER] = 0u; burst_rd[BR_ADBITS] = 0u;
    ok1("depth legacy RawAdBits 0 -> 12", burst_depth() == 12u);
    burst_rd[BR_ADBITS] = 1u;
    ok1("depth legacy RawAdBits 1 -> 14", burst_depth() == 14u);
    burst_rd[BR_ADBITS] = UINT32_MAX; burst_rd[BR_CARRIER] = UINT32_MAX;
    ok1("depth missing both -> unknown", burst_depth() == 0u);
    chk("depth mailbox unknown", mailbox_depth(), D, D, 0);
    burst_rd[BR_CARRIER] = 2u; burst_rd[BR_RAW] = 0u;
    ok1("depth JPEG -> unknown", burst_depth() == 0u);

    /* ---- photo vs movie: the burst rate is a photo value; movie shows "--" ---- */
    inputs(1u, 0u, 1u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 0u); table_stock();
    burst_rd[BR_PHOTO_MOVIE] = 1u;
    code("movie -> --", burst_from_reads(), D, D, 0);
    ok1("movie depth -> unknown", burst_depth() == 0u);
    burst_rd[BR_PHOTO_MOVIE] = 0u;
    code("photo H 7.0", burst_from_reads(), 7, 0, 1);
    burst_rd[BR_PHOTO_MOVIE] = UINT32_MAX;
    code("photo/movie unread -> photo", burst_from_reads(), 7, 0, 1);

    { char st[48]; disp_mode = DISP_DEPTH; burst_rd[BR_RAW] = 1u; burst_rd[BR_CARRIER] = 2u;
      status_text(st, sizeof(st));
      ok1("status depth 12-bit", strstr(st, "RAW depth 12-bit") != NULL);
      disp_mode = DISP_BATTERY; }
    { char st[48]; disp_mode = DISP_DEPTH; burst_rd[BR_RAW] = 1u; burst_rd[BR_CARRIER] = 4u;
      burst_rd[BR_PHOTO_MOVIE] = 0u; burst_rd[BR_RAWCOMP] = 4u;
      status_text(st, sizeof(st));
      ok1("status Sync comp4 -> 12-bit", strstr(st, "RAW depth 12-bit") != NULL);
      burst_rd[BR_RAWCOMP] = 1u;
      status_text(st, sizeof(st));
      ok1("status Sync comp1 -> 14-bit", strstr(st, "RAW depth 14-bit") != NULL);
      disp_mode = DISP_BATTERY; }

    /* ---- menu focus open/closed does not change the shown value ---- */
    disp_mode = DISP_BURST; burst_code = 140u; menu_focus = 0u;
    { uint64_t closed = mailbox_wanted(); menu_focus = 1u;
      ok1("menu open/closed burst identical", closed == mailbox_wanted()); }
    disp_mode = DISP_DEPTH; menu_focus = 0u; burst_rd[BR_RAW] = 1u; burst_rd[BR_CARRIER] = 2u;
    { uint64_t closed = mailbox_wanted(); menu_focus = 1u;
      ok1("menu open/closed depth identical", closed == mailbox_wanted()); }
    disp_mode = DISP_BATTERY; battery_pct = 84u; menu_focus = 0u;
    { uint64_t closed = mailbox_wanted(); menu_focus = 1u;
      ok1("menu open/closed battery identical", closed == mailbox_wanted()); }
    menu_focus = 0u; disp_mode = DISP_BATTERY;

    { uint32_t e = 9u, c = 9u, w = 9u;
      inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 1u, 0u, 1u); table_stock();
      ok1("burst_cell compatibility", burst_cell(&e, &c, &w) && e == 1u && c == 1u && w == 0u);
      ok1("burst_iv_addr compatibility", burst_iv_addr() == IV_TABLE_VA + 4u * ZF_IV_INDEX(0u, 1u, 1u)); }

    /* ---- translation gate and address bounds: no untranslated read ---- */
    for (uint32_t i = 0u; i < BR_COUNT; ++i) {
        uint64_t pa = 0u;
        snprintf(lbl, sizeof(lbl), "burst[%u] in DRAM and aligned", i);
        ok1(lbl, burst_va_in_bounds(burst_va(i)));
        snprintf(lbl, sizeof(lbl), "burst[%u] probe accepts own PAR", i);
        ok1(lbl, burst_probe_accept(i, burst_va(i), &pa) && pa == burst_va(i));
    }
    { uint64_t pa = 0u;
      ok1("probe rejects PAR fault", !burst_probe_accept(BR_IV0, 1u, &pa));
      ok1("probe rejects PAR outside DRAM", !burst_probe_accept(BR_IV0, UINT64_C(0x0b0000000000), &pa));
      ok1("probe rejects bad index", !burst_probe_accept(BR_COUNT, burst_va(0u), &pa));
      inputs(1u, 0u, 2u, 0u, 0u, 1u, 0u, 0u, 0u, 0u, 0u);
      ok1("unmapped table word leaves table_ok 0", burst_rd[BR_IV0] == UINT32_MAX);
      ok1("unmapped table still probes false", !burst_probe_accept(BR_IV0, 1u, &pa)); }
    { uint64_t pa = 0u;
      ok1("battery probe accepts own PAR", battery_probe_accept(ZF_TOPBATT_BATTERY_ADDR, &pa) &&
           pa == ZF_TOPBATT_BATTERY_ADDR);
      ok1("battery probe rejects fault", !battery_probe_accept(1u, &pa)); }
    /* ---- final-firmware carrier identities (addresses the module must read) ---- */
    ok1("depth carrier final 0x06000412 @AB4C",
        ZF_DEPTH_CARRIER_DSID == UINT32_C(0x06000412) &&
        ZF_DEPTH_CARRIER_RAM == UINT64_C(0x0a03e4ab4c) &&
        burst_va(BR_CARRIER) == ZF_DEPTH_CARRIER_RAM);
    ok1("depth carrier is not old 0x0600040B slot", burst_va(BR_CARRIER) != UINT64_C(0x0a03e4ab30));
    ok1("raw compression final 0x06000409 @AB28",
        ZF_RAW_COMP_DSID == UINT32_C(0x06000409) &&
        ZF_RAW_COMP_RAM == UINT64_C(0x0a03e4ab28) &&
        burst_va(BR_RAWCOMP) == ZF_RAW_COMP_RAM);
    ok1("speed carrier final 0x06001E57 @E5447C",
        ZF_CRATE_DSID == UINT32_C(0x06001e57) &&
        ZF_CRATE_RAM == UINT64_C(0x0a03e5447c) &&
        burst_va(BR_CRATE) == ZF_CRATE_RAM);
    ok1("battery toggle final, percent source final",
        ZF_BATT_TOGGLE_DSID == UINT32_C(0x06000e1c) &&
        ZF_BATT_TOGGLE_RAM == UINT64_C(0x0a03e4e110) &&
        burst_va_in_bounds(ZF_BATT_TOGGLE_RAM) &&
        ZF_TOPBATT_BATTERY_ADDR == UINT64_C(0x0a03c96f44));
    ok1("d3 DS unchanged 0x02001945", ZF_D3_DS == UINT32_C(0x02001945));
    for (uint32_t i = 0u; i < SH_COUNT; ++i) {
        uint64_t pa = 0u;
        ok1("shots address in bounds", shots_addr[i] >= ZF_DRAM_MIN && shots_addr[i] < ZF_DRAM_MAX - 4u);
        ok1("shots probe accepts own PAR", shots_probe_accept(i, shots_addr[i], &pa) && pa == shots_addr[i]);
    }
    { uint64_t pa = 0u;
      ok1("shots probe rejects fault", !shots_probe_accept(0u, 1u, &pa));
      ok1("shots probe rejects bad index", !shots_probe_accept(SH_COUNT, shots_addr[0], &pa)); }
    { uint64_t pa = 0u;
      ok1("stop body probe accepts own PAR", read8_probe_accept(ZF_TOPBATT_BODY_CHARS,
           ZF_TOPBATT_BODY_CHARS, &pa) && pa == ZF_TOPBATT_BODY_CHARS);
      ok1("stop source probe accepts own PAR", read8_probe_accept(SOURCE_WORD, SOURCE_WORD, &pa) &&
           pa == SOURCE_WORD);
      ok1("stop probe rejects fault", !read8_probe_accept(SOURCE_WORD, 1u, &pa));
      ok1("stop probe rejects page end", !read8_probe_accept((SOURCE_WORD & ~UINT64_C(0xfff)) | 0xffcu,
           SOURCE_WORD, &pa)); }

    /* ---- battery formatting ---- */
    { static const uint32_t pct[] = { 100u, 99u, 87u, 9u, 0u, 101u, UINT32_MAX };
      static const unsigned el[] = { 0x2au, 9u, 8u, 0xffu, 0xffu, 0x65u, 0x65u };
      static const unsigned er[] = { 0x30u, 9u, 7u, 9u, 0u, 0x65u, 0x65u };
      for (size_t i = 0; i < 7u; ++i) {
          char name[32];
          snprintf(name, sizeof(name), "battery %u", pct[i]);
          chk(name, mailbox_show(pct[i]), el[i], er[i], 0);
      } }
    chk("mailbox dot", mailbox_chars(7u, 8u, 1u), 7, 8, 1);

    /* ---- shots-left / buffer ---- */
    shots("87 -> 0.1", 87, 43, 0, 0,1,1); shots("1 -> 0.1", 1, 0, 0, 0,1,1); shots("199 -> 0.1", 199, 0, 0, 0,1,1);
    shots("250 -> 0.2", 250, 0, 0, 0,2,1); shots("1234 -> 1.2", 1234, 43, 0, 1,2,1); shots("9999 -> 9.9", 9999, 0, 0, 9,9,1);
    shots("10000 -> 10", 10000, 0, 0, 1,0,0); shots("12345 -> 12", 12345, 0, 0, 1,2,0); shots("250000 -> 99", 250000, 0, 0, 9,9,0);
    flash_off = 0; shots("0 -> 0.0 (flash on)", 0, 0, 0, 0,0,1);
    flash_off = 1; shots("0 -> blank (flash off)", 0, 0, 0, B,B,0); flash_off = 0;
    shots("half buf 43", 87, 43, 0x01000000u, 4,3,0); shots("half buf 7", 87, 7, 0x01000000u, B,7,0);
    shots("other bytes only", 1234, 43, 0x00ffffffu, 1,2,1); shots("unread remain", UINT32_MAX, 43, 0, D,D,0);
    shots("half unread -> remain", 5600, 43, UINT32_MAX, 5,6,1);

    /* ---- persistence / mode selection ---- */
    { char t[32]; disp_mode = DISP_DEPTH; uint32_t n = sel_format(t, sizeof(t));
      ok1("depth choice saved as m=4", n == 17u && strcmp(t, "zf-topscreen m=4\n") == 0);
      disp_mode = DISP_BATTERY;
      ok1("depth choice restored", sel_parse((const uint8_t *)t, n) && disp_mode == DISP_DEPTH);
      disp_mode = DISP_BATTERY; }
    { char t[32], nm[16]; uint32_t n = sel_path(t, sizeof(t), SEL_FILE);
      ok1("main path", strcmp(t, "A:\\FENESTRA\\zfts.sel") == 0 && n == 21u);
      sel_name(nm, 0x1fu); n = sel_path(t, sizeof(t), nm);
      ok1("numbered path fits", strcmp(t, "A:\\FENESTRA\\zfts001f.sel") == 0 && n == 25u && n <= MEM_BYTES - LEG_OFF); }
    files_handle = 5u; rm_handle = 9u;
    save_pending = 0u; have_main = 0u; sel_last1 = 4u; sel_scan_done();
    ok1("numbered only: save zfts.sel, delete 4", save_pending == 1u && leg_n == 4u);
    save_pending = 0u; have_main = 1u; sel_last1 = 3u; sel_scan_done();
    ok1("zfts.sel + numbered: keep, delete 3", save_pending == 0u && leg_n == 3u);
    save_pending = 0u; have_main = 1u; sel_last1 = 0u; sel_scan_done();
    ok1("zfts.sel only: nothing", save_pending == 0u && leg_n == 0u);
    rm_handle = 0u; save_pending = 0u; have_main = 0u; sel_last1 = 2u; sel_scan_done();
    ok1("no remove: first zfts.sel, numbered kept", save_pending == 1u && leg_n == 0u);
    files_handle = 0u; save_pending = 0u; have_main = 0u; sel_last1 = 2u; sel_scan_done();
    ok1("no card.files: nothing", save_pending == 0u);

    printf("%s (%d failures)\n", fails ? "FAIL" : "PASS", fails);
    return fails != 0;
}
