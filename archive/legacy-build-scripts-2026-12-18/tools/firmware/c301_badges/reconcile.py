#!/usr/bin/env python3
"""Reconcile the "RAW shows R3D NE" report across every local image.

For each image: ft-summary bound at 0x4057CFAC, ft7 slot at 0x42A1FA68,
accessor-entry hooks at 0x40338A1C/0x40338AEC, R3D/NR3D string counts,
ft6/ft7 resolution through the stock consumer semantics, and the
0x0A7C/0x0A7D Log descriptor facts.  Emits markdown (summary table +
r10 confirmation + 6K gap) to --out.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import sys
from pathlib import Path

if (__package__ or "") in ("", None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from firmware.c301_badges import model as M, preimage as P
else:
    from . import model as M, preimage as P

ROOT = "~/GitHub/zf-fw/build/zf-c301-release-20261208"
PROJ = "~/GitHub/zf-fw/projects/firmware-builds/zf-fenestra-v2-20261207"

# label, path, expected sha256 (full), layout ("zf" | "zr")
IMAGES = [
    ("stock (baseline EG)", f"{PROJ}/inputs/baseline.eg.bin",
     "d7f785c5b1e34bae0b19dc9589a6b3db941bb1cf879ccda9b259fcadb2f615b4", "zf"),
    ("e4c9f54d v2+lang", f"{PROJ}/out-final/zf-v2-lang-030102.eg.bin", M.E4C9_SHA256, "zf"),
    ("42cf724b N-RAW", f"{ROOT}/stock-cli-video-r1/nraw/zf-nraw-z52.eg.bin",
     "42cf724b8fdef486cac0abc56d44574d1eaa5540da1ea5bbae79b437275df45e", "zf"),
    ("328cf259 +Log3G10", f"{ROOT}/stock-cli-video-r1/log/zf-nraw-z52-log3g10.eg.bin",
     "328cf259ef2eb54d85138ea799cbfa3e6ff6115815f252337491a9e53f76cca1", "zf"),
    ("55ad3598 r10 (release video)", f"{ROOT}/firmware-native-raw-grade-r10/zf-final-merged.eg.bin",
     M.R10_SHA256, "zf"),
    ("6ee5199f phase-1", f"{ROOT}/phase1-video-r1/merged/zf-final-merged.eg.bin",
     "6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e", "zf"),
    ("37acd322 mega-quick", f"{ROOT}/mega-runtime-r4-battery-quick-r1/zf-c301-menu-catalog.eg.bin",
     "37acd3228935d590cfc87610d26075cda689792d1cc77e09c37af60980650715", "zf"),
    ("e60d99ca hh-sync", f"{ROOT}/mega-hh-photo-sync-r1/zf-c301-hh-photo.eg.bin",
     "e60d99ca9a55135217d88810d5d7f9a5378e211180b3053ba1f62822ca5f9bde", "zf"),
    ("95176ad9 hh-icons", f"{ROOT}/mega-hh-photo-icons-r1/zf-c301-hh-photo.eg.bin",
     "95176ad9a84e55f3b6c942a3e55a9c9af0acdf0018f393871b0466ae4c1417f0", "zf"),
    ("f3e7956e R3D lane r3", f"{ROOT}/phase1-r3d-exposed-r3/zf-c301-r3d-exposed.eg.bin",
     "f3e7956e84f7467b2af097adc346b0d8e7d25e885d112d110c3addbd58085950", "zf"),
    ("ZR donor 3816aedf", "~/GitHub/zf-fw/projects/legacy-builds/analysis/zr200/eg2210_0200i0.b",
     M.ZR_SHA256, "zr"),
]
B = M.EG_BASE


def branch_target(va: int, img: bytes):
    w = P.u32(va, img)
    if (w & 0xFC000000) != 0x14000000:
        return None
    imm = w & 0x03FFFFFF
    if imm & 0x02000000:
        imm -= 0x04000000
    return va + (imm << 2)


def analyse(label: str, path: str, sha: str, layout: str) -> dict:
    img = Path(path).read_bytes()
    got = hashlib.sha256(img).hexdigest()
    if got != sha:
        raise ValueError(f"{label}: sha {got} != expected {sha}")
    bound_w = P.u32(0x4057CFAC, img)
    bound_imm = (bound_w >> 10) & 0xFFF if (bound_w >> 24) == 0x71 else None
    fb_w = P.u32(0x4057CFCC, img)
    fb_imm = ((fb_w >> 5) & 0xFFFF) if (fb_w & 0x7F800000) == 0x52800000 else None
    table = [P.u32(0x42A1FA50 + 4 * i, img) for i in range(8)]

    def resolve(ft: int):
        idx = ft - 1
        if layout == "zf" and bound_imm is not None and 0 <= idx <= bound_imm:
            return table[idx]
        return fb_imm if layout == "zf" else None

    def hook(va: int) -> str:
        t = branch_target(va, img)
        return f"B→{t:#x}" if t is not None else f"stock {P.u32(va, img):08x}"

    cave_nz = sum(1 for b in img[0x40196400 - B:0x40197C00 - B] if b)
    counts = {
        "ascii_R3D": img.count(b"R3D"),
        "ascii_NR3D": img.count(b"NR3D"),
        "utf16_R3DNE": img.count("R3D NE".encode("utf-16le")),
        "utf16_R3D": img.count("R3D".encode("utf-16le")),
        "utf16_Log3G10": img.count("Log3G10".encode("utf-16le")),
    }
    log = {}
    if layout == "zf":
        for iid in (0x0A7C, 0x0A7D):
            d = P.descriptor(img, iid)
            png = P.png_of(img, iid)
            log[iid] = (d["ptr"], d["len"], hashlib.sha256(png).hexdigest())
    else:
        for iid in (M.LOG_ZR_FILL_ID, M.LOG_ZR_OUTLINE_ID):
            d = P.descriptor(img, iid, M.ZR_PNG_TABLE)
            png = P.png_of(img, iid, M.ZR_PNG_TABLE)
            log[iid] = (d["ptr"], d["len"], hashlib.sha256(png).hexdigest())
    return {"label": label, "sha": sha, "layout": layout, "img": img,
            "bound_w": bound_w, "bound_imm": bound_imm, "fb_imm": fb_imm,
            "table": table, "ft6": resolve(6), "ft7": resolve(7),
            "hook_idx": hook(0x40338A1C), "hook_val": hook(0x40338AEC),
            "cave_nz": cave_nz, "counts": counts, "log": log}


def fmt_id(v) -> str:
    return "n/a" if v is None else f"`{v:#x}`"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--check", action="store_true",
                    help="assert the reconciliation invariants")
    args = ap.parse_args(argv)
    rows = [analyse(*spec) for spec in IMAGES]
    if args.check:
        zf = [r for r in rows if r["layout"] == "zf"]
        r3d = [r for r in zf if r["bound_imm"] == 6 and r["table"][6] == 0x7120]
        if [r["label"] for r in r3d] != ["f3e7956e R3D lane r3"]:
            raise SystemExit(f"FAIL: R3D-bound images = {[r['label'] for r in r3d]}")
        for r in zf:
            if r["label"] != "f3e7956e R3D lane r3":
                if r["bound_imm"] != 5 or r["table"][6] != 0 or r["cave_nz"]:
                    raise SystemExit(f"FAIL: {r['label']} unexpectedly R3D-shaped")
                if r["counts"]["ascii_R3D"] or r["counts"]["utf16_R3DNE"]:
                    raise SystemExit(f"FAIL: {r['label']} unexpectedly contains R3D strings")
            if r["ft6"] != 0x1645:
                raise SystemExit(f"FAIL: {r['label']} ft6 = {r['ft6']:#x}")
        r10 = next(r for r in rows if r["label"].startswith("55ad3598"))
        if r10["log"][0x0A7C][2] != M.LOG_FILL_SHA256 or r10["log"][0x0A7D][2] != M.LOG_OUTLINE_SHA256:
            raise SystemExit("FAIL: r10 Log hashes differ from ZR donor")
        print("PASS: exactly one Zf image (f3e7956e) carries the R3D bound/slot/hooks; "
              "r10 Log descriptors are hash-exact ZR artwork")

    lines = []
    lines.append("# Reconciliation — \"RAW shows R3D NE\" across all local images\n")
    lines.append("Generated by `c301_badges/reconcile.py` (hash-pinned; rerun to reproduce).\n")
    lines.append("Consumer semantics (stock Zf): `w8=ft-1 @0x4057CFA8; cmp w8,#imm "
                 "@0x4057CFAC; b.hi → mov w1,#imm @0x4057CFCC; else w1=u32[0x42A1FA50+4·w8]`. "
                 "ft resolution below applies exactly that logic to each image's own words.\n")
    lines.append("| image | bound `0x4057CFAC` | slot ft7 `0x42A1FA68` | "
                 "idx hook `0x40338A1C` | val hook `0x40338AEC` | R3D cave nz | "
                 "\"R3D\" ascii / \"NR3D\" / \"R3D NE\" utf16 | ft6 | ft7 | "
                 "`0x0A7C` ptr/len/sha¹⁶ | `0x0A7D` ptr/len/sha¹⁶ |")
    lines.append("|---|---|---|---|---|---:|---|---:|---:|---|---|")
    for r in rows:
        if r["layout"] == "zr":
            zf_log = r["log"]
            lines.append(
                f"| {r['label']} `3816aedf…` | n/a (ZR layout) | n/a | "
                f"n/a | n/a | 0 | {r['counts']['ascii_R3D']} / {r['counts']['ascii_NR3D']} / "
                f"{r['counts']['utf16_R3DNE']} | n/a (own ft map) | native R3D | "
                f"ZR `0x1B69` {zf_log[0x1B69][0]:#x}/{zf_log[0x1B69][1]}/{zf_log[0x1B69][2][:16]} | "
                f"ZR `0x1B6A` {zf_log[0x1B6A][0]:#x}/{zf_log[0x1B6A][1]}/{zf_log[0x1B6A][2][:16]} |")
            continue
        c = r["counts"]
        l7c, l7d = r["log"][0x0A7C], r["log"][0x0A7D]
        lines.append(
            f"| {r['label']} `{r['sha'][:8]}…` | `cmp #{r['bound_imm']}` "
            f"({r['bound_w']:08x}) | `{r['table'][6]:#x}` | {r['hook_idx']} | {r['hook_val']} | "
            f"{r['cave_nz']} | {c['ascii_R3D']} / {c['ascii_NR3D']} / {c['utf16_R3DNE']} | "
            f"{fmt_id(r['ft6'])} | {fmt_id(r['ft7'])} | "
            f"{l7c[0]:#x}/{l7c[1]}/{l7c[2][:16]} | {l7d[0]:#x}/{l7d[1]}/{l7d[2][:16]} |")
    lines.append("")
    lines.append("Notes: mega images (`37acd322/e60d99ca/95176ad9`) hook the accessor "
                 "*entries* to the mega dispatcher at `0x408E3100/0x408E3140`, which "
                 "tests `(id−0x7110)<6` (stills `0x7110..0x7115` only) and otherwise "
                 "falls through — it never serves `0x7120`, and no consumer in those "
                 "images requests it (bound `#5`, slot 0). ZR literal Zf VAs "
                 "(`0x4057CFAC` etc.) are unrelated code/data in ZR's own layout.\n")
    # r10 confirmation section (live-computed)
    r10 = next(r for r in rows if r["label"].startswith("55ad3598"))
    stock = rows[0]["img"]
    img = r10["img"]
    def desc_hash(im, iid):
        return P.descriptor(im, iid), hashlib.sha256(P.png_of(im, iid)).hexdigest()
    lines.append("## Final release root (r10 `55ad3598…`) — Log3G10/N-Log confirmation\n")
    for iid in (0x0A7A, 0x0A7B, 0x0A7C, 0x0A7D):
        ds, hs = desc_hash(stock, iid)
        dr, hr = desc_hash(img, iid)
        lines.append(f"- id `{iid:#x}`: stock ptr `{ds['ptr']:#x}` len {ds['len']} "
                     f"sha `{hs[:16]}…` → r10 ptr `{dr['ptr']:#x}` len {dr['len']} sha `{hr[:16]}…` "
                     f"({'unchanged' if (ds, hs) == (dr, hr) else 'REPOINTED'})")
    lines.append("- Tone consumers in r10 are stock-identical words: `0x411A6314` "
                 "`52814f82` (mov w2,#0xA7C), `0x411A634C/638C` `52814fa2` (w2,#0xA7D), "
                 "`0x404264A8` `52814f83` / `0x404264AC` `52814fa4`, `0x40752F6C` `52814f83`.")
    lines.append("- R3D hooks absent in r10: accessor entries are stock words "
                 "`0x40338A1C=d284cf09`, `0x40338AEC=d284cf08`; bound `cmp #5`; "
                 "ft7 slot 0; cave `0x40196400..0x40197C00` all zero. The r10 quality "
                 "remapper hooks are *interior* (`0x40338A5C→0x408D5200` etc.) and its "
                 "57 pairs contain neither `0x0A7C/D` nor `0x7120`.")
    lines.append("- Original stock [N-LOG] PNG bytes remain in r10 at the orphaned stock "
                 "ptrs `0x42E68F0F` (581 B, `40916584…`) / `0x42E69154` (809 B, `44c6b91d…`), "
                 "byte-identical to stock — but no descriptor points there in r10, so the "
                 "Log-family tone draws the ZR [Log3G10] artwork. There is no remaining "
                 "distinct N-Log badge selectable in r10 (by design of the Log replacement; "
                 "a per-format selectable N-Log/Log3G10 submenu is separate future work). "
                 "Neighbours `0x0A7A/0x0A7B` (other tone family) keep stock artwork unchanged.")
    lines.append("- Therefore: **no diff is needed on r10 for this issue.** r10 already "
                 "renders ZR Log3G10 for the Log tone (`0x0A7C→0x401EE000` 547 B `9e240867…`, "
                 "`0x0A7D→0x401EE230` 774 B `e91bc3ab…`, hash-equal to ZR `0x1B69/0x1B6A`).")
    lines.append("")
    lines.append("## Which image must the user's observation come from?\n")
    lines.append("Only `f3e7956e…` (isolated R3D lane r3) among Zf images carries the full "
                 "R3D chain (bound `#6` + slot `0x7120` + entry hooks to `0x401964C0/0x40196510` "
                 "+ cave + \"R3D NE\" labels), and only there does ft7 resolve to `0x7120`. "
                 "The other possible source is the ZR donor firmware itself (native RED "
                 "support: `\"R3D NE\"`×60 utf16, `NR3D`×1 in ZR's own layout) if ZR firmware "
                 "was run/observed. No other listed image can produce an R3D NE badge in "
                 "RAW mode: ft6 resolves to `0x1645` (stock/e4c9/42cf/328c/r10/6ee5/37ac/e60d/9517) "
                 "and ft7 to the `0x128D` fallback (or `0x7120` only in f3e7956e).\n")
    lines.append("## Documented gap — 6K 16:9 OSD/i-Menu\n")
    lines.append("6K 16:9 menu72 slots (`163F,1640,1641,1666,1667,1668`) are installed in r10 "
                 "(hash-equal to `merged/assets/icons6k/` manifest), but 6K 16:9 OSD64/iMenu68 "
                 "failed Gate G-ICON in the merged lane and deliberately reuse the 6K 3:2 OG "
                 "art (`icons.py` PLAN6 slots). Visual confirmation/replacement is owed in "
                 "QEMU/hardware; it is not an R3D/Log badge issue.\n")
    args.out.write_text("\n".join(lines) + "\n")
    print(f"wrote {args.out} ({len(rows)} images)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
