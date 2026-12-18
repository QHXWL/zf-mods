#!/usr/bin/env python3
"""
Build Nikon Zf C3.01 EG: N-RAW z52 v4 + Log3G10 + ProRes 422 HQ (+ baked tiers) + ProRes RAW HQ (ft=5).

Base input (read-only; the tiers build, itself built from the revert point):
  build/zf-nraw-log3g10-prores422-tiers-20261203/zf-nraw-log3g10-prores422-tiers.eg.bin  (sha256 3a52e11d...)
The revert point build/zf-nraw-log3g10-prores422-20261203/ is never touched.

Usage:  build_zf_prores_raw.py A|B
  A = required set (recommended first camera test)
  B = A + S2 P4/P5 (Z6III-parity sensor records: plan +8/+0x1F6 = 64, LV record +0x22 = 272)
  C = B, but P4 leaves aux +8 (front-end 0x150CE800 stage-1 black, reg +0x08) at 1008 and sets only +0x1F6
      (stage-2 black, reg +0x1D8) = 64: camera test for removing the 1008 pedestal (FX 4K only; slices K1/K2)
  D = B + Log3G10 colour set "Z8-community math adapted to Zf" (audit build/zf-log3g10-audit-20261204, L1-L4):
      RGB_LUT1 anchored on the Zf N-Log lane (grey at knot 400, 32*1023 scale, N-Log clip cap), NLG = (lane+4)//8,
      M1 = RWG<-XYZ * Nikon IMX410-class cam->XYZ (rows 1024), View Assist = ZR 2.00 mode-3 matrix on both slots
  E = D + ProRes RAW Z8 parity: encoder knot table (regs 0x478..0x494) mapped affinely so the decoded black is 0x100
      (Zf sensor black 1008@14-bit -> 0x100, white 0xFFFF, linear), and GainFactor 1.62 for every non-N-Log tone (Z8)
  I = H + camera-menu text "ProRes RAW 12-bit (MOV)" when the module selects RAW (cave v2, data in .rodata)
  H = G + ProRes RAW quality switch (zf-prores.wlm grade byte bit 2: RAW HQ aprh <-> ProRes RAW aprn, type 4/5)
  G = F + the five Log3G10 drop-in colr hooks restored to stock (Log3G10 labelled as stock N-Log: 1/1/1)
  F = E + per-frame prrf header curve reset (hdr/H1; decoders then see black 0x100) and Z8 stop parity on
      buffer-full (hdr/H3; stream marked failed only for N-RAW, so the ProRes video tail is written)

Sources of every patch: build/zf-prores-raw-re-20261204/slices/S1..S4 (+ lead cross-checks, see
docs/HANDOFF-PRORES-RAW.md in this folder).
"""
from __future__ import annotations

import binascii
import hashlib
import json
import math
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path("~/GitHub/zf-fw")
BASE = 0x40160000
EG_SIZE = 79144343
BASE_EG_PATH = ROOT / "build/zf-nraw-log3g10-prores422-tiers-20261203/zf-nraw-log3g10-prores422-tiers.eg.bin"
BASE_EG_SHA256 = "3a52e11d9540b795b3d93b1a366113079ef03f0c91d02837f52f3c9c2128423c"
Z63_PATH = ROOT / "build/analysis/z63_201/eg2010_0201i0.bi"
Z63_SHA_PREFIX = "236bbd874e0942fd"
ZR200_PATH = ROOT / "build/analysis/zr200/eg2210_0200i0.b"
ZR200_SHA_PREFIX = "3816aedfb282d43a"

TC = "/opt/homebrew/bin/aarch64-elf-"
TMP = HERE / "_obj"

TXT_POOL_VA = 0x42966EA0      # tid 0x6015 pool (after ProRes 422 pool 0x42966680..0x42966E9E)
TXT_POOL_CAP = 0x42968000
UI_CAVE_VA = 0x401FFB00       # after baked tier cave 0x401FF480..0x401FFAD0
P45_CAVE_VA = 0x401E91B0      # zero gap nraw_code end .. log3g10_code 0x401E9800

sys.path.insert(0, str(HERE))
import s1_ops  # noqa: E402


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def run(*args: str) -> None:
    subprocess.run(list(args), check=True)


def link(src: Path, tag: str, ld_args: list[str], sections: list[str]) -> tuple[dict[str, bytes], dict[str, int]]:
    TMP.mkdir(exist_ok=True)
    o, elf = TMP / f"{tag}.o", TMP / f"{tag}.elf"
    run(TC + "as", "-o", str(o), str(src))
    run(TC + "ld", *ld_args, "-o", str(elf), str(o))
    out = {}
    for s in sections:
        b = TMP / f"{tag}{s}.bin"
        run(TC + "objcopy", "-O", "binary", "-j", s, str(elf), str(b))
        out[s] = b.read_bytes()
    syms = {}
    for line in subprocess.check_output([TC + "nm", "-n", str(elf)], text=True).splitlines():
        p = line.split()
        if len(p) == 3:
            syms[p[2]] = int(p[0], 16)
    return out, syms


def b_insn(src: int, dst: int) -> bytes:
    d = dst - src
    assert d % 4 == 0 and -0x8000000 <= d < 0x8000000
    return struct.pack("<I", 0x14000000 | ((d >> 2) & 0x3FFFFFF))


def bl_target(word: int, va: int) -> int | None:
    if (word & 0xFC000000) != 0x94000000:
        return None
    imm = word & 0x3FFFFFF
    if imm & 0x2000000:
        imm -= 0x4000000
    return va + imm * 4


def get_lang_str(buf: bytes, offs_va: int, strs_va: int, lang: int, tid: int) -> bytes:
    op = struct.unpack_from("<Q", buf, offs_va - BASE + lang * 8)[0]
    sp = struct.unpack_from("<Q", buf, strs_va - BASE + lang * 8)[0]
    o0, o1 = struct.unpack_from("<II", buf, op - BASE + tid * 4)
    if o1 < o0:
        raise ValueError(f"bad string bounds lang={lang} tid={tid:#x}")
    return buf[sp - BASE + o0: sp - BASE + o1]


def build_text_pool(z63: bytes, base_va: int, z63_tid: int) -> tuple[bytes, dict]:
    """Same format/builder as build_zf_prores422.py::build_text_pool (tid 0x6014)."""
    records, strings, samples = bytearray(), bytearray(), {}
    for lang in range(29):
        raw = get_lang_str(z63, 0x433AA358, 0x43A8A878, lang, z63_tid)
        if not raw.endswith(b"\0\0"):
            raw += b"\0\0"
        records += struct.pack("<QII", base_va + 29 * 16 + len(strings), len(raw) - 2, 0)
        strings += raw
        if len(strings) % 2:
            strings += b"\0"
        if lang in (0, 1, 2, 28):
            samples[str(lang)] = raw[:-2].decode("utf-16le")
    pool = bytes(records) + bytes(strings)
    if base_va + len(pool) > TXT_POOL_CAP:
        raise ValueError("tid 0x6015 pool exceeds cap")
    return pool, {"bytes": len(pool), "samples": samples}


def dvma(vma: int) -> int:
    """.data VMA -> EG VA (file_off = 0x4777000 + VMA - 0xA02808000)."""
    return BASE + 0x4777000 + (vma - 0xA02808000)


def log3g10(x: float) -> float:
    a, b, c = 0.224282, 155.975327, 0.01
    x += c
    return x * 15.1927 if x < 0 else a * math.log10(x * b + 1.0)


def log_colour_patches(cur, patch) -> None:
    """Variant D: replace the N-Log-slot colour tables with Log3G10 computed for the Zf.

    Audit (build/zf-log3g10-audit-20261204 L1..L4) found in the B tables:
      * RGB_LUT1 = ZR 2.00 table (grey at knot 282.84). Zf's own N-Log lane puts metered 18 % grey at knot 400.16
        (N-Log(0.18) = code 372.03), so the ZR table records Log3G10 0.5 EV hot on Zf (grey 373 instead of 341).
      * NLG row 1 = N-Log companion, no longer (lane+4)//8 of the curve actually used.
      * M1 row 2 = one Z8 body's least-squares fit, rows sum 1042 (+1.76 % gain), not derived for IMX410.
      * View Assist matrices computed, neither ZR's nor pure RWG->709 (Zf/ZR HLG VA pairs are byte-identical,
        so ZR's Log3G10 VA applies to Zf unchanged).
    M2/CPXS (full-range BT.709 Q9 + constant K^-1) and the 12-byte config row stay: correct for the N-Log config.
    """
    zr = ZR200_PATH.read_bytes()
    if not sha256(zr).startswith(ZR200_SHA_PREFIX):
        raise ValueError("ZR 2.00 EG mismatch")
    knot = struct.unpack_from("<229H", zr, 0x0517C9BC)
    if knot[:9] != tuple(range(9)) or knot[-1] != 65535:
        raise ValueError("ZR 2.00 knot grid mismatch")

    # Anchor derived from the Zf stock N-Log lane (CRC 0x070F744A, file 0x492ECC4 of eg2110_030100.bi):
    # x = NLog^-1(lane/32) / knot = 0.0004498..0.0004500 for knots 16..640; N-Log(0.18) sits at knot 400.16.
    s_knot = 0.00045                         # 0.18 / 400; Zf N-Log lane gives 0.18 / 400.16
    x_clip = math.exp((1023 - 619) / 150)    # N-Log code 1023 in scene-linear = 14.781
    cap = math.floor(32 * 1023 * log3g10(x_clip) + 0.5)
    lane = [min(cap, math.floor(32 * 1023 * log3g10(s_knot * k) + 0.5)) for k in knot]
    lane_b = struct.pack("<229H", *lane)
    nlg_b = struct.pack("<229H", *[(u + 4) // 8 for u in lane])
    if (cap, binascii.crc32(lane_b), binascii.crc32(nlg_b)) != (24693, 0xC9009D75, 0x17DB5F31):
        raise ValueError("computed Log3G10 lane/NLG differ from the audited values")

    rgb_va = dvma(0xA029BFCC4)
    zr_lane = cur(rgb_va, 458)
    if binascii.crc32(zr_lane) != 0x9DAB9911 or cur(rgb_va, 1374) != zr_lane * 3:
        raise ValueError("RGB_LUT1 preimage is not the ZR 2.00 Log3G10 table")
    patch(rgb_va, zr_lane * 3, lane_b * 3,
          "LOG RGB_LUT1 (VMA 0xA029BFCC4, 3x229 u16): ZR table (grey knot 282.84) -> Log3G10 anchored on the Zf "
          "N-Log lane: min(24693, floor(32*1023*Log3G10(0.00045*knot)+0.5)); grey 0.18 -> code 341", "LOG")

    nlg_va = dvma(0xA029C1100)
    if binascii.crc32(cur(nlg_va, 458)) != 0xEEC1DD82:
        raise ValueError("NLG preimage is not the stock N-Log row")
    patch(nlg_va, cur(nlg_va, 458), nlg_b,
          "LOG NLG row 1 (VMA 0xA029C1100, 229 u16): N-Log companion -> (Log3G10 lane+4)//8 (stock pairing rule)",
          "LOG")

    patch(dvma(0xA029BF722), struct.pack("<9h", 831, 398, -187, -15, 1196, -139, 43, 185, 814),
          struct.pack("<9h", 811, 399, -186, -7, 1168, -137, 48, 165, 811),
          "LOG M1 row 2 (VMA 0xA029BF722, Q10): Z8-fit (rows 1042) -> RWG<-XYZ * Nikon IMX410-class cam->XYZ "
          "(ProRes RAW table 0x429B4DF0 = Z5II), rows 1024", "LOG")

    va_old = (b"\x01\x01" + struct.pack("<9h", 1679, -627, -28, -122, 1481, -335, -41, -352, 1417) + b"\x01\0\0\0"
              + b"\x01\x01" + struct.pack("<9h", 1757, -664, -70, -151, 1545, -369, -104, -583, 1711) + b"\x01\0\0\0")
    zr_m3 = zr[0x04F6BC98: 0x04F6BC98 + 24]
    if zr_m3 != zr[0x04F6BCB0: 0x04F6BCB0 + 24] or struct.unpack_from("<9h", zr_m3, 2) != (
            1637, -486, -127, -109, 1455, -322, -73, -404, 1501):
        raise ValueError("ZR 2.00 View Assist mode-3 matrix mismatch")
    patch(dvma(0xA02810BE0), va_old, zr_m3 * 2,
          "LOG View Assist N-Log-slot matrix sub0+sub1 (VMA 0xA02810BE0): computed -> ZR 2.00 mode-3 verbatim", "LOG")


def prores_raw_z8_parity(cur, patch) -> None:
    """Variant E: make the recorded ProRes RAW behave like Nikon Z8 output.

    Black: ProRes RAW has no black field; decoders subtract the fixed 0x100. Zf IMX410 data reaches the encoder at
    black 1008@14-bit = 4032 (camera clip NZF_0414, FFmpeg 9.0.2 and Apple decode), Z8/Z6III program every reference
    for 64@14-bit. The encoder companding knots (regs 0x478..0x494, ctx+0x272.., strictly ascending check
    0x40C6AAF0..0x40C6AB80) are the stream's linearization curve; the header keeps the default curve
    {0,0x200,..,0x8000} (flags 0x28, bit 4 clear). Knots K = P + D/a with a(4032-P) = 0x100 and a(65536-P) = 65536
    make decode(encode(x)) = a*(x-P): black 4032 -> 256, white kept, linear in every segment. The table is read only by
    the ProRes controller start 0x40CB5A04 (one movz/movk ref, no adrp/pointer refs) and only RAW setup writes it to
    the engine. Normalised signal (x-black)/(white-black) is unchanged, so GainFactor stays.
    """
    B, D = 4032, (0, 512, 1024, 2048, 4096, 8192, 16384, 32768)
    P = 65536 * (B - 256) / (65536 - 256)
    a = 65536 / (65536 - P)
    knots = tuple(round(P + d / a) for d in D)
    if knots != (3791, 4273, 4756, 5720, 7650, 11509, 19227, 34663):
        raise ValueError("knot computation changed")
    if cur(0x40CB5A04, 8) != bytes.fromhex("08748bd24853a8f2"):
        raise ValueError("knot table reference moved")
    patch(0x429A5BA0, struct.pack("<8H", *D), struct.pack("<8H", *knots),
          "Z8 ProRes RAW encoder knots (regs 0x478..0x494): default ptwos -> affine map, decoded black 4032 -> 0x100",
          "Z8")
    patch(0x40D23E30, bytes.fromhex("e1000054"), bytes.fromhex("81000054"),
          "Z8 GainFactor: tone not 0/2 -> 1.62 (b.ne 0x40D23E4C -> 0x40D23E40), as Z8 0x411874B8 row 0", "Z8")


HDR_CAVE_VA = 0x401EA780  # free in this build and in the Open Gate build (0x401EA648..0x401EA800)


def prores_raw_tail_and_header(cur, patch, h1: bool = True, h3: bool = True) -> None:
    """Variant F: E + two ProRes-RAW record fixes (slices hdr/H1, hdr/H3 in build/zf-prores-raw-re-20261204).

    H1 (black): the engine copies the companding knots into each frame's prrf header (flags 0x38, frame+0x50..0x5F),
    so decoders invert them and the 4032 pedestal returns. PRRS per-frame builder 0x40D24E50 (codec 1 only, x0 = coded
    frame base, already reads/writes frame+0x4F) branches to a 52-B cave that writes the default curve
    {0,0x200,..,0x8000} (BE) back, cleans the line (dc civac + dsb sy) and re-runs the displaced ldrb. The size
    parser skips frame+0x50..0x5F when flags bit 4 is set (csel 0x40D24EE0), so sizes stay valid. Decode then gives
    a*(x-P): black 4032 -> 0x100.
    H3 (tail): PRRS bit-11 handler (buffer-full / write error) sets stopreq=2 and marks the stream failed (state 4),
    so the encoder stops without its stop target and the last coded frames are dropped. Z8 C3.12 (0x40D22378..98)
    marks the stream failed only for codec 2 (N-RAW): exact copy, &stopreq built as x25+0x180 (= 0xA03309B10).
    """
    hook = 0x40D24E50
    if cur(hook, 4) != bytes.fromhex("0a3c4139"):
        raise ValueError("H1 hook site moved")
    body = bytes.fromhex(
        "4900a0d2" "8900c0f2" "0901e0f2"            # x9  = BE 0000 0200 0400 0800
        "0a0280d2" "0a04a0f2" "0a08c0f2" "0a10e0f2"  # x10 = BE 1000 2000 4000 8000
        "092805a9"                                   # stp x9, x10, [x0, #0x50]
        "09000191" "297e0bd5" "9f3f03d5"             # add x9, x0, #0x40 ; dc civac, x9 ; dsb sy
        "0a3c4139")                                  # ldrb w10, [x0, #0x4f]  (displaced)
    cave = body + b_insn(HDR_CAVE_VA + len(body), hook + 4)
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    asm = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(cave, HDR_CAVE_VA)]
    want = ["mov x9, #0x20000", "movk x9, #4, lsl #32", "movk x9, #8, lsl #48", "mov x10, #0x10",
            "movk x10, #0x20, lsl #16", "movk x10, #0x40, lsl #32", "movk x10, #0x80, lsl #48",
            "stp x9, x10, [x0, #0x50]", "add x9, x0, #0x40", "dc civac, x9", "dsb sy",
            "ldrb w10, [x0, #0x4f]", "b #0x40d24e54"]
    if asm != want:
        raise ValueError(f"H1 cave disasm mismatch: {asm}")
    if h1:
      patch(HDR_CAVE_VA, bytes(len(cave)), cave,
          "H1 cave: restore default prrf curve in each ProRes RAW frame header (frame+0x50..0x5F), dc civac, return", "HDR")
      patch(hook, bytes.fromhex("0a3c4139"), b_insn(hook, HDR_CAVE_VA),
          "H1 hook: PRRS per-frame builder (codec 1 only) -> header-curve cave", "HDR")

    old = bytes.fromhex("086293d2" "0866a0f2" "4801c0f2" "0800e0f2" "090140b9" "69000035" "e9031f32" "090100b9")
    new = bytes.fromhex("28030691" "090140b9" "69000035" "49008052" "090100b9" "298f40b9" "3f090071" "61000054")
    if cur(0x40D2588C, 8) != bytes.fromhex("e0031f2ab9fafd97"):
        raise ValueError("H3 handler tail moved")
    asm = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(new, 0x40D2586C)]
    if asm != ["add x8, x25, #0x180", "ldr w9, [x8]", "cbnz w9, #0x40d25880", "mov w9, #2", "str w9, [x8]",
               "ldr w9, [x25, #0x8c]", "cmp w9, #2", "b.ne #0x40d25894"]:
        raise ValueError(f"H3 disasm mismatch: {asm}")
    if h3:
      patch(0x40D2586C, old, new,
          "H3 Z8 stop parity: PRRS bit-11 (buffer full/write error) marks stream failed only for N-RAW (Z8 0x40D22388)",
          "TAIL")


def colr_restore_stock(cur, patch) -> None:
    """Variant G: Log3G10 replaces N-Log and inherits N-Log's labelling; no extra Log3G10 colr path.

    Stock Zf writes no N-Log-specific colr (stock N-Log H.265 NZF_0386: nclc 1/1/1); N-Log is identified by NCTG 0x26
    (tone from movie record +0x30 via table 0x43E9E2C4, already 2 -> 4) and the Picture Control name. The Log3G10
    drop-in added five colr hooks keyed on the codec, which mislabel SDR/HLG H.265 as 2/2/1 (camera NZF_0429/0430).
    Restore the five stock words (checked against the stock Zf body, analysis/zf.body.bin): SDR and Log3G10 -> 1/1/1,
    HLG -> 9/18/9 exactly as stock N-Log/SDR/HLG. The old caves at 0x401E9910..0x401E99FF become unreferenced.
    """
    for va, cur_b, stock_b, what in (
        (0x40D0BD80, "e476d317", "0acf40b9", "colour index (ldr w10,[x24,#0xcc])"),
        (0x403539F0, "d457fa17", "e83340b9", "stsd colr selector A (ldr w8,[sp,#0x30])"),
        (0x40353A34, "cf57fa17", "e93740b9", "stsd colr selector B (ldr w9,[sp,#0x34])"),
        (0x4034ED08, "266bfa17", "00010034", "nclc builder (cbz w0,0x4034ED28)"),
        (0x4034ED54, "1f6bfa17", "00010034", "nclx builder (cbz w0,0x4034ED74)"),
    ):
        patch(va, bytes.fromhex(cur_b), bytes.fromhex(stock_b), f"COLR restore stock {what}: Log3G10 labelled as stock N-Log", "COLR")


RAWQ_CAVE_VA = 0x401FFE00    # zero in G, stock and the Open Gate EG (OG uses ..0x401FFDFF); tier page
RAWQ_CAVE_END = 0x40200000
RAWQ_RATE_VA = 0x42968000    # zero in G and OG (.rodata after the tid 0x6015 pool cap)
RAWQ_RATE_ROWS = 20          # selector 0x40D21AC4 returns 0..19
RAWQ_RATE_K = (2, 3)         # ProRes RAW ~ RAW HQ / 1.5 (T2: Apple brackets, GH7 manual, Atomos)
RAWQ_HOOKS = (  # (hook VA, current word, cave symbol, name) -- T1 §3.2; all codec-1 / ProRes-RAW-only sites
    (0x40D21FCC, "e9031e32", "cave_rtype", "TYPE: encoder type 4 (RAW HQ) / 5 (RAW) from grade bit 2"),
    (0x40CF102C, "414385d2", "cave_rtpl", "TPL: stsd template aprh / aprn from grade bit 2"),
    (0x40503010, "a952368b", "cave_rshoot", "SHOOT: codec name key 5 -> 'ProRes RAW' when grade bit 2"),
    (0x40D21A90, "0a4089d2", "cave_rrate", "RATE: RAW rate row copy -> table scaled 2/3 when grade bit 2"),
    (0x40CEC398, "084d8e52", "cave_rparse", "PARSE: playback accepts aprn like aprh, stash bit 6 = aprn"),
    (0x4065A048, "4a1595d2", "cave_rplay", "PLAY: playback label 'ProRes RAW' for aprn files"),
)


RAWQ_DATA_VA = 0x42968200     # variant I: .rq_data (codec record, name, aprn template), zero in G/OG
RAWQ_TXT_TBL_VA = 0x42968280  # variant I: 29 x {u64 ptr, u32 len, u32 0} + UTF-16 strings "ProRes RAW 12-bit (MOV)"
RAWQ_TXT_CAP = 0x42969000
TXT_HOOK_VA = 0x40338EE8      # S1 text hook (b 0x401FFB00); variant I points it at cave_rtext, which chains on
RAWQ_RET = {"RET_TYPE": 0x40D21FD8, "RET_TPL": 0x40CF103C, "RET_SHOOT": 0x40503014, "RET_RATE": 0x40D21AA4,
            "RET_PARSE_OTHER": 0x40CEC3A8, "RET_PARSE_RAW": 0x40CEC418, "RET_PLAY": 0x4065A064}


def link_rawq(v2: bool, fixed: bool = False):
    """Assemble the RAW quality cave: H (prores_raw_quality_cave.S) or I (v2 + menu text, data in .rq_data)."""
    args = ["-Ttext=0x%X" % RAWQ_CAVE_VA, "-e", "_start"]
    rets = dict(RAWQ_RET)
    if v2:
        args += ["--section-start=.rq_data=0x%X" % RAWQ_DATA_VA, "--defsym", "RAW_TXT_TBL=0x%X" % RAWQ_TXT_TBL_VA]
        rets["TXT_CHAIN"] = UI_CAVE_VA
    for k, v in rets.items():
        args += ["--defsym", f"{k}=0x{v:X}"]
    # fixed (variant M): ProRes RAW non-HQ always (no grade bit 2 switch); same data layout as v2
    src = "prores_raw_quality_cave_v3.S" if fixed else "prores_raw_quality_cave_v2.S" if v2 else "prores_raw_quality_cave.S"
    out, syms = link(HERE / src, "rawq3" if fixed else "rawq2" if v2 else "rawq", args,
                     [".text", ".rq_data"] if v2 else [".text"])
    return out, syms, rets


NCTG27_CAVE_VA = 0x401E9780   # variant J: zero in I and OG (N1 §5); page 0x401E9000 executes (cave_nctg_gamut 0x401E9890)
NCTG27_CAVE_END = 0x401E9800  # log3g10_code starts here
NCTG26_SER_SLOT = 0x44A48318  # .data LMA of VMA 0xA02979318 = tag-0x26 descriptor +0x20 (serializer pointer)
NCTG_SER_GENERIC = 0x406D3D88


def nctg_tag27(cur, patch) -> None:
    """Variant J: emit NCTG tag 0x27 (ZR 2.00 parity: SDR 1, HLG 2, Log3G10 3) right after tag 0x26.

    N1 (build/zf-prores-raw-re-20261204/nctg/N1-nctg-0x27.md): the NCTG writer 0x406D0C68 walks the 102-entry table
    0xA02978EB8 and calls each enabled entry's serializer (+0x20). Repointing 0x26's serializer to a cave that calls
    the generic serializer twice (0x26 as stock, then a synthetic {0,0x27,3,1} descriptor) puts 0x27 between 0x26 and
    0x31, as on ZR, without touching the table, struct S, init, bounds or enable list. All files share the path.
    """
    out, syms = link(HERE / "nctg27_cave.S", "nctg27",
                     ["-Ttext=0x%X" % NCTG27_CAVE_VA, "-e", "_start",
                      "--defsym", "ext_nctg_ser_generic=0x%X" % NCTG_SER_GENERIC], [".text"])
    blob = out[".text"]
    if syms["cave_nctg27_ser"] != NCTG27_CAVE_VA or NCTG27_CAVE_VA + len(blob) > NCTG27_CAVE_END:
        raise ValueError("NCTG 0x27 cave placement")
    for off in range(0, len(blob), 4):
        w = struct.unpack_from("<I", blob, off)[0]
        if (w & 0xFC000000) == 0x94000000:
            d = ((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000
            if NCTG27_CAVE_VA + off + 4 * d != NCTG_SER_GENERIC:
                raise ValueError("NCTG 0x27 cave bl target")
    patch(NCTG27_CAVE_VA, bytes(len(blob)), blob,
          f"NCTG 0x27 cave ({len(blob)} B): emit 0x26 (stock), then 0x27 = 2/3/1 for 0x26 = 3/4/else", "NCTG27")
    patch(NCTG26_SER_SLOT, struct.pack("<Q", NCTG_SER_GENERIC), struct.pack("<Q", NCTG27_CAVE_VA),
          "NCTG desc 0x26 +0x20 serializer -> cave_nctg27_ser (0x27 follows 0x26, ZR order)", "NCTG27")


TAG26_RAW_CAVE_VA = 0x401E97E0  # variant K: after the 0x27 cave (ends 0x401E97DC); zero in I/J and OG (N1 §5)
TAG26_HOOK_VA = 0x406D164C      # `mov w0,#1` in the 0x26 writer 0x406D1624 (w8 = {1,3,4}[tone] here)


def nctg_tag26_raw(cur, patch, v2: bool = False) -> None:
    """Variant K: tag 0x26 = 2 (stock N-Log class) for ProRes RAW and N-RAW files; 4 kept for H.265 / 422 / proxy.

    Container class = movie record +0x20 (class switch 0x406D1578 -> tag 0x24: 1..3 -> 1, 4..5 -> 0, 6 -> +0x1C).
    Camera clips: 0x24 = 0 for aprh and apch, 1 for hvc1, NRAW and avc1 -> 4/5 = ProRes 422/RAW, 6 = N-RAW.
    Same rule and same writer as z8log lg_tag26_tail (Z8 0x406D2D94): class >= 5 keeps the RAW tone class.
    """
    # v2 (variant L): key on tag 0x25 = 12 (bit depth, S+0xAC) instead of class >= 5, which also caught the MP4 proxy.
    out, syms = link(HERE / ("nctg26_raw_cave_v2.S" if v2 else "nctg26_raw_cave.S"), "tag26raw2" if v2 else "tag26raw",
                     ["-Ttext=0x%X" % TAG26_RAW_CAVE_VA, "-e", "_start",
                      "--defsym", "RET_TAG26=0x%X" % (TAG26_HOOK_VA + 4)], [".text"])
    blob = out[".text"]
    if TAG26_RAW_CAVE_VA + len(blob) > NCTG27_CAVE_END:
        raise ValueError("tag 0x26 RAW cave too large")
    if cur(TAG26_HOOK_VA - 0x28, 4) != bytes.fromhex("083080b9") or cur(TAG26_HOOK_VA + 4, 8) != bytes.fromhex("28b000b9c0035fd6"):
        raise ValueError("0x26 writer not as expected")
    patch(TAG26_RAW_CAVE_VA, bytes(len(blob)), blob,
          f"NCTG 0x26 RAW cave ({len(blob)} B): " + ("0x25 == 12 (12-bit RAW: ProRes RAW, N-RAW; not the 8-bit proxy)" if v2
          else "class >= 5 (ProRes RAW, N-RAW)") + " and 4 -> 2 (stock N-Log class)", "TAG26RAW")
    patch(TAG26_HOOK_VA, bytes.fromhex("e0030032"), b_insn(TAG26_HOOK_VA, TAG26_RAW_CAVE_VA),
          "0x26 writer: b cave_tag26_raw (displaced mov w0,#1)", "TAG26RAW")


def raw_quality_switch(cur, patch, v2: bool = False, linked=None) -> None:
    """Variant H: G + ProRes RAW quality switch (RAW HQ aprh <-> ProRes RAW aprn), baked like the 422 tiers.

    The zf-prores.wlm grade byte 0xA04D83FD0 already drives the baked 422 tier cave (bits 0..1; all six readers mask
    with #3, and nothing else in the body builds that address). Bit 2 selects ProRes RAW: encoder type 5 (the driver
    treats 4 and 5 alike except reg 0x400; stock never emits 5 because req+0x68 is cleared unless ft == 6), the aprn
    sample entry (same bitstream, T2), the shooting-display name and a 2/3-scaled rate row for the remaining-time and
    movie-info figures. Byte 0 (no module, or module set to RAW HQ) runs today's code path with today's values.
    Playback accepts aprn files and labels them "ProRes RAW" (stash bit 6). All six hook sites are on the codec-1 /
    ProRes RAW path only (T1 §3.2); N-RAW, ProRes 422 and H.26x take none of them.
    Variant I (v2): same, plus the camera-menu text tid 0x6015 "ProRes RAW HQ 12-bit (MOV)" -> "ProRes RAW 12-bit
    (MOV)" (29 languages, " HQ" removed) when bit 2 is set; the S1 text hook is re-pointed by main() to cave_rtext.
    """
    out, syms, rets = linked or link_rawq(v2)
    cave = out[".text"]
    if RAWQ_CAVE_VA + len(cave) > RAWQ_CAVE_END:
        raise ValueError("RAW quality cave too large")
    data = out.get(".rq_data", b"")
    base = RAWQ_DATA_VA if v2 else RAWQ_CAVE_VA
    blob = data if v2 else cave

    # aprn template = stock aprh template with exactly FourCC, name length and the " HQ" bytes changed
    tpl_off = syms["aprn_tpl"] - base
    tpl, stock_tpl = blob[tpl_off: tpl_off + 0x56], cur(0x429B2A1A, 0x56)
    diff = [i for i in range(0x56) if tpl[i] != stock_tpl[i]]
    if syms["aprn_end"] - syms["aprn_tpl"] != 0x56 or diff != [7, 0x32, 0x43, 0x44, 0x45] or \
            stock_tpl[4:8] != b"aprh" or stock_tpl[0x33:0x46] != b"Apple ProRes RAW HQ":
        raise ValueError(f"aprn template diff unexpected: {diff}")

    # sanity: the cave returns where T1 says and nothing else branches out of it
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    code_end = (syms["code_end"] if v2 else syms["raw_entry"]) - RAWQ_CAVE_VA
    targets = set()
    for i in md.disasm(cave[:code_end], RAWQ_CAVE_VA):
        if i.mnemonic in ("b", "bl", "b.eq", "b.ne", "tbz", "tbnz", "cbz", "cbnz"):
            t = int(i.op_str.split("#")[-1], 16)
            if not RAWQ_CAVE_VA <= t < RAWQ_CAVE_VA + code_end:
                targets.add(t)
        if i.mnemonic == "bl":
            raise ValueError("unexpected call in RAW quality cave")
    if targets != set(rets.values()):
        raise ValueError(f"RAW quality cave exits {sorted(map(hex, targets))}")

    patch(RAWQ_CAVE_VA, bytes(len(cave)), cave,
          f"RAWQ cave ({len(cave)} B): grade-bit-2 RAW quality (type/template/name/rate) + aprn playback"
          + (" + menu text" if v2 else ""), "RAWQ")
    if v2:
        patch(RAWQ_DATA_VA, bytes(len(data)), data, "RAWQ data: codec record {5,'ProRes RAW'} + aprn template", "RAWQ")
        # menu text: copy of the tid 0x6015 pool with "ProRes RAW HQ" -> "ProRes RAW" in every language
        recs, strs = bytearray(), bytearray()
        old_u, new_u = "ProRes RAW HQ".encode("utf-16le"), "ProRes RAW".encode("utf-16le")
        for lang in range(29):
            ptr, ln, z = struct.unpack("<QII", cur(TXT_POOL_VA + 16 * lang, 16))
            s16 = cur(ptr, ln)
            if not s16.startswith(old_u) or z != 0:
                raise ValueError(f"tid 0x6015 lang {lang} does not start with 'ProRes RAW HQ'")
            r16 = new_u + s16[len(old_u):]
            recs += struct.pack("<QII", RAWQ_TXT_TBL_VA + 29 * 16 + len(strs), len(r16), 0)
            strs += r16 + b"\0\0"
        txt = bytes(recs + strs)
        if RAWQ_TXT_TBL_VA + len(txt) > RAWQ_TXT_CAP or RAWQ_DATA_VA + len(data) > RAWQ_TXT_TBL_VA:
            raise ValueError("RAWQ text/data overflow")
        patch(RAWQ_TXT_TBL_VA, bytes(len(txt)), txt,
              f"RAWQ menu text: tid 0x6015 'ProRes RAW 12-bit (MOV)' 29-lang table ({len(txt)} B)", "RAWQ")

    # scaled RAW rate table: rows 0..19 identical except bps (u64 at +0x10) x 2/3, rounded to 1 Mb/s
    stock_tbl = cur(0x429B4A00, 24 * RAWQ_RATE_ROWS)
    tbl = bytearray(stock_tbl)
    for r in range(RAWQ_RATE_ROWS):
        bps = struct.unpack_from("<Q", tbl, 24 * r + 0x10)[0]
        if bps:
            struct.pack_into("<Q", tbl, 24 * r + 0x10, round(bps * RAWQ_RATE_K[0] / RAWQ_RATE_K[1] / 1e6) * 1000000)
    patch(RAWQ_RATE_VA, bytes(len(tbl)), bytes(tbl),
          "RAWQ rate table: copy of 0x429B4A00 rows 0..19, bps x 2/3 (ProRes RAW estimate/metadata)", "RAWQ")

    for va, word, sym, why in RAWQ_HOOKS:
        patch(va, bytes.fromhex(word), b_insn(va, syms[sym]), "RAWQ hook " + why, "RAWQ")


def main() -> None:
    variant = (sys.argv[1] if len(sys.argv) > 1 else "A").upper()
    if variant not in ("A", "B", "C", "D", "E", "F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M"):
        raise SystemExit("usage: build_zf_prores_raw.py A|B|C|D|E|F|G|H|I|J|K|L|M")
    rawq_linked = link_rawq(True, fixed=variant == "M") if variant in ("I", "J", "K", "L", "M") else None

    base_eg = BASE_EG_PATH.read_bytes()
    if len(base_eg) != EG_SIZE or sha256(base_eg) != BASE_EG_SHA256 or binascii.crc_hqx(base_eg, 0):
        raise ValueError("base EG mismatch")
    z63 = Z63_PATH.read_bytes()
    if not sha256(z63).startswith(Z63_SHA_PREFIX):
        raise ValueError("Z6III EG mismatch")

    image = bytearray(base_eg)
    changes: list[dict] = []

    def cur(va: int, n: int) -> bytes:
        return bytes(image[va - BASE: va - BASE + n])

    def patch(va: int, expected: bytes | None, new: bytes, desc: str, group: str) -> None:
        old = cur(va, len(new))
        if expected is not None and old != expected:
            raise ValueError(f"preimage mismatch {va:#x} ({desc}): {old.hex()} != {expected.hex()}")
        for c in changes:
            a = int(c["va"], 16)
            if va < a + c["bytes"] and a < va + len(new):
                raise ValueError(f"overlap {va:#x} with {c['va']}")
        image[va - BASE: va - BASE + len(new)] = new
        changes.append({"group": group, "va": hex(va), "file_off": hex(va - BASE), "bytes": len(new),
                        "before": old.hex() if len(new) <= 64 else "sha256:" + sha256(old),
                        "after": new.hex() if len(new) <= 64 else "sha256:" + sha256(new), "desc": desc})

    # ---- Assemble sources ------------------------------------------------------------------
    ui, ui_syms = link(HERE / "prores_raw_ui_cave.S", "ui",
                       ["-Ttext=0x%X" % UI_CAVE_VA, "-e", "cave_prores_raw_text",
                        "--defsym", "GET=0x403F6118", "--defsym", "SET=0x403F611C",
                        "--defsym", "NRAW_PROP=0x401E85A0", "--defsym", "NRAW_SM=0x401E8660",
                        "--defsym", "PRORES_TX=0x401FF400"], [".text"])
    ui_cave = ui[".text"]
    s1_cave = next(n for g, va, n, w, e in s1_ops.P if va == UI_CAVE_VA) + \
        next(n for g, va, n, w, e in s1_ops.P if va == UI_CAVE_VA + 0x40)
    # Audit U1 #7 changed only ft5_sanitize (0x401FFB40..0x401FFBB0); everything else must still be the S1 bytes.
    san_lo, san_hi = 0x40, ui_syms["ft5_prop_entry"] - UI_CAVE_VA
    if (len(ui_cave) != len(s1_cave) or ui_cave[:san_lo] != s1_cave[:san_lo] or ui_cave[san_hi:] != s1_cave[san_hi:]
            or ui_syms["ft5_prop_entry"] != 0x401FFBB0 or ui_syms["ft5_sm_entry"] != 0x401FFC00
            or ui_syms["ft5_sanitize"] != 0x401FFB40):
        raise ValueError("prores_raw_ui_cave.S differs from the S1 cave outside ft5_sanitize")

    ip, _ = link(HERE / "prores_raw_inplace.S", "ip",
                 ["--section-start=.p1=0x401E81E0", "--section-start=.p2=0x401E83C0",
                  "--section-start=.s3p1=0x40D21F60", "--section-start=.s3p2=0x40D21EFC", "-e", "0x401E81E0"],
                 [".p1", ".p2", ".s3p1", ".s3p2"])

    # ---- Group S1: menu, labels, settings sanitizer, i-Menu 10->6, PTP (85 ops) -------------
    for g, va, new, why, exp in s1_ops.P:
        if va == UI_CAVE_VA + 0x40:
            new = ui_cave[0x40:]
            why += " [ft5_sanitize: size and rate fixed independently, audit U1 #7]"
        if va == TXT_HOOK_VA and rawq_linked:
            if new != b_insn(va, UI_CAVE_VA):
                raise ValueError("S1 text hook changed")
            new = b_insn(va, rawq_linked[1]["cave_rtext"])
            why += " [variant I: via cave_rtext (ProRes RAW menu text), then b 0x401FFB00]"
        patch(va, exp, new, why, "S1-" + g)
    pool, pool_meta = build_text_pool(z63, TXT_POOL_VA, 0x07ED)
    patch(TXT_POOL_VA, bytes(len(pool)), pool,
          f"tid 0x6015 'ProRes RAW HQ 12-bit (MOV)' 29-lang pool from Z6III tid 0x07ED ({len(pool)} B)", "S1-A")

    # ---- Group S2: sensor path (N-RAW caves widened as on Z6III) ----------------------------
    if cur(0x401E8A50, 8) != struct.pack("<Q", 0x4102FDB0) or cur(0x401E8AA0, 8) != struct.pack("<Q", 0x4102FF84):
        raise ValueError("N-RAW cave literal pool words differ")
    patch(0x401E81E0, bytes.fromhex(
        "616243b9687243b91f190071c101005428781f121f11007101010054683240391f010071a00180526801805200"
        "00881af37bc1a8c0035fd660008052f37bc1a8c0035fd66841005800011fd61f2003d5"), ip[".p1"],
          "S2-P1 cave_sensor_select_entry: ft in {5,6} -> sensor modes 13/11 (was ft==6), as Z6III 0x4105E708",
          "S2")
    patch(0x401E83C0, bytes.fromhex(
        "681e40b9692a40b93f110071a10000541f110071a00000541f150071c000005409360058"
        "20011fd640008052f37bc1a8c0035fd660008052f37bc1a8c0035fd6"), ip[".p2"],
          "S2-P2 cave_geom_idx_entry: raw codec in {3,4} -> geom 2/3 (was codec==4), as Z6III 0x4105E9F4", "S2")

    # ---- Group S3: ProRes RAW start block + ring ---------------------------------------------
    patch(0x40D21F60, bytes.fromhex("0bc489d26b53a8f20b00c0f20b00e0f24d7d0011ea7240b9ec0308aa6b0140f9"),
          ip[".s3p1"], "S3-P1 codec-1 crop margins: FX 4040x2276 -> {4,4,4,4}, else {6,4,6,4} (Z6III 0x41189690)",
          "S3")
    patch(0x40D21EFC, bytes.fromhex("09070035"), ip[".s3p2"],
          "S3-P2 codec-0 path: cbnz w9 (never taken) -> strh wzr,[x8,#4] (clear stale RAW stride for 422)", "S3")
    for va, old, new, why in (
        (0x40D21560, "08008952", "08808c52", "mov w8,#0x6400"),
        (0x40D21564, "6812a072", "8811a072", "movk w8,#0x8c,lsl16 -> FX per-frame 9,200,640 (Z6III)"),
        (0x40D2156C, "08809852", "08008552", "mov w8,#0x2800"),
        (0x40D21570, "481fa072", "2811a072", "movk w8,#0x89,lsl16 -> DX per-frame 8,988,672 (Z6III)"),
        (0x429B4DD4, "41000000", "44000000", "FX RAW ring count 65 -> 68 (Z6III)"),
        (0x429B4DD8, "26000000", "45000000", "DX RAW ring count 38 -> 69 (Z6III)"),
    ):
        patch(va, bytes.fromhex(old), bytes.fromhex(new), "S3-P3 ProRes RAW ring: " + why, "S3")

    # ---- Group L: fix ProRes 422 frame-size rows leaking into every file type ----------------
    # build_zf_prores422.py set w2=0 on the explicit hide calls; 0x403BAE00(w2=0) writes "shown"
    # unconditionally after the per-ft loop (0x40576058..0x40576124). Use the N-RAW pattern instead.
    for va_w2, row in ((0x405761F0, 0x2F7D), (0x4057620C, 0x2F7E), (0x40576228, 0x2F7F),
                       (0x4057627C, 0x2F82), (0x40576298, 0x2F83)):
        blva = va_w2 + 8
        w = struct.unpack("<I", cur(blva, 4))[0]
        if bl_target(w, blva) != 0x403BAE00:
            raise ValueError(f"{blva:#x} is not bl 0x403BAE00")
        patch(va_w2, bytes.fromhex("e2031f2a"), bytes.fromhex("e2030032"),
              f"ProRes 422 frame-size row {row:#06x}: restore stock mov w2,#1", "L")
        patch(blva, struct.pack("<I", w), bytes.fromhex("1f2003d5"),
              f"ProRes 422 frame-size row {row:#06x}: nop explicit set_row_hidden (ft loop shows it for ft=4 only)",
              "L")

    # ---- Group B (variant B only): Z6III-parity sensor records -------------------------------
    if variant in ("B", "C", "D", "E", "F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M"):
        p45, p45_syms = link(HERE / "prores_raw_p45_cave.S", "p45",
                             ["-Ttext=0x%X" % P45_CAVE_VA, "-e", "p4_aux_wrap"], [".text"])
        blob = bytearray(p45[".text"])
        fx_src = cur(0x44A45D78, 376)            # .data FX JT3 record (VMA 0x0A02976D78)
        dx_src = cur(0x401E8DA0, 376)            # z52_jt3_dx_376
        for sym, src in (("p5_fx_pr_376", fx_src), ("p5_dx_pr_376", dx_src)):
            if struct.unpack_from("<H", src, 0x22)[0] != 508:
                raise ValueError("JT3 record +0x22 != 508")
            off = p45_syms[sym] - P45_CAVE_VA
            rec = bytearray(src)
            struct.pack_into("<H", rec, 0x22, 272)
            blob[off: off + 376] = rec
        if variant == "C":
            # K2 §5: drop `strh w8,[x0,#8]` so stage 1 keeps the 1008 written by cave_sensor_aux_entry
            off = p45_syms["p4_aux_wrap"] + 0x1C - P45_CAVE_VA
            if bytes(blob[off: off + 4]) != bytes.fromhex("08100079"):
                raise ValueError("P4 +8 store not where expected")
            blob[off: off + 4] = bytes.fromhex("1f2003d5")
        if P45_CAVE_VA + len(blob) > NCTG27_CAVE_VA:  # was 0x401E9800; N1: 0x401E9780.. is the 0x27 cave
            raise ValueError("P4/P5 cave too large")
        patch(P45_CAVE_VA, bytes(len(blob)), bytes(blob),
              f"S2-P4/P5 cave ({len(blob)} B): aux +8/+0x1F6=64 and JT3 +0x22=272 when ft=5", "B")
        patch(0x4102EA2C, b_insn(0x4102EA2C, 0x401E8230), b_insn(0x4102EA2C, p45_syms["p4_aux_wrap"]),
              "S2-P4 hook: b cave_sensor_aux_entry -> b p4_aux_wrap", "B")
        for va in (0x44C7D288, 0x44C7D298):
            patch(va, struct.pack("<Q", 0x401E8360), struct.pack("<Q", p45_syms["p5_jt3"]),
                  "S2-P5 JT3 slot (mode 11/13) -> p5_jt3", "B")

    # ---- Group R: ProRes RAW record-table getters (audit U5) -----------------------------------
    # 0x4102EA04 / 0x41030B88 return count 0 (no table) for the ProRes RAW flag (type 11/13/14 && pc 5): a dormant
    # stub in stock Zf. 0x4102CA14 then indexes row -1 -> CAPSVC data abort at 0x4102CC04 on ft=5 Live View start.
    # The flag-0 path (tbz taken: N-RAW, ProRes 422, H.26x) keeps its exact instructions.
    R_GETTERS = ((0x4102EA08, 0x41030B8C), (0xA029754B0, 0xA02975DB0), (9, 8))
    if variant == "A":
        # Fix-1: ProRes RAW uses the existing RW .data tables (+2 = 252, pairs with aux 1008).
        for va in R_GETTERS[0]:
            patch(va, bytes.fromhex("e0031f2a"), b_insn(va, va + 8),
                  "R Fix-1: ProRes RAW flag -> same 16-row record table as flag 0 (was: return 0 rows)", "R")
    else:
        # Fix-2: Z6III parity: cloned tables with u16 +2 = 16 (Z6III PR rows; pairs with P4 aux 64).
        R_CAVE = 0x401EE540
        blob = bytearray(32 + 2 * 0x580)
        for k, (vma, nrows) in enumerate(zip(R_GETTERS[1], R_GETTERS[2])):
            tbl = bytearray(cur(0x448D7000 + (vma - 0xA02808000), 0x580))
            for r in range(nrows):
                if struct.unpack_from("<H", tbl, r * 0x58 + 2)[0] != 252:
                    raise ValueError(f"record table {vma:#x} row {r} +2 != 252")
                struct.pack_into("<H", tbl, r * 0x58 + 2, 16)
            blob[32 + k * 0x580: 32 + (k + 1) * 0x580] = tbl
            tva = R_CAVE + 32 + k * 0x580
            stub_va = R_CAVE + 16 * k
            adr = 0x10000008 | (((tva - stub_va) & 3) << 29) | ((((tva - stub_va) >> 2) & 0x7FFFF) << 5)
            blob[16 * k: 16 * k + 16] = struct.pack("<I", adr) + bytes.fromhex("e0031c32280000f9c0035fd6")
        if sha256(bytes(blob)) != "411918aa35598508ede0256925e1e0200cba15292233d878aa66d563692d72ad":
            raise ValueError("R Fix-2 blob hash differs from audit U5")
        patch(R_CAVE, bytes(len(blob)), bytes(blob),
              "R Fix-2: 2 getter tails + Z6III-parity ProRes RAW record tables (+2 = 16)", "R")
        for k, va in enumerate(R_GETTERS[0]):
            patch(va, bytes.fromhex("e0031f2a"), b_insn(va, R_CAVE + 16 * k),
                  "R Fix-2: ProRes RAW flag -> cloned Z6III-parity record table", "R")

    # ---- Group LOG (variant D only): Log3G10 colour set, Z8-community math adapted to Zf ------
    if variant in ("D", "E", "F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M"):
        log_colour_patches(cur, patch)

    # ---- Group Z8 (variant E only): ProRes RAW output parity with Z8 --------------------------
    if variant in ("E", "F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M"):
        prores_raw_z8_parity(cur, patch)

    # ---- Group HDR/TAIL (variant F only): ProRes RAW header curve + Z8 stop parity -----------
    if variant in ("F", "FH1", "FH3", "G", "H", "I", "J", "K", "L", "M"):
        prores_raw_tail_and_header(cur, patch, h1=variant != "FH3", h3=variant != "FH1")

    # ---- Group COLR (variant G): colr labelling back to stock (Log3G10 = N-Log slot) ----------
    if variant in ("G", "H", "I", "J", "K", "L", "M"):
        colr_restore_stock(cur, patch)

    # ---- Group RAWQ (variant H): ProRes RAW quality switch (grade byte bit 2) -------------------
    if variant in ("H", "I", "J", "K", "L", "M"):
        raw_quality_switch(cur, patch, v2=variant in ("I", "J", "K", "L", "M"), linked=rawq_linked)

    # ---- Group NCTG27 (variant J): NCTG tag 0x27 after 0x26 (ZR parity) -------------------------
    if variant in ("J", "K", "L", "M"):
        nctg_tag27(cur, patch)
    if variant in ("K", "L", "M"):
        nctg_tag26_raw(cur, patch, v2=variant in ("L", "M"))

    # ---- Invariants ---------------------------------------------------------------------------
    allowed = [(int(c["va"], 16), int(c["va"], 16) + c["bytes"]) for c in changes]
    diff_out = [hex(BASE + i) for i in range(len(image) - 2) if image[i] != base_eg[i]
                and not any(a <= BASE + i < b for a, b in allowed)]
    if diff_out:
        raise ValueError(f"diff outside patch list: {diff_out[:8]}")

    def in_changes(lo: int, hi: int, okset: set[str]) -> None:
        for i in range(lo - BASE, hi - BASE):
            if image[i] != base_eg[i]:
                va = BASE + i
                owner = next((c for c in changes if int(c["va"], 16) <= va < int(c["va"], 16) + c["bytes"]), None)
                if owner is None or owner["va"] not in okset:
                    raise ValueError(f"protected byte changed at {va:#x}")

    p1, p2 = "0x401e81e0", "0x401e83c0"
    protected = (
        ("link81", 0x401A0000, 0x401E7798, set()),
        ("nraw_code", 0x401E8000, 0x401E91B0, {p1, p2}),
        ("log3g10_code", 0x401E9800, 0x401EA828, {hex(HDR_CAVE_VA)}),
        ("nraw_png", 0x401EB000, 0x401EDE14, set()),
        ("log3g10_png", 0x401EE000, 0x401EE536, set()),
        ("nraw_txt", 0x401F0000, 0x401FA32D, set()),
        ("log3g10_txt", 0x401FA340, 0x401FF3FA, set()),
        ("prores422_cave", 0x401FF400, 0x401FF480, set()),
        ("prores_tier_cave", 0x401FF480, 0x401FFAD0, set()),
        ("prores422_rodata", 0x42966600, 0x42966EA0, {"0x42966614", "0x42966648"}),
        ("wlm_dram_caves", 0x41267000, 0x4127E000, set()),
    )
    for name, lo, hi, ok in protected:
        in_changes(lo, hi, ok)

    # S4: words that keep the tier hooks off the codec-1 (RAW) path must be unchanged.
    for lo, hi, why in (
        (0x40D21DD4, 0x40D21E54, "start-block dispatcher codec split"),
        (0x40D21F80, 0x40D21FDC, "codec-1 RAW arm after margins (type 4/5 from [req+0x68])"),
        (0x40D203F0, 0x40D20400, "rate-copy switch caller 1"),
        (0x40D21774, 0x40D21788, "rate-copy switch caller 2"),
        (0x40D24624, 0x40D24644, "rate-copy switch caller 4"),
        (0x40CEC388, 0x40CEC3F4, "aprg/aprh/NRAW parser chain"),
        (0x40D1ACBC, 0x40D1ACDC, "stsd builder by codec"),
        (0x40D1E67C, 0x40D1E6B8, "stsd builder by codec mode"),
        (0x40351070, 0x40351094, "stsd builder jump"),
        (0x40659F74, 0x40659F9C, "playback label case index"),
        (0x429B2BE0, 0x429B2C08, "template-case jump table"),
        (0x42A32AA8, 0x42A32AD0, "playback-label case table"),
        (0x43D6A630, 0x43D6A648, "codec name table keys 4/5"),
        (0x429B4A00, 0x429B4BE8, "ProRes RAW HQ rate table (Z6III rows already in base)"),
        (0x401FF480, 0x401FFAD0, "baked tier cave"),
    ):
        rawq = {va + k for va, *_ in RAWQ_HOOKS for k in range(4)} if variant in ("H", "I", "J", "K", "L", "M") else set()
        for i in range(lo - BASE, hi - BASE):
            if image[i] != base_eg[i] and BASE + i not in rawq:
                raise ValueError(f"invariant changed: {why} {lo:#x}")
    for va in (0x40D21F24, 0x40D219D0, 0x40CF0E2C, 0x40CEC3F4, 0x4050301C, 0x4065A028):
        if cur(va, 4) != base_eg[va - BASE: va - BASE + 4]:
            raise ValueError(f"tier hook word changed {va:#x}")

    # ---- CRC + write --------------------------------------------------------------------------
    image[-2:] = binascii.crc_hqx(memoryview(image)[:-2], 0).to_bytes(2, "big")
    eg = bytes(image)
    if len(eg) != EG_SIZE or binascii.crc_hqx(eg, 0):
        raise ValueError("CRC failure")
    out_dir = HERE / f"variant-{variant}"
    out_dir.mkdir(exist_ok=True)
    out_eg = out_dir / f"zf-nraw-log3g10-prores-raw-{variant}.eg.bin"
    out_eg.write_bytes(eg)
    groups: dict[str, int] = {}
    for c in changes:
        groups[c["group"]] = groups.get(c["group"], 0) + 1
    receipt = {
        "schema": "zf-c301-nraw-log3g10-prores422-tiers-proresraw-eg/v1",
        "variant": variant,
        "baseline_eg": {"path": str(BASE_EG_PATH), "sha256": BASE_EG_SHA256},
        "candidate_eg": {"path": str(out_eg), "bytes": len(eg), "sha256": sha256(eg),
                         "crc16_xmodem_tail_hex": eg[-2:].hex()},
        "ui_cave": {"va": hex(UI_CAVE_VA), "bytes": len(ui_cave), "syms": {k: hex(v) for k, v in ui_syms.items()
                                                                           if not k.startswith("_")}},
        "text_pool": {"va": hex(TXT_POOL_VA), **pool_meta},
        "patch_count": len(changes),
        "patch_groups": groups,
        "patches": changes,
    }
    (out_dir / "build_eg.receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"variant": variant, "eg": receipt["candidate_eg"], "groups": groups,
                      "text_samples": pool_meta["samples"]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
