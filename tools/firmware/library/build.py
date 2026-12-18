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

ALT_VERSIONS = ("03.01.02", "03.01.00")  # modded 00-platform accepts any version != installed (.02 <-> .00)
DEFAULT_VERSION = "auto"
STATE_FILE = HERE / "local/.last_version"


def resolve_version(requested, state_file=STATE_FILE, record=True):
    """Resolve 'auto' by alternating between 03.01.02 and 03.01.00 (starting at 03.01.02 over stock 03.01.00)."""
    if requested == "auto":
        last = state_file.read_text().strip() if state_file.is_file() else zflib.STOCK_VERSION
        version = ALT_VERSIONS[1] if last == ALT_VERSIONS[0] else ALT_VERSIONS[0]
    else:
        version = requested
    if record and version in ALT_VERSIONS:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(version + "\n")
    return version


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
    ap.add_argument("--version", default=DEFAULT_VERSION,
                    help="firmware version to report, or 'auto' to alternate 03.01.02 <-> 03.01.00 (default: auto)")
    ap.add_argument("--no-record-version", action="store_true",
                    help="do not update local/.last_version after building")
    ap.add_argument("--restore-stock", action="store_true",
                    help="no features: stock firmware with the chosen version, to return to stock")
    ap.add_argument("--out", type=Path, required=True, help="new directory")
    ap.add_argument("--development-library", type=Path,
                    help="isolated export_stock output, requires an explicit version and tested EG hash")
    ap.add_argument("--expect-eg-sha256", help="reject a different image before writing any output")
    a = ap.parse_args()
    if a.development_library:
        if a.restore_stock or a.version not in ALT_VERSIONS or not a.expect_eg_sha256:
            ap.error("development replay requires features, --version and --expect-eg-sha256")
        index = json.loads((a.development_library / 'library.json').read_bytes())
        owners = [entry['id'] for entry in index['features']]
        pngs = index['resources']['pngs']
        pair_claims = index.get('pair_icon_claims', [])
        legacy = pngs == 107 and pair_claims == []
        paired = pngs == 113 and pair_claims == list(range(0x7350, 0x7356))
        zflib.require(index['release_approved'] is False and index['version'] == a.version
                      and index['stock_sha256'] == zflib.STOCK_EG_SHA
                      and index['reference_sha256'] == a.expect_eg_sha256
                      and owners == index['implemented_steps'] and len(set(owners)) == len(owners) == 22
                      and (legacy or paired),
                      'expected the complete tested development export for this version')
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
    version = resolve_version(a.version, record=False)
    eg, report = build_eg(stock, version, library=a.development_library or HERE, features=not a.restore_stock)
    eg_hash = hashlib.sha256(eg).hexdigest()
    if a.expect_eg_sha256 is not None:
        zflib.require(eg_hash == a.expect_eg_sha256, 'rebuilt EG differs from the tested image')
    a.out.mkdir(parents=True)
    receipt = {"version": version, "eg_sha256": eg_hash, "features": report, "camera_tested": False}
    if a.development_library:
        receipt.update(release_approved=False, source='stock-development-replay',
                       stock_sha256=zflib.STOCK_EG_SHA, expected_eg_sha256=a.expect_eg_sha256)
    (a.out / f"zf-c301-{'stock' if a.restore_stock else 'mod'}-{version}.eg.bin").write_bytes(eg)
    if package:
        data = package.build(eg, version)
        (a.out / "Z_f_0301.bin").write_bytes(data)
        receipt["package_sha256"] = hashlib.sha256(data).hexdigest()
    (a.out / "receipt.json").write_text(json.dumps(receipt, indent=1) + "\n")
    if not a.no_record_version and not a.development_library:
        resolve_version(version, record=True)
    for row in report:
        print(f"  {row['id']:18s} {row['title']:45s} {row['bytes']:7d} bytes")
    print("version", version, "image", receipt["eg_sha256"])
    if package:
        print("update file", receipt["package_sha256"], a.out / "Z_f_0301.bin")


if __name__ == "__main__":
    main()
