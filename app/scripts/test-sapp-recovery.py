"""Offline SAPP checks. No serial ports or writes to real captures. Only build tests launch the packaged CLI."""
import binascii
import contextlib
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import patch
import zlib

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(os.environ.get("ZF_SAPP_HELPERS", Path(__file__).resolve().parents[1] / "embedded/sapp")).resolve()))
import zf_sapp_usb as usb

# Tests may run side by side, and while the app itself uses the camera.
usb.CAMERA_LOCK = f"{usb.CAMERA_LOCK}-{os.getpid()}" if isinstance(usb.CAMERA_LOCK, str) else ("127.0.0.1", 0)
N = usb.EG_PAYLOAD_SIZE
E = usb.NOR_EG_BASE
U = usb.EG_UNIT
ROOT = os.environ.get("ZF_AUDIT_BACKUPS")
REAL_POPEN, REAL_SLEEP = subprocess.Popen, time.sleep
REAL_RUN, REAL_CHAIN = usb.run_sapp, usb.run_sapp_chain


def member(payload):
    return payload + binascii.crc_hqx(payload, 0).to_bytes(2, "big")


def fake_transport(nor):
    def fake(_, tty, args, **kwargs):
        assert tty in ("test-only", "offline")
        if args[0] == "status":
            return {"data": {"activity_name": "idle"}}
        if args == ["nor-stat"]:
            return {"data": {"poisoned": 0}}
        off = int(args[1], 0)
        if args[0] == "nor-push":
            assert E <= off < usb.NOR_EG_END_ALIGNED
            nor[off:off+U] = Path(args[4]).read_bytes()
            return {}
        data = memoryview(nor)[off:off+int(args[2],0)]
        crc = f"{zlib.crc32(data):08x}"
        if args[0] == "nor-hash":
            return {"data":{"crc32":crc}}
        assert args[0] == "nor-pull"
        Path(args[4]).write_bytes(data)
        return {"stream":dict(bytes=len(data),crc32=crc)}

    return fake


def chain_of(single):
    """Several commands over one connection, stopping at the first failure like the real tool."""
    def chain(sapp, tty, commands, on_result=None):
        results = []
        for index, command in enumerate(commands):
            results.append(single(sapp, tty, command))
            if on_result:
                on_result(index, results[-1])
        return results
    return chain


def replay_gui():
    """Invoked only from the opt-in GUI test using a private temporary job folder."""
    args = sys.argv[1:]
    assert args[args.index("--tty")+1] == "test-only"
    assert args[0] in ("probe", "backup", "verify-backup", "flash-eg")
    if args[0] != "probe":
        if "--backup-dir" in args:
            assert Path(args[args.index("--backup-dir")+1]).resolve() == Path.cwd().resolve()
        state = Path.cwd() / "camera.nor"  # written by the test, never read from a camera
        nor = bytearray(state.read_bytes())
        target = b""
        if args[0] == "flash-eg":
            source = "--stock-eg" if "--stock-eg" in args else "--eg"
            target = Path(args[args.index(source)+1]).read_bytes()
            assert len(target) == usb.EG_FULL_SIZE and binascii.crc_hqx(target,0) == 0
        usb.run_sapp = fake_transport(nor)
        usb.run_sapp_chain = chain_of(usb.run_sapp)
        import atexit
        atexit.register(lambda: state.write_bytes(nor))
    usb.find_sapp_binary = lambda *a: Path("offline")
    usb.probe_camera = lambda tty, _: dict(tty=tty, protocol="sap1", model="Zf",
        supports_nor_stat=True, supports_nor_pull=True, supports_nor_push=True, supports_nor_hash=True)
    if "--stock-eg" in args:
        import subprocess
        spawn = subprocess.Popen
        def build_only(cmd, **kwargs):
            if (cmd[:2] != [os.environ["ZF_TEST_CLI"], "build-eg"] or "--apply" in args
                    or Path.cwd() not in Path(cmd[cmd.index("--out")+1]).resolve().parents):
                raise AssertionError("Only a local EG build is allowed")
            return spawn(cmd, **kwargs)
        with patch("subprocess.Popen", side_effect=build_only):
            return usb.main(args)
    with patch("subprocess.Popen",side_effect=AssertionError("External commands disabled")):
        return usb.main(args)


class SerialTransport(unittest.TestCase):
    def test_windows_channel_handles_split_io_and_disconnect(self):
        import rev43_usb
        class Port:
            incoming = bytearray(b"OK\r\n> ")
            outgoing = bytearray()

            @property
            def in_waiting(self):
                return min(3, len(self.incoming))

            def read(self, count):
                chunk = bytes(self.incoming[:count])
                del self.incoming[:count]
                return chunk

            def write(self, buf):
                self.outgoing.extend(buf[:2])
                return min(2, len(buf))

        port = Port()
        channel = rev43_usb.Rev43Channel(port, timeout=0.05)
        channel.write(b"test-only")
        self.assertEqual(port.outgoing, b"test-only")
        self.assertEqual(channel.line(), b"OK")
        channel.prompt()
        # Nothing arrives, but the port is still there.
        with self.assertRaisesRegex(rev43_usb.Rev43ProtocolError, "stopped answering"):
            channel.exact(1)
        with self.assertRaises(ValueError):
            channel.exact(65537)

    def test_a_pulled_cable_is_named(self):
        import rev43_usb

        class Gone:
            """pySerial raises an OSError when the device is gone."""
            @property
            def in_waiting(self): raise OSError("ClearCommError failed (PermissionError(13, 'Access is denied.'))")
            def read(self, _): raise AssertionError("not reached")
            def write(self, _): raise OSError("WriteFile failed (PermissionError(13, 'Access is denied.'))")

        channel = rev43_usb.Rev43Channel(Gone(), timeout=5)
        for action in (lambda: channel.exact(1), lambda: channel.write(b"x")):
            with self.assertRaisesRegex(rev43_usb.Rev43ProtocolError, "USB connection broke off"):
                action()


class FullRead(unittest.TestCase):
    def test_a_pulled_cable_during_a_full_read_is_named_and_leaves_no_file(self):
        import rev43_usb as rev43

        class Pulled:
            def nor_pull_bytes(self, *_): raise rev43.Rev43ProtocolError(rev43.LOST)

        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(rev43.Rev43ProtocolError, "broke off"):
                rev43._pull_full_nor_to_file(Pulled(), Path(root) / "nor.bin", "test")
            self.assertEqual(os.listdir(root), [])


    def test_a_write_that_windows_cancels_or_times_out_is_named(self):
        import rev43_usb

        class SerialTimeoutException(OSError):
            """pySerial's own name and base class."""

        def stalled(_): raise SerialTimeoutException("Write timeout")
        # Error 995 after a pulled cable: pySerial returns the number of bytes sent, here none.
        for write, text in ((lambda _: 0, "USB connection broke off"), (stalled, "stopped answering over USB")):
            port = type("Port", (), {"write": staticmethod(write)})()
            with self.assertRaisesRegex(rev43_usb.Rev43ProtocolError, text):
                rev43_usb.Rev43Channel(port, timeout=5).write(b"x")


class FakeRegistry:
    """Just enough of `winreg`: keys are paths, values are lists of (name, value)."""
    HKEY_LOCAL_MACHINE = ""

    def __init__(self, values, keys):
        self.values, self.keys = values, keys

    @contextlib.contextmanager
    def OpenKey(self, _root, path):
        if path not in self.values and path not in self.keys:
            raise OSError(2, path)
        yield path

    def EnumValue(self, key, i):
        if i >= len(self.values[key]):
            raise OSError(259, "no more items")
        return (*self.values[key][i], 1)

    def QueryInfoKey(self, key):
        return len(self.keys.get(key, [])), 0, 0

    def EnumKey(self, key, i):
        return self.keys[key][i]

    def QueryValueEx(self, key, name):
        return dict(self.values[key])[name], 1


class WindowsPorts(unittest.TestCase):
    ENUM = r"SYSTEM\CurrentControlSet\Enum"
    CAMERA = r"USB\VID_1209&PID_0001&MI_00\5&1"
    OTHER = r"USB\VID_2341&PID_0043\7"

    def registry(self, present, connected=(), remembered=()):
        """`connected` and `remembered`: (device, port). Windows never forgets a device it has seen."""
        values = {r"HARDWARE\DEVICEMAP\SERIALCOMM": present,
                  r"SYSTEM\CurrentControlSet\Services\usbser\Enum": [
                      ("Count", len(connected)), *((str(i), d) for i, (d, _) in enumerate(connected))]}
        keys = {rf"{self.ENUM}\USB": []}
        for device, port in (*connected, *remembered):
            _, name, instance = device.split("\\")
            keys[rf"{self.ENUM}\USB"].append(name)
            keys.setdefault(rf"{self.ENUM}\USB\{name}", []).append(instance)
            values[rf"{self.ENUM}\{device}\Device Parameters"] = [("PortName", port)]
        return patch.dict(sys.modules, winreg=FakeRegistry(values, keys))

    def find(self, *args, **kwargs):
        with self.registry(*args, **kwargs):
            return usb._windows_serial_ports()

    def test_the_camera_is_found_among_other_serial_devices(self):
        two = [(r"\Device\USBSER000", "COM3"), (r"\Device\USBSER001", "COM12"), (r"\Device\BthModem0", "COM5")]
        self.assertEqual(self.find(two, [(self.OTHER, "COM3"), (self.CAMERA, "COM12")]), ["COM12"])
        # Another device is never taken for the camera, as opening its port could reset it.
        self.assertEqual(self.find(two), [])
        self.assertEqual(self.find(two, remembered=[(self.CAMERA, "COM7")]), [])
        self.assertEqual(self.find([]), [])

    def test_a_device_that_took_over_the_old_port_is_not_the_camera(self):
        two = [(r"\Device\USBSER000", "COM3"), (r"\Device\USBSER001", "COM12")]
        # The camera had COM3 once. Now another device has it, and the camera is on COM12 or absent.
        old = [(self.CAMERA + "0", "COM3")]
        self.assertEqual(self.find(two, [(self.OTHER, "COM3"), (self.CAMERA, "COM12")], old), ["COM12"])
        self.assertEqual(self.find(two, [(self.OTHER, "COM3"), (self.OTHER + "1", "COM12")], old), [])


class MacPorts(unittest.TestCase):
    def find(self, listing, present=("/dev/cu.usbmodem1", "/dev/cu.usbmodem2")):
        with patch.object(usb.glob, "glob", return_value=list(present)), \
             patch.object(usb.subprocess, "run", **listing):
            return usb._mac_sapp_ports()

    def test_only_the_camera_is_taken_also_behind_a_hub(self):
        import plistlib
        from types import SimpleNamespace

        def device(vendor, product, port):
            return {"idVendor": vendor, "idProduct": product, "IORegistryEntryChildren": [
                {"IORegistryEntryChildren": [{"IOCalloutDevice": port}]}]}

        other, camera = device(0x2341, 1, "/dev/cu.usbmodem1"), device(0x1209, 1, "/dev/cu.usbmodem2")
        hub = {"idVendor": 5, "idProduct": 6, "IORegistryEntryChildren": [other, camera]}
        for devices, found in (([hub], ["/dev/cu.usbmodem2"]), ([other], []), ([], [])):
            answer = SimpleNamespace(stdout=plistlib.dumps(devices))
            self.assertEqual(self.find({"return_value": answer}), found)
        self.assertEqual(self.find({"side_effect": OSError()}), ["/dev/cu.usbmodem1", "/dev/cu.usbmodem2"])
        self.assertEqual(self.find({"side_effect": AssertionError()}, ()), [])

    def test_an_unknown_device_is_never_taken_for_the_reconnected_camera(self):
        with patch.object(usb.sys, "platform", "darwin"), patch.object(usb, "_port_present", lambda _: False), \
             patch.object(usb.glob, "glob", return_value=["/dev/cu.usbmodem9"]), \
             patch.object(usb.subprocess, "run", side_effect=OSError()), \
             patch.object(usb.time, "sleep"), patch.object(usb, "REPLUG_SECONDS", 0.2):
            with self.assertRaises(usb.LinkLost):
                usb._wait_for_port("/dev/cu.usbmodem2", ["/dev/cu.usbmodem2"])


class Clone(unittest.TestCase):
    def test_scripts_folder_uses_the_large_files_of_the_app(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            app = root / "app/embedded/sapp"
            scripts = root / "scripts/sapp"
            app.mkdir(parents=True)
            scripts.mkdir(parents=True)
            (app / "SAPPLED.BIN").write_bytes(b"x")
            with patch.object(usb, "SCRIPT_DIR", scripts):
                self.assertEqual(usb._bundled_file("SAPPLED.BIN"), app / "SAPPLED.BIN")
                (scripts / "SAPPLED.BIN").write_bytes(b"y")
                self.assertEqual(usb._bundled_file("SAPPLED.BIN"), scripts / "SAPPLED.BIN")


class OneConnection(unittest.TestCase):
    """The real transfer code against a stand-in for the USB tool."""
    TOOL = """
import json, sys
from pathlib import Path
import re
here = Path(__file__).parent
calls = here / "calls"
calls.write_text(calls.read_text() + "x" if calls.exists() else "x")
silent, fail_at = json.loads((here / "plan").read_text())
if len(calls.read_text()) <= silent:
    print(json.dumps(dict(t="error", error="no_hello", stage="connect", sent=False), separators=(",", ":")), file=sys.stderr)
    sys.exit(4)
args = sys.argv[1:]
while args[0].startswith("--"):
    del args[:2]
commands = " ".join(args).split(" + ")
for number, command in enumerate(commands):
    if number == fail_at:
        print(json.dumps(dict(op=command, result="NO_FIN", exit=3)), flush=True)
        print('{"error":"no_hello","sent":false}', file=sys.stderr)
        sys.exit(3)
    print(json.dumps(dict(op=command, result="OK", exit=0)), flush=True)
"""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.tool = self.root / "tool.py"
        self.tool.write_text(self.TOOL)
        # Windows cannot start a script by its first line, so Python starts it on every system.
        command = usb._sapp_command
        devnull = open(os.devnull, "w")
        self.addCleanup(devnull.close)
        for name, value in (("zf_sapp_usb._sapp_command", lambda *a: [sys.executable, *command(*a)]),
                            ("time.sleep", lambda _: None),
                            ("sys.stderr", devnull)):
            patcher = patch(name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_tool(self, silent=0, fail_at=-1, on_result=None):
        (self.root / "plan").write_text(json.dumps([silent, fail_at]))
        (self.root / "calls").unlink(missing_ok=True)
        try:
            return usb.run_sapp_chain(self.tool, "offline", [["a", "1"], ["b"], ["c"]], on_result)
        finally:
            self.calls = len((self.root / "calls").read_text())

    def test_all_commands_share_one_connection(self):
        seen = []
        result = self.run_tool(on_result=lambda i, r: seen.append((i, r["op"])))
        self.assertEqual(seen, [(0, "a 1"), (1, "b"), (2, "c")])
        self.assertEqual((len(result), self.calls), (3, 1))

    def test_silence_is_retried_and_then_explained(self):
        self.run_tool(silent=2)
        self.assertEqual(self.calls, 3)
        with self.assertRaisesRegex(RuntimeError, "stopped answering over USB"):
            self.run_tool(silent=9)
        self.assertEqual(self.calls, usb.USB_TRIES)

    def test_a_port_held_by_another_program_is_named(self):
        busy = '{"t":"error","exit":4,"error":"busy","stage":"connect","sent":false,"msg":"held open"}'
        error = usb._sapp_error(["sapp"], 4, "", busy)
        self.assertRegex(str(error), "Another program, or a write that still runs in the background, is using the camera's USB port")
        self.assertIsInstance(error, usb.CameraSilent)  # nothing was sent, so it may be repeated
        # Once a command ran, the same word means something else.
        self.assertNotIsInstance(usb._sapp_error(["sapp"], 4, '{"result":"OK"}', busy), usb.CameraSilent)

    def test_every_lost_link_is_repeated_and_named(self):
        for code, name in ((3, "no_device"), (3, "open_failed"), (3, "link_lost"), (4, "idle_timeout")):
            error = usb._sapp_error(["sapp"], code, "", json.dumps({"error": name, "exit": code}))
            self.assertIsInstance(error, usb.LinkLost, name)
            self.assertRegex(str(error), "USB connection broke off", name)

    def test_a_busy_computer_gets_more_tries_and_its_own_message(self):
        """The camera sent all bytes, but some were lost. Every loss is noticed, and that part is read again."""
        lost = usb._sapp_error(["sapp"], 3, '{"op":"nor-pull","exit":3,"error":"short_stream","sent":true}', "")
        self.assertRegex(str(lost), "Close other programs")
        for losses, dropouts, calls, done in ((7, 0, 8, True), (9, 0, 8, False), (5, 2, 8, True), (0, 3, 3, False)):
            queue, tried = [lost] * losses + [usb.LinkLost("dropout")] * dropouts, []

            def attempt():
                tried.append(1)
                if queue:
                    raise queue.pop(0)
                return True

            with self.subTest(losses=losses, dropouts=dropouts), contextlib.redirect_stdout(io.StringIO()):
                try:
                    result = usb._with_retry(attempt, [["nor-pull", "0", "16"]], "offline")
                except usb.LinkLost:
                    result = False
                self.assertEqual((result, len(tried)), (done, calls))
        with self.assertRaises(usb.LinkLost):  # never for a write
            usb._with_retry(lambda: (_ for _ in ()).throw(lost), [["nor-hash", "0"], ["nor-push", "0"]], "offline")

    def test_a_busy_computer_reads_smaller_pieces(self):
        """Large reads always lose data here. The bytes, their order and the number of tries must still be right."""
        image, mib = os.urandom(16 << 20), 1 << 20
        for fits in (16, 4, 1, 0):  # MiB that arrive without a loss
            sizes = []

            def once(_sapp, _tty, args, **options):
                off, size = int(args[1], 0), int(args[2], 0)
                sizes.append(size // mib)
                self.assertEqual(options["base_bytes"], off)
                if size > fits * mib:
                    raise usb.DataLost(usb.PC_BUSY)
                Path(args[4]).write_bytes(image[off - 16 * mib:off - 16 * mib + size])
                return {"stream": {"bytes": size, "crc32": f"{zlib.crc32(image[off - 16 * mib:off - 16 * mib + size]):08x}"}}

            with self.subTest(fits=fits), tempfile.TemporaryDirectory() as temp, \
                 patch.object(usb, "_run_sapp_once", once), patch.object(usb.time, "sleep", lambda _: None), \
                 contextlib.redirect_stdout(io.StringIO()):
                def read():
                    return usb._pull_range(Path("sapp"), "offline", 16 * mib, 16 * mib, Path(temp) / "x", "verify")

                if fits:
                    self.assertEqual(read(), (image, True))
                else:
                    with self.assertRaisesRegex(usb.LinkLost, "too busy"):
                        read()
            self.assertEqual(sizes, {
                16: [16], 4: [16] * 3 + [4] * 4, 1: [16] * 3 + ([4] * 3 + [1] * 4) * 4, 0: [16] * 3 + [4] * 3 + [1] * 8,
            }[fits])

    def test_windows_names_a_removed_drive_with_numbers_of_its_own(self):
        for number, gone in ((433, True), (55, True), (1167, True), (87, False), (112, False)):
            error = OSError(errno.EINVAL, "from Windows", "x")
            error.winerror = number  # Python calls all of these "invalid argument"
            self.assertEqual(usb._unreachable(error), gone, number)

    def test_a_write_protected_app_on_windows_still_gets_a_lock(self):
        """`sapp` cannot lock a write-protected file on Windows. The write must not stop half-way for that."""
        with tempfile.TemporaryDirectory() as temp:
            sapp, local = Path(temp) / "SAPPLED.BIN", Path(temp) / "Local"
            (local / "Temp").mkdir(parents=True)
            sapp.write_bytes(b"x")
            with patch.object(usb, "_bundled_file", lambda _: sapp), patch.object(usb.sys, "platform", "win32"), \
                 patch.dict(os.environ, {"LOCALAPPDATA": str(local), "TMP": "backup", "TEMP": "backup"}):
                self.assertEqual(usb._lock_outside_folder(), ["--lock", str(sapp)])
                self.assertEqual(os.environ["TMP"], "backup")
                sapp.chmod(0o444)
                try:
                    self.assertEqual(usb._lock_outside_folder(), [])
                    self.assertEqual([os.environ[n] for n in ("TMP", "TEMP")], [str(local / "Temp")] * 2)
                    os.environ["LOCALAPPDATA"] = ""  # nothing better is known
                    self.assertEqual(usb._lock_outside_folder(), ["--lock", str(sapp)])
                finally:
                    sapp.chmod(0o644)

    def test_a_file_held_by_a_virus_scanner_is_repeated(self):
        """The USB tool ends with 2 when Windows refuses to open or rename its file."""
        progress = '{"t":"progress","op":"nor-pull"}'
        rename = '{"op":"nor-pull","result":"OK","exit":2,"error":"local_io","sent":true,"msg":"publishing x: rename x.part x: Access is denied."}'
        opened = '{"t":"error","exit":2,"error":"local_file","op":"nor-push","sent":false,"msg":"--in: open x: Access is denied."}'
        for out, err in ((rename, progress), ("", opened)):
            error = usb._sapp_error(["sapp"], 2, out, err)
            self.assertIsInstance(error, usb.LinkLost)
            self.assertIn("Access is denied", str(error))
            self.assertNotIn("USB connection", str(error))
        # A full disk stays full. The reason must not be lost behind the progress lines.
        full = rename.replace("publishing x: rename x.part x: Access is denied.", "writing the stream: disk full")
        error = usb._sapp_error(["sapp"], 2, full, progress)
        self.assertNotIsInstance(error, usb.LinkLost)
        self.assertIn("disk full", str(error))

    def test_text_of_the_usb_tool_is_utf8_on_every_system(self):
        # Windows describes errors in its own language. The tool prints them as UTF-8.
        note = "\u5b58\u53d6\u88ab\u62d2\u3002\u00c1\u0141\u4e2d"
        self.tool.write_text(
            "import json, sys\n"
            f"line = json.dumps(dict(op='x', result='OK', exit=0, msg={note!r}), ensure_ascii=False).encode() + b'\\n'\n"
            "sys.stdout.buffer.write(line); sys.stderr.buffer.write(line)\n", encoding="utf-8")
        self.assertEqual(usb.run_sapp(self.tool, "offline", ["info"])["msg"], note)
        self.assertEqual(usb.run_sapp_chain(self.tool, "offline", [["info"]])[0]["msg"], note)

    def test_a_backup_ends_when_its_window_is_gone(self):
        """A full pipe must not hold the helper, and with it the camera, forever."""
        class Closed:
            def write(self, _): raise BrokenPipeError
            def flush(self): raise BrokenPipeError
        talk = "import sys\nfor _ in range(4000): print('x' * 99, file=sys.stderr)\nprint('{}')"
        started, done = [], []

        def popen(*args, **kwargs):
            started.append(REAL_POPEN(*args, **kwargs))
            return started[-1]

        def job():
            done.append(usb._capture_progress([sys.executable, "-c", talk], "backup", emit_bounds=False).returncode)

        with patch("sys.stderr", Closed()), patch("subprocess.Popen", popen), patch("threading.excepthook", lambda _: None):
            thread = threading.Thread(target=job, daemon=True)
            thread.start()
            thread.join(20)
            stuck = thread.is_alive()
            started[0].kill()
            thread.join(20)
        self.assertFalse(stuck)
        self.assertEqual(done, [0])

    def test_a_started_chain_is_never_repeated(self):
        with self.assertRaises(usb.LinkLost) as caught:
            self.run_tool(fail_at=1)
        self.assertNotIsInstance(caught.exception, usb.CameraSilent)
        self.assertEqual(self.calls, 1)

    def read_with_cable_out(self, seconds):
        """The port is gone that long, then the camera needs one more greeting."""
        clock, said, greeted = [0.0], io.StringIO(), []

        def attempt():
            if not greeted:
                greeted.append(0)
                clock[0] += 5
                raise usb.LinkLost("pulled")
            if clock[0] < 5 + seconds:
                clock[0] += 5  # the real tool looks for the port that long
                raise usb.LinkLost("no_device")
            greeted.append(1)
            if len(greeted) == 2:
                clock[0] += 5
                raise usb.CameraSilent(usb.SILENT)
            return "read"

        with patch.object(usb, "_port_present", lambda _: not greeted or clock[0] >= 5 + seconds), \
             patch.object(usb, "_sapp_ports", lambda **_: ["COM98"]), \
             patch.object(usb.time, "monotonic", lambda: clock[0]), contextlib.redirect_stdout(said), \
             patch.object(usb.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s)):
            try:
                return usb._with_retry(attempt, [["nor-pull", "0", "16"]], "COM99"), clock[0] - 5, said.getvalue()
            except usb.LinkLost as exc:
                return exc, clock[0] - 5, said.getvalue()

    def test_a_read_waits_for_the_cable(self):
        result, _, said = self.read_with_cable_out(14)
        self.assertEqual(result, "read")
        self.assertIn("Plug it back in within 25 seconds", said)
        self.assertNotIn("COM98", said)  # a read never follows to another port
        result, waited, _ = self.read_with_cable_out(99)
        self.assertRegex(str(result), "USB connection broke off")
        self.assertLess(waited, usb.REPLUG_SECONDS + 3)

    def test_only_harmless_commands_are_repeated(self):
        for command, calls in ((["nor-pull", "0"], usb.USB_TRIES), (["nor-push", "0"], 1), (["flash", "eg"], 1)):
            (self.root / "plan").write_text(json.dumps([0, 0]))
            (self.root / "calls").unlink(missing_ok=True)
            with self.assertRaises(usb.LinkLost):
                usb.run_sapp(self.tool, "offline", command, report_progress=False)
            self.assertEqual(len((self.root / "calls").read_text()), calls, command)
        # Not even a camera that has not answered yet: it may be another one now.
        (self.root / "plan").write_text(json.dumps([1, -1]))
        (self.root / "calls").unlink()
        with self.assertRaises(usb.LinkLost):
            usb.run_sapp_chain(self.tool, "offline", [["nor-hash", "0"], ["nor-push", "0"]])
        self.assertEqual(len((self.root / "calls").read_text()), 1)

    def test_a_wrong_result_is_reported_after_the_last_command(self):
        def refuse(index, _result):
            raise ValueError(f"wrong {index}")
        with self.assertRaisesRegex(ValueError, "wrong 0"):
            self.run_tool(on_result=refuse)
        self.assertEqual(self.calls, 1)


class Recovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("subprocess.Popen", "rev43_usb.open_rev43_channel", "zf_sapp_usb.open_rev43_channel"):
            guard = patch(name, side_effect=AssertionError("Hardware disabled"))
            guard.start()
            self.addCleanup(guard.stop)

    def test_unknown_payload_cannot_be_sealed_by_receipt_flags(self):
        path = self.root / "eg-live-before.bin"
        payload = bytearray(N)
        for i in (0x14EAA8C, 0x4A9A5B2, 0x4B7A588):
            payload[i:i + 12] = b"Ver.03.01.00"
        digest = usb.sha256_bytes(payload)
        rec = dict(passed=True, eg_payload_sha256=digest, hw_anchors_verified=True, eg_is_stock_c301=True)
        (self.root / "backup-receipt.json").write_text(json.dumps(dict(passed=True, validation_round1=rec)))
        for extra in (b"", b"\xff\xff", b"\x34\xd5"):
            path.write_bytes(payload + extra)
            rec["eg_full_sha256"] = usb.sha256_bytes(payload + extra)
            (self.root / "backup-receipt.json").write_text(json.dumps(dict(passed=True, validation_round1=rec)))
            with self.assertRaisesRegex(ValueError, "unverified"):
                usb._prepare_explicit_recovery_eg(path, self.root)
        path.write_bytes(member(payload))
        with self.assertRaisesRegex(ValueError, "saved receipt"):
            usb._prepare_explicit_recovery_eg(path, self.root)
        (self.root / "backup-receipt.json").unlink()
        with self.assertRaisesRegex(ValueError, "supplied SHA-256"):
            usb._prepare_explicit_recovery_eg(path, self.root, expected_payload_sha256="0" * 64)
        payload[0x14EAA8C] ^= 1
        path.write_bytes(member(payload))
        with self.assertRaisesRegex(ValueError, "three matching"):
            usb._prepare_explicit_recovery_eg(path, self.root)

    @unittest.skipUnless(ROOT, "Set ZF_AUDIT_BACKUPS to the folder with both original captures")
    def test_both_archived_backups_and_damaged_copies(self):
        for key, kind, crc in [("20261220-120712","erased_ffff","711c"), ("20261221-165646","stale","c325")]:
            folder = Path(ROOT) / ("zf-nor-backup-" + key)
            source = folder / "eg-live-before.bin"
            original = source.read_bytes()
            meta = usb._classify_eg_slice(original)
            self.assertEqual(meta["eg_crc16_trailer_status"], kind)
            self.assertTrue(meta["recovery_eligible"] and meta["eg_reference_match"])
            bare = self.root / "payload.bin"
            bare.write_bytes(original[:N])
            for path in (source, folder / "nor-full-128m.bin", bare):
                with tempfile.TemporaryDirectory(dir=self.root) as out:
                    copy, data = usb._prepare_explicit_recovery_eg(path, Path(out))
                    self.assertEqual(copy.read_bytes(), data)
                    self.assertTrue(data[:N] == original[:N])
                    self.assertEqual(data[N:].hex(), crc)
                    self.assertEqual(binascii.crc_hqx(data,0), 0)
            self.assertTrue(original == source.read_bytes())
            damaged = bytearray(original)
            damaged[U * 400] ^= 1
            bare.write_bytes(damaged)
            with self.assertRaisesRegex(ValueError, "unverified"):
                usb._prepare_explicit_recovery_eg(bare, self.root)

    def test_sap1_round_trip(self):
        # RAM-only camera. Exercise the actual chunk, anchor, receipt and verification code.
        nor = bytearray(usb.NOR_FULL_SIZE)
        nor[0] = nor[usb.NOR_SNOR_USER_BASE] = 1
        payload = bytearray(N)
        for i in (0x14EAA8C, 0x4A9A5B2, 0x4B7A588):
            payload[i:i+12] = b"Ver.03.01.00"
        target = member(payload)
        nor[E:E+len(target)] = target
        nor[E+N:E+N+2] = b"\xff\xff"
        status = dict(supports_nor_pull=True, supports_nor_push=True, supports_nor_hash=True)
        single = fake_transport(nor)
        with patch.object(usb, "run_sapp", single), patch.object(usb, "run_sapp_chain", chain_of(single)):
            for first in (True, False):  # the second write finds nothing to change
                receipt = usb.backup_sap1(Path("offline"), "offline", self.root, supports_nor_hash=True)
                folder = Path(receipt["backup_dir"])
                path = folder / "mock.eg.bin"
                path.write_bytes(target)
                self.assertEqual(len(receipt["validation_round1"]["hw_anchor_checks"]),6)
                self.assertEqual(len(receipt["pull"]["chunks"]),8)
                params = (Path("offline"), "offline", status, receipt, folder, path, target)
                if first:
                    with self.assertRaisesRegex(ValueError,"cannot read and write single blocks"):
                        usb._flash_eg_sap1(*params[:2],dict(status,supports_nor_push=False),*params[3:],apply=True)
                usb._flash_eg_sap1(*params, apply=True)
                post = json.loads((folder/"post-flash-validation-receipt.json").read_text())
                val = post["validation_round2"]
                self.assertEqual(len(post["pull"]["chunks"]),8)
                self.assertTrue(val["all_checks_passed"] and val["hw_anchors_verified"])
                self.assertTrue(val["eg_full_byte_identical"])
                self.assertTrue(val["eg_payload_byte_identical"])
                self.assertEqual(len((folder/"SHA256SUMS.txt").read_text().splitlines()),6)
            nor[E+123] ^= 1
            with self.assertRaisesRegex(RuntimeError,"readback mismatch"):
                usb._flash_eg_sap1(*params, apply=True)
            nor[E+123] ^= 1
            wrong = lambda *_: {"data": {"crc32": "ffffffff"}}
            with patch.object(usb, "run_sapp_chain", chain_of(wrong)):
                with self.assertRaisesRegex(RuntimeError,"HW anchor mismatch"):
                    usb._run_sap1_hw_anchor_checks(Path("offline"),"offline",nor,"test")


def payload_with_versions(version=b"Ver.03.01.00", fill=0):
    payload = bytearray([fill]) * N
    for i in (0x14EAA8C, 0x4A9A5B2, 0x4B7A588):
        payload[i:i + 12] = version
    return payload


class Camera:
    """RAM-only camera for both USB protocols. Faults are switched on by the tests."""
    def __init__(self, eg):
        self.nor = bytearray(usb.NOR_FULL_SIZE)
        self.nor[0] = self.nor[usb.NOR_SNOR_USER_BASE] = 1
        self.nor[E:E + len(eg)] = eg
        self.misread = self.poisoned = self.history_broken = False
        self.snor_open = False  # only a SNOR recovery may write the settings area
        self.stop_after = None  # lose the connection after this many written units
        self.dropouts = {}  # written units -> how the block looks when USB breaks off
        self.busy = 0  # status answers before the camera is done
        self.stray_write = None
        self.written = 0

    def read(self, off, size):
        data = bytearray(self.nor[off:off + size])
        if self.misread and off <= E + 5 < off + size:
            data[E + 5 - off] ^= 1  # one wrong bit, sent with a CRC that matches it
        return bytes(data)

    def crc(self, off, size):
        return f"{zlib.crc32(self.nor[off:off + size]):08x}"

    def push(self, off, data):
        assert E <= off < usb.NOR_EG_END_ALIGNED or (self.snor_open and off >= usb.NOR_SNOR_USER_BASE)
        assert len(data) == U
        if self.written == self.stop_after:
            self.nor[off:off + U] = b"\xff" * U  # erased, then the cable is pulled
            raise RuntimeError("USB connection lost")
        how = self.dropouts.pop(self.written, None)
        if how is not None:
            if how != "old":
                self.nor[off:off + U] = data if how == "new" else b"\xff" * U
            raise usb.LinkLost("dropout")
        self.nor[off:off + U] = data
        self.written += 1
        if self.stray_write is not None:
            self.nor[self.stray_write] = 0xA5

    # SAP1 command line
    def sapp(self, _bin, _tty, args, **_):
        op = args[0]
        if op == "hello":
            return {"data": {"model": "Zf", "ops": ["0x31", "0x33", "0x34", "0x3a"]}}
        if op == "info":
            return {"text": "info"}
        if op == "history":
            if self.history_broken:
                raise RuntimeError("sapp failed (exit 1): history\norphaned history")
            return {"text": "no history"}
        if op == "nor-stat":
            return {"text": f"NOR cmd=00 poisoned={int(self.poisoned)} status05=00"}
        if op == "nor-push":
            off = int(args[1], 0)
            assert int(args[2], 0) == zlib.crc32(self.nor[off:off + U])  # like the camera
            self.push(off, Path(args[4]).read_bytes())
            return {}
        if op == "status":
            self.busy -= 1
            name = "idle" if self.busy < 0 else "target_io"
            return {"data": dict(activity_name=name, operation="0x17", result_name=self.job, done=7, total=1208)}
        off, size = int(args[1], 0), int(args[2], 0)
        if op == "nor-hash":
            return {"data": {"crc32": self.crc(off, size)}}
        assert op == "nor-pull"
        data = self.read(off, size)
        Path(args[4]).write_bytes(data)
        return {"stream": dict(bytes=len(data), crc32=f"{zlib.crc32(data):08x}")}

    # rev43 channel
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def hello(self): return "test"
    def nor_id(self): return "JEDEC test"
    def nor_stat(self): return f"poisoned={int(self.poisoned)}", self.poisoned
    def nor_hash(self, off, size): return self.crc(off, size)

    def nor_pull_bytes(self, off, size):
        data = self.read(off, size)
        return data, f"{zlib.crc32(data):08x}"

    def nor_push_unit(self, off, data, _old, *, allow_snor=False):
        assert allow_snor == self.snor_open
        self.push(off, data)
        return f"{zlib.crc32(data):08x}"


class Faults(unittest.TestCase):
    """Every fault must leave no usable-looking backup and must say what state the camera is in."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.old = member(payload_with_versions())
        self.new = bytearray(payload_with_versions())
        for unit in (3, 40, 700):
            self.new[unit * U] ^= 0x55
        self.new = member(self.new)

    def run_camera(self, camera, protocol):
        """Point both transports at the RAM camera and block every real command and port."""
        import contextlib
        import io
        import rev43_usb
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        blocked = AssertionError("Hardware disabled")
        for name, value in (
            ("zf_sapp_usb.run_sapp", camera.sapp),
            ("zf_sapp_usb.run_sapp_chain", chain_of(camera.sapp)),
            ("zf_sapp_usb.find_sapp_binary", lambda *_: Path("offline")),
            ("zf_sapp_usb._sapp_ports", lambda **_: []),  # a camera may be connected to this computer
            ("zf_sapp_usb.detect_rev43_shell", lambda *_: (
                dict(protocol="rev43-usb-shell", tty="offline", model="Zf") if protocol == "rev43" else None)),
            ("zf_sapp_usb.open_rev43_channel", lambda *_, **__: camera),
            ("rev43_usb.open_rev43_channel", lambda *_, **__: camera),
        ):
            stack.enter_context(patch(name, value))
        stack.enter_context(patch("subprocess.Popen", side_effect=blocked))
        self.log = io.StringIO()
        stack.enter_context(contextlib.redirect_stdout(self.log))
        stack.enter_context(contextlib.redirect_stderr(self.log))

    def cli(self, *args):
        self.log.truncate(0)
        self.log.seek(0)
        streams = sys.stdout, sys.stderr
        try:
            code = usb.main([*args, "--tty", "offline"])
        finally:
            sys.stdout, sys.stderr = streams
        return code, self.log.getvalue()

    def sessions(self, prefix="zf-nor-backup-"):
        return sorted(p for p in self.root.iterdir() if p.name.startswith(prefix))

    def write(self, target, *extra):
        path = self.root / "target.eg.bin"
        path.write_bytes(target)
        return self.cli("flash-eg", "--eg", str(path), "--backup-dir", str(self.root), *extra)

    def record(self, eg):
        """A saved backup that proves that this firmware was on a camera."""
        folder = self.root / f"record-{usb.sha256_bytes(eg)[:8]}"
        folder.mkdir(exist_ok=True)
        (folder / "eg-live-before.bin").write_bytes(eg)
        (folder / "backup-receipt.json").write_text(json.dumps({"validation_round1": {
            "passed": True, "eg_full_sha256": usb.sha256_bytes(bytes(eg))}}))
        return "--camera-record", str(folder / "eg-live-before.bin")

    def test_recovery_installs_no_mods(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        refused = "no backup record shows that it was read from a camera"
        wrong = self.record(self.old)
        for extra in ([], wrong, ["--camera-record", str(self.root / "target.eg.bin")]):
            code, log = self.write(self.new, "--skip-backup", "--apply", *extra)
            self.assertEqual((code, refused in log, "Nothing was written" in log), (1, True, True), log)
        # A receipt that does not belong to the file is refused as well.
        (Path(wrong[1])).write_bytes(self.new)
        code, log = self.write(self.new, "--skip-backup", "--apply", *wrong)
        self.assertEqual((code, camera.written), (1, 0), log)
        # Comparing is always allowed, and a real backup goes back with its mods.
        self.assertEqual(self.write(self.new, "--skip-backup")[0], 0)
        self.assertEqual(camera.written, 0)
        code, log = self.write(self.new, "--skip-backup", "--apply", *self.record(self.new))
        self.assertEqual((code, camera.written), (0, 4), log)  # three changed blocks and the checksum

    def saved_settings(self, settings):
        """A settings file with the receipt of its backup, as a v0.5.5 folder has it."""
        path = self.root / "snor-user-0x05980000.bin"
        path.write_bytes(settings)
        (self.root / "backup-receipt.json").write_text(json.dumps(
            {"validation_round1": {"snor_user_sha256": usb.sha256_bytes(bytes(settings))}}))
        return path

    def backup(self):
        code, log = self.cli("backup", "--backup-dir", str(self.root))
        self.assertEqual(code, 0, log)
        return self.sessions()[-1]

    def test_backup_files_equal_the_camera_and_every_byte_is_compared(self):
        for protocol in ("sap1", "rev43"):
            with self.subTest(protocol):
                camera = Camera(self.old)
                self.run_camera(camera, protocol)
                folder = self.backup()
                self.assertTrue((folder / "nor-full-128m.bin").read_bytes() == camera.nor)
                for line in (folder / "SHA256SUMS.txt").read_text().splitlines():
                    digest, name = line.split()
                    self.assertEqual(usb.sha256_file(folder / name), digest)
                session = "--backup-session", str(folder)
                # Writing is locked until the comparison has passed.
                code, log = self.write(self.new, *session, "--apply")
                self.assertEqual(code, 1)
                self.assertIn("not compared with the camera yet", log)
                # One wrong bit anywhere is found, in the saved range or in the second read.
                camera.misread = True
                code, log = self.cli("verify-backup", *session)
                self.assertEqual(code, 1)
                self.assertIn("differs from the camera in 1 block(s), first in block 22", log)
                self.assertFalse((folder / usb.VALIDATION_FILE).exists())
                camera.misread = False
                code, log = self.cli("verify-backup", *session)
                self.assertEqual(code, 0, log)
                result = json.loads((folder / usb.VALIDATION_FILE).read_text())
                self.assertEqual(result["bytes_compared"], usb.NOR_FULL_SIZE)
                self.assertEqual(camera.written, 0)
                import shutil
                shutil.rmtree(folder)

    def test_wrong_first_read_never_unlocks_writing(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        real = camera.read
        at = E + 300 * U  # not one of the boundary blocks that the backup checks itself

        def misread(off, size):
            data = bytearray(real(off, size))
            if off <= at < off + size:
                data[at - off] ^= 1
            return bytes(data)

        camera.read = misread
        folder = self.backup()
        camera.read = real
        code, log = self.cli("verify-backup", "--backup-session", str(folder))
        self.assertEqual(code, 1)
        self.assertIn("first in block 322", log)
        self.assertEqual(self.write(self.new, "--backup-session", str(folder), "--apply")[0], 1)
        self.assertEqual(camera.written, 0)

    def test_failed_backup_folder_is_marked_unusable(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        camera.misread = True  # hits a boundary block
        self.assertEqual(self.cli("backup", "--backup-dir", str(self.root))[0], 1)
        self.assertEqual(self.sessions(), [])
        self.assertEqual(len(self.sessions("INCOMPLETE")), 1)

    def test_recovery_without_a_backup(self):
        for protocol in ("sap1", "rev43"):
            with self.subTest(protocol):
                camera = Camera(self.new)
                self.run_camera(camera, protocol)
                around = bytes(camera.nor[:E]), bytes(camera.nor[usb.NOR_EG_END_ALIGNED:])
                self.assertEqual(self.write(self.old, "--skip-backup")[0], 0)
                self.assertEqual(camera.written, 0)
                code, log = self.write(self.old, "--skip-backup", "--apply", *self.record(self.old))
                self.assertEqual(code, 0, log)
                self.assertTrue(camera.nor[E:E + len(self.old)] == self.old)
                self.assertTrue((bytes(camera.nor[:E]), bytes(camera.nor[usb.NOR_EG_END_ALIGNED:])) == around)
                # The single read is never offered or accepted as a backup.
                self.assertEqual(self.sessions(), [])
                code, _ = self.write(self.new, "--backup-session", str(self.sessions("zf-recovery-")[-1]), "--apply")
                self.assertEqual(code, 1)
                import shutil
                for old in self.sessions("zf-recovery-"):
                    shutil.rmtree(old)
        # Mods can never use this way.
        code, log = self.cli("flash-eg", "--repacker-cli", "offline", "--backup-dir", str(self.root),
                             "--skip-backup", "--apply")
        self.assertEqual(code, 1)
        self.assertIn("Mods always need a verified backup", log)

    def test_snor_recovery_restores_only_this_camera(self):
        S = usb.NOR_SNOR_USER_BASE
        for protocol in ("sap1", "rev43"):
            with self.subTest(protocol):
                camera = Camera(self.old)
                camera.nor[S + 7 * U] = 0x11
                self.run_camera(camera, protocol)
                folder = self.backup()
                before = bytes(camera.nor)
                eg, snor = folder / "eg-live-before.bin", folder / "snor-user-0x05980000.bin"
                # Damage firmware and settings, and change a byte outside both areas.
                camera.nor[E + 9 * U] ^= 1
                camera.nor[S + 7 * U:S + 9 * U] = b"\x77" * (2 * U)
                outside = usb.NOR_EG_END_ALIGNED + 3
                camera.nor[outside] = 0x42
                camera.snor_open = True
                run = lambda file, *extra: self.cli(  # noqa: E731
                    "flash-eg", "--eg", str(eg), "--snor", str(file), "--skip-backup",
                    "--backup-dir", str(self.root), *extra)
                code, log = run(snor)
                self.assertEqual((code, camera.written), (0, 0), log)
                self.assertIn('"snor_units_to_write": 2', log)
                self.assertIn('"units_to_write": 3', log)
                for source in (snor, folder / "nor-full-128m.bin"):
                    camera.nor[S + 7 * U] = 0x12
                    code, log = run(source, "--apply")
                    self.assertEqual(code, 0, log)
                    self.assertEqual(camera.nor[outside], 0x42)
                    camera.nor[outside] = before[outside]
                    self.assertTrue(bytes(camera.nor) == before)
                    camera.nor[outside] = 0x42
                # Another camera, a blank file, a changed file and a wrong size are refused.
                camera.written = 0
                other = self.root / "other.bin"
                other.write_bytes(b"\x33" * usb.NOR_SNOR_USER_SIZE)
                self.assertIn("from another camera", run(other, "--apply")[1])
                other.write_bytes(bytes(usb.NOR_SNOR_USER_SIZE))
                self.assertIn("SNOR file is blank", run(other, "--apply")[1])
                other.write_bytes(b"1")
                self.assertIn("is not a SNOR file", run(other, "--apply")[1])
                changed = bytearray(snor.read_bytes())
                changed[5] ^= 1
                snor.write_bytes(changed)
                self.assertIn("does not match its entry in SHA256.json", run(snor, "--apply")[1])
                # Never together with a mod install or a kept backup.
                for extra in (("--backup-session", str(folder)), ()):
                    code, log = self.cli("flash-eg", "--eg", str(eg), "--snor", str(snor),
                                         "--backup-dir", str(self.root), "--apply", *extra)
                    self.assertEqual(code, 1)
                    self.assertIn("only for recovery", log)
                self.assertEqual(camera.written, 0)
                import shutil
                for old in (*self.sessions(), *self.sessions("zf-recovery-")):
                    shutil.rmtree(old)

    def test_any_valid_firmware_can_be_backed_up(self):
        import rev43_usb
        nor = bytearray(usb.NOR_FULL_SIZE)
        nor[E:E + len(self.old)] = self.old
        self.assertEqual(rev43_usb.check_eg(nor), dict(eg_valid=True, eg_valid_by="checksum", eg_found_version="03.01.00"))
        nor[E + N:E + N + 2] = b"\xff\xff"  # the camera's own installer erases the checksum
        self.assertEqual(rev43_usb.check_eg(nor)["eg_valid_by"], "version records")
        nor[E + 0x14EAA8C + 11] ^= 1  # the version texts no longer agree
        self.assertFalse(rev43_usb.check_eg(nor)["eg_valid"])
        # Another version with another length.
        other = bytearray(5_000_000)
        for at in (100, 9_000, len(other) - 13):
            other[at:at + 12] = b"Ver.02.02.00"
        nor[E:usb.NOR_SNOR_USER_BASE] = b"\xff" * (usb.NOR_SNOR_USER_BASE - E)
        self.assertFalse(rev43_usb.check_eg(nor)["eg_valid"])
        nor[E:E + len(other) + 2] = member(bytes(other))
        self.assertEqual(rev43_usb.check_eg(nor), dict(eg_valid=True, eg_valid_by="checksum", eg_found_version="02.02.00"))

    def test_bootloader_can_never_be_written(self):
        import rev43_usb

        class Silent:
            def write(self, _data):
                raise AssertionError("sent to the camera")

        for offset in (0, U, E - U, usb.NOR_EG_END_ALIGNED, usb.NOR_SNOR_USER_BASE - U, usb.NOR_FULL_SIZE):
            for snor in (False, True):
                with self.assertRaisesRegex(RuntimeError, "SAFETY BLOCK"):
                    usb.refuse_other_areas(offset, snor)
                with self.assertRaisesRegex(rev43_usb.Rev43ProtocolError, "SAFETY BLOCK"):
                    rev43_usb.Rev43Channel(Silent()).nor_push_unit(offset, bytes(U), "0" * 8, allow_snor=snor)
        with self.assertRaises(RuntimeError):
            usb.refuse_other_areas(usb.NOR_SNOR_USER_BASE, False)
        # No command and no recovery entry offers the bootloader.
        self.assertEqual(rev43_usb.MANIFEST_ROLES["nor-bootloader-0x00000000.bin"][2], [])
        old = bytes(usb.NOR_FULL_SIZE)
        plan, parts, _ = usb._plan_write(old, self.new, b"\1" * usb.NOR_SNOR_USER_SIZE)
        units = [u["unit"] for u in plan]
        self.assertGreaterEqual(min(units), usb.NOR_EG_UNITS_START)
        # Written into the old flash, the blocks give exactly the parts the final check expects.
        after = bytearray(old)
        for u in plan:
            self.assertEqual(len(u["data"]), U)
            after[u["offset_int"]:u["offset_int"] + U] = u["data"]
        self.assertEqual(usb._nor_parts(after), parts)
        self.assertEqual(parts["boot"], usb._nor_parts(old)["boot"])

    def check_log(self, log, blocks):
        """Every written block has its own line and its own step of the progress bar."""
        import re
        lines = re.findall(r"\[ *(\d+)/(\d+)\] unit +\d+ .* \[HW VERIFIED\]", log)
        self.assertEqual(lines, [(str(i + 1), str(blocks)) for i in range(blocks)])
        steps = re.findall(r"PROGRESS phase=write done=(\d+) total=(\d+) .*detail=units", log)
        self.assertEqual(steps, [(str(i), str(blocks)) for i in range(blocks + 1)])
        fine = [int(n) for n in re.findall(r"PROGRESS phase=write done=(\d+) total=\d+ .*detail=block_steps", log)]
        self.assertEqual(fine, [n for n in range(3 * blocks) if n % 3])
        self.assertRegex(log, r"PROGRESS phase=verify done=(\d+) total=\1 ")  # read back to the end

    def test_every_written_block_is_reported(self):
        for protocol in ("sap1", "rev43"):
            with self.subTest(protocol):
                camera = Camera(self.new)
                self.run_camera(camera, protocol)
                code, log = self.write(self.old, "--skip-backup", "--apply", *self.record(self.old))
                self.assertEqual(code, 0, log)
                self.check_log(log, camera.written)
                self.assertGreater(camera.written, 3)
                import shutil
                for old in self.sessions("zf-recovery-"):
                    shutil.rmtree(old)

    def test_second_protocol_reports_every_mebibyte(self):
        import re
        import rev43_usb

        class Port:
            data = b"SIZE 4194304\r\n" + bytes(4 << 20) + b"\r\nDONE %08x\r\n> " % zlib.crc32(bytes(4 << 20))
            in_waiting = 1 << 20
            def read(self, n):
                chunk, self.data = self.data[:n], self.data[n:]
                return chunk
            def write(self, data):
                return len(data)

        self.run_camera(Camera(self.old), "rev43")
        with usb._reading("backup"):
            rev43_usb.Rev43Channel(Port()).nor_pull_bytes(16 << 20, 4 << 20)
        done = [int(n) >> 20 for n in re.findall(r"phase=backup done=(\d+) total=134217728", self.log.getvalue())]
        self.assertEqual(done, [17, 18, 19, 20])
        self.assertIsNone(rev43_usb.on_read)

    def test_sha_json_names_every_file(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        folder = self.backup()
        session = "--backup-session", str(folder)
        self.assertEqual(self.cli("verify-backup", *session)[0], 0)
        self.assertEqual(self.write(self.new, *session, "--apply")[0], 0)
        files = json.loads((folder / "SHA256.json").read_text())["files"]
        self.assertEqual(set(files), {
            "nor-full-128m.bin", "nor-bootloader-0x00000000.bin", "eg-live-before.bin",
            "snor-user-0x05980000.bin", "nor-postverify-128m.bin", "eg-live-after.bin"})
        for name, entry in files.items():
            self.assertEqual(entry["sha256"], usb.sha256_file(folder / name))
            self.assertEqual(entry["bytes"], (folder / name).stat().st_size)
            self.assertTrue(entry["area"] and entry["purpose"])

    def test_interrupted_write_is_explained_and_recovers(self):
        for protocol in ("sap1", "rev43"):
            with self.subTest(protocol):
                camera = Camera(self.old)
                before = bytes(camera.nor)
                self.run_camera(camera, protocol)
                camera.stop_after = 1
                code, log = self.write(self.new, "--apply")
                self.assertEqual(code, 1)
                self.assertIn("mix of old and new firmware", log)
                self.assertNotEqual(bytes(camera.nor), before)
                backup = self.sessions()[-1] / "eg-live-before.bin"
                camera.stop_after = None
                code, log = self.cli("flash-eg", "--eg", str(backup), "--backup-dir", str(self.root), "--apply")
                self.assertEqual(code, 0, log)
                self.assertTrue(bytes(camera.nor) == before)
                import shutil
                for old in self.sessions():
                    shutil.rmtree(old)

    def test_block_write_continues_after_a_dropout(self):
        for how in ("old", "new", "half"):
            with self.subTest(how):
                camera = Camera(self.old)
                camera.dropouts = {0: how, 2: how}
                camera.job = "success"
                self.run_camera(camera, "sap1")
                with patch("time.sleep"):
                    code, log = self.write(self.new, "--apply")
                self.assertEqual(code, 0, log[-900:])
                self.assertEqual(camera.nor[E:E + len(self.new)], self.new)
                self.assertIn("Continuing", log)

    def replug(self, before, after, first="old", *extra, drops=None):
        """Pull the cable during a write. `before` and `after` tell which camera is on which port."""
        camera = before["offline"]
        camera.dropouts, camera.job = drops or {1: first}, "success"
        self.run_camera(camera, "sap1")
        ports, clock = dict(before), [0.0]

        def sapp(tool, tty, args, **options):
            clock[0] += 1
            if tty not in ports:
                clock[0] += 5  # the real tool looks for the port that long
                raise usb.LinkLost(usb.LOST)
            try:
                return ports[tty].sapp(tool, tty, args, **options)
            except usb.LinkLost:
                self.pulled = clock[0]
                ports.clear()
                ports.update({k: v for k, v in before.items() if v is not camera})
                raise

        def sleep(seconds):
            clock[0] += seconds
            if hasattr(self, "pulled") and clock[0] > self.pulled + 3:
                ports.clear()
                ports.update(after)

        with patch.object(usb, "run_sapp", sapp), patch.object(usb, "run_sapp_chain", chain_of(sapp)), \
             patch.object(usb, "_sapp_ports", lambda **_: list(ports)), \
             patch.object(usb, "_port_present", lambda tty: tty in ports), \
             patch.object(usb.time, "sleep", sleep), patch.object(usb.time, "monotonic", lambda: clock[0]):
            code, log = self.write(self.new, "--apply", *extra)
        self.waited = clock[0] - self.pulled
        del self.pulled
        return code, log

    def test_the_same_camera_on_another_port_is_followed(self):
        for how in ("old", "new", "half"):
            with self.subTest(how):
                camera = Camera(self.old)
                code, log = self.replug({"offline": camera}, {"other": camera}, how)
                self.assertEqual(code, 0, log[-900:])
                self.assertIn("The camera is on other now", log)
                self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)

    def test_a_write_never_goes_on_in_another_camera(self):
        """The other camera holds the same firmware, but its own settings and calibration."""
        for case, before, after, said in (
            ("same port", (), "offline", "Another camera is connected now"),
            ("another port", (), "other", "Another camera is connected now"),
            ("was there all the time", ("other",), "other", "USB connection broke off"),
        ):
            with self.subTest(case):
                camera, second = Camera(self.old), Camera(self.old)
                second.job = "success"
                second.nor[usb.NOR_SNOR_USER_BASE:usb.NOR_SNOR_USER_BASE + 16] = b"another camera!!"
                second.nor[5] ^= 1  # another bootloader is no reason for an alarm
                held = bytes(second.nor)
                code, log = self.replug({"offline": camera} | {port: second for port in before}, {after: second})
                self.assertEqual(code, 1, log[-900:])
                self.assertIn(said, log)
                self.assertNotIn(usb.BOOT_CHANGED, log)
                self.assertIn("mix of old and new firmware", log)
                self.assertEqual("The bootloader differs from the backup" in log, "Another" in said)
                self.assertTrue(second.nor == held)

    def test_a_recovery_without_a_backup_never_goes_on_in_an_unknown_camera(self):
        """--skip-backup: the read at the start of this job is all there is to compare with."""
        recovery = "--skip-backup", *self.record(self.new)
        settings = slice(usb.NOR_SNOR_USER_BASE, usb.NOR_FULL_SIZE)
        for port in ("offline", "other"):
            for case in ("same", "another", "blank"):
                with self.subTest(f"{case} camera, {port}"):
                    camera, second = Camera(self.old), Camera(self.old)
                    if case == "blank":  # two cameras without settings look the same
                        camera.nor[settings] = second.nor[settings] = bytes(usb.NOR_SNOR_USER_SIZE)
                    second.nor[usb.NOR_SNOR_USER_BASE + 9] = case == "another"
                    second.job, held = "success", bytes(second.nor)
                    code, log = self.replug(
                        {"offline": camera}, {port: camera if case == "same" else second}, "old", *recovery)
                    said = {"same": "Continuing", "another": "Another camera is connected now",
                            "blank": "cannot tell whether this is the same camera"}[case]
                    self.assertEqual(code, case != "same", log[-900:])
                    self.assertIn(said, log)
                    self.assertTrue(second.nor == held)

    def settings_recovery(self):
        """A camera whose settings differ from the saved ones in 20 blocks, and the arguments to restore them."""
        camera, S = Camera(self.old), usb.NOR_SNOR_USER_BASE
        saved = self.saved_settings(camera.nor[S:])
        camera.nor[S + 7 * U:S + 27 * U] = b"\x77" * (20 * U)
        camera.snor_open, camera.job = True, "success"
        return camera, saved, ("--skip-backup", *self.record(self.new), "--snor", str(saved))

    def assert_recovered(self, camera, saved, code, log):
        self.assertEqual(code, 0, log[-900:])
        self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)
        self.assertTrue(camera.nor[usb.NOR_SNOR_USER_BASE:] == saved.read_bytes())

    def goes_on_after_a_dropout(self, port):
        # 4 firmware blocks, then 20 settings blocks: the cable comes out in each part and at the last block.
        for block in (1, 10, 23):
            for how in ("old", "new", "half"):
                with self.subTest(block=block, how=how):
                    camera, saved, recovery = self.settings_recovery()
                    code, log = self.replug({"offline": camera}, {port: camera}, "old", *recovery, drops={block: how})
                    self.assert_recovered(camera, saved, code, log)
                    self.assertEqual(camera.written, 24 - (how == "new"))  # no block was sent twice
                    self.assertIn("Continuing", log)

    def test_a_recovery_with_settings_goes_on_after_a_dropout_on_the_same_port(self):
        self.goes_on_after_a_dropout("offline")

    def test_a_recovery_with_settings_goes_on_after_a_dropout_on_a_new_port(self):
        self.goes_on_after_a_dropout("other")

    def test_a_recovery_with_settings_survives_two_dropouts(self):
        camera, saved, recovery = self.settings_recovery()
        code, log = self.replug({"offline": camera}, {"other": camera}, "old", *recovery,
                                drops={2: "half", 15: "new"})
        self.assert_recovered(camera, saved, code, log)
        self.assertEqual(log.count("Continuing"), 2)

    def test_a_block_that_always_breaks_off_ends_a_recovery_with_settings(self):
        camera, saved, recovery = self.settings_recovery()
        push, broken = camera.push, []

        def breaking(off, data):
            if camera.written == 10:
                broken.append(off)
                camera.dropouts[10] = "half"
            push(off, data)

        camera.push = breaking
        code, log = self.replug({"offline": camera}, {"offline": camera}, "old", *recovery, drops={99: "old"})
        self.assertEqual((code, camera.written, len(broken)), (1, 10, usb.USB_TRIES + 1), log[-900:])
        self.assertIn("The bootloader is unchanged", log)
        self.assertIn("mix of old and new firmware", log)
        camera.push, camera.dropouts = push, {}
        self.run_camera(camera, "sap1")
        code, log = self.write(self.new, "--apply", *recovery)
        self.assert_recovered(camera, saved, code, log)

    def test_a_recovery_with_settings_never_goes_on_in_a_second_camera(self):
        S = usb.NOR_SNOR_USER_BASE
        for port in ("offline", "other"):
            for case in ("own calibration", "as the first one was at the start"):
                with self.subTest(case, port=port):
                    camera, _, recovery = self.settings_recovery()
                    second = Camera(self.old)
                    second.nor[:] = camera.nor
                    second.snor_open, second.job = True, "success"
                    if case == "own calibration":
                        second.nor[S + 500 * U] = 0x33
                    held = bytes(second.nor)
                    code, log = self.replug({"offline": camera}, {port: second}, "old", *recovery, drops={10: "half"})
                    self.assertEqual((code, camera.written, second.written), (1, 10, 0), log[-900:])
                    self.assertTrue(second.nor == held)
                    self.assertIn("Another camera is connected now", log)
                    self.assertIn("mix of old and new firmware", log)

    def test_empty_settings_still_end_a_recovery_with_settings_after_a_dropout(self):
        camera, saved, recovery = self.settings_recovery()
        camera.nor[usb.NOR_SNOR_USER_BASE:] = bytes(usb.NOR_SNOR_USER_SIZE)
        self.saved_settings(bytes(7 * U) + b"\x11" * (20 * U) + bytes(usb.NOR_SNOR_USER_SIZE - 27 * U))
        code, log = self.replug({"offline": camera}, {"offline": camera}, "old", *recovery, drops={10: "half"})
        self.assertEqual((code, camera.written), (1, 10), log[-900:])
        self.assertIn("cannot tell whether this is the same camera", log)

    def test_a_settings_file_chosen_by_hand_must_match_its_backup(self):
        camera, saved, recovery = self.settings_recovery()
        good, receipt = saved.read_bytes(), self.root / "backup-receipt.json"
        written = receipt.read_text()
        damaged = bytearray(good)
        damaged[len(good) // 2] ^= 1
        full = self.root / "nor-full-128m.bin"
        full.write_bytes(bytes(usb.NOR_SNOR_USER_BASE) + damaged)
        self.run_camera(camera, "sap1")
        eg = recovery[:-2]
        mismatch = "does not match the receipt of its backup"
        for case, path, data, doc, said in (
            ("damaged", saved, damaged, written, mismatch),
            ("damaged full file", full, None, written, mismatch),
            ("no checksum", saved, good, None, usb.NO_SNOR_CHECKSUM),
            ("damaged receipt", saved, good, "{", usb.DAMAGED_RECEIPT),
        ):
            with self.subTest(case):
                if data is not None:
                    path.write_bytes(data)
                receipt.unlink(missing_ok=True)
                if doc is not None:
                    receipt.write_text(doc)
                code, log = self.write(self.new, "--apply", *eg, "--snor", str(path))
                self.assertEqual((code, camera.written), (1, 0), log[-900:])
                self.assertIn(said, log)
        # The app names what it checked instead.
        receipt.unlink()
        saved.write_bytes(good)
        code, log = self.write(self.new, "--apply", *recovery, "--expected-snor-sha256", "0" * 64)
        self.assertEqual((code, camera.written), (1, 0), log[-900:])
        code, log = self.write(self.new, "--apply", *recovery, "--expected-snor-sha256", usb.sha256_bytes(good))
        self.assert_recovered(camera, saved, code, log)

    def test_a_damaged_receipt_beside_the_firmware_is_named(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        record = self.record(self.new)
        receipt = Path(record[1]).parent / "backup-receipt.json"
        for text in ("{", "5", '{"validation_round1": 5}', '{"validation_round1": {"passed": true, "hw_anchor_checks": [5]}}'):
            with self.subTest(text):
                receipt.write_text(text)
                code, log = self.write(self.new, "--skip-backup", "--apply", *record)
                self.assertEqual((code, camera.written), (1, 0), log[-900:])
                self.assertIn(usb.CHANGED_BACKUP if "hw_anchor" in text else usb.DAMAGED_RECEIPT, log)
                self.assertNotIn("Traceback", log)

    def test_a_damaged_receipt_of_a_backup_is_named(self):
        for text in ("{", "5", '{"validation_round1": 5}'):
            with self.subTest(text), tempfile.TemporaryDirectory() as temp:
                (Path(temp) / "backup-receipt.json").write_text(text)
                with self.assertRaisesRegex(ValueError, re.escape(usb.DAMAGED_RECEIPT)):
                    usb._load_backup(Path(temp))
                # The search for Nikon's original only skips it.
                (session := Path(temp) / "zf-nor-backup-x").mkdir()
                (session / "backup-receipt.json").write_text(text)
                self.assertIsNone(usb.find_stock_backup_in_dir(Path(temp)))

    def test_another_camera_at_the_final_check_is_named(self):
        camera, second = Camera(self.old), Camera(self.new)
        second.nor[usb.NOR_SNOR_USER_BASE + 9] = 7
        self.run_camera(camera, "sap1")
        now = [camera]

        def sapp(tool, tty, args, **options):
            if args[0] == "nor-pull" and camera.written == 4:
                now[0] = second
            return now[0].sapp(tool, tty, args, **options)

        with patch.object(usb, "run_sapp", sapp), patch.object(usb, "run_sapp_chain", chain_of(sapp)):
            code, log = self.write(self.new, "--apply")
        self.assertEqual((code, second.written), (1, 0), log[-900:])
        self.assertIn(f"error: {usb.BAD_SETTINGS}", log)
        for wrong in ("could not be completed", "All units were written", usb.BAD_FINAL_CHECK):
            self.assertNotIn(wrong, log)

    def test_blank_settings_still_tell_that_the_cable_moved_before_the_first_write(self):
        camera, second = Camera(self.old), Camera(self.old)
        camera.nor[usb.NOR_SNOR_USER_BASE:] = bytes(usb.NOR_SNOR_USER_SIZE)
        second.nor[usb.NOR_SNOR_USER_BASE + 9] = 7
        self.run_camera(camera, "sap1")
        now = [camera]

        def sapp(tool, tty, args, **options):
            if args == ["nor-stat"] and pulled:
                now[0] = second
            if args[0] == "nor-pull":
                pulled.append(1)
            return now[0].sapp(tool, tty, args, **options)

        pulled = []
        with patch.object(usb, "run_sapp", sapp), patch.object(usb, "run_sapp_chain", chain_of(sapp)):
            code, log = self.write(self.new, "--skip-backup", "--apply", *self.record(self.new))
        self.assertEqual((code, camera.written, second.written), (1, 0, 0), log[-900:])
        self.assertIn("Another camera is connected now", log)
        # Without a move such a camera is recovered.
        self.run_camera(camera, "sap1")
        code, log = self.write(self.new, "--skip-backup", "--apply", *self.record(self.new))
        self.assertEqual((code, camera.nor[E:E + len(self.new)] == self.new), (0, True), log[-900:])

    def test_a_cable_that_moves_at_the_last_check_is_waited_for(self):
        for stop_after, code in ((None, 0), (1, 1)):  # after a complete write, and after a broken one
            with self.subTest(stop_after=stop_after):
                camera, out = Camera(self.old), []
                camera.stop_after = stop_after
                self.run_camera(camera, "sap1")

                def present(_tty):
                    out.append(camera.written == (stop_after or 4) and out.count(True) < 3)
                    return not out[-1]

                with patch.object(usb, "_port_present", present), patch.object(usb.time, "sleep"):
                    result, log = self.write(self.new, "--apply")
                self.assertEqual((result, out.count(True)), (code, 3), log[-900:])
                self.assertIn("The bootloader is unchanged", log)

    def test_a_cable_that_moves_again_during_the_checks_is_noticed(self):
        """The camera is recognised after a dropout. Then the cable comes out again and goes into another one."""
        settings = (usb.NOR_FULL_SIZE // U - usb.NOR_SNOR_UNITS_START + 63) // 64
        camera, second = Camera(self.old), Camera(self.old)
        second.nor[usb.NOR_SNOR_USER_BASE + 9] = 7
        held = bytes(second.nor)
        camera.dropouts, camera.job, second.job = {1: "old"}, "success", "success"
        self.run_camera(camera, "sap1")
        now, out = [camera], []

        def sapp(tool, tty, args, **options):
            return now[0].sapp(tool, tty, args, **options)

        def chain(tool, tty, commands, on_result=None):
            result = chain_of(sapp)(tool, tty, commands, on_result)
            if camera.dropouts == {} and not out and len(commands) == settings:
                out.append(3)
            return result

        def present(_tty):
            if out and out[0]:
                out[0] -= 1
                now[0] = second
                return False
            return True

        with patch.object(usb, "run_sapp", sapp), patch.object(usb, "run_sapp_chain", chain), \
             patch.object(usb, "_port_present", present), patch.object(usb.time, "sleep"), \
             patch.object(usb, "_sapp_ports", lambda **_: ["offline"]):
            code, log = self.write(self.new, "--apply")
        self.assertEqual((code, out, second.written, second.nor == held), (1, [0], 0, True), log[-900:])
        self.assertIn("Another camera is connected now", log)

    def test_empty_settings_do_not_hide_a_changed_bootloader(self):
        camera = Camera(self.old)
        camera.nor[usb.NOR_SNOR_USER_BASE:] = bytes(usb.NOR_SNOR_USER_SIZE)
        camera.stray_write = 1234
        code, log = self.replug({"offline": camera}, {"offline": camera}, "old", "--skip-backup", *self.record(self.new))
        self.assertEqual(code, 1, log[-900:])
        self.assertIn(usb.BOOT_CHANGED, log)

    def test_two_cameras_after_a_dropout_are_not_guessed(self):
        camera, second = Camera(self.old), Camera(self.old)
        held = bytes(second.nor)
        code, log = self.replug({"offline": camera}, {"one": camera, "two": second})
        self.assertEqual((code, second.nor == held), (1, True), log[-900:])
        self.assertIn("USB connection broke off", log)

    def test_a_cable_that_stays_out_ends_the_job_soon(self):
        camera = Camera(self.old)
        code, log = self.replug({"offline": camera}, {})
        self.assertEqual(code, 1)
        self.assertLess(self.waited, usb.REPLUG_SECONDS + 3)
        for text in ("Plug it back in within 25 seconds", "USB connection broke off", "mix of old and new firmware"):
            self.assertIn(text, log)

    def test_a_changed_bootloader_is_found_right_after_a_dropout(self):
        camera = Camera(self.old)
        camera.stray_write = 1234
        code, log = self.replug({"offline": camera}, {"offline": camera})
        self.assertEqual(code, 1, log[-900:])
        self.assertIn(usb.BOOT_CHANGED, log)
        self.assertEqual(log.count("[HW VERIFIED]"), 1, log[-900:])

    def test_only_the_checked_file_is_written(self):
        camera = Camera(self.old)
        before = bytes(camera.nor)
        self.run_camera(camera, "sap1")
        good = hashlib.sha256(self.new).hexdigest()
        code, log = self.write(self.old, "--apply", "--expected-eg-sha256", good)
        self.assertNotEqual(code, 0)
        self.assertIn("changed after the check", log)
        self.assertEqual(camera.nor, before)
        code, _ = self.write(self.new, "--apply", "--expected-eg-sha256", good)
        self.assertEqual(code, 0)

    def test_one_backup_serves_the_check_and_the_write(self):
        for protocol in ("sap1", "rev43"):
            with self.subTest(protocol):
                camera = Camera(self.old)
                self.run_camera(camera, protocol)
                session = self.backup()
                self.assertEqual(self.cli("verify-backup", "--backup-session", str(session))[0], 0)
                reuse = "--backup-session", str(session)
                for extra in ((), (), ("--apply",)):  # checking twice must also work
                    code, log = self.write(self.new, *reuse, *extra)
                    self.assertEqual(code, 0, log)
                self.assertEqual(self.sessions(), [session])
                self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)
                code, log = self.write(self.old, *reuse, "--apply")
                self.assertEqual(code, 1)
                self.assertIn("already used for a write", log)
                import shutil
                shutil.rmtree(session)

    def test_reused_backup_must_match_the_camera_and_its_files(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        session = self.backup()
        self.assertEqual(self.cli("verify-backup", "--backup-session", str(session))[0], 0)
        reuse = "--backup-session", str(session), "--apply"
        camera.nor[usb.NOR_SNOR_USER_BASE + 5000] ^= 1  # another camera, or changed settings
        code, log = self.write(self.new, *reuse)
        self.assertEqual(code, 1)
        self.assertIn("differs from the camera", log)
        self.assertIn("Nothing was written to the camera.", log)
        camera.nor[usb.NOR_SNOR_USER_BASE + 5000] ^= 1
        saved = session / "nor-full-128m.bin"
        data = bytearray(saved.read_bytes())
        data[777] ^= 1
        saved.write_bytes(data)
        code, log = self.write(self.new, *reuse)
        self.assertEqual(code, 1)
        self.assertIn("The backup files changed", log)
        self.assertEqual(camera.written, 0)

    PADDING, BETWEEN = usb.NOR_EG_BASE + usb.EG_FULL_SIZE, usb.NOR_EG_END_ALIGNED + 2 * U
    FIRMWARE, SETTINGS = E + 500 * U, usb.NOR_SNOR_USER_BASE + 3 * U
    # (bytes that change, the first line of the message, its second line names an area outside both files)
    DIFFERENCES = (
        ((FIRMWARE,), usb.BAD_FINAL_CHECK, False),
        ((PADDING,), usb.BAD_OTHER_AREA, False),
        ((BETWEEN,), usb.BAD_OTHER_AREA, False),
        ((SETTINGS,), usb.BAD_SETTINGS, False),
        ((FIRMWARE, PADDING), usb.BAD_OTHER_AREA, False),
        ((FIRMWARE, SETTINGS), usb.BAD_SETTINGS, False),
        ((FIRMWARE, BETWEEN, SETTINGS), usb.BAD_SETTINGS, True),
        ((1234, FIRMWARE, PADDING, SETTINGS), usb.BOOT_CHANGED, False),
    )

    def assert_difference(self, code, log, said, also):
        """The widest area decides, and a changed bootloader comes before everything."""
        self.assertEqual(code, 1, log[-900:])
        self.assertIn(f"error: {said}", log)
        self.assertEqual(usb.ALSO_OUTSIDE in log, also)
        for wrong in ("Nothing was written", "All units were written", "could not be completed", "ROUND 2 PASS", "start SAPP again"):
            self.assertNotIn(wrong, log)

    def test_the_final_check_names_the_widest_area_that_differs(self):
        """Also without any block to write. Only a difference in nothing but the firmware asks for another check."""
        for protocol in ("sap1", "rev43"):
            for target in (self.new, self.old):
                for changed, said, also in self.DIFFERENCES:
                    with self.subTest(protocol, blocks=target is self.new, changed=changed):
                        camera = Camera(self.old)
                        self.run_camera(camera, protocol)
                        read, starts = camera.read, []

                        def stray(off, size):
                            starts.extend([1] if off == 0 else [])
                            if off == 0 and len(starts) == 2:  # the read after the write
                                for at in changed:
                                    camera.nor[at] ^= 1
                            return read(off, size)

                        camera.read = stray
                        code, log = self.write(target, "--apply", "--skip-backup", *self.record(target))
                        self.assertEqual(camera.written, 4 if target is self.new else 0)
                        self.assert_difference(code, log, said, also)
                        self.assertEqual("Run Preflight again" in log, said == usb.BAD_FINAL_CHECK)
                        self.assertEqual("both files again" in log, said == usb.BAD_SETTINGS)

    def test_a_check_after_a_write_compares_everything(self):
        """The final check could not run. The same check later passes only if all five parts are right."""
        for protocol in ("sap1", "rev43"):
            camera = Camera(self.old)
            self.run_camera(camera, protocol)
            with patch.object(usb, "_check_boot", side_effect=usb.LinkLost(usb.LOST)):
                code, log = self.write(self.new, "--apply")
            self.assertEqual((code, "All units were written" in log), (1, True), log[-900:])
            rest = re.search(r"^\[AFTER WRITE\] (.+)$", log, re.M)[1]
            good = bytes(camera.nor)
            check = lambda *extra: self.write(self.new, *extra, "--expected-rest", rest)  # noqa: E731
            code, log = check("--skip-backup")
            self.assertEqual(code, 0, log[-900:])
            self.assertIn("\n[VALIDATE ROUND 2 PASS]", log)
            self.assertIn('"units_to_write": 0', log)
            erased = (range(4096), usb.BOOT_CHANGED, False)  # reads back blank
            for changed, said, also in (*self.DIFFERENCES, erased):
                with self.subTest(protocol, changed=changed):
                    camera.nor[:] = good
                    for at in changed:
                        camera.nor[at] = 0xFF if changed is erased[0] else camera.nor[at] ^ 1
                    self.assert_difference(*check("--skip-backup"), said, also)
            # It never belongs to a write, to settings or to a new installation.
            camera.nor[:], camera.written = good, 0
            settings = "--snor", str(self.saved_settings(good[usb.NOR_SNOR_USER_BASE:]))
            for extra in (("--skip-backup", "--apply", *self.record(self.new)), ("--skip-backup", *settings), ()):
                code, log = check(*extra)
                self.assertEqual((code, "--expected-rest only checks" in log), (1, True), log[-900:])
            with self.assertRaises(SystemExit):
                self.write(self.new, "--skip-backup", "--expected-rest", "boot=1")
            self.assertEqual(camera.written, 0)

    def test_a_blank_camera_is_never_restarted(self):
        """An erased bootloader looks the same as a bad connection."""
        for protocol in ("sap1", "rev43"):
            with self.subTest(protocol):
                camera = Camera(self.old)
                self.run_camera(camera, protocol)
                camera.nor[:4096] = b"\xff" * 4096
                code, log = self.write(self.old, "--skip-backup")
                self.assertEqual((code, f"error: {usb.BLANK}\n" in log), (1, True), log[-900:])
                self.assertIn("Leave the camera switched on", usb.BLANK)

    def test_the_bootloader_comes_before_every_other_final_check(self):
        """It changes after the read-back: the camera's own checksums tell, even if only one of them arrives."""
        for protocol in ("sap1", "rev43"):
            for answers in (True, False):
                with self.subTest(protocol, answers=answers):
                    camera = Camera(self.old)
                    self.run_camera(camera, protocol)
                    read, crc, done = camera.read, camera.crc, []

                    def last(off, size):
                        data = read(off, size)
                        if camera.written == 4 and off + size == usb.NOR_FULL_SIZE:
                            camera.nor[4321] ^= 1
                            done.append(1)
                        return data

                    def silent(off, size):
                        if done and size == usb.NOR_EG_BASE and not answers:
                            raise usb.LinkLost(usb.LOST)
                        return crc(off, size)

                    camera.read, camera.crc = last, silent
                    code, log = self.write(self.new, "--apply")
                    self.assertEqual((code, len(done)), (1, 1), log[-900:])
                    self.assertIn(f"error: {usb.BOOT_CHANGED}", log)

    def test_a_damaged_read_back_file_says_nothing_about_the_camera(self):
        """rev43 reads its file from the disk again. Only the camera's own checksum can then raise the alarm."""
        import rev43_usb
        pull = rev43_usb._pull_full_nor_to_file
        for broken, said in ((False, "All units were written, but the final check could not be completed"),
                             (True, f"error: {usb.BOOT_CHANGED}")):
            with self.subTest(broken=broken):
                camera = Camera(self.old)
                self.run_camera(camera, "rev43")

                def damaged(ch, path, label):
                    done = pull(ch, path, label)
                    if label.startswith("POST"):
                        with path.open("r+b") as saved:
                            saved.write(b"x")
                        camera.nor[1234] ^= broken
                    return done

                with patch.object(rev43_usb, "_pull_full_nor_to_file", damaged):
                    code, log = self.write(self.new, "--apply")
                self.assertEqual((code, said in log), (1, True), log[-900:])
                self.assertEqual(usb.BOOT_CHANGED in log, broken)

    def test_the_app_finds_the_words_of_the_helper(self):
        source = Path(__file__).resolve().parents[1] / "crates/zf-repacker-gui/src"
        code = (source / "sapp_runner.rs").read_text(encoding="utf-8") + (source / "views/sapp_flash.rs").read_text(encoding="utf-8")
        word = lambda name: re.search(rf'const {name}: &str = "(.+?)";', code)[1]  # noqa: E731
        for name, text in (("DIFFERENCE", usb.BAD_FINAL_CHECK), ("OTHER_AREA", usb.BAD_OTHER_AREA), ("BAD_SETTINGS", usb.BAD_SETTINGS)):
            self.assertEqual(word(name), text)
            self.assertIn(word("DIFFERS"), text)
            self.assertEqual(word("SETTINGS_DIFFER") in text, name == "BAD_SETTINGS")
            self.assertEqual(word("OUTSIDE_DIFFERS") in text, name == "OTHER_AREA")
        self.assertIn(word("OUTSIDE_DIFFERS"), usb.ALSO_OUTSIDE)
        self.assertIn(f"\n{usb.BLANK}\t", (source / "theme/translations.tsv").read_text(encoding="utf-8"))

    def test_usb_dies_between_the_last_block_and_the_check(self):
        for protocol in ("sap1", "rev43"):
            for settings in (False, True):
                with self.subTest(protocol, settings=settings):
                    camera = Camera(self.old)
                    camera.snor_open = settings
                    self.run_camera(camera, protocol)
                    extra = ()
                    if settings:
                        saved = camera.nor[usb.NOR_SNOR_USER_BASE:]
                        saved[7 * U] ^= 1
                        extra = "--snor", str(self.saved_settings(saved))

                    def dead(read_crc, expected):
                        raise usb.LinkLost(usb.LOST)

                    with patch.object(usb, "_check_boot", dead):
                        code, log = self.write(self.new, "--apply", "--skip-backup", *self.record(self.new), *extra)
                    self.assertEqual((code, camera.written), (1, 4 + settings), log[-900:])
                    self.assertIn("All units were written, but the final check could not be completed", log)
                    self.assertNotIn("mix of old and new", log)
                    self.assertNotIn("The bootloader is unchanged", log)
                    self.assertEqual("both files again" in log, settings)
                    self.assertEqual("run Preflight again" in log, not settings)

    def test_a_changed_bootloader_keeps_the_camera_switched_on(self):
        for protocol in ("sap1", "rev43"):
            for stop_after in (None, 1):  # after a complete write, and after a broken one
                with self.subTest(protocol, stop_after=stop_after):
                    camera = Camera(self.old)
                    self.run_camera(camera, protocol)
                    camera.stray_write, camera.stop_after = 1234, stop_after
                    code, log = self.write(self.new, "--apply")
                    self.assertEqual(code, 1)
                    self.assertIn(usb.BOOT_CHANGED, log)
                    for wrong in ("start SAPP again", "Use Recovery", "Nothing was written"):
                        self.assertNotIn(wrong, log.split(usb.BOOT_CHANGED)[1])

    def test_a_found_difference_is_not_a_check_that_could_not_run(self):
        holds = usb.file_holds
        for protocol in ("sap1", "rev43"):
            for difference in (True, False):
                with self.subTest(protocol, difference=difference):
                    camera = Camera(self.old)
                    self.run_camera(camera, protocol)
                    if difference:
                        camera.stray_write = usb.NOR_EG_BASE + 500 * usb.EG_UNIT
                        broken = contextlib.nullcontext()
                    else:
                        broken = patch.object(usb, "file_holds", lambda p, d: p.name != "eg-live-after.bin" and holds(p, d))
                    with broken:
                        code, log = self.write(self.new, "--apply")
                    self.assertEqual(code, 1)
                    self.assertEqual(usb.BAD_FINAL_CHECK in log, difference, log[-900:])
                    self.assertEqual("All units were written" in log, not difference, log[-900:])

    def test_a_stopped_write_with_settings_names_both_files(self):
        for finished, fault in ((False, usb.Mismatch), (True, usb.Mismatch), (True, usb.LinkLost)):
            for settings in (False, True):
                with self.subTest(finished=finished, fault=fault, settings=settings):
                    with self.assertRaises(RuntimeError) as caught, usb._WriteGuard(settings) as guard:
                        guard.started, guard.finished = True, finished
                        raise fault("x")
                    self.assertEqual("both files again, the firmware and the settings" in str(caught.exception), settings)
                    if fault is usb.Mismatch:
                        self.assertEqual("a backup or a stock EG" in str(caught.exception), not settings)

    def test_the_messages_for_a_busy_port_and_a_lost_link_are_careful(self):
        self.assertIn("Never stop or close a copy of this app", usb.PORT_BUSY)
        for text in (usb.LOST, usb.FLASH_ERROR):
            self.assertIn("only if nothing was written yet", text)

    def test_a_changed_bootloader_is_added_to_the_note_of_the_app(self):
        note = self.root / usb.WRITE_NOTE
        for protocol in ("sap1", "rev43"):
            for before in (None, b"Only the firmware (EG) was part of this write.\n", b"no line end"):
                with self.subTest(protocol, before=before):
                    note.unlink(missing_ok=True)
                    if before is not None:
                        note.write_bytes(before)
                    camera = Camera(self.old)
                    self.run_camera(camera, protocol)
                    camera.stray_write = 1234
                    code, log = self.write(self.new, "--apply")
                    self.assertEqual((code, usb.BOOT_CHANGED in log), (1, True), log[-900:])
                    if before is None:
                        self.assertFalse(note.exists())
                        continue
                    lines = note.read_text().splitlines()
                    self.assertEqual(lines, [*before.decode().splitlines(), usb.BOOT_NOTE.strip()])
                    usb._note_boot_changed(self.root)
                    self.assertEqual(note.read_text().splitlines(), lines, "added once")

    def test_a_note_that_cannot_be_written_never_hides_the_bootloader_alarm(self):
        (self.root / usb.WRITE_NOTE).mkdir()
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        camera.stray_write = 1234
        code, log = self.write(self.new, "--apply")
        self.assertEqual((code, f"error: {usb.BOOT_CHANGED}" in log), (1, True), log[-900:])
        self.assertNotIn("Nothing was written", log)

    def test_bootloader_is_checked_after_a_broken_write(self):
        for protocol in ("sap1", "rev43"):
            with self.subTest(protocol):
                camera = Camera(self.old)
                self.run_camera(camera, protocol)
                camera.stop_after = 1
                code, log = self.write(self.new, "--apply")
                self.assertEqual(code, 1)
                self.assertIn("The bootloader is unchanged", log)
                self.assertIn("mix of old and new firmware", log)

    def test_a_loose_cable_is_waited_for(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        camera.dropouts, camera.job = {1: "half"}, "ok"
        there = iter([True, False, False, True])
        with patch.object(usb, "_port_present", lambda _tty: next(there, True)), patch.object(usb.time, "sleep"):
            code, log = self.write(self.new, "--apply")
        self.assertEqual(code, 0, log)
        self.assertIn("Plug it back in within 25 seconds", log)
        self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)

    def test_flash_error_stops_before_writing(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        camera.poisoned = True
        before = bytes(camera.nor)
        code, log = self.write(self.new, "--apply")
        self.assertEqual(code, 1)
        self.assertIn("poisoned", log)
        self.assertIn("Nothing was written", log)
        self.assertTrue(bytes(camera.nor) == before)

    def test_damaged_history_does_not_block_the_camera(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        camera.history_broken = True
        code, log = self.cli("probe")
        self.assertEqual(code, 0, log)
        self.assertIn("History unavailable", log)

    def test_install_needs_complete_c301_firmware(self):
        camera = Camera(member(payload_with_versions(b"Ver.02.00.00")))
        self.run_camera(camera, "sap1")
        code, log = self.cli("flash-eg", "--repacker-cli", "offline", "--backup-dir", str(self.root), "--apply")
        self.assertEqual(code, 1)
        self.assertIn("does not hold a complete C 3.01 firmware", log)
        self.assertEqual(camera.written, 0)

    def test_stock_lookup_skips_a_damaged_file(self):
        stock = payload_with_versions(fill=7)
        digest = usb.sha256_bytes(stock)
        for day in ("20260101-000000", "20260102-000000"):
            folder = self.root / f"zf-nor-backup-{day}"
            folder.mkdir()
            (folder / "backup-receipt.json").write_text('{"validation_round1":{"eg_is_stock_c301":true}}')
            (folder / "eg-live-before.bin").write_bytes(member(stock))
        newest = self.sessions()[-1] / "eg-live-before.bin"
        with patch.object(usb, "STOCK_EG_PAYLOAD_SHA256", digest):
            self.assertEqual(usb.find_stock_backup_in_dir(self.root), newest)
            damaged = bytearray(newest.read_bytes())
            damaged[12345] ^= 1
            newest.write_bytes(damaged)
            self.assertEqual(usb.find_stock_backup_in_dir(self.root).parent, self.sessions()[0])

    def test_nikon_package_is_explained(self):
        package = self.root / "Z_f_0301.bin"
        with package.open("wb") as out:
            out.truncate(usb.NIKON_PACKAGE_SIZE)
        with self.assertRaisesRegex(ValueError, "complete update file"):
            usb.extract_stock_eg_bytes(package)

    def test_only_one_job_uses_the_camera(self):
        camera = Camera(self.old)
        # Another process holds the lock, like a write that goes on after the app was closed.
        lock = f"{usb.CAMERA_LOCK}-other" if sys.platform == "win32" else self.free_address()
        self.run_camera(camera, "sap1")
        hold = ("import sys, zf_sapp_usb as u; u.CAMERA_LOCK = eval(sys.argv[1])\n"
                "with u._only_one_job(): print('held', flush=True); sys.stdin.read()")
        with patch("subprocess.Popen", REAL_POPEN):
            other = subprocess.Popen([sys.executable, "-B", "-c", hold, repr(lock)], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, cwd=Path(usb.__file__).parent)
        self.addCleanup(other.stdout.close)
        try:
            self.assertTrue(other.stdout.readline())
            with patch.object(usb, "CAMERA_LOCK", lock):
                for command in (("probe",), ("backup", "--backup-dir", str(self.root))):
                    code, log = self.cli(*command)
                    self.assertEqual((code, usb.IN_USE in log), (1, True), log)
                code, log = self.write(self.new, "--apply")
                self.assertEqual((code, usb.IN_USE in log, "Nothing was written" in log), (1, True, True), log)
                self.assertEqual((camera.written, self.sessions()), (0, []))
                other.kill()  # also after a crash
                other.wait()
                other.stdin.close()
                self.assertEqual(self.cli("probe")[0], 0)
        finally:
            other.kill()

    @staticmethod
    def free_address():
        import socket
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()

    @unittest.skipUnless(sys.platform == "win32", "Windows can reserve ranges of TCP ports")
    def test_a_reserved_tcp_port_is_not_another_copy(self):
        import socket
        denied = PermissionError(13, "forbidden by its access permissions", None, 10013)
        with patch.object(socket.socket, "bind", side_effect=denied), usb._only_one_job():
            pass

    @unittest.skipUnless(sys.platform == "win32", "Only Windows refuses to delete an open file")
    def test_a_virus_scanner_does_not_stop_a_write(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        push, held = camera.push, []

        def scanned(off, data):
            """Every block file is opened by another program for a moment, right after it was sent."""
            for path in self.root.rglob(".sap1-unit-*.tmp"):
                held.append(path.open("rb"))
            threading.Timer(0.4, lambda files=held[:]: [f.close() for f in files]).start()
            push(off, data)

        camera.push = scanned
        with patch("time.sleep", REAL_SLEEP):
            code, log = self.write(self.new, "--apply")
        self.assertEqual(code, 0, log[-600:])
        self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)
        self.assertEqual(list(self.root.rglob("*.tmp")), [])

    @unittest.skipUnless(sys.platform == "win32", "Only Windows refuses to open a file that is in use")
    def test_a_file_in_use_is_opened_a_moment_later(self):
        import rev43_usb
        file = self.root / "file"
        file.write_bytes(b"old")
        with patch("time.sleep", REAL_SLEEP):
            for action in (lambda: rev43_usb.write_verified(file, b"new"),
                           lambda: usb.patiently(lambda: file.write_bytes(b"new")),
                           lambda: usb.patiently(file.read_bytes)):
                release = self.hold(file)
                threading.Timer(0.4, release).start()
                action()
                self.assertEqual(file.read_bytes(), b"new")

    @unittest.skipUnless(sys.platform == "win32", "Only Windows refuses to delete an open file")
    def test_a_leftover_file_does_not_fail_a_finished_read(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        pulls = []

        def pull(_bin, _tty, args, **_):
            answer = camera.sapp(_bin, _tty, args)
            pulls.append(args)
            if len(pulls) == 8:  # held for longer than the helper waits
                held.append(open(args[4], "rb"))
            return answer

        held = []
        try:
            with patch.object(usb, "run_sapp", pull), patch("time.sleep", lambda _: REAL_SLEEP(0.01)):
                raw, _ = usb._pull_full_nor_sap1(Path("offline"), "offline", self.root / "nor.bin", "backup", "test")
        finally:
            for file in held:
                file.close()
        self.assertTrue(raw == camera.nor)

    @staticmethod
    def hold(path):
        """Open a file like a program that shares it with nobody. Returns the function that closes it."""
        import ctypes
        kernel = ctypes.WinDLL("kernel32")
        kernel.CreateFileW.restype = ctypes.c_void_p
        handle = kernel.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)
        assert handle != ctypes.c_void_p(-1).value
        return lambda: kernel.CloseHandle(ctypes.c_void_p(handle))

    def test_a_backup_changed_during_the_comparison_is_refused(self):
        """The saved copy is read piece by piece, so its own checksum must cover the same bytes."""
        for command in ("verify-backup", "flash-eg"):
            with self.subTest(command):
                camera = Camera(self.old)
                self.run_camera(camera, "sap1")
                session = self.backup()
                self.assertEqual(self.cli("verify-backup", "--backup-session", str(session))[0], 0)
                real, file = camera.sapp, session / "nor-full-128m.bin"

                def both_change(_bin, _tty, args, **_):
                    if args[0] == "nor-pull" and camera.nor[-1] == 0:  # after the file was checked
                        camera.nor[-1] = 7
                        with file.open("r+b") as out:
                            out.seek(-1, 2)
                            out.write(b"\7")
                    return real(_bin, _tty, args)

                extra = () if command == "verify-backup" else (
                    "--eg", str(self.root / "t.bin"), "--backup-dir", str(self.root), "--apply")
                (self.root / "t.bin").write_bytes(self.new)
                with patch.object(usb, "run_sapp", both_change):
                    code, log = self.cli(command, "--backup-session", str(session), *extra)
                self.assertEqual((code, camera.written), (1, 0), log[-600:])
                self.assertRegex(log, "[Mm]ake a new")
                import shutil
                shutil.rmtree(session)

    def test_long_folder_names_keep_one_call_within_the_windows_limit(self):
        for length in (3, 120, 260, 420, 1000):
            folder = Path("C:/" + "x" * (length - 3))
            count = usb._blocks_per_connection(folder)
            block = 'nor-hash 0x4cd0000 0x10000 + nor-push 0x4cd0000 0x12345678 --in "" + nor-hash 0x4cd0000 0x10000 + '
            self.assertLess(count * (len(block) + len(str(folder / ".sap1-unit-63.tmp"))) + 1000, 32_767, length)
            self.assertEqual(count == usb.BLOCKS_PER_CONNECTION, length < 330, length)

    @unittest.skipUnless(sys.platform == "win32", "Windows drops USB data that is fetched too late")
    def test_transfers_run_with_high_priority(self):
        ask = "import ctypes; k = ctypes.windll.kernel32; print(k.GetPriorityClass(ctypes.c_void_p(-1)))"
        proc = usb._capture_progress([sys.executable, "-c", ask], "backup")
        self.assertEqual(int(proc.stdout), 0x80)

    def test_a_backup_is_readable_on_every_system(self):
        self.run_camera(Camera(self.old), "sap1")
        self.assertEqual(self.cli("backup", "--backup-dir", str(self.root))[0], 0)
        session, = self.sessions()
        for name in ("SHA256SUMS.txt", "SHA256.json", "backup-receipt.json"):
            self.assertNotIn(b"\r", (session / name).read_bytes(), name)

    def test_full_disk_is_reported_before_the_backup(self):
        import collections
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        usage = collections.namedtuple("usage", "total used free")(1, 1, 1000)
        with patch("shutil.disk_usage", return_value=usage):
            code, log = self.cli("backup", "--backup-dir", str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("Not enough free space", log)

    def test_folder_that_cannot_be_written_is_named_before_the_backup(self):
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        file = self.root / "file"
        file.write_bytes(b"")
        for folder in (file, file / "below"):
            code, log = self.cli("backup", "--backup-dir", str(folder))
            self.assertEqual(code, 1)
            self.assertIn("error: The app cannot write to this folder. Choose another one.\n", log)

    def test_write_continues_when_the_app_closes(self):
        class Closed:
            def write(self, _): raise BrokenPipeError
            def flush(self): raise BrokenPipeError
        out = usb._DetachedOutput(Closed())
        print("still running", file=out, flush=True)
        camera = Camera(self.old)
        self.run_camera(camera, "sap1")
        path = self.root / "target.eg.bin"
        path.write_bytes(self.new)
        with patch("sys.stdout", Closed()), patch("sys.stderr", Closed()):
            code = usb.main(["flash-eg", "--eg", str(path), "--backup-dir", str(self.root), "--apply",
                             "--tty", "offline"])
        self.assertEqual(code, 0)
        self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)

    def test_bundled_sapp_can_write_single_blocks(self):
        image = usb._bundled_file("SAPPLED.BIN").read_bytes()
        self.assertEqual(hashlib.sha256(image).hexdigest(), usb.SAPPLED_SHA256)
        # The table of commands that SAPP announces when it connects, 32 bytes.
        start = image.index(bytes.fromhex("1e00ff01ff03ff"))
        ops = list(image[start:start + 32])
        for op in (usb.OP_NOR_STAT, usb.OP_NOR_HASH, usb.OP_NOR_PULL, usb.OP_NOR_PUSH):
            self.assertTrue(ops[op // 8] & (1 << op % 8), hex(op))

    def test_connection_refuses_a_sapp_without_block_writing(self):
        full = dict.fromkeys(("supports_nor_stat", "supports_nor_hash", "supports_nor_pull", "supports_nor_push"), True)
        for missing in (None, *full):
            status = {"protocol": "sap1", **full, **({missing: False} if missing else {})}
            with patch.object(usb, "find_tty", return_value="tty"), \
                 patch.object(usb, "find_sapp_binary", return_value=None), \
                 patch.object(usb, "probe_camera", return_value=status):
                self.assertEqual(usb.main(["probe"]), 1 if missing else 0, missing)

    def test_a_replaced_sapp_file_is_not_copied(self):
        with tempfile.TemporaryDirectory() as folder, \
             patch.object(usb, "SAPPLED_SHA256", "0" * 64):
            self.assertEqual(usb.main(["stage-sappled", folder]), 1)
            self.assertEqual(os.listdir(folder), [])

    def test_card_with_a_second_sapp_file_is_refused(self):
        card = self.root / "card"
        card.mkdir()
        (card / "SAPPLED-OLD.BIN").write_bytes(b"old")
        self.run_camera(Camera(self.old), "sap1")
        self.assertEqual(usb.main(["stage-sappled", str(card)]), 1)
        self.assertFalse((card / "SAPPLED.BIN").exists())
        (card / "SAPPLED-OLD.BIN").unlink()
        self.assertEqual(usb.main(["stage-sappled", str(card)]), 0)


class Tool:
    """`sapp` as a process: options, `--in` files and stdin, lock file and errors as in ZFlashCli, camera in RAM."""
    def __init__(self, camera, temp):
        self.camera, self.temp = camera, temp  # temp: TMPDIR, where the app puts it
        self.chains = []  # (lock option, commands, bytes on stdin)
        self.before = lambda commands: None

    def popen(self, argv, stdin=None, stdout=None, stderr=None, encoding=None, **_):
        if argv[0] == "/usr/bin/caffeinate":
            return types.SimpleNamespace(terminate=lambda: None, wait=lambda: None)
        return Process(self, argv, stdin is not None, encoding)

    def run(self, argv, stdin):
        args, options = argv[1:], {}
        while args[0].startswith("--"):
            options[args[0]], args = args[1], args[2:]
        assert set(options) <= {"--tty", "--lock", "--progress-interval", "--idle-timeout"}
        commands = [[]]
        for arg in args:
            commands.append([]) if arg == "+" else commands[-1].append(arg)
        sources = [c[c.index("--in") + 1] for c in commands if "--in" in c]
        assert sources.count("-") <= 1, "at most one command per invocation may use --in -"
        assert (stdin is not None) == ("-" in sources)
        self.chains.append((options.get("--lock"), commands, stdin and len(stdin)))
        self.before(commands)
        out = []

        def failed(code, **doc):
            return code, out, [dict(t="error", exit=code, sent=False, **doc)]

        for source in sources:  # all local files are read before the port is opened
            if source != "-":
                try:
                    Path(source).read_bytes()
                except OSError as exc:
                    return failed(2, error="local_file", msg=f"--in: {exc}")
        lock = options.get("--lock") or self.temp / "sapp-tty.offline.lock"
        try:
            try:
                os.close(os.open(lock, os.O_RDWR | os.O_CREAT))
            except PermissionError:
                os.close(os.open(lock, os.O_RDONLY))
        except OSError as exc:
            return failed(2, error="local_file", stage="connect", msg=f"lock {lock}: {exc}")
        for command in commands:
            def end(code, error, sent, msg=""):
                out.append(dict(op=command[0], result="NO_FIN", exit=code, error=error, sent=sent, msg=msg))
                return code, out, []
            try:
                if command[0] == "nor-push":
                    off = int(command[1], 0)
                    try:
                        data = stdin if command[4] == "-" else Path(command[4]).read_bytes()
                    except OSError as exc:
                        return end(2, "local_io", True, f"reading {command[4]}: {exc}")
                    assert int(command[2], 0) == zlib.crc32(self.camera.nor[off:off + U])
                    self.camera.push(off, data)
                    reply = {}
                else:
                    reply = self.camera.sapp(None, "offline", command)
            except usb.LinkLost:
                return end(3, "link_lost", True)
            except OSError as exc:
                return end(2, "local_file", False, str(exc))
            out.append(dict(op=command[0], result="OK", exit=0, **reply))
        return 0, out, []


class Process:
    """What the helper uses of `subprocess.Popen`. The tool runs when its output is first read."""
    def __init__(self, tool, argv, has_stdin, encoding):
        self.tool, self.args, self.encoding, self.returncode = tool, argv, encoding, None
        self.sent = io.BytesIO()
        self.stdin = types.SimpleNamespace(buffer=self.sent, close=lambda: None) if has_stdin else None
        self.done = threading.Event()
        self.stdout, self.stderr = Pipe(self, 0), Pipe(self, 1)

    def finish(self):
        if not self.done.is_set():
            self.returncode, *docs = self.tool.run(self.args, self.sent.getvalue() if self.stdin else None)
            text = ["".join(json.dumps(d, separators=(",", ":")) + "\n" for d in part) for part in docs]
            self.data = [t if self.encoding else t.encode() for t in text]
            self.done.set()

    def communicate(self, *_, **__):
        self.finish()
        return tuple(self.data)

    def wait(self, **_):
        self.finish()
        return self.returncode

    poll = wait
    def kill(self): pass
    def __enter__(self): return self
    def __exit__(self, *_): return False


class Pipe:
    def __init__(self, process, number):
        self.process, self.number, self.taken = process, number, False

    def read(self, *_):
        if self.number:
            self.process.done.wait(30)
        else:
            self.process.finish()
        if self.taken:
            return "" if self.process.encoding else b""
        self.taken = True
        return self.process.data[self.number]

    read1 = read

    def __iter__(self):
        return iter(self.read().splitlines(True))


class FolderGone(unittest.TestCase):
    """The backup folder vanishes during a job. The real transfer code runs against `Tool`."""
    NO_FOLDER = "error: The app cannot reach the backup folder. "
    DONE = ("All blocks are written and checked, the whole flash matches and the bootloader is unchanged. "
            "The backup folder cannot be reached, so no verification files were saved.")
    cli, record = Faults.cli, Faults.record

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.drive = self.root / "drive"
        (self.drive / "temp").mkdir(parents=True)
        self.old = member(payload_with_versions())
        new = payload_with_versions()
        for unit in range(1, 200):  # 199 blocks and the one with the checksum
            new[unit * U] ^= 0x55
        self.new = member(new)

    def start(self):
        Faults.run_camera(self, camera := Camera(self.old), "sap1")
        camera.job = "success"
        self.tool = Tool(camera, self.drive / "temp")
        for name, value in (("subprocess.Popen", self.tool.popen), ("time.sleep", lambda _: None),
                            ("zf_sapp_usb.run_sapp", REAL_RUN), ("zf_sapp_usb.run_sapp_chain", REAL_CHAIN),
                            ("zf_sapp_usb._port_present", lambda _: True), ("zf_sapp_usb._sapp_ports", lambda: [])):
            patcher = patch(name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        return camera

    def unplug(self):
        if self.drive.exists():
            self.drive.rename(self.root / "unplugged")

    def unplug_at(self, camera, block):
        """While `sapp` sends this block."""
        push = camera.push

        def pulled(off, data):
            if camera.written == block - 1:
                self.unplug()
            push(off, data)

        camera.push = pulled

    def install(self, *extra):
        target = self.root / "target.eg.bin"
        target.write_bytes(self.new)
        return self.cli("flash-eg", "--eg", str(target), "--backup-dir", str(self.drive), "--apply", *extra)

    def assert_written(self, camera, code, log):
        self.assertEqual(code, 0, log[-1500:])
        self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)
        self.assertEqual(log.count("[FOLDER] The backup folder cannot be reached"), 1, log[-1500:])
        self.assertIn(self.DONE, log)
        self.assertIn("[BOOT CHECK] The bootloader is unchanged.", log)
        self.assertNotIn("mix of old and new", log)
        self.assertFalse(self.drive.exists())  # nothing made it again
        whole = [c for _, c, _ in self.tool.chains if sum(int(x[2], 0) for x in c if x[0] == "nor-hash") == usb.NOR_FULL_SIZE]
        self.assertEqual(len(whole), 1)
        lock, commands, sent = self.tool.chains[-1]
        self.assertTrue(lock and Path(lock).is_file())

    def assert_no_usb_message(self, log):
        """Only the folder was lost."""
        self.assertNotIn("broke off", log)
        self.assertNotIn("sapp failed", log)

    def assert_one_block_per_connection(self):
        piped = [(lock, commands, sent) for lock, commands, sent in self.tool.chains if sent is not None]
        self.assertTrue(piped)
        for lock, commands, sent in piped:
            self.assertEqual(([c[0] for c in commands], sent), (["nor-hash", "nor-push", "nor-hash"], U))
            self.assertTrue(lock)

    def test_an_install_goes_on_without_the_folder(self):
        # Before the first block, during block 20, between two connections, during the last block.
        for block in (0, 20, 64, 200):
            with self.subTest(block=block):
                camera = self.start()
                if block:
                    self.unplug_at(camera, block)
                else:
                    self.tool.before = lambda commands: any("--in" in c for c in commands) and self.unplug()
                code, log = self.install()
                self.assert_written(camera, code, log)
                self.assert_no_usb_message(log)
                self.assertEqual(camera.written, 200)  # no block was sent twice
                if block < 200:
                    self.assert_one_block_per_connection()
            self.setUp()

    def test_a_cable_dropout_after_the_folder_is_gone(self):
        for how in ("old", "new", "half"):
            with self.subTest(how):
                camera = self.start()
                self.unplug_at(camera, 20)
                camera.dropouts = {100: how}
                code, log = self.install()
                self.assert_written(camera, code, log)
                self.assertIn("Continuing", log)
                self.assert_one_block_per_connection()
            self.setUp()

    def test_the_checks_still_hold_without_the_folder(self):
        for case, said in (("camera", "Another camera is connected now"), ("boot", usb.BOOT_CHANGED),
                           ("flash", f"error: {usb.BAD_FINAL_CHECK}"), ("padding", f"error: {usb.BAD_OTHER_AREA}")):
            with self.subTest(case):
                camera = self.start()
                self.unplug_at(camera, 20)
                if case == "camera":
                    push = camera.push

                    def swapped(off, data):
                        if camera.written == 100:
                            camera.nor[usb.NOR_SNOR_USER_BASE:usb.NOR_SNOR_USER_BASE + 16] = b"another camera!!"
                            raise usb.LinkLost("dropout")
                        push(off, data)

                    camera.push = swapped
                elif case == "padding":  # it shares its block with the firmware, so only the last check can find it
                    final = usb._check_without_folder

                    def changed(*args):
                        camera.nor[E + usb.EG_FULL_SIZE] ^= 1
                        return final(*args)

                    patcher = patch.object(usb, "_check_without_folder", changed)
                    patcher.start()
                    self.addCleanup(patcher.stop)
                else:  # a byte that no block check reads
                    camera.stray_write = 1234 if case == "boot" else E + 500 * U
                code, log = self.install()
                self.assertEqual(code, 1, log[-1500:])
                self.assertIn(said, log)
                self.assertNotIn(self.DONE, log)
                if case == "camera":
                    self.assertEqual(camera.written, 100)
                if case in ("flash", "padding"):  # a found difference is not a check that is missing
                    self.assertNotIn("All units were written", log)
                    self.assertIn("The camera does not equal the target. Leave it on in SAPP.", log)
            self.setUp()

    def test_a_recovery_goes_on_without_the_folder(self):
        camera = self.start()
        self.unplug_at(camera, 20)
        camera.dropouts = {100: "half"}
        code, log = self.install("--skip-backup", *self.record(self.new))
        self.assert_written(camera, code, log)

    def with_settings(self):
        """A camera whose settings differ from its backup in 20 blocks, and the arguments to restore them."""
        camera, S = self.start(), usb.NOR_SNOR_USER_BASE
        saved = Faults.saved_settings(self, camera.nor[S:])
        camera.nor[S + 7 * U:S + 27 * U] = b"\x77" * (20 * U)
        camera.snor_open = True
        return camera, saved, ("--skip-backup", *self.record(self.new), "--snor", str(saved))

    def test_a_recovery_with_settings_finishes_when_the_folder_vanishes(self):
        # During a firmware block and during a settings block.
        for block in (20, 210):
            with self.subTest(block=block):
                camera, saved, recovery = self.with_settings()
                self.unplug_at(camera, block)
                held = saved.read_bytes()
                code, log = self.install(*recovery)
                self.assert_written(camera, code, log)
                self.assert_no_usb_message(log)
                self.assertTrue(camera.nor[usb.NOR_SNOR_USER_BASE:] == held)
                self.assertEqual(camera.written, 220)  # no block was sent twice
                self.assert_one_block_per_connection()
            self.setUp()

    def test_backup_and_target_are_in_memory_before_the_first_write(self):
        """All images on the drive are destroyed with the first block. The write and its checks need none."""
        for settings in (False, True):
            with self.subTest(settings=settings):
                if settings:
                    camera, saved, recovery = self.with_settings()
                    held = saved.read_bytes()
                else:
                    camera, recovery = self.start(), ()
                    held = bytes(camera.nor[usb.NOR_SNOR_USER_BASE:])
                boot, push, destroyed = bytes(camera.nor[:E]), camera.push, []

                def first(off, data):
                    if not destroyed:
                        for path in self.root.rglob("*.bin"):
                            path.write_bytes(b"damaged")
                            destroyed.append(path.name)
                    push(off, data)

                camera.push = first
                code, log = self.install(*recovery)
                self.assertEqual(code, 0, log[-1500:])
                self.assertIn("target.eg.bin", destroyed)
                self.assertIn(saved.name if settings else "nor-full-128m.bin", destroyed)
                self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)
                self.assertTrue(camera.nor[usb.NOR_SNOR_USER_BASE:] == held and camera.nor[:E] == boot)
                self.assertIn("[VALIDATE ROUND 2 PASS] EG payload matched.", log)
            self.setUp()

    def test_a_recovery_with_settings_goes_on_after_a_dropout_without_the_folder(self):
        for lost_at, pulled_at in ((20, 100), (20, 210), (0, 100)):  # without the folder, and with it
            with self.subTest(lost_at=lost_at, pulled_at=pulled_at):
                camera, saved, recovery = self.with_settings()
                if lost_at:
                    self.unplug_at(camera, lost_at)
                camera.dropouts = {pulled_at: "half"}
                held = saved.read_bytes()
                code, log = self.install(*recovery)
                self.assertEqual((code, camera.written), (0, 220), log[-1500:])
                self.assertTrue(camera.nor[usb.NOR_SNOR_USER_BASE:] == held)
                self.assertTrue(camera.nor[E:E + len(self.new)] == self.new)
                if lost_at:
                    self.assert_written(camera, code, log)
            self.setUp()

    def test_a_cable_that_moves_right_after_a_lost_file_never_reaches_a_second_camera(self):
        for port in ("offline", "other"):
            with self.subTest(port):
                camera, _, recovery = self.with_settings()
                second = Camera(self.old)
                second.job, second.snor_open = "success", True
                second.nor[usb.NOR_SNOR_USER_BASE + 500 * U] = 0x33
                held, step, lose = bytes(second.nor), [], usb._lose_folder

                def lost():
                    lose()
                    step.append("lost")

                def present(tty):
                    if step == ["lost"]:  # still there at the first look, then gone
                        step.append("moved")
                        self.tool.camera = second
                        return True
                    return "moved" not in step or tty == port

                self.unplug_at(camera, 20)
                with patch.object(usb, "_lose_folder", lost), patch.object(usb, "_port_present", present), \
                     patch.object(usb, "_sapp_ports", lambda **_: [port] if "moved" in step else ["offline"]):
                    code, log = self.install(*recovery)
                self.assertEqual((code, camera.written, second.written), (1, 20, 0), log[-1500:])
                self.assertTrue(second.nor == held)
                self.assertIn("Another camera is connected now", log)
                self.assertIn("The first camera now holds a mix of old and new firmware", log)
            self.setUp()

    def silence(self, lost):
        """No answer to the greeting of those write connections for which `lost(number)` is true."""
        run, numbers, silent = self.tool.run, [], []

        def quiet(argv, stdin):
            if "nor-push" in argv:
                numbers.append(1)
                if lost(len(numbers)):
                    silent.append(1)
                    return 4, [], [dict(t="error", exit=4, error="no_hello", stage="connect", sent=False)]
            return run(argv, stdin)

        self.tool.run = quiet
        return silent

    def test_missed_greetings_between_finished_blocks_do_not_add_up(self):
        camera = self.start()
        self.unplug_at(camera, 20)
        silent = self.silence(lambda number: number % 30 == 0)
        code, log = self.install()
        self.assert_written(camera, code, log)
        self.assertEqual(camera.written, 200)
        self.assertGreater(len(silent), usb.USB_TRIES)

    def test_a_camera_that_stays_silent_ends_the_write(self):
        camera = self.start()
        self.unplug_at(camera, 20)
        silent = self.silence(lambda number: number > 50)
        code, log = self.install()
        self.assertEqual(code, 1, log[-1500:])
        # As many tries of the one block as allowed, and the one that ends it.
        self.assertEqual(len(silent), usb.USB_TRIES + 1)
        self.assertLess(camera.written, 80)
        self.assertIn("mix of old and new firmware", log)

    def test_a_recovery_with_settings_never_writes_into_another_camera(self):
        """The cable moves to another camera while the only read of a recovery runs, or right after it."""
        S = usb.NOR_SNOR_USER_BASE
        for moved_at in (0x1000000, 0x7000000, None):  # before the settings are read, inside them, after the read
            with self.subTest(moved_at=moved_at):
                camera, _, recovery = self.with_settings()
                camera.nor[E:E + len(self.new)] = self.new  # only the settings differ
                second = Camera(self.new)
                second.job, second.snor_open = "success", True
                for unit in (*range(1, 21), *range(400, 420)):  # few enough to pass for the same camera
                    second.nor[S + unit * U] = 0x33
                held, read = bytes(second.nor), camera.sapp

                def reading(tool, tty, args, **options):
                    if args[0] == "nor-pull" and int(args[1], 0) == moved_at:
                        self.tool.camera = second
                        raise usb.LinkLost("cable")
                    return read(tool, tty, args, **options)

                def before(commands):
                    if moved_at is None and commands == [["nor-stat"]] and any(
                            c[0][0] == "nor-pull" for _, c, _ in self.tool.chains):
                        self.tool.camera = second

                camera.sapp, self.tool.before = reading, before
                code, log = self.install(*recovery)
                self.assertIs(self.tool.camera, second)
                self.assertEqual((code, camera.written, second.written), (1, 0, 0), log[-1500:])
                self.assertTrue(second.nor == held)
                self.assertIn("Nothing was written", log)
            self.setUp()

    def test_the_folder_vanishes_during_a_backup(self):
        # Windows does not rename a folder with an open file. A removed drive gives an error of its own there.
        for case in ("refused", "gone on Windows", *(["unplugged"] if os.name != "nt" else [])):
            with self.subTest(case):
                camera = self.start()
                read, pulls = camera.sapp, []

                def reading(tool, tty, args, **options):
                    if args[0] == "nor-pull":
                        pulls.append(args)
                        if len(pulls) == 3 and case == "unplugged":
                            self.unplug()
                        if len(pulls) >= 3 and case == "refused":
                            raise PermissionError(errno.EPERM, "Operation not permitted", args[4])
                        if len(pulls) >= 3 and case == "gone on Windows":
                            error = OSError(errno.EINVAL, "A device which does not exist was specified", args[4])
                            error.winerror = 433
                            raise error
                    return read(tool, tty, args, **options)

                camera.sapp = reading
                code, log = self.cli("backup", "--backup-dir", str(self.drive))
                self.assertEqual(code, 1)
                self.assertIn(self.NO_FOLDER, log)
                self.assertNotIn("USB connection", log)
                self.assertEqual(camera.written, 0)
                if case == "refused":
                    self.assertEqual(len(list(self.drive.glob("INCOMPLETE-do-not-use-*"))), 1)
            self.setUp()

    def test_a_folder_that_is_gone_before_the_write_is_named(self):
        camera = self.start()
        folder = self.drive / "zf-nor-backup-none"
        code, log = self.cli("verify-backup", "--backup-session", str(folder))
        self.assertEqual(code, 1)
        self.assertIn(self.NO_FOLDER, log)
        # The backup is read for the last time before the first write.
        checked = usb._checked_backup_nor

        def gone(backup):
            self.unplug()
            return checked(backup)

        with patch.object(usb, "_checked_backup_nor", gone):
            code, log = self.install()
        self.assertEqual((code, camera.written), (1, 0), log[-900:])
        self.assertIn(self.NO_FOLDER, log)
        self.assertIn("Nothing was written to the camera.", log)

    def test_a_card_that_cannot_be_read_is_named(self):
        self.start()
        card = self.drive / "card"
        card.mkdir()
        refused = PermissionError(errno.EPERM, "Operation not permitted", str(card))
        for fault in (patch.object(Path, "iterdir", side_effect=refused), contextlib.nullcontext()):
            with fault:
                code, log = self.cli_card(card)
            self.assertEqual(code, 1)
            self.assertIn("error: The app cannot read this card. ", log)
            self.assertNotIn("USB", log)
            card.rmdir() if card.exists() else None

    def cli_card(self, card):
        self.log.truncate(0)
        self.log.seek(0)
        return usb.main(["stage-sappled", str(card)]), self.log.getvalue()


def run_all():
    """Every test in a process of its own, several at a time. More than eight were not faster."""
    from concurrent.futures import ThreadPoolExecutor

    def names(suite):
        for item in suite:
            yield from names(item) if isinstance(item, unittest.TestSuite) else [item.id().removeprefix("__main__.")]

    def run(name):
        done = subprocess.run([sys.executable, *(["-I"] if sys.flags.isolated else []), "-B", "-X", "utf8",
                               os.path.abspath(__file__), name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        text = done.stdout.decode("utf-8", "replace")
        # Exactly this one test must have run.
        passed = done.returncode == 0 and re.search(r"^Ran 1 test in ", text, re.M) is not None
        skipped = "OK (skipped=1)" in text
        print(f"{name} ... {'skipped' if skipped else 'ok'}" if passed else f"{text}\nFAILED: {name}", flush=True)
        return passed, skipped

    tests = list(names(unittest.defaultTestLoader.loadTestsFromModule(sys.modules["__main__"])))
    started, jobs = time.monotonic(), max(1, min(8, (os.cpu_count() or 2) // 2))
    with ThreadPoolExecutor(jobs) as pool:
        results = list(pool.map(run, tests))
    failed = sum(not passed for passed, _ in results)
    print(f"Ran {len(results)} tests in {time.monotonic() - started:.0f}s with {jobs} at a time: "
          f"{failed} failed, {sum(skipped for _, skipped in results)} skipped")
    return 1 if failed or not tests else 0


if __name__ == "__main__":
    if sys.argv[1:2] in (["probe"], ["backup"], ["verify-backup"], ["flash-eg"]):
        sys.exit(replay_gui())
    if len(sys.argv) == 1:
        sys.exit(run_all())
    unittest.main(verbosity=2)
