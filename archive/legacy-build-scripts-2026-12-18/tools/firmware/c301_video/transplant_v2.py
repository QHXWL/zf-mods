#!/usr/bin/env python3
"""Transplant a checked relocated video delta onto the exact Fenestra v2 EG."""
import argparse
import binascii
import hashlib
import json
from pathlib import Path

BASE_VA = 0x40160000
VIDEO_BASE = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-nraw-z52-log3g10-20261202/zf-nraw-z52-log3g10.eg.bin")
V2_EG = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin")
VIDEO_SHA = "c6f08a8ef296ad43e1b41c4b7b782c00bf7ef174193dad930a55bd1cd278c0f3"
V2_SHA = "e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def extents(base, candidate, gap=16):
    changed = [i for i, (a, b) in enumerate(zip(base[:-2], candidate[:-2])) if a != b]
    if not changed:
        return []
    runs = []
    start = previous = changed[0]
    for offset in changed[1:]:
        if offset - previous > gap + 1:
            runs.append((start, previous + 1))
            start = offset
        previous = offset
    runs.append((start, previous + 1))
    return runs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--relocated", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.output_dir.exists():
        raise ValueError("output directory already exists")
    base = VIDEO_BASE.read_bytes()
    v2 = V2_EG.read_bytes()
    relocated = args.relocated.read_bytes()
    source_receipt = json.loads(args.receipt.read_text())
    if sha(base) != VIDEO_SHA or sha(v2) != V2_SHA:
        raise ValueError("video-base or v2 identity mismatch")
    if len(base) != len(v2) or len(v2) != len(relocated):
        raise ValueError("EG size mismatch")
    if sha(relocated) != source_receipt["eg"]["sha256"] or not source_receipt["complete"]:
        raise ValueError("relocated EG does not match its complete receipt")
    if source_receipt.get("failures"):
        raise ValueError(f"relocated source checks failed: {source_receipt['failures']}")
    out = bytearray(v2)
    rows = []
    for start, end in extents(base, relocated):
        old = base[start:end]
        new = relocated[start:end]
        current = v2[start:end]
        va = BASE_VA + start
        if current != old:
            if va == 0x40338EE8 and end - start == 4:
                # The v2 text resolver successor differs from link81 by design.
                pass
            else:
                raise ValueError(f"v2 preimage differs at {va:#x}..{BASE_VA + end:#x}")
        out[start:end] = new
        groups = sorted({p["group"] for p in source_receipt["patches"]
                         if int(p["file_off"], 16) < end and int(p["file_off"], 16) + p["bytes"] > start})
        rows.append({"offset": start, "va": hex(va), "bytes": end - start,
                     "old_sha256": sha(current), "new_sha256": sha(new), "groups": groups})
    crc = binascii.crc_hqx(out[:-2], 0)
    out[-2:] = crc.to_bytes(2, "big")
    if binascii.crc_hqx(out, 0):
        raise ValueError("candidate CRC residue is nonzero")
    for start, end in extents(v2, bytes(out), gap=0):
        if not any(a <= start and end <= b for a, b in
                   [(r["offset"], r["offset"] + r["bytes"]) for r in rows] + [(len(out) - 2, len(out))]):
            raise ValueError(f"unattributed output change at {start:#x}")
    core_start, core_end = 0x401A0000 - BASE_VA, 0x401E7A18 - BASE_VA
    if out[core_start:core_end] != v2[core_start:core_end]:
        raise ValueError("Fenestra v2 core/adapters changed")
    args.output_dir.mkdir(parents=True)
    target = args.output_dir / "Z_f_0301.fenestra-v2-video-030102.research.eg"
    target.write_bytes(out)
    receipt = {
        "schema": "zf-c301-v2-video-transplant/v1",
        "status": "LOCAL_INTEGRITY_ONLY",
        "inputs": {
            "video_base": {"path": str(VIDEO_BASE), "sha256": VIDEO_SHA},
            "fenestra_v2": {"path": str(V2_EG), "sha256": V2_SHA},
            "relocated": {"path": str(args.relocated), "sha256": sha(relocated)},
            "relocated_receipt": {"path": str(args.receipt), "sha256": sha(args.receipt.read_bytes())},
        },
        "output": {"path": str(target), "bytes": len(out), "sha256": sha(out), "crc16": f"{crc:04x}"},
        "changed_extents": rows,
        "v2_core_preserved": True,
        "physical_camera_verified": False,
        "update_admission_verified": False,
    }
    (args.output_dir / "transplant.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt["output"], indent=2))


if __name__ == "__main__":
    main()
