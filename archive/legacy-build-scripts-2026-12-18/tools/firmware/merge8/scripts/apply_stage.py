#!/usr/bin/env python3
"""Apply one merge8 stage delta patch list to an EG image.

Stage JSON: {stage, from_sha256, to_sha256, size, ranges:[{off, pre, post}]}
Body-only ranges (CRC trailer excluded); CRC-16/XMODEM resealed on apply.
Asserts input sha, every range preimage, and output sha. Stdlib only.
"""
import binascii, hashlib, json, sys

def sha(b): return hashlib.sha256(b).hexdigest()

def apply_stage(img, doc):
    assert sha(img) == doc["from_sha256"], f"{doc['stage']}: input sha {sha(img)} != {doc['from_sha256']}"
    assert len(img) == doc["size"]
    buf = bytearray(img)
    for r in doc["ranges"]:
        o = int(r["off"]); pre = bytes.fromhex(r["pre"]); post = bytes.fromhex(r["post"])
        assert len(pre) == len(post)
        assert bytes(buf[o:o+len(pre)]) == pre, f"{doc['stage']}: preimage mismatch at off {o:#x}"
        buf[o:o+len(post)] = post
    body = bytes(buf[:-2]); c = binascii.crc_hqx(body, 0)
    out = body + bytes([(c >> 8) & 0xFF, c & 0xFF])
    assert binascii.crc_hqx(out, 0) == 0
    assert sha(out) == doc["to_sha256"], f"{doc['stage']}: output sha {sha(out)} != {doc['to_sha256']}"
    return out
