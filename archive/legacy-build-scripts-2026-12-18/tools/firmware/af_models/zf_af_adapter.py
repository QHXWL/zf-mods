#!/usr/bin/env python3
"""Host-side Zf (C3.01) AF subject-model adapter / validator.

Derives every Zf slot address, size and CRC from the target EG itself
(ResMap/Span tables + PCNNP/XM6NeuPro headers + loader/dispatch code
anchors), validates candidate model files against those slots, emits a
JSON load plan, and can transcode Z8M1-wrapped IPU payloads back into
stock-format PCNNP containers (stock header verbatim + payload) for a
checked firmware lane.  Stdlib only.  Nothing is written except an
explicit --out-dir (which must not already contain the outputs).

No camera, emulator or hardware claim is made by this tool: ACCEPT
means "byte-form is loadable into the Zf slot", nothing more.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

# --- Zf C3.01 layout (derived and re-verified against the EG at runtime) ---
EG_BASE = 0x40160000          # XIP load base: VA - EG_BASE = file offset
DATA_VMA = 0x0A02808000       # RW .data VMA
DATA_FILE = 0x04777000        # RW .data file offset in eg2110_030100.bi
RESMAP_VA = 0x0A02813270      # 20-byte rows {res_id, sub_id, type, index, loaded}
SPAN_VA = 0x0A02813180        # 24-byte rows {start_va, end_va, size(runtime-filled)}
WORK_BASE_PTR = 0x0A02FB3FA8  # u64: work area base addend
WORK_CFG_PTR = 0x0A02FB4028   # u64: cfg ptr; work += u32[*cfg + 0x80]
WORK_CFG_OFF = 0x80
QDATA_BASE_PTR = 0x0A02F94210  # u64: DSP (NeuPro) blob area base
IPU_VA = 0x41F70000           # CEVA-XM6 ipu contract (rank curves, gates)
IPU_GATE_OFF = 0x66578        # objgate f32, scoregate f32, nms f32, rank_floor[6] u16

# Code anchors re-checked verbatim (instruction words) before trusting tables.
# res_lookup cmp x8,#10 limit; loader cfg/base pointer materialisations;
# DSP loader dst adds (vehicle #0xc70 lsl12, animal #0xdf0 lsl12).
ANCHORS = {
    0x40C9C700: 0xF100291F,   # res_lookup: cmp x8, #10
    0x40C9C154: 0xB940814A,   # loader: ldr w10, [x10, #0x80]
    0x40C9323C: 0x9171C100,   # DSP loader vehicle dst add #0xc70, lsl #12
    0x40C932AC: 0x9177C100,   # DSP loader animal  dst add #0xdf0, lsl #12
}
QDATA_DST_OFF = {"qveh": 0xC70000, "qani": 0xDF0000}
QDATA_NOR_VA = {"qveh": 0x41D4BD80, "qani": 0x41E4A730}

# Candidate file -> Zf slot.  Variants of one slot are mutually exclusive.
# PCNNP754 is labelled by the source repo "airplane" and by Zf/Z8 RE docs
# "face/eye/head (mode 6)"; that naming conflict is unresolved, so the plan
# carries it as ResID 754 / slot2-mode6 without an effect claim.
PCNN_FILES = {
    700: ["PCNNP700.BIN"],
    740: ["PCNNP740.BIN"],
    744: ["PCNNP744_V2.BIN", "PCNNP744_V3.BIN", "PCNNP744_V3_CAL.BIN"],
    750: ["PCNNP750.BIN"],
    754: ["PCNNP754.BIN"],
}
QDATA_FILES = {
    "qani": ["QDATA_ANI.BIN", "QDATA_ANI_CAL.BIN"],
    "qveh": ["QDATA_VEH.BIN", "QDATA_VEH_CAL.BIN"],
}
# No Zf ResMap/Span slot exists for these; the adapter must refuse them.
NO_SLOT_FILES = ["BIRDNP.BIN", "FACENP.BIN", "FACENP_V2.BIN",
                 "LAND5MDL.BIN", "FACEMDL_A1A.BIN", "PCNNP770.BIN"]

# SHA-256 pins for the published YCX81/expeed7-models files (MANIFEST.json).
PINNED_SHA256 = {
    "PCNNP700.BIN": "f5b0800857bbe9aacd9e4ae0ff8da704c2f79c941d11779a7a06bc94450df556",
    "PCNNP740.BIN": "7601c2aa6877a81c729c79a21ca12973ab5905f1f440818b9fd9cb29e3d15d1b",
    "PCNNP744_V2.BIN": "608ef3d22fa15d9b7522d21735b3a87d3e41c13ae103de785b6c32a41c6b2196",
    "PCNNP744_V3.BIN": "76ac843ec014c259cb7078922aa7890ba89bbc3367da5d83ed853858c3ed2543",
    "PCNNP744_V3_CAL.BIN": "d61407d64f39bf7250652f1eec994c1c9a9e4ca4b5b1c0323cfa9cb1aad50da7",
    "PCNNP750.BIN": "943f6f89c3da241546383c5d0e1eefa3d5a7907597cddf041e5b227d3152992d",
    "PCNNP754.BIN": "ebfdf5c2a568799c7ecc74f3bfd0fadc8c0f325c96d1368c0e90c8034b332682",
    "QDATA_ANI.BIN": "a897c6798e7d9dbca3f23fb683c7c35a25c324baec45c4b67c53ab25525aade2",
    "QDATA_ANI_CAL.BIN": "78ec5b4cd42bf613a29dcd7e3978cdd0d034123f08a95f17467ab1eef384cc75",
    "QDATA_VEH.BIN": "b8a6e29584106e06206bd24bda07dc279cb5e8eb9ef9da29965cb10f7119a018",
    "QDATA_VEH_CAL.BIN": "ce48782809f706c3c978b9372a647d8d799be5959b291dfd3e58a86a6e455498",
}
Z8M1_HEADER = 64


def align_up(v: int, a: int) -> int:
    return (v + a - 1) & ~(a - 1)


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def crc32(b: bytes) -> int:
    return zlib.crc32(b) & 0xFFFFFFFF


class Eg:
    """Random-access view of a Zf EG (stock C3.01 or v2-lineage release).

    The file-offset mapping below is the stock eg2110 mapping.  The v2
    release EG has identical length/layout for all AF regions (verified
    by the anchors + table checks); any other layout refuses loudly.
    """

    def __init__(self, path: Path):
        self.path = path
        self.data = path.read_bytes()

    def off(self, va: int) -> int:
        if 0x40160000 <= va < 0x44A00000:        # XIP text/rodata window
            return va - EG_BASE
        if DATA_VMA <= va < DATA_VMA + 0x600000:  # RW .data window
            return va - DATA_VMA + DATA_FILE
        raise ValueError(f"VA {va:#x} outside EG windows")

    def read(self, va: int, n: int) -> bytes:
        o = self.off(va)
        if o < 0 or o + n > len(self.data):
            raise ValueError(f"read {va:#x}+{n} outside EG file")
        return self.data[o:o + n]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def file_off(self, va: int) -> int:
        return self.off(va)


def verify_anchors(eg: Eg) -> list[str]:
    errs = []
    for va, want in ANCHORS.items():
        got = eg.u32(va)
        if got != want:
            errs.append(f"anchor {va:#x}: got {got:#010x} want {want:#010x}")
    return errs


def derive_slots(eg: Eg) -> dict:
    """ResMap/Span/PCNN/QDATA slot table, all constants read from the EG."""
    resmap = []
    for i in range(10):  # res_lookup limit word checked in anchors: cmp x8,#10
        rid, sub, typ, idx, loaded = struct.unpack("<5I", eg.read(RESMAP_VA + 20 * i, 20))
        resmap.append({"row": i, "res_id": rid, "sub_id": sub, "type": typ,
                       "span_index": idx, "loaded_va": RESMAP_VA + 20 * i + 16})
    spans = []
    for i in range(10):
        start, end, size = struct.unpack("<QQQ", eg.read(SPAN_VA + 24 * i, 24))
        if size != 0:
            raise ValueError(f"Span[{i}].size={size:#x} nonzero in image (expected runtime-filled 0)")
        spans.append({"index": i, "start_va": start, "end_va": end,
                      "span_len": end - start,
                      "aligned_len": align_up(end - start, 32)})
    work_off = []
    acc = 0
    for s in spans:
        work_off.append(acc)
        acc += s["aligned_len"]

    slots = {}
    for row in resmap:
        rid = row["res_id"]
        if row["type"] != 3:
            continue
        sp = spans[row["span_index"]]
        hdr = eg.read(sp["start_va"], 0x30)
        if hdr[:8] != b"PCNNP\0\0\0":
            raise ValueError(f"ResID {rid} span {sp['start_va']:#x}: bad PCNNP magic {hdr[:8]!r}")
        hoff = struct.unpack_from("<I", hdr, 0x18)[0]
        plen = struct.unpack_from("<I", hdr, 0x20)[0]
        total = struct.unpack_from("<I", hdr, 0x28)[0]
        if not (hoff + plen <= total <= align_up(hoff + plen, 32)):
            raise ValueError(f"ResID {rid}: total {total} outside [hoff+plen, align32]")
        if total > sp["aligned_len"]:
            raise ValueError(f"ResID {rid}: container {total} exceeds Span slot {sp['aligned_len']}")
        fo = eg.file_off(sp["start_va"])
        body = eg.data[fo + hoff:fo + hoff + plen]
        slots[rid] = {
            "res_id": rid, "span_index": row["span_index"], "resmap_row": row["row"],
            "loaded_va": row["loaded_va"], "nor_va": sp["start_va"],
            "nor_file_off": fo, "span_len": sp["span_len"],
            "work_off": work_off[row["span_index"]],
            "hoff": hoff, "plen": plen, "total": total,
            "stock_body_crc32": f"{crc32(body):#010x}",
            "stock_body_sha256": sha256(body),
            "stock_container_sha256": sha256(eg.data[fo:fo + total]),
        }

    qdata = {}
    for key, nor in QDATA_NOR_VA.items():
        # size is the loader immediate; re-derive from the next blob boundary
        # is fragile, so take it from the candidate-independent stock header
        # span used by the DSP loader anchors (checked instruction words) and
        # cross-check the XM6NeuPro container + head CRC.
        size = eg.u32(0x40C93248) if key == "qveh" else eg.u32(0x40C932B8)
        # those VAs hold MOVZ materialisations, not the size itself; the size
        # immediates are decoded by _movz_value below.
        size = _movz_value(eg, 0x40C93248 if key == "qveh" else 0x40C932B8)
        blob = eg.read(nor, size)
        if blob[4:14] != b"XM6NeuPro\0":
            raise ValueError(f"{key} @{nor:#x}: bad XM6NeuPro magic")
        qdata[key] = {
            "key": key, "nor_va": nor, "nor_file_off": eg.file_off(nor),
            "dst_off_from_dsp_base": QDATA_DST_OFF[key], "size": size,
            "stock_crc32": f"{crc32(blob):#010x}",
            "stock_head64_crc32": f"{crc32(blob[:0x40]):#010x}",
            "stock_sha256": sha256(blob),
        }

    gates = eg.read(IPU_VA + IPU_GATE_OFF, 0x18)
    obj, score, nms = struct.unpack_from("<fff", gates, 0)
    qdata_slots = qdata
    return {
        "eg_sha256": sha256(eg.data), "eg_bytes": len(eg.data),
        "resmap_va": RESMAP_VA, "span_va": SPAN_VA,
        "work_expr": f"u64[{WORK_BASE_PTR:#x}] + u32[u64[{WORK_CFG_PTR:#x}]+{WORK_CFG_OFF:#x}]",
        "dsp_expr": f"u64[{QDATA_BASE_PTR:#x}]",
        "pcnn_slots": {str(k): v for k, v in sorted(slots.items())},
        "qdata_slots": qdata_slots,
        "ipu": {"va": IPU_VA, "gate_va": IPU_VA + IPU_GATE_OFF,
                "objgate": obj, "scoregate": score, "nms_factor": nms,
                "rank_floor": list(struct.unpack_from("<6H", gates, 12))},
        "anchors_ok": not verify_anchors(eg),
    }


def _movz_value(eg: Eg, va: int) -> int:
    """Decode MOVZ/MOVK constant materialisation at va (same rd)."""
    w0 = eg.u32(va)
    if (w0 & 0x7F800000) != 0x52800000 or ((w0 >> 21) & 3) != 0:
        raise ValueError(f"movz expected at {va:#x}, got {w0:#010x}")
    rd = w0 & 31
    value = (w0 >> 5) & 0xFFFF
    for i in range(1, 8):
        w = eg.u32(va + 4 * i)
        if (w & 0x7F800000) == 0x72800000 and (w & 31) == rd:
            value |= ((w >> 5) & 0xFFFF) << (16 * ((w >> 21) & 3))
    return value


def parse_z8m1(data: bytes) -> dict:
    if len(data) < Z8M1_HEADER or data[:4] != b"Z8M1":
        raise ValueError("not a Z8M1 file")
    u = struct.unpack_from("<16I", data, 0)
    return {"version": u[1], "field_08": u[2], "field_0c": u[3],
            "plen": u[4], "payload_crc32": u[5], "field_18": u[6],
            "hoff": u[7], "field_20": u[8], "field_24": u[9],
            "header_crc32": u[15]}


def validate_pcnn_file(path: Path, slot: dict, res_id: int, pin: bool) -> dict:
    data = path.read_bytes()
    out = {"file": path.name, "bytes": len(data), "sha256": sha256(data),
           "res_id": res_id, "decision": "REFUSE", "reasons": []}
    try:
        h = parse_z8m1(data)
    except ValueError as e:
        out["reasons"].append(str(e))
        return out
    out["z8m1"] = {k: (f"{v:#x}" if isinstance(v, int) else v) for k, v in h.items()}
    payload = data[Z8M1_HEADER:]
    checks = [
        (h["version"] == 1, f"Z8M1 version {h['version']} != 1"),
        (h["plen"] == slot["plen"], f"plen {h['plen']} != slot plen {slot['plen']}"),
        (h["hoff"] == slot["hoff"], f"hoff {h['hoff']:#x} != slot hoff {slot['hoff']:#x}"),
        (len(data) == Z8M1_HEADER + h["plen"], "file length != 64+plen (truncated or trailing bytes)"),
        (crc32(data[:0x3C]) == h["header_crc32"], "Z8M1 header CRC mismatch"),
        (len(payload) == h["plen"] and crc32(payload) == h["payload_crc32"],
         "Z8M1 payload CRC mismatch"),
    ]
    # field_20 is the ResID for 700/740/750/754 but a variant number (2/3)
    # for 744 in the published files; field_08 semantics are undocumented.
    # Policy: record both, refuse only a ResID-field mismatch where the
    # field is actually a ResID, and never trust either field as identity
    # (identity = pinned filename + size + hoff + CRCs).
    if res_id != 744 and h["field_20"] not in (0, res_id):
        checks.append((False, f"Z8M1 field_20 {h['field_20']:#x} != ResID {res_id:#x}"))
    if res_id == 744 and h["field_20"] not in (2, 3):
        checks.append((False, f"744 variant field_20 {h['field_20']} not in (2,3)"))
    if pin and path.name in PINNED_SHA256:
        checks.append((True, ""))  # placeholder replaced below
        checks[-1] = (sha256(data) == PINNED_SHA256[path.name],
                      "SHA-256 pin mismatch for published file")
    elif pin:
        out["warnings"] = ["no SHA-256 pin for this filename (pin check skipped)"]
    for ok, why in checks:
        if not ok:
            out["reasons"].append(why)
    out["payload_sha256"] = sha256(payload) if len(payload) == h["plen"] else None
    out["payload_crc32"] = f"{crc32(payload):#010x}" if payload else None
    if not out["reasons"]:
        out["decision"] = "ACCEPT"
    return out


def validate_qdata_file(path: Path, slot: dict, pin: bool) -> dict:
    data = path.read_bytes()
    out = {"file": path.name, "bytes": len(data), "sha256": sha256(data),
           "qdata": slot["key"], "decision": "REFUSE", "reasons": []}
    if len(data) != slot["size"]:
        out["reasons"].append(f"size {len(data)} != stock size {slot['size']}")
    if len(data) >= 0x40 and data[4:14] != b"XM6NeuPro\0":
        out["reasons"].append("missing XM6NeuPro container magic at +4")
    if len(data) >= 0x40 and f"{crc32(data[:0x40]):#010x}" != slot["stock_head64_crc32"]:
        out["reasons"].append("head-64 CRC differs from stock (header must be stock-identical)")
    if pin and path.name in PINNED_SHA256 and sha256(data) != PINNED_SHA256[path.name]:
        out["reasons"].append("SHA-256 pin mismatch for published file")
    if not out["reasons"]:
        out["decision"] = "ACCEPT"
    return out


def find_model(models_dir: Path, name: str) -> Path | None:
    for cand in (models_dir / name, models_dir / "ipu" / name,
                 models_dir / "neupro_s" / name, models_dir / "arm64" / name):
        if cand.is_file():
            return cand
    return None


def build_plan(eg_path: Path, models_dir: Path, pin: bool = True) -> dict:
    eg = Eg(eg_path)
    errs = verify_anchors(eg)
    if errs:
        raise SystemExit("adapter: EG anchor verification failed:\n  " + "\n  ".join(errs))
    derived = derive_slots(eg)
    entries = []
    for res_id, files in PCNN_FILES.items():
        slot = derived["pcnn_slots"][str(res_id)]
        present = [f for f in files if find_model(models_dir, f)]
        for f in present:
            v = validate_pcnn_file(find_model(models_dir, f), slot, res_id, pin)
            v.update({"slot": f"PCNN ResID {res_id}",
                      "nor_va": slot["nor_va"], "nor_file_off": slot["nor_file_off"],
                      "hoff": slot["hoff"], "plen": slot["plen"], "total": slot["total"],
                      "work_off": slot["work_off"],
                      "dst_payload_expr": f"work+{slot['work_off']:#x}+{slot['hoff']:#x}",
                      "loaded_va": slot["loaded_va"],
                      "stock_body_crc32": slot["stock_body_crc32"],
                      "restore_from_nor_va": slot["nor_va"] + slot["hoff"],
                      "container_pad_ok": slot["hoff"] + slot["plen"] <= slot["total"] <= align_up(slot["hoff"] + slot["plen"], 32)})
            entries.append(v)
        if len(present) > 1:
            entries.append({"file": ",".join(present), "res_id": res_id,
                            "decision": "REFUSE",
                            "reasons": ["multiple variants of one slot present; choose exactly one"]})
    for key, files in QDATA_FILES.items():
        slot = derived["qdata_slots"][key]
        for f in files:
            found = find_model(models_dir, f)
            if found:
                v = validate_qdata_file(found, slot, pin)
                v.update({"slot": f"NeuPro QDATA {key}",
                          "dst_expr": f"dsp+{slot['dst_off_from_dsp_base']:#x}",
                          "restore_from_nor_va": slot["nor_va"]})
                entries.append(v)
        present_q = [f for f in files if find_model(models_dir, f)]
        if len(present_q) > 1:
            entries.append({"file": ",".join(present_q), "qdata": key,
                            "decision": "REFUSE",
                            "reasons": ["multiple variants of one slot present; choose exactly one"]})
    for f in NO_SLOT_FILES:
        if find_model(models_dir, f):
            entries.append({"file": f, "decision": "REFUSE_NO_SLOT",
                            "reasons": ["no Zf ResMap/Span/DSP slot exists for this model; "
                                        "transcoding alone cannot make it loadable"]})
    return {
        "schema": "zf-af-adapter-plan/v1",
        "status": "HOST_STATIC_ONLY - no camera/QEMU claim",
        "eg": {"path": str(eg_path), "sha256": derived["eg_sha256"], "bytes": derived["eg_bytes"]},
        "derived": derived,
        "swap_gate": {
            "required_before_any_dram_write": [
                "LV off or standby (operator-confirmed until a firmware state probe is re-derived)",
                "not recording, not in a burst, subject-detection manager idle",
                "all ResMap loaded flags stable for two consecutive reads",
                "work/dsp base pointers stable for two consecutive reads"],
            "mid_run_swap": "FORBIDDEN",
            "on_gate_violation": "REFUSE (no bytes written)",
            "state_probe_addresses": "NONE PINNED - must be re-derived on Zf; do not copy Z8 constants",
        },
        "rollback": "stock payload bytes remain in NOR at restore_from_nor_va; "
                    "module STOP / Stock toggle restores them and re-verifies CRC",
        "entries": entries,
    }


def transcode(eg_path: Path, models_dir: Path, out_dir: Path, pin: bool = True) -> dict:
    """Rebuild stock-format PCNNP containers; copy accepted QDATA verbatim."""
    plan = build_plan(eg_path, models_dir, pin)
    refused = [e for e in plan["entries"] if e["decision"] != "ACCEPT"]
    if refused:
        raise SystemExit("adapter: refusing to transcode, see plan entries: "
                         + "; ".join(f"{e['file']}:{e['decision']}" for e in refused))
    if out_dir.exists() and any(out_dir.iterdir()):
        raise SystemExit(f"adapter: output dir {out_dir} is non-empty; refusing to overwrite")
    out_dir.mkdir(parents=True, exist_ok=True)
    eg = Eg(eg_path)
    written = []
    for e in plan["entries"]:
        src = find_model(models_dir, e["file"])
        if src is None:
            raise SystemExit(f"adapter: entry file vanished: {e['file']}")
        data = src.read_bytes()
        if "res_id" in e and e.get("slot", "").startswith("PCNN"):
            slot = plan["derived"]["pcnn_slots"][str(e["res_id"])]
            fo, hoff, plen, total = slot["nor_file_off"], slot["hoff"], slot["plen"], slot["total"]
            stock_container = eg.data[fo:fo + total]
            rebuilt = stock_container[:hoff] + data[Z8M1_HEADER:]
            rebuilt += stock_container[len(rebuilt):total]  # stock align32 padding verbatim
            assert len(rebuilt) == total
            assert rebuilt[hoff:hoff + plen] == data[Z8M1_HEADER:]
            dst = out_dir / f"PCNNP{e['res_id']}.stockfmt.bin"
        else:
            rebuilt = data
            dst = out_dir / e["file"]
        if dst.exists():
            raise SystemExit(f"adapter: refusing to overwrite {dst}")
        dst.write_bytes(rebuilt)
        written.append({"out": dst.name, "bytes": len(rebuilt), "sha256": sha256(rebuilt),
                        "from": e["file"]})
    receipt = {"schema": "zf-af-adapter-transcode/v1", "eg_sha256": plan["eg"]["sha256"],
               "written": written, "plan_entries": len(plan["entries"])}
    (out_dir / "transcode-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--eg", type=Path, required=True, help="Zf EG (stock C3.01 or v2 release EG)")
    ap.add_argument("--models-dir", type=Path, help="directory holding candidate model files")
    ap.add_argument("--out", type=Path, help="plan JSON output path (validate) ")
    ap.add_argument("--out-dir", type=Path, help="transcode output directory (must be empty/new)")
    ap.add_argument("--no-pin", action="store_true", help="skip published-file SHA-256 pins")
    ap.add_argument("--slots-only", action="store_true", help="print derived slot table only")
    args = ap.parse_args(argv)

    if args.slots_only:
        eg = Eg(args.eg)
        errs = verify_anchors(eg)
        if errs:
            print("anchor failures:\n  " + "\n  ".join(errs), file=sys.stderr)
            return 2
        print(json.dumps(derive_slots(eg), indent=2))
        return 0
    if not args.models_dir:
        ap.error("--models-dir is required unless --slots-only")
    if args.out_dir:
        print(json.dumps(transcode(args.eg, args.models_dir, args.out_dir,
                                     pin=not args.no_pin), indent=2))
        return 0
    plan = build_plan(args.eg, args.models_dir, pin=not args.no_pin)
    text = json.dumps(plan, indent=2) + "\n"
    if args.out:
        if args.out.exists():
            print(f"adapter: refusing to overwrite {args.out}", file=sys.stderr)
            return 2
        args.out.write_text(text)
    else:
        sys.stdout.write(text)
    return 0 if all(e["decision"] == "ACCEPT" for e in plan["entries"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
