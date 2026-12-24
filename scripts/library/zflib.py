"""Shared pieces of the Zf C3.01 mod library (stdlib only; find_copies/encode need numpy, maintainer side)."""
import binascii
import hashlib

EG_SIZE = 79144343
STOCK_EG_SHA = "0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8"
CODE_BASE, DATA_DELTA, DATA_OFFSET = 0x40160000, 0x9FE091000, 0x4777000
VERSION_OFFSETS = (0x14EAA8C, 0x4A9A5B2, 0x4B7A588)
STOCK_VERSION = "03.01.00"


def off(va):
    return va - CODE_BASE if va < 0xA0000000 else va - DATA_DELTA


def va(offset):
    return offset + CODE_BASE if offset < DATA_OFFSET else offset + DATA_DELTA


def require(ok, message):
    if not ok:
        raise ValueError(message)


def seal(buf):
    buf[-2:] = binascii.crc_hqx(bytes(buf[:-2]), 0).to_bytes(2, "big")
    require(binascii.crc_hqx(bytes(buf), 0) == 0, "CRC residue")


def apply_ops(stock, out, offset, ops, source=None):
    """Copies come from `source`, the complete EG, or from `stock` itself."""
    source = stock if source is None else source
    p = offset
    for op in ops:
        kind = op[0]
        if kind == "x":                      # same offset in a stock image or package
            mask = bytes.fromhex(op[1])
            n = len(mask)
            require(p >= 0 and p + n <= len(stock), 'delta outside input')
            out[p:p + n] = bytes(a ^ b for a, b in zip(stock[p:p + n], mask))
        elif kind == "c":                    # copy n bytes of the user's own firmware
            src, n = op[1], op[2]
            require(0 <= src and src + n <= len(source), 'copy outside input')
            out[p:p + n] = source[src:src + n]
        elif kind == "l":                    # literal
            data = bytes.fromhex(op[1])
            n = len(data)
            out[p:p + n] = data
        elif kind == "z":
            n = op[1]
            out[p:p + n] = bytes(n)
        elif kind == "k":                    # keep stock
            n = op[1]
        else:
            raise ValueError("unknown op " + kind)
        p += n
    return p - offset


def apply_feature(stock, out, feature, written):
    """Apply one feature; `written` (bytearray) marks bytes already owned so no two records overlap."""
    for where, length, old_sha, ops in feature["records"]:
        o = off(int(where, 16))
        require(0 <= o and o + length <= len(stock) - 2, f"{feature['id']} {where}: outside the image")
        require(hashlib.sha256(stock[o:o + length]).hexdigest()[:16] == old_sha,
                f"{feature['id']} {where}: stock bytes differ")
        require(written.find(1, o, o + length) < 0, f"{feature['id']} {where}: overlaps another record")
        written[o:o + length] = b"\x01" * length
        require(apply_ops(stock, out, o, ops) == length, f"{feature['id']} {where}: op length")


def set_version(stock, out, version):
    new = ("Ver." + version).encode()
    old = ("Ver." + STOCK_VERSION).encode()
    require(len(new) == len(old), "version must look like 03.01.03")
    for at in VERSION_OFFSETS:
        require(stock[at:at + len(old)] == old, "stock version string differs")
        out[at:at + len(new)] = new


# ---- maintainer side ----------------------------------------------------
W = 16


def _hashes(np, a, pos):
    lo, hi = np.zeros(len(pos), np.uint64), np.zeros(len(pos), np.uint64)
    for k in range(8):
        lo |= a[pos + k].astype(np.uint64) << np.uint64(8 * k)
        hi |= a[pos + 8 + k].astype(np.uint64) << np.uint64(8 * k)
    trivial = (lo == hi) & ((lo == 0) | (lo == 0xFFFFFFFFFFFFFFFF))
    return lo * np.uint64(0x9E3779B97F4A7C15) ^ hi * np.uint64(0xC2B2AE3D27D4EB4F), ~trivial


def find_copies(stock, ref, diff):
    """{target offset: stock offset} for every changed position whose next 16 bytes exist in stock."""
    import numpy as np
    idx = np.flatnonzero(diff)
    tpos = np.unique(np.concatenate([idx - k for k in range(0, 8)]))
    tpos = tpos[(tpos >= 0) & (tpos < len(ref) - W)]
    th, tn = _hashes(np, ref, tpos)
    spos = np.arange(0, len(stock) - W, 4, dtype=np.int64)
    sh, sn = _hashes(np, stock, spos)
    spos, sh = spos[sn], sh[sn]
    order = np.argsort(sh, kind="stable")
    sh, spos = sh[order], spos[order]
    j = np.searchsorted(sh, th)
    j[j == len(sh)] = 0
    hit = (sh[j] == th) & tn
    return dict(zip(tpos[hit].tolist(), spos[j[hit]].tolist()))


def encode(stock, ref, lo, hi, copies):
    """Ops that turn stock[lo:hi] into ref[lo:hi] without storing bytes that stock already holds."""
    ops, lit, stats, p = [], bytearray(), dict(copied=0, literal=0, zero=0), lo
    s_bytes, r_bytes = stock.data, ref.data

    def flush():
        if lit:
            ops.append(["l", lit.hex()])
            stats["literal"] += len(lit)
            lit.clear()

    while p < hi:
        same = 0
        while p + same < hi and stock[p + same] == ref[p + same]:
            same += 1
        if same >= 4:
            flush()
            ops.append(["k", same])
            p += same
            continue
        src = copies.get(p)
        if src is not None and p + W <= hi and s_bytes[src:src + W] == r_bytes[p:p + W]:
            n = W
            while p + n < hi and src + n < len(stock) and stock[src + n] == ref[p + n]:
                n += 1
            flush()
            ops.append(["c", src, n])
            stats["copied"] += n
            p += n
            continue
        zeros = 0
        while p + zeros < hi and ref[p + zeros] == 0:
            zeros += 1
        if zeros >= 8:
            flush()
            ops.append(["z", zeros])
            stats["zero"] += zeros
            p += zeros
            continue
        lit.append(int(ref[p]))
        p += 1
    flush()
    return ops, stats
