"""Native CDC-ACM USB transport for sappOS-zf (`rev43 usb-shell ZF-min` / `ZF-stage3`).

Provides zero-dependency hardware-CRC-verified:
  - Read-only device probe (`ver`, `nor id`, `nor stat`)
  - Round 1 pre-write full 128 MiB NOR backup & hardware cross-validation
  - Bounded 64 KiB unit flashing strictly inside EG units 22..1229 (hard wall protecting boot 0..21 and upper NOR 1230..2047)
  - Round 2 post-write full 128 MiB NOR readback & byte-for-byte validation
"""

from __future__ import annotations

import binascii
import contextlib
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import stat
import struct
import sys
import tempfile
import time
import zlib

try:
    import fcntl
    import termios
    import tty
    HAS_POSIX_TTY = True
except ImportError:
    fcntl = None  # type: ignore[assignment]
    termios = None  # type: ignore[assignment]
    tty = None  # type: ignore[assignment]
    HAS_POSIX_TTY = False

try:
    from .constants import (
        EG_FULL_SIZE,
        EG_PAYLOAD_SIZE,
        EG_UNIT,
        NOR_BOOT_SIZE,
        NOR_EG_BASE,
        NOR_FULL_SIZE,
        NOR_SNOR_USER_BASE,
        NOR_SNOR_USER_SIZE,
        STOCK_EG_PAYLOAD_SHA256,
        SUITE_VERSION,
    )
except ImportError:
    from constants import (
        EG_FULL_SIZE,
        EG_PAYLOAD_SIZE,
        EG_UNIT,
        NOR_BOOT_SIZE,
        NOR_EG_BASE,
        NOR_FULL_SIZE,
        NOR_SNOR_USER_BASE,
        NOR_SNOR_USER_SIZE,
        STOCK_EG_PAYLOAD_SHA256,
        SUITE_VERSION,
    )

ZF_REV43_VERSIONS = (
    b"rev43 usb-shell ZF-min",
    b"rev43 usb-shell ZF-stage3",
)

NOR_EG_UNITS_START = NOR_EG_BASE // EG_UNIT  # 22 (0x00160000)
NOR_EG_END_ALIGNED = ((NOR_EG_BASE + EG_FULL_SIZE + EG_UNIT - 1) // EG_UNIT) * EG_UNIT  # 0x04CE0000
NOR_EG_UNITS_END = NOR_EG_END_ALIGNED // EG_UNIT  # 1230 (exclusive -> units 22..1229)
PULL_CHUNK_BYTES = 16 * 1024 * 1024  # 16 MiB chunks (8 chunks = 128 MiB)
HASH_STEP_BYTES = 4 * 1024 * 1024
# Called with the number of bytes read so far, about once per MiB. Set by the caller.
on_read = None


CHANGED_BACKUP = "The backup files changed after they were compared with the camera. Make a new backup."
CHANGED_CAMERA = "The camera changed after the check. Run the check again."
BAD_BLOCK = "A block does not match after writing. Do not start the camera normally. Use Recovery."
BAD_FINAL_CHECK = (
    "The final check found a difference. Do not start the camera normally. "
    "Leave it switched on in SAPP and read it again once. If it still differs, use Recovery."
)
BAD_OTHER_AREA = (
    "The final check found a difference outside the firmware. Do not start the camera normally. "
    "Leave it switched on in SAPP and use Recovery."
)
# The app looks for "difference outside the firmware" in this line and in BAD_OTHER_AREA.
ALSO_OUTSIDE = "There is also a difference outside the firmware and the settings."
BAD_SETTINGS = (
    "The final check found a difference, and the settings may be wrong too. Do not start the camera normally. "
    "Leave it switched on in SAPP and use the advanced recovery with both files. "
    "If another camera is connected now, connect the first one again."
)
BOOT_CHANGED = (
    "The bootloader has changed. Do not switch the camera off, do not take the battery out and do not "
    "unplug USB. Without its bootloader the camera may never start again, not even in SAPP."
)
FLASH_ERROR = (
    "The camera reports that a flash operation failed earlier. While the green lamp shows 5 blinks, "
    "wait and do not touch the battery. Then take it out for 10 seconds and start SAPP again. Repeat this step "
    "only if nothing was written yet. If this message comes back, do not write to this camera."
)


SILENT = (
    "The camera stopped answering over USB. While the green lamp shows 5 blinks, wait and do not "
    "touch the battery. Otherwise leave it on and try another cable or USB port first, without a hub. If it "
    "still does not answer, take the battery out for 10 seconds and start SAPP again with i + Delete + OK."
)
LOST = (
    "The USB connection broke off. Look at the green lamp first. With 5 blinks, wait and touch neither the "
    "battery nor the cable; if the cable is already out, plug it back in. With 2 or 3 blinks, leave the camera "
    "on, plug the cable directly into the computer, without a hub, and check the connection again. "
    "Repeat this step only if nothing was written yet."
)


class Rev43ProtocolError(RuntimeError):
    """Raised on framing, CRC, or safety-wall violations on the rev43 USB shell."""


def anchor_parts(name: str) -> list[str]:
    """The parts of the flash in an anchor block. The last firmware block also holds the padding."""
    return ["eg", "padding"] if name == "eg_unit_1229" else [name.split("_")[0]]


class Mismatch(Rev43ProtocolError):
    """A check ran to its end and found a difference. Any other error means that it could not run."""
    def __init__(self, text, parts=()):
        super().__init__(text)
        self.parts = tuple(parts)  # of the flash, where it is known


def _is_char_device(path: str) -> bool:
    try:
        return stat.S_ISCHR(os.stat(path).st_mode)
    except OSError:
        return False


def _sha256_bytes(data: bytes | memoryview) -> str:
    return hashlib.sha256(data).hexdigest()


def patiently(action):
    """Windows cannot open, replace, rename or delete a file that another program, such as a virus scanner, uses.

    Try again for up to three seconds, but only after these errors: access denied, sharing or lock violation.
    """
    end = time.monotonic() + 3
    while True:
        try:
            return action()
        except PermissionError as exc:
            # Python's open() reports all three as "permission denied", without the number from Windows.
            if os.name != "nt" or exc.winerror not in (None, 5, 32, 33) or time.monotonic() > end:
                raise
        time.sleep(0.1)


def write_text(path: Path, text: str) -> None:
    """Text files are the same on every system. A checksum tool does not find names that end with CR."""
    path.write_bytes(text.encode("utf-8"))


def file_holds(path: Path, data) -> bool:
    """Read a file back and compare it with `data`, piece by piece."""
    view = memoryview(data)
    pos = 0
    with path.open("rb") as src:
        while chunk := src.read(1 << 20):
            if chunk != bytes(view[pos:pos + len(chunk)]):
                return False
            pos += len(chunk)
    return pos == len(view)


def _crc32_hex(data: bytes | memoryview) -> str:
    return f"{zlib.crc32(data) & 0xFFFFFFFF:08x}"


class Rev43Channel:
    """Bounded nonblocking CDC-ACM channel for sappOS-zf rev43 usb-shell."""

    def __init__(self, fd, *, timeout: float = 120.0) -> None:
        self.fd = fd
        self.timeout = timeout
        self.buffer = bytearray()
        self.version = b""
        self.serial = not isinstance(fd, int)
        if not self.serial:
            os.set_blocking(self.fd, False)

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        deadline = time.monotonic() + self.timeout
        while view:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or (not self.serial and not select.select([], [self.fd], [], remaining)[1]):
                raise Rev43ProtocolError(f"{SILENT}\nUSB write stalled")
            try:
                if self.serial:
                    written = self.fd.write(view[:65536])
                else:
                    written = os.write(self.fd, view[:65536])
            except BlockingIOError:
                continue
            except OSError as exc:
                # pySerial's write timeout is an OSError, too, but the port is still there.
                reason = SILENT if type(exc).__name__ == "SerialTimeoutException" else LOST
                raise Rev43ProtocolError(f"{reason}\n{exc}") from exc
            if written <= 0:  # Windows cancels a write when the cable is pulled
                raise Rev43ProtocolError(f"{LOST}\nUSB write returned 0 bytes")
            view = view[written:]
            deadline = time.monotonic() + self.timeout

    def exact(self, n: int) -> bytes:
        if not 0 <= n <= 65536:
            raise ValueError("bounded read size required (0..65536)")
        deadline = time.monotonic() + self.timeout
        while len(self.buffer) < n:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or (not self.serial and not select.select([self.fd], [], [], remaining)[0]):
                raise Rev43ProtocolError(f"{SILENT}\nUSB read stalled")
            try:
                room = 65536 - len(self.buffer)
                if self.serial:
                    chunk = self.fd.read(min(room, self.fd.in_waiting or 1))
                else:
                    chunk = os.read(self.fd, room)
            except BlockingIOError:
                continue
            except OSError as exc:
                raise Rev43ProtocolError(f"{LOST}\n{exc}") from exc
            if not chunk:
                if self.serial:
                    continue  # pySerial returns nothing after its own short timeout and raises after a disconnect
                raise Rev43ProtocolError(f"{LOST}\nUSB stream disconnected")
            self.buffer.extend(chunk)
            deadline = time.monotonic() + self.timeout
        out = bytes(self.buffer[:n])
        del self.buffer[:n]
        return out

    def line(self) -> bytes:
        out = bytearray()
        for _ in range(256):
            out.extend(self.exact(1))
            if out.endswith(b"\r\n"):
                line = bytes(out[:-2])
                if line.startswith(b"ERR "):
                    raise Rev43ProtocolError(line.decode("ascii", errors="replace"))
                return line
        raise Rev43ProtocolError("device text line exceeded 256 bytes or lacked CRLF")

    def prompt(self) -> None:
        if self.exact(2) != b"> ":
            raise Rev43ProtocolError("missing '> ' shell prompt")

    def text_response(self, *, max_bytes: int = 4096) -> bytes:
        out = bytearray()
        for _ in range(max_bytes):
            out.extend(self.exact(1))
            if out == b"> " or out.endswith(b"\r\n> "):
                return bytes(out)
        raise Rev43ProtocolError("text response exceeded bound")

    def hello(self) -> str:
        banner = self.text_response()
        expected = next((v for v in ZF_REV43_VERSIONS if v in banner), None)
        if expected is None:
            raise Rev43ProtocolError(f"not a ZF rev43 usb-shell banner: {banner[:120]!r}")
        self.version = expected
        nonce = secrets.token_hex(4).encode("ascii")
        self.write(b"ver " + nonce + b"\n")
        for _ in range(8):
            reply = self.text_response()
            if expected in reply and b"NOR only" in reply and (b"nonce=" + nonce + b"\r\n") in reply:
                return expected.decode("ascii")
            if b"ZF " + expected in reply:
                nonce = secrets.token_hex(4).encode("ascii")
                self.write(b"ver " + nonce + b"\n")
                continue
        raise Rev43ProtocolError("ZF rev43 ver/nonce handshake failed")

    def command_text(self, cmd: str) -> str:
        self.write((cmd.strip() + "\n").encode("ascii"))
        return self.text_response().decode("ascii", errors="replace").strip()

    def nor_id(self) -> str:
        text = self.command_text("nor id")
        for ln in text.splitlines():
            s = ln.strip()
            if s.startswith("JEDEC "):
                return s
        return text

    def nor_stat(self) -> tuple[str, bool]:
        text = self.command_text("nor stat")
        poisoned = "poisoned=0" not in text
        return text, poisoned

    def nor_hash(self, offset: int, length: int) -> str:
        if offset < 0 or length <= 0 or offset + length > NOR_FULL_SIZE:
            raise ValueError("NOR hash range outside 128 MiB window")
        text = self.command_text(f"nor hash 0x{offset:x} 0x{length:x}")
        m = re.search(r"NOR CRC ([0-9a-f]{8})\b", text)
        if not m:
            raise Rev43ProtocolError(f"unexpected nor hash response: {text!r}")
        return m.group(1)

    def nor_pull_bytes(self, offset: int, length: int) -> tuple[bytearray, str]:
        if offset < 0 or length <= 0 or offset + length > NOR_FULL_SIZE:
            raise ValueError("NOR pull range outside 128 MiB window")
        self.write(f"nor pull 0x{offset:x} 0x{length:x}\n".encode("ascii"))
        size_line = self.line()
        m = re.fullmatch(rb"SIZE ([0-9]+)", size_line)
        if not m:
            raise Rev43ProtocolError(f"expected SIZE line, got {size_line!r}")
        size = int(m.group(1))
        if size != length:
            raise Rev43ProtocolError(f"device SIZE {size} != requested {length}")

        buf = bytearray(size)
        view = memoryview(buf)
        pos = 0
        crc = 0
        while pos < size:
            chunk = self.exact(min(65536, size - pos))
            n = len(chunk)
            view[pos : pos + n] = chunk
            crc = zlib.crc32(chunk, crc)
            pos += n
            if on_read is not None and pos % (1 << 20) == 0:
                on_read(offset + pos)
        if self.exact(2) != b"\r\n":
            raise Rev43ProtocolError("missing CRLF boundary after nor pull stream")
        done_line = self.line()
        dm = re.fullmatch(rb"DONE ([0-9a-f]{8})", done_line)
        if not dm:
            raise Rev43ProtocolError(f"expected DONE CRC after nor pull, got {done_line!r}")
        self.prompt()
        wire_crc = int(dm.group(1), 16)
        local_crc = crc & 0xFFFFFFFF
        if wire_crc != local_crc:
            raise Rev43ProtocolError(
                f"nor pull CRC mismatch at 0x{offset:x}: local={local_crc:08x} wire={wire_crc:08x}"
            )
        return buf, f"{local_crc:08x}"

    def nor_push_unit(self, offset: int, unit_bytes: bytes, expected_old_crc: str, *, allow_snor: bool = False) -> str:
        """Erase and program one 64 KiB unit. EG only, plus the settings area in a SNOR recovery."""
        if len(unit_bytes) != EG_UNIT:
            raise ValueError(f"nor_push_unit requires exactly {EG_UNIT} bytes")
        if offset % EG_UNIT != 0:
            raise ValueError(f"offset 0x{offset:x} not 64 KiB aligned")
        in_eg = NOR_EG_BASE <= offset < NOR_EG_END_ALIGNED
        in_snor = allow_snor and NOR_SNOR_USER_BASE <= offset < NOR_FULL_SIZE
        if not (in_eg or in_snor):
            raise Rev43ProtocolError(
                f"SAFETY BLOCK: refused NOR write outside the allowed units (offset=0x{offset:x})"
            )
        if len(expected_old_crc) != 8:
            raise ValueError("expected_old_crc must be 8 hex chars")
        int(expected_old_crc, 16)

        new_crc = _crc32_hex(unit_bytes)
        cmd = f"nor push 0x{offset:x} {EG_UNIT} {expected_old_crc} crc={new_crc}\n".encode("ascii")
        self.write(cmd)

        while True:
            ln = self.line()
            rm = re.fullmatch(rb"READY ([0-9]+)", ln)
            if rm:
                if int(rm.group(1)) != EG_UNIT:
                    raise Rev43ProtocolError(f"READY size mismatch: {ln!r}")
                break
            if b"type the unit hash again to confirm:" in ln:
                self.write((expected_old_crc + "\n").encode("ascii"))
                continue

        self.write(unit_bytes)
        done_line = self.line()
        dm = re.fullmatch(rb"DONE ([0-9a-f]{8})", done_line)
        if not dm:
            raise Rev43ProtocolError(f"expected DONE CRC after nor push, got {done_line!r}")
        self.prompt()
        wire_crc = dm.group(1).decode("ascii")
        if wire_crc != new_crc:
            raise Rev43ProtocolError(
                f"nor push wire CRC mismatch at 0x{offset:x}: local={new_crc} wire={wire_crc}"
            )
        return wire_crc


def _normalize_windows_com(tty_path: str) -> str:
    """Normalize COM3 / com10 / \\\\.\\COM10 -> '\\\\.\\COMn' (matching ZFlashCli/tty_windows.go)."""
    raw = tty_path.strip()
    if raw.startswith("\\\\.\\"):
        raw = raw[4:]
    if not re.fullmatch(r"COM[1-9][0-9]*", raw, re.IGNORECASE):
        raise ValueError(f"Expected a Windows COM port (e.g. COM3 or COM10), got {tty_path!r}")
    return f"\\\\.\\{raw.upper()}"


@contextlib.contextmanager
def open_rev43_channel(tty_path: str, *, timeout: float = 120.0):
    if os.name == "nt":
        # pySerial opens the Windows COM handle exclusively using the \\.\COMn device namespace
        # so COM10 and higher work identically to COM1..COM9. Protocol and verification are shared.
        dev_path = _normalize_windows_com(tty_path)
        import serial
        with serial.Serial(
            dev_path,
            115200,
            timeout=min(timeout, 0.5),  # the channel counts the whole time itself
            write_timeout=timeout,
            xonxoff=False,
            rtscts=False,
            dsrdtr=False,
        ) as port:
            # pySerial asks for 4 KiB. A full queue would stop the camera between two reads.
            port.set_buffer_size(rx_size=1 << 20, tx_size=1 << 17)
            port.dtr = False
            port.reset_input_buffer()
            time.sleep(0.05)
            port.rts = True
            port.dtr = True
            try:
                yield Rev43Channel(port, timeout=timeout)
            finally:
                # After unplugging this fails, too. It must not hide the first error.
                with contextlib.suppress(OSError):
                    port.dtr = False
        return
    if not HAS_POSIX_TTY:
        raise RuntimeError("No supported serial transport")
    if not _is_char_device(tty_path):
        raise ValueError(f"not a character device: {tty_path}")
    open_flags = os.O_RDWR | getattr(os, "O_NOCTTY", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(tty_path, open_flags)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        tiocexcl = getattr(termios, "TIOCEXCL", None)
        if tiocexcl is not None:
            try:
                fcntl.ioctl(fd, tiocexcl)
            except OSError:
                pass
        tty.setraw(fd)
        attr = termios.tcgetattr(fd)
        attr[2] = (
            attr[2]
            & ~(termios.CSIZE | termios.PARENB | termios.CSTOPB | getattr(termios, "CRTSCTS", 0))
        ) | termios.CS8 | termios.CLOCAL | termios.CREAD
        attr[4] = attr[5] = termios.B115200
        termios.tcsetattr(fd, termios.TCSANOW, attr)
        termios.tcflush(fd, termios.TCIOFLUSH)
        # Explicit DTR edge resets any stale device CDC-ACM state cleanly
        tiocmbic = getattr(termios, "TIOCMBIC", None)
        tiocmbis = getattr(termios, "TIOCMBIS", None)
        tiocm_dtr = getattr(termios, "TIOCM_DTR", None)
        tiocm_rts = getattr(termios, "TIOCM_RTS", None)
        if None not in (tiocmbic, tiocmbis, tiocm_dtr, tiocm_rts):
            fcntl.ioctl(fd, tiocmbic, struct.pack("I", tiocm_dtr))
            time.sleep(0.05)
            fcntl.ioctl(fd, tiocmbis, struct.pack("I", tiocm_dtr | tiocm_rts))
        yield Rev43Channel(fd, timeout=timeout)
    finally:
        tiocmbic = getattr(termios, "TIOCMBIC", None)
        tiocm_dtr = getattr(termios, "TIOCM_DTR", None)
        if tiocmbic is not None and tiocm_dtr is not None:
            try:
                fcntl.ioctl(fd, tiocmbic, struct.pack("I", tiocm_dtr))
            except OSError:
                pass
        os.close(fd)


def detect_rev43_shell(tty_path: str, *, timeout: float = 2.5) -> dict | None:
    """Non-mutating probe: return device info if `tty_path` speaks sappOS-zf rev43 usb-shell, else None."""
    if os.name != "nt" and (not HAS_POSIX_TTY or not _is_char_device(tty_path)):
        return None
    try:
        with open_rev43_channel(tty_path, timeout=timeout) as ch:
            version = ch.hello()
            jedec = ch.nor_id()
            stat_text, poisoned = ch.nor_stat()
            return {
                "protocol": "rev43-usb-shell",
                "tty": tty_path,
                "model": "Zf",
                "version": version,
                "nor_id": jedec,
                "nor_stat": stat_text.splitlines()[0] if stat_text else "",
                "poisoned": poisoned,
                "unit_bytes": EG_UNIT,
                "nor_full_bytes": NOR_FULL_SIZE,
                "readable_flashes": ["NOR 128 MiB (0x00000000..0x08000000, 2048 x 64 KiB units)"],
                "history_active": False,
                "history_text": "rev43 usb-shell (direct 64 KiB NOR unit streaming; full NOR backup enabled)",
                "supports_nor_pull": True,
                "supports_plugin_install": True,
            }
    except Exception:
        return None


def _pull_full_nor_to_file(ch: Rev43Channel, out_path: Path, label: str) -> dict:
    """Pull all 128 MiB of NOR in 16 MiB wire-CRC-verified chunks and publish atomically."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    chunks_meta = []
    hasher = hashlib.sha256()
    total_crc = 0
    t0 = time.monotonic()

    with tempfile.NamedTemporaryFile(
        prefix="." + out_path.name + ".", suffix=".part", dir=out_path.parent, delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)
        try:
            for idx, off in enumerate(range(0, NOR_FULL_SIZE, PULL_CHUNK_BYTES), 1):
                chunk_bytes, wire_crc = ch.nor_pull_bytes(off, PULL_CHUNK_BYTES)
                tmp.write(chunk_bytes)
                hasher.update(chunk_bytes)
                total_crc = zlib.crc32(chunk_bytes, total_crc)
                chunks_meta.append(
                    {
                        "index": idx,
                        "offset": f"0x{off:08x}",
                        "bytes": PULL_CHUNK_BYTES,
                        "wire_crc32": wire_crc,
                    }
                )
                elapsed = time.monotonic() - t0
                mib = (off + PULL_CHUNK_BYTES) / (1024 * 1024)
                print(
                    f"[{label}] chunk {idx}/8 (0x{off:08x}..0x{off + PULL_CHUNK_BYTES:08x}, "
                    f"{mib:.0f}/128 MiB) wire_crc={wire_crc} ({elapsed:.1f}s)",
                    flush=True,
                )
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            patiently(lambda: os.replace(tmp_path, out_path))
        finally:
            tmp.close()  # Windows cannot delete our own open file, and that error would hide the first one
            patiently(lambda: tmp_path.unlink(missing_ok=True))

    return {
        "path": str(out_path),
        "bytes": NOR_FULL_SIZE,
        "sha256": hasher.hexdigest(),
        "crc32": f"{total_crc & 0xFFFFFFFF:08x}",
        "elapsed_s": round(time.monotonic() - t0, 2),
        "chunks": chunks_meta,
    }


# Release identities are independent of any camera, session path, or receipt.
EG_REFERENCES = json.loads(Path(__file__).with_name("eg-references.json").read_text(encoding="utf-8"))


def _classify_eg_slice(eg_full: bytes) -> dict:
    """Shared by both transports. Capture integrity is independent of EG identity."""
    if len(eg_full) not in (EG_FULL_SIZE, EG_PAYLOAD_SIZE):
        raise ValueError("Unexpected EG length")
    payload = memoryview(eg_full)[:EG_PAYLOAD_SIZE]
    digest = _sha256_bytes(payload)
    ref = EG_REFERENCES.get(digest)
    versions = [bytes(eg_full[i:i + 12]) for i in (0x14EAA8C, 0x4A9A5B2, 0x4B7A588)]
    coherent = len(set(versions)) == 1 and bool(re.fullmatch(rb"Ver\.03\.01\.[0-9]{2}", versions[0]))
    computed = binascii.crc_hqx(payload, 0)
    trailer = bytes(eg_full[EG_PAYLOAD_SIZE:])
    residue = binascii.crc_hqx(trailer, computed) if trailer else None
    if not trailer:
        status = "missing"
    elif residue == 0:
        status = "valid"
    elif trailer == b"\xff\xff":
        status = "erased_ffff"
    elif ref and ref.get("previous_crc") == trailer.hex():
        status = "stale"
    else:
        status = "mismatch"
    identity = "invalid_version" if not coherent else (
        ref["build"] if ref else "unknown"
    )
    eligible = coherent and (status == "valid" or ref is not None)
    return {
        "eg_full_sha256": _sha256_bytes(eg_full),
        "eg_payload_sha256": digest,
        "eg_payload_identity": identity,
        "eg_reference_match": ref is not None,
        "eg_stored_crc16": "0x" + trailer.hex() if trailer else None,
        "eg_computed_crc16": f"0x{computed:04x}",
        "eg_crc16_residue": f"0x{residue:04x}" if residue is not None else None,
        "eg_crc16_ok": status == "valid",
        "eg_crc16_trailer_status": status,
        "eg_version": versions[0].decode("ascii") if coherent else "invalid",
        "eg_is_stock_c301": digest == STOCK_EG_PAYLOAD_SHA256,
        "recovery_eligible": eligible,
        "recovery_requires_crc_seal": eligible and status != "valid",
    }


def check_eg(nor: bytes) -> dict:
    """Is the firmware in a full flash copy valid? Any version counts, not only C 3.01.

    The firmware repeats its version text. The last one ends right before the CRC-16, so the
    length of other versions follows from it.
    """
    region = memoryview(nor)[NOR_EG_BASE:NOR_SNOR_USER_BASE]
    found = [(m.start(), m.group()) for m in re.finditer(rb"Ver\.[0-9]{2}\.[0-9]{2}\.[0-9]{2}", region)]
    names = [name for _, name in found]
    best = max(set(names), key=names.count) if names else b""
    proof = None
    if _sha256_bytes(region[:EG_PAYLOAD_SIZE]) in EG_REFERENCES:
        proof = "known release"
    elif any(binascii.crc_hqx(region[:at + 15], 0) == 0 for at, name in found[-3:] if name == best):
        proof = "checksum"
    elif names.count(best) >= 3 and len(set(names)) == 1:
        proof = "version records"
    return {
        "eg_valid": proof is not None,
        "eg_valid_by": proof,
        "eg_found_version": best.decode("ascii")[4:] if proof else None,
    }


def _report_eg(meta: dict) -> None:
    print(f"[EG CHECK] identity={meta['eg_payload_identity']} trailer={meta['eg_crc16_trailer_status']} "
          f"recovery={'eligible' if meta['recovery_eligible'] else 'blocked'}", flush=True)


def camera_hash_all(raw: bytes, camera_hash, *, label: str) -> list[dict]:
    """Have the camera read its flash a second time and compare every byte range with the saved file.

    The transfer CRC only proves that the USB copy is complete. This second read also catches a
    bad flash read. `camera_hash(offset, length)` returns the camera's own CRC-32.
    """
    checks = []
    total = NOR_FULL_SIZE // HASH_STEP_BYTES
    print(f"[{label}] Camera is re-reading all 128 MiB to confirm the saved file...", flush=True)
    for idx in range(total):
        off = idx * HASH_STEP_BYTES
        disk = _crc32_hex(memoryview(raw)[off : off + HASH_STEP_BYTES])
        live = camera_hash(off, HASH_STEP_BYTES)
        if disk != live:
            raise RuntimeError(
                f"{label}: the saved file differs from the camera at 0x{off:08x} "
                f"(file {disk}, camera {live}). Do not use this backup. Run it again."
            )
        checks.append({"offset": f"0x{off:08x}", "bytes": HASH_STEP_BYTES, "crc32": live, "match": True})
        print(f"[{label}] confirmed {idx + 1} of {total}", flush=True)
        print(f"[CONFIRM {idx + 1}/{total}]", file=sys.stderr, flush=True)
    return checks


def compare_with_camera(nor_path: Path, read_camera) -> dict:
    """Read the whole camera again and compare it with the saved file, byte by byte.

    `read_camera(offset, length)` returns the bytes of a fresh transfer. Only one piece of each is in memory.
    """
    total = NOR_FULL_SIZE // PULL_CHUNK_BYTES
    digest = hashlib.sha256()
    with patiently(lambda: nor_path.open("rb")) as src:
        for idx in range(total):
            off = idx * PULL_CHUNK_BYTES
            fresh = read_camera(off, PULL_CHUNK_BYTES)
            saved = src.read(PULL_CHUNK_BYTES)
            if len(fresh) != PULL_CHUNK_BYTES or fresh != saved:
                wrong = [i for i in range(0, PULL_CHUNK_BYTES, EG_UNIT) if fresh[i:i + EG_UNIT] != saved[i:i + EG_UNIT]]
                unit = (off + wrong[0]) // EG_UNIT
                raise RuntimeError(
                    "The backup differs from the camera. Do not use it. Check the cable and make a new one.\n"
                    f"It differs from the camera in {len(wrong)} block(s), first in block {unit}."
                )
            digest.update(fresh)
            del fresh, saved  # before the next piece arrives
            print(f"[COMPARE] chunk {idx + 1}/{total} identical", flush=True)
    return {"bytes_compared": NOR_FULL_SIZE, "identical": True, "second_read_sha256": digest.hexdigest()}


def _validate_saved_nor_file(nor_path: Path, ch: Rev43Channel, *, label: str) -> dict:
    """Re-read saved 128 MiB NOR from disk, validate CRC/SHA/EG, and cross-check anchor units against live HW."""
    raw = nor_path.read_bytes()
    if len(raw) != NOR_FULL_SIZE:
        raise Rev43ProtocolError(f"{label}: expected {NOR_FULL_SIZE} B on disk, got {len(raw)} B")

    boot_slice = memoryview(raw)[0:NOR_EG_BASE]
    eg_region_slice = memoryview(raw)[NOR_EG_BASE:NOR_EG_END_ALIGNED]
    upper_slice = memoryview(raw)[NOR_EG_END_ALIGNED:NOR_FULL_SIZE]
    eg_full_bytes = memoryview(raw)[NOR_EG_BASE : NOR_EG_BASE + EG_FULL_SIZE]
    boot_non_blank = any(b not in (0x00, 0xFF) for b in boot_slice[:4096])

    # Independent hardware `nor hash` cross-check on 5 boundary units (Boot start/end, EG start/end, Upper start)
    anchors = [
        ("boot_unit_0", 0),
        ("boot_unit_21", 21),
        ("eg_unit_22", NOR_EG_UNITS_START),
        ("eg_unit_1229", NOR_EG_UNITS_END - 1),
        ("upper_unit_1230", NOR_EG_UNITS_END),
    ]
    anchor_checks = []
    for name, unit_idx in anchors:
        off = unit_idx * EG_UNIT
        disk_crc = _crc32_hex(memoryview(raw)[off : off + EG_UNIT])
        hw_crc = ch.nor_hash(off, EG_UNIT)
        if disk_crc != hw_crc:
            raise Mismatch(
                f"{label}: HW cross-check failed on {name} (0x{off:x}): disk={disk_crc} != hw={hw_crc}",
                anchor_parts(name),
            )
        anchor_checks.append({"name": name, "unit": unit_idx, "offset": f"0x{off:08x}", "crc32": hw_crc, "match": True})

    hw_anchors_verified = bool(anchor_checks) and all(a["match"] for a in anchor_checks)
    return {
        "disk_readback_bytes": len(raw),
        "full_nor_sha256": _sha256_bytes(raw),
        "full_nor_crc32": _crc32_hex(raw),
        "boot_units_0_21_sha256": _sha256_bytes(boot_slice),
        "boot_units_0_21_crc32": _crc32_hex(boot_slice),
        "boot_non_blank": boot_non_blank,
        "eg_region_22_1229_sha256": _sha256_bytes(eg_region_slice),
        "eg_region_22_1229_crc32": _crc32_hex(eg_region_slice),
        **_classify_eg_slice(eg_full_bytes),
        "upper_nor_1230_2047_sha256": _sha256_bytes(upper_slice),
        "upper_nor_1230_2047_crc32": _crc32_hex(upper_slice),
        "hw_anchor_checks": anchor_checks,
        "hw_anchors_verified": hw_anchors_verified,
        "backup_capture_verified": boot_non_blank and hw_anchors_verified,
        "passed": boot_non_blank and hw_anchors_verified,
    }


# One session holds two full reads plus the separate parts (about 500 MB).
SESSION_FREE_BYTES = 700_000_000


def _make_unique_session_dir(backup_root: Path, prefix: str = "zf-nor-backup-") -> Path:
    try:
        return _new_session_dir(backup_root.expanduser().resolve(), prefix)
    except OSError as exc:
        raise RuntimeError(f"The app cannot write to this folder. Choose another one.\n{exc}") from exc


def _new_session_dir(root: Path, prefix: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(root).free
    if free < SESSION_FREE_BYTES:
        raise RuntimeError(
            "Not enough free space for the backup. Free some space or choose another folder.\n"
            f"{free // 1_000_000:,} MB free, {SESSION_FREE_BYTES // 1_000_000} MB needed in {root}"
        )
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for seq in range(100):
        cand = root / (f"{prefix}{stamp}" + (f"-{seq:02d}" if seq else ""))
        try:
            cand.mkdir()
            return cand
        except FileExistsError:
            continue
    raise FileExistsError(f"Could not allocate unique backup folder under {root}")


@contextmanager
def backup_session(backup_root: Path):
    """Give a backup its own folder. Rename the folder if the backup does not finish."""
    session = _make_unique_session_dir(backup_root)
    try:
        yield session
    except BaseException:
        failed = session.with_name(session.name.replace("zf-nor-backup-", "INCOMPLETE-do-not-use-"))
        try:
            patiently(lambda: session.rename(failed))
            print(f"[BACKUP FAILED] Unusable partial files are in {failed}", file=sys.stderr, flush=True)
        except OSError:
            pass
        raise


def write_verified(path: Path, data: bytes) -> None:
    """Write a file, flush it to the disk and read it back."""
    with patiently(lambda: path.open("wb")) as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    if not file_holds(path, data):
        raise RuntimeError(f"Saved file differs after writing: {path.name}")


MANIFEST_FILE = "SHA256.json"
# name -> (part of the camera flash, what the file is for, what Recovery can restore from it)
MANIFEST_ROLES = {
    "nor-full-128m.bin": (
        "whole flash", "Complete copy of the camera flash. Keep this file. It holds the firmware and the "
        "settings and calibration of this camera.", ["eg", "snor"]),
    "nor-bootloader-0x00000000.bin": (
        "bootloader", "Start-up code of the camera. For reference only. The app never writes it.", []),
    "eg-live-before.bin": (
        "EG (firmware)", "Firmware the camera had when this backup was made. Use it in Recovery to put that "
        "firmware back.", ["eg"]),
    "snor-user-0x05980000.bin": (
        "SNOR (settings and calibration)", "Settings and factory calibration of this one camera. Never use it "
        "on another camera.", ["snor"]),
    "nor-postverify-128m.bin": (
        "whole flash", "Complete copy of the camera flash after the write.", ["eg", "snor"]),
    "eg-live-after.bin": ("EG (firmware)", "Firmware the camera had after the write.", ["eg"]),
    "camera-before-recovery-UNVERIFIED.bin": (
        "whole flash", "Single read before a recovery. NOT a backup. Do not flash it.", []),
}


def write_manifest(session_dir: Path, hashes: dict[str, str]) -> None:
    """Save what each file is, its size and its SHA-256 beside the files."""
    path = session_dir / MANIFEST_FILE
    doc = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "format": "zf-mods-sha256-1", "camera": "Nikon Zf", "app_version": SUITE_VERSION, "files": {},
    }
    for name, digest in hashes.items():
        area, purpose, restores = MANIFEST_ROLES[name]
        doc["files"][name] = {
            "sha256": digest, "bytes": (session_dir / name).stat().st_size,
            "area": area, "purpose": purpose, "recovery": restores,
        }
    write_verified(path, (json.dumps(doc, indent=2) + "\n").encode())


def check_manifest(path: Path, data: bytes) -> None:
    """If a SHA256.json beside the file lists it, the file must still match."""
    manifest = path.with_name(MANIFEST_FILE)
    if not manifest.is_file():
        return
    doc = json.loads(manifest.read_text(encoding="utf-8"))
    files = doc.get("files") if isinstance(doc, dict) else None
    entry = files.get(path.name) if isinstance(files, dict) else None
    if isinstance(entry, dict) and entry.get("sha256") != _sha256_bytes(data):
        raise ValueError(f"The chosen file is damaged or was changed.\n{path.name} does not match its entry in {MANIFEST_FILE}.")


def backup_and_validate_rev43(tty_path: str, backup_root: Path) -> dict:
    """Pull all readable 128 MiB NOR into a fresh timestamped folder and run Round 1 validation."""
    with backup_session(backup_root) as session_dir:
        return _backup_rev43_into(tty_path, session_dir)


def _backup_rev43_into(tty_path: str, session_dir: Path) -> dict:
    nor_path = session_dir / "nor-full-128m.bin"
    boot_path = session_dir / "nor-bootloader-0x00000000.bin"
    eg_path = session_dir / "eg-live-before.bin"
    snor_path = session_dir / "snor-user-0x05980000.bin"

    with open_rev43_channel(tty_path, timeout=120.0) as ch:
        version = ch.hello()
        jedec = ch.nor_id()
        stat_text, poisoned = ch.nor_stat()
        if poisoned:
            raise Rev43ProtocolError(f"{FLASH_ERROR}\npoisoned=1 before the backup: {stat_text}")

        print(f"[BACKUP] Connected {version} ({jedec}) -> {session_dir}", flush=True)
        pull_info = _pull_full_nor_to_file(ch, nor_path, "BACKUP 128MiB")

        print("[VALIDATE ROUND 1] Re-reading backup from disk + HW anchor cross-check...", flush=True)
        val = _validate_saved_nor_file(nor_path, ch, label="PRE-WRITE VALIDATION")

    # Extract Bootloader, EG, and SNOR_USER slices from verified 128 MiB NOR backup
    raw = nor_path.read_bytes()
    view = memoryview(raw)
    boot_bytes = view[:NOR_BOOT_SIZE]
    eg_bytes = view[NOR_EG_BASE : NOR_EG_BASE + EG_FULL_SIZE]
    snor_bytes = view[NOR_SNOR_USER_BASE : NOR_SNOR_USER_BASE + NOR_SNOR_USER_SIZE]
    write_verified(boot_path, boot_bytes)
    write_verified(eg_path, eg_bytes)
    write_verified(snor_path, snor_bytes)
    if _sha256_bytes(eg_bytes) != val["eg_full_sha256"]:
        raise Rev43ProtocolError("Saved backup components differ from NOR")
    boot_sha = _sha256_bytes(boot_bytes)
    snor_sha = _sha256_bytes(snor_bytes)
    snor_non_blank = any(b not in (0x00, 0xFF) for b in snor_bytes)
    val["bootloader_sha256"] = boot_sha
    val["snor_user_sha256"] = snor_sha
    val["snor_user_bytes"] = len(snor_bytes)
    val["snor_user_non_blank"] = snor_non_blank
    val.update(check_eg(raw))
    val["passed"] = bool(val["passed"] and snor_non_blank)

    if pull_info["sha256"] != val["full_nor_sha256"]:
        raise Rev43ProtocolError("disk readback SHA-256 differs from streamed NOR pull SHA-256")
    if not val["passed"]:
        raise Rev43ProtocolError("Boot or SNOR_USER calibration region (0x05980000..0x08000000) read back blank")

    receipt = {
        "protocol": "rev43-usb-shell",
        "helper_version": SUITE_VERSION,
        "device_version": version,
        "nor_id": jedec,
        "nor_stat": stat_text.splitlines()[0] if stat_text else "",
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
        f"{val['full_nor_sha256']}  nor-full-128m.bin\n"
        f"{boot_sha}  nor-bootloader-0x00000000.bin\n"
        f"{val['eg_full_sha256']}  eg-live-before.bin\n"
        f"{snor_sha}  snor-user-0x05980000.bin\n",
    )
    write_manifest(session_dir, {
        "nor-full-128m.bin": val["full_nor_sha256"], "nor-bootloader-0x00000000.bin": boot_sha,
        "eg-live-before.bin": val["eg_full_sha256"], "snor-user-0x05980000.bin": snor_sha,
    })
    print(
        f"[VALIDATE ROUND 1 PASS] 128 MiB NOR + SNOR_USER backed up! NOR={val['full_nor_sha256'][:16]}... "
        f"SNOR_USER={snor_sha[:16]}... EG={val['eg_version']} CRC16_OK={val['eg_crc16_ok']} (5/5 HW anchors)",
        flush=True,
    )
    _report_eg(val)
    return receipt


def _passed_backup(backup: dict) -> tuple[Path, str]:
    """The file of a backup that passed, and the SHA-256 it must have."""
    val = backup["validation_round1"]
    if backup.get("recovery_read") is not True and not (backup.get("passed") is True and val.get("passed") is True
            and val.get("backup_capture_verified") is True and val.get("snor_user_non_blank") is True):
        raise ValueError("Mandatory pre-write camera backup did not pass")
    return Path(backup["full_nor_file"]), val["full_nor_sha256"]


def _checked_backup_nor(backup: dict) -> bytes:
    path, digest = _passed_backup(backup)
    raw = path.read_bytes()
    if len(raw) != NOR_FULL_SIZE or _sha256_bytes(raw) != digest:
        raise ValueError(CHANGED_BACKUP)
    return raw


def _record_post_hashes(session_dir: Path, post: dict) -> None:
    with (session_dir / "SHA256SUMS.txt").open("a", encoding="utf-8", newline="\n") as manifest:
        manifest.write(f"{post['full_nor_sha256']}  nor-postverify-128m.bin\n"
                       f"{post['eg_full_sha256']}  eg-live-after.bin\n")
    write_manifest(session_dir, {
        "nor-postverify-128m.bin": post["full_nor_sha256"], "eg-live-after.bin": post["eg_full_sha256"],
    })
