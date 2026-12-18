#!/usr/bin/env python3
"""Lane B prototype: bake validated drop-in AF models into the r10 EG.

Isolated research builder -- NOT part of the release composite and not
the release default.  Patches exact-size model payloads at their stock
NOR container offsets in the r10 EG (SHA-256 pinned), reusing the stock
PCNNP headers verbatim, then rewrites only the EG CRC-16 trailer.
Every candidate is validated/transcoded with the companion parser in
af_models.py (shape/CRC/structure) before any byte is written; any
mismatch refuses the whole build and writes nothing.

No camera/QEMU/behaviour claim: the output is byte-form-valid only.
"""
from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import af_models as am          # companion parser/transcoder (MODEL-HOOK lane)
import zf_af_adapter as za      # EG slot derivation (Zf-adaptation lane)

R10_SHA256 = "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a"
EG_BASE = am.EG_BASE

# Slot -> candidate filename.  Exactly one variant per slot may be baked.
PCNN_BY_RESID = {
    700: "PCNNP700.BIN",
    740: "PCNNP740.BIN",
    750: "PCNNP750.BIN",
    754: "PCNNP754.BIN",
}
BIRD_VARIANTS = {"v3": "PCNNP744_V3.BIN", "v2": "PCNNP744_V2.BIN",
                 "v3cal": "PCNNP744_V3_CAL.BIN"}
QDATA_VARIANTS = {
    "qani": {"opt": "QDATA_ANI.BIN", "cal": "QDATA_ANI_CAL.BIN"},
    "qveh": {"opt": "QDATA_VEH.BIN", "cal": "QDATA_VEH_CAL.BIN"},
}
NO_SLOT_FILES = {"BIRDNP.BIN", "FACENP.BIN", "FACENP_V2.BIN",
                 "LAND5MDL.BIN", "FACEMDL_A1A.BIN", "PCNNP770.BIN"}


class Refusal(ValueError):
    pass


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def crc32(b: bytes) -> int:
    return am.crc32(b)


def eg_crc_residue(data: bytes) -> int:
    """EG CRC-16/CCITT trailer residue: 0 for a well-formed EG image."""
    return binascii.crc_hqx(bytes(data), 0)


def eg_crc16(data_without_trailer: bytes) -> int:
    return binascii.crc_hqx(bytes(data_without_trailer), 0)


def slot_for_filename(name: str) -> str:
    """Map a candidate filename to its bake slot, or refuse (no-slot models)."""
    if name in NO_SLOT_FILES:
        raise Refusal(f"{name}: no Zf slot exists; refusing to bake")
    for resid, fname in PCNN_BY_RESID.items():
        if fname == name:
            return f"PCNN ResID {resid}"
    if name in BIRD_VARIANTS.values():
        return "PCNN ResID 744"
    for key, variants in QDATA_VARIANTS.items():
        if name in variants.values():
            return f"NeuPro QDATA {key}"
    raise Refusal(f"{name}: not a known drop-in candidate filename")


def resolve_candidates(models_dir: Path, bird_variant: str, qdata_variant: str) -> dict:
    """slot-key -> Path for the 7 bake slots; refuses on any missing file."""
    wanted = {}
    for resid, fname in PCNN_BY_RESID.items():
        wanted[f"pcnn{resid}"] = fname
    wanted["pcnn744"] = BIRD_VARIANTS[bird_variant]
    for key, variants in QDATA_VARIANTS.items():
        wanted[key] = variants[qdata_variant]
    out = {}
    for slot, fname in wanted.items():
        slot_for_filename(fname)  # must be a slotted name
        found = za.find_model(models_dir, fname)
        if found is None:
            raise Refusal(f"missing candidate file for slot {slot}: {fname} in {models_dir}")
        out[slot] = found
    return out


def _diff_indices(a: bytes, b: bytes) -> list:
    out = []
    step = 1 << 20
    for base in range(0, len(a), step):
        ca, cb = a[base:base + step], b[base:base + step]
        if ca == cb:
            continue
        out.extend(base + i for i in range(len(ca)) if ca[i] != cb[i])
    return out


def _changed_ranges(a: bytes, b: bytes) -> list:
    ranges = []
    start = None
    last = None
    for i in _diff_indices(a, b):
        if start is None:
            start = i
        elif i - last > 1:
            ranges.append([start, last + 1])
            start = i
        last = i
    if start is not None:
        ranges.append([start, last + 1])
    return ranges


def census(base: bytes, baked: bytes, owned: list) -> dict:
    """Byte-diff census: every changed byte must lie in an owned range
    or in the 2-byte EG CRC trailer (rewritten after patching)."""
    if len(base) != len(baked):
        raise Refusal("length changed")
    owned_set = set()
    for lo, hi in owned:
        owned_set.update(range(lo, hi))
    trailer = {len(base) - 2, len(base) - 1}
    diffs = _diff_indices(base, baked)
    stray = [i for i in diffs if i not in owned_set and i not in trailer]
    if stray:
        raise Refusal(f"{len(stray)} changed bytes outside owned ranges, first at {stray[0]:#x}")
    return {
        "total_changed_bytes": len(diffs),
        "changed_in_owned_ranges": sum(1 for i in diffs if i in owned_set),
        "changed_in_crc_trailer": sum(1 for i in diffs if i in trailer),
        "coalesced_range_count": len(_changed_ranges(base, baked)),
        "stray_changed_bytes": 0,
    }


def build_image(base: bytes, candidates: dict, expected_sha256: str = R10_SHA256,
                derived: dict | None = None) -> tuple[bytes, dict]:
    """Patch payloads in-memory; return (image, receipt-core). Raises Refusal."""
    if sha256(base) != expected_sha256:
        raise Refusal(f"base EG SHA-256 {sha256(base)} != pinned {expected_sha256}")
    if eg_crc_residue(base) != 0:
        raise Refusal("base EG CRC-16 residue != 0")
    if derived is None:
        # derive from a temp-free in-memory Eg view
        eg = za.Eg.__new__(za.Eg)
        eg.path, eg.data = Path("<r10-eg>"), base
        derived = za.derive_slots(eg)
    if not derived["anchors_ok"]:
        raise Refusal("EG code anchors do not match Zf C3.01 layout")

    image = bytearray(base)
    entries = []
    owned = []

    for slot_key, path in sorted(candidates.items()):
        if slot_key.startswith("pcnn"):
            resid = int(slot_key[4:])
            slot = derived["pcnn_slots"][str(resid)]
            stock_container = base[slot["nor_file_off"]:slot["nor_file_off"] + slot["total"]]
            wrapped = path.read_bytes()
            # companion parser: full wrapper + body-structure validation
            try:
                transcoded = am.transcode_z8m1_pcnn(wrapped, stock_container)
            except ValueError as exc:
                raise Refusal(f"{path.name} (ResID {resid}): {exc}") from exc
            if len(transcoded) != slot["total"]:
                raise Refusal(f"{path.name}: transcoded size != stock total")
            if transcoded[:slot["hoff"]] != stock_container[:slot["hoff"]]:
                raise Refusal(f"{path.name}: transcoded header differs from stock header")
            pad = stock_container[slot["hoff"] + slot["plen"]:]
            if any(pad):
                raise Refusal(f"ResID {resid}: stock container padding is nonzero; "
                              "refusing (only payload bytes may change)")
            lo = slot["nor_file_off"] + slot["hoff"]
            hi = lo + slot["plen"]
            old_payload = base[lo:hi]
            new_payload = transcoded[slot["hoff"]:slot["hoff"] + slot["plen"]]
            if bytes(image[lo:hi]) != old_payload:
                raise Refusal(f"ResID {resid}: preimage mismatch at payload range")
            image[lo:hi] = new_payload
            owned.append([lo, hi])
            entries.append({
                "slot": f"PCNN ResID {resid}", "file": path.name,
                "nor_va": hex(slot["nor_va"]), "file_off": hex(slot["nor_file_off"]),
                "hoff": hex(slot["hoff"]), "plen": slot["plen"], "total": slot["total"],
                "patch_file_off": hex(lo), "patch_bytes": slot["plen"],
                "old_payload_sha256": sha256(old_payload),
                "old_payload_crc32": f"{crc32(old_payload):08x}",
                "new_payload_sha256": sha256(new_payload),
                "new_payload_crc32": f"{crc32(new_payload):08x}",
                "z8m1_payload_crc32": f"{crc32(wrapped[64:]):08x}",
                "span_index": slot["span_index"], "work_off": hex(slot["work_off"]),
            })
        else:  # QDATA
            slot = derived["qdata_slots"][slot_key]
            nor_off = slot["nor_file_off"]
            size = slot["size"]
            stock_blob = base[nor_off:nor_off + size]
            data = path.read_bytes()
            rep = am.parse_qdata(data)
            if rep.errors:
                raise Refusal(f"{path.name} ({slot_key}): parser errors {rep.errors}")
            if len(data) != size:
                raise Refusal(f"{path.name}: size {len(data)} != stock size {size}")
            if data[:0x40] != stock_blob[:0x40]:
                raise Refusal(f"{path.name}: head-64 differs from stock head-64")
            if bytes(image[nor_off:nor_off + size]) != stock_blob:
                raise Refusal(f"{slot_key}: preimage mismatch")
            image[nor_off:nor_off + size] = data
            owned.append([nor_off, nor_off + size])
            entries.append({
                "slot": f"NeuPro QDATA {slot_key}", "file": path.name,
                "nor_va": hex(slot["nor_va"]), "file_off": hex(nor_off),
                "hoff": "0x0", "plen": size, "total": size,
                "patch_file_off": hex(nor_off), "patch_bytes": size,
                "old_payload_sha256": sha256(stock_blob),
                "old_payload_crc32": f"{crc32(stock_blob):08x}",
                "new_payload_sha256": sha256(data),
                "new_payload_crc32": f"{crc32(data):08x}",
                "dst_off_from_dsp_base": hex(slot["dst_off_from_dsp_base"]),
            })

    # census BEFORE trailer rewrite, treating the trailer as owned-by-crc
    pre_trailer = bytes(image)
    cen = census(base, pre_trailer, owned)
    crc = eg_crc16(pre_trailer[:-2])
    image[-2:] = crc.to_bytes(2, "big")
    out = bytes(image)
    if eg_crc_residue(out) != 0:
        raise Refusal("candidate CRC-16 residue != 0 after trailer rewrite")
    # final census = pre-trailer census + trailer bytes that differ from base
    cen_final = dict(cen)
    cen_final["changed_in_crc_trailer"] = sum(
        1 for i in (len(base) - 2, len(base) - 1) if out[i] != base[i])
    cen_final["total_changed_bytes"] = (cen["changed_in_owned_ranges"]
                                        + cen_final["changed_in_crc_trailer"])
    # trailer sits far from every payload range: +1 coalesced run if changed
    cen_final["coalesced_range_count"] = cen["coalesced_range_count"] + (
        1 if cen_final["changed_in_crc_trailer"] else 0)
    core = {
        "base_sha256": sha256(base), "base_bytes": len(base),
        "eg_crc16_before": f"{eg_crc16(base[:-2]):04x}",
        "eg_crc16_after": f"{crc:04x}", "crc_residue_after": eg_crc_residue(out),
        "entries": entries, "owned_patch_ranges": owned,
        "census_pre_trailer": cen, "census": cen_final,
    }
    return out, core


def double_build(base: bytes, candidates: dict, expected_sha256: str = R10_SHA256) -> tuple[bytes, dict]:
    derived = None
    eg = za.Eg.__new__(za.Eg)
    eg.path, eg.data = Path("<r10-eg>"), base
    derived = za.derive_slots(eg)
    out1, core = build_image(base, candidates, expected_sha256, derived)
    out2, _ = build_image(base, candidates, expected_sha256, derived)
    if out1 != out2:
        raise Refusal("double build mismatch: outputs are not byte-identical")
    core["double_build"] = {"identical": True, "sha256": sha256(out1),
                            "build1_sha256": sha256(out1), "build2_sha256": sha256(out2)}
    return out1, core


def verify_baked(base: bytes, baked: bytes, entries: list) -> dict:
    """Re-parse every baked container with the stock parser (af_models)."""
    owned = []
    results = []
    for e in entries:
        lo = int(e["patch_file_off"], 16)
        n = e["patch_bytes"]
        owned.append([lo, lo + n])
        nor_off = int(e["file_off"], 16)
        if e["slot"].startswith("PCNN"):
            blob = baked[nor_off:nor_off + e["total"]]
            rep = am.parse_pcnn(blob)
            hoff = int(e["hoff"], 16)
            payload = blob[hoff:hoff + e["plen"]]
            results.append({"slot": e["slot"], "parser_ok": rep.ok, "errors": rep.errors,
                            "size_ok": len(blob) == e["total"],
                            "align_ok": e["total"] == am.align16(int(e["hoff"], 16) + e["plen"]) or e["total"] == am.align32(int(e["hoff"], 16) + e["plen"]),
                            "crc_ok": f"{crc32(payload):08x}" == e["new_payload_crc32"],
                            "header_unchanged": blob[:int(e["hoff"], 16)] == base[nor_off:nor_off + int(e["hoff"], 16)]})
        else:
            blob = baked[nor_off:nor_off + e["plen"]]
            rep = am.parse_qdata(blob)
            results.append({"slot": e["slot"], "parser_ok": rep.ok, "errors": rep.errors,
                            "size_ok": len(blob) == e["plen"], "align_ok": True,
                            "crc_ok": f"{crc32(blob):08x}" == e["new_payload_crc32"],
                            "header_unchanged": blob[:0x40] == base[nor_off:nor_off + 0x40]})
    if not all(r["parser_ok"] and r["size_ok"] and r["align_ok"] and r["crc_ok"] and r["header_unchanged"] for r in results):
        raise Refusal(f"baked verification failed: {results}")
    cen = census(base, baked, owned)
    return {"containers": results, "census": cen,
            "crc_residue": eg_crc_residue(baked), "sha256": sha256(baked)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--eg", type=Path, required=True, help="r10 EG (SHA-256 pinned by default)")
    ap.add_argument("--expected-sha256", default=R10_SHA256)
    ap.add_argument("--models-dir", type=Path, required=True)
    ap.add_argument("--bird-variant", choices=sorted(BIRD_VARIANTS), default="v3")
    ap.add_argument("--qdata-variant", choices=("opt", "cal"), default="opt")
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.output_dir.exists():
        print(f"build_r10_afmodels: refusing existing output dir {args.output_dir}", file=sys.stderr)
        return 2
    try:
        base = args.eg.read_bytes()
        candidates = resolve_candidates(args.models_dir, args.bird_variant, args.qdata_variant)
        out, core = double_build(base, candidates, args.expected_sha256)
        baked_check = verify_baked(base, out, core["entries"])
    except (Refusal, ValueError, OSError) as exc:
        print(f"build_r10_afmodels: REFUSED: {exc}", file=sys.stderr)
        return 1
    args.output_dir.mkdir(parents=True)
    target = args.output_dir / "zf-r10-afmodels.eg.bin"
    target.write_bytes(out)
    receipt = {
        "schema": "zf-r10-afmodels-bake/v1",
        "status": "PROTOTYPE - isolated from release composite; "
                  "no camera/QEMU/behaviour claim",
        "base_eg": str(args.eg), "bird_variant": args.bird_variant,
        "qdata_variant": args.qdata_variant,
        "output": target.name, "output_sha256": sha256(out),
        **core, "verify_baked": baked_check,
    }
    (args.output_dir / "afmodels-bake.receipt.json").write_text(
        json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"eg": str(target), "sha256": sha256(out),
                      "crc_residue": eg_crc_residue(out),
                      "changed_bytes": core["census"]["total_changed_bytes"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
