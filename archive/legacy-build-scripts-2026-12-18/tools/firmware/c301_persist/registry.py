#!/usr/bin/env python3
"""Data Store registry model, verified against the stock resolver.

Resolver 0x40FDBC88 (get) / 0x40FDC4B8 (set) decode a property id as
``group = (prop >> 8) & 0xFF`` (``ubfx w9, w8, #8, #8``), ``item = prop & 0xFF``;
the upper 16 bits (bank) are ignored by the raw resolver and are validated
only by the higher prop_set layer (0x410A205C).  Group table
``0x43DDD7C0`` stride 0x30: +0x00 length, +0x08 RAM base, +0x10 ROM-defaults
image (file VA), +0x18 u16 descriptor base, +0x1A u16 item count,
+0x1C class, +0x28 flags (bit0 = in main SNOR record 0x10, bit1 = separate
SNOR record).  Descriptor table ``0x43DC37C8`` stride 0x18:
{+0x00 u32 type, +0x04 u32 size, +0x08 u64 RAM ptr, +0x10 u64 aux/range}.
Type dispatch tables: get ``0x0A2BAE620``, set ``0x0A2BAE710`` (type <= 9).
"""
from __future__ import annotations

import struct
from pathlib import Path

XIP_BASE = 0x40160000
DATA_DELTA = 0x9FE091000  # 0x0A02808000 - 0x04777000
GROUP_TABLE_VA = 0x43DDD7C0
GROUP_STRIDE = 0x30
DESC_TABLE_VA = 0x43DC37C8
DESC_STRIDE = 0x18
CODE_SEARCH_END_OFF = 0x3200000  # file offset limit for code scans


def file_offset(va: int) -> int:
    if va >= 0x0A02808000:
        return va - DATA_DELTA
    return va - XIP_BASE


class EGImage:
    def __init__(self, path=None, data: bytes | None = None, name: str = ""):
        self.path = Path(path) if path else None
        self.name = name or (str(path) if path else "<memory>")
        self.data = data if data is not None else self.path.read_bytes()

    def read(self, va: int, size: int) -> bytes:
        off = file_offset(va)
        if off < 0 or off + size > len(self.data):
            raise ValueError(f"{va:#x}+{size:#x} outside {self.name}")
        return self.data[off:off + size]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.read(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.read(va, 8))[0]

    def group(self, index: int) -> dict:
        raw = self.read(GROUP_TABLE_VA + index * GROUP_STRIDE, GROUP_STRIDE)
        u = lambda fmt, o: struct.unpack_from(fmt, raw, o)[0]  # noqa: E731
        return {
            "index": index, "length": u("<I", 0x00), "ram": u("<Q", 0x08),
            "rom": u("<Q", 0x10), "desc_base": u("<H", 0x18),
            "count": u("<H", 0x1A), "cls": u("<I", 0x1C),
            "aux20": u("<Q", 0x20), "flags28": u("<I", 0x28),
            "raw": raw.hex(),
        }

    def describe(self, prop: int) -> dict:
        gi = (prop >> 8) & 0xFF
        item = prop & 0xFF
        g = self.group(gi)
        out = {"prop": prop, "group": gi, "item": item, "group_rec": g,
               "registered": False}
        if not g["length"] or item >= g["count"]:
            return out
        idx = g["desc_base"] + item
        va = DESC_TABLE_VA + idx * DESC_STRIDE
        raw = self.read(va, DESC_STRIDE)
        typ, size, ptr, aux = struct.unpack("<IIQQ", raw)
        rom_word = None
        if g["rom"] and g["ram"] <= ptr < g["ram"] + g["length"]:
            rom_word = self.u32(g["rom"] + (ptr - g["ram"]))
        out.update({
            "registered": True, "desc_index": idx, "desc_va": va,
            "type": typ, "size": size, "ptr": ptr, "aux": aux,
            "rom_word": rom_word, "desc_raw": raw.hex(),
        })
        return out

    def all_descriptors(self):
        for gi in range(0x73):
            g = self.group(gi)
            if not g["length"]:
                continue
            for item in range(g["count"]):
                idx = g["desc_base"] + item
                raw = self.read(DESC_TABLE_VA + idx * DESC_STRIDE, DESC_STRIDE)
                typ, size, ptr, aux = struct.unpack("<IIQQ", raw)
                yield gi, item, typ, size, ptr, aux

    def ptr_owners(self, ptr: int) -> list:
        return [(gi, item) for gi, item, _t, _s, p, _a in self.all_descriptors()
                if p == ptr]

    def group_flag_census(self) -> dict:
        census: dict[int, list[int]] = {}
        for gi in range(0x73):
            g = self.group(gi)
            if g["length"]:
                census.setdefault(g["flags28"], []).append(gi)
        return census

    def literal_hits(self, value: int, bits: int = 64, limit_off=None) -> list:
        """File VAs of a little-endian literal of *value* (u64 pool / u32)."""
        needle = value.to_bytes(bits // 8, "little")
        end = CODE_SEARCH_END_OFF if limit_off is None else limit_off
        hits, start = [], 0
        while True:
            i = self.data.find(needle, start, min(end, len(self.data)))
            if i < 0:
                return hits
            hits.append(XIP_BASE + i)
            start = i + 1

    def movz_hits(self, imm16: int, limit_off=None) -> list:
        """Code VAs of ``movz xN, #imm16`` (custom DSID/RAM construction)."""
        end = CODE_SEARCH_END_OFF if limit_off is None else limit_off
        hits = []
        for rd in range(31):
            needle = struct.pack("<I", 0xD2800000 | (imm16 << 5) | rd)
            start = 0
            while True:
                i = self.data.find(needle, start, min(end, len(self.data)))
                if i < 0:
                    break
                hits.append(XIP_BASE + i)
                start = i + 1
        return sorted(hits)

    def dsid_constructions(self, low16: int, limit_off=None) -> list:
        """Sites constructing ``bank<<16 | low16`` via movz+movk (w or x).

        Returns [{va, reg64, bank, bl_targets}] -- the dormancy scan:
        a candidate carrier slot is only dormant if no stock site
        constructs ANY bank alias of its low16 and passes it to a
        property getter/setter (raw resolver ignores bank bits, so
        aliases share the slot).
        """
        end = CODE_SEARCH_END_OFF if limit_off is None else limit_off
        out = []
        for base, is64 in ((0x52800000, False), (0xD2800000, True)):
            for rd in range(31):
                needle = struct.pack("<I", base | (low16 << 5) | rd)
                start = 0
                while True:
                    i = self.data.find(needle, start, min(end, len(self.data)))
                    if i < 0:
                        break
                    va = XIP_BASE + i
                    bank = None
                    for k in (1, 2, 3):
                        if i + 4 * k + 4 > len(self.data):
                            break
                        w2 = struct.unpack_from("<I", self.data, i + 4 * k)[0]
                        if (w2 & 0xFF800000) in (0x72800000, 0xF2800000) \
                                and ((w2 >> 21) & 3) == 1 and (w2 & 31) == rd:
                            bank = (w2 >> 5) & 0xFFFF
                            break
                    calls = []
                    for k in range(12):
                        if i + 4 * k + 4 > len(self.data):
                            break
                        w = struct.unpack_from("<I", self.data, i + 4 * k)[0]
                        if w >> 26 == 0b100101:
                            imm = w & 0x03FFFFFF
                            if imm & 0x02000000:
                                imm -= 0x04000000
                            calls.append(va + 4 * k + imm * 4)
                    out.append({"va": va, "reg64": is64, "reg": rd,
                                "bank": bank, "bl_targets": calls})
                    start = i + 1
        return sorted(out, key=lambda r: r["va"])

    def branch_targets_in(self, lo_va: int, hi_va: int) -> dict:
        """B/BL targets of aligned instructions in [lo_va, hi_va).

        Returns {target: [site, ...]}.  Window-restricted on purpose:
        scanning the whole EG in Python is needlessly slow.
        """
        out: dict[int, list[int]] = {}
        off = file_offset(lo_va)
        for va in range(lo_va, hi_va, 4):
            w = struct.unpack_from("<I", self.data, off)[0]
            off += 4
            if w >> 26 in (0b000101, 0b100101):
                imm = w & 0x03FFFFFF
                if imm & 0x02000000:
                    imm -= 0x04000000
                out.setdefault(va + imm * 4, []).append(va)
        return out

    def bl_target(self, va: int) -> int:
        w = self.u32(va)
        imm = w & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        return va + imm * 4
