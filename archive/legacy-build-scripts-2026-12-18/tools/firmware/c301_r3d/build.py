#!/usr/bin/env python3
"""Build the exposed R3D NE file type against the exact C3.01 phase-1 video EG.

Combined donor + audit-fix build (supersedes clean-room r3 and the
asset-apply donor-only build):

* ft7 is a visible, selectable row on the native "Video file type" page.
* The ft7 summary badge is the ZR 2.00 native donor icon 0x1B6D
  (fill 0x1B6B / outline 0x1B6C served alongside; clean-room 0x7120 is
  fallback only), and the 29 row labels are ZR tid 0x0A27 transplants
  under the language-identity mapping in ``model.ZR_LANG_FOR_ZF``.
* Audit R-2: the ft->property table is relocated to a checked 7-entry
  cave table at all four lookup sites (count 6 -> 7) and builder
  0x404E7680's cmp #6 branch becomes a cave stub routing ft6/ft7 to the
  N-RAW list, so ft7 no longer resolves to the ft1/H.264 record or the
  generic picker list.

It does not claim a working recorder: the writer/container/DCF path is
absent (audit R-1, see ``model.WRITER_GAP``) and recording remains
unproven/disabled.  ZR is the only R3D reference; Z8 C3.12 has zero NR3D.
"""
from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import struct
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from . import badge, model, preimage as P

SOURCE = Path(__file__).with_name("encoder.S")
LINKER_SYMBOLS = {
    "bpp_high": 0x40E51D4C,
    "bpp_after_cmp": 0x40E51D10,
    "alignment_done": 0x4101927C,
    "alignment_after_cmp": 0x41019270,
    "text_fallback": P.TEXT_FALLBACK,
    "ft6_continue": 0x410B0308,
    "ft_reject": 0x410B0374,
    "icon_idx_next": P.ICON_IDX_NEXT,
    "icon_val_next": P.ICON_VAL_NEXT,
    "ft16_nraw": P.FT16_PICKER_NRAW_VA,
    "ft16_generic": P.FT16_PICKER_GENERIC_VA,
}
HOOKS = ((P.BPP, "r3d_bpp"), (P.ALIGN, "r3d_alignment"),
         (P.ICON_IDX_WINDOW, "r3d_icon_idx"), (P.ICON_VAL_WINDOW, "r3d_icon_val"))
# The commit site loads its map pointer as four consecutive instructions; the
# tone-refresh site stores the selected value between the first two words, so
# only the movz/movk words are replaced there.
MAP_WORDS = ((0x40577250, 21, (0, 4, 8, 12)), (0x40577ABC, 20, (0, 8, 12, 16)))
STAGE = "c301-r3d-exposed-donor-ft16"
EXPECTED_PATCH_COUNT = 57


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def align16(value: int) -> int:
    return (value + 15) & ~15


def branch(src: int, dst: int) -> bytes:
    delta = dst - src
    if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
        raise ValueError(f"branch out of range {src:#x}->{dst:#x}")
    return struct.pack("<I", 0x14000000 | ((delta >> 2) & 0x03FFFFFF))


def clone_stsd(base: bytes) -> bytes:
    """Create a fresh writer template from the checked firmware sample entry."""
    template = P.read(P.NRAW_STSD, P.STSD_BYTES, base)
    if template[4:8] != b"NRAW":
        raise ValueError("unexpected sample entry preimage")
    return template[:4] + model.R3D_ROUTE.fourcc.encode("ascii") + template[8:]


def derived_labels(base: bytes) -> list[str]:
    """The lane's original labels: Zf N-RAW label with R3D substitution."""
    labels = []
    for lang in range(P.LANGUAGES):
        slot = P.NRAW_LABEL_POOL + 16 * (lang * P.LABEL_POOL_SLOTS + P.LABEL_NRAW_SLOT)
        ptr, length, reserved = struct.unpack("<QII", P.read(slot, 16, base))
        if reserved or not 0 < length <= 200 or length % 2:
            raise ValueError(f"unexpected text entry for language {lang}")
        text = P.read(ptr, length, base).decode("utf-16le")
        if text.count("N-RAW") != 1 or "12" not in text or not text.endswith("(NEV)"):
            raise ValueError(f"unexpected N-RAW text for language {lang}: {text!r}")
        labels.append(text[:-5].replace("N-RAW", "R3D NE") + "(R3D)")
    if labels[1] != "R3D NE 12-bit (R3D)":
        raise ValueError(f"unexpected English R3D label {labels[1]!r}")
    return labels


# Back-compatible name (derived labels are the Zf28 Arabic source).
build_labels = derived_labels


def zr_lang_bytes(zr: bytes, lang: int, tid: int = model.ZR_R3D_TID) -> bytes:
    def off(va: int) -> int:
        return va - model.ZR_EG_BASE
    op = struct.unpack_from("<Q", zr, off(model.ZR_TEXT_OFFS_VA) + lang * 8)[0]
    sp = struct.unpack_from("<Q", zr, off(model.ZR_TEXT_STRS_VA) + lang * 8)[0]
    o0, o1 = struct.unpack_from("<II", zr, off(op) + tid * 4)
    if o1 < o0 or off(sp) + o1 > len(zr) or off(sp) < 0:
        raise ValueError(f"ZR string range bad lang={lang} tid={tid:#x}")
    return zr[off(sp) + o0:off(sp) + o1]


def donor_labels(base: bytes, zr: bytes) -> tuple[list[str], list[str], list[str]]:
    """29 Zf-indexed labels from ZR tid 0x0A27 under ZR_LANG_FOR_ZF."""
    if sha256(zr) != model.ZR_EG_SHA256 or len(zr) != model.ZR_EG_SIZE:
        raise ValueError("ZR donor EG sha256/size differs")
    zr_labels = [zr_lang_bytes(zr, lang).decode("utf-16le") for lang in range(29)]
    for lang, text in enumerate(zr_labels):
        if "R3D NE" not in text or "12" not in text or not text.endswith("(R3D)"):
            raise ValueError(f"unexpected ZR R3D label lang {lang}: {text!r}")
    derived = derived_labels(base)
    labels = []
    for zf_lang, zr_lang in enumerate(model.ZR_LANG_FOR_ZF):
        labels.append(zr_labels[zr_lang] if zr_lang is not None else derived[zf_lang])
    if labels[1] != "R3D NE 12-bit (R3D)":
        raise ValueError(f"unexpected English R3D label {labels[1]!r}")
    return labels, zr_labels, derived


def label_provenance(labels: list[str], derived: list[str]) -> list[dict]:
    out = []
    for lang, zr_lang in enumerate(model.ZR_LANG_FOR_ZF):
        out.append({
            "zf_lang": lang,
            "zr_lang": zr_lang,
            "text": labels[lang],
            "utf16le_sha256": sha256(labels[lang].encode("utf-16le")),
            "source": ("ZR tid 0x0A27" if zr_lang is not None
                       else "Zf N-RAW-derived (no ZR Arabic)"),
            "equals_derived": labels[lang] == derived[lang],
        })
    return out


def _png_dims(png: bytes) -> tuple[int, int]:
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    return struct.unpack(">II", png[16:24])


def zr_donor_pngs(zr: bytes) -> dict[str, dict]:
    """Extract and hash/dim-pin the three ZR R3D badge PNGs."""
    if sha256(zr) != model.ZR_EG_SHA256 or len(zr) != model.ZR_EG_SIZE:
        raise ValueError("ZR donor EG sha256/size differs")

    def off(va: int) -> int:
        return va - model.ZR_EG_BASE

    out = {}
    for role, icon_id, want_sha, dims in (
            ("ft7", model.DONOR_FT7_ID, model.DONOR_FT7_SHA256, (72, 36)),
            ("fill", model.DONOR_FILL_ID, model.DONOR_FILL_SHA256, (64, 32)),
            ("outline", model.DONOR_OUTLINE_ID, model.DONOR_OUTLINE_SHA256, (68, 36))):
        desc_va = model.ZR_PNG_TABLE + 24 * icon_id
        kind, length, z1, z2, ptr = struct.unpack_from("<IIIIQ", zr, off(desc_va))
        if kind not in (0, 0x100) or z1 or z2 or not (0 < length < 100_000):
            raise ValueError(f"bad ZR descriptor {icon_id:#x}")
        png = zr[off(ptr):off(ptr) + length]
        if len(png) != length or sha256(png) != want_sha:
            raise ValueError(f"ZR {role} PNG hash differs")
        if _png_dims(png) != dims:
            raise ValueError(f"ZR {role} PNG dims {_png_dims(png)} != {dims}")
        out[role] = {"zr_id": icon_id, "desc_va": desc_va, "kind": kind,
                     "len": length, "ptr": ptr, "sha256": want_sha,
                     "px": f"{dims[0]}x{dims[1]}", "png": png}
    return out


def check_extended_cave_proof(base: bytes) -> dict:
    """Prove the extended cave span is free scrap in the pinned base."""
    P.validate(base)  # already asserts zero span + catalog walk + ft16
    return {"cave_va": hex(P.CAVE_VA), "lane_cave_end": hex(P.CAVE_END),
            "ext_cave_end_cap": hex(P.EXT_CAVE_END),
            "base_zero_span": hex(P.EXT_CAVE_END - P.CAVE_VA),
            "catalog_descriptors_into_span": 0,
            "next_nonzero_va_in_base": hex(P.EXT_CAVE_END)}


def write_label_source(work: Path, labels: list[str]) -> list[tuple[int, int]]:
    """Emit the assembler table and UTF-16LE label payloads."""
    lines = [
        '.section .rodata.r3d, "a"',
        ".balign 8",
        ".global r3d_label_table",
        "r3d_label_table:",
    ]
    sizes = []
    for index, text in enumerate(labels):
        payload = text.encode("utf-16le")
        (work / f"r3d-label-{index:02d}.bin").write_bytes(payload)
        sizes.append(len(payload))
        lines += [f"    .quad r3d_label_{index}", f"    .long {len(payload)}", "    .long 0"]
    lines += ['', '.section .rodata.r3d, "a"']
    for index in range(len(labels)):
        lines += [f"r3d_label_{index}:", f'    .incbin "r3d-label-{index:02d}.bin"']
    (work / "r3d-labels.S").write_text("\n".join(lines) + "\n")
    return sizes


def assemble_cave(base: bytes, labels: list[str], work: Path,
                  tool_prefix: str, donors: dict) -> tuple[bytes, dict[str, int]]:
    work.mkdir(parents=True, exist_ok=False)
    (work / "nr3d-stsd.bin").write_bytes(clone_stsd(base))
    (work / "r3d-help.bin").write_bytes(model.R3D_ROW_HELP.encode("utf-16le"))
    (work / "r3d-badge.png").write_bytes(donors["ft7"]["png"])
    (work / "r3d-fill.png").write_bytes(donors["fill"]["png"])
    (work / "r3d-outline.png").write_bytes(donors["outline"]["png"])
    (work / "r3d-clean.png").write_bytes(badge.png_bytes(model.R3D_BADGE_TEXT))
    write_label_source(work, labels)
    (work / "cave.ld").write_text(
        "SECTIONS {\n"
        f"  . = {P.CAVE_VA:#x};\n"
        "  .text : { *(.text) }\n"
        "  .rodata : { *(.rodata.r3d) }\n"
        "}\n"
    )
    subprocess.run([tool_prefix + "as", "-o", "cave.o", str(SOURCE)], cwd=work, check=True)
    definitions = [f"--defsym={name}={va:#x}" for name, va in LINKER_SYMBOLS.items()]
    subprocess.run([tool_prefix + "ld", "-T", "cave.ld", "-o", "cave.elf",
                    *definitions, "cave.o"], cwd=work, check=True)
    subprocess.run([tool_prefix + "objcopy", "-O", "binary", "cave.elf", "cave.bin"],
                   cwd=work, check=True)
    output = subprocess.check_output([tool_prefix + "nm", "-g", "--defined-only", "cave.elf"],
                                     cwd=work, text=True)
    symbols = {}
    for line in output.splitlines():
        parts = line.split()
        if len(parts) != 3:
            continue
        addr, _, name = parts
        if name.startswith(("r3d_",)):
            symbols[name] = int(addr, 16)
    return (work / "cave.bin").read_bytes(), symbols


def new_row(base: bytes) -> bytes:
    row = bytearray(P.read(P.OLD_ROWS, P.ROW_BYTES, base))
    struct.pack_into("<I", row, 0x00, model.R3D_LABEL_TID)
    struct.pack_into("<I", row, 0x04, model.R3D_HELP_TID)
    struct.pack_into("<I", row, 0x10, model.R3D_ROW_FLAGS)
    struct.pack_into("<I", row, 0x14, 0)
    struct.pack_into("<I", row, 0x18, model.R3D_ROW_IID)
    return bytes(row)


def layout_tables(base: bytes, blob_len: int) -> dict[str, int]:
    rows = align16(P.CAVE_VA + blob_len)
    aux = rows + (P.OLD_ROW_COUNT + 1) * P.ROW_BYTES
    events = aux + (P.OLD_ROW_COUNT + 1) * P.AUX_BYTES
    event_table = events + (P.OLD_ROW_COUNT + 1) * 8
    parent_map = event_table + P.EVENT_TABLE_BYTES
    end = parent_map + (P.PARENT_MAP_ENTRIES + 1) * 8
    if end > P.EXT_CAVE_END:
        raise ValueError("R3D cave tables do not fit the extended cave")
    return {"rows": rows, "aux": aux, "events": events,
            "event_table": event_table, "parent_map": parent_map, "end": end}


def build_tables(base: bytes, layout: dict[str, int]) -> dict[str, bytes]:
    old_rows = P.read(P.OLD_ROWS, P.OLD_ROW_COUNT * P.ROW_BYTES, base)
    rows = old_rows + new_row(base)
    old_aux = P.read(P.OLD_AUX, P.OLD_ROW_COUNT * P.AUX_BYTES, base)
    aux = old_aux + old_aux[:P.AUX_BYTES]
    old_events = struct.unpack("<10Q", P.read(P.OLD_EVENTS, 80, base))
    events = struct.pack("<10Q", *old_events) + struct.pack("<Q", layout["event_table"])
    template = P.read(old_events[-1], P.EVENT_TABLE_BYTES, base)
    map_entries = struct.unpack("<20I", P.read(P.PARENT_MAP, 80, base))
    parent_map = struct.pack("<20I", *map_entries) + struct.pack(
        "<II", model.R3D_ROW_IID, model.FT_R3D)
    return {"rows": rows, "aux": aux, "events": events,
            "event_table": template, "parent_map": parent_map}


def assemble_reference(base: bytes, labels: list[str], work: Path,
                       tool_prefix: str, donors: dict) -> tuple[bytes, dict[str, int], dict[str, int], dict[str, int]]:
    """Return the full cave blob, symbols, layout and table sizes."""
    blob, symbols = assemble_cave(base, labels, work, tool_prefix, donors)
    layout = layout_tables(base, len(blob))
    tables = build_tables(base, layout)
    cave = bytearray(P.EXT_CAVE_END - P.CAVE_VA)
    cave[:len(blob)] = blob
    cave[layout["rows"] - P.CAVE_VA:
         layout["rows"] - P.CAVE_VA + len(tables["rows"])] = tables["rows"]
    cave[layout["aux"] - P.CAVE_VA:
         layout["aux"] - P.CAVE_VA + len(tables["aux"])] = tables["aux"]
    cave[layout["events"] - P.CAVE_VA:
         layout["events"] - P.CAVE_VA + len(tables["events"])] = tables["events"]
    cave[layout["event_table"] - P.CAVE_VA:
         layout["event_table"] - P.CAVE_VA + len(tables["event_table"])] = tables["event_table"]
    cave[layout["parent_map"] - P.CAVE_VA:
         layout["parent_map"] - P.CAVE_VA + len(tables["parent_map"])] = tables["parent_map"]
    return bytes(cave[:layout["end"] - P.CAVE_VA]), symbols, layout, tables


def build_donor_meta(base: bytes, zr: bytes, donors: dict, symbols: dict[str, int],
                     cave_proof: dict, labels: list[str], derived: list[str]) -> dict:
    def badge_meta(role: str, rec_sym: str, png_sym: str) -> dict:
        d = donors[role]
        return {"zr_id": hex(d["zr_id"]), "zr_desc_va": hex(d["desc_va"]),
                "zr_png_va": hex(d["ptr"]), "kind": hex(d["kind"]), "len": d["len"],
                "sha256": d["sha256"], "px": d["px"],
                "candidate_rec_va": hex(symbols[rec_sym]),
                "candidate_png_va": hex(symbols[png_sym])}

    return {
        "cave_proof": cave_proof,
        "zr_donor": {"sha256": model.ZR_EG_SHA256, "size": model.ZR_EG_SIZE,
                     "png_table_va": hex(model.ZR_PNG_TABLE),
                     "ft_summary_table_va": "0x42c30ab0",
                     "ft_summary_table": ["0x1280", "0x1281", "0x1282", "0x1283",
                                          "0x1637", "0x1638", "0x1b6d", "0x0"]},
        "label_provenance": label_provenance(labels, derived),
        "badges": {
            "ft7": badge_meta("ft7", "r3d_icon_rec", "r3d_icon_png"),
            "fill": badge_meta("fill", "r3d_fill_rec", "r3d_fill_png"),
            "outline": badge_meta("outline", "r3d_outline_rec", "r3d_outline_png"),
        },
    }


def build_image(base: bytes, blob: bytes, symbols: dict[str, int],
                layout: dict[str, int], labels: list[str], donors: dict,
                donor_meta: dict) -> tuple[bytes, dict]:
    P.validate(base)
    if not 0 < len(blob) <= P.EXT_CAVE_END - P.CAVE_VA:
        raise ValueError("cave does not fit")

    candidate = bytearray(base)
    patches = []

    def put(va: int, payload: bytes, purpose: str) -> None:
        offset = P.file_offset(va)
        before = bytes(candidate[offset:offset + len(payload)])
        candidate[offset:offset + len(payload)] = payload
        patches.append({
            "va": hex(va), "bytes": len(payload), "purpose": purpose,
            "before_sha256": hashlib.sha256(before).hexdigest(),
            "after_sha256": hashlib.sha256(payload).hexdigest(),
        })

    put(P.CAVE_VA, blob, "code, text stub, donor/clean-room badges, ft16 table, "
                         "labels and stock-derived tables")

    # Encoder and text hooks.
    for window, name in HOOKS:
        put(window.va, branch(window.va, symbols[name]), f"branch to {name}")
    put(P.TEXT_HOOK, branch(P.TEXT_HOOK, symbols["r3d_text"]), "branch to r3d_text")
    put(P.FT_WRITE_GATE, branch(P.FT_WRITE_GATE, symbols["r3d_ft_writer"]),
        "file-type writer admits ft7 through the N-RAW path")

    # Parent summary badge: widen the bound to admit ft7; the ft7 spare
    # slot carries the ZR donor number (clean-room is fallback only).
    put(P.FT_ICON_BOUND, struct.pack("<I", P.CMP_6),
        "summary badge bound ft1-ft6 -> ft1-ft7")
    put(P.FT_ICON_SLOT, struct.pack("<I", model.DONOR_FT7_ID),
        "ft7 summary badge icon number 0x1B6D (ZR donor)")

    # Bounds that admit file type 7.
    bounds = (
        (0x410262B4, P.CMP_3, "plan class accepts ft7"),
        (0x401E81EC, P.CMP_2, "sensor selector accepts ft7"),
        (0x405768E8, P.CMP_6, "ft to row id includes ft7"),
        (0x4057A1E0, P.CMP_6, "ft to size property includes ft7"),
        (0x4057A224, P.CMP_6, "ft to rate property includes ft7"),
        (0x4057A37C, P.CMP_6, "ft to fallback size row includes ft7"),
        (0x4057613C, P.CMP_5, "ft-2 fallback row includes ft7"),
    )
    for va, word, purpose in bounds:
        put(va, struct.pack("<I", word), purpose)

    # Audit R-2: relocate the ft16 table to the cave at all four lookup
    # sites (movz/movk words at +0/+4/+8/+16; +12 preserved), count 6->7,
    # and branch builder 0x404E7680's list selection through the stub.
    ft16_va = symbols["r3d_ft16_table"]
    for site, rd, count_site, _preserved in P.FT16_LOOKUP_SITES:
        words = struct.unpack("<4I", P.load_address(rd, ft16_va))
        for word, offset in zip(words, (0, 4, 8, 16)):
            put(site + offset, struct.pack("<I", word),
                f"ft16 cave table word {offset:#x} site {site:#x}")
        put(count_site, struct.pack("<I", P.movz_w(1, 7)),
            f"ft16 lookup count 6 -> 7 site {site:#x}")
    put(P.FT16_PICKER_CMP6_SITE, branch(P.FT16_PICKER_CMP6_SITE, symbols["r3d_ft16_branch"]),
        "ft16 picker branch ft6/ft7 -> N-RAW list (stub)")

    # Parent map relocation: both users load the cave copy and look up 11 rows.
    map_va = layout["parent_map"]
    for site, rd, offsets in MAP_WORDS:
        words = struct.unpack("<4I", P.load_address(rd, map_va))
        for word, offset in zip(words, offsets):
            put(site + offset, struct.pack("<I", word),
                f"parent map copy word {offset:#x}")
    for va in P.MAP_COUNT_SITES:
        put(va, struct.pack("<I", 0x52800161), "parent map lookup count 11")

    # File-type enum value range: 7 -> 8 so value 7 is admitted.
    put(P.FT_ENUM_COUNT, struct.pack("<I", 8), "file-type enum admits value 7")

    # Per-ft tables: fill the first spare slot of each checked table.
    put(P.FT_ROW_TABLE + 24, struct.pack("<I", model.R3D_ROW_IID), "ft7 row id")
    put(P.FT_SIZE_TABLE + 24, struct.pack("<I", 0x05000E53), "ft7 reuses N-RAW size property")
    put(P.FT_RATE_TABLE + 24, struct.pack("<I", 0x05000E55), "ft7 reuses N-RAW rate property")
    put(P.FT_FALLBACK_TABLE + 24, struct.pack("<I", 0x00003014), "ft7 reuses N-RAW fallback size row")
    put(P.FT_MINUS2_TABLE + 20, struct.pack("<I", 0x00003014), "ft7 ft-2 fallback row")

    # Page descriptor: eleven rows, stock-derived aux/rows/events in the cave.
    put(P.FT_DESC + 0x08, struct.pack("<Q", layout["aux"]), "page aux table")
    put(P.FT_DESC + 0x10, struct.pack("<Q", layout["rows"]), "page rows table")
    put(P.FT_DESC + 0x18, struct.pack("<Q", layout["events"]), "page events table")
    put(P.FT_DESC + 0x20, struct.pack("<H", P.OLD_ROW_COUNT + 1), "page row count 11")

    if len(patches) != EXPECTED_PATCH_COUNT:
        raise ValueError(f"patch count {len(patches)} != {EXPECTED_PATCH_COUNT}")

    candidate[-2:] = binascii.crc_hqx(memoryview(candidate)[:-2], 0).to_bytes(2, "big")
    image = bytes(candidate)
    clean_png = badge.png_bytes(model.R3D_BADGE_TEXT)
    writer_gap = {k: (hex(v) if isinstance(v, int) else v)
                  for k, v in model.WRITER_GAP.items()}
    writer_gap["recording_disabled"] = True
    writer_gap["z8_reference_note"] = model.Z8_R3D_REFERENCE_NOTE
    writer_gap["staged_stsd_symbol"] = "r3d_stsd"
    writer_gap["staged_stsd_va"] = hex(symbols["r3d_stsd"])
    writer_gap["staged_extension_symbol"] = "r3d_extension"
    writer_gap["staged_extension_va"] = hex(symbols["r3d_extension"])
    receipt = {
        "kind": STAGE,
        "exposed": True,
        "base_sha256": P.EG_SHA256,
        "eg_sha256": hashlib.sha256(image).hexdigest(),
        "crc_residue": binascii.crc_hqx(image, 0),
        "row_count": P.OLD_ROW_COUNT + 1,
        "patches": patches,
        "symbols": {name: hex(va) for name, va in symbols.items()},
        "layout": {name: hex(va) for name, va in layout.items()},
        "cave_proof": donor_meta["cave_proof"],
        "zr_donor": donor_meta["zr_donor"],
        "staged": {
            "file_type": model.FT_R3D,
            "item_id": model.R3D_ROW_IID,
            "label_id": model.R3D_LABEL_TID,
            "help_id": model.R3D_HELP_TID,
            "row_flags": model.R3D_ROW_FLAGS,
            "labels": labels,
            "label_provenance": donor_meta["label_provenance"],
            "help": model.R3D_ROW_HELP,
            "route": asdict(model.R3D_ROUTE),
            "summary_badge": {
                "icon_number": model.DONOR_FT7_ID,
                "table": hex(P.FT_ICON_TABLE),
                "slot": hex(P.FT_ICON_SLOT),
                "bound": f"{P.FT_ICON_BOUND:#x}: cmp w8,#5 -> #6 (w8 = ft-1)",
                "fallback": f"{P.FT_ICON_FALLBACK:#x}: mov w1,#0x128d (untouched)",
                "stock_entries": [hex(v) for v in P.FT_ICON_ENTRIES],
                "donor_ft7": donor_meta["badges"]["ft7"],
                "donor_fill": donor_meta["badges"]["fill"],
                "donor_outline": donor_meta["badges"]["outline"],
                "cleanroom_fallback": {
                    "icon_number": model.R3D_FALLBACK_ICON_NUMBER,
                    "png_sha256": sha256(clean_png),
                    "png_len": len(clean_png),
                    "png_px": f"{badge.WIDTH}x{badge.HEIGHT}",
                    "artwork": "clean-room 5x7 stroke font, 8-bit grayscale (fallback only)",
                    "rec_symbol": "r3d_clean_rec", "png_symbol": "r3d_clean_png",
                },
                "artwork": "ZR 2.00 native donor PNGs (exact bytes); clean-room badge fallback only",
            },
            "ft16_fix": {
                "stock_table": hex(P.FT16_TABLE),
                "stock_entries": [[hex(v) for v in e] for e in model.FT16_STOCK_ENTRIES],
                "cave_table_symbol": "r3d_ft16_table",
                "cave_table_va": hex(ft16_va),
                "entries": [[hex(v) for v in e] for e in model.FT16_ENTRIES],
                "ft1_record": [hex(v) for v in model.FT16_FT1_RECORD],
                "ft7_record": [hex(v) for v in model.FT16_FT7_RECORD],
                "lookup_sites": [{"site": hex(s), "rd": rd, "count_site": hex(c)}
                                 for s, rd, c, _p in P.FT16_LOOKUP_SITES],
                "lookup_count": 7,
                "default_index": 0,
                "default_note": ("caller w6=0 unchanged (mov w6,wzr at all four "
                                 "sites); unreachable for ft1..ft7 as all keys "
                                 "are now present. Picker routing only - no "
                                 "writer is wired (see writer_gap)."),
                "picker_branch": {
                    "site": hex(P.FT16_PICKER_CMP6_SITE),
                    "stub_symbol": "r3d_ft16_branch",
                    "stub_va": hex(symbols["r3d_ft16_branch"]),
                    "nraw_va": hex(P.FT16_PICKER_NRAW_VA),
                    "generic_va": hex(P.FT16_PICKER_GENERIC_VA),
                    "nraw_lists": [hex(v) for v in model.FT16_PICKER_NRAW_LISTS],
                    "generic_list": hex(model.FT16_PICKER_GENERIC_LIST),
                },
            },
            "tone": {"name": "Log3G10", "slot": model.LOG3G10_SLOT,
                     "gamut": "REDWideGamutRGB", "picture_control": model.RWG_PICTURE_CONTROL},
            "nctg_by_base": {str(iso): {str(k): v for k, v in
                                         model.nctg(model.FT_R3D, r3d_exposure=model.exposure(iso, iso)).items()}
                             for iso in (800, 6400)},
        },
        "writer_gap": writer_gap,
        "evidence": {
            "row_visible": "checked statically; QEMU evidence is tracked separately",
            "row_selectable": "inherited from lane r3 QEMU evidence on the clean-room "
                              "candidate; donor+ft16 variant not re-run in QEMU here",
            "nev_unchanged": "stock NRAW FourCC/NEV extension/DCF kind 6 untouched",
            "parent_badge": "checked statically (bound, donor slot 0x1B6D, fill/outline "
                            "and clean-room fallback descriptors, donor PNG hashes); "
                            "not yet captured in QEMU -- visual rendering owed",
            "ft16_picker": "checked statically and by host simulation (cave table "
                           "key 7 = N-RAW record, all four lookup sites count 7, "
                           "picker stub ft6/ft7 -> N-RAW list); not yet run in QEMU",
            "recording": "unproven: no request/writer/gain-lock patch in this stage; "
                         "writer path absent (see writer_gap), R3D disabled as a recorder",
            "gain_ei": "modelled only; no native setting storage or Sv writer",
        },
    }
    return image, receipt


def main(argv=None) -> int:
    from . import verify

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-eg", required=True, type=Path)
    parser.add_argument("--zr-eg", required=True, type=Path,
                        help="pinned ZR 2.00 EG (donor badge/label source)")
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--tool-prefix", default="aarch64-elf-")
    args = parser.parse_args(argv)
    try:
        base = P.load_base(args.base_eg)
        zr = args.zr_eg.read_bytes()
        donors = zr_donor_pngs(zr)
        cave_proof = check_extended_cave_proof(base)
        labels, _zr_labels, derived = donor_labels(base, zr)
        args.out_dir.mkdir(parents=True, exist_ok=False)
        obj = args.out_dir / "_obj"
        blob, symbols, layout, _tables = assemble_reference(
            base, labels, obj, args.tool_prefix, donors)
        (obj / "zr_r3d_ft7_0x1b6d_72x36.png").write_bytes(donors["ft7"]["png"])
        (obj / "zr_r3d_fill_0x1b6b_64x32.png").write_bytes(donors["fill"]["png"])
        (obj / "zr_r3d_outline_0x1b6c_68x36.png").write_bytes(donors["outline"]["png"])
        (obj / "cleanroom_r3d_0x7120_72x36.png").write_bytes(
            badge.png_bytes(model.R3D_BADGE_TEXT))
        donor_meta = build_donor_meta(base, zr, donors, symbols, cave_proof, labels, derived)
        image, receipt = build_image(base, blob, symbols, layout, labels, donors, donor_meta)
        verify.check(base, image, receipt, donors)
        eg = args.out_dir / "zf-c301-r3d-donor-ft16.eg.bin"
        eg.write_bytes(image)
        (args.out_dir / "build.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    except (OSError, ValueError, subprocess.CalledProcessError) as err:
        print(f"R3D donor+ft16 build failed: {err}", file=sys.stderr)
        return 2
    print(f"{receipt['eg_sha256']}  {eg}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
