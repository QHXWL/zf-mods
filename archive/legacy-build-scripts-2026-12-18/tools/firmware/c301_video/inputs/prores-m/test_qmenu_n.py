#!/usr/bin/env python3
"""Static test of variant N (ProRes quality in the Video quality row): runs the patched sites and the cave in the
capstone interpreter of trace_prores_switch.py, with the stock callees stubbed, and checks the settings word against
z63patch's own codec (host build of repos/z63patch/native/arm_time/settings_record.c, path in Z63CODEC).
Usage: test_qmenu_n.py [--json out.json]"""
from __future__ import annotations

import json
import random
import struct
import subprocess
import sys
from pathlib import Path

import trace_prores_switch as T

HERE = Path(__file__).resolve().parent
N_EG = HERE / "variant-N/zf-nraw-log3g10-prores-raw-N.eg.bin"
M_EG = HERE / "variant-M/zf-nraw-log3g10-prores-raw-M.eg.bin"
REC = json.loads((HERE / "variant-N/build_eg.receipt.json").read_text())
SYM = {k: int(v, 16) for k, v in REC["cave"]["syms"].items()}
PREV_TEXT = int(REC["prev_text"], 16)
Z63CODEC = "/tmp/scratch"
B = 0x40160000
GRADE, WORD, FT_SLOT, MOVIE_WORK = 0xA04D83FD0, 0xA03E4E134, 0xA03E4DFE4, 0xA03308BF0
HIDE_LIST, PROP_GET, FIND_ROW, SET_HIDDEN = 0x403BAFF0, 0x403F6118, 0x403B8358, 0x403BAE00
SNOR_SAVE, BOOT_REFRESH, REINIT_APPLY = 0x40FD920C, 0x40FDD178, 0x40FDD268
RET = 0xDEAD0000
IIDS = (0x3031, 0x33AE, 0x3032, 0x33B3)
CODES = (b"HQ\0\0", b"422\0", b"LT\0\0", b"PRXY")
img = N_EG.read_bytes()
m_img = M_EG.read_bytes()
fails: list[str] = []
counts: dict[str, int] = {}


def check(name: str, cond: bool, detail: str = "") -> None:
    counts[name] = counts.get(name, 0) + 1
    if not cond:
        fails.append(f"{name}: {detail}")


def u32(a: int) -> int:
    return struct.unpack_from("<I", img, a - B)[0]


def b_target(src: int) -> int:
    w = u32(src)
    imm = w & 0x3FFFFFF
    if imm & 0x2000000:
        imm -= 0x4000000
    return src + imm * 4


def call(entry: int, regs: dict, ram: dict, stubs: dict, entry_lr: int = RET, max_calls: int = 64):
    """Run from entry until it returns to entry_lr; stubs: addr -> fn(cpu) (called on bl to addr; returns to x30)."""
    cpu = T.Cpu(img, regs, ram)
    cpu.x[30] = entry_lr
    pc, calls = entry, []
    for _ in range(max_calls):
        pc = cpu.run(pc, set(stubs) | {entry_lr}, max_steps=4000, keep_lr=True)
        if pc == entry_lr:
            return cpu, calls
        calls.append((pc, cpu.x[0] & 0xFFFFFFFF, cpu.x[1] & 0xFFFFFFFF, cpu.x[2] & 0xFFFFFFFF))
        stubs[pc](cpu)
        pc = cpu.x[30]
    raise T.Halt("too many calls")


def z63(*args: str) -> str:
    return subprocess.check_output([Z63CODEC, *args], text=True).strip()


def utf16_at(cpu, ptr: int, nbytes: int) -> str:
    return bytes(cpu.rb(ptr + i) for i in range(nbytes)).decode("utf-16le")


def ram_word(a: int, v: int, n: int = 4) -> dict:
    return {a + i: (v >> (8 * i)) & 0xFF for i in range(n)}


# ---- 1. patch sites point at the cave ----
for name, va, sym, link in (("text", 0x40338EE8, "qm_text_entry", False), ("vis", 0x4057C9BC, "qm_vis", False),
                            ("open", 0x40576834, "qm_cursor", True), ("commit", 0x405768B0, "qm_commit", False),
                            ("summary", 0x4057CD50, "qm_summary", True), ("boot", 0x40FD8A68, "qm_boot", True),
                            ("reinit", 0x40FD8EA4, "qm_reinit", True)):
    w = u32(va)
    check("sites", (w >> 26) == (0x25 if link else 0x05) and b_target(va) == SYM[sym], f"{name} {w:#x}")
check("sites", img[0x40576838 - B: 0x40576848 - B] == bytes.fromhex("1f2003d5") * 4, "open nops")
check("sites", struct.unpack_from("<QQH", img, 0x44992870 - B) == (SYM["qm_rows"], SYM["qm_events"], 4), "page")
check("sites", struct.unpack_from("<H", img, 0x439E0814 - B)[0] == 0x6016 and
      struct.unpack_from("<H", img, 0x439E40FC - B)[0] == 0x6016, "labels")
# N - M differs only inside the patches
allowed = [(int(p["va"], 16), int(p["va"], 16) + p["bytes"]) for p in REC["patches"]]
diff = [B + i for i in range(len(img) - 2) if img[i] != m_img[i]]
check("diff_only_patches", all(any(a <= d < b for a, b in allowed) for d in diff), f"{len(diff)} bytes")

# ---- 2. text resolver ----
m_texts = {}
for lang in range(29):
    ptr, ln, _ = struct.unpack_from("<QII", img, 0x42966680 - B + lang * 16)
    m_texts[lang] = img[ptr - B: ptr - B + ln].decode("utf-16le")
for lang in list(range(29)) + [29, 31, 200]:
    L = lang if lang <= 28 else 1
    for tid in (0x6014, 0x6015, 0x6013, 0x6016, 0x6017, 0x6018, 0x6019, 0x601A, 0x601B, 0x0404):
        for g in ((0, 1, 2, 3, 5) if tid == 0x6014 else (0,)):
            out = 0xA0E000000
            ram = {GRADE: g}
            handled = (0x6016 <= tid <= 0x601A) or (tid == 0x6014 and g & 3)
            if not handled:
                # must have branched to the old chain with x0..x3 intact: run stops there instead of RET
                cpu2 = T.Cpu(img, {"x0": lang, "x1": tid, "x2": out, "x3": out + 8}, ram)
                pc = cpu2.run(SYM["qm_text_entry"], {PREV_TEXT, RET}, ret_to=RET)
                check("text_fallthrough", pc == PREV_TEXT and [cpu2.x[i] for i in range(4)] ==
                      [lang, tid, out, out + 8], f"lang {lang} tid {tid:#x} g {g}")
                continue
            cpu, calls = call(SYM["qm_text_entry"], {"x0": lang, "x1": tid, "x2": out, "x3": out + 8}, ram, {})
            ptr, ln = cpu.rd(out, 8), cpu.rd(out + 8, 4)
            s = utf16_at(cpu, ptr, ln)
            if tid == 0x6016:
                exp_ok = "ProRes" in s and "N-RAW" not in s
            elif tid in (0x6017, 0x6018, 0x6019, 0x601A):
                exp_ok = s == ("ProRes 422 HQ", "ProRes 422", "ProRes 422 LT", "ProRes 422 Proxy")[tid - 0x6017]
            else:
                suf = ("", "LT", "Proxy")[(g & 3) - 1]
                src = m_texts[L]
                sep = "" if "422HQ" in src else " "
                exp = src.replace("ProRes 422" + sep + "HQ", "ProRes 422" + (sep + suf if suf else ""))
                exp_ok = s == exp
            check("text", exp_ok and cpu.rd(ptr + ln, 2) == 0, f"lang {lang} tid {tid:#x} g {g}: {s!r}")

# ---- 3. row visibility ----
for ft in (0, 1, 2, 3, 4, 5, 6):
    for found in (7, -1):
        seen = []
        stubs = {HIDE_LIST: lambda c: None,
                 PROP_GET: lambda c, ft=ft: c.setreg("x0", ft),
                 FIND_ROW: lambda c, f=found: c.setreg("x0", f & 0xFFFFFFFF),
                 SET_HIDDEN: lambda c: seen.append((c.x[1] & 0xFFFFFFFF, c.x[2] & 0xFFFFFFFF))}
        regs = {"x0": 0xA0D000000, "x19": 0x1919, "x20": 0x2020, "sp": 0xA0F000000}
        cpu, calls = call(SYM["qm_vis"], regs, {}, stubs)
        order = [c[0] for c in calls]
        ok = order[:3] == [HIDE_LIST, PROP_GET, FIND_ROW] and calls[1][0] == PROP_GET and calls[1][1] == 0x06000E07
        ok &= calls[2][2] == 0x3030 and calls[0][1] == 0xA0D000000 & 0xFFFFFFFF
        if found == -1:
            ok &= seen == []
        else:
            ok &= seen == [(7, int(ft != 4))]
        ok &= cpu.x[19] == 0x1919 and cpu.x[20] == 0x2020 and cpu.sp == 0xA0F000000
        check("vis", ok, f"ft {ft} found {found}: {calls} {seen}")

# ---- 4. cursor ----
for g in range(8):
    regs = {f"x{i}": 0x1000 + i for i in range(30)}
    regs["x0"] = g & 1
    cpu, _ = call(SYM["qm_cursor"], regs, {GRADE: g}, {})
    same = all(cpu.x[i] == 0x1000 + i for i in range(30) if i not in (0, 9, 10, 20))
    check("cursor", cpu.x[20] == IIDS[g & 3] and same, f"g {g} w20 {cpu.x[20]:#x}")

# ---- 5. summary ----
for ft in range(8):
    for g in range(8):
        regs = {f"x{i}": 0x2000 + i for i in range(30)}
        regs["x8"] = struct.unpack("<I", b"HIGH")[0]
        sp = 0xA0F000000
        regs["sp"] = sp
        cpu, _ = call(SYM["qm_summary"], regs, {sp + 0xC: 0x77, **ram_word(FT_SLOT, ft), GRADE: g}, {})
        exp = struct.unpack("<I", CODES[g & 3])[0] if ft == 4 else struct.unpack("<I", b"HIGH")[0]
        same = all(cpu.x[i] == 0x2000 + i for i in range(30) if i not in (8, 9, 10, 11))
        check("summary", (cpu.x[8] & 0xFFFFFFFF) == exp and cpu.rb(sp + 0xC) == 0 and same and cpu.sp == sp,
              f"ft {ft} g {g} w8 {cpu.x[8]:#x}")

# ---- 6. commit + settings word vs z63patch codec ----
WORDS = [0x00000001, 0x00000000, 0x4EC00001, 0x52C40001, 0x6ACC0000, 0x7CA00101, 0x5BC00101, 0x71C00301,
         0x12345601, 0x00000002, 0x52C40002, 0x52C50001]
for word in WORDS:
    for g in range(4):
        for mw in (0, 1):
            for pre in (0, 3, 4, 6):
                ram = {**ram_word(WORD, word), **ram_word(MOVIE_WORK, mw), GRADE: pre}
                row = 0xA0C000000
                ram.update(ram_word(row + 0x18, IIDS[g]))
                regs = {f"x{i}": 0x3000 + i for i in range(30)}
                regs.update(x8=row, sp=0xA0F000000)
                saves = []
                cpu, calls = call(SYM["qm_commit"], regs, ram, {SNOR_SAVE: lambda c: saves.append(c.x[0] & 0xFF)})
                new_word, new_grade = cpu.rd(WORD, 4), cpu.rb(GRADE)
                keep = all(cpu.x[i] == 0x3000 + i for i in range(19, 30)) and cpu.sp == 0xA0F000000
                if mw:
                    ok = new_word == word and new_grade == pre and saves == [] and (cpu.x[0] & 0xFFFFFFFF) == 0
                else:
                    ok = new_grade == (pre & 0xFC) | g and (cpu.x[0] & 0xFFFFFFFF) == 1
                    d_old = z63("dec", hex(word)).split()
                    foreign = d_old[0] == "-1" or (word & 0xFF) > 1
                    if foreign or ((word >> 8) == 0 and g == 0) or (d_old[0] != "0" and int(d_old[1]) == g):
                        ok &= new_word == word and saves == []
                    else:
                        d_new = z63("dec", hex(new_word)).split()
                        ok &= d_new[0] == "3" and int(d_new[1]) == g and d_new[2:5] == d_old[2:5] \
                            and d_new[5] == d_old[5] and (new_word & 0xFF) == (word & 0xFF) and saves == [1]
                check("commit", ok and keep, f"word {word:#010x} g {g} mw {mw} pre {pre}: "
                      f"{new_word:#010x} grade {new_grade} saves {saves}")

# ---- 7. boot / reinit hydrate vs z63 decode; decode agreement on random + one-bit-error words ----
rng = random.Random(5)
samples = list(WORDS)
for base in (0x5BC00101, 0x64C00201, 0x71C00301, 0x52C40001, 0x7CA00101):
    samples += [base ^ (1 << b) for b in range(8, 32)]
samples += [rng.getrandbits(32) for _ in range(150)]
for word in samples:
    for entry, callee in (("qm_boot", BOOT_REFRESH), ("qm_reinit", REINIT_APPLY)):
        for pre in (0, 3, 4, 7):
            ram = {**ram_word(WORD, word), GRADE: pre}
            regs = {f"x{i}": 0x4000 + i for i in range(30)}
            regs["sp"] = 0xA0F000000
            cpu, calls = call(SYM[entry], regs, ram, {callee: lambda c: c.setreg("x0", 0x55)})
            d = z63("dec", hex(word)).split()
            pr = int(d[1]) if d[0] in ("2", "3") and d[6] == "0" else 0
            keep = all(cpu.x[i] == 0x4000 + i for i in range(19, 30)) and cpu.sp == 0xA0F000000
            check("hydrate", cpu.rb(GRADE) == (pre & 0xFC) | pr and (cpu.x[0] & 0xFFFFFFFF) == 0x55 and keep
                  and cpu.rd(WORD, 4) == word and [c[0] for c in calls] == [callee],
                  f"{entry} word {word:#010x} pre {pre}: grade {cpu.rb(GRADE)} z63 {d}")
        break_after = False

report = {"ok": not fails, "checks": counts, "fail": fails[:40], "n_fail": len(fails),
          "eg_sha256_prefix": REC["candidate_eg"]["sha256"][:16]}
if "--json" in sys.argv:
    Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
sys.exit(0 if not fails else 1)
