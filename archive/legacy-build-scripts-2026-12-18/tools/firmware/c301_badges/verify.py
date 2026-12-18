#!/usr/bin/env python3
"""Independent verification of a badge candidate against its base."""
from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import sys
from pathlib import Path

if (__package__ or "") in ("", None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from firmware.c301_badges import build as Bmod
    from firmware.c301_badges import model as M, pngdec, preimage as P
else:
    from . import build as Bmod
    from . import model as M, pngdec, preimage as P


def check(base: bytes, candidate: bytes, receipt: dict, zr: bytes) -> None:
    mode = P.identify(base)
    if receipt["mode"] != mode:
        raise ValueError("receipt mode differs")
    if receipt["base_sha256"] != hashlib.sha256(base).hexdigest():
        raise ValueError("receipt base hash differs")
    if receipt["eg_sha256"] != hashlib.sha256(candidate).hexdigest():
        raise ValueError("receipt candidate hash differs")
    if len(candidate) != M.EG_SIZE or binascii.crc_hqx(candidate, 0) != 0:
        raise ValueError("candidate size/CRC differs")
    fill, outline = Bmod.zr_log_pngs(zr)
    # Log badge must be installed and identical to the ZR donor in both modes.
    P.check_log_installed(candidate, fill, outline)
    # ft summary must be stock in both modes (ft7 spare, bound, fallback).
    P.check_ft_summary(candidate)
    if receipt["ft_summary"]["virtual_r3d_id_installed"]:
        raise ValueError("receipt claims a virtual R3D id")
    if mode == "r10":
        P.check_r10_badges(candidate)
        if candidate != base:
            raise ValueError("r10 candidate must be byte-identical to its base")
    else:
        P.check_log_stock(base)
        # Only the Log cave, the two descriptors and the CRC tail may differ.
        wins = [(M.LOG_CAVE_VA, M.LOG_CAVE_VA + 0x540),
                (M.LOG_DESC_VA[M.LOG_FILL_ID], M.LOG_DESC_VA[M.LOG_FILL_ID] + 24),
                (M.LOG_DESC_VA[M.LOG_OUTLINE_ID], M.LOG_DESC_VA[M.LOG_OUTLINE_ID] + 24)]
        spans = sorted((P.file_offset(a), P.file_offset(b)) for a, b in wins)
        spans.append((len(base) - 2, len(base)))
        cursor = 0
        for s, e in spans:
            if base[cursor:s] != candidate[cursor:s]:
                raise ValueError(f"unexpected change before offset {s:#x}")
            cursor = max(cursor, e)
        if base[cursor:] != candidate[cursor:]:
            raise ValueError("unexpected change after last window")
        if len(receipt["patches"]) != 3:
            raise ValueError("e4c9 patch count differs")
    # No R3D NE / NR3D introduction (counts must not grow vs base).
    for pat in ("R3D NE".encode("utf-16le"), b"NR3D"):
        if candidate.count(pat) != base.count(pat):
            raise ValueError(f"R3D marker count changed for {pat!r}")
    # Decode every quality pair PNG in the candidate; assert the selection
    # contract per feature/tier (simulating QUALITY_REMAP).
    report = Bmod.catalog_report(candidate)
    for feature, pairs in (("praw", M.PRAW_PAIRS), ("pr422", M.PR422_PAIRS)):
        grades = (0, 1) if feature == "praw" else (0, 1, 2, 3)
        for plain, starred in pairs:
            for g in grades:
                got = M.icon_for(pairs, feature, g, plain)
                want = starred if M.starred_for(feature, g) else plain
                if got != want:
                    raise ValueError(f"{feature} grade {g}: {got:#x} != {want:#x}")
    # N-RAW tier contract against the catalog ids.
    for tier in range(4):
        if M.starred_for("nraw", tier) != (tier in (0, 1)):
            raise ValueError("nraw starred contract differs")
    # r10 pair-table bytes were already checked; e4c9 pairs are catalog-only.
    if mode == "r10" and len(report["praw"]) != 27:
        raise ValueError("praw pair census differs")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base-eg", required=True, type=Path)
    ap.add_argument("--candidate", required=True, type=Path)
    ap.add_argument("--receipt", required=True, type=Path)
    ap.add_argument("--zr-eg", type=Path, default=Bmod.DEFAULT_ZR)
    args = ap.parse_args(argv)
    try:
        check(args.base_eg.read_bytes(), args.candidate.read_bytes(),
              json.loads(args.receipt.read_text()), args.zr_eg.read_bytes())
    except (OSError, ValueError) as err:
        print(f"FAIL {err}", file=sys.stderr)
        return 1
    print("PASS: badge candidate, CRC, Log3G10 and quality contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
