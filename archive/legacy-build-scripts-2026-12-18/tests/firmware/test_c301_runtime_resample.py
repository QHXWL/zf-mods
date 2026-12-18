#!/usr/bin/env python3
"""Instruction-level checks for the r5 phase-1 deadline resample.

r4 armed ``s->deadline`` from the clock sampled at step 8 (``0x401df6b4``),
before ``fx_exec_live`` and ``fx_heartbeat``.  r5 keeps every r4 byte except
the arm at ``0x401e7d20`` (now ``b 0x401e7d70``) and an 80-byte stub at
``0x401e7d70`` that samples ``cntpct_el0``/``cntfrq_el0``, converts with the
core's own step-8 sequence, adds ``s->budget_ms`` (offset 2652) and joins the
r4 store at ``0x401e7d28``.

The tests prove, on the shipped bytes:
  * the arm path from the step-11 branch to the deadline store contains a
    ``cntpct_el0`` and a ``cntfrq_el0`` read;
  * the stored deadline *derives* from that read and the budget, not from the
    stale step-8 ``x20``;
  * an invalid frequency still takes the ``FX_TIMEOUT`` path;
  * the r4 budget stash, pre-EL0 NOPs, post-EL0 check and continuation stash
    are byte-identical.

The module is deliberately stateless: no ``setUpClass`` cache, no module-level
image/receipt/interpreter cache.  Every test reads the artifact and loads a
private copy of fwq's ``cpu.py`` afresh, so discovery order and other test
modules cannot affect it.

Run:
  python3 -B -m unittest tests.firmware.test_c301_runtime_resample -v
Skip when the r5 EG is absent.
"""
from __future__ import annotations

import binascii
import hashlib
import importlib.util
import inspect
import json
import os
import struct
import unittest
from pathlib import Path

FWQ = Path("~/GitHub/zf-fw/projects/firmware-builds/"
           "zf-final-merged-20261204/tools/fwq")
DEFAULT_BUILD = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208")

B = 0x40160000
ARM = 0x401E7D20
STUB = 0x401E7D70
STORE = 0x401E7D28
TIMEOUT = 0x401DF7B8
STUB_LIMIT = 0x401E7EBC          # phase-1 video text, exclusive
BUDGET_OFF = 0xA5C
DEADLINE_OFF = 0xA40

R4_STASH = "615e0ab9e103012acfe1ff17"        # 0x401e7d00
R4_NOPS = "1f2003d51f2003d51f2003d5"        # 0x401df6c0
R4_POST = "702245f99f0210eb82d3fb5461a644f98bdeff17"  # 0x401e7d40
R4_CONT = "d00219cb705e0ab9c0e1ff17"        # 0x401e7d60


def r5_path() -> Path:
    return Path(os.environ.get(
        "ZF_C301_RUNTIME_R5_EG",
        str(DEFAULT_BUILD / "runtime-fix-r5/zf-c301-runtime-fix-r5.eg.bin")))


def r4_path() -> Path:
    return Path(os.environ.get(
        "ZF_C301_RUNTIME_R4_EG",
        str(DEFAULT_BUILD / "runtime-fix-r4/zf-c301-runtime-fix-r4.eg.bin")))


def word(img: bytes, va: int) -> int:
    return struct.unpack_from("<I", img, va - B)[0]


def branch_target(pc: int, insn: int) -> int:
    imm = insn & 0x03FFFFFF
    if imm & 0x02000000:
        imm -= 0x04000000
    return pc + (imm << 2)


def load_fwq_cpu():
    """Load fwq's cpu.py as a fresh private module on every call.

    No cache and no shared class mutation: another test module patching the
    globally imported ``cpu.Cpu`` cannot affect this instance.
    """
    path = FWQ / "cpu.py"
    if not path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("fwq_cpu_resample", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception:
        return None
    return module


def extend(module):
    """Add mrs/msub/udiv to this fresh Cpu class (same source-patch style as
    tests/firmware/test_c301_burst.py, but isolated per load)."""
    source = inspect.getsource(module.Cpu.run)
    needle = '            elif mn == "madd":\n'
    if needle not in source:
        raise RuntimeError("fwq interpreter insertion point changed")
    added = '''            elif mn == "msub":
                self.setreg(o[0], self.reg(o[3]) - self.reg(o[1]) * self.reg(o[2]))
            elif mn == "udiv":
                divisor = self.reg(o[2])
                self.setreg(o[0], 0 if divisor == 0 else self.reg(o[1]) // divisor)
            elif mn == "mrs":
                name = o[1].strip()
                if name == "cntpct_el0":
                    self.setreg(o[0], getattr(self, "cntpct", 0))
                elif name == "cntfrq_el0":
                    self.setreg(o[0], getattr(self, "cntfrq", 0))
                elif name == "nzcv":
                    self.setreg(o[0], (self.n << 31) | (self.z << 30) |
                                (self.c << 29) | (self.v << 28))
                else:
                    raise Halt("unsupported mrs %s" % name)
'''
    namespace = {}
    source = __import__("textwrap").dedent(source.replace(needle, added + needle))
    exec(source, module.Cpu.run.__globals__, namespace)
    module.Cpu.run = namespace["run"]


def arm_path(img: bytes):
    """Follow the step-11 arm path and return the executed stub words.

    step 11 -> 0x401e7d20 -> 0x401e7d70 -> ... -> b 0x401e7d28
    """
    pc = 0x401DF704
    insn = word(img, pc)
    if insn & 0xFC000000 != 0x14000000:
        raise AssertionError("step 11 is not a branch")
    pc = branch_target(pc, insn)
    if pc != ARM:
        raise AssertionError("step 11 does not target the r4 arm site")
    insn = word(img, pc)
    if insn & 0xFC000000 != 0x14000000:
        raise AssertionError("arm site is not a branch")
    pc = branch_target(pc, insn)
    if pc != STUB:
        raise AssertionError("arm site does not target the resample stub")
    seq = []
    while len(seq) < 32:
        insn = word(img, pc)
        seq.append((pc, insn))
        if insn & 0xFC000000 == 0x14000000 and branch_target(pc, insn) == STORE:
            return seq
        pc += 4
    raise AssertionError("resample stub does not join the deadline store")


class RuntimeResampleTests(unittest.TestCase):
    def image(self) -> bytes:
        path = r5_path()
        if not path.is_file():
            self.skipTest(f"r5 EG absent: {path}")
        return path.read_bytes()

    def receipt(self):
        path = r5_path().parent / "fix-r5.receipt.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text())

    def test_receipt_matches_artifact(self):
        img = self.image()
        self.assertEqual(len(img), 79144343)
        self.assertEqual(binascii.crc_hqx(img, 0), 0)
        receipt = r5_path().parent / "fix-r5.receipt.json"
        if not receipt.is_file():
            self.skipTest("r5 receipt absent")
        data = json.loads(receipt.read_text())
        self.assertEqual(data["output"]["sha256"], hashlib.sha256(img).hexdigest())
        self.assertEqual(data["output"]["bytes"], len(img))
        self.assertEqual(data["output"]["crc16_residue"], 0)

    def test_arm_path_reads_the_clock_before_the_store(self):
        img = self.image()
        seq = arm_path(img)
        words = [insn for _, insn in seq]
        # A clock read occurs on the executed arm path, after the step-8 site
        # and before the deadline store (control-flow order, not address order).
        self.assertIn(0xD53BE030, words, "no cntpct_el0 read before the store")   # mrs x16
        self.assertIn(0xD53BE011, words, "no cntfrq_el0 read before the store")   # mrs x17
        self.assertEqual(seq[0][0], STUB)
        # The deadline is stored by the r4 store, fed by clock + budget.
        self.assertEqual(word(img, STORE), 0xF9052270)        # str x16,[x19,#0xa40]
        self.assertEqual(word(img, STUB + 0x40), 0x8B0B0D90)  # add x16,x12,x11,lsl#3
        self.assertEqual(word(img, STUB + 0x44), 0xB94A5E71)  # ldr w17,[x19,#0xa5c]
        self.assertEqual(word(img, STUB + 0x48), 0x8B110210)  # add x16,x16,x17
        self.assertEqual(word(img, STUB + 0x4C) & 0xFC000000, 0x14000000)
        self.assertEqual(branch_target(STUB + 0x4C, word(img, STUB + 0x4C)), STORE)

    def test_stub_fits_before_video_text(self):
        img = self.image()
        end = STUB + 0x50
        self.assertLessEqual(end, STUB_LIMIT)
        self.assertEqual(img[end - B:STUB_LIMIT - B], bytes(STUB_LIMIT - end))

    def test_r4_behaviours_are_byte_identical(self):
        img = self.image()
        receipt = self.receipt()
        if receipt and isinstance(receipt.get("preserved"), list):
            # Data-driven for a lineage without the r3 gate stub (v2 root).
            for item in receipt["preserved"]:
                va = int(item["va"], 16)
                want = item["bytes"]
                self.assertEqual(img[va - B:va - B + len(want) // 2].hex(), want, hex(va))
        else:
            for va, before in ((0x401E7D00, R4_STASH), (0x401DF6C0, R4_NOPS),
                               (0x401E7D40, R4_POST), (0x401E7D60, R4_CONT)):
                self.assertEqual(img[va - B:va - B + len(before) // 2].hex(), before, hex(va))
        path = r4_path()
        if not path.is_file():
            self.skipTest("r4 EG absent")
        base = path.read_bytes()
        diff = []
        step = 1 << 20
        for off in range(0, len(base), step):
            a = base[off:off + step]
            b = img[off:off + step]
            if a != b:
                diff.extend(off + i for i in range(len(a)) if a[i] != b[i])
        if receipt and receipt.get("changes"):
            allowed = set()
            for change in receipt["changes"]:
                start = int(change["va"], 16) - B
                allowed |= set(range(start, start + change["bytes"]))
        else:
            allowed = set(range(ARM - B, ARM - B + 4)) | \
                set(range(STUB - B, STUB - B + 0x50)) | set(range(len(base) - 2, len(base)))
        self.assertTrue(set(diff) <= allowed, "unexpected r5 byte outside the cave")

    def _run_stub(self, count, freq, budget, stale_x20):
        img = self.image()
        cpu_mod = load_fwq_cpu()
        if cpu_mod is None:
            self.skipTest("fwq CPU interpreter unavailable")
        extend(cpu_mod)
        session = 0x0A1000000
        ram = {}
        for i in range(4):
            ram[session + BUDGET_OFF + i] = (budget >> (8 * i)) & 0xFF
        cpu = cpu_mod.Cpu(img, {"x19": session, "x20": stale_x20}, ram)
        cpu.cntpct, cpu.cntfrq = count, freq
        pc = cpu.run(ARM, {STORE + 4}, max_steps=64, keep_lr=True)
        self.assertEqual(pc, STORE + 4, "stub did not reach the deadline store")
        return cpu.rd(session + DEADLINE_OFF, 8)

    def test_stored_deadline_derives_from_the_fresh_clock(self):
        freq = 25_000_000
        stale = 0xDEADBEEF
        a = self._run_stub(freq * 1, freq, 1000, stale)                 # 1000 ms
        b = self._run_stub(freq * 1 + freq // 2, freq, 1000, stale)     # 1500 ms
        self.assertEqual(a, 2000)                  # fresh 1000 + budget 1000
        self.assertEqual(b, 2500)                  # fresh 1500 + budget 1000
        self.assertEqual(b - a, 500)               # follows the counter, not x20
        self.assertNotEqual(a, stale + 1000)       # stale step-8 value not used
        c = self._run_stub(freq * 1, freq, 500, stale)
        self.assertEqual(c, 1500)                  # budget comes from offset 2652

    def test_invalid_frequency_takes_the_timeout_path(self):
        img = self.image()
        cpu_mod = load_fwq_cpu()
        if cpu_mod is None:
            self.skipTest("fwq CPU interpreter unavailable")
        extend(cpu_mod)
        cpu = cpu_mod.Cpu(img, {"x19": 0x0A1000000, "x20": 0}, {})
        cpu.cntpct, cpu.cntfrq = 1234, 0
        pc = cpu.run(ARM, {TIMEOUT}, max_steps=16, keep_lr=True)
        self.assertEqual(pc, TIMEOUT)


if __name__ == "__main__":
    unittest.main()
