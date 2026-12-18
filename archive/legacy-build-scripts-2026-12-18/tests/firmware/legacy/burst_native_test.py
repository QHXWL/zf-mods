#!/usr/bin/env python3
from __future__ import annotations

import binascii
import hashlib
import inspect
import json
import os
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BURST = ROOT / "tools" / "firmware" / "c301_burst"
sys.path.insert(0, str(BURST))
import native  # noqa: E402

FWQ = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-final-merged-20261204/tools/fwq")
sys.path.insert(0, str(FWQ))
import cpu as interpreter  # noqa: E402

OUT = Path(os.environ.get("ZF_BURST_OUT", BURST / "out" / "d3-native-r3"))
PAYLOAD = Path(os.environ.get("ZF_BURST_PAYLOAD", BURST / "out" / "payload-r2"))
BASE = Path(os.environ.get("ZF_BURST_BASE", "~/GitHub/zf-fw/build/zf-c301-release-20261208/direct-v2-video-r24/zf-final-merged.eg.bin"))
EG = OUT / "zf-c301-burst-d3-native.eg.bin"
if (OUT / "mapping.json").is_file():
    _mapping = json.loads((OUT / "mapping.json").read_text())["d3"]
    native.PAYLOAD_A_VA = int(_mapping["payload_a"]["va"], 0)
    native.PAYLOAD_B_VA = int(_mapping["payload_b"]["va"], 0)
RET = 0xDEAD0000


def extend_interpreter():
    source = inspect.getsource(interpreter.Cpu.run)
    needle = '            elif mn == "madd":\n'
    added = '''            elif mn == "mrs":
                self.setreg(o[0], (self.n << 31) | (self.z << 30) | (self.c << 29) | (self.v << 28))
            elif mn == "msr":
                value = self.reg(o[1])
                self.n, self.z, self.c, self.v = (value >> 31) & 1, (value >> 30) & 1, (value >> 29) & 1, (value >> 28) & 1
            elif mn == "mul":
                self.setreg(o[0], self.reg(o[1]) * self.reg(o[2]))
            elif mn == "udiv":
                divisor = self.reg(o[2])
                self.setreg(o[0], 0 if divisor == 0 else self.reg(o[1]) // divisor)
            elif mn == "cmn":
                value = self.reg(o[0]) + self.operand(",".join(o[1:]))
                self.n, self.z = (value >> (bits - 1)) & 1, int((value & ((1 << bits) - 1)) == 0)
                self.c = int(value >> bits != 0)
                self.v = 0
'''
    if needle not in source:
        raise RuntimeError("interpreter insertion point changed")
    namespace = {}
    source = __import__("textwrap").dedent(source.replace(needle, added + needle))
    exec(source, interpreter.Cpu.run.__globals__, namespace)
    interpreter.Cpu.run = namespace["run"]


def ram_word(address, value, size=4):
    return {address + i: (value >> (8 * i)) & 0xFF for i in range(size)}


def run_cpu(image, entry, registers, ram=None, max_steps=5000):
    registers = dict(registers)
    registers["x30"] = RET
    registers.setdefault("sp", 0xA0F000000)
    cpu = interpreter.Cpu(image, registers, ram or {})
    pc = cpu.run(entry, {RET}, max_steps=max_steps, keep_lr=True)
    if pc != RET:
        raise AssertionError(f"stopped at {pc:#x}, expected return")
    return cpu


class BurstRules(unittest.TestCase):
    def test_d3_native_options(self):
        self.assertEqual([row[0] for row in native.D3_OPTIONS], list(range(11)))
        self.assertEqual(len({row[2] for row in native.D3_OPTIONS}), 11)
        self.assertEqual(native.D3_OPTIONS[0][2], 0x3519)
        self.assertEqual(native.D3_OPTIONS[-1][2], 0x351B)

    def test_frame_counts(self):
        expected = {
            15: [0, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15],
            20: [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20],
            25: [0, 3, 5, 8, 10, 13, 15, 18, 20, 23, 25],
            30: [0, 3, 6, 9, 12, 15, 18, 21, 24, 27, 30],
        }
        for fps, counts in expected.items():
            self.assertEqual([native.pre_frames(fps, t) for t in range(11)], counts)
            self.assertEqual(native.pre_frames(fps, 11), 0)
        for fps in expected:
            self.assertEqual([native.post_frames(fps, option) for option in range(4)],
                             [fps, 2 * fps, 3 * fps, 0x7FFFFFFF])

    def test_hplus_fixed_16fps_and_restore(self):
        fast = native.hplus_interval_words(0, True)
        self.assertEqual([struct.unpack("<II", word)[0] for word in fast], [62, 62, 62])
        self.assertEqual([struct.unpack("<II", word)[1] for word in fast], [89, 89, 120])
        for bits, active in ((0, False), (1, False), (1, True)):
            words = native.hplus_interval_words(bits, active)
            self.assertEqual([struct.unpack("<II", word)[0] for word in words], [71, 71, 66])
            self.assertEqual([struct.unpack("<II", word)[1] for word in words], [89, 89, 120])

    def test_raw_ad_bits_only_hplus(self):
        for release_b in (2, 3, 6):
            for guard in (False, True):
                got = native.wanted_raw_ad_bits(1, release_b, True, 0, guard)
                self.assertEqual(got, 0 if release_b == 2 and guard else 1)
        self.assertEqual(native.wanted_raw_ad_bits(1, 2, True, 1, True), 1)
        self.assertEqual(native.wanted_raw_ad_bits(0, 2, True, 0, True), 1)

    def test_camera_compression_authoritative(self):
        self.assertEqual(native.follow_camera_rate(4), 2)
        self.assertEqual(native.follow_camera_rate(3), 4)
        self.assertEqual(native.follow_camera_rate(1), 4)
        with self.assertRaises(ValueError):
            native.follow_camera_rate(0)
        source = (BURST / "src" / "payload" / "hsfc.c").read_text()
        self.assertNotIn("rate_mode", source)
        self.assertNotIn("0600040A", source)
        self.assertNotIn("prop_set", source)
        self.assertNotIn("hook_d3rule", source)
        self.assertNotIn("d3_slot3", source)


@unittest.skipUnless(EG.exists() and BASE.exists() and PAYLOAD.exists(), "checked burst artifacts not built")
class BuiltBurst(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        extend_interpreter()
        cls.image = EG.read_bytes()
        cls.base = BASE.read_bytes()
        cls.mapping = json.loads((OUT / "mapping.json").read_text())
        cls.meta = cls.mapping["d3"]
        cls.manifest = json.loads((PAYLOAD / "payload-manifest.json").read_text())
        cls.symbols = {key: int(value, 16) for key, value in cls.manifest["symbols"].items()}

    def u32(self, va, image=None):
        return struct.unpack_from("<I", image or self.image, native.file_offset(va))[0]

    def u64(self, va, image=None):
        return struct.unpack_from("<Q", image or self.image, native.file_offset(va))[0]

    def test_identity_crc_and_receipted_diff(self):
        self.assertEqual(hashlib.sha256(self.image).hexdigest(), self.meta["eg"]["sha256"])
        self.assertEqual(len(self.image), native.EG_SIZE)
        self.assertEqual(binascii.crc_hqx(self.image, 0), 0)
        owned = [(int(row["va"], 16), int(row["va"], 16) + row["bytes"]) for row in self.meta["patches"]]
        for block in range(0, len(self.image) - 2, 65536):
            end = min(block + 65536, len(self.image) - 2)
            if self.image[block:end] == self.base[block:end]:
                continue
            for offset in range(block, end):
                if self.image[offset] != self.base[offset]:
                    va = native.EG_BASE + offset
                    self.assertTrue(any(lo <= va < hi for lo, hi in owned), f"unreceipted change at {va:#x}")

    def test_eleven_real_rows_events_and_maps(self):
        rows_va = int(self.meta["rows_va"], 16)
        events_va = int(self.meta["events_va"], 16)
        items_va = int(self.meta["item_map_va"], 16)
        values_va = int(self.meta["value_events_va"], 16)
        for index, (tenths, label, item, event, _) in enumerate(native.D3_OPTIONS):
            row = rows_va + index * 44
            self.assertEqual(self.u32(row), label)
            self.assertEqual(self.u32(row + 0x14), event)
            self.assertEqual(self.u32(row + 0x18), item)
            self.assertEqual(self.u32(items_va + index * 8), item)
            self.assertEqual(self.u32(items_va + index * 8 + 4), tenths)
            self.assertEqual(self.u32(values_va + index * 4), event)
            event_list = self.u64(events_va + index * 8)
            self.assertTrue(0x43800000 <= event_list < 0x43900000)
        descriptor = native.lma(native.D3_DESCRIPTOR)
        self.assertEqual(self.u64(descriptor + 0x10), rows_va)
        self.assertEqual(self.u64(descriptor + 0x18), events_va)
        self.assertEqual(self.u32(descriptor + 0x20) & 0xFFFF, 11)
        self.assertEqual(self.u32(0x405351D4), 0x71002EBF)
        self.assertEqual(self.u32(0x405352AC), 0x52800161)
        self.assertEqual(self.u32(0x40535318), 0x52800161)

    def test_copy_payload_and_active_consumers(self):
        self.assertEqual(self.image[native.file_offset(native.COPY_END_SITE):native.file_offset(native.COPY_END_SITE) + 8],
                         native.fwlib.movz_movk(8, native.COPY_END_VA))
        for name, va in (("payload-a.bin", native.PAYLOAD_A_VA), ("payload-b.bin", native.PAYLOAD_B_VA)):
            payload = (PAYLOAD / name).read_bytes()
            self.assertEqual(self.image[native.file_offset(va):native.file_offset(va) + len(payload)], payload)
        self.assertEqual(self.u64(native.PAYLOAD_A_VA + 8), 0)
        for _, vma, _, symbol in native.PRE_POINTERS:
            self.assertEqual(self.u64(native.lma(vma)), self.symbols[symbol])
        word = self.u32(native.TEXT_HOOK_SITE)
        imm = word & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        self.assertEqual(native.TEXT_HOOK_SITE + imm * 4, native.TEXT_STUB_VA)

    def test_payload_state_pointer_uses_relocated_cave(self):
        fake = 0xA0E000000
        ram = {**ram_word(0x4126D008, fake, 8), **ram_word(fake, 0x5346425A)}
        cpu = run_cpu(self.image, self.symbols["zfb_st"], {}, ram)
        self.assertEqual(cpu.x[0], 0)
        ram = {**ram_word(native.PAYLOAD_A_VA + 8, fake, 8), **ram_word(fake, 0x5346425A)}
        cpu = run_cpu(self.image, self.symbols["zfb_st"], {}, ram)
        self.assertEqual(cpu.x[0], fake)

    def test_custom_text_ids_use_stock_zero_fallback(self):
        count = native.read_data_u32(self.base, native.D3_TEXT_COUNT_CELL)
        for tid in native.CUSTOM_TIDS.values():
            self.assertGreater(tid, count)
            self.assertGreater(tid, 2898)

    def test_text_resolver_machine_code_all_languages(self):
        out = 0xA0D000000
        stock_ptr = 0x437C3E40
        for language in range(29):
            template = native.native_text(self.base, language, 0x079C).decode("utf-16le")
            for tenths, tid in native.CUSTOM_TIDS.items():
                regs = {"x0": language, "x1": tid, "x2": out, "x3": out + 8,
                        "x8": stock_ptr, "x9": 6, "x10": 10, "x11": 11, "x12": 12, "x13": 13}
                cpu = run_cpu(self.image, native.TEXT_STUB_VA, regs)
                ptr, length = cpu.rd(out, 8), cpu.rd(out + 8, 4)
                got = bytes(cpu.rb(ptr + i) for i in range(length)).decode("utf-16le")
                self.assertEqual(got, template.replace("3", str(tenths)))
                self.assertEqual([cpu.x[i] for i in range(10, 14)], [10, 11, 12, 13])
        for language in (29, 200):
            regs = {"x0": language, "x1": native.CUSTOM_TIDS[1], "x2": out, "x3": out + 8}
            cpu = run_cpu(self.image, native.TEXT_STUB_VA, regs)
            ptr, length = cpu.rd(out, 8), cpu.rd(out + 8, 4)
            got = bytes(cpu.rb(ptr + i) for i in range(length)).decode("utf-16le")
            self.assertEqual(got, "0.1 s")
        for tid in (0x0721, 0x079C, 0x0837, 0x10010):
            regs = {"x0": 1, "x1": tid, "x2": out, "x3": out + 8, "x8": stock_ptr, "x9": 6}
            cpu = run_cpu(self.image, native.TEXT_STUB_VA, regs)
            self.assertEqual((cpu.rd(out, 8), cpu.rd(out + 8, 4)), (stock_ptr, 6))

    def test_native_ok_handler_writes_each_value(self):
        page, state, sub = 0xA0C000000, 0xA0C000100, 0xA0C000200
        rows_va = int(self.meta["rows_va"], 16)
        for index, (tenths, _, _, _, _) in enumerate(native.D3_OPTIONS):
            ram = {}
            ram.update(ram_word(page, state, 8))
            ram.update(ram_word(state + 80, sub, 8))
            ram.update(ram_word(state + 88, 0, 2))
            ram.update(ram_word(state + 50, index, 2))
            ram.update(ram_word(sub + 16, rows_va, 8))
            cpu = interpreter.Cpu(self.image, {"x0": page, "x30": RET, "sp": 0xA0F000000}, ram)
            pc = cpu.run(0x40535280, {RET, 0x403F611C}, max_steps=500, keep_lr=True)
            self.assertEqual(pc, 0x403F611C)
            self.assertEqual(cpu.x[0] & 0xFFFFFFFF, native.D3_DS_PRE)
            self.assertEqual(cpu.x[1] & 0xFFFFFFFF, tenths)

    def test_pre_count_consumers_machine_code(self):
        for name, fps in (("t_pre_c15", 15), ("t_pre_c30", 30)):
            for tenths in range(12):
                ram = ram_word(0x0A03E4F18C, tenths)
                regs = {f"x{i}": 0x1000 + i for i in range(18)}
                regs["x0"] = 3
                cpu = run_cpu(self.image, self.symbols[name], regs, ram)
                self.assertEqual(cpu.x[0] & 0xFFFFFFFF, native.pre_frames(fps, tenths))
                self.assertEqual([cpu.x[i] for i in range(1, 18)], [0x1000 + i for i in range(1, 18)])
                self.assertEqual(cpu.sp, 0xA0F000000)

    def test_unfinished_modes_are_not_faked(self):
        self.assertFalse(self.mapping["complete_native_burst"])
        for va, size in ((native.lma(0x0A02B71FD0), 48), (0x43BCCAB0, 44), (0x43BCCADC, 44)):
            self.assertEqual(self.image[native.file_offset(va):native.file_offset(va) + size],
                             self.base[native.file_offset(va):native.file_offset(va) + size])
        self.assertGreaterEqual(len(self.mapping["blockers"]), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
