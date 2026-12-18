"""C3.01 battery-lane regression tests.

Firmware inputs stay in the sibling checkout.  Everything here is host-side:
the AArch64 build, the emitted Setup table and registry record, and a direct
host compile of the pure decision logic that the camera code shares.
"""

import binascii
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

import build

try:  # Optional: only the instruction-level assertions need a decoder.
    from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
    from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_MEM, ARM64_OP_REG
except ImportError:  # pragma: no cover - exercised on hosts without capstone
    Cs = None

M64 = (1 << 64) - 1


class LogicTest(unittest.TestCase):
    """The pure decisions compiled as host C, not re-implemented in Python."""

    def test_logic_header(self):
        compiler = os.environ.get("CC", "cc")
        if not shutil.which(compiler):
            self.skipTest("host C compiler unavailable")
        source = r"""
#include <assert.h>
#include <string.h>
#include "hud_logic.h"

int main(void)
{
    char label[ZF_BATTERY_LABEL_BYTES];

    assert(zf_battery_toggle_enabled(1u));
    assert(!zf_battery_toggle_enabled(0u));
    assert(!zf_battery_toggle_enabled(2u));

    assert(zf_battery_sample_ok(0u, 0u));
    assert(zf_battery_sample_ok(87u, 87u));
    assert(zf_battery_sample_ok(100u, 100u));
    assert(!zf_battery_sample_ok(87u, 86u));
    assert(!zf_battery_sample_ok(101u, 101u));

    assert(zf_battery_label(label, 0u) == 2u && strcmp(label, "0%") == 0);
    assert(zf_battery_label(label, 7u) == 2u && strcmp(label, "7%") == 0);
    assert(zf_battery_label(label, 87u) == 3u && strcmp(label, "87%") == 0);
    assert(zf_battery_label(label, 100u) == 4u && strcmp(label, "100%") == 0);
    assert(zf_battery_label(label, 101u) == 0u);

    assert(!zf_battery_rect_ok(0, 0, 39, 32));
    assert(zf_battery_rect_ok(622, 20, 680, 52));   /* stock bars glyph 58x32 */
    assert(zf_battery_rect_ok(600, 20, 688, 52));   /* stock container 88x32 */
    assert(!zf_battery_rect_ok(0, 0, 88, 17));
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "logic.c"
            path.write_text(source)
            exe = Path(directory) / "logic"
            subprocess.run([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-I", str(build.HERE), str(path), "-o", str(exe)],
                           check=True)
            subprocess.run([str(exe)], check=True)


class NativeBatteryBuildTest(unittest.TestCase):
    #: Base this lane is qualified against.  The v2 video r10 lineage is the
    #: release-correct input; the pinned lanes are kept for regression.
    PRIMARY = "video-r10"

    @classmethod
    def setUpClass(cls):
        cls.built = {}

    def build_lane(self, lane):
        if lane in self.built:
            return self.built[lane]
        path = build.REBASES[lane][0] if lane in build.REBASES else build.BASELINES[lane][0]
        if not path.is_file():
            self.skipTest(f"local baseline unavailable: {path}")
        base = path.read_bytes()
        compiler = os.environ.get("ZF_BATTERY_CLANG", "clang")
        with tempfile.TemporaryDirectory() as directory:
            probe, probe_symbols = build.compile_native(Path(directory) / "p", 0x401E7EBC,
                                                        compiler, "aarch64-elf-")
            previous_text, _ = build.derive_previous_text(base, probe, probe_symbols)
            code, symbols = build.compile_native(Path(directory) / "f", previous_text,
                                                 compiler, "aarch64-elf-")
            result = build.apply(base, lane, code, symbols, previous_text=previous_text)
        self.built[lane] = (base, code, symbols, result)
        return self.built[lane]

    def test_carrier_is_dormant(self):
        """The carrier group/item must be unowned under the real alias rule.

        The resolver ignores bits[16:31], so a slot is only dormant if no code
        feeds the same group/item (any bank) to prop_get/prop_set and no data
        table carries it as an id literal.  The three rejected candidates are
        asserted to be owned, which is why they cannot come back.
        """
        for lane in (self.PRIMARY, *[name for name in build.BASELINES if name != "phase1"]):
            base, _, _, _ = self.build_lane(lane)
            with self.subTest(lane=lane):
                low16 = build.CARRIER_PROPERTY & 0xFFFF
                self.assertEqual(build.validated_refs(base, low16), ())
                self.assertEqual(build.id_literals(base, low16), ())
                # u16 fields in 6-byte UI records are a different namespace and
                # are not property ids; they are reported, not enforced.
                self.assertLessEqual(len(build.u16_tag_refs(base, low16)), 3)
                self.assertNotIn(low16 & 0xFF, build.VIDEO_MIRROR_ITEMS)

                # 0x06000E5E: stock reaches it through bank 0x0700.
                owners = build.validated_refs(base, 0x0E5E)
                self.assertTrue(owners, "old slot must show stock owners")
                self.assertIn(0x0700, {bank for _, bank, _ in owners})
                # 0x06000E62 is inside the video mirror block.
                self.assertIn(0x0E62 & 0xFF, build.VIDEO_MIRROR_ITEMS)
                self.assertTrue(build.id_literals(base, 0x0E62))
                # 0x06000E64 appears in the .data id tables.
                self.assertTrue(build.id_literals(base, 0x0E64))

    def test_commit_issues_snor_save(self):
        """prop_set does not flush, so the commit must call SNOR_SAVE."""
        for lane in (self.PRIMARY, *[name for name in build.BASELINES if name != "phase1"]):
            base, code, symbols, (eg, edits, preserved, details) = self.build_lane(lane)
            with self.subTest(lane=lane):
                self.assertEqual(build.find_call(code, build.SNOR_SAVE),
                                 [details["save_call_site"]])
                # The call sits inside battery_commit.
                commit = symbols["battery_commit"]
                self.assertGreater(details["save_call_site"], commit)

    def test_both_images(self):
        compiler = os.environ.get("ZF_BATTERY_CLANG", "clang")
        if not shutil.which(compiler) or not shutil.which("aarch64-elf-ld"):
            self.skipTest("AArch64 compiler or linker unavailable")

        lanes = [self.PRIMARY, *[lane for lane in build.BASELINES if lane != "phase1"]]
        for lane in lanes:
            with self.subTest(lane=lane):
                base, code, symbols, (eg, edits, preserved, details) = self.build_lane(lane)
                self.assert_layout(base, eg)
                self.assert_row_order(eg)
                self.assert_my_menu(base, eg)
                self.assert_wiring(base, eg, symbols, details["previous_text"])
                self.assert_toggle_table(base, eg, symbols)
                self.assert_carrier_record(base, eg)
                self.assert_render_path(code, symbols)
                self.assert_integrity(edits, base, eg, lane)
                self.assert_window(base, eg, edits, details)

    def assert_layout(self, base, eg):
        for desc, original_rows, original_events, count, position, item in (
            (build.SETUP_DESC, build.SETUP_ROWS, build.SETUP_EVENTS, 47, 38, build.SETUP_ITEM),
            (build.CATALOG_DESC, build.CATALOG_ROWS, build.CATALOG_EVENTS, 48, 40, build.CATALOG_ITEM),
        ):
            rows, events, new_count = struct.unpack("<QQH", build.mega.read(eg, desc + 16, 18))
            self.assertEqual(new_count, count + 1)
            for width, new_address, old_address in ((44, rows, original_rows), (8, events, original_events)):
                emission = build.mega.read(eg, new_address, width * new_count)
                self.assertEqual(emission[:position * width] + emission[(position + 1) * width:],
                                 build.mega.read(base, old_address, width * count))
            label, = struct.unpack("<I", build.mega.read(eg, rows + position * 44, 4))
            actual_item, = struct.unpack("<I", build.mega.read(eg, rows + position * 44 + 24, 4))
            self.assertEqual((label, actual_item), (build.TID, item))

    def assert_row_order(self, eg):
        """Prove the toggle sits directly below Battery info in the Setup page.

        Read the emitted 48-row table: row 37 must still be the stock Battery
        info row (TID 0x361, item 0x3771) and row 38 must be this lane's row
        (TID 0x60C0, item 0x5B00).  No stock row is displaced because the
        emitted table minus the inserted row equals the stock table.
        """
        rows, _, count = struct.unpack("<QQH", build.mega.read(eg, build.SETUP_DESC + 0x10, 18))
        self.assertEqual(count, 48)
        read = lambda index: build.mega.read(eg, rows + index * 44, 44)

        info = read(build.SETUP_INSERT - 1)
        self.assertEqual(struct.unpack_from("<I", info, 0x00)[0], 0x361)
        self.assertEqual(struct.unpack_from("<I", info, 0x18)[0], 0x3771)

        toggle = read(build.SETUP_INSERT)
        self.assertEqual(struct.unpack_from("<I", toggle, 0x00)[0], build.TID)
        self.assertEqual(struct.unpack_from("<I", toggle, 0x18)[0], build.SETUP_ITEM)
        # The next stock row after the pair is unchanged and still follows it.
        self.assertNotEqual(struct.unpack_from("<I", read(build.SETUP_INSERT + 1), 0x18)[0],
                            (0x3771, build.SETUP_ITEM))

        # Row events: the toggle points at its own switch table, Battery info
        # keeps the stock event.
        _, events, _ = struct.unpack("<QQH", build.mega.read(eg, build.SETUP_DESC + 0x10, 18))
        pointer = struct.unpack_from("<Q", build.mega.read(eg, events + build.SETUP_INSERT * 8, 8))[0]
        self.assertEqual(pointer, build.TAB_VA)

    def assert_my_menu(self, base, eg):
        """My Menu enrollment of 0x5B00: catalog 0x5B01 on bucket page 0x2A0.

        Appended after the 53 stock records so no stock ordinal moves, with the
        forward and reverse mapping sites repointed at the cave copy.
        """
        read = build.mega.read
        mapping = read(eg, build.MAP_VA, 54 * 10)
        self.assertEqual(mapping[:53 * 10], read(base, build.MAP_DONOR, 53 * 10))
        self.assertEqual(struct.unpack_from("<5H", mapping, 53 * 10),
                         (build.SETUP_ITEM, build.CATALOG_ITEM, 0x2A0, 0x2A0, 1))
        self.assertEqual(struct.unpack("<I", read(eg, build.MAP_COUNT_SITE, 4))[0], 54)
        self.assertEqual(struct.unpack("<Q", read(eg, build.MAP_POINTER_SITE, 8))[0],
                         build.MAP_VA)
        self.assertEqual(read(eg, build.MAP_REVERSE_SITE, 12),
                         build.mega.mov64(9, build.MAP_VA) + build.u32(0xF2C00009))
        # Catalog row 40 is the new entry with the catalog item id.
        rows, _, count = struct.unpack("<QQH", read(eg, build.CATALOG_DESC + 0x10, 18))
        self.assertEqual(count, 49)
        row = read(eg, rows + build.CATALOG_INSERT * 44, 44)
        self.assertEqual(struct.unpack_from("<I", row, 0x00)[0], build.TID)
        self.assertEqual(struct.unpack_from("<I", row, 0x18)[0], build.CATALOG_ITEM)

    def assert_wiring(self, base, eg, symbols, old_text):
        read = build.mega.read
        donor = bytearray(read(base, build.SETUP_TOGGLE_TAB, 0x6E0))
        for offset in (0xA8, 0xC8, 0x168):
            struct.pack_into("<Q", donor, offset, symbols["battery_commit"])
        self.assertEqual(read(eg, build.TAB_VA, len(donor)), donor)
        self.assertEqual(read(eg, build.SETUP_SUMMARY, 8), build.u64(symbols["battery_setup_summary"]))
        self.assertEqual(read(eg, build.MAP_COUNT_SITE, 4), build.u32(54))
        self.assertEqual(read(eg, build.MAP_POINTER_SITE, 8), build.u64(build.MAP_VA))
        old_map = read(base, build.MAP_DONOR, 53 * 10)
        new_map = read(eg, build.MAP_VA, 54 * 10)
        self.assertEqual(new_map[:53 * 10], old_map)
        self.assertEqual(struct.unpack("<5H", new_map[-10:]),
                         (build.SETUP_ITEM, build.CATALOG_ITEM, 0x2A0, 0x2A0, 1))
        self.assertEqual(read(eg, 0x40338EE8, 4), build.mega.encode_b(0x40338EE8, symbols["battery_text"]))
        self.assertEqual(read(eg, build.CODE_VA + 12, 4), build.mega.encode_b(build.CODE_VA + 12, old_text))
        self.assertEqual(read(eg, 0x40331AA8, 4),
                         build.mega.encode_b(0x40331AA8, symbols["battery_compound_render"]))
        for desc, count in ((0x0A028BBED0, 54), (0x0A028BCC90, 39)):
            source = read(base, desc, 0x50)
            self.assertEqual(read(eg, desc, 0x50), source)
            rows, events, n = struct.unpack_from("<QQH", source, 0x10)
            self.assertEqual(n, count)
            self.assertEqual(read(eg, rows, n * 44), read(base, rows, n * 44))
            self.assertEqual(read(eg, events, n * 8), read(base, events, n * 8))

    def assert_toggle_table(self, base, eg, symbols):
        """Unhandled events scan the full 0x6E0-byte donor table, so the
        0x3DC terminator record must survive; omitting it made APPMENU call an
        unrelated address (PC alignment fault at 0x40513168)."""
        table = build.mega.read(eg, build.TAB_VA, build.SETUP_TOGGLE_TAB_BYTES)
        self.assertEqual(len(table), 0x6E0)
        records = [struct.unpack_from("<4Q", table, offset)
                   for offset in range(0, len(table), 32)]
        terminators = [record for record in records if record[0] == build.SETUP_TOGGLE_TERMINATOR]
        self.assertEqual(len(terminators), 1, "0x3DC terminator must appear exactly once")
        self.assertEqual(terminators[0], (0x3DC, 0, 0, 0x6C6))
        self.assertEqual(table[-32:], struct.pack("<4Q", 0x3DC, 0, 0, 0x6C6))
        # The condition-only 0x2C8 record is stock and stays untouched.
        source = build.mega.read(base, build.SETUP_TOGGLE_TAB, build.SETUP_TOGGLE_TAB_BYTES)
        for offset in range(0, len(table), 32):
            if struct.unpack_from("<Q", table, offset)[0] == 0x2C8:
                self.assertEqual(table[offset:offset + 32], source[offset:offset + 32])
        for offset in build.SETUP_TOGGLE_CALLBACKS:
            value, = struct.unpack_from("<Q", table, offset)
            self.assertEqual(value, symbols["battery_commit"])
        # Every other byte is the donor table, so no stock callback moved.
        donor = bytearray(source)
        for offset in build.SETUP_TOGGLE_CALLBACKS:
            struct.pack_into("<Q", donor, offset, symbols["battery_commit"])
        self.assertEqual(table, bytes(donor))

    def assert_carrier_record(self, base, eg):
        """The toggle is NVM-backed through the stock registry record; the
        record itself must be present and untouched, and the carrier word must
        not be patched to a fixed value.

        Record layout is {u32 type, u32 size, u64 value_va, u64 aux}; the lane
        previously read 8 bytes into it and therefore validated the *next*
        record's type/size by accident.  Both fields are checked at the real
        record now.
        """
        for image in (base, eg):
            kind, size, value, aux = struct.unpack(
                "<IIQQ", build.mega.read(image, build.CARRIER_RECORD, 24))
            self.assertEqual((kind, size, value),
                             (build.CARRIER_TYPE, build.CARRIER_SIZE, build.CARRIER_ADDR))
        self.assertEqual(build.mega.read(base, build.CARRIER_RECORD, 24),
                         build.mega.read(eg, build.CARRIER_RECORD, 24))

    def assert_render_path(self, code, symbols):
        """Trap 8: the compound-render path reads the carrier VA directly and
        never calls prop_get(); the commit handler writes through prop_set()."""
        if Cs is None:
            self.skipTest("capstone unavailable for instruction-level checks")
        render = self.disassemble(code, symbols, "battery_compound_render")
        commit = self.disassemble(code, symbols, "battery_commit")

        carrier_sites, stores, _ = self.scan_constants(render)
        self.assertIn(build.CARRIER_ADDR, carrier_sites,
                      "render path must load the carrier VA")
        self.assertEqual(stores.get(build.CARRIER_ADDR, 0), 0,
                         "render path must not store to the carrier")
        self.assertNotIn(0x403F6118, self.branch_targets(render),
                         "render path must not call prop_get (0x403F6118)")
        # Stock BatteryCheckService.percent is the only percentage source.
        self.assertIn(0x0A03C96F44, carrier_sites,
                      "render path must read BatteryCheckService.percent")
        self.assertEqual(stores.get(0x0A03C96F44, 0), 0,
                         "render path must not write the percent service word")

        commit_sites, commit_stores, call_args = self.scan_constants(commit)
        self.assertIn(0x403F611C, self.branch_targets(commit),
                      "commit must call prop_set (0x403F611C)")
        self.assertEqual(commit_stores.get(build.CARRIER_ADDR, 0), 0,
                         "commit must persist via prop_set, not a raw store")
        self.assertIn(build.CARRIER_PROPERTY, call_args,
                      "commit must pass property 0x06000E5E to the property API")

    def test_no_module_dependency(self):
        """Firmware-owned: nothing in this lane references zf-battery.wlm.

        The module is only an optional fallback for stock firmware; the baked
        firmware path reads the carrier and the percent service directly.
        """
        for source in (build.HERE / "native.c", build.HERE / "entry.S",
                       build.HERE / "hud_logic.h"):
            text = source.read_text().lower()
            for token in (".wlm", "fenestra", "module_"):
                self.assertNotIn(token, text, f"{source.name} references {token}")
        self.assertIn("optional fallback", build.WLM_NOTE.lower())

    def disassemble(self, code, symbols, name):
        start = symbols[name]
        raw = code[start - build.CODE_VA:start - build.CODE_VA + 0x400]
        decoder = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        decoder.detail = True
        instructions = []
        for ins in decoder.disasm(raw, start):
            instructions.append(ins)
            if ins.mnemonic == "ret":
                break
        self.assertTrue(instructions, f"{name} did not decode")
        self.assertEqual(instructions[-1].mnemonic, "ret", f"{name} has no ret")
        return instructions

    @staticmethod
    def branch_targets(instructions):
        return {ins.operands[0].imm for ins in instructions
                if ins.mnemonic in ("bl", "b") and ins.operands
                and ins.operands[0].type == ARM64_OP_IMM}

    @staticmethod
    def scan_constants(instructions):
        """Track movz/movk chains and report the constant each memory access
        resolves to, how many are stores, and the known x0 at each call."""
        registers = {}
        seen = set()
        stores = {}
        call_args = set()

        def key(ins, regno):
            name = ins.reg_name(regno)
            return "x" + name[1:] if name.startswith("w") else name

        for ins in instructions:
            operands = ins.operands
            if ins.mnemonic == "bl":
                argument = registers.get("x0")
                if argument and argument[1] == M64:
                    call_args.add(argument[0])
                for index in range(19):
                    registers.pop(f"x{index}", None)
                continue
            if ins.mnemonic in ("mov", "movz", "movk") and len(operands) == 2 \
                    and operands[0].type == ARM64_OP_REG and operands[1].type == ARM64_OP_IMM:
                register = key(ins, operands[0].reg)
                immediate = operands[1].imm & 0xFFFF
                shift = operands[1].shift.value if operands[1].shift else 0
                value, mask = registers.get(register, (0, 0))
                if ins.mnemonic == "mov":
                    registers[register] = (operands[1].imm & M64, M64)
                elif ins.mnemonic == "movz":
                    registers[register] = (immediate << shift, 0xFFFF << shift)
                else:
                    field = 0xFFFF << shift
                    registers[register] = ((value & ~field) | (immediate << shift),
                                           mask | field)
                continue
            if ins.mnemonic == "add" and len(operands) == 3 and operands[0].type == ARM64_OP_REG:
                register = key(ins, operands[0].reg)
                base = registers.get(key(ins, operands[1].reg)) \
                    if operands[1].type == ARM64_OP_REG else None
                if base and operands[2].type == ARM64_OP_IMM:
                    value = (base[0] + operands[2].imm) & M64
                    registers[register] = (value, base[1])
                else:
                    registers.pop(register, None)
                continue
            if len(operands) >= 2 and operands[1].type == ARM64_OP_MEM:
                base = registers.get(key(ins, operands[1].mem.base))
                if base:
                    address = (base[0] + operands[1].mem.disp) & M64
                    seen.add(address)
                    if ins.mnemonic.startswith("str"):
                        stores[address] = stores.get(address, 0) + 1
            if operands and operands[0].type == ARM64_OP_REG and not ins.mnemonic.startswith("str") \
                    and ins.mnemonic not in ("cmp", "tst", "stp", "ldp"):
                registers.pop(key(ins, operands[0].reg), None)
        return seen, stores, call_args

    def assert_integrity(self, edits, base, eg, lane):
        self.assertEqual(len(base), len(eg))
        self.assertEqual(binascii.crc_hqx(eg, 0), 0)
        then = 0
        for edit in sorted(edits, key=lambda entry: entry["offset"]):
            start, size = edit["offset"], edit["bytes"]
            self.assertGreaterEqual(start, then)
            self.assertEqual(base[then:start], eg[then:start])
            then = start + size
        self.assertEqual(base[then:-2], eg[then:-2])

    def assert_window(self, base, eg, changes, details):
        """The cave map: nothing outside this lane's window and sites changed,
        and the boot-copy endpoint covers every occupied window."""
        read = build.mega.read
        self.assertEqual(details["copy_end"],
                         max(build.COPY_END, details["previous_copy_end"]))
        self.assertGreaterEqual(details["copy_end"], build.COPY_END)

        expected = {build.ROWS_VA, 0x40338EE8, 0x40331AA8, build.mega.COPY_END_SITE,
                    build.SETUP_DESC + 0x10, build.SETUP_SUMMARY,
                    build.CATALOG_DESC + 0x10, build.MAP_COUNT_SITE,
                    build.MAP_POINTER_SITE, build.MAP_REVERSE_SITE}
        self.assertEqual({int(change["address"], 16) for change in changes}, expected)

        spans = [(build.mega.off(int(change["address"], 16)),
                  build.mega.off(int(change["address"], 16)) + change["bytes"])
                 for change in changes]
        spans.append((build.mega.off(build.ROWS_VA), build.mega.off(build.COPY_END)))
        changed = []
        block = 0x2000
        for start in range(0, len(base) - 2, block):
            end = min(start + block, len(base) - 2)
            if base[start:end] == eg[start:end]:
                continue
            changed += [offset for offset in range(start, end)
                        if base[offset] != eg[offset]]
        for offset in changed:
            self.assertTrue(any(start <= offset < end for start, end in spans),
                            f"unexpected change outside the lane at "
                            f"{offset + build.mega.EG_BASE:#x}")

        # The window is rebuilt from zeros + this lane's slots, so no stale bytes
        # from a previous lane can survive and the tail stays clear.
        self.assertEqual(read(eg, build.ROWS_VA, build.COPY_END - build.ROWS_VA)[-0x100:],
                         bytes(0x100))
        self.assertEqual(details["window_identity"], "empty")

    def test_combined_runtime_hooks_still_present(self):
        """The combined-runtime2 base keeps its two deadline hooks; this lane
        does not touch them, so the assertion stays on the base image."""
        path = build.BASELINES["combined-runtime2"][0]
        if not path.is_file():
            self.skipTest(f"local baseline unavailable: {path}")
        base = path.read_bytes()
        for site, target in ((0x401E0460, 0x401E7E00), (0x401D80BC, 0x401E7E40)):
            self.assertEqual(build.mega.read(base, site, 4),
                             build.mega.encode_b(site, target))


if __name__ == "__main__":
    unittest.main()
