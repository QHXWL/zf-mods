#!/usr/bin/env python3
"""Print the My Menu / i-menu catalog model for an exact EG image."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools.firmware.menu_audit import catalog  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--json", action="store_true", help="full report as JSON")
    args = parser.parse_args()

    image = catalog.load(args.image)
    report = image.report()
    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"image: {report['image']}")
    print("\nMy Menu pages:")
    for page, info in report["mymenu_pages"].items():
        print(f"  {page:>6} count={info['count']:3d} desc={info['descriptor']}")
    print("\nAdd Items buckets:")
    for bucket, entries in report["mymenu_records"]["buckets"].items():
        print(f"  {bucket:>6} ({len(entries):3d} records)")
    print("\nNew child item bucket lookup:")
    for name, bucket in report["new_child_buckets"].items():
        print(f"  {name:16s} bucket={bucket if bucket is None else hex(bucket)}")
    print("\nPersistence:")
    for key, value in report["persistence"].items():
        if key != "runtime_entries":
            print(f"  {key}: {value}")
    print("\ni-menu:")
    for page, info in report["imenu"].items():
        print(f"  {page}: count={info['count']} slack={info['slack_bytes']} B")
    print("\nQuick Release-mode page 0x1B0:")
    for index, row in enumerate(report["release_quick"]["rows"]):
        print(f"  {index}: item={row['item']} label={row['label']} icon={row['icon']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
