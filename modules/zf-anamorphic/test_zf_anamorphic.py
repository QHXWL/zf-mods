#!/usr/bin/env python3
"""Host unit & artifact verification suite for standalone zf-anamorphic.wlm (Slice 5)."""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CAVE_C = ROOT / "cave/anam_cave.c"
import os, re
ZF_BANNED = set("$&'<=?@\\^_`jq{|}~")

HOST_HARNESS_C = r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define ZF_ANAM_HOST 1
#include "cave/anam_cave.c"

AnamCaveHdr g_host_hdr;
uint32_t g_host_og_kind = 0;
uint32_t g_host_movie = 0;

/* Simple flat address map for host tests */
static uint8_t mem_global_win[16];
static uint8_t mem_gui_lv[64];
static uint8_t mem_lv_obj[512];
static uint8_t mem_inset[16];
static uint8_t mem_nav_tab[16 * 32];
static uint64_t g_lv_ptr = 0;

static uint8_t *resolve_ptr(uint64_t a) {
    if (a >= DQ_GLOBAL_WIN && a < DQ_GLOBAL_WIN + sizeof(mem_global_win))
        return mem_global_win + (a - DQ_GLOBAL_WIN);
    if (a >= DQ_GUI_LV && a < DQ_GUI_LV + sizeof(mem_gui_lv))
        return mem_gui_lv + (a - DQ_GUI_LV);
    if (a >= DQ_INSET && a < DQ_INSET + sizeof(mem_inset))
        return mem_inset + (a - DQ_INSET);
    if (a >= DQ_NAV_TAB && a < DQ_NAV_TAB + sizeof(mem_nav_tab))
        return mem_nav_tab + (a - DQ_NAV_TAB);
    if (a == DQ_LV_PTR)
        return (uint8_t *)&g_lv_ptr;
    return (uint8_t *)(uintptr_t)a;
}

uint8_t  host_r8(uint64_t a)  { return *resolve_ptr(a); }
uint16_t host_r16(uint64_t a) { uint16_t v; memcpy(&v, resolve_ptr(a), 2); return v; }
uint32_t host_r32(uint64_t a) { uint32_t v; memcpy(&v, resolve_ptr(a), 4); return v; }
uint64_t host_r64(uint64_t a) { uint64_t v; memcpy(&v, resolve_ptr(a), 8); return v; }
void     host_w16(uint64_t a, uint16_t v) { memcpy(resolve_ptr(a), &v, 2); }
void     host_w32(uint64_t a, uint32_t v) { memcpy(resolve_ptr(a), &v, 4); }
void     host_w64(uint64_t a, uint64_t v) { memcpy(resolve_ptr(a), &v, 8); }

/* Mock stock firmware callees */
static uint16_t mock_win[4];
uint64_t host_call_lv_window(uint32_t out, uint32_t cls, uint32_t tbl, uint64_t w) {
    (void)out; (void)cls; (void)tbl;
    if (!w) return 0;
    for (int i = 0; i < 4; ++i) host_w16(w + (uint64_t)(i * 2), mock_win[i]);
    return 1;
}

static uint64_t mock_memcmp_ret = 0;
uint64_t host_call_memcmp(uint64_t a, uint64_t b, uint64_t n) {
    (void)a; (void)b; (void)n;
    return mock_memcmp_ret;
}

uint64_t host_call_canvas_spec(uint64_t lv, uint64_t sp) {
    (void)lv;
    host_w16(sp + 0x0e, 1080);
    host_w16(sp + 0x10, 1920);
    host_w16(sp + 0x12, 1080);
    return 1;
}

static uint16_t last_af_c[2], last_af_z[2];
uint64_t host_call_af_rect(uint64_t out, uint64_t c, uint64_t z) {
    (void)out;
    last_af_c[0] = host_r16(c);     last_af_c[1] = host_r16(c + 2);
    last_af_z[0] = host_r16(z);     last_af_z[1] = host_r16(z + 2);
    return 1;
}

static int gui_refreshed = 0;
void host_call_gui_refresh(void) { gui_refreshed++; }

static uint16_t last_touch[2];
void host_call_touch(uint64_t p) {
    last_touch[0] = host_r16(p);
    last_touch[1] = host_r16(p + 2);
}

uint64_t host_call_lit(uint64_t bits, uint64_t rec, uint32_t n, uint64_t out) {
    (void)bits; (void)rec; (void)n; (void)out;
    return 1;
}

static uint64_t last_nav_rect = 0;
uint64_t host_call_nav_rect(uint64_t widget, uint64_t at) {
    (void)widget;
    last_nav_rect = host_r64(at);
    return 1;
}

static uint8_t last_pasp[16];
uint64_t host_call_mov_pasp(uint64_t dst, uint64_t tmpl, uint64_t len) {
    (void)dst; (void)len;
    memcpy(last_pasp, (const void *)(uintptr_t)tmpl, 16);
    return 1;
}

static uint64_t last_h265_fn = 0;
uint64_t host_call_h265_param(uint64_t fn, uint64_t row, uint32_t w1, uint64_t x2, uint64_t p) {
    (void)row; (void)w1; (void)x2; (void)p;
    last_h265_fn = fn;
    return 1;
}

static void reset_env(void) {
    memset(&g_host_hdr, 0, sizeof(g_host_hdr));
    g_host_hdr.magic = ANAM_MAGIC;
    g_host_og_kind = 0;
    g_host_movie = 1;
    memset(mem_global_win, 0, sizeof(mem_global_win));
    memset(mem_gui_lv, 0, sizeof(mem_gui_lv));
    memset(mem_lv_obj, 0, sizeof(mem_lv_obj));
    memset(mem_inset, 0, sizeof(mem_inset));
    memset(mem_nav_tab, 0, sizeof(mem_nav_tab));
    g_lv_ptr = (uint64_t)(uintptr_t)mem_lv_obj;
    gui_refreshed = 0;
    last_h265_fn = 0;
}

int main(void) {
    /* 1. dq_even math: 16:9 (576) & 3:2 OG (682) across all ratios */
    assert(dq_even(576, 0) == 576);
    assert(dq_even(576, 3) == 434); /* 1.33x: 576*100/133 = 433.08 -> 434 */
    assert(dq_even(576, 4) == 384); /* 1.50x: 576/1.5 = 384 */
    assert(dq_even(576, 5) == 360); /* 1.60x: 576/1.6 = 360 */
    assert(dq_even(576, 6) == 320); /* 1.80x: 576/1.8 = 320 */
    assert(dq_even(576, 7) == 288); /* 2.00x: 576/2.0 = 288 */

    assert(dq_even(682, 3) == 512); /* 3:2 OG x 1.33x -> 1024x512 (2.00:1) */
    assert(dq_even(682, 4) == 454); /* 3:2 OG x 1.50x -> 1024x454 (2.25:1) */
    assert(dq_even(682, 5) == 426); /* 3:2 OG x 1.60x -> 1024x426 (2.40:1) */
    assert(dq_even(682, 6) == 378); /* 3:2 OG x 1.80x -> 1024x378 (2.70:1) */
    assert(dq_even(682, 7) == 340); /* 3:2 OG x 2.00x -> 1024x340 (3.01:1) */

    /* 2. Photo LV (prop 0x1F8C == 0) NEVER narrows even with ratio=1.50x */
    reset_env();
    g_host_hdr.ratio = 4; /* 1.50x */
    g_host_movie = 0;
    mock_win[0] = 0; mock_win[1] = 54; mock_win[2] = 1024; mock_win[3] = 630;
    dq_lv_window_hook(0, 1, 1, DQ_GLOBAL_WIN);
    assert(host_r16(DQ_GLOBAL_WIN + 2) == 54);
    assert(host_r16(DQ_GLOBAL_WIN + 6) == 630);

    /* 3. Movie LV 16:9 (cls=1) with 1.50x -> (0, 150, 1024, 534) + view_mask recompute */
    g_host_movie = 1;
    mock_memcmp_ret = 0;
    assert(dq_view_mask_hook(0, 0, 8) == 1); /* key changed -> force recompute */
    dq_lv_window_hook(0, 1, 1, DQ_GLOBAL_WIN);
    assert(host_r16(DQ_GLOBAL_WIN + 2) == 150);
    assert(host_r16(DQ_GLOBAL_WIN + 6) == 534);
    assert(dq_view_mask_hook(0, 0, 8) == 0); /* now recorded -> stock pass-through */

    /* 4. Movie LV 3:2 Open Gate (cls=0, og_kind=3) with 1.50x -> (0, 114, 1024, 568) */
    g_host_og_kind = 3;
    assert(dq_view_mask_hook(0, 0, 8) == 1); /* og bit flipped -> force recompute */
    mock_win[0] = 0; mock_win[1] = 0; mock_win[2] = 1024; mock_win[3] = 682;
    dq_lv_window_hook(0, 0, 1, DQ_GLOBAL_WIN);
    assert(host_r16(DQ_GLOBAL_WIN + 2) == 114);
    assert(host_r16(DQ_GLOBAL_WIN + 6) == 568);
    assert(dq_view_mask_hook(0, 0, 8) == 0);

    /* 5. EVF (out=1, 1280x960 rows 120..840) with 1.50x -> (0, 240, 1280, 720) */
    g_host_og_kind = 0;
    mock_win[0] = 0; mock_win[1] = 120; mock_win[2] = 1280; mock_win[3] = 840;
    dq_lv_window_hook(1, 1, 1, DQ_GLOBAL_WIN);
    assert(host_r16(DQ_GLOBAL_WIN + 2) == 240);
    assert(host_r16(DQ_GLOBAL_WIN + 6) == 720);

    /* 6. AF rect + Touch inverse map round-trip on LCD 16:9 1.50x */
    mock_win[0] = 0; mock_win[1] = 54; mock_win[2] = 1024; mock_win[3] = 630;
    dq_lv_window_hook(0, 1, 1, DQ_GLOBAL_WIN);
    host_w16(DQ_GUI_LV + 0x08, 0);
    host_w16(DQ_GUI_LV + 0x0a, 150);
    host_w16(DQ_GUI_LV + 0x0c, 1024);
    host_w16(DQ_GUI_LV + 0x0e, 534);
    uint16_t ctr[2] = { 512, 342 }, sz[2] = { 60, 60 };
    dq_af_rect_panel_hook(0, (uint64_t)(uintptr_t)ctr, (uint64_t)(uintptr_t)sz);
    assert(last_af_c[0] == 512 && last_af_c[1] == 342);
    assert(last_af_z[0] == 60 && last_af_z[1] == 40);

    uint16_t pt[2] = { 512, 150 }; /* top edge of shown rect -> top edge of native (54) */
    dq_touch_hook((uint64_t)(uintptr_t)pt);
    assert(gui_refreshed == 1);
    assert(last_touch[0] == 512 && last_touch[1] == 54);

    /* 7. HDMI canvas spec + HDMI AF rect (dev=2) */
    mem_lv_obj[0x168] = 4;
    host_w16((uint64_t)(uintptr_t)mem_lv_obj + 0x1a8, 0);
    host_w16((uint64_t)(uintptr_t)mem_lv_obj + 0x1aa, 180);
    host_w16((uint64_t)(uintptr_t)mem_lv_obj + 0x1ac, 1920);
    host_w16((uint64_t)(uintptr_t)mem_lv_obj + 0x1ae, 900);
    uint8_t sp[32] = {0};
    dq_canvas_spec_hook((uint64_t)(uintptr_t)mem_lv_obj, (uint64_t)(uintptr_t)sp);
    assert(host_r16((uint64_t)(uintptr_t)sp + 0x0e) == 720);
    assert(host_r16((uint64_t)(uintptr_t)sp + 0x12) == 720);
    uint16_t hctr[2] = { 960, 0 }, hsz[2] = { 90, 90 };
    dq_af_rect_dev(0, (uint64_t)(uintptr_t)hctr, (uint64_t)(uintptr_t)hsz, 2);
    assert(last_af_c[1] == 180 && last_af_z[1] == 60);

    /* 8. Navigator 3:2 inset conversion + squeeze under OG */
    g_host_og_kind = 3;
    mock_win[0] = 0; mock_win[1] = 0; mock_win[2] = 1024; mock_win[3] = 682;
    dq_lv_window_hook(0, 0, 1, DQ_GLOBAL_WIN);
    host_w16(DQ_GUI_LV + 0x0a, 114);
    host_w16(DQ_GUI_LV + 0x0e, 568);
    uint64_t r32 = (uint64_t)574 | ((uint64_t)380 << 16) | ((uint64_t)716 << 32) | ((uint64_t)476 << 48);
    uint64_t r169 = (uint64_t)574 | ((uint64_t)394 << 16) | ((uint64_t)716 << 32) | ((uint64_t)476 << 48);
    host_w64(DQ_NAV_TAB + 0, r32);
    host_w64(DQ_NAV_TAB + 0x18, r169);
    uint64_t nav = r169;
    dq_nav_rect_hook(0, (uint64_t)(uintptr_t)&nav);
    /* 96 * 454 / 682 = 64 -> y0 = 476 - 64 = 412 */
    assert(((last_nav_rect >> 16) & 0xffffu) == 412u);
    assert(((last_nav_rect >> 48) & 0xffffu) == 476u);

    /* 9. Playback Fit callback (post-OG 3:2 1024x682 -> squeezed by 1.50x, 8-px aligned) */
    uint8_t win[0x1c] = {0}, res[0x1c] = {0};
    host_w16((uint64_t)(uintptr_t)win + 6, 0);
    host_w16((uint64_t)(uintptr_t)win + 10, 1024);
    res[0] = 1;
    host_w16((uint64_t)(uintptr_t)res + 4, 680);
    host_w16((uint64_t)(uintptr_t)res + 8, 0);
    host_w16((uint64_t)(uintptr_t)res + 12, 680);
    assert(dq_pb_fit_cb(4032, 2688, 1, (uint64_t)(uintptr_t)win, (uint64_t)(uintptr_t)res, 0x1234) == 0x1234);
    /* 8 * round(680*100 / (8*150)) = 8 * ((68000+600)/1200) = 8 * 57 = 456 */
    assert(host_r16((uint64_t)(uintptr_t)res + 4) == 456);
    assert(host_r16((uint64_t)(uintptr_t)res + 8) == 112);
    assert(host_r16((uint64_t)(uintptr_t)res + 12) == 568);

    /* 10. Playback Preview callback (kind 2 1920x1080 -> height squeezed) */
    uint8_t req[0x60] = {0}, src[0x80] = {0};
    host_w32((uint64_t)(uintptr_t)req + 0x34, 2);
    host_w16((uint64_t)(uintptr_t)req + 0x3c, 1024);
    host_w16((uint64_t)(uintptr_t)req + 0x32, 0);
    host_w16((uint64_t)(uintptr_t)req + 0x42, 682);
    host_w32((uint64_t)(uintptr_t)src + 0x64, 0x04380780u);
    host_w32((uint64_t)(uintptr_t)src + 0x68, 0x04380780u);
    dq_pb_prev_cb((uint64_t)(uintptr_t)req, (uint64_t)(uintptr_t)src, 0);
    assert(host_r16((uint64_t)(uintptr_t)req + 0x42) == 454);
    assert(host_r16((uint64_t)(uintptr_t)req + 0x32) == 114);

    /* 11. mov.pasp & h265.enc_param tagging + BL-chain */
    g_host_hdr.tag_files = 1;
    g_host_hdr.h265_chain_next = 0x4126c100ull;
    uint8_t dummy_tmpl[16] = {0};
    mov_pasp_hook(0x1000, (uint64_t)(uintptr_t)dummy_tmpl, 16);
    assert(last_pasp[3] == 16 && last_pasp[4] == 'p' && last_pasp[7] == 'p');
    assert(((last_pasp[10] << 8) | last_pasp[11]) == 150 && last_pasp[15] == 100);

    uint32_t row[4] = { 1, 0, 0, 0 };
    uint8_t param[0x220] = {0};
    h265_enc_param_hook((uint64_t)(uintptr_t)row, 0, 0, (uint64_t)(uintptr_t)param);
    assert(last_h265_fn == 0x4126c100ull);
    assert(host_r32((uint64_t)(uintptr_t)param + 0x190) == 1);
    assert(host_r32((uint64_t)(uintptr_t)param + 0x1b0) == 255);
    assert(host_r32((uint64_t)(uintptr_t)param + 0x1b4) == 150);
    assert(host_r32((uint64_t)(uintptr_t)param + 0x1b8) == 100);

    puts("ALL HOST ANAMORPHIC TESTS PASSED");
    return 0;
}
"""


class TestZfAnamorphic(unittest.TestCase):
    def test_host_cave_logic_asan(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            src = tdir / "harness.c"
            exe = tdir / "harness"
            src.write_text(HOST_HARNESS_C, encoding="utf-8")
            subprocess.run([
                "cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=address,undefined",
                f"-I{ROOT}",
                str(src), "-o", str(exe),
            ], check=True)
            out = subprocess.check_output([str(exe)], text=True)
            self.assertIn("ALL HOST ANAMORPHIC TESTS PASSED", out)

    def test_zf_font_and_artifact_compliance(self) -> None:
        src = (ROOT / "zf_anamorphic.c").read_text(encoding="utf-8")
        self.assertIn("c.abi = FX_PLATFORM_ABI;", src)
        self.assertIn("c.bytes = (uint32_t)sizeof(c);", src)
        self.assertIn("FxUiInfo info;", src)
        ui_strs = re.findall(r'ZF_UI_STR\s*\(\s*"([^"]*)"\s*\)', src)
        self.assertGreaterEqual(len(ui_strs), 10)
        for s in ui_strs:
            self.assertEqual([c for c in s if c in ZF_BANNED], [])

        bdir = os.environ.get("ZF_BUILD_DIR")
        if bdir and (Path(bdir) / "zf-anamorphic.wlm").exists() and (Path(bdir) / "module.json").exists():
            wlm = Path(bdir) / "zf-anamorphic.wlm"
            meta = json.loads((Path(bdir) / "module.json").read_text(encoding="utf-8"))
            audit = meta["suite_audit"]
            self.assertEqual(audit["status"], "PASS")
            self.assertEqual(audit["module_id"], "zf-anamorphic")
            self.assertEqual(audit["relocations"], 0)
            self.assertEqual(audit["cave_va"], "0x412c8000")
            self.assertEqual(audit["cave_bytes"], 16384)
            self.assertEqual(audit["wlm_sha256"], hashlib.sha256(wlm.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
