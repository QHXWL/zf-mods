"""slots.py: the slot table v2 of the merged Zf C3.01 firmware (HOOKS-PLAN §2, §3; interface of FW-A).

Single source of the 44 slots (seeded from tools/a2/slots.json, asserted against the image by hooks.apply_hooks):
  index i: veneer VA = HK_BASE + 8*i, slot VMA = HOOKTAB_VMA + 8*i (LMA = VMA - DATA_DELTA), default = the callee the
  site word had before the merge hooks (an int VA), or a symbol name of hooks_v2.S (og.classify -> okf_id, ui.icon_idx
  -> hk_id).  `sites` = in-place words ("bl" call sites keep bl, "b" entry/tail words keep b).
Run as a script to emit out/zf_slots.json and out/zfmg_slots.h (consumed by modules/zf-core, verify/*).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

DATA_DELTA = 0x9BDF31000            # .data VMA - LMA
HK_BASE = 0x401E7C60                # veneer block (§4.1)
HK_SIZE = 604                       # 0x401E7C60..0x401E7EBC (37 contiguous veneers .. og_0045_g, then veneers 37..41 from +0x234)
HOOK_COUNT = 44
HK_RUN = 37                         # veneers 0..36 are contiguous at HK_BASE; veneers 37..41 (lv.readout, pc.*) follow og_0045_g
HOOKTAB_VMA = 0xA02BC5E60            # FW-A3: moved down 0x20 (was 0xA02BC5E80) to fit slots 38..41; table still ends at 0xA02BC5FB0
HOOKTAB_LMA = HOOKTAB_VMA - DATA_DELTA
HOOKTAB_SIZE = 8 * HOOK_COUNT       # 352 (FW-W4): table ends 0xA02BC5FC0 = state block (no RW slot left)
CELLS_VMA = HOOKTAB_VMA - 0x40      # cell block (ABI: hooks_va - 0x40), 64 B, zero in the image
CELLS_LMA = CELLS_VMA - DATA_DELTA
CELLS_SIZE = 64
STATE_VMA = 0xA02BC5FC0
STATE_LMA = STATE_VMA - DATA_DELTA
ABI_MAJOR, ABI_MINOR = 1, 5         # minor 2: slot 37 lv.readout; minor 3: slots 38..41 pc.*, hook_count 42, tables moved (HOOKS-PLAN §2);
                                    # minor 4: slot 42 dq.canvas_spec (T3a / FW-W3), hook_count 43, table +8 B (state block unmoved)
                                    # minor 5: slot 43 rule.mux (T4 + T5 / FW-W4), hook_count 44, table +8 B (state block unmoved)
FEATURES = 0x1FFF                   # §2.2 (0x1F7F) + b7 PRORES_QMENU (FW-Q: ProRes 422 grade chosen in the camera menu; grade_va = menu grade byte)
HOOKS_LIVE = 0xFFFFFFFF
# hooks_v2.S layout (HOOKS-PLAN §4.1): offsets from HK_BASE
HK_TAIL_OFF = 8 * HK_RUN            # 0x128
VENEER_EXTRA = {42: 0x401E7FE8,      # slot 42 veneer (8 B) lives in the 24 B leftover after the FW-Q .text fragment (zero, unreferenced)
                43: 0x401E7FF0}      # slot 43 veneer (FW-W4): next 8 B of the same leftover
# Multiplexed slot (FW-W4, slot 43 rule.mux): one RW slot, several sites whose stock callees differ.  The default is a firmware stub
# (merged/src/fw4_caves.S rule_mux_def) that picks the stock callee by x30 = site LR; MUX_CALLEE = the callee each site called.
MUX_CALLEE = {0x40eb82e4: 0x40ea9d20, 0x40eb8a64: 0x40ea9d20, 0x403a8dd0: 0x403f6118}
RULE_MUX_DEF = 0x401FFFAC
# FW-W4 item 5: constant firmware ID for the fw-specific modules (start only on this firmware).  32 B in read-only XIP data (tail of
# the FW-Q text-pool pad 0x42968A00..0x4296C000; zero and unreferenced in base / wave 3 / stock / link81, tools/fw4/scan_fwid.py).
# KEEP CONSTANT across rebuilds; the ABI is in the state block.
FW_ID_VA = 0x4296BFE0
FW_ID_TEXT = "ZF-C301 MERGED OG+PRORES FW v1"
FW_ID_BYTES = FW_ID_TEXT.encode("ascii") + b"\0\0"
assert len(FW_ID_BYTES) == 32 and FW_ID_VA % 8 == 0
HK_OFFS = {"hk_tail": 0x128, "hk_id": 0x13C, "okf_id": 0x140, "okf_sel": 0x148, "okf_cls": 0x174, "okf_rec": 0x1A8,
           "okf_icls": 0x1E4, "og_0045_g": 0x214, "hk_veneer37": 0x234}


@dataclass(frozen=True)
class Slot:
    index: int
    name: str
    sites: list              # [(va, "bl"|"b")]
    default: object          # int VA, or symbol name (str) defined by hooks_v2.S
    sig: str
    call: str
    armed: str               # H = zf-h265, P = zf-og-prores, N = zf-nraw6k, D = zf-desqueeze, R = zf-precap

    @property
    def veneer(self) -> int:
        if self.index in VENEER_EXTRA:
            return VENEER_EXTRA[self.index]
        return HK_BASE + 8 * self.index if self.index < HK_RUN else HK_BASE + HK_OFFS["hk_veneer37"] + 8 * (self.index - HK_RUN)

    @property
    def slot_vma(self) -> int:
        return HOOKTAB_VMA + 8 * self.index

    @property
    def slot_lma(self) -> int:
        return self.slot_vma - DATA_DELTA

    @property
    def ident(self) -> str:
        return self.name.upper().replace(".", "_")


SLOTS = [
    Slot(0, "og.classify", [],
         "okf_id", '(u32 ctx, void *obj, u32 fw_kind) → og_kind; ctx 3 → ≠0 forces re-plan', 'AAPCS', 'H P N'),
    Slot(1, "nraw.rate_rows", [(0x40d20418, "bl"), (0x40d21798, "bl"), (0x40d24674, "bl"), (0x401ea5d0, "bl")],
         0x401ee540, '(req *x0, row24 *x1)', 'post', 'N'),
    Slot(2, "nraw.budget", [(0x40e4d770, "bl"), (0x40e4d8e4, "bl")],
         0x401ee650, '(R *x0, w1, x2, x3)', '**pre, then tail** (G4 §3)', 'N'),
    Slot(3, "plan.sensor_mode", [(0x4102d740, "b")],
         0x4102fda4, '(lv *x0) → plan mode', 'post', 'P N'),
    Slot(4, "plan.aux", [(0x4102ea2c, "b")],
         0x401e7800, '(w0 bit0 RAW flag, w1, spec *x2) → aux*', 'post', 'H P N'),
    Slot(5, "plan.pair", [(0x4102ec18, "b")],
         0x401ee990, '(…, x3, x4) writes (a,b)', 'post', 'N'),
    Slot(6, "plan.meta", [(0x4102ee64, "b")],
         0x401ee8a0, '(spec *x0, desc108 *x1)', 'post if og_kind ≠ 3, else tail (§2.4)', 'H P N'),
    Slot(7, "geom.isp_in", [(0x410300b8, "b")],
         0x401eea70, '(req *x0, u16 wh[2] *x1)', 'post', 'H P N'),
    Slot(8, "geom.d980", [(0x410300f0, "b")],
         0x401eead0, 'same', 'post', 'H P N'),
    Slot(9, "geom.active", [(0x410269dc, "bl"), (0x41026a04, "bl"), (0x41030504, "bl")],
         0x410301ac, '(req *x0, out *x1)', 'post', 'H P N'),
    Slot(10, "geom.scaler", [(0x41027694, "bl")],
         0x41030370, '(req *x0, u16 wh[2] *x1)', 'post', 'H P'),
    Slot(11, "af.family", [(0x4102ec30, "b")],
         0x401ea898, '(mode, area, variant) → family', 'pre, else tail', 'H P'),
    Slot(12, "h265.enc_row", [(0x402fcc4c, "b")],
         0x4123d580, '(dst, src, 0x24) → dst', 'post', 'H'),
    Slot(13, "h265.enc_param", [(0x402fe308, "bl")],
         0x403006e8, '(row *x0, w1, x2, param220 *x3)', 'post', 'H (+ D cell)'),
    Slot(14, "h265.rate_leaf", [(0x402ffbb8, "bl")],
         0x40300350, "(w0 idx) → w0; handler may halve the caller's w24/w27 (z63 z63_g5_threshold)", 'asm, post', 'H'),
    Slot(15, "vpu.pool_class", [(0x40d0961c, "bl")],
         0x403006b0, '(w0 class, w1 flag, w2 pool, x3 out)', 'pre, tail', 'H'),
    Slot(16, "vpu.cfg_commit", [(0x40d0733c, "bl")],
         0x40d0aef4, '(cfgE0 *x0, …)', 'pre (edited copy), call', 'H'),
    Slot(17, "be.pool48", [(0x40e55d54, "bl")],
         0x41016a4c, '(…, w1 count) → pool', 'wrap (write record, call, restore)', 'H P'),
    Slot(18, "prores.copy", [(0x40d20408, "bl"), (0x40d2178c, "bl"), (0x40d21e24, "bl"), (0x40d24658, "bl")],
         0x40d219b8, '(req *x0, row24 *x1)', 'post', 'P'),
    Slot(19, "prores.ring", [(0x40726de4, "bl")],
         0x40728d4c, '(ctx *x0) → region bytes', 'post', 'P'),
    Slot(20, "prores.raw_copy", [(0x40d20428, "bl"), (0x40d217a4, "bl"), (0x40d21e14, "bl"), (0x40d24690, "bl")],
         0x40d21a78, '(req *x0, row24 *x1)', 'post', 'P'),
    Slot(21, "prores.raw_ring", [(0x40726f90, "bl"), (0x40726c1c, "bl")],
         0x40728f54, '(ctx *x0) → region bytes', 'post', 'P'),
    Slot(22, "prores.ft5_sanitize", [(0x401ffbe0, "bl"), (0x401ffc54, "bl")],
         0x401ffb40, '(void)', 'pre (skip) or tail', 'P'),
    Slot(23, "prores.start_block", [(0x40d22050, "bl")],
         0x40d216e0, '(x0 = sp+0x68)', 'post', 'P'),
    Slot(24, "nraw.nrmt", [(0x40e5e10c, "bl"), (0x40e5e174, "bl")],
         0x4106eba4, '(w0 kind, lv *x1, x2, desc *x3)', 'post', 'N'),
    Slot(25, "menu.row_hide", [(0x4057640c, "bl"), (0x40576428, "bl"), (0x40576444, "bl"), (0x405765e8, "bl"), (0x40576604, "bl"), (0x405766c8, "bl")],
         0x403bae00, '(list *x0, w1 idx, w2 hide)', 'pre (w2 := 0), tail', 'N P'),
    Slot(26, "dq.lv_window", [(0x40ef7a64, "bl"), (0x40ef9d48, "bl"), (0x40ef7b0c, "bl"), (0x40ef9dc0, "bl")],
         0x41147968, '(w0 dev, w1 class, w2 tbl, rect *x3)', 'post', 'D'),
    Slot(27, "dq.view_mask", [(0x40ef699c, "bl")],
         0x4123d440, '(x0, x1, 8) → ≠0 = recompute', 'post', 'D'),
    Slot(28, "dq.af_rect", [(0x4038cb70, "bl"), (0x4038cd20, "bl"), (0x4038cdfc, "bl"), (0x4038d814, "bl")],
         0x4038d5cc, '(out, &centre, &size)', 'pre (copies), call', 'D'),
    Slot(29, "dq.touch", [(0x4044b3b0, "bl"), (0x4044b47c, "bl"), (0x4044b494, "bl"), (0x4044b4a0, "bl"), (0x4044b5e0, "bl")],
         0x4044b72c, '(&point)', 'pre, call', 'D'),
    Slot(30, "dq.lit", [(0x4038cbb4, "bl")],
         0x403f5638, '(bits, rec, w2 n, rects *x3) → 1', 'post', 'D'),
    Slot(31, "dq.nav_rect", [(0x4041f060, "bl")],
         0x40400208, '(widget, &rect)', 'pre (in place), tail', 'D'),
    Slot(32, "dq.pb_fit", [(0x40719990, "bl"), (0x407199a8, "bl"), (0x407199c0, "bl"), (0x407199d8, "bl"), (0x4071a380, "bl"), (0x4071a398, "bl"), (0x4071a3b0, "bl"), (0x4071a3c8, "bl")],
         0x401e91c0, '(w0 W, w1 H, w2, win *x3, res *x4)', 'post (OG runs first)', 'D'),
    Slot(33, "dq.pb_preview", [(0x401e95dc, "b")],
         0x407e94b8, '(req *x0, src *x1, w2)', 'pre, tail', 'D'),
    Slot(34, "mov.pasp", [(0x40cf0f3c, "bl"), (0x40cf10a0, "bl")],
         0x40ce69fc, '(dst, tmpl16 *x1, 0x10)', 'pre (x1 := own 16 B), tail', 'D'),
    Slot(35, "ui.icon_idx", [],
         "hk_id", '(w0 idx, table *x1, w2 where 0 = LV, 1 = tile) → idx', 'AAPCS', 'N H P'),
    Slot(36, "ui.text", [(0x401e9a8c, "b")],
         0x408d5150, '(w0 lang, w1 tid, **x2, *x3)', 'pre, tail', 'N'),
    Slot(37, "lv.readout", [(0x40f418b0, "bl")],
         0x40e89f84, '(w0 key 0x04003F00; x19 = LV object) -> w0 prop value; nonzero -> lv+0xC = 0', 'asm (x19), post', 'H P'),
    # FW-A3: RAW pre-capture (request of the zf-raw-precapture session).  All sites are `bl`; defaults are the ROM callees.
    Slot(38, "pc.frames", [(0x40f5d528, "bl"), (0x40f5f688, "bl")],
         0x40f61bf8, '(w0 option) -> w0 frames (stored to 0xA03CCF874 by both callers)', 'post (call default, may replace w0)', 'R'),
    Slot(39, "pc.submit", [(0x40f37fa4, "bl"), (0x40f38048, "bl")],
         0x40f5aa70, '(x0 R, w1 as stock); result unused by the callers', 'pre, then tail to default', 'R'),
    Slot(40, "pc.ring_free", [(0x40e5dde4, "bl"), (0x40e5de10, "bl"), (0x40e68a0c, "bl"), (0x40e6d6c8, "bl")],
         0x41018444, '(x0 E) -> w0 (unused by all 4 callers; default = b 0x410114a8)', 'pre: may RETURN without calling default', 'R'),
    Slot(41, "pc.write", [(0x40e67cb4, "bl"), (0x40e67e98, "bl")],
         0x406ca9c8, '(w0 sink 0/1, w1 fmt, x2 obj *RAM) -> w0 (used by the callers)', 'wrap (edit args/obj, call default, restore obj)', 'R'),
    # FW-W3 / T3a: HDMI 1080 canvas spec (research/T3a-resizer.md §3.3).  Both sites are `bl 0x4102A7C4(x0 lv, x1 spec*) -> w0`; w0 is unused
    # by both callers, x16/x17 are not live across either call; the third caller (0x40E64284) is not on the LV path and stays direct.
    Slot(42, "dq.canvas_spec", [(0x41015f38, "bl"), (0x40e5b2f4, "bl")],
         0x4102a7c4, '(lv *x0, spec *x1) -> w0 bool (unused by both callers); post: may rewrite spec rows/stride', 'post (call default, then edit spec)', 'D'),
    # FW-W4 / T4 + T5: rule.mux (research/T4-evr.md §4/§7, research/T5-conflicts.md §5).  S1 0x40EB82E4 (e-VR rule fnA, value) and
    # S2 0x40EB8A64 (fnB, availability) call the Hi-Res Zoom evaluator 0x40EA9D20 (w0 HRZ setting 0x06000F22, w1..w3 flags, w4 movie,
    # w5 area, w6 ft, w7 rate, caller stack [sp] size, [sp+8] 0x4000010E, [sp+0x10], [sp+0x18] HDMI, [sp+0x20]) -> w0 (nonzero =
    # e-VR fixed OFF / greyed); S-T5 0x403A8DD0 (size-class helper 0x403A8D94, conds 0x62/0x9b) calls prop GET 0x403F6118 (w0 key)
    # -> w0 size code.  Default rule_mux_def dispatches on x30 (0x40EB82E8 / 0x40EB8A68 -> 0x40EA9D20, else -> 0x403F6118).
    # x16/x17 dead after all 3 sites; callees pure, no x8 result.
    Slot(43, "rule.mux", [(0x40eb82e4, "bl"), (0x40eb8a64, "bl"), (0x403a8dd0, "bl")],
         RULE_MUX_DEF, 'S1/S2: HRZ(w0..w7 + 5 caller-stack words) -> w0; S-T5: GET(w0 key) -> w0 size; site = x30 '
         '(0x40EB82E8 S1, 0x40EB8A68 S2, 0x403A8DD4 S-T5)',
         'pre: RETURN (S1/S2: 1 = e-VR forced OFF; S-T5: 3 = Z8 8K size class) or PASS by TAIL CALL (x30, x0..x7, sp exact: the '
         'default picks the stock callee by x30)', 'H P'),
]
assert [s.index for s in SLOTS] == list(range(HOOK_COUNT))
assert sum(len(s.sites) for s in SLOTS) == 89
assert HOOKTAB_VMA + HOOKTAB_SIZE <= STATE_VMA

# Cell block byte offsets published for modules (G5 §3.6; CELLS_VMA + off).  Block is zero in the image.
CELL_OFFSETS = {"lv_fmt": 0x28,   # u8 core: 0 or 4..6, 3:2 standby latch (writer: zf-core og.classify ctx 1)
                "sb_lv": 0x29,    # u8 modules: bit0 zf-h265, bit1 zf-og-prores; 1 = 3:2 standby, 0 = 16:9 standby fallback
                "pc_alive": 0x30,  # u8 zf-precap (owner/alive byte; 0 on stop): 0 -> pc.* handlers pass through
                "pc_table": 0x38}  # u64 zf-precap: VA of the 4-entry payload table in the pre-capture cave (0 = none)

# External pointer cells (HOOKS-PLAN §2.3): RAW u64 the firmware already calls through; (name, VMA, expected default).
# Defaults are read from the image (LMA = VMA - DATA_DELTA) and asserted against these values.
POINTER_CELLS = [
    ("jt5",        0xA02BAFB88, 0x4113420C),
    ("jt3_11",     0xA02BAE288, 0x401E7830),
    ("jt3_13",     0xA02BAE298, 0x401E7830),
    ("nctg_w",     0xA02979210, 0x406D145C),
    ("nctg_h",     0xA02979250, 0x406D14DC),
    ("nctg_proxy", 0xA029795D0, 0x406D191C),
    ("nctg_crop",  0xA02979C10, 0x401EEDB0),
]


def by_name(name: str) -> Slot:
    return next(s for s in SLOTS if s.name == name)


def veneer_va(i) -> int:
    """Veneer address of slot i (int index or name)."""
    return (by_name(i) if isinstance(i, str) else SLOTS[i]).veneer   # Slot.veneer handles 37+ and VENEER_EXTRA (FW-E fix)


def hk_sym(name: str) -> int:
    return HK_BASE + HK_OFFS[name]


def default_va(s: Slot) -> int:
    return hk_sym(s.default) if isinstance(s.default, str) else s.default


def site_callee(s: Slot, va: int) -> int:
    """Callee at the pre-veneer site; ui.text moves its RW default to native RAW quality."""
    if s.name == "rule.mux":
        return MUX_CALLEE[va]
    if s.name == "ui.text":
        return 0x401FFEF0
    return default_va(s)


def site_words(L=None) -> list:
    """[(slot, va, kind)] for the 89 veneered site words."""
    return [(s, va, k) for s in SLOTS for va, k in s.sites]


def to_json() -> dict:
    return {
        "schema": "zfmg-slots/v2", "abi": {"major": ABI_MAJOR, "minor": ABI_MINOR, "features": hex(FEATURES),
                                           "hook_count": HOOK_COUNT, "hooks_live": hex(HOOKS_LIVE)},
        "data_delta": hex(DATA_DELTA), "hk_block": {"va": hex(HK_BASE), "size": HK_SIZE,
                                                    "symbols": {k: hex(HK_BASE + v) for k, v in HK_OFFS.items()}},
        "hooktab": {"vma": hex(HOOKTAB_VMA), "lma": hex(HOOKTAB_LMA), "size": HOOKTAB_SIZE},
        "cells": {"vma": hex(CELLS_VMA), "lma": hex(CELLS_LMA), "size": CELLS_SIZE},
        "cell_offsets": {k: hex(v) for k, v in CELL_OFFSETS.items()},
        "state": {"vma": hex(STATE_VMA), "lma": hex(STATE_LMA), "size": 64},
        "slots": [{"index": s.index, "name": s.name, "slot_vma": hex(s.slot_vma), "slot_lma": hex(s.slot_lma),
                   "veneer": hex(s.veneer), "default": hex(default_va(s)),
                   "default_sym": s.default if isinstance(s.default, str) else None,
                   "sites": [{"va": hex(va), "kind": k, "callee": hex(site_callee(s, va))} for va, k in s.sites],
                   "signature": s.sig, "call_rule": s.call, "armed_by": s.armed.split()} for s in SLOTS],
        "pointer_cells": [{"name": n, "vma": hex(v), "lma": hex(v - DATA_DELTA), "default": hex(d)}
                          for n, v, d in POINTER_CELLS],
        "site_word_count": sum(len(s.sites) for s in SLOTS),
        "fw_id": {"va": hex(FW_ID_VA), "text": FW_ID_TEXT, "bytes": len(FW_ID_BYTES)},
    }


def to_header() -> str:
    o = ["/* zfmg_slots.h: GENERATED by merged/slots.py (HOOKS-PLAN §2, §3). Do not edit. */",
         "#ifndef ZFMG_SLOTS_H", "#define ZFMG_SLOTS_H", "",
         f"#define ZFMG_HOOK_COUNT        {HOOK_COUNT}",
         f"#define ZFMG_ABI_MAJOR         {ABI_MAJOR}", f"#define ZFMG_ABI_MINOR         {ABI_MINOR}",
         f"#define ZFMG_FEATURES          {FEATURES:#x}u", f"#define ZFMG_STATE_VMA         {STATE_VMA:#x}ULL",
         f"#define ZFMG_HOOKTAB_VMA       {HOOKTAB_VMA:#x}ULL", f"#define ZFMG_HOOKTAB_LMA       {HOOKTAB_LMA:#x}ULL",
         f"#define ZFMG_CELLS_VMA         {CELLS_VMA:#x}ULL", f"#define ZFMG_CELLS_LMA         {CELLS_LMA:#x}ULL",
         f"#define ZFMG_HK_BASE           {HK_BASE:#x}ULL",
         f"#define ZFMG_FW_ID_VA          {FW_ID_VA:#x}ULL   /* 32 B read-only: text + 2 NUL, constant across rebuilds */",
         f"#define ZFMG_FW_ID_TEXT        \"{FW_ID_TEXT}\"", ""]
    for k, v in HK_OFFS.items():
        o.append(f"#define ZFMG_{k.upper():<17s}{HK_BASE + v:#x}ULL")
    o += ["", "enum zfmg_slot {"]
    o += [f"    ZFMG_SLOT_{s.ident} = {s.index}," for s in SLOTS]
    o += ["};", "", "/* slot i: veneer (what the firmware sites call), ROM default (what the slot holds without a module) */",
          "static const unsigned long long zfmg_slot_veneer[ZFMG_HOOK_COUNT] = {"]
    o += [f"    {s.veneer:#x}ULL, /* {s.index} {s.name} */" for s in SLOTS]
    o += ["};", "static const unsigned long long zfmg_slot_default[ZFMG_HOOK_COUNT] = {"]
    o += [f"    {default_va(s):#x}ULL, /* {s.index} {s.name} */" for s in SLOTS]
    o += ["};", "", "/* slot 43 rule.mux: one slot, 3 sites; the default picks the stock callee by x30 (site return address) */"]
    o += [f"#define ZFMG_RULE_MUX_LR_{n:<7s}{va + 4:#x}ULL  /* site {va:#x} -> {c:#x} */"
          for n, (va, c) in zip(("EVR_VAL", "EVR_AV", "SIZECLS"), MUX_CALLEE.items())]
    o += ["", "enum zfmg_ptrcell {"]
    o += [f"    ZFMG_CELL_{n.upper()} = {i}," for i, (n, _, _) in enumerate(POINTER_CELLS)]
    o += [f"    ZFMG_PTRCELL_COUNT = {len(POINTER_CELLS)}", "};",
          "static const unsigned long long zfmg_ptrcell_vma[ZFMG_PTRCELL_COUNT] = {"]
    o += [f"    {v:#x}ULL, /* {n} */" for n, v, _ in POINTER_CELLS]
    o += ["};", "static const unsigned long long zfmg_ptrcell_default[ZFMG_PTRCELL_COUNT] = {"]
    o += [f"    {d:#x}ULL, /* {n} */" for n, _, d in POINTER_CELLS]
    o += ["};", "", "#endif", ""]
    return "\n".join(o)


def emit(out_dir=None) -> None:
    out = Path(out_dir) if out_dir else ROOT / "out"
    out.mkdir(parents=True, exist_ok=True)
    (out / "zf_slots.json").write_text(json.dumps(to_json(), indent=1) + "\n")
    (out / "zfmg_slots.h").write_text(to_header())


if __name__ == "__main__":
    emit(sys.argv[1] if len(sys.argv) > 1 else None)
    print("wrote", len(SLOTS), "slots,", sum(len(s.sites) for s in SLOTS), "site words")
