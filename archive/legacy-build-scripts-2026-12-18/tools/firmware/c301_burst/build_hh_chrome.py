#!/usr/bin/env python3
"""Build the H/H+ RAW-depth EG with the corrected menu chrome.

Two fail-closed products are written from checked inputs only:

* ``standalone``: ``hh_native.apply`` on the phase-1 video EG (6ee5199f...);
* ``combined``: the H/H+ tables and chrome on the checked native-burst
  intermediate 3472bc61..., using the same two combined text stubs the
  full ``build_native.py --combined`` flow uses.

This helper exists because the reproduced burst lineage is not always the
checked 3472bc61 intermediate; the combined product must build on that exact
intermediate.  It does not rebuild or modify the burst/d3 payload.

Usage:
  python3 build_hh_chrome.py \\
      --burst /path/to/phase1-burst-stocktid-r5/zf-c301-burst-d3-native.eg.bin \\
      --standalone-base /path/to/phase1-video-r2/merged/zf-final-merged.eg.bin \\
      --out out/hh-chrome-r1
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import build_native
import hh_native
import hh_depth

EG_SIZE = hh_native.EG_SIZE
STANDALONE_BASE_SHA = "6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--burst", type=Path, required=True)
    ap.add_argument("--standalone-base", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--d3-text-index", type=lambda v: int(v, 0), default=0x408DD2C8)
    ap.add_argument("--binutils-prefix", default="aarch64-elf-")
    a = ap.parse_args()
    if a.out.exists():
        raise SystemExit(f"output directory already exists: {a.out}")

    standalone_base = a.standalone_base.read_bytes()
    if sha(standalone_base) != STANDALONE_BASE_SHA:
        raise SystemExit("standalone base is not the checked phase-1 video EG")
    if len(standalone_base) != EG_SIZE:
        raise SystemExit("standalone base size mismatch")

    burst = a.burst.read_bytes()
    if sha(burst) != hh_native.COMBINED_BURST_SHA:
        raise SystemExit("burst is not the checked native-burst intermediate: "
                         f"expected sha256 {hh_native.COMBINED_BURST_SHA} "
                         f"actual sha256 {sha(burst)}")
    if len(burst) != EG_SIZE:
        raise SystemExit("burst size mismatch")

    a.out.mkdir(parents=True)
    work = a.out / "_obj"
    work.mkdir()

    standalone, evidence = hh_native.apply(standalone_base)
    (a.out / "zf-c301-hh-standalone.eg.bin").write_bytes(standalone)

    dispatch, dispatch_elf = build_native.assemble_hh(
        a.binutils_prefix, 1, a.d3_text_index, hh_native.COMBINED["text_table"], work)
    local, local_elf = build_native.assemble_hh(
        a.binutils_prefix, 2, a.d3_text_index, hh_native.COMBINED["text_table"], work)
    combined, meta = hh_native.apply_combined(burst, dispatch, local)
    combined_path = a.out / "zf-c301-combined-hh-burst.eg.bin"
    combined_path.write_bytes(combined)
    for name, blob in (("dispatch_stub", dispatch), ("local_stub", local)):
        (a.out / f"{name}.bin").write_bytes(blob)
    (a.out / "dispatch_stub.elf").write_bytes(dispatch_elf)
    (a.out / "local_stub.elf").write_bytes(local_elf)

    receipt = {
        "schema": "zf-c301-hh-chrome-build/v1",
        "status": "PASS_HH_CHROME",
        "inputs": {
            "standalone_base": {"sha256": STANDALONE_BASE_SHA,
                                "bytes": len(standalone_base)},
            "burst": {"sha256": hh_native.COMBINED_BURST_SHA, "bytes": len(burst)},
            "d3_text_index": hex(a.d3_text_index),
        },
        "standalone": {"path": "zf-c301-hh-standalone.eg.bin",
                       "sha256": sha(standalone), "bytes": len(standalone),
                       "evidence": evidence},
        "combined": {"path": "zf-c301-combined-hh-burst.eg.bin",
                     "sha256": sha(combined), "bytes": len(combined),
                     "meta": meta,
                     "dispatch_sha256": sha(dispatch),
                     "local_sha256": sha(local)},
        "chrome": {
            "title_tid": hh_native.D_SUBMENU_TITLE_TID,
            "prefix_blank_tid": hh_depth.PREFIX_BLANK_TID,
            "prefix_blank_text": hh_depth.PREFIX_BLANK_TEXT,
            "standalone_blank_text_va": hex(hh_native.BLANK_TEXT_VA),
            "combined_blank_text_va": hex(hh_native.COMBINED["blank_text"]),
            "stock_prefix_aux_copy": hex(hh_native.SUBMENU_AUX + 2 * 68),
            "stock_prefix_aux_copy_note": "page 0x1E3 aux (0x4388C638+136) and the "
                                          "adjacent page 0x1E4 aux (0x4388C828+136) are "
                                          "stock and are not consulted: both builds point "
                                          "descriptor +0x08 at a cloned aux",
        },
        "qemu": "not run", "physical_camera": "not run",
    }
    (a.out / "chrome-build.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"standalone": receipt["standalone"]["sha256"],
                      "combined": receipt["combined"]["sha256"],
                      "blank_tid": hex(hh_depth.PREFIX_BLANK_TID)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
