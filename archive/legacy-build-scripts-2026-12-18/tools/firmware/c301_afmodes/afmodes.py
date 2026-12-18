#!/usr/bin/env python3
"""Zf/Z8 C3.01 subject-detection mode resolver (host/static, read-only).

Derives mode -> slot -> ResID -> Span -> container from EG bytes:
  - ResMap/Span tables in RW .data (VMA 0x0A02808000 <- file base per image)
  - slot-dispatch compare/move immediates at verified sites (word-decoded)
  - PCNN container headers at Span starts

Dispatch (verified in af-modes-r1 evidence 02):
  Zf (res_lookup 0x40C9C6C8, limit 10): Slot1 mode==5 ? 744 : 740 @0x40FAD5A0;
      Slot2 mode==6 ? 754 : 750 @0x40FADD54 (no cmp #7 / no 770 anywhere).
  Z8 (res_lookup 0x40C9B434, limit 9): Slot1 mode==5 ? 744 : 740 @0x40FE75D8;
      Slot2 mode==7 ? 770 : (mode==6 ? 754 : 750) @0x40FE7D80/0x40FE7D9C.
  Slot0 = 700 unconditional, Slot3 = 760 unconditional (both images).

Mode enum (verified via menu commit tables in Zf, evidence 05/11):
  0=Off 1=Auto 2=People 3=Animal 4=Vehicle 5=Birds 6=Airplanes 7=Trains(Z8 only)
"""
import hashlib, mmap, struct

BASE = 0x40160000
DATA_VMA = 0x0A02808000

PROFILES = {
    "zf": dict(data_file_base=0x04777000, resmap_va=0x0A02813270, span_va=0x0A02813180,
               resmap_count=10,
               slot1_cmp_va=0x40FAD5A0, slot1_movz_va=0x40FAD5A4,
               slot2_cmp6_va=0x40FADD54, slot2_movz754_va=0x40FADD58,
               slot2_block=(0x40FADD30, 0x40FADD80)),
    "z8": dict(data_file_base=0x04B13000, resmap_va=0x0A02813330, span_va=0x0A02813258,
               resmap_count=9,
               slot1_cmp_va=0x40FE75D8, slot1_movz_va=0x40FE75DC,
               slot2_cmp6_va=0x40FE7D9C, slot2_movz754_va=0x40FE7DA0,
               slot2_cmp7_va=0x40FE7D80, slot2_movz770_va=0x40FE7D8C,
               slot2_block=(0x40FE7D68, 0x40FE7DC0)),
}

MODE_NAMES = {0: "Off", 1: "Auto", 2: "People", 3: "Animal",
              4: "Vehicle", 5: "Birds", 6: "Airplanes", 7: "Trains"}


class TrainsUnavailable(RuntimeError):
    pass


def load(path):
    f = open(path, "rb")
    return mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)


def _u32(mm, file_off):
    return struct.unpack_from("<I", mm, file_off)[0]


def word_at_va(mm, va):
    return _u32(mm, va - BASE)


def decode_cmp_imm(w):
    """Return (rn, imm12) for CMP Wn,#imm (SUBS imm, Rd=31) else None."""
    if (w & 0xFFE0001F) != 0x7100001F:
        return None
    return ((w >> 5) & 0x1F, (w >> 10) & 0xFFF)


def decode_movz_w(w):
    """Return (rd, imm16) for MOVZ Wn,#imm16 (LSL 0) else None."""
    if (w & 0xFF800000) != 0x52800000 or ((w >> 21) & 0x3) != 0:
        return None
    return (w & 0x1F, (w >> 5) & 0xFFFF)


def parse_resmap(mm, prof):
    name = prof
    p = PROFILES[prof]
    base = p["resmap_va"] - DATA_VMA + p["data_file_base"]
    out = {}
    for i in range(p["resmap_count"]):
        res, sub, kind, span_idx, loaded = struct.unpack_from("<5I", mm, base + i * 20)
        out[res] = dict(row=i, sub=sub, kind=kind, span_idx=span_idx,
                        loaded_va=p["resmap_va"] + i * 20 + 16)
    return out


def parse_span(mm, prof):
    p = PROFILES[prof]
    base = p["span_va"] - DATA_VMA + p["data_file_base"]
    out = []
    for i in range(p["resmap_count"]):
        start, end, _z = struct.unpack_from("<3Q", mm, base + i * 24)
        out.append(dict(index=i, start_va=start, end_va=end, bytes=end - start))
    return out


def container_info(mm, va):
    o = va - BASE
    hoff, plen, total = struct.unpack_from("<QQQ", mm, o + 0x18)
    body = bytes(mm[o + hoff:o + hoff + plen])
    return dict(va=va, file_off=o, hoff=hoff, plen=plen, total=total,
                body_sha256=hashlib.sha256(body).hexdigest(),
                container_sha256=hashlib.sha256(bytes(mm[o:o + total])).hexdigest())


def verify_dispatch(mm, prof_name):
    """Assert slot-dispatch immediates at the profile's verified sites."""
    p = PROFILES[prof_name]
    checks = []
    c = decode_cmp_imm(word_at_va(mm, p["slot1_cmp_va"]))
    checks.append(("slot1 cmp #5", c is not None and c[1] == 5))
    m = decode_movz_w(word_at_va(mm, p["slot1_movz_va"]))
    checks.append(("slot1 movz #744", m is not None and m[1] == 744))
    c = decode_cmp_imm(word_at_va(mm, p["slot2_cmp6_va"]))
    checks.append(("slot2 cmp #6", c is not None and c[1] == 6))
    m = decode_movz_w(word_at_va(mm, p["slot2_movz754_va"]))
    checks.append(("slot2 movz #754", m is not None and m[1] == 754))
    if prof_name == "z8":
        c = decode_cmp_imm(word_at_va(mm, p["slot2_cmp7_va"]))
        checks.append(("slot2 cmp #7", c is not None and c[1] == 7))
        m = decode_movz_w(word_at_va(mm, p["slot2_movz770_va"]))
        checks.append(("slot2 movz #770", m is not None and m[1] == 770))
    else:
        lo, hi = p["slot2_block"]
        found770 = any((decode_movz_w(word_at_va(mm, va)) or (0, 0))[1] == 770
                       for va in range(lo, hi, 4))
        foundcmp7 = any((decode_cmp_imm(word_at_va(mm, va)) or (0, -1))[1] == 7
                        for va in range(lo, hi, 4))
        checks.append(("slot2 block has no movz #770", not found770))
        checks.append(("slot2 block has no cmp #7", not foundcmp7))
    failed = [n for n, ok in checks if not ok]
    if failed:
        raise AssertionError(f"{prof_name} dispatch verify failed: {failed}")
    return checks


def resolve_mode(mm, prof_name, mode):
    """Return dict(slot, resid, span_idx, container) for a mode value.

    Raises TrainsUnavailable for mode 7 on Zf (no 770 row/span/cmp#7).
    """
    p = PROFILES[prof_name]
    verify_dispatch(mm, prof_name)
    resmap = parse_resmap(mm, prof_name)
    spans = parse_span(mm, prof_name)

    def pick(slot, resid):
        if resid not in resmap:
            raise TrainsUnavailable(
                f"ResID {resid} has no ResMap row in {prof_name} image")
        row = resmap[resid]
        span = spans[row["span_idx"]]
        return dict(mode=mode, mode_name=MODE_NAMES.get(mode, "?"), slot=slot,
                    resid=resid, span_idx=row["span_idx"],
                    container=container_info(mm, span["start_va"]))

    if mode == 7:
        if prof_name != "z8" or 770 not in resmap:
            raise TrainsUnavailable(
                "mode 7 (Trains/770) not dispatchable in this image: "
                "no ResMap row, no Span entry, no cmp #7 at Slot2")
        return dict(slot0=pick(0, 700), slot1=pick(1, 740),
                    slot2=pick(2, 770), slot3=pick(3, 760), mode=mode,
                    mode_name=MODE_NAMES.get(mode, "?"))
    slot1 = 744 if mode == 5 else 740
    slot2 = 754 if mode == 6 else 750
    return dict(slot0=pick(0, 700), slot1=pick(1, slot1),
                slot2=pick(2, slot2), slot3=pick(3, 760), mode=mode,
                mode_name=MODE_NAMES.get(mode, "?"))


def u32s_at_va(mm, va, n):
    return [struct.unpack_from("<I", mm, va - BASE + i * 4)[0] for i in range(n)]
