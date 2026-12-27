#!/usr/bin/env python3
"""Keep Nikon's data out of the published mod files.

Mods repeat pieces of Nikon's tables at new places. This replaces every such piece by "copy N bytes from
address X of the user's own firmware". Afterwards no LONG bytes written out in the mod files are anywhere
in Nikon's firmware, unless they are all the same byte. sync-and-build-release.py runs it after each
export; a library that is already done does not change. Needs numpy:

    python3 app/scripts/strip-nikon-tables.py ORIGINAL_EG [CHECKOUT]
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
import zlib

MIN = 16            # shortest piece worth a copy
LONG = 32           # this much of Nikon's data is never written out
STOCK_EG_SHA256 = "0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def off(va: int) -> int:
    return va - 0x40160000 if va < 0xA0000000 else va - 0x9FE091000


def atomic_write_bytes(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        with tmp.open("wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise


def atomic_write_text(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
        raise


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock_eg", type=Path, help="Original Nikon Zf C 3.01 EG firmware image")
    parser.add_argument(
        "checkout",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="Checkout directory containing scripts/library (and optional app/embedded)",
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    import numpy as np

    stock_path = args.stock_eg.expanduser()
    ROOT = args.checkout.expanduser()
    STOCK = stock_path.read_bytes()
    if sha(STOCK) != STOCK_EG_SHA256:
        sys.exit("not Nikon's original C 3.01 EG")

    A = np.frombuffer(STOCK, np.uint8)

    def plain(b):
        return len(set(b)) < 5

    # index: every 8 bytes at 4-byte steps, sorted
    P = np.arange(0, len(A) - 8, 4, dtype=np.int64)
    W = np.frombuffer(STOCK, "<u4", len(A) // 4).astype(np.uint64)
    V = (W[:-1] | (W[1:] << np.uint64(32)))[:len(P)]
    order = np.argsort(V, kind="stable")
    V = V[order]
    P = P[order]

    def places(b8):
        v = np.uint64(int.from_bytes(b8, "little"))
        i = int(np.searchsorted(V, v))
        j = int(np.searchsorted(V, v, "right"))
        return P[i:min(j, i + 400)].tolist()

    def pieces(o, new):
        """[(rel,src,n)]: longest pieces of `new` that Nikon has elsewhere and not already at the same place."""
        old = STOCK[o:o + len(new)]
        out = []
        i = done = 0
        while i + MIN <= len(new):
            if new[i:i + MIN] == old[i:i + MIN] or plain(new[i:i + MIN]):
                i += 1
                continue
            best = (0, 0, 0)
            for s in places(new[i:i + 8]):
                if s + MIN > len(STOCK) - 2 or new[i:i + MIN] != STOCK[s:s + MIN]:
                    continue
                n = MIN
                while i + n < len(new) and s + n < len(STOCK) - 2 and new[i + n] == STOCK[s + n]:
                    n += 1
                b = 0
                while i - b > done and s - b > 0 and new[i - b - 1] == STOCK[s - b - 1]:
                    b += 1
                best = max(best, (n + b, i - b, s - b))
            n, at, s = best
            if n:
                out.append((at, s, n))
                i = done = at + n
            else:
                i += 1
        return out

    ZEROS = STOCK.index(bytes(4096))

    def rows(new, m, busy):
        """Rows of Nikon that the difference itself still shows: new bytes over zeros, or zeros over Nikon's bytes."""
        if len(m) < MIN:
            return
        v = np.ndarray(len(m) - 7, "<u8", bytes(m), strides=(1,))
        i = np.searchsorted(V, v)
        known = V[np.minimum(i, len(V) - 1)] == v
        end = 0
        for at in np.flatnonzero(known[:len(m) - MIN + 1]).tolist():
            row = bytes(m[at:at + MIN])
            if at < end or any(busy[at:at + MIN]) or len(set(row)) < 6:
                continue
            s = next((s for s in places(row[:8]) if s + MIN <= len(STOCK) - 2 and STOCK[s:s + MIN] == row), None)
            if s is None or new[at:at + MIN] not in (row, bytes(MIN)):
                continue
            if new[at:at + MIN] != row:
                s = ZEROS
            n = MIN
            while at + n < len(new) and s + n < len(STOCK) - 2 and not busy[at + n] and new[at + n] == STOCK[s + n]:
                n += 1
            end = at + n
            yield at, s, n

    def hashes(b):
        """One number for every LONG bytes of `b`."""
        v = np.ndarray(len(b) - 7, "<u8", b, strides=(1,))
        n = len(b) - LONG + 1
        h = v[:n].copy()
        for k in range(8, LONG, 8):
            h *= np.uint64(0x9E3779B97F4A7C15)
            h += v[k:k + n]
        return h

    S = hashes(STOCK)
    S.sort()      # LONG bytes from every address, not only every 4th

    def longest(b):
        """(src, n): the longest start of `b` that Nikon has."""
        n, src, top = 1, STOCK.find(b[:1], 0, len(STOCK) - 2), len(b)
        while n < top:
            mid = (n + top + 1) // 2
            s = STOCK.find(b[:mid], 0, len(STOCK) - 2)
            if s < 0:
                top = mid - 1
            else:
                n, src = mid, s
        return src, n

    def runs(new, m, busy):
        """Copies for what is left over: short or mostly empty rows, which the two searches above pass over."""
        for gap in re.finditer(rb"\0{%d,}" % LONG, bytes(busy)):
            a = gap.start()
            lit = bytes(m[a:gap.end()])
            h = hashes(lit)
            i = np.minimum(np.searchsorted(S, h), len(S) - 1)
            x = np.frombuffer(lit, np.uint8)
            d = np.concatenate(([0], np.cumsum(x[1:] != x[:-1])))
            spans = []
            for at in np.flatnonzero((S[i] == h) & (d[LONG - 1:] != d[:len(h)])).tolist():
                if spans and at <= spans[-1][1]:
                    spans[-1][1] = at + LONG
                else:
                    spans.append([at, at + LONG])
            for at, end in spans:
                while not lit[at]:
                    at += 1
                while not lit[end - 1]:
                    end -= 1
                at += a
                end += a
                while at < end:
                    s, n = longest(new[at:end])
                    yield at, s, n
                    at += n

    def split(o, mask):
        """(mask with zeros at the copied places, copies)"""
        new = bytes(a ^ b for a, b in zip(STOCK[o:o + len(mask)], mask))
        c = pieces(o, new)
        m = bytearray(mask)
        busy = bytearray(len(mask))
        for at, s, n in c:
            m[at:at + n] = bytes(n)
            busy[at:at + n] = b"\1" * n
        for find in (rows, runs):
            for at, s, n in list(find(new, m, busy)):
                m[at:at + n] = bytes(n)
                busy[at:at + n] = b"\1" * n
                c.append((at, s, n))
        return bytes(m), sorted(c)

    def copied(o, at, s, n):
        return bytes(a ^ b for a, b in zip(STOCK[o + at:o + at + n], STOCK[s:s + n]))

    stats = [0, 0]

    def count(c):
        stats[0] += len(c)
        stats[1] += sum(x[2] for x in c)

    # Pre-validate library.json, merge.py, and optional zf-mods-library.zfm BEFORE mutating any file.
    L = ROOT / "scripts/library"
    old_index = (L / "library.json").read_bytes().replace(b"\r\n", b"\n")
    index = json.loads(old_index)
    old_index_sha = sha(old_index)
    m_path = ROOT / "scripts/merge.py"
    merge_text = m_path.read_text(encoding="utf-8")
    assert merge_text.count(old_index_sha) == 1

    z = ROOT / "app/embedded/zf-mods-library.zfm"
    z_bytes = None
    H = None
    E = None
    if z.exists():
        z_bytes = z.read_bytes()
        n, = struct.unpack_from("<I", z_bytes, 8)
        H = json.loads(z_bytes[12:12 + n].decode("utf-8"))
        p = 12 + n
        k, = struct.unpack_from("<I", z_bytes, p)
        p += 4
        E = []
        for _ in range(k):
            n, = struct.unpack_from("<H", z_bytes, p)
            name = z_bytes[p + 2:p + 2 + n].decode("utf-8")
            p += 2 + n
            raw_len, = struct.unpack_from("<I", z_bytes, p)
            digest = z_bytes[p + 4:p + 36]
            p += 36
            n, = struct.unpack_from("<I", z_bytes, p)
            p += 4
            E.append([name, raw_len, digest, z_bytes[p:p + n]])
            p += n
        assert p == len(z_bytes)
        lib_entries = [e for e in E if e[0] == "library.json"]
        assert len(lib_entries) == 1
        assert zlib.decompress(lib_entries[0][3]).replace(b"\r\n", b"\n") == old_index

    # 1. scripts/library
    scripts_changed = False
    for row in index["features"]:
        p = L / "features" / (row["id"] + ".json")
        raw = p.read_bytes().replace(b"\r\n", b"\n")
        j = json.loads(raw)
        hit = 0
        if row["id"] != "33-afmodels":
            for r in j["records"]:
                o = off(int(r[0], 16))
                mask = bytearray()
                for op in r[3]:
                    mask += bytes.fromhex(op[1]) if op[0] == "x" else copied(o, len(mask), op[1], op[2])
                m_mask, c = split(o, bytes(mask))
                ops = []
                at = 0
                for rel, s, n in c:
                    if rel > at:
                        ops.append(["x", m_mask[at:rel].hex()])
                    ops.append(["c", s, n])
                    at = rel + n
                if at < len(m_mask):
                    ops.append(["x", m_mask[at:].hex()])
                if ops != r[3]:
                    r[3] = ops
                    hit += 1
                    count(c)
        if hit:
            new_feat_text = json.dumps(j, indent=1) + ("\n" if raw.endswith(b"\n") else "")
            atomic_write_text(p, new_feat_text)
            row["sha256"] = sha(new_feat_text.encode("utf-8"))
            scripts_changed = True
    print("scripts: copies", stats)
    if scripts_changed:
        new_index_text = json.dumps(index, indent=1) + ("\n" if old_index.endswith(b"\n") else "")
        new_index = new_index_text.encode("utf-8")
        if new_index != old_index:
            atomic_write_bytes(L / "library.json", new_index)
            atomic_write_text(m_path, merge_text.replace(old_index_sha, sha(new_index)))
    else:
        new_index = old_index

    # 2. app library (a checkout that only holds the scripts has none)
    if z_bytes is None:
        print("app: no library here, skipped")
        return 0

    assert H is not None and E is not None
    stats[:] = [0, 0]
    cache = {}
    app_changed = False
    for e in E:
        if e[0] == "library.json":
            if new_index == old_index:
                continue
            raw = new_index
            H["index_sha256"] = sha(raw)
            app_changed = True
        elif e[0].endswith(".json") and e[0].split("/")[0] in ("banks", "glue"):
            old = zlib.decompress(e[3])
            j = json.loads(old)
            copies = []
            done = {}
            for i, at, s, n in j.pop("copies", []):
                done.setdefault(i, []).append((at, s, n))
            for i, r in enumerate(j["records"]):
                o = off(int(r[0], 16))
                mask = bytearray.fromhex(r[3])
                had = done.get(i, [])
                for at, s, n in had:
                    mask[at:at + n] = copied(o, at, s, n)
                key = (r[0], bytes(mask))
                if key not in cache:
                    cache[key] = split(o, key[1])
                mask_out, c = cache[key]
                r[3] = mask_out.hex()
                copies += [[i, *x] for x in c]
                if c != had:
                    count(c)
            if copies:
                j["copies"] = copies
            raw = json.dumps(j, separators=(",", ":"), sort_keys=False).encode("utf-8")
            if raw == old:
                continue
            if e[0].startswith("banks/"):
                next(x for x in H["banks"] if x["id"] == j["id"])["sha256"] = sha(raw)
            else:
                H["glue_sha256"][j["mask"]] = sha(raw)
            app_changed = True
        else:
            continue
        e[1:] = [len(raw), hashlib.sha256(raw).digest(), zlib.compress(raw, 9)]

    if not app_changed:
        print("app: copies", stats, "library", len(z_bytes), "->", len(z_bytes))
        return 0

    h = json.dumps(H, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    out_buf = bytearray(z_bytes[:8] + struct.pack("<I", len(h)) + h + struct.pack("<I", len(E)))
    for name, l, d, c in E:
        name_b = name.encode("utf-8")
        out_buf += struct.pack("<H", len(name_b)) + name_b + struct.pack("<I", l) + d + struct.pack("<I", len(c)) + c
    o_bytes = bytes(out_buf)
    atomic_write_bytes(z, o_bytes)
    print("app: copies", stats, "library", len(z_bytes), "->", len(o_bytes))

    q = ROOT / "app/embedded/library-meta.json"
    M = json.loads(q.read_text(encoding="utf-8"))
    M.update(
        container_bytes=len(o_bytes),
        container_sha256=sha(o_bytes),
        raw_payload_bytes=sum(e[1] for e in E),
        compressed_payload_bytes=sum(len(e[3]) for e in E),
        index_sha256=sha(new_index),
    )
    for x in M["banks"]:
        y = next(y for y in H["banks"] if y["id"] == x["id"])
        if "sha256" in x:
            x["sha256"] = y["sha256"]
    if "glue_sha256" in M:
        M["glue_sha256"] = H["glue_sha256"]
    atomic_write_text(q, json.dumps(M, indent=2, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
