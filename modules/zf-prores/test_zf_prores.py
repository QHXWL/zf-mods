#!/usr/bin/env python3
"""Host unit & binary verification tests for standalone zf-prores.wlm (Slice 1)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import unittest
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

import generate_payload as gp

MOD_DIR = Path(__file__).resolve().parent
ZF_BANNED = set("$&'<=?@\\^_`jq{|}~")


class TestZfProRes(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        eg_env = os.environ.get("ZF_EG_PATH")
        cls.eg = Path(eg_env).read_bytes() if eg_env and Path(eg_env).exists() else None
        cls.cave_bytes, cls.offs = gp.build_cave(cls.eg)
        cls.patches = gp.build_all_text_patches(cls.offs)

    def test_cave_bounds_and_stock_zero(self) -> None:
        self.assertEqual(gp.CAVE_VA, 0x41294000)
        self.assertLessEqual(len(self.cave_bytes), gp.CAVE_MAX_BYTES)
        self.assertEqual(len(self.cave_bytes) % 16, 0)
        if self.eg is not None:
            sl = self.eg[gp.CAVE_VA - gp.BASE : gp.CAVE_VA + gp.CAVE_MAX_BYTES - gp.BASE]
            self.assertFalse(any(sl), "Slice 1 cave must be 100% zero in stock EG")

    def test_all_19_text_preimages_and_bounds(self) -> None:
        self.assertEqual(len(self.patches), 19)
        seen_vas = set()
        for name, va, orig_w, new_w in self.patches:
            self.assertNotIn(va, seen_vas, f"Duplicate patch VA {va:#x}")
            seen_vas.add(va)
            self.assertTrue(0x40200000 <= va < 0x41647000, f"{name} outside DRAM .text")
            self.assertEqual(va & 3, 0)
            self.assertNotEqual(orig_w, new_w)
            if self.eg is not None:
                got = struct.unpack_from("<I", self.eg, va - gp.BASE)[0]
                self.assertEqual(got, orig_w, f"{name} @ {va:#x} preimage mismatch")

    def test_trampolines_disasm_and_anchor_hold(self) -> None:
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        fs_unhides = [p for p in self.patches if p[0].startswith(("UNHIDE_UHD_", "UNHIDE_FHD_"))]
        self.assertEqual(len(fs_unhides), 9)
        for name, va, orig_w, new_w in fs_unhides:
            self.assertEqual(orig_w >> 26, 0x25, f"{name} @ {va:#x} must be BL")
            self.assertEqual(new_w, gp.NOP_INSN, f"{name} @ {va:#x} must be NOP")

        type_code = self.cave_bytes[self.offs["type"] : self.offs["type"] + 10 * 4]
        insns = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(type_code, gp.CAVE_VA + self.offs["type"])]
        self.assertEqual(len(insns), 10)
        self.assertTrue(any("str w9, [x10, #0x14]" in s for s in insns))
        self.assertTrue(any("dc cvau, x10" in s for s in insns))
        self.assertTrue(any("dsb ish" in s for s in insns))
        self.assertTrue(insns[-1].startswith("b #0x40d21fdc"))

        parser_code = self.cave_bytes[self.offs["parser"] : self.offs["parser"] + 18 * 4]
        p_insns = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(parser_code, gp.CAVE_VA + self.offs["parser"])]
        self.assertEqual(len(p_insns), 18)
        self.assertTrue(any("dc cvau, x11" in s for s in p_insns))
        self.assertTrue(any("dsb ish" in s for s in p_insns))

        tpl_code = self.cave_bytes[self.offs["tpl"] : self.offs["tpl"] + 5 * 4]
        tpl_insns = list(md.disasm(tpl_code, gp.CAVE_VA + self.offs["tpl"]))
        self.assertEqual(len(tpl_insns), 5)
        self.assertIn(f"#0x{gp.CAVE_VA + gp.OFF_LATCHED_GRADE:x}", tpl_insns[0].op_str)

        txt_code = self.cave_bytes[self.offs["text"] : self.offs["text"] + 21 * 4]
        txt_insns = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(txt_code, gp.CAVE_VA + self.offs["text"])]
        self.assertEqual(len(txt_insns), 21)
        self.assertTrue(any("br x9" in s for s in txt_insns))
        self.assertTrue(txt_insns[-1].startswith("b #0x40338eec"))

    def test_rate_tables_and_stsd_templates(self) -> None:
        scaled = gp.build_scaled_rate_tables()
        self.assertEqual(len(scaled), 3)
        for idx, exp_mib in enumerate((655, 454, 200)):
            bps = struct.unpack_from("<Q", scaled[idx], 5 * 24 + 0x10)[0]
            self.assertEqual(bps // gp.MIBIT, exp_mib)

        tpls = gp.build_stsd_templates()
        for t, fcc, name in zip(tpls, gp.FOURCCS[1:], gp.ENCODER_NAMES[1:]):
            self.assertEqual(t[4:8], fcc)
            self.assertEqual(t[0x30:0x32], b"\x00\x01")
            self.assertEqual(t[0x32], len(name))
            self.assertEqual(t[0x33 : 0x33 + len(name)], name)

    def test_zf_font_and_fenestra_ui_compliance(self) -> None:
        src = (MOD_DIR / "module.c").read_text(encoding="utf-8")
        self.assertIn("c.abi = FX_PLATFORM_ABI;", src)
        self.assertIn("c.bytes = (uint32_t)sizeof(c);", src)
        self.assertIn("FxUiInfo info;", src)
        ui_strs = re.findall(r'ZF_UI_STR\s*\(\s*"([^"]*)"\s*\)', src)
        self.assertGreaterEqual(len(ui_strs), 10)
        for s in ui_strs:
            bad = [c for c in s if c in ZF_BANNED or ord(c) < 0x20 or ord(c) > 0x7E]
            self.assertEqual(bad, [], f"ZF_FONT banned chars in {s!r}: {bad}")

        bdir = os.environ.get("ZF_BUILD_DIR")
        if bdir and (Path(bdir) / "zf-prores.wlm").exists() and (Path(bdir) / "module.json").exists():
            wlm_path = Path(bdir) / "zf-prores.wlm"
            meta = json.loads((Path(bdir) / "module.json").read_text(encoding="utf-8"))
            audit = meta["suite_audit"]
            self.assertEqual(audit["status"], "PASS")
            self.assertEqual(audit["relocations"], 0)
            self.assertEqual(meta["preflight"]["entry_abi"], 1)
            self.assertFalse(meta["simd"])
            self.assertEqual(hashlib.sha256(wlm_path.read_bytes()).hexdigest(), audit["wlm_sha256"])


if __name__ == "__main__":
    unittest.main()
