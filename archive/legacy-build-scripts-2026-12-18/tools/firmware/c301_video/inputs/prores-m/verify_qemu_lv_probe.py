#!/usr/bin/env python3
"""
LV-stretch PROBE run (data collection only, no fix) derived from verify_qemu_prores_raw.py.
Usage: verify_qemu_lv_probe.py J
Brief: build/zf-prores-raw-re-20261204/lv/L2-brief.md.  Evidence -> variant-J/evidence-lvprobe/ (never evidence-qemu/).
Boot 1 is skipped. Boot 2 steps, each with a bounded breakpoint session (plan ret, plan-config entries, display-out
class sites, rect builder) attributed to the step: H.265 LV (lever), real N-RAW LV (menu commit ft6 + lever cycle),
ProRes RAW LV (menu commit ft5 + lever cycle), i-Menu open, i-Menu close.  Extended lvdump after every step.

Original header (verify_qemu_prores_raw.py):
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
assert VARIANT in ("A", "B", "C", "D", "E", "F", "FH1", "FH3", "G", "H", "I", "J")
VDIR = HERE / f"variant-{VARIANT}"
EG_PATH = VDIR / f"zf-nraw-log3g10-prores-raw-{VARIANT}.eg.bin"
PKG_PATH = VDIR / "Z_f_0301.bin"
EVIDENCE = VDIR / "evidence-lvprobe"            # never evidence-qemu (J verification run)
QEMU_CFG_DIR = EVIDENCE / "qemu"
SCRATCH = Path("/tmp/scratch")
STATE_DIR = SCRATCH / "st"                     # own QEMU state dir (short enough for Unix sockets)
SD_RAW = SCRATCH / "sd-lvprobe.raw"            # own SD copy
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


def _bar_bottom_dim(png: Path):
    """Like _bar_bottom but tolerant of the ~50 % i-Menu dimming: end of the contiguous yellow-hue run from y=2."""
    im = Image.open(png).convert("RGB")
    last = None
    for y in range(2, im.size[1]):
        r, g, b = im.getpixel((190, y))
        if r > 90 and g > 90 and b * 2 < r and abs(r - g) < 40:
            last = y
        elif last is not None:
            break
    return last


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


RES_HOLDER: list = []


def boot2_phase(v, run: Path) -> dict:
    from gdb_memory import Rsp
    from validate_r8 import Native

    res: dict = {"shots": [], "errors": []}
    RES_HOLDER.append(res)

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

    # ---------------- L2 probe helpers ----------------
    import socket

    def save_partial() -> None:
        (EVIDENCE / "lvprobe_partial.json").write_text(json.dumps(res, indent=2, default=str) + "\n")

    def u64(s, a: int) -> int:
        return struct.unpack("<Q", s.rsp.read(a, 8))[0]

    def u32m(s, a: int) -> int:
        return struct.unpack("<I", s.rsp.read(a, 4))[0]

    class Sess:
        """Own RSP session: connect (stops the VM), Z0 breakpoints, bounded continue with ^C on timeout."""

        def __init__(self) -> None:
            self.rsp = Rsp(run / "gdb.sock")
            self.rsp.sock.settimeout(20)
            self.bps: set = set()
            self.watches: set = set()
            self.last = b""

        def watch(self, a: int) -> None:
            r = self.rsp.command(f"Z2,{a:x},4")
            if r != b"OK":
                raise ValueError(f"Z2 {a:#x}: {r!r}")
            self.watches.add(a)

        def unwatch(self, a: int) -> None:
            if a in self.watches:
                self.rsp.command(f"z2,{a:x},4")
                self.watches.discard(a)

        def bp(self, a: int) -> None:
            r = self.rsp.command(f"Z0,{a:x},4")
            if r != b"OK":
                raise ValueError(f"Z0 {a:#x}: {r!r}")
            self.bps.add(a)

        def unbp(self, a: int) -> None:
            if a in self.bps:
                self.rsp.command(f"z0,{a:x},4")
                self.bps.discard(a)

        def regs(self) -> list:
            return list(struct.unpack_from("<33Q", bytes.fromhex(self.rsp.command("g").decode())))

        def _recv(self) -> bytes:
            sk = self.rsp.sock
            while True:
                first = sk.recv(1)
                if not first:
                    raise ConnectionError("gdbstub closed")
                if first != b"$":
                    continue
                body = bytearray()
                while True:
                    ch = sk.recv(1)
                    if ch == b"#":
                        sk.recv(2)
                        break
                    body += ch
                sk.sendall(b"+")
                return bytes(body)

        def cont(self, timeout: float):
            sk = self.rsp.sock
            sk.sendall(b"$c#63")
            sk.settimeout(max(timeout, 0.5))
            try:
                self.last = self._recv()
            except socket.timeout:
                sk.settimeout(10)
                sk.sendall(b"\x03")
                self._recv()
                return None
            sk.settimeout(20)
            return self.regs()

        def step_over(self, pc: int) -> None:
            """QEMU's gdbstub re-traps on a breakpoint at the resume PC (run 1: 4000 identical hits), so remove it,
            single-step the stopped vCPU, then re-insert it."""
            if pc in self.bps:
                self.rsp.command(f"z0,{pc:x},4")
            self.rsp.sock.sendall(b"$s#73")
            self._recv()
            if pc in self.bps:
                self.rsp.command(f"Z0,{pc:x},4")

        def close(self, running: bool = False) -> list:
            errs = []
            try:
                if running:
                    self.rsp.sock.settimeout(5)
                    self.rsp.sock.sendall(b"\x03")
                    self._recv()
                self.rsp.sock.settimeout(10)
                for a in list(self.bps):
                    try:
                        self.unbp(a)
                    except Exception as exc:  # noqa: BLE001
                        errs.append(repr(exc)[:120])
                for a in list(self.watches):
                    try:
                        self.unwatch(a)
                    except Exception as exc:  # noqa: BLE001
                        errs.append(repr(exc)[:120])
                self.rsp.detach()
            except Exception as exc:  # noqa: BLE001
                errs.append(repr(exc)[:160])
                try:
                    self.rsp.sock.close()
                except Exception:  # noqa: BLE001
                    pass
                try:
                    v.query(run, "human-monitor-command", {"command-line": "cont"})
                except Exception as exc2:  # noqa: BLE001
                    errs.append(repr(exc2)[:120])
            return errs

    PLAN_RET = 0x41026208          # ldp x19,x30 before the only ret of 0x410261EC: w0 = plan, x19 = lv ctx (x1)
    PLAN4_CFG, PLAN34_CFG, PLAN8_CFG = 0x4102A5F8, 0x41028998, 0x41028D08
    CLS_LCD, CLS_DEV2 = 0x40EF7A44, 0x40EF7AEC   # after bl 0x40EF9B44: w0 = class, desc at sp+0x198
    RECT = 0x41147968              # w0 = layout/device, w1 = class, w2 = table sel, x3 = out rect
    CLS_4TH = 0x40EF9B00           # 4th caller of 0x40EF9B44 (0x40EF9AFC): w0 = class, desc at sp+0x0
    RECT_LCD_DONE, RECT_DEV2_DONE = 0x40EF7A68, 0x40EF7B10   # after bl 0x41147968: rect at x29+0x20 / x29+0x40
    # run 2: PLAN_RET is a photo-LV hot path (lv[0]==0 -> plan 5 via 0x41026298; 400 hits < 0.5 s), so break on
    # the movie case only: 0x410262AC follows bl 0x4102FE68 in jump-table entry 1 (lv[0]==1, 0x410262A0); then
    # ft in {5,6} -> plan 8 at 0x410262BC, else 0x410262E0 -> 7/6/9; +0xD remap at 0x4102630C.
    MOVIE_PLAN = 0x410262AC
    MOVIE_PLAN8, MOVIE_NOT56 = 0x410262BC, 0x410262E0   # "mov w0,#8" (ft 5/6) / ft not 5,6 branch target
    PROBE_BPS = (MOVIE_PLAN, MOVIE_PLAN8, MOVIE_NOT56, PLAN4_CFG, PLAN34_CFG, PLAN8_CFG, CLS_LCD, CLS_DEV2, RECT, CLS_4TH,
                 RECT_LCD_DONE, RECT_DEV2_DONE)
    # these sites run during LV (re)configuration only (run 1: no hits in steady LV / N-RAW i-Menu)
    CAPS = {MOVIE_PLAN: 200, MOVIE_PLAN8: 100, MOVIE_NOT56: 100, PLAN_RET: 400, RECT: 400, PLAN4_CFG: 100, PLAN34_CFG: 100, PLAN8_CFG: 100, CLS_LCD: 100, CLS_DEV2: 100,
            CLS_4TH: 100, RECT_LCD_DONE: 100, RECT_DEV2_DONE: 100, P1_RET: 1}
    NAMES = {MOVIE_PLAN: "movie_plan_410262AC", MOVIE_PLAN8: "movie_plan8_410262BC",
             MOVIE_NOT56: "movie_not_ft56_410262E0", PLAN_RET: "plan_ret_410261EC", PLAN4_CFG: "entry_4102A5F8", PLAN34_CFG: "entry_41028998",
             PLAN8_CFG: "entry_41028D08", CLS_LCD: "class_40EF7A44", CLS_DEV2: "class_40EF7AEC",
             RECT: "rect_41147968", P1_RET: "p1_ret_sensor_mode", CLS_4TH: "class_40EF9B00_4th",
             RECT_LCD_DONE: "rect_out_40EF7A68_lcd", RECT_DEV2_DONE: "rect_out_40EF7B10_dev2"}
    HARD_CAP = 4000
    DETAIL_FIRST = 12
    LV_PTR = 0x0A03CCB180

    def decode(s, regs: list, t: float):
        """Returns (key for aggregation, detail dict)."""
        pc, sp = regs[32], regs[31]
        w = lambda i: regs[i] & 0xFFFFFFFF  # noqa: E731
        if pc == PLAN_RET:
            x19 = regs[19]
            caller = u64(s, sp + 8)
            d = {"plan_w0": w(0), "x19_lv": hex(x19), "caller_x30": hex(caller)}
            key = (w(0), hex(x19), hex(caller))
            return key, d
        if pc == MOVIE_PLAN:
            x19 = regs[19]
            lvf = lv_fields(s, x19)
            ft = lvf["lv_370"]
            plan = 8 if ft in (5, 6) else None   # 0x410262AC..0x410262BC
            if plan is None:                      # 0x410262E0..0x41026308
                plan = 7 if (w(0) != 3 or lvf["lv_c"]) else (6 if lvf["lv_3a8"] == 0 else 9)
            d = {"fe68_w0": w(0), "x19_lv": hex(x19), "caller_x30": hex(u64(s, sp + 8)),
                 "lv_34c": u32m(s, x19 + 0x34C), "lv_360": u32m(s, x19 + 0x360), "plan_derived": plan,
                 "plan_note": "derived from the code at 0x410262AC..0x41026308 and lv+0xD (remap only if lv_d != 0)",
                 "lv_x19": lvf}
            return (plan, w(0), hex(x19), ft, lvf["lv_d"]), d
        if pc in (MOVIE_PLAN8, MOVIE_NOT56):
            d = {"x19_lv": hex(regs[19]), "w0": w(0), "lv_370": u32m(s, regs[19] + 0x370),
                 "lv_d": s.rsp.read(regs[19] + 0xD, 1)[0]}
            return (hex(regs[19]), w(0), d["lv_370"], d["lv_d"]), d
        if pc in (PLAN4_CFG, PLAN34_CFG, PLAN8_CFG):
            d = {"w0": w(0), "w1": w(1), "x2": hex(regs[2]), "x3": hex(regs[3]), "caller_x30": hex(regs[30])}
            return (w(0), w(1), hex(regs[2]), hex(regs[30])), d
        if pc in (CLS_LCD, CLS_DEV2):
            desc = s.rsp.read(sp + 0x198, 0x38)
            d0, d4 = struct.unpack_from("<2I", desc, 0)
            dptr = struct.unpack_from("<Q", desc, 8)[0]
            d24 = struct.unpack_from("<I", desc, 0x24)[0]
            sz = s.rsp.read(dptr, 0x16) if 0xA00000000 <= dptr < 0xB00000000 else b""
            d = {"class_w0": w(0), "w24_layout": w(24), "desc_hex": desc.hex(), "desc_d0": d0, "desc_d4": d4,
                 "desc_ptr": hex(dptr), "desc_24": d24, "x29": hex(regs[29]),
                 "ptr_bytes": sz.hex(), "ptr_u16": list(struct.unpack(f"<{len(sz) // 2}H", sz)) if sz else [],
                 "w_A02930D80": u32m(s, 0xA02930D80), "w_A02930D84": u32m(s, 0xA02930D84)}
            return (w(0), w(24), d0, d4, d24, sz.hex()), d
        if pc == CLS_4TH:
            desc = s.rsp.read(sp, 0x40)
            cfg18 = u32m(s, 0x0A03CC0978 + 0x18)
            d0, d4 = struct.unpack_from("<2I", desc, 0)
            dptr = struct.unpack_from("<Q", desc, 8)[0]
            sz = s.rsp.read(dptr, 0x10) if 0xA00000000 <= dptr < 0xB00000000 else b""
            d = {"class_w0": w(0), "cfg_18": cfg18, "desc_hex": desc.hex(), "desc_d0": d0, "desc_d4": d4,
                 "desc_ptr": hex(dptr), "desc_24": struct.unpack_from("<I", desc, 0x24)[0], "ptr_bytes": sz.hex(),
                 "ptr_u16": list(struct.unpack(f"<{len(sz) // 2}H", sz)) if sz else []}
            return (w(0), cfg18, d0, d4, hex(dptr), sz.hex()), d
        if pc in (RECT_LCD_DONE, RECT_DEV2_DONE):
            off = 0x20 if pc == RECT_LCD_DONE else 0x40
            r = s.rsp.read(regs[29] + off, 8)
            d = {"rect_u16": list(struct.unpack("<4H", r)), "w0_ret": w(0)}
            return tuple(d["rect_u16"]), d
        if pc == RECT:
            tbl = 0x447E3F18 if (w(2) & 1) else 0x447E40F8
            ent = tbl + w(0) * 0x28 + w(1) * 8
            r = s.rsp.read(ent, 8) if regs[3] else b""
            d = {"w0": w(0), "w1_class": w(1), "w2": w(2), "x3": hex(regs[3]), "caller_x30": hex(regs[30]),
                 "table": hex(tbl), "rect_u16": list(struct.unpack("<4H", r)) if r else None}
            return (w(0), w(1), w(2), hex(regs[3]), hex(regs[30])), d
        if pc == P1_RET:
            x19 = regs[19]
            d = {"mode_w0": w(0), "ctx": hex(x19), "ctx_360": u32m(s, x19 + 0x360), "ctx_370": u32m(s, x19 + 0x370),
                 "ctx_374": u32m(s, x19 + 0x374), "lv_byte_c": s.rsp.read(x19 + 0xC, 1)[0]}
            return (w(0),), d
        return ("?",), {}

    def lv_fields(s, ptr: int) -> dict:
        if not ptr:
            return {"ptr": 0}
        h = s.rsp.read(ptr, 0x10)
        return {"ptr": hex(ptr), "lv0": struct.unpack_from("<I", h, 0)[0], "lv4": struct.unpack_from("<I", h, 4)[0],
                "lv_c": h[0xC], "lv_d": h[0xD], "lv_1cc": u32m(s, ptr + 0x1CC), "lv_1d0": u32m(s, ptr + 0x1D0),
                "lv_370": u32m(s, ptr + 0x370), "lv_374": u32m(s, ptr + 0x374), "lv_3a8": u32m(s, ptr + 0x3A8),
                "lv_5e0": s.rsp.read(ptr + 0x5E0, 1)[0], "lv_ce8": u32m(s, ptr + 0xCE8)}

    # QEMU model RSZ F banks (engine1542_config[15+ch] = 0x15423000 + ch*0x100): +0x2C width, +0x30 height; ch1 is
    # the 1024-wide LV/LCD output the scanout draws (run 3: N-RAW LV ch1 = 1024x682)
    RSZ_WATCH = (0x1542312C, 0x15423130)   # run 4: Z2 write watchpoints on these MMIO words froze QEMU (QMP refused); unused
    WATCH_CAP = 60

    def probe_session(step: str, action, window: float, extra=(), bps=None, watches=()) -> dict:
        out: dict = {"step": step, "window_s": window, "per_bp": {}}
        t0 = time.monotonic()
        s = None
        running = False
        th = None
        try:
            s = Sess()
            for a in (*(PROBE_BPS if bps is None else bps), *extra):
                s.bp(a)
            for a in watches:
                try:
                    s.watch(a)
                except Exception as exc:  # noqa: BLE001
                    out.setdefault("watch_errors", []).append(repr(exc)[:160])
            if action is not None:
                th = threading.Timer(0.5, action)
                th.start()
            deadline = t0 + window
            while (s.bps or s.watches) and time.monotonic() < deadline:
                running = True
                regs = s.cont(deadline - time.monotonic())
                running = False
                if regs is None:
                    break
                pc = regs[32]
                t = round(time.monotonic() - t0, 2)
                if b"watch" in s.last:
                    wl = out.setdefault("watch_hits", [])
                    try:
                        waddr = int(s.last.split(b"watch:")[1].split(b";")[0], 16)
                    except Exception:  # noqa: BLE001
                        waddr = None
                    h = {"t": t, "stop": s.last.decode(errors="replace")[:80], "pc": hex(pc), "x30": hex(regs[30]),
                         "sp": hex(regs[31]), "x0_x8": [hex(r) for r in regs[0:9]], "x19_x24": [hex(r) for r in regs[19:25]]}
                    try:
                        if waddr:
                            h["value_after"] = u32m(s, waddr)
                        h["ch_sizes"] = [list(struct.unpack("<2I", s.rsp.read(0x15423000 + ch * 0x100 + 0x2C, 8)))
                                         for ch in range(3)]
                        h["lv_cur"] = lv_fields(s, u64(s, LV_PTR))
                    except Exception as exc:  # noqa: BLE001
                        h["read_err"] = repr(exc)[:120]
                    wl.append(h)
                    if len(wl) >= WATCH_CAP:
                        for a in list(s.watches):
                            s.unwatch(a)
                    continue
                pb = out["per_bp"].setdefault(NAMES.get(pc, hex(pc)), {"count": 0, "detail": [], "agg": {}})
                pb["count"] += 1
                try:
                    key, d = decode(s, regs, t)
                except Exception as exc:  # noqa: BLE001
                    key, d = ("err",), {"err": repr(exc)[:160]}
                ks = repr(key)
                new = ks not in pb["agg"]
                ag = pb["agg"].setdefault(ks, {"n": 0, "first_t": t})
                ag["n"] += 1
                ag["last_t"] = t
                if new or pb["count"] <= DETAIL_FIRST:
                    d["t"], d["n_hit"] = t, pb["count"]
                    if pc in (MOVIE_PLAN, PLAN_RET, CLS_LCD, CLS_DEV2, PLAN8_CFG, PLAN4_CFG, PLAN34_CFG):
                        try:
                            cur = u64(s, LV_PTR)
                            d["lv_cur"] = lv_fields(s, cur)
                            if pc == PLAN_RET and regs[19] and regs[19] != cur:
                                d["lv_x19"] = lv_fields(s, regs[19])
                        except Exception as exc:  # noqa: BLE001
                            d["lv_err"] = repr(exc)[:120]
                    pb["detail"].append(d)
                if pb["count"] >= CAPS.get(pc, HARD_CAP):
                    s.unbp(pc)
                    pb["capped"] = True
                if s.bps:
                    s.step_over(pc)
        except Exception as exc:  # noqa: BLE001
            out["error"] = repr(exc)[:300]
        finally:
            if s is not None:
                out["cleanup_errors"] = s.close(running)
            if th is not None:
                th.join(timeout=30)
        out["elapsed_s"] = round(time.monotonic() - t0, 2)
        res.setdefault("probes", {})[step] = out
        save_partial()
        return out

    def lvdump_ext(tag: str) -> dict:
        lvdump(tag)
        g = res.setdefault("lvgeom", {}).setdefault(tag, {})
        png = EVIDENCE / f"{tag}.png"
        g["yellow_bar_bottom_dim"] = _bar_bottom_dim(png) if png.exists() else None
        try:   # QEMU model: RSZ output sizes it resamples the test chart into (engine1542 F banks +0x2C/+0x30)
            rp = v.query(run, "qom-get", {"path": "/machine/z9lab", "property": "raw-pipeline-state"})
            rp = json.loads(rp) if isinstance(rp, str) else rp
            g["raw_pipeline_outputs"] = rp.get("outputs")
            g["raw_pipeline_frames"] = (rp.get("frames"), rp.get("video_frames"), rp.get("rejects"))
        except Exception as exc:  # noqa: BLE001
            g["raw_pipeline_error"] = repr(exc)[:200]
        try:
            ptr = struct.unpack("<Q", tv.read_mem_paused(v, run, LV_PTR, 8))[0]
            if ptr:
                h = tv.read_mem_paused(v, run, ptr, 0x10)
                g["lv_u32_00_0c"] = list(struct.unpack("<4I", h))
                g["lv_b_0c"], g["lv_b_0d"] = h[0xC], h[0xD]
                g["lv_b_5e0"] = tv.read_mem_paused(v, run, ptr + 0x5E0, 1)[0]
                g["lv_u32_ce8"] = struct.unpack("<I", tv.read_mem_paused(v, run, ptr + 0xCE8, 4))[0]
            disp = tv.read_mem_paused(v, run, 0x0A03CC09E0, 0x40)
            g["disp_09e0_u32"] = list(struct.unpack("<16I", disp))
            g["disp_09e0_u16"] = list(struct.unpack("<32H", disp))
            cfg = tv.read_mem_paused(v, run, 0x0A03CC0978, 0x40)
            g["cfg_0978_u32"] = list(struct.unpack("<16I", cfg))
            g["cfg_0978_u16"] = list(struct.unpack("<32H", cfg))
            d80 = tv.read_mem_paused(v, run, 0xA02930D80, 0x20)
            g["w_A02930D80"], g["w_A02930D84"] = struct.unpack_from("<2I", d80, 0)
            g["b_A02930D88_hex"] = d80[8:8 + 0x16].hex()
            g["b_A02930D88_u16"] = list(struct.unpack("<11H", d80[8:8 + 0x16]))
            g["b_A03CC32A0"] = tv.read_mem_paused(v, run, 0x0A03CC32A0, 1)[0]
            raw = tv.read_mem_paused(v, run, 0x0A03CC0538 + 0x34C, 0x3FC - 0x34C + 4)
            g["G_34C_2112"], g["G_3FC_2669"] = struct.unpack_from("<I", raw, 0)[0], struct.unpack_from("<I", raw, 0xB0)[0]
        except Exception as exc:  # noqa: BLE001
            g["ext_error"] = repr(exc)[:200]
        save_partial()
        return g

    def lever(pos: str):
        return lambda: v.query(run, "qom-set", {"path": "/machine", "property": "mcu-mode-lever", "value": pos})

    def press_i():
        v.press(run, "i", hold=0.4, settle=0.1)

    def commit_ft(tag: str, want: int, pre: dict, move_sets) -> dict:
        out: dict = {"want": want, "pre": store(**pre), "attempts": []}
        time.sleep(3.0)
        open_vrm(f"{tag}-ft", 4)
        v.press(run, "ok", settle=3.0)
        shot(f"{tag}-file-type-page")
        for attempt, moves in enumerate(move_sets):
            for mv in moves:
                v.press(run, mv, settle=1.0)
            shot(f"{tag}-cursor-{attempt}")
            v.press(run, "ok", settle=3.0)
            shot(f"{tag}-notice-{attempt}")
            st1 = store()
            if st1["ft"] != want:
                v.press(run, "ok", settle=3.0)
            time.sleep(3.0)
            shot(f"{tag}-after-commit-{attempt}")
            st = store()
            out["attempts"].append({"moves": list(moves), "store_after_ok1": st1, "store_after": st})
            if st["ft"] == want:
                break
            res["errors"].append(f"{tag} attempt {attempt} store {st}")
            store(**pre)
            v.press(run, "menu", hold=0.5, settle=4.0)
            time.sleep(3.0)
            open_vrm(f"{tag}-retry{attempt}", 4)
            v.press(run, "ok", settle=3.0)
        out["ok"] = bool(out["attempts"]) and out["attempts"][-1]["store_after"]["ft"] == want
        v.press(run, "menu", hold=0.5, settle=4.0)
        time.sleep(8.0)
        shot(f"{tag}-after-menu-exit")
        out["store_final"] = store()
        save_partial()
        return out

    def lever_step(tag: str, step: str) -> None:
        """photo LV (pos2) then probe session over pos1 (movie LV rebuild), then settle, shot, extended lvdump."""
        lever("pos2")()
        time.sleep(10.0)
        probe_session(step, lever("pos1"), 45.0, extra=(P1_RET,))
        time.sleep(12.0)
        shot(tag)
        lvdump_ext(tag)

    def imenu_step(tag: str, step: str, want_open: bool) -> None:
        for k in range(2):
            probe_session(step if k == 0 else f"{step}-retry{k}", press_i, 20.0)
            time.sleep(3.0)
            im = shot(tag)
            pos = imenu_cursor(im)
            res.setdefault("imenu_state", {})[tag] = {"cursor": pos, "attempt": k}
            if (pos is not None) == want_open:
                break
        lvdump_ext(tag)

    # ---------------- Live View: H.265 ----------------
    for idx in range(25):
        nm = f"boot2-ready-{idx:02d}"
        v.shot(run, EVIDENCE, nm)
        if not json.loads((EVIDENCE / f"{nm}.json").read_text())["lcd"]["blank"]:
            break
        time.sleep(3.5)
    time.sleep(8.0)
    probe_session("s1-h265-lv", lever("pos1"), 45.0, extra=(P1_RET,))
    time.sleep(8.0)
    shot("20-movie-lv-h265")
    lvdump_ext("20-movie-lv-h265")
    res["initial_store"] = store()

    # ---------------- real N-RAW (ft=6) LV: menu commit + lever cycle ----------------
    res["nraw_commit"] = commit_ft("30-nraw", 6, {"ft": 4, "e53": 4, "e55": 6},
                                   (("up", "up"), ("up",), ("up", "up", "up")))
    lever_step("21-nraw-lv-real", "s2-nraw-lv")
    imenu_step("22-nraw-imenu-open", "s3-nraw-imenu-open", True)
    imenu_step("23-nraw-imenu-close", "s4-nraw-imenu-close", False)

    # ---------------- ProRes RAW (ft=5) LV: menu commit + lever cycle ----------------
    res["prraw_commit"] = commit_ft("50-prraw", 5, {"ft": 4, "e54": 4, "e56": 4},
                                    (("up",), ("up", "up"), ("down",)))
    lever_step("60-prraw-lv", "s5-prraw-lv")
    imenu_step("61-prraw-imenu-open", "s6-prraw-imenu-open", True)
    imenu_step("65-prraw-lv-after-imenu", "s7-prraw-imenu-close", False)
    res["final_store"] = store()
    res["error_dialogs"] = [n for n in res["shots"] if _error_dialog(EVIDENCE / f"{n}.png")]
    save_partial()
    return res


def main() -> None:
    assert VARIANT == "J", "probe copy is for variant J only"
    for d in (EVIDENCE, STATE_DIR):
        if d.exists():
            shutil.rmtree(d)
    EVIDENCE.mkdir(parents=True)
    QEMU_CFG_DIR.mkdir(parents=True, exist_ok=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)

    st = static_checks()
    (EVIDENCE / "static_summary.json").write_text(json.dumps(st, indent=2) + "\n")
    assert st["passed"], "static checks failed"
    pkg_check = tv.verify_pkg_roundtrip()
    tv.prepare_sd_raw(SD_RAW)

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
                               "media": {"sd": str(SD_RAW)}, "state_dir": str(STATE_DIR)}, indent=2) + "\n")
    os.environ["ZF_QEMU_INPUTS"] = str(inputs_json)
    sys.path.insert(0, str(ROOT / "kimi-joint-zf-nraw/stability_r8"))
    sys.path.insert(0, str(ROOT / "kimi-joint-zf-nraw"))
    import validate_r8 as v
    import zf_qemu_nraw.runtime as runtime
    runtime.EXPECTED = inputs
    v.EXPECTED_EG = inputs["eg"]["sha256"]
    v.OUT, v.STATE, v.CONFIG_PATH, v.START = EVIDENCE, STATE_DIR, cfg, time.monotonic()
    extra = ["gfx-skip-unmodelled=on", "zf-video-primary-source=on"]   # boot 1 skipped (probe run)
    orig_launch = v.Configuration.launch
    v.Configuration.launch = lambda self, s, options=(): orig_launch(self, s, (*options, *extra))

    summary: dict = {"variant": VARIANT, "static_passed": st["passed"], "pkg_roundtrip": pkg_check,
                     "eg_sha256": inputs["eg"]["sha256"]}
    run2 = v.launch("boot2")
    try:
        try:
            b2 = boot2_phase(v, run2)
        except Exception as exc:  # noqa: BLE001
            b2 = {"fatal": repr(exc)[:400]}
            p = EVIDENCE / "lvprobe_partial.json"
            if p.exists():
                b2["partial"] = json.loads(p.read_text())
        b2["serial_ok"] = v.serial_status(run2, "boot2")
        summary["boot2"] = b2
    finally:
        v.stop_qemu("boot2", clean=True)
        SD_RAW.unlink(missing_ok=True)
    (EVIDENCE / "lvprobe_summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print(json.dumps({k: summary["boot2"].get(k) for k in ("nraw_commit", "prraw_commit", "errors", "fatal")},
                     indent=2, default=str))


if __name__ == "__main__":
    main()
