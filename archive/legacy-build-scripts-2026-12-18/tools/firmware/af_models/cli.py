"""Command line front-end: report, scan-eg, transcode."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .af_models import parse_file, scan_eg, transcode_z8m1_pcnn


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="af_models", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_rep = sub.add_parser("report", help="parse and validate model files")
    p_rep.add_argument("files", nargs="+")

    p_scan = sub.add_parser("scan-eg", help="census a stock EG MAIN image")
    p_scan.add_argument("image")

    p_tr = sub.add_parser(
        "transcode",
        help="rebuild a stock PCNNP container from a Z8M1 wrapper and the "
             "matching stock container")
    p_tr.add_argument("--stock", required=True,
                      help="stock PCNNP container supplying the header")
    p_tr.add_argument("wrapped", help="Z8M1-wrapped replacement body file")
    p_tr.add_argument("out", help="output stock-format container path")

    args = ap.parse_args(argv)
    if args.cmd == "report":
        rc = 0
        for name in args.files:
            rep = parse_file(name)
            print(json.dumps({"file": Path(name).name, **rep.to_dict()}, indent=1))
            if rep.errors:
                rc = 1
        return rc
    if args.cmd == "scan-eg":
        with open(args.image, "rb") as fh:
            print(json.dumps(scan_eg(fh.read()), indent=1))
        return 0
    if args.cmd == "transcode":
        wrapped = Path(args.wrapped).read_bytes()
        stock = Path(args.stock).read_bytes()
        out = transcode_z8m1_pcnn(wrapped, stock)
        Path(args.out).write_bytes(out)
        print("wrote %s (%d bytes)" % (args.out, len(out)))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
