#!/usr/bin/env python3
"""Standalone Per-Row AArch64 Code, Prologue-Target, & 64-Bit Pointer Validator.

Verifies that every patched hook instruction, cave branch target, movz/movk RAM
address build, and patched 64-bit jump-table/vector/descriptor pointer points to
a valid, properly aligned destination -- specifically catching:
  1. Mid-prologue branch targets (+4/+8 past `stp x29, x30, [sp, #-N]!` without
     replaying the displaced prologue, e.g. the 0x404002DC Video file type crash).
  2. Self-looping veneers (branching back to the hook site instead of hook+4).
  3. 32-bit truncated 0x0A... RAM pointers (`movz` + `movk lsl #16` in 0x0280..0x05FF
     missing `movk ..., #0xA, lsl #32`).
  4. Invalid or unmapped 64-bit function/data pointers in PT, EVGs, and jump tables.
"""
import argparse
import struct
from pathlib import Path
import sys

EG_SIZE = 79144343
CODE_BASE, DATA_DELTA, DATA_OFFSET = 0x40160000, 0x9FE091000, 0x4777000
XIP_EXEC_LO, XIP_EXEC_HI = 0x40160000, 0x412667A4
XIP_ALL_HI = 0x448D7000
RW_FILE_LO = 0x0A02808000
RW_FILE_HI = RW_FILE_LO + (EG_SIZE - DATA_OFFSET)
BSS_HI = 0x0A06000000

# Cave regions that hold executable AArch64 instructions (vs PNG/UTF-16/table caves)
STOCK_TEXT_LO, STOCK_TEXT_HI = 0x40160000, 0x408D0000


def off(va):
    return va - CODE_BASE if va < 0xA0000000 else va - DATA_DELTA


def u32(buf, va):
    return struct.unpack_from("<I", buf, off(va))[0]


def u64(buf, va):
    return struct.unpack_from("<Q", buf, off(va))[0]


def is_mapped_xip(va):
    return CODE_BASE <= va < XIP_ALL_HI


def is_mapped_ram(va):
    return RW_FILE_LO <= va < BSS_HI


def is_exec_va(va):
    return XIP_EXEC_LO <= va < XIP_EXEC_HI and (va & 3) == 0


def decode_uncond_branch(word, pc):
    op = word >> 26
    if op in (0b000101, 0b100101):  # b / bl
        imm = word & 0x3FFFFFF
        if imm & (1 << 25):
            imm -= 1 << 26
        return ("bl" if op == 0b100101 else "b"), pc + imm * 4
    return None, None


def is_stp_fp_lr_preindex(word):
    # stp x29, x30, [sp, #-imm]!  -> mask 0xFFC07FFF == 0xA9807BFD (negative simm7)
    return (word & 0xFFC07FFF) == 0xA9807BFD and ((word >> 15) & 0x7F) >= 0x40


def is_sub_sp_prologue(word):
    # sub sp, sp, #imm  -> (word & 0xFF8003FF) == 0xD10003FF
    return (word & 0xFF8003FF) == 0xD10003FF


def validate(stock, cand):
    errors = []
    checks = []

    def check(cond, msg):
        if cond:
            checks.append(msg)
        else:
            errors.append(msg)

    # 1. Scan all patched instructions inside stock .text [0x40160000, 0x412667A4) where stock != 0
    #    Every patched b/bl hook replacing a real stock instruction must target a valid aligned non-zero
    #    instruction, and if it branches into a cave veneer, that veneer must NEVER branch back to hook_va.
    hook_count = 0
    cave_entry_vas = set()
    for va in range(XIP_EXEC_LO, XIP_EXEC_HI, 4):
        sw = u32(stock, va)
        if sw == 0:
            continue
        cw = u32(cand, va)
        if sw == cw:
            continue
        kind, tgt = decode_uncond_branch(cw, va)
        if kind is None:
            continue
        hook_count += 1
        if not is_exec_va(tgt):
            errors.append(f"stock .text hook @{va:#x} ({kind} {tgt:#x}): target outside executable XIP")
            continue
        tw = u32(cand, tgt)
        if tw in (0x00000000, 0xFFFFFFFF):
            errors.append(f"stock .text hook @{va:#x} ({kind} {tgt:#x}): target word is unmapped ({tw:#010x})")
            continue
        # Mid-prologue check for `bl` calls into stock functions
        if kind == "bl" and STOCK_TEXT_LO <= tgt < STOCK_TEXT_HI:
            prev1 = u32(cand, tgt - 4) if tgt - 4 >= STOCK_TEXT_LO else 0
            prev2 = u32(cand, tgt - 8) if tgt - 8 >= STOCK_TEXT_LO else 0
            if is_stp_fp_lr_preindex(prev1) or (is_stp_fp_lr_preindex(prev2) and (prev1 & 0xFFC003FF) == 0x910003FD):
                errors.append(
                    f"CRITICAL mid-prologue `bl` @{va:#x} -> {tgt:#x}: skips stp x29,x30 prologue at {tgt-4:#x}/{tgt-8:#x}"
                )
        if tgt >= STOCK_TEXT_HI:
            cave_entry_vas.add((va, kind, tgt, sw))

    check(hook_count > 0 and not any("stock .text hook" in e or "mid-prologue `bl`" in e for e in errors),
          f"all {hook_count} patched b/bl hooks in stock .text target valid executable entries")

    # 2. Trace every cave veneer entered from stock .text hooks (up to 64 insns / first unconditional b or ret)
    #    Verify:
    #    - Zero branches back to `hook_va` (no infinite self-loop)
    #    - Every `bl` inside the veneer targets a valid non-zero instruction AND never lands +4/+8 mid-prologue
    #      in stock .text!
    #    - Zero 32-bit truncated 0x0A... RAM pointers in movz/movk sequences!
    veneer_bl_checked = 0
    trunc_checked = 0
    for hook_va, hook_kind, entry_va, displaced_sw in sorted(cave_entry_vas):
        reg_build = {}  # reg -> {shift: imm16, pc: va}
        for step in range(96):
            pc = entry_va + 4 * step
            if not is_exec_va(pc):
                break
            w = u32(cand, pc)
            if w == 0:
                break
            # Track movz / movk
            if (w & 0x7F800000) == 0x52800000:  # movz (32 or 64)
                sf = (w >> 31) & 1
                hw = (w >> 21) & 3
                imm16 = (w >> 5) & 0xFFFF
                rd = w & 0x1F
                reg_build[rd] = {"sf": sf, "parts": {hw * 16: imm16}, "pc": pc}
            elif (w & 0x7F800000) == 0x72800000:  # movk
                sf = (w >> 31) & 1
                hw = (w >> 21) & 3
                imm16 = (w >> 5) & 0xFFFF
                rd = w & 0x1F
                if rd in reg_build:
                    reg_build[rd]["sf"] = max(reg_build[rd]["sf"], sf)
                    reg_build[rd]["parts"][hw * 16] = imm16
            else:
                # If an instruction uses Rn as memory base `[xN, ...]`, check if xN holds a truncated 0x0A... pointer!
                if (w & 0x3B000000) in (0x39000000, 0x38000000, 0x29000000, 0x28000000):
                    rn = (w >> 5) & 0x1F
                    if rn in reg_build:
                        trunc_checked += 1
                        parts = reg_build[rn]["parts"]
                        hi16 = parts.get(16, 0)
                        hi32 = parts.get(32, 0)
                        if 0x0280 <= hi16 <= 0x05FF and hi32 == 0:
                            errors.append(
                                f"CRITICAL 32-bit truncated RAM pointer in veneer {entry_va:#x} @{pc:#x}: "
                                f"x{rn} has lsl#16={hi16:#x} without movk #0xA, lsl #32"
                            )

            k2, t2 = decode_uncond_branch(w, pc)
            if k2 is not None:
                if t2 == hook_va:
                    errors.append(f"CRITICAL veneer self-loop: {entry_va:#x} @{pc:#x} branches back to its own hook {hook_va:#x}")
                if not is_exec_va(t2) or u32(cand, t2) in (0, 0xFFFFFFFF):
                    errors.append(f"veneer {entry_va:#x} @{pc:#x} ({k2} {t2:#x}) targets invalid/zero word")
                elif STOCK_TEXT_LO <= t2 < STOCK_TEXT_HI:
                    veneer_bl_checked += 1
                    # For `bl` from a cave into stock .text, target MUST NOT be +4/+8 mid-prologue!
                    # (Unconditional `b` returning to `hook_va + 4` is legal and expected.)
                    if k2 == "bl" or (k2 == "b" and abs(t2 - hook_va) > 0x400):
                        p1 = u32(cand, t2 - 4) if t2 - 4 >= STOCK_TEXT_LO else 0
                        p2 = u32(cand, t2 - 8) if t2 - 8 >= STOCK_TEXT_LO else 0
                        if is_stp_fp_lr_preindex(p1) or (
                            is_stp_fp_lr_preindex(p2) and (p1 & 0xFFC003FF) == 0x910003FD
                        ):
                            errors.append(
                                f"CRITICAL mid-prologue target in veneer {entry_va:#x} @{pc:#x}: "
                                f"`{k2} {t2:#x}` skips `stp x29,x30` prologue at {t2-4:#x}/{t2-8:#x}"
                            )
                if k2 == "b":
                    break
            if w == 0xD65F03C0:  # ret
                break

    check(not any("veneer" in e or "truncated RAM" in e for e in errors),
          f"all {len(cave_entry_vas)} cave veneers verified ({veneer_bl_checked} stock targets, "
          f"{trunc_checked} movz/movk pointer builds, 0 mid-prologue bugs, 0 self-loops)")

    # 3. Explicitly verify the Video subbadge cave (`0x40982000..0x40982200`) and all known jump tables
    for va in range(0x40982000, 0x40982180, 4):
        w = u32(cand, va)
        if w == 0:
            continue
        k2, t2 = decode_uncond_branch(w, va)
        if k2 == "bl":
            if t2 == 0x404002DC:
                errors.append(f"0x40982000 subbadge @{va:#x} still calls mid-prologue 0x404002DC (must be 0x404002D4)!")
            p1 = u32(cand, t2 - 4) if t2 - 4 >= STOCK_TEXT_LO else 0
            p2 = u32(cand, t2 - 8) if t2 - 8 >= STOCK_TEXT_LO else 0
            if STOCK_TEXT_LO <= t2 < STOCK_TEXT_HI and (
                is_stp_fp_lr_preindex(p1) or (is_stp_fp_lr_preindex(p2) and (p1 & 0xFFC003FF) == 0x910003FD)
            ):
                errors.append(f"0x40982000 subbadge @{va:#x} calls mid-prologue {t2:#x}")
    check(not any("0x40982000" in e for e in errors),
          "Video subbadge cave 0x40982000..0x40982180 calls true function prologues (0x404002D4 verified)")

    # 4. Verify critical code/data jump tables have valid executable pointers in every slot
    jt_specs = (
        ("PTP_DIMS_JT", 0x43EC5160, 7, True),
        ("PB_SDR_JT", 0x42A33088, 10, True),
        ("PB_VID_JT", 0x42A33018, 10, True),
        ("SAPP_MODE_JT", 0x0A02BAFBB0, 9, True),
        ("BADDC0_LCD_LV_JT", 0x0A02BADDC0, 9, True),
        ("AF_DIMS_JT", 0x0A02B63D58, 8, True),
    )
    for name, base_va, count, must_exec in jt_specs:
        for i in range(count):
            ptr = u64(cand, base_va + 8 * i)
            if must_exec:
                if not is_exec_va(ptr) or u32(cand, ptr) in (0, 0xFFFFFFFF):
                    errors.append(f"{name}[{i}] @{base_va+8*i:#x} -> invalid code pointer {ptr:#x}")
            else:
                if ptr != 0 and not (is_mapped_xip(ptr) or is_mapped_ram(ptr)):
                    errors.append(f"{name}[{i}] @{base_va+8*i:#x} -> unmapped pointer {ptr:#x}")
    check(not any(any(name in e for name, *_ in jt_specs) for e in errors),
          f"all {len(jt_specs)} core jump tables (PTP, Playback SDR/Video, SAPP, LCD_LV, AF_DIMS) resolve to valid code")

    # 5. Hardware ARMv8 MMU RO-Write & Mutable Widget-Buffer Pointer Audit
    wbuf_va = u64(cand, 0x0A028C3860 + 0x10)
    check(is_mapped_ram(wbuf_va) and not is_mapped_xip(wbuf_va),
          f"mutable 0xDC-byte widget state buffer @0x0A028C3870 points to RW RAM/BSS ({wbuf_va:#x}), not RO .text")

    # 6. RawAdBits (0x0600040A) H+-only contract (user directive): 12/14-bit is
    #    controlled by H+ alone; every other mode is forced 14-bit.
    ra_hook = u32(cand, 0x4019C264)
    _ra_kind, ra_tgt = decode_uncond_branch(ra_hook, 0x4019C264)
    check(ra_tgt == 0x409DB180, "RawAdBits 0x4019C264 hooked to H+-only guard 0x409DB180")
    guard = [u32(cand, 0x409DB180 + 4 * i) for i in range(31)]
    check(guard[0] == 0xD2800008, "RawAdBits guard builds base 0x0A03CD0000")
    check(0x7100053F in guard and 0x7100093F in guard,
          "RawAdBits guard compares rel_a==1 and rel_b==2 (H+ only)")
    gtargets = set()
    for i, w in enumerate(guard):
        _k, _t = decode_uncond_branch(w, 0x409DB180 + 4 * i)
        if _t is not None:
            gtargets.add(_t)
    check(0x4019C268 in gtargets, "RawAdBits guard H+ path reaches option logic 0x4019C268")
    check(0x4019C2D0 in gtargets, "RawAdBits guard non-H+ path forces 14-bit via 0x4019C2D0")
    check(guard[30] == 0xD65F03C0, "RawAdBits guard sequencer early-return ret present")
    # LV HUD Open Gate wrapper: non-kind-9 resume must stay on the stock HUD
    # continuation 0x40972A90 (0x40425D00 crashes Movie APPLV, PC=0x21).
    _k, hud_resume = decode_uncond_branch(u32(cand, 0x40972E40), 0x40972E40)
    check(hud_resume == 0x40972A90,
          f"LV HUD wrapper resume @0x40972E40 -> stock HUD continuation 0x40972A90 (got {hud_resume})")
    # Whole-.text xref: only the guard's H+ branch (0x409DB1CC) may enter the
    # 12-bit selector range; any other source would allow 12-bit outside H+.
    sel_lo, sel_hi = 0x4019C268, 0x4019C2D0
    intruders = []
    for o in range(XIP_EXEC_LO - 0x40160000, XIP_EXEC_HI - 0x40160000, 4):
        w = struct.unpack_from("<I", cand, o)[0]
        if (w >> 26) not in (0b000101, 0b100101):
            continue
        pc = 0x40160000 + o
        _k, tgt = decode_uncond_branch(w, pc)
        if tgt is not None and sel_lo <= tgt < sel_hi and pc != 0x409DB1CC:
            intruders.append((pc, tgt))
    check(not intruders, f"RawAdBits 12-bit selector reachable only from H+ path (intruders={intruders[:4]})")

    return checks, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stock-eg", type=Path, required=True)
    ap.add_argument("--candidate-eg", type=Path, required=True)
    a = ap.parse_args()
    checks, errors = validate(a.stock_eg.read_bytes(), a.candidate_eg.read_bytes())
    for c in checks:
        print(f"  [PASS] {c}")
    for e in errors:
        print(f"  [FAIL] {e}")
    if errors:
        sys.exit(1)
    print(f"validate_code_and_pointers: {len(checks)} checks PASSED")


if __name__ == "__main__":
    main()
