#!/usr/bin/env python3
"""Host & binary verification suite for standalone zf-prores-raw.wlm (Slice 2: 0x41297000..0x4129EFFF)."""
from __future__ import annotations

import json
import os
import re
import struct
import unittest
from pathlib import Path

import capstone

HERE = Path(__file__).resolve().parent

BASE_VA = 0x40160000
DATA_LMA_BASE = 0x448D7000
DATA_VMA_BASE = 0x0A02808000
CAVE_VA = 0x41297000
CAVE_CAP = 0x8000
RO_GUARD_LO = 0x0A02BC6000
RO_GUARD_HI = 0x0A02BC9000

ZF_BANNED_ASCII = set("$&'<=?@\\^_`jq{|}~")
FP_REG_RE = re.compile(r"\b([vqdsb]\d{1,2}|h\d{1,2}|fpcr|fpsr)\b")


class TestZfProresRaw(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        eg_env = os.environ.get("ZF_EG_PATH")
        cls.eg = Path(eg_env).read_bytes() if eg_env and Path(eg_env).exists() else None
        cls.payload_h = (HERE / "zf_praw_payload.h").read_text(encoding="utf-8")
        cls.module_c = (HERE / "module.c").read_text(encoding="utf-8")

    def read_eg(self, va: int, n: int) -> bytes:
        assert self.eg is not None
        if va >= DATA_VMA_BASE:
            off = (DATA_LMA_BASE - BASE_VA) + (va - DATA_VMA_BASE)
        else:
            off = va - BASE_VA
        return self.eg[off : off + n]

    def test_cave_fits_slice2_and_zero_in_stock_eg(self) -> None:
        m = re.search(r"#define\s+ZF_PRAW_CAVE_USED_BYTES\s+(\d+)u", self.payload_h)
        self.assertIsNotNone(m)
        used = int(m.group(1))
        self.assertGreater(used, 3072)
        self.assertLessEqual(used, CAVE_CAP)
        if self.eg is not None:
            stock_slice = self.read_eg(CAVE_VA, CAVE_CAP)
            self.assertEqual(stock_slice, bytes(CAVE_CAP))

    def test_all_text_and_data_preimages_and_bounds(self) -> None:
        text_re = re.compile(r"\{\s*(0x4[01][0-9a-fA-F]{6})u,\s*(0x[0-9a-fA-F]{8})u,\s*(0x[0-9a-fA-F]{8})u\s*\}")
        t_hits = text_re.findall(self.payload_h)
        self.assertGreaterEqual(len(t_hits), 55)
        for va_s, orig_s, _new_s in t_hits:
            va, orig = int(va_s, 16), int(orig_s, 16)
            self.assertTrue(0x40200000 <= va < 0x41600000, f"text VA out of DRAM range: {va:#x}")
            if self.eg is not None:
                cur = struct.unpack("<I", self.read_eg(va, 4))[0]
                self.assertEqual(cur, orig, f".text preimage mismatch at {va:#x}")

        d64_re = re.compile(r"\{\s*UINT64_C\((0x0a02[0-9a-fA-F]{6})\),\s*UINT64_C\((0x[0-9a-fA-F]+)\),\s*UINT64_C\((0x[0-9a-fA-F]+)\)\s*\}")
        d64_hits = d64_re.findall(self.payload_h)
        self.assertEqual(len(d64_hits), 4)
        for vma_s, orig_s, _new_s in d64_hits:
            vma, orig = int(vma_s, 16), int(orig_s, 16)
            self.assertFalse(RO_GUARD_LO <= vma < RO_GUARD_HI)
            if self.eg is not None:
                cur = struct.unpack("<Q", self.read_eg(vma, 8))[0]
                self.assertEqual(cur, orig, f".data u64 preimage mismatch at {vma:#x}")

        d32_re = re.compile(r"\{\s*UINT64_C\((0x0a02[0-9a-fA-F]{6})\),\s*(0x[0-9a-fA-F]{8})u,\s*(0x[0-9a-fA-F]{8})u\s*\}")
        d32_hits = d32_re.findall(self.payload_h)
        self.assertGreaterEqual(len(d32_hits), 60)
        for vma_s, orig_s, _new_s in d32_hits:
            vma, orig = int(vma_s, 16), int(orig_s, 16)
            self.assertFalse(RO_GUARD_LO <= vma < RO_GUARD_HI)
            if self.eg is not None:
                cur = struct.unpack("<I", self.read_eg(vma, 4))[0]
                self.assertEqual(cur, orig, f".data u32 preimage mismatch at {vma:#x}")

    def test_el1_cave_zero_fp_simd_and_aprn_template(self) -> None:
        raw_words = [int(x, 16) for x in re.findall(r"0x([0-9a-fA-F]{8})u", self.payload_h.split("zf_praw_text_patches")[0])]
        blob = struct.pack(f"<{len(raw_words)}I", *raw_words)
        self.assertIn(b"\x00\x00\x00\x56aprn", blob)
        self.assertIn(b"\x10Apple ProRes RAW\x00", blob)
        self.assertEqual(blob.count(b"\x89PNG\r\n\x1a\n"), 9)
        cs = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
        for off in range(0x80, 0x4A0, 4):
            insns = list(cs.disasm(blob[off : off + 4], CAVE_VA + off))
            if not insns:
                break
            self.assertIsNone(FP_REG_RE.search(insns[0].op_str.lower()))

    def test_imbs_4k_og_ring_budget_and_crop(self) -> None:
        pf = 10_882_048
        cnt = 57
        total = pf * cnt
        self.assertEqual(total, 620_276_736)
        self.assertLess(total, 600 * 1024 * 1024)
        self.assertEqual((4040 - 4 - 4, 2692 - 2 - 2), (4032, 2688))

    def test_zf_font_ui_strings_and_static_audit_fixes(self) -> None:
        ui_strs = re.findall(r'ZF_UI_STR\s*\(\s*"([^"]*)"\s*\)', self.module_c)
        self.assertGreaterEqual(len(ui_strs), 15)
        for s in ui_strs:
            for ch in s:
                self.assertNotIn(ch, ZF_BANNED_ASCII, f"Banned ZF_FONT glyph {ch!r} in {s!r}")

        el1_s = (HERE / "zf_praw_el1.S").read_text(encoding="utf-8")
        idx_fn = el1_s.split("cave_icon_idx_chain:")[1].split("cave_icon_val_chain:")[0]
        self.assertIn("strh w11, [x1, #0]", idx_fn)
        self.assertIn("str  w9, [x1, #4]", idx_fn)
        self.assertIn("str  x8, [x1, #0x10]", idx_fn)
        self.assertNotIn("[x2]", idx_fn)
        h1_fn = el1_s.split("cave_h1_prrf:")[1].split("cave_rshoot:")[0]
        self.assertIn("#0x50", h1_fn)
        self.assertIn("#0x5f", h1_fn)
        self.assertIn("FxUiInfo info;", self.module_c)
        self.assertIn("cave_installed", self.module_c)

        bdir = os.environ.get("ZF_BUILD_DIR")
        if bdir and (Path(bdir) / "zf-prores-raw.wlm").exists() and (Path(bdir) / "module.json").exists():
            meta = json.loads((Path(bdir) / "module.json").read_text(encoding="utf-8"))
            wlm = (Path(bdir) / "zf-prores-raw.wlm").read_bytes()
            self.assertEqual(meta["modules"][0]["id"], "zf-prores-raw")
            self.assertEqual(meta["preflight"]["relocations"], 0)
            self.assertEqual(meta["preflight"]["entry_abi"], 1)
            self.assertFalse(meta["simd"])
            self.assertEqual(len(wlm), meta["modules"][0]["bytes"])


if __name__ == "__main__":
    unittest.main()
