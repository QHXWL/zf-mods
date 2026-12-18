"""shared.py: G5 SHARED patch group of the merged Zf C3.01 build (MERGE-PLAN §4, §5 G5, §6).

apply_shared(img, L, syms, workdir) writes, once, every byte that both lineages touch or that is new glue:
  glue            merge_glue.S linked at L.glue_va (168 B: og_afe, r_get0/1)
  text hook       0x40338EE8 -> cave_og_text_entry (OG CAVE-C, d6c2fa17 preimage 46c2fa17)
  aux hook        0x4102EA2C -> aux_dispatch (P45M)
  JT3 slots       0x44C7D288 / 0x44C7D298 -> p5_jt3 (P45M)
  (hook table, cell block and state block moved to merged/hooks.py apply_hooks, HOOKS-PLAN §2)
P45M bytes (aux_dispatch/p4/p5/records), the five AE veneer sites, CAVE-P/CAVE-D/B2 words, R getter hooks and icon hooks
belong to U4 (G3: B/R), U3 (G4) and U6 (G6) per §5; they only need the glue symbols returned in `syms`.

syms in:  cave_og_text_entry, aux_dispatch, p5_jt3 (linked addresses of OG CAVE-C and P45M; asserted against layout).
syms out: the same dict, extended with og_afe, r_get0, r_get1 (merge_glue.S), asserted against the layout.
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
sys.path.insert(0, str(HERE))
import fwlib  # noqa: E402
import layout as LY  # noqa: E402

GROUP = "G5"
SRC = HERE / "src"


def _link_glue(L, workdir):
    # fwlib.link has no -I; zf_common.inc is found relative to the cwd.
    cwd = os.getcwd()
    os.chdir(SRC)
    try:
        bins, gs = fwlib.link(SRC / "merge_glue.S", L.glue_va, {"AFA_OG": LY.AFA_OG, "AFA_KEEP": LY.AFA_KEEP},
                              workdir=Path(workdir).resolve(), tag="merge_glue")
    finally:
        os.chdir(cwd)
    return bins["all"], gs


def apply_shared(img, L, syms: dict, workdir, build_id: int = 0) -> dict:
    assert L.glue_va is not None, "apply_shared is for the merged layout only"
    glue, gs = _link_glue(L, workdir)
    assert len(glue) == L.glue_size, (len(glue), L.glue_size)
    for n, v in (("og_afe", L.og_afe_va), ("r_get0", L.r_get0_va), ("r_get1", L.r_get1_va)):
        assert gs[n] == v, (n, hex(gs[n]), hex(v))
    assert L.glue_va + len(glue) <= LY.RAWQ_VA
    # inputs from other groups must sit where the plan puts them
    assert syms["cave_og_text_entry"] == LY.OG_CAVE_C_VA
    assert syms["aux_dispatch"] == L.p45_va
    assert syms["p5_jt3"] == L.p45_va + 0x30
    syms.update({k: v for k, v in gs.items() if k in ("og_afe", "r_get0", "r_get1")})

    img.patch(GROUP, "GLUE", L.glue_va, glue, bytes(len(glue)), "merge_glue.S: og_afe, r_get0/1")
    # Dual-base (video-logfix-r1): the legacy 328cf259 base enters via the
    # old Log3G10 cave (46c2fa17 = b 0x401E9800); the corrected dc312aff
    # base enters via c301log_text_hook (b 0x4019AD60).  Accept either
    # exact preimage; anything else fails closed in img.patch.
    _cur = img.cur(LY.HOOK_TEXT_RESOLVER, 4)
    _legacy = bytes.fromhex("46c2fa17")
    _expected = _cur if _cur in (_legacy, fwlib.enc_b(LY.HOOK_TEXT_RESOLVER, 0x4019AD60)) else _legacy
    img.patch(GROUP, "TEXT-HOOK", LY.HOOK_TEXT_RESOLVER, fwlib.enc_b(LY.HOOK_TEXT_RESOLVER, syms["cave_og_text_entry"]),
              _expected, "text resolver -> cave_og_text_entry (OG index @ 0x448D62E0, chain cave_rtext)")
    img.patch(GROUP, "AUX-HOOK", LY.HOOK_AUX, fwlib.enc_b(LY.HOOK_AUX, syms["aux_dispatch"]),
              fwlib.enc_b(LY.HOOK_AUX, LY.Z52_AUX_VA), "sensor aux -> aux_dispatch (was b z52 aux)")
    for va in LY.JT3_SLOTS:
        img.patch(GROUP, f"JT3-{va:#x}", va, struct.pack("<Q", syms["p5_jt3"]), struct.pack("<Q", LY.Z52_JT3_VA),
                  "sensor JT3 slot (mode 11/13) -> p5_jt3")
    return syms
