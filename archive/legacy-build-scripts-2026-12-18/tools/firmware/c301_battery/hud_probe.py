#!/usr/bin/env python3
"""Read-only HUD probe for an already-running Zf QEMU session.

The emulator lane owns the VM.  This script never launches QEMU, never writes
guest memory and never changes firmware state: it stops the guest through QMP,
reads the battery data path over the gdbstub, and resumes it.

Usage (point --run at the QEMU run directory that holds qmp.sock/gdb.sock):

    python3 -B tools/firmware/c301_battery/hud_probe.py --run <run dir> [--png shot.png]

Expected values are documented in docs/BATTERY-HUD-2026-12-10.md.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import sys
import time

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from qemu import Gdb, Qmp  # noqa: E402

CARRIER = 0x0A03E4E248          # property 0x06000E5E value word (u32, 1 = ON)
PERCENT = 0x0A03C96F44          # BatteryCheckService.percent (u32 0..100)
LIVE_STATE = 0x0A0341C9B0       # APPLV live status block
BAR_INDEX = LIVE_STATE + 0x197  # battery bar index written at 0x404325A4
MODE_208 = LIVE_STATE + 0x208
MODE_20A = LIVE_STATE + 0x20A
SHADOW = 0x0A0341D068           # APPLV shadow block
WIDGETS = 0x0A028369A0          # 6 containers x 5 subs x 0x50
WIDGET_COUNT = 6
SUB_STRIDE = 0x50
WIDGET_STRIDE = 5 * SUB_STRIDE
LAYOUT_ENTRY_15 = 0x0A02834568  # entry for HUD id 0x15 (mask, count, subs *)
EVF_FLAG = 0x0A033768A8


def u8(data, off=0):
    return data[off]


def u16(data, off=0):
    return struct.unpack_from("<H", data, off)[0]


def u32(data, off=0):
    return struct.unpack_from("<I", data, off)[0]


def u64(data, off=0):
    return struct.unpack_from("<Q", data, off)[0]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--png", type=Path)
    parser.add_argument("--expect-carrier", type=int, choices=(0, 1))
    args = parser.parse_args()

    qmp = Qmp(args.run / "qmp.sock")
    report: dict = {"run": str(args.run)}
    qmp.call("stop")
    try:
        gdb = Gdb(args.run / "gdb.sock")
        try:
            report["carrier"] = u32(gdb.read(CARRIER, 4))
            report["percent"] = u32(gdb.read(PERCENT, 4))
            report["evf_active"] = u8(gdb.read(EVF_FLAG, 1))
            live = gdb.read(LIVE_STATE, 0x220)
            report["bar_index"] = live[0x197]
            report["live_0x208"] = live[0x208]
            report["live_0x20a"] = u16(live, 0x20A)
            shadow = gdb.read(SHADOW, 0x200)
            report["shadow_bar_index"] = shadow[0x197]
            entry = gdb.read(LAYOUT_ENTRY_15, 0x10)
            report["widget15_entry"] = {
                "flag": entry[0], "mask": entry[1], "count": entry[2],
                "subs": hex(u64(entry, 8)),
            }
            widgets = []
            for index in range(WIDGET_COUNT):
                base = WIDGETS + index * WIDGET_STRIDE
                subs = []
                for sub in range(5):
                    record = gdb.read(base + sub * SUB_STRIDE, SUB_STRIDE)
                    subs.append({
                        "active": record[1],
                        "blink": record[2],
                        "lcd": list(struct.unpack_from("<4H", record, 4)),
                        "evf": list(struct.unpack_from("<4H", record, 20)),
                        "obj": hex(u64(record, 64)),
                    })
                widgets.append({"index": index, "subs": subs})
            report["widgets"] = widgets
        finally:
            gdb.close()
    finally:
        qmp.call("cont")

    if args.png:
        prefix = args.png.with_suffix("")
        prefix.parent.mkdir(parents=True, exist_ok=True)
        qmp.call("qom-set", {"path": "/machine", "property": "zf-panel-snapshot",
                             "value": str(prefix)})
        report["snapshot_prefix"] = str(prefix)
        lcd = prefix.with_name(prefix.name + ".lcd.ppm")
        deadline = time.monotonic() + 10
        while not lcd.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        if lcd.exists():
            from PIL import Image
            with Image.open(lcd) as im:
                im.save(args.png)
            report["png"] = str(args.png)
        for ppm in (lcd, prefix.with_name(prefix.name + ".evf.ppm")):  # keep PNG only
            ppm.unlink(missing_ok=True)
    qmp.close()

    print(json.dumps(report, indent=2))
    if args.expect_carrier is not None and report["carrier"] != args.expect_carrier:
        print(f"FAIL: carrier {report['carrier']} != expected {args.expect_carrier}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
