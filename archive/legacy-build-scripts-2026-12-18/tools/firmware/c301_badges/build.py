#!/usr/bin/env python3
"""Build the badge candidate for either supported base.

* e4c9 (standalone): install ZR Log3G10 PNGs at 0x401EE000 and repoint the
  stock N-LOG descriptors 0x0A7C/0x0A7D.  No code, no virtual id, ft7 and
  the ft-summary bound are left exactly as stock.
* r10 (55ad3598): verify-only.  The same repoint, the quality remapper and
  the 4K/6K artwork are already present; a compliant image is emitted
  byte-identical (CRC recomputed, unchanged).

Usage:
  python3 -m ...build --base-eg EG --zr-eg ZR_EG --out-dir DIR
Run as a script file directly (``python3 .../c301_badges/build.py``) also
works; imports fall back to a plain path insert.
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
    from firmware.c301_badges import model as M, pngdec, preimage as P
else:
    from . import model as M, pngdec, preimage as P

DEFAULT_ZR = Path("~/GitHub/zf-fw/projects/legacy-builds/analysis/zr200/eg2210_0200i0.b")


def zr_log_pngs(zr: bytes) -> tuple[bytes, bytes]:
    if hashlib.sha256(zr).hexdigest() != M.ZR_SHA256:
        raise ValueError("ZR donor EG sha256 differs")
    fill = P.png_of(zr, M.LOG_ZR_FILL_ID, M.ZR_PNG_TABLE)
    outline = P.png_of(zr, M.LOG_ZR_OUTLINE_ID, M.ZR_PNG_TABLE)
    if hashlib.sha256(fill).hexdigest() != M.LOG_FILL_SHA256:
        raise ValueError("ZR Log3G10 fill hash differs")
    if hashlib.sha256(outline).hexdigest() != M.LOG_OUTLINE_SHA256:
        raise ValueError("ZR Log3G10 outline hash differs")
    for png, dims in ((fill, (64, 32)), (outline, (68, 36))):
        w, h, _rows = pngdec.decode(png)
        if (w, h) != dims:
            raise ValueError(f"ZR Log PNG dims {(w, h)} != {dims}")
    return fill, outline


def catalog_report(image: bytes) -> dict:
    """Per-pair catalog facts (dims/hash) -- no assumption about the base."""
    out = {}
    for name, pairs in (("praw", M.PRAW_PAIRS), ("pr422", M.PR422_PAIRS)):
        rows = []
        for plain, starred in pairs:
            facts = []
            for icon_id in (plain, starred):
                png = P.png_of(image, icon_id)
                w, h, _r = pngdec.decode(png)
                facts.append({"id": hex(icon_id), "len": len(png), "px": f"{w}x{h}",
                              "sha256": hashlib.sha256(png).hexdigest()})
            if facts[0]["px"] != facts[1]["px"]:
                raise ValueError(f"{name} pair {plain:#x}/{starred:#x} dims differ")
            if facts[0]["sha256"] == facts[1]["sha256"]:
                raise ValueError(f"{name} pair {plain:#x}/{starred:#x} artwork identical")
            rows.append({"plain": facts[0], "starred": facts[1]})
        out[name] = rows
    return out


def build_image(base: bytes, zr: bytes) -> tuple[bytes, dict]:
    mode = P.identify(base)
    fill, outline = zr_log_pngs(zr)
    outline_va = M.LOG_CAVE_VA + ((len(fill) + 15) & ~15)
    patches: list[dict] = []

    def put(image: bytearray, va: int, payload: bytes, purpose: str) -> None:
        off = P.file_offset(va)
        before = bytes(image[off:off + len(payload)])
        image[off:off + len(payload)] = payload
        patches.append({"va": hex(va), "bytes": len(payload), "purpose": purpose,
                        "before_sha256": hashlib.sha256(before).hexdigest(),
                        "after_sha256": hashlib.sha256(payload).hexdigest()})

    image = bytearray(base)
    if mode == "e4c9":
        P.check_log_stock(base)
        cave = bytearray()
        cave += fill
        cave += bytes(outline_va - M.LOG_CAVE_VA - len(cave))
        cave += outline
        cave += bytes(((len(cave) + 15) & ~15) - len(cave))
        put(image, M.LOG_CAVE_VA, bytes(cave),
            "ZR 2.00 [Log3G10] PNGs 0x1B69 (64x32 fill) + 0x1B6A (68x36 outline)")
        for icon_id, ptr, png in ((M.LOG_FILL_ID, M.LOG_CAVE_VA, fill),
                                  (M.LOG_OUTLINE_ID, outline_va, outline)):
            d = P.descriptor(base, icon_id)
            new = struct.pack("<IIIIQ", 0x100, len(png), 0, 0, ptr)
            old = struct.pack("<IIIIQ", d["kind"], d["len"], d["z1"], d["z2"], d["ptr"])
            if len(new) != 24 or new[:4] != old[:4]:
                raise ValueError("descriptor rewrite shape differs")
            put(image, M.LOG_DESC_VA[icon_id], new,
                f"stock [{icon_id:#x}] [N-LOG] descriptor -> ZR [Log3G10] (stock-id reuse)")
    else:  # r10: verify-only, byte-identical output
        P.check_log_installed(base, fill, outline)
        P.check_r10_badges(base)

    image[-2:] = binascii.crc_hqx(memoryview(image)[:-2], 0).to_bytes(2, "big")
    candidate = bytes(image)
    if binascii.crc_hqx(candidate, 0) != 0:
        raise ValueError("candidate CRC residue nonzero")
    diff = 0
    for off in range(0, len(base), 1 << 20):
        chunk_a = base[off:off + (1 << 20)]
        chunk_b = candidate[off:off + (1 << 20)]
        if chunk_a != chunk_b:
            diff += sum(1 for a, b in zip(chunk_a, chunk_b) if a != b)
    receipt = {
        "kind": "c301-badges",
        "mode": mode,
        "base_sha256": hashlib.sha256(base).hexdigest(),
        "eg_sha256": hashlib.sha256(candidate).hexdigest(),
        "crc_residue": 0,
        "diff_bytes_vs_base": diff,
        "patches": patches,
        "zr_donor": {"sha256": M.ZR_SHA256,
                     "fill": {"zr_id": hex(M.LOG_ZR_FILL_ID), "len": len(fill),
                              "sha256": M.LOG_FILL_SHA256, "px": "64x32",
                              "desc_va": hex(M.ZR_PNG_TABLE + 24 * M.LOG_ZR_FILL_ID)},
                     "outline": {"zr_id": hex(M.LOG_ZR_OUTLINE_ID), "len": len(outline),
                                 "sha256": M.LOG_OUTLINE_SHA256, "px": "68x36",
                                 "desc_va": hex(M.ZR_PNG_TABLE + 24 * M.LOG_ZR_OUTLINE_ID)}},
        "log_badge": {
            "mechanism": "stock-id reuse (0x0A7C/0x0A7D descriptor repoint); no virtual id, no accessor hook",
            "cave_va": hex(M.LOG_CAVE_VA), "outline_va": hex(outline_va),
            "descriptors": {hex(k): hex(v) for k, v in M.LOG_DESC_VA.items()},
            "replaces": "stock [N-LOG] (0x0A7C 581B, 0x0A7D 809B in e4c9)",
            "never_r3d": True,
        },
        "ft_summary": {
            "consumer": "0x4057CFA4..0x4057CFD4 (prop 0x06000E07, w8=ft-1, cmp w8,#5 @0x4057CFAC, b.hi fallback 0x128D @0x4057CFCC)",
            "table_va": hex(M.FT_ICON_TABLE),
            "entries_ft1_ft6": [hex(x) for x in M.FT_ICON_ENTRIES],
            "entries_ft7_ft8": ["0x0", "0x0"],
            "bound_unchanged": "cmp w8,#5",
            "virtual_r3d_id_installed": False,
        },
        "quality": {
            "praw_pairs": len(M.PRAW_PAIRS), "pr422_pairs": len(M.PR422_PAIRS),
            "nraw_tiers": ["High*", "Fine*", "Normal", "Basic"],
            "praw": ["HQ*", "Standard"], "pr422": ["HQ*", "422*", "LT", "Proxy"],
            "remapper": ("r10: installed (0x408D5200 block, 6 hooks verified)"
                         if mode == "r10" else
                         "e4c9 standalone: NOT installed (qmenu grade carriers have no writer in this base); catalog pairs verified only"),
            "catalog": catalog_report(candidate),
        },
        "artwork_4k_6k": {
            "z52_4k_records": len(M.Z52_4K_MAP),
            "og_4k_slots": len(M.OG_4K_SLOTS), "og_6k32_slots": len(M.OG_6K32_SLOTS),
            "menu_6k169_slots": len(M.MENU_6K169_SLOTS),
            "note": "r10: already installed (see REPORT.md tables); e4c9 standalone: unchanged stock slots",
        },
        "evidence": {
            "log_badge": "statically proven: descriptor preimages, ZR hash equality, PNG decode; consumers listed in REPORT.md",
            "quality_remap": ("r10: pair tables + hooks byte-verified, selection simulated in verify.py"
                              if mode == "r10" else "catalog-only on e4c9; remap logic proven on r10 image"),
            "visual": "not proven without QEMU/hardware (see REPORT.md)",
        },
    }
    return candidate, receipt


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-eg", required=True, type=Path)
    ap.add_argument("--zr-eg", type=Path, default=DEFAULT_ZR)
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args(argv)
    try:
        base = args.base_eg.read_bytes()
        zr = args.zr_eg.read_bytes()
        candidate, receipt = build_image(base, zr)
        args.out_dir.mkdir(parents=True, exist_ok=False)
        (args.out_dir / "_obj").mkdir()
        fill, outline = zr_log_pngs(zr)
        (args.out_dir / "_obj" / "zr_log3g10_fill_64x32.png").write_bytes(fill)
        (args.out_dir / "_obj" / "zr_log3g10_outline_68x36.png").write_bytes(outline)
        name = f"zf-c301-badges-{receipt['mode']}.eg.bin"
        (args.out_dir / name).write_bytes(candidate)
        (args.out_dir / "build.receipt.json").write_text(
            json.dumps(receipt, indent=2) + "\n")
    except (OSError, ValueError) as err:
        print(f"badge build failed: {err}", file=sys.stderr)
        return 2
    print(f"{receipt['eg_sha256']}  {args.out_dir / name}  mode={receipt['mode']} diff={receipt['diff_bytes_vs_base']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
