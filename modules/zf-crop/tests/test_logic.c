/* Host unit tests for zf-crop logic (no camera or emulator required).
 * Build & run: cc -std=c11 -Wall -Wextra -Werror -Isrc -Isrc/payload tests/test_logic.c -o /tmp/test_zf_crop && /tmp/test_zf_crop
 */
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "zf_c301.h"
#include "zfcp_state.h"
#include "zf_crop_payload.h"

/* ---- Mirror pure helpers from module.c & crop.c for host verification */
static const uint32_t k_area_slots[6] = { 0u, 3u, 1u, 2u, 8u, 4u };

static int is_valid_area(uint32_t a) {
    for (uint32_t i = 0u; i < 6u; ++i) if (k_area_slots[i] == a) return 1;
    return 0;
}

static uint64_t decode_b_target(uint64_t pc, uint32_t insn) {
    int32_t imm26 = (int32_t)(insn << 6) >> 6;
    return (uint64_t)((int64_t)pc + (int64_t)imm26 * 4);
}

static uint32_t encode_b(uint64_t pc, uint64_t target) {
    int64_t diff = (int64_t)(target - pc);
    assert((diff & 3) == 0);
    int64_t imm = diff >> 2;
    assert(imm >= -(1LL << 25) && imm < (1LL << 25));
    return 0x14000000u | ((uint32_t)imm & 0x03ffffffu);
}

static uint32_t sel_format(char *t, uint32_t cap, uint32_t mod_on, uint32_t saved_area) {
    uint32_t a = (mod_on && is_valid_area(saved_area)) ? saved_area : 0u;
    int n = snprintf(t, cap, "zf-crop e=%u a=%u\n", mod_on ? 1u : 0u, a);
    assert(n > 0 && (uint32_t)n < cap);
    return (uint32_t)n;
}

static int sel_parse(const uint8_t *b, uint32_t n, uint32_t *out_e, uint32_t *out_a) {
    static const char tag[] = "zf-crop";
    for (uint32_t i = 0u; i + 1u < sizeof(tag); ++i) {
        if (i >= n || b[i] != (uint8_t)tag[i]) return 0;
    }
    int got_e = 0;
    uint32_t e = 1u, a = 0u;
    for (uint32_t i = sizeof(tag) - 1u; i + 2u < n; ++i) {
        if (b[i] == 'e' && b[i + 1u] == '=' && (b[i + 2u] == '0' || b[i + 2u] == '1')) {
            e = (uint32_t)(b[i + 2u] - '0');
            got_e = 1;
        } else if (b[i] == 'a' && b[i + 1u] == '=' && b[i + 2u] >= '0' && b[i + 2u] <= '8') {
            uint32_t cand = (uint32_t)(b[i + 2u] - '0');
            if (is_valid_area(cand)) a = cand;
        }
    }
    if (!got_e) return 0;
    *out_e = e;
    *out_a = e ? a : 0u;
    return 1;
}

static void compute_rawout(uint32_t w, uint32_t h, uint32_t out[10]) {
    const uint32_t r12 = (((w * 12u) / 8u) + 31u) & ~31u;
    const uint32_t r14 = (((w * 14u) / 8u) + 31u) & ~31u;
    const uint32_t raw12 = r12 * h;
    const uint32_t raw14 = r14 * h;
    const uint32_t he_star = (((((w * 5u) / 8u) + 31u) & ~31u) * h + 511u) & ~511u;
    const uint32_t he      = (((((w * 3u) / 8u) + 31u) & ~31u) * h + 511u) & ~511u;
    out[0] = (raw12 + 511u) & ~511u;
    out[1] = out[0];
    out[2] = ((uint32_t)(((uint64_t)raw12 * 7u) / 10u) + 511u) & ~511u;
    out[3] = he_star;
    out[4] = he;
    out[5] = (raw14 + 511u) & ~511u;
    out[6] = out[5];
    out[7] = ((uint32_t)(((uint64_t)raw14 * 26u) / 35u) + 511u) & ~511u;
    out[8] = he_star;
    out[9] = he;
}

static void compute_t1_row(const uint32_t lms[3][2], uint32_t out[18]) {
    static const uint32_t nums[2] = { 13u, 18u };
    uint32_t o = 0u;
    for (uint32_t p = 0u; p < 2u; ++p) {
        for (uint32_t i = 0u; i < 3u; ++i) {
            const uint32_t rw = (lms[i][0] + 31u) & ~31u;
            const uint32_t mb = (rw / 16u) * lms[i][1];
            const uint32_t u = (mb * nums[p] + 639u) / 640u;
            out[o++] = 512u * u;
            out[o++] = 512u * ((u + 1u) / 2u);
            out[o++] = 512u * ((u + 3u) / 4u);
        }
    }
}

static void window_43(uint16_t x0, uint16_t y0, uint16_t x1, uint16_t y1, uint16_t out[4]) {
    uint32_t w32 = (uint32_t)(x1 - x0);
    uint32_t w43 = ((w32 * 8u) / 9u) & ~1u;
    uint32_t pad = (w32 - w43) / 2u;
    out[0] = (uint16_t)(x0 + pad);
    out[1] = y0;
    out[2] = (uint16_t)(x0 + pad + w43);
    out[3] = y1;
}

int main(void) {
    /* 1. Verify state struct offsets match entry.S */
    assert(offsetof(struct zfcp_state, enabled)         == ZFCP_OFF_ENABLED);
    assert(offsetof(struct zfcp_state, save_seq)        == ZFCP_OFF_SAVE_SEQ);
    assert(offsetof(struct zfcp_state, last_area)       == ZFCP_OFF_LAST_AREA);
    assert(offsetof(struct zfcp_state, chain_icon_idx)  == ZFCP_OFF_CHAIN_ICON_IDX);
    assert(offsetof(struct zfcp_state, chain_icon_val)  == ZFCP_OFF_CHAIN_ICON_VAL);
    assert(offsetof(struct zfcp_state, chain_menu_text) == ZFCP_OFF_CHAIN_MENU_TXT);
    assert(offsetof(struct zfcp_state, icons)           == ZFCP_OFF_ICONS);
    assert(offsetof(struct zfcp_state, af_gui_cells)    == ZFCP_OFF_AF_GUI_CELLS);
    assert(offsetof(struct zfcp_state, str_idx)         == ZFCP_OFF_STR_IDX);
    assert(offsetof(struct zfcp_state, str_pool)        == 0x0fe0u);
    assert(offsetof(struct zfcp_state, af_gui_masks)    == ZFCP_OFF_AF_GUI_MASKS);
    assert(offsetof(struct zfcp_state, imenu_icons)     == ZFCP_OFF_IMENU_ICONS);
    assert(offsetof(struct zfcp_state, imenu_texts)     == ZFCP_OFF_IMENU_TEXTS);
    assert(offsetof(struct zfcp_state, imenu_map)       == ZFCP_OFF_IMENU_MAP);
    assert(offsetof(struct zfcp_state, imenu_count)     == ZFCP_OFF_IMENU_COUNT);
    assert(offsetof(struct zfcp_state, fn_icons)        == ZFCP_OFF_FN_ICONS);
    assert(offsetof(struct zfcp_state, fn_texts)        == ZFCP_OFF_FN_TEXTS);
    assert(offsetof(struct zfcp_state, fn_map)          == ZFCP_OFF_FN_MAP);
    assert(offsetof(struct zfcp_state, qa_map)          == ZFCP_OFF_QA_MAP);
    assert(offsetof(struct zfcp_state, qa_map_desc)     == ZFCP_OFF_QA_MAP_DESC);
    assert(offsetof(struct zfcp_state, qa_item)         == ZFCP_OFF_QA_ITEM);
    assert(offsetof(struct zfcp_state, qa_tile_icons)   == ZFCP_OFF_QA_TILE_ICONS);
    assert(offsetof(struct zfcp_state, qa_tile_texts)   == ZFCP_OFF_QA_TILE_TEXTS);
    assert(offsetof(struct zfcp_state, qa_scr_a84)      == ZFCP_OFF_QA_SCR_A84);
    assert(offsetof(struct zfcp_state, qa_scr_b84)      == ZFCP_OFF_QA_SCR_B84);
    assert(offsetof(struct zfcp_state, qa_scr_a1)       == ZFCP_OFF_QA_SCR_A1);
    assert(ZFCP_N_CUSTOM == 2u && ZFCP_P43_ROWS == 6u);
    assert(offsetof(struct zfcp_state, patches) - offsetof(struct zfcp_state, patch_count) == 16u);
    assert(ZFCP_TEXT_PATCH_COUNT <= ZFCP_MAX_PATCHES);

    /* 2. Verify sel_format & sel_parse */
    char buf[64];
    uint32_t e = 9u, a = 9u;
    uint32_t n = sel_format(buf, sizeof(buf), 1u, ZFCP_SLOT_HX);
    assert(sel_parse((const uint8_t *)buf, n, &e, &a) == 1 && e == 1u && a == 3u);

    n = sel_format(buf, sizeof(buf), 1u, ZFCP_SLOT_MX);
    assert(sel_parse((const uint8_t *)buf, n, &e, &a) == 1 && e == 1u && a == 2u);

    /* Reject legacy/unused slot 6 (CX removed) */
    const char *old_cx = "zf-crop e=1 a=6\n";
    assert(sel_parse((const uint8_t *)old_cx, (uint32_t)strlen(old_cx), &e, &a) == 1 && e == 1u && a == 0u);

    /* e=0 must clamp a -> 0 */
    n = sel_format(buf, sizeof(buf), 0u, ZFCP_SLOT_HX);
    assert(sel_parse((const uint8_t *)buf, n, &e, &a) == 1 && e == 0u && a == 0u);

    /* Reject Movie-only slots 5 and 7 in sel_parse */
    const char *bad_slot = "zf-crop e=1 a=7\n";
    assert(sel_parse((const uint8_t *)bad_slot, (uint32_t)strlen(bad_slot), &e, &a) == 1 && e == 1u && a == 0u);

    /* Reject corrupt header */
    const char *bad_hdr = "zf-burst h=1\n";
    assert(sel_parse((const uint8_t *)bad_hdr, (uint32_t)strlen(bad_hdr), &e, &a) == 0);

    /* 3. Verify dynamic B-branch chaining decode (zf-burst coexistence) */
    uint32_t b_fwd = encode_b(0x40338a1cu, 0x4126d814u);
    assert((b_fwd & 0xfc000000u) == 0x14000000u);
    assert(decode_b_target(0x40338a1cu, b_fwd) == 0x4126d814u);
    uint32_t b_back = encode_b(0x41280100u, 0x40338a20u);
    assert(decode_b_target(0x41280100u, b_back) == 0x40338a20u);

    /* 4. Verify RAWOUT against RE-5 exact ledger */
    uint32_t ro[10];
    compute_rawout(4672u, 3120u, ro);
    const uint32_t exp_ro_hx[10] = { 21864960u, 21864960u, 15305728u, 9185280u, 5491200u, 25559040u, 25559040u, 18987008u, 9185280u, 5491200u };
    assert(memcmp(ro, exp_ro_hx, sizeof(ro)) == 0);

    compute_rawout(3040u, 2032u, ro);
    assert(ro[0] == ro[1] && ro[5] == ro[6] && ro[5] > ro[0] && ro[3] > ro[4]);
    assert((ro[0] & 511u) == 0u && (ro[5] & 511u) == 0u);

    /* 5. Verify T1 against RE-5 exact ledger */
    uint32_t t1[18];
    const uint32_t lms_hx[3][2] = { { 4656u, 3104u }, { 3488u, 2328u }, { 2320u, 1552u } };
    const uint32_t exp_t1_hx[18] = {
        9426432u, 4713472u, 2356736u, 5278208u, 2639360u, 1319936u, 2356736u, 1178624u, 589312u,
        13051904u, 6525952u, 3262976u, 7308288u, 3654144u, 1827328u, 3262976u, 1631744u, 816128u
    };
    compute_t1_row(lms_hx, t1);
    assert(memcmp(t1, exp_t1_hx, sizeof(t1)) == 0);

    const uint32_t lms_2x[3][2] = { { 3024u, 2016u }, { 2256u, 1504u }, { 1504u, 1008u } };
    compute_t1_row(lms_2x, t1);
    assert(t1[0] > t1[3] && t1[3] > t1[6] && t1[9] > t1[0]);
    for (uint32_t i = 0u; i < 18u; ++i) assert((t1[i] & 511u) == 0u);

    /* 6. Verify 4:3 window helper arithmetic */
    uint16_t r[4];
    window_43(0u, 0u, 1024u, 682u, r);
    assert(r[0] == 57u && r[1] == 0u && r[2] == 967u && r[3] == 682u);

    /* 7. Verify LV Bayer-even origin, ISP downscale-only (src >= dst), Grid-0 bounds, & BADCA0/BADCF0 */
    const uint32_t lv_w[2]   = { 1552u, 1008u };
    const uint32_t lv_h[2]   = { 1034u,  674u };
    const uint32_t lv_hp[2]  = { 1032u,  672u };
    const uint32_t lcd_w[2]  = { 1296u,  936u };
    const uint32_t lcd_h[2]  = {  864u,  624u };
    const uint32_t ny0_h[2]  = { 20u * 24u, 20u * 16u };
    for (uint32_t ci = 0u; ci < 2u; ++ci) {
        const uint32_t ox = (2020u - lv_w[ci]) / 2u;
        const uint32_t oy = (1342u - lv_h[ci]) / 2u;
        assert((ox & 1u) == 0u && (oy & 1u) == 0u); /* 0x41026A40 even Bayer RGGB origin! */
        assert((lv_hp[ci] & 7u) == 0u);             /* % 8 == 0 Hp invariant! */
        assert(lv_w[ci] >= lcd_w[ci] && lv_hp[ci] >= lcd_h[ci]); /* zero ISP upscaling! */
        const uint32_t s1_5 = (lv_hp[ci] / 2u) & ~7u;
        const uint32_t gy_half = (s1_5 > ny0_h[ci]) ? (((s1_5 - ny0_h[ci]) / 2u) & ~1u) : 0u;
        assert(gy_half + ny0_h[ci] <= s1_5);        /* zero Grid-0 vertical overflow! */
    }
    const uint16_t badca0[2][7] = {
        { 0u,  706u, 1252u, 3758u, 1600u, 1536u, 3032u },
        { 0u, 1522u, 1508u, 3518u, 1024u, 1024u, 3032u },
    };
    const uint16_t badcf0[2][7] = {
        { 0u,  236u,  414u, 1272u,  512u,  512u, 1010u },
        { 0u,  508u,  510u, 1192u,  320u,  320u, 1010u },
    };
    for (uint32_t ci = 0u; ci < 2u; ++ci) {
        assert((uint32_t)badca0[ci][1] + badca0[ci][3] + badca0[ci][4] == 6064u);
        assert((uint32_t)badca0[ci][2] + badca0[ci][5] / 2u == 2020u);
        assert((uint32_t)badcf0[ci][1] + badcf0[ci][3] + badcf0[ci][4] == 2020u);
        assert((uint32_t)badcf0[ci][2] + badcf0[ci][5] / 2u == 670u);
    }

    /* 8. Verify generated payload table invariants (zero NOR-XIP, zero duplicates, safety hooks first) */
    assert(ZFCP_TEXT_PATCH_COUNT >= 115u);
    assert(zfcp_text_va[0] == UINT64_C(0x40d64e8c)); /* SYSCTL shutdown park installed first */
    assert(zfcp_text_va[1] == UINT64_C(0x4083059c)); /* NCSET save clamp installed second */
    for (uint32_t i = 0u; i < ZFCP_TEXT_PATCH_COUNT; ++i) {
        const uint64_t va = zfcp_text_va[i];
        assert(va >= UINT64_C(0x40200000) && va < UINT64_C(0x41600000)); /* 100% DRAM-remapped .text */
        for (uint32_t j = i + 1u; j < ZFCP_TEXT_PATCH_COUNT; ++j) {
            assert(zfcp_text_va[j] != va); /* zero duplicate patch sites */
        }
    }

    printf("ALL zf-crop HOST UNIT TESTS PASSED (%u .text hooks, state=%u B, cave=%u B)!\n",
           ZFCP_TEXT_PATCH_COUNT, ZFCP_STATE_BYTES, ZFCP_CAVE_CODE_BYTES);
    return 0;
}
