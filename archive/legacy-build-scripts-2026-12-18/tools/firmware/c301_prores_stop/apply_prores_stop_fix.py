#!/usr/bin/env python3
"""Minimal ProRes RAW stop/finalization bound for the release-correct Zf C3.01
video image 55ad3598 (firmware-native-raw-grade-r10 lineage:
stock bfc1ef4e -> v2+lang e4c9f54d -> N-RAW 42cf724b -> Log3G10 328cf259 ->
video r10 55ad3598).

Problem (see REPORT.md in build/zf-c301-release-20261208/prores-stop-r1/):
finishing a ProRes RAW recording can lock the camera.  The stop chain in the
PRRS event handler F (0x40D244A4) contains three event waits on the
0xA033098E0 event object that call the no-timeout wait 0x40D31194, and the
finalize-time queue drain 0x40D26644 loops without any counter.  If the
encoder/writer side never posts the waited bit (0x20000 encoder-flush,
0x80000 writer-finalize), the PRRS task blocks/spins forever and the camera
locks up at the end of the recording.

Fix (55ad-specific, byte-checked):
  * Replace the three stop-path `bl 0x40D31194` waits with a call to the
    existing timeout-capable wait variant 0x40D311F4 (same obj/mask/out
    signature plus w3 timeout; stock callers use 40/1000/30000/180000,
    i.e. milliseconds), timeout 60000, via 16-byte trampolines.
  * Bound the 0x40D26644 drain loops with a 7500-iteration counter
    (mirrors the existing 7500-pass failsafe counter at 0x40D255F4 in F).
  * Trampolines live in the XIP RAWQ code cave at 0x401FFE00..0x401FFF34,
    which is dead in 55ad (TYPE/TPL/RATE/hooks point at the Window-2 native
    copies at 0x408D5000..; verified: no b/bl in the image targets
    [0x401FFE00,0x401FFF34), and hooktab slot 36 defaults to 0x408D5150).

Nothing else is changed: H1 pedestal hook (0x40D24E50 -> 0x401EA7A0, 52 B
cave) and H3 buffer-full Z8-parity tail (0x40D2586C) already match the
hardware-proven Variant M/F/fw4d expectations byte for byte in 55ad and are
left untouched.  The EG CRC16 is re-sealed (crc_hqx residue 0).
"""
from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import struct
import sys
from pathlib import Path

BASE = 0x40160000
EXPECTED_SHA256 = "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a"
DEFAULT_EG = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208/"
                  "firmware-native-raw-grade-r10/zf-final-merged.eg.bin")
HERE = Path(__file__).resolve().parent

# Wait helper addresses (stock, unchanged).
WAIT_NOTIMEOUT = 0x40D31194   # (obj, mask, out*) -> blocks until mask bits set
WAIT_TIMEOUT = 0x40D311F4     # (obj, mask, out*, timeout_ms) -> 1 got / 0 timeout
DRAIN_FN = 0x40D26644         # drain queues 9910/9950 (unbounded loops)
DRAIN_9910 = 0x40D26698       # pop one 9910 message, dispatch [0xA033099A0]
DRAIN_9950 = 0x40D265DC       # pop one 9950 message, dispatch [0xA033099A8]
CAVE_VA = 0x401FFE00          # dead RAWQ XIP cave in 55ad (308 B)
CAVE_END = 0x401FFF34
CAVE_REGION_SHA256 = "c7f9c2554582fe479992c6fbfffe2eb242b299a197e7a81b0d9e09fe4b087baa"
DRAIN_BOUND = 7500
WAIT_TIMEOUT_MS = 60000

# Stop-path wait sites: (site_va_of_mov, resume_va, mask, label)
WAIT_SITES = [
    (0x40D24A30, 0x40D24A38, 0x80000, "bit2 writer-finalize wait (obj 0xA033098E0)"),
    (0x40D24B44, 0x40D24B4C, 0x80000, "bit3 writer-finalize wait (obj 0xA033098E0)"),
    (0x40D25644, 0x40D2564C, 0x20000, "finalize encoder-flush wait (obj 0xA033098E0)"),
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def enc_b(at: int, target: int, link: bool = False) -> int:
    off = (target - at) // 4
    assert -0x2000000 <= off < 0x2000000, (hex(at), hex(target))
    return (0x94000000 if link else 0x14000000) | (off & 0x3FFFFFF)


def enc_bcond(at: int, target: int, cond: int) -> int:
    off = (target - at) // 4
    assert -0x40000 <= off < 0x40000
    return 0x54000000 | (cond & 0xF) | ((off & 0x7FFFF) << 5)


def enc_cbz(at: int, target: int, rt: int) -> int:
    off = (target - at) // 4
    assert -0x40000 <= off < 0x40000
    return 0x34000000 | ((off & 0x7FFFF) << 5) | rt


def enc_tbz(at: int, target: int, rt: int, bit: int = 0) -> int:
    off = (target - at) // 4
    assert -0x2000 <= off < 0x2000
    return 0x36000000 | ((bit & 0x1F) << 19) | ((off & 0x3FFF) << 5) | rt


def movz_w(rd: int, imm: int) -> int:
    return 0x52800000 | ((imm & 0xFFFF) << 5) | rd


def movz_x(rd: int, imm: int) -> int:
    return 0xD2800000 | ((imm & 0xFFFF) << 5) | rd


def movk_x(rd: int, imm: int, shift: int) -> int:
    return 0xF2800000 | ((shift // 16) << 21) | ((imm & 0xFFFF) << 5) | rd


def mov_reg(rd: int, rm: int) -> int:  # mov xD, xM  (orr xD, xzr, xM)
    return 0xAA0003E0 | (rm << 16) | rd


NOP = 0xD503201F
RET = 0xD65F03C0
STP_X19_X30_PRE = 0xA9BF7BF3   # stp x19, x30, [sp, #-0x10]!
LDP_X19_X30_POST = 0xA8C17BF3  # ldp x19, x30, [sp], #0x10
SUBS_W19 = 0x71000673          # subs w19, w19, #1
LDRB_W8_X8 = 0x39400108        # ldrb w8, [x8]


def build_drain_trampoline(at: int) -> bytes:
    """Bounded replacement for 0x40D26644: same three drain phases, one
    shared 7500-iteration budget (mirrors F's counter at 0x40D255F4)."""
    words: list[int] = []

    def emit(w: int) -> int:
        va = at + 4 * len(words)
        words.append(w)
        return va

    emit(STP_X19_X30_PRE)
    emit(movz_w(19, DRAIN_BOUND))
    l1 = len(words)
    emit(movz_w(0, 1))
    emit(enc_b(at + 4 * len(words), DRAIN_9910, link=True))
    va_tbz = at + 4 * len(words)
    emit(0)  # tbz placeholder -> L2
    emit(SUBS_W19)
    va_bne = at + 4 * len(words)
    emit(0)  # b.ne -> L1 placeholder
    va_bdone1 = at + 4 * len(words)
    emit(0)  # b -> DONE placeholder
    l2 = len(words)
    emit(movz_w(0, 0))
    emit(enc_b(at + 4 * len(words), DRAIN_9910, link=True))
    va_tbz2 = at + 4 * len(words)
    emit(0)  # tbz -> L3 placeholder
    emit(SUBS_W19)
    va_bne2 = at + 4 * len(words)
    emit(0)  # b.ne -> L2
    va_bdone2 = at + 4 * len(words)
    emit(0)  # b -> DONE
    l3 = len(words)
    emit(movz_x(8, 0x9B40))
    emit(movk_x(8, 0x330, 16))
    emit(movk_x(8, 0xA, 32))
    emit(movk_x(8, 0x0, 48))
    emit(LDRB_W8_X8)
    va_cbz = at + 4 * len(words)
    emit(0)  # cbz w8 -> DONE
    l4 = len(words)
    emit(movz_w(0, 1))
    emit(enc_b(at + 4 * len(words), DRAIN_9950, link=True))
    va_tbz3 = at + 4 * len(words)
    emit(0)  # tbz -> L5
    emit(SUBS_W19)
    va_bne3 = at + 4 * len(words)
    emit(0)  # b.ne -> L4
    va_bdone3 = at + 4 * len(words)
    emit(0)  # b -> DONE
    l5 = len(words)
    emit(movz_w(0, 0))
    emit(enc_b(at + 4 * len(words), DRAIN_9950, link=True))
    va_tbz4 = at + 4 * len(words)
    emit(0)  # tbz -> DONE
    emit(SUBS_W19)
    va_bne4 = at + 4 * len(words)
    emit(0)  # b.ne -> L5
    done = len(words)
    emit(LDP_X19_X30_POST)
    emit(RET)

    def va_of(idx: int) -> int:
        return at + 4 * idx

    words[va_tbz // 4 - at // 4] = enc_tbz(va_tbz, va_of(l2), 0)
    words[va_bne // 4 - at // 4] = enc_bcond(va_bne, va_of(l1), 1)  # ne
    words[va_bdone1 // 4 - at // 4] = enc_b(va_bdone1, va_of(done))
    words[va_tbz2 // 4 - at // 4] = enc_tbz(va_tbz2, va_of(l3), 0)
    words[va_bne2 // 4 - at // 4] = enc_bcond(va_bne2, va_of(l1 + (l2 - l1)), 1)
    words[va_bdone2 // 4 - at // 4] = enc_b(va_bdone2, va_of(done))
    words[va_cbz // 4 - at // 4] = enc_cbz(va_cbz, va_of(done), 8)
    words[va_tbz3 // 4 - at // 4] = enc_tbz(va_tbz3, va_of(l5), 0)
    words[va_bne3 // 4 - at // 4] = enc_bcond(va_bne3, va_of(l4), 1)
    words[va_bdone3 // 4 - at // 4] = enc_b(va_bdone3, va_of(done))
    words[va_tbz4 // 4 - at // 4] = enc_tbz(va_tbz4, va_of(done), 0)
    words[va_bne4 // 4 - at // 4] = enc_bcond(va_bne4, va_of(l5), 1)
    return struct.pack(f"<{len(words)}I", *words)


def build_wait_trampoline(at: int, resume: int) -> bytes:
    """mov w3,#60000; mov x0,x20; bl 0x40D311F4; b resume.
    x20 holds the 0xA033098E0 event object at all three sites; w1 (mask)
    and x2 (out) are already set up by the caller instructions before
    the replaced `mov x0,x20`."""
    words = [
        movz_w(3, WAIT_TIMEOUT_MS),
        mov_reg(0, 20),
        enc_b(at + 8, WAIT_TIMEOUT, link=True),
        enc_b(at + 12, resume),
    ]
    return struct.pack("<4I", *words)


def disasm_check(code: bytes, at: int, want_mnemonics: list[str]) -> None:
    try:
        import capstone
    except ImportError:
        return
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    got = [i.mnemonic for i in md.disasm(code, at)]
    if got != want_mnemonics:
        raise ValueError(f"trampoline disasm mismatch at {at:#x}: {got} != {want_mnemonics}")


def build_patched(img: bytes) -> tuple[bytes, list[dict]]:
    if sha256(img) != EXPECTED_SHA256:
        raise ValueError(f"input sha256 {sha256(img)} != expected {EXPECTED_SHA256}")
    out = bytearray(img)
    patches: list[dict] = []

    def record(va: int, before: bytes, after: bytes, desc: str):
        patches.append({"va": hex(va), "file_offset": hex(va - BASE),
                        "bytes": len(after), "before": before.hex(),
                        "after": after.hex(), "desc": desc})

    def cur(va: int, n: int) -> bytes:
        return bytes(out[va - BASE:va - BASE + n])

    def put(va: int, expected: bytes, new: bytes, desc: str):
        have = cur(va, len(expected))
        if have != expected:
            raise ValueError(f"preimage mismatch at {va:#x}: have {have.hex()} want {expected.hex()}")
        out[va - BASE:va - BASE + len(new)] = new
        record(va, expected, new, desc)

    # --- layout trampolines in the dead RAWQ cave
    drain_at = CAVE_VA
    drain = build_drain_trampoline(drain_at)
    disasm_check(drain, drain_at,
                 ["stp", "mov", "mov", "bl", "tbz", "subs", "b.ne", "b",
                  "mov", "bl", "tbz", "subs", "b.ne", "b",
                  "mov", "movk", "movk", "movk", "ldrb", "cbz",
                  "mov", "bl", "tbz", "subs", "b.ne", "b",
                  "mov", "bl", "tbz", "subs", "b.ne",
                  "ldp", "ret"])
    cursor = drain_at + len(drain)
    wait_tramps = []
    for site_va, resume_va, _mask, _label in WAIT_SITES:
        tramp = build_wait_trampoline(cursor, resume_va)
        disasm_check(tramp, cursor, ["mov", "mov", "bl", "b"])
        wait_tramps.append((cursor, tramp))
        cursor += len(tramp)
    assert cursor <= CAVE_END, (hex(cursor), hex(CAVE_END))

    cave_region_before = bytes(img[CAVE_VA - BASE:CAVE_END - BASE])
    if sha256(cave_region_before) != CAVE_REGION_SHA256:
        raise ValueError("dead RAWQ cave region sha256 mismatch (cave is not the expected 55ad bytes)")
    cave_new = bytearray(cave_region_before)
    cave_new[:len(drain)] = drain
    pos = len(drain)
    for _at, tramp in wait_tramps:
        cave_new[pos:pos + len(tramp)] = tramp
        pos += len(tramp)
    out[CAVE_VA - BASE:CAVE_END - BASE] = cave_new
    record(CAVE_VA, cave_region_before, bytes(cave_new),
           "dead RAWQ cave (55ad: hooks use Window-2 native copies): bounded drain trampoline + 3 timeout-wait trampolines")

    # --- entry patch: 0x40D26644 -> b drain trampoline
    put(DRAIN_FN, bytes.fromhex("fe0f1ff8"), struct.pack("<I", enc_b(DRAIN_FN, drain_at)),
        "drain entry: b bounded-drain trampoline (0x40D26644 body left in place, unreachable)")

    # --- wait site patches: [mov x0,x20][bl 31194] -> [b tramp][nop]
    for (site_va, _resume, _mask, label), (tramp_at, _tramp) in zip(WAIT_SITES, wait_tramps):
        before = cur(site_va, 8)
        w_mov, w_bl = struct.unpack("<II", before)
        if w_mov != 0xAA1403E0:
            raise ValueError(f"wait site {site_va:#x}: expected mov x0,x20, got {w_mov:08x}")
        tgt_off = struct.unpack("<i", struct.pack("<i", ((w_bl & 0x3FFFFFF) << 6) >> 6))[0] * 4
        if (w_bl >> 26) != 0x25 or site_va + 4 + tgt_off != WAIT_NOTIMEOUT:
            raise ValueError(f"wait site {site_va:#x}: expected bl 0x40D31194, got {w_bl:08x}")
        new = struct.pack("<II", enc_b(site_va, tramp_at), NOP)
        out[site_va - BASE:site_va - BASE + 8] = new
        record(site_va, before, new, f"bounded wait: {label} (bl 0x40D31194 -> trampoline -> bl 0x40D311F4 timeout {WAIT_TIMEOUT_MS} ms)")

    # --- re-seal CRC16 (appended big-endian; residue crc_hqx(img,0)==0)
    crc = binascii.crc_hqx(bytes(out[:-2]), 0)
    struct.pack_into(">H", out, len(out) - 2, crc)
    if binascii.crc_hqx(bytes(out), 0) != 0:
        raise ValueError("CRC16 re-seal failed")
    return bytes(out), patches


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--eg", type=Path, default=DEFAULT_EG)
    ap.add_argument("--out", type=Path, default=HERE / "out" / "zf-c301-prores-stop.eg.bin")
    ap.add_argument("--receipt", type=Path, default=HERE / "out" / "prores-stop.receipt.json")
    args = ap.parse_args()

    img = args.eg.read_bytes()
    patched, patches = build_patched(img)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(patched)
    receipt = {
        "schema": "c301-prores-stop/1",
        "input": {"path": str(args.eg), "sha256": sha256(img), "bytes": len(img)},
        "output": {"path": str(args.out), "sha256": sha256(patched), "bytes": len(patched)},
        "crc16_residue": binascii.crc_hqx(patched, 0),
        "patches": patches,
        "notes": [
            "H1 (0x40D24E50 -> 0x401EA7A0) and H3 (0x40D2586C) untouched: already byte-identical to Variant M/fw4d in 55ad.",
            "Trampolines occupy the dead XIP RAWQ cave 0x401FFE00..0x401FFF34 in 55ad (no b/bl targets it).",
            "Start-path wait at 0x40D2481C (bit0, mask 0x10000) intentionally not patched (out of stop scope).",
        ],
    }
    args.receipt.write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"input_sha256": receipt["input"]["sha256"][:16],
                      "output_sha256": receipt["output"]["sha256"][:16],
                      "patches": len(patches), "crc16_residue": receipt["crc16_residue"]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
