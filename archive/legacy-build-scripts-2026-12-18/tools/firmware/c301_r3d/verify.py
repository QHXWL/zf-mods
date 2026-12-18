#!/usr/bin/env python3
"""Independently verify the combined donor+ft16 R3D candidate and its EG diff.

Fails closed on earlier artifacts: r2 (32 patches, no badge stubs) and
the clean-room r3 / donor-only builds (36 patches, no ft16 fix) are
rejected by the kind/patch-count gate before any hook checks.
"""
from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import struct
import sys
from pathlib import Path

from . import model, preimage as P

MAP_WORDS = ((0x40577250, 21, (0, 4, 8, 12)), (0x40577ABC, 20, (0, 8, 12, 16)))
STAGE_KIND = "c301-r3d-exposed-donor-ft16"
EXPECTED_PATCH_COUNT = 57  # must match build.EXPECTED_PATCH_COUNT


def _read(va: int, size: int, image: bytes) -> bytes:
    return P.read(va, size, image)


def _u32(va: int, image: bytes) -> int:
    return struct.unpack("<I", _read(va, 4, image))[0]


def _u64(va: int, image: bytes) -> int:
    return struct.unpack("<Q", _read(va, 8, image))[0]


def _branch_target(va: int, image: bytes) -> int:
    word = _u32(va, image)
    if (word & 0xFC000000) != 0x14000000:
        raise ValueError(f"no branch at {va:#x}")
    delta = word & 0x03FFFFFF
    if delta & 0x02000000:
        delta -= 0x04000000
    return va + (delta << 2)


def _windows(receipt: dict) -> list[tuple[int, int]]:
    layout = receipt["layout"]
    windows = [(P.CAVE_VA, int(layout["end"], 16))]
    for va in (0x40E51D0C, 0x4101926C, 0x40338EE8, P.FT_WRITE_GATE,
               P.FT_ICON_BOUND, P.FT_ICON_SLOT,
               P.ICON_IDX_SITE, P.ICON_VAL_SITE):
        windows.append((va, va + 4))
    for va in (0x410262B4, 0x401E81EC, 0x405768E8, 0x4057A1E0,
               0x4057A224, 0x4057A37C, 0x4057613C):
        windows.append((va, va + 4))
    for va in (0x40577250, 0x40577ABC):
        windows.append((va, va + 16))
    for va in P.MAP_COUNT_SITES:
        windows.append((va, va + 4))
    # R-2 ft16: materialisation words (preserved +12 word excluded),
    # lookup counts, and the picker branch site.
    for site, _rd, count_site, _preserved in P.FT16_LOOKUP_SITES:
        for off in (0, 4, 8, 16):
            windows.append((site + off, site + off + 4))
        windows.append((count_site, count_site + 4))
    windows.append((P.FT16_PICKER_CMP6_SITE, P.FT16_PICKER_CMP6_SITE + 4))
    windows.append((P.FT_ENUM_COUNT, P.FT_ENUM_COUNT + 4))
    for va in (P.FT_ROW_TABLE, P.FT_SIZE_TABLE, P.FT_RATE_TABLE,
               P.FT_FALLBACK_TABLE):
        windows.append((va + 24, va + 28))
    windows.append((P.FT_MINUS2_TABLE + 20, P.FT_MINUS2_TABLE + 24))
    windows.append((P.FT_DESC + 0x08, P.FT_DESC + 0x10))
    windows.append((P.FT_DESC + 0x10, P.FT_DESC + 0x18))
    windows.append((P.FT_DESC + 0x18, P.FT_DESC + 0x20))
    windows.append((P.FT_DESC + 0x20, P.FT_DESC + 0x22))
    merged = []
    for start, end in sorted(windows):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _assert_only_changed(base: bytes, candidate: bytes, receipt: dict) -> None:
    windows = _windows(receipt)
    limit = len(base) - 2  # final two bytes are the CRC

    def offset(va: int) -> int:
        return P.file_offset(va)

    spans = [(offset(start), offset(end)) for start, end in windows]
    cursor = 0
    for start, end in spans:
        if base[cursor:start] != candidate[cursor:start]:
            raise ValueError(f"unexpected EG change before {start:#x}")
        cursor = max(cursor, end)
    if base[cursor:limit] != candidate[cursor:limit]:
        raise ValueError(f"unexpected EG change after {cursor:#x}")


def _check_tables(base: bytes, image: bytes, receipt: dict) -> None:
    layout = receipt["layout"]
    rows = int(layout["rows"], 16)
    aux = int(layout["aux"], 16)
    events = int(layout["events"], 16)
    event_table = int(layout["event_table"], 16)
    parent_map = int(layout["parent_map"], 16)

    old_rows = _read(P.OLD_ROWS, P.OLD_ROW_COUNT * P.ROW_BYTES, base)
    if _read(rows, P.OLD_ROW_COUNT * P.ROW_BYTES, image) != old_rows:
        raise ValueError("stock rows are not preserved")
    row = _read(rows + P.OLD_ROW_COUNT * P.ROW_BYTES, P.ROW_BYTES, image)
    expected_row = bytearray(_read(P.OLD_ROWS, P.ROW_BYTES, base))
    struct.pack_into("<I", expected_row, 0x00, model.R3D_LABEL_TID)
    struct.pack_into("<I", expected_row, 0x04, model.R3D_HELP_TID)
    struct.pack_into("<I", expected_row, 0x10, model.R3D_ROW_FLAGS)
    struct.pack_into("<I", expected_row, 0x14, 0)
    struct.pack_into("<I", expected_row, 0x18, model.R3D_ROW_IID)
    if row != bytes(expected_row):
        raise ValueError("R3D row differs")

    old_aux = _read(P.OLD_AUX, P.OLD_ROW_COUNT * P.AUX_BYTES, base)
    if _read(aux, P.OLD_ROW_COUNT * P.AUX_BYTES, image) != old_aux:
        raise ValueError("stock aux records are not preserved")
    if _read(aux + P.OLD_ROW_COUNT * P.AUX_BYTES, P.AUX_BYTES, image) != \
            old_aux[:P.AUX_BYTES]:
        raise ValueError("R3D aux record is not the N-RAW template")

    old_events = _read(P.OLD_EVENTS, 80, base)
    if _read(events, 80, image) != old_events:
        raise ValueError("stock event pointers are not preserved")
    if _u64(events + 80, image) != event_table:
        raise ValueError("R3D row does not point at the copied event table")
    template_va = struct.unpack("<Q", old_events[-8:])[0]
    if _read(event_table, P.EVENT_TABLE_BYTES, image) != \
            _read(template_va, P.EVENT_TABLE_BYTES, base):
        raise ValueError("R3D event table is not the stock non-tone table")

    old_map = _read(P.PARENT_MAP, 80, base)
    if _read(parent_map, 80, image) != old_map:
        raise ValueError("stock parent map is not preserved")
    if struct.unpack("<2I", _read(parent_map + 80, 8, image)) != \
            (model.R3D_ROW_IID, model.FT_R3D):
        raise ValueError("parent map does not map the R3D row to ft7")


def _check_page(base: bytes, image: bytes, receipt: dict) -> None:
    layout = receipt["layout"]
    if _u32(P.FT_DESC, image) != P.FT_DESC_FLAGS:
        raise ValueError("page descriptor flags changed")
    if _u64(P.FT_DESC + 0x08, image) != int(layout["aux"], 16):
        raise ValueError("page aux pointer differs")
    if _u64(P.FT_DESC + 0x10, image) != int(layout["rows"], 16):
        raise ValueError("page rows pointer differs")
    if _u64(P.FT_DESC + 0x18, image) != int(layout["events"], 16):
        raise ValueError("page events pointer differs")
    if struct.unpack("<H", _read(P.FT_DESC + 0x20, 2, image))[0] != 11:
        raise ValueError("page row count is not 11")
    if receipt.get("row_count") != 11:
        raise ValueError("receipt row count differs")


def _check_text(base: bytes, image: bytes, receipt: dict) -> None:
    symbols = receipt["symbols"]
    text = int(symbols["r3d_text"], 16)
    words = struct.unpack("<5I", _read(text, 20, image))
    if words[0] != P.movz_w(8, model.R3D_LABEL_TID):
        raise ValueError("text stub does not load the R3D label id")
    if words[1] != 0x6B08003F:  # cmp w1, w8
        raise ValueError("text stub label compare differs")
    if words[2] >> 24 != 0x54:
        raise ValueError("text stub label branch differs")
    if words[3] != 0x11000508:  # add w8, w8, #1
        raise ValueError("text stub help id differs")
    if words[4] != 0x6B08003F:
        raise ValueError("text stub help compare differs")
    if _branch_target(text + 24, image) != P.TEXT_FALLBACK:
        raise ValueError("text stub fallback is not the phase-1 trampoline")

    table = int(symbols["r3d_label_table"], 16)
    labels = receipt["staged"]["labels"]
    if len(labels) != P.LANGUAGES:
        raise ValueError("receipt label count differs")
    for index, label in enumerate(labels):
        ptr, length, reserved = struct.unpack("<QII", _read(table + 16 * index, 16, image))
        if reserved or length != len(label.encode("utf-16le")):
            raise ValueError(f"label {index} record differs")
        if not P.CAVE_VA <= ptr < P.EXT_CAVE_END:
            raise ValueError(f"label {index} pointer is outside the cave")
        if _read(ptr, length, image).decode("utf-16le") != label:
            raise ValueError(f"label {index} text differs")
    if labels[1] != "R3D NE 12-bit (R3D)":
        raise ValueError("English label is not 'R3D NE 12-bit (R3D)'")

    # Donor label provenance: language-identity mapping + Arabic derived.
    provenance = receipt["staged"].get("label_provenance") or []
    if len(provenance) != P.LANGUAGES:
        raise ValueError("receipt label provenance count differs")
    for index, entry in enumerate(provenance):
        if entry.get("zf_lang") != index or entry.get("text") != labels[index]:
            raise ValueError(f"label provenance {index} differs")
        if entry.get("zr_lang") != model.ZR_LANG_FOR_ZF[index]:
            raise ValueError(f"label provenance {index} ZR mapping differs")

    help_ptr, help_len = struct.unpack("<QI", _read(int(symbols["r3d_help_record"], 16), 12, image))
    if _read(help_ptr, help_len, image).decode("utf-16le") != receipt["staged"]["help"]:
        raise ValueError("help text differs")


def _check_templates(base: bytes, image: bytes, receipt: dict) -> None:
    symbols = receipt["symbols"]
    stsd = int(symbols["r3d_stsd"], 16)
    template = _read(stsd, P.STSD_BYTES, image)
    original = _read(P.NRAW_STSD, P.STSD_BYTES, base)
    if template[4:8] != b"NR3D":
        raise ValueError("staged sample entry is not NR3D")
    if template[:4] + template[8:] != original[:4] + original[8:]:
        raise ValueError("staged sample entry differs outside the FourCC")
    extension = int(symbols["r3d_extension"], 16)
    if _read(extension, 4, image) != b"R3D\0":
        raise ValueError("staged extension is not R3D")
    # N-RAW stays NEV: stock FourCC, extension and DCF kind are untouched.
    if _read(P.NRAW_STSD + 4, 4, image) != b"NRAW":
        raise ValueError("stock NRAW sample entry was renamed")
    if _read(0x43F615A8, 4, image) != b"NEV\0":
        raise ValueError("stock NEV extension changed")


def _check_gates(base: bytes, image: bytes, receipt: dict) -> None:
    hooks = ((P.BPP.va, "r3d_bpp"), (P.ALIGN.va, "r3d_alignment"),
             (P.TEXT_HOOK, "r3d_text"), (P.FT_WRITE_GATE, "r3d_ft_writer"),
             (P.ICON_IDX_SITE, "r3d_icon_idx"), (P.ICON_VAL_SITE, "r3d_icon_val"))
    for va, name in hooks:
        try:
            target = _branch_target(va, image)
        except ValueError:
            raise ValueError(
                f"{name} hook missing at {va:#x}: not a combined "
                f"donor+ft16 candidate (r2/r3 rejected)") from None
        if target != int(receipt["symbols"][name], 16):
            raise ValueError(f"{name} hook target differs")
    for va, word in ((0x410262B4, P.CMP_3), (0x401E81EC, P.CMP_2),
                     (0x405768E8, P.CMP_6), (0x4057A1E0, P.CMP_6),
                     (0x4057A224, P.CMP_6), (0x4057A37C, P.CMP_6),
                     (0x4057613C, P.CMP_5)):
        if _u32(va, image) != word:
            raise ValueError(f"bound at {va:#x} does not admit ft7")
    map_va = int(receipt["layout"]["parent_map"], 16)
    for site, rd, offsets in MAP_WORDS:
        words = struct.unpack("<4I", P.load_address(rd, map_va))
        for word, offset in zip(words, offsets):
            if _u32(site + offset, image) != word:
                raise ValueError(f"map address word at {site + offset:#x} differs")
    for va in P.MAP_COUNT_SITES:
        if _u32(va, image) != 0x52800161:
            raise ValueError(f"map lookup count at {va:#x} is not 11")
    if _u32(P.FT_ENUM_COUNT, image) != 8:
        raise ValueError("file-type enum does not admit value 7")
    if _u32(P.FT_ROW_TABLE + 24, image) != model.R3D_ROW_IID:
        raise ValueError("ft7 row id entry differs")
    if _u32(P.FT_SIZE_TABLE + 24, image) != 0x05000E53:
        raise ValueError("ft7 size property differs")
    if _u32(P.FT_RATE_TABLE + 24, image) != 0x05000E55:
        raise ValueError("ft7 rate property differs")
    if _u32(P.FT_FALLBACK_TABLE + 24, image) != 0x00003014:
        raise ValueError("ft7 fallback size row differs")
    if _u32(P.FT_MINUS2_TABLE + 20, image) != 0x00003014:
        raise ValueError("ft7 ft-2 fallback row differs")


def _movz_w9_immediates(image: bytes, va: int, span: int = 0x200) -> set[int]:
    out = set()
    for off in range(0, span, 4):
        word = struct.unpack_from("<I", image, P.file_offset(va) + off)[0]
        if (word & 0xFF80001F) == (0x52800000 | 9):
            out.add((word >> 5) & 0xFFFF)
    return out


def _png_dims(png: bytes) -> tuple[int, int]:
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("badge artwork is not a PNG")
    return struct.unpack(">II", png[16:24])


def _check_badge(base: bytes, image: bytes, receipt: dict, donors=None) -> None:
    """ft7 badge: donor slot 0x1B6D, bound, stubs, donor/clean artwork."""
    from . import badge as clean_badge

    if _u32(P.FT_ICON_BOUND, image) != P.CMP_6:
        raise ValueError("summary badge bound does not admit ft7")
    if _u32(P.FT_ICON_BOUND - 4, image) != 0x51000408:  # sub w8, w0, #1
        raise ValueError("summary badge bound lost the ft-1 index")
    if _read(P.FT_ICON_FALLBACK, 4, image) != P.ICON_FALLBACK_WINDOW.data:
        raise ValueError("summary badge fallback instruction changed")

    stock = struct.pack("<6I", *P.FT_ICON_ENTRIES)
    if _read(P.FT_ICON_TABLE, 24, image) != stock:
        raise ValueError("ft1-ft6 summary badges changed")
    if _u32(P.FT_ICON_SLOT, image) != model.DONOR_FT7_ID:
        raise ValueError("ft7 summary badge slot is not ZR donor 0x1B6D "
                         "(clean-room 0x7120 is fallback only; r2/r3 rejected)")
    if _u32(P.FT_ICON_SLOT + 4, image) != 0:
        raise ValueError("ft8 summary badge spare slot is no longer free")
    summary = receipt["staged"].get("summary_badge", {})
    if summary.get("icon_number") != model.DONOR_FT7_ID:
        raise ValueError("receipt ft7 badge icon number is not donor 0x1B6D")

    symbols = receipt["symbols"]
    clean_png = clean_badge.png_bytes(model.R3D_BADGE_TEXT)
    assets = (
        (model.DONOR_FT7_ID, "r3d_icon_rec", "r3d_icon_png",
         model.DONOR_FT7_SHA256, (72, 36),
         donors["ft7"]["png"] if donors else None),
        (model.DONOR_FILL_ID, "r3d_fill_rec", "r3d_fill_png",
         model.DONOR_FILL_SHA256, (64, 32),
         donors["fill"]["png"] if donors else None),
        (model.DONOR_OUTLINE_ID, "r3d_outline_rec", "r3d_outline_png",
         model.DONOR_OUTLINE_SHA256, (68, 36),
         donors["outline"]["png"] if donors else None),
        (model.R3D_FALLBACK_ICON_NUMBER, "r3d_clean_rec", "r3d_clean_png",
         hashlib.sha256(clean_png).hexdigest(), (clean_badge.WIDTH, clean_badge.HEIGHT),
         clean_png),
    )
    for icon_id, rec_name, png_name, want_sha, dims, want_png in assets:
        rec_va = int(symbols[rec_name], 16)
        png_va = int(symbols[png_name], 16)
        kind, pad, length, ptr = struct.unpack("<HHIQ", _read(rec_va, 16, image))
        if (kind, pad) != (0x0100, 0):
            raise ValueError(f"badge {icon_id:#x} descriptor type/pad differs")
        if ptr != png_va or not (0 < length < 100_000):
            raise ValueError(f"badge {icon_id:#x} descriptor pointer differs")
        png = _read(png_va, length, image)
        if hashlib.sha256(png).hexdigest() != want_sha:
            raise ValueError(f"badge {icon_id:#x} artwork hash differs from pin")
        if want_png is not None and png != want_png:
            raise ValueError(f"badge {icon_id:#x} artwork differs from donor bytes")
        if _png_dims(png) != dims:
            raise ValueError(f"badge {icon_id:#x} artwork is not {dims[0]}x{dims[1]}")

    want_ids = {model.DONOR_FT7_ID, model.DONOR_FILL_ID,
                model.DONOR_OUTLINE_ID, model.R3D_FALLBACK_ICON_NUMBER}
    idx = int(symbols["r3d_icon_idx"], 16)
    val = int(symbols["r3d_icon_val"], 16)
    if not want_ids <= _movz_w9_immediates(image, idx):
        raise ValueError("icon idx stub does not answer all donor/fallback ids")
    if not want_ids <= _movz_w9_immediates(image, val):
        raise ValueError("icon val stub does not answer all donor/fallback ids")
    idx_words = [struct.unpack_from("<I", image, P.file_offset(idx) + o)[0]
                 for o in range(0, 0x200, 4)]
    val_words = [struct.unpack_from("<I", image, P.file_offset(val) + o)[0]
                 for o in range(0, 0x200, 4)]
    if 0xD284CF09 not in idx_words:
        raise ValueError("icon idx stub lost displaced mov x9,#0x2678")
    if 0xD284CF08 not in val_words:
        raise ValueError("icon val stub lost displaced mov x8,#0x2678")

    def find_resume(base_pc: int, target: int) -> bool:
        for word in range(base_pc, base_pc + 0x200, 4):
            try:
                if _branch_target(word, image) == target:
                    return True
            except ValueError:
                continue
        return False

    if not find_resume(idx, P.ICON_IDX_NEXT):
        raise ValueError("icon index stub miss path does not resume at stock")
    if not find_resume(val, P.ICON_VAL_NEXT):
        raise ValueError("icon value stub miss path does not resume at stock")


def _check_ft16(base: bytes, image: bytes, receipt: dict) -> None:
    """Audit R-2: cave 7-entry table, all lookup sites, picker stub."""
    symbols = receipt["symbols"]
    # Stock table untouched in the candidate (relocation is by pointer).
    flat_stock = [v for e in model.FT16_STOCK_ENTRIES for v in e]
    if list(struct.unpack("<24I", _read(P.FT16_TABLE, 96, image))) != flat_stock:
        raise ValueError("stock ft16 table changed (relocation must be by pointer)")
    # Cave table: 7 checked entries, ft7 own N-RAW record != ft1 record.
    table_va = int(symbols["r3d_ft16_table"], 16)
    entries = [tuple(struct.unpack_from("<4I", _read(table_va + 16 * i, 16, image)))
               for i in range(7)]
    if tuple(entries) != model.FT16_ENTRIES:
        raise ValueError("cave ft16 table differs from checked 7-entry table")
    keys = [e[0] for e in entries]
    if sorted(keys) != [1, 2, 3, 4, 5, 6, 7]:
        raise ValueError("cave ft16 keys are not exactly ft1..ft7")
    _i1, ft1 = model.ft16_lookup(1, tuple(entries))
    _i7, ft7 = model.ft16_lookup(7, tuple(entries))
    if ft7[1:] != tuple(model.FT16_FT7_RECORD) or ft7[1:] == ft1[1:]:
        raise ValueError("ft7 resolves to the ft1/H.264 ft16 record")
    if model.ft16_picker_list(7)[0] != "nraw" or \
            model.ft16_picker_list(7) == model.ft16_picker_list(1):
        raise ValueError("ft7 picker list is the generic/ft1 list")
    # Every lookup site: cave pointer words, count 7, preserved word, w6=0.
    for site, rd, count_site, preserved in P.FT16_LOOKUP_SITES:
        words = struct.unpack("<4I", P.load_address(rd, table_va))
        for word, off in zip(words, (0, 4, 8, 16)):
            if _u32(site + off, image) != word:
                raise ValueError(f"ft16 table word differs at {site + off:#x}")
        if _u32(site + 12, image) != preserved or \
                _u32(site + 12, image) != _u32(site + 12, base):
            raise ValueError(f"ft16 preserved word changed at {site + 12:#x}")
        if _u32(count_site, image) != P.movz_w(1, 7):
            raise ValueError(f"ft16 lookup count at {count_site:#x} is not 7")
    # Picker branch site + stub.
    stub_va = int(symbols["r3d_ft16_branch"], 16)
    try:
        target = _branch_target(P.FT16_PICKER_CMP6_SITE, image)
    except ValueError:
        raise ValueError("ft16 picker branch missing at 0x404E76DC "
                         "(ft7 would fall to the generic list)") from None
    if target != stub_va:
        raise ValueError("ft16 picker branch target differs")
    if _u32(stub_va, image) != 0x51001A68:  # sub w8, w19, #6
        raise ValueError("ft16 picker stub lost sub w8,w19,#6")
    if _u32(stub_va + 4, image) != P.CMP_1:  # cmp w8, #1
        raise ValueError("ft16 picker stub lost cmp w8,#1")
    targets = set()
    for off in range(0, 32, 4):
        try:
            targets.add(_branch_target(stub_va + off, image))
        except ValueError:
            continue
    if P.FT16_PICKER_NRAW_VA not in targets or P.FT16_PICKER_GENERIC_VA not in targets:
        raise ValueError("ft16 picker stub does not reach both N-RAW and generic lists")
    # Neighbouring stock words untouched (ft5 eq path; dead b.ne orphan).
    if _u32(P.FT16_PICKER_CMP5_SITE, image) != P.FT16_PICKER_CMP5_WORD or \
            _u32(P.FT16_PICKER_CMP5_SITE + 4, image) != P.FT16_PICKER_BEQ_WORD:
        raise ValueError("ft16 picker ft5 branch changed")
    if _u32(P.FT16_PICKER_CMP6_SITE + 4, image) != P.FT16_PICKER_BNE_WORD:
        raise ValueError("ft16 picker dead b.ne word changed")


def check(base: bytes, candidate: bytes, receipt: dict, donors=None) -> None:
    P.validate(base)
    patches = receipt.get("patches", [])
    if receipt.get("kind") != STAGE_KIND or len(patches) != EXPECTED_PATCH_COUNT:
        raise ValueError(
            f"unexpected patch count/kind: kind={receipt.get('kind')!r} "
            f"patches={len(patches)} != {EXPECTED_PATCH_COUNT} "
            f"({STAGE_KIND!r}); r2 (32) and clean-r3/donor (36) are rejected")
    if len(candidate) != P.EG_SIZE or binascii.crc_hqx(candidate, 0):
        raise ValueError("candidate size or CRC differs")
    if (receipt.get("exposed") is not True
            or receipt.get("base_sha256") != P.EG_SHA256
            or receipt.get("eg_sha256") != hashlib.sha256(candidate).hexdigest()
            or receipt.get("crc_residue") != 0):
        raise ValueError("receipt identity or exposure state differs")
    if receipt.get("staged", {}).get("file_type") != model.FT_R3D:
        raise ValueError("staged file type differs")
    if int(receipt["layout"]["end"], 16) > P.EXT_CAVE_END:
        raise ValueError("candidate cave exceeds extended cave proof bound")

    _check_gates(base, candidate, receipt)
    _check_page(base, candidate, receipt)
    _check_tables(base, candidate, receipt)
    _check_text(base, candidate, receipt)
    _check_templates(base, candidate, receipt)
    _check_badge(base, candidate, receipt, donors)
    _check_ft16(base, candidate, receipt)
    _assert_only_changed(base, candidate, receipt)

    # The recording path is deliberately still unproven; refuse a receipt that
    # claims otherwise.
    evidence = receipt.get("evidence", {})
    if not evidence.get("recording", "").startswith("unproven"):
        raise ValueError("receipt claims a proven recorder")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-eg", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--zr-eg", type=Path, default=None,
                        help="optional pinned ZR EG; donor PNG bytes are then "
                             "compared byte-for-byte (hash pins always checked)")
    args = parser.parse_args(argv)
    try:
        donors = None
        if args.zr_eg is not None:
            from . import build as _build
            donors = _build.zr_donor_pngs(args.zr_eg.read_bytes())
        check(args.base_eg.read_bytes(), args.candidate.read_bytes(),
              json.loads(args.receipt.read_text()), donors)
    except (OSError, ValueError) as err:
        print(f"FAIL {err}", file=sys.stderr)
        return 1
    print("PASS: ft7 row, donor badge, ft16 picker fix, text, hooks, CRC and full EG footprint")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
