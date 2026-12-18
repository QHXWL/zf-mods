#!/usr/bin/env python3
"""Build Zf C3.01 variant N = variant M + ProRes 422 quality (HQ / 422 / LT / Proxy) in the camera's own
"Video quality" row (row 0x3030, subpage 0x4D), with SNOR persistence.

Design: ../zf-prores-quality-menu-20261204/DESIGN.md (+ T1-trace.md). Mechanism ported from the Open Gate
Layer 1 build (build/zf-nraw-opengate-20261202, HW-verified); the row is shown only for file type 4.

Base input (read-only): variant-M/zf-nraw-log3g10-prores-raw-M.eg.bin (sha256 4d43b809...).
Output: variant-N/zf-nraw-log3g10-prores-raw-N.eg.bin + build_eg.receipt.json.
Text: tid 0x6016 "Video quality (ProRes)" per language from the Open Gate tid 0x600F pool ("N-RAW" -> "ProRes";
Arabic stores the token in visual order "RAW-N"), tids 0x6017..0x601A ProRes 422 HQ / 422 / LT / Proxy.
"""
from __future__ import annotations

import binascii
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("~/GitHub/zf-fw")
BASE = 0x40160000
EG_SIZE = 79144343
BASE_EG_PATH = HERE / "variant-M/zf-nraw-log3g10-prores-raw-M.eg.bin"
BASE_EG_SHA256 = "4d43b809a85aed756d3119aa7290ba6f538c9913b8c8d6a1a9a4d2939ce10cd1"
OG_EG_PATH = ROOT / "build/zf-nraw-opengate-20261202/zf-nraw-opengate.eg.bin"
OG_TXT_IDX = 0x401FF400            # Open Gate compact text index {u32 va, u32 len}, slot = lang*11 + (tid-0x6009)
TC = "/opt/homebrew/bin/aarch64-elf-"
TMP = HERE / "_obj"

QM_VA = 0x401E77A0                 # code cave, free in M and in the Open Gate image
QM_END = 0x401E8000
QM_TXT_VA = 0x42968A00             # .rodata text index + pool, free in M and in the Open Gate image
QM_TXT_END = 0x4296C000
TID_FIRST, TID_COUNT, TID_SLOTS, LANGS = 0x6016, 5, 8, 29
FT_POOL_VA = 0x42966680           # tid 0x6014 pool: 29 x {u64 ptr, u32 len, u32 0}
FT_SUFFIX = ("", "LT", "Proxy")     # grade 1..3; Nikon's own separator kept ("422 HQ", Korean "422HQ")
OPTIONS = ("ProRes 422 HQ", "ProRes 422", "ProRes 422 LT", "ProRes 422 Proxy")

EXT = {
    "EXT_HIDE_LIST": 0x403BAFF0,
    "EXT_PROP_GET": 0x403F6118,
    "EXT_FIND_ROW": 0x403B8358,
    "EXT_SET_ROW_HIDDEN": 0x403BAE00,
    "EXT_SNOR_SAVE": 0x40FD920C,
    "EXT_BOOT_REFRESH": 0x40FDD178,
    "EXT_REINIT_APPLY": 0x40FDD268,
    "QM_TXT_IDX": QM_TXT_VA,
}


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def b_enc(src: int, dst: int, link: bool = False) -> bytes:
    d = dst - src
    assert d % 4 == 0 and -0x8000000 <= d < 0x8000000
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | ((d >> 2) & 0x3FFFFFF))


def b_target(src: int, word: int) -> int:
    assert (word & 0x7C000000) == 0x14000000, hex(word)
    imm = word & 0x3FFFFFF
    if imm & 0x2000000:
        imm -= 0x4000000
    return src + imm * 4


def link_cave(defsyms: dict[str, int]) -> tuple[bytes, dict[str, int]]:
    TMP.mkdir(exist_ok=True)
    src = HERE / "qmenu_cave.S"
    o, elf, b = TMP / "qmenu.o", TMP / "qmenu.elf", TMP / "qmenu.bin"
    subprocess.run([TC + "as", "-I", str(HERE), f"--defsym=QM_TXT_IDX={QM_TXT_VA:#x}", "-o", str(o), str(src)], check=True)
    ld = [TC + "ld", f"-Ttext={QM_VA:#x}", "-e", "qm_text_entry"]
    ld += [f"--defsym={k}={v:#x}" for k, v in defsyms.items() if k != "QM_TXT_IDX"]
    subprocess.run(ld + ["-o", str(elf), str(o)], check=True)
    subprocess.run([TC + "objcopy", "-O", "binary", "-j", ".text", str(elf), str(b)], check=True)
    syms = {}
    for line in subprocess.check_output([TC + "nm", "-n", str(elf)], text=True).splitlines():
        p = line.split()
        if len(p) == 3:
            syms[p[2]] = int(p[0], 16)
    return b.read_bytes(), syms


def build_text(og: bytes, m: bytes) -> tuple[bytes, dict]:
    """Index (29 x 8 x 8 B: tids 0x6016..0x601A, then tid 0x6014 for grade 1..3) + UTF-16LE strings."""
    idx_len = LANGS * TID_SLOTS * 8
    pool = bytearray()
    entries = {}

    def add(text: str) -> tuple[int, int]:
        while len(pool) % 2:
            pool.append(0)
        va = QM_TXT_VA + idx_len + len(pool)
        enc = text.encode("utf-16le")
        pool.extend(enc + b"\0\0")
        return va, len(enc)

    opt = [add(t) for t in OPTIONS]
    samples = {}
    idx = bytearray()
    for lang in range(LANGS):
        va, ln = struct.unpack_from("<II", og, OG_TXT_IDX - BASE + (lang * 11 + (0x600F - 0x6009)) * 8)
        src = og[va - BASE: va - BASE + ln].decode("utf-16le")
        if "N-RAW" in src:
            title = src.replace("N-RAW", "ProRes")
        elif "RAW-N" in src:                       # Arabic (visual order)
            title = src.replace("RAW-N", "ProRes")
        else:
            raise ValueError(f"lang {lang}: no N-RAW token in {src!r}")
        t = add(title)
        ptr, ln, z = struct.unpack_from("<QII", m, FT_POOL_VA - BASE + lang * 16)
        ft = m[ptr - BASE: ptr - BASE + ln].decode("utf-16le")
        mt = re.search(r"ProRes 422( ?)HQ", ft)
        if not mt:
            raise ValueError(f"lang {lang}: tid 0x6014 text {ft!r} has no 'ProRes 422 HQ'")
        sep = mt.group(1)
        variants = [ft[:mt.start()] + "ProRes 422" + (sep + suf if suf else "") + ft[mt.end():] for suf in FT_SUFFIX]
        fts = [add(v) for v in variants]
        if lang in (0, 1, 2, 10, 28):
            samples[lang] = [title, *variants]
        for e in (t, *opt, *fts):
            idx += struct.pack("<II", *e)
    blob = bytes(idx) + bytes(pool)
    if QM_TXT_VA + len(blob) > QM_TXT_END:
        raise ValueError("text pool too large")
    entries.update(bytes=len(blob), index_bytes=idx_len, samples=samples)
    return blob, entries


def main() -> None:
    base = BASE_EG_PATH.read_bytes()
    if len(base) != EG_SIZE or sha256(base) != BASE_EG_SHA256 or binascii.crc_hqx(base, 0):
        raise ValueError("base EG (variant M) mismatch")
    og = OG_EG_PATH.read_bytes()
    image = bytearray(base)
    changes = []

    def cur(va: int, n: int) -> bytes:
        return bytes(image[va - BASE: va - BASE + n])

    def patch(pid: str, va: int, new: bytes, before: bytes | None, note: str) -> None:
        if before is not None and cur(va, len(before)) != before:
            raise ValueError(f"{pid}: preimage mismatch at {va:#x}: {cur(va, len(before)).hex()} != {before.hex()}")
        for c in changes:
            a, n = int(c["va"], 16), c["bytes"]
            if va < a + n and a < va + len(new):
                raise ValueError(f"{pid} overlaps {c['id']}")
        image[va - BASE: va - BASE + len(new)] = new
        changes.append({"id": pid, "va": hex(va), "bytes": len(new), "before": before.hex() if before else None,
                        "after": new.hex(), "note": note})

    # free-space checks (both images)
    for lo, hi in ((QM_VA, QM_END), (QM_TXT_VA, QM_TXT_END)):
        if cur(lo, hi - lo) != bytes(hi - lo) or og[lo - BASE: hi - BASE] != bytes(hi - lo):
            raise ValueError(f"region {lo:#x}..{hi:#x} not free in M and Open Gate")

    # text chain: new resolver first, then whatever M had at 0x40338EE8
    hook_word = struct.unpack("<I", cur(0x40338EE8, 4))[0]
    prev_text = b_target(0x40338EE8, hook_word)
    defs = dict(EXT, EXT_PREV_TEXT=prev_text)
    cave, syms = link_cave(defs)
    if QM_VA + len(cave) > QM_END or syms["qm_end"] > QM_END:
        raise ValueError(f"cave too large: {len(cave)} B")
    txt, txt_meta = build_text(og, bytes(image))

    patch("QM-CAVE", QM_VA, cave, bytes(len(cave)), f"ProRes quality-row cave ({len(cave)} B)")
    patch("QM-TEXT", QM_TXT_VA, txt, bytes(len(txt)), "tids 0x6016..0x601A + 0x6014 per grade, 29-language index + pool")
    patch("QM-THOOK", 0x40338EE8, b_enc(0x40338EE8, syms["qm_text_entry"]), struct.pack("<I", hook_word),
          f"text resolver -> qm_text_entry (falls through to {prev_text:#x})")
    patch("QM-VIS", 0x4057C9BC, b_enc(0x4057C9BC, syms["qm_vis"]), bytes.fromhex("8df9f817"),
          "hide-list tail b 0x403BAFF0 -> qm_vis (row 0x3030 shown iff file type 4)")
    patch("QM-L3030", 0x439E0814, struct.pack("<H", 0x6016), struct.pack("<H", 0x0404),
          "row 0x3030 label 0x0404 -> 0x6016 Video quality (ProRes)")
    patch("QM-HDR", 0x439E40FC, struct.pack("<H", 0x6016), struct.pack("<H", 0x0404),
          "subpage 0x4D title 0x0404 -> 0x6016")
    patch("QM-PGB", 0x44992870, struct.pack("<Q", syms["qm_rows"]), bytes.fromhex("c8419e4300000000"),
          "subpage rows -> qm_rows (4 x 44 B)")
    patch("QM-PGE", 0x44992878, struct.pack("<Q", syms["qm_events"]), bytes.fromhex("20429e4300000000"),
          "subpage per-row event tables -> qm_events")
    patch("QM-PGN", 0x44992880, struct.pack("<H", 4), struct.pack("<H", 2), "subpage row count 2 -> 4")
    patch("QM-OPEN", 0x40576834, b_enc(0x40576834, syms["qm_cursor"], link=True) + bytes.fromhex("1f2003d5") * 4,
          bytes.fromhex("280686521f0000710915881a1f0400711401891a"), "open: cursor iid from grade")
    patch("QM-COMMIT", 0x405768B0, b_enc(0x405768B0, syms["qm_commit"]), bytes.fromhex("49068652"),
          "commit: ProRes grade + settings word (no prop_set 0x05000E58)")
    patch("QM-SUM", 0x4057CD50, b_enc(0x4057CD50, syms["qm_summary"], link=True), bytes.fromhex("ff330039"),
          "parent summary: file type 4 -> HQ/422/LT/PRXY")
    patch("QM-BOOT", 0x40FD8A68, b_enc(0x40FD8A68, syms["qm_boot"], link=True), bytes.fromhex("c4110094"),
          "boot settings load -> hydrate grade from the settings word")
    patch("QM-REINIT", 0x40FD8EA4, b_enc(0x40FD8EA4, syms["qm_reinit"], link=True), bytes.fromhex("f1100094"),
          "full re-init -> re-hydrate grade")

    image[-2:] = binascii.crc_hqx(memoryview(image)[:-2], 0).to_bytes(2, "big")
    eg = bytes(image)
    if len(eg) != EG_SIZE or binascii.crc_hqx(eg, 0):
        raise ValueError("CRC failure")
    out_dir = HERE / "variant-N"
    out_dir.mkdir(exist_ok=True)
    out_eg = out_dir / "zf-nraw-log3g10-prores-raw-N.eg.bin"
    out_eg.write_bytes(eg)
    receipt = {
        "schema": "zf-c301-prores-qmenu-eg/v1",
        "variant": "N",
        "baseline_eg": {"path": str(BASE_EG_PATH), "sha256": BASE_EG_SHA256},
        "candidate_eg": {"path": str(out_eg), "bytes": len(eg), "sha256": sha256(eg)},
        "cave": {"va": hex(QM_VA), "bytes": len(cave),
                 "syms": {k: hex(v) for k, v in syms.items() if k.startswith("qm_")}},
        "text": {"va": hex(QM_TXT_VA), **txt_meta},
        "prev_text": hex(prev_text),
        "patches": changes,
    }
    (out_dir / "build_eg.receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"eg": receipt["candidate_eg"], "cave_bytes": len(cave), "text": txt_meta,
                      "patches": len(changes)}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
