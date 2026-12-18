#!/usr/bin/env python3
"""r5 runtime ordering fix on the compose-v2 root 892e01af.

892e01af is the v2 video root (core byte-identical to the phase-1 v2 core
6ee5199f, ``0x401a0000-0x401e8000``).  It predates the runtime fix: the
session deadline is armed at invoke entry and compared at EL0 entry
(``0x401df6c0``), so native scheduling latency is charged to the module.

This applies the *whole* r4 ordering plus the r5 fresh-clock resample to that
image, using the zero gap after the v2 core/adapters (core code ends at
``0x401e7a18``) and before qmenu text (``0x401e7ebc``):

  * ``0x401e0440``: ``mov w1,w1`` -> ``b 0x401e7d00`` (stash caller budget);
  * ``0x401df6c0/4/8``: pre-EL0 load/compare/branch -> NOPs;
  * ``0x401df704``: step 11 -> ``b 0x401e7d20`` -> stub at ``0x401e7d70``
    (fresh ``cntpct_el0``/``cntfrq_el0`` resample, + budget) -> store
    ``s->deadline`` at ``0x401e7d28``;
  * ``0x401df778``: post-EL0 lease load -> ``b 0x401e7d40`` (compare, then
    the displaced lease load and join at ``0x401df77c``);
  * EG CRC tail.

There is no r3 gate stub at ``0x401e7c00`` in this lineage, so the phase-1
continuation stash at ``0x401e7c08``/``0x401e7d60`` is not installed; every
entry to the invoke gate passes ``0x401e0440``.

Usage:
  python3 -B patch_v2_runtime_r5.py --application <892e EG> --out-dir <new dir>
"""
import argparse
import binascii
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

BASE_VA = 0x40160000
#: Accepted merged roots.  Both keep the phase-1 v2 core and the same stock
#: invoke/operation sites; 95cb adds the log-fix CRC32 region at 0x4019b250.
BASES = {
    "892e01af03e2160273de53f1b225d72974db1bd3e312fa5539234f593d145120":
        "compose-v2 root 892e01af",
    "95cb3cbd08258bcf1a2df498f53822e422cffe11fca3ef996b4d4e8346ef78d3":
        "log-fix-r1 merged root 95cb3cbd",
    "2c956f741629436e7c28aba19b5292c4ecad8e24380313ea662bc67b04a39dbd":
        "video-stall-r1 merged root 2c956f74",
}
EG_SIZE = 79_144_343

SITE_INVOKE = 0x401E0440        # stock `mov w1,w1`
SITE_PRE_LOAD = 0x401DF6C0      # stock `ldr x0,[x19,#0xa40]`
SITE_PRE_CMP = 0x401DF6C4       # stock `cmp x0,x20`
SITE_PRE_BR = 0x401DF6C8        # stock `b.ls 0x401df7b8`
SITE_ARM = 0x401DF704           # stock `ldr w3,[x19,#0xa3c]`
SITE_POST = 0x401DF778          # stock `ldr x1,[x19,#0x948]`

CAVE_A = 0x401E7D00             # budget stash
CAVE_B = 0x401E7D20             # arm -> resample
CAVE_C = 0x401E7D40             # post-EL0 compare
CAVE_STUB = 0x401E7D70          # 80-byte resample stub
STORE = 0x401E7D28              # str x16,[x19,#0xa40]
JOIN_AFTER_STORE = 0x401DF708
CONTINUE_GATE = 0x401E0468
TIMEOUT = 0x401DF7B8
CAVE_LIMIT = 0x401E7EBC         # qmenu text, exclusive

NOP = 0xD503201F
WORDS_A = (0xB90A5E61, 0x2A0103E1, 0x17FFE1CF)          # str w1,[x19,#0xa5c]; mov w1,w1; b 0x401e0444
WORDS_C = (0xF9452270, 0xEB10029F, 0x54FBD382,
           0xF944A661, 0x17FFDE8B)                      # ldr deadline; cmp; b.hs timeout; ldr lease; b 0x401df77c

# Receipted video/log/icon/core-adjacent windows that must stay clear of the cave.
BLOCK_WINDOWS = (
    ("v2-core+adapters", 0x401A0000, 0x401E7A18),
    ("qmenu-text", 0x401E7EBC, 0x401E7FE8),
    ("video-veneers", 0x401E7FE8, 0x401E8000),
    ("log3g10-text", 0x401E9800, 0x401E9A00),
    ("video-blocks", 0x401EA7A0, 0x40200000),
    ("window2-copy", 0x408D4000, 0x408F0000),
    ("window2-endpoint", 0x41147D80, 0x41147D88),
)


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
                    "--defsym=DEADLINE_STORE=%#x" % STORE,
                    "--defsym=TIMEOUT=%#x" % TIMEOUT, "-o", elf, obj], check=True)
    subprocess.run([prefix + "objcopy", "-O", "binary", elf, code], check=True)
    blob = code.read_bytes()
    if not blob or len(blob) % 4:
        raise SystemExit("assembler produced no word-aligned stub")
    if CAVE_STUB + len(blob) > CAVE_LIMIT:
        raise SystemExit("stub does not fit before qmenu text")
    if struct.unpack_from("<I", blob, 0)[0] != 0xD53BE030:
        raise SystemExit("stub does not start with cntpct_el0")
    if struct.unpack_from("<I", blob, len(blob) - 4)[0] != branch(
            CAVE_STUB + len(blob) - 4, STORE):
        raise SystemExit("stub does not join the deadline store")
    return blob


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--application", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--binutils-prefix", default="aarch64-elf-")
    args = ap.parse_args()

    base = args.application.read_bytes()
    if len(base) != EG_SIZE:
        raise SystemExit("unexpected EG size")
    base_sha = sha(base)
    if base_sha not in BASES:
        raise SystemExit("input is not an accepted merged root")
    lineage = BASES[base_sha]
    if binascii.crc_hqx(base, 0):
        raise SystemExit("input CRC residue is nonzero")
    if args.out_dir.exists():
        raise SystemExit("output directory must not exist")
    args.out_dir.mkdir(parents=True)
    work = args.out_dir / "_obj"
    work.mkdir()
    stub = assemble(work, args.binutils_prefix,
                    Path(__file__).with_name("deadline_resample.S"))

    def at(va, n):
        return base[va - BASE_VA:va - BASE_VA + n]

    # --- preimages: stock invoke/operation, no r3 gate stub -----------------
    if at(SITE_INVOKE, 4) != bytes.fromhex("e103012a"):
        raise SystemExit("invoke site preimage differs")
    if at(SITE_PRE_LOAD, 12) != bytes.fromhex("602245f91f0014eb89070054"):
        raise SystemExit("pre-EL0 compare preimage differs")
    if at(SITE_ARM, 4) != bytes.fromhex("633e4ab9"):
        raise SystemExit("step-11 arm preimage differs")
    if at(SITE_POST, 4) != bytes.fromhex("61a644f9"):
        raise SystemExit("post-EL0 site preimage differs")
    for va, want in ((0x401E0460, "e00300b4"), (0x401E0464, "774e0ab9")):
        if at(va, 4) != bytes.fromhex(want):
            raise SystemExit("gate preimage differs at %#x" % va)

    # --- cave region: zero, unreferenced, clear of every receipted block ---
    reserved = (0x401E7C00, CAVE_LIMIT)
    if any(base[va - BASE_VA] for va in range(reserved[0], reserved[1])):
        raise SystemExit("reserved cave region is not zero")
    for name, lo, hi in BLOCK_WINDOWS:
        if reserved[0] < hi and lo < reserved[1]:
            raise SystemExit("cave region intersects %s" % name)

    changes = []

    def put(va, data, reason):
        before = at(va, len(data))
        changes.append(dict(va=hex(va), file_off=hex(va - BASE_VA), bytes=len(data),
                            before=before.hex(), after=data.hex(), reason=reason))
        return before

    words = {
        SITE_INVOKE: (branch(SITE_INVOKE, CAVE_A),),
        SITE_PRE_LOAD: (NOP,), SITE_PRE_CMP: (NOP,), SITE_PRE_BR: (NOP,),
        SITE_ARM: (branch(SITE_ARM, CAVE_B),),
        CAVE_A: WORDS_A,
        CAVE_B: (branch(CAVE_B, CAVE_STUB),),
        STORE: (0xF9052270, 0xB94A3E63, branch(0x401E7D30, JOIN_AFTER_STORE)),
        CAVE_C: WORDS_C,
        SITE_POST: (branch(SITE_POST, CAVE_C),),
    }
    image = bytearray(base)
    for va, ws in words.items():
        data = struct.pack("<%dI" % len(ws), *ws)
        put(va, data, "runtime ordering")
        image[va - BASE_VA:va - BASE_VA + len(data)] = data
    put(CAVE_STUB, stub, "fresh clock resample")
    image[CAVE_STUB - BASE_VA:CAVE_STUB - BASE_VA + len(stub)] = stub
    old_crc = base[-2:]
    image[-2:] = binascii.crc_hqx(image[:-2], 0).to_bytes(2, "big")
    changes.append(dict(va=hex(BASE_VA + len(image) - 2), file_off=hex(len(image) - 2),
                        bytes=2, before=old_crc.hex(), after=bytes(image[-2:]).hex(),
                        reason="EG CRC tail"))
    if binascii.crc_hqx(image, 0):
        raise SystemExit("output CRC residue is nonzero")

    # Restore check: every byte outside the recorded windows equals the input.
    restored = bytearray(image)
    for c in changes[:-1]:
        va = int(c["va"], 16)
        restored[va - BASE_VA:va - BASE_VA + c["bytes"]] = \
            base[va - BASE_VA:va - BASE_VA + c["bytes"]]
    restored[-2:] = old_crc
    if restored != base:
        raise SystemExit("unrecorded change outside the patch windows")

    eg_path = args.out_dir / "zf-c301-v2-runtime-r5.eg.bin"
    eg_path.write_bytes(image)
    preserved = [
        dict(name="budget stash", va=hex(CAVE_A), bytes=bytes(struct.pack("<3I", *WORDS_A)).hex()),
        dict(name="pre-EL0 nops", va=hex(SITE_PRE_LOAD),
             bytes=bytes(struct.pack("<3I", NOP, NOP, NOP)).hex()),
        dict(name="post-EL0 check", va=hex(CAVE_C), bytes=bytes(struct.pack("<5I", *WORDS_C)).hex()),
    ]
    receipt = {
        "schema": "zf-c301-deadline-resample/v1",
        "status": "LOCAL_RESEARCH_ONLY",
        "lineage": lineage,
        "defect": "deadline armed at invoke entry and compared at EL0 entry",
        "application": {"path": str(args.application.resolve()), "bytes": len(base),
                        "sha256": base_sha},
        "output": {"path": str(eg_path.resolve()), "bytes": len(image), "sha256": sha(image),
                   "crc16_hex": image[-2:].hex(), "crc16_residue": binascii.crc_hqx(image, 0)},
        "clock": {"source": "cntpct_el0 / cntfrq_el0",
                  "conversion": "q*1000 + (r*1000)/freq",
                  "arm_site": hex(CAVE_B), "stub": hex(CAVE_STUB),
                  "stub_bytes": len(stub), "stub_end": hex(CAVE_STUB + len(stub)),
                  "video_text_limit": hex(CAVE_LIMIT),
                  "budget_offset": 2652, "deadline_offset": 2624,
                  "deadline_store": hex(STORE)},
        "layout": {"cave_region": [hex(reserved[0]), hex(reserved[1])],
                   "cave_region_zero": True,
                   "blocks": [dict(name=n, lo=hex(lo), hi=hex(hi)) for n, lo, hi in BLOCK_WINDOWS],
                   "gate_stub": "absent in 892e (no 0x401e7c08/0x401e7d60 continuation stash)"},
        "preserved": preserved,
        "edits": [dict(va=c["va"], bytes=c["bytes"]) for c in changes[:-1]],
        "changes": changes,
    }
    (args.out_dir / "fix-r5.receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"output": receipt["output"], "stub_bytes": len(stub),
                      "changed_windows": [c["va"] for c in changes]}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print("error: assembler/linker failed: %s" % exc, file=sys.stderr)
        raise SystemExit(1)
