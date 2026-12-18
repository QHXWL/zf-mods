#!/usr/bin/env python3
"""Regenerate stage delta patch lists between consecutive frozen EGs (numpy diff).

Provenance tool: the shipped patches/*.json were produced by this script.
Usage: gen_deltas.py <stage-name> <from.eg.bin> <to.eg.bin> <out.json>
Diff is over the body (CRC trailer excluded); gaps <=16 bytes merged into one range.
"""
import binascii, hashlib, json, os, sys
import numpy as np

def sha(b): return hashlib.sha256(b).hexdigest()

def main():
    name, a_path, b_path, out = sys.argv[1:5]
    A = open(a_path, "rb").read(); B = open(b_path, "rb").read()
    assert len(A) == len(B) and binascii.crc_hqx(A, 0) == 0 and binascii.crc_hqx(B, 0) == 0
    a = np.frombuffer(A[:-2], np.uint8); b = np.frombuffer(B[:-2], np.uint8)
    idx = np.flatnonzero(a != b)
    ranges = []
    if len(idx):
        breaks = np.flatnonzero(np.diff(idx) > 16)
        starts = np.concatenate([[0], breaks + 1]); ends = np.concatenate([breaks, [len(idx) - 1]])
        ranges = [(int(idx[s]), int(idx[e]) + 1) for s, e in zip(starts, ends)]
    doc = {"stage": name, "from_sha256": sha(A), "to_sha256": sha(B), "size": len(A),
           "note": "delta ranges over body (CRC trailer excluded, resealed on apply); gap<=16 merged",
           "ranges": [{"off": s, "pre": A[s:e].hex(), "post": B[s:e].hex()} for s, e in ranges]}
    json.dump(doc, open(out, "w"))
    print(name, "changed", len(idx), "ranges", len(ranges), "->", out)

if __name__ == "__main__":
    main()
