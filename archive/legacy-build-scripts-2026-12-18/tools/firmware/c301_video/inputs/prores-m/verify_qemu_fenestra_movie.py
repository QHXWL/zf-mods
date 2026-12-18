#!/usr/bin/env python3
"""
C1 crash reproduction (data only): variant K + Fenestra + zf-prores.wlm, Video Recording Menu.

Usage: verify_qemu_fenestra_movie.py SCENARIO
  s1      movie boot, SD /FENESTRA = new zf-prores.wlm (f1a46e1c) only; activate; VRM walk; then
          ProRes Quality page -> VRM walk again.
  s2      photo boot (no zf-video-primary-source), activate, lever -> movie, VRM walk.
  s3      movie boot, all built card modules (zf-prores + battery + lens120 + picctrl + prprobe).
  s4old   s1 with the previous module 2d7cccb6 (zf-prores-wlm.prev-20261204-sel).
  s4dis   s1 with zf-prores renamed zf-prores.wlm.disabled.
  s0      s1 without Fenestra activation (control).
  s5m     variant M + current zf-prores.wlm build a8e72870 (RAW setting removed), s1 navigation.

Crash signals recorded at every step: QEMU process exit, QMP status, LCD frame counter (panel snapshot JSON),
red "FENESTRA PANIC" pixels, firmware error dialog. On a freeze: all vCPU registers (PC/SP/CPSR + ESR/FAR/ELR/
VBAR/SPSR via QEMU's sysreg gdb XML) sampled several times. After the run the SD overlay is exported and
/FENESTRA listed (Fenestra boot/fault records).

Reuses verify_qemu_baked_tiers.py / validate_r8.py helpers; edits nothing.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = Path("~/GitHub/zf-fw")
TIERS = ROOT / "build/zf-nraw-log3g10-prores422-tiers-20261203"
FEN = ROOT / "repos/Fenestra-link81/build"
SCEN = sys.argv[1] if len(sys.argv) > 1 else "s1"
assert SCEN in ("s0", "s1", "s2", "s3", "s4old", "s4dis", "s5m")
VARIANT = "M" if SCEN == "s5m" else "K"
VDIR = HERE / f"variant-{VARIANT}"
EG_PATH = VDIR / f"zf-nraw-log3g10-prores-raw-{VARIANT}.eg.bin"
PKG_PATH = VDIR / "Z_f_0301.bin"
RUN_TAG = sys.argv[2] if len(sys.argv) > 2 else ""
EVIDENCE = VDIR / "evidence-fenestra" / (f"{SCEN}-{RUN_TAG}" if RUN_TAG else SCEN)
QEMU_CFG_DIR = VDIR / "qemu-fenestra" / SCEN
STATE_DIR = Path(f"/tmp/zfq-fenmovie-{SCEN}")

# module the user crashed with (f1a46e1c), preserved after the rebuild; current build = a8e72870 (RAW setting removed)
NEW_WLM = FEN / "zf-prores-wlm.prev-20261204-rawsel/zf-prores.wlm"
CUR_WLM = FEN / "zf-prores-wlm/zf-prores.wlm"
OLD_WLM = FEN / "zf-prores-wlm.prev-20261204-sel/zf-prores.wlm"
OTHER_WLMS = [FEN / "zf-battery-wlm/zf-battery.wlm", FEN / "zf-lens120-wlm/zf-lens120.wlm",
              FEN / "zf-picctrl-wlm/zf-picctrl.wlm", FEN / "zf-prprobe-wlm/zf-prprobe.wlm"]
MODULES = {
    "s0": [(NEW_WLM, "zf-prores.wlm")],
    "s1": [(NEW_WLM, "zf-prores.wlm")],
    "s2": [(NEW_WLM, "zf-prores.wlm")],
    "s3": [(NEW_WLM, "zf-prores.wlm")] + [(p, p.name) for p in OTHER_WLMS],
    "s4old": [(OLD_WLM, "zf-prores.wlm")],
    "s4dis": [(NEW_WLM, "zf-prores.wlm.disabled")],
    "s5m": [(CUR_WLM, "zf-prores.wlm")],
}[SCEN]
EXPECT_SHA = {NEW_WLM: "f1a46e1c3f78cc2bc6de7e870a0b99bb03e020b1e6bf49e19bb1dc070a9e9f0d",
              OLD_WLM: "2d7cccb6ef82c454f17cbfb83b80277ffe917984d4ff771590dca1aca8cb0ca8",
              CUR_WLM: "a8e7287041ce9637ca54963076ef61c38e2ed61ba54a71830de4d078f8e1b9c2"}
MOVIE_BOOT = SCEN != "s2"
ACTIVATE = SCEN != "s0"

spec = importlib.util.spec_from_file_location("tv", TIERS / "verify_qemu_baked_tiers.py")
tv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tv)
for k, val in (("OUT_ROOT", VDIR), ("EVIDENCE", EVIDENCE), ("QEMU_CFG_DIR", QEMU_CFG_DIR),
               ("STATE_DIR", STATE_DIR), ("PKG_PATH", PKG_PATH), ("EG_PATH", EG_PATH)):
    setattr(tv, k, val)

ST = {"ft": 0xA03E4DFE4, "e53": 0xA03E4E21C, "e55": 0xA03E4E224, "e54": 0xA03E4E220, "e56": 0xA03E4E228}
GRADE = 0xA04D83FD0
SYSREGS = ("ESR_EL1", "FAR_EL1", "ELR_EL1", "SPSR_EL1", "VBAR_EL1", "SP_EL0", "TPIDR_EL1", "CurrentEL",
           "ESR_EL2", "FAR_EL2", "ELR_EL2")
GREY = (43, 43, 43)
TRACE_EVENTS = ("qemu_system_shutdown_request", "qemu_system_powerdown_request", "nvic_sysreg_write",
                "runstate_set", "arm_powerctl_reset_cpu", "arm_powerctl_set_cpu_off", "watchdog_perform_action")
TAB_YS = (48, 148, 244, 340, 436, 532, 628)   # photo, video, custom, playback, setup, network, my menu
TAB_VIDEO, TAB_SETUP = 1, 4


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prepare_sd(dst_raw: Path) -> dict:
    if dst_raw.exists():
        dst_raw.unlink()
    subprocess.run(["cp", "-c", str(tv.BASE_SD_RAW), str(dst_raw)], check=True)
    out = subprocess.check_output(["hdiutil", "attach", "-imagekey", "diskimage-class=CRawDiskImage",
                                   "-readwrite", str(dst_raw)], text=True)
    dev = mnt = None
    for line in out.splitlines():
        parts = line.split("\t")
        if "/dev/disk" in parts[0] and dev is None:
            dev = parts[0].strip()
        if len(parts) >= 3 and "/Volumes/" in parts[-1]:
            mnt = Path(parts[-1].strip())
    if not dev or not mnt:
        raise RuntimeError(f"mount failed: {out}")
    try:
        fen = mnt / "FENESTRA"
        fen.mkdir(exist_ok=True)
        removed = []
        for existing in list(fen.iterdir()):
            if existing.is_file() and (existing.suffix.lower() in (".wlm", ".disabled", ".sel", ".cfg", ".flag")
                                       or existing.name.upper().startswith(("STARTUP-ZF", "BOOT-ZF", "ZFPR"))):
                removed.append(existing.name)
                existing.unlink()
        placed = {}
        for src, name in MODULES:
            if src in EXPECT_SHA:
                assert sha256(src) == EXPECT_SHA[src], f"{src} sha256 changed"
            subprocess.run(["cp", "-X", str(src), str(fen / name)], check=True)
            placed[name] = {"src": str(src), "sha256": sha256(fen / name)}
        for p in list(mnt.glob("._*")) + list(fen.glob("._*")):
            p.unlink()
        listing = sorted(p.name for p in fen.iterdir())
        subprocess.run(["sync"], check=False)
    finally:
        subprocess.run(["hdiutil", "detach", dev], check=True)
    return {"removed": removed, "placed": placed, "fenestra_dir": listing}


def export_card(run: Path) -> dict:
    """Convert the SD overlay to raw, mount read-only, list /FENESTRA and copy small non-.wlm files."""
    overlay = run / "sd-working.qcow2"
    raw = EVIDENCE / "sd-after.raw"
    out: dict = {}
    try:
        subprocess.run([str(tv.QEMU_IMG), "convert", "-f", "qcow2", "-O", "raw", str(overlay), str(raw)], check=True)
        att = subprocess.check_output(["hdiutil", "attach", "-imagekey", "diskimage-class=CRawDiskImage",
                                       "-readonly", "-nobrowse", str(raw)], text=True)
        dev = mnt = None
        for line in att.splitlines():
            parts = line.split("\t")
            if "/dev/disk" in parts[0] and dev is None:
                dev = parts[0].strip()
            if len(parts) >= 3 and "/Volumes/" in parts[-1]:
                mnt = Path(parts[-1].strip())
        try:
            fen = mnt / "FENESTRA"
            files = {}
            dst = EVIDENCE / "card-FENESTRA"
            dst.mkdir(exist_ok=True)
            for p in sorted(fen.iterdir()) if fen.exists() else []:
                st = p.stat()
                files[p.name] = {"bytes": st.st_size, "mtime": st.st_mtime}
                if p.is_file() and not p.name.endswith(".wlm") and st.st_size < 1 << 20:
                    shutil.copyfile(p, dst / p.name)
                    data = p.read_bytes()
                    files[p.name]["head_hex"] = data[:64].hex()
                    files[p.name]["text"] = data[:512].decode("ascii", "replace")
            out["fenestra"] = files
            out["root"] = sorted(p.name for p in mnt.iterdir())
        finally:
            subprocess.run(["hdiutil", "detach", dev], check=False)
    except Exception as exc:  # noqa: BLE001
        out["error"] = repr(exc)
    finally:
        raw.unlink(missing_ok=True)
    return out


def main() -> None:
    for d in (EVIDENCE, STATE_DIR):
        if d.exists():
            shutil.rmtree(d)
    EVIDENCE.mkdir(parents=True)
    QEMU_CFG_DIR.mkdir(parents=True, exist_ok=True)
    sd_raw = QEMU_CFG_DIR / "sd-qemu.raw"
    sd_info = prepare_sd(sd_raw)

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
    from gdb_memory import Rsp
    runtime.EXPECTED = inputs
    v.EXPECTED_EG = inputs["eg"]["sha256"]
    v.OUT, v.STATE, v.CONFIG_PATH, v.START = EVIDENCE, STATE_DIR, cfg, time.monotonic()
    extra = ["gfx-skip-unmodelled=on"] + (["zf-video-primary-source=on"] if MOVIE_BOOT else [])
    orig_launch = v.Configuration.launch
    v.Configuration.launch = lambda self, s, options=(): orig_launch(self, s, (*options, *extra))

    res: dict = {"scenario": SCEN, "variant": VARIANT, "eg_sha256": inputs["eg"]["sha256"], "sd": sd_info,
                 "movie_boot": MOVIE_BOOT, "activate": ACTIVATE, "machine_extra": extra, "steps": [],
                 "crash": None, "fault": None}
    out_json = EVIDENCE / "c1_result.json"

    def save() -> None:
        out_json.write_text(json.dumps(res, indent=2, default=str) + "\n")

    run = v.launch("boot")
    proc = v.PROCESS
    res["run_dir"] = str(run)
    # QEMU trace (log backend -> qemu.log): who stops the VM (guest reset under -no-reboot = shutdown)
    res["trace_enable"] = {}
    for ev in TRACE_EVENTS:
        try:
            res["trace_enable"][ev] = v.query(run, "trace-event-set-state", {"name": ev, "enable": True})
        except Exception as exc:  # noqa: BLE001
            res["trace_enable"][ev] = repr(exc)[:120]
    try:
        res["trace_log_mask"] = v.query(run, "human-monitor-command",
                                        {"command-line": "log " + ",".join("trace:" + e for e in TRACE_EVENTS)})
    except Exception as exc:  # noqa: BLE001
        res["trace_log_mask"] = repr(exc)[:120]
    t0 = time.monotonic()
    last = {"frames": None, "t": None, "stalls": 0}
    seq = [0]

    class Crash(Exception):
        pass

    def status() -> str:
        try:
            return v.query(run, "query-status").get("status", "?")
        except Exception as exc:  # noqa: BLE001
            return f"qmp-error {exc!r}"[:120]

    def red_px(im: Image.Image) -> int:
        return sum(1 for x in range(0, 1024, 4) for y in range(0, 160, 3)
                   if (lambda p: p[0] > 215 and 70 < p[1] < 140 and 70 < p[2] < 140)(im.getpixel((x, y))))

    def step(tag: str, check: bool = True) -> Image.Image | None:
        """Panel snapshot + liveness signals; raises Crash on exit / persistent LCD freeze."""
        if proc.poll() is not None:
            res["steps"].append({"tag": tag, "t": round(time.monotonic() - t0, 1), "qemu_exit": proc.returncode})
            save()
            raise Crash(f"QEMU exited rc={proc.returncode} at {tag}")
        seq[0] += 1
        tag = f"{seq[0]:04d}-{tag}"
        v.shot(run, EVIDENCE, tag)
        js = EVIDENCE / f"{tag}.json"
        lcd = json.loads(js.read_text())["lcd"] if js.exists() else {}
        im = Image.open(EVIDENCE / f"{tag}.png").convert("RGB") if (EVIDENCE / f"{tag}.png").exists() else None
        now = time.monotonic()
        item = {"tag": tag, "t": round(now - t0, 1), "frames": lcd.get("frames"), "blank": lcd.get("blank"),
                "qmp": status(), "red_px": red_px(im) if im else None,
                "error_dialog": bool(im) and _error_dialog(im)}
        if last["frames"] is not None and lcd.get("frames") == last["frames"] and now - last["t"] > 2.5:
            last["stalls"] += 1
            item["frame_stall"] = last["stalls"]
        else:
            last["stalls"] = 0
        last["frames"], last["t"] = lcd.get("frames"), now
        res["steps"].append(item)
        save()
        if check and item["qmp"] != "running":
            raise Crash(f"QMP status {item['qmp']} at {tag}")
        if check and last["stalls"] >= 1:
            # confirm: 3 more snapshots over ~9 s
            for k in range(3):
                time.sleep(3.0)
                v.shot(run, EVIDENCE, f"{tag}-stallchk{k}")
                f = json.loads((EVIDENCE / f"{tag}-stallchk{k}.json").read_text())["lcd"].get("frames")
                res["steps"].append({"tag": f"{tag}-stallchk{k}", "t": round(time.monotonic() - t0, 1),
                                     "frames": f, "qmp": status()})
                if f != last["frames"]:
                    last["frames"], last["t"], last["stalls"] = f, time.monotonic(), 0
                    save()
                    return im
            save()
            raise Crash(f"LCD frame counter stopped at {last['frames']} ({tag})")
        if check and item["red_px"] and item["red_px"] > 150 and not res.get("panic_suspect"):
            # non-fatal: record registers once (a Fenestra panic page keeps the LCD running)
            res["panic_suspect"] = {"tag": tag, "red_px": item["red_px"],
                                    "fault": capture_fault(f"red pixels {item['red_px']} at {tag}")}
            save()
        return im

    def press(key: str, hold: float = 0.12, settle: float = 1.5) -> None:
        if proc.poll() is not None:
            raise Crash(f"QEMU exited rc={proc.returncode} before key {key}")
        v.press(run, key, hold=hold, settle=settle)

    # ---------- fault capture ----------
    def sysreg_map(rsp) -> dict:
        names = {}
        try:
            xml_files = ["target.xml"]
            seen = set()
            regnum = 0
            texts = {}
            while xml_files:
                f = xml_files.pop(0)
                if f in seen:
                    continue
                seen.add(f)
                data, off = b"", 0
                while True:
                    r = rsp.command(f"qXfer:features:read:{f}:{off:x},800")
                    if not r or r[:1] not in (b"m", b"l"):
                        break
                    data += r[1:]
                    off += len(r) - 1
                    if r[:1] == b"l":
                        break
                texts[f] = data.decode(errors="replace")
                xml_files += re.findall(r'<xi:include href="([^"]+)"', texts[f])
            # assign regnums in document order (target.xml include order)
            order = ["target.xml"] + re.findall(r'<xi:include href="([^"]+)"', texts.get("target.xml", ""))
            for f in order:
                for m in re.finditer(r"<reg ([^>]*)/?>", texts.get(f, "")):
                    attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
                    if "regnum" in attrs:
                        regnum = int(attrs["regnum"])
                    names[attrs.get("name")] = (regnum, int(attrs.get("bitsize", "64")))
                    regnum += 1
        except Exception as exc:  # noqa: BLE001
            names["_error"] = repr(exc)
        return names

    def capture_fault(reason: str) -> dict:
        fault: dict = {"reason": reason, "qmp_status": status(), "samples": []}
        if proc.poll() is not None:
            fault["qemu_exit"] = proc.returncode
            return fault
        try:   # all CPUs incl. the Cortex-M4 MCU (not in the gdbstub thread list)
            txt = v.query(run, "human-monitor-command", {"command-line": "info registers -a"})
            (EVIDENCE / "fault-info-registers.txt").write_text(str(txt))
            fault["info_registers_file"] = "fault-info-registers.txt"
        except Exception as exc:  # noqa: BLE001
            fault["info_registers_error"] = repr(exc)[:160]
        # MCU (Cortex-M4, cpu-index 4) RAM: boot-reason word 0x2003A000 and fault record 0x2003AA6C
        # (fault handlers 0x8047210/0x804A148/0x802082C/0x804B178 store the stacked frame at +0x10..+0x2C,
        # type +0x30, code +0x34, fault address +0x40, then reset via 0x8043EF0 -> NVIC_SystemReset 0x804A1D0)
        fault["mcu_ram"] = {}
        for name, addr, size in (("boot_reason_2003a000", 0x2003A000, 0x10), ("fault_rec_2003aa6c", 0x2003AA6C, 0x140),
                                 ("stack_20006a00", 0x20006A00, 0x200)):
            fn = EVIDENCE / f"mcu-{name}.bin"
            try:
                v.query(run, "memsave", {"val": addr, "size": size, "filename": str(fn), "cpu-index": 4})
                fault["mcu_ram"][name] = fn.read_bytes().hex()
            except Exception as exc:  # noqa: BLE001
                fault["mcu_ram"][name] = repr(exc)[:160]
        try:
            fault["cpus_fast"] = v.query(run, "query-cpus-fast")
        except Exception as exc:  # noqa: BLE001
            fault["cpus_fast_error"] = repr(exc)
        for sample in range(3):
            v.query(run, "human-monitor-command", {"command-line": "stop"})
            rsp = Rsp(run / "gdb.sock")
            rsp.sock.settimeout(20)
            smp: dict = {}
            try:
                if sample == 0:
                    smap = sysreg_map(rsp)
                    fault["sysreg_names_found"] = {n: smap[n][0] for n in SYSREGS if n in smap}
                    fault["sysreg_map_size"] = len(smap)
                threads, r = [], rsp.command("qfThreadInfo")
                while r and r[:1] == b"m":
                    threads += r[1:].decode().split(",")
                    r = rsp.command("qsThreadInfo")
                for tid in threads:
                    rsp.command(f"Hg{tid}")
                    raw = bytes.fromhex(rsp.command("g").decode())
                    regs = struct.unpack_from("<33Q", raw, 0)
                    cpsr = struct.unpack_from("<I", raw, 33 * 8)[0] if len(raw) >= 33 * 8 + 4 else None
                    ent = {"pc": hex(regs[32]), "sp": hex(regs[31]), "lr": hex(regs[30]),
                           "cpsr": hex(cpsr) if cpsr is not None else None,
                           "el": ((cpsr >> 2) & 3) if cpsr is not None else None,
                           "x": [hex(x) for x in regs[:31]]}
                    for n in SYSREGS:
                        if n in smap:
                            pr = rsp.command(f"p{smap[n][0]:x}")
                            if pr and not pr.startswith(b"E") and len(pr) >= 8:
                                b = bytes.fromhex(pr.decode())
                                ent[n] = hex(int.from_bytes(b[:8].ljust(8, b"\0"), "little"))
                    try:
                        ent["code_at_pc"] = rsp.read(regs[32], 16).hex()
                    except Exception as exc:  # noqa: BLE001
                        ent["code_at_pc"] = repr(exc)[:80]
                    try:
                        ent["stack_top"] = rsp.read(regs[31], 0x80).hex()
                    except Exception as exc:  # noqa: BLE001
                        ent["stack_top"] = repr(exc)[:80]
                    smp[tid] = ent
            except Exception as exc:  # noqa: BLE001
                smp["_error"] = repr(exc)
            finally:
                try:
                    rsp.detach()
                except Exception:  # noqa: BLE001
                    pass
                v.query(run, "human-monitor-command", {"command-line": "cont"})
            fault["samples"].append(smp)
            time.sleep(1.0)
        try:
            fault["grade_bytes"] = tv.read_mem_paused(v, run, GRADE, 2).hex()
        except Exception as exc:  # noqa: BLE001
            fault["grade_bytes"] = repr(exc)[:80]
        return fault

    def store() -> dict:
        try:
            return {k: struct.unpack("<I", tv.read_mem_paused(v, run, va, 4))[0] for k, va in ST.items()}
        except Exception as exc:  # noqa: BLE001
            return {"error": repr(exc)[:120]}

    # ---------- navigation (state-polled) ----------
    def in_menu(im) -> bool:
        return im is not None and im.getpixel((20, 30))[:3] == GREY

    def tab_state(im):
        """(tab index, 'col'|'list') from the menu tab column; None if not in the menu."""
        if not in_menu(im):
            return None
        for i, y in enumerate(TAB_YS):
            p = im.getpixel((20, y))[:3]
            if p != GREY:
                yellow = p[0] > 230 and p[1] > 190 and p[2] < 90
                return i, ("col" if yellow else "list")
        return None, None

    def poll(tag: str, pred, timeout: float = 6.0):
        end = time.monotonic() + timeout
        k = 0
        while True:
            im = step(f"{tag}-p{k}")
            if pred(im) or time.monotonic() > end:
                return im
            k += 1
            time.sleep(0.8)

    def ensure_menu(tag: str):
        im = step(f"{tag}-chk")
        for attempt in range(4):
            if in_menu(im):
                return im
            press("menu", hold=0.5, settle=1.0)
            im = poll(f"{tag}-open{attempt}", in_menu, 6.0)
        raise Crash(f"menu did not open ({tag})")

    def leave_menu(tag: str):
        im = step(f"{tag}-chk")
        for attempt in range(6):
            if not in_menu(im):
                return im
            st = tab_state(im)
            if st and st[1] == "list" and attempt >= 2:
                press("left", settle=1.0)
            press("menu", hold=0.5, settle=1.0)
            im = poll(f"{tag}-leave{attempt}", lambda i: not in_menu(i), 6.0)
        res.setdefault("nav_warnings", []).append(f"menu did not close ({tag})")
        return im

    def goto_tab(tag: str, idx: int):
        im = ensure_menu(tag)
        for k in range(6):                      # back out of sub-pages to the tab column
            st = tab_state(im)
            if st and st[1] == "col":
                break
            press("left", settle=1.0)
            im = step(f"{tag}-left{k}")
        for k in range(10):
            st = tab_state(im)
            if st and st[0] == idx and st[1] == "col":
                break
            press("down" if (st and st[0] is not None and st[0] < idx) else "up", settle=0.9)
            im = step(f"{tag}-tab{k}")
        st = tab_state(im)
        if not (st and st[0] == idx and st[1] == "col"):
            raise Crash(f"could not reach tab {idx} ({tag}): {st}")
        press("right", settle=1.5)
        im = poll(f"{tag}-list", lambda i: tab_state(i) == (idx, "list"), 5.0)
        for k in range(40):                     # cursor to row 0
            top = im.getpixel((1018, 92))[0] > 140 or im.getpixel((1018, 102))[0] > 140
            r0, g0, b0 = im.getpixel((900, 150))[:3]
            if top and r0 > 110 and g0 > 90 and b0 < 45:
                return im
            press("up", settle=0.6)
            im = step(f"{tag}-row0-{k:02d}")
        raise Crash(f"row 0 not reached ({tag})")

    def activate() -> None:
        goto_tab("10-setup", TAB_SETUP)          # Setup row 0 = Fenestra
        press("ok", settle=2.5)
        step("11-fenestra-menu")
        press("ok", settle=8.0)                  # Activate
        step("12-after-activate")
        time.sleep(4.0)
        step("13-after-activate-settle")

    def prores_quality_page(tag: str) -> None:
        goto_tab(f"{tag}-setup", TAB_SETUP)
        press("down", settle=1.0)                # Setup row 1 = WonderLantern
        step(f"{tag}-wl-row")
        press("ok", settle=2.5)
        step(f"{tag}-wonderlantern")
        press("ok", settle=3.0)                  # first entry = ProRes Quality
        step(f"{tag}-prores-page")
        for k in range(6):
            time.sleep(2.0)
            step(f"{tag}-prores-idle-{k}")

    def vrm_walk(tag: str) -> None:
        """Video Recording Menu: every row, file type page (row 4), frame size page (row 5); no commits."""
        goto_tab(f"{tag}-open", TAB_VIDEO)
        res.setdefault("stores", {})[f"{tag}-open"] = store()
        for k in range(1, 31):
            press("down", settle=1.0)
            step(f"{tag}-down-{k:02d}")
        goto_tab(f"{tag}-reopen", TAB_VIDEO)
        for _ in range(4):
            press("down", settle=0.9)
        step(f"{tag}-row4-filetype")
        press("ok", settle=3.0)
        step(f"{tag}-filetype-page")
        for k in range(4):
            press("down", settle=1.0)
            step(f"{tag}-filetype-cur-{k}")
        press("left", settle=2.0)                # back without commit
        step(f"{tag}-filetype-back")
        press("down", settle=1.0)
        step(f"{tag}-row5-framesize")
        press("ok", settle=3.0)
        step(f"{tag}-framesize-page")
        for k in range(7):
            press("down", settle=1.0)
            step(f"{tag}-framesize-cur-{k}")
        press("left", settle=2.0)
        step(f"{tag}-framesize-back")
        res.setdefault("stores", {})[f"{tag}-closed"] = store()

    # ---------- scenario ----------
    try:
        try:
            for idx in range(25):
                nm = f"00-ready-{idx:02d}"
                v.shot(run, EVIDENCE, nm)
                s = json.loads((EVIDENCE / f"{nm}.json").read_text())
                if not s["lcd"]["blank"] and s["lcd"]["frames"] > 0:
                    break
                time.sleep(3.5)
            time.sleep(8.0)
            step("01-booted", check=False)
            time.sleep(3.0)
            step("02-booted-liveness")
            res["grade_at_boot"] = tv.read_mem_paused(v, run, GRADE, 2).hex()
            res["stores"] = {"boot": store()}
            if MOVIE_BOOT:
                v.query(run, "qom-set", {"path": "/machine", "property": "mcu-mode-lever", "value": "pos1"})
                time.sleep(15.0)
                step("03-movie-lv")
            if ACTIVATE:
                activate()
                leave_menu("14-leave")
                res["grade_after_activate"] = tv.read_mem_paused(v, run, GRADE, 2).hex()
            if not MOVIE_BOOT:
                v.query(run, "qom-set", {"path": "/machine", "property": "mcu-mode-lever", "value": "pos1"})
                time.sleep(15.0)
                step("15-lever-movie")
            for cyc in range(3):
                vrm_walk(f"2{cyc}-vrm")                     # from LV / tab column
                leave_menu(f"2{cyc}-vrm-leave")
                time.sleep(3.0)
                step(f"2{cyc}-lv")
                if ACTIVATE and SCEN != "s4dis":
                    prores_quality_page(f"3{cyc}")
                    vrm_walk(f"4{cyc}-vrm-from-page")       # straight from the ProRes Quality page
                    leave_menu(f"4{cyc}-leave")
                    time.sleep(3.0)
                    step(f"4{cyc}-lv")
                else:   # controls: same exposure, second walk without the module page
                    vrm_walk(f"4{cyc}-vrm-2nd")
                    leave_menu(f"4{cyc}-leave")
                    time.sleep(3.0)
                    step(f"4{cyc}-lv")
            time.sleep(10.0)
            step("90-final")
            res["crash"] = None
        except Crash as exc:
            res["crash"] = str(exc)
            res["fault"] = capture_fault(str(exc))
            save()
            for k in range(6):
                time.sleep(5.0)
                try:
                    step(f"99-post-crash-{k}", check=False)
                except Crash:
                    break
        res["serial_ok"] = v.serial_status(run, "boot")
    finally:
        save()
        try:
            v.stop_qemu("boot", clean=res.get("crash") is None)
        except Exception as exc:  # noqa: BLE001
            res["stop_error"] = repr(exc)
            if proc.poll() is None:
                proc.terminate()
                proc.wait(15)
        res["card_after"] = export_card(run)
        res["qemu_log_tail"] = (run / "qemu.log").read_text(errors="replace").splitlines()[-60:] \
            if (run / "qemu.log").exists() else []
        sd_raw.unlink(missing_ok=True)
        save()
    print(json.dumps({k: res.get(k) for k in ("scenario", "crash", "serial_ok", "grade_at_boot",
                                              "grade_after_activate")}, indent=2))


def _error_dialog(im: Image.Image) -> bool:
    return sum(1 for x in range(480, 545, 3) for y in range(200, 260, 3)
               if (lambda p: p[0] > 190 and p[1] < 110 and p[2] < 110)(im.getpixel((x, y)))) > 20


if __name__ == "__main__":
    main()
