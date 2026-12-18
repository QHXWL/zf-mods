"""H/H+ RAW depth release lane on the v2 video-lineage EG (55ad3598).

This lane installs the reviewed H/H+ RAW depth feature directly on the
release-correct v2 base ``55ad3598...`` instead of the consumed mega image
``37acd322...``:

  1. ``c301_burst.hh_native.apply`` installs the native three-row depth page,
     the text stub, the 71/62 ms interval cave and the stock-page preimages at
     ``0x408D7000..0x408D8000``.  Every preimage it checks is stock-identical
     in 55ad3598 (see REPORT.md), so the build is accepted unchanged.
  2. This module moves the ``H/H+ RAW depth`` row from the RAW recording page to
     Photo Shooting immediately below ``RAW recording`` (index 12), restores the
     stock RAW recording page, widens the depth page to four choices and adds
     ``Sync with RAW recording`` (carrier 4).
  3. It installs a live parent summary on the page-0x1B summary slot
     (0x0A028EA338, stock 0x405E6528) that maps carrier 1..4 to stock icons and
     the H/H+ text ids.

Release window: 0x408EC000..0x408EE000 (all zero in 55ad3598, disjoint from
p45 0x408D4000, hdr 0x401EA7A0, fixpb 0x401FFC80, glue 0x401FFCE0 and the
video/Fenestra caves).  The stock copy endpoint 0x41147D80 is extended from
0x408D7000 to 0x408EE000; hh_native already moved it to 0x408D8000.
"""
from __future__ import annotations

import argparse
import binascii
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

from . import build as mega
from . import hh_photo
hh = mega.hh_native

INPUT_SHA256 = "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a"
DEFAULT_INPUT = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208"
                     "/firmware-native-raw-grade-r10/zf-final-merged.eg.bin")

PHOTO_DESC = 0x0A028CFB10
PHOTO_ROWS = 0x43BB0658
PHOTO_EVENTS = 0x43BB0EC8
PHOTO_COUNT = 49
ROW_BYTES = 44
RAW_INDEX = 11
RAW_ITEM = 0x28AA
DEPTH_ITEM = 0x46A0
DEPTH_PAGE_FIELD = 0x1E2                  # page 0x1E3 - 1

# Photo Shooting tables relocated into the release window.
ROWS = 0x408EC000                         # 50 rows * 44 = 0x898
EVENTS = 0x408EC900                       # 50 pointers = 0x190
TAB = 0x408ECB00                          # donor RAW row tab, 0xB80 bytes
COPY_END = 0x408EE000
DEPTH_ROWS = 0x408ED700                   # four choice rows
DEPTH_EVENTS = 0x408ED800                 # four pointers
SYNC_TEXT = 0x408ED850
SYNC_CODE = 0x408ED900                    # commit at +0, summary at +0x80
SYNC_SUMMARY = SYNC_CODE + 0x80
PARENT_SUMMARY = 0x408EDA00               # live page-0x1B value stub
ICON_TABLE = 0x408EDB00                   # 4 * u32 stock icon ids
TEXT_TABLE = 0x408EDB10                   # 4 * u32 H/H+ text ids

PHOTO_ROWS_SRC = PHOTO_ROWS               # unchanged source table in the base
SUMMARY_SLOT = 0x0A028EA338               # page 0x1B vtable[-1]
STOCK_SUMMARY = 0x405E6528
PAGE1B_VTABLE = 0x0A028EA340

SYNC_ITEM = 0x46A4
SYNC_TID = 0x6035
SYNC_CARRIER = 4
SYNC_LABEL = "Sync with RAW recording"

# Checkable depth carrier.  0x0600040B is stock-owned (bank-3 readers
# 0x404E9638 / 0x405EB570, ROM default 0x158).  0x06000412 (group 4 item 0x12,
# type 9 / size 4, RAM 0x0A03E4AB4C, ROM default 0) has no bank construction.
CARRIER_DSID = 0x06000412
CARRIER_RAM = 0x0A03E4AB4C
# Applied depth: the stock RAW compression property.  Stock writers are the
# RAW recording page commit stubs 0x405F3430/0x405F3440/0x405F3450
# (1 = lossless/14-bit, 3 = HE*/12-bit, 4 = HE/12-bit); the RAW pipeline reads
# it at 0x40856880 / 0x408568FC.  Sync never writes it.
COMPRESSION_DSID = 0x06000409
COMPRESSION_RAM = 0x0A03E4AB28
COMPRESSION_LOSSLESS = 1
COMPRESSION_HIGH_EFFICIENCY = 4
SNOR_SAVE = 0x40FD920C
DESCRIPTOR_TABLE = 0x43DC37C8

# QEMU on 95176ad9 disproved the icon-0 assumption: on page class
# 0x80001038 the value cell always draws the catalogue entry resolved from
# row+0x14, so icon 0 draws entry 0 (the hourglass) and 0xFFFF clamps to it.
# Stock catalogue entry 0x1D2 is a type-0x100 PNG (18x36) whose every pixel is
# palette index 0 with tRNS = 0 (zero alpha, zero luminance), so the cell
# draws nothing.  The entry is stock data, byte-identical in 37acd / 55ad /
# 892e01af.
ROW_ICON_BLANK = 0x1D2
ROW_ICON_PNG_VA = 0x408EDC00
DONOR_ROW_ICONS = (0xC0B, 0xC0C, 0x14E3)
ICON_TABLE_VA = 0x4311B9B0


def blank_icon_png() -> bytes:
    """Clean-room 36x36 8-bit grayscale PNG with zero coverage.

    A palette (mode P) icon made QEMU stop the draw pipeline with an
    unsupported sampler mode when the page opened (composite c3fd6908); the
    stock hourglass and all stock menu icons are 8-bit grayscale and draw
    through the normal sampler path.
    """
    import struct as _struct
    import zlib as _zlib
    size = 36
    raw = b"".join(b"\x00" + bytes(size) for _ in range(size))

    def chunk(tag, data):
        return (_struct.pack(">I", len(data)) + tag + data
                + _struct.pack(">I", _zlib.crc32(tag + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", _struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", _zlib.compress(raw, 9))
            + chunk(b"IEND", b""))

# Parent-row summary icons: stock catalogue ids, never the ON/compression
# badges (0xC0B/0xC0C/0x14E3).  The Sync entry resolves from 0x06000409 at run
# time (ICON_SYNC_14 / ICON_SYNC_12).
ICON_14 = 0x0C0A            # "14-bit" + lossless symbol (72x36)
ICON_12 = 0x0C09            # "12-bit" + compression symbol (72x36)
ICON_AUTO = 0x0C07          # high-efficiency compression symbol (36x36)
ICON_SYNC_14 = ICON_14
ICON_SYNC_12 = ICON_12
CARRIER_ICONS = (ICON_14, ICON_12, ICON_AUTO, ICON_14)
CARRIER_TIDS = (0x6031, 0x6032, 0x6033, 0x6035)
PARENT_STATIC_ICON = ICON_14


def _assemble(source: Path, va: int, entry: str, symbols: dict, prefix: str) -> bytes:
    with TemporaryDirectory(prefix="zf-hh-release-") as work:
        obj = Path(work) / "code.o"
        elf = Path(work) / "code.elf"
        binary = Path(work) / "code.bin"
        subprocess.run([mega._tool(prefix, "as"), "-o", obj, source], check=True)
        subprocess.run([mega._tool(prefix, "ld"), "-Ttext", hex(va), "-e", entry,
                        *(f"--defsym={name}={value:#x}" for name, value in symbols.items()),
                        "-o", elf, obj], check=True)
        subprocess.run([mega._tool(prefix, "objcopy"), "-O", "binary", "-j", ".text",
                        elf, binary], check=True)
        return binary.read_bytes()


def _mov64_48(rd: int, value: int) -> bytes:
    """movz/movk/movk triple for a value that fits in 48 bits."""
    if not 0 <= value < (1 << 48):
        raise ValueError("value needs more than three mov instructions")
    return struct.pack("<3I",
                       0xD2800000 | ((value & 0xFFFF) << 5) | rd,
                       0xF2800000 | (1 << 21) | (((value >> 16) & 0xFFFF) << 5) | rd,
                       0xF2800000 | (2 << 21) | (((value >> 32) & 0xFFFF) << 5) | rd)


def _rebase_cave_carrier() -> bytes:
    """Point the H/H+ interval gate at the new carrier slot 0x0A03E4AB4C."""
    cave = bytearray(hh.CAVE)
    old = _mov64_48(14, 0x0A03E4AB30)
    at = cave.find(old)
    if at < 0 or cave.find(old, at + 1) >= 0:
        raise ValueError("H/H+ interval cave carrier read moved")
    cave[at:at + 12] = _mov64_48(14, CARRIER_RAM)
    return bytes(cave)


def assemble_depth_stubs(prefix: str) -> bytes:
    return _assemble(Path(__file__).with_name("hh_release_stubs.S"), SYNC_CODE,
                     "depth_commit",
                     {"prop_read": 0x403F6118, "prop_write": 0x403F611C,
                      "current_gate": 0x403B6CA4, "set_current": 0x403B8B30,
                      "set_checked": 0x403B8BA0, "snor_save": SNOR_SAVE}, prefix)


def assemble_parent_summary(prefix: str) -> bytes:
    return _assemble(Path(__file__).with_name("hh_parent_summary.S"), PARENT_SUMMARY,
                     "hh_parent_summary",
                     {"stock_summary": STOCK_SUMMARY, "row_find": 0x40514C00,
                      "prop_get": 0x403F6118, "set_value": 0x40400458,
                      "ICON_TABLE": ICON_TABLE, "TEXT_TABLE": TEXT_TABLE}, prefix)


def _decode_mov64(data: bytes) -> int:
    first, second = struct.unpack("<II", data)
    return (((first >> 5) & 0xFFFF) | (((second >> 5) & 0xFFFF) << 16))


def apply(base: bytes, prefix: str = "aarch64-elf-") -> tuple[bytes, dict]:
    if mega.sha256(base) != INPUT_SHA256 or binascii.crc_hqx(base, 0):
        raise ValueError("expected the checked v2 video-lineage EG 55ad3598")

    # Step 1: the reviewed native H/H+ page, text stub, interval cave and
    # stock-page preimages.  Every preimage is stock-identical in 55ad3598.
    hh_image, evidence = hh.apply(base)
    out = bytearray(hh_image)
    edits = []

    def read(va: int, size: int) -> bytes:
        return bytes(out[mega.off(va):mega.off(va) + size])

    def write(va: int, data: bytes, expected: bytes, purpose: str) -> None:
        offset = mega.off(va)
        if len(data) != len(expected) or read(va, len(data)) != expected:
            raise ValueError(f"{purpose} preimage mismatch at {va:#x}")
        if any(offset < edit["offset"] + edit["bytes"] and edit["offset"] < offset + len(data)
               for edit in edits):
            raise ValueError(f"overlapping edit for {purpose}")
        out[offset:offset + len(data)] = data
        edits.append({"va": hex(va), "offset": offset, "bytes": len(data), "purpose": purpose})

    # The release window must be untouched in the base image.
    if any(base[mega.off(ROWS):mega.off(COPY_END)]):
        raise ValueError("release window is not zero in the base image")

    # ---- 2. Photo Shooting row directly below RAW recording -------------
    photo_rows = mega.read(base, PHOTO_ROWS, PHOTO_COUNT * ROW_BYTES)
    photo_events = mega.read(base, PHOTO_EVENTS, PHOTO_COUNT * 8)
    raw_offset = RAW_INDEX * ROW_BYTES
    if struct.unpack_from("<I", photo_rows, raw_offset + 0x18)[0] != RAW_ITEM or \
            struct.unpack_from("<Q", photo_events, RAW_INDEX * 8)[0] != hh.PARENT_TAB_SRC:
        raise ValueError("RAW recording row or event donor moved")
    depth = bytearray(photo_rows[raw_offset:raw_offset + ROW_BYTES])
    title, help_tid = 0x6030, 0x6034
    struct.pack_into("<3I", depth, 0, title, help_tid, title)
    struct.pack_into("<I", depth, 0x14, PARENT_STATIC_ICON)
    struct.pack_into("<I", depth, 0x18, DEPTH_ITEM)
    row_at = (RAW_INDEX + 1) * ROW_BYTES
    event_at = (RAW_INDEX + 1) * 8
    write(ROWS, photo_rows[:row_at] + bytes(depth) + photo_rows[row_at:],
          bytes(50 * ROW_BYTES), "Photo Shooting rows with H/H+ sibling")
    write(EVENTS, photo_events[:event_at] + struct.pack("<Q", hh.PARENT_TAB_VA)
          + photo_events[event_at:], bytes(50 * 8), "Photo Shooting event pointers")
    write(PHOTO_DESC + 0x10, struct.pack("<QQH", ROWS, EVENTS, PHOTO_COUNT + 1),
          struct.pack("<QQH", PHOTO_ROWS, PHOTO_EVENTS, PHOTO_COUNT), "photo descriptor")

    # ---- 3. restore the stock RAW recording page ------------------------
    raw_desc = hh.STOCK_DESCRIPTOR + 8
    write(raw_desc, mega.read(base, raw_desc, 0x1A),
          struct.pack("<QQQH", hh.AUX_VA, hh.ROWS_VA, hh.EVENTS_VA, 4),
          "stock RAW recording page")
    summary = hh.PARENT_SUMMARY_SITE
    write(summary, mega.read(base, summary, 4),
          mega.encode_b(summary, hh.PARENT_HOOK_VA), "stock RAW recording summary")

    # ---- 4. drop the inherited prefix aux entry -------------------------
    aux_prefix = hh.SUB_AUX_VA + 2 * 68
    aux_tail = mega.read(hh_image, aux_prefix, 3 * 68)
    if struct.unpack_from("<I", aux_tail)[0] != SYNC_TID or any(aux_tail[-68:]):
        raise ValueError("depth submenu prefix or terminator moved")
    write(aux_prefix, aux_tail[68:] + bytes(68), aux_tail,
          "depth submenu aux without custom prefix")

    # ---- 5. four depth choices, stock no-icon language ------------------
    depth_rows = bytearray(mega.read(hh_image, hh.SUB_ROWS_VA, 3 * ROW_BYTES))
    donor_icons = tuple(struct.unpack_from("<I", depth_rows, i * ROW_BYTES + 0x14)[0]
                        for i in range(3))
    if donor_icons != DONOR_ROW_ICONS:
        raise ValueError("H/H+ donor row icons moved")
    for index in range(3):
        struct.pack_into("<I", depth_rows, index * ROW_BYTES + 0x14, ROW_ICON_BLANK)
    sync_row = bytearray(depth_rows[:ROW_BYTES])
    struct.pack_into("<3I", sync_row, 0, SYNC_TID, 0xFFFF, 0xFFFF)
    struct.pack_into("<I", sync_row, 0x18, SYNC_ITEM)
    four_rows = bytes(depth_rows) + bytes(sync_row)
    if any(struct.unpack_from("<I", four_rows, i * ROW_BYTES + 0x14)[0] != ROW_ICON_BLANK
           for i in range(4)):
        raise ValueError("depth choice rows still carry a status icon")
    write(DEPTH_ROWS, four_rows, bytes(4 * ROW_BYTES), "four depth choices without ON badges")
    write(DEPTH_EVENTS, struct.pack("<4Q", *([hh.SUB_TAB_VA] * 4)), bytes(32),
          "depth choice events")
    write(hh.SUBMENU_DESCRIPTOR + 0x10, struct.pack("<QQH", DEPTH_ROWS, DEPTH_EVENTS, 4),
          struct.pack("<QQH", hh.SUB_ROWS_VA, hh.SUB_EVENTS_VA, 3), "depth choice descriptor")
    for offset in (0xA8, 0xC8, 0x168):
        write(hh.SUB_TAB_VA + offset, struct.pack("<Q", SYNC_CODE),
              struct.pack("<Q", hh.COMMIT_VA), "depth choice commit")
    write(hh.VTABLE_VA, struct.pack("<Q", SYNC_SUMMARY),
          struct.pack("<Q", hh.SUMMARY_VA), "depth choice readback")

    # ---- 6. Sync label routed through the text stub ---------------------
    label = SYNC_LABEL.encode("utf-16le")
    write(SYNC_TEXT, label + b"\x00\x00", bytes(len(label) + 2), "sync choice label")
    old = (struct.pack("<II", 0xD28F860A, 0xF2A811AA)     # ldr x10, =BLANK_TEXT
           + struct.pack("<I", 0x5280004B))                # mov w11, #2
    new = mega.mov64(10, SYNC_TEXT) + struct.pack("<I", 0x52800000 | len(label) << 5 | 11)
    write(hh.STUB_VA + 0x30, new, old, "route sync choice text")

    # ---- 7. sync-aware commit/readback ----------------------------------
    # The checkable carrier must be the dormancy-clean group-4 item 0x12, and
    # the applied depth is the stock RAW compression property 0x06000409.
    group = 0x43DDD7C0 + 4 * 0x30
    desc_base = struct.unpack_from("<H", out, mega.off(group + 0x18))[0]
    desc = DESCRIPTOR_TABLE + (desc_base + 0x12) * 24
    got = struct.unpack("<IIQQ", mega.read(out, desc, 24))
    if got != (9, 4, CARRIER_RAM, 0x43DE71AC):
        raise ValueError("0x06000412 descriptor moved: %r" % (got,))
    if struct.unpack("<I", mega.read(out, 0x43DE71AC, 4))[0] != 0:
        raise ValueError("0x06000412 ROM default is not zero")
    if struct.unpack_from("<I", out, mega.off(group + 0x28))[0] & 1 == 0:
        raise ValueError("group 4 is not persisted in the main record")
    code = assemble_depth_stubs(prefix)
    if not 0x80 < len(code) <= COPY_END - SYNC_CODE:
        raise ValueError("sync handlers exceed their copy window")
    write(SYNC_CODE, code, bytes(len(code)), "sync-aware depth choice callbacks")

    # ---- 8. live parent summary on page 0x1B ----------------------------
    if struct.unpack("<Q", mega.read(out, SUMMARY_SLOT, 8))[0] != STOCK_SUMMARY:
        raise ValueError("page 0x1B summary slot moved")
    if struct.unpack("<Q", mega.read(out, PAGE1B_VTABLE, 8))[0] != 0x40606018:
        raise ValueError("page 0x1B vtable moved")
    stub = assemble_parent_summary(prefix)
    if len(stub) > ICON_TABLE - PARENT_SUMMARY:
        raise ValueError("parent summary stub exceeds its window")
    write(PARENT_SUMMARY, stub, bytes(len(stub)), "live parent summary hook")
    write(ICON_TABLE, struct.pack("<4I", *CARRIER_ICONS), bytes(16), "carrier icon table")
    write(TEXT_TABLE, struct.pack("<4I", *CARRIER_TIDS), bytes(16), "carrier text table")
    write(SUMMARY_SLOT, struct.pack("<Q", PARENT_SUMMARY),
          struct.pack("<Q", STOCK_SUMMARY), "page 0x1B summary -> live H/H+ value")

    # ---- 8b. blank value-cell icon (8-bit grayscale, not palette) -------
    png = blank_icon_png()
    entry_va = ICON_TABLE_VA + ROW_ICON_BLANK * 0x18
    write(entry_va, struct.pack("<HHIQQ", 0x0100, 0, len(png), 0, ROW_ICON_PNG_VA),
          mega.read(base, entry_va, 24), "blank value-cell icon entry")
    write(ROW_ICON_PNG_VA, png, mega.read(base, ROW_ICON_PNG_VA, len(png)),
          "blank value-cell icon png")

    # ---- 9. widen the Window-2 copy to the release window ---------------
    write(hh.COPY_END_SITE, mega.mov64(8, COPY_END), mega.mov64(8, hh.COPY_END_VA),
          "Window 2 endpoint")

    # ---- 10. interval consumer routes carrier 4 to stock ----------------
    # hh_native's cave reads the carrier slot directly; rebase that read from
    # the stock-owned 0x0A03E4AB30 to the new 0x06000412 slot.
    patched_cave = _rebase_cave_carrier()
    write(hh.CAVE_VA, patched_cave, hh.CAVE, "H/H+ interval cave carrier slot")
    for site in hh.LOAD_SITES:
        if mega.decode_b(site, struct.unpack("<I", mega.read(out, site, 4))[0]) != hh.CAVE_VA:
            raise ValueError(f"interval load {site:#x} no longer targets the gate")

    out[-2:] = binascii.crc_hqx(memoryview(out)[:-2], 0).to_bytes(2, "big")
    if binascii.crc_hqx(out, 0):
        raise ValueError("output EG CRC residue is nonzero")
    result = bytes(out)

    rows = {
        "parent": {"index": RAW_INDEX + 1, "item": hex(DEPTH_ITEM), "label_tid": hex(title),
                   "help_tid": hex(help_tid), "static_icon": hex(PARENT_STATIC_ICON),
                   "event_tab": hex(hh.PARENT_TAB_VA)},
        "depth": {
            "descriptor": hex(hh.SUBMENU_DESCRIPTOR),
            "rows_pointer_field": hex(hh.SUBMENU_DESCRIPTOR + 0x10),
            "rows": hex(DEPTH_ROWS), "events": hex(DEPTH_EVENTS), "count": 4,
            "label_tids": [hex(struct.unpack_from("<I", four_rows, i * ROW_BYTES)[0])
                           for i in range(4)],
            "item_ids": [hex(struct.unpack_from("<I", four_rows, i * ROW_BYTES + 0x18)[0])
                         for i in range(4)],
            "icons": [struct.unpack_from("<I", four_rows, i * ROW_BYTES + 0x14)[0]
                      for i in range(4)],
            "icon_field_offset": "0x14", "event_bytes": 32,
            "event_target": hex(hh.SUB_TAB_VA),
            "donor_status_icons_replaced": [hex(icon) for icon in DONOR_ROW_ICONS],
            "blank_icon": {"id": hex(ROW_ICON_BLANK), "png": hex(ROW_ICON_PNG_VA),
                           "entry": hex(ICON_TABLE_VA + ROW_ICON_BLANK * 0x18),
                           "format": "36x36 8-bit grayscale, zero coverage"},
        },
    }
    summary = {"slot": hex(SUMMARY_SLOT), "stock": hex(STOCK_SUMMARY),
               "installed": hex(PARENT_SUMMARY), "vtable": hex(PAGE1B_VTABLE),
               "carrier_icons": [hex(icon) for icon in CARRIER_ICONS],
               "carrier_text_tids": [hex(tid) for tid in CARRIER_TIDS],
               "sync_icon_source": hex(COMPRESSION_DSID)}
    carrier = {"dsid": hex(CARRIER_DSID), "ram": hex(CARRIER_RAM),
               "descriptor": hex(desc), "type": 9, "size": 4, "rom_default": 0,
               "snor_save": hex(SNOR_SAVE),
               "applied_depth": {"dsid": hex(COMPRESSION_DSID),
                                 "ram": hex(COMPRESSION_RAM),
                                 "14_bit": COMPRESSION_LOSSLESS,
                                 "12_bit": COMPRESSION_HIGH_EFFICIENCY,
                                 "sync": "not written (mirrors stock setting)"}}
    gate = {"cave": hex(hh.CAVE_VA), "load_sites": [hex(s) for s in hh.LOAD_SITES],
            "carrier_4_policy": "stock (native) table"}
    return result, {"input_sha256": INPUT_SHA256, "eg_sha256": mega.sha256(result),
                    "crc16_residue": 0, "hh_native_sha256": mega.sha256(hh_image),
                    "photo_index": RAW_INDEX + 1, "rows": rows, "summary": summary,
                    "carrier": carrier, "interval_gate": gate,
                    "sync": {"item": hex(SYNC_ITEM), "label": SYNC_LABEL,
                             "carrier": SYNC_CARRIER,
                             "interval_policy": "native RAW recording"},
                    "window": {"photo_rows": hex(ROWS), "photo_events": hex(EVENTS),
                               "parent_tab": hex(hh.PARENT_TAB_VA),
                               "depth_rows": hex(DEPTH_ROWS), "depth_events": hex(DEPTH_EVENTS),
                               "summary": hex(PARENT_SUMMARY),
                               "hh_native_window": "0x408d7000..0x408d8000",
                               "copy_end": hex(COPY_END)},
                    "edits": edits}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    result, receipt = apply(args.image.read_bytes())
    args.out_dir.mkdir(parents=True)
    (args.out_dir / "zf-c301-hh-release.eg.bin").write_bytes(result)
    (args.out_dir / "hh-release.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(receipt["eg_sha256"])


if __name__ == "__main__":
    main()
