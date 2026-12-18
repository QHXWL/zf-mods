#!/usr/bin/env python3
"""
QEMU + static verification of the ProRes RAW HQ (ft=5) build.  Usage: verify_qemu_prores_raw.py A|B

Reuses build/zf-nraw-log3g10-prores422-tiers-20261203/verify_qemu_baked_tiers.py helpers (paths redirected).

Static (vs tiers base EG):
  - receipt covers every changed byte; N-RAW (ft=6) i-Menu regions and ft=4 i-Menu tables identical;
  - N-RAW cave bytes identical except S2-P1/P2; ft=5 tables as designed.
Boot 1 (photo LV): baked tier hooks/cave live at cold boot, zf-prores.wlm grade sweep (unchanged checks).
Boot 2 (movie LV, zf-video-primary-source=on):
  1. N-RAW i-Menu: 6 tiles, cycler count 6, dial cycles the 6 v4 modes (unchanged).
  2. ProRes 422 i-Menu: 5 tiles, cycler count 5 (unchanged).
  3. Video Recording Menu "Frame size/frame rate" under ft=4 and ft=6: row count + hidden-row bitmap
     (0xA033F7270[iid-0x2829]) -> ProRes 422 rows no longer leak into N-RAW's list.
  4. ProRes RAW commit through the real menu (file type page, row 0x3000, tone OK):
     SET_MULTI ids/values, stale E56=60p sanitised to 30p, derived properties via the firmware getter,
     then Live View start: S2-P1 sensor selector returns mode 11 for ft=5, S2-P2 geom_idx returns 2 (FX).
  5. ProRes RAW i-Menu: 6 tiles, cycler count 6 on table 0x42A07DD4, dial cycles FX/DX 30/25/24.
  6. Frame size list under ft=5: 6 rows, ProRes 422 / N-RAW rows hidden.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import struct
import sys
import threading
import time
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = Path("~/GitHub/zf-fw")
TIERS = ROOT / "build/zf-nraw-log3g10-prores422-tiers-20261203"
VARIANT = (sys.argv[1] if len(sys.argv) > 1 else "A").upper()
assert VARIANT in ("A", "B", "C", "D", "E", "F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M", "N")
VDIR = HERE / f"variant-{VARIANT}"
EG_PATH = VDIR / f"zf-nraw-log3g10-prores-raw-{VARIANT}.eg.bin"
PKG_PATH = VDIR / "Z_f_0301.bin"
EVIDENCE = VDIR / "evidence-qemu"
QEMU_CFG_DIR = VDIR / "qemu"
STATE_DIR = Path(f"/tmp/zfq-prores-raw-{VARIANT}-20261204")
BASE_EG_PATH = TIERS / "zf-nraw-log3g10-prores422-tiers.eg.bin"
B = 0x40160000

spec = importlib.util.spec_from_file_location("tv", TIERS / "verify_qemu_baked_tiers.py")
tv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tv)
for k, val in (("OUT_ROOT", VDIR), ("EVIDENCE", EVIDENCE), ("QEMU_CFG_DIR", QEMU_CFG_DIR),
               ("STATE_DIR", STATE_DIR), ("PKG_PATH", PKG_PATH), ("EG_PATH", EG_PATH)):
    setattr(tv, k, val)

ST = {"ft": 0xA03E4DFE4, "e53": 0xA03E4E21C, "e55": 0xA03E4E224, "e54": 0xA03E4E220, "e56": 0xA03E4E228}
HIDDEN_BITMAP = 0xA033F7270
ROWS_422 = (0x2F7D, 0x2F7E, 0x2F7F, 0x2F82, 0x2F83)
ROWS_NRAW = (0x3014, 0x3015, 0x3016, 0x3019, 0x301A, 0x301B)
ROWS_PRRAW = (0x3020, 0x3021, 0x3022, 0x3023, 0x3024, 0x3025)
ROWS_PRRAW_HIDDEN = (0x301E, 0x301F, 0x3026, 0x3027)
RAW_MODES = ((4, 6), (4, 7), (4, 8), (5, 6), (5, 7), (5, 8))
SET_MULTI = 0x403F6148
NATIVE_SETTER = 0x403F611C
P1_RET, P2_RET = 0x401E8218, 0x401E83E4
TBL_FLAG_A, TBL_FLAG_B, TBL_COUNT = 0x4102CA60, 0x4102CA94, 0x4102CA9C   # record-table getter (audit U5)   # S2-P1 RAW exit (w0 = mode), S2-P2 RAW exit (w0 = geom_idx)
REC_TABLES = {0xA029754B0, 0xA02975DB0, 0x401EE560, 0x401EEAE0}
GET_IDS = (0x06000E07, 0x04000E52, 0x05000E54, 0x05000E56, 0x05000E53, 0x05000E55,
           0x00002112, 0x00002669, 0x04001F1E, 0x04001F20, 0x06000E06, 0x0000233E)


def _bar_bottom(png: Path):
    """Last y of the yellow test-chart bar at x=190 (N-RAW/H.265 16:9 LV = 383; 3:2-stretched = ~455)."""
    im = Image.open(png).convert("RGB")
    ys = [y for y in range(0, 480) if (lambda p: p[0] > 200 and p[1] > 200 and p[2] < 120)(im.getpixel((190, y)))]
    return ys[-1] if ys else None


def _error_dialog(png: Path) -> bool:
    """Red '!' error icon of the 'Error. Turn the camera off and on again.' dialog (centre of the LCD)."""
    im = Image.open(png).convert("RGB")
    return sum(1 for x in range(480, 545, 3) for y in range(200, 260, 3)
               if (lambda p: p[0] > 190 and p[1] < 110 and p[2] < 110)(im.getpixel((x, y)))) > 20


def static_checks() -> dict:
    eg, base = EG_PATH.read_bytes(), BASE_EG_PATH.read_bytes()
    rec = json.loads((VDIR / "build_eg.receipt.json").read_text())
    assert rec["candidate_eg"]["sha256"] == hashlib.sha256(eg).hexdigest()
    ranges = [(int(p["va"], 16), int(p["va"], 16) + p["bytes"]) for p in rec["patches"]]
    outside = []
    for blk in range(0, len(eg) - 2, 1 << 16):
        if eg[blk:blk + (1 << 16)] == base[blk:blk + (1 << 16)]:
            continue
        for off in range(blk, min(blk + (1 << 16), len(eg) - 2)):
            if eg[off] != base[off] and not any(a <= off + B < b for a, b in ranges):
                outside.append(hex(off + B))

    def same(va: int, n: int) -> bool:
        return eg[va - B: va - B + n] == base[va - B: va - B + n]

    def u32(va: int) -> int:
        return struct.unpack_from("<I", eg, va - B)[0]

    ft4 = ((0x42A0478C, 4), (0x43802070, 4), (0x42A0796C, 216), (0x42A07F04, 72), (0x4495BBC8, 4),
           (0x44977DC0, 4), (0x4495BC00, 216), (0x449248E8, 216), (0x44982970, 4), (0x44983F50, 4),
           (0x449876E4, 18), (0x449876F8, 36), (0x404EEFB4, 4), (0x404EF238, 4), (0x404E77F8, 4),
           (0x404EB898, 4), (0x404E4C54, 4), (0x40465934, 4))
    nraw_cave_ok = same(0x401E8000, 0x1E0) and same(0x401E8230, 0x401E83C0 - 0x401E8230) and \
        same(0x401E8400, 0x401E91B0 - 0x401E8400)
    checks = {
        "no_diff_outside_receipt": not outside,
        "nraw_imenu_regions_identical": all(same(va, n) for va, n in tv.NRAW_REGIONS),
        "ft4_imenu_identical": all(same(va, n) for va, n in ft4),
        "nraw_cave_identical_except_p1_p2": nraw_cave_ok,
        "ft5_counts_6": all(u32(va) & 0xFFE0 == 0xC0 for va in
                            (0x404EEFDC, 0x404EF220, 0x404E77E0, 0x404EB880, 0x404E4F70, 0x40465984))
                        and u32(0x42A04790) == 6 and u32(0x43802170) == 6,
        "ft5_mode_table": [struct.unpack_from("<6I", eg, 0x42A07DD4 - B + 24 * i)[:2] for i in range(6)]
                          == [m for m in RAW_MODES],
        "row_3000_visible_label": u32(0x40576A74) == 0x2A1F03E2 and u32(0x439E2994) == 0x6015,
        "ptp_6": u32(0x42966614) == 0x00110C00 and struct.unpack_from("<2I", eg, 0x42966648 - B) == (0x00110C00, 5),
        "leak_fix": all(u32(va) == 0x320003E2 and u32(va + 8) == 0xD503201F
                        for va in (0x405761F0, 0x4057620C, 0x40576228, 0x4057627C, 0x40576298)),
        "tier_hooks_identical": all(same(va, 4) for va in (0x40D21F24, 0x40D219D0, 0x40CF0E2C, 0x40CEC3F4,
                                                           0x4050301C, 0x4065A028)) and same(0x401FF480, 0x650),
    }
    return {"checks": checks, "outside": outside[:16], "passed": all(checks.values())}


def boot2_phase(v, run: Path) -> dict:
    from gdb_memory import Rsp
    from validate_r8 import Native

    res: dict = {"shots": [], "errors": []}

    def shot(name: str) -> Image.Image:
        v.shot(run, EVIDENCE, name)
        res["shots"].append(name)
        return Image.open(EVIDENCE / f"{name}.png").convert("RGB")

    def store(**vals) -> dict:
        v.query(run, "human-monitor-command", {"command-line": "stop"})
        rsp = Rsp(run / "gdb.sock")
        try:
            for k, val in vals.items():
                rsp.write(ST[k], struct.pack("<I", val))
            return {k: struct.unpack("<I", rsp.read(va, 4))[0] for k, va in ST.items()}
        finally:
            rsp.detach()
            v.query(run, "human-monitor-command", {"command-line": "cont"})

    def bitmap(iids) -> dict:
        raw = tv.read_mem_paused(v, run, HIDDEN_BITMAP + min(iids) - 0x2829, max(iids) - min(iids) + 1)
        return {hex(i): raw[i - min(iids)] for i in iids}

    def dial() -> None:
        v.query(run, "qom-set", {"path": "/machine", "property": "mcu-dial", "value": "dial-main=+1"})

    def imenu_cursor(im):
        for r, y in enumerate(tv.IMENU_YS):
            for c, x in enumerate(tv.IMENU_XS):
                p = im.getpixel((x - 70, y - 20))
                if p[0] > 100 and p[1] > 80 and p[2] < 60 and p[0] > p[1]:
                    return r, c
        return None

    def open_frame_size_tile(tag: str) -> bool:
        v.press(run, "i", hold=0.4, settle=4.0)
        for attempt in range(4):
            pos = imenu_cursor(shot(f"{tag}-imenu-{attempt}"))
            if pos == (0, 4):
                return True
            if pos is None:
                v.press(run, "i", hold=0.4, settle=4.0)
                continue
            for _ in range(pos[0]):
                v.press(run, "up", settle=1.0)
            for _ in range(abs(4 - pos[1])):
                v.press(run, "right" if pos[1] < 4 else "left", settle=1.0)
        return False

    def lvdump(tag: str) -> None:
        """lv_state geometry: +0x160..+0x1E0 (window/viewport rects) and +0x340..+0x3B0 (mode fields)."""
        try:
            ptr = struct.unpack("<Q", tv.read_mem_paused(v, run, 0x0A03CCB180, 8))[0]
            if not ptr:
                res.setdefault("lvgeom", {})[tag] = {"ptr": 0}
                return
            a = tv.read_mem_paused(v, run, ptr + 0x160, 0x80)
            b = tv.read_mem_paused(v, run, ptr + 0x340, 0x70)
            res.setdefault("lvgeom", {})[tag] = {
                "ptr": hex(ptr), "u32_160": list(struct.unpack("<32I", a)), "u16_160": list(struct.unpack("<64H", a)),
                "u32_340": list(struct.unpack("<28I", b)), "yellow_bar_bottom": _bar_bottom(EVIDENCE / f"{tag}.png")
                if (EVIDENCE / f"{tag}.png").exists() else None}
        except Exception as exc:  # noqa: BLE001
            res.setdefault("lvgeom", {})[tag] = {"error": repr(exc)}

    def popup_walk(tag: str, steps: int) -> dict:
        def cursor(im):
            xs = [x for x in range(60, 1000) if tv._yellow(im.getpixel((x, 520)))]
            arrow = sum(1 for x in range(5, 40) for y in range(500, 560) if sum(im.getpixel((x, y))) > 600)
            return (xs[0] if xs else None), arrow
        v.press(run, "ok", settle=3.0)
        x0, arrow = cursor(shot(f"{tag}-popup-0"))
        lvdump(f"{tag}-popup-0")
        xs = [x0]
        for k in range(1, steps + 1):
            v.press(run, "right", settle=1.5)
            xs.append(cursor(shot(f"{tag}-popup-{k}"))[0])
            lvdump(f"{tag}-popup-{k}")
        v.press(run, "i", hold=0.3, settle=3.0)
        d = sorted({x for x in xs if x is not None})
        return {"cursor_x": xs, "scroll_arrow_px": arrow, "distinct_positions": len(d),
                "wrapped_to_start": xs[-1] is not None and xs[-1] == xs[0]}

    def cycler_hit(tag: str) -> dict:
        native = Native(run)
        out: dict = {}
        try:
            native.bp(0x404EF028)
            threading.Timer(0.5, dial).start()
            regs = native.wait()
            out = {"pc": hex(regs[32]), "count_w1": regs[1] & 0xFFFFFFFF, "mode_table_x27": hex(regs[27])}
        except Exception as exc:  # noqa: BLE001
            out = {"error": repr(exc)}
        out["cleanup_errors"] = native.close(run)
        time.sleep(2.0)
        shot(f"{tag}-cycler")
        return out

    def dial_sequence(tag: str, keys: tuple[str, str]) -> list:
        seq = []
        for k in range(6):
            dial()
            time.sleep(3.0)
            st = store()
            seq.append((st[keys[0]], st[keys[1]]))
            shot(f"{tag}-dial-{k + 1}")
        return seq

    def open_vrm(tag: str, downs: int) -> None:
        """Open MENU -> Video recording tab -> row 0, then `downs` rows down (4 = file type, 5 = frame size)."""
        for attempt in range(3):
            v.press(run, "menu", hold=0.5, settle=3.0)
            if shot(f"{tag}-menu-open-{attempt}").getpixel((20, 30))[:3] == tv.GREY:
                break
        v.press(run, "left", settle=1.2)
        v.press(run, "left", settle=1.2)
        for step in range(8):
            if shot(f"{tag}-tab-{step}").getpixel((20, 150))[:3] != tv.GREY:
                break
            v.press(run, "down", settle=0.9)
        v.press(run, "right", settle=2.0)
        for step in range(35):
            im = shot(f"{tag}-row0-{step}")
            top = im.getpixel((1018, 92))[0] > 140 or im.getpixel((1018, 102))[0] > 140
            if top and tv._yellow(im.getpixel((900, 150))):
                break
            v.press(run, "up", settle=0.6)
        for _ in range(downs):
            v.press(run, "down", settle=0.9)
        shot(f"{tag}-row{downs}")

    def frame_size_list(tag: str) -> dict:
        open_vrm(tag, 5)
        v.press(run, "ok", settle=3.0)
        bm = bitmap(ROWS_422 + ROWS_NRAW + ROWS_PRRAW + ROWS_PRRAW_HIDDEN)
        rows = []
        for k in range(8):
            im = shot(f"{tag}-list-{k}")
            ys = [y for y in range(60, 660, 2)
                  if all(tv._yellow(im.getpixel((x, yy))) for x in (600, 800) for yy in (y, y + 14))]
            rows.append(ys[0] // 20 if ys else None)
            v.press(run, "down", settle=1.0)
        v.press(run, "left", settle=1.5)
        v.press(run, "menu", hold=0.5, settle=4.0)
        return {"cursor_rows": rows, "distinct_rows": len({r for r in rows if r is not None}), "hidden_bitmap": bm}

    def hidden(bm: dict, iids, want: int) -> bool:
        return all(bm[hex(i)] == want for i in iids)

    # ---------------- Live View ----------------
    for idx in range(25):
        nm = f"boot2-ready-{idx:02d}"
        v.shot(run, EVIDENCE, nm)
        if not json.loads((EVIDENCE / f"{nm}.json").read_text())["lcd"]["blank"]:
            break
        time.sleep(3.5)
    time.sleep(8.0)
    v.query(run, "qom-set", {"path": "/machine", "property": "mcu-mode-lever", "value": "pos1"})
    time.sleep(15.0)
    shot("20-movie-lv-h265")
    lvdump("20-movie-lv-h265")
    res["initial_store"] = store()

    # 1. N-RAW i-Menu (unchanged)
    res["nraw_store"] = store(ft=6, e53=4, e55=6)
    time.sleep(3.0)
    shot("21-nraw-lv")
    lvdump("21-nraw-lv")
    res["nraw_tile"] = open_frame_size_tile("22-nraw")
    res["nraw_popup"] = popup_walk("23-nraw", 6)
    res["nraw_cycler"] = cycler_hit("24-nraw")
    res["nraw_dial"] = dial_sequence("25-nraw", ("e53", "e55"))
    v.press(run, "i", hold=0.3, settle=3.0)

    # 2. ProRes 422 i-Menu (unchanged)
    res["prores422_store"] = store(ft=4)
    time.sleep(3.0)
    res["prores422_tile"] = open_frame_size_tile("31-p422")
    res["prores422_popup"] = popup_walk("32-p422", 5)
    res["prores422_cycler"] = cycler_hit("33-p422")
    v.press(run, "i", hold=0.3, settle=3.0)

    # 3. Frame size lists under ft=4 and ft=6 (leak fix)
    res["vrm_ft4"] = frame_size_list("40-vrm-ft4")
    store(ft=6, e53=4, e55=6)
    time.sleep(3.0)
    res["vrm_ft6"] = frame_size_list("41-vrm-ft6")

    # 4. ProRes RAW commit through the menu (stale E56 = 4 = 60p first)
    res["pre_commit_store"] = store(ft=4, e54=4, e56=4)
    time.sleep(3.0)
    open_vrm("50-ft", 4)
    v.press(run, "ok", settle=3.0)
    shot("51-file-type-page")
    commit: dict = {"attempts": []}
    v.IDS = GET_IDS
    # On screen the file type page lists N-RAW, ProRes RAW HQ, ProRes 422 HQ, H.265 10, ... (cursor starts on ft4).
    # OK shows the "frame size/rate may change" notice; the second OK commits. Commit path: NATIVE_SETTER
    # 0x403F611C (x0 = id, x1 = value; N-RAW harness) or SET_MULTI 0x403F6148 (x0 ids*, x1 vals*, x2 n; S1 report).
    for attempt, moves in enumerate((("up",), ("up", "up"), ("down",))):
        for mv in moves:
            v.press(run, mv, settle=1.0)
        shot(f"52-ft-cursor-{attempt}")
        v.press(run, "ok", settle=3.0)
        shot(f"53-notice-{attempt}")
        native = Native(run)
        native.rsp.sock.settimeout(15)
        item: dict = {"other_calls": []}
        try:
            native.bp(SET_MULTI)
            native.bp(NATIVE_SETTER)
            threading.Timer(0.5, lambda: v.press(run, "ok", settle=3.0)).start()
            for _ in range(8):
                regs = native.wait()
                if regs[32] == NATIVE_SETTER:
                    ids, vals = (regs[0] & 0xFFFFFFFF,), (regs[1] & 0xFFFFFFFF,)
                    path = "native_setter"
                else:
                    n = min(regs[2] & 0xFFFFFFFF, 8)
                    ids = struct.unpack(f"<{n}I", native.rsp.read(regs[0], 4 * n))
                    vals = struct.unpack(f"<{n}I", native.rsp.read(regs[1], 4 * n))
                    path = "set_multi"
                call = {"path": path, "pc": hex(regs[32]), "ids": [hex(x) for x in ids], "vals": list(vals),
                        "ret": hex(regs[30])}
                if 0x06000E07 in ids:
                    item.update(call)
                    break
                item["other_calls"].append(call)
            native.unbp(SET_MULTI)
            native.unbp(NATIVE_SETTER)
            native.bp(regs[30])
            saved = native.wait()
            native.unbp(regs[30])
            item["getters_after"] = native.getters(saved)
        except Exception as exc:  # noqa: BLE001
            item["error"] = repr(exc)
        item["cleanup_errors"] = native.close(run)
        commit["attempts"].append(item)
        time.sleep(3.0)
        shot(f"54-after-commit-{attempt}")
        item["store_after"] = store()
        if item["store_after"]["ft"] == 5:
            break
        res["errors"].append(f"commit attempt {attempt} chose {item.get('vals')} store {item['store_after']}")
        store(ft=4, e54=4, e56=4)
        v.press(run, "menu", hold=0.5, settle=4.0)
        time.sleep(3.0)
        open_vrm(f"50-ft-retry{attempt}", 4)
        v.press(run, "ok", settle=3.0)
    res["commit"] = commit
    res["post_commit_store"] = store()

    # 4b. Leave the menu, then restart movie Live View (lever photo -> movie) with ft=5:
    #     S2-P1 sensor selector RAW exit (x19 = LV ctx) and S2-P2 geom_idx RAW exit.
    v.press(run, "menu", hold=0.5, settle=4.0)
    time.sleep(8.0)
    shot("55-after-menu-exit")

    # photo LV first (no breakpoints: photo calls the same getters with type 1), then arm and go back to movie
    v.query(run, "qom-set", {"path": "/machine", "property": "mcu-mode-lever", "value": "pos2"})
    time.sleep(10.0)

    def lever_cycle() -> None:
        v.query(run, "qom-set", {"path": "/machine", "property": "mcu-mode-lever", "value": "pos1"})

    native = Native(run)
    native.rsp.sock.settimeout(60)
    lv: dict = {"hits": []}
    try:
        for a in (P1_RET, P2_RET):
            native.bp(a)
        threading.Timer(0.5, lever_cycle).start()
        flag1 = 0
        lv["photo_type1_hits"] = 0
        deadline = time.monotonic() + 90.0
        while time.monotonic() < deadline and len(lv["hits"]) < 300:
            regs = native.wait()
            pc = regs[32]
            if pc == P1_RET:
                x19 = regs[19]
                rd = lambda off: struct.unpack("<I", native.rsp.read(x19 + off, 4))[0]  # noqa: E731
                hit = {"at": "p1", "mode_w0": regs[0] & 0xFFFFFFFF, "ctx_360": rd(0x360), "ctx_364": rd(0x364),
                       "ctx_370": rd(0x370), "ctx_374": rd(0x374), "lv_byte_c": native.rsp.read(x19 + 0xC, 1)[0]}
                lv.setdefault("p1", hit)
                native.unbp(P1_RET)
            elif pc == P2_RET:
                hit = {"at": "p2", "geom_idx_w0": regs[0] & 0xFFFFFFFF}
                if "p2" not in lv:
                    lv["p2"] = hit
                    try:
                        lv["getters"] = native.getters(regs)   # safe pause point: function epilogue
                    except Exception as exc:  # noqa: BLE001
                        lv["getters_error"] = repr(exc)
                native.unbp(P2_RET)                            # getters() re-arms the paused PC
            elif pc in (TBL_FLAG_A, TBL_FLAG_B):
                # 0x4102CA14: w8 = ProRes RAW flag, x0 = mode struct {type, ?, ?, pc}
                ms = struct.unpack("<4I", native.rsp.read(regs[0], 16))
                hit = {"at": "flag", "getter": "41030B88" if pc == TBL_FLAG_A else "4102EA04",
                       "flag": regs[8] & 1, "type": ms[0], "pc_field": ms[3]}
                flag1 += hit["flag"]
                if ms[0] == 1:                  # photo-mode caller (type 1): not the ProRes RAW path, do not log
                    lv["photo_type1_hits"] += 1
                    continue
            elif pc == TBL_COUNT:
                # after the getter: w0 = row count, [sp+0x18] = table
                tbl = struct.unpack("<Q", native.rsp.read(regs[31] + 0x18, 8))[0]
                hit = {"at": "count", "rows_w0": regs[0] & 0xFFFFFFFF, "table": hex(tbl)}
                lv.setdefault("tbl_hits", []).append(hit)
            else:
                hit = {"at": hex(pc)}
            lv["hits"].append(hit)
            if "p2" in lv:
                break
    except Exception as exc:  # noqa: BLE001
        lv["error"] = repr(exc)
    lv["cleanup_errors"] = native.close(run)
    raw = tv.read_mem_paused(v, run, 0x0A03CC0538 + 0x34C, 0x3FC - 0x34C + 4)
    lv["G_34C_2112"], lv["G_3FC_2669"] = struct.unpack_from("<I", raw, 0)[0], struct.unpack_from("<I", raw, 0xB0)[0]
    res["lv_ft5"] = lv
    time.sleep(12.0)
    # 0x4108218C stores row+2 at [blk+0x160]; blocks = 0xA049888E0 + 0x1118 / + 0x28C8 (audit U6 Q1)
    def isp_blocks() -> dict:
        blocks = {}
        for off in (0x1118, 0x28C8):
            p_row2 = struct.unpack("<Q", tv.read_mem_paused(v, run, 0xA049888E0 + off + 0x160, 8))[0]
            ent = {"row_plus2_ptr": hex(p_row2)}
            if p_row2:
                row = p_row2 - 2
                tbl = next((t for t in REC_TABLES if t <= row < t + 16 * 0x58 and (row - t) % 0x58 == 0), None)
                ent.update(row=hex(row), table=hex(tbl) if tbl else None,
                           plus2_byte=tv.read_mem_paused(v, run, p_row2, 1)[0])
            blocks[hex(off)] = ent
        return blocks

    lv["isp_blocks"] = isp_blocks()
    # front-end 0x150CE800 black fields (slices K2): reg +0x08 = stage-1 black|en<<12, +0x1D8 = stage-2 black|en<<12
    for name, reg in (("ce800_08", 0x150CE808), ("ce800_1d8", 0x150CE9D8)):
        try:
            lv[name] = hex(struct.unpack("<I", tv.read_mem_paused(v, run, reg, 4))[0])
        except Exception as exc:  # noqa: BLE001
            lv[name] = f"unreadable: {exc!r}"[:120]
    shot("60-prraw-lv")
    lvdump("60-prraw-lv")
    if VARIANT in ("D", "E", "F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M"):
        # Log3G10 colour set (group LOG): RAM .data must hold the EG bytes (M1, RGB_LUT1, NLG, View Assist)
        egb = EG_PATH.read_bytes()
        cr = {}
        for name, vma, n in (("m1", 0xA029BF722, 18), ("rgb_lut1", 0xA029BFCC4, 1374), ("nlg", 0xA029C1100, 458),
                             ("va_mat", 0xA02810BE0, 48)):
            fo = 0x4777000 + (vma - 0xA02808000)
            try:
                got = tv.read_mem_paused(v, run, vma, n)
                cr[name] = {"match_eg": got == egb[fo: fo + n], "head": got[:16].hex()}
            except Exception as exc:  # noqa: BLE001
                cr[name] = {"match_eg": False, "err": repr(exc)[:120]}
        lv["colour_ram"] = cr
    if VARIANT in ("E", "F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M"):
        # ProRes controller config: knots copied from 0x429A5BA0 at controller start (cfg 0xA03049D04 +0xA..+0x18)
        try:
            lv["prores_cfg_knots"] = tv.read_mem_paused(v, run, 0xA03049D0E, 16).hex()
        except Exception as exc:  # noqa: BLE001
            lv["prores_cfg_knots"] = f"unreadable: {exc!r}"[:120]
    if VARIANT == "F" and not os.environ.get("SKIP_FCODE"):
        # H1 hook + cave and H3 stop-parity words: executed code must equal the EG bytes
        egb = EG_PATH.read_bytes()
        fc = {}
        for name, va, n in (("h1_hook", 0x40D24E50, 4), ("h1_cave", 0x401EA780, 52), ("h3_handler", 0x40D2586C, 32)):
            try:
                got = tv.read_mem_paused(v, run, va, n)
                fc[name] = {"match_eg": got == egb[va - 0x40160000: va - 0x40160000 + n], "head": got[:8].hex()}
            except Exception as exc:  # noqa: BLE001
                fc[name] = {"match_eg": False, "err": repr(exc)[:120]}
        lv["f_code"] = fc
    if VARIANT in ("H", "I", "J", "K", "L", "M"):
        # RAW quality switch: six hook words + cave + scaled rate table in RAM must equal the EG bytes
        egb = EG_PATH.read_bytes()
        rq = {}
        sites = (("type", 0x40D21FCC, 4), ("tpl", 0x40CF102C, 4), ("shoot", 0x40503010, 4),
                 ("rate", 0x40D21A90, 4), ("parse", 0x40CEC398, 4), ("play", 0x4065A048, 4),
                 ("cave", 0x401FFE00, 0x200), ("rate_tbl", 0x42968000, 0x1E0))
        if VARIANT in ("I", "J", "K", "L", "M"):
            sites += (("text_hook", 0x40338EE8, 4), ("data_text", 0x42968200, 0x900))
        for name, va, n in sites:
            try:
                got = tv.read_mem_paused(v, run, va, n)
                rq[name] = {"match_eg": got == egb[va - 0x40160000: va - 0x40160000 + n], "head": got[:8].hex()}
            except Exception as exc:  # noqa: BLE001
                rq[name] = {"match_eg": False, "err": repr(exc)[:120]}
        try:
            rq["grade_byte"] = tv.read_mem_paused(v, run, 0xA04D83FD0, 2).hex()
        except Exception as exc:  # noqa: BLE001
            rq["grade_byte"] = f"unreadable: {exc!r}"[:120]
        lv["rawq_code"] = rq

    # 5. ProRes RAW i-Menu
    res["prraw_tile"] = open_frame_size_tile("61-prraw")
    shot("61-prraw-imenu-open")
    lvdump("61-prraw-imenu-open")
    res["prraw_popup"] = popup_walk("62-prraw", 6)
    res["prraw_cycler"] = cycler_hit("63-prraw")
    res["prraw_dial"] = dial_sequence("64-prraw", ("e54", "e56"))
    v.press(run, "i", hold=0.3, settle=3.0)
    time.sleep(3.0)
    shot("65-prraw-lv-after-imenu")
    lvdump("65-prraw-lv-after-imenu")
    # second read after the Live View restart (the first read can precede the 0x4108218C store; C run 1, D run 1)
    if os.environ.get("SKIP_ISP2"):
        time.sleep(12.0)  # no VM pause during the Live View restart; let it settle before the menu walk
    else:
        try:
            lv["isp_blocks_after_imenu"] = isp_blocks()
        except Exception as exc:  # noqa: BLE001
            lv["isp_blocks_after_imenu"] = {"err": repr(exc)[:120]}

    # 6. Frame size list under ft=5
    res["vrm_ft5"] = frame_size_list("70-vrm-ft5")
    res["final_store"] = store()

    att = commit["attempts"][-1] if commit["attempts"] else {}
    lg = lv.get("getters", {})
    # every getter call after a ProRes RAW flag=1 must return 16 rows from a known table
    # ft=5 LV must use a ProRes RAW record table: A = N-RAW tables (+2 = 252), B = cave clones (+2 = 16)
    want = ({0xA029754B0, 0xA02975DB0}, 252) if VARIANT == "A" else ({0x401EE560, 0x401EEAE0}, 16)
    hits_rt = [b for src in ("isp_blocks", "isp_blocks_after_imenu") for b in lv.get(src, {}).values()
               if isinstance(b, dict) and b.get("table") and int(b["table"], 16) in want[0]]
    rt_ok = bool(hits_rt) and all(b["plus2_byte"] == want[1] for b in hits_rt)
    res["error_dialogs"] = [n for n in res["shots"] if n[:2] in ("55", "60", "61", "62", "63", "64", "70")
                            and _error_dialog(EVIDENCE / f"{n}.png")]
    v4, v6, v5 = res["vrm_ft4"]["hidden_bitmap"], res["vrm_ft6"]["hidden_bitmap"], res["vrm_ft5"]["hidden_bitmap"]
    res["checks"] = {
        "nraw_popup_6_tiles": res["nraw_popup"]["distinct_positions"] == 6,
        "nraw_cycler_count_6": res["nraw_cycler"].get("count_w1") == 6,
        "nraw_dial_6_modes": set(res["nraw_dial"]) <= set(RAW_MODES) and len(set(res["nraw_dial"])) == 6,
        "prores422_popup_5_tiles": res["prores422_popup"]["distinct_positions"] == 5,
        "prores422_cycler_count_5": res["prores422_cycler"].get("count_w1") == 5
                                    and res["prores422_cycler"].get("mode_table_x27") == hex(0x42A0796C),
        "ft4_list_5_rows_422_shown": res["vrm_ft4"]["distinct_rows"] == 5 and hidden(v4, ROWS_422, 0)
                                     and hidden(v4, ROWS_NRAW + ROWS_PRRAW, 1),
        "ft6_list_6_rows_no_leak": res["vrm_ft6"]["distinct_rows"] == 6 and hidden(v6, ROWS_NRAW, 0)
                                   and hidden(v6, ROWS_422 + ROWS_PRRAW, 1),
        "commit_ft5_store": att.get("store_after", {}).get("ft") == 5,
        "sanitizer_e56_30p_store": att.get("store_after", {}).get("e56") == 6 and att["store_after"]["e54"] in (4, 5),
        "getter_ft5": lg.get(hex(0x06000E07)) == 5,
        **({"log_colour_tables_in_ram": all(c.get("match_eg") for c in lv.get("colour_ram", {}).values())
            and len(lv.get("colour_ram", {})) == 4} if VARIANT in ("D", "E", "F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M") else {}),
        **({"f_code_in_ram": all(c.get("match_eg") for c in lv.get("f_code", {}).values())
            and len(lv.get("f_code", {})) == 3} if VARIANT == "F" and not os.environ.get("SKIP_FCODE") else {}),
        **({"rawq_code_in_ram": all(c.get("match_eg") for k, c in lv.get("rawq_code", {}).items() if k != "grade_byte")
            and len(lv.get("rawq_code", {})) == (11 if VARIANT in ("I", "J", "K", "L", "M") else 9)} if VARIANT in ("H", "I", "J", "K", "L", "M") else {}),
        "getter_2669_is_3": lg.get(hex(0x2669)) == 3 and lv.get("G_3FC_2669") == 3,
        "codec_mode_3": lv.get("G_3FC_2669") == 3 and lv.get("p1", {}).get("ctx_374", 3) == 3,
        "sensor_mode_11_lv": lv.get("p1", {}).get("mode_w0") == 11 and lv.get("p1", {}).get("ctx_370") == 5,
        "geom_idx_fx_2": lv.get("p2", {}).get("geom_idx_w0") == 2,
        "record_table_valid": rt_ok,
        "no_error_dialog_ft5": not res["error_dialogs"],
        "prraw_popup_6_tiles": res["prraw_popup"]["distinct_positions"] == 6,
        "prraw_cycler_count_6": res["prraw_cycler"].get("count_w1") == 6
                                and res["prraw_cycler"].get("mode_table_x27") == hex(0x42A07DD4),
        "prraw_dial_6_modes": set(res["prraw_dial"]) <= set(RAW_MODES) and len(set(res["prraw_dial"])) == 6,
        "ft5_list_6_rows": res["vrm_ft5"]["distinct_rows"] == 6 and hidden(v5, ROWS_PRRAW, 0)
                           and hidden(v5, ROWS_422 + ROWS_NRAW + ROWS_PRRAW_HIDDEN, 1),
        "file_type_still_ft5": res["final_store"]["ft"] == 5,
    }
    res["passed"] = all(res["checks"].values())
    return res


def main() -> None:
    for d in (EVIDENCE, STATE_DIR):
        if d.exists():
            shutil.rmtree(d)
    EVIDENCE.mkdir(parents=True)
    QEMU_CFG_DIR.mkdir(parents=True, exist_ok=True)

    st = static_checks()
    (EVIDENCE / "static_summary.json").write_text(json.dumps(st, indent=2) + "\n")
    print(json.dumps(st, indent=2))
    assert st["passed"], "static checks failed"
    pkg_check = tv.verify_pkg_roundtrip()
    pinfo = tv.parse_payload_h()
    sd_raw = VDIR / "sd-qemu.raw"
    tv.prepare_sd_raw(sd_raw)

    inputs_json = QEMU_CFG_DIR / "inputs.json"
    inputs = {"eg": {"bytes": EG_PATH.stat().st_size, "sha256": tv.sha256_file(EG_PATH)},
              "loader": {"bytes": tv.LOADER_PATH.stat().st_size, "sha256": tv.sha256_file(tv.LOADER_PATH)},
              "li": {"bytes": tv.LI_PATH.stat().st_size, "sha256": tv.sha256_file(tv.LI_PATH)},
              "mcu": {"bytes": tv.MCU_PATH.stat().st_size, "sha256": tv.sha256_file(tv.MCU_PATH)}}
    inputs_json.write_text(json.dumps(inputs, indent=2) + "\n")
    cfg = QEMU_CFG_DIR / "config.json"
    cfg.write_text(json.dumps({"qemu": str(tv.QEMU_BIN), "qemu_img": str(tv.QEMU_IMG),
                               "inputs": {"eg": str(EG_PATH), "loader": str(tv.LOADER_PATH),
                                          "snor_user": str(tv.SNOR_PATH), "li": str(tv.LI_PATH),
                                          "mcu": str(tv.MCU_PATH)},
                               "media": {"sd": str(sd_raw)}, "state_dir": str(STATE_DIR)}, indent=2) + "\n")
    os.environ["ZF_QEMU_INPUTS"] = str(inputs_json)
    sys.path.insert(0, str(ROOT / "kimi-joint-zf-nraw/stability_r8"))
    sys.path.insert(0, str(ROOT / "kimi-joint-zf-nraw"))
    import validate_r8 as v
    import zf_qemu_nraw.runtime as runtime
    runtime.EXPECTED = inputs
    v.EXPECTED_EG = inputs["eg"]["sha256"]
    v.OUT, v.STATE, v.CONFIG_PATH, v.START = EVIDENCE, STATE_DIR, cfg, time.monotonic()
    extra = ["gfx-skip-unmodelled=on"]
    orig_launch = v.Configuration.launch
    v.Configuration.launch = lambda self, s, options=(): orig_launch(self, s, (*options, *extra))

    summary: dict = {"variant": VARIANT, "static": st, "pkg_roundtrip": pkg_check}
    # Boot 1: baked tier hooks live at cold boot (same checks as the tiers build)
    run1 = v.launch("boot1")
    try:
        for idx in range(25):
            nm = f"boot1-ready-{idx:02d}"
            v.shot(run1, EVIDENCE, nm)
            s = json.loads((EVIDENCE / f"{nm}.json").read_text())
            if not s["lcd"]["blank"] and s["lcd"]["frames"] > 0:
                break
            time.sleep(3.5)
        t_cold = tv.trace_memory(v, run1, pinfo, "cold-boot")
        summary["boot1"] = {"cold_trace": t_cold, "serial_ok": v.serial_status(run1, "boot1"),
                            "passed": t_cold["matches_new"] and t_cold["cave_matches_payload"]
                            and t_cold["grade_bss"] == 0}
    finally:
        v.stop_qemu("boot1", clean=True)

    extra.append("zf-video-primary-source=on")
    run2 = v.launch("boot2")
    try:
        b2 = boot2_phase(v, run2)
        b2["serial_ok"] = v.serial_status(run2, "boot2")
        summary["boot2"] = b2
    finally:
        v.stop_qemu("boot2", clean=True)
        sd_raw.unlink(missing_ok=True)
    summary["passed"] = (st["passed"] and pkg_check["roundtrip_match"] and summary["boot1"]["passed"]
                         and summary["boot1"]["serial_ok"] and b2["passed"] and b2["serial_ok"])
    (EVIDENCE / "qemu_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"checks": b2["checks"], "boot1": summary["boot1"]["passed"], "errors": b2["errors"],
                      "lv_ft5": b2["lv_ft5"], "commit": b2["commit"], "passed": summary["passed"]}, indent=2))


if __name__ == "__main__":
    main()
