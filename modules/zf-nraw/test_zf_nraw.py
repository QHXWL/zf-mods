#!/usr/bin/env python3
"""test_zf_nraw.py — Binary, preimage, clean-room asset, budget & font verification for zf-nraw.wlm."""
from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import unittest
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

HERE = Path(__file__).resolve().parent
SUITE_DIR = HERE.parent
COMMON_DIR = SUITE_DIR / "common"

EG_BASE = 0x40160000
DD = 0x9BDF31000
CAVE_VA = 0x4129F000
CAVE_MAX = 0x1F000
IMBS_POOL_4F_BYTES = 7_762_432

ZF_BANNED_ASCII = set("$&'<=?@\\^_`jq{|}~")
FP_REG_RE = re.compile(r"\b([vqdsb]\d{1,2}|h\d{1,2}|fpcr|fpsr)\b")


def rd(fw: bytes, va: int, n: int) -> bytes:
    lma = va - DD if va >= 0xA00000000 else va
    off = lma - EG_BASE
    return fw[off : off + n]


def rd_u32(fw: bytes, va: int) -> int:
    return struct.unpack("<I", rd(fw, va, 4))[0]


def frame_bytes_from_bpp(w: int, h: int, bpp: float) -> int:
    raw = int(w * h * bpp / 8.0)
    return ((raw + 511) // 512) * 512


def parse_cave_bin_from_header(hdr_text: str) -> bytes:
    m = re.search(r"zf_nraw_cave_bin\[[^\]]*\]\s*__attribute__\(\(aligned\(16\)\)\)\s*=\s*\{(.*?)\};", hdr_text, re.S)
    assert m is not None
    return bytes(int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]{2}", m.group(1)))


class TestZfNrawModule(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        eg_env = os.environ.get("ZF_EG_PATH")
        cls.fw = Path(eg_env).read_bytes() if eg_env and Path(eg_env).exists() else None
        cls.receipt = json.loads((HERE / "zf_nraw_payload.receipt.json").read_text(encoding="utf-8"))
        cls.payload_h = (HERE / "zf_nraw_payload.h").read_text(encoding="utf-8")
        cls.cave_bin = parse_cave_bin_from_header(cls.payload_h)
        cls.syms = {k: int(v, 16) for k, v in cls.receipt["symbols"].items()}

    def test_01_slice3_bounds_and_disjoint(self) -> None:
        self.assertEqual(int(self.receipt["cave_va"], 16), CAVE_VA)
        self.assertLessEqual(len(self.cave_bin), CAVE_MAX)
        self.assertLessEqual(self.receipt["cave_pages"], 31)
        if self.fw is not None:
            stock_slice = self.fw[CAVE_VA - EG_BASE : CAVE_VA + CAVE_MAX - EG_BASE]
            self.assertEqual(stock_slice, bytes(CAVE_MAX))
        other_slices = [
            (0x4128C000, 0x41290000),
            (0x41290000, 0x41294000),
            (0x41294000, 0x41297000),
            (0x41297000, 0x4129F000),
            (0x412BE000, 0x412C8000),
            (0x412C8000, 0x412CC000),
        ]
        s3_lo, s3_hi = CAVE_VA, CAVE_VA + CAVE_MAX
        for lo, hi in other_slices:
            self.assertTrue(s3_hi <= lo or s3_lo >= hi, f"Overlap with {lo:#x}..{hi:#x}")

    def test_02_zero_fp_simd_in_el1_cave(self) -> None:
        code_lo = self.syms["zf_nraw_el1_init"]
        code_hi = self.syms["cave_quality_rows"]
        code = self.cave_bin[code_lo - CAVE_VA : code_hi - CAVE_VA]
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        count = 0
        for ins in md.disasm(code, code_lo):
            count += 1
            self.assertIsNone(FP_REG_RE.search(ins.op_str.lower()))
            self.assertFalse(ins.mnemonic.lower().startswith(("fmov", "fadd", "fsub", "fmul", "fdiv", "fcvt", "scvtf", "ucvtf")))
        self.assertGreater(count, 400)

    def test_03_all_text_and_bchain_preimages_and_zero_common_overlap(self) -> None:
        common_vas: set[int] = set()
        for fn in ("zf_vidhub_code.h", "zf_raw_og_payload.h"):
            txt = (COMMON_DIR / fn).read_text(encoding="utf-8")
            for m in re.finditer(r"\{\s*(0x4[01][0-9a-fA-F]{6})u,", txt):
                common_vas.add(int(m.group(1), 16))
        common_vas -= {0x40338EE8, 0x40338A1C, 0x40338AEC}

        seen: set[int] = set()
        for p in self.receipt["text_patches"]:
            va = int(p["va"], 16)
            stock = int(p["stock"], 16)
            self.assertNotIn(va, seen, f"Duplicate patch VA {va:#x}")
            seen.add(va)
            self.assertNotIn(va, common_vas, f"Overlap with common/ at {va:#x}")
            self.assertTrue(0x40200000 <= va < 0x41647000, f"VA {va:#x} outside DRAM .text")
            if self.fw is not None:
                self.assertEqual(rd_u32(self.fw, va), stock, f"Preimage mismatch @ {va:#x} ({p['desc']})")
        self.assertEqual(len(seen), 65)

    def test_04_all_72_pngs_valid_and_exact_dimensions(self) -> None:
        descs_off = self.syms["nraw_icon_descs"] - CAVE_VA
        expected_wh = [
            *[(72, 36)] * 6,
            *[(64, 32)] * 6,
            *[(68, 36)] * 6,
        ] * 4
        for idx in range(72):
            kind, ln, va = struct.unpack_from("<IIQ", self.cave_bin, descs_off + idx * 16)
            self.assertEqual(kind, 0x100)
            self.assertGreater(ln, 100)
            off = va - CAVE_VA
            png = self.cave_bin[off : off + ln]
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertTrue(png.endswith(b"IEND\xaeB`\x82"))
            w, h = struct.unpack_from(">II", png, 16)
            self.assertEqual((w, h), expected_wh[idx])

    def test_05_all_29_lang_labels_valid_utf16le_and_zero_vendor_help(self) -> None:
        idx_off = self.syms["nraw_text_idx"] - CAVE_VA
        for lang in range(29):
            for slot in range(25):
                tid = 0x6000 + slot
                va, blen = struct.unpack_from("<II", self.cave_bin, idx_off + (lang * 25 + slot) * 8)
                if tid in (0x6007, 0x6008, 0x6014, 0x6015):
                    self.assertEqual((va, blen), (0, 0), f"Slot {tid:#x} must be empty passthrough")
                    continue
                self.assertGreater(va, CAVE_VA)
                self.assertGreater(blen, 0)
                self.assertEqual(blen % 2, 0)
                off = va - CAVE_VA
                s = self.cave_bin[off : off + blen].decode("utf-16le")
                nul = self.cave_bin[off + blen : off + blen + 2]
                self.assertEqual(nul, b"\x00\x00")
                self.assertTrue(len(s) > 0)

        def get_en(tid: int) -> str:
            va, blen = struct.unpack_from("<II", self.cave_bin, idx_off + (1 * 25 + (tid - 0x6000)) * 8)
            return self.cave_bin[va - CAVE_VA : va - CAVE_VA + blen].decode("utf-16le")

        self.assertIn("N-RAW", get_en(0x6006))
        self.assertIn("6048", get_en(0x6009))
        self.assertIn("4032", get_en(0x6009))
        self.assertIn("6048", get_en(0x6016))
        self.assertIn("3402", get_en(0x6016))
        self.assertIn("4032", get_en(0x600C))
        self.assertIn("2688", get_en(0x600C))
        self.assertEqual(get_en(0x600F), "Video quality (N-RAW)")
        self.assertEqual(get_en(0x6010), "High quality")
        self.assertEqual(get_en(0x6012), "Fine")
        self.assertEqual(get_en(0x6011), "Normal")
        self.assertEqual(get_en(0x6013), "Basic")

    def test_06_imenu_tile_slots_and_imbs_pool_4f_budget(self) -> None:
        off = self.syms["nraw_imenu_tile_slots"] - CAVE_VA
        slots = list(self.cave_bin[off : off + 30])
        self.assertEqual(len(set(slots)), 30)
        ft5_slots = {0x0F, 0x11, 0x13, 0x15, 0x17, 0x1D, 0x1F, 0x21, 0x2D, 0x30}
        self.assertEqual(set(slots) & ft5_slots, set())

        self.assertGreater(frame_bytes_from_bpp(6060, 4040, 3.0) + 0x400, IMBS_POOL_4F_BYTES)
        for bpp in (2.5, 2.0, 1.5, 1.0):
            self.assertLess(frame_bytes_from_bpp(6060, 4040, bpp) + 0x400, IMBS_POOL_4F_BYTES)
        for bpp in (3.0, 2.0, 1.5, 1.0):
            self.assertLess(frame_bytes_from_bpp(6060, 3410, bpp) + 0x400, IMBS_POOL_4F_BYTES)

    def test_07_static_block_restore_slots_zero_initialized(self) -> None:
        bk_off = self.syms["nraw_block_ops"] - CAVE_VA
        blocks = 0
        while True:
            _dst, _on_off, off_off, ln, _ = struct.unpack_from("<QIIII", self.cave_bin, bk_off)
            if ln == 0:
                break
            off_bytes = self.cave_bin[off_off : off_off + ln]
            self.assertEqual(off_bytes, bytes(ln), "blk_*_off must be zero-initialized in static payload")
            blocks += 1
            bk_off += 24
        self.assertEqual(blocks, 7)

    def test_08_zf_font_and_wlm_compliance(self) -> None:
        src = (HERE / "module.c").read_text(encoding="utf-8")
        self.assertIn('"core.translation"', src)
        self.assertIn("c.abi = FX_PLATFORM_ABI;", src)
        self.assertIn("c.bytes = (uint32_t)sizeof(c);", src)
        self.assertIn("FxUiInfo info;", src)
        self.assertIn("g.cave_uploaded = 1u;", src)
        strings = re.findall(r'ZF_UI_STR\s*\(\s*"([^"]*)"\s*\)', src)
        self.assertGreaterEqual(len(strings), 10)
        for s in strings:
            self.assertEqual(set(s) & ZF_BANNED_ASCII, set())

        bdir = os.environ.get("ZF_BUILD_DIR")
        if bdir and (Path(bdir) / "zf-nraw.wlm").exists() and (Path(bdir) / "module.json").exists():
            mod_json = json.loads((Path(bdir) / "module.json").read_text(encoding="utf-8"))
            wlm_bytes = (Path(bdir) / "zf-nraw.wlm").read_bytes()
            m = mod_json["modules"][0]
            self.assertEqual(m["id"], "zf-nraw")
            self.assertEqual(m["bytes"], len(wlm_bytes))
            self.assertEqual(m["sha256"], hashlib.sha256(wlm_bytes).hexdigest())
            self.assertEqual(mod_json["preflight"]["relocations"], 0)


if __name__ == "__main__":
    unittest.main()
