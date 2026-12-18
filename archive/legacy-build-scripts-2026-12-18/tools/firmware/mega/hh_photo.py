"""Move H/H+ RAW depth next to RAW recording in the C3.01 photo menu.

The four choice rows are emitted at ``DEPTH_ROWS`` (0x408ED700) with the
per-row icon field (row+0x14) set to 0.  The donor rows inherited from the
H/H+ chrome lane carried the stock RAW-recording status badges
0xC0B/0xC0C/0x14E3, which are 72x36 compound PNGs whose left half is the
literal "ON" glyph; on a choice page they made every row read "ON".  Choice
rows now use the same no-icon value as the three stock rows of the reused
page.  The parent row on Photo Shooting keeps the stock status icon.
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

INPUT_SHA256 = "37acd3228935d590cfc87610d26075cda689792d1cc77e09c37af60980650715"
PHOTO_DESC = 0x0A028CFB10
PHOTO_ROWS = 0x43BB0658
PHOTO_EVENTS = 0x43BB0EC8
PHOTO_COUNT = 49
ROW_BYTES = 44
RAW_INDEX = 11
RAW_ITEM = 0x28AA
DEPTH_ITEM = 0x46A0
DEPTH_PAGE_FIELD = 0x1E2
DONOR_TAB = 0x43BED4B8
DONOR_TAB_BYTES = 0xB80
ROWS = 0x408EC000
EVENTS = 0x408EC900
TAB = 0x408ECB00
COPY_END = 0x408EE000
DEPTH_ROWS = 0x408ED700
DEPTH_EVENTS = 0x408ED800
SYNC_TEXT = 0x408ED850
SYNC_CODE = 0x408ED900
SYNC_SUMMARY = SYNC_CODE + 0x80
SYNC_ITEM = 0x46A4
SYNC_TID = 0x6035
SYNC_CARRIER = 4
SYNC_LABEL = 'Sync with RAW recording'

# QEMU on 95176ad9 disproved the icon-0 assumption: on page class
# 0x80001038 the value cell always draws the catalogue entry resolved from
# row+0x14, so icon 0 draws entry 0 (the hourglass) and 0xFFFF clamps to it.
# There is no no-icon sentinel for this class.  Stock catalogue entry 0x1D2 is
# a type-0x100 PNG (18x36) whose every pixel is palette index 0 with tRNS = 0:
# zero alpha and zero luminance, so the cell draws nothing.  The entry is
# stock data, byte-identical in 37acd / 55ad / 892e01af.
ROW_ICON_BLANK = 0x1D2
ROW_ICON_PNG_VA = 0x408EDC00
DONOR_ROW_ICONS = (0xC0B, 0xC0C, 0x14E3)
ICON_TABLE_VA = 0x4311B9B0


def blank_icon_png() -> bytes:
    """Clean-room 36x36 8-bit grayscale PNG with zero coverage.

    A palette (mode P) icon made QEMU stop the draw pipeline with an
    unsupported sampler mode when the H/H+ page opened (composite c3fd6908).
    The stock hourglass and every stock menu icon are 8-bit grayscale, which
    the renderer/model sample through the normal path; an all-zero grayscale
    PNG therefore draws nothing without switching sampler modes.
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


def assemble_sync(prefix: str) -> bytes:
    symbols = {'prop_read': 0x403F6118, 'prop_write': 0x403F611C,
               'current_gate': 0x403B6CA4, 'set_current': 0x403B8B30,
               'set_checked': 0x403B8BA0}
    with TemporaryDirectory(prefix='zf-hh-sync-') as work:
        obj = Path(work) / 'sync.o'
        elf = Path(work) / 'sync.elf'
        binary = Path(work) / 'sync.bin'
        source = Path(__file__).with_name('hh_photo_sync.S')
        subprocess.run([mega._tool(prefix, 'as'), '-o', obj, source], check=True)
        subprocess.run([mega._tool(prefix, 'ld'), '-Ttext', hex(SYNC_CODE), '-e', 'depth_commit',
                        *(f'--defsym={name}={va:#x}' for name, va in symbols.items()),
                        '-o', elf, obj], check=True)
        subprocess.run([mega._tool(prefix, 'objcopy'), '-O', 'binary', '-j', '.text',
                        elf, binary], check=True)
        return binary.read_bytes()


def apply(image: bytes, phase1: bytes, prefix: str = 'aarch64-elf-') -> tuple[bytes, dict]:
    if mega.sha256(image) != INPUT_SHA256 or binascii.crc_hqx(image, 0):
        raise ValueError("expected the checked mega runtime/battery/quick Release EG")
    if mega.sha256(phase1) != mega.PHASE1_SHA256:
        raise ValueError("expected the reviewed phase-1 EG")
    out = bytearray(image)
    edits = []

    def write(va: int, data: bytes, expected: bytes, purpose: str) -> None:
        offset = mega.off(va)
        if len(data) != len(expected) or mega.read(image, va, len(data)) != expected:
            raise ValueError(f"{purpose} preimage mismatch at {va:#x}")
        if any(offset < edit['offset'] + edit['bytes'] and edit['offset'] < offset + len(data)
               for edit in edits):
            raise ValueError(f"overlapping edit for {purpose}")
        out[offset:offset + len(data)] = data
        edits.append({'va': hex(va), 'offset': offset, 'bytes': len(data), 'purpose': purpose})

    photo_rows = mega.read(image, PHOTO_ROWS, PHOTO_COUNT * ROW_BYTES)
    photo_events = mega.read(image, PHOTO_EVENTS, PHOTO_COUNT * 8)
    raw_offset = RAW_INDEX * ROW_BYTES
    if struct.unpack_from('<I', photo_rows, raw_offset + 0x18)[0] != RAW_ITEM or \
            struct.unpack_from('<Q', photo_events, RAW_INDEX * 8)[0] != DONOR_TAB:
        raise ValueError('RAW recording row or event donor moved')
    depth = bytearray(photo_rows[raw_offset:raw_offset + ROW_BYTES])
    title, help_tid = 0x6030, 0x6034
    struct.pack_into('<3I', depth, 0, title, help_tid, title)
    struct.pack_into('<I', depth, 0x18, DEPTH_ITEM)
    row_at = (RAW_INDEX + 1) * ROW_BYTES
    event_at = (RAW_INDEX + 1) * 8
    new_rows = photo_rows[:row_at] + depth + photo_rows[row_at:]
    new_events = photo_events[:event_at] + struct.pack('<Q', TAB) + photo_events[event_at:]

    tab = bytearray(mega.read(image, DONOR_TAB, DONOR_TAB_BYTES))
    if struct.unpack_from('<4Q', tab, len(tab) - 32) != (0x3DC, 0, 0, 0x6C6):
        raise ValueError('RAW recording donor event table terminator moved')
    for offset, event in ((0xA0, 0x2AF), (0xC0, 0x2B4), (0x120, 0x2C8), (0x160, 0x2D7)):
        kind, handler, _, page = struct.unpack_from('<4Q', tab, offset)
        if (kind, handler, page) != (event, 0x403BAAD8, 0x33):
            raise ValueError(f'RAW recording navigation event {event:#x} moved')
        struct.pack_into('<Q', tab, offset + 24, DEPTH_PAGE_FIELD)
    if not ROWS + len(new_rows) <= EVENTS or not EVENTS + len(new_events) <= TAB or \
            not TAB + len(tab) <= COPY_END:
        raise ValueError('photo menu data exceed their copy window')
    write(ROWS, new_rows, bytes(len(new_rows)), 'photo rows with H/H+ sibling')
    write(EVENTS, new_events, bytes(len(new_events)), 'photo event pointers')
    write(TAB, tab, bytes(len(tab)), 'complete depth navigation event table')
    write(PHOTO_DESC + 0x10, struct.pack('<QQH', ROWS, EVENTS, PHOTO_COUNT + 1),
          struct.pack('<QQH', PHOTO_ROWS, PHOTO_EVENTS, PHOTO_COUNT), 'photo descriptor')

    # Restore every changed field of the original RAW recording page.
    hh = mega.hh_native
    raw_desc = hh.STOCK_DESCRIPTOR + 8
    raw_hh = hh.COMBINED
    raw_current = struct.pack('<QQQH', raw_hh['aux'], raw_hh['rows'], raw_hh['events'], 4)
    write(raw_desc, mega.read(phase1, raw_desc, len(raw_current)), raw_current, 'stock RAW recording page')
    summary = hh.PARENT_SUMMARY_SITE
    write(summary, mega.read(phase1, summary, 4), mega.encode_b(summary, raw_hh['parent_hook']),
          'stock RAW recording summary')

    # Aux entry 2 is inherited from Custom Settings. Its renderer does not
    # accept the virtual blank TID. Remove the entry and keep the back control
    # before the native zero terminator.
    aux_prefix = raw_hh['sub_aux'] + 2 * 68
    aux_tail = mega.read(image, aux_prefix, 3 * 68)
    if struct.unpack_from('<I', aux_tail)[0] != SYNC_TID or any(aux_tail[-68:]):
        raise ValueError('depth submenu prefix or terminator moved')
    write(aux_prefix, aux_tail[68:] + bytes(68), aux_tail, 'depth submenu aux without custom prefix')

    depth_rows = bytearray(mega.read(image, raw_hh['sub_rows'], 3 * ROW_BYTES))
    donor_icons = tuple(struct.unpack_from('<I', depth_rows, index * ROW_BYTES + 0x14)[0]
                        for index in range(3))
    if donor_icons != DONOR_ROW_ICONS:
        raise ValueError('H/H+ donor row icons moved')
    for index in range(3):
        struct.pack_into('<I', depth_rows, index * ROW_BYTES + 0x14, ROW_ICON_BLANK)
    sync_row = bytearray(depth_rows[:ROW_BYTES])
    struct.pack_into('<3I', sync_row, 0, SYNC_TID, 0xFFFF, SYNC_TID)
    struct.pack_into('<I', sync_row, 0x18, SYNC_ITEM)
    four_rows = bytes(depth_rows) + bytes(sync_row)
    if any(struct.unpack_from('<I', four_rows, index * ROW_BYTES + 0x14)[0] != ROW_ICON_BLANK
           for index in range(4)):
        raise ValueError('depth choice rows still carry a status icon')
    write(DEPTH_ROWS, four_rows, bytes(4 * ROW_BYTES), 'four depth choices without ON badges')
    write(DEPTH_EVENTS, struct.pack('<4Q', *([raw_hh['sub_tab']] * 4)), bytes(32), 'depth choice events')
    write(hh.SUBMENU_DESCRIPTOR + 0x10, struct.pack('<QQH', DEPTH_ROWS, DEPTH_EVENTS, 4),
          struct.pack('<QQH', raw_hh['sub_rows'], raw_hh['sub_events'], 3), 'depth choice descriptor')
    for offset in (0xA8, 0xC8, 0x168):
        write(raw_hh['sub_tab'] + offset, struct.pack('<Q', SYNC_CODE),
              struct.pack('<Q', raw_hh['commit']), 'depth choice commit')
    write(raw_hh['vtable'], struct.pack('<Q', SYNC_SUMMARY),
          struct.pack('<Q', raw_hh['summary']), 'depth choice readback')

    label = SYNC_LABEL.encode('utf-16le')
    write(SYNC_TEXT, label + b'\x00\x00', bytes(len(label) + 2), 'sync choice label')
    for site, address_register, length_register in ((0x408DEE98, 10, 11), (0x408DE888, 8, 9)):
        old = mega.mov64(address_register, raw_hh['blank_text']) + struct.pack('<I', 0x52800040 | length_register)
        new = mega.mov64(address_register, SYNC_TEXT) + struct.pack('<I', 0x52800000 | len(label) << 5 | length_register)
        write(site, new, old, 'route sync choice text')
    code = assemble_sync(prefix)
    if not 0x80 < len(code) <= COPY_END - SYNC_CODE:
        raise ValueError('sync handlers exceed their copy window')
    write(SYNC_CODE, code, bytes(len(code)), 'sync-aware depth choice callbacks')

    # Carrier 4 takes the existing stock interval branch. Keep the guard on
    # this preimage so the label cannot silently overrule stock RAW recording.
    if mega.read(image, raw_hh['cave'] + 0x18, 8) != bytes.fromhex('bf0d0071 a8020054'):
        raise ValueError('native interval fallback gate moved')
    # The value cell always draws the resolved icon on this page class, so a
    # blank *grayscale* asset is required.  Repoint the stock blank entry
    # 0x1D2 at a clean-room zero-coverage 36x36 grayscale PNG so the draw
    # stays on the normal sampler path (a palette asset stopped QEMU's GPU
    # model on the composite).
    png = blank_icon_png()
    entry_va = ICON_TABLE_VA + ROW_ICON_BLANK * 0x18
    write(entry_va, struct.pack('<HHIQQ', 0x0100, 0, len(png), 0, ROW_ICON_PNG_VA),
          mega.read(image, entry_va, 24), 'blank value-cell icon entry')
    write(ROW_ICON_PNG_VA, png, mega.read(image, ROW_ICON_PNG_VA, len(png)),
          'blank value-cell icon png')
    write(mega.COPY_END_SITE, mega.mov64(8, COPY_END), mega.mov64(8, 0x408EC000), 'Window 2 endpoint')
    out[-2:] = binascii.crc_hqx(memoryview(out)[:-2], 0).to_bytes(2, 'big')
    if binascii.crc_hqx(out, 0):
        raise ValueError('output EG CRC residue is nonzero')
    result = bytes(out)
    return result, {'input_sha256': INPUT_SHA256, 'eg_sha256': mega.sha256(result),
                    'crc16_residue': 0, 'raw_index': RAW_INDEX, 'depth_index': RAW_INDEX + 1,
                    'depth': {'descriptor': hex(hh.SUBMENU_DESCRIPTOR),
                              'rows_pointer_field': hex(hh.SUBMENU_DESCRIPTOR + 0x10),
                              'rows': hex(DEPTH_ROWS), 'events': hex(DEPTH_EVENTS),
                              'count': 4,
                              'label_tids': [hex(struct.unpack_from('<I', four_rows, i * ROW_BYTES)[0])
                                             for i in range(4)],
                              'item_ids': [hex(struct.unpack_from('<I', four_rows, i * ROW_BYTES + 0x18)[0])
                                           for i in range(4)],
                              'icon_field_offset': '0x14',
                              'icons': [struct.unpack_from('<I', four_rows, i * ROW_BYTES + 0x14)[0]
                                        for i in range(4)],
                              'event_bytes': 32, 'event_target': hex(raw_hh['sub_tab']),
                              'donor_status_icons_replaced': [hex(icon) for icon in DONOR_ROW_ICONS],
                              'blank_icon': {'id': hex(ROW_ICON_BLANK), 'png': hex(ROW_ICON_PNG_VA),
                                             'entry': hex(ICON_TABLE_VA + ROW_ICON_BLANK * 0x18),
                                             'format': '36x36 8-bit grayscale, zero coverage'}},
                    'sync': {'item': hex(SYNC_ITEM), 'label': SYNC_LABEL, 'carrier': SYNC_CARRIER,
                             'interval_policy': 'native RAW recording'}, 'edits': edits}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--phase1-eg', type=Path, default=mega.DEFAULT_PHASE1)
    parser.add_argument('--out-dir', type=Path, required=True)
    args = parser.parse_args()
    result, receipt = apply(args.image.read_bytes(), args.phase1_eg.read_bytes())
    args.out_dir.mkdir(parents=True)
    (args.out_dir / 'zf-c301-hh-photo.eg.bin').write_bytes(result)
    (args.out_dir / 'hh-photo.receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(receipt['eg_sha256'])


if __name__ == '__main__':
    main()
