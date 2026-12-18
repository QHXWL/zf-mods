#!/usr/bin/env python3
"""Build the Zf C3.01 compose-v2 composite EG sequentially on the r10 root.

Order (fixed, see ``stages.py``): video-r10 root -> prores-stop ->
battery-hud-r9 -> [log-fixes, native-burst, hh-depth-sync, stills-areas
pending] -> badges-log3g10 (already in root).

Reuse, not reimplementation:

* EG primitives (``off``/``read``/``encode_b``/``decode_b``/``mov64``/
  ``differing_offsets``/``_ranges``/CRC handling) come from
  ``tools/firmware/mega/build.py``.
* The battery stage is applied by transplanting its pinned artifact's
  receipt extents (artifact mode, the default -- the same receipt-verified
  delta policy as prores-stop), or by running the existing
  ``c301_battery/build.py`` builder verbatim (rebuild mode).  Compose-v2
  never writes a second battery implementation; it verifies the lane
  receipt independently and adopts the resulting image only if every extent
  preimage matches.  (Rebuild mode was briefly broken by battery-lane drift
  -- ``snor_save`` called without a defsym -- then fixed by that lane and
  its artifact rebuilt; both modes are exercised in the r2 double-build.)
* The prores-stop stage applies the pinned, receipt-verified delta from
  ``c301_prores_stop/out/``; the fix script is not re-run.

Every stage is preimage-checked against the image it is applied to.  Any
mismatch, overlapping window/extent, boot-copy endpoint shortfall, undeclared
changed byte, unknown lane or pending stage requested for application aborts
the build (no EG is written).
"""
from __future__ import annotations

import argparse
import binascii
import hashlib
import importlib.util
import json
import struct
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
TOOLS_FW = HERE.parent
for _p in (str(TOOLS_FW),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from mega import build as mega  # noqa: E402
from compose_v2 import stages as S  # noqa: E402


class ComposeError(RuntimeError):
    """A checked composition invariant failed; no composite EG is written."""


class PendingStageError(ComposeError):
    """A pending stage was requested for application before its lane landed."""


# ---------------------------------------------------------------- primitives
def sha256(data: bytes) -> str:
    return mega.sha256(data)


def file_sha256(path: Path) -> str:
    return mega.file_sha256(Path(path))


def decode_copy_end(image: bytes) -> int:
    lo, hi = struct.unpack("<II", mega.read(image, S.COPY_END_SITE, 8))
    if (lo & 0xFF800000) != 0xD2800000 or (lo >> 21) & 3 or (lo & 31) != 8:
        raise ComposeError(f"copy endpoint at {S.COPY_END_SITE:#x} is not movz x8,#lo")
    if (hi & 0xFF800000) != 0xF2800000 or ((hi >> 21) & 3) != 1 or (hi & 31) != 8:
        raise ComposeError(f"copy endpoint at {S.COPY_END_SITE:#x} is not movk x8,#hi,lsl16")
    return ((lo >> 5) & 0xFFFF) | (((hi >> 5) & 0xFFFF) << 16)


def decode_branch(image: bytes, site: int) -> int:
    return mega.decode_b(site, struct.unpack("<I", mega.read(image, site, 4))[0])


def check_crc(image: bytes, what: str) -> None:
    if binascii.crc_hqx(image, 0):
        raise ComposeError(f"{what}: EG CRC-16 residue is nonzero")


def extent(va: int, offset: int, size: int, before_sha: str, after_sha: str,
           label: str = "") -> dict:
    return {"va": va, "offset": offset, "bytes": size,
            "before_sha256": before_sha, "after_sha256": after_sha,
            "label": label}


def extent_key(e: dict) -> Tuple[int, int]:
    return (e["va"], e["bytes"])


def va_range(e: dict) -> Tuple[int, int]:
    return (e["va"], e["va"] + e["bytes"])


def overlaps(a: Tuple[int, int], b: Tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def va_from_fileoff(offset: int) -> int:
    """Inverse of mega.off: XIP below the .data LMA, .data VMA above it."""
    return offset + mega.EG_BASE if offset < 0x4777000 else offset + mega.DATA_DELTA


def changed_ranges(current: bytes, candidate: bytes) -> List[dict]:
    offsets = mega.differing_offsets(current, candidate)
    out = []
    for lo, hi in mega._ranges(offsets):
        out.append({"file_offset_lo": lo, "file_offset_hi": hi,
                    "va_xip_lo": hex(lo + mega.EG_BASE),
                    "va_xip_hi": hex(hi + mega.EG_BASE)})
    return out


# ------------------------------------------------------- checked delta apply
def apply_checked_delta(current: bytes, candidate: bytes, extents: Sequence[dict],
                        *, stage_id: str,
                        allowed_va_ranges: Sequence[Tuple[int, int]],
                        forbidden_va_ranges: Sequence[Tuple[int, int]] = (),
                        shared_va_ranges: Sequence[Tuple[int, int]] = (),
                        allowed_file_ranges: Sequence[Tuple[int, int]] = (),
                        required_copy_end: Optional[int] = None,
                        eg_size: int = mega.EG_SIZE) -> List[dict]:
    """Adopt ``candidate`` over ``current`` iff it is exactly the declared delta.

    Checks: equal size; CRC residue of both images; extents pairwise
    disjoint; every extent's before/after sha256 matches the two images;
    every differing byte (outside the CRC tail) is covered by an extent;
    every extent lies in ``allowed_va_ranges`` and does not touch a window
    owned by an earlier stage (unless inside this stage's shared sites);
    the Window-2 copy endpoint never shrinks and reaches
    ``required_copy_end``.  Returns the changed ranges.
    """
    if len(current) != eg_size or len(candidate) != eg_size:
        raise ComposeError(f"{stage_id}: image size != {eg_size}")
    check_crc(current, f"{stage_id} input")
    check_crc(candidate, f"{stage_id} output")

    file_ranges = []
    for e in extents:
        lo, hi = e["offset"], e["offset"] + e["bytes"]
        if not 0 <= lo < hi <= eg_size - 2:
            raise ComposeError(f"{stage_id}: extent {e.get('label')} outside the EG")
        if sha256(current[lo:hi]) != e["before_sha256"]:
            raise ComposeError(
                f"{stage_id}: preimage mismatch at {e['va']:#x} "
                f"(sha256 {sha256(current[lo:hi])[:16]} != "
                f"declared {e['before_sha256'][:16]})")
        if sha256(candidate[lo:hi]) != e["after_sha256"]:
            raise ComposeError(f"{stage_id}: postimage mismatch at {e['va']:#x}")
        vr = va_range(e)
        if not (any(vr[0] >= lo2 and vr[1] <= hi2 for lo2, hi2 in allowed_va_ranges)
                or any(lo >= lo2 and hi <= hi2 for lo2, hi2 in allowed_file_ranges)):
            raise ComposeError(
                f"{stage_id}: extent {e['va']:#x}+{e['bytes']} is outside every "
                f"declared window/site of this stage")
        for other in forbidden_va_ranges:
            if overlaps(vr, other) and not any(
                    vr[0] >= s0 and vr[1] <= s1 for s0, s1 in shared_va_ranges):
                raise ComposeError(
                    f"{stage_id}: extent {e['va']:#x}+{e['bytes']} overlaps a "
                    f"window owned by an earlier stage ({other[0]:#x}..{other[1]:#x})")
        for olo, ohi in file_ranges:
            if lo < ohi and olo < hi:
                raise ComposeError(f"{stage_id}: extents overlap at file offset {lo:#x}")
        file_ranges.append((lo, hi))

    differing = mega.differing_offsets(current, candidate)
    uncovered = [o for o in differing if o < eg_size - 2 and not any(
        lo <= o < hi for lo, hi in file_ranges)]
    if uncovered:
        raise ComposeError(
            f"{stage_id}: {len(uncovered)} undeclared changed byte(s), first at "
            f"file offset {uncovered[0]:#x}")

    before_end, after_end = decode_copy_end(current), decode_copy_end(candidate)
    if after_end < before_end:
        raise ComposeError(
            f"{stage_id}: boot-copy endpoint shrinks {before_end:#x} -> "
            f"{after_end:#x} (shortfall for earlier windows)")
    if required_copy_end is not None and after_end < required_copy_end:
        raise ComposeError(
            f"{stage_id}: boot-copy endpoint {after_end:#x} does not reach "
            f"required {required_copy_end:#x}")
    return changed_ranges(current, candidate)


def check_window_coverage(image: bytes, windows: Sequence[S.Window],
                          what: str) -> None:
    """Every occupied Window-2 window must end at or below the copy endpoint."""
    endpoint = decode_copy_end(image)
    for w in windows:
        if w.lo < 0x408D4000:
            continue  # XIP cave: ordinary image content, not boot-copied
        if any(mega.read(image, w.lo, w.hi - w.lo)) and endpoint < w.hi:
            raise ComposeError(
                f"{what}: copy endpoint {endpoint:#x} does not cover occupied "
                f"window {w.name} {w.lo:#x}..{w.hi:#x}")


def prior_stage_windows(upto_index: int) -> List[S.Window]:
    out: List[S.Window] = []
    for s in S.STAGES:
        if s.index < upto_index:
            out.extend(s.windows)
    return out


# ------------------------------------------------------------------- stages
def load_root(path: Optional[Path] = None) -> Tuple[bytes, Path]:
    path = Path(path) if path else Path(S.ROOT_EG_PATH)
    if not path.is_file():
        raise ComposeError(f"root EG missing: {path}")
    data = path.read_bytes()
    if len(data) != mega.EG_SIZE:
        raise ComposeError(f"root EG size {len(data)} != {mega.EG_SIZE}")
    if sha256(data) != S.ROOT_SHA256:
        raise ComposeError(f"root EG sha256 {sha256(data)} != pinned {S.ROOT_SHA256}")
    check_crc(data, "root")
    return data, path


def load_prores_extents(receipt: dict) -> List[dict]:
    extents = []
    for p in receipt["patches"]:
        before = bytes.fromhex(p["before"])
        after = bytes.fromhex(p["after"])
        if len(before) != p["bytes"] or len(after) != p["bytes"]:
            raise ComposeError("prores-stop: receipt patch length mismatch")
        extents.append(extent(int(p["va"], 16), int(p["file_offset"], 16),
                              p["bytes"], sha256(before), sha256(after),
                              p.get("desc", "prores-stop patch")))
    return extents


def apply_prores_stop(current: bytes, *, artifact_path: Optional[Path] = None,
                      receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 2: receipt-verified delta transplant.  The fix script is not run."""
    artifact_path = Path(artifact_path) if artifact_path else Path(S.PRORES_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.PRORES_RECEIPT_PATH)
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"prores-stop artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.PRORES_RECEIPT_SHA256:
        raise ComposeError("prores-stop receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    # The donor artifact was computed on the superseded r10 root; its delta
    # is transplanted onto the current (relabel) root.  Exact hex preimage
    # checks below fail closed if the relabel touched any prores site.
    if receipt["input"]["sha256"] != S.ROOT_SHA256_DONOR:
        raise ComposeError("prores-stop: receipt input is not the superseded r10 root")
    # Current image is root+runtime-delta (stage 2 already applied); the
    # exact hex preimage checks below are the binding gate (they fail
    # closed if relabel/log/runtime touched any prores site).
    if receipt["output"]["sha256"] != S.PRORES_SHA256 or receipt["crc16_residue"] != 0:
        raise ComposeError("prores-stop: receipt output identity mismatch")
    donor = artifact_path.read_bytes()
    if sha256(donor) != S.PRORES_SHA256:
        raise ComposeError(f"prores-stop artifact sha256 {sha256(donor)} != pinned")
    check_crc(donor, "prores-stop artifact")

    extents = load_prores_extents(receipt)
    if {(e["va"], e["bytes"]) for e in extents} != set(S.PRORES_EXTENTS):
        raise ComposeError("prores-stop: receipt extents != pinned extent ledger")

    # Exact hex preimages (stronger than hashes) for the cave and wait sites,
    # checked against the *current* root; postimages against the donor.
    for p, e in zip(receipt["patches"], extents):
        lo = e["offset"]
        if current[lo:lo + e["bytes"]].hex() != p["before"]:
            raise ComposeError(f"prores-stop: cave/wait preimage mismatch at {e['va']:#x}")
        if donor[lo:lo + e["bytes"]].hex() != p["after"]:
            raise ComposeError(f"prores-stop: donor postimage mismatch at {e['va']:#x}")

    # Transplant the donor delta onto the current root and re-seal CRC.
    # (On the superseded root this reproduced the donor artifact exactly;
    # on the relabel root the candidate differs only by the relabel bytes.)
    rebuilt = bytearray(current)
    for e in extents:
        lo = e["offset"]
        rebuilt[lo:lo + e["bytes"]] = donor[lo:lo + e["bytes"]]
    rebuilt[-2:] = binascii.crc_hqx(bytes(rebuilt[:-2]), 0).to_bytes(2, "big")
    candidate = bytes(rebuilt)
    check_crc(candidate, "prores-stop composite output")

    spec = S.STAGE_BY_ID["prores-stop"]
    allowed = [va_range(e) for e in extents]
    forbidden = [(w.lo, w.hi) for w in prior_stage_windows(spec.index)]
    ranges = apply_checked_delta(
        current, candidate, extents, stage_id="prores-stop",
        allowed_va_ranges=allowed, forbidden_va_ranges=forbidden,
        required_copy_end=spec.required_copy_end)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.PRORES_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "cave": {"va_lo": hex(S.PRORES_CAVE[0]), "va_hi": hex(S.PRORES_CAVE[1]),
                 "used_bytes": 308,
                 "preimage_sha256": sha256(mega.read(current, *S.PRORES_CAVE[:1],
                                                      S.PRORES_CAVE[1] - S.PRORES_CAVE[0]))},
        "wait_sites_rerouted_to_0x40d311f4": [hex(v) for v in S.PRORES_WAIT_SITES],
        "drain_site": hex(S.PRORES_DRAIN_SITE),
        "fix_script_rerun": False,
        "donor_artifact_sha256": S.PRORES_SHA256,
        "candidate_sha256_on_current_root": sha256(candidate),
        "donor_delta_transplanted_onto": S.ROOT_SHA256,
    }
    return candidate, {"extents": extents, "changed_ranges": ranges, "evidence": evidence}


def _load_battery_module():
    path = TOOLS_FW / "c301_battery" / "build.py"
    spec = importlib.util.spec_from_file_location("c301_battery_build", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def battery_extents_from_receipt(receipt: dict) -> List[dict]:
    return [extent(int(c["address"], 16), c["offset"], c["bytes"],
                   c["before_sha256"], c["after_sha256"], c.get("label", "battery"))
            for c in receipt["changes"]]


def apply_battery(current: bytes, workdir: Path, *, mode: str = "artifact",
                  root_bytes: Optional[bytes] = None,
                  base_source_path: Optional[Path] = None,
                  artifact_path: Optional[Path] = None,
                  receipt_path: Optional[Path] = None,
                  clang: str = "clang",
                  binutils_prefix: str = "aarch64-elf-") -> Tuple[bytes, dict]:
    """Stage 3: battery HUD r9 on the prores-stop output.

    ``rebuild`` runs the existing c301_battery builder on the current image;
    ``artifact`` transplants the pinned 6333c176... artifact's receipt extents
    onto the current image (identical result: the extents are disjoint from
    the prores-stop delta).  Both paths run the same independent checks.
    """
    spec = S.STAGE_BY_ID["battery-hud-r9"]
    declared = set(S.BATTERY_SITE_EXTENTS) | {(S.BATTERY_WINDOW[0],
                                              S.BATTERY_WINDOW[1] - S.BATTERY_WINDOW[0])}
    evidence: dict = {"mode": mode}
    # Delta census (final pin): pinned artifact vs donor root must differ
    # in exactly BATTERY_DELTA_BYTES (CRC tail excluded), in both modes.
    _pinned = Path(S.BATTERY_ARTIFACT_PATH).read_bytes()
    if sha256(_pinned) != S.BATTERY_SHA256:
        raise ComposeError(
            f"battery artifact sha256 {sha256(_pinned)} != final pin "
            f"{S.BATTERY_SHA256}: deliberate re-pin required")
    _donor = Path(S.ROOT_EG_PATH_DONOR).read_bytes()
    if sha256(_donor) != S.ROOT_SHA256_DONOR:
        raise ComposeError("battery census: donor root file sha256 != pinned donor")
    _census = sum(1 for a, b in zip(_pinned[:-2], _donor[:-2]) if a != b)
    if _census != S.BATTERY_DELTA_BYTES:
        raise ComposeError(
            f"battery delta census {_census} != pinned {S.BATTERY_DELTA_BYTES} bytes")

    if mode == "rebuild":
        battery = _load_battery_module()
        if base_source_path is None:
            raise ComposeError(
                "battery rebuild: explicit base_source_path required (the "
                "prores-stop intermediate on the current root; the stale "
                "donor artifact file is never silently substituted)")
        base_source_path = Path(base_source_path)
        if file_sha256(base_source_path) != sha256(current):
            raise ComposeError("battery rebuild: base source file != current stage image")
        out = workdir / "battery-r9-build"
        tmp_root = workdir / "tmp"
        tmp_root.mkdir(parents=True, exist_ok=True)
        args = SimpleNamespace(
            lane="video-r10+prores-stop", out=out, baseline=None,
            base_eg=base_source_path, expect_sha256=sha256(current),
            clang=clang, binutils_prefix=binutils_prefix, eg_only=True,
            allow_window_sha256=[])
        old_tempdir = tempfile.tempdir
        tempfile.tempdir = str(tmp_root)  # keep all build outputs under the compose tree
        try:
            receipt = battery.build(args)
        finally:
            tempfile.tempdir = old_tempdir
        candidate = Path(receipt["eg"]["path"]).read_bytes()
        receipt_file = out / "battery-build.receipt.json"
        # Pin verification for rebuild mode: every rebuilt extent's content
        # must equal the pinned lane artifact's bytes at the same offset
        # (the artifact was computed on the superseded root; battery sites
        # are disjoint from the relabel diff, and this check fails closed
        # if that ever stops being true).
        pinned_artifact = Path(S.BATTERY_ARTIFACT_PATH).read_bytes()
        if sha256(pinned_artifact) != S.BATTERY_SHA256:
            raise ComposeError(
                f"battery artifact sha256 {sha256(pinned_artifact)} != "
                f"provisional pin {S.BATTERY_SHA256}: deliberate re-pin required")
        for e in battery_extents_from_receipt(receipt):
            lo = e["offset"]
            if candidate[lo:lo + e["bytes"]] != pinned_artifact[lo:lo + e["bytes"]]:
                raise ComposeError(
                    f"battery rebuild extent at {e['va']:#x} differs from the "
                    f"pinned artifact (provisional pin {S.BATTERY_SHA256}): "
                    f"deliberate re-pin required, never silent acceptance")
        evidence.update({
            "pin_status": S.BATTERY_PIN_STATUS,
            "sha256_used": S.BATTERY_SHA256,
            "pinned_artifact_content_match": True,
            "builder": "c301_battery/build.py lane video-r10+prores-stop (existing builder)",
            "builder_output": {"path": receipt["eg"]["path"],
                               "dir": str(out), "sha256": sha256(candidate)},
            "builder_receipt": {"path": str(receipt_file),
                                "sha256": file_sha256(receipt_file)},
        })
    elif mode == "artifact":
        artifact_path = Path(artifact_path) if artifact_path else Path(S.BATTERY_ARTIFACT_PATH)
        receipt_path = Path(receipt_path) if receipt_path else Path(S.BATTERY_RECEIPT_PATH)
        artifact = artifact_path.read_bytes()
        if sha256(artifact) != S.BATTERY_SHA256:
            raise ComposeError(
                f"battery artifact sha256 {sha256(artifact)} != provisional pin "
                f"{S.BATTERY_SHA256}: the battery pin is PROVISIONAL and is "
                f"never silently updated -- review the lane receipt, then "
                f"deliberately re-pin stages.BATTERY_SHA256 and rebuild")
        receipt = json.loads(receipt_path.read_text())
        if receipt["baseline"]["sha256"] != S.ROOT_SHA256_DONOR or receipt["eg"]["sha256"] != S.BATTERY_SHA256:
            raise ComposeError("battery artifact receipt identity mismatch")
        extents0 = battery_extents_from_receipt(receipt)
        transplanted = bytearray(current)
        for e in extents0:
            lo = e["offset"]
            if sha256(artifact[lo:lo + e["bytes"]]) != e["after_sha256"]:
                raise ComposeError(f"battery artifact postimage mismatch at {e['va']:#x}")
            transplanted[lo:lo + e["bytes"]] = artifact[lo:lo + e["bytes"]]
        transplanted[-2:] = binascii.crc_hqx(bytes(transplanted[:-2]), 0).to_bytes(2, "big")
        candidate = bytes(transplanted)
        evidence.update({
            "pin_status": S.BATTERY_PIN_STATUS,
            "sha256_used": S.BATTERY_SHA256,
            "artifact": {"path": str(artifact_path), "sha256": S.BATTERY_SHA256,
                         "note": "same delta on the bare r10 root; transplanted here"},
            "artifact_receipt": {"path": str(receipt_path),
                                 "sha256": file_sha256(receipt_path)},
        })
    else:
        raise ComposeError(f"unknown battery mode {mode!r}")

    extents = battery_extents_from_receipt(receipt)
    if {extent_key(e) for e in extents} != declared:
        raise ComposeError(
            "battery: receipt extents != pinned BATTERY_SITE_EXTENTS + window ledger")

    # Rebase evidence against the image actually being patched.
    reb = receipt["rebase"]
    if reb["previous_copy_end"] != hex(decode_copy_end(current)):
        raise ComposeError("battery: previous copy-end in receipt != current image")
    if reb["previous_text"] != hex(decode_branch(current, S.TEXT_SITE)):
        raise ComposeError("battery: previous text fallback in receipt != current image")
    window_lo = S.BATTERY_WINDOW[0]
    window_bytes = S.BATTERY_WINDOW[1] - S.BATTERY_WINDOW[0]
    window_sha = sha256(mega.read(current, window_lo, window_bytes))
    if window_sha != reb["window_sha256"]:
        raise ComposeError("battery: window preimage != receipt window_sha256")
    if window_sha != sha256(bytes(window_bytes)):
        raise ComposeError("battery: window is not the known empty window")

    allowed = [(S.BATTERY_WINDOW[0], S.BATTERY_WINDOW[1])] + [
        (va, va + n) for va, n in S.BATTERY_SITE_EXTENTS]
    forbidden = [(w.lo, w.hi) for w in prior_stage_windows(spec.index)]
    shared = [(va, va + n) for _n, va, n in spec.shared_sites]
    ranges = apply_checked_delta(
        current, candidate, extents, stage_id="battery-hud-r9",
        allowed_va_ranges=allowed, forbidden_va_ranges=forbidden,
        shared_va_ranges=shared, required_copy_end=spec.required_copy_end)

    evidence.update({
        "window_preimage_sha256": window_sha,
        "window_identity": reb.get("window_identity"),
        "previous_text": reb["previous_text"],
        "previous_copy_end": reb["previous_copy_end"],
        "copy_end_after": reb["copy_end"],
        "carrier": receipt.get("carrier"),
        "symbols": receipt.get("symbols"),
    })
    return candidate, {"extents": extents, "changed_ranges": ranges, "evidence": evidence}


def stills_delta_ledger(root: bytes, artifact: bytes) -> List[dict]:
    """Canonical root->stills delta ledger (gap-0 ranges, CRC tail excluded)."""
    offsets = [o for o in mega.differing_offsets(root, artifact)
               if o < len(root) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    return [{"lo": lo, "hi": hi,
             "before_sha256": sha256(root[lo:hi]),
             "after_sha256": sha256(artifact[lo:hi])} for lo, hi in ranges]


def stills_ledger_sha256(ledger: Sequence[dict]) -> str:
    canon = json.dumps(list(ledger), sort_keys=True, separators=(",", ":"))
    return sha256(canon.encode())


def generate_stills_relocated(root: bytes) -> bytes:
    """Generate the relocated stills EG on the root via the lane machinery.

    Uses the mega relocation pattern (``mega.build_stills``): override the
    stills stage globals ``CAVE_VA``/``COPY_END_VA`` to
    ``0x408E4000``/``0x408E9000``, apply on the r10 root, restore globals.
    Deterministic; the caller pins/verifies the resulting sha256.
    """
    fw = str(TOOLS_FW / "c301_stills")
    if fw not in sys.path:
        sys.path.insert(0, fw)
    import stage as stills_stage  # noqa: E402  (c301_stills/stage.py)

    saved = (stills_stage.CAVE_VA, stills_stage.COPY_END_VA)
    stills_stage.CAVE_VA = S.STILLS_CAVE[0]
    stills_stage.COPY_END_VA = S.STILLS_CAVE[1]
    try:
        return stills_stage.apply(root)
    finally:
        stills_stage.CAVE_VA, stills_stage.COPY_END_VA = saved


def discover_stills_layout(artifact: bytes) -> dict:
    """Discover stub VA, fallback site and icon hook VAs from the artifact.

    Asserts the discovered layout equals the pinned ledger values: any
    stub-layout drift in the lane fails closed for deliberate re-pin.
    """
    stub_va = decode_branch(artifact, S.TEXT_SITE)
    if stub_va != S.STILLS_STUB_VA:
        raise ComposeError(
            f"stills: stub VA {stub_va:#x} != pinned {S.STILLS_STUB_VA:#x}")
    hits = []
    for va in range(S.STILLS_CAVE[0], S.STILLS_CAVE[1], 4):
        w = struct.unpack("<I", mega.read(artifact, va, 4))[0]
        if w >> 26 == 0x05 and mega.decode_b(va, w) == S.STILLS_FALLBACK_TARGET_STANDALONE:
            hits.append(va)
    if hits != [S.STILLS_FALLBACK_SITE]:
        raise ComposeError(
            f"stills: fallback branch sites {[hex(h) for h in hits]} != "
            f"pinned {[hex(S.STILLS_FALLBACK_SITE)]}")
    idx_pc = decode_branch(artifact, S.ICON_IDX_SITE)
    val_pc = decode_branch(artifact, S.ICON_VAL_SITE)
    return {"stub_va": stub_va, "fallback_site": hits[0],
            "icon_idx_pc": idx_pc, "icon_val_pc": val_pc}


def apply_stills(current: bytes, root: bytes, *,
                 donor_root: bytes,
                 artifact_bytes: Optional[bytes] = None,
                 artifact_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 4: relocated stills delta with integration-owned shared sites.

    The relocated EG (generated by ``generate_stills_relocated`` or supplied
    by the lane) is transplanted extent-by-extent (ledger-pinned against
    the root).  Two shared sites are *not* lane-transplanted:

    * copy-end ``0x41147D80``: relocated value 0x408E9000 would shrink the
      battery endpoint 0x408EC000, so the composite takes
      ``max(previous, required)`` and the word is left untouched;
    * text resolver ``0x40338EE8``: repointed to the stills stub, and the
      stub's single fallback branch is repointed from qmenu (0x401E7EBC,
      its standalone target) to the battery stub (0x408EB000).  Chain:
      stills -> battery -> qmenu.  Battery bytes are otherwise preserved.

    Every other delta byte must have the identical preimage on the current
    composite image as on the root (checked per byte); any other overlap
    with earlier stages is a hard failure.
    """
    if sha256(root) != S.ROOT_SHA256:
        raise ComposeError("stills: current root is not the pinned relabel root")
    if sha256(donor_root) != S.ROOT_SHA256_DONOR:
        raise ComposeError("stills: superseded root sha256 != pinned superseded r10")
    if artifact_bytes is not None:
        artifact = artifact_bytes
        artifact_origin = "caller-supplied bytes"
    elif Path(S.STILLS_ARTIFACT_PATH).is_file():
        artifact = Path(S.STILLS_ARTIFACT_PATH).read_bytes()
        artifact_origin = f"lane artifact {S.STILLS_ARTIFACT_PATH}"
    else:
        artifact = generate_stills_relocated(donor_root)
        artifact_origin = "generated via c301_stills.stage.apply on superseded root"
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.STILLS_SHA256:
        raise ComposeError(
            f"stills relocated EG sha256 {sha256(artifact)[:16]}... != pinned "
            f"{S.STILLS_SHA256[:16]}... (lane drift: deliberate re-pin required)")
    check_crc(artifact, "stills relocated EG")
    layout = discover_stills_layout(artifact)
    if decode_copy_end(donor_root) != 0x408D7000:
        raise ComposeError("stills: superseded root copy-end preimage is not 0x408d7000")
    if decode_copy_end(artifact) != S.STILLS_CAVE[1]:
        raise ComposeError("stills: artifact copy-end is not the relocated cave end")

    ledger = stills_delta_ledger(donor_root, artifact)
    if len(ledger) != S.STILLS_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.STILLS_DELTA_BYTES:
        raise ComposeError("stills: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.STILLS_LEDGER_SHA256:
        raise ComposeError("stills: root->stills delta ledger sha256 != pinned ledger")

    text_rng = (mega.off(S.TEXT_SITE), mega.off(S.TEXT_SITE) + 4)
    copy_rng = (mega.off(S.COPY_END_SITE), mega.off(S.COPY_END_SITE) + 8)
    cave_rng = (mega.off(S.STILLS_CAVE[0]), mega.off(S.STILLS_CAVE[1]))
    if any(donor_root[cave_rng[0]:cave_rng[1]]):
        raise ComposeError("stills: cave is not all-zero in the superseded root")
    if any(current[cave_rng[0]:cave_rng[1]]):
        raise ComposeError("stills: relocated cave is not zero in the current image "
                           "(an earlier stage occupies it)")

    # Preimage equivalence: wherever stills changes a byte (vs the
    # superseded root it was computed on), the composite image must still
    # hold that same byte -- except the two shared sites.  The relabel diff
    # is disjoint from the ledger (asserted in dry-run and here by loop).
    for e in ledger:
        for o in range(e["lo"], e["hi"]):
            if current[o] != donor_root[o] and not (
                    text_rng[0] <= o < text_rng[1] or copy_rng[0] <= o < copy_rng[1]):
                raise ComposeError(
                    f"stills: preimage conflict at file offset {o:#x} "
                    f"(earlier stage changed a stills preimage byte)")

    candidate = bytearray(current)
    for e in ledger:
        lo, hi = e["lo"], e["hi"]
        if overlaps((lo, hi), copy_rng) or overlaps((lo, hi), text_rng):
            continue  # integration-owned sites, handled below
        candidate[lo:hi] = artifact[lo:hi]

    # Integration: stills stub fallback -> battery stub (site discovered).
    fb_va = layout["fallback_site"]
    fb_off = mega.off(fb_va)
    standalone_fb = mega.encode_b(fb_va, S.STILLS_FALLBACK_TARGET_STANDALONE)
    if bytes(candidate[fb_off:fb_off + 4]) != standalone_fb:
        raise ComposeError("stills: stub fallback word is not the standalone qmenu branch")
    if any(current[fb_off:fb_off + 4]):
        raise ComposeError("stills: fallback site is not zero in the current image")
    candidate[fb_off:fb_off + 4] = mega.encode_b(fb_va, S.BATTERY_TEXT_VA)

    # Integration: text resolver -> stills stub (preimage is the battery word).
    if decode_branch(current, S.TEXT_SITE) != S.BATTERY_TEXT_VA:
        raise ComposeError("stills: text site does not currently target the battery stub")
    stills_text_word = mega.read(artifact, S.TEXT_SITE, 4)
    if mega.decode_b(S.TEXT_SITE, struct.unpack("<I", stills_text_word)[0]) != S.STILLS_STUB_VA:
        raise ComposeError("stills: artifact text word does not target the stills stub")
    t_off = text_rng[0]
    candidate[t_off:t_off + 4] = stills_text_word

    # Integration: copy-end = max(previous, stills required) -- unchanged here.
    end_before = decode_copy_end(current)
    end_required = decode_copy_end(artifact)
    end_after = max(end_before, end_required)
    if end_after != end_before:
        candidate[copy_rng[0]:copy_rng[1]] = mega.mov64(8, end_after)
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    check_crc(candidate_b, "stills composite output")

    # Icon hooks replay the displaced word and resume the stock accessor
    # body, so the root's in-accessor badge hooks still execute.
    idx_pc, val_pc = layout["icon_idx_pc"], layout["icon_val_pc"]
    idx_miss = mega.read(artifact, idx_pc + 18 * 4, 4)
    val_miss = mega.read(artifact, val_pc + 16 * 4, 4)
    idx_resume = mega.decode_b(idx_pc + 18 * 4, struct.unpack("<I", idx_miss)[0])
    val_resume = mega.decode_b(val_pc + 16 * 4, struct.unpack("<I", val_miss)[0])
    if (idx_resume, val_resume) != (S.ICON_IDX_SITE + 4, S.ICON_VAL_SITE + 4):
        raise ComposeError(
            f"stills: icon hook miss targets {idx_resume:#x}/{val_resume:#x}, "
            f"expected accessor resumes {S.ICON_IDX_SITE + 4:#x}/{S.ICON_VAL_SITE + 4:#x}")

    # Composite extents (current -> candidate), gap-0; integration extents
    # carry their exact postimage bytes for the independent verifier.
    offsets = [o for o in mega.differing_offsets(current, candidate_b)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    extents = []
    for lo, hi in ranges:
        e = extent(va_from_fileoff(lo), lo, hi - lo,
                   sha256(current[lo:hi]), sha256(candidate_b[lo:hi]),
                   "stills delta")
        if overlaps((lo, hi), text_rng):
            e["label"] = "integration: text resolver -> stills stub"
            e["after_hex"] = candidate_b[lo:hi].hex()
        if overlaps((lo, hi), (fb_off, fb_off + 4)):
            e["label"] = "integration: stills stub fallback -> battery stub"
            e["after_hex"] = candidate_b[lo:hi].hex()
        extents.append(e)

    spec = S.STAGE_BY_ID["stills-areas"]
    allowed_file = [(e["lo"], e["hi"]) for e in ledger
                    if not overlaps((e["lo"], e["hi"]), copy_rng)]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="stills-areas",
        allowed_va_ranges=[(S.STILLS_CAVE[0], S.STILLS_CAVE[1]),
                           (S.TEXT_SITE, S.TEXT_SITE + 4)],
        allowed_file_ranges=allowed_file,
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        shared_va_ranges=[(S.TEXT_SITE, S.TEXT_SITE + 4)],
        required_copy_end=spec.required_copy_end)

    if artifact_path is not None:
        Path(artifact_path).parent.mkdir(parents=True, exist_ok=True)
        Path(artifact_path).write_bytes(artifact)
    evidence = {
        "artifact": {"path": str(artifact_path) if artifact_path else "<generated in-memory>",
                     "sha256": S.STILLS_SHA256,
                     "origin": artifact_origin},
        "lane_stage_py_sha256": file_sha256(TOOLS_FW / "c301_stills" / "stage.py"),
        "delta_ledger": {"sha256": S.STILLS_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.STILLS_DELTA_BYTES},
        "cave": {"va_lo": hex(S.STILLS_CAVE[0]), "va_hi": hex(S.STILLS_CAVE[1]),
                 "used_end": hex(S.STILLS_CAVE_USED_END),
                 "zero_in_root": True},
        "copy_end": {"site": hex(S.COPY_END_SITE),
                     "stills_required": hex(end_required),
                     "composite_before": hex(end_before),
                     "composite_after": hex(decode_copy_end(candidate_b)),
                     "rule": "max(previous, required); standalone word "
                             f"{mega.mov64(8, end_required).hex()} not transplanted"},
        "text_chain": {"site": hex(S.TEXT_SITE),
                       "before_target": hex(S.BATTERY_TEXT_VA),
                       "after_target": hex(S.STILLS_STUB_VA),
                       "fallback_site": hex(fb_va),
                       "fallback_before_target": hex(S.STILLS_FALLBACK_TARGET_STANDALONE),
                       "fallback_after_target": hex(S.BATTERY_TEXT_VA),
                       "chain": "stills stub -> battery stub -> 0x401e7ebc (qmenu)"},
        "icon_hooks": {"idx_pc": hex(idx_pc), "val_pc": hex(val_pc),
                       "idx_resume": hex(idx_resume), "val_resume": hex(val_resume),
                       "note": "miss paths replay the displaced word and resume "
                               "the stock accessor body; r10 badge hooks preserved"},
        "generated_this_build": artifact_bytes is None,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def _movz_w(rd: int, imm: int) -> int:
    return 0x52800000 | ((imm & 0xFFFF) << 5) | rd


def _movz_x(rd: int, imm: int) -> int:
    return 0xD2800000 | ((imm & 0xFFFF) << 5) | rd


def _bcond(site: int, target: int, cond: int = 9) -> int:
    delta = target - site
    if delta % 4 or not -(1 << 20) * 4 <= delta < (1 << 20) * 4:
        raise ComposeError(f"dispatcher B.cond out of range: {site:#x} -> {target:#x}")
    return 0x54000000 | (((delta >> 2) & 0x7FFFF) << 5) | cond


def _cbz_x(rt: int, site: int, target: int) -> int:
    delta = target - site
    if delta % 4 or not -(1 << 20) * 4 <= delta < (1 << 20) * 4:
        raise ComposeError(f"dispatcher CBZ out of range: {site:#x} -> {target:#x}")
    return 0xB4000000 | (((delta >> 2) & 0x7FFFF) << 5) | rt


def build_icon_dispatchers(stills_idx_pc: int, stills_val_pc: int,
                           burst_idx_pc: int, burst_val_pc: int,
                           tone_idx_pc: Optional[int] = None,
                           tone_val_pc: Optional[int] = None) -> Tuple[bytes, bytes]:
    """Hand-encoded icon dispatchers (mega slot layout) with optional tone branch.

    Order (disjoint id sets): stills virtuals (0x7110..0x7115) -> stills
    hooks; burst virtuals (0x7020..0x7025) -> burst hooks; tone ids
    (0x0A7C/0x0A7D) -> tone stubs (only when tone pcs are given -- the
    tone stage is pending a rebuild on the current root, in which case
    tone ids fall through to the stock body like other stock ids);
    else replay the displaced movz and branch into the stock accessor
    body at +4, so the r10 in-accessor badge hooks still execute.
    Tone stubs sit ~7.6 MB away, beyond B.cond range, so each tone check
    is cmp + b.ne-skip + unconditional B trampoline.
    """
    def sub_w(rd, rn, rm):
        return 0x4B000000 | (rm << 16) | (rn << 5) | rd

    def cmp_wi(rn, imm):
        return 0x71000000 | ((imm & 0xFFF) << 10) | (rn << 5) | 31

    idx_base, val_base = S.ICON_DISPATCH_IDX_VA, S.ICON_DISPATCH_VAL_VA
    idx_words = []
    idx_checks = []  # (word_index, expected_target)
    def idx_add(w, target=None):
        if target is not None:
            idx_checks.append((len(idx_words), target))
        idx_words.append(w)
    # idx dispatcher (x0 = &id): cbz placeholder patched after layout known
    idx_add(0)
    idx_add(0xB940000A)  # ldr w10, [x0]
    idx_add(_movz_w(9, 0x7110)); idx_add(sub_w(8, 10, 9)); idx_add(cmp_wi(8, 5))
    idx_add(0, stills_idx_pc)  # b.ls stills (patched below)
    stills_idx_i = len(idx_words) - 1
    idx_add(_movz_w(9, 0x7020)); idx_add(sub_w(8, 10, 9)); idx_add(cmp_wi(8, 5))
    idx_add(0, burst_idx_pc)
    burst_idx_i = len(idx_words) - 1
    tone_idx_is = []
    if tone_idx_pc is not None:
        for tid in (0x0A7C, 0x0A7D):
            idx_add(cmp_wi(10, tid))
            idx_add(0)  # b.ne skip (patched below)
            bne_i = len(idx_words) - 1
            idx_add(struct.unpack("<I", mega.encode_b(idx_base + len(idx_words) * 4, tone_idx_pc))[0], tone_idx_pc)
            idx_words[bne_i] = _bcond(idx_base + bne_i * 4, idx_base + len(idx_words) * 4, cond=1)
            tone_idx_is.append(bne_i - 1)
    replay_idx_i = len(idx_words)
    idx_add(_movz_x(9, 0x2678))
    idx_add(struct.unpack("<I", mega.encode_b(idx_base + len(idx_words) * 4, S.ICON_IDX_SITE + 4))[0],
            S.ICON_IDX_SITE + 4)
    stock_idx_i = len(idx_words) - 1
    idx_words[stills_idx_i] = _bcond(idx_base + stills_idx_i * 4, stills_idx_pc)
    idx_words[burst_idx_i] = _bcond(idx_base + burst_idx_i * 4, burst_idx_pc)
    idx_words[0] = _cbz_x(0, idx_base, idx_base + replay_idx_i * 4)

    val_words = []
    val_checks = []
    def val_add(w, target=None):
        if target is not None:
            val_checks.append((len(val_words), target))
        val_words.append(w)
    val_add(_movz_w(9, 0x7110)); val_add(sub_w(8, 0, 9)); val_add(cmp_wi(8, 5))
    val_add(0, stills_val_pc); stills_val_i = len(val_words) - 1
    val_add(_movz_w(9, 0x7020)); val_add(sub_w(8, 0, 9)); val_add(cmp_wi(8, 5))
    val_add(0, burst_val_pc); burst_val_i = len(val_words) - 1
    if tone_val_pc is not None:
        for tid in (0x0A7C, 0x0A7D):
            val_add(cmp_wi(0, tid))
            val_add(0)
            bne_i = len(val_words) - 1
            val_add(struct.unpack("<I", mega.encode_b(val_base + len(val_words) * 4, tone_val_pc))[0], tone_val_pc)
            val_words[bne_i] = _bcond(val_base + bne_i * 4, val_base + len(val_words) * 4, cond=1)
    replay_val_i = len(val_words)
    val_add(_movz_x(8, 0x2678))
    val_add(struct.unpack("<I", mega.encode_b(val_base + len(val_words) * 4, S.ICON_VAL_SITE + 4))[0],
            S.ICON_VAL_SITE + 4)
    stock_val_i = len(val_words) - 1
    val_words[stills_val_i] = _bcond(val_base + stills_val_i * 4, stills_val_pc)
    val_words[burst_val_i] = _bcond(val_base + burst_val_i * 4, burst_val_pc)

    idx_blob = struct.pack("<%dI" % len(idx_words), *idx_words)
    val_blob = struct.pack("<%dI" % len(val_words), *val_words)
    if len(idx_blob) > val_base - idx_base or len(val_blob) > S.ICON_DISPATCH_END - val_base:
        raise ComposeError("icon dispatcher exceeds its slot")

    def _bt(blob, base, i):
        w = struct.unpack_from("<I", blob, i * 4)[0]
        if w >> 26 == 0x05:
            return mega.decode_b(base + i * 4, w)
        imm = (w >> 5) & 0x7FFFF
        if imm & 0x40000:
            imm -= 0x80000
        return base + i * 4 + imm * 4

    for blob, base, checks in ((idx_blob, idx_base, idx_checks), (val_blob, val_base, val_checks)):
        for i, want in checks:
            assert _bt(blob, base, i) == want, (base, i, want)
    assert _bt(idx_blob, idx_base, stock_idx_i) == S.ICON_IDX_SITE + 4
    assert _bt(val_blob, val_base, stock_val_i) == S.ICON_VAL_SITE + 4
    assert struct.unpack_from("<I", idx_blob, 0)[0] & 0xFF000000 == 0xB4000000  # CBZ x0 first
    assert struct.unpack_from("<I", idx_blob, replay_idx_i * 4)[0] == _movz_x(9, 0x2678)
    assert struct.unpack_from("<I", val_blob, replay_val_i * 4)[0] == _movz_x(8, 0x2678)
    return idx_blob, val_blob

def discover_burst_layout(artifact: bytes) -> dict:
    text_global = decode_branch(artifact, S.TEXT_SITE)
    if text_global != S.BURST_TEXT_GLOBAL_VA:
        raise ComposeError(f"burst: text site -> {text_global:#x}, pinned "
                           f"{S.BURST_TEXT_GLOBAL_VA:#x}")
    literal = struct.unpack("<Q", mega.read(artifact, S.BURST_TEXT_LITERAL_VA, 8))[0]
    if literal != S.STILLS_FALLBACK_TARGET_STANDALONE:
        raise ComposeError(f"burst: stub literal {literal:#x} != qmenu "
                           f"{S.STILLS_FALLBACK_TARGET_STANDALONE:#x}")
    idx_pc = decode_branch(artifact, S.ICON_IDX_SITE)
    val_pc = decode_branch(artifact, S.ICON_VAL_SITE)
    if (idx_pc, val_pc) != (S.BURST_ICON_IDX_PC, S.BURST_ICON_VAL_PC):
        raise ComposeError(f"burst: icon hook pcs {idx_pc:#x}/{val_pc:#x} != pinned "
                           f"{S.BURST_ICON_IDX_PC:#x}/{S.BURST_ICON_VAL_PC:#x}")
    local_pc = decode_branch(artifact, S.TEXT_LOCAL_SITE)
    return {"text_global": text_global, "literal_va": S.BURST_TEXT_LITERAL_VA,
            "literal": literal, "icon_idx_pc": idx_pc, "icon_val_pc": val_pc,
            "text_local": local_pc}


def apply_burst(current: bytes, donor_root: bytes, *,
                artifact_bytes: Optional[bytes] = None,
                artifact_path: Optional[Path] = None,
                receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 6: native-burst delta with integration-owned shared sites.

    Transplanted extent-by-extent from the pinned lane EG (computed on the
    superseded root; ledger-pinned).  Shared sites are NOT transplanted:

    * text resolver: -> burst global stub; the stub's fallthrough literal
      (0x408DEE88) is repointed qmenu -> stills stub, giving
      burst -> stills -> battery -> qmenu;
    * icon entries: -> compose dispatcher at 0x408E3100/0x408E3140 routing
      stills virtuals to stills hooks, burst virtuals to burst hooks, and
      everything else back into the stock accessor body (badge hooks
      preserved -- the burst resolvers replicate the stock lookup, so a
      naive transplant would bypass the r10 badge remap);
    * copy-end: max(previous, burst 0x408E3000) -- previous wins here.

    Every other delta byte must match the superseded-root preimage on the
    current image (relabel/prores/battery/stills are disjoint from it,
    verified per byte); any other overlap hard-fails.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.BURST_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.BURST_RECEIPT_PATH)
    if sha256(donor_root) != S.ROOT_SHA256_DONOR:
        raise ComposeError("burst: superseded root sha256 != pinned superseded r10")
    if not receipt_path.is_file():
        raise ComposeError(f"burst receipt missing: {receipt_path}")
    if file_sha256(receipt_path) != S.BURST_RECEIPT_SHA256:
        raise ComposeError("burst receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["base"]["sha256"] != S.ROOT_SHA256_DONOR:
        raise ComposeError("burst: receipt base is not the superseded r10 root")
    if receipt["output"]["sha256"] != S.BURST_SHA256:
        raise ComposeError("burst: receipt output identity mismatch")
    artifact = artifact_bytes if artifact_bytes is not None else artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.BURST_SHA256:
        raise ComposeError("burst artifact sha256/size != pinned candidate")
    check_crc(artifact, "burst artifact")
    layout = discover_burst_layout(artifact)
    if decode_copy_end(artifact) != 0x408E3000:
        raise ComposeError("burst: artifact copy-end is not 0x408e3000")

    ledger = stills_delta_ledger(donor_root, artifact)
    if len(ledger) != S.BURST_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.BURST_DELTA_BYTES:
        raise ComposeError("burst: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.BURST_LEDGER_SHA256:
        raise ComposeError("burst: superseded->burst delta ledger sha256 != pinned ledger")

    text_rng = (mega.off(S.TEXT_SITE), mega.off(S.TEXT_SITE) + 4)
    copy_rng = (mega.off(S.COPY_END_SITE), mega.off(S.COPY_END_SITE) + 8)
    idx_rng = (mega.off(S.ICON_IDX_SITE), mega.off(S.ICON_IDX_SITE) + 4)
    val_rng = (mega.off(S.ICON_VAL_SITE), mega.off(S.ICON_VAL_SITE) + 4)
    shared_rngs = (text_rng, copy_rng, idx_rng, val_rng)
    cave_rng = (mega.off(S.BURST_CAVE[0]), mega.off(0x408E3000))
    disp_rng = (mega.off(S.ICON_DISPATCH_IDX_VA), mega.off(S.ICON_DISPATCH_END))
    if any(current[cave_rng[0]:cave_rng[1]]):
        raise ComposeError("burst: cave is not zero in the current image")
    if any(current[disp_rng[0]:disp_rng[1]]):
        raise ComposeError("burst: icon dispatcher slot is not zero in the current image")
    if current[mega.off(S.TEXT_LOCAL_SITE):mega.off(S.TEXT_LOCAL_SITE) + 4] \
            != donor_root[mega.off(S.TEXT_LOCAL_SITE):mega.off(S.TEXT_LOCAL_SITE) + 4]:
        raise ComposeError("burst: local text site preimage differs from superseded root")

    for e in ledger:
        for o in range(e["lo"], e["hi"]):
            if current[o] != donor_root[o] and not any(
                    lo <= o < hi for lo, hi in shared_rngs):
                raise ComposeError(
                    f"burst: preimage conflict at file offset {o:#x} "
                    f"(earlier stage changed a burst preimage byte)")

    candidate = bytearray(current)
    for e in ledger:
        lo, hi = e["lo"], e["hi"]
        if any(overlaps((lo, hi), r) for r in shared_rngs):
            continue  # integration-owned sites, handled below
        candidate[lo:hi] = artifact[lo:hi]

    # Integration: text resolver -> burst global stub; stub literal -> stills stub.
    if decode_branch(current, S.TEXT_SITE) != S.STILLS_STUB_VA:
        raise ComposeError("burst: text site does not currently target the stills stub")
    candidate[text_rng[0]:text_rng[1]] = mega.encode_b(S.TEXT_SITE, layout["text_global"])
    lit_off = mega.off(layout["literal_va"])
    if struct.unpack_from("<Q", candidate, lit_off)[0] != S.STILLS_FALLBACK_TARGET_STANDALONE:
        raise ComposeError("burst: global stub literal is not the qmenu fallthrough")
    struct.pack_into("<Q", candidate, lit_off, S.STILLS_STUB_VA)

    # Integration: icon entries -> dispatcher; install dispatcher blobs.
    if decode_branch(current, S.ICON_IDX_SITE) != S.STILLS_ICON_IDX_PC or \
            decode_branch(current, S.ICON_VAL_SITE) != S.STILLS_ICON_VAL_PC:
        raise ComposeError("burst: icon entries do not currently target the stills hooks")
    candidate[idx_rng[0]:idx_rng[1]] = mega.encode_b(S.ICON_IDX_SITE, S.ICON_DISPATCH_IDX_VA)
    candidate[val_rng[0]:val_rng[1]] = mega.encode_b(S.ICON_VAL_SITE, S.ICON_DISPATCH_VAL_VA)
    _tone_on = S.STAGE_BY_ID["tone-badges"].status == "implemented"
    idx_blob, val_blob = build_icon_dispatchers(
        S.STILLS_ICON_IDX_PC, S.STILLS_ICON_VAL_PC,
        layout["icon_idx_pc"], layout["icon_val_pc"],
        S.TONE_STUB_IDX_VA if _tone_on else None,
        S.TONE_STUB_VAL_VA if _tone_on else None)
    candidate[mega.off(S.ICON_DISPATCH_IDX_VA):
              mega.off(S.ICON_DISPATCH_IDX_VA) + len(idx_blob)] = idx_blob
    candidate[mega.off(S.ICON_DISPATCH_VAL_VA):
              mega.off(S.ICON_DISPATCH_VAL_VA) + len(val_blob)] = val_blob

    # Integration: copy-end = max(previous, burst required).
    end_before = decode_copy_end(current)
    end_required = decode_copy_end(artifact)
    end_after = max(end_before, end_required)
    if end_after != end_before:
        candidate[copy_rng[0]:copy_rng[1]] = mega.mov64(8, end_after)
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    check_crc(candidate_b, "burst composite output")

    # Composite extents with integration postimages for the verifier.
    offsets = [o for o in mega.differing_offsets(current, candidate_b)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    lit_rng = (lit_off, lit_off + 8)
    extents = []
    for lo, hi in ranges:
        label = "burst delta"
        e = extent(va_from_fileoff(lo), lo, hi - lo,
                   sha256(current[lo:hi]), sha256(candidate_b[lo:hi]), label)
        hit = [r for r in (text_rng, idx_rng, val_rng, lit_rng, disp_rng)
               if overlaps((lo, hi), r)]
        if hit:
            e["label"] = "integration: burst shared site"
            e["after_hex"] = candidate_b[lo:hi].hex()
        extents.append(e)

    spec = S.STAGE_BY_ID["native-burst"]
    allowed_file = [(e["lo"], e["hi"]) for e in ledger
                    if not overlaps((e["lo"], e["hi"]), copy_rng)] + [disp_rng]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="native-burst",
        allowed_va_ranges=[(S.BURST_CAVE[0], S.BURST_CAVE[1]),
                           (S.TEXT_SITE, S.TEXT_SITE + 4),
                           (S.ICON_IDX_SITE, S.ICON_IDX_SITE + 4),
                           (S.ICON_VAL_SITE, S.ICON_VAL_SITE + 4),
                           (S.ICON_DISPATCH_IDX_VA, S.ICON_DISPATCH_END)],
        allowed_file_ranges=allowed_file,
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        shared_va_ranges=[(S.TEXT_SITE, S.TEXT_SITE + 4),
                          (S.ICON_IDX_SITE, S.ICON_IDX_SITE + 4),
                          (S.ICON_VAL_SITE, S.ICON_VAL_SITE + 4)],
        required_copy_end=spec.required_copy_end)

    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.BURST_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "delta_ledger": {"sha256": S.BURST_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.BURST_DELTA_BYTES},
        "cave": {"va_lo": hex(S.BURST_CAVE[0]), "va_hi": hex(S.BURST_CAVE[1]),
                 "zero_in_current": True},
        "copy_end": {"site": hex(S.COPY_END_SITE),
                     "burst_required": hex(end_required),
                     "composite_before": hex(end_before),
                     "composite_after": hex(decode_copy_end(candidate_b)),
                     "rule": "max(previous, required); burst word "
                             f"{mega.mov64(8, end_required).hex()} not transplanted"},
        "text_chain": {"site": hex(S.TEXT_SITE),
                       "after_target": hex(layout["text_global"]),
                       "literal_site": hex(layout["literal_va"]),
                       "literal_before": hex(layout["literal"]),
                       "literal_after": hex(S.STILLS_STUB_VA),
                       "chain": "burst global -> stills stub -> battery stub -> qmenu"},
        "icon_chain": {"dispatcher_idx": hex(S.ICON_DISPATCH_IDX_VA),
                       "dispatcher_val": hex(S.ICON_DISPATCH_VAL_VA),
                       "stills_pcs": [hex(S.STILLS_ICON_IDX_PC), hex(S.STILLS_ICON_VAL_PC)],
                       "burst_pcs": [hex(layout["icon_idx_pc"]), hex(layout["icon_val_pc"])],
                       "stock_resume": [hex(S.ICON_IDX_SITE + 4), hex(S.ICON_VAL_SITE + 4)],
                       "note": "stock ids resume the stock accessor body so r10 "
                               "badge hooks execute; naive transplant would bypass them"},
        "text_local_site": hex(S.TEXT_LOCAL_SITE),
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_popup(current: bytes, donor_root: bytes, *,
                artifact_path: Optional[Path] = None,
                receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 7: relocated popup-coverage delta (copy-end = max).

    The relocated EG (cave 0x408EE000..0x408F0000, on the superseded root)
    is transplanted extent-by-extent (ledger-pinned).  Its resolver /
    screen / commit / AF-Fn sites were verified disjoint from the relabel
    diff and from prores/battery/stills/burst extents except the shared
    copy-end site, which is integration-owned: the endpoint becomes
    max(previous, 0x408F0000).  Text/icon entry words are untouched by
    this lane (verified: identical to superseded root), so the burst /
    stills / badge chains are preserved verbatim.  Any other preimage
    divergence on the current image hard-fails.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.POPUP_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.POPUP_RECEIPT_PATH)
    if sha256(donor_root) != S.ROOT_SHA256_DONOR:
        raise ComposeError("popup: superseded root sha256 != pinned superseded r10")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"popup artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.POPUP_RECEIPT_SHA256:
        raise ComposeError("popup receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["base_sha256"] != S.ROOT_SHA256_DONOR:
        raise ComposeError("popup: receipt base is not the superseded r10 root")
    if receipt["eg"]["sha256"] != S.POPUP_SHA256:
        raise ComposeError("popup: receipt output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.POPUP_SHA256:
        raise ComposeError("popup artifact sha256/size != pinned relocated candidate")
    check_crc(artifact, "popup artifact")
    if receipt.get("cave") != "0x408ee000":
        raise ComposeError(f"popup: receipt cave {receipt.get('cave')} != 0x408ee000")
    if decode_copy_end(artifact) != S.POPUP_CAVE[1]:
        raise ComposeError("popup: artifact copy-end is not the relocated cave end")

    ledger = stills_delta_ledger(donor_root, artifact)
    if len(ledger) != S.POPUP_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.POPUP_DELTA_BYTES:
        raise ComposeError("popup: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.POPUP_LEDGER_SHA256:
        raise ComposeError("popup: superseded->popup delta ledger sha256 != pinned ledger")

    copy_rng = (mega.off(S.COPY_END_SITE), mega.off(S.COPY_END_SITE) + 8)
    cave_rng = (mega.off(S.POPUP_CAVE[0]), mega.off(S.POPUP_CAVE[1]))
    if any(donor_root[cave_rng[0]:cave_rng[1]]):
        raise ComposeError("popup: cave is not all-zero in the superseded root")
    if any(current[cave_rng[0]:cave_rng[1]]):
        raise ComposeError("popup: cave is not zero in the current image "
                           "(an earlier stage occupies it)")

    for e in ledger:
        for o in range(e["lo"], e["hi"]):
            if current[o] != donor_root[o] and not (
                    copy_rng[0] <= o < copy_rng[1]):
                raise ComposeError(
                    f"popup: preimage conflict at file offset {o:#x} "
                    f"(earlier stage changed a popup preimage byte)")

    candidate = bytearray(current)
    for e in ledger:
        lo, hi = e["lo"], e["hi"]
        if overlaps((lo, hi), copy_rng):
            continue  # integration-owned below
        candidate[lo:hi] = artifact[lo:hi]

    end_before = decode_copy_end(current)
    end_required = decode_copy_end(artifact)
    end_after = max(end_before, end_required)
    if end_after != end_before:
        candidate[copy_rng[0]:copy_rng[1]] = mega.mov64(8, end_after)
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    check_crc(candidate_b, "popup composite output")

    offsets = [o for o in mega.differing_offsets(current, candidate_b)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    extents = []
    for lo, hi in ranges:
        e = extent(va_from_fileoff(lo), lo, hi - lo,
                   sha256(current[lo:hi]), sha256(candidate_b[lo:hi]),
                   "popup delta")
        if overlaps((lo, hi), copy_rng):
            e["label"] = "integration: copy-end = max(previous, popup)"
            e["after_hex"] = candidate_b[lo:hi].hex()
        extents.append(e)

    spec = S.STAGE_BY_ID["popup-coverage"]
    allowed_file = [(e["lo"], e["hi"]) for e in ledger
                    if not overlaps((e["lo"], e["hi"]), copy_rng)]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="popup-coverage",
        allowed_va_ranges=[(S.POPUP_CAVE[0], S.POPUP_CAVE[1]),
                           (S.COPY_END_SITE, S.COPY_END_SITE + 8)],
        allowed_file_ranges=allowed_file,
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        shared_va_ranges=[(S.COPY_END_SITE, S.COPY_END_SITE + 8)],
        required_copy_end=spec.required_copy_end)

    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.POPUP_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "superseded_candidate_sha256": S.POPUP_CANDIDATE_SHA256,
        "delta_ledger": {"sha256": S.POPUP_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.POPUP_DELTA_BYTES},
        "cave": {"va_lo": hex(S.POPUP_CAVE[0]), "va_hi": hex(S.POPUP_CAVE[1]),
                 "used_end": hex(S.POPUP_CAVE_USED_END),
                 "zero_in_superseded_and_current": True},
        "copy_end": {"site": hex(S.COPY_END_SITE),
                     "popup_required": hex(end_required),
                     "composite_before": hex(end_before),
                     "composite_after": hex(decode_copy_end(candidate_b)),
                     "rule": "max(previous, popup required)"},
        "layout": receipt.get("layout"),
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_tone(current: bytes, base_2c956: bytes, *,
               artifact_path: Optional[Path] = None,
               receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 8: per-tone badge cave windows transplanted onto the composite.

    The tone candidate was built on 2c956f74 (``base_2c956``), so its
    delta ledger is vs that root; transplanting the ledger computed vs
    the runtime root would revert runtime bytes.  Only the two cave windows are
    transplanted (code+records+S-Log3 PNGs in the Log cave remainder,
    ZR Log3G10 PNGs ending at the OG cave boundary).  The 4-byte entry
    hooks are deliberately NOT transplanted: the compose icon dispatcher
    (built at the burst stage) owns the entries and already contains the
    tone branch routing 0x0A7C/0x0A7D to these stubs.  Any delta byte
    outside the cave windows (other than the excluded entry words) or any
    preimage divergence vs the current image hard-fails.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.TONE_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.TONE_RECEIPT_PATH)
    if sha256(base_2c956) != S.ROOT_SHA256_SUPERSEDED:
        raise ComposeError("tone: base argument is not the pinned 2c956 root")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"tone artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.TONE_RECEIPT_SHA256:
        raise ComposeError("tone receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["base_sha256"] != S.ROOT_SHA256_SUPERSEDED or receipt["eg_sha256"] != S.TONE_SHA256:
        raise ComposeError("tone: receipt base is not the superseded 2c956 root")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.TONE_SHA256:
        raise ComposeError("tone artifact sha256/size != pinned candidate on 892e")
    check_crc(artifact, "tone artifact")
    # Stubs in the artifact must target the pinned stub VAs (discovered).
    if decode_branch(artifact, S.ICON_IDX_SITE) != S.TONE_STUB_IDX_VA or \
            decode_branch(artifact, S.ICON_VAL_SITE) != S.TONE_STUB_VAL_VA:
        raise ComposeError("tone: artifact entry hooks do not target the pinned stubs")

    ledger = stills_delta_ledger(base_2c956, artifact)
    if len(ledger) != S.TONE_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.TONE_DELTA_BYTES:
        raise ComposeError("tone: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.TONE_LEDGER_SHA256:
        raise ComposeError("tone: root->tone delta ledger sha256 != pinned ledger")

    idx_rng = (mega.off(S.ICON_IDX_SITE), mega.off(S.ICON_IDX_SITE) + 4)
    val_rng = (mega.off(S.ICON_VAL_SITE), mega.off(S.ICON_VAL_SITE) + 4)
    code_rng = (mega.off(S.TONE_CODE_WINDOW[0]), mega.off(S.TONE_CODE_WINDOW[1]))
    asset_rng = (mega.off(S.TONE_ASSET_WINDOW[0]), mega.off(S.TONE_ASSET_WINDOW[1]))
    for name, rng in (("code cave", code_rng), ("asset cave", asset_rng)):
        if any(current[rng[0]:rng[1]]):
            raise ComposeError(f"tone: {name} is not zero in the current image")
        if any(base_2c956[rng[0]:rng[1]]):
            raise ComposeError(f"tone: {name} is not zero in the root (ledger mismatch)")

    for e in ledger:
        for o in range(e["lo"], e["hi"]):
            if current[o] != base_2c956[o] and not (
                    idx_rng[0] <= o < idx_rng[1] or val_rng[0] <= o < val_rng[1]):
                raise ComposeError(
                    f"tone: preimage conflict at file offset {o:#x} "
                    f"(earlier stage changed a tone preimage byte)")

    candidate = bytearray(current)
    for e in ledger:
        lo, hi = e["lo"], e["hi"]
        if overlaps((lo, hi), idx_rng) or overlaps((lo, hi), val_rng):
            continue  # entry hooks owned by the compose dispatcher
        candidate[lo:hi] = artifact[lo:hi]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    check_crc(candidate_b, "tone composite output")

    offsets = [o for o in mega.differing_offsets(current, candidate_b)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    extents = [extent(va_from_fileoff(lo), lo, hi - lo,
                      sha256(current[lo:hi]), sha256(candidate_b[lo:hi]),
                      "tone cave windows")
               for lo, hi in ranges]

    spec = S.STAGE_BY_ID["tone-badges"]
    allowed_file = [(e["lo"], e["hi"]) for e in ledger
                    if not overlaps((e["lo"], e["hi"]), idx_rng)
                    and not overlaps((e["lo"], e["hi"]), val_rng)]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="tone-badges",
        allowed_va_ranges=[(S.TONE_CODE_WINDOW[0], S.TONE_CODE_WINDOW[1]),
                           (S.TONE_ASSET_WINDOW[0], S.TONE_ASSET_WINDOW[1])],
        allowed_file_ranges=allowed_file,
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)

    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.TONE_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "delta_ledger": {"sha256": S.TONE_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.TONE_DELTA_BYTES},
        "code_cave": {"va_lo": hex(S.TONE_CODE_WINDOW[0]), "va_hi": hex(S.TONE_CODE_WINDOW[1]),
                      "zero_in_root_and_current": True},
        "asset_cave": {"va_lo": hex(S.TONE_ASSET_WINDOW[0]), "va_hi": hex(S.TONE_ASSET_WINDOW[1]),
                       "zero_in_root_and_current": True},
        "entry_hooks": {"transplanted": False,
                        "note": "entries stay owned by the compose dispatcher; "
                                "tone branch routes 0x0A7C/0x0A7D to the tone stubs",
                        "stub_idx": hex(S.TONE_STUB_IDX_VA),
                        "stub_val": hex(S.TONE_STUB_VAL_VA)},
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def discover_hh_layout(artifact: bytes) -> dict:
    stub = decode_branch(artifact, S.TEXT_SITE)
    if stub != S.HH_TEXT_STUB_VA:
        raise ComposeError(f"hh: text stub {stub:#x} != pinned {S.HH_TEXT_STUB_VA:#x}")
    hits = []
    for va in range(stub, stub + 0x200, 4):
        w = struct.unpack("<I", mega.read(artifact, va, 4))[0]
        if w >> 26 == 0x05 and mega.decode_b(va, w) == S.STILLS_FALLBACK_TARGET_STANDALONE:
            hits.append(va)
    if hits != [S.HH_TEXT_FALLBACK_SITE]:
        raise ComposeError(f"hh: fallthrough sites {[hex(h) for h in hits]} != "
                           f"pinned {[hex(S.HH_TEXT_FALLBACK_SITE)]}")
    return {"text_stub": stub, "fallback_site": hits[0]}


def apply_hh(current: bytes, donor_root: bytes, *,
             artifact_path: Optional[Path] = None,
             receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 9: H/H+ depth/Sync/summary delta with text-chain integration.

    The candidate was built on the donor root (55ad3598); every delta
    preimage byte was re-verified identical on the current root (892e01af)
    before transplant (dry-run + the per-byte loop below against the
    current image -- any divergence hard-fails; the delta is never
    transplanted blind).  Shared sites: text resolver (HH stub chained
    in front of the burst global stub) and copy-end (max rule; popup
    endpoint 0x408F0000 retained).
    Icon entries are untouched by this lane; the parent-summary stub
    sets row fields directly and calls the stock summary first, so it
    composes with the compose icon/text dispatchers.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.HH_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.HH_RECEIPT_PATH)
    if sha256(donor_root) != S.ROOT_SHA256_DONOR:
        raise ComposeError("hh: donor root sha256 != pinned donor root 55ad3598")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"hh artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.HH_RECEIPT_SHA256:
        raise ComposeError("hh receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["input_sha256"] != S.ROOT_SHA256_DONOR:
        raise ComposeError("hh: receipt base is not the donor root")
    if receipt["eg_sha256"] != S.HH_SHA256:
        raise ComposeError("hh: receipt output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.HH_SHA256:
        raise ComposeError("hh artifact sha256/size != pinned candidate")
    check_crc(artifact, "hh artifact")
    layout = discover_hh_layout(artifact)
    if decode_copy_end(artifact) != S.HH_RELEASE_WINDOW[1]:
        raise ComposeError("hh: artifact copy-end is not the release window end")
    if mega.read(artifact, S.ICON_IDX_SITE, 4) != mega.read(donor_root, S.ICON_IDX_SITE, 4) or \
            mega.read(artifact, S.ICON_VAL_SITE, 4) != mega.read(donor_root, S.ICON_VAL_SITE, 4):
        raise ComposeError("hh: artifact unexpectedly rewrites icon entry words")

    ledger = stills_delta_ledger(donor_root, artifact)
    if len(ledger) != S.HH_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.HH_DELTA_BYTES:
        raise ComposeError("hh: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.HH_LEDGER_SHA256:
        raise ComposeError("hh: donor->hh delta ledger sha256 != pinned ledger")

    text_rng = (mega.off(S.TEXT_SITE), mega.off(S.TEXT_SITE) + 4)
    copy_rng = (mega.off(S.COPY_END_SITE), mega.off(S.COPY_END_SITE) + 8)
    for name, rng in (("install window", (mega.off(S.HH_INSTALL_WINDOW[0]),
                                          mega.off(S.HH_INSTALL_WINDOW[1]))),
                      ("release window", (mega.off(S.HH_RELEASE_WINDOW[0]),
                                          mega.off(S.HH_RELEASE_WINDOW[1])))):
        if any(current[rng[0]:rng[1]]):
            raise ComposeError(f"hh: {name} is not zero in the current image")
        if any(donor_root[rng[0]:rng[1]]):
            raise ComposeError(f"hh: {name} is not zero in the donor root (ledger mismatch)")

    for e in ledger:
        for o in range(e["lo"], e["hi"]):
            if current[o] != donor_root[o] and not (
                    text_rng[0] <= o < text_rng[1] or copy_rng[0] <= o < copy_rng[1]):
                raise ComposeError(
                    f"hh: preimage conflict at file offset {o:#x} "
                    f"(earlier stage / new root changed a hh preimage byte)")

    candidate = bytearray(current)
    for e in ledger:
        lo, hi = e["lo"], e["hi"]
        if overlaps((lo, hi), text_rng) or overlaps((lo, hi), copy_rng):
            continue  # integration-owned below
        candidate[lo:hi] = artifact[lo:hi]

    # Integration: text -> HH stub; HH fallthrough -> burst global stub.
    if decode_branch(current, S.TEXT_SITE) != S.BURST_TEXT_GLOBAL_VA:
        raise ComposeError("hh: text site does not currently target the burst global stub")
    candidate[text_rng[0]:text_rng[1]] = mega.encode_b(S.TEXT_SITE, layout["text_stub"])
    fb_va = layout["fallback_site"]
    fb_off = mega.off(fb_va)
    if bytes(candidate[fb_off:fb_off + 4]) != mega.encode_b(fb_va, S.STILLS_FALLBACK_TARGET_STANDALONE):
        raise ComposeError("hh: stub fallthrough is not the standalone qmenu branch")
    candidate[fb_off:fb_off + 4] = mega.encode_b(fb_va, S.BURST_TEXT_GLOBAL_VA)

    end_before = decode_copy_end(current)
    end_required = decode_copy_end(artifact)
    end_after = max(end_before, end_required)
    if end_after != end_before:
        candidate[copy_rng[0]:copy_rng[1]] = mega.mov64(8, end_after)
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    check_crc(candidate_b, "hh composite output")

    offsets = [o for o in mega.differing_offsets(current, candidate_b)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    extents = []
    for lo, hi in ranges:
        e = extent(va_from_fileoff(lo), lo, hi - lo,
                   sha256(current[lo:hi]), sha256(candidate_b[lo:hi]),
                   "hh delta")
        if overlaps((lo, hi), text_rng) or overlaps((lo, hi), (fb_off, fb_off + 4)):
            e["label"] = "integration: hh text chain"
            e["after_hex"] = candidate_b[lo:hi].hex()
        extents.append(e)

    spec = S.STAGE_BY_ID["hh-depth-sync"]
    allowed_file = [(e["lo"], e["hi"]) for e in ledger
                    if not overlaps((e["lo"], e["hi"]), copy_rng)]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="hh-depth-sync",
        allowed_va_ranges=[(S.HH_INSTALL_WINDOW[0], S.HH_INSTALL_WINDOW[1]),
                           (S.HH_RELEASE_WINDOW[0], S.HH_RELEASE_WINDOW[1]),
                           (S.TEXT_SITE, S.TEXT_SITE + 4),
                           (S.COPY_END_SITE, S.COPY_END_SITE + 8)],
        allowed_file_ranges=allowed_file,
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        shared_va_ranges=[(S.TEXT_SITE, S.TEXT_SITE + 4),
                          (S.COPY_END_SITE, S.COPY_END_SITE + 8)],
        required_copy_end=spec.required_copy_end)

    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.HH_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "delta_ledger": {"sha256": S.HH_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.HH_DELTA_BYTES},
        "preimages_vs_892e": "every delta byte identical on donor and current root "
                             "(per-byte loop vs current image passed)",
        "copy_end": {"site": hex(S.COPY_END_SITE),
                     "hh_required": hex(end_required),
                     "composite_before": hex(end_before),
                     "composite_after": hex(decode_copy_end(candidate_b)),
                     "rule": "max(previous, hh required); popup 0x408f0000 retained"},
        "text_chain": {"site": hex(S.TEXT_SITE),
                       "after_target": hex(layout["text_stub"]),
                       "fallback_site": hex(fb_va),
                       "fallback_after_target": hex(S.BURST_TEXT_GLOBAL_VA),
                       "chain": "hh stub -> burst global -> stills -> battery -> qmenu"},
        "summary_stub": {"va": "0x408eda00", "vtable_slot": "0x0a028ea338",
                         "note": "sets row value/icon fields directly after calling "
                                 "stock summary; no icon-entry hook (dispatcher-safe)"},
        "my_menu_limitation": "items 0x46a0..0x46a4 absent from My Menu catalog; "
                              "pages 0x1B/0x1E3 not in My Menu bucket -- H/H+ rows "
                              "cannot be enrolled in My Menu (menu-page path only)",
        "carrier": receipt.get("carrier"),
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_runtime(current: bytes, root: bytes, *,
                  base_892e: bytes,
                  artifact_bytes: Optional[bytes] = None,
                  artifact_path: Optional[Path] = None,
                  receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 2: Fenestra runtime deadline delta transplanted onto the root.

    The lane artifact (380f4daa...) was built on 892e01af; its delta vs
    892e is ledger-pinned (148 B excl CRC tail / 12 ranges; 150 B / 13
    ranges incl tail per lane HANDOFF), confined to the Fenestra core
    within lane-receipt-declared sites.  Every preimage byte is re-checked
    against the current image (the 95cb root differs from 892e only in the
    disjoint log-fix region); any divergence hard-fails.  Copy-end is
    unchanged.  Adopt-as-root of a future 95cb-based runtime build would
    be equivalent (re-pin then).
    """
    if sha256(base_892e) != S.ROOT_SHA256_892E:
        raise ComposeError("runtime: base_892e argument is not the pinned 892e01af root")
    if sha256(current) != sha256(root):
        raise ComposeError("runtime: stage must apply directly on the root image")
    artifact_path = Path(artifact_path or S.RUNTIME_ARTIFACT_PATH or ".")
    receipt_path = Path(receipt_path or S.RUNTIME_RECEIPT_PATH or ".")
    if not receipt_path.is_file():
        raise ComposeError(f"runtime receipt missing: {receipt_path}")
    if S.RUNTIME_RECEIPT_SHA256 and file_sha256(receipt_path) != S.RUNTIME_RECEIPT_SHA256:
        raise ComposeError("runtime receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["application"]["sha256"] != S.ROOT_SHA256_892E:
        raise ComposeError("runtime: receipt base is not 892e01af")
    if receipt["output"]["sha256"] != S.RUNTIME_SHA256:
        raise ComposeError("runtime: receipt output identity mismatch")
    artifact = artifact_bytes if artifact_bytes is not None else artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.RUNTIME_SHA256:
        raise ComposeError("runtime artifact sha256/size != pinned lane candidate")
    check_crc(artifact, "runtime artifact")

    declared: List[Tuple[int, int]] = []
    for e in receipt.get("edits") or receipt.get("changes") or []:
        va = int(e["va"], 16)
        declared.append((va, va + int(e["bytes"])))

    ledger = stills_delta_ledger(base_892e, artifact)
    if len(ledger) != S.RUNTIME_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.RUNTIME_DELTA_BYTES:
        raise ComposeError("runtime: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.RUNTIME_LEDGER_SHA256:
        raise ComposeError("runtime: 892e->runtime delta ledger sha256 != pinned ledger")
    core_lo, core_hi = S.FENESTRA_CORE
    for e in ledger:
        vlo = va_from_fileoff(e["lo"])
        vhi = va_from_fileoff(e["hi"] - 1) + 1
        if not (core_lo <= vlo and vhi <= core_hi):
            raise ComposeError(
                f"runtime: delta at {vlo:#x} lies outside the Fenestra core")
        if declared:
            _merged: List[Tuple[int, int]] = []
            for dlo, dhi in sorted(declared):
                if _merged and dlo <= _merged[-1][1]:
                    _merged[-1] = (_merged[-1][0], max(_merged[-1][1], dhi))
                else:
                    _merged.append((dlo, dhi))
            if not any(vlo >= dlo and vhi <= dhi for dlo, dhi in _merged):
                raise ComposeError(
                    f"runtime: delta at {vlo:#x} is outside lane-declared runtime sites")
        for o in range(e["lo"], e["hi"]):
            if current[o] != base_892e[o]:
                raise ComposeError(
                    f"runtime: preimage conflict at file offset {o:#x} "
                    f"(current root changed a runtime preimage byte)")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    check_crc(candidate_b, "runtime composite output")
    if decode_copy_end(candidate_b) != decode_copy_end(current):
        raise ComposeError("runtime: copy endpoint changed (must be unchanged)")

    offsets = [o for o in mega.differing_offsets(current, candidate_b)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    extents = [extent(va_from_fileoff(lo), lo, hi - lo,
                      sha256(current[lo:hi]), sha256(candidate_b[lo:hi]),
                      "runtime deadline delta")
               for lo, hi in ranges]
    spec = S.STAGE_BY_ID["runtime-deadline"]
    allowed_file = [(e["lo"], e["hi"]) for e in ledger]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="runtime-deadline",
        allowed_va_ranges=[S.FENESTRA_CORE],
        allowed_file_ranges=allowed_file,
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)
    all_diffs = mega.differing_offsets(base_892e, artifact)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.RUNTIME_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "delta_ledger": {"sha256": S.RUNTIME_LEDGER_SHA256,
                         "ranges_excl_crc_tail": len(ledger),
                         "bytes_excl_crc_tail": sum(e["hi"] - e["lo"] for e in ledger),
                         "bytes_incl_crc_tail": len(all_diffs)},
        "core_check": {"range": [hex(core_lo), hex(core_hi)],
                       "declared_sites": [[hex(a), hex(b)] for a, b in declared],
                       "delta_confined_to_core": True,
                       "copy_end_unchanged": hex(decode_copy_end(candidate_b))},
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}

def apply_starfix(current: bytes, base_2c956: bytes, *,
                  artifact_path: Optional[Path] = None,
                  receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 3: starred-tier label suffix delta vs the 2c956 root.

    The candidate was built on 2c956f74 (``base_2c956``); its delta is
    ledger-pinned vs that root and transplanted extent-by-extent.  One
    small range lands inside the root Window-2 core (QM pool word at
    0x408D4900) -- preimage-checked like every other byte and declared
    integration-shared with the root window.  Text/icon entry words are
    untouched by this lane (verified), so tone/HH text routing is
    preserved.  Any preimage divergence on the current image fails closed.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.STARFIX_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.STARFIX_RECEIPT_PATH)
    if sha256(base_2c956) != S.ROOT_SHA256_SUPERSEDED:
        raise ComposeError("starfix: base argument is not the pinned 2c956 root")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"starfix artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.STARFIX_RECEIPT_SHA256:
        raise ComposeError("starfix receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["base_sha256"] != S.ROOT_SHA256_SUPERSEDED or receipt["eg_sha256"] != S.STARFIX_SHA256:
        raise ComposeError("starfix: receipt base is not the superseded 2c956 root")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.STARFIX_SHA256:
        raise ComposeError("starfix artifact sha256/size != pinned candidate")
    check_crc(artifact, "starfix artifact")

    ledger = stills_delta_ledger(base_2c956, artifact)
    if len(ledger) != S.STARFIX_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.STARFIX_DELTA_BYTES:
        raise ComposeError("starfix: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.STARFIX_LEDGER_SHA256:
        raise ComposeError("starfix: root->starfix delta ledger sha256 != pinned ledger")

    for e in ledger:
        for o in range(e["lo"], e["hi"]):
            if current[o] != base_2c956[o]:
                raise ComposeError(
                    f"starfix: preimage conflict at file offset {o:#x} "
                    f"(earlier stage changed a starfix preimage byte)")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    check_crc(candidate_b, "starfix composite output")

    offsets = [o for o in mega.differing_offsets(current, candidate_b)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    extents = [extent(va_from_fileoff(lo), lo, hi - lo,
                      sha256(current[lo:hi]), sha256(candidate_b[lo:hi]),
                      "starfix label delta")
               for lo, hi in ranges]

    spec = S.STAGE_BY_ID["starfix"]
    prior_windows = [(w.lo, w.hi) for w in prior_stage_windows(spec.index)]
    shared = [va_range(e) for e in extents
              if any(overlaps(va_range(e), w) for w in prior_windows)]
    allowed_file = [(e["lo"], e["hi"]) for e in ledger]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="starfix",
        allowed_va_ranges=[va_range(e) for e in extents],
        allowed_file_ranges=allowed_file,
        forbidden_va_ranges=prior_windows,
        shared_va_ranges=shared,
        required_copy_end=None)

    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.STARFIX_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "delta_ledger": {"sha256": S.STARFIX_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.STARFIX_DELTA_BYTES},
        "mechanism": receipt.get("mechanism"),
        "root_window_shared_ranges": [[hex(a), hex(b)] for a, b in shared],
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_tone_catalog(current: bytes, root: bytes, *,
                       artifact_path: Optional[Path] = None,
                       receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 3: Tone Mode row catalog fix delta vs the current root.

    The candidate was built on the current root (f73e27fe); its delta is
    ledger-pinned vs that root and transplanted extent-by-extent.  Every
    preimage byte is re-checked against the current image (runtime delta
    already applied is disjoint, measured); any divergence hard-fails.
    No code/entry changes -- data records only.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.CATALOG_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.CATALOG_RECEIPT_PATH)
    if sha256(root) != S.ROOT_SHA256:
        raise ComposeError("tone-catalog: root argument is not the pinned current root")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"tone-catalog artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.CATALOG_RECEIPT_SHA256:
        raise ComposeError("tone-catalog receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["input"]["sha256"] != S.ROOT_SHA256 or receipt["output"]["sha256"] != S.CATALOG_SHA256:
        raise ComposeError("tone-catalog: receipt input/output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.CATALOG_SHA256:
        raise ComposeError("tone-catalog artifact sha256/size != pinned candidate")
    check_crc(artifact, "tone-catalog artifact")

    ledger = stills_delta_ledger(root, artifact)
    if len(ledger) != S.CATALOG_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.CATALOG_DELTA_BYTES:
        raise ComposeError("tone-catalog: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.CATALOG_LEDGER_SHA256:
        raise ComposeError("tone-catalog: root->catalog delta ledger sha256 != pinned ledger")

    for e in ledger:
        for o in range(e["lo"], e["hi"]):
            if current[o] != root[o]:
                raise ComposeError(
                    f"tone-catalog: preimage conflict at file offset {o:#x} "
                    f"(earlier stage changed a catalog preimage byte)")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    check_crc(candidate_b, "tone-catalog composite output")

    offsets = [o for o in mega.differing_offsets(current, candidate_b)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    extents = [extent(va_from_fileoff(lo), lo, hi - lo,
                      sha256(current[lo:hi]), sha256(candidate_b[lo:hi]),
                      "tone-catalog delta")
               for lo, hi in ranges]
    spec = S.STAGE_BY_ID["tone-catalog"]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="tone-catalog",
        allowed_va_ranges=[va_range(e) for e in extents],
        allowed_file_ranges=[(e["lo"], e["hi"]) for e in ledger],
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)

    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.CATALOG_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "delta_ledger": {"sha256": S.CATALOG_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.CATALOG_DELTA_BYTES},
        "catalog_records": receipt.get("catalog_records"),
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_tone_visibility(current: bytes, *,
                          artifact_path: Optional[Path] = None,
                          receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 14: Tone-row visibility override (single word + CRC reseal).

    The candidate was built on the r23 composite; its diff vs r23 is
    exactly the word at 0x4057CDF8 (cset w1,eq -> mov w1,#1) plus the CRC
    tail.  Transplanting that word onto the current image and resealing
    must reproduce the pinned candidate byte-for-byte -- any divergence
    (different base image) hard-fails.  Stock enables the Tone row only
    when the effective tone is HLG; the override forces the warm enabled
    template (icon 0x125C) for every ft with a Tone page.  Page binding
    0x10E is untouched.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.VISIBILITY_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.VISIBILITY_RECEIPT_PATH)
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"tone-visibility artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.VISIBILITY_RECEIPT_SHA256:
        raise ComposeError("tone-visibility receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["output"]["sha256"] != S.VISIBILITY_SHA256:
        raise ComposeError("tone-visibility: receipt output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.VISIBILITY_SHA256:
        raise ComposeError("tone-visibility artifact sha256/size != pinned candidate")
    check_crc(artifact, "tone-visibility artifact")

    word_off = mega.off(S.VISIBILITY_WORD_VA)
    before = struct.pack("<I", S.VISIBILITY_BEFORE_WORD)
    after = struct.pack("<I", S.VISIBILITY_AFTER_WORD)
    if current[word_off:word_off + 4] != before:
        raise ComposeError(
            f"tone-visibility: word at {S.VISIBILITY_WORD_VA:#x} is "
            f"{current[word_off:word_off+4].hex()}, expected stock cset {before.hex()}")
    if artifact[word_off:word_off + 4] != after:
        raise ComposeError("tone-visibility: artifact word is not mov w1,#1")

    candidate = bytearray(current)
    candidate[word_off:word_off + 4] = after
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    if candidate_b != artifact:
        raise ComposeError(
            "tone-visibility: transplant does not reproduce the pinned "
            "candidate (base image differs from r23 composite)")
    extents = [extent(S.VISIBILITY_WORD_VA, word_off, 4,
                      sha256(before), sha256(after),
                      "tone visibility override word")]
    spec = S.STAGE_BY_ID["tone-visibility"]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="tone-visibility",
        allowed_va_ranges=[(S.VISIBILITY_WORD_VA, S.VISIBILITY_WORD_VA + 4)],
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.VISIBILITY_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "word": {"va": hex(S.VISIBILITY_WORD_VA),
                 "before": hex(S.VISIBILITY_BEFORE_WORD),
                 "after": hex(S.VISIBILITY_AFTER_WORD)},
        "reproduces_candidate_byte_for_byte": True,
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_tone_rowfix(current: bytes, *,
                      artifact_path: Optional[Path] = None,
                      receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 15: Tone-row list-build fix (7-byte delta on the r24 composite).

    The candidate was built on the r24 composite EG; transplanting its
    ledger ranges onto the current image and resealing CRC must reproduce
    the pinned candidate byte-for-byte (asserted) -- any base divergence
    hard-fails.  Fields: help + long-label -> 0xFFFF, class -> 0x10104D
    (stock photo Tone parent donor clone); icon 0x133B kept.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.ROWFIX_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.ROWFIX_RECEIPT_PATH)
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"tone-rowfix artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.ROWFIX_RECEIPT_SHA256:
        raise ComposeError("tone-rowfix receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["input"]["sha256"] != S.ROWFIX_BASE_SHA256 or \
            receipt["output"]["sha256"] != S.ROWFIX_SHA256:
        raise ComposeError("tone-rowfix: receipt input/output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.ROWFIX_SHA256:
        raise ComposeError("tone-rowfix artifact sha256/size != pinned candidate")
    check_crc(artifact, "tone-rowfix artifact")

    # Ledger vs the r24 base image (reconstructed from the current image
    # by reversing the artifact delta would be circular; instead compute
    # ranges from artifact-vs-current directly and pin-check their shape
    # via the candidate reproduction assert below plus count assertions).
    offsets = [o for o in mega.differing_offsets(current, artifact)
               if o < len(current) - 2]
    ranges: List[Tuple[int, int]] = []
    for v in sorted(offsets):
        if ranges and v == ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], v + 1)
        else:
            ranges.append((v, v + 1))
    if len(ranges) != S.ROWFIX_DELTA_RANGES or \
            sum(hi - lo for lo, hi in ranges) != S.ROWFIX_DELTA_BYTES:
        raise ComposeError(
            f"tone-rowfix: delta shape {len(ranges)} ranges/"
            f"{sum(hi-lo for lo, hi in ranges)} B != pinned "
            f"{S.ROWFIX_DELTA_RANGES}/{S.ROWFIX_DELTA_BYTES}")
    ledger = [{"lo": lo, "hi": hi,
               "before_sha256": sha256(current[lo:hi]),
               "after_sha256": sha256(artifact[lo:hi])} for lo, hi in ranges]
    if sha256(json.dumps(ledger, sort_keys=True, separators=(",", ":")).encode()) \
            != S.ROWFIX_LEDGER_SHA256:
        raise ComposeError("tone-rowfix: delta ledger sha256 != pinned ledger")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    if candidate_b != artifact:
        raise ComposeError(
            "tone-rowfix: transplant does not reproduce the pinned candidate "
            "(base image differs from r24 composite)")
    extents = [extent(va_from_fileoff(e["lo"]), e["lo"], e["hi"] - e["lo"],
                      e["before_sha256"], e["after_sha256"], "tone-rowfix delta")
               for e in ledger]
    spec = S.STAGE_BY_ID["tone-rowfix"]
    allowed_file = [(e["lo"], e["hi"]) for e in ledger]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="tone-rowfix",
        allowed_va_ranges=[va_range(e) for e in extents],
        allowed_file_ranges=allowed_file,
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.ROWFIX_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "base_r24_sha256": receipt["input"]["sha256"],
        "delta_ledger": {"sha256": S.ROWFIX_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.ROWFIX_DELTA_BYTES},
        "discriminator": "find_row(0x3028) null on r24 vs non-null here proves "
                         "build-time exclusion fixed; if non-null but invisible, "
                         "next suspects icon 0x133B->0 and setter cells +0xD0/+0xD8/+0xE0",
        "reproduces_candidate_byte_for_byte": True,
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_tone_visibility_fix(current: bytes, *,
                              artifact_path: Optional[Path] = None,
                              receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 16: tone visibility setter fix (cave + call word + icon word).

    The candidate was built on the r24 composite (base sha pinned); its
    delta vs that base is ledger-pinned and transplanted onto the current
    image, then CRC-resealed -- the result must reproduce the pinned
    candidate byte-for-byte (asserted).  The cave (48 B at 0x4019C23C,
    in the free zero run after Log code) calls the real visibility
    setter/thunk for item 0x3028; the call-site word at 0x4057CE00
    branches (B, not BL) to it; the row icon word is cleared by the lane
    candidate (measured in the delta).  Any base divergence hard-fails.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.VISFIX_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.VISFIX_RECEIPT_PATH)
    if sha256(current) != S.VISFIX_BASE_SHA256:
        raise ComposeError(
            f"tone-visibility-fix: current image sha256 {sha256(current)[:16]}... "
            f"!= pinned r25 base {S.VISFIX_BASE_SHA256[:16]}... (candidate was "
            f"built on r24; refusing transplant onto a different base)")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"tone-visibility-fix artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.VISFIX_RECEIPT_SHA256:
        raise ComposeError("tone-visibility-fix receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["input"]["sha256"] != S.VISFIX_LANE_BASE_SHA256 or \
            receipt["output"]["sha256"] != S.VISFIX_SHA256:
        raise ComposeError("tone-visibility-fix: receipt input/output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.VISFIX_SHA256:
        raise ComposeError("tone-visibility-fix artifact sha256/size != pinned candidate")
    check_crc(artifact, "tone-visibility-fix artifact")

    ledger = stills_delta_ledger(current, artifact)
    if len(ledger) != S.VISFIX_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.VISFIX_DELTA_BYTES:
        raise ComposeError("tone-visibility-fix: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.VISFIX_LEDGER_SHA256:
        raise ComposeError("tone-visibility-fix: delta ledger sha256 != pinned ledger")

    cave_rng = (mega.off(S.VISFIX_CAVE_WINDOW[0]), mega.off(S.VISFIX_CAVE_WINDOW[1]))
    if any(current[cave_rng[0]:cave_rng[1]]):
        raise ComposeError("tone-visibility-fix: cave window is not zero in the current image")
    call_word = struct.unpack_from("<I", current, mega.off(S.VISFIX_CALL_SITE))[0]
    cand_word = struct.unpack_from("<I", artifact, mega.off(S.VISFIX_CALL_SITE))[0]
    if mega.decode_b(S.VISFIX_CALL_SITE, cand_word) != S.VISFIX_CAVE_WINDOW[0]:
        raise ComposeError("tone-visibility-fix: candidate call word does not target the cave")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    if candidate_b != artifact:
        raise ComposeError(
            "tone-visibility-fix: transplant does not reproduce the pinned "
            "candidate (base image differs from r24 composite)")

    extents = [extent(va_from_fileoff(e["lo"]), e["lo"], e["hi"] - e["lo"],
                      e["before_sha256"], e["after_sha256"],
                      "tone-visibility-fix delta")
               for e in ledger]
    spec = S.STAGE_BY_ID["tone-visibility-fix"]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="tone-visibility-fix",
        allowed_va_ranges=[va_range(e) for e in extents],
        allowed_file_ranges=[(e["lo"], e["hi"]) for e in ledger],
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.VISFIX_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "base_r25_sha256": S.VISFIX_BASE_SHA256,
        "delta_ledger": {"sha256": S.VISFIX_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.VISFIX_DELTA_BYTES},
        "cave": {"va_lo": hex(S.VISFIX_CAVE_WINDOW[0]), "va_hi": hex(S.VISFIX_CAVE_WINDOW[1]),
                 "zero_in_base": True},
        "call_site": {"va": hex(S.VISFIX_CALL_SITE),
                      "before_word": hex(call_word), "after_word": hex(cand_word),
                      "target": hex(S.VISFIX_CAVE_WINDOW[0])},
        "expected_readback": {"widget_plus_0x28": 1, "widget_plus_0x29": 1, "ram_byte": 0},
        "reproduces_candidate_byte_for_byte": True,
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_tone_enterfix(current: bytes, *,
                        artifact_path: Optional[Path] = None,
                        receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 17: Tone enter binding fix (7-byte delta on the r26 composite).

    The candidate was built on the r26 composite EG (base sha pinned
    below); transplanting its ledger ranges onto the current image and
    resealing CRC must reproduce the pinned candidate byte-for-byte
    (asserted) -- any base divergence hard-fails.  Handler 0x403BAAD8 is
    a bare ret and navigation dispatches by slot-key match, so the tab
    must not carry toggle keys/getter: slot2 key 0x2C6->0x2B4, slot2
    getter 0x403BAB94->0, slot3 key 0xAC->0x2D7 enables OK/RIGHT to open
    Tone page 0x10E.  Emulator verification of open/commit/reopen is owed
    on the exact composite hash.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.ENTERFIX_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.ENTERFIX_RECEIPT_PATH)
    if sha256(current) != S.ENTERFIX_BASE_SHA256:
        raise ComposeError(
            f"tone-enter-binding: current image sha256 {sha256(current)[:16]}... "
            f"!= pinned r26 base {S.ENTERFIX_BASE_SHA256[:16]}... "
            f"(candidate was built on r26; refusing transplant onto a "
            f"different base)")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"tone-enter-binding artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.ENTERFIX_RECEIPT_SHA256:
        raise ComposeError("tone-enter-binding receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["input"]["sha256"] != S.ENTERFIX_BASE_SHA256 or \
            receipt["output"]["sha256"] != S.ENTERFIX_SHA256:
        raise ComposeError("tone-enter-binding: receipt input/output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.ENTERFIX_SHA256:
        raise ComposeError("tone-enter-binding artifact sha256/size != pinned candidate")
    check_crc(artifact, "tone-enter-binding artifact")

    def _u16(img: bytes, va: int) -> int:
        return struct.unpack_from("<H", img, mega.off(va))[0]

    def _u32(img: bytes, va: int) -> int:
        return struct.unpack_from("<I", img, mega.off(va))[0]

    fields = [
        ("slot2_key", S.ENTERFIX_SLOT2_KEY_VA, S.ENTERFIX_SLOT2_KEY_BEFORE,
         S.ENTERFIX_SLOT2_KEY_AFTER, _u16),
        ("slot2_getter", S.ENTERFIX_SLOT2_GETTER_VA, S.ENTERFIX_SLOT2_GETTER_BEFORE,
         S.ENTERFIX_SLOT2_GETTER_AFTER, _u32),
        ("slot3_key", S.ENTERFIX_SLOT3_KEY_VA, S.ENTERFIX_SLOT3_KEY_BEFORE,
         S.ENTERFIX_SLOT3_KEY_AFTER, _u16),
    ]
    for name, va, before, after, rd in fields:
        if rd(current, va) != before or rd(artifact, va) != after:
            raise ComposeError(
                f"tone-enter-binding: {name} at {va:#x} is current "
                f"{rd(current, va):#x} / candidate {rd(artifact, va):#x}, "
                f"expected {before:#x} -> {after:#x}")

    ledger = stills_delta_ledger(current, artifact)
    if len(ledger) != S.ENTERFIX_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.ENTERFIX_DELTA_BYTES:
        raise ComposeError("tone-enter-binding: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.ENTERFIX_LEDGER_SHA256:
        raise ComposeError("tone-enter-binding: delta ledger sha256 != pinned ledger")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    if candidate_b != artifact:
        raise ComposeError(
            "tone-enter-binding: transplant does not reproduce the pinned "
            "candidate (base image differs from r26 composite)")

    extents = [extent(va_from_fileoff(e["lo"]), e["lo"], e["hi"] - e["lo"],
                      e["before_sha256"], e["after_sha256"],
                      "tone-enter-binding delta")
               for e in ledger]
    spec = S.STAGE_BY_ID["tone-enter-binding"]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="tone-enter-binding",
        allowed_va_ranges=[va_range(e) for e in extents],
        allowed_file_ranges=[(e["lo"], e["hi"]) for e in ledger],
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.ENTERFIX_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "base_r26_sha256": S.ENTERFIX_BASE_SHA256,
        "delta_ledger": {"sha256": S.ENTERFIX_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.ENTERFIX_DELTA_BYTES},
        "fields": {name: {"va": hex(va), "before": hex(before), "after": hex(after)}
                   for name, va, before, after, _rd in fields},
        "handler_0x403BAAD8": "bare ret (navigation dispatches by slot-key match)",
        "emulator_verification_owed": "OK/RIGHT opens Tone page 0x10E; tone rows/commit/reopen",
        "reproduces_candidate_byte_for_byte": True,
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def _decode_movz_movk(img: bytes, movz_va: int, movk_va: int) -> int:
    w1 = struct.unpack_from("<I", img, mega.off(movz_va))[0]
    w2 = struct.unpack_from("<I", img, mega.off(movk_va))[0]
    if ((w1 >> 21) & 3) != 0 or ((w2 >> 21) & 3) != 1:
        raise ComposeError("LUT head: expected MOVZ hw=0 / MOVK hw=1 pair")
    return ((w1 >> 5) & 0xFFFF) | (((w2 >> 5) & 0xFFFF) << 16)


def apply_tone_lut_registration(current: bytes, *,
                                artifact_path: Optional[Path] = None,
                                receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 18: Tone LUT registration fix (relocated page LUT + head).

    The candidate was built on the r26 composite (lane base pinned in
    its receipt); our chain base at this stage is the r27 composite
    (r26 + tone-enter-binding), whose delta vs the candidate is
    ledger-pinned below.  Transplanting that delta and resealing CRC
    must reproduce the pinned candidate byte-for-byte (asserted).
    The 29-entry {pagefield,item} LUT is relocated from 0x42A1EE08 to
    cave 0x4019C284 (zero-run preimage verified) with {0x10D,0x3028}
    appended (30 entries); the head MOVZ/MOVK pair at
    0x4057C9CC/0x4057C9D0 is repointed (decodes x1=0x4019C284, was
    0x42A1EE08) and the count word at 0x4057C9DC goes 29->30.  The
    candidate also carries the r8 slots 7-10 donor words, which are
    part of the measured delta vs r27.  Any base divergence hard-fails.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.LUT_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.LUT_RECEIPT_PATH)
    if sha256(current) != S.LUT_BASE_SHA256:
        raise ComposeError(
            f"tone-lut-registration: current image sha256 {sha256(current)[:16]}... "
            f"!= pinned r27 base {S.LUT_BASE_SHA256[:16]}... (refusing "
            f"transplant onto a different base)")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"tone-lut-registration artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.LUT_RECEIPT_SHA256:
        raise ComposeError("tone-lut-registration receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["input"]["sha256"] != S.LUT_LANE_BASE_SHA256 or \
            receipt["output"]["sha256"] != S.LUT_SHA256:
        raise ComposeError("tone-lut-registration: receipt input/output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.LUT_SHA256:
        raise ComposeError("tone-lut-registration artifact sha256/size != pinned candidate")
    check_crc(artifact, "tone-lut-registration artifact")

    head_before = _decode_movz_movk(current, S.LUT_HEAD_MOVZ_VA, S.LUT_HEAD_MOVK_VA)
    head_after = _decode_movz_movk(artifact, S.LUT_HEAD_MOVZ_VA, S.LUT_HEAD_MOVK_VA)
    if head_before != S.LUT_OLD_HEAD or head_after != S.LUT_CAVE_WINDOW[0]:
        raise ComposeError(
            f"tone-lut-registration: head decodes current {head_before:#x} / "
            f"candidate {head_after:#x}, expected {S.LUT_OLD_HEAD:#x} -> "
            f"{S.LUT_CAVE_WINDOW[0]:#x}")
    cnt_before = (struct.unpack_from("<I", current, mega.off(S.LUT_COUNT_VA))[0] >> 5) & 0xFFFF
    cnt_after = (struct.unpack_from("<I", artifact, mega.off(S.LUT_COUNT_VA))[0] >> 5) & 0xFFFF
    if cnt_before != S.LUT_COUNT_BEFORE or cnt_after != S.LUT_COUNT_AFTER:
        raise ComposeError(
            f"tone-lut-registration: count {cnt_before} -> {cnt_after}, "
            f"expected {S.LUT_COUNT_BEFORE} -> {S.LUT_COUNT_AFTER}")

    cave_lo, cave_hi = mega.off(S.LUT_CAVE_WINDOW[0]), mega.off(S.LUT_CAVE_WINDOW[1])
    if any(current[cave_lo:cave_hi]):
        raise ComposeError("tone-lut-registration: LUT cave window is not zero in the current image")
    old_lo = mega.off(S.LUT_OLD_HEAD)
    if artifact[cave_lo:cave_lo + 232] != current[old_lo:old_lo + 232]:
        raise ComposeError("tone-lut-registration: relocated LUT is not a copy of the old 29 entries")
    appended = struct.unpack_from("<II", artifact, cave_lo + 232)
    if appended != tuple(S.LUT_APPENDED_ENTRY):
        raise ComposeError(
            f"tone-lut-registration: appended entry {appended} != {tuple(S.LUT_APPENDED_ENTRY)}")
    if any(artifact[cave_lo + 240:cave_hi]):
        raise ComposeError("tone-lut-registration: LUT cave tail beyond 30 entries is not zero")

    ledger = stills_delta_ledger(current, artifact)
    if len(ledger) != S.LUT_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.LUT_DELTA_BYTES:
        raise ComposeError("tone-lut-registration: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.LUT_LEDGER_SHA256:
        raise ComposeError("tone-lut-registration: delta ledger sha256 != pinned ledger")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    if candidate_b != artifact:
        raise ComposeError(
            "tone-lut-registration: transplant does not reproduce the pinned "
            "candidate (base image differs from r27 composite)")

    extents = [extent(va_from_fileoff(e["lo"]), e["lo"], e["hi"] - e["lo"],
                      e["before_sha256"], e["after_sha256"],
                      "tone-lut-registration delta")
               for e in ledger]
    spec = S.STAGE_BY_ID["tone-lut-registration"]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="tone-lut-registration",
        allowed_va_ranges=[va_range(e) for e in extents],
        allowed_file_ranges=[(e["lo"], e["hi"]) for e in ledger],
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.LUT_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "base_r27_sha256": S.LUT_BASE_SHA256,
        "lane_base_r26_sha256": S.LUT_LANE_BASE_SHA256,
        "delta_ledger": {"sha256": S.LUT_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.LUT_DELTA_BYTES},
        "head": {"movz_va": hex(S.LUT_HEAD_MOVZ_VA), "movk_va": hex(S.LUT_HEAD_MOVK_VA),
                 "before": hex(head_before), "after": hex(head_after)},
        "count": {"va": hex(S.LUT_COUNT_VA), "before": cnt_before, "after": cnt_after},
        "cave": {"va_lo": hex(S.LUT_CAVE_WINDOW[0]), "va_hi": hex(S.LUT_CAVE_WINDOW[1]),
                 "zero_in_base": True, "entries": cnt_after,
                 "appended_entry": [hex(S.LUT_APPENDED_ENTRY[0]), hex(S.LUT_APPENDED_ENTRY[1])]},
        "emulator_verification_owed": "Tone page opens/registers on exact composite",
        "reproduces_candidate_byte_for_byte": True,
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_tone_exposure_revert(current: bytes, *,
                              artifact_path: Optional[Path] = None,
                              receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 19: revert Tone exposure to the stock-correct path.

    The candidate was built on the r27 composite (lane base pinned in
    its receipt) as the checked inverse of all exposure writes.  Our
    chain base at this stage is r28 (r27 + tone-lut-registration), so
    the delta transplanted here is candidate-vs-r28, ledger-pinned:
    it additionally zeroes the LUT cave restored head/count and the
    slots 7-10 donor words.  Transplant + CRC reseal must reproduce
    the pinned candidate byte-for-byte (asserted).  Net effect: stages
    tone-catalog/visibility/rowfix/visibility-fix/enter-binding/LUT
    are fully inverted to stock (row record, tab slots, gate cset,
    stock call, trampoline+LUT caves zeroed, LUT head/count restored);
    tone badges and all other lanes are untouched.  Because this stage
    by design writes back into prior stages' cave windows (zeroing
    them), the prior-window forbidden check is waived for it alone.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.REVERT_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.REVERT_RECEIPT_PATH)
    if sha256(current) != S.REVERT_BASE_SHA256:
        raise ComposeError(
            f"tone-exposure-revert: current image sha256 {sha256(current)[:16]}... "
            f"!= pinned r28 base {S.REVERT_BASE_SHA256[:16]}... (refusing "
            f"transplant onto a different base)")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"tone-exposure-revert artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.REVERT_RECEIPT_SHA256:
        raise ComposeError("tone-exposure-revert receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["input"]["sha256"] != S.REVERT_LANE_BASE_SHA256 or \
            receipt["output"]["sha256"] != S.REVERT_SHA256:
        raise ComposeError("tone-exposure-revert: receipt input/output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.REVERT_SHA256:
        raise ComposeError("tone-exposure-revert artifact sha256/size != pinned candidate")
    check_crc(artifact, "tone-exposure-revert artifact")

    # Stock-path asserts on the candidate (the revert's whole point):
    gate = struct.unpack_from("<I", artifact, mega.off(S.VISIBILITY_WORD_VA))[0]
    if gate != S.VISIBILITY_BEFORE_WORD:
        raise ComposeError(
            f"tone-exposure-revert: gate word {gate:#x} != stock cset "
            f"{S.VISIBILITY_BEFORE_WORD:#x} (Tone row would be enabled)")
    call = struct.unpack_from("<I", artifact, mega.off(S.VISFIX_CALL_SITE))[0]
    if call != S.REVERT_STOCK_CALL_WORD:
        raise ComposeError(
            f"tone-exposure-revert: call word {call:#x} != stock "
            f"{S.REVERT_STOCK_CALL_WORD:#x}")
    for label, win in (("trampoline", S.VISFIX_CAVE_WINDOW), ("LUT", S.LUT_CAVE_WINDOW)):
        if any(artifact[mega.off(win[0]):mega.off(win[1])]):
            raise ComposeError(f"tone-exposure-revert: {label} cave not zero in candidate")
    head = _decode_movz_movk(artifact, S.LUT_HEAD_MOVZ_VA, S.LUT_HEAD_MOVK_VA)
    count = (struct.unpack_from("<I", artifact, mega.off(S.LUT_COUNT_VA))[0] >> 5) & 0xFFFF
    if head != S.LUT_OLD_HEAD or count != S.LUT_COUNT_BEFORE:
        raise ComposeError(
            f"tone-exposure-revert: LUT head {head:#x} / count {count} not "
            f"restored to stock {S.LUT_OLD_HEAD:#x} / {S.LUT_COUNT_BEFORE}")

    ledger = stills_delta_ledger(current, artifact)
    if len(ledger) != S.REVERT_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.REVERT_DELTA_BYTES:
        raise ComposeError("tone-exposure-revert: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.REVERT_LEDGER_SHA256:
        raise ComposeError("tone-exposure-revert: delta ledger sha256 != pinned ledger")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    if candidate_b != artifact:
        raise ComposeError(
            "tone-exposure-revert: transplant does not reproduce the pinned "
            "candidate (base image differs from r28 composite)")

    extents = [extent(va_from_fileoff(e["lo"]), e["lo"], e["hi"] - e["lo"],
                      e["before_sha256"], e["after_sha256"],
                      "tone-exposure-revert delta")
               for e in ledger]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="tone-exposure-revert",
        allowed_va_ranges=[va_range(e) for e in extents],
        allowed_file_ranges=[(e["lo"], e["hi"]) for e in ledger],
        # A revert writes back into prior stages' cave windows (zeroing
        # them) by design; waive the prior-window forbidden check here.
        forbidden_va_ranges=[],
        required_copy_end=None)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.REVERT_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "base_r28_sha256": S.REVERT_BASE_SHA256,
        "lane_base_r27_sha256": S.REVERT_LANE_BASE_SHA256,
        "delta_ledger": {"sha256": S.REVERT_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.REVERT_DELTA_BYTES},
        "reverted_stage_ids": list(S.REVERT_REVERTED_STAGE_IDS),
        "stock_asserts": {
            "gate_word": hex(gate), "call_word": hex(call),
            "trampoline_cave_zero": True, "lut_cave_zero": True,
            "lut_head": hex(head), "lut_count": count},
        "root_window_shared_ranges": [
            [hex(S.VISFIX_CAVE_WINDOW[0]), hex(S.LUT_CAVE_WINDOW[1])]],
        "emulator_verification_owed": "no Tone row in Video menu (stock); "
            "file-type row slot5 RIGHT (pf 0x10D -> page 0x10E) opens per format",
        "reproduces_candidate_byte_for_byte": True,
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def apply_release_cmp_fix(current: bytes, *,
                          artifact_path: Optional[Path] = None,
                          receipt_path: Optional[Path] = None) -> Tuple[bytes, dict]:
    """Stage 20: Release-mode resolver bound fix (C20 hang).

    One word at 0x405FD6B0: cmp w8,#9 -> cmp w0,#9 (1 differing byte) +
    CRC reseal.  This is the burst page-0x86 current-value resolver
    bound; the wrong register caused an unbounded scan and the UI hang
    at Photo-menu Release-mode idx34.  The candidate was built on the
    6f7ce980 composite (base sha pinned here and in its receipt);
    transplanting its single-byte delta onto the current image must
    reproduce the pinned candidate byte-for-byte (asserted).  The word
    sits inside a native-burst extent by design (it corrects the burst
    bound) but in no cave window.  Emulator re-test owed: Photo menu ->
    Release mode idx34 -> page 0x86 nine rows.
    """
    artifact_path = Path(artifact_path) if artifact_path else Path(S.CMPFIX_ARTIFACT_PATH)
    receipt_path = Path(receipt_path) if receipt_path else Path(S.CMPFIX_RECEIPT_PATH)
    if sha256(current) != S.CMPFIX_BASE_SHA256:
        raise ComposeError(
            f"release-cmp-fix: current image sha256 {sha256(current)[:16]}... "
            f"!= pinned base {S.CMPFIX_BASE_SHA256[:16]}... (candidate was "
            f"built on 6f7ce980; refusing transplant onto a different base)")
    if not artifact_path.is_file() or not receipt_path.is_file():
        raise ComposeError(f"release-cmp-fix artifact/receipt missing: {artifact_path}, {receipt_path}")
    if file_sha256(receipt_path) != S.CMPFIX_RECEIPT_SHA256:
        raise ComposeError("release-cmp-fix receipt sha256 != pinned receipt")
    receipt = json.loads(receipt_path.read_text())
    if receipt["input"]["sha256"] != S.CMPFIX_BASE_SHA256 or \
            receipt["output"]["sha256"] != S.CMPFIX_SHA256:
        raise ComposeError("release-cmp-fix: receipt input/output identity mismatch")
    artifact = artifact_path.read_bytes()
    if len(artifact) != mega.EG_SIZE or sha256(artifact) != S.CMPFIX_SHA256:
        raise ComposeError("release-cmp-fix artifact sha256/size != pinned candidate")
    check_crc(artifact, "release-cmp-fix artifact")

    word_off = mega.off(S.CMPFIX_WORD_VA)
    if struct.unpack_from("<I", current, word_off)[0] != S.CMPFIX_BEFORE_WORD or \
            struct.unpack_from("<I", artifact, word_off)[0] != S.CMPFIX_AFTER_WORD:
        raise ComposeError(
            f"release-cmp-fix: word at {S.CMPFIX_WORD_VA:#x} is "
            f"{struct.unpack_from('<I', current, word_off)[0]:#x} / candidate "
            f"{struct.unpack_from('<I', artifact, word_off)[0]:#x}, expected "
            f"{S.CMPFIX_BEFORE_WORD:#x} -> {S.CMPFIX_AFTER_WORD:#x}")

    ledger = stills_delta_ledger(current, artifact)
    if len(ledger) != S.CMPFIX_DELTA_RANGES or \
            sum(e["hi"] - e["lo"] for e in ledger) != S.CMPFIX_DELTA_BYTES:
        raise ComposeError("release-cmp-fix: delta size does not match the pinned ledger counts")
    if stills_ledger_sha256(ledger) != S.CMPFIX_LEDGER_SHA256:
        raise ComposeError("release-cmp-fix: delta ledger sha256 != pinned ledger")

    candidate = bytearray(current)
    for e in ledger:
        candidate[e["lo"]:e["hi"]] = artifact[e["lo"]:e["hi"]]
    candidate[-2:] = binascii.crc_hqx(bytes(candidate[:-2]), 0).to_bytes(2, "big")
    candidate_b = bytes(candidate)
    if candidate_b != artifact:
        raise ComposeError(
            "release-cmp-fix: transplant does not reproduce the pinned "
            "candidate (base image differs from 6f7ce980 composite)")

    extents = [extent(va_from_fileoff(e["lo"]), e["lo"], e["hi"] - e["lo"],
                      e["before_sha256"], e["after_sha256"],
                      "release-cmp-fix delta")
               for e in ledger]
    spec = S.STAGE_BY_ID["release-cmp-fix"]
    ranges_out = apply_checked_delta(
        current, candidate_b, extents, stage_id="release-cmp-fix",
        allowed_va_ranges=[va_range(e) for e in extents],
        allowed_file_ranges=[(e["lo"], e["hi"]) for e in ledger],
        forbidden_va_ranges=[(w.lo, w.hi) for w in prior_stage_windows(spec.index)],
        required_copy_end=None)
    evidence = {
        "artifact": {"path": str(artifact_path), "sha256": S.CMPFIX_SHA256},
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path)},
        "base_sha256": S.CMPFIX_BASE_SHA256,
        "delta_ledger": {"sha256": S.CMPFIX_LEDGER_SHA256,
                         "ranges": len(ledger), "bytes_excl_crc_tail": S.CMPFIX_DELTA_BYTES},
        "word": {"va": hex(S.CMPFIX_WORD_VA),
                 "before": hex(S.CMPFIX_BEFORE_WORD), "after": hex(S.CMPFIX_AFTER_WORD)},
        "emulator_verification_owed": "Photo menu -> Release mode idx34 -> "
            "page 0x86 nine rows (C20 hang re-test)",
        "reproduces_candidate_byte_for_byte": True,
        "builder_rerun": False,
    }
    return candidate_b, {"extents": extents, "changed_ranges": ranges_out,
                         "evidence": evidence}


def verify_badges_in_root(image: bytes) -> dict:
    receipt_path = Path(S.BADGES_RECEIPT_PATH)
    if not receipt_path.is_file():
        raise ComposeError("badges: pinned r10 receipt missing")
    receipt = json.loads(receipt_path.read_text())
    if receipt.get("base_sha256") not in (S.ROOT_SHA256, S.ROOT_SHA256_SUPERSEDED, S.ROOT_SHA256_DONOR) \
            or receipt.get("eg_sha256") not in (S.ROOT_SHA256, S.ROOT_SHA256_SUPERSEDED, S.ROOT_SHA256_DONOR):
        raise ComposeError("badges: receipt base/output is neither the relabel root "
                           "nor the superseded r10 root it was verified on")
    if receipt.get("diff_bytes_vs_base") != 0:
        raise ComposeError("badges: lane is not a no-op on the r10 root (unexpected)")
    targets = {}
    for site, expected in zip(S.BADGE_HOOK_SITES, (0x408D5200, 0x408D5294, 0x408D5324)):
        got = decode_branch(image, site)
        if got != expected:
            raise ComposeError(
                f"badges: hook {site:#x} -> {got:#x}, expected badge block {expected:#x}")
        targets[hex(site)] = hex(got)
    block = mega.read(image, S.BADGE_BLOCK[0], S.BADGE_BLOCK[1] - S.BADGE_BLOCK[0])
    art = mega.read(image, S.LOG3G10_ART_CAVE[0], S.LOG3G10_ART_CAVE[1] - S.LOG3G10_ART_CAVE[0])
    if not any(block):
        raise ComposeError("badges: quality badge block is empty in the image")
    # Log3G10 artwork: baked PNGs were present on the 55ad/eeb roots, but
    # the corrected-log merged root (892e) intentionally leaves the art
    # cave empty (Log3G10 draws the stock N-LOG badge) pending the tone-
    # badge switch rebuild on 892e.  Record the cave state; do not require
    # nonzero here -- the tone stage owns that placement when it lands.
    return {
        "receipt": {"path": str(receipt_path), "sha256": file_sha256(receipt_path),
                    "diff_bytes_vs_base": 0},
        "hook_targets": targets,
        "badge_block_sha256": sha256(block),
        "log3g10_art_cave_sha256": sha256(art),
        "log3g10_art_cave_nonzero_bytes": sum(1 for b in art if b),
        "conclusion": "quality remapper already in the root (block + hooks verified); "
                      "Log3G10 artwork pending tone-badge stage on 892e "
                      "(art cave state recorded above); stage writes nothing",
    }


# --------------------------------------------------------------------- plan
def validate_include(include_stages: Optional[Sequence[str]],
                     strict_complete: bool) -> List[str]:
    known = set(S.STAGE_BY_ID)
    requested = list(include_stages or [])
    unknown = [x for x in requested if x not in known]
    if unknown:
        raise ComposeError(
            f"unknown lane(s) {unknown}; known lanes: "
            f"{[s for s in S.STAGE_ORDER]}")
    pending = [x for x in requested if S.STAGE_BY_ID[x].status == "pending"]
    if pending:
        raise PendingStageError(
            f"stage(s) {pending} are PENDING (no checked delta on this root "
            f"yet); refusing to apply. Interface: see stages.py StageSpec.interface")
    if strict_complete and S.PENDING_IDS:
        raise ComposeError(
            f"--strict-complete requested but stage(s) {S.PENDING_IDS} are pending")
    return requested


def check_plan() -> dict:
    plan = S.plan_dict()
    if plan["active_window_overlaps"]:
        raise ComposeError(
            f"active window overlaps: {plan['active_window_overlaps']}")
    return plan


def stage_entry(spec: S.StageSpec, status: str, in_sha: str, out_sha: str,
                *, extents=(), ranges=(), evidence=None,
                copy_before=None, copy_after=None) -> dict:
    return {
        "index": spec.index, "id": spec.stage_id, "title": spec.title,
        "status": status,
        "input_sha256": in_sha, "output_sha256": out_sha,
        "windows": [w.as_dict() for w in spec.windows],
        "evidence_windows": [w.as_dict() for w in spec.evidence_windows],
        "shared_sites": [{"name": n, "va": hex(v), "bytes": b}
                         for n, v, b in spec.shared_sites],
        "required_copy_end": (hex(spec.required_copy_end)
                              if spec.required_copy_end is not None else None),
        "copy_end_before": copy_before, "copy_end_after": copy_after,
        "extents": [{"va": hex(e["va"]), "offset": e["offset"],
                     "bytes": e["bytes"], "before_sha256": e["before_sha256"],
                     "after_sha256": e["after_sha256"], "label": e["label"],
                     **({"after_hex": e["after_hex"]} if "after_hex" in e else {})}
                    for e in extents],
        "changed_ranges": list(ranges),
        "preimage_evidence": evidence or {},
        "builder_ref": spec.builder_ref,
        "notes": spec.notes,
    }


def dry_run(*, root_eg: Optional[Path] = None) -> dict:
    """Read-only plan + preimage report.  Writes nothing."""
    plan = check_plan()
    root, root_path = load_root(root_eg)
    root_sha = sha256(root)

    checks = []
    def rec(name, ok, detail=None):
        checks.append({"check": name, "ok": bool(ok),
                       **({"detail": detail} if detail is not None else {})})

    rec("root_sha256_pinned", root_sha == S.ROOT_SHA256, root_sha)
    rec("root_crc_residue_zero", binascii.crc_hqx(root, 0) == 0)
    rec("root_copy_end", decode_copy_end(root) == 0x408D7000,
        hex(decode_copy_end(root)))
    rec("root_text_fallback_is_qmenu", decode_branch(root, S.TEXT_SITE) == 0x401E7EBC,
        hex(decode_branch(root, S.TEXT_SITE)))
    rec("active_windows_disjoint", plan["active_windows_disjoint_cross_owner"])

    window_states = []
    for w in S.active_windows():
        off = mega.off(w.lo) if w.lo < 0x0A0000000 else None
        chunk = root[mega.off(w.lo):mega.off(w.lo) + (w.hi - w.lo)]
        window_states.append({**w.as_dict(), "nonzero_bytes_in_root": sum(
            1 for b in chunk if b), "sha256_in_root": sha256(chunk)})

    # Prores-stop preimages against the root (read-only).
    preceipt = json.loads(Path(S.PRORES_RECEIPT_PATH).read_text())
    pextents = load_prores_extents(preceipt)
    rec("prores_receipt_input_is_superseded_root",
        preceipt["input"]["sha256"] == S.ROOT_SHA256_DONOR)
    rec("prores_receipt_sha_pinned", file_sha256(Path(S.PRORES_RECEIPT_PATH)) == S.PRORES_RECEIPT_SHA256)
    for p, e in zip(preceipt["patches"], pextents):
        lo = e["offset"]
        rec(f"prores_preimage_{e['va']:#x}",
            root[lo:lo + e["bytes"]].hex() == p["before"])

    # Battery extents: preimages must match on BOTH the bare root and the
    # prores-stop output (the deltas are disjoint), so stage 3 rebases cleanly.
    breceipt = json.loads(Path(S.BATTERY_RECEIPT_PATH).read_text())
    rec("battery_artifact_sha_pinned",
        file_sha256(Path(S.BATTERY_ARTIFACT_PATH)) == S.BATTERY_SHA256
        and breceipt["eg"]["sha256"] == S.BATTERY_SHA256
        and breceipt["baseline"]["sha256"] == S.ROOT_SHA256_DONOR)
    bextents = battery_extents_from_receipt(breceipt)
    rec("battery_preimages_match_on_root",
        all(sha256(root[e["offset"]:e["offset"] + e["bytes"]]) == e["before_sha256"]
            for e in bextents))
    # Prores-transplanted image (in memory): battery preimages must also
    # match after stage 2 (deltas are disjoint, checked below).
    _donor = Path(S.PRORES_ARTIFACT_PATH).read_bytes()
    _transplanted = bytearray(root)
    for _e in pextents:
        _lo = _e["offset"]
        _transplanted[_lo:_lo + _e["bytes"]] = _donor[_lo:_lo + _e["bytes"]]
    rec("battery_preimages_match_on_prores_stop",
        all(sha256(bytes(_transplanted)[e["offset"]:e["offset"] + e["bytes"]])
            == e["before_sha256"] for e in bextents))
    overlap = [(a["va"], b["va"]) for a in pextents for b in bextents
               if overlaps((a["offset"], a["offset"] + a["bytes"]),
                           (b["offset"], b["offset"] + b["bytes"]))]
    rec("prores_battery_extents_disjoint", not overlap, overlap or "disjoint")
    rec("battery_window_empty_in_root",
        sha256(mega.read(root, S.BATTERY_WINDOW[0],
                         S.BATTERY_WINDOW[1] - S.BATTERY_WINDOW[0]))
        == sha256(bytes(S.BATTERY_WINDOW[1] - S.BATTERY_WINDOW[0])))

    # Stills relocated rebase (read-only): ledger pin vs the superseded
    # root it was computed on, cave/disjointness, stub discovery, icon
    # resumes, copy-end max rule, and relabel-diff intersection checks.
    sreceipt = json.loads(Path(S.STILLS_RECEIPT_PATH).read_text())
    sartifact = Path(S.STILLS_ARTIFACT_PATH).read_bytes()
    superseded = Path(S.ROOT_EG_PATH_SUPERSEDED).read_bytes()
    donor = Path(S.ROOT_EG_PATH_DONOR).read_bytes()
    rec("donor_root_pinned", sha256(donor) == S.ROOT_SHA256_DONOR)
    rec("superseded_root_pinned", sha256(superseded) == S.ROOT_SHA256_SUPERSEDED)
    rec("stills_artifact_sha_pinned", sha256(sartifact) == S.STILLS_SHA256)
    rec("stills_artifact_crc_zero", binascii.crc_hqx(sartifact, 0) == 0)
    rec("stills_receipt_sha_pinned",
        file_sha256(Path(S.STILLS_RECEIPT_PATH)) == S.STILLS_RECEIPT_SHA256)
    rec("stills_receipt_base_is_superseded_root",
        sreceipt["base"]["sha256"] == S.ROOT_SHA256_DONOR)
    rec("stills_receipt_output_pinned", sreceipt["output"]["sha256"] == S.STILLS_SHA256)
    rec("stills_root_copy_end_preimage",
        mega.read(superseded, S.COPY_END_SITE, 8).hex()
        == sreceipt["copy_end"]["base_preimage"])
    sledger = stills_delta_ledger(donor, sartifact)
    rec("stills_delta_ledger_pinned",
        len(sledger) == S.STILLS_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in sledger) == S.STILLS_DELTA_BYTES
        and stills_ledger_sha256(sledger) == S.STILLS_LEDGER_SHA256,
        {"ranges": len(sledger),
         "bytes": sum(e["hi"] - e["lo"] for e in sledger)})
    rec("stills_cave_zero_in_roots",
        not any(mega.read(root, S.STILLS_CAVE[0],
                          S.STILLS_CAVE[1] - S.STILLS_CAVE[0]))
        and not any(mega.read(superseded, S.STILLS_CAVE[0],
                              S.STILLS_CAVE[1] - S.STILLS_CAVE[0])))
    rec("stills_cave_disjoint_battery_prores_burst",
        not overlaps(S.STILLS_CAVE, S.BATTERY_WINDOW)
        and not overlaps(S.STILLS_CAVE, S.PRORES_CAVE)
        and all(not overlaps(S.STILLS_CAVE, (w.lo, w.hi))
                for w in S.STAGE_BY_ID["native-burst"].windows))
    slayout = discover_stills_layout(sartifact)
    rec("stills_stub_fallback_discovered",
        slayout["fallback_site"] == S.STILLS_FALLBACK_SITE,
        hex(slayout["fallback_site"]))
    rec("stills_icon_miss_resumes_stock_accessors",
        mega.decode_b(slayout["icon_idx_pc"] + 72,
                      struct.unpack("<I", mega.read(
                          sartifact, slayout["icon_idx_pc"] + 72, 4))[0])
        == S.ICON_IDX_SITE + 4
        and mega.decode_b(slayout["icon_val_pc"] + 64,
                          struct.unpack("<I", mega.read(
                              sartifact, slayout["icon_val_pc"] + 64, 4))[0])
        == S.ICON_VAL_SITE + 4)
    # Earlier-stage extents (prores + battery) vs stills delta offsets: the
    # only intersections allowed are the shared text/copy-end sites, which
    # stage 4 integrates explicitly (max copy-end; stills->battery chain).
    text_rng = (mega.off(S.TEXT_SITE), mega.off(S.TEXT_SITE) + 4)
    copy_rng = (mega.off(S.COPY_END_SITE), mega.off(S.COPY_END_SITE) + 8)
    s_delta = {o for e in sledger for o in range(e["lo"], e["hi"])}
    earlier = [(e["offset"], e["offset"] + e["bytes"]) for e in pextents + bextents]
    clash = sorted({o for lo, hi in earlier for o in range(lo, hi)
                    if o in s_delta and not (text_rng[0] <= o < text_rng[1]
                                             or copy_rng[0] <= o < copy_rng[1])})
    rec("stills_delta_disjoint_from_prores_battery_except_shared_sites",
        not clash, clash[:8] or "only text+copy-end intersect")
    # Relabel diff (superseded -> current root) must intersect NO later
    # stage site: prores extents, battery extents, stills delta, badge
    # block/art cave.  Any intersection fails closed here and at build.
    relabel_offs = set(mega.differing_offsets(superseded, root))
    staged_offs = set(s_delta)
    for lo, hi in earlier:
        staged_offs.update(range(lo, hi))
    badge_rng = (mega.off(S.BADGE_BLOCK[0]), mega.off(S.BADGE_BLOCK[1]))
    art_rng = (mega.off(S.LOG3G10_ART_CAVE[0]), mega.off(S.LOG3G10_ART_CAVE[1]))
    inter = sorted(relabel_offs & staged_offs)
    # Badge *block* must be untouched by the root delta; the Log3G10 art
    # cave is intentionally changed by the corrected-log merge (emptied,
    # pending tone-badge stage), so it is reported separately, not failed.
    badge_inter = sorted(o for o in relabel_offs
                         if badge_rng[0] <= o < badge_rng[1])
    rec("root_delta_disjoint_from_all_later_stage_sites",
        not inter and not badge_inter,
        {"relabel_bytes": len(relabel_offs), "intersections": inter[:8],
         "badge_intersections": badge_inter[:8]})
    rec("stills_copy_end_max_rule",
        max(decode_copy_end(root), decode_copy_end(sartifact), 0x408EC000) == 0x408EC000,
        "max(root 0x408d7000, stills 0x408e9000, battery 0x408ec000) = 0x408ec000; "
        "HH will extend further to 0x408ee000")
    rec("pending_window_overlaps_reported",
        True, [c["id"] for c in plan["pending_window_overlaps_vs_applied"]]
        or "none (relocated stills clears burst payload span)")
    # Native burst (read-only): ledger pin vs superseded root, cave and
    # dispatcher slot zero in the current root, layout discovery on the
    # lane artifact, disjointness vs earlier stages + relabel diff.
    bartifact = Path(S.BURST_ARTIFACT_PATH).read_bytes()
    breceipt_b = json.loads(Path(S.BURST_RECEIPT_PATH).read_text())
    rec("burst_artifact_sha_pinned", sha256(bartifact) == S.BURST_SHA256)
    rec("burst_artifact_crc_zero", binascii.crc_hqx(bartifact, 0) == 0)
    rec("burst_receipt_sha_pinned",
        file_sha256(Path(S.BURST_RECEIPT_PATH)) == S.BURST_RECEIPT_SHA256)
    rec("burst_receipt_base_is_superseded_root",
        breceipt_b["base"]["sha256"] == S.ROOT_SHA256_DONOR
        and breceipt_b["output"]["sha256"] == S.BURST_SHA256)
    bledger = stills_delta_ledger(donor, bartifact)
    rec("burst_delta_ledger_pinned",
        len(bledger) == S.BURST_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in bledger) == S.BURST_DELTA_BYTES
        and stills_ledger_sha256(bledger) == S.BURST_LEDGER_SHA256,
        {"ranges": len(bledger),
         "bytes": sum(e["hi"] - e["lo"] for e in bledger)})
    rec("burst_cave_and_dispatcher_slot_zero_in_root",
        not any(mega.read(root, S.BURST_CAVE[0], 0x408E3000 - S.BURST_CAVE[0]))
        and not any(mega.read(root, S.ICON_DISPATCH_IDX_VA,
                              S.ICON_DISPATCH_END - S.ICON_DISPATCH_IDX_VA)))
    blayout = discover_burst_layout(bartifact)
    rec("burst_layout_discovered", True,
        {"text_global": hex(blayout["text_global"]),
         "icon_pcs": [hex(blayout["icon_idx_pc"]), hex(blayout["icon_val_pc"])]})
    b_delta = {o for e in bledger for o in range(e["lo"], e["hi"])}
    shared_offs = set()
    for _rng in (text_rng, copy_rng, (mega.off(S.ICON_IDX_SITE), mega.off(S.ICON_IDX_SITE) + 4),
                 (mega.off(S.ICON_VAL_SITE), mega.off(S.ICON_VAL_SITE) + 4)):
        shared_offs.update(range(_rng[0], _rng[1]))
    b_earlier = set(s_delta) | {o for lo, hi in earlier for o in range(lo, hi)}
    b_clash = sorted((b_delta & b_earlier) - shared_offs)
    rec("burst_delta_disjoint_from_earlier_stages_except_shared_sites",
        not b_clash, b_clash[:8] or "only text/icon/copy-end intersect")
    b_relabel = sorted(b_delta & relabel_offs)
    rec("burst_delta_disjoint_from_relabel_diff", not b_relabel,
        b_relabel[:8] or "disjoint")
    rec("burst_copy_end_max_rule",
        max(decode_copy_end(root), decode_copy_end(bartifact), 0x408EC000) == 0x408EC000,
        "max(root 0x408d7000, burst 0x408e3000, battery 0x408ec000) = 0x408ec000")
    rec("burst_window_clear_of_stills_battery_hh",
        all(not overlaps((w.lo, w.hi), S.STILLS_CAVE)
            and not overlaps((w.lo, w.hi), S.BATTERY_WINDOW)
            and not overlaps((w.lo, w.hi), (0x408EC000, 0x408EE000))
            for w in S.STAGE_BY_ID["native-burst"].windows))
    # Popup coverage (read-only): relocated ledger pin vs superseded root,
    # cave zero in both roots, disjointness vs earlier stages + relabel,
    # entry sites untouched, copy-end max rule.
    particle_artifact = Path(S.POPUP_ARTIFACT_PATH).read_bytes()
    preceipt_p = json.loads(Path(S.POPUP_RECEIPT_PATH).read_text())
    rec("popup_artifact_sha_pinned", sha256(particle_artifact) == S.POPUP_SHA256)
    rec("popup_artifact_crc_zero", binascii.crc_hqx(particle_artifact, 0) == 0)
    rec("popup_receipt_sha_pinned",
        file_sha256(Path(S.POPUP_RECEIPT_PATH)) == S.POPUP_RECEIPT_SHA256)
    rec("popup_receipt_base_is_superseded_root",
        preceipt_p["base_sha256"] == S.ROOT_SHA256_DONOR
        and preceipt_p["eg"]["sha256"] == S.POPUP_SHA256)
    pledget = stills_delta_ledger(donor, particle_artifact)
    rec("popup_delta_ledger_pinned",
        len(pledget) == S.POPUP_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in pledget) == S.POPUP_DELTA_BYTES
        and stills_ledger_sha256(pledget) == S.POPUP_LEDGER_SHA256,
        {"ranges": len(pledget),
         "bytes": sum(e["hi"] - e["lo"] for e in pledget)})
    rec("popup_cave_zero_in_roots",
        not any(mega.read(root, S.POPUP_CAVE[0], S.POPUP_CAVE[1] - S.POPUP_CAVE[0]))
        and not any(mega.read(superseded, S.POPUP_CAVE[0],
                              S.POPUP_CAVE[1] - S.POPUP_CAVE[0])))
    rec("popup_entry_sites_untouched_by_lane",
        mega.read(particle_artifact, S.TEXT_SITE, 4) == mega.read(superseded, S.TEXT_SITE, 4)
        and mega.read(particle_artifact, S.ICON_IDX_SITE, 4)
        == mega.read(superseded, S.ICON_IDX_SITE, 4)
        and mega.read(particle_artifact, S.ICON_VAL_SITE, 4)
        == mega.read(superseded, S.ICON_VAL_SITE, 4))
    p_delta = {o for e in pledget for o in range(e["lo"], e["hi"])}
    p_earlier = set(s_delta) | {o for lo, hi in earlier for o in range(lo, hi)} \
        | {o for e in bledger for o in range(e["lo"], e["hi"])}
    p_clash = sorted((p_delta & p_earlier) - {o for o in range(copy_rng[0], copy_rng[1])})
    rec("popup_delta_disjoint_from_earlier_stages_except_copy_end",
        not p_clash, p_clash[:8] or "only copy-end intersects")
    p_relabel = sorted(p_delta & relabel_offs)
    rec("popup_delta_disjoint_from_relabel_diff", not p_relabel,
        p_relabel[:8] or "disjoint")
    rec("popup_copy_end_max_rule",
        max(decode_copy_end(particle_artifact), 0x408EC000) == 0x408F0000
        and decode_copy_end(particle_artifact) == 0x408F0000,
        "max(battery 0x408ec000, popup 0x408f0000) = 0x408f0000")
    # Tone badges on 892e (read-only): ledger pin vs current root, cave
    # windows zero in root, entry hooks excluded (dispatcher-owned),
    # dispatcher tone-branch targets decode correctly.
    tartifact = Path(S.TONE_ARTIFACT_PATH).read_bytes()
    treceipt = json.loads(Path(S.TONE_RECEIPT_PATH).read_text())
    rec("tone_artifact_sha_pinned", sha256(tartifact) == S.TONE_SHA256)
    rec("tone_artifact_crc_zero", binascii.crc_hqx(tartifact, 0) == 0)
    rec("tone_receipt_sha_pinned",
        file_sha256(Path(S.TONE_RECEIPT_PATH)) == S.TONE_RECEIPT_SHA256)
    rec("tone_receipt_base_is_2c956_root",
        treceipt["base_sha256"] == S.ROOT_SHA256_SUPERSEDED
        and treceipt["eg_sha256"] == S.TONE_SHA256)
    tledger = stills_delta_ledger(Path(S.ROOT_EG_PATH_SUPERSEDED).read_bytes(), tartifact)
    rec("tone_delta_ledger_pinned",
        len(tledger) == S.TONE_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in tledger) == S.TONE_DELTA_BYTES
        and stills_ledger_sha256(tledger) == S.TONE_LEDGER_SHA256,
        {"ranges": len(tledger),
         "bytes": sum(e["hi"] - e["lo"] for e in tledger)})
    rec("tone_caves_zero_in_root",
        not any(mega.read(root, S.TONE_CODE_WINDOW[0],
                          S.TONE_CODE_WINDOW[1] - S.TONE_CODE_WINDOW[0]))
        and not any(mega.read(root, S.TONE_ASSET_WINDOW[0],
                              S.TONE_ASSET_WINDOW[1] - S.TONE_ASSET_WINDOW[0])))
    rec("tone_entry_targets_pinned_stubs",
        decode_branch(tartifact, S.ICON_IDX_SITE) == S.TONE_STUB_IDX_VA
        and decode_branch(tartifact, S.ICON_VAL_SITE) == S.TONE_STUB_VAL_VA)
    _tone_on = S.STAGE_BY_ID["tone-badges"].status == "implemented"
    _idx_blob, _val_blob = build_icon_dispatchers(
        S.STILLS_ICON_IDX_PC, S.STILLS_ICON_VAL_PC,
        S.BURST_ICON_IDX_PC, S.BURST_ICON_VAL_PC,
        S.TONE_STUB_IDX_VA if _tone_on else None,
        S.TONE_STUB_VAL_VA if _tone_on else None)
    rec("tone_dispatcher_blobs_build",
        len(_idx_blob) == (72 if _tone_on else 48) and len(_val_blob) == (64 if _tone_on else 40),
        {"idx_bytes": len(_idx_blob), "val_bytes": len(_val_blob), "tone_branch": _tone_on})
    t_delta = {o for e in tledger for o in range(e["lo"], e["hi"])}
    t_earlier = set(s_delta) | {o for lo, hi in earlier for o in range(lo, hi)} \
        | {o for e in bledger for o in range(e["lo"], e["hi"])} \
        | {o for e in pledget for o in range(e["lo"], e["hi"])}
    t_entry_offs = set()
    for _site in (S.ICON_IDX_SITE, S.ICON_VAL_SITE):
        t_entry_offs.update(range(mega.off(_site), mega.off(_site) + 4))
    t_clash = sorted((t_delta & t_earlier) - t_entry_offs)
    rec("tone_delta_disjoint_from_earlier_stages_except_entries",
        not t_clash, t_clash[:8] or "only icon entries intersect")
    # H/H+ (read-only): ledger pin vs donor, preimages identical on the
    # current root (892e), windows zero in root, disjointness vs earlier
    # stages except text/copy-end, icon entries untouched by the lane.
    hartifact = Path(S.HH_ARTIFACT_PATH).read_bytes()
    hreceipt = json.loads(Path(S.HH_RECEIPT_PATH).read_text())
    rec("hh_artifact_sha_pinned", sha256(hartifact) == S.HH_SHA256)
    rec("hh_artifact_crc_zero", binascii.crc_hqx(hartifact, 0) == 0)
    rec("hh_receipt_sha_pinned",
        file_sha256(Path(S.HH_RECEIPT_PATH)) == S.HH_RECEIPT_SHA256)
    rec("hh_receipt_base_is_donor_root",
        hreceipt["input_sha256"] == S.ROOT_SHA256_DONOR
        and hreceipt["eg_sha256"] == S.HH_SHA256)
    hledger = stills_delta_ledger(donor, hartifact)
    rec("hh_delta_ledger_pinned",
        len(hledger) == S.HH_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in hledger) == S.HH_DELTA_BYTES
        and stills_ledger_sha256(hledger) == S.HH_LEDGER_SHA256,
        {"ranges": len(hledger),
         "bytes": sum(e["hi"] - e["lo"] for e in hledger)})
    h_delta = {o for e in hledger for o in range(e["lo"], e["hi"])}
    rec("hh_preimages_identical_on_current_root",
        all(root[o] == donor[o] for o in h_delta),
        f"{len(h_delta)} delta bytes compared donor vs 892e")
    rec("hh_windows_zero_in_root",
        not any(mega.read(root, S.HH_INSTALL_WINDOW[0],
                          S.HH_INSTALL_WINDOW[1] - S.HH_INSTALL_WINDOW[0]))
        and not any(mega.read(root, S.HH_RELEASE_WINDOW[0],
                              S.HH_RELEASE_WINDOW[1] - S.HH_RELEASE_WINDOW[0])))
    rec("hh_icon_entries_untouched_by_lane",
        mega.read(hartifact, S.ICON_IDX_SITE, 4) == mega.read(donor, S.ICON_IDX_SITE, 4)
        and mega.read(hartifact, S.ICON_VAL_SITE, 4) == mega.read(donor, S.ICON_VAL_SITE, 4))
    hlayout = discover_hh_layout(hartifact)
    rec("hh_text_stub_discovered", True,
        {"stub": hex(hlayout["text_stub"]), "fallback": hex(hlayout["fallback_site"])})
    h_earlier = set(s_delta) | {o for lo, hi in earlier for o in range(lo, hi)} \
        | {o for e in bledger for o in range(e["lo"], e["hi"])} \
        | {o for e in pledget for o in range(e["lo"], e["hi"])} \
        | {o for e in tledger for o in range(e["lo"], e["hi"])}
    h_shared = set()
    for _rng in (text_rng, copy_rng):
        h_shared.update(range(_rng[0], _rng[1]))
    h_clash = sorted((h_delta & h_earlier) - h_shared)
    rec("hh_delta_disjoint_from_earlier_stages_except_shared",
        not h_clash, h_clash[:8] or "only text+copy-end intersect")
    rec("hh_copy_end_max_rule",
        max(decode_copy_end(hartifact), 0x408F0000) == 0x408F0000,
        "max(hh 0x408ee000, popup endpoint 0x408f0000) = 0x408f0000 retained")
    # Runtime deadline (delta): lane ledger vs 892e confined to core.
    _prev892e = Path(S.ROOT_EG_PATH_892E).read_bytes()
    _rartifact = Path(S.RUNTIME_ARTIFACT_PATH).read_bytes()
    _rledger = stills_delta_ledger(_prev892e, _rartifact)
    _core = (mega.off(S.FENESTRA_CORE[0]), mega.off(S.FENESTRA_CORE[1]))
    _rconfined = all(_core[0] <= e["lo"] and e["hi"] <= _core[1] for e in _rledger)
    rec("runtime_delta_core_confined",
        S.STAGE_BY_ID["runtime-deadline"].status == "implemented"
        and len(_rledger) == S.RUNTIME_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in _rledger) == S.RUNTIME_DELTA_BYTES
        and stills_ledger_sha256(_rledger) == S.RUNTIME_LEDGER_SHA256
        and _rconfined,
        f"ledger vs 892e: {len(_rledger)} ranges / "
        f"{sum(e['hi'] - e['lo'] for e in _rledger)} B excl CRC tail "
        f"(150 incl), core-confined={_rconfined}")
    # Tone badges on 892e (read-only): ledger pin vs current root, cave
    # windows zero in root, entry hooks excluded (dispatcher-owned),
    # dispatcher tone-branch targets decode correctly.
    tartifact = Path(S.TONE_ARTIFACT_PATH).read_bytes()
    treceipt = json.loads(Path(S.TONE_RECEIPT_PATH).read_text())
    rec("tone_artifact_sha_pinned", sha256(tartifact) == S.TONE_SHA256)
    rec("tone_artifact_crc_zero", binascii.crc_hqx(tartifact, 0) == 0)
    rec("tone_receipt_sha_pinned",
        file_sha256(Path(S.TONE_RECEIPT_PATH)) == S.TONE_RECEIPT_SHA256)
    rec("tone_receipt_base_is_2c956_root",
        treceipt["base_sha256"] == S.ROOT_SHA256_SUPERSEDED
        and treceipt["eg_sha256"] == S.TONE_SHA256)
    tledger = stills_delta_ledger(Path(S.ROOT_EG_PATH_SUPERSEDED).read_bytes(), tartifact)
    rec("tone_delta_ledger_pinned",
        len(tledger) == S.TONE_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in tledger) == S.TONE_DELTA_BYTES
        and stills_ledger_sha256(tledger) == S.TONE_LEDGER_SHA256,
        {"ranges": len(tledger),
         "bytes": sum(e["hi"] - e["lo"] for e in tledger)})
    rec("tone_caves_zero_in_root",
        not any(mega.read(root, S.TONE_CODE_WINDOW[0],
                          S.TONE_CODE_WINDOW[1] - S.TONE_CODE_WINDOW[0]))
        and not any(mega.read(root, S.TONE_ASSET_WINDOW[0],
                              S.TONE_ASSET_WINDOW[1] - S.TONE_ASSET_WINDOW[0])))
    rec("tone_entry_targets_pinned_stubs",
        decode_branch(tartifact, S.ICON_IDX_SITE) == S.TONE_STUB_IDX_VA
        and decode_branch(tartifact, S.ICON_VAL_SITE) == S.TONE_STUB_VAL_VA)
    _tone_on = S.STAGE_BY_ID["tone-badges"].status == "implemented"
    _idx_blob, _val_blob = build_icon_dispatchers(
        S.STILLS_ICON_IDX_PC, S.STILLS_ICON_VAL_PC,
        S.BURST_ICON_IDX_PC, S.BURST_ICON_VAL_PC,
        S.TONE_STUB_IDX_VA if _tone_on else None,
        S.TONE_STUB_VAL_VA if _tone_on else None)
    rec("tone_dispatcher_blobs_build",
        len(_idx_blob) == (72 if _tone_on else 48) and len(_val_blob) == (64 if _tone_on else 40),
        {"idx_bytes": len(_idx_blob), "val_bytes": len(_val_blob), "tone_branch": _tone_on})
    t_delta = {o for e in tledger for o in range(e["lo"], e["hi"])}
    t_earlier = set(s_delta) | {o for lo, hi in earlier for o in range(lo, hi)} \
        | {o for e in bledger for o in range(e["lo"], e["hi"])} \
        | {o for e in pledget for o in range(e["lo"], e["hi"])}
    t_entry_offs = set()
    for _site in (S.ICON_IDX_SITE, S.ICON_VAL_SITE):
        t_entry_offs.update(range(mega.off(_site), mega.off(_site) + 4))
    t_clash = sorted((t_delta & t_earlier) - t_entry_offs)
    rec("tone_delta_disjoint_from_earlier_stages_except_entries",
        not t_clash, t_clash[:8] or "only icon entries intersect")
    # H/H+ (read-only): ledger pin vs donor, preimages identical on the
    # current root (892e), windows zero in root, disjointness vs earlier
    # stages except text/copy-end, icon entries untouched by the lane.
    hartifact = Path(S.HH_ARTIFACT_PATH).read_bytes()
    hreceipt = json.loads(Path(S.HH_RECEIPT_PATH).read_text())
    rec("hh_artifact_sha_pinned", sha256(hartifact) == S.HH_SHA256)
    rec("hh_artifact_crc_zero", binascii.crc_hqx(hartifact, 0) == 0)
    rec("hh_receipt_sha_pinned",
        file_sha256(Path(S.HH_RECEIPT_PATH)) == S.HH_RECEIPT_SHA256)
    rec("hh_receipt_base_is_donor_root",
        hreceipt["input_sha256"] == S.ROOT_SHA256_DONOR
        and hreceipt["eg_sha256"] == S.HH_SHA256)
    hledger = stills_delta_ledger(donor, hartifact)
    rec("hh_delta_ledger_pinned",
        len(hledger) == S.HH_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in hledger) == S.HH_DELTA_BYTES
        and stills_ledger_sha256(hledger) == S.HH_LEDGER_SHA256,
        {"ranges": len(hledger),
         "bytes": sum(e["hi"] - e["lo"] for e in hledger)})
    h_delta = {o for e in hledger for o in range(e["lo"], e["hi"])}
    rec("hh_preimages_identical_on_current_root",
        all(root[o] == donor[o] for o in h_delta),
        f"{len(h_delta)} delta bytes compared donor vs 892e")
    rec("hh_windows_zero_in_root",
        not any(mega.read(root, S.HH_INSTALL_WINDOW[0],
                          S.HH_INSTALL_WINDOW[1] - S.HH_INSTALL_WINDOW[0]))
        and not any(mega.read(root, S.HH_RELEASE_WINDOW[0],
                              S.HH_RELEASE_WINDOW[1] - S.HH_RELEASE_WINDOW[0])))
    rec("hh_icon_entries_untouched_by_lane",
        mega.read(hartifact, S.ICON_IDX_SITE, 4) == mega.read(donor, S.ICON_IDX_SITE, 4)
        and mega.read(hartifact, S.ICON_VAL_SITE, 4) == mega.read(donor, S.ICON_VAL_SITE, 4))
    hlayout = discover_hh_layout(hartifact)
    rec("hh_text_stub_discovered", True,
        {"stub": hex(hlayout["text_stub"]), "fallback": hex(hlayout["fallback_site"])})
    h_earlier = set(s_delta) | {o for lo, hi in earlier for o in range(lo, hi)} \
        | {o for e in bledger for o in range(e["lo"], e["hi"])} \
        | {o for e in pledget for o in range(e["lo"], e["hi"])} \
        | {o for e in tledger for o in range(e["lo"], e["hi"])}
    h_shared = set()
    for _rng in (text_rng, copy_rng):
        h_shared.update(range(_rng[0], _rng[1]))
    h_clash = sorted((h_delta & h_earlier) - h_shared)
    rec("hh_delta_disjoint_from_earlier_stages_except_shared",
        not h_clash, h_clash[:8] or "only text+copy-end intersect")
    rec("hh_copy_end_max_rule",
        max(decode_copy_end(hartifact), 0x408F0000) == 0x408F0000,
        "max(hh 0x408ee000, popup endpoint 0x408f0000) = 0x408f0000 retained")
    # Tone-catalog fix (read-only): ledger pin vs current root, disjoint
    # from the root delta (log+stall+runtime) and from the tone delta.
    cartifact = Path(S.CATALOG_ARTIFACT_PATH).read_bytes()
    crec = json.loads(Path(S.CATALOG_RECEIPT_PATH).read_text())
    rec("catalog_artifact_sha_pinned", sha256(cartifact) == S.CATALOG_SHA256)
    rec("catalog_receipt_sha_pinned",
        file_sha256(Path(S.CATALOG_RECEIPT_PATH)) == S.CATALOG_RECEIPT_SHA256)
    rec("catalog_receipt_base_is_current_root",
        crec["input"]["sha256"] == S.ROOT_SHA256
        and crec["output"]["sha256"] == S.CATALOG_SHA256)
    cledger = stills_delta_ledger(root, cartifact)
    rec("catalog_delta_ledger_pinned",
        len(cledger) == S.CATALOG_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in cledger) == S.CATALOG_DELTA_BYTES
        and stills_ledger_sha256(cledger) == S.CATALOG_LEDGER_SHA256,
        {"ranges": len(cledger),
         "bytes": sum(e["hi"] - e["lo"] for e in cledger)})
    c_delta = {o for e in cledger for o in range(e["lo"], e["hi"])}
    rec("catalog_delta_disjoint_from_root_delta",
        not (c_delta & relabel_offs),
        f"{len(c_delta & relabel_offs)} overlapping bytes")
    rec("catalog_delta_disjoint_from_tone_delta",
        not (c_delta & t_delta),
        f"{len(c_delta & t_delta)} overlapping bytes")
    # Tone visibility (read-only): word preimage on root, artifact pins,
    # disjoint from the root delta and from the tone delta.
    vartifact = Path(S.VISIBILITY_ARTIFACT_PATH).read_bytes()
    _rowfix_base_path = Path(S.RELEASE_ROOT) / "compose-v2-r24/zf-c301-compose-v2.eg.bin"
    _rowfix_base = _rowfix_base_path.read_bytes() if _rowfix_base_path.is_file() else b""
    _rowfix_ledger = stills_delta_ledger(_rowfix_base, Path(S.ROWFIX_ARTIFACT_PATH).read_bytes()) if _rowfix_base else []
    rec("rowfix_ledger_pinned_vs_r24",
        bool(_rowfix_base) and sha256(_rowfix_base) == S.ROWFIX_BASE_SHA256
        and len(_rowfix_ledger) == S.ROWFIX_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in _rowfix_ledger) == S.ROWFIX_DELTA_BYTES
        and stills_ledger_sha256(_rowfix_ledger) == S.ROWFIX_LEDGER_SHA256,
        {"ranges": len(_rowfix_ledger),
         "bytes": sum(e["hi"] - e["lo"] for e in _rowfix_ledger)})
    vreceipt = json.loads(Path(S.VISIBILITY_RECEIPT_PATH).read_text())
    _voff = mega.off(S.VISIBILITY_WORD_VA)
    rec("visibility_artifact_sha_pinned", sha256(vartifact) == S.VISIBILITY_SHA256)
    rec("visibility_receipt_sha_pinned",
        file_sha256(Path(S.VISIBILITY_RECEIPT_PATH)) == S.VISIBILITY_RECEIPT_SHA256)
    rec("visibility_receipt_identity",
        vreceipt["input"]["sha256"] == "99a6b12d1c5a6ab9a790b060b5eac82dc605de0f28d414e53158a18bce3f3be0"
        and vreceipt["output"]["sha256"] == S.VISIBILITY_SHA256)
    rec("visibility_word_preimage_on_root",
        root[_voff:_voff + 4] == struct.pack("<I", S.VISIBILITY_BEFORE_WORD)
        and vartifact[_voff:_voff + 4] == struct.pack("<I", S.VISIBILITY_AFTER_WORD))
    rec("visibility_word_disjoint_from_root_delta",
        _voff not in relabel_offs and (_voff + 3) not in relabel_offs)
    rec("visibility_word_disjoint_from_tone_delta",
        all(not (_voff <= o < _voff + 4) for o in t_delta))
    # Tone-rowfix pins are covered by rowfix_ledger_pinned_vs_r24 above
    # plus the receipt identity recorded here.
    _rowfix_artifact = Path(S.ROWFIX_ARTIFACT_PATH).read_bytes()
    rec("rowfix_artifact_sha_pinned", sha256(_rowfix_artifact) == S.ROWFIX_SHA256)
    rec("rowfix_receipt_sha_pinned",
        file_sha256(Path(S.ROWFIX_RECEIPT_PATH)) == S.ROWFIX_RECEIPT_SHA256)
    # Tone-visibility fix (read-only): artifact pins, ledger vs r24 base,
    # cave zero in root, call word targets the cave.
    _vis_artifact = Path(S.VISIBILITY_ARTIFACT_PATH).read_bytes() \
        if hasattr(S, "VISIBILITY_ARTIFACT_PATH") else b""
    _visfix_artifact = Path(S.VISFIX_ARTIFACT_PATH).read_bytes()
    _visfix_receipt = json.loads(Path(S.VISFIX_RECEIPT_PATH).read_text())
    _r24_path = Path(S.RELEASE_ROOT) / "compose-v2-r25/zf-c301-compose-v2.eg.bin"
    _r24 = _r24_path.read_bytes() if _r24_path.is_file() else b""
    _vledger = stills_delta_ledger(_r24, _visfix_artifact) if _r24 else []
    rec("visfix_artifact_sha_pinned", sha256(_visfix_artifact) == S.VISFIX_SHA256)
    rec("visfix_receipt_sha_pinned",
        file_sha256(Path(S.VISFIX_RECEIPT_PATH)) == S.VISFIX_RECEIPT_SHA256)
    rec("visfix_receipt_identity",
        _visfix_receipt["input"]["sha256"] == S.VISFIX_LANE_BASE_SHA256
        and _visfix_receipt["output"]["sha256"] == S.VISFIX_SHA256)
    rec("visfix_ledger_pinned_vs_r24",
        bool(_r24) and sha256(_r24) == S.VISFIX_BASE_SHA256
        and len(_vledger) == S.VISFIX_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in _vledger) == S.VISFIX_DELTA_BYTES
        and stills_ledger_sha256(_vledger) == S.VISFIX_LEDGER_SHA256,
        {"ranges": len(_vledger),
         "bytes": sum(e["hi"] - e["lo"] for e in _vledger)})
    rec("visfix_cave_zero_in_root",
        not any(mega.read(root, S.VISFIX_CAVE_WINDOW[0],
                          S.VISFIX_CAVE_WINDOW[1] - S.VISFIX_CAVE_WINDOW[0])))
    _vcall = struct.unpack_from("<I", _visfix_artifact, mega.off(S.VISFIX_CALL_SITE))[0]
    rec("visfix_call_word_targets_cave",
        S.VISIBILITY_AFTER_WORD == _vcall
        or mega.decode_b(S.VISFIX_CALL_SITE, _vcall) == S.VISFIX_CAVE_WINDOW[0])
    # Tone-enter binding (read-only): artifact pins, ledger vs r26 base,
    # tab field preimages on the r26 composite.
    _enter_artifact = Path(S.ENTERFIX_ARTIFACT_PATH).read_bytes()
    _enter_receipt = json.loads(Path(S.ENTERFIX_RECEIPT_PATH).read_text())
    _r26_path = Path(S.RELEASE_ROOT) / "compose-v2-r26/zf-c301-compose-v2.eg.bin"
    _r26 = _r26_path.read_bytes() if _r26_path.is_file() else b""
    _eledger = stills_delta_ledger(_r26, _enter_artifact) if _r26 else []
    rec("enterfix_artifact_sha_pinned", sha256(_enter_artifact) == S.ENTERFIX_SHA256)
    rec("enterfix_receipt_sha_pinned",
        file_sha256(Path(S.ENTERFIX_RECEIPT_PATH)) == S.ENTERFIX_RECEIPT_SHA256)
    rec("enterfix_receipt_identity",
        _enter_receipt["input"]["sha256"] == S.ENTERFIX_BASE_SHA256
        and _enter_receipt["output"]["sha256"] == S.ENTERFIX_SHA256)
    rec("enterfix_ledger_pinned_vs_r26",
        bool(_r26) and sha256(_r26) == S.ENTERFIX_BASE_SHA256
        and len(_eledger) == S.ENTERFIX_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in _eledger) == S.ENTERFIX_DELTA_BYTES
        and stills_ledger_sha256(_eledger) == S.ENTERFIX_LEDGER_SHA256,
        {"ranges": len(_eledger),
         "bytes": sum(e["hi"] - e["lo"] for e in _eledger)})
    rec("enterfix_field_preimages_on_r26",
        bool(_r26)
        and struct.unpack_from("<H", _r26, mega.off(S.ENTERFIX_SLOT2_KEY_VA))[0]
            == S.ENTERFIX_SLOT2_KEY_BEFORE
        and struct.unpack_from("<I", _r26, mega.off(S.ENTERFIX_SLOT2_GETTER_VA))[0]
            == S.ENTERFIX_SLOT2_GETTER_BEFORE
        and struct.unpack_from("<H", _r26, mega.off(S.ENTERFIX_SLOT3_KEY_VA))[0]
            == S.ENTERFIX_SLOT3_KEY_BEFORE)
    # Tone LUT registration (read-only): artifact pins, ledger vs r27
    # base, head decode (x1=cave, count 30), cave zero preimages.
    _lut_artifact = Path(S.LUT_ARTIFACT_PATH).read_bytes()
    _lut_receipt = json.loads(Path(S.LUT_RECEIPT_PATH).read_text())
    _r27_path = Path(S.RELEASE_ROOT) / "compose-v2-r27/zf-c301-compose-v2.eg.bin"
    _r27 = _r27_path.read_bytes() if _r27_path.is_file() else b""
    _lledger = stills_delta_ledger(_r27, _lut_artifact) if _r27 else []
    rec("lut_artifact_sha_pinned", sha256(_lut_artifact) == S.LUT_SHA256)
    rec("lut_receipt_sha_pinned",
        file_sha256(Path(S.LUT_RECEIPT_PATH)) == S.LUT_RECEIPT_SHA256)
    rec("lut_receipt_identity",
        _lut_receipt["input"]["sha256"] == S.LUT_LANE_BASE_SHA256
        and _lut_receipt["output"]["sha256"] == S.LUT_SHA256)
    rec("lut_ledger_pinned_vs_r27",
        bool(_r27) and sha256(_r27) == S.LUT_BASE_SHA256
        and len(_lledger) == S.LUT_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in _lledger) == S.LUT_DELTA_BYTES
        and stills_ledger_sha256(_lledger) == S.LUT_LEDGER_SHA256,
        {"ranges": len(_lledger),
         "bytes": sum(e["hi"] - e["lo"] for e in _lledger)})
    rec("lut_head_decodes_cave_count30",
        _decode_movz_movk(_lut_artifact, S.LUT_HEAD_MOVZ_VA, S.LUT_HEAD_MOVK_VA)
            == S.LUT_CAVE_WINDOW[0]
        and bool(_r27)
        and _decode_movz_movk(_r27, S.LUT_HEAD_MOVZ_VA, S.LUT_HEAD_MOVK_VA)
            == S.LUT_OLD_HEAD
        and ((struct.unpack_from("<I", _lut_artifact, mega.off(S.LUT_COUNT_VA))[0] >> 5) & 0xFFFF)
            == S.LUT_COUNT_AFTER
        and ((struct.unpack_from("<I", _r27, mega.off(S.LUT_COUNT_VA))[0] >> 5) & 0xFFFF)
            == S.LUT_COUNT_BEFORE)
    rec("lut_cave_zero_in_root_and_r27",
        not any(mega.read(root, S.LUT_CAVE_WINDOW[0],
                          S.LUT_CAVE_WINDOW[1] - S.LUT_CAVE_WINDOW[0]))
        and bool(_r27)
        and not any(_r27[mega.off(S.LUT_CAVE_WINDOW[0]):mega.off(S.LUT_CAVE_WINDOW[1])]))
    # Tone-exposure revert (read-only): pins, ledger vs r28 base, stock
    # asserts on the candidate, tone row/tab spans stock-equal to root.
    _rev_artifact = Path(S.REVERT_ARTIFACT_PATH).read_bytes()
    _rev_receipt = json.loads(Path(S.REVERT_RECEIPT_PATH).read_text())
    _r28_path = Path(S.RELEASE_ROOT) / "compose-v2-r28/zf-c301-compose-v2.eg.bin"
    _r28 = _r28_path.read_bytes() if _r28_path.is_file() else b""
    _rvledger = stills_delta_ledger(_r28, _rev_artifact) if _r28 else []
    rec("revert_artifact_sha_pinned", sha256(_rev_artifact) == S.REVERT_SHA256)
    rec("revert_receipt_sha_pinned",
        file_sha256(Path(S.REVERT_RECEIPT_PATH)) == S.REVERT_RECEIPT_SHA256)
    rec("revert_receipt_identity",
        _rev_receipt["input"]["sha256"] == S.REVERT_LANE_BASE_SHA256
        and _rev_receipt["output"]["sha256"] == S.REVERT_SHA256)
    rec("revert_ledger_pinned_vs_r28",
        bool(_r28) and sha256(_r28) == S.REVERT_BASE_SHA256
        and len(_rvledger) == S.REVERT_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in _rvledger) == S.REVERT_DELTA_BYTES
        and stills_ledger_sha256(_rvledger) == S.REVERT_LEDGER_SHA256,
        {"ranges": len(_rvledger),
         "bytes": sum(e["hi"] - e["lo"] for e in _rvledger)})
    rec("revert_stock_path_asserts",
        struct.unpack_from("<I", _rev_artifact, mega.off(S.VISIBILITY_WORD_VA))[0]
            == S.VISIBILITY_BEFORE_WORD
        and struct.unpack_from("<I", _rev_artifact, mega.off(S.VISFIX_CALL_SITE))[0]
            == S.REVERT_STOCK_CALL_WORD
        and not any(_rev_artifact[mega.off(S.VISFIX_CAVE_WINDOW[0]):mega.off(S.VISFIX_CAVE_WINDOW[1])])
        and not any(_rev_artifact[mega.off(S.LUT_CAVE_WINDOW[0]):mega.off(S.LUT_CAVE_WINDOW[1])])
        and _decode_movz_movk(_rev_artifact, S.LUT_HEAD_MOVZ_VA, S.LUT_HEAD_MOVK_VA)
            == S.LUT_OLD_HEAD
        and ((struct.unpack_from("<I", _rev_artifact, mega.off(S.LUT_COUNT_VA))[0] >> 5) & 0xFFFF)
            == S.LUT_COUNT_BEFORE)
    rec("revert_row_tab_stock_vs_root",
        _rev_artifact[mega.off(0x439E086C):mega.off(0x439E086C) + 0x20]
            == mega.read(root, 0x439E086C, 0x20)
        and _rev_artifact[mega.off(0x43A06C28):mega.off(0x43A06E28)]
            == mega.read(root, 0x43A06C28, 0x43A06E28 - 0x43A06C28))
    # Release-cmp fix (read-only): pins, ledger vs 6f7ce980 base, word
    # preimage, word outside every active cave window.
    _cmp_artifact = Path(S.CMPFIX_ARTIFACT_PATH).read_bytes()
    _cmp_receipt = json.loads(Path(S.CMPFIX_RECEIPT_PATH).read_text())
    _cmp_base_path = Path(S.RELEASE_ROOT) / "compose-v2-r30/zf-c301-compose-v2.eg.bin"
    _cmp_base = _cmp_base_path.read_bytes() if _cmp_base_path.is_file() else b""
    _cmledger = stills_delta_ledger(_cmp_base, _cmp_artifact) if _cmp_base else []
    rec("cmpfix_artifact_sha_pinned", sha256(_cmp_artifact) == S.CMPFIX_SHA256)
    rec("cmpfix_receipt_sha_pinned",
        file_sha256(Path(S.CMPFIX_RECEIPT_PATH)) == S.CMPFIX_RECEIPT_SHA256)
    rec("cmpfix_receipt_identity",
        _cmp_receipt["input"]["sha256"] == S.CMPFIX_BASE_SHA256
        and _cmp_receipt["output"]["sha256"] == S.CMPFIX_SHA256)
    rec("cmpfix_ledger_pinned_vs_6f7ce980",
        bool(_cmp_base) and sha256(_cmp_base) == S.CMPFIX_BASE_SHA256
        and len(_cmledger) == S.CMPFIX_DELTA_RANGES
        and sum(e["hi"] - e["lo"] for e in _cmledger) == S.CMPFIX_DELTA_BYTES
        and stills_ledger_sha256(_cmledger) == S.CMPFIX_LEDGER_SHA256,
        {"ranges": len(_cmledger),
         "bytes": sum(e["hi"] - e["lo"] for e in _cmledger)})
    rec("cmpfix_word_preimage_on_base",
        bool(_cmp_base)
        and struct.unpack_from("<I", _cmp_base, mega.off(S.CMPFIX_WORD_VA))[0]
            == S.CMPFIX_BEFORE_WORD
        and struct.unpack_from("<I", _cmp_artifact, mega.off(S.CMPFIX_WORD_VA))[0]
            == S.CMPFIX_AFTER_WORD)
    rec("cmpfix_word_not_in_any_window",
        all(not (w.lo <= S.CMPFIX_WORD_VA < w.hi) for w in S.active_windows()))
    rec("qemu_boot_gate_pass",
        S.QEMU_BOOT_GATE.get("status") == "PASS"
        and S.QEMU_BOOT_GATE.get("pass_for_sha256") == S.COMPOSITE_SHA256,
        S.QEMU_BOOT_GATE.get("fix_status"))
    badges = verify_badges_in_root(root)
    rec("badges_already_in_root", True, badges["hook_targets"])

    ok = all(c["ok"] for c in checks)
    return {
        "mode": "dry-run", "writes": False, "ok": ok,
        "stage_order": list(S.STAGE_ORDER),
        "stages": [{"index": s.index, "id": s.stage_id, "title": s.title,
                    "status": s.status,
                    "windows": [w.as_dict() for w in s.windows],
                    "evidence_windows": [w.as_dict() for w in s.evidence_windows],
                    "required_copy_end": (hex(s.required_copy_end)
                                          if s.required_copy_end else None),
                    "legacy_copy_end": (hex(s.legacy_copy_end)
                                        if s.legacy_copy_end else None),
                    "builder_ref": s.builder_ref, "interface": s.interface}
                   for s in S.STAGES],
        "window_states_in_root": window_states,
        "pin_stability": plan["pin_stability"],
        "composite_final": False,
        "conflicts_detected": plan["conflicts_detected"],
        "shared_site_claims": plan["shared_site_claims"],
        "copy_end_progression_required": plan["copy_end_progression_required"],
        "final_required_copy_end": plan["final_required_copy_end"],
        "preimage_checks": checks,
        "failures": [c["check"] for c in checks if not c["ok"]],
    }


# -------------------------------------------------------------------- build
def build(out_dir: Path, *, battery_mode: str = "artifact",
          include_stages: Optional[Sequence[str]] = None,
          strict_complete: bool = False,
          root_eg: Optional[Path] = None,
          prores_artifact: Optional[Path] = None,
          battery_artifact: Optional[Path] = None,
          battery_receipt: Optional[Path] = None,
          stills_artifact: Optional[Path] = None,
          burst_artifact: Optional[Path] = None,
          burst_artifact_bytes: Optional[bytes] = None,
          popup_artifact: Optional[Path] = None,
          runtime_artifact: Optional[Path] = None,
          runtime_artifact_bytes: Optional[bytes] = None,
          allow_no_runtime: bool = False,
          allow_qemu_blocked: bool = False,
          clang: str = "clang",
          binutils_prefix: str = "aarch64-elf-") -> dict:
    out_dir = Path(out_dir)
    validate_include(include_stages, strict_complete)
    # Fail closed on a missing runtime stage: without the deadline fix the
    # four-module card can hit CALL SETUP, so a final candidate must never
    # be built silently without it.  --allow-no-runtime is an explicit
    # interim-only opt-out (receipt records the blocker).
    _runtime_spec = S.STAGE_BY_ID["runtime-deadline"]
    if _runtime_spec.status == "pending" and not allow_no_runtime \
            and runtime_artifact_bytes is None and runtime_artifact is None \
            and S.RUNTIME_SHA256 is None:
        raise ComposeError(
            "runtime-deadline stage absent: no v2-runtime-fixed build on "
            "892e01af has been published/pinned; refusing to build a final "
            "candidate without it (pass --allow-no-runtime only for an "
            "explicitly interim composite)")
    # Publish gate: a failed/blocked QEMU boot gate makes the composite
    # unpublishable.  Default builds refuse; --allow-qemu-blocked builds
    # an explicitly interim artifact (receipt status BLOCKED_QEMU_BOOT_GATE,
    # publishable=false).  Gate clears only when stages.QEMU_BOOT_GATE
    # status is updated to PASS on the corrected merged root.
    _qemu_failed = S.QEMU_BOOT_GATE.get("status") != "PASS"
    if _qemu_failed and not allow_qemu_blocked:
        raise ComposeError(
            "QEMU boot gate FAILED (see stages.QEMU_BOOT_GATE): refusing to "
            "build a publishable candidate (pass --allow-qemu-blocked only "
            "for an explicitly interim artifact)")
    plan = check_plan()
    if out_dir.exists():
        raise ComposeError(f"output directory already exists: {out_dir}")

    root, root_path = load_root(root_eg)
    out_dir.mkdir(parents=True)
    work = out_dir / "_obj"
    work.mkdir()

    entries: List[dict] = []
    current = root
    current_sha = sha256(current)

    # 1. root
    root_receipt = root_path.parent / "build_final.receipt.json"
    spec = S.STAGE_BY_ID["video-r10"]
    entries.append(stage_entry(
        spec, "root", current_sha, current_sha,
        evidence={"path": str(root_path), "sha256": current_sha,
                  "package_sha256_prefix": S.ROOT_PACKAGE_SHA256_PREFIX,
                  "package_sha256": S.ROOT_PACKAGE_SHA256,
                  "body_sha256": S.ROOT_BODY_SHA256,
                  "superseded_root_sha256": S.ROOT_SHA256_SUPERSEDED,
                  "source_identity": S.VIDEO_SOURCE_IDENTITY,
                  "build_receipt": {"path": str(root_receipt),
                                    "sha256": file_sha256(root_receipt)
                                    if root_receipt.is_file() else None},
                  "crc16_residue": 0},
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(current))))

    # 2. runtime-deadline (adopted as root 380f4daa; verified in-root here)
    spec = S.STAGE_BY_ID["runtime-deadline"]
    if spec.status == "already_in_root":
        _prev = Path(S.ROOT_EG_PATH_PRE_RUNTIME).read_bytes()
        if sha256(_prev) != S.ROOT_SHA256_PRE_RUNTIME:
            raise ComposeError("runtime: pre-runtime reference file sha256 mismatch")
        _all_diffs = mega.differing_offsets(_prev, current)
        _diffs = [o for o in _all_diffs if o < len(current) - 2]
        def _nranges(offs):
            n = 0
            prev = None
            for o in sorted(offs):
                if prev is None or o != prev + 1:
                    n += 1
                prev = o
            return n
        _core = (mega.off(S.FENESTRA_CORE[0]), mega.off(S.FENESTRA_CORE[1]))
        if not _diffs or any(not (_core[0] <= o < _core[1]) for o in _diffs):
            raise ComposeError(
                "runtime-deadline: root delta vs 892e01af is empty or escapes "
                "the Fenestra core (runtime fix not in root?)")
        if decode_copy_end(current) != decode_copy_end(_prev):
            raise ComposeError("runtime-deadline: copy endpoint changed vs 892e")
        entries.append(stage_entry(
            spec, "already_in_root", current_sha, current_sha,
            evidence={"root_sha256": S.ROOT_SHA256,
                      "runtime_build_sha256": S.RUNTIME_BUILD_SHA256,
                      "delta_vs_892e_bytes": len(_diffs),
                      "delta_vs_892e_bytes_excl_crc_tail": len(_diffs),
                      "delta_vs_892e_bytes_incl_crc_tail": len(_all_diffs),
                      "delta_vs_892e_ranges_excl_crc_tail": _nranges(_diffs),
                      "delta_vs_892e_ranges_incl_crc_tail": _nranges(_all_diffs),
                      "core_confined": True,
                      "note": "v2-runtime-r5 adopted as stage-1 root "
                              "(380f4daa); delta vs 892e01af confined to "
                              "Fenestra core, copy-end unchanged. Counts: "
                              "148 B / 12 ranges excl CRC tail = lane's "
                              "150 B / 13 ranges incl tail."},
            copy_before=hex(decode_copy_end(current)),
            copy_after=hex(decode_copy_end(current))))
    elif spec.status == "implemented":
        _b892e = Path(S.ROOT_EG_PATH_892E).read_bytes()
        nxt, res = apply_runtime(current, root, base_892e=_b892e,
                                 artifact_bytes=runtime_artifact_bytes,
                                 artifact_path=runtime_artifact)
        entries.append(stage_entry(
            spec, "implemented", current_sha, sha256(nxt),
            extents=res["extents"], ranges=res["changed_ranges"],
            evidence=res["evidence"],
            copy_before=hex(decode_copy_end(current)),
            copy_after=hex(decode_copy_end(nxt))))
        current, current_sha = nxt, sha256(nxt)
    else:
        entries.append(stage_entry(
            spec, "pending_not_applied", current_sha, current_sha,
            evidence={"pending": True,
                      "blocker": "no v2-runtime-fixed EG on 892e01af published "
                                 "yet (searched release build tree); old "
                                 "phase-1 r4/r5 artifacts are not transplantable",
                      "interface": spec.interface},
            copy_before=hex(decode_copy_end(current)),
            copy_after=hex(decode_copy_end(current))))

    # 3. tone-catalog (pinned catalog delta vs root; disjoint from all later deltas)
    spec = S.STAGE_BY_ID["tone-catalog"]
    nxt, res = apply_tone_catalog(current, root)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 4. starfix (pinned label delta vs 2c956 base; disjoint from tone-catalog)
    spec = S.STAGE_BY_ID["starfix"]
    _base2c = Path(S.ROOT_EG_PATH_SUPERSEDED).read_bytes()
    nxt, res = apply_starfix(current, _base2c)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 4. prores-stop (receipt-verified delta; fix script not re-run)
    spec = S.STAGE_BY_ID["prores-stop"]
    nxt, res = apply_prores_stop(current, artifact_path=prores_artifact)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 3. battery r9
    spec = S.STAGE_BY_ID["battery-hud-r9"]
    intermediate_path = work / "prores-stop-composite.eg.bin"
    intermediate_path.write_bytes(current)
    nxt, res = apply_battery(current, work, mode=battery_mode, root_bytes=root,
                             base_source_path=intermediate_path,
                             artifact_path=battery_artifact,
                             receipt_path=battery_receipt,
                             clang=clang, binutils_prefix=binutils_prefix)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 4. stills rebase (pinned delta; shared sites integration-owned)
    spec = S.STAGE_BY_ID["stills-areas"]
    donor_path = Path(S.ROOT_EG_PATH_DONOR)
    donor = donor_path.read_bytes()
    if sha256(donor) != S.ROOT_SHA256_DONOR:
        raise ComposeError("donor root file sha256 != pinned donor root 55ad3598")
    nxt, res = apply_stills(
        current, root, donor_root=donor,
        artifact_path=Path(stills_artifact) if stills_artifact else work / "stills-relocated.eg.bin")
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 5-7. In fixed order: pending stages are carried through unchanged and
    # explicitly reported; implemented stages apply at their position.
    for _spec in S.STAGES:
        if _spec.index <= 7 or _spec.index >= 13:
            continue
        if _spec.status == "already_in_root":
            if _spec.stage_id == "runtime-deadline":
                # Runtime fix adopted as root: re-derive delta vs 892e and
                # assert confinement to the Fenestra core + endpoint equal.
                _prev = Path(S.ROOT_EG_PATH_PRE_RUNTIME).read_bytes()
                if sha256(_prev) != S.ROOT_SHA256_PRE_RUNTIME:
                    raise ComposeError("runtime: pre-runtime reference file sha256 mismatch")
                _diffs = [o for o in mega.differing_offsets(_prev, current)
                          if o < len(current) - 2]
                _core = (mega.off(S.FENESTRA_CORE[0]), mega.off(S.FENESTRA_CORE[1]))
                if not _diffs or any(not (_core[0] <= o < _core[1]) for o in _diffs):
                    raise ComposeError(
                        "runtime-deadline: root delta vs 892e01af is empty or "
                        "escapes the Fenestra core (runtime fix not in root?)")
                if decode_copy_end(current) != decode_copy_end(_prev):
                    raise ComposeError("runtime-deadline: copy endpoint changed vs 892e")
                entries.append(stage_entry(
                    _spec, "already_in_root", current_sha, current_sha,
                    evidence={"root_sha256": S.ROOT_SHA256,
                              "runtime_build_sha256": S.RUNTIME_BUILD_SHA256,
                              "delta_vs_892e_bytes": len(_diffs),
                              "core_confined": True,
                              "note": "v2-runtime-r5 adopted as stage-1 root "
                                      "(380f4daa); delta vs 892e01af confined "
                                      "to Fenestra core, copy-end unchanged"},
                    copy_before=hex(decode_copy_end(current)),
                    copy_after=hex(decode_copy_end(current))))
                continue
            # Log stage merged into stage 1: verify its presence in the
            # current image (c301log_current_mode in the log cave) and
            # emit a no-op entry; never compose it as a separate delta.
            _cm = mega.read(current, 0x4019B440, 64)
            if not any(_cm):
                raise ComposeError(
                    "log-fixes: c301log_current_mode region is zero in the "
                    "current image (corrected log stage not present in root)")
            entries.append(stage_entry(
                _spec, "already_in_root", current_sha, current_sha,
                evidence={"root_sha256": S.ROOT_SHA256,
                          "log_stage_sha256": S.LOG_STAGE_CANDIDATE_SHA256,
                          "current_mode_window_sha256": sha256(_cm),
                          "note": "dc312aff merged into stage-1 root; "
                                  "verified present (nonzero at 0x4019b440), writes nothing"},
                copy_before=hex(decode_copy_end(current)),
                copy_after=hex(decode_copy_end(current))))
        elif _spec.status == "pending":
            entries.append(stage_entry(
                _spec, "pending_not_applied", current_sha, current_sha,
                evidence={"pending": True,
                          "interface": _spec.interface,
                          "builder_ref": _spec.builder_ref,
                          "reason": "no checked delta on the v2 root yet; including "
                                    "this stage in a build hard-fails (see --include-stage)"},
                copy_before=hex(decode_copy_end(current)),
                copy_after=hex(decode_copy_end(current))))
        elif _spec.stage_id == "native-burst":
            nxt, res = apply_burst(current, donor,
                                   artifact_bytes=burst_artifact_bytes,
                                   artifact_path=Path(burst_artifact) if burst_artifact
                                   else Path(S.BURST_ARTIFACT_PATH))
            entries.append(stage_entry(
                _spec, "implemented", current_sha, sha256(nxt),
                extents=res["extents"], ranges=res["changed_ranges"],
                evidence=res["evidence"],
                copy_before=hex(decode_copy_end(current)),
                copy_after=hex(decode_copy_end(nxt))))
            current, current_sha = nxt, sha256(nxt)
        elif _spec.stage_id == "popup-coverage":
            nxt, res = apply_popup(current, donor,
                                   artifact_path=Path(popup_artifact) if popup_artifact
                                   else Path(S.POPUP_ARTIFACT_PATH))
            entries.append(stage_entry(
                _spec, "implemented", current_sha, sha256(nxt),
                extents=res["extents"], ranges=res["changed_ranges"],
                evidence=res["evidence"],
                copy_before=hex(decode_copy_end(current)),
                copy_after=hex(decode_copy_end(nxt))))
            current, current_sha = nxt, sha256(nxt)
        elif _spec.stage_id == "tone-badges":
            _base2c = Path(S.ROOT_EG_PATH_SUPERSEDED).read_bytes()
            nxt, res = apply_tone(current, _base2c)
            entries.append(stage_entry(
                _spec, "implemented", current_sha, sha256(nxt),
                extents=res["extents"], ranges=res["changed_ranges"],
                evidence=res["evidence"],
                copy_before=hex(decode_copy_end(current)),
                copy_after=hex(decode_copy_end(nxt))))
            current, current_sha = nxt, sha256(nxt)
        elif _spec.stage_id == "hh-depth-sync":
            nxt, res = apply_hh(current, donor)
            entries.append(stage_entry(
                _spec, "implemented", current_sha, sha256(nxt),
                extents=res["extents"], ranges=res["changed_ranges"],
                evidence=res["evidence"],
                copy_before=hex(decode_copy_end(current)),
                copy_after=hex(decode_copy_end(nxt))))
            current, current_sha = nxt, sha256(nxt)
        else:  # pragma: no cover - ledger/programming mismatch
            raise ComposeError(f"stage {_spec.stage_id} has no build path")

    # 13. badges (already in root, verified no-op)
    spec = S.STAGE_BY_ID["badges-log3g10"]
    evidence = verify_badges_in_root(current)
    entries.append(stage_entry(
        spec, "already_in_root", current_sha, current_sha,
        evidence=evidence,
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(current))))

    # 14. tone-visibility (single-word override on the full composite)
    spec = S.STAGE_BY_ID["tone-visibility"]
    nxt, res = apply_tone_visibility(current)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 15. tone-rowfix (7-byte row-record delta on the full composite)
    spec = S.STAGE_BY_ID["tone-rowfix"]
    nxt, res = apply_tone_rowfix(current)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 16. tone-visibility-fix (cave+call+icon delta on the full composite)
    spec = S.STAGE_BY_ID["tone-visibility-fix"]
    nxt, res = apply_tone_visibility_fix(current)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 17. tone-enter-binding (7-byte tab-binding delta on the full composite)
    spec = S.STAGE_BY_ID["tone-enter-binding"]
    nxt, res = apply_tone_enterfix(current)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 18. tone-lut-registration (relocated LUT + head + slots donor delta)
    spec = S.STAGE_BY_ID["tone-lut-registration"]
    nxt, res = apply_tone_lut_registration(current)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 19. tone-exposure-revert (inverse of all exposure writes -> stock)
    spec = S.STAGE_BY_ID["tone-exposure-revert"]
    nxt, res = apply_tone_exposure_revert(current)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # 20. release-cmp-fix (one-word resolver bound correction, C20 hang)
    spec = S.STAGE_BY_ID["release-cmp-fix"]
    nxt, res = apply_release_cmp_fix(current)
    entries.append(stage_entry(
        spec, "implemented", current_sha, sha256(nxt),
        extents=res["extents"], ranges=res["changed_ranges"],
        evidence=res["evidence"],
        copy_before=hex(decode_copy_end(current)),
        copy_after=hex(decode_copy_end(nxt))))
    current, current_sha = nxt, sha256(nxt)

    # ---- final invariants -------------------------------------------------
    check_crc(current, "composite")
    if len(current) != mega.EG_SIZE:
        raise ComposeError("composite size mismatch")
    check_window_coverage(current, S.active_windows(), "composite")
    if S.COMPOSITE_SHA256 is not None and current_sha != S.COMPOSITE_SHA256:
        raise ComposeError(
            f"composite sha256 {current_sha} != pinned {S.COMPOSITE_SHA256}")
    # Hash-bound gate: PASS applies only to the exact evidenced hash.
    _gate_pass_hash = S.QEMU_BOOT_GATE.get("pass_for_sha256")
    if S.QEMU_BOOT_GATE.get("status") == "PASS" and _gate_pass_hash != current_sha \
            and not allow_qemu_blocked:
        raise ComposeError(
            f"QEMU boot gate PASS is bound to {_gate_pass_hash}, not this "
            f"composite {current_sha}: refusing publishable build without "
            f"emulator evidence for this hash (interim: --allow-qemu-blocked)")
    _qemu_failed = _qemu_failed or _gate_pass_hash != current_sha

    eg_path = out_dir / "zf-c301-compose-v2.eg.bin"
    eg_path.write_bytes(current)
    stages_dir = out_dir / "stages"
    stages_dir.mkdir()
    for e in entries:
        name = f"stage-{e['index']}-{e['id']}.json"
        (stages_dir / name).write_text(json.dumps(e, indent=2, sort_keys=True) + "\n")

    receipt = {
        "schema": "zf-c301-compose-v2/v1",
        "status": ("BLOCKED_QEMU_BOOT_GATE" if _qemu_failed else
                   ("PASS_COMPOSITE_COMPLETE"
                    if not S.PENDING_IDS and S.BATTERY_PIN_STATUS != "PROVISIONAL"
                    else "PASS_COMPOSITE_PARTIAL")),
        "complete": (not _qemu_failed and not S.PENDING_IDS
                      and S.BATTERY_PIN_STATUS != "PROVISIONAL"),
        "publishable": (not _qemu_failed and not S.PENDING_IDS
                         and S.BATTERY_PIN_STATUS != "PROVISIONAL"),
        "qemu_boot_gate": S.QEMU_BOOT_GATE,
        "composite_final": False,
        "pin_stability": {
            **S.pin_stability(),
            "battery_hud_r9": {
                **S.pin_stability()["battery_hud_r9"],
                "sha256_used": [e["preimage_evidence"].get("sha256_used")
                                for e in entries if e["id"] == "battery-hud-r9"][0],
            },
        },
        "stage_order": list(S.STAGE_ORDER),
        "pending_stages_not_applied": list(S.PENDING_IDS),
        "runtime_stage": {
            "present": S.STAGE_BY_ID["runtime-deadline"].status
                       in ("implemented", "already_in_root"),
            "sha256": S.RUNTIME_SHA256 or S.RUNTIME_BUILD_SHA256,
            "blocker": ("" if S.STAGE_BY_ID["runtime-deadline"].status
                        in ("implemented", "already_in_root")
                        else "no v2-runtime-fixed EG on 892e01af published yet; "
                             "builder fails closed without --allow-no-runtime"),
        },
        "stages": entries,
        "window_ledger": {
            "active_windows": [w.as_dict() for w in S.active_windows()],
            "active_windows_disjoint_cross_owner": True,
            "conflicts_detected": plan["conflicts_detected"],
            "shared_site_claims": plan["shared_site_claims"],
        },
        "copy_end": {
            "site": hex(S.COPY_END_SITE),
            "progression": [{"stage": e["id"], "before": e["copy_end_before"],
                             "after": e["copy_end_after"]} for e in entries],
            "final": hex(decode_copy_end(current)),
            "rule": "monotonic: never shrink; final endpoint is the max required "
                    "over all stages (0x408ec000 now, 0x408ee000 once hh lands)",
        },
        "determinism": {
            "battery_mode": battery_mode,
            "note": "EG bytes are byte-identical across rebuilds on the same "
                    "toolchain and across rebuild/artifact battery modes; "
                    "verify with a second build into a sibling directory",
        },
        "output": {"path": str(eg_path), "bytes": len(current),
                   "sha256": current_sha, "crc16_residue": 0},
        "package": {"status": "not requested (EG only)"},
        "qemu": "not run by this tool",
        "physical_camera": "not run",
        "flashing": "not performed",
    }
    (out_dir / "compose-v2.receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return receipt


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", type=Path,
                        help="new, non-overwriting output directory (not with --dry-run)")
    parser.add_argument("--dry-run", action="store_true",
                        help="report the planned stage order/windows/preimages; write nothing")
    parser.add_argument("--battery-mode", choices=("rebuild", "artifact"),
                        default="artifact",
                        help="rebuild: run c301_battery builder on the current image; "
                             "artifact: transplant the pinned battery artifact delta")
    parser.add_argument("--include-stage", action="append", default=[],
                        help="stage to apply beyond the implemented set (repeatable); "
                             "pending stages hard-fail, unknown lanes hard-fail")
    parser.add_argument("--allow-qemu-blocked", action="store_true",
                        help="explicit interim-only opt-out: build despite the "
                             "failed QEMU boot gate (receipt BLOCKED, not publishable)")
    parser.add_argument("--allow-no-runtime", action="store_true",
                        help="explicit interim-only opt-out: build without the "
                             "runtime-deadline stage (default refuses)")
    parser.add_argument("--strict-complete", action="store_true",
                        help="fail if any planned stage is still pending")
    parser.add_argument("--root-eg", type=Path, default=None,
                        help="root EG override (sha256 pin still enforced)")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--binutils-prefix", default="aarch64-elf-")
    args = parser.parse_args(argv)
    try:
        if args.dry_run:
            if args.out_dir is not None:
                print("error: --dry-run takes no --out-dir", file=sys.stderr)
                return 2
            validate_include(args.include_stage, args.strict_complete)
            report = dry_run(root_eg=args.root_eg)
            print(json.dumps(report, indent=2, sort_keys=True))
            return 0 if report["ok"] else 1
        if args.out_dir is None:
            print("error: --out-dir is required (or use --dry-run)", file=sys.stderr)
            return 2
        receipt = build(args.out_dir, battery_mode=args.battery_mode,
                        include_stages=args.include_stage,
                        strict_complete=args.strict_complete,
                        allow_no_runtime=args.allow_no_runtime,
                        allow_qemu_blocked=args.allow_qemu_blocked,
                        root_eg=args.root_eg, clang=args.clang,
                        binutils_prefix=args.binutils_prefix)
    except ComposeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # lane errors are fail-closed too
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"status": receipt["status"], "eg": receipt["output"],
                      "pending_stages_not_applied": receipt["pending_stages_not_applied"],
                      "copy_end_final": receipt["copy_end"]["final"]},
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
