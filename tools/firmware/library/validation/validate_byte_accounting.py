#!/usr/bin/env python3
"""Standalone Byte-Accounting, Single-Writer, Commutation & Package Seal Validator.

Independent validation suite for Nikon Zf (C 3.01) modded firmware builds.
Stdlib only; zero host-specific paths.
"""
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import sys

EG_SIZE = 79144343
STOCK_EG_SHA = "0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8"
CODE_BASE, DATA_DELTA, DATA_OFFSET = 0x40160000, 0x9FE091000, 0x4777000
VERSION_OFFSETS = (0x14EAA8C, 0x4A9A5B2, 0x4B7A588)
WLM_RAM_LO, WLM_RAM_HI = 0x412667A4, 0x41600000

PACKAGE_SHA = "bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6"
PACKAGE_SIZE, BODY_SIZE, BODY_OFFSET = 107820261, 107819653, 0x260
DIGEST_SLICE = slice(0x240, 0x254)
TAIL_SLICE = slice(0x254, 0x260)
LABEL_OFFSET = 0x70
EG_AT = 0x8E0D4

FORBIDDEN_FEATURE_IDS = {"20-dual-slot", "24-black-level", "p-focal"}
# HW5 item #10 restores `Focal length display` as a required Setup toggle, so it
# is no longer a discarded string; only the truly removed features stay banned.
FORBIDDEN_ASCII = (
    b"Secondary slot video",
    b"Proxy to slot 2",
)
FORBIDDEN_UTF16 = tuple(s.decode().encode("utf-16le") for s in FORBIDDEN_ASCII)


def off(va):
    return va - CODE_BASE if va < 0xA0000000 else va - DATA_DELTA


def _lcg_tail(digest):
    state, out = digest[0], bytearray()
    for index in range(32):
        state = (214013 * state + 2531011) & 0xFFFFFFFF
        if index >= 20:
            out.append((state >> 16) & 0xFF)
    return bytes(out)


def _apply_ops(stock, out, offset, ops):
    p = offset
    for op in ops:
        kind = op[0]
        if kind == "x":
            delta = bytes.fromhex(op[1])
            n = len(delta)
            out[p:p+n] = bytes(a ^ b for a, b in zip(stock[p:p+n], delta))
        elif kind == "c":
            src, n = op[1], op[2]
            out[p:p + n] = stock[src:src + n]
        elif kind == "l":
            data = bytes.fromhex(op[1])
            n = len(data)
            out[p:p + n] = data
        elif kind == "z":
            n = op[1]
            out[p:p + n] = bytes(n)
        elif kind == "k":
            n = op[1]
        else:
            raise AssertionError(f"unknown op {kind!r}")
        p += n
    return p - offset


def validate(stock, cand, library_dir=None, patches_json=None,
             package_path=None, stock_package_path=None, stream_path=None, k8_path=None):
    errors = []
    checks = []

    def check(cond, msg):
        if cond:
            checks.append(msg)
        else:
            errors.append(msg)

    check(len(stock) == EG_SIZE and hashlib.sha256(stock).hexdigest() == STOCK_EG_SHA,
          "stock EG size (79,144,343) and SHA-256 match C 3.01")
    check(len(cand) == EG_SIZE, f"candidate EG size == {EG_SIZE}")
    check(binascii.crc_hqx(cand, 0) == 0, "candidate EG CRC-16/XMODEM residue == 0")

    # Version strings
    vers = [cand[at:at + 12] for at in VERSION_OFFSETS]
    check(len(set(vers)) == 1 and vers[0][:10] == b"Ver.03.01." and vers[0][10:12].isdigit(),
          f"3 version strings coherent ({vers[0].decode('latin1', 'replace')})")
    ver_str = vers[0][4:12].decode("ascii", "replace")

    # .wlm user-module region untouched
    wlo, whi = off(WLM_RAM_LO), off(WLM_RAM_HI)
    check(cand[wlo:whi] == stock[wlo:whi],
          f"Fenestra .wlm user-module region [{WLM_RAM_LO:#x}, {WLM_RAM_HI:#x}) 0-diff vs stock")

    # Forbidden discarded strings absent from diff bytes
    for pat in FORBIDDEN_ASCII + FORBIDDEN_UTF16:
        if pat in cand and pat not in stock:
            errors.append(f"discarded feature string present in candidate: {pat!r}")
    if not any("discarded feature string" in e for e in errors):
        checks.append("zero discarded feature strings (Secondary slot video / Proxy to slot 2)")

    # Patches log single-writer check (when B-HWFIX4-r1 patches.json is supplied)
    if patches_json is not None:
        pdata = json.loads(Path(patches_json).read_text())
        lane_owner = {}
        cross_overlaps = []
        for idx, p in enumerate(pdata["patches"]):
            o = off(int(p["va"], 16))
            ln = p["len"]
            grp = p["group"]
            for b in range(o, o + ln):
                prev = lane_owner.get(b)
                if prev is not None and prev[0] != grp:
                    cross_overlaps.append((hex(b), prev, (grp, p["va"], p["why"])))
                    break
                lane_owner[b] = (grp, p["va"], idx)
        check(len(cross_overlaps) == 0,
              f"patches.json ({len(pdata['patches'])} patches): 0 cross-group overlapping writes")
        for co in cross_overlaps[:10]:
            errors.append(f"cross-group overlap: {co}")

    # Library bijection + forward/reverse commutation (when zf-mods library is supplied)
    if library_dir is not None:
        lib = Path(library_dir)
        index = json.loads((lib / "library.json").read_text())
        fids = [f["id"] for f in index["features"]]
        check(FORBIDDEN_FEATURE_IDS.isdisjoint(fids),
              f"library.json ({len(fids)} features): zero discarded feature IDs")

        owner = bytearray(EG_SIZE)
        fwd = bytearray(stock)
        overlap_cnt = 0
        rec_total = 0
        for entry in index["features"]:
            fpath = lib / "features" / f"{entry['id']}.json"
            raw = fpath.read_bytes()
            check(hashlib.sha256(raw).hexdigest() == entry["sha256"],
                  f"feature {entry['id']}.json SHA-256 matches library.json")
            feat = json.loads(raw)
            for where, length, old_sha, ops in feat["records"]:
                rec_total += 1
                o = off(int(where, 16))
                if not (0 <= o and o + length <= EG_SIZE - 2):
                    errors.append(f"{entry['id']} {where}: out of bounds")
                    continue
                if hashlib.sha256(stock[o:o + length]).hexdigest()[:16] != old_sha:
                    errors.append(f"{entry['id']} {where}: stock preimage SHA mismatch")
                if owner.find(1, o, o + length) >= 0:
                    overlap_cnt += 1
                    errors.append(f"{entry['id']} {where}: overlaps previously claimed bytes")
                owner[o:o + length] = b"\x01" * length
                if _apply_ops(stock, fwd, o, ops) != length:
                    errors.append(f"{entry['id']} {where}: decoded op length != {length}")

        ver_bytes = {at + k for at in VERSION_OFFSETS for k in range(12)}
        crc_bytes = {EG_SIZE - 2, EG_SIZE - 1}
        allowed_extra = ver_bytes | crc_bytes
        for at in VERSION_OFFSETS:
            if owner.find(1, at, at + 12) >= 0:
                errors.append(f"version offset {at:#x} claimed by a feature record")
            fwd[at:at + 12] = ("Ver." + ver_str).encode("ascii")
        fwd[-2:] = binascii.crc_hqx(bytes(fwd[:-2]), 0).to_bytes(2, "big")

        check(overlap_cnt == 0, f"library records ({rec_total}): 0 overlapping bytes across all features")
        check(bytes(fwd) == cand, "library forward build from pure stock reproduces candidate byte-for-byte")

        unattributed = [i for i in range(EG_SIZE)
                        if stock[i] != cand[i] and not owner[i] and i not in allowed_extra]
        check(len(unattributed) == 0,
              f"stock-vs-candidate diff bijection: 0 unattributed changed bytes (unattributed={len(unattributed)})")

        # Reverse order commutation
        rev = bytearray(stock)
        for entry in reversed(index["features"]):
            feat = json.loads((lib / "features" / f"{entry['id']}.json").read_text())
            for where, length, _old_sha, ops in feat["records"]:
                _apply_ops(stock, rev, off(int(where, 16)), ops)
        for at in VERSION_OFFSETS:
            rev[at:at + 12] = ("Ver." + ver_str).encode("ascii")
        rev[-2:] = binascii.crc_hqx(bytes(rev[:-2]), 0).to_bytes(2, "big")
        check(bytes(rev) == cand, "reverse feature application order commutes identically")

    # Outer Z_f_0301.bin package seal check
    if package_path is not None:
        assert stock_package_path and stream_path and k8_path, "package validation requires stock-package, stream, k8"
        spkg = Path(stock_package_path).read_bytes()
        mpkg = Path(package_path).read_bytes()
        stream = Path(stream_path).read_bytes()
        k8 = Path(k8_path).read_bytes()
        check(len(spkg) == PACKAGE_SIZE and hashlib.sha256(spkg).hexdigest() == PACKAGE_SHA,
              "stock Z_f_0301.bin identity verified")
        check(len(mpkg) == PACKAGE_SIZE, f"candidate Z_f_0301.bin size == {PACKAGE_SIZE}")
        check(mpkg[:DIGEST_SLICE.start] == spkg[:DIGEST_SLICE.start], "package header 0x000..0x240 preserved")
        n = BODY_SIZE
        body = (int.from_bytes(mpkg[BODY_OFFSET:], "little") ^
                int.from_bytes(stream[:n], "little")).to_bytes(n, "little")
        want_digest = hashlib.sha1(body + k8).digest()
        check(mpkg[DIGEST_SLICE] == want_digest, "package SHA-1(body || K8) digest matches 0x240..0x254")
        check(mpkg[TAIL_SLICE] == _lcg_tail(want_digest), "package 12-byte LCG tail matches 0x254..0x260")
        check(binascii.crc_hqx(body[:-14], 0) == 0 and body[-14:] == bytes(14),
              "decoded body CRC-16 residue == 0 and 14-byte zero trailer intact")
        want_label = f"eg2110_{ver_str.replace('.', '')}.bi".encode("ascii")
        check(body[LABEL_OFFSET:LABEL_OFFSET + 16] == want_label,
              f"decoded body directory label == {want_label.decode()}")
        check(body[EG_AT:EG_AT + EG_SIZE] == cand, "decoded body embeds exact candidate EG at 0x8E0D4")

    return checks, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stock-eg", type=Path, required=True)
    ap.add_argument("--candidate-eg", type=Path, required=True)
    ap.add_argument("--library", type=Path)
    ap.add_argument("--patches-json", type=Path)
    ap.add_argument("--package", type=Path)
    ap.add_argument("--stock-package", type=Path)
    ap.add_argument("--stream", type=Path)
    ap.add_argument("--k8", type=Path)
    a = ap.parse_args()
    checks, errors = validate(
        a.stock_eg.read_bytes(),
        a.candidate_eg.read_bytes(),
        library_dir=a.library,
        patches_json=a.patches_json,
        package_path=a.package,
        stock_package_path=a.stock_package,
        stream_path=a.stream,
        k8_path=a.k8,
    )
    for c in checks:
        print(f"  [PASS] {c}")
    for e in errors:
        print(f"  [FAIL] {e}")
    if errors:
        sys.exit(1)
    print(f"validate_byte_accounting: {len(checks)} checks PASSED")


if __name__ == "__main__":
    main()
