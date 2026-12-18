#!/usr/bin/env python3
"""Audit one EG image against the carrier table (read-only).

Usage:
  python3 -m c301_persist.audit --eg PATH [--json]
Checks registry records for every carrier, boot/reinit hook targets,
SNOR_SAVE callers inside the custom cave windows, and literal-pool
occupancy of the shared carrier word.  Exit 1 on registry mismatch.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

try:
    from .carriers import CARRIERS
    from .registry import EGImage
except ImportError:  # direct script execution
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from carriers import CARRIERS  # noqa: E402
    from registry import EGImage  # noqa: E402

BOOT_SITE = 0x40FD8A68
REINIT_SITE = 0x40FD8EA4
SNOR_SAVE = 0x40FD920C
STOCK_BOOT_REFRESH = 0x40FDD178
STOCK_REINIT = 0x40FDD268
CAVE_WINDOWS = [(0x401E0000, 0x40210000), (0x408D0000, 0x408F0000)]


def audit_image(path: Path) -> dict:
    img = EGImage(path)
    sha = hashlib.sha256(img.data).hexdigest()
    carriers = {}
    ok = True
    for name, spec in CARRIERS.items():
        d = img.describe(spec["dsid"])
        if not d["registered"]:
            carriers[name] = {"dsid": hex(spec["dsid"]), "registered": False}
            ok = False
            continue
        match = (
            d["type"] == spec["type"] and d["size"] == spec["size"]
            and d["ptr"] == spec["ptr"] and d["aux"] == spec["aux"]
            and d["rom_word"] == spec["rom"]
            and d["group_rec"]["flags28"] == spec["flags"]
        )
        ok = ok and match
        carriers[name] = {
            "dsid": hex(spec["dsid"]), "registered": True, "match": match,
            "desc_va": hex(d["desc_va"]), "type": d["type"],
            "size": d["size"], "ptr": hex(d["ptr"]), "aux": hex(d["aux"]),
            "rom_word": hex(d["rom_word"]) if d["rom_word"] is not None else None,
            "flags28": d["group_rec"]["flags28"],
            "status": spec["status"],
            "ptr_owners": [(hex(g), hex(i)) for g, i in img.ptr_owners(d["ptr"])],
        }
    snor_callers = []
    for lo, hi in CAVE_WINDOWS:
        tgts = img.branch_targets_in(lo, hi)
        snor_callers += [hex(s) for s in tgts.get(SNOR_SAVE, [])]
    return {
        "image": str(path), "sha256": sha, "size": len(img.data),
        "registry_ok": ok, "carriers": carriers,
        "boot_site_target": hex(img.bl_target(BOOT_SITE)),
        "reinit_site_target": hex(img.bl_target(REINIT_SITE)),
        "boot_is_stock": img.bl_target(BOOT_SITE) == STOCK_BOOT_REFRESH,
        "reinit_is_stock": img.bl_target(REINIT_SITE) == STOCK_REINIT,
        "snor_save_callers_in_caves": sorted(snor_callers),
        "e134_literal_vas": [hex(v) for v in img.literal_hits(0x0A03E4E134)],
        "group_flag_census": {hex(k): [hex(x) for x in v]
                              for k, v in img.group_flag_census().items()},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--eg", type=Path, required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    result = audit_image(args.eg)
    if args.json:
        print(json.dumps(result, indent=1, sort_keys=True))
    else:
        print(f"{result['image']}\nsha256={result['sha256']} size={result['size']}")
        print(f"registry_ok={result['registry_ok']} "
              f"boot->{result['boot_site_target']} reinit->{result['reinit_site_target']}")
        print(f"snor_save_callers_in_caves={result['snor_save_callers_in_caves']}")
        print(f"e134_literals={result['e134_literal_vas']}")
        for name, c in result["carriers"].items():
            print(f"  {name}: {c}")
    return 0 if result["registry_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
