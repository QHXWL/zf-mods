#!/usr/bin/env python3
"""Independent byte/structure verifier for the v2 video transplant."""
import argparse
import binascii
import hashlib
import json
from pathlib import Path

BASE_VA = 0x40160000
V2 = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin")
V2_SHA = "e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def branch_target(word, va):
    if word >> 26 not in (0x05, 0x25):
        return None
    imm = word & 0x03ffffff
    if imm & 0x02000000:
        imm -= 0x04000000
    return va + imm * 4


def verify(candidate_path, receipt_path):
    candidate = candidate_path.read_bytes()
    v2 = V2.read_bytes()
    receipt = json.loads(receipt_path.read_text())
    if sha(v2) != V2_SHA or len(candidate) != len(v2):
        raise ValueError("pinned v2 identity or candidate size mismatch")
    if sha(candidate) != receipt["output"]["sha256"] or binascii.crc_hqx(candidate, 0):
        raise ValueError("candidate hash or CRC mismatch")
    allowed = bytearray(len(candidate))
    for row in receipt["changed_extents"]:
        start, size = row["offset"], row["bytes"]
        end = start + size
        if sha(v2[start:end]) != row["old_sha256"] or sha(candidate[start:end]) != row["new_sha256"]:
            raise ValueError(f"extent identity mismatch at {start:#x}")
        allowed[start:end] = b"\1" * size
    for i, (before, after) in enumerate(zip(v2[:-2], candidate[:-2])):
        if before != after and not allowed[i]:
            raise ValueError(f"undeclared changed byte at {i:#x}")
    core = (0x401A0000 - BASE_VA, 0x401E7A18 - BASE_VA)
    if candidate[core[0]:core[1]] != v2[core[0]:core[1]]:
        raise ValueError("v2 core differs")
    import struct
    hdr_site = 0x40D24E50
    word = struct.unpack_from("<I", candidate, hdr_site - BASE_VA)[0]
    if branch_target(word, hdr_site) != 0x401EA7A0:
        raise ValueError("ProRes RAW pedestal hook is absent or misdirected")
    if candidate[0x40D2586C - BASE_VA:0x40D2588C - BASE_VA] == v2[0x40D2586C - BASE_VA:0x40D2588C - BASE_VA]:
        raise ValueError("buffer-full finalization patch is absent")
    if candidate.count(b"NR3D") != v2.count(b"NR3D"):
        raise ValueError("unexpected NR3D addition")
    if struct.pack("<Q", 0x401DE7D0) not in candidate:
        raise ValueError("v2 text-chain successor literal is absent")
    return {"status": "PASS", "candidate_sha256": sha(candidate),
            "changed_extents": len(receipt["changed_extents"]),
            "all_preserved_bytes_checked": True, "v2_core_preserved": True,
            "pedestal_hook_target": "0x401EA7A0", "buffer_full_finalization_present": True,
            "scope": "local static integrity; not recording, QEMU, admission, or flashing evidence"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.candidate, args.receipt), indent=2))


if __name__ == "__main__":
    main()
