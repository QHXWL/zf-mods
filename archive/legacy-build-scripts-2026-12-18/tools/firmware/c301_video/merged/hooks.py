"""hooks.py: slot table v2 of the merged Zf C3.01 firmware (HOOKS-PLAN §2, §3, §4.1-4.3; unit FW-A).

link_hooks(img, L, workdir)            before G4: links merged/src/hooks_v2.S at L.hk_va and returns its symbols
                                       (hk_rate_rows = veneer 1, hk_budget = veneer 2, hk_tail, okf_*, og_0045_g, hk_veneer_<i>).
apply_hooks(img, L, syms, workdir)     after G6: HK block, 86 site words (in place, bl stays bl / b stays b), the 4 classify
                                       words, og_r79 / og_0045 amends, slot table, cell block (asserted zero), state block v1.1.
Slot list and defaults: merged/slots.py. Every site word is asserted to call its slot's default before it is rewritten.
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
import slots as SL  # noqa: E402
import qmenu as QM  # noqa: E402

GROUP = "hooks"
SRC = HERE / "src"
STATE_MAGIC = 0x474D465A          # "ZFMG"
GRADE_VA = QM.GRADE_VA            # FW-Q: the menu grade byte (state block +0x25), not the stock zf-prores byte 0xA04D83FD0
# classify call points (§4.2): (va, word before, kind, stub symbol)
CLASSIFY = (
    (0x401EDEA4, "b900018d", "bl", "okf_sel"),
    (0x401EDF48, "b900020f", "bl", "okf_cls"),
    (0x401EDFE8, "b90002d3", "bl", "okf_rec"),
    (0x401EA758, "143563ff", "b", "okf_icls"),
)
OG0045_SITE, OG0045_BEFORE = 0x401EED30, bytes.fromhex("60010054")      # b.eq 0x401EED5C
OG0045_6K, OG0045_RESUME = 0x401EED5C, 0x410707E0
ICLS_EQ, ICLS_NE = 0x40F43754, 0x40F439C0
# og_r79 (FIX6R cave) words 0x401EF10C, 0x401EF114..0x401EF13C before the amend, and the slack word 0x401EF13C
R79_10C_BEFORE = bytes.fromhex("41010054")
R79_BEFORE = bytes.fromhex("3f190071e1000054" "09fc8bd28957a0f24901c0f2290140b9" "3f0d007140000054" "22c2141486c11414")
R79_SLACK = 0x401EF13C
DEFAULT_SYMS = {"nraw.rate_rows": "og_nraw_copy", "nraw.budget": "og_nraw_budget", "plan.aux": "aux_dispatch",
                "dq.pb_fit": "cave_pb_fit", "ui.text": "cave_rtext"}


def _link(L, workdir):
    assert L.hk_va is not None, "hooks are for the merged layout only"
    cwd = os.getcwd()
    os.chdir(SRC)               # zf_common.inc is found relative to the cwd
    try:
        bins, hs = fwlib.link(SRC / "hooks_v2.S", L.hk_va,
                              {"ICLS_EQ": ICLS_EQ, "ICLS_NE": ICLS_NE, "OG45_6K": OG0045_6K, "OG45_RESUME": OG0045_RESUME},
                              workdir=Path(workdir).resolve(), tag="hooks_v2")
    finally:
        os.chdir(cwd)
    blk = bins["all"]
    assert len(blk) == L.hk_size == SL.HK_SIZE, (len(blk), L.hk_size)
    for n, off in SL.HK_OFFS.items():
        assert hs[n] == L.hk_va + off, (n, hex(hs[n]), hex(L.hk_va + off))
    assert hs["hk_veneers"] == L.hk_va == SL.HK_BASE
    assert L.hk_rate_rows_va == SL.veneer_va("nraw.rate_rows") and L.hk_budget_va == SL.veneer_va("nraw.budget")
    return blk, hs


def link_hooks(img, L, workdir) -> dict:
    _, hs = _link(L, workdir)
    out = {k: v for k, v in hs.items() if k in SL.HK_OFFS or k == "hk_veneers"}
    out.update({"hk_rate_rows": L.hk_rate_rows_va, "hk_budget": L.hk_budget_va})
    out.update({f"hk_veneer_{i}": SL.veneer_va(i) for i in range(SL.HOOK_COUNT)})
    return out


def _decode(word: int, va: int):
    op = word >> 26
    if op not in (0x05, 0x25):
        return None, None
    off = word & 0x3FFFFFF
    if off & 0x2000000:
        off -= 0x4000000
    return ("bl" if op == 0x25 else "b"), va + off * 4


def _put(img, pid, va, new: bytes, before: bytes, desc):
    """patch() when the bytes are untouched so far, amend() when an earlier group wrote them."""
    off = va - img.base_va
    if all((off + i) in img.owner for i in range(len(new))):
        img.amend(GROUP, pid, va, new, before, desc)
    elif not any((off + i) in img.owner for i in range(len(new))):
        img.patch(GROUP, pid, va, new, before, desc)
    else:
        raise fwlib.PatchError(f"[{GROUP}/{pid}] {va:#x}: bytes partly owned")


def _state_block() -> bytes:
    b = struct.pack("<IHHIHBB QQ IIQQ II", STATE_MAGIC, SL.ABI_MAJOR, SL.ABI_MINOR, SL.FEATURES, SL.HOOK_COUNT, 8, 0,
                    SL.HOOKTAB_VMA, GRADE_VA, 0, 0, 0, 0, 0, SL.HOOKS_LIVE)
    assert len(b) == 64
    return b


def apply_hooks(img, L, syms: dict, workdir) -> dict:
    blk, hs = _link(L, workdir)
    assert (L.hooktab_vma, L.hooktab_lma, L.hooktab_size, L.cells_vma, L.cells_lma, L.state_vma, L.state_lma) == (
        SL.HOOKTAB_VMA, SL.HOOKTAB_LMA, SL.HOOKTAB_SIZE, SL.CELLS_VMA, SL.CELLS_LMA, SL.STATE_VMA, SL.STATE_LMA)
    img.patch(GROUP, "HK-BLOCK", L.hk_va, blk, bytes(len(blk)),
              "hooks_v2.S: veneers 0..41, hk_tail, hk_id, okf_id, okf_sel/cls/rec/icls, og_0045_g")
    rm = SL.by_name("rule.mux")                                  # FW-W4: the multiplexed default must already be in the image
    assert img.cur(SL.default_va(rm), 4) == bytes.fromhex("115d9052"), "rule_mux_def missing (group GW4 must run before G5b)"

    # ---- slot table (defaults) + cell block + pointer cells
    table = bytearray()
    for s in SL.SLOTS:
        d = SL.default_va(s)
        if isinstance(s.default, str):
            assert d == hs[s.default]
        sym = DEFAULT_SYMS.get(s.name)
        if sym in syms:
            assert syms[sym] == d, (s.name, sym, hex(syms[sym]), hex(d))
        assert d % 4 == 0
        table += struct.pack("<Q", d)
    img.patch(GROUP, "HOOKTAB", L.hooktab_lma, bytes(table), bytes(len(table)), f"slot table v2: {SL.HOOK_COUNT} defaults")
    assert not any(img.cur(L.cells_lma, SL.CELLS_SIZE)), "cell block is not zero"
    for n, vma, dflt in SL.POINTER_CELLS:
        have = struct.unpack("<Q", img.cur(vma - SL.DATA_DELTA, 8))[0]
        assert have == dflt, (n, hex(have), hex(dflt))

    # ---- slot 42/43 veneers (outside the HK block, same form: mov w16,#8*i ; b hk_tail)
    for i, va in SL.VENEER_EXTRA.items():
        img.patch(GROUP, f"HK-VENEER-{i}", va, struct.pack("<I", 0x52800010 | ((8 * i) << 5))
                  + fwlib.enc_b(va + 4, SL.hk_sym("hk_tail")), bytes(8), f"veneer of slot {i} ({SL.SLOTS[i].name})")

    # ---- 86 site words
    n_sites = 0
    for s, va, kind in SL.site_words():
        cur = img.cur(va, 4)
        new = fwlib.enc_b(va, s.veneer, link=(kind == "bl"))
        k, tgt = _decode(struct.unpack("<I", cur)[0], va)
        assert k == kind, (hex(va), s.name, k)
        if cur == new:                      # slots 1/2: G4 already links the veneer
            assert s.name in ("nraw.rate_rows", "nraw.budget"), (s.name, hex(va))
            assert (va - img.base_va) in img.owner
        else:
            assert tgt == SL.site_callee(s, va), (s.name, hex(va), hex(tgt), hex(SL.site_callee(s, va)))
            _put(img, f"SITE-{s.name}-{va:#x}", va, new, cur, f"{kind} -> veneer {s.index} ({s.name})")
        n_sites += 1
    assert n_sites == 89

    # ---- og.classify call points (§4.2)
    for va, before_hex, kind, sym in CLASSIFY:
        _put(img, f"CLASSIFY-{sym}", va, fwlib.enc_b(va, hs[sym], link=(kind == "bl")), bytes.fromhex(before_hex)[::-1],
             f"og.classify: {sym}")

    # ---- og_0045 (§4.3): size 6 writes 6048x4032 only for og_kind 6
    target = hs["og_0045_g"]
    if not -(1 << 20) <= target - OG0045_SITE < (1 << 20):
        target = next(va for va in range(0x401E7A18, 0x401E8000, 4)
                      if img.cur(va, 4) == bytes(4) and not any((va - img.base_va + i) in img.owner for i in range(4)))
        img.patch(GROUP, "OG0045-TRAMPOLINE", target, fwlib.enc_b(target, hs["og_0045_g"]), bytes(4),
                  "local v2-safe branch to relocated og_0045_g")
    _put(img, "OG0045-GATE", OG0045_SITE, fwlib.enc_bcond(OG0045_SITE, target, "eq"), OG0045_BEFORE,
         "og_0045 b.eq -> og_0045_g")

    # ---- og_r79 (§4.3): accept cfg+0x20 in {5,6}; cave 64 -> 68 B
    # 0x10C: b.ne fail (was 0x134) -> new fail word at 0x13C; 0x114..0x138 rewritten; slack word 0x13C = fail branch.
    fail, ok = 0x4071F9BC, 0x4071F750
    w = lambda x: struct.pack("<I", x)
    assert img.cur(0x401EF10C, 4) == R79_10C_BEFORE and img.cur(0x401EF114, 40) == R79_BEFORE[:40]
    assert img.cur(0x401EF13C, 4) == bytes(4)
    _put(img, "R79-NE", 0x401EF10C, fwlib.enc_bcond(0x401EF10C, R79_SLACK, "ne"), R79_10C_BEFORE, "og_r79: fail target moves +8")
    new = (w(0x51001529) + w(0x7100053F) + fwlib.enc_bcond(0x401EF11C, R79_SLACK, "hi")
           + R79_BEFORE[8:24]                                   # mov x9 / movk / movk / ldr w9,[x9]  (0x11C..0x128 -> 0x120..0x12C)
           + R79_BEFORE[24:28]                                  # cmp w9,#3 (-> 0x130)
           + fwlib.enc_bcond(0x401EF134, R79_SLACK, "ne")
           + R79_BEFORE[36:40])                                 # b ok (0x138, unchanged)
    assert len(new) == 40
    _put(img, "R79-ARM", 0x401EF114, new, R79_BEFORE[:40], "og_r79: cfg+0x20 in {5,6} (sub/cmp/b.hi), og_kind==3 test shifted +4")
    img.patch(GROUP, "R79-FAIL", R79_SLACK, fwlib.enc_b(R79_SLACK, fail), bytes(4), "og_r79: fail branch in the slack word")
    assert fwlib.enc_b(0x401EF138, ok) == R79_BEFORE[36:40]

    img.patch(GROUP, "STATE", L.state_lma, _state_block(), bytes(64), "state block v1.1 (HOOKS-PLAN §2.2)")
    return {k: v for k, v in hs.items() if k in SL.HK_OFFS}
