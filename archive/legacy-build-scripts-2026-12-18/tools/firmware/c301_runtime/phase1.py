#!/usr/bin/env python3
"""Rebuild the C3.01 phase-1 runtime slice without replacing video/Log patches."""

import argparse
import binascii
import hashlib
import json
from pathlib import Path
import struct
import subprocess

EG_BASE = 0x40160000
CORE = 0x401A0000
CORE_END = 0x401E8000
CAVE = 0x401E7C40
VIDEO = 0x401E7EBC
OPEN_GATE = 0x401E7A18
EG_DIGEST = "6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e"
NOP = 0xD503201F
ABI = {
    "session_enter_gate": 0x401E0468,
    "session_begin_next": 0x401DF700,
    "session_end_next": 0x401DF77C,
    "session_timeout": 0x401DF7B8,
    "session_return": 0x401DF7BC,
    "owner_begin_next": 0x401D7FC8,
    "owner_end_next": 0x401D7FF8,
    "owner_return": 0x401D800C,
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def branch(source, target):
    delta = target - source
    if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
        raise ValueError("invalid AArch64 branch displacement")
    return 0x14000000 | ((delta // 4) & 0x3FFFFFF)


def build(application, output, prefix):
    base = application.read_bytes()
    if len(base) != 79144343 or digest(base) != EG_DIGEST or binascii.crc_hqx(base, 0):
        raise ValueError("expected the exact phase-1 video EG with valid CRC")
    output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).with_name("phase1_slice.S")
    obj, elf, code = (output / f"slice.{ext}" for ext in ("o", "elf", "bin"))
    subprocess.run([prefix + "as", "-o", obj, source], check=True)
    subprocess.run([prefix + "ld", f"-Ttext={CAVE:#x}", "--entry=session_pending",
                    *(f"--defsym={name}={address:#x}" for name, address in ABI.items()),
                    "-o", elf, obj], check=True)
    subprocess.run([prefix + "objcopy", "-O", "binary", elf, code], check=True)
    symbols = {}
    for line in subprocess.check_output([prefix + "nm", "-g", elf], text=True).splitlines():
        address, _, name = line.split()
        symbols[name] = int(address, 16)

    image = bytearray(base)
    windows = []

    def replace(address, before, after):
        at = address - EG_BASE
        if len(before) != len(after) or image[at:at + len(before)] != before:
            raise ValueError(f"unexpected preimage at {address:#x}")
        image[at:at + len(after)] = after
        windows.append(dict(address=f"{address:#010x}", before=before.hex(), after=after.hex()))

    blob = code.read_bytes()
    if not blob or CAVE + len(blob) > VIDEO:
        raise ValueError("slice code overlaps phase-1 video")
    replace(CAVE, bytes(len(blob)), blob)

    def hook(address, before, target):
        replace(address, struct.pack("<I", before), struct.pack("<I", target))

    def jump(address, before, name):
        hook(address, before, branch(address, symbols.get(name, ABI.get(name))))

    # Session setup stores the duration for fresh entries and continuations.
    hook(0x401E02B4, 0x71018C1F, 0x711F3C1F)  # source cap: 2000 ms
    hook(0x401E0444, 0xAB190036, 0x2A0103F6)  # mov w22,w1
    hook(0x401E0448, 0x54000302, NOP)
    jump(0x401E0464, 0xB90A4E77, "session_pending")
    hook(0x401E04F4, 0xF9052276, 0xB90A5E76)  # str w22,[x19,#2652]
    hook(0x401E055C, 0xF9052276, 0xB90A5E76)
    hook(0x401DF688, 0x54000988, 0x54000988)  # invalid setup clock: see 0x401DF7B8
    hook(0x401DF6C8, 0x54000789, NOP)
    jump(0x401DF6FC, 0x9125C267, "session_begin")
    jump(0x401DF778, 0xF944A661, "session_end")

    # Owner-task gate: move both timing edges inside invoke_user().
    hook(0x401D7F68, 0xD53BE023, branch(0x401D7F68, 0x401D7FBC))
    jump(0x401D7FC4, 0xF9416E65, "owner_begin")
    jump(0x401D7FF4, 0xF9620261, "owner_end")
    hook(0x401D8224, 0x54000268, NOP)
    hook(0x401D8240, 0xF92222D7, NOP)
    hook(0x401D82D4, 0x540007A9, NOP)
    hook(0x401D836C, 0xF92222D7, NOP)

    core = image[CORE - EG_BASE:CORE_END - EG_BASE]
    final_crc = binascii.crc_hqx(image[:-2], 0).to_bytes(2, "big")
    image[-2:] = final_crc
    residue = binascii.crc_hqx(image, 0)
    if residue:
        raise ValueError("candidate EG CRC residue is nonzero")

    restored = bytearray(image)
    for window in windows:
        offset = int(window["address"], 16) - EG_BASE
        before = bytes.fromhex(window["before"])
        restored[offset:offset + len(before)] = before
    restored[-2:] = base[-2:]
    if restored != base:
        raise ValueError("unrecorded phase-1 changes")
    for address in (OPEN_GATE, VIDEO):
        offset = address - EG_BASE
        if image[offset:offset + 4] != base[offset:offset + 4]:
            raise ValueError(f"changed protected site {address:#x}")

    (output / "core.bin").write_bytes(core)
    (output / "candidate.eg.bin").write_bytes(image)
    receipt = dict(base_sha256=EG_DIGEST, eg_sha256=digest(image), core_sha256=digest(core),
                   overlay_sha256=digest(blob), eg_crc_before=base[-2:].hex(),
                   eg_crc_after=final_crc.hex(), eg_crc_residue=residue, windows=windows)
    (output / "transplant.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--application", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--tool-prefix", default="aarch64-linux-gnu-")
    args = parser.parse_args()
    print(json.dumps(build(args.application, args.output_dir, args.tool_prefix), indent=2))
