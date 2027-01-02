#!/usr/bin/env python3
"""Keyless USB SAPP flasher & 128 MiB NOR backup/validator for Nikon Zf C 3.01 (`zf-mods`).

Supports both `sappOS-zf` (`rev43 usb-shell ZF-min` / `ZF-stage3`, pure Python stdlib)
and AnyZcam `SAP1` (`sapp` CLI fallback).

Subcommands:
  probe         Read-only USB handshake, JEDEC NOR ID, and readable flash capabilities
  backup        Full 128 MiB NOR backup
  verify-backup Second full read of the camera, compared byte by byte with the backup
  flash-eg      Round 1 backup -> (optional keyless zf-mods EG build) -> bounded EG write -> Round 2 validation
  restore-stock Restore verified stock Nikon Zf C 3.01 EG with Round 1 + Round 2 validation
  stage-sappled Copy SAPPLED.BIN onto SD Slot 1 root, verify SHA-256, and clean macOS ._ sidecars
"""

from __future__ import annotations

import argparse
import binascii
from contextlib import contextmanager, nullcontext, redirect_stdout, suppress
from datetime import datetime
import errno
import glob
import hashlib
import json
import os
import plistlib
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import zlib

if sys.version_info < (3, 9):
    sys.exit("Python 3.9 or newer is needed, this is " + sys.version.split()[0])
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="backslashreplace")


def _zip_exact(a, b):
    """Python 3.9-compatible equivalent of `zip(a, b, strict=True)`."""
    a_seq = list(a)
    b_seq = list(b)
    if len(a_seq) != len(b_seq):
        raise ValueError(f"length mismatch: {len(a_seq)} != {len(b_seq)}")
    return zip(a_seq, b_seq)

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from constants import (  # noqa: E402
    EG_FULL_SIZE,
    EG_PAYLOAD_SIZE,
    EG_UNIT,
    NOR_BOOT_SIZE,
    NOR_EG_BASE,
    NOR_EG_END_ALIGNED,
    NOR_EG_UNITS_END,
    NOR_EG_UNITS_START,
    NOR_FULL_SIZE,
    NOR_SNOR_USER_BASE,
    NOR_SNOR_USER_SIZE,
    NOR_SNOR_UNITS_START,
    STOCK_EG_FULL_SHA256,
    STOCK_EG_PAYLOAD_SHA256,
    SUITE_VERSION,
)
import rev43_usb  # noqa: E402
from rev43_usb import (  # noqa: E402
    ALSO_OUTSIDE,
    BAD_BLOCK,
    BAD_FINAL_CHECK,
    BAD_OTHER_AREA,
    BAD_SETTINGS,
    BOOT_CHANGED,
    CHANGED_BACKUP,
    CHANGED_CAMERA,
    FLASH_ERROR,
    EG_REFERENCES,
    MANIFEST_FILE,
    check_eg,
    check_manifest,
    write_manifest,
    _classify_eg_slice,
    _report_eg,
    PULL_CHUNK_BYTES,
    Rev43ProtocolError,
    backup_and_validate_rev43,
    detect_rev43_shell,
    _checked_backup_nor,
    _passed_backup,
    _record_post_hashes,
    _make_unique_session_dir,
    backup_session,
    compare_with_camera,
    open_rev43_channel,
    write_verified,
    write_text,
    file_holds,
    patiently,
    LOST,
    Mismatch,
    SILENT,
    anchor_parts,
)

OP_NOR_STAT = 0x31
OP_NOR_HASH = 0x33
OP_NOR_PULL = 0x34
OP_NOR_PUSH = 0x3A
# The bundled SAPP, built with --dev-extract. Upstream's normal release cannot read or
# write single blocks, so another file must never reach the card unnoticed.
SAPPLED_SHA256 = "f5e90f13be9b2013ad640a120ca506704381459377ed7a6ce532a9742629d2f5"
WRONG_SAPP = (
    "The SAPP on this card cannot read and write single blocks. Copy SAPPLED.BIN from this app "
    "to the card, start SAPP again and repeat this step."
)
# A backup folder or card that was removed, or that the system refuses.
UNREACHABLE = (errno.ENOENT, errno.EPERM, errno.EACCES, errno.EIO)
# The same on Windows, where Python has no own number for it: drive or network folder gone, card changed, device error.
UNREACHABLE_WINDOWS = (55, 64, 433, 1006, 1110, 1112, 1117, 1167)
NO_FOLDER = "The app cannot reach the backup folder. Connect its drive or choose another folder, then repeat this step."
NO_CARD = "The app cannot read this card. Insert it again and choose it again, then repeat this step."
NIKON_PACKAGE_SIZE = 107_820_261  # Z_f_0301.bin, encrypted, SD card route only


def _unreachable(exc: BaseException) -> bool:
    return isinstance(exc, OSError) and (
        exc.errno in UNREACHABLE or getattr(exc, "winerror", None) in UNREACHABLE_WINDOWS
    )


def sha256_bytes(data: bytes | memoryview) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _windows_sapp_ports(winreg) -> set[str]:
    """COM ports of the connected devices with SAPP's own USB identity (1209:0001).

    The serial driver lists only what is connected now. `Enum\\USB` also remembers earlier devices, and
    Windows may have given their COM numbers to something else since.
    """
    ports = set()
    system = r"SYSTEM\CurrentControlSet"

    def value(path, name):
        with suppress(OSError, KeyError), winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            return winreg.QueryValueEx(key, name)[0]
        return None

    connected = rf"{system}\Services\usbser\Enum"
    for i in range(value(connected, "Count") or 0):
        device = str(value(connected, str(i)) or "")
        if device.upper().rpartition("\\")[0] in (r"USB\VID_1209&PID_0001", r"USB\VID_1209&PID_0001&MI_00"):
            port = value(rf"{system}\Enum\{device}\Device Parameters", "PortName")
            if port:
                ports.add(str(port).upper())
    return ports


def _windows_serial_ports() -> list[str]:
    """Enumerate active Windows COM ports using only the Python standard library (`winreg`).

    Only SAPP's own port counts, never a Bluetooth port or another serial device.
    """
    try:
        import winreg  # type: ignore[import-not-found]
    except ImportError:
        return []
    usbser_ports: list[str] = []
    other_ports: list[str] = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
            idx = 0
            while True:
                try:
                    dev_name, val, _ = winreg.EnumValue(key, idx)
                    idx += 1
                except OSError:
                    break
                if not (isinstance(val, str) and val.upper().startswith("COM")):
                    continue
                dev_upper = str(dev_name).upper()
                if "BTHMODEM" in dev_upper or "\\BTH" in dev_upper or "BLUETOOTH" in dev_upper:
                    continue
                if "USBSER" in dev_upper:
                    usbser_ports.append(val)
                else:
                    other_ports.append(val)
    except OSError:
        return []
    present = usbser_ports + other_ports
    # Opening another device's port could reset that device.
    camera = _windows_sapp_ports(winreg)
    ports = [p for p in present if p.upper() in camera]
    return sorted(set(ports), key=lambda p: (int(p[3:]) if p[3:].isdigit() else 9999, p))


def _mac_sapp_ports(sure: bool = False) -> list[str]:
    """The serial ports of SAPP (USB identity 1209:0001). Other USB serial devices are left alone.

    If the system does not tell the identity: all ports, or none if the caller must be `sure`.
    """
    present = sorted(glob.glob("/dev/cu.usbmodem*"))
    if not present:
        return []
    try:
        listing = subprocess.run(
            ["/usr/sbin/ioreg", "-a", "-r", "-l", "-c", "IOUSBHostDevice"], capture_output=True, timeout=10, check=True
        ).stdout
        devices = plistlib.loads(listing) if listing.strip() else []
    except (OSError, subprocess.SubprocessError, plistlib.InvalidFileException, ValueError):
        return [] if sure else present
    found = set()

    def walk(node: dict, camera: bool) -> None:
        if "idVendor" in node:
            camera = (node["idVendor"], node.get("idProduct")) == (0x1209, 0x0001)
        if camera and "IOCalloutDevice" in node:
            found.add(node["IOCalloutDevice"])
        for child in node.get("IORegistryEntryChildren", []):
            walk(child, camera)

    for device in devices:
        walk(device, False)
    return [port for port in present if port in found]


def _sapp_ports(sure: bool = False) -> list[str]:
    """The ports of the cameras that run SAPP now."""
    if sys.platform == "win32":
        return _windows_serial_ports()
    return _mac_sapp_ports(sure) if sys.platform == "darwin" else []


def _port_present(tty: str) -> bool:
    if sys.platform == "win32":
        return tty.upper() in (p.upper() for p in _windows_serial_ports())
    return os.path.exists(tty)


def _windows_subprocess_kwargs() -> dict:
    """No console window on Windows, and a reader that is never late.

    Windows throws received USB data away if a program fetches it too late. On one busy processor
    core 7 of 12 reads lost some bytes. With this priority none of 12 did.
    """
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.HIGH_PRIORITY_CLASS}
    return {}


# Windows can reserve ranges of TCP ports, for example for Hyper-V. A named lock cannot be reserved.
CAMERA_LOCK = "Global\\ZfFirmwareStudioCamera" if sys.platform == "win32" else ("127.0.0.1", 28917)
IN_USE = (
    "Another copy of this app, or a write that still runs in the background, is using the camera. "
    "Wait until it is done, then try again."
)


@contextmanager
def _only_one_job():
    """One job at a time may talk to the camera, also when a write goes on after the app was closed.

    The system frees the lock when the process ends. No file is written.
    """
    if sys.platform == "win32":
        import ctypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.restype = ctypes.c_void_p
        # Its existence is the lock. Nobody waits for it.
        handle = kernel.CreateMutexW(None, False, CAMERA_LOCK)
        error = ctypes.get_last_error()
        try:
            # 183: it exists already. 5: it belongs to another user of this computer.
            if error in (183, 5):
                raise RuntimeError(IN_USE)
            if not handle:
                print(f"[LOCK] Not available on this computer: error {error}", flush=True)
            yield
        finally:
            if handle:
                kernel.CloseHandle(ctypes.c_void_p(handle))
        return
    # Nothing listens on this local address.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as lock:
        try:
            lock.bind(CAMERA_LOCK)
        except OSError as exc:
            if exc.errno in (errno.EADDRINUSE, errno.EACCES):
                raise RuntimeError(IN_USE) from exc
            print(f"[LOCK] Not available on this computer: {exc}", flush=True)
        yield


@contextmanager
def _keep_system_awake():
    """Stop the computer from sleeping during a camera transfer. Best effort on every system."""
    set_state = None
    keeper = None
    try:
        if sys.platform == "win32":
            import ctypes
            set_state = ctypes.windll.kernel32.SetThreadExecutionState
            set_state(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
        elif sys.platform == "darwin":
            # -w ends caffeinate with this process, also after a crash.
            keeper = subprocess.Popen(
                ["/usr/bin/caffeinate", "-i", "-s", "-w", str(os.getpid())],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
    except Exception:
        set_state = None
    try:
        yield
    finally:
        if set_state is not None:
            try:
                set_state(0x80000000)  # ES_CONTINUOUS
            except Exception:
                pass
        if keeper is not None:
            keeper.terminate()
            keeper.wait()


class _DetachedOutput:
    """Keep a camera job running if the app that reads its output goes away.

    Without this, the first print after the app closes would stop a half-finished write.
    """
    def __init__(self, stream):
        self._stream = stream
        self._lost = False

    def write(self, text):
        if not self._lost:
            try:
                return self._stream.write(text)
            except (OSError, ValueError):
                self._lost = True
        return len(text)

    def flush(self):
        if not self._lost:
            try:
                self._stream.flush()
            except (OSError, ValueError):
                self._lost = True

    def __getattr__(self, name):
        return getattr(self._stream, name)


class BootChanged(RuntimeError):
    """The one case in which the camera must stay switched on."""


# The app's note of an unconfirmed write, and its line for this case. Both as in app.rs.
WRITE_NOTE = "WRITE-NOT-CONFIRMED.txt"
BOOT_NOTE = "The bootloader has changed. Do not switch the camera off.\n"


def _note_boot_changed(folder: Path) -> None:
    """Tell an app that is opened later. Only the app makes the note, and no error here may hide the alarm."""
    with suppress(Exception):
        with patiently(lambda: (folder.expanduser() / WRITE_NOTE).open("r+b")) as note:
            text = note.read()
            if BOOT_NOTE.strip().encode() not in (line.strip() for line in text.splitlines()):
                note.write((b"" if text.endswith(b"\n") or not text else b"\n") + BOOT_NOTE.encode())
                note.flush()
                os.fsync(note.fileno())


# An erased bootloader looks the same, so this never advises a restart.
BLANK = (
    "The camera flash reads back blank. Leave the camera switched on. Check the cable and the connection, "
    "then check again."
)
ADVANCED = "the advanced recovery with both files again, the firmware and the settings"


def _difference_text(exc: Mismatch, settings: bool = False) -> str:
    """The widest area that differs decides. Only the firmware alone is worth another check."""
    parts = set(exc.parts)
    if settings or "snor" in parts:
        return f"{BAD_SETTINGS}\n{ALSO_OUTSIDE}" if parts - {"eg", "snor"} else BAD_SETTINGS
    return BAD_FINAL_CHECK if parts == {"eg"} else BAD_OTHER_AREA


def _refuse_difference(parts: dict[str, str], expected: dict[str, str]) -> None:
    """A changed bootloader comes before everything else."""
    differs = [name for name in expected if parts[name] != expected[name]]
    if "boot" in differs:
        raise BootChanged(BOOT_CHANGED)
    if differs:
        raise Mismatch(f"NOR readback mismatch: {', '.join(differs)}", differs)


class _WriteGuard:
    """Turn any failure during a camera write into a message that says what state the camera is in."""
    entered = False  # an error before the first guard cannot have changed the camera

    def __init__(self, settings=False):
        self.settings = settings  # the write also holds SNOR
        self.started = False  # a unit may have been erased
        self.finished = False  # every unit was written, only the final check is left

    def __enter__(self):
        _WriteGuard.entered = True
        return self

    def __exit__(self, kind, exc, _trace):
        if not isinstance(exc, Exception) or isinstance(exc, BootChanged):
            return False
        # A write without any block to write can still fail its final check.
        if not (self.started or self.finished):
            if isinstance(exc, OSError):
                raise RuntimeError(f"{exc}\nNothing was written to the camera.") from exc
            exc.args = (f"{exc}\nNothing was written to the camera.",)
            return False
        what, recovery = "firmware", "Recovery with a backup or a stock EG"
        if self.settings:
            what = "firmware or settings"
            recovery = ADVANCED
        if self.finished and isinstance(exc, Mismatch):
            text, then = _difference_text(exc, self.settings), f"Use {recovery}."
            if text == BAD_FINAL_CHECK:
                then = f"Run Preflight again once, it only reads. If it still finds a difference, use {recovery}."
            elif text.startswith(BAD_SETTINGS):
                then = f"Use {ADVANCED}."
            raise RuntimeError(
                f"{text}\n{exc}\nThe camera does not equal the target. Leave it on in SAPP. {then}"
            ) from exc
        if self.finished:
            then = f"use {recovery}" if self.settings else "run Preflight again to compare it with the target"
            state = (
                "All units were written, but the final check could not be completed. Do not start the camera "
                f"normally yet. Leave it on in SAPP and {then}."
            )
        else:
            camera = "The first camera" if type(exc) is AnotherCamera else "The camera"
            state = (
                f"{camera} now holds a mix of old and new {what}. Do not start it normally. Leave it on in SAPP. "
                "While the green lamp shows 5 blinks, wait and do not touch the battery. "
                f"Then use {recovery}. Start SAPP again only if the camera is off, if the lamp repeats one long "
                "and many short blinks, or if USB does not answer."
            )
        raise RuntimeError(f"{exc}\n{state}") from exc


def find_tty(explicit: str | None = None) -> str:
    if explicit:
        s = explicit.strip()
        if sys.platform == "win32" and s.startswith("\\\\.\\"):
            s = s[4:]
        return s.upper() if (sys.platform == "win32" and re.fullmatch(r"COM[1-9][0-9]*", s, re.IGNORECASE)) else s
    env = os.environ.get("SAPP_TTY")
    if env:
        s = env.strip()
        if sys.platform == "win32" and s.startswith("\\\\.\\"):
            s = s[4:]
        return s.upper() if (sys.platform == "win32" and re.fullmatch(r"COM[1-9][0-9]*", s, re.IGNORECASE)) else s
    if sys.platform == "darwin":
        candidates = _mac_sapp_ports()
        hint = "/dev/cu.usbmodem*"
    elif sys.platform == "win32":
        candidates = _windows_serial_ports()
        hint = "COM*"
    else:
        candidates = sorted(glob.glob("/dev/serial/by-id/usb-1209_0001*"))
        if not candidates:
            candidates = sorted(glob.glob("/dev/ttyACM*"))
        hint = "/dev/serial/by-id/usb-1209_0001* or /dev/ttyACM*"
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise RuntimeError(
            f"No Nikon Zf SAPP USB device found ({hint}). "
            "Put SAPPLED.BIN on SD Slot 1, power on camera while holding i + Delete + OK, "
            "connect USB-C, or pass --tty PATH."
        )
    raise RuntimeError("Multiple USB serial devices found; pass --tty PATH: " + ", ".join(candidates))


def _expand_path(p: Path | None) -> Path | None:
    return p.expanduser() if p is not None else None


def _bundled_file(name: str) -> Path:
    """A file beside this script. A clone of the repository keeps the large ones only once, in the app folder."""
    beside = SCRIPT_DIR / name
    shared = SCRIPT_DIR.parent.parent / "app" / "embedded" / "sapp" / name
    return shared if not beside.is_file() and shared.is_file() else beside


def find_sapp_binary(explicit: Path | None = None) -> Path | None:
    if explicit is not None:
        exp = explicit.expanduser()
        return exp if exp.is_file() else None
    env = os.environ.get("SAPP_BIN")
    if env:
        exp = Path(env).expanduser()
        if exp.is_file():
            return exp
    name = "sapp.exe" if sys.platform == "win32" else "sapp"
    # The repository holds this tool for Windows and Mac only.
    bundled = _bundled_file(name) if sys.platform in ("win32", "darwin") else SCRIPT_DIR / name
    if bundled.is_file():
        return bundled
    on_path = shutil.which("sapp")
    return Path(on_path) if on_path else None


def _progress(phase, done=0, total=0, detail="waiting"):
    pct = 100 * done / total if total else 0
    print(f"[PROGRESS phase={phase} done={done} total={total} pct={pct:.2f} detail={detail}]",
          file=sys.stderr, flush=True)


def _report_counts(phase, line, *, base_bytes=0, total_bytes=0):
    stripped = line.strip()
    if not stripped:
        return
    # 1. Parse AnyZcam SAP1 NDJSON progress objects emitted on stderr every ~1s:
    #    {"t":"progress","id":1,"op":"push","src":"host","host_bytes":34144256,"announced":79144343,"ms":100250}
    #    {"t":"progress","id":2,"op":"flash eg","src":"state","done":14,"total":1208,"step_done":57088,"step_total":65536,"stage":"flash","pct":1,"msg":"flashing progress: 1%"}
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            obj = None
        if isinstance(obj, dict) and obj.get("t") == "progress":
            op = str(obj.get("op") or "").lower()
            stage = str(obj.get("stage") or "").lower()
            host_bytes = obj.get("host_bytes")
            announced = obj.get("announced")
            if isinstance(host_bytes, (int, float)) and isinstance(announced, (int, float)) and announced > 0:
                done_b = int(host_bytes)
                tot_b = int(announced)
                if total_bytes > 0:
                    _progress(phase, min(base_bytes + done_b, total_bytes), total_bytes, "bytes")
                    return
                _progress(phase, min(done_b, tot_b), tot_b, "bytes")
                return
            # In `flash eg`, pre-flash input verify and post-flash purge share `op == "flash eg"`;
            # keep NOR write progress steady while letting the GUI read the stage/msg line.
            if phase == "write" and stage in ("verify", "purge"):
                return
            # Overall unit count (`done` / `total`, e.g. 14 / 1208) takes precedence over per-unit
            # sub-step counters (`step_done` / `step_total`, e.g. 57088 / 65536 inside one 64 KiB unit).
            done_val = obj.get("done")
            total_val = obj.get("total")
            if isinstance(done_val, (int, float)) and isinstance(total_val, (int, float)) and total_val > 0:
                detail = "flash_units" if phase == "write" else "units"
                _progress(phase, min(int(done_val), int(total_val)), int(total_val), detail)
                return
            pct_val = obj.get("pct")
            if isinstance(pct_val, (int, float)) and 0 <= pct_val <= 100:
                detail = "flash_percent" if phase == "write" else "percent"
                _progress(phase, round(float(pct_val) * 100), 10000, detail)
                return
            step_done = obj.get("step_done")
            step_total = obj.get("step_total")
            if isinstance(step_done, (int, float)) and isinstance(step_total, (int, float)) and step_total > 0:
                detail = "flash_units" if phase == "write" else "units"
                _progress(phase, min(int(step_done), int(step_total)), int(step_total), detail)
                return
            text_field = obj.get("msg") or obj.get("text")
            if isinstance(text_field, str) and text_field:
                stripped = text_field
            else:
                return

    if stripped.startswith("[PROGRESS "):
        # Already a formatted progress marker from a child tool (e.g. zf-repacker build-eg)
        return
    if not ("/" in stripped or "%" in stripped):
        return
    pair = re.search(r"(?<![\d.])(\d{1,18})\s*/\s*(\d{1,18})(?![\d.])", stripped)
    percent = re.search(r"(?<![\d.])(\d{1,3}(?:\.\d{1,6})?)\s*%", stripped)
    if percent and "flashing progress" in stripped.lower() and float(percent[1]) <= 100:
        _progress("write", round(float(percent[1]) * 100), 10000, "flash_percent")
    elif pair:
        done, total = map(int, pair.groups())
        if 0 <= done <= total and total:
            unit = "chunks" if "chunk" in stripped.lower() else "bytes" if "byte" in stripped.lower() else "units"
            _progress(phase, done, total, unit)
    elif percent and float(percent[1]) <= 100:
        detail = "flash_percent" if (phase == "write" and "flash" in stripped.lower()) else "percent"
        _progress(phase, round(float(percent[1]) * 100), 10000, detail)


class _ChunkOutput:
    """Tee the existing reader's chunk prints without changing its I/O."""
    def __init__(self, phase):
        self.phase = phase
        self.stream = sys.stdout

    def write(self, text):
        result = self.stream.write(text)
        if "chunk " in text:
            _report_counts(self.phase, text)
        return result

    def flush(self):
        self.stream.flush()


@contextmanager
def _reading(phase):
    """Report a read of the whole flash, by the MiB and by the chunk."""
    rev43_usb.on_read = lambda done: _progress(phase, done, NOR_FULL_SIZE, "bytes")
    try:
        with redirect_stdout(_ChunkOutput(phase)):
            yield
    finally:
        rev43_usb.on_read = None


def _capture_progress(cmd, phase, *, base_bytes=0, total_bytes=0, emit_bounds=True):
    """Stream live child diagnostics & progress while keeping stdout clean for JSON parsing."""
    if emit_bounds:
        _progress(phase)

    def handle_line(raw_bytes, forward_stderr=False):
        line = raw_bytes.decode(errors="replace").strip()
        if not line:
            return
        if forward_stderr:
            print(line, file=sys.stderr, flush=True)
        _report_counts(phase, line, base_bytes=base_bytes, total_bytes=total_bytes)

    def drain(pipe, capture, forward_stderr=False):
        pending = b""
        while data := pipe.read1(4096):
            capture.extend(data)
            records = re.split(rb"[\r\n]", pending + data)
            pending = records.pop()
            for record in records:
                handle_line(record, forward_stderr=forward_stderr)
        handle_line(pending, forward_stderr=forward_stderr)

    def drain_errors():
        try:
            drain(child.stderr, stderr, True)
        except (OSError, ValueError):
            # The app that reads our output is gone. A full pipe would hold the USB tool, and this helper, forever.
            while child.stderr.read1(4096):
                pass

    stdout, stderr = bytearray(), bytearray()
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **_windows_subprocess_kwargs()) as child:
        reader = threading.Thread(target=drain_errors)
        reader.start()
        drain(child.stdout, stdout, False)
        reader.join()
        code = child.wait()
    if code == 0 and emit_bounds:
        _progress(phase, 1, 1, "complete")

    def text(data):
        return data.decode(errors="replace").replace("\r\n", "\n").replace("\r", "\n")

    return subprocess.CompletedProcess(cmd, code, text(stdout), text(stderr))


PORT_BUSY = (
    "Another program, or a write that still runs in the background, is using the camera's USB port. "
    "Leave the camera on, wait a minute and check the connection again. As long as this message comes back, keep "
    "waiting. Never stop or close a copy of this app that may still be writing."
)
PC_BUSY = (
    "The computer was too busy to receive all data from the camera. Leave the camera on. "
    "Close other programs, but no copy of this app. Then let the app read again."
)
USB_TRIES = 3
# On a busy computer about half of the 16 MiB reads lost some bytes. The camera is fine then.
READ_TRIES = 8
# A read that loses data this often is repeated in quarters, down to 1 MiB. Those need less time without a pause.
LOSSES_PER_SIZE, SMALLEST_READ = 3, 1 << 20
# Repeating these is harmless: they change nothing.
REPEATABLE = {"hello", "info", "history", "status", "nor-stat", "nor-hash", "nor-pull"}


class LinkLost(RuntimeError):
    """The USB transfer broke off, or a local file was in use. The camera may still have finished the command."""


class DataLost(LinkLost):
    """The camera sent everything, but the computer did not receive all of it."""


class CameraSilent(LinkLost):
    """The camera did not answer the greeting or its port was busy, so no command was sent."""


class FolderError(RuntimeError):
    """`sapp` cannot use a file of the backup folder: a block file, an output file or its lock file."""
    sent = lock = False  # a command reached the camera; the lock file failed


class FileInUse(LinkLost, FolderError):
    """It cannot open or rename the file. A virus scanner causes this too, and that passes."""


class FileLost(LinkLost):
    """A block file failed after a command was sent. It is checked like a dropout, but no cable moved."""


def _file_error(detail: str, stdout: str, text: str) -> RuntimeError:
    """Exit 2 of `sapp`. Windows refuses to open or rename a file for a moment while a virus scanner reads it."""
    passes = '"local_file"' in detail or '"publishing ' in detail
    if not (passes or '"local_io"' in detail):
        return RuntimeError(text)
    error = (FileInUse if passes else FolderError)(text)
    error.sent = '"sent":false' not in detail or '"result"' in stdout
    error.lock = '"msg":"lock ' in detail
    return error


class _Folder:
    """The backup folder during a write. Once it cannot be reached, the write goes on without any file."""
    writing = lost = False
    # Taken from the backup before the first write, and the port that the camera is on.
    units, after_write, boot_crc, tty = [], [], "", ""
    # The settings area as the camera holds it, kept up to date block by block. `blank`: it was empty.
    settings, blank = bytearray(), False


def _lose_folder() -> None:
    if not _Folder.lost:
        _Folder.lost = True
        print("[FOLDER] The backup folder cannot be reached. The write goes on without it.", flush=True)


def _lock_outside_folder() -> list[str]:
    """`sapp --lock` with an existing file. `sapp` locks it and does not change it.

    Its own lock file is in the temporary folder, which the app puts inside the backup folder.
    """
    # Windows refuses other readers of the locked byte, so it gets a file that no write reads.
    name = str(_bundled_file("SAPPLED.BIN"))
    try:
        os.close(os.open(name, os.O_RDWR))
    except OSError as exc:
        if sys.platform == "win32":
            # `sapp` cannot lock a write-protected file here. Rather than stop a write half-way, it gets the
            # user's temporary folder for its own lock file, which is empty and deletes itself.
            temp = Path(os.environ.get("LOCALAPPDATA", "")) / "Temp"
            if temp.is_absolute() and temp.is_dir():
                os.environ["TMP"] = os.environ["TEMP"] = str(temp)
                return []
        elif not isinstance(exc, PermissionError):  # `sapp` locks a write-protected file read-only
            name = "/etc/hosts"  # for example on a read-only disk image
    return ["--lock", name]


def _past_the_lock(attempt):
    """`sapp` takes its lock before it sends anything. If the folder cannot hold it, repeat without the folder."""
    def run(*args, **kwargs):
        try:
            return attempt(*args, **kwargs)
        except FolderError as exc:
            if not (exc.lock and _Folder.writing and not _Folder.lost):
                raise
            _lose_folder()
            return attempt(*args, **kwargs)
    return run


def _sapp_error(cmd: list[str], code: int, stdout: str, stderr: str) -> RuntimeError:
    # The reason is in the result on stdout, or on stderr if no command was sent.
    detail = "\n".join(filter(None, (stdout.strip(), stderr.strip())))
    shown = " ".join(cmd)
    shown = shown if len(shown) < 400 else shown[:400] + " ..."
    # A result on stdout means that the command was sent, whatever the reconnect after it says.
    if '"sent":false' in detail and '"result"' not in stdout:
        for sign, text in (('"no_hello"', SILENT), ('"error":"busy"', PORT_BUSY)):
            if sign in detail:
                print(f"sapp (exit {code}): {shown}\n{detail}", file=sys.stderr, flush=True)
                return CameraSilent(text)
    text = f"sapp failed (exit {code}): {shown}\n{detail}"
    if code == 3 and '"short_stream"' in detail:
        return DataLost(f"{PC_BUSY}\n{text}")
    # The tool ends with 3 for a lost link and 4 for a timeout.
    if code in (3, 4):
        return LinkLost(f"{LOST}\n{text}")
    if code == 2:
        return _file_error(detail, stdout, text)
    return RuntimeError(text)


def _with_retry(attempt_once, commands: list[list[str]], tty: str, read_tries: int = READ_TRIES):
    """Repeat after a USB dropout, but only what the camera never received or what is harmless.

    A write is never repeated here. The cable may be in another camera by then, see `_refuse_another_camera`.
    """
    harmless = all(command[0] in REPEATABLE for command in commands)
    writes = any(command[0] == "nor-push" for command in commands)
    # Only a full read waits for the cable. It writes nothing, and its result is compared later.
    waits = all(command[0] == "nor-pull" for command in commands) and _port_present(tty)
    tried = losses = 0
    while True:
        try:
            return attempt_once()
        except LinkLost as exc:
            if isinstance(exc, DataLost):
                losses += 1
            else:
                tried += 1
            if tried == USB_TRIES or losses == read_tries or writes or not (harmless or isinstance(exc, CameraSilent)):
                raise
            print("[USB] The transfer broke off. Trying again...", flush=True)
            time.sleep(2)
            if waits:
                _wait_for_port(tty)


def _sapp_command(sapp: Path, tty: str) -> list[str]:
    # A lost transfer shows after seconds.
    lock = _lock_outside_folder() if _Folder.lost else []
    return [str(sapp), "--tty", tty, *lock, "--progress-interval", "0.2", "--idle-timeout", "20s"]


def run_sapp_chain(
    sapp: Path, tty: str, commands: list[list[str]], on_result=None, stdin: bytes | None = None
) -> list[dict]:
    """Run several commands over one connection. The camera stops at the first one that fails.

    `on_result(index, result)` runs after every command. An error it raises is reported once the
    commands already sent are finished, because a write must never be cut off.
    `stdin` holds the bytes for the one command with `--in -`.
    """
    @_past_the_lock
    def once():
        cmd = _sapp_command(sapp, tty)
        for index, command in enumerate(commands):
            cmd += [*(["+"] if index else []), *command]
        results, problems, errors = [], [], []
        with subprocess.Popen(
            cmd, stdin=None if stdin is None else subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            encoding="utf-8", errors="replace", **_windows_subprocess_kwargs(),
        ) as child:
            reader = threading.Thread(target=lambda: errors.append(child.stderr.read()))
            reader.start()
            if stdin is not None:
                # `sapp` reads all of it before it opens the port. If it ended early, its result says why.
                with suppress(OSError):
                    child.stdin.buffer.write(stdin)
                with suppress(OSError):
                    child.stdin.close()
            for line in child.stdout:
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict) or "result" not in obj:
                    continue
                results.append(obj)
                if on_result is not None and not problems and not obj.get("exit"):
                    try:
                        on_result(len(results) - 1, obj)
                    except Exception as exc:
                        problems.append(exc)
            reader.join()
            code = child.wait()
        if problems:
            raise problems[0]
        if code or len(results) != len(commands):
            error = _sapp_error(cmd, code, json.dumps(results[-1]) if results else "", "".join(errors))
            # After a result, something was sent: this is no longer "nothing was sent".
            raise LinkLost(str(error)) if results and isinstance(error, CameraSilent) else error
        return results

    return _with_retry(once, commands, tty)


def run_sapp(sapp: Path, tty: str, args: list[str], *, read_tries: int = READ_TRIES, **options) -> dict:
    return _with_retry(lambda: _run_sapp_once(sapp, tty, args, **options), [args], tty, read_tries)


def _pull_range(sapp: Path, tty: str, off: int, size: int, out: Path, phase: str) -> tuple[bytes, bool]:
    """One range of the flash through the file `out`, and whether the tool named a checksum for it."""
    divisible = size > SMALLEST_READ
    try:
        response = run_sapp(
            sapp,
            tty,
            ["nor-pull", f"0x{off:x}", f"0x{size:x}", "--out", str(out), "--force"],
            report_progress=False,
            progress_phase=phase,
            base_bytes=off,
            total_bytes=NOR_FULL_SIZE,
            emit_bounds=False,
            read_tries=LOSSES_PER_SIZE if divisible else READ_TRIES,
        )
    except DataLost:
        if not divisible:
            raise
        size //= 4
        print(f"[USB] The computer is busy. Reading this part in pieces of {size >> 20} MiB...", flush=True)
        parts = [_pull_range(sapp, tty, off + i * size, size, out, phase) for i in range(4)]
        return b"".join(data for data, _ in parts), all(checked for _, checked in parts)
    data = patiently(out.read_bytes)
    where = f"0x{off:x}..0x{off + size:x}"
    if len(data) != size:
        raise RuntimeError(f"Read of {where}: expected {size} bytes, got {len(data)}")
    stream = (response or {}).get("stream") or {}
    checked = stream.get("crc32") is not None
    if checked and _parse_sapp_crc32(stream) != f"{zlib.crc32(data) & 0xFFFFFFFF:08x}":
        raise RuntimeError(f"Read of {where}: transport CRC differs from disk")
    if stream.get("bytes", size) != size:
        raise RuntimeError(f"Read of {where}: transport size differs from disk")
    return data, checked


@_past_the_lock
def _run_sapp_once(
    sapp: Path,
    tty: str,
    args: list[str],
    *,
    report_progress: bool = True,
    progress_phase: str | None = None,
    base_bytes: int = 0,
    total_bytes: int = 0,
    emit_bounds: bool = True,
) -> dict:
    cmd = [*_sapp_command(sapp, tty), *args]
    if progress_phase is not None:
        proc = _capture_progress(
            cmd,
            progress_phase,
            base_bytes=base_bytes,
            total_bytes=total_bytes,
            emit_bounds=emit_bounds,
        )
    elif report_progress and args[0] == "nor-pull":
        proc = _capture_progress(cmd, "backup" if args[1] == "0" else "verify")
    else:
        proc = subprocess.run(
            cmd, capture_output=True, encoding="utf-8", errors="replace", **_windows_subprocess_kwargs()
        )
    parsed: dict | None = None
    for line in proc.stdout.splitlines():
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and ("result" in obj or "exit" in obj or "data" in obj):
            parsed = obj
    if proc.returncode != 0:
        raise _sapp_error(cmd, proc.returncode, proc.stdout, proc.stderr)
    return parsed or {"text": proc.stdout}


def _parse_sapp_crc32(resp: dict) -> str:
    data = resp.get("data") if isinstance(resp.get("data"), dict) else resp
    val = data.get("crc32") if isinstance(data, dict) else None
    if val is None:
        m = re.search(r"crc32[=:]\s*(?:0x)?([0-9a-fA-F]{8})", json.dumps(resp))
        if m:
            return m.group(1).lower()
        raise RuntimeError(f"Could not parse crc32 from sapp nor-hash output: {resp!r}")
    if isinstance(val, int):
        return f"{val & 0xFFFFFFFF:08x}"
    s = str(val).strip()
    return f"{int(s, 16 if not s.lower().startswith('0x') else 0) & 0xFFFFFFFF:08x}"


def _sap1_nor_hash(sapp: Path, tty: str, offset: int, length: int) -> str:
    resp = run_sapp(sapp, tty, ["nor-hash", f"0x{offset:x}", f"0x{length:x}"], report_progress=False)
    return _parse_sapp_crc32(resp)


def _sap1_check_nor_ready(sapp: Path, tty: str, status: dict, when: str) -> None:
    """Stop if the camera reports an earlier failed flash operation (`poisoned=1`)."""
    _Folder.tty = tty
    if not status.get("supports_nor_stat"):
        return
    text = json.dumps(run_sapp(sapp, tty, ["nor-stat"], report_progress=False))
    found = re.search(r'poisoned\W{1,4}(\d+|true|false)', text)
    if found is None:
        raise RuntimeError(f"Could not read the camera flash status {when}.")
    if found[1] not in ("0", "false"):
        raise RuntimeError(f"{FLASH_ERROR}\npoisoned=1 {when}: {text[:300]}")


def _run_sap1_hw_anchor_checks(sapp_bin: Path, tty: str, raw: bytes, label: str) -> list[dict]:
    """Cross-check boundary 64 KiB NOR units on disk against independent camera hardware `nor-hash`."""
    anchors = [
        ("boot_unit_0", 0),
        ("boot_unit_21", NOR_EG_UNITS_START - 1),
        ("eg_unit_22", NOR_EG_UNITS_START),
        ("eg_unit_1229", NOR_EG_UNITS_END - 1),
        ("upper_unit_1230", NOR_EG_UNITS_END),
        ("snor_user_unit_1432", NOR_SNOR_USER_BASE // EG_UNIT),
    ]
    checks = []
    answers = run_sapp_chain(
        sapp_bin, tty, [["nor-hash", f"0x{unit * EG_UNIT:x}", f"0x{EG_UNIT:x}"] for _, unit in anchors]
    )
    for (name, unit_idx), answer in _zip_exact(anchors, answers):
        off = unit_idx * EG_UNIT
        disk_crc = f"{zlib.crc32(memoryview(raw)[off : off + EG_UNIT]) & 0xFFFFFFFF:08x}"
        hw_crc = _parse_sapp_crc32(answer)
        if disk_crc != hw_crc:
            raise Mismatch(
                f"{label}: SAP1 HW anchor mismatch on {name} (0x{off:08x}): disk={disk_crc} != hw={hw_crc}",
                anchor_parts(name),
            )
        checks.append({"name": name, "unit": unit_idx, "offset": f"0x{off:08x}", "crc32": hw_crc, "match": True})
    return checks


def _pull_full_nor_sap1(sapp_bin: Path, tty: str, out_path: Path, phase: str, label: str) -> tuple[bytes, dict]:
    """Pull full 128 MiB NOR on SAP1 in 8 x 16 MiB chunks, recording per-chunk CRC-32 and SHA-256."""
    total_chunks = NOR_FULL_SIZE // PULL_CHUNK_BYTES
    _progress(phase, 0, total_chunks, "chunks")
    part_path = out_path.with_name("." + out_path.name + ".part")
    chunk_tmp = out_path.with_name("." + out_path.name + ".chunk.tmp")
    chunks_meta = []
    try:
        with part_path.open("wb") as dst:
            for idx in range(1, total_chunks + 1):
                off = (idx - 1) * PULL_CHUNK_BYTES
                patiently(lambda: chunk_tmp.unlink(missing_ok=True))
                data, checked = _pull_range(sapp_bin, tty, off, PULL_CHUNK_BYTES, chunk_tmp, phase)
                dst.write(data)
                chunk_crc = f"{zlib.crc32(data) & 0xFFFFFFFF:08x}"
                chunks_meta.append({
                    "transport_crc32": chunk_crc if checked else None,
                    "chunk": idx,
                    "offset": f"0x{off:08x}",
                    "bytes": len(data),
                    "crc32": chunk_crc,
                    "sha256": sha256_bytes(data),
                })
                mib = idx * (PULL_CHUNK_BYTES // (1024 * 1024))
                print(
                    f"[{label}] chunk {idx}/{total_chunks} (0x{off:08x}..0x{off + PULL_CHUNK_BYTES:08x}, "
                    f"{mib}/128 MiB, crc32={chunk_crc})",
                    flush=True,
                )
                _progress(phase, off + PULL_CHUNK_BYTES, NOR_FULL_SIZE, "bytes")
            del data  # 16 MiB, before the whole file is loaded
            dst.flush()
            os.fsync(dst.fileno())
        patiently(lambda: os.replace(part_path, out_path))
    finally:
        for path in (chunk_tmp, part_path):
            # A leftover file is harmless. It must not fail a finished read or hide the real error.
            with suppress(OSError):
                patiently(lambda path=path: path.unlink(missing_ok=True))
    raw = out_path.read_bytes()
    if len(raw) != NOR_FULL_SIZE or any(
        sha256_bytes(memoryview(raw)[i * PULL_CHUNK_BYTES:(i + 1) * PULL_CHUNK_BYTES]) != entry["sha256"]
        for i, entry in enumerate(chunks_meta)
    ):
        raise RuntimeError("SAP1 saved NOR differs from transferred chunks")
    return raw, {"chunks": chunks_meta, "bytes": len(raw), "sha256": sha256_bytes(raw)}


def _bitmap_supports(ops_field: str | list | None, opcode: int) -> bool | None:
    """Check whether a SAP1 `hello` ops field advertises `opcode`.

    Handles all observed `sapp hello` representations:
      - list of hex/decimal opcode strings, e.g. `["0x01", "0x02", ..., "0x34"]`
      - list of opcode ints or 32-byte packed bitmap ints
      - packed hex bitmap string, e.g. `"ff03..."` (optional `0x` prefix)
    """
    if ops_field is None:
        return None
    if isinstance(ops_field, str):
        s = ops_field.strip()
        if s.lower().startswith("0x"):
            s = s[2:]
        try:
            raw = bytes.fromhex(s)
        except ValueError:
            return None
        idx, mask = opcode // 8, 1 << (opcode % 8)
        return False if idx >= len(raw) else bool(raw[idx] & mask)
    if isinstance(ops_field, list):
        if not ops_field:
            return False
        if all(isinstance(x, str) for x in ops_field):
            parsed: set[int] = set()
            for item in ops_field:
                tok = item.strip()
                try:
                    parsed.add(int(tok, 0))
                except ValueError:
                    continue
            return (opcode in parsed) if parsed else None
        if all(isinstance(x, int) for x in ops_field):
            if len(ops_field) == 32:
                idx, mask = opcode // 8, 1 << (opcode % 8)
                return bool((ops_field[idx] & 0xFF) & mask)
            return opcode in ops_field
        # Mixed list (e.g. ints and hex strings)
        parsed_mixed: set[int] = set()
        for item in ops_field:
            try:
                parsed_mixed.add(int(item, 0) if isinstance(item, str) else int(item))
            except (ValueError, TypeError):
                continue
        return (opcode in parsed_mixed) if parsed_mixed else None
    return None


def probe_camera(tty: str, sapp_bin: Path | None) -> dict:
    rev43 = detect_rev43_shell(tty)
    if rev43 is not None:
        return rev43
    if sapp_bin is None:
        raise RuntimeError(
            f"Device at {tty} is not speaking rev43 usb-shell and no `sapp` binary was found for SAP1."
        )
    hello = run_sapp(sapp_bin, tty, ["hello"])
    data = hello.get("data", {})
    model = data.get("model") or data.get("profile", {}).get("canonical")
    if model not in ("Zf", "ZF", "M4"):
        raise RuntimeError(f"Connected SAPP device is not a Nikon Zf: {model!r}")
    info = run_sapp(sapp_bin, tty, ["info"])
    # Shown for information only. A damaged history must not block a backup or a recovery.
    try:
        history = run_sapp(sapp_bin, tty, ["history"])
    except RuntimeError as exc:
        history = {"text": f"History unavailable: {str(exc).splitlines()[-1]}"}
    ops_field = data.get("ops") or data.get("framed_ops") or data.get("caps", {}).get("ops")
    can_nor_stat = _bitmap_supports(ops_field, OP_NOR_STAT)
    can_nor_hash = _bitmap_supports(ops_field, OP_NOR_HASH)
    can_nor_pull = _bitmap_supports(ops_field, OP_NOR_PULL)
    can_nor_push = _bitmap_supports(ops_field, OP_NOR_PUSH)
    return {
        "protocol": "sap1",
        "tty": tty,
        "model": model,
        "info": info.get("text") or info.get("data"),
        "history_text": (history.get("text") or "").strip(),
        "supports_nor_stat": can_nor_stat,
        "supports_nor_hash": can_nor_hash,
        "supports_nor_pull": can_nor_pull,
        "supports_nor_push": can_nor_push,
        "readable_flashes": (
            ["NOR 128 MiB (0x00000000..0x08000000 via nor-pull)"]
            if can_nor_pull
            else ["SAPHIST2 metadata only (boot rev43 or dev-extract SAPPLED.BIN for full NOR readback)"]
        ),
    }


def backup_sap1(sapp_bin: Path, tty: str, backup_root: Path, *, supports_nor_hash: bool = False) -> dict:
    if not supports_nor_hash:
        raise RuntimeError(
            "This SAPPLED.BIN cannot confirm a backup (no `nor-hash`). "
            "Copy the SAPPLED.BIN from this app to the card and start the camera again."
        )
    with backup_session(backup_root) as session_dir:
        return _backup_sap1_into(sapp_bin, tty, session_dir)


def _backup_sap1_into(sapp_bin: Path, tty: str, session_dir: Path) -> dict:
    nor_path = session_dir / "nor-full-128m.bin"
    boot_path = session_dir / "nor-bootloader-0x00000000.bin"
    eg_path = session_dir / "eg-live-before.bin"
    snor_path = session_dir / "snor-user-0x05980000.bin"
    print(f"[BACKUP SAP1] Pulling full 128 MiB NOR + SNOR_USER -> {nor_path}", flush=True)
    raw, pull_info = _pull_full_nor_sap1(sapp_bin, tty, nor_path, "backup", "BACKUP 128MiB")
    if len(raw) != NOR_FULL_SIZE:
        raise RuntimeError(f"SAP1 NOR backup size mismatch: expected {NOR_FULL_SIZE}, got {len(raw)}")
    print("[VALIDATE ROUND 1] Validating 128 MiB NOR, EG, Bootloader & SNOR_USER (0x05980000..0x08000000)...", flush=True)
    view = memoryview(raw)
    boot_bytes = view[0:NOR_BOOT_SIZE]
    eg_full = view[NOR_EG_BASE : NOR_EG_BASE + EG_FULL_SIZE]
    snor_bytes = view[NOR_SNOR_USER_BASE : NOR_SNOR_USER_BASE + NOR_SNOR_USER_SIZE]
    write_verified(boot_path, boot_bytes)
    write_verified(eg_path, eg_full)
    write_verified(snor_path, snor_bytes)
    full_sha = pull_info["sha256"]
    boot_sha = sha256_bytes(boot_bytes)
    snor_sha = sha256_bytes(snor_bytes)
    eg_meta = _classify_eg_slice(eg_full)
    boot_non_blank = any(b not in (0x00, 0xFF) for b in boot_bytes[:4096])
    snor_non_blank = any(b not in (0x00, 0xFF) for b in snor_bytes)
    if not boot_non_blank:
        raise RuntimeError("SAP1 Round 1 backup failed: Bootloader (0x00000000) read back blank.")
    if not snor_non_blank:
        raise RuntimeError("SAP1 Round 1 backup failed: SNOR_USER (0x05980000..0x08000000) read back blank.")
    hw_anchor_checks = _run_sap1_hw_anchor_checks(sapp_bin, tty, raw, "SAP1 ROUND 1")
    hw_anchors_verified = bool(hw_anchor_checks) and all(a["match"] for a in hw_anchor_checks)
    val = {
        "disk_readback_bytes": len(raw),
        "full_nor_sha256": full_sha,
        "full_nor_crc32": f"{zlib.crc32(raw) & 0xFFFFFFFF:08x}",
        "bootloader_sha256": boot_sha,
        **eg_meta,
        **check_eg(raw),
        "snor_user_sha256": snor_sha,
        "snor_user_bytes": len(snor_bytes),
        "snor_user_non_blank": snor_non_blank,
        "boot_non_blank": boot_non_blank,
        "hw_anchor_checks": hw_anchor_checks,
        "hw_anchors_verified": hw_anchors_verified,
        "backup_capture_verified": boot_non_blank and snor_non_blank and hw_anchors_verified,
        "passed": boot_non_blank and snor_non_blank and hw_anchors_verified,
    }
    receipt = {
        "protocol": "sap1",
        "helper_version": SUITE_VERSION,
        "backup_dir": str(session_dir),
        "full_nor_file": str(nor_path),
        "bootloader_file": str(boot_path),
        "eg_before_file": str(eg_path),
        "snor_user_file": str(snor_path),
        "pull": pull_info,
        "validation_round1": val,
        "passed": val["passed"],
    }
    write_text(session_dir / "backup-receipt.json", json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    write_text(
        session_dir / "SHA256SUMS.txt",
        f"{full_sha}  nor-full-128m.bin\n"
        f"{boot_sha}  nor-bootloader-0x00000000.bin\n"
        f"{eg_meta['eg_full_sha256']}  eg-live-before.bin\n"
        f"{snor_sha}  snor-user-0x05980000.bin\n"
    )
    write_manifest(session_dir, {
        "nor-full-128m.bin": full_sha, "nor-bootloader-0x00000000.bin": boot_sha,
        "eg-live-before.bin": eg_meta["eg_full_sha256"], "snor-user-0x05980000.bin": snor_sha,
    })
    anchor_note = f"({len(hw_anchor_checks)}/{len(hw_anchor_checks)} HW anchors)"
    print(
        f"[VALIDATE ROUND 1 PASS] 128 MiB NOR + SNOR_USER backed up! NOR={full_sha[:16]}... "
        f"SNOR_USER={snor_sha[:16]}... EG={eg_meta['eg_version']} "
        f"CRC16={eg_meta['eg_crc16_trailer_status']} StockC301={eg_meta['eg_is_stock_c301']} {anchor_note}",
        flush=True,
    )
    _report_eg(val)
    return receipt


VALIDATION_FILE = "backup-validation.json"


def _load_backup(session: Path) -> tuple[Path, dict]:
    session = session.expanduser().resolve()
    backup = _read_receipt(session / "backup-receipt.json")
    _receipt_part(backup, "validation_round1")
    if Path(str(backup.get("backup_dir"))).resolve() != session:
        raise ValueError("This backup folder was moved. Make a new backup.")
    if (session / "post-flash-validation-receipt.json").exists():
        raise ValueError("This backup was already used for a write. Make a new backup.")
    path, digest = _passed_backup(backup)
    if path.stat().st_size != NOR_FULL_SIZE or sha256_file(path) != digest:
        raise ValueError(CHANGED_BACKUP)
    return session, backup


def _read_and_compare(backup: dict, session: Path, tty: str, sapp_bin: Path | None, status: dict, phase: str) -> dict:
    """Read the whole camera and compare every byte with the saved copy."""
    path, digest = _passed_backup(backup)
    result = _compare_with_file(path, session, tty, sapp_bin, status, phase)
    # The file was read again, piece by piece. This proves that those bytes are the ones of the backup.
    if result["second_read_sha256"] != digest:
        raise RuntimeError("The second read differs from the backup. Make a new backup.")
    return result


def _compare_with_file(path: Path, session: Path, tty: str, sapp_bin: Path | None, status: dict, phase: str) -> dict:
    with _reading(phase):
        if status.get("protocol") == "rev43-usb-shell":
            with open_rev43_channel(tty, timeout=120.0) as ch:
                ch.hello()
                return compare_with_camera(path, lambda off, size: ch.nor_pull_bytes(off, size)[0])
        if sapp_bin is None or not status.get("supports_nor_pull"):
            raise RuntimeError("The camera cannot be read. Check the SAPP version.")
        tmp = session / ".verify.tmp"
        try:
            return compare_with_camera(
                path, lambda off, size: _pull_range(sapp_bin, tty, off, size, tmp, phase)[0]
            )
        finally:
            with suppress(OSError):
                patiently(lambda: tmp.unlink(missing_ok=True))


def verify_backup(session: Path, tty: str, sapp_bin: Path | None, status: dict) -> dict:
    """Read the whole camera a second time and compare every byte with the saved backup."""
    session, backup = _load_backup(session)
    result_file = session / VALIDATION_FILE
    patiently(lambda: result_file.unlink(missing_ok=True))
    print("[VERIFY BACKUP] Reading the camera again and comparing every byte...", flush=True)
    result = _read_and_compare(backup, session, tty, sapp_bin, status, "verify")
    result["backup_dir"] = str(session)
    result["backup_full_nor_sha256"] = backup["validation_round1"]["full_nor_sha256"]
    write_verified(result_file, (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print("[VERIFY BACKUP PASS] Every byte of the backup matches the camera.", flush=True)
    return result


def reuse_backup(session: Path, tty: str, sapp_bin: Path | None, status: dict) -> dict:
    """Accept a compared backup only if its files are intact and the camera still holds the same bytes."""
    session, backup = _load_backup(session)
    try:
        checked = _read_receipt(session / VALIDATION_FILE)
    except OSError:
        checked = {}
    if checked.get("identical") is not True or checked.get("second_read_sha256") != _passed_backup(backup)[1]:
        raise ValueError("This backup was not compared with the camera yet. Verify the backup first.")
    print("[BACKUP CHECK] Comparing every byte of the camera with the backup...", flush=True)
    _read_and_compare(backup, session, tty, sapp_bin, status, "backup")
    print(f"[VALIDATE ROUND 1 PASS] The camera still matches the backup in {session}", flush=True)
    return backup


# The settings area in pieces of 4 MiB: what tells one camera from another.
SETTINGS_PIECES = [
    (off, min(64 * EG_UNIT, NOR_FULL_SIZE - off))
    for off in range(NOR_SNOR_UNITS_START * EG_UNIT, NOR_FULL_SIZE, 64 * EG_UNIT)
]


def _camera_checksums(sapp_bin: Path, tty: str, pieces: list[tuple[int, int]]) -> list[str]:
    print("[USB] The camera computes checksums of its settings area. This can take some seconds...", flush=True)
    answers = run_sapp_chain(sapp_bin, tty, [["nor-hash", f"0x{off:x}", f"0x{size:x}"] for off, size in pieces])
    return [_parse_sapp_crc32(answer) for answer in answers]


def read_for_recovery(tty: str, sapp_bin: Path | None, status: dict, root: Path, rest: dict | None) -> dict:
    """Read the camera once so that a recovery knows which blocks differ. This is NOT a backup.

    With `rest`, the checksums of an earlier write, a changed bootloader comes before every other message.
    """
    session = _make_unique_session_dir(root, "zf-recovery-")
    path = session / "camera-before-recovery-UNVERIFIED.bin"
    print(f"[RECOVERY] Reading the camera once, without a backup -> {session}", flush=True)
    if status.get("protocol") == "rev43-usb-shell":
        from rev43_usb import _pull_full_nor_to_file
        with _reading("backup"), open_rev43_channel(tty, timeout=120.0) as ch:
            ch.hello()
            pulled = _pull_full_nor_to_file(ch, path, "BACKUP 128MiB")
        raw = path.read_bytes()
        if sha256_bytes(raw) != pulled["sha256"]:
            raise RuntimeError("The saved file differs from what was read from the camera.")
    else:
        if sapp_bin is None or not status.get("supports_nor_pull"):
            raise RuntimeError("The camera cannot be read. Check the SAPP version.")
        # The read waits for a loose cable, which may come back in another camera.
        first = _camera_checksums(sapp_bin, tty, SETTINGS_PIECES) if status.get("supports_nor_hash") else []
        raw, _ = _pull_full_nor_sap1(sapp_bin, tty, path, "backup", "BACKUP 128MiB")
        if first and first != [f"{zlib.crc32(memoryview(raw)[off:off + size]):08x}" for off, size in SETTINGS_PIECES]:
            raise AnotherCamera(
                "The settings that were read are not those of the camera that was connected at the start. "
                "Nothing was written. Connect that camera and start again."
            )
    if rest:
        _refuse_difference({"boot": sha256_bytes(raw[:NOR_EG_BASE])}, {"boot": rest["boot"]})
    if not any(b not in (0x00, 0xFF) for b in raw[:4096]):
        raise RuntimeError(BLANK)
    backup = {
        "recovery_read": True,
        "backup_dir": str(session),
        "full_nor_file": str(path),
        "passed": False,
        "validation_round1": {
            "passed": False,
            "full_nor_sha256": sha256_bytes(raw),
            **_classify_eg_slice(memoryview(raw)[NOR_EG_BASE:NOR_EG_BASE + EG_FULL_SIZE]),
        },
    }
    write_text(session / "recovery-read.json", json.dumps(backup, indent=2, sort_keys=True) + "\n")
    write_text(session / "SHA256SUMS.txt", f"{sha256_bytes(raw)}  {path.name}\n")
    write_manifest(session, {path.name: sha256_bytes(raw)})
    print("[RECOVERY READ DONE] No backup was made.", flush=True)
    return backup


def extract_stock_eg_bytes(path: Path) -> bytes:
    """Read and SHA-256-verify stock C 3.01 EG (79,144,343 B) from EG file, payload, or 128 MiB NOR dump.

    Because the 79,144,341-byte stock payload is cryptographically verified against STOCK_EG_PAYLOAD_SHA256,
    an erased (0xFFFF) or stale 2-byte trailer in a raw camera NOR dump is safely sealed on the in-memory copy
    only (never modifying the saved backup file on disk).
    """
    resolved = path.expanduser()
    raw = resolved.read_bytes()
    if len(raw) == NOR_FULL_SIZE:
        eg_full = raw[NOR_EG_BASE : NOR_EG_BASE + EG_FULL_SIZE]
    elif len(raw) == EG_FULL_SIZE:
        eg_full = raw
    elif len(raw) == EG_PAYLOAD_SIZE:
        crc = binascii.crc_hqx(raw, 0)
        eg_full = raw + crc.to_bytes(2, "big")
    else:
        hint = (
            " This looks like Nikon's complete update file (Z_f_0301.bin). It is encrypted and works only "
            "for the SD card build." if len(raw) == NIKON_PACKAGE_SIZE else ""
        )
        raise ValueError(
            f"{path.name} ({len(raw):,} B) is not a stock file for USB.{hint} Choose nor-full-128m.bin "
            "(134,217,728 B) from a backup made while the camera had stock C 3.01, or the stock EG "
            "eg2110_030100.bi (79,144,343 B)."
        )
    del raw
    got_payload = sha256_bytes(memoryview(eg_full)[:EG_PAYLOAD_SIZE])
    if got_payload != STOCK_EG_PAYLOAD_SHA256:
        raise ValueError(
            f"File {path.name} is NOT stock Nikon Zf C 3.01 EG (payload SHA-256={got_payload[:16]}... "
            f"!= expected {STOCK_EG_PAYLOAD_SHA256[:16]}...)."
        )
    if binascii.crc_hqx(eg_full, 0) != 0:
        crc = binascii.crc_hqx(eg_full[:EG_PAYLOAD_SIZE], 0)
        eg_full = eg_full[:EG_PAYLOAD_SIZE] + crc.to_bytes(2, "big")
    return eg_full


def find_stock_backup_in_dir(backup_root: Path) -> Path | None:
    """Return the newest stock C 3.01 file whose bytes really are stock. Receipts are only a hint."""
    root = backup_root.expanduser()
    if not root.is_dir():
        return None
    candidates: list[Path] = []
    for receipt_name, key, image in (
        ("backup-receipt.json", "validation_round1", "eg-live-before.bin"),
        ("post-flash-validation-receipt.json", "validation_round2", "eg-live-after.bin"),
    ):
        for receipt_path in sorted(root.glob(f"zf-nor-backup-*/{receipt_name}"), reverse=True):
            try:
                saved = _receipt_part(_read_receipt(receipt_path), key)
            except (OSError, ValueError):
                continue
            if saved.get("eg_is_stock_c301"):
                candidates.append(receipt_path.parent / image)
    candidates += [root / name for name in ("eg2110_030100.bi", "stock-eg.bin", "stock-eg-payload.bin")]
    for cand in candidates:
        if not cand.is_file():
            continue
        try:
            extract_stock_eg_bytes(cand)
            return cand
        except (OSError, ValueError) as exc:
            print(f"[STOCK] Skipped a damaged file: {cand} ({exc})", file=sys.stderr, flush=True)
    return None


def cmd_probe(args: argparse.Namespace) -> int:
    tty = find_tty(args.tty)
    sapp_bin = find_sapp_binary(args.sapp)
    status = probe_camera(tty, sapp_bin)
    if status["protocol"] == "sap1" and not all(
        status[f"supports_{op}"] for op in ("nor_stat", "nor_hash", "nor_pull", "nor_push")
    ):
        raise RuntimeError(WRONG_SAPP)
    print(json.dumps(status, indent=2, sort_keys=True))
    return 0


def cmd_verify_backup(args: argparse.Namespace) -> int:
    tty = find_tty(args.tty)
    sapp_bin = find_sapp_binary(args.sapp)
    status = probe_camera(tty, sapp_bin)
    with _keep_system_awake():
        res = verify_backup(args.backup_session, tty, sapp_bin, status)
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


def cmd_backup(args: argparse.Namespace) -> int:
    tty = find_tty(args.tty)
    sapp_bin = find_sapp_binary(args.sapp)
    backup_dir = args.backup_dir.expanduser()
    status = probe_camera(tty, sapp_bin)
    with _keep_system_awake():
        if status.get("protocol") == "rev43-usb-shell":
            with _reading("backup"):
                res = backup_and_validate_rev43(tty, backup_dir)
        else:
            if sapp_bin is None or not status.get("supports_nor_pull"):
                raise RuntimeError("SAP1 camera does not support `nor-pull` (0x34); boot rev43 or dev-extract SAPPLED.BIN.")
            res = backup_sap1(
                sapp_bin, tty, backup_dir, supports_nor_hash=bool(status.get("supports_nor_hash"))
            )
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


def _build_eg_via_repacker(
    repacker_cli: Path,
    stock_eg_source: Path,
    banks: str,
    af_spec: str,
    version: str,
    out_eg: Path,
    keep_unknown_models: bool = False,
    wifi_region: str = "",
) -> dict:
    cmd = [
        str(repacker_cli),
        "build-eg",
        "--stock-eg",
        str(stock_eg_source),
        "--banks",
        banks,
        "--version",
        version,
        "--out",
        str(out_eg),
        "--json",
    ]
    if af_spec:
        cmd.extend(["--af", af_spec])
    if keep_unknown_models:
        cmd.append("--keep-unknown-models")
    if wifi_region:
        cmd.extend(["--wifi-region", wifi_region])
    print(f"[BUILD] Keyless zf-mods EG build via {repacker_cli.name} (banks={banks}, version={version})...", flush=True)
    proc = _capture_progress(cmd, "build")
    if proc.returncode != 0:
        raise RuntimeError(f"The app could not build the firmware.\nzf-repacker build-eg failed (exit {proc.returncode}):\n{proc.stderr or proc.stdout}")
    receipt = json.loads(proc.stdout)
    check = receipt.get("check") or {}
    if check:
        print(
            f"[CHECK] Ready to build: {check['places']} changed places, the code around them and "
            f"{check['hooks']} hooks are correct.",
            flush=True,
        )
    print(
        f"[BUILD OK] {receipt['feature_count']} features | W2={receipt['w2_end']} | "
        f"EG SHA-256={receipt['eg_full_sha256'][:16]}... | CRC16={receipt['eg_crc16']}",
        flush=True,
    )
    unknown = receipt.get("unknown_models") or []
    if unknown:
        action = "left as it is" if receipt.get("unknown_models_kept") else "overwritten"
        print(f"[WARNING] AF model not from zf-mods, {action}: {', '.join(unknown)}", flush=True)
    if receipt.get("unrestored_models"):
        print("[STOCK] Everything except that AF model is Nikon's original again. SHA-256 is correct.", flush=True)
    elif receipt.get("started_from_modded"):
        print("[STOCK] Nikon's original C 3.01 was rebuilt from the modded file. SHA-256 is correct.", flush=True)
    return receipt


# A camera changes a few settings blocks while it is used. Backups of one camera, made weeks
# apart, still agreed in at least 578 of 616 blocks.
SNOR_SAME_CAMERA_UNITS = 500


DAMAGED_RECEIPT = "The backup is damaged. Choose another backup."
NO_SNOR_CHECKSUM = "Nothing shows that this SNOR file is undamaged. Choose another backup."


def _read_receipt(path: Path) -> dict:
    try:
        return dict(json.loads(path.read_text(encoding="utf-8")))
    except (ValueError, TypeError) as exc:
        raise ValueError(f"{DAMAGED_RECEIPT}\n{path.name}: {exc}") from exc


def _receipt_part(doc: dict, key: str) -> dict:
    part = doc.get(key, {})
    if not isinstance(part, dict):
        raise ValueError(f"{DAMAGED_RECEIPT}\n{key} is not a group of values")
    return part


def load_recovery_snor(
    path: Path, backup: dict, *, allow_different: bool = False, expected_sha256: str | None = None
) -> bytes:
    """Read the settings and calibration area from a backup and make sure it belongs to this camera."""
    raw = path.expanduser().read_bytes()
    check_manifest(path, raw)
    if len(raw) == NOR_FULL_SIZE:
        snor = raw[NOR_SNOR_USER_BASE:]
    elif len(raw) == NOR_SNOR_USER_SIZE:
        snor = raw
    else:
        raise ValueError(
            f"{path.name} ({len(raw):,} B) is not a SNOR file. Choose snor-user-0x05980000.bin "
            f"({NOR_SNOR_USER_SIZE:,} B) or nor-full-128m.bin ({NOR_FULL_SIZE:,} B) from a backup of this camera."
        )
    if not any(b not in (0x00, 0xFF) for b in snor):
        raise ValueError("The SNOR file is blank.")
    del raw  # up to 128 MiB, before the copy of the camera is loaded
    live = memoryview(_checked_backup_nor(backup))[NOR_SNOR_USER_BASE:]
    units = NOR_SNOR_USER_SIZE // EG_UNIT
    same = sum(snor[i * EG_UNIT:(i + 1) * EG_UNIT] == live[i * EG_UNIT:(i + 1) * EG_UNIT] for i in range(units))
    print(f"[SNOR] {same} of {units} settings blocks already match the camera.", flush=True)
    if same < SNOR_SAME_CAMERA_UNITS and not allow_different:
        raise ValueError(
            "The SNOR file looks like it is from another camera. Its calibration would be wrong here.\n"
            f"Only {same} of {units} settings blocks match this camera. Nothing was written."
        )
    _check_snor_checksum(path.expanduser(), snor, expected_sha256)
    return snor


def _check_snor_checksum(path: Path, snor: bytes, expected: str | None) -> None:
    """The app names the SHA-256 of what it checked. A file chosen by hand needs one from its backup."""
    found = sha256_bytes(snor)
    if expected is not None:
        if found != expected.lower():
            raise ValueError("The SNOR file changed. Choose it again.")
        return
    manifest = path.with_name(MANIFEST_FILE)
    # `check_manifest` has compared the file with this entry.
    checked = manifest.is_file() and bool(_receipt_part(_read_receipt(manifest), "files").get(path.name))
    after = path.name == "nor-postverify-128m.bin"
    receipt = path.with_name("post-flash-validation-receipt.json" if after else "backup-receipt.json")
    if receipt.is_file():
        saved = _receipt_part(_read_receipt(receipt), "validation_round2" if after else "validation_round1")
        if saved.get("snor_user_sha256"):
            if saved["snor_user_sha256"] != found:
                raise ValueError(
                    "The file does not match the receipt of its backup. It is damaged or was changed."
                )
            checked = True
    if not checked:
        raise ValueError(NO_SNOR_CHECKSUM)


def _nor_parts(nor) -> dict[str, str]:
    """SHA-256 of every part of the flash. Together the parts cover all 128 MiB."""
    view = memoryview(nor)
    eg_end = NOR_EG_BASE + EG_FULL_SIZE
    return {
        "boot": sha256_bytes(view[:NOR_EG_BASE]),
        "eg": sha256_bytes(view[NOR_EG_BASE:eg_end]),
        "padding": sha256_bytes(view[eg_end:NOR_EG_END_ALIGNED]),
        "between": sha256_bytes(view[NOR_EG_END_ALIGNED:NOR_SNOR_USER_BASE]),
        "snor": sha256_bytes(view[NOR_SNOR_USER_BASE:]),
    }


def _plan_write(live_nor: bytes, target_eg: bytes, target_snor: bytes | None) -> tuple[list[dict], dict[str, str], str]:
    """The blocks that differ, the parts the camera must hold afterwards, and the bootloader's CRC-32.

    The caller can free the camera copy after this. The blocks are only views of the target files.
    """
    if len(target_eg) != EG_FULL_SIZE:
        raise ValueError("Invalid EG size")
    if target_snor is not None and len(target_snor) != NOR_SNOR_USER_SIZE:
        raise ValueError("Invalid SNOR size")
    changed = []

    def compare(first: int, last: int, target) -> None:
        target = memoryview(target)
        for unit in range(first, last):
            off = unit * EG_UNIT
            old = memoryview(live_nor)[off:off + EG_UNIT]
            new = target[(unit - first) * EG_UNIT:(unit - first + 1) * EG_UNIT]
            if len(new) < EG_UNIT:  # the end of the last EG block does not belong to the firmware
                new = bytes(new) + bytes(old[len(new):])
            if bytes(old) != bytes(new):
                changed.append({
                    "unit": unit, "offset": f"0x{off:08x}", "offset_int": off,
                    "old_crc32": f"{zlib.crc32(old):08x}", "new_crc32": f"{zlib.crc32(new):08x}", "data": new,
                })

    parts = _nor_parts(live_nor)
    compare(NOR_EG_UNITS_START, NOR_EG_UNITS_END, target_eg)
    parts["eg"] = sha256_bytes(target_eg)
    if target_snor is not None:
        compare(NOR_SNOR_UNITS_START, NOR_FULL_SIZE // EG_UNIT, target_snor)
        parts["snor"] = sha256_bytes(target_snor)
    return changed, parts, f"{zlib.crc32(memoryview(live_nor)[:NOR_EG_BASE]):08x}"


def _print_rest(expected: dict[str, str]) -> None:
    """Everything but the firmware. A later check gets it back as `--expected-rest`."""
    print("[AFTER WRITE] " + " ".join(f"{k}={v}" for k, v in expected.items() if k != "eg"), flush=True)


def _rest(text: str) -> dict[str, str]:
    """The value of `--expected-rest`."""
    rest = dict(pair.split("=", 1) for pair in text.split())
    if set(rest) != {"boot", "padding", "between", "snor"}:
        raise ValueError("--expected-rest is not complete")
    return rest


def _check_again(nor: bytes, expected: dict[str, str]) -> None:
    """The final check of a write, made later. All parts must fit."""
    try:
        _refuse_difference(_nor_parts(nor), expected)
    except Mismatch as exc:
        raise Mismatch(f"{_difference_text(exc)}\n{exc}", exc.parts) from exc
    print("[VALIDATE ROUND 2 PASS] The whole flash is as the last write should have left it.", flush=True)


def _flash_eg_rev43_using_existing_backup(
    tty: str,
    backup: dict,
    target_eg_bytes: bytes,
    *,
    apply: bool,
    target_snor: bytes | None = None,
) -> dict:
    """Reuse an already-completed Round 1 backup session to write EG units + Round 2 readback."""
    if len(target_eg_bytes) != EG_FULL_SIZE or binascii.crc_hqx(target_eg_bytes, 0) != 0:
        raise ValueError("Target EG failed size or CRC-16 check before write.")
    session_dir = Path(backup["backup_dir"])
    target_payload_sha = sha256_bytes(memoryview(target_eg_bytes)[:EG_PAYLOAD_SIZE])
    target_full_sha = sha256_bytes(target_eg_bytes)

    changed_units, expected, boot_crc = _plan_write(_checked_backup_nor(backup), target_eg_bytes, target_snor)

    plan_units = [{k: v for k, v in u.items() if k not in ("data", "offset_int")} for u in changed_units]
    if not apply:
        print(
            f"[PREFLIGHT OK] Round 1 backup saved to {session_dir}. "
            f"Units to write: {len(changed_units)}. Nothing written.",
            flush=True,
        )
        return {
            "protocol": "rev43-usb-shell",
            "applied": False,
            "backup": backup,
            "target_eg_full_sha256": target_full_sha,
            "target_eg_payload_sha256": target_payload_sha,
            "units_to_write": len(changed_units),
            **_snor_report(target_snor, changed_units),
            "changed_units": plan_units,
            "boot_units_0_21_protected": True,
            "upper_nor_1230_2047_protected": target_snor is None,
        }

    # Import helpers from rev43_usb for write + Round 2 readback
    from rev43_usb import _pull_full_nor_to_file, _validate_saved_nor_file

    _print_rest(expected)
    pushed_log = []
    with _WriteGuard(target_snor is not None) as guard, open_rev43_channel(tty, timeout=120.0) as ch:
        ch.hello()
        stat_before, poisoned = ch.nor_stat()
        if poisoned:
            raise Rev43ProtocolError(f"{FLASH_ERROR}\npoisoned=1 before the write: {stat_before}")

        total_u = len(changed_units)
        print(
            f"[WRITE] Flashing {total_u} changed 64 KiB NOR units...",
            flush=True,
        )
        if total_u == 0:
            print("[WRITE] Camera EG already matches target (0 changed units).", flush=True)
            _progress("write", 1, 1, "complete")
        else:
            _progress("write", 0, total_u, "units")
        try:
            for idx, u in enumerate(changed_units, 1):
                off = u["offset_int"]
                live_crc = ch.nor_hash(off, EG_UNIT)
                if live_crc != u["old_crc32"]:
                    raise Rev43ProtocolError(
                        f"{CHANGED_CAMERA}\nPreimage mismatch on unit {u['unit']} ({u['offset']}): live={live_crc} != backup={u['old_crc32']}"
                    )
                _progress("write", 3 * idx - 2, 3 * total_u, "block_steps")
                guard.started = True
                wire_crc = ch.nor_push_unit(off, u["data"], u["old_crc32"], allow_snor=target_snor is not None)
                _progress("write", 3 * idx - 1, 3 * total_u, "block_steps")
                hw_after = ch.nor_hash(off, EG_UNIT)
                if hw_after != u["new_crc32"]:
                    raise Rev43ProtocolError(
                        f"{BAD_BLOCK}\nImmediate HW hash mismatch after write on unit {u['unit']}: hw={hw_after} != expected={u['new_crc32']}"
                    )
                pushed_log.append(
                    {
                        "unit": u["unit"],
                        "offset": u["offset"],
                        "old_crc32": u["old_crc32"],
                        "new_crc32": wire_crc,
                        "hw_post_crc32": hw_after,
                    }
                )
                print(
                    f"  [{idx:3d}/{total_u}] unit {u['unit']:4d} ({u['offset']}) "
                    f"{u['old_crc32']} -> {wire_crc} [HW VERIFIED]",
                    flush=True,
                )

                _progress("write", idx, total_u, "units")
        except Exception:
            _check_boot_after_failure(guard, ch.nor_hash, boot_crc)
            raise
        guard.finished = True
        if total_u:
            _check_boot(ch.nor_hash, boot_crc)

        stat_after, poisoned_after = ch.nor_stat()
        if poisoned_after:
            raise Rev43ProtocolError(f"{FLASH_ERROR}\npoisoned=1 after the write: {stat_after}")

        print("[VALIDATE ROUND 2] Pulling full 128 MiB NOR after write for byte-for-byte verification...", flush=True)
        post_nor_path = session_dir / "nor-postverify-128m.bin"
        post_eg_path = session_dir / "eg-live-after.bin"
        with _reading("verify"):
            post_pull = _pull_full_nor_to_file(ch, post_nor_path, "POST-VERIFY 128MiB")
        # Only a saved file that equals the transfer says something about the camera.
        post_nor = post_nor_path.read_bytes()
        if sha256_bytes(post_nor) != post_pull["sha256"]:
            _check_boot_after_failure(guard, ch.nor_hash, boot_crc)
            raise RuntimeError("Post-write readback differs from the saved file")
        _refuse_difference(_nor_parts(post_nor), expected)
        post_eg_full = post_nor[NOR_EG_BASE : NOR_EG_BASE + EG_FULL_SIZE]
        del post_nor  # before the file is read again
        post_eg_path.write_bytes(post_eg_full)
        if not file_holds(post_eg_path, post_eg_full):
            raise RuntimeError("Post-write readback differs from the saved files")
        try:
            post_val = _validate_saved_nor_file(post_nor_path, ch, label="POST-WRITE VALIDATION")
        except Mismatch as exc:
            _refuse_changed_boot(exc, guard, ch.nor_hash, boot_crc)
            raise
        if not post_val["passed"] or post_val["full_nor_sha256"] != post_pull["sha256"]:
            raise RuntimeError("The saved read-back did not pass its checks")

    post_receipt = {
        "protocol": "rev43-usb-shell",
        "helper_version": SUITE_VERSION,
        "applied": True,
        "backup_dir": str(session_dir),
        "backup_full_nor_sha256": backup["validation_round1"]["full_nor_sha256"],
        "backup_eg_sha256": backup["validation_round1"]["eg_full_sha256"],
        "target_eg_full_sha256": target_full_sha,
        "target_eg_payload_sha256": target_payload_sha,
        "units_written": len(pushed_log),
        "pushed_units": pushed_log,
        "nor_stat_after": stat_after.splitlines()[0] if stat_after else "",
        "post_pull": post_pull,
        "validation_round2": {
            **post_val,
            "boot_units_0_21_byte_identical": True,
            "upper_nor_1230_2047_byte_identical": True,
            "eg_region_byte_identical": True,
            "eg_full_byte_identical": True,
            "all_checks_passed": True,
        },
        "postverify_full_nor_file": str(post_nor_path),
        "postverify_eg_file": str(post_eg_path),
    }
    write_text(
        session_dir / "post-flash-validation-receipt.json", json.dumps(post_receipt, indent=2, sort_keys=True) + "\n"
    )
    _record_post_hashes(session_dir, post_val)
    print(
        f"[VALIDATE ROUND 2 PASS] 100% of 128 MiB NOR verified! Written={len(pushed_log)} units | "
        f"Everything outside the target is UNCHANGED | EG SHA-256={post_val['eg_full_sha256']} == TARGET",
        flush=True,
    )
    return post_receipt


def refuse_other_areas(offset: int, snor: bool) -> None:
    """The bootloader (blocks 0 to 21) can never be written, and neither can any unknown area."""
    in_eg = NOR_EG_BASE <= offset < NOR_EG_END_ALIGNED
    if not (in_eg or snor and NOR_SNOR_USER_BASE <= offset < NOR_FULL_SIZE) or offset % EG_UNIT:
        raise RuntimeError(f"SAFETY BLOCK: refused to write outside the allowed areas (0x{offset:x})")


def _snor_report(target_snor: bytes | None, changed_units: list[dict]) -> dict:
    if target_snor is None:
        return {}
    return {
        "target_snor_sha256": sha256_bytes(target_snor),
        "snor_units_to_write": sum(u["unit"] >= NOR_SNOR_UNITS_START for u in changed_units),
    }


# SAPP can lock its USB port when a connection opens, so open few of them. Windows limits the
# command line to 32,767 characters.
BLOCKS_PER_CONNECTION = 64


def _blocks_per_connection(session_dir: Path) -> int:
    """Each block names its file once and needs about 110 more characters. Only very long folders get fewer."""
    return max(1, min(BLOCKS_PER_CONNECTION, 30_000 // (len(str(session_dir)) + 130)))


def _record(written: list[dict], u: dict, live: str) -> None:
    """This block holds its new content now, also in the expected settings area."""
    written.append({k: u[k] for k in ("unit", "offset", "old_crc32", "new_crc32")} | {"hw_post_crc32": live})
    at = u["offset_int"] - NOR_SNOR_USER_BASE
    if at >= 0:
        _Folder.settings[at:at + EG_UNIT] = u["data"]


def _push_blocks(
    sapp_bin: Path, tty: str, session_dir: Path, group: list[dict], written: list[dict], total: int, guard,
    allow_snor: bool,
) -> None:
    """Check, write and verify each block. The camera refuses a block whose old content is not `old_crc32`.
    Each verified block is added to `written` at once, so it is known what a dropout left behind.

    All blocks share one connection and come from files in the backup folder. If that folder cannot be
    reached, each block gets its own connection and its bytes go to `sapp` on stdin.
    """
    if not _Folder.lost:
        files = [session_dir / f".sap1-unit-{number}.tmp" for number in range(len(group))]
        try:
            for path, u in _zip_exact(files, group):
                patiently(lambda path=path, data=u["data"]: path.write_bytes(data))
            _send_blocks(sapp_bin, tty, group, files, written, total, guard, allow_snor)
            return
        except (FolderError, OSError) as exc:
            _lose_folder()
            if isinstance(exc, FolderError) and exc.sent:
                # A block may have arrived. It is handled like a dropout and never just sent again.
                raise FileLost(str(exc)) from exc
        finally:
            for path in files:
                # A leftover file is harmless. It must never stop a write.
                with suppress(OSError):
                    patiently(lambda path=path: path.unlink(missing_ok=True))
    # What is verified already is not sent again.
    verified = {w["unit"] for w in written}
    for u in group:
        if u["unit"] not in verified:
            _send_blocks(sapp_bin, tty, [u], ["-"], written, total, guard, allow_snor, stdin=bytes(u["data"]))


def _send_blocks(
    sapp_bin: Path, tty: str, group: list[dict], sources: list, written: list[dict], total: int, guard,
    allow_snor: bool, **stdin,
) -> None:
    """Send blocks over one connection. Each comes from a file, or a single one from `stdin`."""
    commands, start = [], len(written)
    for u, source in _zip_exact(group, sources):
        off = u["offset_int"]
        refuse_other_areas(off, allow_snor)
        look = ["nor-hash", f"0x{off:x}", f"0x{EG_UNIT:x}"]
        commands += [look, ["nor-push", f"0x{off:x}", f"0x{u['old_crc32']}", "--in", str(source)], look]

    def step(index: int, answer: dict) -> None:
        u, part = group[index // 3], index % 3
        idx = start + index // 3 + 1
        if part == 0:
            live = _parse_sapp_crc32(answer)
            if live != u["old_crc32"]:
                raise RuntimeError(
                    f"{CHANGED_CAMERA}\nSAP1 preimage mismatch on unit {u['unit']} ({u['offset']}): "
                    f"live={live} != backup={u['old_crc32']}"
                )
            guard.started = True
            _progress("write", 3 * idx - 2, 3 * total, "block_steps")
        elif part == 1:
            _progress("write", 3 * idx - 1, 3 * total, "block_steps")
        else:
            after = _parse_sapp_crc32(answer)
            if after != u["new_crc32"]:
                raise RuntimeError(
                    f"{BAD_BLOCK}\nSAP1 immediate HW hash mismatch after write on unit {u['unit']}: "
                    f"hw={after} != expected={u['new_crc32']}"
                )
            _record(written, u, after)
            print(
                f"  [{idx:3d}/{total}] unit {u['unit']:4d} ({u['offset']}) "
                f"{u['old_crc32']} -> {after} [HW VERIFIED]",
                flush=True,
            )
            _progress("write", idx, total, "units")

    run_sapp_chain(sapp_bin, tty, commands, step, **stdin)


# SAPP stops after 30 seconds without a computer.
REPLUG_SECONDS = 25


def _wait_for_port(tty: str, known: list[str] | None = None) -> str:
    """Give the user time to plug a loose cable back in. Return the port, which can be a new one.

    `known` are the ports of all cameras before the write. A camera that was there before is another one.
    Without them, only the old port is good enough.
    """
    if _port_present(tty):
        return tty
    print(f"[USB] The cable is out. Plug it back in within {REPLUG_SECONDS} seconds.", flush=True)
    end = time.monotonic() + REPLUG_SECONDS
    while time.monotonic() < end:
        time.sleep(0.5)
        if _port_present(tty):
            return tty
        ports = [] if known is None else _sapp_ports(sure=True)
        if len(ports) == 1 and ports[0] not in known:
            print(f"[USB] The camera is on {ports[0]} now.", flush=True)
            return ports[0]
    raise LinkLost(LOST)


def _check_boot(read_crc, expected: str) -> None:
    """The bootloader must be unchanged before anyone may switch the camera off."""
    found = read_crc(0, NOR_EG_BASE)
    if found != expected:
        raise BootChanged(f"{BOOT_CHANGED}\nBootloader CRC-32: camera={found}, expected={expected}")
    print("[BOOT CHECK] The bootloader is unchanged.", flush=True)


def _check_boot_after_failure(guard, read_crc, expected: str) -> None:
    """After a broken write. A camera that no longer answers has stopped and cannot be asked."""
    if not (guard.started or guard.finished):
        return
    try:
        _check_boot(read_crc, expected)
    except BootChanged:
        raise
    except Exception as exc:
        print(f"[BOOT CHECK] Not possible, the camera does not answer: {str(exc).splitlines()[0]}", flush=True)


def _refuse_changed_boot(exc: Mismatch, guard, read_crc, expected: str) -> None:
    """After a wrong anchor. What was read is right, so a wrong one in the bootloader is an alarm."""
    if "boot" in exc.parts:
        raise BootChanged(f"{BOOT_CHANGED}\n{exc}") from exc
    _check_boot_after_failure(guard, read_crc, expected)


def _wait_until_idle(sapp_bin: Path, tty: str, limit: float = 60.0) -> dict:
    """Ask the camera how far its job is until it has none. It goes on without USB."""
    end = time.monotonic() + limit
    while True:
        data = (run_sapp(sapp_bin, tty, ["status", "0"], report_progress=False) or {}).get("data") or {}
        if data.get("activity_name") == "idle":
            return data
        if time.monotonic() > end:
            raise RuntimeError("The camera is still busy with its last job.")
        time.sleep(2)


class AnotherCamera(RuntimeError):
    """The cable is in a camera that this job has nothing to do with."""


class UnknownCamera(AnotherCamera):
    """Nothing tells whether it is the same camera."""


def _settings_differ(sapp_bin: Path, tty: str, in_flight=()) -> bool:
    """Is the settings area not as this job left it? The block in `in_flight`, which may be half written,
    is not compared.
    """
    skip = sorted(u["offset_int"] for u in in_flight)
    pieces = []
    for off, size in SETTINGS_PIECES:
        at = off
        for cut in [*(o for o in skip if off <= o < off + size), off + size]:
            if cut > at:
                pieces.append((at, cut - at))
            at = cut + EG_UNIT
    view = memoryview(_Folder.settings)
    crcs = [f"{zlib.crc32(view[off - NOR_SNOR_USER_BASE:][:size]):08x}" for off, size in pieces]
    return _camera_checksums(sapp_bin, tty, pieces) != crcs


def _refuse_another_camera(sapp_bin: Path, tty: str, in_flight=(), *, unwritten: bool = False) -> None:
    """After a dropout another camera may be on this port. Settings and calibration differ in every camera."""
    # A damaged camera can have empty settings. After a dropout they do not tell which camera this is.
    if _Folder.blank and not unwritten:
        raise UnknownCamera(
            "The app cannot tell whether this is the same camera. Nothing more was written. Start again."
        )
    if _settings_differ(sapp_bin, tty, in_flight):
        raise AnotherCamera(
            "Another camera is connected now. Nothing was written to it. Connect the first camera again. "
            "If this is the same camera, leave it switched on and use Recovery."
        )


def _blocks_after_dropout(
    sapp_bin: Path, tty: str, status: dict, group: list[dict], written: list[dict]
) -> list[dict]:
    """Find out which blocks of a broken group are written. Add them to `written` and return the others."""
    _wait_until_idle(sapp_bin, tty)
    _sap1_check_nor_ready(sapp_bin, tty, status, "after the USB dropout")
    if not group:
        return []
    answers = run_sapp_chain(
        sapp_bin, tty, [["nor-hash", f"0x{u['offset_int']:x}", f"0x{EG_UNIT:x}"] for u in group]
    )
    rest = []
    for u, answer in _zip_exact(group, answers):
        live = _parse_sapp_crc32(answer)
        if live == u["new_crc32"] and not rest:
            _record(written, u, live)
        elif live == u["old_crc32"]:
            rest.append(u)
        elif not rest:
            # The one block that was being written. It is written again from its present state.
            rest.append(u | {"old_crc32": live})
        else:
            raise RuntimeError(f"{BAD_BLOCK}\nBlock {u['unit']} changed unexpectedly during the USB dropout.")
    return rest


# The camera computes a CRC-32 of at most this much in one command.
HASH_PIECE = 4 * 1024 * 1024


def _flash_after_write(nor: bytes, units: list[dict]) -> list[tuple[str, int, int, str]]:
    """(part, offset, size, CRC-32) of every piece of the whole flash once all blocks are written."""
    new, view, pieces = {u["offset_int"]: u["data"] for u in units}, memoryview(nor), []
    eg_end = NOR_EG_BASE + EG_FULL_SIZE
    for part, start, end in (
        ("boot", 0, NOR_EG_BASE), ("eg", NOR_EG_BASE, eg_end), ("padding", eg_end, NOR_EG_END_ALIGNED),
        ("between", NOR_EG_END_ALIGNED, NOR_SNOR_USER_BASE), ("snor", NOR_SNOR_USER_BASE, NOR_FULL_SIZE),
    ):
        for off in range(start, end, HASH_PIECE):
            size, crc = min(HASH_PIECE, end - off), 0
            # The firmware ends inside a block.
            for unit in range(off - off % EG_UNIT, off + size, EG_UNIT):
                block = new[unit] if unit in new else view[unit:unit + EG_UNIT]
                crc = zlib.crc32(block[max(off - unit, 0):off + size - unit], crc)
            pieces.append((part, off, size, f"{crc:08x}"))
    return pieces


def _plan_before_write(backup: dict, target_eg: bytes, target_snor: bytes | None):
    """`_plan_write`, and everything else that the write and its checks need from the backup folder."""
    live = _checked_backup_nor(backup)
    units, expected, boot_crc = _plan_write(live, target_eg, target_snor)
    _Folder.units, _Folder.boot_crc = units, boot_crc
    area = memoryview(live)[NOR_SNOR_USER_BASE:]
    _Folder.settings, _Folder.blank = bytearray(area), not any(b not in (0x00, 0xFF) for b in area)
    _Folder.after_write = _flash_after_write(live, units)
    return units, expected, boot_crc


def _check_without_folder(sapp_bin: Path, status: dict, backup: dict) -> dict:
    """The last check when nothing can be saved: the camera's CRC-32 of its whole flash."""
    tty = _Folder.tty
    _sap1_check_nor_ready(sapp_bin, tty, status, "after the write")
    print("[VALIDATE ROUND 2] The camera computes the CRC-32 of its whole flash...", flush=True)
    answers = run_sapp_chain(
        sapp_bin, tty, [["nor-hash", f"0x{off:x}", f"0x{size:x}"] for _, off, size, _ in _Folder.after_write]
    )
    found = [(*piece[:3], _parse_sapp_crc32(answer)) for piece, answer in _zip_exact(_Folder.after_write, answers)]
    _refuse_difference(*(
        {part: [piece for piece in pieces if piece[0] == part] for part in ("boot", "eg", "padding", "between", "snor")}
        for pieces in (found, _Folder.after_write)
    ))
    print(
        "[VALIDATE ROUND 2 PASS] All blocks are written and checked, the whole flash matches and the bootloader "
        "is unchanged. The backup folder cannot be reached, so no verification files were saved.",
        flush=True,
    )
    pushed = [{k: u[k] for k in ("unit", "offset", "old_crc32", "new_crc32")} for u in _Folder.units]
    return {
        "protocol": "sap1",
        "applied": True,
        "backup": backup,
        "flash_output": {"method": "sap1-nor-push", "units_written": len(pushed), "pushed_units": pushed},
        "validation_round2": {"all_checks_passed": True, "method": "nor-hash", "files_saved": False},
    }


def _flash_eg_sap1(
    sapp_bin: Path,
    tty: str,
    status: dict,
    backup: dict | None,
    session_dir: Path,
    eg_path: Path,
    target_eg_bytes: bytes,
    *,
    apply: bool,
    target_snor: bytes | None = None,
) -> dict:
    """Write EG on SAP1 block by block over USB: only the changed blocks."""
    _Folder.writing, _Folder.lost = apply, False
    try:
        with _WriteGuard(target_snor is not None) if apply else nullcontext() as guard:
            try:
                return _flash_eg_sap1_guarded(
                    sapp_bin, tty, status, backup, session_dir, eg_path, target_eg_bytes, guard,
                    apply=apply, target_snor=target_snor,
                )
            except (OSError, FolderError):
                if not (apply and guard.finished):
                    raise
                _lose_folder()  # every block is written; only the folder is missing
                return _check_without_folder(sapp_bin, status, backup)
    finally:
        _Folder.writing = _Folder.lost = False
        _Folder.units, _Folder.after_write, _Folder.settings = [], [], bytearray()


def _flash_eg_sap1_guarded(
    sapp_bin, tty, status, backup, session_dir, eg_path, target_eg_bytes, guard, *, apply, target_snor
) -> dict:

    if not backup or not status.get("supports_nor_pull"):
        raise ValueError("A verified NOR backup and readback support are required")
    if len(target_eg_bytes) != EG_FULL_SIZE or binascii.crc_hqx(target_eg_bytes, 0):
        raise ValueError("Invalid SAP1 target size or checksum")
    if not (status.get("supports_nor_hash") and status.get("supports_nor_push")):
        raise ValueError(WRONG_SAPP)
    _sap1_check_nor_ready(sapp_bin, tty, status, "before the write")
    port_was_there, known_ports = _port_present(tty), _sapp_ports()

    cable_out = False

    def read_crc(offset: int, length: int) -> str:
        # A loose cable may move at any moment. After the long wait nobody waits again.
        end = time.monotonic() + (0 if cable_out else 10)
        while port_was_there and not _port_present(tty):
            if time.monotonic() >= end:
                raise LinkLost(LOST)
            time.sleep(0.5)
        return _sap1_nor_hash(sapp_bin, tty, offset, length)

    units, expected, boot_expected_crc = _plan_before_write(backup, target_eg_bytes, target_snor)

    if not apply:
        plan_units = [{k: v for k, v in u.items() if k not in ("data", "offset_int")} for u in units]
        print(
            f"[PREFLIGHT OK] SAP1 dry run: {len(units)} units to write. Nothing written.",
            flush=True,
        )
        return {
            "protocol": "sap1",
            "applied": False,
            "backup": backup,
            "target_eg_file": str(eg_path),
            "target_eg_full_sha256": sha256_bytes(target_eg_bytes),
            "units_to_write": len(units),
            **_snor_report(target_snor, units),
            "changed_units": plan_units,
            "planned_command": f"sap1 nor-push ({len(units)} units)",
        }

    _print_rest(expected)
    # The cable may be in another camera since the read. A recovery reads only once, so this is checked here.
    _refuse_another_camera(sapp_bin, tty, unwritten=True)

    total_u = len(units)
    print(
        f"[WRITE SAP1] Diff flashing {total_u} changed 64 KiB NOR units via `sapp nor-push`. "
        "Equal units are not touched.",
        flush=True,
    )
    pushed_log = []
    if total_u == 0:
        print("[WRITE SAP1] Camera EG already matches target (0 changed units).", flush=True)
        _progress("write", 1, 1, "complete")
    else:
        _progress("write", 0, total_u, "units")
        pending, dropouts = units, 0  # dropouts since the last finished block
        try:
            while pending:
                group = pending[:_blocks_per_connection(session_dir)]
                before = len(pushed_log)
                try:
                    _push_blocks(
                        sapp_bin, tty, session_dir, group, pushed_log, total_u, guard, target_snor is not None
                    )
                    pending, dropouts = pending[len(group):], 0
                except LinkLost as exc:
                    finished = len(pushed_log) - before
                    group, pending = group[finished:], pending[finished:]
                    dropouts = 1 if finished else dropouts + 1
                    if isinstance(exc, FileLost):
                        print("[FOLDER] Checking the last blocks...", flush=True)
                    else:
                        print(f"[USB] The transfer broke off. Checking the last blocks...\n{exc}", flush=True)
                    if port_was_there:
                        cable_out = True
                        tty = _wait_for_port(tty, known_ports)
                        cable_out = False
                    _wait_until_idle(sapp_bin, tty)
                    # Only the first unfinished block can have been touched.
                    _refuse_another_camera(sapp_bin, tty, group[:1])
                    _check_boot(read_crc, boot_expected_crc)
                    known = len(pushed_log)
                    rest = _blocks_after_dropout(sapp_bin, tty, status, group, pushed_log)
                    pending = rest + pending[len(group):]
                    # The cable may have moved again during these checks. The next command writes.
                    _refuse_another_camera(sapp_bin, tty, rest[:1])
                    if len(pushed_log) > known:
                        dropouts = 0
                    elif dropouts > USB_TRIES:
                        raise
                    print(f"[USB] {len(pushed_log) - before} of them are written. Continuing.", flush=True)
        except UnknownCamera:
            # It can be the same camera, so a changed bootloader is an alarm.
            _check_boot_after_failure(guard, read_crc, boot_expected_crc)
            raise
        except AnotherCamera:
            with suppress(Exception):
                same = read_crc(0, NOR_EG_BASE) == boot_expected_crc
                print(f"[BOOT CHECK] The bootloader {'equals' if same else 'differs from'} the backup.", flush=True)
            raise
        except BootChanged:
            raise
        except Exception:
            _check_boot_after_failure(guard, read_crc, boot_expected_crc)
            raise
    flash_out = {"method": "sap1-nor-push", "units_written": len(pushed_log), "pushed_units": pushed_log}
    guard.finished = True
    if total_u:
        _check_boot(read_crc, boot_expected_crc)
    _sap1_check_nor_ready(sapp_bin, tty, status, "after the write")
    print("[VALIDATE ROUND 2] Pulling full 128 MiB NOR after write for byte-for-byte verification...", flush=True)
    post_nor_path = session_dir / "nor-postverify-128m.bin"
    post_eg_path = session_dir / "eg-live-after.bin"
    post_nor, post_pull_info = _pull_full_nor_sap1(sapp_bin, tty, post_nor_path, "verify", "POST-VERIFY 128MiB")
    _refuse_difference(_nor_parts(post_nor), expected)
    got = memoryview(post_nor)[NOR_EG_BASE : NOR_EG_BASE + EG_FULL_SIZE]
    post_eg_path.write_bytes(got)
    if not file_holds(post_eg_path, got):
        raise RuntimeError("SAP1 saved EG differs from NOR readback")
    try:
        post_hw_anchors = _run_sap1_hw_anchor_checks(sapp_bin, tty, post_nor, "SAP1 ROUND 2")
    except Mismatch as exc:
        _refuse_changed_boot(exc, guard, read_crc, boot_expected_crc)
        raise
    post_full_sha = post_pull_info["sha256"]
    post_eg_meta = _classify_eg_slice(got)
    post_eg_sha = post_eg_meta["eg_full_sha256"]
    post = {
        "full_nor_sha256": post_full_sha,
        "boot_units_0_21_byte_identical": True,
        "upper_nor_1230_2047_byte_identical": True,
        "snor_user_byte_identical": True,
        "snor_user_sha256": expected["snor"],
        "eg_full_byte_identical": True,
        "eg_payload_byte_identical": True,
        "eg_padding_byte_identical": True,
        "eg_trailer_accepted": True,
        **post_eg_meta,
        "hw_anchor_checks": post_hw_anchors,
        "hw_anchors_verified": True,
        "all_checks_passed": True,
    }
    post_receipt = {
        "protocol": "sap1",
        "backup_full_nor_sha256": backup["validation_round1"]["full_nor_sha256"],
        "target_eg_full_sha256": sha256_bytes(target_eg_bytes),
        "target_eg_payload_sha256": sha256_bytes(memoryview(target_eg_bytes)[:EG_PAYLOAD_SIZE]),
        "pushed_units": flash_out.get("pushed_units", []),
        "helper_version": SUITE_VERSION,
        "postverify_full_nor_file": str(post_nor_path),
        "postverify_eg_file": str(post_eg_path),
        "pull": post_pull_info,
        "validation_round2": post,
        "passed": True,
    }
    write_text(
        session_dir / "post-flash-validation-receipt.json", json.dumps(post_receipt, indent=2, sort_keys=True) + "\n"
    )
    _record_post_hashes(session_dir, post)
    print(f"[VALIDATE ROUND 2 PASS] EG payload matched. Trailer={post_eg_meta['eg_crc16_trailer_status']} "
          f"EG SHA-256={post_eg_sha} Everything outside the target is unchanged.", flush=True)

    return {
        "protocol": "sap1",
        "applied": True,
        "backup": backup,
        "flash_output": flash_out,
        "validation_round2": post,
    }


def _has_camera_record(eg_path: Path, meta: dict) -> bool:
    """True if a receipt beside this file proves that it was read from a camera. A wrong receipt is an error."""
    # Standard session files retain their recorded identity even when browsed manually.
    if eg_path.name not in ("eg-live-before.bin", "nor-full-128m.bin", "eg-live-after.bin", "nor-postverify-128m.bin"):
        return False
    before = eg_path.name in ("eg-live-before.bin", "nor-full-128m.bin")
    sibling = eg_path.with_name("backup-receipt.json" if before else "post-flash-validation-receipt.json")
    if not sibling.exists():
        return False
    digest = meta["eg_payload_sha256"]
    doc = _read_receipt(sibling)
    val = _receipt_part(doc, "validation_round1" if before else "validation_round2")
    anchors = val.get("hw_anchor_checks", [])
    if (doc.get("passed") is False or val.get("passed") is False
            or val.get("passed" if before else "all_checks_passed") is not True
            or val.get("backup_capture_verified") is False
            or not isinstance(anchors, list)
            or any(not isinstance(a, dict) or a.get("match") is not True for a in anchors)
            or val.get("eg_full_sha256") != meta["eg_full_sha256"]
            or val.get("eg_payload_sha256", digest) != digest):
        raise ValueError(f"{CHANGED_BACKUP}\nEG differs from its saved receipt or capture failed")
    return True


def _refuse_mods_without_a_record(eg_path: Path, record: Path | None) -> None:
    """Recovery has no backup, so it must not become a way to install mods."""
    def read(path: Path) -> dict:
        with path.open("rb") as src:
            if os.fstat(src.fileno()).st_size == NOR_FULL_SIZE:
                src.seek(NOR_EG_BASE)
            return _classify_eg_slice(src.read(EG_FULL_SIZE))

    target = read(eg_path)
    if target["eg_payload_sha256"] == STOCK_EG_PAYLOAD_SHA256:
        return
    record = record or eg_path
    saved = read(record)
    if saved["eg_payload_sha256"] != target["eg_payload_sha256"] or not _has_camera_record(record, saved):
        raise ValueError(
            "This firmware holds mods, and no backup record shows that it was read from a camera. "
            "Recovery only writes Nikon's original or a backup back. To install mods, make a backup first."
        )


def _prepare_explicit_recovery_eg(
    eg_path: Path, session_dir: Path, *, expected_payload_sha256: str | None = None,
    expected_eg_sha256: str | None = None,
) -> tuple[Path, bytes]:
    """Check the actual bytes. A local capture receipt cannot authorize CRC synthesis."""
    if (eg_path.parent / MANIFEST_FILE).is_file():
        check_manifest(eg_path, eg_path.read_bytes())
    with eg_path.open("rb") as src:
        size = os.fstat(src.fileno()).st_size
        if size == NOR_FULL_SIZE:
            src.seek(NOR_EG_BASE)
        elif size not in (EG_FULL_SIZE, EG_PAYLOAD_SIZE):
            raise ValueError("Expected a Zf EG or a 128 MiB NOR backup")
        raw = src.read(min(size, EG_FULL_SIZE))
        if len(raw) != min(size, EG_FULL_SIZE):
            raise ValueError("Incomplete EG read")
    meta = _classify_eg_slice(raw)
    digest = meta["eg_payload_sha256"]
    _has_camera_record(eg_path, meta)
    ref = EG_REFERENCES.get(digest)
    if expected_payload_sha256 is not None and digest != expected_payload_sha256.strip().lower():
        raise ValueError("EG payload differs from the supplied SHA-256 reference")
    if meta["eg_version"] == "invalid":
        raise ValueError("Expected three matching Zf 03.01.xx version records")
    if not meta["eg_crc16_ok"]:
        if ref is None and expected_payload_sha256 is None:
            raise ValueError("EG CRC missing or invalid and payload unverified. Recovery blocked.")
        raw = raw[:EG_PAYLOAD_SIZE] + int(meta["eg_computed_crc16"], 16).to_bytes(2, "big")
        print(f"[RECOVERY] Verified payload. CRC {meta['eg_crc16_trailer_status']} -> "
              f"{meta['eg_computed_crc16']} on copy only.", flush=True)
    if binascii.crc_hqx(raw, 0) or (ref and sha256_bytes(raw) != ref["member"]):
        raise ValueError("Recovery copy failed reference verification")
    if expected_eg_sha256 is not None and sha256_bytes(raw) != expected_eg_sha256.strip().lower():
        raise ValueError("The firmware file changed after the check. Run the check again.")
    # Pin even a valid external file before a potentially long USB operation.
    out = session_dir / "target-recovery.eg.bin"
    patiently(lambda: out.unlink(missing_ok=True))  # our own copy from an earlier check of this session
    with out.open("xb") as dst:
        dst.write(raw)
    if not file_holds(out, raw):
        raise ValueError("Recovery copy failed disk verification")
    return out, raw


def cmd_flash_eg(args: argparse.Namespace) -> int:
    tty = find_tty(args.tty)
    sapp_bin = find_sapp_binary(args.sapp)
    backup_dir = args.backup_dir.expanduser()
    explicit_eg = _expand_path(args.eg)
    repacker_cli = _expand_path(args.repacker_cli)
    explicit_stock_eg = _expand_path(args.stock_eg)
    status = probe_camera(tty, sapp_bin)

    if args.skip_backup and (explicit_eg is None or args.backup_session is not None or args.repacker_cli is not None):
        raise ValueError("--skip-backup is only for recovery with --eg. Mods always need a verified backup.")
    if args.skip_backup and args.apply:
        _refuse_mods_without_a_record(explicit_eg, _expand_path(args.camera_record))
    if args.snor is not None and not args.skip_backup:
        raise ValueError("--snor is only for recovery: use it with --skip-backup and --eg.")
    if args.expected_rest and (args.apply or args.snor is not None or not args.skip_backup):
        raise ValueError("--expected-rest only checks the firmware after a write: use it with --skip-backup and "
                         "--eg, without --apply and --snor.")
    # Step 1: Mandatory Round 1 Pre-Write Backup & Validation (BOTH full 128 MiB NOR and SNOR_USER)
    with _keep_system_awake():
        return _cmd_flash_eg_inner(args, tty, sapp_bin, backup_dir, explicit_eg, repacker_cli, explicit_stock_eg, status)


def _cmd_flash_eg_inner(
    args: argparse.Namespace,
    tty: str,
    sapp_bin: Path | None,
    backup_dir: Path,
    explicit_eg: Path | None,
    repacker_cli: Path | None,
    explicit_stock_eg: Path | None,
    status: dict,
) -> int:
    if args.skip_backup:
        backup = read_for_recovery(tty, sapp_bin, status, backup_dir, args.expected_rest)
    elif args.backup_session is not None:
        backup = reuse_backup(args.backup_session, tty, sapp_bin, status)
    elif status.get("protocol") == "rev43-usb-shell":
        with _reading("backup"):
            backup = backup_and_validate_rev43(tty, backup_dir)
    else:
        if sapp_bin is None:
            raise RuntimeError("SAP1 camera detected but `sapp` binary is missing.")
        if not status.get("supports_nor_pull"):
            raise RuntimeError(
                "Mandatory NOR + SNOR_USER backup requires `nor-pull` (0x34), which is disabled on the "
                "currently booted SAPPLED.BIN. Stage the bundled ZFlashCore v0.2.1 (--dev-extract) "
                "SAPPLED.BIN to your SD card, reboot into SAPP (i + Delete + OK), and retry."
            )
        backup = backup_sap1(
            sapp_bin, tty, backup_dir, supports_nor_hash=bool(status.get("supports_nor_hash"))
        )
    if not args.skip_backup and args.backup_session is None:
        verify_backup(Path(backup["backup_dir"]), tty, sapp_bin, status)

    session_dir = Path(backup["backup_dir"]) if backup else backup_dir.resolve()
    session_dir.mkdir(parents=True, exist_ok=True)

    # Step 2: Resolve or Build Target zf-mods EG
    build_receipt = None
    if explicit_eg is None and (args.expected_eg_sha256 or getattr(args, "expected_payload_sha256", None)):
        raise ValueError("--expected-payload-sha256 and --expected-eg-sha256 require --eg")
    if explicit_eg is not None:
        eg_path, target_eg_bytes = _prepare_explicit_recovery_eg(
            explicit_eg,
            session_dir,
            expected_payload_sha256=getattr(args, "expected_payload_sha256", None),
            expected_eg_sha256=args.expected_eg_sha256,
        )
    else:
        if repacker_cli is None:
            raise ValueError("Provide either --eg FILE or --repacker-cli PATH with --banks.")
        live = backup["validation_round1"].get("eg_version")
        if live == "invalid":
            raise RuntimeError(
                "The backup is saved, but the camera does not hold a complete C 3.01 firmware. "
                "If it runs another version, update it to C 3.01 with Nikon's file first. "
                "If an earlier write was interrupted, use Recovery instead of Install."
            )
        # Starting file: explicit --stock-eg, else the camera's own EG if it is stock, else an older stock
        # backup, else the camera's modded EG. The repacker rebuilds Nikon's original from a modded EG and
        # accepts it only if its SHA-256 is Nikon's.
        stock_src: Path | None = explicit_stock_eg
        if stock_src is None and backup and backup["validation_round1"].get("eg_is_stock_c301"):
            stock_src = Path(backup["eg_before_file"])
            print(f"[STOCK] Using freshly backed-up stock C 3.01 EG from camera ({stock_src.name}).", flush=True)
        if stock_src is None:
            stock_src = find_stock_backup_in_dir(backup_dir)
            if stock_src is not None:
                print(f"[STOCK] Camera is already modded; auto-found verified stock C 3.01 backup: {stock_src}", flush=True)
        if stock_src is None:
            stock_src = Path(backup["eg_before_file"])
            print(f"[STOCK] No stock backup found. Rebuilding Nikon's original from the modded backup: {stock_src}", flush=True)
        out_eg = session_dir / f"target-zf-mods-{args.version}.eg.bin"
        patiently(lambda: out_eg.unlink(missing_ok=True))  # our own output from an earlier check of this session
        build_receipt = _build_eg_via_repacker(
            repacker_cli,
            stock_src,
            args.banks,
            args.af or "",
            args.version,
            out_eg,
            args.keep_unknown_models,
            args.wifi_region,
        )
        eg_path = out_eg
        target_eg_bytes = eg_path.read_bytes()

    target_snor = None
    if args.snor is not None:
        target_snor = load_recovery_snor(
            _expand_path(args.snor), backup, allow_different=args.allow_different_snor,
            expected_sha256=args.expected_snor_sha256,
        )

    if args.expected_rest:
        _check_again(_checked_backup_nor(backup), {"eg": sha256_bytes(target_eg_bytes), **args.expected_rest})

    # Step 3: Flash + Round 2 Validation
    if status.get("protocol") == "rev43-usb-shell":
        res = _flash_eg_rev43_using_existing_backup(
            tty, backup, target_eg_bytes, apply=args.apply, target_snor=target_snor
        )
    else:
        if sapp_bin is None:
            raise RuntimeError("SAP1 `sapp` binary missing.")
        res = _flash_eg_sap1(
            sapp_bin,
            tty,
            status,
            backup,
            session_dir,
            eg_path,
            target_eg_bytes,
            apply=args.apply,
            target_snor=target_snor,
        )

    if build_receipt is not None:
        res["build"] = build_receipt
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


def cmd_restore_stock(args: argparse.Namespace) -> int:
    backup_dir = args.backup_dir.expanduser()
    stock_path = _expand_path(args.stock) if args.stock is not None else find_stock_backup_in_dir(backup_dir)
    if stock_path is None:
        raise RuntimeError(
            f"No verified stock C 3.01 camera backup found in {backup_dir}. "
            "Run Backup Camera NOR + SNOR on a stock C 3.01 camera (or point Backup Folder to your saved stock backup)."
        )
    stock_eg_bytes = extract_stock_eg_bytes(stock_path)
    tty = find_tty(args.tty)
    sapp_bin = find_sapp_binary(args.sapp)
    status = probe_camera(tty, sapp_bin)
    with _keep_system_awake():
        if status.get("protocol") == "rev43-usb-shell":
            with _reading("backup"):
                backup = backup_and_validate_rev43(tty, backup_dir)
            verify_backup(Path(backup["backup_dir"]), tty, sapp_bin, status)
            res = _flash_eg_rev43_using_existing_backup(
                tty, backup, stock_eg_bytes, apply=args.apply
            )
        else:
            if sapp_bin is None:
                raise RuntimeError("SAP1 `sapp` binary missing.")
            if not status.get("supports_nor_pull"):
                raise RuntimeError(
                    "Mandatory NOR + SNOR_USER backup requires `nor-pull` (0x34). Stage the bundled "
                    "ZFlashCore v0.2.1 (--dev-extract) SAPPLED.BIN to SD, reboot into SAPP, and retry."
                )
            backup = backup_sap1(
                sapp_bin, tty, backup_dir, supports_nor_hash=bool(status.get("supports_nor_hash"))
            )
            verify_backup(Path(backup["backup_dir"]), tty, sapp_bin, status)
            sdir = Path(backup["backup_dir"])
            sdir.mkdir(parents=True, exist_ok=True)
            eg_tmp = sdir / "stock-c301-restore.eg.bin"
            eg_tmp.write_bytes(stock_eg_bytes)
            res = _flash_eg_sap1(
                sapp_bin,
                tty,
                status,
                backup,
                sdir,
                eg_tmp,
                stock_eg_bytes,
                apply=args.apply,
            )
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


def cmd_stage_sappled(args: argparse.Namespace) -> int:
    try:
        return _stage_sappled(args)
    except OSError as exc:
        if not _unreachable(exc):
            raise
        raise RuntimeError(f"{NO_CARD}\n{exc}") from exc


def _stage_sappled(args: argparse.Namespace) -> int:
    card = args.card.expanduser().resolve()
    if not card.is_dir():
        raise FileNotFoundError(errno.ENOENT, "SD card mount not found", str(card))
    src = _expand_path(args.sappled) or _bundled_file("SAPPLED.BIN")
    if not src.is_file():
        raise FileNotFoundError(f"SAPPLED.BIN not found: {src}")
    src_bytes = src.read_bytes()
    src_sha = sha256_bytes(src_bytes)
    if args.sappled is None and src_sha != SAPPLED_SHA256:
        raise RuntimeError("The SAPPLED.BIN of this app is damaged or was replaced. Download the app again.")
    dst = card / "SAPPLED.BIN"
    others = sorted(
        e.name for e in card.iterdir()
        if e.name.upper().startswith("SAPPLED") and e.name.upper().endswith(".BIN") and e.name.upper() != "SAPPLED.BIN"
    )
    if others:
        raise RuntimeError(
            "The card holds another SAPP file and the camera could start that one: "
            + ", ".join(others)
            + ". Format the card in this app, or on the computer as exFAT with Master Boot Record, or remove the file. Then try again."
        )
    try:
        with dst.open("wb") as out:
            out.write(src_bytes)
            out.flush()
            os.fsync(out.fileno())
        dst_sha = sha256_file(dst)
        if src_sha != dst_sha:
            raise RuntimeError(f"SAPPLED.BIN SHA-256 mismatch after copy: {dst_sha} != {src_sha}")
    except BaseException:
        with suppress(OSError):
            dst.unlink(missing_ok=True)
        raise

    cleaned = []
    for entry in sorted(card.iterdir()):
        if entry.is_file() and entry.name.startswith("._"):
            upper = entry.name.upper()
            if upper == "._SAPPLED.BIN" or upper.startswith("._Z_F_"):
                try:
                    entry.unlink()
                    cleaned.append(str(entry))
                except OSError:
                    pass
    res = {
        "staged": True,
        "card": str(card),
        "dest": str(dst),
        "bytes": dst.stat().st_size,
        "sha256": dst_sha,
        "cleaned_sidecars": cleaned,
    }
    print(f"[SD STAGE OK] Copied SAPPLED.BIN ({res['bytes']:,} B, SHA-256={dst_sha[:16]}...) -> {dst}", flush=True)
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


def _folder_failed(exc: BaseException, args: argparse.Namespace) -> bool:
    """Did the job end because its backup folder was removed or refused?"""
    if "Nothing was written" in str(exc) and isinstance(exc.__cause__, (OSError, FolderError)):
        exc = exc.__cause__  # wrapped by the write guard
    if isinstance(exc, FolderError):
        return True
    folders = [f for f in (getattr(args, "backup_dir", None), getattr(args, "backup_session", None)) if f]
    if not (_unreachable(exc) and folders):
        return False
    if exc.filename is None:
        return True
    name = os.path.realpath(os.fsdecode(exc.filename))
    return any(name.startswith(os.path.realpath(f.expanduser())) for f in folders)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="zf_sapp_usb.py",
        description=f"Keyless USB SAPP flasher & 128 MiB NOR validator for Nikon Zf C 3.01 (zf-mods {SUITE_VERSION}).",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("probe", help="Read-only camera probe (rev43 + SAP1)")
    sp.add_argument("--tty")
    sp.add_argument("--sapp", type=Path)
    sp.set_defaults(func=cmd_probe)

    sp = sub.add_parser("backup", help="Round 1 full 128 MiB NOR backup & validation")
    sp.add_argument("--backup-dir", type=Path, required=True)
    sp.add_argument("--tty")
    sp.add_argument("--sapp", type=Path)
    sp.set_defaults(func=cmd_backup)

    sp = sub.add_parser("verify-backup", help="Read the camera again and compare every byte with a fresh backup")
    sp.add_argument("--backup-session", type=Path, required=True)
    sp.add_argument("--tty")
    sp.add_argument("--sapp", type=Path)
    sp.set_defaults(func=cmd_verify_backup)

    sp = sub.add_parser("flash-eg", help="Round 1 backup -> build/verify zf-mods EG -> write -> Round 2 validation")
    sp.add_argument("--backup-dir", type=Path, required=True)
    sp.add_argument("--eg", type=Path, help="Explicit .eg.bin file to flash")
    sp.add_argument(
        "--skip-backup", action="store_true",
        help="Recovery only: write --eg back without a backup. Reads the camera once. Never usable for mods.",
    )
    sp.add_argument(
        "--camera-record", type=Path, default=None,
        help="Recovery only: the backup file that --eg was copied from. Its receipt proves that it was on a camera.",
    )
    sp.add_argument(
        "--snor", type=Path, default=None,
        help="Recovery only: also write settings and calibration back from a backup of this same camera.",
    )
    sp.add_argument(
        "--allow-different-snor", action="store_true",
        help="Dangerous: accept a SNOR file that does not look like it is from this camera.",
    )
    sp.add_argument(
        "--backup-session", type=Path, default=None,
        help="Use this fresh backup folder instead of making a new one. The camera must still match it.",
    )
    sp.add_argument(
        "--expected-eg-sha256",
        help="Write --eg only if the whole file, with its checksum, has this SHA-256.",
    )
    sp.add_argument("--expected-snor-sha256", help="SHA-256 of the settings area that was checked")
    sp.add_argument(
        "--expected-rest", type=_rest,
        help="The final check of a write, made later: what the log of that write names after [AFTER WRITE].",
    )
    sp.add_argument(
        "--expected-payload-sha256",
        type=str,
        default=None,
        help="Independent payload SHA-256. Required for unknown images with missing or invalid CRC. Never use the suspect file itself as the reference.",
    )
    sp.add_argument("--repacker-cli", type=Path, help="Path to zf-repacker CLI binary for keyless bank build")
    sp.add_argument("--stock-eg", type=Path, help="Optional starting file: C 3.01 EG or 128 MiB NOR backup, stock or with mods")
    sp.add_argument("--banks", default="all", help="Comma-separated optional bank IDs, 'all', or 'minimum'")
    sp.add_argument("--af", default="", help="Comma-separated slot=variant AF overrides")
    sp.add_argument("--wifi-region", default="", help="Wi-Fi region to write, such as 4-6 (default: keep the camera's own)")
    sp.add_argument("--keep-unknown-models", action="store_true",
                    help="Leave AF models that are not from zf-mods as they are (default: overwrite them)")
    sp.add_argument("--version", default="03.01.00", help="Target EG version string (default: 03.01.00)")
    sp.add_argument("--tty")
    sp.add_argument("--sapp", type=Path)
    sp.add_argument("--apply", action="store_true", help="Write to camera (default: preflight + Round 1 backup only)")
    sp.set_defaults(func=cmd_flash_eg)

    sp = sub.add_parser("restore-stock", help="Restore verified stock C 3.01 EG from camera backup")
    sp.add_argument("--stock", type=Path, default=None, help="Optional stock nor-full-128m.bin or eg2110_030100.bi (defaults to camera backup in --backup-dir)")
    sp.add_argument("--backup-dir", type=Path, required=True)
    sp.add_argument("--tty")
    sp.add_argument("--sapp", type=Path)
    sp.add_argument("--apply", action="store_true")
    sp.set_defaults(func=cmd_restore_stock)

    sp = sub.add_parser("stage-sappled", help="Copy SAPPLED.BIN to SD Slot 1 root and verify SHA-256")
    sp.add_argument("card", type=Path)
    sp.add_argument("--sappled", type=Path)
    sp.set_defaults(func=cmd_stage_sappled)

    args = p.parse_args(argv)
    _WriteGuard.entered = False
    if getattr(args, "apply", False):
        sys.stdout, sys.stderr = _DetachedOutput(sys.stdout), _DetachedOutput(sys.stderr)
    try:
        with nullcontext() if args.func is cmd_stage_sappled else _only_one_job():
            return int(args.func(args))
    except (OSError, ValueError, RuntimeError) as exc:
        if isinstance(exc, BootChanged):
            _note_boot_changed(args.backup_dir)
        first = f"{NO_FOLDER}\n" if _folder_failed(exc, args) else ""
        sys.stderr.write(f"error: {first}{exc}\n")
        if getattr(args, "apply", False) and not _WriteGuard.entered:
            sys.stderr.write("Nothing was written to the camera.\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
