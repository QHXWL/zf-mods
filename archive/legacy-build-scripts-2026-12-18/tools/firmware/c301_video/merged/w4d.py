"""w4d.py: FW-W4d group of the merged Zf C3.01 build (briefs/FW-W4d-6k-og-labels.md; report tools/fw4d/REPORT.md).

apply_w4d(img, L)   GW4d (after GW4c, last group): N-RAW 6K 3:2 open-gate row labels.
  N-RAW 6K OG (zf-nraw6k m = 2) rides on the 6K 16:9 rows 0x300D..F, whose label tids 0x6009..0x600B (T7, all 9 words: row
  descriptors, i-menu pop-up banner rows 9..11, DISP [9..11]) resolve in the OG text link 0x401E9A40 to Nikon's 16:9 text
  "[FX] 6048x3402;  30p".  In m = 2 those rows must read the 6K 3:2 OG label instead.
  A  Data: the pre-T7 6K 3:2 OG strings (OG FIX7 text, byte-identical to fw4 ee8b0724 tids 0x6009..0x600B: 87 entries, 39
     distinct UTF-16LE strings, 2,028 B + NULs) as a new pool + a compact index {u32 va, u32 len}[29 lang][4] (k = 0..2 =
     30/25/24p, k = 3 zero) in the free tail of the FW-Q text pool (read-only XIP, ALLOW "FW-Q menu pool").
  B  Code (72 B in three free XIP scraps + 1 word): the FW-Q link's miss `b 0x401E9A40` (0x401E7F3C) enters a 4-word
     prefix placed directly in front of the OG link (falls through into it for every tid but 0x6009..0x600B).  For those
     three tids the alternative path reads ONE module-written .data word - the i-menu pop-up High row-9 icon word
     0xA0288E028, which zf-nraw6k (MW5, NRAW6K_OG_WORDS / w4c.NRAW6K_OG_WORDS) sets to 0x1607 exactly while m = 2 and to the
     fw4c default 0x160B otherwise / on STOP (image value 0x160B) - and, if it is 0x1607, serves the OG string from the new
     index through the OG link's own tail (0x401E9A6C: entry address, *x2 = va, *x3 = len, ret).  Any other value -> the
     OG link, i.e. exactly the fw4c chain.  No slot, no cell, no state byte, no ABI change; the firmware never reads the
     cell block; zf_slots.json / zfx_slots.h unchanged.
Every before-value is asserted against the image being built.
"""
from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "tools"), str(HERE)]
import fwlib                                           # noqa: E402
from fwlib import PatchError                           # noqa: E402

GROUP = "W4D"
EG_BASE = 0x40160000
OG_IMAGE = ROOT / "inputs/og-fix7/zf-nraw-opengate.eg.bin"        # donor of the 6K 3:2 OG strings (pre-T7 text)
OG_SHA = "75fd5d2acd0ce635bf30896e2308db4a2eb4b030e31c597266951752cec880be"
OG_IMAGE_IDX = 0x401FF400                              # OG text index in the OG FIX7 image (29 x 11 x {u32 va, u32 len})
OG_IDX = 0x448D62E0                                    # same index in the merged image (layout.MERGED.text_idx_va)
LANGS, OG_TIDS, K = 29, 11, 3                          # tids 0x6009..0x600B = k 0..2 (30p / 25p / 24p)
TID0 = 0x6009
STRIDE = 4                                             # new index entries per language (k 3 = zero pad, never read)

# ---- data placement (free tail of the FW-Q text pool 0x4296A9F4..0x4296BFE0; FW-Q pool ends 0x4296A9F4, fw_id at 0x4296BFE0)
QPOOL_END, FW_ID_VA = 0x4296A9F4, 0x4296BFE0
NEW_IDX = 0x4296AA00                                   # 29 x 4 x 8 = 928 B
NEW_IDX_SIZE = LANGS * STRIDE * 8
NEW_POOL = NEW_IDX + NEW_IDX_SIZE                      # 0x4296ADA0: 39 UTF-16LE strings + NUL each (2,106 B)

# ---- code
KEY_VA = 0xA0288E028                                   # .data VMA: i-menu pop-up High row 9 icon (+8 of the 24-B row at 0xA0288DF48 + 24*9)
KEY_OG, KEY_DEF = 0x1607, 0x160B                       # m = 2 value (6K OG osd64 H30) / fw4c image value (6K 16:9 osd64 H30)
FWQ_MISS = 0x401E7F3C                                  # FW-Q link (qm_text) miss: `b 0x401E9A40` -> `b PRE`
OG_LINK = 0x401E9A40                                   # OG text link (CAVE-C): tid 0x6009..0x6013 -> OG index, else slot 36
OG_TAIL = 0x401E9A6C                                   # add x10,x10,w8,uxtw#3; ldr w11/w12; *x2 = va; *x3 = len; ret
LIT_VA = 0x401E9A28                                    # 8 B: u64 KEY_VA (free: Log3G10 literal pool ends 0x401E9A28)
PRE_VA = 0x401E9A30                                    # 4 words, falls through into OG_LINK
ALT_VA = 0x401E9CD8                                    # 10 words (free 40 B: after C5-M2T 7x8-B map, before OG pool 1)
TAIL_VA = 0x401EA828                                   # 2 words (free 24 B after the Log3G10 trampoline, before CAVE-D)
SCRAPS = {LIT_VA: (0x401E9A28, 0x401E9A40), ALT_VA: (0x401E9CD8, 0x401E9D00), TAIL_VA: (0x401EA828, 0x401EA840)}

def _w(*ws) -> bytes:
    return struct.pack(f"<{len(ws)}I", *ws)


def _u(b: bytes) -> int:
    return struct.unpack("<I", b)[0]


# OG link bytes this group relies on (fw4c, asserted): entry .. ret; ALT jumps into the tail at OG_TAIL
OG_LINK_WORDS = [0x528C0128, 0x4B080028, 0x71002D1F, 0x54000202, 0x7100701F, 0x52800029, 0x1A899009, 0x5280016A,
                 0x1B0A2128, 0xD28C5C0A, 0xF2A891AA, 0x8B284D4A, 0xB940014B, 0xB940054C, 0xB4000042, 0xF900004B,
                 0xB4000043, 0xB900006C, 0xD65F03C0]   # 0x401E9A40..0x401E9A8C (fw4c disassembly, tools/fw4d/REPORT.md §2)
OG_LINK_MISS = 0x401E9A8C                              # b 0x401E7D80 (slot 36 ui.text veneer)


def _movz(rd, imm16, hw=0, x=True):
    return (0xD2800000 if x else 0x52800000) | (hw << 21) | ((imm16 & 0xFFFF) << 5) | rd


def _movk(rd, imm16, hw):
    return 0xF2800000 | (hw << 21) | ((imm16 & 0xFFFF) << 5) | rd


def _ldr_lit_x(va, lit, rt):
    d = lit - va
    assert d % 4 == 0 and -(1 << 20) <= d < (1 << 20)
    return 0x58000000 | (((d >> 2) & 0x7FFFF) << 5) | rt


def code_words() -> dict:
    """{va: (bytes, mnemonics)} of the three pieces (+ the literal)."""
    b = lambda frm, to: _u(fwlib.enc_b(frm, to))
    bc = lambda frm, to, c: _u(fwlib.enc_bcond(frm, to, c))
    pre = [_movz(8, TID0, x=False),                   # mov  w8, #0x6009
           0x4B080028,                                # sub  w8, w1, w8          k = tid - 0x6009
           0x71000D1F,                                # cmp  w8, #3
           bc(PRE_VA + 12, ALT_VA, "cc")]             # b.lo ALT                 k 0..2 -> alternative path; else fall into OG link
    assert PRE_VA + 4 * len(pre) == OG_LINK
    alt = [_ldr_lit_x(ALT_VA, LIT_VA, 10),            # ldr  x10, =0xA0288E028  (literal at LIT_VA)
           0xB940014A,                                # ldr  w10, [x10]          pop-up High row-9 icon word (module-written)
           _movz(11, KEY_OG, x=False),                # mov  w11, #0x1607
           0x6B0B015F,                                # cmp  w10, w11
           bc(ALT_VA + 16, OG_LINK, "ne"),            # b.ne OG link             not m = 2 -> fw4c chain
           0x7100701F,                                # cmp  w0, #0x1c
           0x1A9F9409,                                # csinc w9, w0, wzr, ls    lang > 28 -> 1 (as the OG link)
           0x0B090908,                                # add  w8, w8, w9, lsl #2  entry = lang * 4 + k
           _movz(10, NEW_IDX & 0xFFFF),               # mov  x10, #lo16(NEW_IDX)
           b(ALT_VA + 36, TAIL_VA)]                   # b    TAIL
    tail = [_movk(10, NEW_IDX >> 16, 1),              # movk x10, #hi16(NEW_IDX), lsl #16
            b(TAIL_VA + 4, OG_TAIL)]                  # b    OG link tail (add x10,x10,w8,uxtw#3; ldr va/len; store; ret)
    return {LIT_VA: (struct.pack("<Q", KEY_VA), None),
            PRE_VA: (_w(*pre), ["mov", "sub", "cmp", "b.lo"]),
            ALT_VA: (_w(*alt), ["ldr", "ldr", "mov", "cmp", "b.ne", "cmp", "csinc", "add", "mov", "b"]),
            TAIL_VA: (_w(*tail), ["movk", "b"])}


def og6k_strings(og: bytes | None = None) -> dict:
    """{(lang, k): UTF-16LE bytes} of the pre-T7 6K 3:2 OG labels from the OG FIX7 image (sha-pinned)."""
    og = OG_IMAGE.read_bytes() if og is None else og
    if hashlib.sha256(og).hexdigest() != OG_SHA:
        raise PatchError("W4D: OG FIX7 donor sha mismatch")
    rd = lambda va, n: og[va - EG_BASE:va - EG_BASE + n]
    out = {}
    for lang in range(LANGS):
        for k in range(K):
            va, ln = struct.unpack("<II", rd(OG_IMAGE_IDX + 8 * (lang * OG_TIDS + k), 8))
            s = rd(va, ln)
            t = s.decode("utf-16le")
            if "[FX 3:2]" not in t or "032" not in t or not t.endswith(("30p", "25p", "24p")[k]) or rd(va + ln, 2) != b"\0\0":
                raise PatchError(f"W4D: donor lang {lang} k {k}: unexpected {t!r}")
            out[(lang, k)] = s
    return out


def plan(strings: dict) -> dict:
    """pool (dedup, first-use order) + index bytes."""
    pool, at = bytearray(), {}
    for lang in range(LANGS):
        for k in range(K):
            s = strings[(lang, k)]
            if s not in at:
                at[s] = NEW_POOL + len(pool)
                pool += s + b"\0\0"
    idx = bytearray(NEW_IDX_SIZE)
    for lang in range(LANGS):
        for k in range(K):
            s = strings[(lang, k)]
            struct.pack_into("<II", idx, 8 * (lang * STRIDE + k), at[s], len(s))
    return {"pool": bytes(pool), "idx": bytes(idx), "distinct": len(at), "entries": LANGS * K,
            "text_bytes": sum(len(s) for s in at)}


def apply_w4d(img, L) -> dict:
    assert L.name == "merged" and L.text_idx_va == OG_IDX
    p = plan(og6k_strings())
    if (p["entries"], p["distinct"], p["text_bytes"]) != (87, 39, 2028):
        raise PatchError(f"W4D: string census {p['entries']}/{p['distinct']}/{p['text_bytes']} != 87/39/2028")
    end = NEW_POOL + len(p["pool"])
    if not (QPOOL_END <= NEW_IDX and end <= FW_ID_VA):
        raise PatchError(f"W4D: data {NEW_IDX:#x}..{end:#x} outside the free FW-Q pool tail")
    # the T7 entries of the merged OG index still point at the 16:9 text (unchanged here)
    for lang in range(LANGS):
        for k in range(K):
            va, ln = struct.unpack("<II", img.cur(OG_IDX + 8 * (lang * OG_TIDS + k), 8))
            t = img.cur(va, ln).decode("utf-16le")
            if "[FX]" not in t or "3:2" in t or not t.endswith(("30p", "25p", "24p")[k]):
                raise PatchError(f"W4D: OG index lang {lang} k {k} is not the T7 16:9 label")
    # OG link / FW-Q miss as expected
    if img.cur(OG_LINK, 4 * len(OG_LINK_WORDS)) != _w(*OG_LINK_WORDS):
        raise PatchError("W4D: OG link 0x401E9A40 bytes differ from fw4c")
    if img.cur(OG_LINK_MISS, 4) != fwlib.enc_b(OG_LINK_MISS, L.hk_va + 0x120):
        raise PatchError("W4D: OG link miss is not the relocated ui.text veneer")
    # ---- A: data
    img.patch(GROUP, "W4D-IDX", NEW_IDX, p["idx"], before=bytes(NEW_IDX_SIZE),
              desc=f"6K 3:2 OG label index {{u32 va, u32 len}}[29][{STRIDE}] (tid 0x6009..0x600B, k 3 zero)")
    img.patch(GROUP, "W4D-POOL", NEW_POOL, p["pool"], before=bytes(len(p["pool"])),
              desc=f"6K 3:2 OG label pool: {p['distinct']} UTF-16LE strings + NUL ({len(p['pool'])} B, OG FIX7 text)")
    # ---- B: code
    for va, (code, mn) in code_words().items():
        if mn is not None:
            got = [m for _, m, _ in fwlib.disasm_check(va, code)]
            if got != mn:
                raise PatchError(f"W4D: disasm at {va:#x} {got} != {mn}")
        img.patch(GROUP, f"W4D-CODE-{va:08X}", va, code, before=bytes(len(code)),
                  desc={LIT_VA: f"literal u64 {KEY_VA:#x} (pop-up High row-9 icon word)",
                        PRE_VA: "6K OG label prefix: tid 0x6009..0x600B -> ALT, else fall into the OG link",
                        ALT_VA: f"ALT: [0xA0288E028] == {KEY_OG:#x} (zf-nraw6k m=2) -> entry lang*4+k of {NEW_IDX:#x}, else OG link",
                        TAIL_VA: "ALT tail: movk hi16(NEW_IDX); b OG link tail 0x401E9A6C"}[va])
    img.amend(GROUP, "W4D-SITE-FWQ-MISS", FWQ_MISS, fwlib.enc_b(FWQ_MISS, PRE_VA), before=fwlib.enc_b(FWQ_MISS, OG_LINK),
              desc=f"FW-Q text link miss: b {OG_LINK:#x} -> b {PRE_VA:#x} (6K OG label prefix, falls through to the OG link)")
    return {"w4d_idx": NEW_IDX, "w4d_pool": NEW_POOL, "w4d_pre": PRE_VA, "w4d_alt": ALT_VA, "w4d_tail": TAIL_VA}


def allow(img) -> list:
    """G7 allow-list: every byte the W4d group writes."""
    return [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt if r["group"] == GROUP]
