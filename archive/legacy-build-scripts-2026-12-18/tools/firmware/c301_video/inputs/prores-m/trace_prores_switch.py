#!/usr/bin/env python3
"""Trace the zf-prores switch end to end on the firmware images (no camera, no QEMU).

A small AArch64 interpreter (capstone decode, only the instructions on these paths) runs every baked hook from its
patched site with the grade byte 0xA04D83FD0 = 0..7 and the playback stash 0xA04D83FD1, and runs the same site in the
baseline image (no switch) for comparison:
  - 422 tier hooks (TYPE/RATE/TPL/PARSER/SHOOT/PLAY): H vs the ProRes 422 revert point (no tiers).
  - RAW quality hooks (TYPE/TPL/SHOOT/RATE/PARSE/PLAY): H vs G (no RAW switch).
Checks: byte 0 (no module) == baseline for every hook; bits 0..1 change only 422 outputs; bit 2 changes only RAW
outputs; each tier/mode gives the intended type, FourCC/name, label and rate row.
Usage: trace_prores_switch.py [--json out.json]
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

import capstone

ROOT = Path("~/GitHub/zf-fw/build")
VARIANT = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--variant=")), "H")
H_EG = ROOT / f"zf-nraw-log3g10-prores-raw-20261204/variant-{VARIANT}/zf-nraw-log3g10-prores-raw-{VARIANT}.eg.bin"
G_EG = ROOT / "zf-nraw-log3g10-prores-raw-20261204/variant-G/zf-nraw-log3g10-prores-raw-G.eg.bin"
P422_EG = ROOT / "zf-nraw-log3g10-prores422-20261203/zf-nraw-log3g10-prores422.eg.bin"   # revert point (read only)
B = 0x40160000
GRADE, STASH = 0xA04D83FD0, 0xA04D83FD1
MD = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)


class Halt(Exception):
    pass


class Cpu:
    def __init__(self, img: bytes, regs: dict[str, int], ram: dict[int, int]):
        self.img, self.x, self.ram, self.writes = img, [0] * 32, dict(ram), {}
        self.n = self.z = self.c = self.v = 0
        self.sp = 0xA0F000000
        for k, v in regs.items():
            if k == "sp":
                self.sp = v
            else:
                self.x[int(k[1:])] = v & (2**64 - 1)

    # memory: RAM dict overrides, else image bytes, else 0
    def rb(self, a: int) -> int:
        if a in self.ram:
            return self.ram[a]
        if B <= a < B + len(self.img):
            return self.img[a - B]
        return 0

    def rd(self, a: int, n: int) -> int:
        return int.from_bytes(bytes(self.rb(a + i) for i in range(n)), "little")

    def wr(self, a: int, v: int, n: int) -> None:
        for i in range(n):
            self.ram[a + i] = self.writes[a + i] = (v >> (8 * i)) & 0xFF

    def reg(self, r: str) -> int:
        r = r.strip()
        if r in ("xzr", "wzr"):
            return 0
        if r == "sp":
            return self.sp
        v = self.x[int(r[1:])]
        return v & 0xFFFFFFFF if r[0] == "w" else v

    def setreg(self, r: str, v: int) -> None:
        r = r.strip()
        if r in ("xzr", "wzr"):
            return
        if r == "sp":
            self.sp = v & (2**64 - 1)
            return
        self.x[int(r[1:])] = v & (0xFFFFFFFF if r[0] == "w" else 2**64 - 1)

    @staticmethod
    def imm(s: str) -> int:
        return int(s.strip().lstrip("#"), 0)

    def operand(self, s: str) -> int:
        """register, '#imm', 'reg, lsl #n', 'reg, uxtw [#n]'"""
        p = [t.strip() for t in s.split(",")]
        v = self.imm(p[0]) if p[0].startswith("#") else self.reg(p[0])
        if len(p) > 1:
            m = re.match(r"(lsl|lsr|uxtw|sxtw|uxtb)\s*#?(\w*)", p[1])
            kind, sh = m.group(1), int(m.group(2), 0) if m.group(2) else 0
            if kind == "uxtw":
                v &= 0xFFFFFFFF
            elif kind == "uxtb":
                v &= 0xFF
            elif kind == "sxtw":
                v = (v & 0xFFFFFFFF) - (1 << 32 if v & 0x80000000 else 0)
            v = (v >> sh) if kind == "lsr" else (v << sh)
        return v

    def addr(self, mem: str) -> int:
        """[base{, off}] / [base, #imm]! (pre-index, writeback) / [base], #imm (post-index, writeback)."""
        m = re.match(r"\[([^\]]+)\](!?)\s*(?:,\s*(#?-?\w+))?", mem.strip())
        parts = [t.strip() for t in m.group(1).split(",", 1)]
        base = self.reg(parts[0])
        off = self.operand(parts[1]) if len(parts) > 1 else 0
        a = (base + off) & (2**64 - 1)
        if m.group(3):                       # post-index
            self.setreg(parts[0], base + self.imm(m.group(3)))
            return base
        if m.group(2):                       # pre-index
            self.setreg(parts[0], a)
        return a

    def flags_sub(self, a: int, b: int, bits: int) -> None:
        mask = (1 << bits) - 1
        a &= mask
        b &= mask
        r = (a - b) & mask
        self.n, self.z, self.c = r >> (bits - 1), int(r == 0), int(a >= b)
        sa, sb, sr = a >> (bits - 1), b >> (bits - 1), r >> (bits - 1)
        self.v = int(sa != sb and sr != sa)

    def cond(self, cc: str) -> bool:
        return {"eq": self.z, "ne": not self.z, "hi": self.c and not self.z, "ls": not (self.c and not self.z),
                "lo": not self.c, "hs": self.c, "lt": self.n != self.v, "ge": self.n == self.v,
                "le": self.z or self.n != self.v, "gt": not self.z and self.n == self.v,
                "mi": self.n, "pl": not self.n, "vs": self.v, "vc": not self.v}[cc]

    def run(self, pc: int, stops: set[int], max_steps: int = 400, ret_to: int | None = None,
            keep_lr: bool = False) -> int:
        if not keep_lr:
            self.x[30] = ret_to or 0xDEAD0000
        for _ in range(max_steps):
            if pc in stops:
                return pc
            ins = next(MD.disasm(bytes(self.rb(pc + i) for i in range(4)), pc))
            mn, ops = ins.mnemonic, ins.op_str
            o = [t.strip() for t in re.split(r",(?![^\[]*\])", ops)] if ops else []
            nxt = pc + 4
            bits = 32 if o and o[0].startswith("w") else 64
            if mn == "nop":
                pass
            elif mn in ("mov", "movz"):
                self.setreg(o[0], self.operand(",".join(o[1:])))
            elif mn == "movk":
                sh = int(re.search(r"lsl #(\d+)", ops).group(1)) if "lsl" in ops else 0
                v = self.reg(o[0]) & ~(0xFFFF << sh)
                self.setreg(o[0], v | (self.imm(o[1]) << sh))
            elif mn == "adr":
                self.setreg(o[0], self.imm(o[1]))
            elif mn in ("add", "sub", "and", "orr", "lsr", "lsl"):
                a = self.reg(o[1])
                b = self.operand(",".join(o[2:]))
                if mn == "lsr":
                    r = (a & ((1 << bits) - 1)) >> (b & (bits - 1))
                elif mn == "lsl":
                    r = a << (b & (bits - 1))
                else:
                    r = {"add": a + b, "sub": a - b, "and": a & b, "orr": a | b}[mn]
                self.setreg(o[0], r)
            elif mn in ("subs", "ands", "eor", "tst"):
                if mn == "tst":
                    a, b = self.reg(o[0]), self.operand(",".join(o[1:]))
                else:
                    a, b = self.reg(o[1]), self.operand(",".join(o[2:]))
                mask = (1 << bits) - 1
                if mn == "subs":
                    self.flags_sub(a, b, bits)
                    r = (a - b) & mask
                elif mn == "eor":
                    r = (a ^ b) & mask
                else:
                    r = a & b & mask
                    self.n, self.z, self.c, self.v = r >> (bits - 1), int(r == 0), 0, 0
                if mn != "tst":
                    self.setreg(o[0], r)
            elif mn in ("ldxr", "ldaxr"):
                a = self.addr(",".join(o[1:]))
                self.excl = a
                self.setreg(o[0], self.rd(a, 4 if o[0].startswith("w") else 8))
            elif mn in ("stxr", "stlxr"):
                a = self.addr(",".join(o[2:]))
                ok = getattr(self, "excl", None) == a
                if ok:
                    self.wr(a, self.reg(o[1]), 4 if o[1].startswith("w") else 8)
                self.excl = None
                self.setreg(o[0], 0 if ok else 1)
            elif mn == "clrex":
                self.excl = None
            elif mn == "madd":
                self.setreg(o[0], self.reg(o[1]) * self.reg(o[2]) + self.reg(o[3]))
            elif mn == "ubfx":
                lsb, w = self.imm(o[2]), self.imm(o[3])
                self.setreg(o[0], (self.reg(o[1]) >> lsb) & ((1 << w) - 1))
            elif mn == "cmp":
                self.flags_sub(self.reg(o[0]), self.operand(",".join(o[1:])), bits)
            elif mn == "cset":
                self.setreg(o[0], int(self.cond(o[1])))
            elif mn == "ccmp":   # ccmp Rn, #imm|Rm, #nzcv, cond
                if self.cond(o[3]):
                    self.flags_sub(self.reg(o[0]), self.operand(o[1]), bits)
                else:
                    f = self.imm(o[2])
                    self.n, self.z, self.c, self.v = (f >> 3) & 1, (f >> 2) & 1, (f >> 1) & 1, f & 1
            elif mn == "csinc":
                self.setreg(o[0], self.reg(o[1]) if self.cond(o[3]) else self.reg(o[2]) + 1)
            elif mn == "csel":
                self.setreg(o[0], self.reg(o[1]) if self.cond(o[3]) else self.reg(o[2]))
            elif mn in ("ldr", "ldrb", "ldurb", "ldrh", "ldur", "ldrsw"):
                a = self.addr(",".join(o[1:]))
                n = {"ldrb": 1, "ldurb": 1, "ldrh": 2}.get(mn, 4 if o[0].startswith("w") or mn == "ldrsw" else 8)
                v = self.rd(a, n)
                if mn == "ldrsw" and v & 0x80000000:
                    v -= 1 << 32
                self.setreg(o[0], v)
            elif mn == "ldp":
                a = self.addr(",".join(o[2:]))
                n = 4 if o[0].startswith("w") else 8
                self.setreg(o[0], self.rd(a, n))
                self.setreg(o[1], self.rd(a + n, n))
            elif mn in ("str", "strb", "strh", "stur"):
                a = self.addr(",".join(o[1:]))
                n = {"strb": 1, "strh": 2}.get(mn, 4 if o[0].startswith("w") else 8)
                self.wr(a, self.reg(o[0]), n)
            elif mn == "stp":
                a = self.addr(",".join(o[2:]))
                n = 4 if o[0].startswith("w") else 8
                self.wr(a, self.reg(o[0]), n)
                self.wr(a + n, self.reg(o[1]), n)
            elif mn == "b":
                nxt = self.imm(o[0])
            elif mn.startswith("b."):
                if self.cond(mn[2:]):
                    nxt = self.imm(o[0])
            elif mn == "bl":
                self.x[30] = pc + 4
                nxt = self.imm(o[0])
            elif mn == "ret":
                nxt = self.x[30]
            elif mn == "br":
                nxt = self.reg(o[0])
            elif mn == "blr":
                self.x[30], nxt = pc + 4, self.reg(o[0])
            elif mn in ("cbz", "cbnz"):
                if (self.reg(o[0]) == 0) == (mn == "cbz"):
                    nxt = self.imm(o[1])
            elif mn in ("tbz", "tbnz"):
                bit = (self.reg(o[0]) >> self.imm(o[1])) & 1
                if (bit == 0) == (mn == "tbz"):
                    nxt = self.imm(o[2])
            elif mn == "fmov" or mn == "movi":
                raise Halt(f"fp at {pc:#x}")
            else:
                raise Halt(f"unsupported {mn} {ops} at {pc:#x}")
            pc = nxt
        raise Halt(f"no stop reached from {pc:#x}")


def cstr(cpu: Cpu, a: int, n: int = 40) -> str:
    out = bytearray()
    for i in range(n):
        c = cpu.rb(a + i)
        if c == 0:
            break
        out.append(c)
    return out.decode("latin-1")


def fourcc(s: str) -> int:
    return struct.unpack(">I", s.encode())[0]


def main() -> int:
    H, G, P = H_EG.read_bytes(), G_EG.read_bytes(), P422_EG.read_bytes()
    report: dict = {"hooks": {}, "fail": []}
    REQ, BLK, SP = 0xA03308C10, 0xA03308CF4, 0xA0E000000

    def fail(msg: str) -> None:
        report["fail"].append(msg)

    # Variant M: ProRes RAW non-HQ fixed (cave_rtype = `mov w9,#5`), no grade bit 2 switch.
    FIXED = struct.unpack_from("<I", H, 0x401FFE00 - B)[0] == 0x528000A9
    report["raw_fixed"] = FIXED
    def raw(g):
        return FIXED or bool(g & 4)

    # ------------------------------------------------------------------ RAW quality hooks (H vs G)
    # TYPE: codec-1 start block arm; [req+0x68] = 0 always for ProRes RAW (stock clears it unless ft==6)
    rows = {}
    for g in range(8):
        out = []
        for img in (H, G):
            c = Cpu(img, {"x8": BLK, "x23": REQ}, {GRADE: g})
            pc = c.run(0x40D21FB4, {0x40D21FDC, 0x40D2204C})
            out.append((pc, c.rd(BLK + 0x18, 4)))
        rows[g] = {"H_type": out[0][1], "G_type": out[1][1], "exit": hex(out[0][0])}
        want = 5 if raw(g) else 4
        if out[0] != (0x40D21FDC, want) or out[1] != (0x40D21FDC, 4):
            fail(f"RAW TYPE g={g}: {out}")
    report["hooks"]["raw_type"] = rows

    # TPL: aprh/aprn sample entry
    rows = {}
    for g in range(8):
        res = []
        for img in (H, G):
            c = Cpu(img, {"x19": 0xA05000000}, {GRADE: g})
            c.run(0x40CF102C, {0x40CF103C})
            tpl = bytes(c.rb(c.x[1] + i) for i in range(0x56))
            res.append((tpl[4:8].decode(), tpl[0x33:0x33 + tpl[0x32]].decode(), tpl))
        rows[g] = {"H": res[0][:2], "G": res[1][:2]}
        if res[1][:2] != ("aprh", "Apple ProRes RAW HQ"):
            fail(f"G TPL {res[1][:2]}")
        want = ("aprn", "Apple ProRes RAW") if raw(g) else ("aprh", "Apple ProRes RAW HQ")
        if res[0][:2] != want or (not raw(g) and res[0][2] != res[1][2]):
            fail(f"RAW TPL g={g}: {res[0][:2]}")
        if raw(g):
            d = [i for i in range(0x56) if res[0][2][i] != res[1][2][i]]
            if d != [7, 0x32, 0x43, 0x44, 0x45]:
                fail(f"aprn template diff {d}")
    report["hooks"]["raw_tpl"] = rows

    # SHOOT: shooting-display codec name; run 0x40503010 .. 0x40503020 through the tier SHOOT cave (bl)
    TBL = 0x43D6A5F0
    keys = [struct.unpack_from("<Q", H, TBL - B + 16 * k)[0] for k in range(12)]
    rows = {}
    for key in (3, 4, 5, 6):
        if key not in keys:
            continue
        k = keys.index(key)
        for g in range(8):
            names = []
            for img in (H, G):
                c = Cpu(img, {"x21": TBL, "x22": k, "x19": 0xA06000000, "sp": SP}, {GRADE: g})
                c.run(0x40503010, {0x40503020})
                names.append(cstr(c, c.x[1]))
            rows[f"key{key}_g{g}"] = names
            stockname = names[1]
            if key == 5:
                want = "ProRes RAW" if raw(g) else stockname
            elif key == 4:
                want = ("ProRes 422 HQ", "ProRes 422", "ProRes 422 LT", "ProRes Proxy")[g & 3]
                c = Cpu(P, {"x21": TBL, "x22": k, "x19": 0xA06000000, "sp": SP}, {GRADE: g})
                c.run(0x40503010, {0x40503020})
                if cstr(c, c.x[1]) != "ProRes 422 HQ":
                    fail(f"revert-point SHOOT key4 {cstr(c, c.x[1])}")
            else:
                want = stockname
            if names[0] != want:
                fail(f"SHOOT key{key} g={g}: {names}")
    report["hooks"]["shoot"] = rows

    # RATE: RAW rate row copy (estimate/metadata); rows 0..19
    rows = {}
    for g in (0, 4, 3, 7):
        for idx in range(20):
            out = []
            for img in (H, G):
                c = Cpu(img, {"x9": idx}, {GRADE: g})
                c.run(0x40D21A90, {0x40D21AA8})
                row = bytes(c.rb(c.x[8] + i) for i in range(24))
                out.append(struct.unpack("<HHIIIQ", row))
            if out[1] != struct.unpack_from("<HHIIIQ", G, 0x429B4A00 - B + 24 * idx):
                fail(f"G RATE row {idx}")
            exp = list(out[1])
            if raw(g) and exp[5]:
                exp[5] = round(exp[5] * 2 / 3 / 1e6) * 1000000
            if list(out[0]) != exp:
                fail(f"RAW RATE g={g} row {idx}: {out}")
            if idx in (7, 12, 15):
                rows[f"g{g}_row{idx}"] = {"H": out[0], "G": out[1]}
    report["hooks"]["raw_rate"] = {k: [list(v["H"]), list(v["G"])] for k, v in rows.items()}

    # PARSE (playback): FourCC > 'aprg'
    rows = {}
    for cc in ("aprh", "aprn", "avc1", "hvc1", "apr0", "zzzz"):
        for stash in (0x00, 0x40, 0x82, 0xC1):
            out = []
            for img in (H, G):
                c = Cpu(img, {"x0": fourcc(cc)}, {STASH: stash})
                pc = c.run(0x40CEC398, {0x40CEC418, 0x40CEC3A8, 0x40CEC42C, 0x40CEC4E4, 0x40CEC3C8})
                if pc == 0x40CEC3A8:   # H: cave hands non-RAW FourCCs back to the stock compare chain
                    pc = c.run(pc, {0x40CEC418, 0x40CEC42C, 0x40CEC4E4, 0x40CEC3C8})
                out.append((hex(pc), c.rb(STASH)))
            rows[f"{cc}_{stash:#04x}"] = out
            if cc == "aprn":
                if out[0] != (hex(0x40CEC418), stash | 0x40) or out[1][0] != hex(0x40CEC4E4):
                    fail(f"PARSE aprn stash={stash:#x}: {out}")
            elif cc == "aprh":
                if out[0] != (hex(0x40CEC418), stash & ~0x40 & 0xFF) or out[1] != (hex(0x40CEC418), stash):
                    fail(f"PARSE aprh: {out}")
            elif out[0] != out[1]:
                fail(f"PARSE {cc} differs from G: {out}")
    report["hooks"]["raw_parse"] = rows

    # PLAY (playback label case 5)
    rows = {}
    for stash in (0x00, 0x40, 0x80, 0xC3):
        labels = []
        for img in (H, G):
            c = Cpu(img, {"sp": SP}, {STASH: stash})
            c.run(0x4065A048, {0x4065A064})
            lab = bytes(c.rb(c.x[10] + i) for i in range(8)) + struct.pack("<I", c.x[9] & 0xFFFFFFFF) + \
                struct.pack("<H", c.x[8] & 0xFFFF)
            labels.append(lab.split(b"\0")[0].decode())
        rows[f"stash_{stash:#04x}"] = labels
        want = "ProRes RAW" if stash & 0x40 else "ProRes RAW HQ"
        if labels != [want, "ProRes RAW HQ"]:
            fail(f"PLAY stash={stash:#x}: {labels}")
    report["hooks"]["raw_play"] = rows

    # ------------------------------------------------------------------ 422 tier hooks (H vs revert point)
    # TYPE (codec-0 arm): [req+0x68] = 0
    rows = {}
    for g in range(8):
        out = []
        for img in (H, P):
            c = Cpu(img, {"x8": BLK, "x23": REQ, "x10": 7}, {GRADE: g})
            pc = c.run(0x40D21F24, {0x40D21FDC, 0x40D2204C}, max_steps=200)
            out.append((hex(pc), c.rd(BLK + 0x18, 4)))
        rows[g] = out
        if out[1][1] != 0 or out[0] != (out[1][0], g & 3):
            fail(f"422 TYPE g={g}: {out}")
    report["hooks"]["t422_type"] = rows

    # TPL (apch builder): FourCC/name per tier
    names = {0: ("apch", "Apple ProRes 422 HQ"), 1: ("apcn", "Apple ProRes 422"), 2: ("apcs", "Apple ProRes 422 LT"),
             3: ("apco", "Apple ProRes 422 Proxy")}
    rows = {}
    for g in range(8):
        res = []
        for img in (H, P):
            c = Cpu(img, {"x19": 0xA05000000}, {GRADE: g})
            c.run(0x40CF0E2C, {0x40CF0E3C})
            tpl = bytes(c.rb(c.x[1] + i) for i in range(0x56))
            res.append((tpl[4:8].decode("latin-1"), tpl[0x33:0x33 + tpl[0x32]].decode("latin-1")))
        rows[g] = res
        if res[1] != names[0] or res[0] != names[g & 3]:
            fail(f"422 TPL g={g}: {res}")
    report["hooks"]["t422_tpl"] = rows

    # RATE (422 rate row copy): row 5 = UHD 29.97p
    rows = {}
    for g in range(8):
        out = []
        for img in (H, P):
            c = Cpu(img, {"x9": 5}, {GRADE: g})
            c.run(0x40D219D0, {0x40D219E8})
            out.append(c.rd(c.x[8] + 0x10, 8) if c.x[8] else None)
        rows[g] = out
        num = (220, 147, 102, 45)[g & 3]
        if out[1] != 1027604480 or out[0] != ((980 * num + 110) // 220) * (1 << 20):
            fail(f"422 RATE g={g}: {out}")
    report["hooks"]["t422_rate"] = rows

    # PARSER (422 playback, FourCC <= 'aprg' arm after 'NRAW'): stash = 0x80 | tier of the file (clears bit 6)
    rows = {}
    for t, cc in enumerate(("apch", "apcn", "apcs", "apco")):
        for stash in (0x00, 0x40, 0xC3):
            c = Cpu(H, {"x0": fourcc(cc)}, {STASH: stash, GRADE: 7})
            pc = c.run(0x40CEC3F4, {0x40CEC404, 0x40CEC4E4, 0x40CEC418, 0x40CEC434})
            rows[f"{cc}_{stash:#04x}"] = (hex(pc), c.rb(STASH))
            if (pc, c.rb(STASH)) != (0x40CEC404, 0x80 | t):
                fail(f"422 PARSER {cc}: {hex(pc)} {c.rb(STASH):#x}")
        c = Cpu(P, {"x0": fourcc(cc)}, {})
        pc = c.run(0x40CEC3F4, {0x40CEC404, 0x40CEC4E4, 0x40CEC418, 0x40CEC434})
        rows[f"{cc}_revert_point"] = hex(pc)
        if cc == "apch" and pc != 0x40CEC404:
            fail(f"revert point apch parse {hex(pc)}")
    report["hooks"]["t422_parser"] = rows

    # PLAY (422 playback label): a parsed file's tier (stash bit 7) wins over the grade byte
    rows = {}
    for stash, g in ((0x00, 0), (0x00, 6), (0x81, 0), (0x82, 4), (0x83, 1), (0x40, 2), (0x80, 3)):
        c = Cpu(H, {"sp": SP}, {STASH: stash, GRADE: g})
        c.run(0x4065A028, {0x4065A0AC})
        lab = bytes(c.rb(SP + 0x118 + i) for i in range(14)).split(b"\0")[0].decode()
        tier = (stash & 3) if stash & 0x80 else (g & 3)
        rows[f"stash{stash:#04x}_g{g}"] = lab
        if lab != ("ProRes 422 HQ", "ProRes 422", "ProRes 422 LT", "ProRes Proxy")[tier]:
            fail(f"422 PLAY stash={stash:#x} g={g}: {lab}")
    c = Cpu(P, {"sp": SP}, {})
    c.run(0x4065A028, {0x4065A0AC, 0x4065A064})
    report["hooks"]["t422_play"] = rows

    # MENU TEXT (variant I): text hook 0x40338EE8, tid 0x6015 "ProRes RAW HQ 12-bit (MOV)" per language
    if struct.unpack_from("<I", H, 0x40338EE8 - B)[0] != struct.unpack_from("<I", G, 0x40338EE8 - B)[0]:
        rows = {}
        OUTP, OUTL = 0xA0D000000, 0xA0D000010
        def text(img, lang, tid, g):
            c = Cpu(img, {"x0": lang, "x1": tid, "x2": OUTP, "x3": OUTL, "sp": SP}, {GRADE: g})
            pc = c.run(0x40338EE8, {0xDEAD0000, 0x401FF400})
            if pc == 0x401FF400:   # chained on to the ProRes 422 / Log3G10 text caves (not tid 0x6015)
                return ("chain", c.x[0], c.x[1], c.x[2], c.x[3])
            p, n = c.rd(OUTP, 8), c.rd(OUTL, 4)
            return bytes(c.rb(p + i) for i in range(n)).decode("utf-16le")
        for lang in range(29):
            for g in (0, 3, 4, 7):
                ti, tg = text(H, lang, 0x6015, g), text(G, lang, 0x6015, g)
                want = tg.replace("ProRes RAW HQ", "ProRes RAW", 1) if raw(g) else tg
                if ti != want or not tg.startswith("ProRes RAW HQ"):
                    fail(f"TEXT lang {lang} g={g}: {ti!r} vs {tg!r}")
                if lang in (0, 1, 8, 24) and g in (0, 4):
                    rows[f"lang{lang}_g{g}"] = ti
        for tid in (0x6014, 0x0648, 0x1234):
            for g in (0, 4):
                if text(H, 1, tid, g) != text(G, 1, tid, g):
                    fail(f"TEXT other tid {tid:#x} g={g} differs")
        report["hooks"]["menu_text"] = rows

    # NCTG 0x27 (variant J): tag-0x26 descriptor serializer slot (.data LMA 0x44A48318) -> cave; emulate the cave plus
    # the stock generic serializer 0x406D3D88 for 0x26 = 1..4 and compare with the stock slot on G (0x26 record only).
    slot = 0x44A48318
    if struct.unpack_from("<Q", G, slot - B)[0] != 0x406D3D88:
        fail("NCTG slot in G is not the generic serializer")
    ser = struct.unpack_from("<Q", H, slot - B)[0]
    rows = {"serializer": hex(ser)}
    GBUF, BUF, OFF, LEN, DESC, VAL = 0xA046B0D28, 0xA10000000, 0xA10100000, 0xA10100008, 0xA10100100, 0xA10100200
    def nctg(img, fn, v26):
        ram = {}
        for a, b in ((GBUF, struct.pack("<Q", BUF)), (OFF, struct.pack("<I", 0x40)), (LEN, struct.pack("<I", 0)),
                     (DESC, struct.pack("<HHHHQ", 0, 0x26, 3, 1, VAL)), (VAL, struct.pack("<H", v26))):
            for i, x in enumerate(b):
                ram[a + i] = x
        c = Cpu(img, {"x0": 0xA046AB4E0, "x1": OFF, "x2": LEN, "x3": DESC, "sp": SP}, ram)
        c.run(fn, {0xDEAD0000}, max_steps=2000)
        if c.sp != SP:
            fail(f"NCTG sp not restored v26={v26}")
        n = c.rd(OFF, 4) - 0x40
        return c.x[0] & 1, bytes(c.rb(BUF + 0x40 + i) for i in range(n))
    for v26 in (1, 2, 3, 4):
        ok_h, out_h = nctg(H, ser, v26)
        ok_g, out_g = nctg(G, 0x406D3D88, v26)
        rec26 = struct.pack(">HHHHH", 0, 0x26, 3, 1, v26)
        want = rec26 if ser == 0x406D3D88 else rec26 + struct.pack(">HHHHH", 0, 0x27, 3, 1, {3: 2, 4: 3}.get(v26, 1))
        if (ok_g, out_g) != (1, rec26) or (ok_h, out_h) != (1, want):
            fail(f"NCTG v26={v26}: {out_h.hex()} (G {out_g.hex()})")
        rows[f"v26_{v26}"] = out_h.hex(" ", 2)
    report["hooks"]["nctg"] = rows

    # NCTG 0x26 writer 0x406D1624 per container class (record +0x20) and tone (+0x30); variant K hooks 0x406D164C.
    rows = {}
    k_hook = struct.unpack_from("<I", H, 0x406D164C - B)[0] != struct.unpack_from("<I", G, 0x406D164C - B)[0]
    REC, SS = 0xA10200000, 0xA10300000
    v2_rule = struct.unpack_from("<I", H, 0x401E97E0 - B)[0] == 0xB940AC29   # ldr w9,[x1,#0xac] (variant L)
    def w26(img, cls, tone, depth=12):
        ram = {}
        for a, b in ((REC + 0x20, struct.pack("<I", cls)), (REC + 0x30, struct.pack("<i", tone)),
                     (SS + 0xAC, struct.pack("<I", depth))):
            for i, x in enumerate(b):
                ram[a + i] = x
        c = Cpu(img, {"x0": REC, "x1": SS, "sp": SP}, ram)
        c.run(0x406D1624, {0xDEAD0000})
        return c.x[0] & 1, c.rd(SS + 0xB0, 4)
    for cls in range(1, 7):
        for tone in range(4):
            for depth in (8, 10, 12):
                ok_h, v_h = w26(H, cls, tone, depth)
                ok_g, v_g = w26(G, cls, tone, depth)
                hit = (depth == 12) if v2_rule else (cls >= 5)
                want = 2 if (k_hook and hit and v_g == 4) else v_g
                if ok_h != 1 or v_h != want:
                    fail(f"TAG26 class {cls} tone {tone} depth {depth}: {v_h} (G {v_g}, want {want})")
                rows[f"c{cls}_t{tone}_d{depth}"] = v_h
    rows["rule"] = "depth==12" if v2_rule else ("class>=5" if k_hook else "stock")
    report["hooks"]["tag26"] = rows

    report["ok"] = not report["fail"]
    js = json.dumps(report, indent=1, default=str)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(js + "\n")
    print(json.dumps({"ok": report["ok"], "fail": report["fail"][:20]}, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
