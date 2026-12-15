#!/usr/bin/env python3
"""Check a built image (or update file) without using build.py's applier.

  verify.py --stock-eg S --image I.eg.bin
  verify.py --stock-eg S --image I.eg.bin --package Z_f_0301.bin --stream X --k8 K

Every byte of I that differs from stock must be claimed by exactly one feature record, the version string
or the CRC trailer. V2 uses the source layout to check hook targets and movie menu bindings.
Use validation/run_all_validations.py for disassembly, frame, artwork and subsystem checks.
"""
import argparse
import binascii
import hashlib
import json
from pathlib import Path
import struct
import zlib

HERE = Path(__file__).resolve().parent

EG_SIZE = 79144343
CODE_BASE = 0x40160000
TEXT_END = 0x412667A4
WLM_END = 0x41600000
XIP_END = 0x448D7000
DATA_BASE = 0x0A02808000
DATA_DELTA = 0x9FE091000
DATA_OFFSET = 0x4777000

BASE_NONCODE_RANGES = (
    (0x401E6400, 0x401E6E00),
    (0x401E9100, 0x401E9200),
    (0x401EF000, 0x401EF0FC),
    (0x401F1000, 0x401F5000),
    (0x408DBE00, 0x408DBF00),
)

LEGACY_BASE_PNG_VAS = frozenset({
    0x408EDC00,  # 0x7200 36x36 blank black spacer
    0x40960100,  # 0x7332 base sprite
    0x40960410,  # 0x7333 base sprite
    0x409A4CC8,  # 0x7356 dead CSM d1 badge
    0x409A4DE8,  # 0x7357 dead CSM *d1 badge
})

FORBIDDEN_STRINGS = (
    "Secondary slot video",
    "Proxy to secondary",
    "M43 (17x13)",
    "CX (13x9)",
    "Black level flicker",
)


def fail(message):
    raise SystemExit("FAIL " + message)


def _off(va):
    if CODE_BASE <= va < XIP_END:
        return va - CODE_BASE
    if DATA_BASE <= va < DATA_BASE + (EG_SIZE - 2 - DATA_OFFSET):
        return va - DATA_DELTA
    return -1


# RW .bss tail past EG EOF: zero-initialised at runtime (lane6 relocated the
# mutable 0xDC widget state buffer to 0x0A04D83500, which PT[0x10F] desc+0x10
# points at). Content is not file-backed, so only range validity is checkable.
BSS_BASE, BSS_END = 0x0A02C0D000, 0x0A04D84000


def _in_bss(va, n=1):
    return BSS_BASE <= va and va + n <= BSS_END


def _valid_va(va, n=1):
    if _in_bss(va, n):
        return True
    o = _off(va)
    return o >= 0 and o + n <= EG_SIZE - 2


def _u16(buf, va):
    return struct.unpack_from("<H", buf, _off(va))[0]


def _u32(buf, va):
    return struct.unpack_from("<I", buf, _off(va))[0]


def _u64(buf, va):
    return struct.unpack_from("<Q", buf, _off(va))[0]


def _is_prologue_insn(w):
    if (w & 0xFFC003E0) == 0xA98003E0 and ((w >> 15) & 0x40):
        return True
    if (w & 0xFFF00FE0) == 0xF8100FE0:
        return True
    if (w & 0xFF8003FF) == 0xD10003FF:
        return True
    if w in (0xD503233F, 0xD503245F, 0xD503249F, 0xD50324DF):
        return True
    return False


def _is_prev_func_boundary(w_prev):
    if w_prev in (0xD65F03C0, 0x00000000, 0xD503201F):
        return True
    if (w_prev & 0xFC000000) == 0x14000000:
        return True
    if (w_prev & 0xFFFFFC1F) == 0xD61F0000:
        return True
    return False


def _collect_noncode_bitmap(image):
    limit = _off(TEXT_END)
    skip = bytearray(limit)

    def mark(va_lo, va_hi):
        lo = max(0, va_lo - CODE_BASE)
        hi = min(limit, va_hi - CODE_BASE)
        if lo < hi:
            skip[lo:hi] = b"\x01" * (hi - lo)

    for va_lo, va_hi in BASE_NONCODE_RANGES:
        mark(va_lo, va_hi)

    pos = image.find(b"\x89PNG\r\n\x1a\n", 0, limit)
    while pos != -1:
        iend = image.find(b"IEND\xaeB`\x82", pos, min(pos + 65536, limit))
        if iend != -1:
            skip[pos:iend + 8] = b"\x01" * (iend + 8 - pos)
            pos = image.find(b"\x89PNG\r\n\x1a\n", iend + 8, limit)
        else:
            pos = image.find(b"\x89PNG\r\n\x1a\n", pos + 8, limit)

    pt_base = 0x0A028F9458
    for pid in range(0x6C6):
        pva = pt_base + pid * 0x60
        hdr = _u64(image, pva)
        vec_va = _u64(image, pva + 0x28)
        desc_va = _u64(image, pva + 0x50)
        if CODE_BASE <= vec_va < TEXT_END:
            mark(vec_va, vec_va + 48)
        if not _valid_va(desc_va, 0x24):
            continue
        if CODE_BASE <= desc_va < TEXT_END:
            mark(desc_va, desc_va + 0x38)
        if (hdr & 0xFFFF) not in (2, 3):
            continue
        rows_va = _u64(image, desc_va + 0x10)
        evts_va = _u64(image, desc_va + 0x18)
        cnt = _u16(image, desc_va + 0x20)
        if cnt == 0 or evts_va == 0 or _in_bss(rows_va, cnt * 44):
            continue
        if not (_valid_va(rows_va, cnt * 44) and _valid_va(evts_va, cnt * 8)):
            continue
        if CODE_BASE <= rows_va < TEXT_END:
            mark(rows_va, rows_va + cnt * 44)
        if CODE_BASE <= evts_va < TEXT_END:
            mark(evts_va, evts_va + cnt * 8)
        for r in range(cnt):
            evg = _u64(image, evts_va + 8 * r)
            if CODE_BASE <= evg < TEXT_END:
                for step in range(129):
                    rva = evg + 32 * step
                    if not _valid_va(rva, 32):
                        break
                    if _u32(image, rva) == 0x3DC:
                        mark(evg, rva + 32)
                        break
    return skip


def verify_structural_invariants(stock, image):
    """Deep per-row code, menu/EVG, PNG icon, photo crop ISP/DMA, and discarded-feature verification."""
    errors = []

    # 1. .wlm integrity + per-code-word `bl` / `movz`+`movk` / `adrp` verification
    wlm_lo, wlm_hi = _off(TEXT_END), _off(WLM_END)
    if image[wlm_lo:wlm_hi] != stock[wlm_lo:wlm_hi]:
        errors.append(".wlm region [0x412667A4, 0x41600000) modified vs stock")

    noncode = _collect_noncode_bitmap(image)
    limit = _off(TEXT_END)
    n_bl = 0
    for o in range(0, limit, 4):
        if image[o:o + 4] == stock[o:o + 4] or noncode[o]:
            continue
        w = struct.unpack_from("<I", image, o)[0]
        pc = CODE_BASE + o

        if (w & 0xFC000000) == 0x94000000:
            n_bl += 1
            imm26 = w & 0x3FFFFFF
            if imm26 & (1 << 25):
                imm26 -= (1 << 26)
            tgt = pc + (imm26 << 2)
            if tgt % 4 != 0 or not (CODE_BASE <= tgt < TEXT_END):
                errors.append(f"bl @{pc:#x} -> invalid target {tgt:#x}")
            else:
                tw_stock = _u32(stock, tgt)
                if tw_stock != 0:
                    pw_stock = _u32(stock, tgt - 4) if tgt >= CODE_BASE + 4 else 0
                    if not (_is_prologue_insn(tw_stock) or _is_prev_func_boundary(pw_stock)):
                        errors.append(
                            f"bl @{pc:#x} -> mid-function stock target {tgt:#x} "
                            f"(word={tw_stock:#010x}, prev={pw_stock:#010x})"
                        )
                elif _u32(image, tgt) == 0:
                    errors.append(f"bl @{pc:#x} -> zeroed cave target {tgt:#x}")

        if (w & 0x7F800000) == 0x52800000:
            rd = w & 0x1F
            hw = (w >> 21) & 3
            val = ((w >> 5) & 0xFFFF) << (16 * hw)
            has_movk16 = (hw == 1)
            has_movk32 = (hw == 2)
            shifted_by_4 = False
            for step in range(1, 7):
                o2 = o + 4 * step
                if o2 >= limit or noncode[o2]:
                    break
                w2 = struct.unpack_from("<I", image, o2)[0]
                if (w2 & 0x7F800000) == 0x72800000 and (w2 & 0x1F) == rd:
                    hw2 = (w2 >> 21) & 3
                    imm2 = (w2 >> 5) & 0xFFFF
                    val = (val & ~(0xFFFF << (16 * hw2))) | (imm2 << (16 * hw2))
                    if hw2 == 1:
                        has_movk16 = True
                    elif hw2 == 2:
                        has_movk32 = True
                elif w2 == (0xD37CEC00 | (rd << 5) | rd):
                    shifted_by_4 = True
                elif (w2 & 0xFC000000) in (0x14000000, 0x94000000) or w2 == 0xD65F03C0:
                    break
                elif (w2 & 0x7F800000) == 0x52800000 and (w2 & 0x1F) == rd:
                    break
            if has_movk16 and not has_movk32 and not shifted_by_4 and (0xA0200000 <= (val & 0xFFFFFFFF) < 0xA5000000):
                errors.append(f"truncated 32-bit Segment-2 ptr @{pc:#x} x{rd}={val:#x}")
            if has_movk32 and (0x0A00 <= ((val >> 32) & 0xFFFF) <= 0x0AFF):
                errors.append(f"mis-chunked 48-bit Segment-2 ptr @{pc:#x} x{rd}={val:#x}")

        if (w & 0x9F000000) == 0x90000000:
            immlo, immhi = (w >> 29) & 3, (w >> 5) & 0x7FFFF
            imm = (immhi << 2) | immlo
            if imm & (1 << 20):
                imm -= (1 << 21)
            tgt = (pc & ~0xFFF) + imm * 0x1000
            if not ((CODE_BASE <= tgt < XIP_END) or (DATA_BASE <= tgt < 0x0A05000000)):
                errors.append(f"unsane adrp @{pc:#x} -> {tgt:#x}")

    # 2. All Menu Page Descriptors (`PT` @ 0x0A028F9458) & Row Event Groups (`EVG`)
    pt_base = 0x0A028F9458
    n_pages, n_evg = 0, 0
    for pid in range(0x6C6):
        pva = pt_base + pid * 0x60
        hdr = _u64(image, pva)
        desc = _u64(image, pva + 0x50)
        if desc == 0:
            continue
        if not _valid_va(desc, 0x24):
            errors.append(f"PT[{pid:#x}] desc {desc:#x} unmapped")
            continue
        if (hdr & 0xFFFF) not in (2, 3):
            continue
        rows_va = _u64(image, desc + 0x10)
        evts_va = _u64(image, desc + 0x18)
        cnt = _u16(image, desc + 0x20)
        if cnt == 0 or evts_va == 0:
            continue
        n_pages += 1
        if _in_bss(rows_va, cnt * 44):
            # Runtime-populated rows (lane6 widget buffer): pointer validity is
            # asserted by the code/pointer validator; skip file-content walk.
            if not _valid_va(evts_va, cnt * 8):
                errors.append(f"PT[{pid:#x}] events unmapped ({evts_va:#x}, cnt={cnt})")
            continue
        if not (_valid_va(rows_va, cnt * 44) and _valid_va(evts_va, cnt * 8)):
            errors.append(f"PT[{pid:#x}] rows/events unmapped ({rows_va:#x}, {evts_va:#x}, cnt={cnt})")
            continue
        for r in range(cnt):
            evg = _u64(image, evts_va + 8 * r)
            if evg == 0 or not _valid_va(evg, 32):
                errors.append(f"PT[{pid:#x}] row[{r}] invalid EVG {evg:#x}")
                continue
            n_evg += 1
            max_recs = 128 if evg < TEXT_END else 200
            found_3dc = False
            for step in range(max_recs + 1):
                rva = evg + 32 * step
                if not _valid_va(rva, 32):
                    errors.append(f"PT[{pid:#x}] row[{r}] EVG {evg:#x} unmapped at rec[{step}]")
                    break
                code = _u32(image, rva)
                fn = _u64(image, rva + 8)
                grd = _u64(image, rva + 16)
                if fn != 0 and (fn % 4 != 0 or not (CODE_BASE <= fn < TEXT_END) or _u32(image, fn) == 0):
                    errors.append(f"PT[{pid:#x}] row[{r}] EVG {evg:#x} rec[{step}] bad fn={fn:#x}")
                    break
                if grd != 0 and (grd % 4 != 0 or not (CODE_BASE <= grd < TEXT_END) or _u32(image, grd) == 0):
                    errors.append(f"PT[{pid:#x}] row[{r}] EVG {evg:#x} rec[{step}] bad grd={grd:#x}")
                    break
                if code == 0x000003DC:
                    found_3dc = True
                    break
            else:
                if not found_3dc:
                    errors.append(f"PT[{pid:#x}] row[{r}] EVG {evg:#x} missing 0x3DC sentinel")

    # PT[0x183] Custom Settings stock parity
    desc_183 = _u64(image, pt_base + 0x183 * 0x60 + 0x50)
    vec_183 = _u64(image, pt_base + 0x183 * 0x60 + 0x28)
    s_rows_183, s_evts_183 = _u64(stock, desc_183 + 0x10), _u64(stock, desc_183 + 0x18)
    i_rows_183, i_evts_183 = _u64(image, desc_183 + 0x10), _u64(image, desc_183 + 0x18)
    if _u16(image, desc_183 + 0x20) != 96:
        errors.append("PT[0x183] Custom Settings count != 96")
    elif (image[_off(i_rows_183):_off(i_rows_183) + 96 * 44] != stock[_off(s_rows_183):_off(s_rows_183) + 96 * 44]
          or image[_off(i_evts_183):_off(i_evts_183) + 96 * 8] != stock[_off(s_evts_183):_off(s_evts_183) + 96 * 8]):
        errors.append("PT[0x183] Custom Settings rows/events differ from stock")
    if image[_off(vec_183):_off(vec_183) + 48] != stock[_off(vec_183):_off(vec_183) + 48]:
        errors.append("PT[0x183] Custom Settings vec[0..5] differ from stock")

    # PT[0x61F] Pixel shift merge rows 0..2 arg == 0x6C6
    desc_61f = _u64(image, pt_base + 0x61F * 0x60 + 0x50)
    if _valid_va(desc_61f, 0x24) and _u16(image, desc_61f + 0x20) >= 3:
        evts_61f = _u64(image, desc_61f + 0x18)
        for r in range(3):
            evg = _u64(image, evts_61f + 8 * r)
            for step in range(64):
                rva = evg + 32 * step
                code = _u32(image, rva)
                if code in (0x2AF, 0x2B4, 0x2D7) and _u64(image, rva + 24) != 0x6C6:
                    errors.append(f"PT[0x61F] row[{r}] code {code:#x} arg != 0x6C6")
                if code == 0x3DC:
                    break
    else:
        errors.append("PT[0x61F] missing or count < 3")

    # PT[0x68D] C15/C30 speeds regular Photo style
    pt_68d = pt_base + 0x68D * 0x60
    vec_68d, desc_68d = _u64(image, pt_68d + 0x28), _u64(image, pt_68d + 0x50)
    if not (_valid_va(desc_68d, 0x24) and _valid_va(vec_68d, 48)):
        errors.append("PT[0x68D] unmapped desc/vec")
    else:
        rows_68d, cnt_68d = _u64(image, desc_68d + 0x10), _u16(image, desc_68d + 0x20)
        if _u32(image, desc_68d) != 0x80001008:
            errors.append("PT[0x68D] cls != 0x80001008")
        if not (vec_68d + 48 <= rows_68d or rows_68d + cnt_68d * 44 <= vec_68d):
            errors.append("PT[0x68D] vec[0..5] overlaps rows")
        for k in range(6):
            fn = _u64(image, vec_68d + 8 * k)
            if fn != 0 and (fn % 4 != 0 or not (CODE_BASE <= fn < TEXT_END)):
                errors.append(f"PT[0x68D] vec[{k}]={fn:#x} invalid")
        if cnt_68d != 6 or any(_u32(image, rows_68d + r * 44 + 0x14) != 0xFFFF for r in range(6)):
            errors.append("PT[0x68D] rows must be 6 text-only items (icon == 0xFFFF)")

    # 3. All Custom PNG Icons (0x7110..0x711B, 0x7200, 0x7300..max_bound)
    n_png = 0

    def check_png(iid, pva, plen, max_cinfo, allow_blank=False):
        nonlocal n_png
        if not _valid_va(pva, plen) or plen < 32:
            errors.append(f"icon {iid:#x} unmapped PNG @{pva:#x}")
            return
        raw = image[_off(pva):_off(pva) + plen]
        if raw[:8] != b"\x89PNG\r\n\x1a\n":
            errors.append(f"icon {iid:#x} bad PNG header")
            return
        pos, w, h, bd, ct, idat, saw_iend = 8, None, None, None, None, bytearray(), False
        while pos + 12 <= len(raw):
            clen = struct.unpack_from(">I", raw, pos)[0]
            ctype = raw[pos + 4:pos + 8]
            if pos + 12 + clen > len(raw):
                errors.append(f"icon {iid:#x} truncated chunk")
                return
            cdata = raw[pos + 8:pos + 8 + clen]
            if (zlib.crc32(raw[pos + 4:pos + 8 + clen]) & 0xFFFFFFFF) != struct.unpack_from(">I", raw, pos + 8 + clen)[0]:
                errors.append(f"icon {iid:#x} chunk CRC mismatch")
                return
            pos += 12 + clen
            if ctype == b"IHDR":
                w, h, bd, ct = struct.unpack_from(">IIBB", cdata, 0)
            elif ctype == b"IDAT":
                idat += cdata
            elif ctype == b"IEND":
                saw_iend = True
                break
        if not saw_iend or (bd, ct) != (8, 0) or not idat:
            errors.append(f"icon {iid:#x} invalid IHDR/IDAT")
            return
        if (idat[0] >> 4) > max_cinfo and pva not in LEGACY_BASE_PNG_VAS:
            errors.append(f"icon {iid:#x} CMF={idat[0]:#x} exceeds wbits<={max_cinfo + 8}")
        dec = zlib.decompress(bytes(idat))
        if len(dec) != (w + 1) * h:
            errors.append(f"icon {iid:#x} decompressed size mismatch")
            return
        if not allow_blank and not any(b != 0 for row in range(h) for b in dec[row * (w + 1) + 1:(row + 1) * (w + 1)]):
            errors.append(f"icon {iid:#x} has zero visible pixels")
        n_png += 1

    for i in range(12):
        fl, ln, pva = struct.unpack_from("<IIQ", image, _off(0x40963800 + i * 16))
        if fl != 0x100 or ln == 0 or pva == 0:
            errors.append(f"icon {0x7110 + i:#x} bad descriptor")
        else:
            check_png(0x7110 + i, pva, ln, 3, False)
    check_png(0x7200, 0x408EDC00, 77, 3, True)
    max_73_idx = (_u32(image, 0x40980008) >> 10) & 0xFFF
    for i in range(max_73_idx + 1):
        iid = 0x7300 + i
        fl, ln, _z, pva = struct.unpack_from("<IIQQ", image, _off(0x4098A720 + i * 24))
        if ln and pva:
            if fl != 0x100:
                errors.append(f"icon {iid:#x} bad flags={fl:#x}")
            else:
                check_png(iid, pva, ln, 3 if iid in {0x734F, 0x7359, 0x735A, 0x735B, 0x735C} else 4, False)

    # 4. All 8 Active Photo Crop Slots {0, 1, 2, 3, 4, 5, 6, 8} Hardware ISP/DMA/SAPP/DIST
    dist_tables = (0x0A02AE9428, 0x0A02AEF1D0, 0x0A02AEF1E2, 0x0A02AEF1F4, 0x0A02AEF206)
    for sl in (0, 1, 2, 3, 4, 5, 6, 8):
        bp = 0x409624C0 if sl == 5 else _u64(image, 0x0A02BADCF0 + 8 * sl)
        k0p = _u64(image, 0x0A02BAE3B0 + 8 * sl)
        k1p = 0x409621C0 if sl == 5 else _u64(image, 0x0A02BAE450 + 8 * sl)
        if not (_valid_va(bp, 14) and _valid_va(k0p, 94 * 4) and _valid_va(k1p, 94 * 4)):
            errors.append(f"crop slot {sl} unmapped BADCF0/K0/K1")
            continue
        z0, xl, yt, wb, xr, hb, hw = struct.unpack_from("<7H", image, _off(bp))
        k1_w = struct.unpack_from("<94I", image, _off(k1p))
        lv_h, lv_oy = k1_w[1] & 0xFFFF, (k1_w[1] >> 16) & 0xFFFF
        w_align = 64 if sl in (0, 2, 4, 6, 8) else 8
        if z0 != 0 or hw != 1010 or xl + wb + xr != 2020 or wb % w_align != 0 or hb % 64 != 0:
            errors.append(f"crop slot {sl} BADCF0 geometry/alignment violation")
        if not (lv_oy <= yt and yt + hb <= lv_oy + lv_h):
            errors.append(f"crop slot {sl} BADCF0 y=[{yt},{yt + hb}] outside LV [{lv_oy},{lv_oy + lv_h}]")
        for tag, kp in (("K0", k0p), ("K1", k1p)):
            kw = struct.unpack_from("<94I", image, _off(kp))
            wp, hp = (kw[88] >> 16) & 0xFFFF, (kw[89] >> 16) & 0xFFFF
            rw, rh = kw[81] & 0xFFFF, (kw[81] >> 16) & 0xFFFF
            sx, sy = kw[80] & 0xFFFF, (kw[80] >> 16) & 0xFFFF
            if rw not in (256, 384) or rh != 256 or 4 * kw[78] + (rw * sx) // 128 > wp or (rh * sy) // 128 > hp:
                errors.append(f"crop slot {sl} {tag} Record-3 resizer overrun")
        if sl in (2, 6) and _u64(image, 0x0A02BAFBB0 + 8 * sl) != 0x41134220:
            errors.append(f"crop slot {sl} SAPP_MODE_JT[{sl}] != 0x41134220")
        for dt in dist_tables:
            if _u16(image, dt + 2 * sl) == 0:
                errors.append(f"crop slot {sl} DIST {dt:#x}[{sl}] == 0")

    # 5. Discarded Feature Absence
    for s in FORBIDDEN_STRINGS:
        if image.count(s.encode("utf-8")) or image.count(s.encode("utf-16-le")):
            errors.append(f"discarded feature string {s!r} present in image")

    if errors:
        fail("structural verification failed:\n  - " + "\n  - ".join(errors))
    print(f"OK structural verifier ({n_bl} bl callsites, {n_pages} PT pages, {n_evg} EVGs, {n_png} PNGs, 8 crop slots)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stock-eg", type=Path, required=True)
    ap.add_argument("--image", type=Path, required=True)
    ap.add_argument("--package", type=Path)
    ap.add_argument("--stream", type=Path)
    ap.add_argument("--k8", type=Path)
    a = ap.parse_args()
    stock, image = a.stock_eg.read_bytes(), a.image.read_bytes()
    index = json.loads((HERE / "library.json").read_text())
    if hashlib.sha256(stock).hexdigest() != index["stock_eg_sha256"] or len(image) != len(stock):
        fail("inputs")
    if binascii.crc_hqx(image, 0):
        fail("image CRC")
    want, claimed = bytearray(stock), bytearray(len(stock))
    for entry in index["features"]:
        raw = (HERE / "features" / (entry["id"] + ".json")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            fail(entry["id"] + " file hash")
        for where, length, _, ops in json.loads(raw)["records"]:
            va = int(where, 16)
            p = va - (0x40160000 if va < 0xA0000000 else 0x9FE091000)
            if any(claimed[p:p + length]):
                fail("overlap at " + where)
            claimed[p:p + length] = b"\x01" * length
            end = p + length
            for op in ops:
                if op[0] == "x":
                    for mask in bytes.fromhex(op[1]):
                        want[p] = stock[p] ^ mask
                        p += 1
                elif op[0] == "c":
                    want[p:p + op[2]] = stock[op[1]:op[1] + op[2]]
                    p += op[2]
                elif op[0] == "l":
                    want[p:p + len(op[1]) // 2] = bytes.fromhex(op[1])
                    p += len(op[1]) // 2
                elif op[0] == "z":
                    want[p:p + op[1]] = bytes(op[1])
                    p += op[1]
                else:
                    p += op[1]
            if p != end:
                fail("record length at " + where)
    version = image[0x14EAA8C:0x14EAA8C + 12]
    if not version.startswith(b"Ver.") or any(image[o:o + 12] != version for o in (0x4A9A5B2, 0x4B7A588)):
        fail("version strings differ")
    for o in (0x14EAA8C, 0x4A9A5B2, 0x4B7A588):
        want[o:o + 12] = version
    want[-2:] = image[-2:]
    if bytes(want) != image:
        first = next(i for i in range(len(image)) if want[i] != image[i])
        fail(f"image byte {first:#x} is not what the library describes")
    if index.get('schema') == 'zf-mod-library/v2':
        from validation.validate_release import validate
        for check in validate(stock, image, HERE)[0]:
            print('OK', check)
        if a.package and hashlib.sha256(a.package.read_bytes()).hexdigest() != index['versions'][version[4:].decode()]['package_sha256']:
            fail('package SHA-256 differs from release')
    else:
        verify_structural_invariants(stock, image)
    print("OK image", hashlib.sha256(image).hexdigest(), version.decode())
    if version == b"Ver." + index["reference_version"].encode():
        print("OK identical to the reference image" if hashlib.sha256(image).hexdigest() == index["reference_sha256"]
              else "NOTE differs from the reference image")
    if a.package:
        data, stream, k8 = a.package.read_bytes(), a.stream.read_bytes(), a.k8.read_bytes()
        n = len(data) - 0x260
        body = (int.from_bytes(data[0x260:], "little") ^ int.from_bytes(stream[:n], "little")).to_bytes(n, "little")
        if hashlib.sha1(body + k8).digest() != data[0x240:0x254]:
            fail("package digest")
        if body.find(image) < 0:
            fail("package does not carry this image")
        if binascii.crc_hqx(body[:-14], 0):
            fail("body CRC")
        print("OK update file", hashlib.sha256(data).hexdigest(), body[0x70:0x80].decode())


if __name__ == "__main__":
    main()
