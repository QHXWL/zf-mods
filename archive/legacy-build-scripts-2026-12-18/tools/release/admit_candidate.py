#!/usr/bin/env python3
"""Admit one firmware candidate against a reviewed catalog preset.

The gate is intentionally strict:
  * the candidate name must be the catalog output name and end in .research;
  * size and SHA-256 must match the catalog;
  * the catalog recipe hash must match the recipe file;
  * the independent verifier v2 (tools/release/verify_v2.py, hardcoded
    profile pins, computed diff) must PASS / PASS_WITH_NOT_CHECKED;
  * if a build receipt is supplied, its EG hash and completion must agree.

The legacy catalog-anchored toolkit/verify.py is not used here: verify_v2
pins are hardcoded in the verifier itself and its stock->candidate diff is
computed, not trusted from a recipe. A preset id may name a buildable preset
or a reviewed combination entry in ``combinations[]``.
It does not write or stage the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
VERIFY_V2 = ROOT / "tools/release/verify_v2.py"
# Catalog preset id -> verify_v2 pinned profile. Presets without a pinned
# profile (phase-1, combinations) use verify_v2 generic mode with the
# catalog identities supplied as explicit operator expectations plus the
# reviewed recipe as a checked claim.
PROFILE_BY_PRESET = {
    "fenestra-v2-language": "base",
    "language-29-only": "language-only",
    "video-r10": "video-r10",
    "fenestra-v2-compose-final": "compose-final",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def catalog_entries(catalog):
    entries = {}
    for row in catalog.get("presets", []):
        entries[row["id"]] = ("preset", row)
    for row in catalog.get("combinations", []):
        entries[row["id"]] = ("combination", row)
    return entries


def entry_presets(kind, entry):
    if kind == "combination":
        return list(entry["presets"])
    return [entry["id"]]


def verify_v2_command(stock, candidate, entry, catalog, catalog_path, verify_v2=VERIFY_V2):
    recipe = Path(catalog_path).parent / entry["recipe"]
    cmd = [sys.executable, "-B", str(verify_v2), str(stock), str(candidate)]
    profile = PROFILE_BY_PRESET.get(entry["id"])
    if profile:
        cmd += ["--profile", profile]
    else:
        cmd += ["--allow-custom",
                "--expect-stock-sha256", catalog["input"]["sha256"],
                "--expect-candidate-sha256", entry["output"]["sha256"],
                "--expect-eg-sha256", entry["output"]["eg_sha256"]]
    if recipe is not None and Path(recipe).is_file():
        cmd += ["--recipe", str(recipe)]
    return cmd


def admit_entry(stock: Path, candidate: Path, entry, presets, catalog_path: Path,
                catalog, receipt: Path = None, verify_v2=VERIFY_V2) -> dict:
    """Raise ValueError with the historical gate messages, or return the
    ADMITTED summary plus verify_v2 status. No publishable claim is made:
    QEMU/camera gates are outside offline verification."""
    output = entry["output"]
    if candidate.name != output["name"]:
        raise ValueError(f"candidate name {candidate.name!r} != reviewed {output['name']!r}")
    if not candidate.name.endswith(".research"):
        raise ValueError("candidate lacks the research suffix")
    if not candidate.is_file():
        raise ValueError("candidate is not a regular file")
    if candidate.stat().st_size != output["bytes"]:
        raise ValueError("candidate size mismatch")
    if sha(candidate) != output["sha256"]:
        raise ValueError("candidate SHA-256 mismatch")
    recipe = Path(catalog_path).parent / entry["recipe"]
    if sha(recipe) != entry["recipe_sha256"]:
        raise ValueError("catalog recipe hash mismatch")
    cmd = verify_v2_command(stock, candidate, entry, catalog, catalog_path, verify_v2)
    verify = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if verify.returncode:
        raise ValueError("independent verifier (verify_v2) rejected candidate:\n"
                         + verify.stdout + verify.stderr)
    try:
        report = json.loads(verify.stdout)
    except json.JSONDecodeError:
        raise ValueError("independent verifier (verify_v2) produced no JSON report")
    if report.get("status") not in ("PASS", "PASS_WITH_NOT_CHECKED"):
        raise ValueError(f"independent verifier (verify_v2) status {report.get('status')!r} is not PASS")
    if receipt is not None:
        data = json.loads(Path(receipt).read_text())
        if not data.get("complete") or data.get("failures"):
            raise ValueError("build receipt is incomplete or has failures")
        if data["eg"]["sha256"] != output["eg_sha256"]:
            raise ValueError("build receipt EG hash mismatch")
    return {"status": "ADMITTED", "preset": entry["id"], "presets": list(presets),
            "bytes": output["bytes"], "sha256": output["sha256"],
            "eg_sha256": output["eg_sha256"], "eg_identity": output.get("eg_identity"),
            "output_name": output["name"], "verify_v2_status": report.get("status"),
            "verify_v2_profile": report.get("profile")}


def admit(stock: Path, candidate: Path, preset: str, catalog_path: Path,
          toolkit: Path = None, receipt: Path = None, verify_v2=VERIFY_V2) -> dict:
    catalog = json.loads(Path(catalog_path).read_text())
    found = catalog_entries(catalog).get(preset)
    if found is None:
        raise ValueError("unknown preset")
    kind, entry = found
    if kind == "preset" and entry.get("status") != "buildable":
        raise ValueError("preset is not buildable")
    return admit_entry(stock, candidate, entry, entry_presets(kind, entry),
                       Path(catalog_path), catalog, receipt, verify_v2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, required=True)
    ap.add_argument("--candidate", type=Path, required=True)
    ap.add_argument("--preset", required=True)
    ap.add_argument("--catalog", type=Path, default=ROOT / "presets/catalog.json")
    ap.add_argument("--receipt", type=Path)
    ap.add_argument("--toolkit", type=Path, default=ROOT / "toolkit",
                    help="deprecated: verify_v2 is the release verifier")
    ap.add_argument("--verify-v2", type=Path, default=VERIFY_V2)
    a = ap.parse_args()
    try:
        summary = admit(a.stock, a.candidate, a.preset, a.catalog, a.toolkit, a.receipt, a.verify_v2)
    except ValueError as exc:
        raise SystemExit(str(exc))
    print(json.dumps({"status": summary["status"], "preset": summary["preset"],
                      "bytes": summary["bytes"], "sha256": summary["sha256"],
                      "eg_sha256": summary["eg_sha256"],
                      "verify_v2_status": summary["verify_v2_status"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
