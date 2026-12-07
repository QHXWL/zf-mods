#!/usr/bin/env python3
"""Host unit & binary verification suite for standalone unified zf-log.wlm (Slice 4)."""
from __future__ import annotations

import json
import os
import re
import struct
import unittest
import zlib
from pathlib import Path

MOD_DIR = Path(__file__).resolve().parent
VA_BASE = 0x40160000
DATA_OFF = 0x04777000
DATA_VMA = 0x0A02808000

CAVE_VA = 0x412BE000
CAVE_BYTES = 0xA000
CLONE_M1_OFF = 0x1B00
TABLES_OFF = 0x2D00
VA_TABLES_OFF = 0x4300
META_OFF = 0x4600
ICONS_OFF = 0x4900

ZF_BANNED_ASCII = set("$&'<=?@\\^_`jq{|}~")


def parse_payload_blob(hdr_text: str) -> bytes:
    m = re.search(r"zf_log_payload\[[^\]]*\]\s*=\s*\{(.*?)\};", hdr_text, re.S)
    assert m is not None
    return bytes(int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]{2}", m.group(1)))


class TestZfLogModule(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        eg_env = os.environ.get("ZF_EG_PATH")
        cls.eg = Path(eg_env).read_bytes() if eg_env and Path(eg_env).exists() else None
        cls.hdr_text = (MOD_DIR / "zf_log_payload.h").read_text(encoding="utf-8")
        cls.mod_text = (MOD_DIR / "module.c").read_text(encoding="utf-8")
        cls.blob = parse_payload_blob(cls.hdr_text)

    def test_cave_fits_slice4_and_zero_static_clone_slots(self) -> None:
        self.assertLessEqual(len(self.blob), CAVE_BYTES)
        # Verify static payload stores ZERO Nikon .text bytes in CLONE_M1..TABLES_OFF
        self.assertEqual(self.blob[CLONE_M1_OFF:TABLES_OFF], bytes(TABLES_OFF - CLONE_M1_OFF))
        if self.eg is not None:
            sl = self.eg[CAVE_VA - VA_BASE : CAVE_VA + CAVE_BYTES - VA_BASE]
            self.assertFalse(any(sl), "Slice 4 cave not zero in stock EG")

    def test_calibrated_isp_tables_and_m1(self) -> None:
        t = self.blob[TABLES_OFF : TABLES_OFF + 0x1500]
        self.assertEqual(zlib.crc32(t[0x0000:0x0000 + 458]) & 0xFFFFFFFF, 0x78D9D6D8)
        self.assertEqual(zlib.crc32(t[0x0600:0x0600 + 458]) & 0xFFFFFFFF, 0xC9009D75)
        self.assertEqual(zlib.crc32(t[0x0C00:0x0C00 + 458]) & 0xFFFFFFFF, 0x9938C5AE)
        self.assertEqual(zlib.crc32(t[0x0E00:0x0E00 + 458]) & 0xFFFFFFFF, 0x17DB5F31)
        exp_m2 = (109, 366, 37, -59, -197, 256, 256, -233, -23)
        self.assertEqual(struct.unpack_from("<9h", t, 0x1000), exp_m2)
        self.assertEqual(struct.unpack_from("<9h", t, 0x1020), exp_m2)
        m1_slog3 = struct.unpack_from("<9h", t, 0x1040)
        m1_l3g10 = struct.unpack_from("<9h", t, 0x1060)
        self.assertEqual(m1_slog3, (1000, 202, -179, 3, 1159, -138, 29, -110, 1106))
        self.assertEqual(m1_l3g10, (811, 399, -186, -7, 1168, -137, 48, 165, 811))
        self.assertEqual([sum(m1_l3g10[i:i + 3]) for i in (0, 3, 6)], [1024, 1024, 1024])
        self.assertEqual(zlib.crc32(t[0x1100:0x1100 + 384]) & 0xFFFFFFFF, 0xA649B8AC)
        self.assertEqual(zlib.crc32(t[0x1300:0x1300 + 384]) & 0xFFFFFFFF, 0xA649B8AC)

    def test_unified_view_assist_tables(self) -> None:
        va = self.blob[VA_TABLES_OFF : VA_TABLES_OFF + 0x300]
        zr_m3 = (1637, -486, -127, -109, 1455, -322, -73, -404, 1501)
        self.assertEqual(struct.unpack_from("<9h", va, 0x30 + 2), zr_m3)
        self.assertEqual(struct.unpack_from("<9h", va, 0x48 + 2), zr_m3)
        self.assertEqual(zlib.crc32(va[0x80:0x100]) & 0xFFFFFFFF, 0xD7559F67)
        self.assertEqual(zlib.crc32(va[0x100:0x180]) & 0xFFFFFFFF, 0x83D9A68B)
        self.assertEqual(zlib.crc32(va[0x180:0x200]) & 0xFFFFFFFF, 0xDD782D9D)
        self.assertEqual(zlib.crc32(va[0x200:0x280]) & 0xFFFFFFFF, 0xDD782D9D)
        ptrs = struct.unpack_from("<16Q", va, 0x280)
        self.assertEqual(ptrs[0], CAVE_VA + VA_TABLES_OFF + 0x00)
        self.assertEqual(ptrs[4], CAVE_VA + VA_TABLES_OFF + 0x30)
        self.assertEqual(ptrs[8], CAVE_VA + VA_TABLES_OFF + 0x80)
        self.assertEqual(ptrs[12], CAVE_VA + VA_TABLES_OFF + 0x180)

    def test_cross_codec_hooks_and_ordering(self) -> None:
        text_hooks = [
            (int(va, 16), int(orig, 16), int(new, 16))
            for va, orig, new in re.findall(
                r"\{\s*(0x4[01][0-9a-fA-F]{6})u,\s*(0x[0-9a-fA-F]{8})u,\s*(0x[0-9a-fA-F]{8})u\s*\}",
                self.hdr_text,
            )
        ]
        self.assertEqual(len(text_hooks), 28)
        if self.eg is not None:
            for va, orig, _ in text_hooks:
                got = struct.unpack_from("<I", self.eg, va - VA_BASE)[0]
                self.assertEqual(got, orig, f"Preimage mismatch @ 0x{va:08X}")
        vas = [h[0] for h in text_hooks]
        self.assertIn(0x40D0C0AC, vas)
        self.assertIn(0x40D1C8F4, vas)
        self.assertEqual(vas[-1], 0x404264B0)

        data_hooks = [
            (int(vma, 16), int(orig, 16), int(new, 16))
            for vma, orig, new in re.findall(
                r"\{\s*UINT64_C\((0x0a02[0-9a-fA-F]{6})\),\s*UINT64_C\((0x[0-9a-fA-F]+)\),\s*UINT64_C\((0x[0-9a-fA-F]+)\)\s*\}",
                self.hdr_text,
            )
        ]
        self.assertEqual(len(data_hooks), 6)
        if self.eg is not None:
            for vma, orig, _ in data_hooks:
                got = struct.unpack_from("<Q", self.eg, DATA_OFF + (vma - DATA_VMA))[0]
                self.assertEqual(got, orig, f".data preimage mismatch @ 0x{vma:010X}")

    def test_qt_meta_and_g3_icons(self) -> None:
        meta = self.blob[META_OFF : ICONS_OFF]
        p_slog3, l_slog3, p_l3g10, l_l3g10 = struct.unpack_from("<4Q", meta, 0)
        s_off = p_slog3 - (CAVE_VA + META_OFF)
        r_off = p_l3g10 - (CAVE_VA + META_OFF)
        slog3_atom = meta[s_off : s_off + l_slog3]
        l3g10_atom = meta[r_off : r_off + l_l3g10]
        self.assertIn(b"com.apple.proapps.customcolor", slog3_atom)
        self.assertIn(b"com.sony.s-log3-cine", slog3_atom)
        self.assertNotIn(b"customcolor", l3g10_atom)
        self.assertIn(b"NIKON Z f", l3g10_atom)

        icons = self.blob[ICONS_OFF:]
        for idx in range(4):
            kind, pad, length, png_va = struct.unpack_from("<HHIQ", icons, idx * 16)
            self.assertEqual(kind, 0x0100)
            self.assertEqual(pad, 0)
            self.assertGreater(length, 80)
            off = png_va - (CAVE_VA + ICONS_OFF)
            self.assertEqual(icons[off : off + 8], b"\x89PNG\r\n\x1a\n")

    def test_zf_font_strings_and_baked_eg_guard(self) -> None:
        ui_strs = re.findall(r'ZF_UI_STR\s*\(\s*"((?:\\.|[^"\\])*)"\s*\)', self.mod_text)
        self.assertGreaterEqual(len(ui_strs), 15)
        for s in ui_strs:
            for ch in s:
                self.assertNotIn(ch, ZF_BANNED_ASCII, f"Banned ZF_FONT glyph {ch!r} in {s!r}")
        gen_text = (MOD_DIR / "generate_payload.py").read_text(encoding="utf-8")
        for row_hex in ("0x2f77u", "0x2f7au", "0x3004u", "0x3002u"):
            self.assertIn(f"stock_find_row({row_hex}", gen_text)
        if self.eg is not None:
            self.assertEqual(struct.unpack_from("<I", self.eg, 0x43E9E2CC - VA_BASE)[0], 2)

        bdir = os.environ.get("ZF_BUILD_DIR")
        if bdir and (Path(bdir) / "zf-log.wlm").exists() and (Path(bdir) / "module.json").exists():
            report = json.loads((Path(bdir) / "module.json").read_text(encoding="utf-8"))
            audit = report["suite_audit"]
            self.assertEqual(audit["status"], "PASS")
            self.assertEqual(audit["module_id"], "zf-log")
            self.assertEqual(audit["relocations"], 0)


if __name__ == "__main__":
    unittest.main()
