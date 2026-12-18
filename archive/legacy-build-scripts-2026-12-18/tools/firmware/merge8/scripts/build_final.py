#!/usr/bin/env python3
"""Construct the full modded Zf C3.01 firmware EG from the Fenestra-v2 base EG.

Optimized construction:
  * one in-place bytearray buffer for the whole chain (no per-stage image copies);
  * ranges applied by slice assignment; preimage check via memoryview compare;
  * hash + CRC-16 reseal only at stage boundaries (the provenance checkpoints);
  * stage cache: each verified stage output is kept in `<out-dir>/.stage-cache/`
    and reused on reruns when its SHA-256 matches the expected stage hash, so
    iterative rebuilds/debugging skip completed stages entirely.

Chain (each stage hash-verified):
  fenestra-v2 base EG (e4c9f54d..., built from stock 3.01 by the Fenestra tool)
    -> compose-v2 da8a2bae -> merge5 e6750a16 -> merge6-r3 eb6de6da -> merge7 0662ed62
    -> merge8-A 3ba43f97 -> merge8-B 3ec63dd2 -> merge8-B-r2b f1d1490e -> merge8-C lanes

Inputs:
  --fenestra-eg  Fenestra v2 + 29-language base EG (sha256 e4c9f54d4561...b9).
  --stock-eg     Optional stock EG (sha256 0b536313...889f8) provenance check.
  --out-dir      Output directory (created if absent; stage cache may be reused).
  --no-cache     Disable the stage cache.
  --fast         Single combined delta (patches/fenestra-to-final.json): one apply,
                 one CRC/hash. Default on. --no-fast verifies every stage hash.

Stage deltas live in ../patches/*.json. No packaging/flashing is performed.
"""
import argparse, binascii, hashlib, json, os, sys, time

STAGES = [
    "fenestra-to-compose-v2.json",
    "compose-v2-to-merge5.json",
    "merge5-to-merge6-r3.json",
    "merge6-r3-to-merge7.json",
    "merge7-to-merge8-A.json",
    "merge8-A-to-merge8-B.json",
    "merge8-B-to-r2b.json",
    "merge8C-lanes.json",
]
FENESTRA_SHA = "e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9"
STOCK_SHA = "0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8"

def sha(b): return hashlib.sha256(b).hexdigest()

def seal(buf):
    """Reseal CRC trailer in place; return sha256 of sealed image (no full-image copies)."""
    c = binascii.crc_hqx(memoryview(buf)[:-2], 0)
    buf[-2] = (c >> 8) & 0xFF; buf[-1] = c & 0xFF
    return hashlib.sha256(memoryview(buf)).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fenestra-eg", required=True)
    ap.add_argument("--stock-eg")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--fast", action=argparse.BooleanOptionalAction, default=True,
                    help="use the combined fenestra-to-final delta (default); --no-fast verifies every stage")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    cache_dir = os.path.join(a.out_dir, ".stage-cache")
    if not a.no_cache: os.makedirs(cache_dir, exist_ok=True)
    if a.stock_eg:
        assert sha(open(a.stock_eg, "rb").read()) == STOCK_SHA, "stock EG sha mismatch"
    t0 = time.time()
    buf = bytearray(open(a.fenestra_eg, "rb").read())
    cur_sha = sha(bytes(buf))
    assert cur_sha == FENESTRA_SHA, "fenestra EG sha mismatch"
    here = os.path.dirname(os.path.abspath(__file__))
    receipt = {"inputs": {"fenestra_eg_sha256": FENESTRA_SHA}, "stages": [], "optimized": True,
               "build_mode": "combined" if a.fast else "staged"}
    if a.stock_eg: receipt["inputs"]["stock_eg_sha256"] = STOCK_SHA
    if a.fast:
        doc = json.load(open(os.path.join(here, "..", "patches", "fenestra-to-final.json")))
        assert cur_sha == doc["from_sha256"], "combined delta input sha mismatch"
        mv = memoryview(buf)
        for r in doc["ranges"]:
            o = int(r["off"]); pre = bytes.fromhex(r["pre"]); post = bytes.fromhex(r["post"])
            if bytes(mv[o:o+len(pre)]) != pre:
                raise SystemExit(f"combined: preimage mismatch at off {o:#x}")
            buf[o:o+len(post)] = post
        cur_sha = seal(buf)
        assert cur_sha == doc["to_sha256"], f"combined output sha {cur_sha} != {doc['to_sha256']}"
        receipt["stages"].append({"stage": doc["stage"], "sha256": cur_sha, "ranges": len(doc["ranges"]),
                                  "cached": False, "seconds": round(time.time() - t0, 3)})
        print(f"FAST combined {cur_sha[:16]} ranges={len(doc['ranges'])} {time.time()-t0:.2f}s")
        out = os.path.join(a.out_dir, f"zf-c301-merge8-{cur_sha[:8]}.eg.bin")
        open(out, "wb").write(bytes(buf))
        receipt["output"] = {"path": os.path.basename(out), "sha256": cur_sha, "size": len(buf)}
        receipt["total_seconds"] = round(time.time() - t0, 3)
        json.dump(receipt, open(os.path.join(a.out_dir, "receipt.json"), "w"), indent=1)
        print("FINAL", receipt["output"], f"total {receipt['total_seconds']}s")
        return
    for fn in STAGES:
        doc = json.load(open(os.path.join(here, "..", "patches", fn)))
        name = doc["stage"]; want = doc["to_sha256"]
        cache_path = os.path.join(cache_dir, f"{name}-{want[:8]}.eg.bin") if not a.no_cache else None
        t = time.time(); cached = False
        if cache_path and os.path.exists(cache_path):
            cbuf = bytearray(open(cache_path, "rb").read())
            if sha(bytes(cbuf)) == want:
                buf = cbuf; cur_sha = want; cached = True
        if not cached:
            assert cur_sha == doc["from_sha256"], f"{name}: input sha mismatch"
            assert len(buf) == doc["size"]
            mv = memoryview(buf)
            for r in doc["ranges"]:
                o = int(r["off"]); pre = bytes.fromhex(r["pre"]); post = bytes.fromhex(r["post"])
                if bytes(mv[o:o+len(pre)]) != pre:
                    raise SystemExit(f"{name}: preimage mismatch at off {o:#x}")
                buf[o:o+len(post)] = post
            cur_sha = seal(buf)
            assert cur_sha == want, f"{name}: output sha {cur_sha} != {want}"
            if cache_path: open(cache_path, "wb").write(bytes(buf))
        receipt["stages"].append({"stage": name, "sha256": want, "ranges": len(doc["ranges"]),
                                  "cached": cached, "seconds": round(time.time() - t, 3)})
        print(f"{'CACHE' if cached else 'BUILD'} {name} {want[:16]} ranges={len(doc['ranges'])} {time.time()-t:.2f}s")
    out = os.path.join(a.out_dir, f"zf-c301-merge8-{cur_sha[:8]}.eg.bin")
    open(out, "wb").write(bytes(buf))
    receipt["output"] = {"path": os.path.basename(out), "sha256": cur_sha, "size": len(buf)}
    receipt["total_seconds"] = round(time.time() - t0, 3)
    json.dump(receipt, open(os.path.join(a.out_dir, "receipt.json"), "w"), indent=1)
    print("FINAL", receipt["output"], f"total {receipt['total_seconds']}s")

if __name__ == "__main__":
    main()
