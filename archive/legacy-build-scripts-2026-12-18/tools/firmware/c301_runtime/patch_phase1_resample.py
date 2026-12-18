#!/usr/bin/env python3
"""r5: resample the module-slice clock at step 11 inside the r4 deadline cave.

r4 (``cd670b43...``) arms ``s->deadline`` from the clock sampled at step 8
(``0x401df6b4``), i.e. before ``fx_exec_live`` and ``fx_heartbeat``.  This
applicator keeps every r4 byte except one branch and a new stub in the free
gap before the phase-1 video text:

  * ``0x401e7d20``: ``ldr w16,[x19,#0xa5c]; add x16,x20,x16`` becomes
    ``b 0x401e7d70``;
  * ``0x401e7d70``: 80-byte stub that reads ``cntpct_el0``/``cntfrq_el0``,
    converts with the exact step-8 sequence, adds ``s->budget_ms`` (offset
    2652) and joins the r4 store at ``0x401e7d28``;
  * EG CRC tail.

The r4 budget stash (``0x401e7d00``/``0x401e7d64``), the three pre-EL0 NOPs,
the post-EL0 compare (``0x401e7d40``) and the continuation branch stay
byte-identical.  Every other byte of the EG is restore-checked.

Usage:
  python3 -B patch_phase1_resample.py --application <r4 EG> --out-dir <new dir>
"""
import argparse
import binascii
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

BASE = 0x40160000
BASE_SHA = "cd670b434fb429136cc425c934552fd3fd5c4bc65e04a764bd0aa7488176ad0b"
EG_SIZE = 79_144_343
CAVE_ARM = 0x401E7D20          # r4 arm site, replaced by a branch
CAVE_STUB = 0x401E7D70         # first free byte after the r4 cave
CAVE_LIMIT = 0x401E7EBC        # phase-1 video text (QM_TEXT), exclusive
DEADLINE_STORE = 0x401E7D28    # r4: str x16,[x19,#0xa40]
TIMEOUT = 0x401DF7B8           # FX_TIMEOUT epilogue
R4_ARM_WORDS = (0xB94A5E70, 0x8B100290, 0xF9052270, 0xB94A3E63, 0x17FFDE76)
EXPECT = {
    "budget stash": (0x401E7D00, "615e0ab9e103012acfe1ff17"),
    "pre-EL0 nops": (0x401DF6C0, "1f2003d51f2003d51f2003d5"),
    "post-EL0 check": (0x401E7D40, "702245f99f0210eb82d3fb5461a644f98bdeff17"),
    "continuation stash": (0x401E7D60, "d00219cb705e0ab9c0e1ff17"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def branch(source, target):
    delta = target - source
    if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
        raise SystemExit("invalid branch displacement")
    return 0x14000000 | ((delta // 4) & 0x03FFFFFF)


def assemble(work, prefix, source):
    obj, elf, code = (work / ("resample." + ext) for ext in ("o", "elf", "bin"))
    subprocess.run([prefix + "as", "-o", obj, source], check=True)
    subprocess.run([prefix + "ld", "-Ttext=%#x" % CAVE_STUB, "--entry=deadline_resample",
                    "--defsym=DEADLINE_STORE=%#x" % DEADLINE_STORE,
                    "--defsym=TIMEOUT=%#x" % TIMEOUT, "-o", elf, obj], check=True)
    subprocess.run([prefix + "objcopy", "-O", "binary", elf, code], check=True)
    blob = code.read_bytes()
    if not blob or len(blob) % 4:
        raise SystemExit("assembler produced no word-aligned stub")
    if CAVE_STUB + len(blob) > CAVE_LIMIT:
        raise SystemExit("stub %d bytes exceeds the free cave gap" % len(blob))
    if struct.unpack_from("<I", blob, 0)[0] != 0xD53BE030:   # mrs x16,cntpct_el0
        raise SystemExit("stub does not start with a cntpct_el0 read")
    if struct.unpack_from("<I", blob, len(blob) - 4)[0] & 0xFC000000 != 0x14000000:
        raise SystemExit("stub does not end in a branch")
    if struct.unpack_from("<I", blob, len(blob) - 4)[0] != branch(
            CAVE_STUB + len(blob) - 4, DEADLINE_STORE):
        raise SystemExit("stub does not join the r4 deadline store")
    return blob, elf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--application", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--binutils-prefix", default="aarch64-elf-")
    args = ap.parse_args()

    base = args.application.read_bytes()
    if len(base) != EG_SIZE:
        raise SystemExit("unexpected EG size")
    if sha(base) != BASE_SHA:
        raise SystemExit("input is not the checked r4 EG")
    if binascii.crc_hqx(base, 0):
        raise SystemExit("input CRC residue is nonzero")
    if args.out_dir.exists():
        raise SystemExit("output directory must not exist")
    args.out_dir.mkdir(parents=True)
    work = args.out_dir / "_obj"
    work.mkdir()
    stub, elf = assemble(work, args.binutils_prefix,
                         Path(__file__).with_name("deadline_resample.S"))

    def at(data, va, n):
        return data[va - BASE:va - BASE + n]

    if struct.unpack("<5I", at(base, CAVE_ARM, 20)) != R4_ARM_WORDS:
        raise SystemExit("r4 arm preimage differs at 0x401e7d20")
    gap = at(base, CAVE_STUB, CAVE_LIMIT - CAVE_STUB)
    if gap != bytes(len(gap)):
        raise SystemExit("free cave gap 0x401e7d70..0x401e7ebc is not zero")
    for name, (va, before) in EXPECT.items():
        if at(base, va, len(before) // 2).hex() != before:
            raise SystemExit("%s preimage differs at %#x" % (name, va))

    arm_word = struct.pack("<I", branch(CAVE_ARM, CAVE_STUB))
    old_crc = base[-2:]
    changes = [
        dict(va=hex(CAVE_ARM), file_off=hex(CAVE_ARM - BASE),
             bytes=len(arm_word), before=at(base, CAVE_ARM, len(arm_word)).hex(),
             after=arm_word.hex(), reason="arm site jumps to the fresh-clock stub"),
        dict(va=hex(CAVE_STUB), file_off=hex(CAVE_STUB - BASE), bytes=len(stub),
             before=at(base, CAVE_STUB, len(stub)).hex(), after=stub.hex(),
             reason="cntpct/cntfrq resample, budget add, join the r4 store"),
    ]

    final = bytearray(base)
    final[CAVE_ARM - BASE:CAVE_ARM - BASE + 4] = arm_word
    final[CAVE_STUB - BASE:CAVE_STUB - BASE + len(stub)] = stub
    final[-2:] = binascii.crc_hqx(final[:-2], 0).to_bytes(2, "big")
    changes.append(dict(va=hex(BASE + len(final) - 2), file_off=hex(len(final) - 2),
                        bytes=2, before=old_crc.hex(), after=bytes(final[-2:]).hex(),
                        reason="EG CRC tail"))
    if binascii.crc_hqx(final, 0):
        raise SystemExit("output CRC residue is nonzero")

    # Restore check: every byte outside the recorded windows equals the input.
    restored = bytearray(final)
    for c in changes[:-1]:
        va = int(c["va"], 16)
        restored[va - BASE:va - BASE + c["bytes"]] = base[va - BASE:va - BASE + c["bytes"]]
    restored[-2:] = old_crc
    if restored != base:
        raise SystemExit("unrecorded change outside the patch windows")

    eg_path = args.out_dir / "zf-c301-runtime-fix-r5.eg.bin"
    eg_path.write_bytes(final)
    receipt = {
        "schema": "zf-c301-deadline-resample/v1",
        "status": "LOCAL_RESEARCH_ONLY",
        "defect": "r4 armed s->deadline from the step-8 clock (0x401df6b4), before "
                  "fx_exec_live/fx_heartbeat; module_session.c:157-158 samples at step 11",
        "application": {"path": str(args.application.resolve()), "bytes": len(base),
                        "sha256": BASE_SHA},
        "output": {"path": str(eg_path.resolve()), "bytes": len(final), "sha256": sha(final),
                   "crc16_hex": final[-2:].hex(), "crc16_residue": binascii.crc_hqx(final, 0)},
        "clock": {"source": "cntpct_el0 / cntfrq_el0",
                  "conversion": "q*1000 + (r*1000)/freq, q=count/freq, r=count-q*freq",
                  "arm_site": hex(CAVE_ARM), "stub": hex(CAVE_STUB),
                  "stub_bytes": len(stub), "stub_end": hex(CAVE_STUB + len(stub)),
                  "video_text_limit": hex(CAVE_LIMIT),
                  "budget_offset": 2652, "deadline_offset": 2624,
                  "deadline_store": hex(DEADLINE_STORE)},
        "preserved": {name: before for name, (va, before) in EXPECT.items()},
        "changes": changes,
    }
    (args.out_dir / "fix-r5.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"output": receipt["output"], "stub_bytes": len(stub),
                      "changes": [c["va"] for c in changes]}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print("error: assembler/linker failed: %s" % exc, file=sys.stderr)
        raise SystemExit(1)
