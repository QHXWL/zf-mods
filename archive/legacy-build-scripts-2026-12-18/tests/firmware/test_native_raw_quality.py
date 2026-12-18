#!/usr/bin/env python3
"""Directed native ProRes RAW quality, persistence, encoder and badge tests."""
import hashlib
import json
import os
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FWQ = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-final-merged-20261204/tools/fwq")
sys.path[:0] = [os.environ.get("ZF_C301_INTERPRETER_DIR", str(FWQ)), str(ROOT / "tools/firmware/c301_video")]

B = 0x40160000
RET = 0xDEAD0000
FT_SLOT, WORD, MOVIE_WORK = 0xA03E4DFE4, 0xA03E4E134, 0xA03308BF0
GRADE, RAW, TIER = 0xA02BC5FE5, 0xA02BC5FE7, 0xA02BC5FE4
SNOR_SAVE = 0x40FD920C
BOOT_REFRESH, REINIT_APPLY = 0x40FDD178, 0x40FDD268
OG_BOOT, OG_REINIT = 0x401EA530, 0x401EA550
FIND_ROW, SET_HIDDEN = 0x403B8358, 0x403BAE00
HIDE_LIST, PROP_GET = 0x403BAFF0, 0x403F6118
PNG_TABLE = 0x4311B9B0
COUNT_PTR, CATALOG_PTR, INDIRECT_PTR = 0xA02822678, 0xA0304F5E0, 0xA0304F5E8
EG_ENV = "ZF_C301_TEST_EG"


def ram_word(address, value, size=4):
    return {address + i: (value >> (8 * i)) & 0xFF for i in range(size)}


def crc8(payload):
    crc = 0
    for i in range(2):
        crc ^= (payload >> (8 * i)) & 0xFF
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 0x80 else 0)) & 0xFF
    return crc


def make_word(payload, byte0=1):
    return byte0 | payload << 8 | crc8(payload) << 24


def decode(word):
    if not word >> 8:
        return 0, (0, 0, 0, 0, 0, 0)
    payload = (word >> 8) & 0xFFFF
    valid = (payload & 0xE000) in (0xA000, 0xC000) and (word >> 24) == crc8(payload)
    valid &= (payload >> 2) & 7 < 5 and (payload >> 8) & 3 < 3
    fields = (payload & 3, (payload >> 2) & 7, (payload >> 5) & 7,
              (payload >> 8) & 3, (payload >> 10) & 3, (payload >> 12) & 1)
    return (1 if valid else -1), fields


class CarrierModelTests(unittest.TestCase):
    def test_raw_encoding_preserves_every_existing_field(self):
        for byte0 in (0, 1):
            for prores in range(4):
                for nraw in range(4):
                    for raw in range(2):
                        payload = 0xC000 | prores | 4 << 2 | 3 << 5 | 2 << 8 | nraw << 10 | raw << 12
                        word = make_word(payload, byte0)
                        status, fields = decode(word)
                        self.assertEqual(status, 1)
                        self.assertEqual(fields, (prores, 4, 3, 2, nraw, raw))
                        self.assertEqual(word & 0xFF, byte0)
                        self.assertEqual(payload & 0xE000, 0xC000)
                        self.assertEqual((payload >> 12) & 1, raw)

    def test_crc_and_marker_rejection(self):
        word = make_word(0xD123)
        self.assertEqual(decode(word)[0], 1)
        self.assertEqual(decode(word ^ 1 << 24)[0], -1)
        self.assertEqual(decode(word ^ 0x2000)[0], -1)


@unittest.skipUnless(os.environ.get(EG_ENV), f"set {EG_ENV} to the freshly built EG")
class NativeRawImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global T
        import cpu as T

        cls.path = Path(os.environ[EG_ENV])
        cls.img = cls.path.read_bytes()
        cls.receipt = json.loads((cls.path.parent / "build_final.receipt.json").read_text())
        if hashlib.sha256(cls.img).hexdigest() != cls.receipt["eg"]["sha256"]:
            raise ValueError("native RAW test image does not match its build receipt")
        cls.sym = {k: int(v, 16) for k, v in cls.receipt["symbols"].items() if isinstance(v, str) and v.startswith("0x")}

    def call(self, entry, regs, ram, stubs=None, stops=(), max_calls=64):
        stubs = {} if stubs is None else stubs
        cpu = T.Cpu(self.img, regs, ram)
        cpu.x[30] = RET
        pc, calls = entry, []
        for _ in range(max_calls):
            pc = cpu.run(pc, set(stubs) | set(stops) | {RET}, max_steps=6000, keep_lr=True)
            if pc == RET or pc in stops:
                return cpu, calls, pc
            calls.append(pc)
            stubs[pc](cpu)
            pc = cpu.x[30]
        self.fail("too many calls")

    def text(self, cpu, ptr, length):
        return bytes(cpu.rb(ptr + i) for i in range(length)).decode("utf-16le")

    def descriptor(self, icon_id):
        return struct.unpack_from("<IIIIQ", self.img, PNG_TABLE - B + 24 * icon_id)

    def pairs(self, symbol):
        at = self.sym[symbol]
        out = []
        while True:
            plain, starred = struct.unpack_from("<HH", self.img, at - B)
            if not plain and not starred:
                return out
            out.append((plain, starred))
            at += 4

    def test_01_native_quality_labels_and_title(self):
        for lang in list(range(29)) + [29, 200]:
            for tid, expected in ((0x6010, "ProRes RAW HQ"), (0x6012, "ProRes RAW Standard"),
                                  (0x6011, ""), (0x6013, "")):
                out = 0xA0E000000
                cpu, _, pc = self.call(self.sym["qm_text_entry"], {"x0": lang, "x1": tid, "x2": out, "x3": out + 8},
                                       ram_word(FT_SLOT, 5, 1))
                ptr, length = cpu.rd(out, 8), cpu.rd(out + 8, 4)
                self.assertEqual(pc, RET)
                self.assertEqual(self.text(cpu, ptr, length), expected, (lang, tid))
            out = 0xA0E000000
            cpu, _, _ = self.call(self.sym["qm_text_entry"], {"x0": lang, "x1": 0x600F, "x2": out, "x3": out + 8},
                                  ram_word(FT_SLOT, 5, 1))
            title = self.text(cpu, cpu.rd(out, 8), cpu.rd(out + 8, 4))
            self.assertIn("ProRes RAW", title)

    def test_02_visibility_cursor_and_unused_row_restore(self):
        for ft in range(9):
            seen = []
            stubs = {HIDE_LIST: lambda c: None, PROP_GET: lambda c, ft=ft: c.setreg("x0", ft),
                     FIND_ROW: lambda c: c.setreg("x0", 7), SET_HIDDEN: lambda c: seen.append(c.x[2] & 0xFFFFFFFF)}
            regs = {"x19": 0xA0D000000, "sp": 0xA0F000000, "x0": 0xA0D000000}
            cpu, _, _ = self.call(0x401E9A90, regs, {}, stubs)
            self.assertEqual(seen, [int(ft not in (4, 5, 6))], ft)
            self.assertEqual(cpu.sp, 0xA0F000000)
        for ft in (4, 5, 6):
            for grade in range(4):
                rows, hidden = [], []
                def find(c):
                    rows.append(c.x[1] & 0xFFFFFFFF)
                    c.setreg("x0", 2 if len(rows) == 1 else 3)
                stubs = {FIND_ROW: find, SET_HIDDEN: lambda c: hidden.append(c.x[2] & 0xFFFFFFFF)}
                regs = {"x0": 1, "x19": 0xA0D000000, "x21": 0x1122, "x22": 0x3344, "sp": 0xA0F000000}
                ram = {**ram_word(FT_SLOT, ft, 1), GRADE: grade, RAW: grade & 1, TIER: 1}
                cpu, _, pc = self.call(self.sym["qm_cursor"], regs, ram, stubs, stops={self.sym["cave_tier_cursor"]})
                self.assertEqual(rows, [0x3032, 0x33B3])
                self.assertEqual(hidden, [int(ft == 5), int(ft == 5)])
                self.assertEqual((cpu.x[21], cpu.x[22], cpu.sp), (0x1122, 0x3344, 0xA0F000000))
                if ft == 4:
                    self.assertEqual(cpu.x[20], (0x3031, 0x33AE, 0x3032, 0x33B3)[grade])
                elif ft == 5:
                    self.assertEqual(cpu.x[20], 0x33AE if grade & 1 else 0x3031)
                else:
                    self.assertEqual(pc, self.sym["cave_tier_cursor"])

    def test_03_raw_commit_recording_refusal_and_field_preservation(self):
        payloads = [0, 0xC000, 0xC001 | 2 << 2 | 3 << 5 | 2 << 8 | 2 << 10,
                    0xD003 | 1 << 2 | 5 << 5 | 1 << 8 | 1 << 10]
        words = [0, 1] + [make_word(p) for p in payloads[1:]] + [0x12345601, make_word(0xC000) ^ 1 << 24, make_word(0xC000, 2)]
        for word in words:
            for selected in (0, 1):
                for recording in (0, 1):
                    row = 0xA0C000000
                    iid = 0x33AE if selected else 0x3031
                    saves = []
                    ram = {**ram_word(WORD, word), **ram_word(MOVIE_WORK, recording), **ram_word(FT_SLOT, 5, 1),
                           **ram_word(row + 0x18, iid), RAW: 1 - selected, GRADE: 2, TIER: 3}
                    regs = {f"x{i}": 0x3000 + i for i in range(19, 30)}
                    regs.update(x8=row, sp=0xA0F000000)
                    cpu, _, _ = self.call(self.sym["qm_commit"], regs, ram,
                                          {SNOR_SAVE: lambda c: saves.append(1)})
                    new_word = cpu.rd(WORD, 4)
                    old_status, old_fields = decode(word)
                    if recording:
                        self.assertEqual((new_word, cpu.rb(RAW), saves), (word, 1 - selected, []))
                        continue
                    self.assertEqual(cpu.rb(RAW), selected)
                    if old_status < 0 or (word & 0xFF) > 1:
                        self.assertEqual((new_word, saves), (word, []))
                        continue
                    if not word >> 8 and selected == 0:
                        self.assertEqual((new_word, saves), (word, []))
                        continue
                    new_status, new_fields = decode(new_word)
                    self.assertEqual(new_status, 1)
                    self.assertEqual(new_fields[5], selected)
                    self.assertEqual(new_fields[:5], old_fields[:5] if old_status == 1 else (0, 0, 0, 0, 0))
                    self.assertEqual(new_word & 0xFF, word & 0xFF)
                    self.assertEqual(saves, [1] if new_word != word else [])
                    self.assertTrue(all(cpu.x[i] == regs[f"x{i}"] for i in range(19, 30)))
                    self.assertEqual(cpu.sp, 0xA0F000000)

    def test_04_reboot_hydrate_and_malformed_records(self):
        words = [0, 1, 0x12345601, make_word(0xC000) ^ 1 << 24]
        for prores in range(4):
            for nraw in range(4):
                for raw in range(2):
                    words.append(make_word(0xC000 | prores | nraw << 10 | raw << 12))
        for entry, callee in ((OG_BOOT, BOOT_REFRESH), (OG_REINIT, REINIT_APPLY)):
            for word in words:
                status, fields = decode(word)
                ram = {**ram_word(WORD, word), GRADE: 9, RAW: 9, TIER: 9}
                cpu, calls, _ = self.call(entry, {"sp": 0xA0F000000}, ram,
                                          {callee: lambda c: c.setreg("x0", 0x55)})
                self.assertEqual(calls, [callee])
                self.assertEqual(cpu.rd(WORD, 4), word)
                self.assertEqual(cpu.rb(GRADE), fields[0] if status == 1 else 0)
                self.assertEqual(cpu.rb(TIER), fields[4] if status == 1 else 0)
                self.assertEqual(cpu.rb(RAW), fields[5] if status == 1 else 1)
                self.assertEqual(cpu.x[0] & 0xFFFFFFFF, 0x55)

    def test_05_encoder_type_template_and_remaining_time_match(self):
        stock_rate = self.img[0x429B4A00 - B:0x429B4A00 - B + 24 * 20]
        for grade, encoder_type, fourcc in ((0, 4, b"aprh"), (1, 5, b"aprn")):
            cpu, _, pc = self.call(self.sym["cave_rtype"], {}, {RAW: grade}, stops={self.sym["RET_TYPE"]})
            self.assertEqual(pc, self.sym["RET_TYPE"])
            self.assertEqual(cpu.x[9] & 0xFFFFFFFF, encoder_type)
            cpu, _, pc = self.call(self.sym["cave_rtpl"], {}, {RAW: grade}, stops={self.sym["RET_TPL"]})
            self.assertEqual(pc, self.sym["RET_TPL"])
            self.assertEqual(self.img[cpu.x[1] - B:cpu.x[1] - B + 8][4:8], fourcc)
            cpu, _, pc = self.call(self.sym["cave_rrate"], {}, {RAW: grade}, stops={self.sym["RET_RATE"]})
            self.assertEqual(pc, self.sym["RET_RATE"])
            table = self.img[cpu.x[10] - B:cpu.x[10] - B + 24 * 20]
            for row in range(20):
                old_bps = struct.unpack_from("<Q", stock_rate, row * 24 + 16)[0]
                new_bps = struct.unpack_from("<Q", table, row * 24 + 16)[0]
                expected = old_bps if grade == 0 else (round(old_bps * 2 / 3 / 1e6) * 1000000 if old_bps else 0)
                self.assertEqual(new_bps, expected, (grade, row))

    def icon_val(self, icon_id, ft, grade):
        out, out2 = 0xA0E000100, 0xA0E000108
        ram = {**ram_word(FT_SLOT, ft, 1), **ram_word(COUNT_PTR, 0x2000),
               **ram_word(CATALOG_PTR, PNG_TABLE, 8), GRADE: grade, RAW: grade & 1}
        cpu, _, pc = self.call(0x40338AEC, {"x0": icon_id, "x1": out, "x2": out2, "x11": icon_id, "sp": 0xA0F000000}, ram,
                               stops={0x40338B24})
        self.assertEqual(pc, 0x40338B24)
        desc = self.descriptor(cpu.x[0] & 0xFFFFFFFF)
        return desc[1], desc[4]

    def test_06_raw_badges_select_actual_existing_descriptors(self):
        for plain, starred in self.pairs("praw_quality_pairs"):
            for grade, expected in ((0, starred), (1, plain)):
                for source in (plain, starred):
                    length, ptr = self.icon_val(source, 5, grade)
                    desc = self.descriptor(expected)
                    self.assertEqual((length, ptr), (desc[1], desc[4]), (source, grade, expected))

    def test_07_prores422_badges_all_four_grades(self):
        for plain, starred in self.pairs("pr422_quality_pairs"):
            for grade in range(4):
                expected = starred if grade < 2 else plain
                length, ptr = self.icon_val(plain, 4, grade)
                desc = self.descriptor(expected)
                self.assertEqual((length, ptr), (desc[1], desc[4]), (plain, grade, expected))

    def test_08_raw_imenu_map_and_menu_cache_ids(self):
        for grade, expected_codes in ((0, (0x55, 0x57, 0x59, 0x63, 0x65, 0x67)),
                                      (1, (0x56, 0x58, 0x5A, 0x64, 0x66, 0x68))):
            cpu, _, pc = self.call(self.sym["badge_praw_imenu"], {}, {RAW: grade}, stops={0x404E4FB0})
            self.assertEqual(pc, 0x404E4FB0)
            self.assertEqual(cpu.x[1] & 0xFFFFFFFF, 6)
            got = tuple(struct.unpack_from("<I", self.img, cpu.x[0] - B + 8 * i + 4)[0] for i in range(6))
            self.assertEqual(got, expected_codes)
            source = 0x1630
            sp = 0xA0F000000
            cpu, _, pc = self.call(self.sym["badge_menu_set_icon"], {"x0": 0xA0D00000, "x1": source, "x20": 0x7788, "sp": sp},
                                   {**ram_word(FT_SLOT, 5, 1), RAW: grade}, stops={0x4040045C})
            self.assertEqual(pc, 0x4040045C)
            self.assertEqual(cpu.x[1] & 0xFFFFFFFF, 0x162F if grade == 0 else source)
            self.assertEqual(cpu.sp, sp - 0x20)

    def test_09_nraw_high_fine_starred_normal_basic_plain(self):
        star = (0x15E3, 0x15DF, 0x15DB, 0x15FB, 0x15F7, 0x15F3)
        plain = (0x15E5, 0x15E1, 0x15DD, 0x15FD, 0x15F9, 0x15F5)
        for base, expected in ((0x4495CF48, star), (0x4495D110, plain)):
            got = tuple(struct.unpack_from("<I", self.img, base - B + 24 * i + 8)[0] for i in range(6))
            self.assertEqual(got, expected)
        for tier, expected in ((0, star), (1, star), (2, plain), (3, plain)):
            length, ptr = self.icon_val(expected[0], 6, tier)
            desc = self.descriptor(expected[0])
            self.assertEqual((length, ptr), (desc[1], desc[4]), tier)

    def test_10_no_r3d_or_nev_fourcc_rewrite(self):
        base = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208/direct-v2-log-r1/zf-nraw-z52-log3g10.eg.bin").read_bytes()
        self.assertEqual(self.img.count(b"NR3D"), base.count(b"NR3D"))
        self.assertEqual([i for i in range(len(self.img)) if self.img.startswith(b"NRAW", i)],
                         [i for i in range(len(base)) if base.startswith(b"NRAW", i)])
        native_blob = self.img[0x408D5000 - B:0x408D7000 - B]
        self.assertNotIn(b"R3D NE", native_blob)
        self.assertNotIn(b"NR3D", native_blob)


if __name__ == "__main__":
    unittest.main(verbosity=2)
