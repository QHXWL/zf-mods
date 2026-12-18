"""qmenu.py: GQ group of the merged Zf C3.01 build (FW-Q): ProRes 422 "Video quality" menu row (variant N) on Open Gate's row.

symbols(workdir)                      addresses of the codec entry points OG's cave P calls (qm_store, qm_hydrate); linked with
                                      dummy OG externs (code size does not depend on them).
apply_qmenu(img, L, syms, workdir)    after G4/G5/G6/G6b (needs OG's cave symbols in `syms`): code fragments, text pool,
                                      amends of the 3 OG site words + the shared text hook + the 4 tier-cave grade addresses.

Design and patch map: tools/fwq/REPORT.md.  Source: merged/src/qmenu.S.
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
sys.path.insert(0, str(HERE))
import fwlib  # noqa: E402
import layout as LY  # noqa: E402

GROUP = "Q"
SRC = HERE / "src" / "qmenu.S"

# vetted free fragments (zero in base and image; no branch / literal reference; checked by tools/fwq/scan_frag.py)
QP_VA, QP_END = 0x401EA470, 0x401EA530   # hole inside OG cave P (192 B freed by og_persist_store / og_persist_hydrate)
FRAGS = {".text": (0x401E7EBC, 0x401E8000), ".qf2": (0x401FFAD0, 0x401FFB40), ".qf3": (0x401FFD88, 0x401FFE00),
         ".qf4": (0x401FF444, 0x401FF480), ".qf5": (0x401EA7D4, 0x401EA800), ".qp": (QP_VA, QP_END),
         ".qr": (0x408D6000, 0x408D7000), ".qrd": (0x408D4900, 0x408D5000),
         ".native_rawq": (0x408D5000, 0x408D5200), ".badges": (0x408D5200, 0x408D6000)}
RAW_POOL_VA, RAW_POOL_END = FRAGS[".qrd"]
RAW_GRADE_VA = 0xA02BC5FE7
POOL_VA, POOL_END = 0x42968A00, 0x4296C000        # .rodata pad inside the VPU blob, zero in base / PR M / OG
POOL_IDX = POOL_VA + 0x20
LANGS, SLOTS = 29, 8
OG_TXT_TID = 0x600F                # OG "Video quality (N-RAW)" -> title; 0x6010..0x6013 -> option rows
FT_POOL_VA = 0x42966680            # tid 0x6014 pool: 29 x {u64 ptr, u32 len, u32 0}
FT_SUFFIX = ("", "LT", "Proxy")    # grade 1..3 (422, LT, Proxy)
# Row order is High/Fine/Normal/Basic = grade 0/1/2/3 = HQ/422/LT/Proxy.
# cave_quality_rows maps Fine to 0x6012 and Normal to 0x6011, so the text
# table must be indexed in that order: 0x6010 HQ, 0x6011 LT, 0x6012 422,
# 0x6013 Proxy.  The old tuple made Fine display LT while committing 422.
OPT_BY_TID = ("ProRes 422 HQ", "ProRes 422 LT", "ProRes 422", "ProRes 422 Proxy")   # tid 0x6010..0x6013
ROW_IIDS = (0x3031, 0x33AE, 0x3032, 0x33B3)       # grade 0..3 = OG row order (High, Fine, Normal, Basic)
CODES = (b"HQ\0\0", b"422\0", b"LT\0\0", b"PRXY")
GRADE_VA = 0xA02BC5FE5             # menu grade byte = state block +0x25 (byte 1 of the OG tier slot)
OLD_GRADE_VA = 0xA04D83FD0         # grade byte of the stock link81 zf-prores (no longer read by the encoder)
TIER_CAVE_VA, TIER_CAVE_SIZE = LY.TIER_CAVE_VA, LY.TIER_CAVE_SIZE
SITES = {"open": 0x40576834, "commit": 0x405768B0, "summary": 0x4057CD50}
SECTIONS = (".text", ".qf2", ".qf3", ".qf4", ".qf5", ".qr")


def _link(workdir, defs: dict):
    import os
    cwd, wd = os.getcwd(), Path(workdir).resolve() / "qmenu"
    os.chdir(HERE / "src")
    try:
        bins, s = fwlib.link(SRC, {k: v[0] for k, v in FRAGS.items()}, defs, {"QM_POOL": POOL_VA}, sections=SECTIONS,
                             workdir=wd, tag="qmenu")
    finally:
        os.chdir(cwd)
    for sec in SECTIONS:
        lo, hi = FRAGS[sec]
        assert lo + len(bins[sec]) <= hi, f"qmenu {sec}: {len(bins[sec])} B > {hi - lo}"
    assert s["qm_lit_ft"] % 8 == 0, hex(s["qm_lit_ft"])
    return bins, s


def symbols(workdir) -> dict:
    dummy = {k: LY.OG_CAVE_C_VA for k in ("CAVE_OG_TEXT", "CAVE_TIER_CURSOR", "CAVE_TIER_COMMIT", "CAVE_TIER_TEXT")}
    dummy.update(EXT_SNOR_SAVE=0x40FD920C, EXT_FIND_ROW=0x403B8358, EXT_SET_ROW_HIDDEN=0x403BAE00)
    _, s = _link(workdir, dummy)
    return {k: s[k] for k in ("qm_text_entry", "qm_decode", "qm_cursor", "qm_crc8", "qm_hydrate", "qm_commit",
                              "qm_summary", "qm_store")}


def build_pool(img) -> tuple[bytes, dict]:
    """tables (iids, codes) + 29 x 8 index + UTF-16LE strings.  Titles come from OG's tid 0x600F pool ("N-RAW" -> "ProRes"),
    file-type labels from the PR tid 0x6014 pool ("ProRes 422 HQ" -> 422 / LT / Proxy, Nikon's own separator kept)."""
    og_idx = LY.MERGED.text_idx_va
    head = struct.pack("<4I", *ROW_IIDS) + b"".join(CODES)
    idx_len = LANGS * SLOTS * 8
    pool = bytearray()

    def add(text: str):
        while len(pool) % 2:
            pool.append(0)
        va = POOL_IDX + idx_len + len(pool)
        enc = text.encode("utf-16le")
        pool.extend(enc + b"\0\0")
        return va, len(enc)

    opts = [add(t) for t in OPT_BY_TID]
    idx, samples = bytearray(), {}
    for lang in range(LANGS):
        va, ln = struct.unpack("<II", img.cur(og_idx + (lang * 11 + (OG_TXT_TID - 0x6009)) * 8, 8))
        src = img.cur(va, ln).decode("utf-16le")
        if "N-RAW" in src:
            title = src.replace("N-RAW", "ProRes")
        elif "RAW-N" in src:                        # Arabic (visual order)
            title = src.replace("RAW-N", "ProRes")
        else:
            raise fwlib.PatchError(f"qmenu lang {lang}: no N-RAW token in {src!r}")
        ptr, ln, _ = struct.unpack("<QII", img.cur(FT_POOL_VA + lang * 16, 16))
        ft = img.cur(ptr, ln).decode("utf-16le")
        mt = re.search(r"ProRes 422( ?)HQ", ft)
        if not mt:
            raise fwlib.PatchError(f"qmenu lang {lang}: file-type text {ft!r} has no 'ProRes 422 HQ'")
        sep = mt.group(1)
        fts = [ft[:mt.start()] + "ProRes 422" + (sep + suf if suf else "") + ft[mt.end():] for suf in FT_SUFFIX]
        if lang in (0, 1, 2, 10, 28):
            samples[lang] = [title, *fts]
        for e in (add(title), *opts, *[add(v) for v in fts]):
            idx += struct.pack("<II", *e)
    blob = head + bytes(idx) + bytes(pool)
    assert len(head) == 0x20 and POOL_VA + len(blob) <= POOL_END, len(blob)
    return blob, {"bytes": len(blob), "samples": samples}


def build_raw_pool(img) -> tuple[bytes, dict]:
    """Compact {u32 va, u16 len} entries: HQ, Standard, empty, then 29 localized titles."""
    entries = [None] * (3 + LANGS)
    pool = bytearray()
    dedup = {}

    def add(text: str):
        enc = text.encode("utf-16le")
        raw = enc + b"\0\0"
        if raw not in dedup:
            while len(pool) % 2:
                pool.append(0)
            dedup[raw] = (RAW_POOL_VA + 32 * 6 + len(pool), len(enc))
            pool.extend(raw)
        return dedup[raw]

    entries[0] = add("ProRes RAW HQ")
    entries[1] = add("ProRes RAW Standard")
    entries[2] = add("")
    og_idx = LY.MERGED.text_idx_va
    for lang in range(LANGS):
        va, ln = struct.unpack("<II", img.cur(og_idx + (lang * 11 + (OG_TXT_TID - 0x6009)) * 8, 8))
        src = img.cur(va, ln).decode("utf-16le")
        if "N-RAW" in src:
            title = src.replace("N-RAW", "ProRes RAW")
        elif "RAW-N" in src:
            title = src.replace("RAW-N", "ProRes RAW")
        else:
            raise fwlib.PatchError(f"RAW qmenu lang {lang}: no N-RAW token")
        entries[3 + lang] = add(title)
    blob = b"".join(struct.pack("<IH", va, ln) for va, ln in entries) + bytes(pool)
    if RAW_POOL_VA + len(blob) > RAW_POOL_END:
        raise fwlib.PatchError(f"RAW quality text pool {len(blob)} B exceeds its cave")
    return blob, {"bytes": len(blob), "unique_strings": len(dedup)}


def apply_qmenu(img, L, syms: dict, workdir) -> dict:
    assert L.name == "merged"
    defs = {"CAVE_OG_TEXT": syms["cave_og_text_entry"], "CAVE_TIER_CURSOR": syms["cave_tier_cursor"],
            "CAVE_TIER_COMMIT": syms["cave_tier_commit"], "CAVE_TIER_TEXT": syms["cave_tier_text"],
            "EXT_SNOR_SAVE": 0x40FD920C, "EXT_FIND_ROW": 0x403B8358, "EXT_SET_ROW_HIDDEN": 0x403BAE00}
    bins, s = _link(workdir, defs)
    assert syms["cave_og_text_entry"] == LY.OG_CAVE_C_VA
    assert FRAGS[".qr"][0] <= s["qm_store"] < FRAGS[".qr"][1], hex(s["qm_store"])
    for sec, b in bins.items():
        desc = f"qmenu.S {sec} ({len(b)} B of {FRAGS[sec][1] - FRAGS[sec][0]})"
        if sec == ".qp":       # the zero hole of OG's CAVE-P patch
            img.amend(GROUP, f"QM-CODE{sec}", FRAGS[sec][0], b, bytes(len(b)), desc)
        else:
            img.patch(GROUP, f"QM-CODE{sec}", FRAGS[sec][0], b, bytes(len(b)), desc)
    pool, meta = build_pool(img)
    img.patch(GROUP, "QM-POOL", POOL_VA, pool, bytes(len(pool)), f"ProRes menu tables + 29-language text pool ({len(pool)} B)")
    raw_pool, raw_meta = build_raw_pool(img)
    img.patch(GROUP, "QM-RAW-POOL", RAW_POOL_VA, raw_pool, bytes(len(raw_pool)),
              f"ProRes RAW native quality labels + 29 localized titles ({len(raw_pool)} B)")

    def amend_branch(pid, va, target, link, desc):
        img.amend(GROUP, pid, va, fwlib.enc_b(va, target, link=link), img.cur(va, 4), desc)

    amend_branch("QM-THOOK", LY.HOOK_TEXT_RESOLVER, s["qm_text_entry"], False, "text resolver -> qm_text_entry (falls through to cave_og_text_entry)")
    amend_branch("QM-OPEN", SITES["open"], s["qm_cursor"], True, "C4-OPEN: bl qm_cursor (ft 4: grade row; else OG cursor)")
    amend_branch("QM-COMMIT", SITES["commit"], s["qm_commit"], False, "C4-COMMIT: b qm_commit (ft 4: ProRes grade; else OG commit)")
    amend_branch("QM-SUM", SITES["summary"], s["qm_summary"], True, "C4-TEXT: bl qm_summary (ft 4: HQ/422/LT/PRXY; else OG text)")

    # the baked 422 tier cave reads the MENU grade byte, not the stock zf-prores byte (4 address words, 3 insns each)
    cave = img.cur(TIER_CAVE_VA, TIER_CAVE_SIZE)
    old = [0xD2800000 | (0x3FD0 << 5), 0xF2A00000 | (0x04D8 << 5), 0xF2C00000 | (0x000A << 5)]
    new = [0xD2800000 | ((GRADE_VA & 0xFFFF) << 5), 0xF2A00000 | (((GRADE_VA >> 16) & 0xFFFF) << 5),
           0xF2C00000 | (((GRADE_VA >> 32) & 0xFFFF) << 5)]
    n = 0
    for off in range(0, TIER_CAVE_SIZE - 11, 4):
        w = struct.unpack_from("<3I", cave, off)
        rd = w[0] & 0x1F
        if (w[0] & ~0x1F) == old[0] and (w[1] & ~0x1F) == old[1] and (w[2] & ~0x1F) == old[2] and (w[1] & 0x1F) == rd == (w[2] & 0x1F):
            va = TIER_CAVE_VA + off
            img.amend(GROUP, f"QM-GRADE-{va:08X}", va, struct.pack("<3I", new[0] | rd, new[1] | rd, new[2] | rd),
                      cave[off:off + 12], f"tier cave: grade byte {OLD_GRADE_VA:#x} -> menu grade {GRADE_VA:#x}")
            n += 1
    assert n == 4, n
    import badges as VB
    badge_syms = VB.apply_badges(img, L, workdir)
    free = {sec: FRAGS[sec][1] - FRAGS[sec][0] - len(b) for sec, b in bins.items()}
    return {"qm_free": free, **{k: v for k, v in s.items() if k.startswith("qm_")},
            "qm_pool": meta, "qm_raw_pool": raw_meta, **badge_syms}
