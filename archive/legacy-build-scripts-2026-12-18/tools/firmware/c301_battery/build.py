#!/usr/bin/env python3
"""Install the native Nikon Zf C3.01 battery setting and APPLV renderer."""

from __future__ import annotations

import argparse
import binascii
import functools
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ZF_FW = ROOT.with_name("zf-fw")
BUILD = ZF_FW / "build/zf-c301-release-20261208"
REPACK = ZF_FW / "repos/fenestra/Fenestra-link81/host"

# The copy extender and branch encoders are shared with the combined EG builder.
sys.path.insert(0, str(HERE.parent))
from mega import build as mega

BASELINES = {
    "phase1": (
        BUILD / "phase1-video-r2/package/candidate.eg.bin",
        mega.PHASE1_SHA256, 0x401E7EBC, 0x408D7000,
    ),
    "combined-runtime2": (
        BUILD / "runtime-deadline-r1/eg/zf-c301-combined-runtime2.eg.bin",
        "938b36665f928a31c05b14dbe1f98e02102bd1174936836e6587c45129679dd0",
        0x408DEE00, 0x408E3000,
    ),
    "mega-runtime-r4": (
        BUILD / "mega-runtime-r4-rebuild-r2/zf-c301-mega.eg.bin",
        "18fba52c44983fe23ddb3e77eeccd663b7644d178424c38002856c5ee7e0a21b",
        mega.DISPATCH_VA, mega.COPY_END_VA,
    ),
}

# Explicit rebase targets.  These are the composed images this stage may be
# re-applied to: each one is pinned by sha256 and the two patch sites whose
# "previous" value is read out of the image (text resolver, copy endpoint) are
# shape-checked before anything is written.
#
# The release-correct lineage is the Fenestra v2 video lineage
#   stock bfc1ef4e -> e4c9f54d -> 42cf724b -> 328cf259 -> video r10 55ad3598
# (r10 = zf-final-merged.eg.bin of firmware-native-raw-grade-r10).  Battery r9
# is built from it.  The older phase-1-derived HH candidate is NOT a target.
REBASES = {
    "video-r10": (
        BUILD / "firmware-native-raw-grade-r10/zf-final-merged.eg.bin",
        "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a",
    ),
}

#: Text resolvers this lane may chain to.  0x401E7EBC is the reviewed phase-1
#: trampoline, 0x408E3000 is mega's text dispatcher and 0x408DEE00 is the
#: combined-runtime2 image's dispatcher (pinned baseline).
TEXT_FALLBACKS = (0x401E7EBC, 0x408E3000, 0x408DEE00)

SETUP_DESC = 0x0A028CD3B0
SETUP_ROWS = 0x43B38D90
SETUP_EVENTS = 0x43B395A8
SETUP_SUMMARY = 0x0A028F0878
SETUP_INSERT = 38
SETUP_COUNT = 47
SETUP_TOGGLE_DONOR = 15
SETUP_TOGGLE_TAB = 0x43B5BC08
SETUP_TOGGLE_TAB_BYTES = 0x6E0
SETUP_TOGGLE_TERMINATOR = 0x3DC
SETUP_TOGGLE_CALLBACKS = (0xA8, 0xC8, 0x168)
SETUP_ITEM = 0x5B00
TID = 0x60C0

# Property 0x06000E1C is bound to this value word by the 24-byte registry
# record at CARRIER_RECORD.  Record layout (resolved by 0x40FDBC88 from the
# property id): {u32 type, u32 size, u64 value_va, u64 aux}.  id 0x06 00 0E 1C
# -> group 0x0E, item 0x1C, group table 0x43DDD7C0 (stride 0x30, u16 base at
# +0x18 and u16 count at +0x1A), record array 0x43DC37C8 (stride 0x18).
# group 0x0E base 644 + item 0x1C -> index 672 -> record 0x43DC76C8.
#
# Carrier history (all superseded):
#   0x06000E5E @ 0x0A03E4E248 - aliases stock 0x07000E5E (prop_get 0x4058605C,
#     prop_set 0x40586A34): a live bank-7 video setting.  Rejected.
#   0x06000E62 @ 0x0A03E4E258 - inside the stock video mirror block
#     (items 0x5E..0x63, 18 id literals each).  Rejected.
#   0x06000E64 @ 0x0A03E4E260 - 6 id literals in the .data settings tables
#     (e.g. 0x0A029313A4).  Rejected.
# 0x0E1C has zero validated-layer references (no movz/movk -> prop_get/set),
# zero id literals under every Data Store bank and zero u16 tag fields, ROM
# default 0, group 0x0E flags 1 (serialised in main SNOR record 0x10).
#
# type 9 / size 4 is the plain u32 setting path, dispatched through the runtime
# type table 0x0A2BAE620; prop_set writes the word and appends to the property
# journal but does NOT flush, so battery_commit calls SNOR_SAVE explicitly.
CARRIER_ADDR = 0x0A03E4E110
CARRIER_PROPERTY = 0x06000E1C
CARRIER_RECORD = 0x43DC76C8
SNOR_SAVE = 0x40FD920C
#: Slots that stock code owns; the carrier must not be one of them.  Kept for
#: the ownership test (the bank alias and the mirror block are the two failure
#: modes this lane has already hit).
STOCK_OWNED_LOW16 = (0x0E5B, 0x0E5E, 0x0E62, 0x0E64, 0x040B)
#: Stock video mirror block in group 0x0E (audit B-1): items 0x5E..0x63.
VIDEO_MIRROR_ITEMS = range(0x5E, 0x64)

CARRIER_TYPE = 9
CARRIER_SIZE = 4

#: Battery percentage is firmware-owned.  ``zf-battery.wlm`` is only an optional
#: fallback for stock firmware; nothing in this path loads or calls a module.
WLM_NOTE = ("battery percentage is firmware-owned; zf-battery.wlm is an optional "
            "fallback only and is not referenced by the firmware path")

CATALOG_DESC = 0x0A028C6100
CATALOG_ROWS = 0x43A5AA5C
CATALOG_EVENTS = 0x43A5B2A0
CATALOG_COUNT = 48
CATALOG_INSERT = 40
CATALOG_ITEM = 0x5B01
MAP_COUNT_SITE = 0x42A20D30
MAP_POINTER_SITE = 0x42A20D60
MAP_REVERSE_SITE = 0x4058D89C
MAP_DONOR = 0x0A02849B52
MAP_COUNT = 53

ROW_SIZE = 44
# Keep the Setup and My Menu data above the full stills cave, including
# the capture twin stubs at stills offset 0x4000.
ROWS_VA = 0x408E9000
EVENTS_VA = ROWS_VA + 0x880
TAB_VA = ROWS_VA + 0xA00
CATALOG_ROWS_VA = ROWS_VA + 0x1100
CATALOG_EVENTS_VA = ROWS_VA + 0x1980
MAP_VA = ROWS_VA + 0x1B40
CODE_VA = ROWS_VA + 0x2000
COPY_END = ROWS_VA + 0x3000

# Window 2 layout.  This stage owns 0x408E9000..0x408EC000; the stills lane owns
# the 0x5000 below it (including its capture twins at 0x408E8000) and H/H+ owns
# 0x408EC000..0x408EE000.  Window 2 starts at 0x408D4000 in the v2 video (r10)
# layout, where the p45/hdr/fixpb lanes occupy 0x408D4000..0x408E0000.
WINDOW_STILLS = (0x408E4000, 0x408E9000)
WINDOW_BATTERY = (0x408E9000, 0x408EC000)
WINDOW_HH = (0x408EC000, 0x408EE000)

#: sha256 of the whole 0x3000-byte battery window as it exists in previously
#: built images.  A rebase replaces the previous lane's window wholesale, so the
#: bytes being replaced must be identified exactly; anything else is refused.
KNOWN_WINDOWS = {
    # The v2 video (r10) base: the whole window is free.
    hashlib.sha256(bytes(COPY_END - ROWS_VA)).hexdigest(): "empty",
    "f5864bcebf072feaf8231067c89755999bbda9b25d8cd96ddcc0b4ae6a7e65f1":
        "battery r7 (phase-1 derived mega image)",
    "23fdb262e6c75d9b9f79392d7d3089475328a02d7b6c33a02fcbcf966b184f08":
        "battery r8 isolated/integrated HUD",
    "500f2b2d082e9e8ec6e9949bd9ad1c715c96d64397110530cff6365692b8368f":
        "battery r8 on the phase-1 base",
}

STOCK_SYMBOLS = {
    "prop_get": 0x403F6118,
    "prop_set": 0x403F611C,
    "stock_setup_summary": 0x405A3D74,
    "row_text": 0x40514C00,
    "draw_toggle_summary": 0x4051C5A8,
    "redraw_selected_toggle": 0x4051C42C,
    "continue_compound": 0x40331AAC,
    "load_ascii_slot": 0x403FC878,
    "init_text": 0x403FB9A4,
    "bind_label": 0x404001F0,
    "draw_text": 0x403313C8,
    "destroy_text": 0x40331924,
    "memset": 0x4123D7C0,
    "snor_save": SNOR_SAVE,
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


@functools.lru_cache(maxsize=4)
def bank_constructions(image: bytes, low16: int):
    """Return ((va, bank), ...) for every ``movz #low16`` + ``movk #bank,lsl16``.

    The raw property resolver ignores the bank byte above group/item, so any
    bank alias of a slot shares the same RAM word.  A carrier with a stock
    construction in *any* bank is therefore not dormant.
    """
    hits = []
    for va in range(0x40160000, 0x41647000, 4):
        word, = struct.unpack("<I", mega.read(image, va, 4))
        if (word & 0x7F800000) not in (0x52800000, 0xD2800000):
            continue
        if ((word >> 5) & 0xFFFF) != low16:
            continue
        register = word & 31
        for step in range(1, 5):
            follow, = struct.unpack("<I", mega.read(image, va + 4 * step, 4))
            if (follow & 0x7F800000) != 0x72800000 or (follow & 31) != register:
                continue
            if ((follow >> 21) & 3) != 1:
                continue
            hits.append((va, (follow >> 5) & 0xFFFF))
            break
    return tuple(hits)


@functools.lru_cache(maxsize=4)
def id_literals(image: bytes, low16: int, banks=(0x0200, 0x0300, 0x0400, 0x0500, 0x0600, 0x0700)):
    """Return ((va, value), ...) for aligned u32 property-id literals.

    A literal ``0x0B00_item`` with the item in the low halfword and a Data Store
    bank in the high halfword is a property id used by data tables or by code
    that loads the constant.  Because the resolver ignores the bank, any such
    literal aliases the same slot.  Aligned u16 item fields next to a ``0x0100``
    record tag are *not* ids and are reported separately by
    :func:`u16_tag_refs`.
    """
    pattern = struct.pack("<H", low16)
    hits = []
    index = image.find(pattern)
    while index >= 0:
        if index % 2 == 0:
            if index % 4 == 0:
                offset = index
                value = low16 | (struct.unpack_from("<H", image, index + 2)[0] << 16)
            elif index >= 2:
                offset = index - 2
                value = low16 | (struct.unpack_from("<H", image, index - 2)[0] << 16)
            else:
                offset = None
            if offset is not None and (value >> 16) in banks:
                hits.append((offset + 0x40160000 if offset < 0x04777000
                             else 0x0A02808000 + (offset - 0x04777000), value))
        index = image.find(pattern, index + 1)
    return tuple(hits)


@functools.lru_cache(maxsize=4)
def u16_tag_refs(image: bytes, low16: int):
    """Return ((va, tag), ...) for aligned u16 item fields followed by 0x0100.

    These are 6-byte UI records ``{u16 tag, u16 value, u16 item}``; the item in
    that namespace is not a Data Store id and does not alias the slot.
    """
    pattern = struct.pack("<H", low16)
    hits = []
    index = image.find(pattern)
    while index >= 0:
        if index % 2 == 0 and index + 4 <= len(image):
            tag = struct.unpack_from("<H", image, index + 2)[0]
            if tag == 0x0100:
                offset = index
                hits.append((offset + 0x40160000 if offset < 0x04777000
                             else 0x0A02808000 + (offset - 0x04777000), tag))
        index = image.find(pattern, index + 1)
    return tuple(hits)


def _bl_target(va: int, word: int) -> int:
    delta = word & 0x03FFFFFF
    if delta & 0x02000000:
        delta -= 0x04000000
    return va + delta * 4


@functools.lru_cache(maxsize=4)
def validated_refs(image: bytes, low16: int, lookahead: int = 8):
    """Constructions that reach the validated property layer.

    ``bank_constructions`` finds every ``movz #low16`` + ``movk #bank`` pair,
    including constants that are not property ids.  The alias only matters when
    stock code feeds the value to ``prop_get``/``prop_set``, so require a
    ``bl`` to one of those entries within ``lookahead`` instructions.
    """
    entries = (0x403F6118, 0x403F611C, 0x410A1D54, 0x410A205C)
    hits = []
    for va, bank in bank_constructions(image, low16):
        for step in range(1, lookahead + 1):
            word, = struct.unpack("<I", mega.read(image, va + 4 * step, 4))
            if word & 0xFC000000 == 0x94000000 and _bl_target(va + 4 * step, word) in entries:
                hits.append((va, bank, va + 4 * step))
                break
    return tuple(hits)


def find_call(code: bytes, target: int):
    """VA of every ``bl target`` in the emitted cave code."""
    hits = []
    for offset in range(0, len(code) - 3, 4):
        word, = struct.unpack_from("<I", code, offset)
        if word & 0xFC000000 != 0x94000000:
            continue
        delta = word & 0x03FFFFFF
        if delta & 0x02000000:
            delta -= 0x04000000
        if CODE_VA + offset + delta * 4 == target:
            hits.append(CODE_VA + offset)
    return hits


def u32(value):
    return struct.pack("<I", value)


def u64(value):
    return struct.pack("<Q", value)


def insert(data, width, index, entry):
    cut = width * index
    return data[:cut] + entry + data[cut:]


def extend_page_desc(data, rows, events):
    result = bytearray(data)
    struct.pack_into("<QQ", result, 0x10, rows, events)
    count, = struct.unpack_from("<H", result, 0x20)
    struct.pack_into("<H", result, 0x20, count + 1)
    return bytes(result)


class Patch:
    def __init__(self, baseline):
        self.baseline = baseline
        self.image = bytearray(baseline)
        self.changes = []
        self.preserved = []

    def put(self, address, data, label, expected=None, accept=()):
        start = mega.off(address)
        end = start + len(data)
        if not 0 <= start < end <= len(self.image) - 2:
            raise ValueError(f"{label} is outside the EG")
        if any(start < change["offset"] + change["bytes"] and change["offset"] < end
               for change in self.changes):
            raise ValueError(f"{label} overlaps a previous edit")
        original = self.baseline[start:end]
        if original == data:
            # Already in this lane's form (a rebase onto an image that already
            # carries the lane).  Recorded, but no bytes change.
            self.preserved.append({"address": hex(address), "bytes": len(data),
                                   "label": label, "sha256": sha(original)})
            return
        allowed = [value for value in (expected, *accept) if value is not None]
        if allowed and original not in allowed:
            forms = ", ".join(value.hex() for value in allowed)
            raise ValueError(
                f"{label} preimage mismatch at {address:#x}: "
                f"found {original.hex()} expected one of [{forms}]")
        self.image[start:end] = data
        self.changes.append({
            "address": hex(address), "offset": start, "bytes": len(data), "label": label,
            "before_sha256": sha(original), "after_sha256": sha(data),
        })

    def staged(self, address, data, label, accept=None):
        if not ROWS_VA <= address < address + len(data) <= COPY_END:
            raise ValueError(f"{label} is outside the copied cave")
        self.put(address, data, label, accept=accept or ())

    def finish(self):
        self.image[-2:] = binascii.crc_hqx(memoryview(self.image)[:-2], 0).to_bytes(2, "big")
        if binascii.crc_hqx(self.image, 0):
            raise ValueError("EG CRC residue is nonzero")
        return bytes(self.image)


def decode_branch(image, address):
    """Decode a B instruction, refusing anything that is not one."""
    word, = struct.unpack("<I", mega.read(image, address, 4))
    if word & 0xFC000000 != 0x14000000:
        raise ValueError(f"no branch at {address:#x}: {word:#010x}")
    delta = word & 0x03FFFFFF
    if delta & 0x02000000:
        delta -= 0x04000000
    return address + delta * 4


def decode_endpoint(image, address):
    """Decode the two-word ``movz x8,#lo / movk x8,#hi,lsl16`` endpoint."""
    low, high = struct.unpack("<II", mega.read(image, address, 8))
    if (low & 0xFF800000) != 0xD2800000 or (low >> 21) & 3 or (low & 31) != 8:
        raise ValueError(f"copy endpoint at {address:#x} is not movz x8,#lo")
    if (high & 0xFF800000) != 0xF2800000 or ((high >> 21) & 3) != 1 or (high & 31) != 8:
        raise ValueError(f"copy endpoint at {address:#x} is not movk x8,#hi,lsl16")
    return ((low >> 5) & 0xFFFF) | (((high >> 5) & 0xFFFF) << 16)


def verify_window(baseline, allow=()):
    """Identify the bytes about to be replaced, and refuse unknown content."""
    window = mega.read(baseline, ROWS_VA, COPY_END - ROWS_VA)
    digest = sha(window)
    if digest in KNOWN_WINDOWS:
        return digest, KNOWN_WINDOWS[digest]
    if digest in allow:
        return digest, "caller-allowed"
    raise ValueError(
        f"battery window 0x{ROWS_VA:X}..0x{COPY_END:X} holds unknown content "
        f"{digest}; known windows: {sorted(KNOWN_WINDOWS)}")


def require_covered(baseline, endpoint):
    """Every occupied window must end at or below the boot-copy endpoint."""
    for name, (start, end) in (("stills", WINDOW_STILLS), ("battery", WINDOW_BATTERY),
                               ("H/H+", WINDOW_HH)):
        occupied = any(mega.read(baseline, start, end - start))
        if occupied and endpoint < end:
            raise ValueError(
                f"copy endpoint {endpoint:#x} does not cover the occupied {name} "
                f"window 0x{start:X}..0x{end:X}")
    if endpoint < COPY_END:
        raise ValueError(f"copy endpoint {endpoint:#x} does not cover this lane")


def derive_previous_text(baseline, code, symbols):
    """Read the fallback this lane must chain to.

    On a fresh base the resolver site points at a stock/mega dispatcher.  On an
    image that already carries this lane the site points at ``battery_text``
    itself, and the chain target lives in the stub's tail; reading the site
    again would make the stub branch to itself.
    """
    if symbols["battery_text"] != CODE_VA:
        raise ValueError("battery_text is no longer the first stub in the cave")
    target = decode_branch(baseline, 0x40338EE8)
    if target == symbols["battery_text"]:
        if mega.read(baseline, CODE_VA, 12) != code[:12]:
            raise ValueError("existing battery_text stub does not match this build")
        target = decode_branch(baseline, CODE_VA + 12)
        source = "existing stub tail"
    else:
        source = "resolver site"
    if target not in TEXT_FALLBACKS and not CODE_VA <= target < COPY_END:
        raise ValueError(f"text fallback {target:#x} ({source}) is not a known dispatcher")
    return target, source


def compile_native(work, previous_text, clang, prefix):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    common = [clang, "--target=aarch64-none-elf", "-ffreestanding", "-fno-pic"]
    include = ROOT / "modules/zf-battery/src"
    obj = work / "native.o"
    entry = work / "entry.o"
    elf = work / "native.elf"
    raw = work / "native.bin"
    subprocess.run([*common, "-std=c11", "-Os", "-Wall", "-Wextra", "-Werror",
                    "-fno-stack-protector", "-fno-unwind-tables", "-mstrict-align",
                    "-mgeneral-regs-only", "-I", str(include),
                    "-c", str(HERE / "native.c"), "-o", str(obj)], check=True)
    subprocess.run([*common, "-c", str(HERE / "entry.S"), "-o", str(entry)], check=True)
    script = work / "native.ld"
    script.write_text(f"""SECTIONS {{
    . = {CODE_VA:#x};
    .text : {{ *(.text .text.*) *(.rodata .rodata.*) }}
    .unexpected : {{ *(.data .data.* .bss .bss.* COMMON) }}
    ASSERT(SIZEOF(.unexpected) == 0, "unexpected writable storage")
    /DISCARD/ : {{ *(.comment .note* .eh_frame*) }}
}}
""")
    stock = {**STOCK_SYMBOLS, "previous_text": previous_text}
    subprocess.run([prefix + "ld", "--fatal-warnings", "-T", str(script),
                    *[f"--defsym={name}={va:#x}" for name, va in stock.items()],
                    "-o", str(elf), str(entry), str(obj)], check=True)
    subprocess.run([prefix + "objcopy", "-O", "binary", str(elf), str(raw)], check=True)
    lines = subprocess.check_output([prefix + "nm", "--defined-only", str(elf)], text=True)
    symbols = {name: int(value, 16)
               for value, _, name in (line.split() for line in lines.splitlines())}
    return raw.read_bytes(), symbols


def apply(baseline, lane, code, symbols, *, previous_text=None, previous_copy_end=None,
          window_accept=(), text_source=None):
    """Install the lane into ``baseline``.

    ``lane`` may be a pinned :data:`BASELINES` / :data:`REBASES` name or a free
    description when the caller supplied ``--base-eg``/``--expect-sha256``.  The
    "previous" values are derived from the image when they are not supplied, so
    the same code applies to a fresh base and to a composed base that already
    carries this lane.  Every site must be in one of its exact accepted forms;
    there are no optional or skipped checks.
    """
    for name, table in ((lane, BASELINES), (lane, REBASES)):
        if name in table:
            _, expected = table[name][0], table[name][1]
            if len(baseline) != mega.EG_SIZE or sha(baseline) != expected:
                raise ValueError(f"{lane} EG must match {expected}")
            break
    else:
        if len(baseline) != mega.EG_SIZE:
            raise ValueError("baseline EG has the wrong size")
    if binascii.crc_hqx(baseline, 0):
        raise ValueError("baseline EG CRC residue is nonzero")
    read = lambda addr, size: mega.read(baseline, addr, size)
    patch = Patch(baseline)

    window_sha, window_kind = verify_window(baseline, window_accept)

    # ---- the registry record that makes the carrier NVM-backed ------------
    record = read(CARRIER_RECORD, 24)
    kind, size, value, aux = struct.unpack("<IIQQ", record)
    if (kind, size, value) != (CARRIER_TYPE, CARRIER_SIZE, CARRIER_ADDR):
        raise ValueError(
            f"battery carrier registry record mismatch at {CARRIER_RECORD:#x}: "
            f"(type, size, value) = ({kind}, {size}, {value:#x})")

    # The slot must be dormant: no code may feed the same group/item (under any
    # bank, because the resolver ignores the bank byte) to prop_get/prop_set,
    # and no data table may carry it as a property id.
    low16 = CARRIER_PROPERTY & 0xFFFF
    collisions = validated_refs(baseline, low16)
    if collisions:
        raise ValueError(
            f"carrier {CARRIER_PROPERTY:#010x} is not dormant: stock reaches it via "
            + ", ".join(f"{va:#x}(bank {bank:#06x})" for va, bank, _ in collisions))
    literals = id_literals(baseline, low16)
    if literals:
        raise ValueError(
            f"carrier {CARRIER_PROPERTY:#010x} is not dormant: id literal(s) "
            + ", ".join(f"{va:#x}={value:#010x}" for va, value in literals))
    if low16 & 0xFF in VIDEO_MIRROR_ITEMS:
        raise ValueError("carrier is inside the stock video mirror block")

    # The commit must force the synchronous save; prop_set alone only writes
    # RAM and appends to the journal.
    save_sites = find_call(code, SNOR_SAVE)
    if len(save_sites) != 1:
        raise ValueError(
            f"commit must issue exactly one SNOR_SAVE (found {len(save_sites)})")

    if previous_text is None:
        previous_text, text_source = derive_previous_text(baseline, code, symbols)
    else:
        text_source = text_source or "caller"
    if previous_copy_end is None:
        previous_copy_end = decode_endpoint(baseline, mega.COPY_END_SITE)
    endpoint = max(COPY_END, previous_copy_end)
    require_covered(baseline, endpoint)

    # ---- the whole copied window is built in memory, then written once -----
    window = bytearray(COPY_END - ROWS_VA)
    rel = lambda address: address - ROWS_VA

    rows = read(SETUP_ROWS, SETUP_COUNT * ROW_SIZE)
    if rows[37 * ROW_SIZE:37 * ROW_SIZE + 4] != u32(0x361) or \
            rows[37 * ROW_SIZE + 0x18:37 * ROW_SIZE + 0x1C] != u32(0x3771):
        raise ValueError("Battery info donor mismatch")
    donor = bytearray(rows[SETUP_TOGGLE_DONOR * ROW_SIZE:(SETUP_TOGGLE_DONOR + 1) * ROW_SIZE])
    struct.pack_into("<III", donor, 0, TID, 0xFFFF, TID)
    struct.pack_into("<I", donor, 0x18, SETUP_ITEM)
    new_rows = insert(rows, ROW_SIZE, SETUP_INSERT, donor)
    events = read(SETUP_EVENTS, SETUP_COUNT * 8)
    if struct.unpack_from("<Q", events, SETUP_TOGGLE_DONOR * 8)[0] != SETUP_TOGGLE_TAB:
        raise ValueError("Setup switch donor event pointer mismatch")
    new_events = insert(events, 8, SETUP_INSERT, u64(TAB_VA))
    tab = bytearray(read(SETUP_TOGGLE_TAB, SETUP_TOGGLE_TAB_BYTES))
    # Unhandled events scan through the 32-byte terminator record.
    if tab[-32:] != struct.pack("<4Q", SETUP_TOGGLE_TERMINATOR, 0, 0, 0x6C6):
        raise ValueError("Setup switch donor event table has no expected terminator")
    # Keep the donor's condition-only 0x2C8 record intact.
    for offset in SETUP_TOGGLE_CALLBACKS:
        if tab[offset:offset + 8] != u64(0x4051C630):
            raise ValueError("Setup switch donor callback mismatch")
        struct.pack_into("<Q", tab, offset, symbols["battery_commit"])

    catalog = read(CATALOG_ROWS, CATALOG_COUNT * ROW_SIZE)
    cat_row = bytearray(catalog[(CATALOG_INSERT - 1) * ROW_SIZE:CATALOG_INSERT * ROW_SIZE])
    if struct.unpack_from("<I", cat_row, 0x18)[0] != 0x3C6D:
        raise ValueError("My Menu Battery info catalog donor mismatch")
    struct.pack_into("<III", cat_row, 0, TID, 0xFFFF, TID)
    struct.pack_into("<I", cat_row, 0x18, CATALOG_ITEM)
    new_catalog = insert(catalog, ROW_SIZE, CATALOG_INSERT, cat_row)
    catalog_events = read(CATALOG_EVENTS, CATALOG_COUNT * 8)
    donor_event = catalog_events[CATALOG_INSERT * 8:(CATALOG_INSERT + 1) * 8]
    new_catalog_events = insert(catalog_events, 8, CATALOG_INSERT, donor_event)

    # The persisted shortcut encodes bucket 5 and its ordinal. Append only;
    # renumbering stock ordinals would silently change saved shortcuts.
    mapping = read(MAP_DONOR, MAP_COUNT * 10)
    mapping += struct.pack("<5H", SETUP_ITEM, CATALOG_ITEM, 0x2A0, 0x2A0, 1)

    for data, address, label in ((new_rows, ROWS_VA, "48 Setup rows"),
                                 (new_events, EVENTS_VA, "48 Setup event pointers"),
                                 (tab, TAB_VA, "Setup switch event table"),
                                 (new_catalog, CATALOG_ROWS_VA, "My Menu Add items > Setup rows"),
                                 (new_catalog_events, CATALOG_EVENTS_VA,
                                  "My Menu Add items > Setup event pointers"),
                                 (mapping, MAP_VA, "My Menu Setup dispatch mapping"),
                                 (code, CODE_VA, "Native battery callbacks and text")):
        start = rel(address)
        if start < 0 or start + len(data) > len(window):
            raise ValueError(f"{label} does not fit the battery window")
        if any(window[start:start + len(data)]):
            raise ValueError(f"{label} overlaps another cave slot")
        window[start:start + len(data)] = data

    patch.staged(ROWS_VA, bytes(window), "battery window (rows/events/tables/code/map)",
                 accept=(mega.read(baseline, ROWS_VA, len(window)),))

    # ---- descriptors and hooks --------------------------------------------
    stock_setup = read(SETUP_DESC + 0x10, 0x12)
    if stock_setup != struct.pack("<QQH", SETUP_ROWS, SETUP_EVENTS, SETUP_COUNT):
        raise ValueError("Setup descriptor preimage mismatch")
    patch.put(SETUP_DESC + 0x10, struct.pack("<QQH", ROWS_VA, EVENTS_VA, SETUP_COUNT + 1),
              "Setup descriptor",
              expected=struct.pack("<QQH", SETUP_ROWS, SETUP_EVENTS, SETUP_COUNT),
              accept=(struct.pack("<QQH", ROWS_VA, EVENTS_VA, SETUP_COUNT + 1),))
    patch.put(SETUP_SUMMARY, u64(symbols["battery_setup_summary"]),
              "Setup summary callback", expected=u64(STOCK_SYMBOLS["stock_setup_summary"]),
              accept=(u64(symbols["battery_setup_summary"]),))

    patch.put(CATALOG_DESC + 0x10,
              struct.pack("<QQH", CATALOG_ROWS_VA, CATALOG_EVENTS_VA, CATALOG_COUNT + 1),
              "My Menu Add items > Setup descriptor",
              expected=struct.pack("<QQH", CATALOG_ROWS, CATALOG_EVENTS, CATALOG_COUNT),
              accept=(struct.pack("<QQH", CATALOG_ROWS_VA, CATALOG_EVENTS_VA,
                                  CATALOG_COUNT + 1),))

    patch.put(MAP_COUNT_SITE, u32(MAP_COUNT + 1), "My Menu Setup bucket count",
              expected=u32(MAP_COUNT), accept=(u32(MAP_COUNT + 1),))
    patch.put(MAP_POINTER_SITE, u64(MAP_VA), "My Menu forward Setup mapping",
              expected=u64(MAP_DONOR), accept=(u64(MAP_VA),))
    reverse = mega.mov64(9, MAP_VA) + u32(0xF2C00009)
    patch.put(MAP_REVERSE_SITE, reverse, "My Menu reverse Setup mapping",
              expected=bytes.fromhex("496a93d28950a0f24901c0f2"),
              accept=(reverse,))

    patch.put(mega.COPY_END_SITE, mega.mov64(8, endpoint), "Copy Window 2 endpoint",
              expected=mega.mov64(8, previous_copy_end),
              accept=(mega.mov64(8, endpoint),))
    patch.put(0x40338EE8, mega.encode_b(0x40338EE8, symbols["battery_text"]),
              "Battery text before the existing resolver",
              expected=mega.encode_b(0x40338EE8, previous_text),
              accept=(mega.encode_b(0x40338EE8, symbols["battery_text"]),))
    patch.put(0x40331AA8, mega.encode_b(0x40331AA8, symbols["battery_compound_render"]),
              "Battery compound renderer", expected=u32(0xD10303FF),
              accept=(mega.encode_b(0x40331AA8, symbols["battery_compound_render"]),))

    details = {
        "previous_text": previous_text,
        "previous_text_source": text_source,
        "previous_copy_end": previous_copy_end,
        "copy_end": endpoint,
        "window_sha256": window_sha,
        "window_identity": window_kind,
        "carrier_aux": aux,
        "save_call_site": save_sites[0],
        "carrier_dormant": True,
        "carrier_refs": tuple((f"{va:#x}", f"{bank:#06x}") for va, bank, _ in collisions),
        "carrier_literals": tuple((f"{va:#x}", f"{value:#010x}") for va, value in literals),
    }
    return patch.finish(), patch.changes, patch.preserved, details


def build(args):
    if args.lane in BASELINES:
        lane_path, _, _, _ = BASELINES[args.lane]
    elif args.lane in REBASES:
        lane_path = REBASES[args.lane][0]
    else:
        lane_path = None
    base_path = args.base_eg or args.baseline or lane_path
    if base_path is None:
        raise ValueError(f"unknown lane {args.lane!r}; supply --base-eg and --expect-sha256")
    if not base_path.is_file():
        raise ValueError(f"baseline EG does not exist: {base_path}")
    if args.out.exists():
        raise ValueError(f"output already exists: {args.out}")
    baseline = base_path.read_bytes()
    if args.expect_sha256 and sha(baseline) != args.expect_sha256:
        raise ValueError(
            f"baseline {base_path} sha256 {sha(baseline)} != --expect-sha256 "
            f"{args.expect_sha256}")
    with tempfile.TemporaryDirectory(prefix="zf-c301-battery-") as directory:
        # The text fallback lives inside the image when the lane is already
        # present, so compile once to learn the stub bytes, derive the real
        # fallback, then link again with it.  Only the displacement word differs.
        probe, probe_symbols = compile_native(Path(directory) / "probe", 0x401E7EBC,
                                              args.clang, args.binutils_prefix)
        previous_text, source = derive_previous_text(baseline, probe, probe_symbols)
        code, symbols = compile_native(Path(directory) / "final", previous_text,
                                       args.clang, args.binutils_prefix)
        image, changes, preserved, details = apply(
            baseline, args.lane, code, symbols, previous_text=previous_text,
            text_source=source, window_accept=tuple(args.allow_window_sha256))
    args.out.mkdir(parents=True)
    eg_path = args.out / f"zf-c301-{args.lane}-battery.eg.bin"
    eg_path.write_bytes(image)
    receipt = {
        "lane": args.lane,
        "baseline": {"path": str(base_path), "sha256": sha(baseline)},
        "eg": {"path": str(eg_path), "sha256": sha(image), "bytes": len(image)},
        "crc16_residue": 0,
        "rebase": {
            "previous_text": hex(details["previous_text"]),
            "previous_text_source": details["previous_text_source"],
            "previous_copy_end": hex(details["previous_copy_end"]),
            "copy_end": hex(details["copy_end"]),
            "window_sha256": details["window_sha256"],
            "window_identity": details["window_identity"],
            "windows": {
                "stills": [hex(WINDOW_STILLS[0]), hex(WINDOW_STILLS[1])],
                "battery": [hex(WINDOW_BATTERY[0]), hex(WINDOW_BATTERY[1])],
                "hh": [hex(WINDOW_HH[0]), hex(WINDOW_HH[1])],
            },
        },
        "carrier": {
            "property": f"{CARRIER_PROPERTY:#010x}",
            "value_va": hex(CARRIER_ADDR),
            "registry_record_va": hex(CARRIER_RECORD),
            "registry_record": "u32 type, u32 size, u64 value_va, u64 aux",
            "type": CARRIER_TYPE,
            "size": CARRIER_SIZE,
            "aux": hex(details["carrier_aux"]),
            "dormant": details["carrier_dormant"],
            "alias_check": {
                "rule": "resolver ignores bits[16:31]; group/item must be unowned "
                        "in every bank and absent from id literals",
                "validated_refs": list(details["carrier_refs"]),
                "id_literals": list(details["carrier_literals"]),
                "rejected": {
                    "0x06000e5e": "stock 0x07000e5e prop_get/prop_set",
                    "0x06000e62": "stock video mirror block items 0x5e..0x63",
                    "0x06000e64": "id literals in the .data settings tables",
                },
            },
        },
        "snor_save": {
            "entry": hex(SNOR_SAVE),
            "call_site": hex(details["save_call_site"]),
            "why": "prop_set writes RAM + property journal only; SNOR_SAVE "
                   "0x40FD920C is the synchronous save the other v2 carriers use",
        },
        "hud_percent_source": {"va": "0x0A03C96F44", "kind": "BatteryCheckService.percent"},
        "wlm_dependency": WLM_NOTE,
        "symbols": {name: hex(va) for name, va in symbols.items() if name.startswith("battery_")},
        "changes": changes,
        "preserved": preserved,
    }
    if not args.eg_only:
        sys.path.insert(0, str(REPACK))
        import zf_c301_repack

        paths = mega.DEFAULT_PACKAGE_INPUTS
        package = zf_c301_repack.repack(paths["package"], paths["body"], eg_path,
                                       paths["k8"], paths["stream"], args.out / "package")
        receipt["package"] = {field: package[field] for field in ("status", "outputs", "checks")}
    (args.out / "battery-build.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", help="pinned lane/rebase name, or a free label with --base-eg")
    parser.add_argument("out", type=Path)
    parser.add_argument("--baseline", type=Path, help="pinned-input override (legacy name)")
    parser.add_argument("--base-eg", type=Path,
                        help="explicit base EG; every patch site is still fully checked")
    parser.add_argument("--expect-sha256",
                        help="required exact sha256 of the base EG")
    parser.add_argument("--allow-window-sha256", action="append", default=[],
                        help="accept this exact previous battery-window sha256 "
                             "(repeatable; the default is the known-window registry)")
    parser.add_argument("--clang", default=shutil.which("clang") or "clang")
    parser.add_argument("--binutils-prefix", default="aarch64-elf-")
    parser.add_argument("--eg-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build(args), indent=2))


if __name__ == "__main__":
    main()
