#!/usr/bin/env python3
from __future__ import annotations

import binascii
import hashlib
import inspect
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BURST = ROOT / "tools" / "firmware" / "c301_burst"
sys.path.insert(0, str(BURST))
import hh_depth as depth  # noqa: E402
import hh_native  # noqa: E402
import native  # noqa: E402
import native_release  # noqa: E402

FWQ = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-final-merged-20261204/tools/fwq")
sys.path.insert(0, str(FWQ))
import cpu as interpreter  # noqa: E402

# --- Pinned checked candidates (anti-drift; see assert_sha_pinned) -------
# Stand-alone burst: burst-rebase-r1/build-final3 (receipt
# burst-build.receipt.json, output/burst_intermediate 02399e2f...), built
# on firmware-native-raw-grade-r10 (55ad3598...) with payload-native-r4
# and --quick-release.  This is the first candidate carrying the
# release.tile_bridge / page_bridge pair exercised below.
BURST_PINNED_SHA256 = "02399e2f5d68689d09051778b417b1873323b960f4de2b7fabd697119ac02da8"
BURST_BASE_SHA256 = "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a"
# Combined burst+H/H+: burst-rebase-r1/phase1-combined-check (receipt
# combined-build.receipt.json, output ca460ef3...), built on phase-1
# video 6ee5199f... with payload-native-r4 (quick_release=False); its
# burst intermediate is hh_native.COMBINED_BURST_SHA (9ca33cbf...).
# These are different bases/payloads: do not conflate 02399e2f (stand-alone
# on 55ad3598, quick-release) with 9ca33cbf (combined intermediate on
# 6ee5199f, no quick-release).
COMBINED_PINNED_SHA256 = "ca460ef3460232083017f30bcdfff5285a9fd10d4c5e91652f3b35e6d9e71f44"
COMBINED_BASE_SHA256 = "6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e"
_RELEASE_ROOT = "~/GitHub/zf-fw/build/zf-c301-release-20261208"
OUT = Path(os.environ.get(
    "ZF_BURST_OUT", f"{_RELEASE_ROOT}/burst-rebase-r1/build-final3"))
PAYLOAD = Path(os.environ.get("ZF_BURST_PAYLOAD", BURST / "out" / "payload-native-r4"))
BASE = Path(os.environ.get(
    "ZF_BURST_BASE",
    f"{_RELEASE_ROOT}/firmware-native-raw-grade-r10/zf-final-merged.eg.bin"))
EG = OUT / "zf-c301-burst-d3-native.eg.bin"
if not EG.is_file():
    EG = OUT / "zf-c301-combined-hh-burst.eg.bin"
# Combined fixture is independent of the stand-alone fixture: a single
# OUT/BASE cannot serve both (different base EGs).  Explicit ZF_BURST_*
# overrides still apply to both classes for backwards compatibility.
COMBINED_OUT = Path(os.environ.get(
    "ZF_COMBINED_OUT",
    os.environ.get("ZF_BURST_OUT", f"{_RELEASE_ROOT}/burst-rebase-r1/phase1-combined-check")))
COMBINED_PAYLOAD = Path(os.environ.get("ZF_COMBINED_PAYLOAD", str(PAYLOAD)))
COMBINED_BASE = Path(os.environ.get(
    "ZF_COMBINED_BASE",
    os.environ.get("ZF_BURST_BASE",
                   f"{_RELEASE_ROOT}/phase1-video-r2/merged/zf-final-merged.eg.bin")))
COMBINED_EG = COMBINED_OUT / "zf-c301-combined-hh-burst.eg.bin"
if not COMBINED_EG.is_file():
    COMBINED_EG = COMBINED_OUT / "zf-c301-burst-d3-native.eg.bin"
if (OUT / "mapping.json").is_file():
    _mapping = json.loads((OUT / "mapping.json").read_text())["d3"]
    native.PAYLOAD_A_VA = int(_mapping["payload_a"]["va"], 0)
    native.PAYLOAD_B_VA = int(_mapping["payload_b"]["va"], 0)
RET = 0xDEAD0000


def assert_sha_pinned(case, actual, expected, label):
    """Fail with expected-vs-actual hashes so a stale pin is obvious."""
    case.assertEqual(
        actual, expected,
        f"stale pin for {label}: expected sha256 {expected} "
        f"actual sha256 {actual}; artifact/receipt drifted -- "
        f"re-pin {label} from its candidate receipt, do not loosen the check")

# Exact QEMU evidence for the stock-TID d3 label fix (2026-12-08), no flash:
#   EG: build/zf-c301-release-20261208/phase1-burst-stocktid-r5/
#       zf-c301-burst-d3-native.eg.bin
#       SHA-256 3472bc618bf379702c3a3ab3d1f7dc6d08088b173dbb3dfd9bec689dc39bee3b
#   base: phase1-candidate-r1/zf-c301-phase1.eg.bin (6ee5199f...), payload-native-r3
#   contacts: MENU x2, LEFT, UP x2, RIGHT, DOWN x4, RIGHT, DOWN x4, UP x2,
#             RIGHT (parent), RIGHT (child), then UP x10 to the top.
#   child top: qemu-evidence/child-top.png (None, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6 s)
#   child bottom: qemu-evidence/child-bottom.png (0.6, 0.7, 0.8, 0.9, 1.0 s)
#   commit: qemu-evidence/child-0.6s-committed.png (OK on 0.6 s reopens on 0.6 s)
#   No generic error dialog; LEFT from the child returns to the parent page.
#   Run with:
#     ZF_BURST_OUT=<...>/phase1-burst-stocktid-r5 \
#     ZF_BURST_BASE=<...>/phase1-candidate-r1/zf-c301-phase1.eg.bin \
#     ZF_BURST_PAYLOAD=<...>/payload-native-r3 \
#     python3 tests/firmware/test_c301_burst.py


_EXTENDED = False


def extend_interpreter():
    global _EXTENDED
    if _EXTENDED:
        return
    source = inspect.getsource(interpreter.Cpu.run)
    needle = '            elif mn == "madd":\n'
    added = '''            elif mn == "adrp":
                self.setreg(o[0], self.imm(o[1]))
            elif mn == "mrs":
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
    _EXTENDED = True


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


def drive(cpu, entry, stops, stubs=None, max_steps=2000000):
    stubs = stubs or {}
    pc = entry
    for _ in range(8):
        pc = cpu.run(pc, set(stops) | set(stubs) | {RET}, max_steps=max_steps, keep_lr=True)
        if pc in stops or pc == RET:
            return cpu, pc
        stubs[pc](cpu)
        pc = cpu.x[30]
    raise AssertionError("too many native calls")


def state_ram(native_value=None):
    fake = 0xA0E000000
    ram = {}
    for address, value in ((native_release.STATE_CELL, fake), (fake, 0x5346425A),
                           (fake + 4, 1), (fake + 0x1C, 3)):
        ram.update(ram_word(address, value, 8 if address == native_release.STATE_CELL else 4))
    if native_value is not None:
        ram.update(ram_word(0x0A03E4A884, native_value))
    return ram


class BurstRules(unittest.TestCase):
    def test_stale_pin_guard_message_names_expected_and_actual(self):
        with self.assertRaises(AssertionError) as cm:
            assert_sha_pinned(self, "a" * 64, "b" * 64, "burst EG")
        msg = str(cm.exception)
        self.assertIn("stale pin", msg)
        self.assertIn("expected sha256 " + "b" * 64, msg)
        self.assertIn("actual sha256 " + "a" * 64, msg)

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

    def test_interval_model_preserves_stock_outside_selected_h_modes(self):
        stock = ((128, 144, 71, 89), (106, 121, 71, 89), (100, 152, 66, 120))
        for mode in range(9):
            for depth in (0, 1):
                expected = [list(row) for row in stock]
                if depth == 0 and mode in (1, 2):
                    column, interval = (0, 71) if mode == 1 else (2, 62)
                    for row in expected:
                        row[column] = interval
                with self.subTest(mode=mode, depth=depth):
                    actual = native.native_interval_words(depth, mode)
                    self.assertEqual(actual, tuple(struct.pack('<4I', *row) for row in expected))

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
        required = [EG, BASE, OUT / "mapping.json", PAYLOAD / "payload-manifest.json"]
        missing = [str(path) for path in required if not path.is_file()]
        if missing:
            raise unittest.SkipTest("optional burst artifacts absent: " + ", ".join(missing))
        extend_interpreter()
        cls.image = EG.read_bytes()
        cls.base = BASE.read_bytes()
        cls.mapping = json.loads((OUT / "mapping.json").read_text())
        cls.meta = cls.mapping["d3"]
        cls.expected_eg = cls.mapping.get("eg", cls.meta["eg"])
        cls.manifest = json.loads((PAYLOAD / "payload-manifest.json").read_text())
        cls.symbols = {key: int(value, 16) for key, value in cls.manifest["symbols"].items()}

    def u32(self, va, image=None):
        return struct.unpack_from("<I", image or self.image, native.file_offset(va))[0]

    def u64(self, va, image=None):
        return struct.unpack_from("<Q", image or self.image, native.file_offset(va))[0]

    def test_identity_crc_and_receipted_diff(self):
        actual_sha = hashlib.sha256(self.image).hexdigest()
        assert_sha_pinned(self, actual_sha, self.expected_eg["sha256"],
                          "burst EG vs mapping receipt")
        if "ZF_BURST_OUT" not in os.environ and "ZF_BURST_BASE" not in os.environ:
            # Default checked fixture: also pin the exact candidate and base
            # so drift fails here with expected-vs-actual, not downstream.
            assert_sha_pinned(self, actual_sha, BURST_PINNED_SHA256,
                              "stand-alone burst candidate 02399e2f (burst-rebase-r1/build-final3)")
            assert_sha_pinned(self, hashlib.sha256(self.base).hexdigest(),
                              BURST_BASE_SHA256,
                              "stand-alone burst base 55ad3598 (firmware-native-raw-grade-r10)")
        self.assertEqual(len(self.image), native.EG_SIZE)
        self.assertEqual(binascii.crc_hqx(self.image, 0), 0)
        rows = self.mapping.get("patches", self.meta["patches"])
        owned = [(int(row["va"], 16), int(row["va"], 16) + row["bytes"])
                 for row in rows if not row["id"].startswith("EG CRC")]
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
        codes = self.meta.get('code_to_tenths', list(range(11)))
        for index, (tenths, label, item, event, _) in enumerate(native.D3_OPTIONS):
            row = rows_va + index * 44
            self.assertEqual(self.u32(row), label)
            # row+0x14 is an icon ID, never the GUI event.  F3 (bug-audit):
            # 0xFFFF is NOT no-icon here -- the icon accessor at 0x40338A1C
            # clamps id >= catalogue count (0xFFFF entries) to entry 0, the
            # hourglass.  Stock rows keep their real stock icons; added
            # rows use 0 (no icon).  Every non-zero icon must resolve to a
            # real catalogue entry (file catalogue at XIP 0x4311B9B0,
            # 0x18-byte entries: +4 length, +0x10 PNG VA).
            icon = self.u32(row + 0x14)
            self.assertNotEqual(icon, 0xFFFF)
            self.assertEqual(icon, native.D3_STOCK_ICONS.get(tenths, 0))
            if icon in native.D3_STOCK_ICONS.values():
                self.assertEqual(self.meta["rows"][index]["icon_id"], hex(icon))
            if icon:
                count = self.u32(native.lma(0x0A02822678))
                self.assertLess(icon, count)
                entry_off = native.file_offset(0x4311B9B0 + icon * 0x18)
                length, png = (struct.unpack_from("<I", self.base, entry_off + 4)[0],
                               struct.unpack_from("<Q", self.base, entry_off + 0x10)[0])
                self.assertGreater(length, 0)
                self.assertTrue(native.EG_BASE <= png < native.EG_BASE + len(self.base))
            self.assertEqual(self.u32(row + 0x18), item)
            self.assertEqual(self.u32(items_va + index * 8), item)
            code = codes.index(tenths)
            self.assertEqual(self.u32(items_va + index * 8 + 4), code)
            self.assertEqual(self.u32(values_va + code * 4),
                             event if tenths < 4 else 0xFFFF)
            event_list = self.u64(events_va + index * 8)
            self.assertTrue(0x43800000 <= event_list < 0x43900000)
        descriptor = native.lma(native.D3_DESCRIPTOR)
        self.assertEqual(self.u64(descriptor + 0x10), rows_va)
        self.assertEqual(self.u64(descriptor + 0x18), events_va)
        self.assertEqual(self.u32(descriptor + 0x20) & 0xFFFF, 11)
        self.assertEqual(self.u32(0x405351D4), 0x71002EBF)
        self.assertEqual(self.u32(0x405352AC), 0x52800161)
        self.assertEqual(self.u32(0x40535318), 0x52800161)
        if 'range_va' in self.meta:
            self.assertEqual(codes[:4], [0, 3, 5, 10])
            va = int(self.meta['range_va'], 16)
            self.assertEqual(self.u64(native.D3_RANGE_PTR), va)
            self.assertEqual(struct.unpack_from('<4I', self.image, native.file_offset(va)), (0, 10, 1, 1))

    def test_native_release_rows_and_event_handlers(self):
        descriptor = native.lma(native_release.RELEASE_DESCRIPTOR)
        rows = self.u64(descriptor + 0x10)
        events = self.u64(descriptor + 0x18)
        self.assertEqual(self.u32(descriptor + 0x20) & 0xFFFF, 9)
        for new_index, stock_index in enumerate((0, 1, 2, 3, 4, None, None, 5, 6)):
            if stock_index is not None:
                offset = native.file_offset(rows + new_index * 44)
                stock = native.file_offset(native_release.STOCK_ROWS + stock_index * 44)
                self.assertEqual(self.image[offset:offset + 44], self.base[stock:stock + 44])
                self.assertEqual(self.u64(events + new_index * 8),
                                 self.u64(native_release.STOCK_EVENTS + stock_index * 8, self.base))
        for index, fps, item, icon in ((5, 20, 0x469E, 0x7020), (6, 25, 0x469F, 0x7021)):
            row = rows + index * 44
            self.assertEqual(self.u32(row), native.RELEASE_TIDS[fps])
            self.assertEqual(self.u32(row + 0x14), icon)
            self.assertEqual(self.u32(row + 0x18), item)
            event = self.u64(events + index * 8)
            for slot in (0xA8, 0xC8, 0x168):
                self.assertEqual(self.u64(event + slot), self.symbols[f"release_commit_c{fps}"])

    def test_release_resolver_bound_compares_w0_not_w8(self):
        # Menu-lane defect (idx34 hang): the bound at 0x405FD6B0 must be
        # cmp w0,#9 (0x7100241F) -- w0 is the prop_get(0x06000205) return
        # and the index of the following item-map load.  The old
        # 0x7100251F (cmp w8,#9) compared a caller-clobbered register,
        # letting an out-of-range DS value scan past the 9-entry map.
        word = self.u32(0x405FD6B0)
        self.assertEqual(word, 0x7100241F)
        self.assertEqual((word >> 5) & 0x1F, 0)          # Rn = w0 (not w8)
        self.assertEqual((word >> 10) & 0xFFF, 9)        # imm12 = 9
        self.assertEqual(struct.unpack_from("<I", self.base,
                                            native.file_offset(0x405FD6B0))[0],
                         0x71001C1F)                     # stock cmp w0,#7
        # Functional: run the resolver at 0x405FD668 with prop_get stubbed
        # (0x06000204->0, 0x06000203->1, 0x06000205->value) and x8 poisoned
        # in both directions.  Valid 7/8 must resolve to C20/C25 items even
        # with x8=0xFFFF; invalid 9 must fall back to 0x2829 even with x8=0.
        item_map = int(self.meta["release"]["item_map_va"], 16)
        for ds_value, poison_x8, expected in (
                (7, 0xFFFF, 0x469E), (8, 0xFFFF, 0x469F),
                (9, 0, 0x2829), (100, 0, 0x2829), (0, 0xFFFF, self.u32(item_map))):
            values = {0x06000204: 0, 0x06000203: 1, 0x06000205: ds_value}
            seen = []
            def prop_get(cpu, values=values):
                cpu.x[0] = values[cpu.x[0] & 0xFFFFFFFF]
            def gate(cpu):
                cpu.x[0] = 0
            def set_current(cpu):
                seen.append(("current", cpu.x[1] & 0xFFFFFFFF))
            def set_checked(cpu):
                seen.append(("checked", cpu.x[1] & 0xFFFFFFFF, cpu.x[2] & 0xFFFFFFFF))
            cpu = interpreter.Cpu(self.image,
                                  {"x0": 0x5000, "x8": poison_x8, "x30": RET,
                                   "sp": 0xA0F000000}, {})
            cpu, pc = drive(cpu, 0x405FD668, {RET},
                            {0x403F6118: prop_get, 0x403B6CA4: gate,
                             0x403B8B30: set_current, 0x403B8BA0: set_checked})
            self.assertEqual(pc, RET)
            self.assertEqual(seen, [("current", expected), ("checked", expected, 1)],
                             f"ds={ds_value} x8={poison_x8:#x}")

    def test_release_values_and_shared_slot_contexts(self):
        entry = self.symbols["release_set_adapter"]
        # The adapter only translates the volatile derived engine submode
        # 0x1F26 (group 0x1F, flags=0) at the engine boundary.  The
        # persistent C20/C25 carrier 0x06000205 (group 2, flags=1) must
        # pass through unchanged -- see the registry/hydrate test below.
        for key, value, expected in ((0x1F26, 7, 6), (0x1F26, 8, 3), (0x1F26, 6, 6), (0x1F27, 7, 7),
                                     (0x06000205, 7, 7), (0x06000205, 8, 8), (0x06000205, 0, 0)):
            cpu = interpreter.Cpu(self.image, {"x0": key, "x1": value, "x30": RET}, {})
            pc = cpu.run(entry, {native_release.TYPED_SET + 4}, max_steps=32, keep_lr=True)
            self.assertEqual(pc, native_release.TYPED_SET + 4)
            self.assertEqual((cpu.x[8], cpu.x[1]), (key, expected))
        for slot, suffix, stock, caller, hook in ((40, "hold", 0x41018444, 0x40E6D6CC, "t_hook_hold"),
                                                  (41, "write", 0x406CA9C8, 0x40E67CB8, "t_hook_write")):
            target = self.symbols[f"slot{slot}_burst"]
            self.assertEqual(self.u64(native.lma(native_release.SLOT_TABLE + slot * 8)), target)
            burst = self.symbols[hook]
            for lr, expected in ((RET, stock), (caller, burst)):
                cpu = interpreter.Cpu(self.image, {"x0": 3, "x1": 5, "x2": 7, "x30": lr}, {})
                pc = cpu.run(target, {stock, burst}, max_steps=32, keep_lr=True)
                self.assertEqual(pc, expected, suffix)
                self.assertEqual((cpu.x[:3], cpu.x[30]), ([3, 5, 7], lr))

    def _branch_target(self, va):
        word = self.u32(va)
        self.assertEqual(word & 0xFC000000, 0x14000000, hex(va))
        imm = word & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        return va + imm * 4

    def test_tile_and_page_bridges_share_ds_02001945(self):
        # F4 (bug-audit): i-menu tile 0x40537398 wrote only legacy props
        # 0x143A+code=0x44; the native page writes DS 0x02001945.  Both
        # commit paths must now write BOTH stores with the same interval,
        # and the page commit must update the tile BB88 scratch word.
        release = self.meta.get("release") or {}
        bridge = release.get("tile_bridge")
        self.assertIsNotNone(
            bridge,
            f"tile_bridge missing from burst mapping: expected "
            f"release.tile_bridge in pinned candidate {BURST_PINNED_SHA256} "
            f"(burst-rebase-r1/build-final3, tile_bridge va 0x408e0340 / "
            f"page_va 0x408e0440); actual EG sha256 "
            f"{hashlib.sha256(self.image).hexdigest()} release keys "
            f"{sorted(release)}; fixture points at a pre-tile-bridge "
            f"artifact (e.g. combined-hh-burst-r2) -- re-pin to the "
            f"current burst candidate, do not skip this check")
        self.assertEqual(bridge.get("va"), "0x408e0340",
                         f"tile_bridge va drift: expected 0x408e0340 actual {bridge.get('va')}")
        self.assertEqual(bridge.get("page_va"), "0x408e0440",
                         f"page_bridge va drift: expected 0x408e0440 actual {bridge.get('page_va')}")
        tile_cave = int(bridge["va"], 16)
        page_cave = int(bridge["page_va"], 16)
        self.assertEqual(self._branch_target(native_release.TILE_HANDLER), tile_cave)
        self.assertEqual(self._branch_target(native_release.PAGE_COMMIT_TAIL), page_cave)
        bb88 = 0x0A0347BB88
        codes = self.meta.get("code_to_tenths", list(native.D3_CODE_TO_TENTHS))
        # tile -> DS + legacy, for every legacy (tenths) code incl. 11->Off
        for legacy in list(range(11)) + [11, 0xFFFF]:
            tenths = legacy if legacy <= 10 else 0
            calls = []
            def capture(cpu, calls=calls):
                calls.append((cpu.x[0] & 0xFFFFFFFF, cpu.x[1] & 0xFFFFFFFF))
            ram = ram_word(bb88, legacy, 2)
            cpu = interpreter.Cpu(self.image, {"x0": 0x1111, "x1": 0x2222,
                                               "x30": RET, "sp": 0xA0F000000}, ram)
            cpu, pc = drive(cpu, native_release.TILE_HANDLER, {RET},
                            {0x403F611C: capture})
            self.assertEqual(pc, RET)
            self.assertEqual(calls, [(native.D3_DS_PRE, codes.index(tenths)),
                                     (0x143A + tenths, 0x44)], f"legacy {legacy}")
        # native page -> DS + legacy + BB88, for every interval row.  The
        # DS code written here must equal the tile's DS code above for the
        # same tenths (codes.index(tenths) in both), i.e. one setting.
        rows_va = int(self.meta["rows_va"], 16)
        for index, (tenths, _, _, _, _) in enumerate(native.D3_OPTIONS):
            page, state, sub = 0xA0C000000, 0xA0C000100, 0xA0C000200
            ram = {}
            ram.update(ram_word(page, state, 8))
            ram.update(ram_word(state + 80, sub, 8))
            ram.update(ram_word(state + 88, 0, 2))
            ram.update(ram_word(state + 50, index, 2))
            ram.update(ram_word(sub + 16, rows_va, 8))
            calls = []
            def capture(cpu, calls=calls):
                calls.append((cpu.x[0] & 0xFFFFFFFF, cpu.x[1] & 0xFFFFFFFF))
            cpu = interpreter.Cpu(self.image, {"x0": page, "x30": RET,
                                               "sp": 0xA0F000000}, ram)
            cpu, pc = drive(cpu, 0x40535280, {RET}, {0x403F611C: capture})
            self.assertEqual(pc, RET)
            self.assertEqual(calls, [(native.D3_DS_PRE, codes.index(tenths)),
                                     (0x143A + tenths, 0x44)], f"tenths {tenths}")
            self.assertEqual(cpu.rd(bb88, 2), tenths)

    def test_c20_c25_persistent_carrier_registry_and_cold_hydrate(self):
        # Persistence audit F6/G-C1: the C20/C25 carrier is the persistent
        # 0x06000205 (group 2, flags=1, RAM 0x0A03E4A884), NOT the volatile
        # derived 0x1F26 (group 0x1F, flags=0).  Descriptor table base is
        # 0x43DC37C8 (0x43DC7D00 in an earlier brief is inside the table).
        def describe(prop):
            group, item = (prop >> 8) & 0xFF, prop & 0xFF
            goff = native.file_offset(0x43DDD7C0 + group * 0x30)
            length, ram_base, rom_base = struct.unpack_from("<I", self.base, goff)[0], \
                struct.unpack_from("<Q", self.base, goff + 8)[0], \
                struct.unpack_from("<Q", self.base, goff + 0x10)[0]
            desc_base, count = struct.unpack_from("<HH", self.base, goff + 0x18)
            flags = struct.unpack_from("<I", self.base, goff + 0x28)[0]
            self.assertTrue(length and item < count)
            desc_va = 0x43DC37C8 + (desc_base + item) * 0x18
            typ, size, ptr, aux = struct.unpack_from("<IIQQ", self.base,
                                                     native.file_offset(desc_va))
            rom = struct.unpack_from("<I", self.base,
                                     native.file_offset(rom_base + (ptr - ram_base)))[0]
            return {"group": group, "flags": flags, "desc_va": desc_va, "type": typ,
                    "size": size, "ptr": ptr, "aux": aux, "rom": rom,
                    "ram_base": ram_base, "rom_base": rom_base, "length": length}
        carrier = describe(0x06000205)
        self.assertEqual((carrier["desc_va"], carrier["type"], carrier["size"],
                          carrier["ptr"], carrier["rom"]),
                         (0x43DC4038, 9, 4, 0x0A03E4A884, 0))
        self.assertEqual(carrier["flags"] & 1, 1)  # in main SNOR record 0x10
        volatile = describe(0x1F26)
        self.assertEqual((volatile["ptr"], volatile["flags"] & 3), (0x0A03E5C250, 0))
        # release_commit_c20/c25 write the persistent carrier (7/8) via
        # SET_MULTI and never the volatile slot.
        for fps, expected in ((20, 7), (25, 8)):
            seen = {}
            def capture_multi(cpu, seen=seen):
                seen["ids"] = [int.from_bytes(bytes(cpu.rb(cpu.x[0] + i * 4 + j) for j in range(4)), "little")
                               for i in range(3)]
                seen["values"] = [int.from_bytes(bytes(cpu.rb(cpu.x[1] + i * 4 + j) for j in range(4)), "little")
                                  for i in range(3)]
                seen["count"] = cpu.x[2] & 0xFFFFFFFF
            cpu = interpreter.Cpu(self.image, {"x0": 0xA0C000000, "x30": RET,
                                               "sp": 0xA0F000000}, {})
            cpu, pc = drive(cpu, self.symbols[f"release_commit_c{fps}"], {RET},
                            {0x403F6148: capture_multi, 0x4061ACB4: lambda c: None})
            self.assertEqual(pc, RET)
            self.assertEqual(seen["ids"], [0x06000204, 0x06000203, 0x06000205])
            self.assertEqual(seen["values"], [0, 1, expected])
            self.assertEqual(seen["count"], 3)
            self.assertNotIn(0x1F26, seen["ids"])
        # Simulated cold hydrate (persist-audit SS1.3/SS8 G-C1, host model
        # only -- QEMU cold-boot remains the proof gate): RAM starts from
        # the ROM defaults image; the saved main record (flags&1 groups)
        # overlays group 2 with value 7, while volatile group 0x1F is not
        # in any saved record and resets to its ROM default.
        def cold_block(desc, saved_value=None):
            off = native.file_offset(desc["rom_base"])
            block = bytearray(self.base[off:off + desc["length"]])
            if saved_value is not None and desc["flags"] & 1:
                struct.pack_into("<I", block, desc["ptr"] - desc["ram_base"], saved_value)
            return struct.unpack_from("<I", block, desc["ptr"] - desc["ram_base"])[0]
        self.assertEqual(cold_block(carrier, 7), 7)
        self.assertEqual(cold_block(carrier, 8), 8)
        self.assertEqual(cold_block(volatile, 7), volatile["rom"])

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
        self.assertEqual(cpu.x[0], 0)
        ram.update(ram_word(native_release.STATE_CELL, fake, 8))
        cpu = run_cpu(self.image, self.symbols["zfb_st"], {}, ram)
        self.assertEqual(cpu.x[0], fake)
        ram.update(ram_word(fake, 0))
        cpu = run_cpu(self.image, self.symbols["zfb_st"], {}, ram)
        self.assertEqual(cpu.x[0], 0)

    def test_custom_text_ids_use_stock_zero_fallback(self):
        count = native.read_data_u32(self.base, native.D3_TEXT_COUNT_CELL)
        for tid in native.CUSTOM_TIDS.values():
            self.assertGreater(tid, count)
            self.assertGreater(tid, 2898)

    def test_page_label_tids_are_stock_range_and_not_page_rows(self):
        """The d3 rows use in-table TIDs; 0x10000+ is clamped to TID 0 by the page."""
        self.assertTrue(hasattr(native, "PAGE_TIDS"))
        labels, pages = native.native_page_row_labels(self.base)
        self.assertEqual(pages, 75)
        self.assertGreater(len(labels), 200)
        stock = {label for tenths, label, _, _, _ in native.D3_OPTIONS
                 if tenths in (0, 2, 3, 5, 10)}
        for tenths, tid in native.PAGE_TIDS.items():
            self.assertGreater(tid, 0)
            self.assertLessEqual(tid, native.MAX_STOCK_TID)
            self.assertNotIn(tid, labels, f"PAGE_TIDS[{tenths}] is a page row label")
            self.assertNotIn(tid, stock)
        rows_va = int(self.meta["rows_va"], 16)
        for index, (tenths, label, _, _, _) in enumerate(native.D3_OPTIONS):
            self.assertEqual(self.u32(rows_va + index * 44), label)
        for tid in native.PAGE_TIDS.values():
            self.assertNotIn(tid, {0x0721, 0x04F3, 0x079C, 0x0211, 0x079D})

    def test_page_labels_resolve_from_stock_native_pool_for_every_language(self):
        """Every language must return the interval label from the stock text table."""
        for language in range(native.LANGUAGE_COUNT):
            template = native.native_text(self.base, language, 0x079C).decode("utf-16le")
            for tenths, tid in native.PAGE_TIDS.items():
                expected = template.replace("3", str(tenths))
                got = native.native_text(self.image, language, tid).decode("utf-16le")
                self.assertEqual(got.rstrip(" "), expected, (language, hex(tid)))
                self.assertEqual(len(got.encode("utf-16le")),
                                 len(native.native_text(self.base, language, tid)))
                # The original stock message is replaced, not left in place.
                self.assertNotEqual(native.native_text(self.base, language, tid),
                                    native.native_text(self.image, language, tid))

    def test_stock_cumulative_offset_tables_are_unchanged(self):
        """Same-length pool rewrites must not move any cumulative text boundary."""
        for language in range(native.LANGUAGE_COUNT):
            table = native.read_u64(self.base, native.OFFSET_TABLES + language * 8)
            start = native.file_offset(table)
            end = start + (native.MAX_STOCK_TID + 2) * 4
            self.assertEqual(self.image[start:end], self.base[start:end],
                             f"offset table {language} moved")
            pool = native.read_u64(self.base, native.POOL_TABLES + language * 8)
            self.assertEqual(self.image[native.file_offset(pool):native.file_offset(pool) + 8],
                             self.base[native.file_offset(pool):native.file_offset(pool) + 8])

    def test_text_index_is_coherent_for_every_language_and_custom_tid(self):
        index_va = int(self.meta["text_index_va"], 16)
        count = len(native.CUSTOM_TIDS) + len(native.RELEASE_TIDS)
        self.assertEqual(count, 8)
        pool_lo = index_va + 29 * count * 8
        pool_hi = native.D3_DATA_VA + self.meta["bytes"]
        seen = set()
        for language in range(29):
            template = native.native_text(self.base, language, 0x079C).decode("utf-16le")
            release = native.native_text(self.base, language, 0x0837).decode("utf-16le")
            expected = [template.replace("3", str(t)).encode("utf-16le")
                        for t in native.CUSTOM_TIDS]
            expected += [release.replace("C15", f"C{fps}").encode("utf-16le")
                         for fps in native.RELEASE_TIDS]
            for slot, want in enumerate(expected):
                off = native.file_offset(index_va + (language * count + slot) * 8)
                ptr, length = struct.unpack_from("<II", self.image, off)
                self.assertGreaterEqual(ptr, pool_lo)
                self.assertEqual(ptr % 2, 0)
                self.assertEqual(length, len(want))
                self.assertLessEqual(ptr + length, pool_hi)
                got = self.image[native.file_offset(ptr):native.file_offset(ptr) + length]
                self.assertEqual(got, want, (language, slot))
                seen.add((ptr, length))
        self.assertEqual(len(seen), 29 * count)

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

    def test_global_text_resolver_custom_and_qmenu_chain(self):
        stub = native.file_offset(native.TEXT_GLOBAL_STUB_VA)
        if not any(self.image[stub:stub + 64]):
            raise unittest.SkipTest("artifact predates the global text stub")
        out = 0xA0D000000
        for language in (1, 29):
            for tenths, tid in native.CUSTOM_TIDS.items():
                registers = {"x0": language, "x1": tid, "x2": out, "x3": out + 8,
                             "x9": 9, "x10": 10, "x11": 11, "x12": 12, "x30": RET,
                             "sp": 0xA0F000000}
                cpu = interpreter.Cpu(self.image, registers, {})
                self.assertEqual(cpu.run(native.TEXT_GLOBAL_STUB_VA, {RET}, max_steps=200,
                                         keep_lr=True), RET)
                ptr, length = cpu.rd(out, 8), cpu.rd(out + 8, 4)
                got = bytes(cpu.rb(ptr + i) for i in range(length)).decode("utf-16le")
                template = native.native_text(self.base, 1 if language >= 29 else language, 0x079C).decode("utf-16le")
                self.assertEqual(got, template.replace("3", str(tenths)))
                self.assertEqual([cpu.x[i] for i in (9, 10, 11, 12)], [9, 10, 11, 12])
        registers = {"x0": 1, "x1": 0x079C, "x2": out, "x3": out + 8,
                     "x30": RET, "sp": 0xA0F000000}
        cpu = interpreter.Cpu(self.image, registers, {})
        self.assertEqual(cpu.run(native.TEXT_GLOBAL_STUB_VA, {0x401E7EBC, RET},
                                 max_steps=200, keep_lr=True), 0x401E7EBC)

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
            codes = self.meta.get('code_to_tenths', list(range(11)))
            self.assertEqual(cpu.x[1] & 0xFFFFFFFF, codes.index(tenths))

    def test_native_summary_uses_persisted_code(self):
        codes = self.meta.get('code_to_tenths', list(range(11)))
        for code, tenths in enumerate(codes + [0]):
            page, widget = 0xA0D100000, 0xA0D100100

            def get_pre_count(cpu):
                self.assertEqual(cpu.x[0], native.D3_DS_PRE)
                cpu.x[0] = code

            def find_pre_row(cpu):
                self.assertEqual((cpu.x[0], cpu.x[1]), (page, 0x3517))
                cpu.x[0] = widget

            cpu = interpreter.Cpu(self.image, {'x0': page, 'x30': RET}, {})
            cpu, pc = drive(cpu, 0x405351A0, {0x40400458},
                            {0x403F6118: get_pre_count, 0x40514C00: find_pre_row})
            self.assertEqual(pc, 0x40400458)
            event = native.D3_OPTIONS[tenths][3] if code < len(codes) and tenths < 4 else 0xFFFF
            if code >= len(codes):
                event = 0
            self.assertEqual((cpu.x[0], cpu.x[1]), (widget, event))

    def test_pre_count_consumers_machine_code(self):
        codes = self.meta.get('code_to_tenths', list(range(11)))
        for name, fps in (("t_pre_c15", 15), ("t_pre_c30", 30)):
            for code, tenths in enumerate(codes + [0]):
                ram = ram_word(0x0A03E4F18C, code)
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
        blockers = " ".join(self.mapping["blockers"])
        if self.mapping.get("hh"):
            self.assertIn("H/H+", blockers)
        else:
            self.assertIn("bit-depth", blockers)
        self.assertIn("QEMU", blockers)


RET_COMBINED = 0xDEAD0000


@unittest.skipUnless(COMBINED_EG.exists() and COMBINED_BASE.exists()
                     and (COMBINED_OUT / "mapping.json").is_file(),
                     "checked combined H/H+ burst artifacts not built")
class CombinedHhBurst(unittest.TestCase):
    """Behavioral tests for the combined H/H+ submenu + native burst EG."""

    @classmethod
    def setUpClass(cls):
        mapping = json.loads((COMBINED_OUT / "mapping.json").read_text())
        if "hh" not in mapping:
            raise unittest.SkipTest(
                f"artifact predates the combined H/H+ build: expected hh "
                f"in {COMBINED_OUT}/mapping.json (pinned combined "
                f"{COMBINED_PINNED_SHA256}), actual keys {sorted(mapping)}")
        extend_interpreter()
        cls.image = COMBINED_EG.read_bytes()
        cls.base = COMBINED_BASE.read_bytes()
        cls.mapping = mapping
        cls.hh = mapping["hh"]
        cls.d3 = mapping["d3"]
        cls.layout = {key: int(value, 16) for key, value in cls.hh["layout"].items()}
        cls.copy_end = int(cls.hh["copy_end"], 16)

    def u16(self, va):
        return struct.unpack_from("<H", self.image, native.file_offset(va))[0]

    def u32(self, va, image=None):
        return struct.unpack_from("<I", image or self.image, native.file_offset(va))[0]

    def u64(self, va, image=None):
        return struct.unpack_from("<Q", image or self.image, native.file_offset(va))[0]

    def _text(self, stub_va, language, tid):
        out = 0xA0D000000
        cpu = interpreter.Cpu(self.image, {
            "x0": language, "x1": tid, "x2": out, "x3": out + 8,
            "x9": 9, "x10": 10, "x11": 11, "x12": 12, "x13": 13,
            "x30": RET_COMBINED, "sp": 0xA0F000000}, {})
        self.assertEqual(cpu.run(stub_va, {RET_COMBINED}, max_steps=200, keep_lr=True),
                         RET_COMBINED)
        ptr, length = cpu.rd(out, 8), cpu.rd(out + 8, 4)
        return bytes(cpu.rb(ptr + i) for i in range(length)).decode("utf-16le"), cpu

    # ---- both stubs, every custom TID, all languages ---------------------
    def test_both_text_stubs_resolve_all_custom_tids(self):
        stubs = (native.TEXT_GLOBAL_STUB_VA, native.TEXT_STUB_VA)
        count = native.read_data_u32(self.base, native.D3_TEXT_COUNT_CELL)
        for stub in stubs:
            for language in (0, 1, 14, 28):
                template = native.native_text(self.base, language, 0x079C).decode("utf-16le")
                release = native.native_text(self.base, language, 0x0837).decode("utf-16le")
                for tenths, tid in sorted(native.CUSTOM_TIDS.items()):
                    got, _ = self._text(stub, language, tid)
                    self.assertEqual(got, template.replace("3", str(tenths)),
                                     (hex(stub), language, hex(tid)))
                for fps, tid in sorted(native.RELEASE_TIDS.items()):
                    got, _ = self._text(stub, language, tid)
                    self.assertEqual(got, release.replace("C15", f"C{fps}"),
                                     (hex(stub), language, hex(tid)))
                for tid, want in zip(hh_native.TEXT_TIDS, hh_native.TEXTS):
                    got, _ = self._text(stub, language, tid)
                    self.assertEqual(got, want, (hex(stub), language, hex(tid)))
            # language clamp for the d3 table and language independence for H/H+
            got, _ = self._text(stub, 29, native.CUSTOM_TIDS[1])
            self.assertEqual(got, native.native_text(self.base, 1, 0x079C)
                             .decode("utf-16le").replace("3", "1"))
            for language in (29, 200):
                got, _ = self._text(stub, language, hh_native.TEXT_TIDS[2])
                self.assertEqual(got, hh_native.TEXTS[2])
        for tid in list(native.CUSTOM_TIDS.values()) + list(native.RELEASE_TIDS.values()):
            self.assertGreater(tid, count, "custom d3 TID must exceed the native string count")

    def test_text_stubs_preserve_scratch_registers_and_fall_through(self):
        out = 0xA0D000000
        # custom lookups keep the caller's scratch registers intact
        for stub, kept in ((native.TEXT_GLOBAL_STUB_VA, (9, 10, 11, 12)),
                           (native.TEXT_STUB_VA, (10, 11, 12, 13))):
            for tid in (native.CUSTOM_TIDS[1], hh_native.TEXT_TIDS[0]):
                _, cpu = self._text(stub, 1, tid)
                self.assertEqual([cpu.x[i] for i in kept], list(kept), hex(stub))
        # every stock TID keeps the qmenu/ProRes/language chain
        for tid in (0x0721, 0x079C, 0x0837, 0x10010, 0x600F, 0x6014):
            cpu = interpreter.Cpu(self.image, {
                "x0": 1, "x1": tid, "x2": out, "x3": out + 8, "x8": 0x437C3E40,
                "x9": 6, "x10": 10, "x11": 11, "x12": 12,
                "x30": RET_COMBINED, "sp": 0xA0F000000}, {})
            pc = cpu.run(native.TEXT_GLOBAL_STUB_VA, {0x401E7EBC, RET_COMBINED},
                         max_steps=200, keep_lr=True)
            self.assertEqual(pc, 0x401E7EBC, hex(tid))
            self.assertEqual((cpu.x[8], cpu.x[9], cpu.x[10], cpu.x[11], cpu.x[12]),
                             (0x437C3E40, 6, 10, 11, 12))
        # the local store stub keeps the stock x8/w9 and stores them via x2/x3
        for tid in (0x0721, 0x079C, 0x0837, 0x10010):
            cpu = interpreter.Cpu(self.image, {
                "x0": 1, "x1": tid, "x2": out, "x3": out + 8, "x8": 0x437C3E40,
                "x9": 6, "x10": 10, "x30": RET_COMBINED, "sp": 0xA0F000000}, {})
            self.assertEqual(cpu.run(native.TEXT_STUB_VA, {RET_COMBINED},
                                     max_steps=200, keep_lr=True), RET_COMBINED)
            self.assertEqual((cpu.rd(out, 8), cpu.rd(out + 8, 4)), (0x437C3E40, 6),
                             hex(tid))

    # ---- H/H+ submenu wiring --------------------------------------------
    def test_hh_stock_page_and_parent_row(self):
        do = hh_native._doff(hh_native.STOCK_DESCRIPTOR)
        rows = self.layout["rows"]
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x08)[0], self.layout["aux"])
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x10)[0], rows)
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x18)[0], self.layout["events"])
        count = struct.unpack_from("<I", self.image, do + 0x20)[0]
        self.assertEqual((count & 0xFFFF, count & 0xFFFF0000), (4, 0x004C0000))
        labels = [self.u32(rows + i * 44) for i in range(4)]
        items = [self.u32(rows + i * 44 + 0x18) for i in range(4)]
        self.assertEqual(labels, [0x637, 0x638, 0x639, hh_native.PARENT_ROW["label_tid"]])
        self.assertEqual(items, [0x28AB, 0x2BE9, 0x2BEA, hh_native.PARENT_ROW["item_id"]])
        events = [self.u64(self.layout["events"] + i * 8) for i in range(4)]
        self.assertEqual(events[:3], [0x43C13CB8, 0x43C13EB8, 0x43C140B8])
        self.assertEqual(events[3], self.layout["parent_tab"])
        tab = self.layout["parent_tab"]
        for off in (0xA8, 0xC8, 0x168):
            self.assertEqual(self.u64(tab + off), hh_native.PARENT_SELECT_HANDLER)
        for off in (0xB8, 0xD8, 0x178):
            self.assertEqual(self.u32(tab + off), hh_native.SUBMENU_PAGE_FIELD)
        self.assertEqual(hh_native.SUBMENU_PAGE_FIELD, 0x1E2)

    def test_hh_submenu_page_registration_and_rows(self):
        reg = hh_native.SUBMENU_REGISTRY
        self.assertEqual(self.u64(reg + 0x08), hh_native.SUBMENU_DESCRIPTOR)
        self.assertEqual(self.u64(reg + 0x18), (hh_native.SUBMENU_PAGE << 16) | 2)
        self.assertEqual(self.u64(reg + 0x40), self.layout["vtable"])
        do = hh_native._doff(hh_native.SUBMENU_DESCRIPTOR)
        self.assertEqual(struct.unpack_from("<I", self.image, do)[0], hh_native.SUBMENU_MAGIC)
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x08)[0],
                         self.layout["sub_aux"])
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x10)[0],
                         self.layout["sub_rows"])
        self.assertEqual(struct.unpack_from("<Q", self.image, do + 0x18)[0],
                         self.layout["sub_events"])
        self.assertEqual(struct.unpack_from("<I", self.image, do + 0x20)[0] & 0xFFFF, 3)
        vt = self.layout["vtable"]
        slots = [self.u64(vt + i * 8) for i in range(8)]
        self.assertEqual(slots[0], self.layout["summary"])
        self.assertEqual(slots[1:], list(hh_native.SUBMENU_HANDLER_SLOTS[1:]))
        rows = self.layout["sub_rows"]
        self.assertEqual([self.u32(rows + i * 44) for i in range(3)],
                         [0x6031, 0x6032, 0x6033])
        self.assertEqual([self.u32(rows + i * 44 + 0x18) for i in range(3)],
                         [0x46A1, 0x46A2, 0x46A3])
        self.assertEqual([self.u32(rows + i * 44 + 0x14) for i in range(3)],
                         [0xC0B, 0xC0C, 0x14E3])
        self.assertEqual([self.u32(rows + i * 44 + 4) for i in range(3)], [0xFFFF] * 3)
        events = [self.u64(self.layout["sub_events"] + i * 8) for i in range(3)]
        self.assertEqual(events, [self.layout["sub_tab"]] * 3)
        tab = self.layout["sub_tab"]
        for off in (0xA8, 0xC8, 0x168):
            self.assertEqual(self.u64(tab + off), self.layout["commit"])

    def test_hh_labels_table_and_aux(self):
        table, strings_va = self.layout["text_table"], self.layout["text_strings"]
        end = self.layout["text_strings_end"]
        for index, (tid, want) in enumerate(zip(hh_native.TEXT_TIDS, hh_native.TEXTS)):
            ptr, length, pad = struct.unpack_from("<QII", self.image,
                                                  native.file_offset(table + index * 16))
            self.assertEqual(pad, 0)
            self.assertGreaterEqual(ptr, strings_va)
            self.assertLessEqual(ptr + length, end)
            self.assertEqual(self.image[native.file_offset(ptr):native.file_offset(ptr) + length]
                             .decode("utf-16le"), want)
        stock = self.base[native.file_offset(hh_native.STOCK_AUX):][:4 * 68]
        aux = self.layout["aux"]
        self.assertEqual(self.image[native.file_offset(aux):][:4 * 68], stock)
        self.assertEqual(self.image[native.file_offset(aux + 4 * 68):][:68], stock[68:2 * 68])
        sub_aux = self.layout["sub_aux"]
        stock_sub = self.base[native.file_offset(hh_native.SUBMENU_AUX):][:5 * 68]
        self.assertEqual(self.image[native.file_offset(sub_aux):][:68], stock_sub[:68])
        # Entry 2 word 0 is the blank-prefix TID (hh_depth.PREFIX_BLANK_TID,
        # replacing the stock 0x0F6A "f3" prefix); everything else is stock.
        expected_sub = bytearray(stock_sub)
        struct.pack_into("<I", expected_sub, 2 * 68, hh_native.PREFIX_BLANK_TID)
        self.assertEqual(self.image[native.file_offset(sub_aux + 72):][:5 * 68 - 72],
                         bytes(expected_sub[72:]))
        self.assertEqual(self.u32(sub_aux + 68), 0x6030)

    def test_hh_parent_row_summary_hook_is_installed(self):
        site = hh_native.PARENT_SUMMARY_SITE
        word = self.u32(site)
        self.assertEqual(word & 0xFC000000, 0x14000000)
        imm = word & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        self.assertEqual(site + (imm << 2), self.layout["parent_hook"])
        self.assertEqual(self.u32(self.layout["parent_hook"]), 0xA9BC07E0)
        for off, link, target in hh_native.PARENT_HOOK_BRANCHES:
            word = self.u32(self.layout["parent_hook"] + off)
            self.assertEqual(word & 0xFC000000, 0x94000000 if link else 0x14000000)
            imm = word & 0x03FFFFFF
            if imm & 0x02000000:
                imm -= 0x04000000
            self.assertEqual(self.layout["parent_hook"] + off + (imm << 2), target)

    def _run_summary(self, carrier):
        im = bytearray(self.image)

        def put(va, data):
            offset = native.file_offset(va)
            im[offset:offset + len(data)] = data

        put(0x403F6118, struct.pack("<II", 0x52800000 | ((carrier & 0xFFFF) << 5),
                                    0xD65F03C0))
        put(0x403B6CA4, struct.pack("<II", 0x52800000, 0xD65F03C0))
        put(0x403B8B30, struct.pack("<I", 0xD65F03C0))
        put(0x403B8BA0, struct.pack("<I", 0xD65F03C0))
        cpu = interpreter.Cpu(bytes(im), {"x0": 0x5000, "x30": RET_COMBINED,
                                          "sp": 0xA0F000000}, {})
        self.assertEqual(cpu.run(self.layout["summary"], {RET_COMBINED},
                                 max_steps=200, keep_lr=True), RET_COMBINED)
        return cpu

    def test_hh_summary_mapping_still_works(self):
        for carrier, item in ((1, 0x46A1), (2, 0x46A2), (3, 0x46A3),
                              (0, 0x46A1), (4, 0x46A1), (0xFFFFFFFF, 0x46A1)):
            cpu = self._run_summary(carrier)
            self.assertEqual(cpu.x[0], 0x5000)
            self.assertEqual(cpu.x[1] & 0xFFFFFFFF, item)
            self.assertEqual(cpu.x[2] & 0xFFFFFFFF, 1)

    def _run_commit(self, item, cursor=0, base=0):
        im = bytearray(self.image)
        offset = native.file_offset(0x403F611C)
        im[offset:offset + 4] = struct.pack("<I", 0xD65F03C0)
        ram = {}

        def wr(address, value, size=8):
            for i in range(size):
                ram[address + i] = (value >> (8 * i)) & 0xFF

        wr(0x5000, 0x6100)
        wr(0x6100 + 0x50, 0x6200)
        wr(0x6100 + 0x58, cursor, 2)
        wr(0x6100 + 0x32, base, 2)
        wr(0x6200 + 0x10, 0x7000)
        wr(0x7000 + (base + cursor) * 44 + 0x18, item, 4)
        cpu = interpreter.Cpu(bytes(im), {"x0": 0x5000, "x30": RET_COMBINED,
                                          "sp": 0xA0F000000}, ram)
        self.assertEqual(cpu.run(self.layout["commit"], {RET_COMBINED},
                                 max_steps=200, keep_lr=True), RET_COMBINED)
        return cpu

    def test_hh_commit_still_works(self):
        for item, value in ((0x46A1, 1), (0x46A2, 2), (0x46A3, 3)):
            cpu = self._run_commit(item)
            self.assertEqual(cpu.x[0] & 0xFFFFFFFF, depth.CARRIER_DSID)
            self.assertEqual(cpu.x[1] & 0xFFFFFFFF, value)
        cpu = self._run_commit(0x46A2, cursor=1, base=4)
        self.assertEqual(cpu.x[1] & 0xFFFFFFFF, 2)
        cpu = self._run_commit(0x1234)
        self.assertNotEqual(cpu.x[0] & 0xFFFFFFFF, 0x0600040B)

    def test_hh_consumer_gate_still_works(self):
        table = struct.pack("<12I", 128, 144, 71, 89, 106, 121, 71, 89, 100, 152, 66, 120)
        stock = 0x0A02B71FD0

        def rw(address, value):
            return {address + i: (value >> (8 * i)) & 0xFF for i in range(4)}

        def load(carrier, quality, submode, row, col):
            ram = {**rw(0x0A03E4AB30, carrier), **rw(0x0A03E4AB14, quality),
                   **rw(0x0A03E5C250, submode),
                   **{stock + i: table[i] for i in range(48)}}
            cpu = interpreter.Cpu(self.image, {"x8": stock + row * 16, "x12": stock,
                                               "w3": col, "x30": RET_COMBINED,
                                               "sp": 0xA0F000000}, ram)
            cpu.run(self.layout["cave"], {RET_COMBINED}, max_steps=200, keep_lr=True)
            return cpu.x[19] & 0xFFFFFFFF

        self.assertEqual(load(2, 1, 1, 0, 0), 71)
        self.assertEqual(load(2, 1, 1, 0, 1), 144)
        self.assertEqual(load(3, 1, 2, 2, 2), 62)
        self.assertEqual(load(1, 1, 1, 0, 0), 128)
        self.assertEqual(load(2, 3, 1, 0, 0), 128)
        self.assertEqual(load(2, 1, 0, 0, 0), 128)
        # both interval load sites branch to the rebased gate
        for site in hh_native.LOAD_SITES:
            word = self.u32(site)
            imm = word & 0x03FFFFFF
            if imm & 0x02000000:
                imm -= 0x04000000
            self.assertEqual(site + (imm << 2), self.layout["cave"])

    # ---- layout / integrity ---------------------------------------------
    def test_combined_ranges_do_not_overlap_and_copy_covers_both(self):
        ranges = [(name, int(lo, 16), int(hi, 16)) for lo, hi, name in self.hh["ranges"]]
        data = [row for row in ranges if row[0] not in ("hh-local-stub", "hh-dispatch-stub")]
        stub_slots = {"hh-local-stub": (native.TEXT_STUB_VA, native.TEXT_GLOBAL_STUB_VA),
                      "hh-dispatch-stub": (native.TEXT_GLOBAL_STUB_VA, 0x408DF000)}
        for name, lo, hi in data:
            self.assertLess(lo, hi)
            self.assertLessEqual(hi, self.copy_end, name)
        for i, (name, lo, hi) in enumerate(data):
            for name2, lo2, hi2 in data[i + 1:]:
                self.assertFalse(lo < hi2 and lo2 < hi, f"{name} overlaps {name2}")
        for name, lo, hi in ranges:
            if name in stub_slots:
                slot_lo, slot_hi = stub_slots[name]
                self.assertGreaterEqual(lo, slot_lo)
                self.assertLessEqual(hi, slot_hi)
        reserved = [(name, int(lo, 16), int(hi, 16)) for lo, hi, name in self.hh["reserved"]]
        for name, lo, hi in reserved:
            self.assertLessEqual(hi, self.copy_end, name)
            if name in ("burst-local-slot", "burst-dispatch-slot"):
                continue
            for dname, dlo, dhi in data:
                self.assertFalse(dlo < hi and lo < dhi, f"{dname} overlaps {name}")
        # d3 data and its text index stay below the H/H+ block
        d3_end = native.D3_DATA_VA + self.d3["bytes"]
        self.assertLessEqual(d3_end, self.layout["rows"])
        self.assertLess(int(self.d3["text_index_va"], 16), self.layout["rows"])
        # the Window-2 endpoint covers everything
        self.assertEqual(self.image[native.file_offset(native.COPY_END_SITE):
                                    native.file_offset(native.COPY_END_SITE) + 8],
                         native.fwlib.movz_movk(8, self.copy_end))

    def test_combined_builds_twice_identically(self):
        if not shutil.which("aarch64-elf-as"):
            raise unittest.SkipTest("aarch64 binutils absent")
        if not (COMBINED_PAYLOAD / "payload-manifest.json").is_file():
            raise unittest.SkipTest("payload artifacts absent")
        if not COMBINED_BASE.is_file():
            raise unittest.SkipTest("phase-1 base absent")
        import build_native
        base = COMBINED_BASE.read_bytes()
        assert_sha_pinned(self, hashlib.sha256(base).hexdigest(),
                          COMBINED_BASE_SHA256,
                          "combined base 6ee5199f (phase1-video-r2)")
        results = []
        with tempfile.TemporaryDirectory() as tmp:
            for index in range(2):
                workdir = Path(tmp) / f"obj{index}"
                workdir.mkdir()
                results.append(build_native.build_eg(base, hashlib.sha256(base).hexdigest(),
                                                     COMBINED_PAYLOAD, workdir, "aarch64-elf-", True))
        first, second = results
        self.assertEqual(first["eg"], second["eg"])
        self.assertEqual(binascii.crc_hqx(first["eg"], 0), 0)
        # Pinned combined candidate (burst-rebase-r1/phase1-combined-check).
        assert_sha_pinned(self, hashlib.sha256(first["eg"]).hexdigest(),
                          COMBINED_PINNED_SHA256,
                          "combined burst+H/H+ candidate ca460ef3")
        assert_sha_pinned(self, hashlib.sha256(first["burst"]).hexdigest(),
                          hh_native.COMBINED_BURST_SHA,
                          "combined burst intermediate 9ca33cbf")
        # fail closed on any moved preimage: hook, copy endpoint, CRC, foreign base
        self.assertRaises(ValueError, hh_native.apply_combined, self.base,
                          b"\x00" * 4, b"\x00" * 4)
        for offset, name in ((native.file_offset(0x40338EE8), "global hook"),
                             (native.file_offset(0x40338F48), "local hook"),
                             (native.file_offset(native.COPY_END_SITE), "copy end")):
            mutated = bytearray(first["burst"])
            mutated[offset] ^= 0x01
            old = hh_native.COMBINED_BURST_SHA
            try:
                hh_native.COMBINED_BURST_SHA = hashlib.sha256(bytes(mutated)).hexdigest()
                with self.assertRaises(ValueError, msg=name):
                    hh_native.apply_combined(bytes(mutated), first["dispatch"],
                                             first["local"], reserved=first["reserved"])
            finally:
                hh_native.COMBINED_BURST_SHA = old


if __name__ == "__main__":
    unittest.main(verbosity=2)
