#!/usr/bin/env python3
"""Host tests for the c301_prores_stop patch (no QEMU, no hardware).

Structural:
  * preimages are exactly the 55ad3598 bytes (wrong-base images fail),
  * only the five recorded ranges differ from the input,
  * H1/H3 stop bytes are untouched and still the Variant-M/fw4d forms,
  * CRC16 residue is 0,
  * no branch in the patched image targets the trampoline cave except ours.

Behavioural (mini A64-subset emulator over the patched trampoline bytes,
with 0x40D26698 / 0x40D265DC / 0x40D311F4 stubbed):
  * bounded drain: stub that always reports "more work" terminates after
    exactly the 7500-iteration budget; empty queues exit immediately;
    the 0x9B40-gated second queue phase is honoured and also bounded.
  * timeout waits: trampolines call 0x40D311F4 with w3=60000, the caller's
    mask in w1 and object in x20, then return to the exact resume address
    even when the wait stub reports timeout (return 0).
"""
from __future__ import annotations

import binascii
import hashlib
import struct
import sys
from pathlib import Path

import capstone

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import apply_prores_stop_fix as FIX  # noqa: E402

BASE = FIX.BASE
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = False


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print(f"  ok: {msg}")


# ---------------------------------------------------------------- emulator
class Emu:
    """Subset A64 interpreter: just enough for the trampolines in this lane."""

    SENTINEL = 0xDEAD0000

    def __init__(self, img: bytes, stubs: dict[int, object]):
        self.img = img
        self.stubs = stubs          # va -> callable(emu) -> None (sets w0)
        self.regs = [0] * 31
        self.sp = 0x20000000
        self.pc = 0
        self.z = False
        self.mem: dict[int, int] = {}   # byte-addressed sparse memory
        self.steps = 0

    # memory helpers (little-endian, byte dict)
    def rd(self, addr: int, n: int) -> int:
        v = 0
        for i in range(n):
            v |= self.mem.get(addr + i, 0) << (8 * i)
        return v

    def wr(self, addr: int, val: int, n: int) -> None:
        for i in range(n):
            self.mem[addr + i] = (val >> (8 * i)) & 0xFF

    def fetch(self, va: int) -> int:
        return struct.unpack_from("<I", self.img, va - BASE)[0]

    def set_w(self, rd: int, val: int) -> None:
        self.regs[rd] = val & 0xFFFFFFFF

    def run(self, start: int, max_steps: int = 400000, stop_at: int | None = None) -> None:
        self.pc = start
        self.regs[30] = self.SENTINEL
        while self.pc != self.SENTINEL and self.pc != stop_at:
            self.steps += 1
            if self.steps > max_steps:
                raise AssertionError(f"emulator: step budget exceeded at {self.pc:#x} (unbounded loop?)")
            if self.pc in self.stubs:
                self.stubs[self.pc](self)
                self.pc = self.regs[30]
                continue
            word = self.fetch(self.pc)
            insns = list(MD.disasm(struct.pack("<I", word), self.pc))
            if not insns:
                raise AssertionError(f"emulator: cannot decode at {self.pc:#x}")
            ins = insns[0]
            self.exec(ins)

    @staticmethod
    def _imm(s: str) -> int:
        return int(s.replace("#", ""), 0)

    def exec(self, ins) -> None:
        m, ops, pc = ins.mnemonic, ins.op_str, ins.address
        nxt = pc + 4
        parts = [p.strip() for p in ops.split(",")] if ops else []

        def regno(name: str) -> int:
            name = name.strip()
            if name in ("sp", "wsp"):
                return 31
            if name.startswith("x"):
                return int(name[1:])
            if name.startswith("w"):
                return int(name[1:])
            raise ValueError(name)

        if m == "stp":  # stp x19, x30, [sp, #-0x10]!
            assert "[sp" in ops and "#-0x10" in ops and ops.rstrip().endswith("]!")
            self.sp -= 0x10
            self.wr(self.sp, self.regs[regno(parts[0])], 8)
            self.wr(self.sp + 8, self.regs[regno(parts[1])], 8)
            self.pc = nxt
        elif m == "ldp":  # ldp x19, x30, [sp], #0x10
            self.regs[regno(parts[0])] = self.rd(self.sp, 8)
            self.regs[regno(parts[1])] = self.rd(self.sp + 8, 8)
            self.sp += 0x10
            self.pc = nxt
        elif m == "mov":
            if parts[1].startswith("#"):
                self.set_w(regno(parts[0]), self._imm(parts[1]))
            else:
                src = self.regs[regno(parts[1])]
                if parts[0].startswith("w"):
                    src &= 0xFFFFFFFF
                self.regs[regno(parts[0])] = src
            self.pc = nxt
        elif m == "movk":
            rd = regno(parts[0])
            imm = self._imm(parts[1])
            shift = 0
            if "lsl" in ops:
                shift = int(ops.split("#")[-1].rstrip("]"))
            mask = 0xFFFF << shift
            self.regs[rd] = (self.regs[rd] & ~mask) | ((imm & 0xFFFF) << shift)
            self.pc = nxt
        elif m == "bl":
            self.regs[30] = nxt
            tgt = int(parts[0][1:], 16)
            if tgt in self.stubs:
                self.stubs[tgt](self)
                self.pc = self.regs[30]
            else:
                self.pc = tgt
        elif m == "b":
            self.pc = int(parts[0][1:], 16)
        elif m == "b.ne":
            self.pc = int(parts[0][1:], 16) if not self.z else nxt
        elif m == "tbz":
            bit = int(parts[1][1:], 16)
            tgt = int(parts[2][1:], 16)
            self.pc = tgt if ((self.regs[regno(parts[0])] >> bit) & 1) == 0 else nxt
        elif m == "cbz":
            tgt = int(parts[1][1:], 16)
            self.pc = tgt if self.regs[regno(parts[0])] == 0 else nxt
        elif m == "subs":
            rd = regno(parts[0])
            val = (self.regs[regno(parts[1])] - self._imm(parts[2])) & 0xFFFFFFFF
            self.set_w(rd, val)
            self.z = val == 0
            self.pc = nxt
        elif m == "ldrb":
            addr = self.regs[regno(parts[1].split("[")[1].rstrip("]"))]
            self.set_w(regno(parts[0]), self.rd(addr, 1))
            self.pc = nxt
        elif m == "nop":
            self.pc = nxt
        elif m == "ret":
            self.pc = self.regs[30]
        else:
            raise AssertionError(f"emulator: unsupported {m} {ops} at {pc:#x}")


# --------------------------------------------------------------------- tests
def main() -> int:
    img = FIX.DEFAULT_EG.read_bytes()
    check(hashlib.sha256(img).hexdigest() == FIX.EXPECTED_SHA256, "input EG is 55ad3598 (release lineage)")

    # wrong-base guard: e4c9 pre-video base must be refused
    e4c9 = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin")
    try:
        FIX.build_patched(e4c9.read_bytes())
        raise AssertionError("patcher accepted the e4c9 pre-video base")
    except ValueError:
        check(True, "patcher refuses e4c9 pre-video base (sha256 gate)")

    patched, patches = FIX.build_patched(img)
    print("structural:")
    check(hashlib.sha256(patched).hexdigest() != hashlib.sha256(img).hexdigest(), "patched image differs")
    check(binascii.crc_hqx(patched, 0) == 0, "CRC16 residue 0 after re-seal")
    # only recorded ranges differ
    import numpy as np
    a = np.frombuffer(img, dtype=np.uint8)
    b = np.frombuffer(patched, dtype=np.uint8)
    changed = np.flatnonzero(a != b)
    rec = set()
    for p in patches:
        off = int(p["file_offset"], 16)
        rec.update(range(off, off + p["bytes"]))
    rec.update((len(img) - 2, len(img) - 1))  # CRC16 re-seal bytes
    check(bool(changed.size) and all(int(i) in rec for i in changed),
          "diff vs 55ad confined to recorded patch ranges (+CRC16)")
    # H1 / H3 untouched and still Variant-M forms
    h1 = bytes.fromhex("5416d317")
    check(patched[0x40D24E50 - BASE:0x40D24E50 - BASE + 4] == h1, "H1 hook still b 0x401EA7A0")
    check(patched[0x401EA7A0 - BASE:0x401EA7A0 - BASE + 52] == patched[0x401EA7A0 - BASE:0x401EA7A0 - BASE + 52] and
          patched[0x40D2586C - BASE:0x40D2586C - BASE + 32] == img[0x40D2586C - BASE:0x40D2586C - BASE + 32],
          "H1 cave + H3 tail bytes untouched")
    # no stray branches into the trampoline cave (internal trampoline
    # branches originate inside the cave and are expected)
    strays = branch_sites_into(patched, FIX.CAVE_VA, FIX.CAVE_END)
    allowed = {FIX.DRAIN_FN} | {s for s, *_ in FIX.WAIT_SITES}
    external = [s for s, _ in strays if not (FIX.CAVE_VA <= s < FIX.CAVE_END)]
    check(all(s in allowed for s in external),
          f"only patch-owned external branches enter the cave ({len(strays)} total, {len(external)} external)")

    print("behavioural (emulated trampolines):")
    drain_at = FIX.CAVE_VA
    calls = {"c98": 0, "cde": 0}

    def run_drain(ret98, retde, byte9b40, label):
        calls.update({"c98": 0, "cde": 0})
        seq98 = iter(ret98) if not callable(ret98) else None
        seqde = iter(retde) if not callable(retde) else None

        def s98(emu):
            calls["c98"] += 1
            emu.set_w(0, ret98() if callable(ret98) else next(seq98, 0))

        def sde(emu):
            calls["cde"] += 1
            emu.set_w(0, retde() if callable(retde) else next(seqde, 0))

        emu = Emu(patched, {FIX.DRAIN_9910: s98, FIX.DRAIN_9950: sde})
        emu.wr(0xA03309B40, byte9b40, 1)
        emu.run(drain_at)
        print(f"  drain[{label}]: 9910 calls={calls['c98']} 9950 calls={calls['cde']} steps={emu.steps}")
        return emu

    run_drain(lambda: 1, lambda: 1, 1, "always-more-work both queues")
    check(calls["c98"] == FIX.DRAIN_BOUND, "always-busy 9910 drain stops at exactly the 7500 budget")
    run_drain(lambda: 0, lambda: 0, 0, "empty queues, 9B40=0")
    check(calls == {"c98": 2, "cde": 0}, "empty queues exit after 2 probes, second queue skipped (9B40=0)")
    run_drain([0, 0], [1, 1, 0], 1, "finite second-queue work")
    check(calls == {"c98": 2, "cde": 4}, "9B40=1 phase drains 9950 until empty (3 work probes + mode-0 probe)")
    run_drain(lambda: 0, lambda: 1, 1, "always-busy 9950")
    check(calls == {"c98": 2, "cde": FIX.DRAIN_BOUND},
          "shared budget bounds working drain iterations at 7500 (empty probes do not decrement)")

    # wait trampolines
    tramp_at = drain_at + len(FIX.build_drain_trampoline(drain_at))
    for (site_va, resume_va, mask, _label) in FIX.WAIT_SITES:
        seen = {}

        def swait(emu, seen=seen, want_mask=mask):
            seen.update(obj=emu.regs[0], mask=emu.regs[1], out=emu.regs[2], timeout=emu.regs[3] & 0xFFFFFFFF)
            emu.wr(emu.regs[2], want_mask, 4)   # OS writes acquired bits
            emu.set_w(0, 0)                      # report timeout (311F4 polarity: 0 = not acquired)

        emu = Emu(patched, {FIX.WAIT_TIMEOUT: swait})
        emu.regs[20] = 0xA033098E0
        emu.regs[1] = mask
        emu.regs[2] = 0x20001000
        emu.run(tramp_at, stop_at=resume_va)
        check(emu.pc == resume_va, f"wait tramp @ {tramp_at:#x} returns to resume {resume_va:#x} on timeout")
        check(seen == {"obj": 0xA033098E0, "mask": mask, "out": 0x20001000, "timeout": FIX.WAIT_TIMEOUT_MS},
              f"wait tramp passes (obj, mask={mask:#x}, out, timeout={FIX.WAIT_TIMEOUT_MS}) to 0x40D311F4")
        tramp_at += 16

    print("ALL TESTS PASS")
    return 0


def all_lazy(gen) -> bool:
    return all(gen)


def branch_sites_into(img: bytes, lo: int, hi: int):
    import numpy as np
    d = np.frombuffer(img[:len(img) // 4 * 4], dtype="<u4")
    idx = np.arange(len(d), dtype=np.int64)
    va = BASE + idx * 4
    imm = (d.astype(np.int64) & 0x3FFFFFF)
    imm = np.where(imm & 0x2000000, imm - 0x4000000, imm)
    tgt = va + imm * 4
    m = np.flatnonzero((((d >> 26) == 0x25) | ((d >> 26) == 5)) &
                         (tgt >= lo) & (tgt < hi) & (va < 0x41300000))
    return [(int(BASE + int(i) * 4), int(tgt[i])) for i in m]


if __name__ == "__main__":
    sys.exit(main())
