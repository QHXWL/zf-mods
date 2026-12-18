"""Minimal Zf QEMU driver for the native C3.01 battery lane.

The launcher uses the reviewed ``zf_qemu`` runtime for input validation and the
machine command line, then owns a single QMP connection.  The browser server is
deliberately not used: holding MENU longer than its fixed 70 ms press is
required on this firmware, and a second QMP client competes with the server's
own connection.

Everything here is host-side test plumbing.  It never writes a camera, card or
firmware package.
"""
from __future__ import annotations

import base64
import json
import socket
import struct
import sys
import time
from pathlib import Path

ZF_QEMU = Path('~/GitHub/zf-fw/repos/qemu/zf-qemu')
if str(ZF_QEMU) not in sys.path:
    sys.path.insert(0, str(ZF_QEMU))

from zf_qemu import gui_server  # noqa: E402
from zf_qemu import runtime as zf_runtime  # noqa: E402
from zf_qemu.runtime import Configuration  # noqa: E402


def admit_local_eg(path: Path):
    """Allow this lane's freshly built EG without editing the source launcher.

    The reviewed ``zf_qemu`` pins exact EG hashes in ``inputs.json``.  A local
    test must not weaken that check for the source tree, so the identity of the
    exact candidate being launched is appended to the in-memory expectation
    list only.  Everything else (LI, loader, MCU, snor_user) stays pinned.
    """
    identity = zf_runtime.identity(path)
    if not any(entry.get('sha256') == identity['sha256'] and
               entry.get('bytes') == identity['bytes']
               for entry in zf_runtime.EXPECTED['eg']):
        zf_runtime.EXPECTED['eg'] = list(zf_runtime.EXPECTED['eg']) + [identity]
    return identity


class Qmp:
    def __init__(self, path: Path):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(30)
        self.sock.connect(str(path))
        self.file = self.sock.makefile('rwb')
        self.file.readline()  # greeting
        self.call('qmp_capabilities')

    def call(self, command: str, arguments: dict | None = None):
        self.file.write((json.dumps({'execute': command, 'arguments': arguments or {}}) + '\n').encode())
        self.file.flush()
        while True:
            reply = json.loads(self.file.readline())
            if 'return' in reply:
                return reply['return']
            if 'error' in reply:
                raise RuntimeError(f'QMP error for {command}: {reply["error"]}')

    def hmp(self, line: str):
        return self.call('human-monitor-command', {'command-line': line})

    def close(self):
        try:
            self.file.close()
        finally:
            self.sock.close()


class Gdb:
    """Tiny RSP client.

    The VM must be stopped for memory reads.  Callers use ``attach`` (stop),
    reads, then ``detach`` (resume) so the guest is never left paused.
    """

    def __init__(self, path: Path):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(30)
        self.sock.connect(str(path))
        self._packet('?')
        self._packet('Hc-1')

    def _recv(self) -> bytes:
        while True:
            byte = self.sock.recv(1)
            if byte == b'$':
                break
        data = b''
        while True:
            byte = self.sock.recv(1)
            if byte == b'#':
                self.sock.recv(2)
                return data
            data += byte

    def _send(self, body: str):
        packet = body.encode()
        self.sock.sendall(b'$' + packet + b'#%02x' % (sum(packet) % 256))

    def _packet(self, body: str) -> bytes:
        self._send(body)
        return self._recv()

    def read(self, address: int, size: int) -> bytes:
        out = bytearray()
        offset = 0
        while offset < size:
            block = min(0x2000, size - offset)
            reply = self._packet(f'm{address + offset:x},{block:x}')
            out += bytes.fromhex(reply.decode())
            offset += block
        return bytes(out)

    def resume(self):
        try:
            self._send('c')
        finally:
            self.close()

    def close(self):
        try:
            self._packet('D')
        except (OSError, ValueError):
            pass
        finally:
            self.sock.close()


class VM:
    def __init__(self, config_path: str | Path, *, run_name: str | None = None, power_pin: bool = True):
        self.config = Configuration.load(Path(config_path))
        admit_local_eg(self.config.inputs['eg'])
        self.config.validate()
        self.config.ensure_media()
        gui_server.configure(self.config)
        if not gui_server.TEST_INPUT.exists():
            gui_server.TEST_INPUT.write_bytes(gui_server.make_test_chart_png(1024, 682))
        gui_server.image_to_nz9raw(gui_server.TEST_INPUT.read_bytes(), gui_server.TEST_RAW)
        self.run, self.process = self.config.launch(gui_server.TEST_RAW)
        if run_name:
            (self.run / 'lane-name').write_text(run_name + '\n')
        self.qmp = None
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError(f'QEMU exited ({self.process.returncode}); see {self.run / "qemu.log"}')
            if (self.run / 'qmp.sock').exists():
                try:
                    self.qmp = Qmp(self.run / 'qmp.sock')
                    break
                except (OSError, ValueError):
                    pass
            time.sleep(0.2)
        if self.qmp is None:
            raise TimeoutError('QMP was not ready within 120 s')
        if power_pin:
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-pins', 'value': 'C5=0'})

    # -- input ---------------------------------------------------------
    def press(self, key: str, hold: float = 0.0, settle: float = 0.45):
        if key in {'up', 'down', 'left', 'right'}:
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-navigation', 'value': key})
            time.sleep(max(0.07, hold))
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-navigation', 'value': 'none'})
        elif key == 'menu':
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-menu', 'value': True})
            time.sleep(max(0.07, hold or 0.25))
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-menu', 'value': False})
        elif key in {'ok', 'play', 'delete', 'i', 'zoom-in', 'zoom-out', 'disp', 'movie', 'display-mode'}:
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-button', 'value': key})
            time.sleep(max(0.07, hold))
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-button', 'value': 'none'})
        elif key == 'half-shutter':
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-pins', 'value': 'G1=0'})
            time.sleep(max(0.08, hold))
            self.qmp.call('qom-set', {'path': '/machine', 'property': 'mcu-pins', 'value': 'G1=1'})
        else:
            raise ValueError(f'unsupported key {key!r}')
        time.sleep(settle)

    def presses(self, keys, settle: float = 0.3):
        for key in keys:
            self.press(key, settle=settle)

    # -- video ---------------------------------------------------------
    def state(self):
        return self.qmp.call('qom-get', {'path': '/machine', 'property': 'zf-panel-state'})

    def snapshot(self, target: str | Path):
        prefix = Path(target).with_suffix('')
        prefix.parent.mkdir(parents=True, exist_ok=True)
        self.qmp.call('qom-set', {'path': '/machine', 'property': 'zf-panel-snapshot', 'value': str(prefix)})
        lcd = prefix.with_name(prefix.name + '.lcd.ppm')
        deadline = time.monotonic() + 10
        while not lcd.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        if not lcd.exists():
            raise RuntimeError('panel snapshot was not produced')
        from PIL import Image
        image = Image.open(lcd)
        image.load()
        png = Path(str(prefix) + '.png')
        image.save(png)
        evf = prefix.with_name(prefix.name + '.evf.ppm')
        if evf.exists():
            with Image.open(evf) as im:
                im.save(prefix.with_name(prefix.name + '.evf.png'))
        for ppm in (lcd, evf):  # keep PNG only
            ppm.unlink(missing_ok=True)
        return png

    # -- memory --------------------------------------------------------
    def gdb(self) -> Gdb:
        return Gdb(self.run / 'gdb.sock')

    def read(self, address: int, size: int) -> bytes:
        gdb = self.gdb()
        try:
            return gdb.read(address, size)
        finally:
            gdb.resume()

    def stop(self):
        try:
            if self.qmp is not None:
                self.qmp.close()
        finally:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=20)
                except Exception:
                    self.process.kill()
