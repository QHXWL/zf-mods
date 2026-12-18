#!/usr/bin/env python3
"""Generate the combined fenestra-base -> final delta (fast build path).

Usage: gen_combined.py <fenestra.eg.bin> <final.eg.bin> <out.json>
Numpy diff over the body (CRC trailer excluded); gaps <=16 bytes merged.
The combined delta is byte-equivalent to staging through every intermediate:
applying it to the fenestra base and resealing yields the final EG exactly.
"""
import binascii, hashlib, json, sys
import numpy as np

def sha(b): return hashlib.sha256(b).hexdigest()

def main():
    a_path, b_path, out = sys.argv[1:4]
    A = open(a_path, "rb").read(); B = open(b_path, "rb").read()
    assert len(A) == len(B) and binascii.crc_hqx(A, 0) == 0 and binascii.crc_hqx(B, 0) == 0
    a = np.frombuffer(A[:-2], np.uint8); b = np.frombuffer(B[:-2], np.uint8)
    idx = np.flatnonzero(a != b)
    ranges = []
    if len(idx):
        breaks = np.flatnonzero(np.diff(idx) > 16)
        starts = np.concatenate([[0], breaks + 1]); ends = np.concatenate([breaks, [len(idx) - 1]])
        ranges = [(int(idx[s]), int(idx[e]) + 1) for s, e in zip(starts, ends)]
    doc = {"stage": "fenestra-to-final-combined", "from_sha256": sha(A), "to_sha256": sha(B),
           "size": len(A), "changed_bytes": int(len(idx)),
           "note": "combined delta; equivalent to all staged deltas; CRC resealed on apply",
           "ranges": [{"off": s, "pre": A[s:e].hex(), "post": B[s:e].hex()} for s, e in ranges]}
    json.dump(doc, open(out, "w"))
    print("combined ranges", len(ranges), "changed", len(idx), "->", out)

if __name__ == "__main__":
    main()
