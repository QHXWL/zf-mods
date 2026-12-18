#!/usr/bin/env python3
"""Star-suffix fix for the ProRes/N-RAW quality choice pages (r10 only).

Root cause (see STARFIX-REPORT.md): subpage 0x4D rows carry flags
``0x101000`` (bit0=0) and icon field ``0xFFFF``.  The alt renderer
(``0x403B2B50`` cell-type-4 gate at ``0x403B2CCC`` and builder
``0x403B1E70`` subtype zeroing at ``0x403B1FA8``) therefore never draws
an icon cell for these rows, and their label strings carry no star.
QEMU is faithful here: icon cells render on other page classes
(parent frame-size ``P★``, R3D badge, RAW-recording ON cell).

Stock choice-page stars are text, not icons: the stock RAW-recording
page label tid string is literally ``High efficiency<U+2605>`` vs
``High efficiency``.  This fix applies the same mechanism: starred-tier
labels gain a trailing U+2605; plain tiers are untouched.  New strings
are appended (deduped, 4-byte aligned) into the verified zero gap in
the fwlib-allowlisted qmenu pool allocation, and only the starred
index entries are repointed:

  * ProRes 422: qmenu pool slots 1 (HQ) and 3 (422), all 29 langs
  * ProRes RAW: rawq pool entry 0 (HQ)
  * N-RAW: OG text index tids 0x6010 (idx7, High) and 0x6012 (idx9, Fine)

Bases (exact SHA-256): r10 ``55ad3598…`` (slot2/3 swapped, corrected here),
fixed merged roots ``95cb3cbd…`` / ``a32741a2…`` (runtime-r5) and canonical
``2c956f74…`` (boot-stall fix, supersedes 95cb/a327; all carry the relabel
lane's corrected slot order; starfix then only adds ★).
CRC-16/XMODEM tail recomputed.
"""
from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import struct
import sys
from pathlib import Path

if (__package__ or "") in ("", None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from firmware.c301_badges import model as M, preimage as P
else:
    from . import model as M, preimage as P

STAR = "\u2605"
GAP_VA = 0x4296B5E0
GAP_END = 0x4296BFE0          # FW-ID string starts here in r10; untouched
QM_POOL = 0x42968A00
RAWQ_POOL = 0x408D4900
OG_IDX = 0x448D62E0
# qmenu slots by tid: 1=HQ(tid6010,g0), 2=(tid6011,Normal/g2 LT), 3=(tid6012,Fine/g1 422),
# 4=Proxy(tid6013,g3).  r10 holds slot2='ProRes 422'/slot3='ProRes 422 LT' (swapped vs
# encoder grades); 95cb/a327 (relabel lane adopted) hold slot2=LT/slot3=422 already.
# Starfix is generic: it reads the four texts live, interns the two starred variants,
# and repoints slot2 to the LT entry only if the base still has the swap.
SLOT_TEXT_SET = {"ProRes 422 HQ", "ProRes 422", "ProRes 422 LT", "ProRes 422 Proxy"}
EXPECT_RAW_HQ = "ProRes RAW HQ"
STARFIX_BASES = {
    M.R10_SHA256: "r10",
    "95cb3cbd08258bcf1a2df498f53822e422cffe11fca3ef996b4d4e8346ef78d3": "95cb",
    "a32741a2e82838efbcde82ec423292b5395c15162b24ebb49be18729c32cd1ad": "a327-runtime-r5",
    "2c956f741629436e7c28aba19b5292c4ecad8e24380313ea662bc67b04a39dbd": "2c956",
}


def identify_starfix(img: bytes) -> tuple[str, str]:
    if len(img) != M.EG_SIZE:
        raise ValueError(f"EG size {len(img)} != {M.EG_SIZE}")
    sha = hashlib.sha256(img).hexdigest()
    mode = STARFIX_BASES.get(sha)
    if mode is None:
        raise ValueError(f"unsupported starfix base sha256 {sha}")
    if binascii.crc_hqx(img, 0) != 0:
        raise ValueError("base CRC residue nonzero")
    return mode, sha


def starred(text: str) -> str:
    if STAR in text:
        raise ValueError(f"already starred: {text!r}")
    return text + STAR


def _str(img: bytes, va: int, ln: int) -> str:
    return P.read(va, ln, img).decode("utf-16le")


def collect(img: bytes):
    """Return (deduped starred strings in order, patch plan entries)."""
    seen: dict[str, str] = {}

    def intern(text: str) -> str:
        s = starred(text)
        seen.setdefault(s, s)
        return s

    plan = []  # (kind, key, source_text)
    # qmenu 422 slots 1..4: read live texts (all langs share each slot's string).
    slot_texts: dict[int, str] = {}
    slot_entries: dict[int, tuple[int, int]] = {}
    for slot in (1, 2, 3, 4):
        va, ln = struct.unpack("<II", P.read(QM_POOL + 0x20 + (1 * 8 + slot) * 8, 8, img))
        slot_texts[slot] = _str(img, va, ln)
        slot_entries[slot] = (va, ln)
        for lang in range(29):
            e = struct.unpack("<II", P.read(QM_POOL + 0x20 + (lang * 8 + slot) * 8, 8, img))
            if e != (va, ln):
                raise ValueError(f"qmenu slot{slot} lang{lang} entry is not shared")
    if set(slot_texts.values()) != SLOT_TEXT_SET:
        raise ValueError(f"qmenu slot texts differ: {slot_texts}")
    if slot_texts[1] != "ProRes 422 HQ" or slot_texts[4] != "ProRes 422 Proxy":
        raise ValueError(f"qmenu slot1/4 texts differ: {slot_texts}")
    swapped = slot_texts[2] == "ProRes 422"   # r10 order; corrected roots have LT at slot2
    lt_entry = slot_entries[3] if swapped else slot_entries[2]
    if _str(img, *lt_entry) != "ProRes 422 LT":
        raise ValueError("LT entry preimage differs")
    plan.append(("qm422-swapped", swapped, slot_texts))
    intern("ProRes 422 HQ")
    intern("ProRes 422")
    # rawq entry 0.
    va, ln = struct.unpack_from("<IH", P.read(RAWQ_POOL, 6, img), 0)
    if _str(img, va, ln) != EXPECT_RAW_HQ:
        raise ValueError("rawq entry0 text differs")
    plan.append(("rawq", 0, EXPECT_RAW_HQ))
    intern(EXPECT_RAW_HQ)
    # OG tids 6010 (idx7) / 6012 (idx9), per lang.
    og_texts: dict[tuple[int, int], str] = {}
    for lang in range(29):
        for tidx in (7, 9):
            va, ln = struct.unpack(
                "<II", P.read(OG_IDX + (lang * 11 + tidx) * 8, 8, img))
            text = _str(img, va, ln)
            og_texts[(lang, tidx)] = text
            intern(text)
    info = {"slot_texts": slot_texts, "slot_entries": slot_entries,
            "swapped": swapped, "lt_entry": lt_entry}
    return list(seen), plan, og_texts, info


def build_blob(strings: list[str], base_va: int = GAP_VA):
    blob = bytearray()
    vas: dict[str, tuple[int, int]] = {}
    for s in strings:
        while len(blob) % 4:
            blob.append(0)
        enc = s.encode("utf-16le")
        vas[s] = (base_va + len(blob), len(enc))
        blob += enc + b"\x00\x00"
    while len(blob) % 4:
        blob.append(0)
    return bytes(blob), vas


def build_image(base: bytes) -> tuple[bytes, dict]:
    mode, base_sha = identify_starfix(base)
    gap = P.read(GAP_VA, GAP_END - GAP_VA, base)
    if any(gap):
        raise ValueError("starfix gap is not zero")
    if P.read(0x4296BFE0, 7, base) != b"ZF-C301":
        raise ValueError("FW-ID marker after gap differs")
    strings, _plan, og_texts, info = collect(base)
    blob, vas = build_blob(strings)
    if len(blob) > GAP_END - GAP_VA:
        raise ValueError(f"starred blob {len(blob)} B exceeds gap {GAP_END - GAP_VA} B")

    image = bytearray(base)
    patches: list[dict] = []

    def put(va: int, payload: bytes, purpose: str) -> None:
        off = P.file_offset(va)
        before = bytes(image[off:off + len(payload)])
        image[off:off + len(payload)] = payload
        patches.append({"va": hex(va), "bytes": len(payload), "purpose": purpose,
                        "before_sha256": hashlib.sha256(before).hexdigest(),
                        "after_sha256": hashlib.sha256(payload).hexdigest()})

    put(GAP_VA, blob, "starred quality labels (deduped, ★-suffixed) in qmenu pool gap")

    def repoint_qm422(slot: int, starred_text: str) -> None:
        nva, nln = vas[starred_text]
        for lang in range(29):
            at = QM_POOL + 0x20 + (lang * 8 + slot) * 8
            put(at, struct.pack("<II", nva, nln),
                f"qmenu422 slot{slot} lang{lang} -> starred label")

    repoint_qm422(1, starred("ProRes 422 HQ"))
    repoint_qm422(3, starred("ProRes 422"))
    # slot2 (Normal/tid6011, grade2=LT): only if the base still has the r10 swap
    # (slot2='ProRes 422'); repoint to the existing LT entry.  Corrected roots
    # (95cb/a327, relabel lane adopted) already point slot2 at LT — no patch.
    if info["swapped"]:
        lt_va, lt_ln = info["lt_entry"]
        for lang in range(29):
            put(QM_POOL + 0x20 + (lang * 8 + 2) * 8, struct.pack("<II", lt_va, lt_ln),
                f"qmenu422 slot2 lang{lang} -> 'ProRes 422 LT' (label/grade swap correction)")

    nva, nln = vas[starred(EXPECT_RAW_HQ)]
    put(RAWQ_POOL, struct.pack("<IH", nva, nln), "rawq entry0 (ProRes RAW HQ) -> starred label")

    for (lang, tidx), text in sorted(og_texts.items()):
        nva, nln = vas[starred(text)]
        put(OG_IDX + (lang * 11 + tidx) * 8, struct.pack("<II", nva, nln),
            f"OG idx lang{lang} tidx{tidx} -> starred label")

    image[-2:] = binascii.crc_hqx(memoryview(image)[:-2], 0).to_bytes(2, "big")
    candidate = bytes(image)
    if binascii.crc_hqx(candidate, 0):
        raise ValueError("candidate CRC residue nonzero")
    diff = 0
    for off in range(0, len(base), 1 << 20):
        a, b = base[off:off + (1 << 20)], candidate[off:off + (1 << 20)]
        if a != b:
            diff += sum(1 for x, y in zip(a, b) if x != y)
    receipt = {
        "kind": "c301-badges-starfix",
        "mode": mode,
        "base_sha256": base_sha,
        "eg_sha256": hashlib.sha256(candidate).hexdigest(),
        "crc_residue": 0,
        "diff_bytes_vs_base": diff,
        "mechanism": "U+2605 suffix in starred-tier label strings (stock choice-page star mechanism); "
                     "no row-flag/icon-cell change (subpage 0x4D bit0=0 rows draw no icon cell). "
                     + ("Also corrects r10 qmenu422 slot2/slot3 label swap (Fine/grade1 must read "
                        "'ProRes 422', Normal/grade2 must read 'ProRes 422 LT')."
                        if info["swapped"] else
                        "Base already carries the relabel lane's corrected slot order; "
                        "starfix only adds ★ (no slot2/3 swap)."),
        "base_slot_texts": {str(k): v for k, v in info["slot_texts"].items()},
        "label_swap_corrected_here": bool(info["swapped"]),
        "gap": {"va": hex(GAP_VA), "end": hex(GAP_END), "blob_bytes": len(blob),
                "strings": len(strings)},
        "starred_labels": {s: {"va": hex(vas[s][0]), "len": vas[s][1]} for s in
                           [starred("ProRes 422 HQ"), starred("ProRes 422"),
                            starred(EXPECT_RAW_HQ)]},
        "og_starred_unique": sum(1 for s in strings
                                  if s.endswith(STAR) and s not in
                                  {starred("ProRes 422 HQ"), starred("ProRes 422"),
                                   starred(EXPECT_RAW_HQ)}),
        "patches": patches,
        "evidence": {
            "render_path": "subpage 0x4D alt renderer 0x403B2B50 cell-type-4 gate 0x403B2CCC "
                           "(row flag bit0=0 skips) + builder 0x403B1E70 subtype zeroing 0x403B1FA8; "
                           "see STARFIX-REPORT.md",
            "emulator": "faithful: icon cells render on parent/other page classes in the same runs",
            "visual": "not proven without QEMU/hardware (star glyph in this label font is proven "
                      "by stock RAW-recording page strings/screenshot)",
        },
    }
    return candidate, receipt


def verify(base: bytes, candidate: bytes, receipt: dict) -> None:
    if hashlib.sha256(candidate).hexdigest() != receipt["eg_sha256"]:
        raise ValueError("hash differs")
    if binascii.crc_hqx(candidate, 0):
        raise ValueError("CRC residue nonzero")
    strings, _p, og_texts, info = collect(base)
    blob, vas = build_blob(strings)
    if P.read(GAP_VA, len(blob), candidate) != blob:
        raise ValueError("starred blob differs")
    # starred entries decode to ★-suffixed expectations (slots 1/3 by grade)
    for slot, want in ((1, "ProRes 422 HQ"), (3, "ProRes 422")):
        va, ln = vas[starred(want)]
        for lang in range(29):
            at = QM_POOL + 0x20 + (lang * 8 + slot) * 8
            if struct.unpack("<II", P.read(at, 8, candidate)) != (va, ln):
                raise ValueError(f"qmenu slot{slot} lang{lang} not repointed")
    va, ln = vas[starred(EXPECT_RAW_HQ)]
    if struct.unpack_from("<IH", P.read(RAWQ_POOL, 6, candidate), 0) != (va, ln):
        raise ValueError("rawq entry0 not repointed")
    for (lang, tidx), text in og_texts.items():
        want = vas[starred(text)]
        got = struct.unpack("<II", P.read(OG_IDX + (lang * 11 + tidx) * 8, 8, candidate))
        if got != want:
            raise ValueError(f"OG lang{lang} tidx{tidx} not repointed")
    # slot2 must read LT in candidate (corrected here if base swapped, else unchanged);
    # slot4 (Proxy) untouched in all bases
    lt_va, lt_ln = info["lt_entry"]
    for lang in range(29):
        at2 = QM_POOL + 0x20 + (lang * 8 + 2) * 8
        if struct.unpack("<II", P.read(at2, 8, candidate)) != (lt_va, lt_ln):
            raise ValueError("slot2 LT text missing")
        at4 = QM_POOL + 0x20 + (lang * 8 + 4) * 8
        if P.read(at4, 8, candidate) != P.read(at4, 8, base):
            raise ValueError("plain 422 tier entry changed")
    entry1 = struct.unpack_from("<IH", P.read(RAWQ_POOL + 6, 6, candidate), 0)
    entry1b = struct.unpack_from("<IH", P.read(RAWQ_POOL + 6, 6, base), 0)
    if entry1 != entry1b:
        raise ValueError("rawq Standard entry changed")
    for tidx in (8, 10):
        for lang in range(29):
            at = OG_IDX + (lang * 11 + tidx) * 8
            if P.read(at, 8, candidate) != P.read(at, 8, base):
                raise ValueError("plain OG tier entry changed")
    # only allowed windows differ
    wins = [(GAP_VA, GAP_VA + len(blob))]
    for slot in ((1, 2, 3) if info["swapped"] else (1, 3)):
        for lang in range(29):
            at = QM_POOL + 0x20 + (lang * 8 + slot) * 8
            wins.append((at, at + 8))
    wins.append((RAWQ_POOL, RAWQ_POOL + 6))
    for lang in range(29):
        for tidx in (7, 9):
            at = OG_IDX + (lang * 11 + tidx) * 8
            wins.append((at, at + 8))
    spans = sorted((P.file_offset(a), P.file_offset(b)) for a, b in wins)
    spans.append((len(base) - 2, len(base)))
    cursor = 0
    for s, e in spans:
        if base[cursor:s] != candidate[cursor:s]:
            raise ValueError(f"unexpected change before offset {s:#x}")
        cursor = max(cursor, e)
    if base[cursor:] != candidate[cursor:]:
        raise ValueError("unexpected change after last window")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-eg", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--verify-only", type=Path, help="candidate EG to verify against base+receipt in out-dir")
    args = ap.parse_args(argv)
    try:
        base = args.base_eg.read_bytes()
        if args.verify_only:
            receipt = json.loads((args.out_dir / "build.receipt.json").read_text())
            verify(base, args.verify_only.read_bytes(), receipt)
            print("PASS: starfix candidate")
            return 0
        candidate, receipt = build_image(base)
        verify(base, candidate, receipt)
        args.out_dir.mkdir(parents=True, exist_ok=False)
        out_name = f"zf-c301-badges-starfix-{receipt['mode']}.eg.bin"
        (args.out_dir / out_name).write_bytes(candidate)
        (args.out_dir / "build.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    except (OSError, ValueError) as err:
        print(f"starfix failed: {err}", file=sys.stderr)
        return 2
    print(f"{receipt['eg_sha256']}  {args.out_dir / out_name}  diff={receipt['diff_bytes_vs_base']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
