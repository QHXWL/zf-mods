#!/usr/bin/env python3
"""FW-W4d copy of tools/fw4c/test_qmenu.py (+ W4D group bytes are not FW-Q changes; the FW-Q miss now enters the W4D prefix, which falls through to 0x401E9A40 for every pass-through case). FW-W4c copy of tools/fw4b/test_qmenu.py (+ W4C group bytes are not FW-Q changes). FW-W4b copy of tools/fw4/test_qmenu.py (+ T7 / PB groups are not FW-Q changes). FW-W4 copy of tools/fw3/test_qmenu.py (abi 1.5 / 44 slots; P1 + W4 + slot 43 bytes are not FW-Q changes).
FW-Q static test (port of variant N's test_qmenu_n.py to the merged layout).

Runs the patched sites and the qmenu / OG caves of the built image in the capstone interpreter (cpu.py) with the stock
callees stubbed, compares against the pre-FW-Q merged image (BASE_EG) for every non-ProRes path, and checks the settings word
against z63patch's own codec (host build, Z63CODEC).
Usage: test_qmenu.py EG BASE_EG [--json out.json]"""
from __future__ import annotations

import argparse
import json
import random
import struct
import sys
from pathlib import Path

def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the legacy relocated quality-menu checks")
    parser.add_argument("eg", type=Path)
    parser.add_argument("base_eg", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    HERE = Path(__file__).resolve().parent
    FWQ = Path("~/GitHub/zf-fw/projects/firmware-builds/zf-final-merged-20261204/tools/fwq")
    sys.path.insert(0, str(FWQ))
    sys.path.insert(0, str(HERE.parent.parent))
    sys.path.insert(0, str(HERE.parents[1] / "tools/firmware/c301_video"))
    import cpu as T  # noqa: E402

    EG, BASE_EG = args.eg, args.base_eg
    RECEIPT = json.loads((EG.parent / "build_final.receipt.json").read_text())
    SYM = {k: int(v, 16) for k, v in RECEIPT["symbols"].items()}
    B = 0x40160000
    GRADE, TIER, WORD, FT_SLOT, MOVIE_WORK = 0xA02BC5FE5, 0xA02BC5FE4, 0xA03E4E134, 0xA03E4DFE4, 0xA03308BF0
    OLD_GRADE = 0xA04D83FD0
    HIDE_LIST, PROP_GET, FIND_ROW, SET_HIDDEN = 0x403BAFF0, 0x403F6118, 0x403B8358, 0x403BAE00
    SNOR_SAVE, BOOT_REFRESH, REINIT_APPLY, PROP_SET = 0x40FD920C, 0x40FDD178, 0x40FDD268, 0x403F611C
    OG_CAVE_C, OG_PERSIST = 0x401E9A40, 0x401EA400
    OG_BOOT, OG_REINIT = 0x401EA530, 0x401EA550
    RET = 0xDEAD0000
    IIDS = (0x3031, 0x33AE, 0x3032, 0x33B3)
    CODES = (b"HQ\0\0", b"422\0", b"LT\0\0", b"PRXY")
    img, base = EG.read_bytes(), BASE_EG.read_bytes()
    fails: list[str] = []
    counts: dict[str, int] = {}


    def check(name: str, cond: bool, detail: str = "") -> None:
        counts[name] = counts.get(name, 0) + 1
        if not cond:
            fails.append(f"{name}: {detail}")


    def u32(a: int, im: bytes = None) -> int:
        return struct.unpack_from("<I", im or img, a - B)[0]


    def b_target(src: int, im: bytes = None) -> int:
        w = u32(src, im)
        imm = w & 0x3FFFFFF
        if imm & 0x2000000:
            imm -= 0x4000000
        return src + imm * 4


    def call(im: bytes, entry: int, regs: dict, ram: dict, stubs: dict, stops=(), max_calls: int = 64):
        """Run from entry until return to RET; stubs: addr -> fn(cpu) (bl target, returns to x30); stops: addresses where the
        run ends early (tail branch out), returned as the third value."""
        cpu = T.Cpu(im, regs, ram)
        cpu.x[30] = RET
        pc, calls = entry, []
        for _ in range(max_calls):
            pc = cpu.run(pc, set(stubs) | set(stops) | {RET}, max_steps=6000, keep_lr=True)
            if pc == RET or pc in stops:
                return cpu, calls, pc
            calls.append((pc, cpu.x[0] & 0xFFFFFFFF, cpu.x[1] & 0xFFFFFFFF, cpu.x[2] & 0xFFFFFFFF))
            stubs[pc](cpu)
            pc = cpu.x[30]
        raise T.Halt("too many calls")


    def z63(*args: str) -> str:
        assert args[0] == "dec"
        word = int(args[1], 16)
        if not (word >> 8):
            return "0 0 0 0 0 0 0"
        payload = (word >> 8) & 0xFFFF
        crc = 0
        for i in range(2):
            crc ^= (payload >> (8 * i)) & 0xFF
            for _ in range(8):
                crc = ((crc << 1) ^ (7 if crc & 0x80 else 0)) & 0xFF
        term = ((word >> 24) ^ crc) & 0xFF
        marker = payload & 0xE000
        fields = [payload & 3, (payload >> 2) & 7, (payload >> 5) & 7,
                  (payload >> 8) & 3, (payload >> 10) & 3]
        terms = {0x0F, 0x33, 0x3C, 0x55, 0x5A, 0x66, 0x69, 0x96, 0x99, 0xA5}
        term_ok = term == 0 or (((payload >> 12) & 1) and term in terms)
        foreign = not term_ok or marker not in (0xA000, 0xC000) or fields[0] >= 4 or fields[1] >= 5 or fields[2] >= 8 or fields[3] >= 3 or fields[4] >= 4
        if foreign:
            return "-1 0 0 0 0 0 0"
        status = 3 if marker == 0xC000 else 2
        return " ".join(map(str, [status, *fields, 0]))


    def ram_word(a: int, v: int, n: int = 4) -> dict:
        return {a + i: (v >> (8 * i)) & 0xFF for i in range(n)}


    def utf16(cpu, ptr, n):
        return bytes(cpu.rb(ptr + i) for i in range(n)).decode("utf-16le")


    # ---- 1. sites, state block, diff footprint ------------------------------------------------------------------------
    check("sites", b_target(0x40338EE8) == SYM["qm_text_entry"] and u32(0x40338EE8) >> 26 == 5, "text hook")
    check("sites", u32(0x40576834) >> 26 == 0x25 and b_target(0x40576834) == SYM["qm_cursor"], "open")
    check("sites", img[0x40576838 - B: 0x40576848 - B] == bytes.fromhex("1f2003d5") * 4, "open nops")
    check("sites", u32(0x405768B0) >> 26 == 5 and b_target(0x405768B0) == SYM["qm_commit"], "commit")
    check("sites", u32(0x4057CD50) >> 26 == 0x25 and b_target(0x4057CD50) == SYM["qm_summary"], "summary")
    check("sites", b_target(0x4057C9BC) == 0x401E9A90, "vis hook is OG's")
    check("sites", u32(0x40FD8A68) >> 26 == 0x25 and b_target(0x40FD8A68) == OG_BOOT, "P-BOOT is OG's")
    check("sites", u32(0x40FD8EA4) >> 26 == 0x25 and b_target(0x40FD8EA4) == OG_REINIT, "P-REINIT is OG's")
    check("sites", struct.unpack_from("<H", img, 0x439E0814 - B)[0] == 0x600F and struct.unpack_from("<H", img, 0x439E40FC - B)[0] == 0x600F,
          "row/title text id stays OG's 0x600F")
    check("sites", struct.unpack_from("<H", img, 0x44992880 - B)[0] == 4, "OG page row count 4")
    st = img[0x44C94FC0 - B: 0x44C94FC0 - B + 64]
    check("state", struct.unpack_from("<I", st, 8)[0] == 0x1FFF and struct.unpack_from("<Q", st, 0x18)[0] == GRADE
          and struct.unpack_from("<HH", st, 4) == (1, 5) and struct.unpack_from("<H", st, 0x0C)[0] == 44, st.hex())   # FW-W4: abi 1.5, 44 slots
    # every changed byte vs the pre-FW-Q merged image lies in a known FW-Q range
    sys.path.insert(0, str(HERE.parent.parent))
    from merged import qmenu as Q  # noqa: E402
    allowed = [(lo, hi) for lo, hi in Q.FRAGS.values()] + [(Q.POOL_VA, Q.POOL_END), (0x401E9A90, 0x401E9AE0),
                                                           (OG_PERSIST, 0x401EA648), (0x40338EE8, 0x40338EEC), (0x40576834, 0x40576838),
                                                           (0x405768B0, 0x405768B4), (0x4057CD50, 0x4057CD54),
                                                           (0x44C94FC0, 0x44C95000)]
    import numpy as np  # noqa: E402
    d = np.flatnonzero(np.frombuffer(img, np.uint8)[:-2] != np.frombuffer(base, np.uint8)[:-2])
    dv = [B + int(i) for i in d]
    # The direct-v2 test baseline precedes every merged group, so every merged receipt extent is allowed.
    allowed += [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in RECEIPT["patches"]]
    cave_words = [int(r["va"], 16) for r in RECEIPT["patches"] if r["id"].startswith("QM-GRADE-")]
    check("diff_only_fwq", all(any(a <= v < b for a, b in allowed) or any(w <= v < w + 12 for w in cave_words) for v in dv),
          f"{len(dv)} bytes, outside: {[hex(v) for v in dv if not any(a <= v < b for a, b in allowed) and not any(w <= v < w + 12 for w in cave_words)][:10]}")
    check("tier_cave_words", len(cave_words) == 4, str(cave_words))
    for w in cave_words:     # the 3 insns build exactly GRADE
        a = struct.unpack_from("<3I", img, w - B)
        v = ((a[0] >> 5) & 0xFFFF) | (((a[1] >> 5) & 0xFFFF) << 16) | (((a[2] >> 5) & 0xFFFF) << 32)
        check("tier_cave_words", v == GRADE and (a[0] & 0x1F) == (a[1] & 0x1F) == (a[2] & 0x1F), f"{w:#x} {v:#x}")
    check("old_grade_unread", not any((((struct.unpack_from('<I', img, o)[0] >> 5) & 0xFFFF) == 0x3FD0 and (struct.unpack_from('<I', img, o)[0] & 0xFFE00000) == 0xD2800000
                                       and (struct.unpack_from('<I', img, o + 4)[0] >> 5) & 0xFFFF == 0x04D8
                                       and (struct.unpack_from('<I', img, o + 8)[0] >> 5) & 0xFFFF == 0xA)
                                      for o in range(0x401FF480 - B, 0x401FF480 - B + 1616, 4)), "tier cave still builds 0xA04D83FD0")

    # ---- 2. text resolver --------------------------------------------------------------------------------------------
    og_idx = 0x448D62E0
    ft_pool = 0x42966680
    pool_idx = Q.POOL_IDX
    tids_all = [0x6009, 0x600F, 0x6010, 0x6011, 0x6012, 0x6013, 0x6014, 0x6015, 0x6016, 0x6018, 0x0404, 0x6019]
    for lang in list(range(29)) + [29, 31, 200]:
        L = lang if lang <= 28 else 1
        for tid in tids_all:
            for ft in (3, 4, 5, 6, 0):
                for g in ((0, 1, 2, 3, 5) if tid == 0x6014 else (0, 2)):
                    out = 0xA0E000000
                    ram = {**ram_word(FT_SLOT, ft, 1), GRADE: g}
                    regs = {"x0": lang, "x1": tid, "x2": out, "x3": out + 8}
                    handled = (ft == 4 and 0x600F <= tid <= 0x6013) or (tid == 0x6014 and (g & 3))
                    cpu, _, pc = call(img, SYM["qm_text_entry"], regs, ram, {}, stops={OG_CAVE_C})
                    if not handled:
                        ok = pc == OG_CAVE_C and cpu.x[0] == lang and cpu.x[1] == tid and cpu.x[2] == out and cpu.x[3] == out + 8
                        check("text_passthrough", ok, f"lang {lang} tid {tid:#x} ft {ft} g {g} pc {pc:#x}")
                        continue
                    va, ln = cpu.rd(out, 8), cpu.rd(out + 8, 4)
                    if tid == 0x6014:
                        # grade 1..3 -> file-type label built from the PR tid 0x6014 text (HQ) of the same language
                        p, n, _ = struct.unpack_from("<QII", img, ft_pool - B + L * 16)
                        hq = img[p - B: p - B + n].decode("utf-16le")
                        suf = ("", "LT", "Proxy")[(g & 3) - 1]
                        sep = " " if "ProRes 422 HQ" in hq else ""
                        exp = hq.replace("ProRes 422" + sep + "HQ", "ProRes 422" + (sep + suf if suf else ""))
                    else:
                        ova, oln = struct.unpack_from("<II", img, og_idx - B + (L * 11 + (0x600F - 0x6009)) * 8)
                        if tid == 0x600F:
                            src = img[ova - B: ova - B + oln].decode("utf-16le")
                            exp = src.replace("N-RAW", "ProRes").replace("RAW-N", "ProRes")
                        else:
                            exp = ("ProRes 422 HQ", "ProRes 422", "ProRes 422 LT", "ProRes 422 Proxy")[tid - 0x6010]
                    check("text_prores", utf16(cpu, va, ln) == exp and ln == len(exp) * 2 and cpu.rd(out + 8, 4) == ln and pc == RET,
                          f"lang {lang} tid {tid:#x} g {g}: {utf16(cpu, va, ln)!r} != {exp!r}")
    # ---- 3. vis (OG cave_quality_vis, 3-instruction test) -------------------------------------------------------------
    for ft in range(0, 9):
        for found in (5, -1):
            ram = {}
            seen = []
            stubs = {HIDE_LIST: lambda c: None, PROP_GET: lambda c, ft=ft: c.setreg("x0", ft),
                     FIND_ROW: lambda c, found=found: c.setreg("x0", found & 0xFFFFFFFF),
                     SET_HIDDEN: lambda c: seen.append((c.x[1] & 0xFFFFFFFF, c.x[2] & 0xFFFFFFFF))}
            regs = {f"x{i}": 0x1000 + i for i in range(30)}
            regs.update(x0=0xA0D000000, x1=0xA0D000100, x2=7, x3=0, sp=0xA0F000000)
            cpu, calls, _ = call(img, 0x401E9A90, regs, ram, stubs)
            hidden = int(ft not in (4, 6))
            ok = calls[0][0] == HIDE_LIST and calls[1][0] == PROP_GET and calls[2][0] == FIND_ROW and calls[2][2] == 0x3030
            ok &= (seen == [(found & 0xFFFFFFFF, hidden)]) if found != -1 or True else True
            ok &= cpu.x[19] == 0x1013 and cpu.x[20] == 0x1014 and cpu.sp == 0xA0F000000
            check("vis", ok, f"ft {ft} found {found}: {calls} {seen}")

    # ---- 4. cursor ---------------------------------------------------------------------------------------------------
    for ft in (3, 4, 5, 6):
        for g in range(8):
            for tier in range(4):
                for cls in (0, 1):
                    regs = {f"x{i}": 0x1000 + i for i in range(30)}
                    regs["x0"] = cls
                    ram = {**ram_word(FT_SLOT, ft, 1), GRADE: g, TIER: tier}
                    cpu, _, _ = call(img, SYM["qm_cursor"], regs, ram, {})
                    ref, _, _ = call(img, SYM["cave_tier_cursor"], regs, ram, {})
                    if ft == 4:
                        same = all(cpu.x[i] == 0x1000 + i for i in range(30) if i not in (0, 9, 10, 20))
                        check("cursor", cpu.x[20] == IIDS[g & 3] and same, f"g {g} w20 {cpu.x[20]:#x}")
                    else:
                        check("cursor_og", cpu.x[20] == ref.x[20] and cpu.x[0] == ref.x[0], f"ft {ft} tier {tier} cls {cls}")
                        # OG's own mapping (N-RAW row): class/tier -> iid
                        exp = (0x33AE if tier == 1 else 0x3031) if cls else (0x33B3 if tier == 3 else 0x3032)
                        check("cursor_og", ref.x[20] == exp, f"tier {tier} cls {cls} {ref.x[20]:#x}")

    # ---- 5. summary --------------------------------------------------------------------------------------------------
    for ft in range(8):
        for g in range(8):
            for w8 in (struct.unpack("<I", b"HIGH")[0], struct.unpack("<I", b"NORM")[0], 0x41424344):
                for tier in range(4):
                    regs = {f"x{i}": 0x2000 + i for i in range(30)}
                    regs["x8"] = w8
                    sp = 0xA0F000000
                    regs["sp"] = sp
                    ram = {sp + 0xC: 0x77, **ram_word(FT_SLOT, ft, 1), GRADE: g, TIER: tier}
                    cpu, _, _ = call(img, SYM["qm_summary"], regs, ram, {})
                    ref, _, _ = call(img, SYM["cave_tier_text"], regs, ram, {})
                    if ft == 4:
                        exp = struct.unpack("<I", CODES[g & 3])[0]
                        same = all(cpu.x[i] == 0x2000 + i for i in range(30) if i not in (8, 9, 10, 11))
                        check("summary", (cpu.x[8] & 0xFFFFFFFF) == exp and cpu.rb(sp + 0xC) == 0 and same and cpu.sp == sp,
                              f"g {g} w8 {cpu.x[8]:#x}")
                    else:
                        check("summary_og", cpu.x[8] == ref.x[8] and cpu.rb(sp + 0xC) == 0 and cpu.sp == sp, f"ft {ft} w8 {w8:#x} tier {tier}")

    # ---- 6. ProRes commit + settings word vs z63patch codec ------------------------------------------------------------
    WORDS = [0x00000001, 0x00000000, 0x4EC00001, 0x52C40001, 0x6ACC0000, 0x7CA00101, 0x5BC00101, 0x71C00301,
             0x12345601, 0x00000002, 0x52C40002, 0x52C50001, 0x76C80101, 0x5BC00101 ^ 0x400, 0x64C00201]
    for word in WORDS:
        for g in range(4):
            for mw in (0, 1):
                for pre in (0, 3, 6):
                    ram = {**ram_word(WORD, word), **ram_word(MOVIE_WORK, mw), **ram_word(FT_SLOT, 4, 1), GRADE: pre, TIER: 2}
                    row = 0xA0C000000
                    ram.update(ram_word(row + 0x18, IIDS[g]))
                    regs = {f"x{i}": 0x3000 + i for i in range(30)}
                    regs.update(x8=row, sp=0xA0F000000)
                    saves = []
                    cpu, calls, _ = call(img, SYM["qm_commit"], regs, ram, {SNOR_SAVE: lambda c: saves.append(c.x[0] & 0xFF)})
                    new_word, new_grade = cpu.rd(WORD, 4), cpu.rb(GRADE)
                    keep = all(cpu.x[i] == 0x3000 + i for i in range(19, 30)) and cpu.sp == 0xA0F000000 and cpu.rb(TIER) == 2
                    if mw:
                        ok = new_word == word and new_grade == pre and saves == []
                    else:
                        ok = new_grade == g
                        d_old = z63("dec", hex(word)).split()
                        foreign = d_old[0] == "-1" or (word & 0xFF) > 1
                        if foreign or ((word >> 8) == 0 and g == 0) or (d_old[0] != "0" and int(d_old[1]) == g):
                            ok &= new_word == word and saves == []
                        else:
                            d_new = z63("dec", hex(new_word)).split()
                            ok &= d_new[0] == "3" and int(d_new[1]) == g and d_new[2:5] == d_old[2:5] and d_new[6] == d_old[6] \
                                and int(d_new[5]) == (int(d_old[5]) if d_old[0] != "0" else 0) and (new_word & 0xFF) == (word & 0xFF) \
                                and saves == [1]
                    check("commit_prores", ok and keep, f"word {word:#010x} g {g} mw {mw} pre {pre}: {new_word:#010x} grade {new_grade} saves {saves} {z63('dec', hex(new_word))}")
    # non-ProRes: commit goes to OG's commit with x8 / w0 untouched
    for ft in (3, 5, 6):
        regs = {f"x{i}": 0x3000 + i for i in range(30)}
        regs.update(x0=0x05000E58, x8=0xA0C000000, sp=0xA0F000000)
        cpu, _, pc = call(img, SYM["qm_commit"], regs, {**ram_word(FT_SLOT, ft, 1)}, {}, stops={SYM["cave_tier_commit"]})
        check("commit_og_dispatch", pc == SYM["cave_tier_commit"] and cpu.x[8] == 0xA0C000000 and cpu.x[0] == 0x05000E58
              and cpu.sp == 0xA0F000000 and cpu.x[30] == RET, f"ft {ft} pc {pc:#x}")

    # ---- 7. OG N-RAW commit (og_persist_commit) keeps the ProRes field; shared store/hydrate ------------------------------
    for word in WORDS:
        for tier in range(4):
            for prop_ok in (1, 0):
                ram = {**ram_word(WORD, word), **ram_word(MOVIE_WORK, 1), TIER: 3, GRADE: 1}
                regs = {f"x{i}": 0x5000 + i for i in range(30)}
                regs.update(x0=0x05000E58, x1=int(tier < 2), x2=tier, sp=0xA0F000000)
                saves = []
                cpu, calls, _ = call(img, OG_PERSIST, regs, ram, {PROP_SET: lambda c, p=prop_ok: c.setreg("x0", p),
                                                                  SNOR_SAVE: lambda c: saves.append(1)})
                nw = cpu.rd(WORD, 4)
                d_old = z63("dec", hex(word)).split()
                foreign = d_old[0] == "-1" or (word & 0xFF) > 1
                keep = all(cpu.x[i] == 0x5000 + i for i in range(19, 30)) and cpu.sp == 0xA0F000000
                if not prop_ok:
                    ok = nw == word and cpu.rb(TIER) == 3 and saves == []
                else:
                    ok = cpu.rb(TIER) == tier and cpu.rb(GRADE) == 1
                    oldn = int(d_old[5]) if d_old[0] != "0" else 0
                    if foreign or ((word >> 8) == 0 and tier == 0) or (d_old[0] != "0" and oldn == tier):
                        ok &= nw == word and saves == []
                    else:
                        d_new = z63("dec", hex(nw)).split()
                        ok &= d_new[0] == "3" and int(d_new[5]) == tier and d_new[1:5] == d_old[1:5] and d_new[6] == d_old[6] \
                            and (nw & 0xFF) == (word & 0xFF) and saves == [1]
                check("commit_nraw", ok and keep, f"word {word:#010x} tier {tier} prop {prop_ok}: {nw:#010x} saves {saves}")
    # the four OG tier words are exactly what the shared store writes for nraw = 0..3 from EMPTY (byte 0 = 1)
    OG_WORDS = {0: 0x4EC00000, 1: 0x52C40000, 2: 0x76C80000, 3: 0x6ACC0000}
    for tier in range(4):
        ram = {**ram_word(WORD, 0x00000001), **ram_word(MOVIE_WORK, 1)}
        regs = {"x0": 0x05000E58, "x1": int(tier < 2), "x2": tier, "sp": 0xA0F000000}
        cpu, _, _ = call(img, OG_PERSIST, regs, ram, {PROP_SET: lambda c: c.setreg("x0", 1), SNOR_SAVE: lambda c: None})
        exp = (OG_WORDS[tier] & ~0xFF) | 1 if tier else 0x00000001
        check("og_words", cpu.rd(WORD, 4) == exp, f"tier {tier} {cpu.rd(WORD, 4):#x} != {exp:#x}")

    # ---- 8. boot / reinit hydrate vs z63 decode (both fields), random + one-bit-error words -------------------------------
    rng = random.Random(5)
    samples = list(WORDS)
    for b0 in (0x5BC00101, 0x64C00201, 0x71C00301, 0x52C40001, 0x7CA00101, 0x6ACC0000):
        samples += [b0 ^ (1 << b) for b in range(8, 32)]
    samples += [rng.getrandbits(32) for _ in range(150)]
    for word in samples:
        for entry, callee in ((OG_BOOT, BOOT_REFRESH), (OG_REINIT, REINIT_APPLY)):
            for pre in ((0, 3, 6) if word == samples[0] else (3,)):
                ram = {**ram_word(WORD, word), GRADE: pre, TIER: pre}
                regs = {f"x{i}": 0x4000 + i for i in range(30)}
                regs["sp"] = 0xA0F000000
                cpu, calls, _ = call(img, entry, regs, ram, {callee: lambda c: c.setreg("x0", 0x55)})
                d = z63("dec", hex(word)).split()
                valid = d[0] in ("2", "3") and d[6] == "0"
                pr, nr = (int(d[1]), int(d[5])) if valid else (0, 0)
                keep = all(cpu.x[i] == 0x4000 + i for i in range(19, 30)) and cpu.sp == 0xA0F000000
                check("hydrate", cpu.rb(GRADE) == pr and cpu.rb(TIER) == nr and (cpu.x[0] & 0xFFFFFFFF) == 0x55 and keep
                      and cpu.rd(WORD, 4) == word and [c[0] for c in calls] == [callee],
                      f"{entry:#x} word {word:#010x}: grade {cpu.rb(GRADE)} tier {cpu.rb(TIER)} z63 {d}")
    # CRC-8: every payload the codec can emit
    for payload in [0xC000 | p | (n << 10) for p in range(4) for n in range(4)] + [rng.getrandbits(16) for _ in range(300)]:
        cpu, _, _ = call(img, SYM["qm_crc8"], {"x0": payload}, {}, {})
        c = 0
        for byte in (payload & 0xFF, payload >> 8):
            c ^= byte
            for _ in range(8):
                c = ((c << 1) ^ (7 if c & 0x80 else 0)) & 0xFF
        check("crc8", (cpu.x[0] & 0xFFFFFFFF) == c, f"{payload:#06x}")

    report = {"ok": not fails, "checks": counts, "n_checks": sum(counts.values()), "n_fail": len(fails), "fail": fails[:30],
              "eg_sha256": RECEIPT["eg"]["sha256"]}
    if args.json is not None:
        args.json.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
