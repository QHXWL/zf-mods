#!/usr/bin/env python3
"""build_zf_final.py: orchestrator G0..G7 of the merged Zf C3.01 firmware (MERGE-PLAN §5, §7, §10.1).

  default          base EG -> G1..G6 (merged layout) -> G7 invariants + CRC -> out/zf-final-merged.eg.bin
  --golden og      base EG -> G4 with ORIG_OG layout  -> must equal the OG FIX7 image (sha 75fd5d2a...80be)
  --golden pr      base EG -> G1..G3 with ORIG_PR     -> must equal PR M image        (sha 4d43b809...0cd1)
  --probe          base EG + U0 pad markers (same bytes as tools/u0/make_probe.py)   -> out/probe.eg.bin

Group functions live in merged/{pr,og,shared,icons}.py and are called as fn(img, L[, syms, workdir]) (only the extra
parameters a function declares are passed). A group whose module/function does not exist yet is a STUB: skipped, the run
is marked complete=false (exit 2) and the checks that need every group are reported SKIPPED.
Outputs (out/): EG, build_final.receipt.json (every patch before/after), layout_dump.json.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import importlib
import inspect
import json
import struct
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tools"))

import fwlib                                   # noqa: E402
from fwlib import Image, PatchError            # noqa: E402
from merged import layout as LY                # noqa: E402
from merged import rows as RW                  # noqa: E402
from merged import slots as SL                 # noqa: E402
from merged import qmenu as QMN               # noqa: E402
from merged import imenu as IMN               # noqa: E402
from merged import w4 as W4                    # noqa: E402
from merged import w4b as W4B                  # noqa: E402

ROOT = Path("~/GitHub/zf-fw")
OUT = HERE / "out"
BASE_EG_PATH = ROOT / "build/zf-nraw-z52-log3g10-20261202/zf-nraw-z52-log3g10.eg.bin"
BASE_SHA = "c6f08a8ef296ad43e1b41c4b7b782c00bf7ef174193dad930a55bd1cd278c0f3"
EG_SIZE = 79144343
Z63_PATH, Z63_SHA_PREFIX = ROOT / "build/analysis/z63_201/eg2010_0201i0.bi", "236bbd874e0942fd"
ZR200_PATH, ZR200_SHA_PREFIX = ROOT / "build/analysis/zr200/eg2210_0200i0.b", "3816aedfb282d43a"
OG_IMAGE = HERE / "inputs/og-fix7/zf-nraw-opengate.eg.bin"
OG_SHA = "75fd5d2acd0ce635bf30896e2308db4a2eb4b030e31c597266951752cec880be"
PR_IMAGE = HERE / "inputs/prores-m/variant-M/zf-nraw-log3g10-prores-raw-M.eg.bin"
PR_SHA = "4d43b809a85aed756d3119aa7290ba6f538c9913b8c8d6a1a9a4d2939ce10cd1"

# (group id, module, function, description)
GROUPS = [
    ("G1", "pr", "apply_pr422", "PR1 ProRes 422"),
    ("G2", "pr", "apply_tiers", "PR2 tiers"),
    ("G3", "pr", "apply_raw", "PR3 M ProRes RAW + Log3G10 fixes"),
    ("G3b", "hooks", "link_hooks", "slot veneer symbols (HK block link)"),
    ("G4", "og", "apply_og", "OG FIX7"),
    ("G5", "shared", "apply_shared", "shared sites / glue / state block"),
    ("G6", "icons", "apply_icons", "OG icons"),
    ("G6b", "rows", "apply_rows", "video-menu rows + PTP size list (after PR/OG so the PTP words amend)"),
    ("GQ", "qmenu", "apply_qmenu", "FW-Q ProRes 422 Video quality menu row (amends OG/G5/PR2 sites)"),
    ("GP1", "w4", "apply_p1", "FW-W4 P1: ProRes 422 UHD 60/50p + FHD 120/100p rows, ft=4 i-Menu 9->5 compaction reverted"),
    ("G6c", "imenu", "apply_imenu", "T2d i-menu rows for 6K N-RAW / ProRes RAW OG (hidden until a module raises IMX counts)"),
    ("GW4", "w4", "apply_t45", "FW-W4 T4/T5: slot 43 rule.mux default stub + size-deriver fallback (3.19/3.20)"),
    ("GT7", "w4b", "apply_t7", "FW-W4b T7: 6K 16:9 N-RAW row labels -> Nikon '[FX] 6048x3402' (29 languages, data only, amends)"),
    ("GPB", "w4b", "apply_play_stash", "FW-W4b: ProRes playback stash -> state +0x26 (PLAY fallback reads the menu grade)"),
    ("G5b", "hooks", "apply_hooks", "slot table v2: HK block, sites, classify, table, state block"),
]
PR_TIER_HOOK_WORDS = (0x40D21F24, 0x40D219D0, 0x40CF0E2C, 0x40CEC3F4, 0x4050301C, 0x4065A028)

# U0 probe markers (identical to tools/u0/make_probe.py)
PROBE_MARKERS = {0x448D62E0: b"U0MARK-RODATA-1\0", 0x448D6CC8: b"U0MARK-RODATA-2\0",
                 0x44C97440: b"U0MARK-RWDATA-1\0", 0x44C97F30: b"U0MARK-RWDATA-2\0"}
PROBE_STATE_LMA = 0x44C94FC0
PROBE_STATE = struct.pack("<IHHIHBB QQ I I Q Q I I", 0x474D465A, 1, 0, 0x13F, 8, 8, 0, 0xA02BC5F80, 0xA04D83FD0,
                          0, 0, 0, 0, 0x55303000, 0x06)
PROBE_STUBS = {0x401E7798: 0x5530, 0x401E7FF8: 0x5531}


def sha(b) -> str:
    return hashlib.sha256(b).hexdigest()


def hx(o):
    if isinstance(o, bool) or o is None:
        return o
    if isinstance(o, int):
        return hex(o)
    if isinstance(o, (tuple, list)):
        return [hx(x) for x in o]
    return o


# ------------------------------------------------------------------ G0
def preflight(L, check_zero: bool):
    base = BASE_EG_PATH.read_bytes()
    if len(base) != EG_SIZE:
        raise PatchError(f"G0 base size {len(base)} != {EG_SIZE}")
    if sha(base) != BASE_SHA:
        raise PatchError(f"G0 base sha {sha(base)[:16]} != c6f08a8e")
    import binascii
    if binascii.crc_hqx(base, 0) != 0:
        raise PatchError("G0 base CRC-16 residue != 0")
    donors = {}
    for name, p, pre in (("z6iii", Z63_PATH, Z63_SHA_PREFIX), ("zr200", ZR200_PATH, ZR200_SHA_PREFIX)):
        h = sha(p.read_bytes())
        if not h.startswith(pre):
            raise PatchError(f"G0 donor {name} sha {h[:16]} != {pre}")
        donors[name] = h[:16]
    zero_blocks = {}
    if check_zero:      # every new block must be zero in the base (plan §2.1)
        blocks = {"p45": (L.p45_va, L.p45_size), "icon": (L.icon_va, L.icon_size), "hdr": (L.hdr_va, L.hdr_size),
                  "fixpb": (L.fixpb_va, L.fixpb_size), "glue": (L.glue_va, L.glue_size),
                  "text_idx": (L.text_idx_va, L.text_idx_size),
                  "r_tab0": (L.r_tab_file_va[0], LY.R_TAB_SIZE), "r_tab1": (L.r_tab_file_va[1], LY.R_TAB_SIZE),
                  "hooktab": (L.hooktab_lma, L.hooktab_size), "cells": (L.cells_lma, 64),
                  "hk": (L.hk_va, L.hk_size), "state": (L.state_lma, 64),
                  "imenu_stubs": (IMN.STUB_VA, 120),
                  **{f"veneer{i}": (va, 8) for i, va in SL.VENEER_EXTRA.items()},
                  **{f"fw4{sec}": (lo, hi - lo) for sec, (lo, hi) in W4.FRAGS.items()}, "fw_id": (SL.FW_ID_VA, 32)}
        for n, (va, sz) in blocks.items():
            off = va - LY.EG_BASE
            if any(base[off:off + sz]):
                raise PatchError(f"G0 new block {n} {va:#x}+{sz} is not zero in the base")
            zero_blocks[n] = [hex(va), sz]
    return base, {"base_sha256": BASE_SHA, "size": EG_SIZE, "crc_residue": 0, "donors": donors,
                  "new_blocks_zero_in_base": zero_blocks}


# ------------------------------------------------------------------ groups
def run_groups(img, L, wanted, syms, workdir):
    status = {}
    ctx = {"syms": syms, "workdir": workdir}
    for gid, mod, fn_name, desc in GROUPS:
        if gid not in wanted:
            continue
        try:
            fn = getattr(importlib.import_module(f"merged.{mod}"), fn_name)
        except (ModuleNotFoundError, AttributeError) as e:
            if isinstance(e, ModuleNotFoundError) and e.name not in (f"merged.{mod}", "merged"):
                raise
            status[gid] = {"fn": f"merged.{mod}.{fn_name}", "status": "STUB (missing)", "desc": desc}
            print(f"[{gid}] STUB: merged.{mod}.{fn_name} not available", file=sys.stderr)
            continue
        params = list(inspect.signature(fn).parameters)[2:]
        extra = {p: ctx[p] for p in params if p in ctx}
        n0 = len(img.receipt)
        try:
            ret = fn(img, L, **extra)
        except (KeyError, AssertionError) as e:
            if not any(v["status"].startswith("STUB") for v in status.values()):
                raise
            status[gid] = {"fn": f"merged.{mod}.{fn_name}", "status": f"STUB (depends on a stubbed group: {e!r})",
                           "desc": desc}
            print(f"[{gid}] SKIPPED, depends on a stubbed group: {e!r}", file=sys.stderr)
            continue
        if isinstance(ret, dict):
            syms.update(ret)
        status[gid] = {"fn": f"merged.{mod}.{fn_name}", "status": "ok", "desc": desc,
                       "patches": len(img.receipt) - n0}
        print(f"[{gid}] {desc}: {len(img.receipt) - n0} patches", file=sys.stderr)
    return status


# ------------------------------------------------------------------ G7 helpers
def changed_ranges(a: bytes, b: bytes, skip_tail: int = 2):
    """[lo, hi) VA ranges where a != b (trailing CRC bytes ignored)."""
    n = min(len(a), len(b)) - skip_tail
    d = np.flatnonzero(np.frombuffer(a, np.uint8, n) != np.frombuffer(b, np.uint8, n))
    if d.size == 0:
        return []
    cuts = np.flatnonzero(np.diff(d) > 1)
    starts = np.concatenate(([d[0]], d[cuts + 1]))
    ends = np.concatenate((d[cuts], [d[-1]])) + 1
    return [(LY.EG_BASE + int(s), LY.EG_BASE + int(e)) for s, e in zip(starts, ends)]


def outside(ranges, allow):
    """Parts of `ranges` not covered by `allow` (list of [lo,hi))."""
    allow = sorted(allow)
    bad = []
    for lo, hi in ranges:
        cur = lo
        for a_lo, a_hi in allow:
            if a_hi <= cur:
                continue
            if a_lo >= hi:
                break
            if a_lo > cur:
                bad.append((cur, a_lo))
            cur = max(cur, a_hi)
            if cur >= hi:
                break
        if cur < hi:
            bad.append((cur, hi))
    return bad


def new_block_ranges(L):
    out = [(L.p45_va, L.p45_size), (L.icon_va, L.icon_size), (L.hdr_va, L.hdr_size), (L.fixpb_va, L.fixpb_size),
           (L.glue_va, L.glue_size), (L.text_idx_va, L.text_idx_size), (L.r_tab_file_va[0], LY.R_TAB_SIZE),
           (L.r_tab_file_va[1], LY.R_TAB_SIZE), (L.hooktab_lma, L.hooktab_size), (L.hk_va, L.hk_size),
           (L.state_lma, 64)]
    return [(va, va + sz) for va, sz in out]


def word(va):
    return (va, va + 4)


def hooks_allow():
    """Exact v2 deltas vs both parents (HOOKS-PLAN §8.1 + FW-A report): no range wider than the words the hooks/rows units write.
    The HK block, slot table and state block are in new_block_ranges(); the cell block stays zero (never differs)."""
    a = [word(va) for _, va, _ in SL.site_words()]                                  # 89 veneered site words (FW-W4: +3 rule.mux)
    assert len(a) == 89
    a += [(va, va + 8) for va in SL.VENEER_EXTRA.values()]
    a += [(0x41147D80, 0x41147D88)]                          # slot 42/43 veneers (outside the HK block)
    a += [word(va) for va in (0x401EDEA4, 0x401EDF48, 0x401EDFE8, 0x401EA758)]      # og.classify call points (§4.2)
    a += [word(0x401EED30), (0x401E7A18, 0x401E8000)]                                                         # og_0045 b.eq -> og_0045_g
    a += [word(0x401EF10C), (0x401EF114, 0x401EF140)]                               # og_r79: b.ne retarget (FW-A) + arm, +4 B cave
    for iid, idx, mode, desc in RW.ROWS:                                            # §4.5 rows (hidden by default)
        a += [word(RW.MODE_TAB + 24 * idx + off) for off, _, _ in mode]
        a += [word(RW.DESC_TAB + 44 * idx + off) for off, _, _ in desc]
    a += [word(va) for va in RW.PTP_WORDS]                                          # §4.7 PTP sizes
    return a


def qmenu_allow(img):
    """FW-Q: fragments, pool, the 3 OG site words + shared text hook, the 4 tier-cave grade address words, cave C vis, cave P."""
    a = [(lo, hi) for lo, hi in QMN.FRAGS.values()] + [(QMN.POOL_VA, QMN.POOL_END)]
    a += [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt if r["id"].startswith("QM-GRADE-")]
    a += [word(v) for v in (*QMN.SITES.values(), LY.HOOK_TEXT_RESOLVER)]
    a += [(0x401E9A90, 0x401E9AE0), (LY.OG_CAVE_P_VA, LY.OG_FIX5I_VA)]                # cave C vis, cave P (store/hydrate/table removed)
    return a


def imenu_allow(img):
    """T2d (FW-W3): every imenu receipt entry (table rows, IMX, stubs, 12 immediates, cycler words, item pointers)."""
    return [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt if r["group"] == "imenu"]


def static_allow_vs_og(L, pr_changed, g6, qm):
    allow = list(pr_changed) + list(g6) + new_block_ranges(L) + hooks_allow() + qm
    allow += [word(v) for v in (LY.B2_PB_PROXY_SITE, *LY.CAVE_C_IDX_WORDS, LY.CAVE_C_RTEXT_SITE, LY.CAVE_P_RATE_SITE,
                                LY.CAVE_D_AFE_SITE, LY.HOOK_AUX, *LY.AE_CPY, *LY.AE_BUD)]
    allow += [(s, s + 8) for s in LY.JT3_SLOTS]
    allow += [(0x401EA79C, 0x401EA800), (0x401FF400, 0x401FFE58)]
    return allow


def static_allow_vs_pr(L, og_changed, g6, qm):
    allow = list(og_changed) + list(g6) + new_block_ranges(L) + hooks_allow() + qm
    allow += [word(v) for v in (LY.HOOK_TEXT_RESOLVER, LY.HOOK_AUX, LY.HOOK_R_GET0, LY.HOOK_R_GET1, LY.HOOK_HDR,
                                LY.RAWQ_TXT_CHAIN_SITE)]
    allow += [(s, s + 8) for s in LY.JT3_SLOTS]
    allow += [(0x401E91B0, 0x401E9520), (0x401EA780, 0x401EA7D4), (0x401EE540, 0x401EF060), (0x401FFB00, 0x401FFB40),
              LY.VPU_ZERO_KEEP]
    if L.log3g10_text_va != 0x401E9800:
        # dc312aff base (video-logfix-r1): the PR422 cave's ext_log3g10_text
        # miss-branch (401FF40C) targets c301log_text_hook, not PR M's old
        # Log3G10 cave entry.  Exactly one word.
        allow += [(0x401FF40C, 0x401FF410)]
    return allow


C2_JSON = HERE / "merged/c2_invariants.json"


def c2_regression(eg):
    """C2 (research/C2-std-module-compat.md) regression invariants: [(check, ok, detail)].  Module-side rule (not checkable in
    the firmware): zf-core's blob never has 0x3847465A at +0x3000 (zf-viewassist probes 0x41270000 for zf-log's marker)."""
    c2 = json.loads(C2_JSON.read_text())

    def rdw(va):                                    # u32 at a code VA, u64 at a .data VMA (pointer cell)
        if va >= 0xA00000000:
            return struct.unpack_from("<Q", eg, va - SL.DATA_DELTA - LY.EG_BASE)[0]
        return struct.unpack_from("<I", eg, va - LY.EG_BASE)[0]

    num = lambda v: int(v, 16)                      # json words: "143d024d" (u32) or "0x406d145c" (pointer)

    out = []
    t = c2["h265_v1_tail"]
    w = rdw(num(t["va"]))
    out.append(("c2_h265_v1_tail_nonstock_branch", (w >> 26) == 0x05 and w not in (num(t["stock"]), num(t["module_new"])),
                f"{t['va']} = {w:08x} (stock {t['stock']}, zf-h265 v1 would write {t['module_new']})"))
    changed = [x["va"] for x in c2["opengate"] if rdw(num(x["va"])) not in (num(x["orig"]), num(x["new"]))]
    out.append(("c2_opengate_checked_word_changed", len(changed) >= 1,
                f"{len(changed)} of {len(c2['opengate'])} zf-opengate checked words/pointers match neither stock nor the module branch"))
    bad = [x["va"] for x in c2["prores_baked"] if rdw(num(x["va"])) != num(x["word"])]
    out.append(("c2_prores_baked_words", not bad, bad or "6/6 words == zf_prores_hook_baked"))
    chain = num(c2["link81_chain_word"])
    bad = [x["va"] for x in c2["link81_words"] if num(x["va"]) != chain and rdw(num(x["va"])) != num(x["word"])]
    qm_entry = QMN.FRAGS[".text"][0]               # FW-Q: 0x40338EE8 -> qm_text_entry (first word of the .text fragment) -> cave_og_text_entry
    chain_ok = rdw(chain) == struct.unpack("<I", fwlib.enc_b(chain, qm_entry))[0]
    out.append(("c2_link81_patch_words", not bad and chain_ok,
                (bad + ([] if chain_ok else [f"chain word {chain:#x}"])) or "21/21 words == link81-lang, text-chain word -> b qm_text_entry 0x401E7EBC"))
    return out


def w4b_checks(img, eg, base):
    """FW-W4b: T7 label tids and the playback stash."""
    out = []
    a8 = lambda b: np.frombuffer(b[:len(b) // 4 * 4], "<u4")
    e, b = a8(eg), a8(base)
    words = {va for va, _ in W4B.TID_WORDS}

    def new_hits(tids):                             # aligned u32 hits that are not identical base data
        m = np.isin(e, list(tids)) & (e != b)
        return {LY.EG_BASE + 4 * int(i) for i in np.flatnonzero(m)}
    h_new, h_old = new_hits(W4B.REMAP.values()), new_hits(W4B.REMAP.keys())
    out.append(("t7_tid_6009_0b_refs_only_the_9_words", h_new == words, sorted(hex(x) for x in h_new ^ words) or None))
    out.append(("t7_no_new_tid_6016_18_ref", not h_old, sorted(hex(x) for x in h_old) or None))
    got = {}
    for lang in range(29):
        for tid in W4B.Z63_TID:
            va, ln = struct.unpack_from("<II", eg, W4B.OG_IDX + 8 * (lang * 11 + tid - 0x6009) - LY.EG_BASE)
            got[(lang, tid)] = eg[va - LY.EG_BASE:va - LY.EG_BASE + ln].decode("utf-16le")
    out.append(("t7_labels_fx_6048x3402", all(t.count("[FX]") == 1 and "3:2" not in t and "402" in t for t in got.values()),
                {"en": [got[(1, t)] for t in W4B.Z63_TID], "ja": got[(0, 0x6009)]}))
    st = eg[W4B.STATE_STASH_LMA - LY.EG_BASE:W4B.STATE_STASH_LMA - LY.EG_BASE + 2]
    left = [va for lo, n in W4B.CAVES for va in range(lo, lo + n - 11, 4)
            if any(list(struct.unpack_from("<3I", eg, va - LY.EG_BASE)) == W4B._mov3(r, v)
                   for r in range(31) for v in (W4B.STASH_OLD, W4B.STASH_OLD - 1))]
    out.append(("pb_stash_in_state_block", st == b"\0\0" and not left and len([r for r in img.receipt if r["group"] == "PB"]) == 5,
                f"state +0x26/+0x27 = {st.hex()}, caves still building 0xA04D83FD0/1: {[hex(v) for v in left]}"))
    return out


def invariants_full(img, L, eg, base):
    """MERGE-PLAN §7/§10.1; returns {check: result}. Failure list is collected, not raised."""
    res, fails = {}, []

    def rec(name, ok, detail=None):
        res[name] = {"ok": bool(ok), **({"detail": detail} if detail else {})}
        if not ok:
            fails.append(name)

    rec("forbidden_untouched", not img.forbidden_untouched(), img.forbidden_untouched() or None)
    cs_va, cs_w = W4.CARD_SLOW                                                     # FW-W4 item 4: keep the N-RAW build's 0xAD
    rec("w4_fw_id_present", eg[SL.FW_ID_VA - LY.EG_BASE:SL.FW_ID_VA - LY.EG_BASE + 32] == SL.FW_ID_BYTES, f"{SL.FW_ID_VA:#x}")
    rec("w4_card_slow_0xad", eg[cs_va - LY.EG_BASE:cs_va - LY.EG_BASE + 4] == cs_w == base[cs_va - LY.EG_BASE:cs_va - LY.EG_BASE + 4])
    for name, ok, detail in c2_regression(eg):
        rec(name, ok, detail)
    pr = PR_IMAGE.read_bytes()
    og = OG_IMAGE.read_bytes()
    assert sha(pr) == PR_SHA and sha(og) == OG_SHA, "parent images in inputs/ have unexpected sha"
    O = lambda va: va - LY.EG_BASE
    eq = lambda va, n, ref: eg[O(va):O(va) + n] == ref[O(va):O(va) + n]
    # pinned PR addresses == PR M bytes
    pb = [(int(r["va"], 16), r["bytes"]) for r in img.receipt if r["id"].startswith("PB-STASH-")]
    in_tier = lambda va: LY.TIER_CAVE_VA <= va < LY.TIER_CAVE_VA + LY.TIER_CAVE_SIZE
    qg = sorted([(int(r["va"], 16), r["bytes"]) for r in img.receipt if r["id"].startswith("QM-GRADE-")]
                + [x for x in pb if in_tier(x[0])])
    cur, tier_ok = LY.TIER_CAVE_VA, len(qg) == 6
    for va, n in qg + [(LY.TIER_CAVE_VA + LY.TIER_CAVE_SIZE, 0)]:   # pinned = PR M bytes except FW-Q's menu-grade address words
        tier_ok &= eq(cur, va - cur, pr)
        cur = va + n
    rec("pinned_tier_cave_except_menu_grade_and_stash_words", tier_ok)
    rq = sorted([x for x in pb if not in_tier(x[0])] + [(LY.RAWQ_TXT_CHAIN_SITE, 4)])    # FW-W4b: 3 stash builds + chain word
    cur, rawq_ok = LY.RAWQ_VA, len(rq) == 4 and all(LY.RAWQ_VA <= va < LY.RAWQ_VA + LY.RAWQ_SIZE for va, _ in rq)
    for va, n in rq + [(LY.RAWQ_VA + LY.RAWQ_SIZE, 0)]:
        rawq_ok &= eq(cur, va - cur, pr)
        cur = va + n
    rec("pinned_rawq_except_chain_and_stash_words", rawq_ok)
    rec("pinned_tier_hook_words", all(eq(v, 4, pr) for v in PR_TIER_HOOK_WORDS),
        [hex(v) for v in PR_TIER_HOOK_WORDS if not eq(v, 4, pr)] or None)
    rec("variant_n_probe_word_zero", eg[O(0x401E77A0):O(0x401E77A0) + 4] == bytes(4))
    rec("pr_vpu_data_equals_pr_m", all(eq(va, n, pr) for va, n in LY.VPU_PR_DATA),
        [hex(va) for va, n in LY.VPU_PR_DATA if not eq(va, n, pr)] or None)
    rec("vpu_hq_pool_zero", eg[O(LY.VPU_ZERO_KEEP[0]):O(LY.VPU_ZERO_KEEP[1])] == base[O(LY.VPU_ZERO_KEEP[0]):O(LY.VPU_ZERO_KEEP[1])])
    # moved blobs
    t7len = {int(r["va"], 16) - L.text_idx_va for r in img.receipt if r["id"].startswith("T7-LEN-")}   # FW-W4b: 87 len words
    idx_m, idx_o = eg[O(L.text_idx_va):O(L.text_idx_va) + L.text_idx_size], og[O(0x401FF400):O(0x401FF400) + L.text_idx_size]
    rec("idx_equals_og_blob_except_t7_len_words", len(t7len) == 87 and all(
        idx_m[i:i + 4] == idx_o[i:i + 4] for i in range(0, L.text_idx_size, 4) if i not in t7len))
    rec("r_tables_equal_pr_m", all(eg[O(f):O(f) + LY.R_TAB_SIZE] == pr[O(s):O(s) + LY.R_TAB_SIZE]
                                    for f, s in zip(L.r_tab_file_va, LY.ORIG_PR.r_tab_file_va)))
    # Gate S (DECISIONS-modules): everything the firmware reads of hooks v2 is initialised by the .data copy from the image
    DATA_END_LMA, REGION_END_VMA, REGION_LITERAL = 0x44C95000, 0xA02BC6000, 0x44C8DE98   # MMU region table entry [..,0xA02BC6000)
    tab = eg[O(L.hooktab_lma):O(L.hooktab_lma) + SL.HOOKTAB_SIZE]
    want = b"".join(struct.pack("<Q", SL.default_va(s)) for s in SL.SLOTS)
    st = eg[O(L.state_lma):O(L.state_lma) + 64]
    gs = [("region_end_literal", struct.unpack("<Q", eg[O(REGION_LITERAL):O(REGION_LITERAL) + 8])[0] == REGION_END_VMA
           and REGION_END_VMA - SL.DATA_DELTA == DATA_END_LMA),
          ("blocks_inside_data_copy", L.cells_lma >= 0x44C94E10 and L.hooktab_lma + SL.HOOKTAB_SIZE <= L.state_lma
           and L.state_lma + 64 <= DATA_END_LMA and L.cells_lma + 64 == L.hooktab_lma),
          ("hooktab_in_image_is_defaults", tab == want),
          ("cells_zero_in_image", not any(eg[O(L.cells_lma):O(L.cells_lma) + 64])),
          ("state_in_image", st[:4] == struct.pack("<I", 0x474D465A) and struct.unpack_from("<H", st, 0x0C)[0] == SL.HOOK_COUNT
           and struct.unpack_from("<Q", st, 0x10)[0] == SL.HOOKTAB_VMA)]
    rec("gate_s_hooks_from_image", all(ok for _, ok in gs), [n for n, ok in gs if not ok] or None)
    for name, ok, detail in w4b_checks(img, eg, base):
        rec(name, ok, detail)
    # diff_outside vs both parents and vs base
    og_ch, pr_ch = changed_ranges(base, og), changed_ranges(base, pr)
    g6 = [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt if r["group"] in ("G6", "icons")]
    qm = qmenu_allow(img) + imenu_allow(img) + W4.allow(img) + W4B.allow(img)      # FW-W4: P1 + T4/T5; FW-W4b: T7 + PB
    d_og = outside(changed_ranges(og, eg), static_allow_vs_og(L, pr_ch, g6, qm))
    d_pr = outside(changed_ranges(pr, eg), static_allow_vs_pr(L, og_ch, g6, qm))
    # Dual-base (video-logfix-r1): on the dc312aff base the PR-owned Log
    # slots/colr words are already in the base (byte-identical to PR M),
    # so they are absent from pr_ch/og_ch yet legitimately differ from the
    # other parent.  A remaining diff byte whose final value equals the
    # other parent's byte is parent-consistent, not unowned.
    def _drop_parent_matching(ranges, other):
        out = []
        for a, b in ranges:
            i = a
            while i < b:
                if eg[i:i + 1] == other[i:i + 1]:
                    i += 1
                    continue
                j = i + 1
                while j < b and eg[j:j + 1] != other[j:j + 1]:
                    j += 1
                out.append((i, j))
                i = j
        return out
    d_og = _drop_parent_matching(d_og, pr)
    d_pr = _drop_parent_matching(d_pr, og)
    rec("diff_outside_vs_og", not d_og, [[hex(a), hex(b)] for a, b in d_og[:40]] or None)
    rec("diff_outside_vs_pr_m", not d_pr, [[hex(a), hex(b)] for a, b in d_pr[:40]] or None)
    # every changed byte vs base belongs to a recorded patch
    owned = [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt]
    d_base = outside(changed_ranges(base, eg), owned)
    rec("diff_outside_vs_base_unowned", not d_base, [[hex(a), hex(b)] for a, b in d_base[:40]] or None)
    return res, fails


def invariants_light(img, base, eg):
    res = {"forbidden_untouched": {"ok": not img.forbidden_untouched(),
                                   **({"detail": img.forbidden_untouched()} if img.forbidden_untouched() else {})}}
    owned = [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt]
    d = outside(changed_ranges(base, eg), owned)
    res["diff_outside_vs_base_unowned"] = {"ok": not d, **({"detail": [[hex(a), hex(b)] for a, b in d[:40]]} if d else {})}
    return res, [k for k, v in res.items() if not v["ok"]]


# ------------------------------------------------------------------ main
def probe(img):
    for va, m in PROBE_MARKERS.items():
        img.patch("PROBE", f"marker-{va:#x}", va, m, before=bytes(len(m)))
    img.patch("PROBE", "state", PROBE_STATE_LMA, PROBE_STATE, before=bytes(64))
    for va, imm in PROBE_STUBS.items():
        img.patch("PROBE", f"stub-{va:#x}", va, struct.pack("<II", 0xD2800000 | (imm << 5), 0xD65F03C0), before=bytes(8))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", choices=("og", "pr"))
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--out", default=str(OUT), help="output dir (default out/)")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    workdir = out / "_obj"
    workdir.mkdir(exist_ok=True)

    if a.golden == "og":
        mode, L, wanted, name = "golden-og", LY.ORIG_OG, {"G4"}, "golden-og.eg.bin"
    elif a.golden == "pr":
        mode, L, wanted, name = "golden-pr", LY.ORIG_PR, {"G1", "G2", "G3"}, "golden-pr.eg.bin"
    elif a.probe:
        mode, L, wanted, name = "probe", LY.MERGED, set(), "probe.eg.bin"
    else:
        mode, L, wanted, name = "default", LY.MERGED, {g[0] for g in GROUPS}, "zf-final-merged.eg.bin"

    base, g0 = preflight(L, check_zero=(mode == "default"))
    if mode == "golden-og":
        allow = []                                                   # OG builder had no ALLOW list
    elif mode == "golden-pr":                                        # PR M writes its (dead) HQ pool; golden only
        allow = fwlib.ALLOW + [("PR HQ pool (golden only)", 0x42966EA0, 0x42966EA0 + 2076)]
    else:
        allow = None
    img = Image(base, allow=allow)
    syms: dict = {}
    if mode == "probe":
        probe(img)
        status = {}
    else:
        status = run_groups(img, L, wanted, syms, workdir)
    complete = all(s["status"] == "ok" for s in status.values())

    # ---- G7
    checks, fails = {}, []
    if mode == "default":
        eg_pre = bytes(img.buf)
        if complete:
            checks, fails = invariants_full(img, L, eg_pre, base)
        else:
            checks, fails = invariants_light(img, base, eg_pre)
            checks["static_diff_and_pinned"] = {"ok": None, "detail": "SKIPPED: stubbed groups " + ",".join(
                g for g, s in status.items() if s["status"] != "ok")}
    else:
        checks, fails = invariants_light(img, base, bytes(img.buf))
    crc = img.crc_fix()
    eg = bytes(img.buf)
    checks["crc16_residue_zero"] = {"ok": True, "crc16": f"{crc:04x}"}
    eg_sha = sha(eg)

    golden = None
    if mode in ("golden-og", "golden-pr") and complete:
        ref_p, ref_sha = (OG_IMAGE, OG_SHA) if mode == "golden-og" else (PR_IMAGE, PR_SHA)
        ok = eg_sha == ref_sha
        golden = {"expected": ref_sha, "got": eg_sha, "ok": ok}
        if not ok:
            d = changed_ranges(eg, ref_p.read_bytes(), skip_tail=0)
            golden["diff_ranges"] = [[hex(a), hex(b)] for a, b in d[:60]]
            fails.append("golden_mismatch")
    elif mode in ("golden-og", "golden-pr"):
        golden = {"ok": None, "detail": "SKIPPED: stubbed groups"}
    if mode == "probe":
        ref = HERE / "tools/u0/out/u0-probe.receipt.json"
        if ref.exists():
            r0 = json.loads(ref.read_text())["sha256"]
            golden = {"equals_u0_make_probe": r0 == eg_sha, "u0_sha256": r0}
            if r0 != eg_sha:
                fails.append("probe_differs_from_u0")

    (out / name).write_bytes(eg)
    layout_dump = {"mode": mode, "layout": {k: hx(v) for k, v in dataclasses.asdict(L).items()},
                   "constants": {k: hx(v) for k, v in vars(LY).items() if k.isupper() and isinstance(v, (int, tuple))}}
    (out / "layout_dump.json").write_text(json.dumps(layout_dump, indent=2) + "\n")
    receipt = {
        "schema": "zf-c301-final-merged-build/v1", "mode": mode, "complete": complete,
        "g0_preflight": g0, "groups": status, "symbols": {k: hx(v) for k, v in syms.items() if isinstance(v, int)},
        "g7_checks": checks, "golden": golden, "failures": fails,
        "eg": {"path": str(out / name), "bytes": len(eg), "sha256": eg_sha, "crc16": f"{crc:04x}"},
        "patch_count": len(img.receipt), "patches": img.receipt,
    }
    (out / "build_final.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: receipt[k] for k in ("mode", "complete", "failures", "eg", "patch_count")}, indent=2))
    return 1 if fails else (0 if complete or mode == "probe" else 2)


if __name__ == "__main__":
    sys.exit(main())
