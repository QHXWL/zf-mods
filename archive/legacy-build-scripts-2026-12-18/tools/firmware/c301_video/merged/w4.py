"""w4.py: FW-W4 groups of the merged Zf C3.01 build (briefs/FW-W4-combined.md; report tools/fw4/REPORT.md).

apply_p1(img, L)            GP1 (after GQ, before G6c)  P1 3a: ProRes 422 HQ UHD 60/50p + FHD 120/100p rows shown (4 hide bl -> nop)
                            and the tiers build's ft=4 i-Menu / cycler / dial / DISP 9->5 compaction reverted to stock (32 PR2
                            patches, 1,342 B, research/P1-prores-modes.md §4.1, tools/p1/ft4_revert.json).
apply_t45(img, L, workdir)  GW4 (before G5b)  T4 + T5: slot 43 `rule.mux` default stub rule_mux_def @0x401FFFAC (the 3 site words,
                            veneer and table entry are written by hooks.apply_hooks), T5 3.19/3.20 size-deriver fallback
                            (merged/src/fw4_caves.S + 2 arm words).
Item 3b (ProRes RAW DX 60/50p) is DROPPED (user 2026-12-05).  0x40D2139C is not touched (item 4; G7 check w4_card_slow_0xad).
Every before-value is asserted against the image being built.
"""
from __future__ import annotations

import hashlib
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
sys.path.insert(0, str(HERE))
import fwlib  # noqa: E402
import slots as SL  # noqa: E402

GROUP_P1, GROUP_W4 = "P1", "W4"
NOP = bytes.fromhex("1f2003d5")
ROW_HIDE = 0x403BAE00                                  # set_row_hidden(list, idx, w2 hide)
P1_UNHIDE = {0x405761C0: 0x2F7B, 0x405761DC: 0x2F7C, 0x4057624C: 0x2F80, 0x40576268: 0x2F81}   # 422 UHD 60/50, FHD 120/100
FT4_N, FT4_BYTES = 32, 1342

SRC = HERE / "src" / "fw4_caves.S"
FRAGS = {".mux": (0x401FFFAC, 0x401FFFD4), ".t5a": (0x401FFFD4, 0x40200000), ".t5b": (0x401E911C, 0x401E9144)}
RULE_MUX_DEF = 0x401FFFAC
HRZ, PGET, DPOST = 0x40EA9D20, 0x403F6118, 0x40E9F354
SIZE_JT, SIZE_JT_LMA = 0xA02B3EBB8, 0xA02B3EBB8 - 0x9BDF31000
ARM_FT5, ARM_FT6 = 0x40E9F4A8, 0x40E9F4B0               # `mov w1,w5 ; b DPOST` (E54) / `mov w1,w6 ; b DPOST` (E53)
CARD_SLOW = (0x40D2139C, bytes.fromhex("a8158052"))     # mov w8,#0xad (base N-RAW build), user: keep


def _bl_target(word: int, va: int):
    if (word >> 26) not in (0x05, 0x25):
        return None
    o = word & 0x3FFFFFF
    return va + 4 * (o - 0x4000000 if o & 0x2000000 else o)


def _matches(rec_hex: str, data: bytes) -> bool:
    return rec_hex == (data.hex() if len(data) <= 64 else "sha256:" + hashlib.sha256(data).hexdigest())


# ---------------------------------------------------------------------------------------------------------------- P1
def apply_p1(img, L) -> dict:
    assert L.name == "merged"
    for va, row in P1_UNHIDE.items():
        w = struct.unpack("<I", img.cur(va, 4))[0]
        assert _bl_target(w, va) == ROW_HIDE and (w >> 26) == 0x25, (hex(va), hex(w))
        assert img.cur(va - 8, 4) == bytes.fromhex("e2030032"), (hex(va), "w2 != #1 (stock hide)")   # mov w2,#1 (orr)
        assert img.cur(va - 0x18, 4) == struct.pack("<I", 0x52800001 | (row << 5)), (hex(va), "row id")  # mov w1,#row
        img.patch(GROUP_P1, f"UNHIDE-{row:04X}", va, NOP, img.cur(va, 4),
                  f"ProRes 422 frame-size row {row:#06x}: nop explicit set_row_hidden (ft loop shows it for ft=4 only)")
    ft4 = [r for r in img.receipt if r["group"] == "PR2" and r["desc"].startswith("ft=4")]
    assert len(ft4) == FT4_N and sum(r["bytes"] for r in ft4) == FT4_BYTES, (len(ft4), sum(r["bytes"] for r in ft4))
    overlaps = {}
    for r in ft4:
        va, n = int(r["va"], 16), r["bytes"]
        off = va - img.base_va
        cur, stock = img.cur(va, n), img.orig[off:off + n]
        assert _matches(r["after"], cur), (r["id"], "image != tiers after")
        assert _matches(r["before"], stock), (r["id"], "base != tiers before (stock)")
        foreign = sorted({f"{g}/{p}" for i in range(off, off + n) for g, p in img.owner.get(i, []) if g != "PR2"})
        if foreign:
            overlaps[r["va"]] = foreign
        img.amend(GROUP_P1, f"FT4-REVERT-{r['id']}", va, stock, cur, f"revert tiers '{r['desc']}' -> stock 9 ProRes 422 modes")
    if overlaps:
        raise fwlib.PatchError(f"P1 ft4 revert overlaps other groups: {overlaps}")
    return {"p1_unhide": len(P1_UNHIDE), "p1_ft4_revert": len(ft4)}


# ---------------------------------------------------------------------------------------------------------------- T4/T5
def _link(workdir):
    cwd = os.getcwd()
    os.chdir(HERE / "src")                     # zf_common.inc is included relative to the cwd
    try:
        bins, s = fwlib.link(SRC, {k: v[0] for k, v in FRAGS.items()}, {"HRZ": HRZ, "PGET": PGET, "DPOST": DPOST},
                             sections=list(FRAGS), workdir=Path(workdir).resolve() / "fw4", tag="fw4_caves")
    finally:
        os.chdir(cwd)
    for sec, (lo, hi) in FRAGS.items():
        assert lo + len(bins[sec]) <= hi, (sec, len(bins[sec]), hi - lo)
    assert s["rule_mux_def"] == RULE_MUX_DEF
    return bins, s


def apply_t45(img, L, workdir) -> dict:
    assert L.name == "merged"
    bins, s = _link(workdir)
    # T4/T5 sites still call the stock callees (hooks.apply_hooks re-asserts and veneers them)
    for va, callee in ((0x40EB82E4, HRZ), (0x40EB8A64, HRZ), (0x403A8DD0, PGET)):
        w = struct.unpack("<I", img.cur(va, 4))[0]
        assert (w >> 26) == 0x25 and _bl_target(w, va) == callee, (hex(va), hex(w))
    # size-deriver jt: ft 5 / ft 6 arms, each `mov w1,wN ; b DPOST`
    jt = struct.unpack("<6Q", img.cur(SIZE_JT_LMA, 48))
    assert jt[4] == ARM_FT5 and jt[5] == ARM_FT6, [hex(x) for x in jt]
    assert img.cur(ARM_FT5, 4) == bytes.fromhex("e103052a") and img.cur(ARM_FT6, 4) == bytes.fromhex("e103062a")
    for sec, (lo, hi) in FRAGS.items():
        assert not any(img.cur(lo, hi - lo)), (sec, "fragment not zero")
        img.patch(GROUP_W4, f"CODE{sec}", lo, bins[sec], bytes(len(bins[sec])), f"fw4_caves.S {sec} ({len(bins[sec])} B of {hi - lo})")
    for arm, ent in ((ARM_FT5, s["t5_c5"]), (ARM_FT6, s["t5_c6"])):
        va = arm + 4
        before = fwlib.enc_b(va, DPOST)
        img.patch(GROUP_W4, f"T5-ARM-{arm:#x}", va, fwlib.enc_b(va, ent), before,
                  f"size deriver ft{5 if arm == ARM_FT5 else 6} arm: b {DPOST:#x} -> b {ent:#x} (T5 3.19/3.20 fallback)")
    assert img.cur(CARD_SLOW[0], 4) == CARD_SLOW[1], "0x40D2139C must stay mov w8,#0xad (item 4)"
    # item 5: firmware ID string (read-only XIP, tail of the FW-Q text-pool pad; must be zero and unowned here)
    img.patch(GROUP_W4, "FW-ID", SL.FW_ID_VA, SL.FW_ID_BYTES, bytes(len(SL.FW_ID_BYTES)), f"firmware ID '{SL.FW_ID_TEXT}' (32 B)")
    return {k: v for k, v in s.items() if k in ("rule_mux_def", "t5_c5", "t5_c6", "t5_chk", "t5_fb", "t5_out")}


def allow(img) -> list:
    """G7 allow-list: every byte the W4 groups write (P1 + W4 receipts)."""
    return [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt if r["group"] in (GROUP_P1, GROUP_W4)]
