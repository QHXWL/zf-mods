#!/usr/bin/env python3
"""Build the modded Nikon Zf C3.01 firmware from stock.

  from the official update file (gives a Z_f_0301.bin you can put on a card):
    build.py --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out DIR
  from the decoded stock main firmware (gives the image only):
    build.py --stock-eg eg2110_030100.bi --out DIR

One build with every feature, as in z63patch.  Each file in features/ is applied straight to your stock
firmware; every changed byte is written by exactly one of them.  Stdlib only.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import package as pkg
import zflib

DEFAULT_VERSION = "03.01.06"          # the camera only accepts a version above the installed one


def build_eg(stock, version, library=HERE, features=True):
    """Return (image, per-feature report).  Raises on any unexpected stock byte or overlap."""
    zflib.require(len(stock) == zflib.EG_SIZE and hashlib.sha256(stock).hexdigest() == zflib.STOCK_EG_SHA,
                  "not the stock Zf C3.01 main firmware")
    index = json.loads((library / "library.json").read_text())
    out, written, report = bytearray(stock), bytearray(len(stock)), []
    for entry in index["features"] if features else []:
        path = library / "features" / f"{entry['id']}.json"
        raw = path.read_bytes()
        zflib.require(hashlib.sha256(raw).hexdigest() == entry["sha256"], f"{entry['id']}: file changed")
        zflib.apply_feature(stock, out, json.loads(raw), written)
        report.append({k: entry[k] for k in ("id", "title", "records", "bytes")})
    for at in zflib.VERSION_OFFSETS:
        zflib.require(written.find(1, at, at + 12) < 0, "a feature writes the version string")
    zflib.set_version(stock, out, version)
    zflib.seal(out)
    return bytes(out), report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--stock-package", type=Path, help="official Z_f_0301.bin")
    src.add_argument("--stock-eg", type=Path, help="decoded stock main firmware")
    ap.add_argument("--stream", type=Path, help="XOR stream (with --stock-package)")
    ap.add_argument("--k8", type=Path, help="8-byte digest suffix (with --stock-package)")
    ap.add_argument("--version", default=DEFAULT_VERSION, help=f"firmware version to report (default {DEFAULT_VERSION})")
    ap.add_argument("--restore-stock", action="store_true",
                    help="no features: stock firmware with a higher version, to go back after installing a mod build")
    ap.add_argument("--out", type=Path, required=True, help="new directory")
    a = ap.parse_args()
    if a.out.exists():
        ap.error("--out already exists")
    package = None
    if a.stock_package:
        if not (a.stream and a.k8):
            ap.error("--stock-package needs --stream and --k8")
        package = pkg.Package(a.stock_package.read_bytes(), a.stream.read_bytes(), a.k8.read_bytes())
        stock = package.stock_eg()
    else:
        stock = a.stock_eg.read_bytes()
    eg, report = build_eg(stock, a.version, features=not a.restore_stock)
    a.out.mkdir(parents=True)
    receipt = {"version": a.version, "eg_sha256": hashlib.sha256(eg).hexdigest(), "features": report,
               "camera_tested": False}
    (a.out / f"zf-c301-{'stock' if a.restore_stock else 'mod'}-{a.version}.eg.bin").write_bytes(eg)
    if package:
        data = package.build(eg, a.version)
        (a.out / "Z_f_0301.bin").write_bytes(data)
        receipt["package_sha256"] = hashlib.sha256(data).hexdigest()
    (a.out / "receipt.json").write_text(json.dumps(receipt, indent=1) + "\n")
    for row in report:
        print(f"  {row['id']:18s} {row['title']:45s} {row['bytes']:7d} bytes")
    print("version", a.version, "image", receipt["eg_sha256"])
    if package:
        print("update file", receipt["package_sha256"], a.out / "Z_f_0301.bin")


if __name__ == "__main__":
    main()
