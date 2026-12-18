"""w4b.py: FW-W4b groups of the merged Zf C3.01 build (briefs/FW-W4b-labels-playback.md; report tools/fw4b/REPORT.md).

apply_t7(img, L)      GT7 (after G6c): data only.  N-RAW 6K 16:9 rows 0x300D/E/F get Nikon's "[FX] 6048x3402; 30p/25p/24p"
                      (Z6III C2.01 tids 0x8C0..0x8C2, all 29 languages; research/T7-raw-labels.md Plan A, T7-sites.json):
                      - 9 label words 0x6016/17/18 -> 0x6009/0A/0B (row descriptors = rows group, i-menu banner rows + DISP
                        list = imenu group), all amends;
                      - the OG index rows 0x6009..0x600B (orphaned 6K 3:2 OG strings) keep their pointers; their 39 pooled
                        strings are rewritten in place (OG group bytes, zero-filled tail) and their 87 length words amended.
apply_play_stash(img, L)  GPB (after GQ): the ProRes playback stash byte (u8: bit7 = a demuxed ProRes 422 file's tier in bits
                      0..1, bit6 = last demuxed ProRes RAW file is aprn) moves from the dropped zf-prores .bss byte 0xA04D83FD1
                      to state block +0x26 = 0xA02BC5FE6, i.e. menu grade + 1.  The 422 PLAY cave's fallback
                      `ldurb w9,[x10,#-1]` (no file tier stashed) then reads the FW-Q menu grade 0xA02BC5FE5 - the stash/grade
                      pairing of the zf-prores design (grade = stash - 1).  5 address builds (2 in the PR2 tier cave, 3 in
                      the PR3 RAWQ cave), movz + movk-lsl16 words only; no new code.
Every before-value is asserted against the image being built.
"""
from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
sys.path.insert(0, str(HERE))
import fwlib  # noqa: E402
import layout as LY  # noqa: E402
import qmenu as QMN  # noqa: E402

GROUP_T7, GROUP_PB = "T7", "PB"
DD = 0x9BDF31000                                     # .data VMA - LMA

# ------------------------------------------------------------------------------------------------------------------ T7
Z63_EG = Path("~/GitHub/zf-fw/build/analysis/z63_201/eg2010_0201i0.bi")
Z63_SHA_PREFIX = "236bbd874e0942fd"
Z63_TXT_OFFS, Z63_TXT_STRS = 0x433AA358, 0x43A8A878  # Z6III per-language {offset table, string pool} pointer arrays
OG_IDX = 0x448D62E0                                  # OG text index: 29 x 11 x {u32 va, u32 len}, tid 0x6009..0x6013
LANGS, OG_TIDS = 29, 11
REMAP = {0x6016: 0x6009, 0x6017: 0x600A, 0x6018: 0x600B}
Z63_TID = {0x6009: 0x8C0, 0x600A: 0x8C1, 0x600B: 0x8C2}   # "[FX] 6048x3402;  30p / 25p / 24p"
RATE = {0x6009: "30p", 0x600A: "25p", 0x600B: "24p"}
BANNER6, DISP6 = 0xA0288D530 - DD, 0xA028B87A4 - DD     # i-menu ft6 banner rows (24 B, +8 tid) / DISP label list (LMA)
TID_WORDS = [(0x439E3990, 0x6016), (0x439E39BC, 0x6017), (0x439E39E8, 0x6018),            # Video-menu row descriptors +0
             (BANNER6 + 24 * 9 + 8, 0x6016), (BANNER6 + 24 * 10 + 8, 0x6017), (BANNER6 + 24 * 11 + 8, 0x6018),
             (DISP6 + 36, 0x6016), (DISP6 + 40, 0x6017), (DISP6 + 44, 0x6018)]


def _z63_txt(z63: bytes, lang: int, tid: int) -> str:
    rd = lambda va, n: z63[va - LY.EG_BASE:va - LY.EG_BASE + n]
    o = struct.unpack("<Q", rd(Z63_TXT_OFFS + 8 * lang, 8))[0]
    p = struct.unpack("<Q", rd(Z63_TXT_STRS + 8 * lang, 8))[0]
    a, b = struct.unpack("<II", rd(o + 4 * tid, 8))
    return rd(p + a, b - a).decode("utf-16le").rstrip("\0")


def t7_plan(img) -> dict:
    """The exact T7 data patch for the image being built (also used by tools/fw4b checks)."""
    z63 = Z63_EG.read_bytes()
    if not hashlib.sha256(z63).hexdigest().startswith(Z63_SHA_PREFIX):
        raise fwlib.PatchError("T7: Z6III donor sha mismatch")
    ent = []
    for lang in range(LANGS):
        for k in range(OG_TIDS):
            va, ln = struct.unpack("<II", img.cur(OG_IDX + 8 * (lang * OG_TIDS + k), 8))
            ent.append((lang, 0x6009 + k, va, ln))
    pool, lens = {}, []
    for lang, tid, va, ln in ent:
        if tid not in Z63_TID:
            continue
        old = img.cur(va, ln).decode("utf-16le")
        new = _z63_txt(z63, lang, Z63_TID[tid])
        assert "3:2" in old and RATE[tid] in old, (lang, hex(tid), old)
        assert "[FX]" in new and "3:2" not in new and new.endswith(RATE[tid]), (lang, hex(tid), new)
        assert len(new) <= len(old), (lang, hex(tid), old, new)
        assert img.cur(va + ln, 2) == b"\0\0", (lang, hex(tid), "pool string not NUL-terminated")
        # the slot belongs to this tid only: no other index entry starts in / overlaps [va, va+ln+2)
        for l2, t2, v2, n2 in ent:
            if (l2, t2) != (lang, tid) and v2 < va + ln + 2 and va < v2 + n2 + 2:
                assert (v2, n2, t2) == (va, ln, tid), (lang, hex(tid), "pool string shared with", l2, hex(t2))
        p = pool.setdefault(va, {"old": old, "new": new, "ln": ln, "tid": tid, "langs": []})
        assert (p["old"], p["new"], p["tid"]) == (old, new, tid)
        p["langs"].append(lang)
        e = OG_IDX + 8 * (lang * OG_TIDS + tid - 0x6009) + 4
        if 2 * len(new) != ln:
            lens.append((e, ln, 2 * len(new), lang, tid))
    return {"pool": pool, "lens": lens}


def apply_t7(img, L) -> dict:
    assert L.name == "merged"
    for va, old in TID_WORDS:
        img.amend(GROUP_T7, f"T7-TID-{va:#x}", va, struct.pack("<I", REMAP[old]), struct.pack("<I", old),
                  f"6K 16:9 N-RAW row label tid {old:#x} -> {REMAP[old]:#x} (OG index row, Nikon '[FX] 6048x3402' text)")
    plan = t7_plan(img)
    for va, p in sorted(plan["pool"].items()):
        before = img.cur(va, p["ln"] + 2)
        after = (p["new"] + "\0").encode("utf-16le")
        after += bytes(len(before) - len(after))
        img.amend(GROUP_T7, f"T7-STR-{va:#x}", va, after, before,
                  f"tid {p['tid']:#x} langs {p['langs']}: {p['old']!r} -> {p['new']!r} (Z6III {Z63_TID[p['tid']]:#x})")
    for e, ln, nl, lang, tid in plan["lens"]:
        img.amend(GROUP_T7, f"T7-LEN-{e:#x}", e, struct.pack("<I", nl), struct.pack("<I", ln),
                  f"OG idx len tid {tid:#x} lang {lang}: {ln} -> {nl}")
    assert len(plan["pool"]) == 39 and len(plan["lens"]) == 87, (len(plan["pool"]), len(plan["lens"]))
    return {"t7_tid_words": len(TID_WORDS), "t7_pool_strings": len(plan["pool"]), "t7_len_words": len(plan["lens"])}


# ------------------------------------------------------------------------------------------------------------------ PB
STASH_OLD = 0xA04D83FD1                              # zf-prores .bss playback_stash (grade byte 0xA04D83FD0 = stash - 1)
STASH_NEW = QMN.GRADE_VA + 1                         # 0xA02BC5FE6 = state block +0x26 (zero in the image, byte-only neighbours)
STATE_STASH_LMA = STASH_NEW - DD
# (va, reg, role): every address build of the old stash in the baked ProRes caves
STASH_SITES = {0x401FF524: (11, "422 parser: strb 0x80|tier"), 0x401FF584: (10, "422 PLAY label: ldrb stash, else ldurb [x10,#-1]"),
               0x401FFE74: (8, "RAW parse aprh: clear bit 6"), 0x401FFE90: (8, "RAW parse aprn: set bit 6"),
               0x401FFEC0: (11, "RAW PLAY label: tbnz bit 6")}
PLAY_FALLBACK = (0x401FF598, bytes.fromhex("49f15f38"))   # ldurb w9, [x10, #-1]
CAVES = ((LY.TIER_CAVE_VA, LY.TIER_CAVE_SIZE), (LY.RAWQ_VA, LY.RAWQ_SIZE))


def _mov3(rd: int, v: int) -> list[int]:
    return [0xD2800000 | ((v & 0xFFFF) << 5) | rd, 0xF2A00000 | (((v >> 16) & 0xFFFF) << 5) | rd,
            0xF2C00000 | (((v >> 32) & 0xFFFF) << 5) | rd]


def apply_play_stash(img, L) -> dict:
    assert L.name == "merged"
    assert STASH_NEW == 0xA02BC5FE6 and STASH_NEW - 1 == QMN.GRADE_VA
    assert img.cur(*PLAY_FALLBACK[:1], 4) == PLAY_FALLBACK[1], "PLAY cave fallback is not ldurb w9,[x10,#-1]"
    found = []
    for lo, n in CAVES:                              # scan: the 5 known builds and no other
        cave = img.cur(lo, n)
        for off in range(0, n - 11, 4):
            w = struct.unpack_from("<3I", cave, off)
            rd = w[0] & 0x1F
            if list(w) == _mov3(rd, STASH_OLD):
                found.append((lo + off, rd))
    assert sorted(found) == sorted((va, r) for va, (r, _) in STASH_SITES.items()), [(hex(a), r) for a, r in found]
    for va, (rd, role) in sorted(STASH_SITES.items()):
        old, new = _mov3(rd, STASH_OLD), _mov3(rd, STASH_NEW)
        assert old[2] == new[2]                      # bits 32..47 (0xA) unchanged: only movz + movk lsl16 differ
        img.amend(GROUP_PB, f"PB-STASH-{va:08X}", va, struct.pack("<2I", *new[:2]), struct.pack("<2I", *old[:2]),
                  f"{role}: stash {STASH_OLD:#x} -> state +0x26 {STASH_NEW:#x} (menu grade + 1)")
    return {"pb_stash_sites": len(STASH_SITES), "pb_stash_va": STASH_NEW}


def allow(img) -> list:
    """G7 allow-list: W4b bytes plus the live native RAW-quality hooks."""
    ranges = [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt
              if r["group"] in (GROUP_T7, GROUP_PB, "BADGE") or r["id"].startswith("RAWQ-NATIVE:")]
    return ranges
