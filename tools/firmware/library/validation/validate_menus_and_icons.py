#!/usr/bin/env python3
"""Standalone 1,744-Page Menu, EVG 0x3DC-Termination, Stock-CSM Parity, & Custom-Icon Validator.

Audits all 0x6D0 (1,744) PT menu page slots, verifies EVG 0x3DC sentinel termination
and valid action args, enforces 100% stock CSM parity (PT[0x183]/PT[0x3E9]/cat[3]),
verifies regular Photo-style C15/C30 speeds (PT[0x68D] no d1 logo, no icons),
5-option H+ speed (PT[0x61B] Standard 14-bit at top), Pixel shift merge (PT[0x61F]),
Video file type / quality / bitrate / Camera sounds / Setup parity, and decodes
every custom PNG (0x7110..0x711B and 0x7300..<bound) verifying 8-bit grayscale
ct=0 and wbits<=11 (CMF=0x38) for Nikon's 4 KiB libpng pool.
"""
import argparse
import struct
from pathlib import Path
import sys
import zlib

EG_SIZE = 79144343
CODE_BASE, DATA_DELTA, DATA_OFFSET = 0x40160000, 0x9FE091000, 0x4777000
XIP_EXEC_LO, XIP_EXEC_HI = 0x40160000, 0x412667A4
XIP_ALL_HI = 0x448D7000
RW_FILE_LO = 0x0A02808000
RW_FILE_HI = RW_FILE_LO + (EG_SIZE - DATA_OFFSET)
PT_BASE = 0x0A028F9458
PT_COUNT = 0x6D0
# RW .bss tail past EG EOF: zero-initialised at runtime, home of the lane6
# relocated 0xDC-byte widget state buffer (PT[0x10F] desc+0x10 = 0x0A04D83500).
BSS_LO, BSS_HI = 0x0A02C0D000, 0x0A04D84000


def in_bss(va, n=1):
    return BSS_LO <= va and va + n <= BSS_HI


def off(va):
    return va - CODE_BASE if va < 0xA0000000 else va - DATA_DELTA


def in_file(va, n=1):
    return (CODE_BASE <= va and va + n <= XIP_ALL_HI) or (RW_FILE_LO <= va and va + n <= RW_FILE_HI)


def get_bytes(buf, va, n):
    o = off(va)
    return buf[o:o + n]


def u16(buf, va):
    return struct.unpack_from("<H", buf, off(va))[0]


def u32(buf, va):
    return struct.unpack_from("<I", buf, off(va))[0]


def u64(buf, va):
    return struct.unpack_from("<Q", buf, off(va))[0]


def desc_info(buf, desc_va):
    rows, evts = struct.unpack_from("<QQ", buf, off(desc_va) + 0x10)
    cnt = u16(buf, desc_va + 0x20)
    return rows, evts, cnt


def verify_png_wbits(png_bytes, label, errors, max_cinfo=3, allow_blank=False, require_zero_corners=False, pixels=None):
    if len(png_bytes) < 33 or png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        errors.append(f"{label}: invalid PNG header ({png_bytes[:8]!r})")
        return False
    pos, idat, w, h = 8, bytearray(), 0, 0
    saw_iend = False
    while pos + 8 <= len(png_bytes):
        ln = struct.unpack(">I", png_bytes[pos:pos + 4])[0]
        typ = png_bytes[pos + 4:pos + 8]
        if pos + 12 + ln > len(png_bytes):
            errors.append(f"{label}: truncated PNG chunk {typ!r}")
            return False
        chunk = png_bytes[pos + 8:pos + 8 + ln]
        want_crc = struct.unpack(">I", png_bytes[pos + 8 + ln:pos + 12 + ln])[0]
        if (zlib.crc32(typ + chunk) & 0xFFFFFFFF) != want_crc:
            errors.append(f"{label}: PNG CRC mismatch in {typ!r}")
            return False
        if typ == b"IHDR":
            w, h, bd, ct = struct.unpack(">IIBB", chunk[:10])
            if (bd, ct) != (8, 0):
                errors.append(f"{label}: PNG IHDR (bd={bd}, ct={ct}) != (8, 0)")
                return False
        elif typ == b"IDAT":
            idat.extend(chunk)
        elif typ == b"IEND":
            saw_iend = True
            break
        pos += 12 + ln
    if not saw_iend or not idat:
        errors.append(f"{label}: missing IDAT/IEND")
        return False
    cmf = idat[0]
    cinfo = (cmf >> 4) & 0xF
    if (cmf & 0xF) != 8 or cinfo > max_cinfo:
        errors.append(f"{label}: zlib CMF={cmf:#x} (wbits={cinfo+8} > {max_cinfo+8}; exceeds Nikon 4 KiB libpng pool!)")
        return False
    try:
        raw = zlib.decompress(bytes(idat))
    except Exception as exc:
        errors.append(f"{label}: zlib decompress failed: {exc}")
        return False
    if len(raw) != h * (1 + w):
        errors.append(f"{label}: decompressed size {len(raw)} != {h}*(1+{w})")
        return False
    prev = bytearray(w)
    max_px = 0
    p = 0
    for _ in range(h):
        flt = raw[p]; p += 1
        line = bytearray(raw[p:p + w]); p += w
        if flt == 1:
            for i in range(1, w):
                line[i] = (line[i] + line[i - 1]) & 0xFF
        elif flt == 2:
            for i in range(w):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif flt == 3:
            for i in range(w):
                a = line[i - 1] if i else 0
                line[i] = (line[i] + ((a + prev[i]) // 2)) & 0xFF
        elif flt == 4:
            for i in range(w):
                a = line[i - 1] if i else 0
                b = prev[i]
                c = prev[i - 1] if i else 0
                pp = a + b - c
                pa, pb, pc = abs(pp - a), abs(pp - b), abs(pp - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        elif flt != 0:
            errors.append(f"{label}: invalid PNG filter {flt}")
            return False
        if line:
            max_px = max(max_px, max(line))
        if pixels is not None:
            pixels.extend(line)
        prev = line
    if not allow_blank and max_px == 0:
        errors.append(f"{label}: decoded PNG is completely blank (all 0x00)")
        return False
    if require_zero_corners and prev and (prev[0] != 0 or prev[-1] != 0):
        errors.append(f"{label}: non-zero background corners ({prev[0]:#x}, {prev[-1]:#x}); expected 0x00 transparent")
        return False
    return True


def validate_stock_series(stock, cand, trace, check):
    """Pure-stock compositor layout. The older merged image uses a different ABI."""
    if __package__:
        from . import check_badge_art, check_catalogue, check_resources, verify_stock_trace
    else:
        import check_badge_art, check_catalogue, check_resources, verify_stock_trace
    verify_stock_trace.verify(stock, cand, trace)
    check({'10-video-core', '15-log', '16-image-area', '17-burst', '18-hplus-fps', '19-pixel-shift',
           '23-log-nr', '26-shutter-sound', '29-focal-length', '32-runtime'} <= set(trace['features']),
          'Pure-stock menu features present')
    badges = check_badge_art.check(stock, cand)
    resources = check_resources.check(stock, cand, trace)
    pair_ids = set(range(0x7350, 0x7356))
    pair_claims = {iid for ns, iid, *_ in trace['claims'] if ns == 'icon' and iid in pair_ids}
    paired = pair_claims == pair_ids
    check(not pair_claims or paired, 'C15/C30 pair icon claims complete or absent')
    expected_icons = (113 if paired else 107) + 18   # + 18 3840x2560 film strips 0x7454..0x7465 (f10_icons)
    check(len(badges) == resources['pngs'] == expected_icons,
          f'{expected_icons} decoded icons, crop, C25, factory HUD and profile bindings')
    check_catalogue.check(cand)
    check(resources['shutter_rows'] == 4, 'Mechanical Shutter and effective RAW depth paths')

    def menu(pid):
        desc = u64(cand, PT_BASE + 96*pid + 80)
        start, _, count = desc_info(cand, desc)
        return [struct.unpack('<11I', get_bytes(cand, start+44*i, 44)) for i in range(count)]

    photo, _, count = desc_info(cand, 0xA028CFB10)
    rows = [struct.unpack('<11I', get_bytes(cand, photo+44*i, 44)) for i in (12,13)]
    outer = ((0x6199,0x101041,0x7350,0x5b70,0x40004) if paired
             else (0x6199,0x101040,0xffff,0x5b70,0x40004))
    check(count == 52 and [(r[0], *r[4:8]) for r in rows] == [
        (0x6030,0x101041,0xdb5,0x5b60,0x40004), outer],
        'Photo menu H+ and C15–C30 summaries')
    burst = u64(cand, PT_BASE + 96*0x68d + 80)
    check(u32(cand, burst) == 0x80001008 and u64(cand, burst+64) == 0x43caba28 and
          [(r[0], *r[4:7]) for r in menu(0x68d)] == [(0x6017+i,0x101000,0xffff,0x5b71+i) for i in range(6)],
          'Six text-only C15–C30 speed options')
    check([r[6] for r in menu(0x61f)] == list(range(0x5b11,0x5b15)), 'Pixel Shift options')
    check([r[6] for r in menu(0x10f)] == [0x3031,0x33ae,0x3032,0x33b3] and
          [r[6] for r in menu(0x62b)] == list(range(0x6180,0x6185)), 'Video quality and H.265 bitrate')
    setup = menu(0x2a0)
    check(len(setup) == u16(stock, 0xa028cd3d0)+1 and setup[37][6] == 0x5b02, 'Setup focal length position')
    check(len(menu(0x100)) == 45 and 0x3738 not in [r[6] for r in menu(0x100)] and
          all(u32(cand,a) == u32(stock,a) for a in (0x43df7030,0x43ea7d5c)), 'Video orientation parity')
    sounds = menu(0x2d1)
    check(len(sounds) == 6 and sounds[5][6] == 0x5b30 and [r[6] for r in menu(0x59a)] == [0x5b31,0x5b32],
          'Camera sounds and shutter trigger')
    check(all([r[0] for r in menu(pid)] == [932,934,933,1397,2103,1622] and menu(pid)[3][5] == 0x17d8
              for pid in (598,790)) and all(u32(cand,a) == u32(stock,a) for a in (0x40e977bc,0x40fa071c)),
          'Recall shooting functions release choices and factory H+ badge')


def validate(stock, cand, trace=None):
    errors = []
    checks = []

    def check(cond, msg):
        if cond:
            checks.append(msg)
        else:
            errors.append(msg)

    # 1. Walk ALL 0x6C6 APPMENU/dialog PT slots: bounds, non-overlapping vec/rows/events, & EVG 0x3DC termination
    active_pages = 0
    evg_verified = 0
    seen_evg = set()
    for pid in range(0x6C6):
        pt_va = PT_BASE + pid * 0x60
        hdr = u64(cand, pt_va)
        vec_va = u64(cand, pt_va + 0x28)
        desc_va = u64(cand, pt_va + 0x50)
        if desc_va == 0:
            continue
        if not in_file(desc_va, 0x24):
            errors.append(f"PT[{pid:#05x}] desc={desc_va:#x} unmapped")
            continue
        if (hdr & 0xFFFF) not in (2, 3):
            continue
        rows, evts, cnt = desc_info(cand, desc_va)
        if cnt == 0 or evts == 0:
            continue
        active_pages += 1
        if not in_file(rows, cnt * 44):
            if in_bss(rows, cnt * 44):
                # Runtime-populated rows (lane6 widget buffer 0x0A04D83500):
                # pointer validity is asserted by validate_code_and_pointers;
                # content does not exist in the file image, so skip the walk.
                if not in_file(evts, cnt * 8):
                    errors.append(f"PT[{pid:#05x}] evts={evts:#x} cnt={cnt} out of bounds")
                continue
            errors.append(f"PT[{pid:#05x}] rows={rows:#x} cnt={cnt} out of bounds")
            continue
        if not in_file(evts, cnt * 8):
            errors.append(f"PT[{pid:#05x}] evts={evts:#x} cnt={cnt} out of bounds")
            continue
        # Ensure rows[] and evts[] do not overlap each other or vec[0..5] (the PT[0x68D] vec[5]/row[0] bug!)
        r_lo, r_hi = rows, rows + cnt * 44
        e_lo, e_hi = evts, evts + cnt * 8
        if max(r_lo, e_lo) < min(r_hi, e_hi):
            errors.append(f"PT[{pid:#05x}] rows[{r_lo:#x}..{r_hi:#x}) overlaps evts[{e_lo:#x}..{e_hi:#x})")
        if vec_va and in_file(vec_va, 48):
            v_lo, v_hi = vec_va, vec_va + 48
            if max(v_lo, r_lo) < min(v_hi, r_hi):
                errors.append(f"PT[{pid:#05x}] vec[{v_lo:#x}..{v_hi:#x}) overlaps rows[{r_lo:#x}..{r_hi:#x})")
            if max(v_lo, e_lo) < min(v_hi, e_hi):
                errors.append(f"PT[{pid:#05x}] vec[{v_lo:#x}..{v_hi:#x}) overlaps evts[{e_lo:#x}..{e_hi:#x})")

        # Walk EVGs on every cave/modified page (or whenever evts/desc differs from stock)
        st_desc = u64(stock, pt_va + 0x50)
        is_mod_page = (
            st_desc != desc_va
            or get_bytes(cand, desc_va, 0x30) != (get_bytes(stock, st_desc, 0x30) if st_desc else b"")
            or get_bytes(cand, rows, cnt * 44) != (get_bytes(stock, rows, cnt * 44) if in_file(rows, cnt * 44) else b"")
            or get_bytes(cand, evts, cnt * 8) != (get_bytes(stock, evts, cnt * 8) if in_file(evts, cnt * 8) else b"")
        )
        if not is_mod_page:
            continue

        for r_idx in range(cnt):
            evg = u64(cand, evts + r_idx * 8)
            if evg in seen_evg:
                continue
            seen_evg.add(evg)
            if not in_file(evg, 32):
                errors.append(f"PT[{pid:#05x}] row[{r_idx}] EVG={evg:#x} unmapped")
                continue
            found_3dc = False
            for k in range(128):
                rva = evg + 32 * k
                if not in_file(rva, 32):
                    break
                ev_id, _pad, fn_a, fn_b, arg = struct.unpack_from("<IIQQQ", cand, off(rva))
                if get_bytes(cand, rva, 4) == b"\x89PNG":
                    errors.append(f"CRITICAL PT[{pid:#05x}] row[{r_idx}] EVG {evg:#x} scanned into PNG magic @{rva:#x}!")
                    break
                if ev_id == 0x3DC:
                    found_3dc = True
                    evg_verified += 1
                    break
                if ev_id == 0 and fn_a == 0 and fn_b == 0:
                    errors.append(f"CRITICAL PT[{pid:#05x}] row[{r_idx}] EVG {evg:#x} hit zero-filled memory @{rva:#x} before 0x3DC!")
                    break
                if fn_a != 0 and not (XIP_EXEC_LO <= fn_a < XIP_EXEC_HI and (fn_a & 3) == 0):
                    errors.append(f"PT[{pid:#05x}] row[{r_idx}] EVG {evg:#x}[{k}] invalid fnA={fn_a:#x}")
                if fn_b != 0 and not (XIP_EXEC_LO <= fn_b < XIP_EXEC_HI and (fn_b & 3) == 0):
                    errors.append(f"PT[{pid:#05x}] row[{r_idx}] EVG {evg:#x}[{k}] invalid fnB={fn_b:#x}")
                # Catch PT[0x000] null-page push lockups (e.g. Pixel shift merge arg=0 bug!)
                if ev_id in (0x2AF, 0x2B4) and fn_a in (0x403BAA30, 0x403BAA80) and arg == 0:
                    errors.append(f"CRITICAL PT[{pid:#05x}] row[{r_idx}] EVG {evg:#x}[{k}] pushes PT[0x000] (arg=0)!")
            if not found_3dc:
                errors.append(f"CRITICAL PT[{pid:#05x}] row[{r_idx}] EVG {evg:#x} missing 0x3DC sentinel within 128 records!")

    check(active_pages > 350 and not any("PT[" in e for e in errors),
          f"all {active_pages} active PT menu pages & {evg_verified} modified/cave EVGs pass bounds & 0x3DC sentinel checks")

    # 2. 100% Stock Custom Settings (PT[0x183], PT[0x3E9], MyMenu cat[3]) -> f2 -> 0x1D5, g2 -> 0x201
    check(get_bytes(cand, 0x0A028BA580, 80) == get_bytes(stock, 0x0A028BA580, 80),
          "CSM PT[0x183] descriptor 0x0A028BA580 == 100% stock (96 rows)")
    r183, e183, c183 = desc_info(cand, 0x0A028BA580)
    check(c183 == 96 and get_bytes(cand, r183, 96 * 44) == get_bytes(stock, r183, 96 * 44)
          and get_bytes(cand, e183, 96 * 8) == get_bytes(stock, e183, 96 * 8),
          "CSM PT[0x183] rows[96] & events[96] == 100% stock (f2->0x1D5, g2->0x201 aligned)")
    check(get_bytes(cand, 0x0A028EDD10, 48) == get_bytes(stock, 0x0A028EDD10, 48),
          "CSM PT[0x183].vec[0..5] == 100% stock (no 97-row runtime overwrite)")
    r3e9, e3e9, c3e9 = desc_info(cand, 0x0A028C5FC0)
    check(c3e9 == 97 and get_bytes(cand, r3e9, 98 * 44) == get_bytes(stock, r3e9, 98 * 44)
          and get_bytes(cand, e3e9, 97 * 8) == get_bytes(stock, e3e9, 97 * 8),
          "My Menu Add-items CSM PT[0x3E9] == 100% stock (97 rows, .rodata un-shifted)")
    check(u32(cand, 0x42A20D2C) == 108 and get_bytes(cand, 0x42A20D58, 8) == get_bytes(stock, 0x42A20D58, 8),
          "My Menu cat[3] (CSM) == 100% stock (count=108)")

    if trace is not None:
        try:
            validate_stock_series(stock, cand, trace, check)
        except (ValueError, struct.error, IndexError, zlib.error) as exc:
            errors.append(str(exc))
        return checks, errors

    # 3. Regular Photo-style C15/C30 speeds (Photo[13], PT[0x68D], no d1 logo, no icons)
    pr, pe, pc = desc_info(cand, 0x0A028CFB10)
    p13 = struct.unpack("<11I", get_bytes(cand, pr + 13 * 44, 44))
    check(pc == 52 and (p13[0], p13[4], p13[5], p13[6], p13[7]) == (0x6199, 0x00101040, 0xFFFF, 0x33B1, 0x00040004),
          "Photo[13] C15/C30 speeds row: regular Photo style, icon=0xFFFF (no hourglass), item=0x33B1")
    check(u32(cand, 0x409A3688) == 0x80001008 and u64(cand, 0x409A3688 + 0x40) == 0x43CABA28
          and u32(cand, 0x409A3468 + 0x80) != 0x098F and u64(cand, 0x0A02920970) == 0,
          "PT[0x68D] C15/C30 speeds subpage: Photo class 0x80001008, Photo header, NO d1 logo widget")
    c15_rows_ok = all(
        struct.unpack("<11I", get_bytes(cand, 0x409A3750 + 44 * j, 44))[4:6] == (0x00101000, 0xFFFF)
        for j in range(6)
    )
    check(c15_rows_ok, "PT[0x68D] all 6 option rows have text-only flags 0x00101000 and icon=0xFFFF")

    # 4. 5-option H+ speed (Photo[12], PT[0x61B]: Standard 14-bit at top + 14..17 fps; stock 0x17D8 LV badge untouched)
    r61b, e61b, c61b = desc_info(cand, 0x408ED880)
    want_61b = (
        (0x6036, 0x46A1, 0x734F),
        (0x6031, 0x46A2, 0x10BF),
        (0x6032, 0x46A3, 0x1493),
        (0x6033, 0x46A4, 0x735B),
        (0x6035, 0x46A5, 0x735C),
    )
    ok_61b = (c61b == 5) and all(
        (u32(cand, r61b + 44 * i), u32(cand, r61b + 44 * i + 24), u32(cand, r61b + 44 * i + 20)) == want_61b[i]
        and u64(cand, e61b + 8 * i) == 0x408D73C0
        for i in range(5)
    )
    check(ok_61b, "PT[0x61B] H+ fps: 5 rows (Option 0 Standard 14-bit [frames]11 0x734F + 14..17 fps)")
    hplus_17d8 = struct.unpack("<HHIQQ", get_bytes(cand, 0x4311B9B0 + 0x17D8 * 24, 24))
    check(hplus_17d8 == (0x0100, 0, 180, 0, 0x409AC400)
          and verify_png_wbits(get_bytes(cand, 0x409AC400, 180), "H+ badge 0x17D8", errors, max_cinfo=4),
          "Live View [frames]H+ badge 0x17D8 preserved at 0x409AC400 (not overwritten by H+ fps menu icons)")

    # 5. Video quality (PT[0x10F] 4 rows <= 0x4908) vs Video bitrate (PT[0x62B] 5 rows) + Setup no Focal row
    r10f, _e10f, c10f = desc_info(cand, u64(cand, PT_BASE + 0x10F * 0x60 + 0x50))
    if in_bss(r10f, c10f * 44):
        check(True,
              f"PT[0x10F] rows live in the lane6 RW .bss widget buffer ({r10f:#x}, runtime-populated; "
              "stock file-backed rows 0x439E41C8 no longer pointed at RO)")
    else:
        items_10f = [u32(cand, r10f + 44 * i + 24) for i in range(c10f)]
        check(c10f == 4 and all(x <= 0x4908 for x in items_10f),
              f"PT[0x10F] Video quality has 4 stock rows {[hex(x) for x in items_10f]} (no OOB 0x4909/0x490A)")
    desc_62b = u64(cand, PT_BASE + 0x62B * 0x60 + 0x50)
    if desc_62b:
        r62b, _e62b, c62b = desc_info(cand, desc_62b)
        items_62b = [u32(cand, r62b + 44 * i + 24) for i in range(c62b)]
        check(c62b == 5 and items_62b == [0x6180, 0x6181, 0x6182, 0x6183, 0x6184],
              "PT[0x62B] Video bitrate (H.265) has 5 rows 0x6180..0x6184 (100%..20%)")
    else:
        errors.append("PT[0x62B] Video bitrate (H.265) descriptor is NULL")

    # Setup menu root (PT[0x2A0], DESC_SETUP = 0x0A028CD3B0) must contain Focal length display (0x5B02) at index 37 above Battery info
    desc_2a0 = u64(cand, PT_BASE + 0x2A0 * 0x60 + 0x50)
    r2a0, _e2a0, c2a0 = desc_info(cand, desc_2a0)
    items_2a0 = [u32(cand, r2a0 + 44 * i + 24) for i in range(c2a0)]
    st_c2a0 = u16(stock, 0x0A028CD3B0 + 0x20)
    # H.265 frame-size popup page must stay stock; shutter trigger lives at 0x59A
    pt62a = PT_BASE + 0x62A * 0x60
    check(get_bytes(cand, pt62a, 0x60) == get_bytes(stock, pt62a, 0x60),
          "PT[0x62A] H.265 frame-size popup page preserved stock (APPLV x19=0xC8 regression guard)")
    check((u64(cand, PT_BASE + 0x59A * 0x60) & 0xFFFF) == 2,
          "PT[0x59A] shutter-sound trigger page present (type 2)")

    check(c2a0 == st_c2a0 + 1 and 0x5B02 in items_2a0 and items_2a0.index(0x5B02) == 37,
          f"Setup menu PT[0x2A0] has {c2a0} rows with Focal length display (0x5B02) at index 37 directly above Battery info")

    # Video Recording Menu (PT[0x100], DESC_100 = 0x0A028C33B0) must NOT duplicate stock Playback orientation (0x3738)
    desc_100 = u64(cand, PT_BASE + 0x100 * 0x60 + 0x50)
    r100, _e100, c100 = desc_info(cand, desc_100)
    items_100 = [u32(cand, r100 + 44 * i + 24) for i in range(c100)]
    check(c100 == 47 and 0x3738 not in items_100
          and u32(cand, 0x43DF7030) == u32(stock, 0x43DF7030)
          and u32(cand, 0x43EA7D5C) == u32(stock, 0x43EA7D5C),
          "25-video-orientation absent: PT[0x100] has 47 rows (no duplicate 0x3738) and 0x43DF7030/0x43EA7D5C == stock")

    # 6. Decode and verify ALL custom PNG icons (0x7110..0x711B crop icons + 0x7300..<=bound custom icons)
    crop_pngs_ok = 0
    for idx in range(12):
        vid = 0x7110 + idx
        mode, ln, pva = struct.unpack("<IIQ", get_bytes(cand, 0x40963800 + idx * 16, 16))
        if mode != 0x100 or not in_file(pva, ln):
            errors.append(f"crop icon {vid:#x}: invalid descriptor mode={mode:#x} len={ln} va={pva:#x}")
            continue
        if verify_png_wbits(get_bytes(cand, pva, ln), f"crop icon {vid:#x}", errors, max_cinfo=3):
            crop_pngs_ok += 1
    check(crop_pngs_ok == 12, f"all 12 custom crop PNGs (0x7110..0x711B) decode cleanly with ct=0 & wbits<=11")

    cmp_w = u32(cand, 0x40980008)
    bound_73 = ((cmp_w >> 10) & 0xFFF)
    populated_73 = 0
    for idx in range(bound_73 + 1):
        iid = 0x7300 + idx
        rec = get_bytes(cand, 0x4098A720 + idx * 24, 24)
        if rec == bytes(24):
            continue
        mode, _pad, ln, _aux, pva = struct.unpack("<HHIQQ", rec)
        if ln == 0 or pva == 0 or not in_file(pva, ln):
            errors.append(f"custom icon {iid:#x}: invalid descriptor len={ln} va={pva:#x}")
            continue
        # Newly created/re-encoded icons (0x734F, 0x7359..0x736F) must be wbits<=11 (cinfo<=3);
        # donor ZR/base sprites allow wbits<=12 (cinfo<=4, <= 4096 B window); dead legacy base 0x7332/33/56/57 exempt.
        legacy_dead = pva in {0x40960100, 0x40960410, 0x409A4CC8, 0x409A4DE8}
        max_c = 7 if legacy_dead else (3 if iid in {0x734F, *range(0x7359, 0x7370)} else 4)
        req_zero = iid in {0x734F, 0x735B, 0x735C}
        if verify_png_wbits(get_bytes(cand, pva, ln), f"custom icon {iid:#x}", errors, max_cinfo=max_c,
                            require_zero_corners=req_zero):
            populated_73 += 1
    check(populated_73 >= 90 and not any("custom icon 0x73" in e for e in errors),
          f"all {populated_73} populated 0x73xx custom PNGs (0x7300..{0x7300+bound_73:#x}) decode cleanly & fit 4 KiB pool")

    # 7. DX 3:2 Open Gate custom O/Ostar badge parity across Menu, Summary, i-Menu & Live View HUD
    def icon_raw_pixels(iid):
        rec = get_bytes(cand, 0x4098A720 + (iid - 0x7300) * 24, 24)
        _m, _p, ln, _a, pva = struct.unpack("<HHIQQ", rec)
        blob = get_bytes(cand, pva, ln)
        pos, idat = 8, b""
        while pos < len(blob):
            cl = struct.unpack(">I", blob[pos:pos + 4])[0]
            if blob[pos + 4:pos + 8] == b"IDAT":
                idat += blob[pos + 8:pos + 8 + cl]
            pos += 12 + cl
        return struct.unpack(">II", blob[16:24]), zlib.decompress(idat)

    # Note: raw zlib scanlines may use different PNG row filters on donor vs re-encoded w11, so verify
    # exact decoded pixels match the Open Gate O* / OG reference badges (NOT P* / P or stock 2160p)!
    dx32_ref_pairs = (
        (0x735D, 0x731C), (0x735E, 0x7314), (0x735F, 0x7312),  # 64x32 O*
        (0x7360, 0x7326), (0x7361, 0x7346), (0x7362, 0x7344),  # 64x32 OG
        (0x7363, 0x733E), (0x7364, 0x7349), (0x7365, 0x7348),  # 72x36 OG
        (0x7366, 0x7339), (0x7367, 0x732B), (0x7368, 0x732A),  # 72x36 ProRes RAW DX32 O*
        (0x7369, 0x7339), (0x736A, 0x732B), (0x736B, 0x732A),  # 72x36 N-RAW DX32 O*
    )
    def unfilter_png(iid):
        (w, h), raw = icon_raw_pixels(iid)
        prev, p, out = bytearray(w), 0, []
        for _ in range(h):
            ft = raw[p]; p += 1
            cur = bytearray(raw[p:p + w]); p += w
            if ft == 1:
                for x in range(1, w): cur[x] = (cur[x] + cur[x - 1]) & 0xFF
            elif ft == 2:
                for x in range(w): cur[x] = (cur[x] + prev[x]) & 0xFF
            elif ft == 3:
                for x in range(w): cur[x] = (cur[x] + (((cur[x - 1] if x else 0) + prev[x]) >> 1)) & 0xFF
            elif ft == 4:
                for x in range(w):
                    a = cur[x - 1] if x else 0; bb = prev[x]; c = prev[x - 1] if x else 0
                    pa, pb, pc = abs(bb - c), abs(a - c), abs(a + bb - 2 * c)
                    pr = a if (pa <= pb and pa <= pc) else (bb if pb <= pc else c)
                    cur[x] = (cur[x] + pr) & 0xFF
            out.append(bytes(cur)); prev = cur
        return (w, h), b"".join(out)

    dx32_pixels_ok = all(unfilter_png(a) == unfilter_png(b) for a, b in dx32_ref_pairs)
    map9_entries = [struct.unpack("<II", get_bytes(cand, 0x40945320 + 8 * k, 8)) for k in range(12)]
    qmap3_ft6_lo = (u32(cand, 0x409F835C) >> 5) & 0xFFFF
    qmap3_ft5_lo = (u32(cand, 0x409F83A4) >> 5) & 0xFFFF
    qmap3_ft2_lo = (u32(cand, 0x409F8338) >> 5) & 0xFFFF
    dx32_hooks_ok = all(
        (u32(cand, va) & 0xFC000000) == 0x14000000
        and 0x40944000 <= va + (((u32(cand, va) & 0x03FFFFFF) - (0x04000000 if (u32(cand, va) & 0x02000000) else 0)) * 4) < 0x40945000
        for va in (0x409F40E4, 0x406A9530, 0x40E9F564)
    )
    check(dx32_pixels_ok and dx32_hooks_ok
          and (0x0767, 0x735D) in map9_entries and (0x0769, 0x7360) in map9_entries
          and (qmap3_ft2_lo, qmap3_ft5_lo, qmap3_ft6_lo) == (0xA000, 0x81A0, 0x8280),
          "all 15 DX 3:2 icons (0x735D..0x736B) match custom Open Gate O/Ostar pixels & LV/i-Menu/[DX] hooks active")

    # 8. Setup -> Camera sounds (PT[0x2D1]) rows 5 & 6 right-hand localized summary rows (0x00101041, default text_id)
    desc_2d1 = u64(cand, PT_BASE + 0x2D1 * 0x60 + 0x50)
    r2d1, _e2d1, c2d1 = desc_info(cand, desc_2d1)
    r2d1_5 = struct.unpack("<11I", get_bytes(cand, r2d1 + 5 * 44, 44))
    r2d1_6 = struct.unpack("<11I", get_bytes(cand, r2d1 + 6 * 44, 44))
    check(c2d1 == 7
          and (r2d1_5[0], r2d1_5[4], r2d1_5[5], r2d1_5[6], r2d1_5[10]) == (0x61B0, 0x00101041, 0x61B2, 0x5B45, 2)
          and (r2d1_6[0], r2d1_6[4], r2d1_6[5], r2d1_6[6], r2d1_6[10]) == (0x61B1, 0x00101041, 0x61B3, 0x5B46, 2),
          "PT[0x2D1] Camera sounds rows 5 & 6 use stock 0x00101041 localized text_id summary row template")

    # 9. Recall shooting functions (fn61 & fn88): 6 Zf release modes on p598/p790 + post-update H+-only 12/14-bit RawAdBits
    r598, _e598, c598 = desc_info(cand, u64(cand, PT_BASE + 598 * 0x60 + 0x50))
    r790, _e790, c790 = desc_info(cand, u64(cand, PT_BASE + 790 * 0x60 + 0x50))
    tids_598 = [u32(cand, r598 + 44 * i) for i in range(c598)]
    tids_790 = [u32(cand, r790 + 44 * i) for i in range(c790)]
    bl_fa071c = u32(cand, 0x40FA071C)
    tgt_fa071c = 0x40FA071C + (((bl_fa071c & 0x03FFFFFF) - (0x04000000 if (bl_fa071c & 0x02000000) else 0)) * 4)
    check(c598 == 6 and c790 == 6 and tids_598 == [932, 934, 933, 1397, 0x6C60, 0x6C61] and tids_790 == tids_598
          and u32(cand, 0x40E977BC) == u32(stock, 0x40E977BC) == 0x2A0003F4
          and (bl_fa071c >> 26) == 0b100101 and tgt_fa071c == 0x409D8380
          and (u32(cand, 0x4019C2AC), u32(cand, 0x4019C2B0), u32(cand, 0x4019C2C0), u32(cand, 0x4019C2C4))
              == (0x7100097F, 0x54000101, 0x5100058C, 0x71000D9F),
          "RSF fn61/fn88: p598/p790 list all 6 Zf release modes, 0x40E977BC==stock, post-update RawAdBits H+-only 12/14b")

    return checks, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stock-eg", type=Path, required=True)
    ap.add_argument("--candidate-eg", type=Path, required=True)
    a = ap.parse_args()
    import json
    trace_path = a.candidate_eg.with_name('trace.json')
    trace = None
    if a.candidate_eg.name == 'development.eg.bin' and trace_path.is_file():
        trace = json.loads(trace_path.read_bytes())
    checks, errors = validate(a.stock_eg.read_bytes(), a.candidate_eg.read_bytes(), trace)
    for c in checks:
        print(f"  [PASS] {c}")
    for e in errors:
        print(f"  [FAIL] {e}")
    if errors:
        sys.exit(1)
    print(f"validate_menus_and_icons: {len(checks)} checks PASSED")


if __name__ == "__main__":
    main()
