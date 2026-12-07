#!/usr/bin/env python3
"""
zf_vidhub_raw_og.py - Shared Cave Assembler, Preimage Verifier & C Header Generator
for the Nikon Zf C 3.01 Video/Log WLM Suite (`common/`).

Assembles and verifies:
  1. Slice 0A EL1 helpers (`zf_vidhub_el1.S` @ 0x4128EB80 inside ZfVidHub 0x4128C000..0x4128FFFF)
     -> emits `common/zf_vidhub_code.h`
  2. Slice 0B Shared RAW + 3:2 Open Gate pipeline (`zf_raw_og_common.S` @ 0x41290000..0x41293FFF)
     -> emits `common/zf_raw_og_payload.h` and `common/zf_raw_og_init.h`
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import capstone

from zf_raw_og_tables import RAW_REG_BLOBS, SLICE_B2_SITES, SLICE_D_PATCHES

BASE_VA = 0x40160000
DATA_LMA_BASE = 0x448D7000
DATA_VMA_BASE = 0x0A02808000
DATA_RO_GUARD_LO = 0x0A02BC6000

SUITE_CAVE_LO = 0x4128C000
SUITE_CAVE_HI = 0x412CC000

ZF_VIDHUB_VA = 0x4128C000
ZF_VH_CODE_VA = 0x4128EB80
ZF_VH_CODE_CAP = 1152

ZF_RAW_OG_VA = 0x41290000
ZF_RAW_OG_CAP = 0x4000

FP_REG_RE = re.compile(r"\b([vqdsb]\d{1,2}|h\d{1,2}|fpcr|fpsr)\b")
FP_MNEM_PREFIXES = ("fmov", "fadd", "fsub", "fmul", "fdiv", "fcmp", "fcvt", "scvtf", "ucvtf", "dup", "movi", "ins", "umov")


def data_vma_to_lma(vma: int) -> int:
    if not (DATA_VMA_BASE <= vma < DATA_RO_GUARD_LO):
        raise ValueError(f"RW .data VMA out of safe bounds: {vma:#x}")
    return DATA_LMA_BASE + (vma - DATA_VMA_BASE)


def enc_b(src_va: int, dst_va: int, link: bool = False) -> int:
    delta = dst_va - src_va
    if delta % 4 != 0 or not (-(1 << 27) <= delta < (1 << 27)):
        raise ValueError(f"branch out of range: {src_va:#x} -> {dst_va:#x}")
    return (0x94000000 if link else 0x14000000) | ((delta >> 2) & 0x03FFFFFF)


def enc_movz_x(rd: int, imm16: int) -> int:
    return 0xD2800000 | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_movk_x(rd: int, imm16: int, shift: int) -> int:
    return 0xF2800000 | (((shift >> 4) & 3) << 21) | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def enc_movz_w(rd: int, imm16: int) -> int:
    return 0x52800000 | ((imm16 & 0xFFFF) << 5) | (rd & 0x1F)


def assemble_and_link(asm_path: Path, link_va: int, entry_sym: str, defsyms: dict[str, int]) -> tuple[bytes, dict[str, int]]:
    env = dict(os.environ)
    as_bin = shutil.which("aarch64-linux-gnu-as", path=env.get("PATH"))
    ld_bin = shutil.which("aarch64-linux-gnu-ld", path=env.get("PATH"))
    objcopy_bin = shutil.which("aarch64-linux-gnu-objcopy", path=env.get("PATH"))
    nm_bin = shutil.which("aarch64-linux-gnu-nm", path=env.get("PATH"))
    if not all((as_bin, ld_bin, objcopy_bin, nm_bin)):
        raise RuntimeError("Missing aarch64-linux-gnu binutils tools on PATH")

    with tempfile.TemporaryDirectory(prefix="zf_suite_asm_") as td:
        tdp = Path(td)
        obj_p = tdp / "cave.o"
        elf_p = tdp / "cave.elf"
        bin_p = tdp / "cave.bin"

        subprocess.run([as_bin, "-march=armv8-a", "-o", str(obj_p), str(asm_path)], check=True, env=env)
        ld_cmd = [ld_bin, "-Ttext", f"0x{link_va:x}", "-e", entry_sym]
        for k, v in defsyms.items():
            ld_cmd += ["--defsym", f"{k}=0x{v:x}"]
        ld_cmd += ["-o", str(elf_p), str(obj_p)]
        subprocess.run(ld_cmd, check=True, env=env)
        subprocess.run([objcopy_bin, "-O", "binary", "-j", ".text", str(elf_p), str(bin_p)], check=True, env=env)

        syms: dict[str, int] = {}
        for line in subprocess.check_output([nm_bin, "-n", str(elf_p)], text=True, env=env).splitlines():
            parts = line.split()
            if len(parts) == 3:
                syms[parts[2]] = int(parts[0], 16)
        return bin_p.read_bytes(), syms


def verify_no_fp_simd(blob: bytes, base_va: int, code_end_va: int, label: str) -> int:
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    code_len = code_end_va - base_va
    if code_len <= 0 or code_len % 4 != 0 or code_len > len(blob):
        raise ValueError(f"{label}: invalid code_len={code_len}")
    insns = list(md.disasm(blob[:code_len], base_va))
    if len(insns) * 4 != code_len:
        decoded_end = insns[-1].address + 4 if insns else base_va
        bad_w = struct.unpack_from("<I", blob, decoded_end - base_va)[0]
        raise ValueError(f"{label}: Capstone stopped early at {decoded_end:#x} (word {bad_w:#010x})")
    for ins in insns:
        mn = ins.mnemonic.lower()
        ops = ins.op_str.lower()
        if mn.startswith(FP_MNEM_PREFIXES) or FP_REG_RE.search(ops):
            raise ValueError(f"{label}: BANNED FP/SIMD instruction at {ins.address:#x}: {ins.mnemonic} {ins.op_str}")
    return len(insns)


def find_rom_loader_pairs(eg: bytes, lo_va: int, hi_va: int, rom_va: int) -> list[tuple[int, int, int]]:
    hi, lo = (rom_va >> 16) & 0xFFFF, rom_va & 0xFFFF
    out: list[tuple[int, int, int]] = []
    for off in range(lo_va - BASE_VA, hi_va - BASE_VA, 4):
        w0 = struct.unpack_from("<I", eg, off)[0]
        if (w0 & 0xFFE00000) == 0xD2800000 and ((w0 >> 5) & 0xFFFF) == lo:
            rd = w0 & 0x1F
            for d in (4, 8, 12, 16, 20):
                w1 = struct.unpack_from("<I", eg, off + d)[0]
                if w1 == (0xF2A00000 | (hi << 5) | rd):
                    out.append((BASE_VA + off, BASE_VA + off + d, rd))
                    break
    return out


def eg_u32(eg: bytes, va: int) -> int:
    if not (0x40200000 <= va < 0x41647000):
        raise ValueError(f".text patch VA {va:#x} is outside DRAM .text [0x40200000, 0x41647000)!")
    return struct.unpack_from("<I", eg, va - BASE_VA)[0]


def eg_data_u64(eg: bytes, vma: int) -> int:
    lma = data_vma_to_lma(vma)
    return struct.unpack_from("<Q", eg, lma - BASE_VA)[0]


def eg_data_u32(eg: bytes, vma: int) -> int:
    lma = data_vma_to_lma(vma)
    return struct.unpack_from("<I", eg, lma - BASE_VA)[0]


def format_u32_array(name: str, data: bytes) -> str:
    pad = (-len(data)) % 4
    if pad:
        data = data + bytes(pad)
    words = struct.unpack(f"<{len(data)//4}I", data)
    lines = [f"static const uint32_t {name}[{len(words)}] = {{"]
    for i in range(0, len(words), 8):
        chunk = ", ".join(f"0x{w:08x}u" for w in words[i : i + 8])
        lines.append(f"    {chunk},")
    lines.append("};")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--eg", type=Path, required=True, help="Path to user-supplied decrypted Zf C 3.01 EG image")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent
    eg = args.eg.resolve(strict=True).read_bytes()
    if len(eg) < (0x44C95000 - BASE_VA):
        raise RuntimeError(f"Unexpected EG image length {len(eg)} bytes")

    cave_slice = eg[SUITE_CAVE_LO - BASE_VA : SUITE_CAVE_HI - BASE_VA]
    if any(cave_slice):
        raise RuntimeError("Master Cave window 0x4128C000..0x412CC000 is NOT all-zero in --eg!")

    # 1. Assemble & Verify Slice 0A EL1 Code (`zf_vidhub_el1.S` @ 0x4128EB80)
    vh_blob, vh_syms = assemble_and_link(
        here / "zf_vidhub_el1.S",
        ZF_VH_CODE_VA,
        "zf_vh_el1_clone_tables",
        {
            "EXT_PB_FIT_CONT": 0x40714EF8,
            "EXT_PB_PREV_CONT": 0x407E94BC,
        },
    )
    if len(vh_blob) > ZF_VH_CODE_CAP:
        raise RuntimeError(f"zf_vidhub_el1 overflow: {len(vh_blob)} > {ZF_VH_CODE_CAP}")
    vh_insns = verify_no_fp_simd(vh_blob, ZF_VH_CODE_VA, vh_syms["zf_vh_code_only_end"], "zf_vidhub_el1")

    vh_text_patches: list[tuple[int, int, int, str]] = []
    rom_repoints = [
        ("i_widgets",    0x43800528, ZF_VIDHUB_VA + 0x1C00, 27),
        ("fs_commit",    0x42A1D700, ZF_VIDHUB_VA + 0x1220, 3),
        ("menu_rows",    0x42A1DF70, ZF_VIDHUB_VA + 0x19A0, 2),
        ("fs_subtitles", 0x42A1D6D0, ZF_VIDHUB_VA + 0x1A90, 1),
        ("fs_def1",      0x42A1F990, ZF_VIDHUB_VA + 0x1AC0, 1),
        ("fs_def2",      0x42A1FA10, ZF_VIDHUB_VA + 0x1AE0, 1),
        ("fs_icon",      0x42A1FA30, ZF_VIDHUB_VA + 0x1B00, 1),
        ("imenu_counts", 0x42A04780, ZF_VIDHUB_VA + 0x1B20, 1),
        ("imenu_grey",   0x42A047D0, ZF_VIDHUB_VA + 0x1B40, 1),
        ("ptp_map",      0x43ECE9C0, ZF_VIDHUB_VA + 0x1BA0, 5),
    ]
    for name, old_va, new_va, exp_cnt in rom_repoints:
        pairs = find_rom_loader_pairs(eg, 0x40400000, 0x40900000, old_va)
        if len(pairs) != exp_cnt:
            raise RuntimeError(f"{name}: expected {exp_cnt} loader pairs, found {len(pairs)}")
        for idx, (va_lo, va_hi, rd) in enumerate(pairs):
            orig_lo, orig_hi = eg_u32(eg, va_lo), eg_u32(eg, va_hi)
            if orig_lo != enc_movz_x(rd, old_va & 0xFFFF) or orig_hi != enc_movk_x(rd, (old_va >> 16) & 0xFFFF, 16):
                raise RuntimeError(f"{name}[{idx}] preimage mismatch at {va_lo:#x}/{va_hi:#x}")
            vh_text_patches.append((va_lo, orig_lo, enc_movz_x(rd, new_va & 0xFFFF), f"{name}[{idx}] lo"))
            vh_text_patches.append((va_hi, orig_hi, enc_movk_x(rd, (new_va >> 16) & 0xFFFF, 16), f"{name}[{idx}] hi"))

    ptp_enum_va = ZF_VIDHUB_VA + 0x1B80
    for va, exp_w, new_w, note in [
        (0x40852064, 0xD2979708, enc_movz_x(8, ptp_enum_va & 0xFFFF), "ptp_enum x8 lo16"),
        (0x4085206C, 0xF2A05308, enc_movk_x(8, (ptp_enum_va >> 16) & 0xFFFF, 16), "ptp_enum x8 hi16"),
        (0x40852070, 0xF2C00148, enc_movk_x(8, 0, 32), "ptp_enum x8 clear lsl32"),
        (0x40714EF4, 0xA9BD5BF7, enc_b(0x40714EF4, vh_syms["zf_vh_pb_fit_entry"], False), "pb_fit prologue -> ZfVidHub"),
        (0x407E94B8, 0xD107C3FF, enc_b(0x407E94B8, vh_syms["zf_vh_pb_preview_entry"], False), "pb_preview prologue -> ZfVidHub"),
    ]:
        cur_w = eg_u32(eg, va)
        if cur_w != exp_w:
            raise RuntimeError(f"ZfVidHub preimage mismatch @ {va:#x} ({note}): got {cur_w:#010x}, expected {exp_w:#010x}")
        vh_text_patches.append((va, exp_w, new_w, note))

    ptp_count_sites = [0x40851F24, 0x40851F78, 0x40852034, 0x40852058, 0x40852100, 0x40852154]
    for va in ptp_count_sites:
        if eg_u32(eg, va) != 0x320007E1:
            raise RuntimeError(f"PTP count site {va:#x} preimage != 0x320007E1")
    if eg_u32(eg, 0x4085203C) != 0x320007F7:
        raise RuntimeError("PTP enum count site 0x4085203C preimage != 0x320007F7")

    vh_data_u64_patches = [
        (0x0A028C3780, 0x439E2968, ZF_VIDHUB_VA + 0x0100, "ft_rows .data ptr"),
        (0x0A028C37D0, 0x439E2D4C, ZF_VIDHUB_VA + 0x02C0, "tone_rows .data ptr"),
        (0x0A028C3820, 0x439E3074, ZF_VIDHUB_VA + 0x0460, "fs_rows .data ptr"),
    ]
    for vma, exp_q, _, note in vh_data_u64_patches:
        cur_q = eg_data_u64(eg, vma)
        if cur_q != exp_q:
            raise RuntimeError(f"ZfVidHub .data preimage mismatch @ {vma:#x} ({note}): got {cur_q:#x}, expected {exp_q:#x}")

    # 2. Assemble & Verify Slice 0B (`zf_raw_og_common.S` @ 0x41290000)
    rog_defsyms = {
        "EXT_DPOST":             0x40E9F354,
        "EXT_SEL_ORD":           0x4102FDB0,
        "EXT_AUX_CONT":          0x4102EA30,
        "EXT_RTOS_ALLOC":        0x40D31898,
        "EXT_RTOS_FREE":         0x40D318D8,
        "EXT_MEMCPY":            0x4123D580,
        "EXT_META_CONT":         0x4102EE68,
        "EXT_TIMING_ORD":        0x4102EC34,
        "EXT_TIMING_RAW":        0x4102EC8C,
        "EXT_JT1_RAW":           0x4102FAAC,
        "EXT_JT2_RAW":           0x4102FBD4,
        "EXT_GEOM_IDX_CONT":     0x4102FF84,
        "EXT_ACRDR_RET":         0x4103004C,
        "EXT_BRDR_RET":          0x41030090,
        "EXT_OMIT2_TBL":         0x410300C4,
        "EXT_OMIT4_OG":          0x4103027C,
        "EXT_OMIT4_NO":          0x41030270,
        "EXT_ICLS_NE":           0x40F439C0,
        "EXT_ICLS_EQ":           0x40F43754,
        "EXT_FWD_RET":           0x41020944,
        "EXT_INV_RET":           0x41021734,
        "EXT_DISP_FN":           0x4102C68C,
        "EXT_ZOOM_RET":          0x4038FC28,
        "EXT_PROP_GET":          0x403F6118,
        "EXT_AFA_RET":           0x40EF523C,
        "EXT_LIT1_RET":          0x40EF1528,
        "EXT_LIT2_RET":          0x40EF3E08,
        "EXT_CLS1_RET":          0x40EED604,
        "EXT_CLS2_AF_RET":       0x40EF9CA4,
        "EXT_GRID_FN":           0x40F07DA8,
        "EXT_UIREC_FAIL":        0x4071F9BC,
        "EXT_UIREC_OK":          0x4071F750,
        "EXT_REC_RET":           0x40D221F0,
        "EXT_HDRM_RET":          0x40D2621C,
        "EXT_TENC_SLOT9":        0x40712DCC,
        "EXT_TENC_3402":         0x40712D50,
        "EXT_TENC_NEXT":         0x40712DC8,
        "EXT_TENC_P1_CONT":      0x40CFD9C0,
        "EXT_TENC_P2_CONT":      0x40CFA6F4,
        "EXT_TENC_REV_HIT":      0x40D05A08,
        "EXT_TENC_REV_NEXT":     0x40D05A10,
        "EXT_TENC_STRIDE_MUL":   0x40CFDCC4,
        "EXT_REC_VAL_HIT":       0x406CDE90,
        "EXT_REC_VAL_RET":       0x406CDDDC,
        "EXT_RAW_PITCH_CONT":    0x407EA1C0,
        "EXT_CLS2_6K_EQ":        0x407ADD8C,
        "EXT_CLS2_6K_NE":        0x407ADE2C,
        "EXT_CLS2_4K_EQ":        0x407ADD48,
        "EXT_CLS2_4K_NE":        0x407ADE48,
        "EXT_NEV_CROP_CONT":     0x40D21EE0,
        "EXT_NRMT_ISO_CHK":      0x40C7937C,
        "EXT_NRMT_LOG_ERR":      0x40FD94B4,
        "EXT_NRMT_ISO_SCALE":    0x40C79398,
        "EXT_NCTG_W_RET":        0x406D1474,
        "EXT_NCTG_H_RET":        0x406D14F4,
        "EXT_NCTG_D21_RAW":      0x406D17B4,
        "EXT_NCTG_D21_UHD":      0x406D17E0,
        "EXT_NCTG_PROXY_UHD":    0x406D19E0,
        "EXT_NCTG_PROXY_RET":    0x406D1A14,
        "EXT_NCTG_CROP_STOCK":   0x406D2260,
        "EXT_SPS_WRITER":        0x40CF026C,
        "EXT_233E_S6":           0x406A9644,
        "EXT_233E_S2_STOCK":     0x406A95A0,
        "EXT_233E_S4_STOCK":     0x406A95E4,
        "EXT_233E_RET":          0x406A9858,
        "EXT_PB_LOOKUP":         0x407E3E24,
        "EXT_PB_RELEASE":        0x408696A0,
        "EXT_VH_STOCK_PB_FIT":   vh_syms["zf_vh_stock_pb_fit"],
        "EXT_PB_ALLOC":          0x410173B8,
        "EXT_PB_CLASS":          0x407A4F80,
        "EXT_PB_CLASS_T":        0x407A500C,
        "EXT_MFS_GET_EXT":       0x4087B970,
        "EXT_MFS_SIBLING":       0x4087B948,
        "EXT_MFS_EXISTS":        0x4086AE1C,
        "EXT_MOI_SET_PLAY":      0x406BAD70,
        "EXT_MOI_SET_PROXY":     0x406BB69C,
        "EXT_MOI_TAIL":          0x406BED04,
        "EXT_MFS_GET_PRIMARY":   0x4087BDF0,
        "EXT_MFS_INVAL_SUMMARY": 0x4087C334,
        "EXT_DEP_CHUNK_FN":      0x40FD9FC4,
        "EXT_PROP_SET_CONT":     0x410A2060,
        "EXT_SET_MULTI_BODY":    0x410A23A0,
    }
    rog_raw, rog_syms = assemble_and_link(here / "zf_raw_og_common.S", ZF_RAW_OG_VA, "zf_raw_og_el1_init", rog_defsyms)
    if len(rog_raw) > ZF_RAW_OG_CAP:
        raise RuntimeError(f"zf_raw_og_common overflow: {len(rog_raw)} > {ZF_RAW_OG_CAP}")

    rog_buf = bytearray(rog_raw)
    for sym_name, blob in RAW_REG_BLOBS.items():
        ln = len(blob)
        dst_off = rog_syms[sym_name] - ZF_RAW_OG_VA
        if bytes(rog_buf[dst_off : dst_off + ln]) != bytes(ln):
            raise RuntimeError(f"{sym_name} target slot in zf_raw_og_common is non-zero")
        rog_buf[dst_off : dst_off + ln] = blob

    zf_tail16 = eg[0x44C7D5A8 - BASE_VA : 0x44C7D5A8 - BASE_VA + 16]
    fx_t16 = bytes(rog_buf[rog_syms["raw_fx_aux_tail16"] - ZF_RAW_OG_VA : rog_syms["raw_fx_aux_tail16"] - ZF_RAW_OG_VA + 16])
    if fx_t16 != zf_tail16:
        raise RuntimeError("raw_fx_aux_tail16 != Zf native 0x44C7D5A8")

    dx_rec = bytearray(rog_buf[rog_syms["raw_jt3_dx_376"] - ZF_RAW_OG_VA : rog_syms["raw_jt3_dx_376"] - ZF_RAW_OG_VA + 376])
    if struct.unpack_from("<H", dx_rec, 0x22)[0] != 508:
        raise RuntimeError("raw_jt3_dx_376 +0x22 != 508")
    struct.pack_into("<H", dx_rec, 0x22, 272)
    p5_dx_off = rog_syms["p5_dx_pr_376"] - ZF_RAW_OG_VA
    rog_buf[p5_dx_off : p5_dx_off + 376] = dx_rec

    rog_insns = verify_no_fp_simd(bytes(rog_buf), ZF_RAW_OG_VA, rog_syms["zf_raw_og_code_only_end"], "zf_raw_og_common")
    static_end_off = rog_syms["p5_fx_pr_376"] - ZF_RAW_OG_VA
    rog_static_bytes = bytes(rog_buf[:static_end_off])

    # 3. Build & Verify ALL Shared RAW/OG .text & .data Patches Against Stock EG
    def add_t(va: int, new_w: int, note: str, exp_w: int | None = None) -> tuple[int, int, int, str]:
        cur = eg_u32(eg, va)
        if exp_w is not None and cur != exp_w:
            raise RuntimeError(f"RAW/OG preimage mismatch @ {va:#x} ({note}): got {cur:#010x}, expected {exp_w:#010x}")
        return (va, cur, new_w, note)

    rog_text_patches: list[tuple[int, int, int, str]] = []

    def T(va: int, new_w: int, note: str, exp_w: int | None = None) -> None:
        rog_text_patches.append(add_t(va, new_w, note, exp_w))

    def T_bytes(va: int, exp_hex: str, new_hex: str, note: str) -> None:
        eb, nb = bytes.fromhex(exp_hex), bytes.fromhex(new_hex)
        if len(eb) != len(nb) or len(eb) % 4 != 0:
            raise ValueError(note)
        for o in range(0, len(eb), 4):
            ew = struct.unpack_from("<I", eb, o)[0]
            nw = struct.unpack_from("<I", nb, o)[0]
            T(va + o, nw, f"{note} +{o}", ew)

    def T_repoint_pair(va_lo: int, va_hi: int, rd: int, old_va: int, new_va: int, note: str) -> None:
        T(va_lo, enc_movz_x(rd, new_va & 0xFFFF), f"{note} lo", enc_movz_x(rd, old_va & 0xFFFF))
        T(va_hi, enc_movk_x(rd, (new_va >> 16) & 0xFFFF, 16), f"{note} hi", enc_movk_x(rd, (old_va >> 16) & 0xFFFF, 16))

    T(0x40D6F1EC, 0x52800020, "enable native RAW capability predicate (mov w0,#1)", 0x2A1F03E0)
    T(0x40E9F220, enc_b(0x40E9F220, 0x40E9F294), "1F20 DX-lens rate deriver keeps 30/25/24p", 0x340003A8)
    T(0x40E9F3CC, 0x528000A8, "1F1E DX-lens size=3 (4K OG) fallback -> 5 (4.0K DX)", 0x321F03E8)
    T(0x40E9F4AC, enc_b(0x40E9F4AC, rog_syms["t5_c5"]), "1F1E ft=5 size=3 module-alive guard", 0x17FFFFAA)
    T(0x40E9F4B4, enc_b(0x40E9F4B4, rog_syms["t5_c6"]), "1F1E ft=6 size=2/3/6 module-alive & rate guard", 0x17FFFFA8)
    T(0x40E9F56C, 0x321E03E9, "1F24 area deriver maps size=2 (6K OG) -> area 4 (FX)", 0x32000BE9)

    T(0x4102EE64, enc_b(0x4102EE64, rog_syms["og_meta"]), "sensor 108-B metadata (FX/DX/4K OG/6K OG/6K 16:9)", 0xD101C3FF)
    T(0x4102EC30, enc_b(0x4102EC30, rog_syms["og_af_family"]), "sensor timing + OG AF family 0", 0x2A0003E8)
    T(0x4102EC18, enc_b(0x4102EC18, rog_syms["og_pair"]), "sensor companion mode pair (2:3 vs 1:1)", 0x0F000420)
    T(0x4102FDAC, enc_b(0x4102FDAC, rog_syms["og_select4"]), "sensor mode select 13/11 + og_kind latch", 0xB9436261)
    T(0x4102EA2C, enc_b(0x4102EA2C, rog_syms["aux_dispatch"]), "sensor 540-B aux dispatcher (ft=5/6 + 4K/6K OG)", 0xA9BF7BF3)
    T(0x4102EA08, enc_b(0x4102EA08, rog_syms["r_get0"]), "R_Fix2 ProRes RAW record table getter #0")
    T(0x41030B8C, enc_b(0x41030B8C, rog_syms["r_get1"]), "R_Fix2 ProRes RAW record table getter #1")
    T(0x4102FF80, enc_b(0x4102FF80, rog_syms["cave_geom_idx"]), "OMIT-1 geom_idx=2/3 for RAW codecs 3 & 4", 0xB9401E68)
    T(0x41030048, enc_b(0x41030048, rog_syms["og_ac_reader"]), "A/C sensor readout reader (3:2 OG)", 0x2940A80B)
    T(0x4103008C, enc_b(0x4103008C, rog_syms["og_b_reader"]), "B sensor readout reader (3:2 OG)", 0xD29BC688)
    T(0x410300B8, enc_b(0x410300B8, rog_syms["og_omit2"]), "OMIT-2 ISP input capture size", 0x39400008)
    T(0x410300F0, enc_b(0x410300F0, rog_syms["og_omit3"]), "OMIT-3 D980/TENC pre-crop coded size", 0x39400008)
    T(0x41030198, 0x5282F588, "OMIT-4b Tier-0 RAW width -> 6060", 0x52840988)
    T(0x4103019C, 0x5281AA49, "OMIT-4b Tier-0 RAW height -> 3410", 0x52824589)
    T(0x4103025C, 0x7100091F, "OMIT-4 FX RAW check geom_idx == 2", 0x7100111F)
    T(0x41030264, enc_b(0x41030264, rog_syms["og_omit4"]), "OMIT-4 active output dispatcher", 0xB9402008)
    T(0x41030268, 0xD503201F, "OMIT-4 nop #2", 0x7100111F)
    T(0x4103026C, 0xD503201F, "OMIT-4 nop #3", 0x54000381)
    T(0x41030270, 0x321A17E9, "OMIT-4 FX 16:9 width -> 4032", 0x5282F409)
    T(0x41030274, 0x52811B8A, "OMIT-4 FX 16:9 height -> 2268", 0x5281A94A)
    T(0x41030278, 0x5281B148, "OMIT-4 FX alt width -> 3466", 0x52828A08)
    T(0x410AA50C, enc_b(0x410AA50C, rog_syms["cave_dependent_entry"]), "512-entry dependent property chunking", 0x17FCBEAE)
    T(0x410A205C, enc_b(0x410A205C, rog_syms["cave_property_entry"]), "ft=5/6 stale-NVRAM single-prop sanitizer", 0xF81D0FF6)
    T(0x403F6148, enc_b(0x403F6148, rog_syms["cave_set_multi_entry"]), "ft=5/6 stale-NVRAM SET_MULTI sanitizer", 0x1432B096)

    for va, old_hex, new_hex in [
        (0x40338F6C, "0b0140b9", "cb768152"), (0x40339034, "080140b9", "c8768152"),
        (0x40339070, "0a0140b9", "ca768152"), (0x40339134, "0a0140b9", "ca768152"),
        (0x40339228, "080140b9", "c8768152"), (0x40339280, "080140b9", "c8768152"),
        (0x40339324, "0a0140b9", "ca768152"), (0x403393E8, "0a0140b9", "ca768152"),
    ]:
        T_bytes(va, old_hex, new_hex, "HW4-TATTR virtual tid attr clamp")

    T(0x4113423C, enc_b(0x4113423C, rog_syms["og_stype5"]), "class-5 sensor request type 9 vs 17 (OG)", 0x52800120)
    T(0x40F43750, enc_b(0x40F43750, rog_syms["og_icls"]), "equal-class RAW/OG LV re-plan trigger", 0x54001381)

    for pid, va, exp_w, sym, is_link in SLICE_D_PATCHES:
        T(va, enc_b(va, rog_syms[sym], is_link), f"Slice-D {pid} -> {sym}", exp_w)

    T(0x4071F6E8, enc_b(0x4071F6E8, rog_syms["og_r79"]), "FIX6-R79 UI record combination check", 0xB9401788)
    T(0x40D221EC, enc_b(0x40D221EC, rog_syms["og_rec_latch"]), "FIX4-REC2 og_kind latch before MOVIE_WORK=1", 0xB90002D3)
    T(0x40D1F744, enc_b(0x40D1F744, rog_syms["og_d06"], True), "FIX5-R1b OG card/time pre-check reason", 0x321203E1)
    T(0x40D26218, enc_b(0x40D26218, rog_syms["og_hdrm"]), "FIX2-F3 N-RAW headroom group 4->1", 0xB94062AA)
    T(0x40D2130C, 0x7100141F, "FIX2-F2a .NEV ring count cmp w0,#5", 0x7100101F)
    T(0x40D21310, 0x528015A8, "P-05c .NEV ring frame count #1 -> 174", 0x52800A88)
    T(0x40D21398, 0x7100141F, "FIX2-F2b .NEV ring count cmp w0,#5", 0x7100101F)
    T(0x40D2139C, 0x528015A8, "P-05c .NEV ring frame count #2 -> 174", 0x52800A88)

    T(0x406CDDBC, 0x7122FD3F, "P-01 recorder RAW height lower bound -> 2239", 0x7124453F)
    T(0x406CDDC4, 0x7123713F, "P-01 recorder FX RAW height -> 2268", 0x7124493F)
    T(0x406CDDCC, 0x5281A94A, "P-01 recorder Tier-0 16:9 height -> 3402", 0x5282448A)
    T(0x406CDDD8, enc_b(0x406CDDD8, rog_syms["og_rec_validate"]), "C-P07 recorder height validator (4032/2688/2240)", 0x712F613F)

    T(0x40712D28, 0x7123011F, "P-02 TENC mapper split @ 2240", 0x712F5D1F)
    T(0x40712D30, 0x7123711F, "P-02 TENC mapper 2268 -> slot 8", 0x712F611F)
    T(0x40712D44, 0x5281A949, "P-02 TENC mapper upper height -> 3402", 0x52824489)
    T(0x40712D4C, enc_b(0x40712D4C, rog_syms["og_tenc_slot_select"]), "C-TENCSEL 2688->slot9, 3402/4032->slot6", 0x540003E1)
    T(0x40712D78, 0x7123011F, "P-02 TENC mapper 2240 -> slot 7", 0x7124491F)
    T(0x40712D80, 0x32000BE8, "P-02 TENC mapper return slot 7", 0x321D03E8)
    T(0x40712D90, 0x321D03E8, "P-02 TENC mapper return slot 8", 0x32000BE8)

    T(0x40CFD9B8, 0xD282F58A, "TENC P1 slot 6 width -> 6060", 0xD284098A)
    T(0x40CFD9BC, enc_b(0x40CFD9BC, rog_syms["cave_tenc_p1_h6"]), "TENC P1 slot 6 height -> 4040(OG)/3410(16:9)", 0xD282458B)
    T(0x40CFD9C4, 0xF2A1F38A, "TENC P1 slot 7 DX width -> 3996", 0xF2A2A38A)
    T(0x40CFD9C8, 0xF2A1190B, "TENC P1 slot 7 DX height -> 2248", 0xF2A17C0B)
    T(0x40CFD9CC, 0xF2C1F90A, "TENC P1 slot 8 FX width -> 4040", 0xF2C2058A)
    T(0x40CFD9D0, 0xF2C11C8B, "TENC P1 slot 8 FX height -> 2276", 0xF2C1234B)
    T(0x40CFD9D8, 0xF2E1F90A, "TENC P1 slot 9 4K-OG width -> 4040", 0xF2E1E18A)
    T(0x40CFD9DC, 0xF2E1508B, "TENC P1 slot 9 4K-OG height -> 2692", 0xF2E10F0B)

    T(0x40CFA6C8, enc_b(0x40CFA6C8, rog_syms["cave_tenc_p2_s6"]), "TENC P2 slot 6 -> 6060 x (4040|3410)", 0x52824588)
    T(0x40CFA6D4, 0x52811908, "TENC P2 slot 7 DX height -> 2248", 0x52817C08)
    T(0x40CFA6D8, 0x5281F389, "TENC P2 slot 7 DX width -> 3996", 0x5282A389)
    T(0x40CFA6E0, 0x52811C88, "TENC P2 slot 8 FX height -> 2276", 0x52812348)
    T(0x40CFA6E4, 0x5281F909, "TENC P2 slot 8 FX width -> 4040", 0x52820589)
    T(0x40CFA6EC, 0x52815088, "TENC P2 slot 9 4K-OG height -> 2692", 0x52810F08)
    T(0x40CFA6F0, 0x5281F909, "TENC P2 slot 9 4K-OG width -> 4040", 0x5281E189)

    T(0x40D059F0, 0x5282F588, "TENC REV slot 6 width -> 6060", 0x52840988)
    T(0x40D059FC, enc_b(0x40D059FC, rog_syms["cave_tenc_rev_s6"]), "TENC REV slot 6 height 3410|4040", 0x52824588)
    T(0x40D05A10, 0x5281F388, "TENC REV slot 7 DX width -> 3996", 0x5282A388)
    T(0x40D05A1C, 0x7123203F, "TENC REV slot 7 DX height -> 2248", 0x712F803F)
    T(0x40D05A2C, 0x5281F908, "TENC REV slot 8 FX width -> 4040", 0x52820588)
    T(0x40D05A38, 0x7123903F, "TENC REV slot 8 FX height -> 2276", 0x7124683F)
    T(0x40D05A48, 0x712A103F, "TENC REV slot 9 4K-OG height -> 2692", 0x7121E03F)
    T(0x40D05A4C, 0x5281F908, "TENC REV slot 9 4K-OG width -> 4040", 0x5281E188)

    T(0x40CB4088, 0x5282F58A, "TENC HW slot 6 width -> 6060", 0x5284098A)
    T(0x40CB4090, enc_b(0x40CB4090, rog_syms["cave_tenc_hw_s6"]), "TENC HW slot 6 height 4040|3410 + br x11", 0x52824589)
    T(0x40CB4098, 0x52811909, "TENC HW slot 7 DX height -> 2248", 0x52817C09)
    T(0x40CB409C, 0x5281F38A, "TENC HW slot 7 DX width -> 3996", 0x5282A38A)
    T(0x40CB40B4, 0x52811C89, "TENC HW slot 8 FX height -> 2276", 0x52812349)
    T(0x40CB40B8, 0x5281F90A, "TENC HW slot 8 FX width -> 4040", 0x5282058A)
    T(0x40CB40C0, 0x52815089, "TENC HW slot 9 4K-OG height -> 2692", 0x52810F09)
    T(0x40CB40C4, 0x5281F90A, "TENC HW slot 9 4K-OG width -> 4040", 0x5281E18A)
    T(0x40CB3C60, 0x52A021E8, "TENC DX High ring -> 0x10F0000", 0x52900008)
    T(0x40CB3C64, 0xD503201F, "TENC DX High ring nop", 0x72A04148)
    T(0x40CB3C68, 0x52A01989, "TENC DX Normal ring -> 0xCC0000", 0x52A02F89)
    T(0x40CFDC90, enc_b(0x40CFDC90, rog_syms["cave_tenc_stride_lines"]), "TENC 12-bit packed stride & lines (slots 6..9)", 0xD286DE09)

    rjt_base = rog_syms["raw_og_tenc_ring_jts"]
    for k, (va_lo, va_hi) in enumerate([
        (0x40CB3B80, 0x40CB3B84),
        (0x40CB3BB0, 0x40CB3BB4),
        (0x40CB3AF4, 0x40CB3AF8),
        (0x40CB3BEC, 0x40CB3BF0),
        (0x40CB3C24, 0x40CB3C28),
        (0x40CB3B40, 0x40CB3B44),
    ]):
        T_repoint_pair(va_lo, va_hi, 9, 0x429A5870 + k * 0x30, rjt_base + k * 0x30, f"TENC ring JT[{k}]")

    T(0x407EA1B4, enc_b(0x407EA1B4, rog_syms["cave_raw_pitch"]), "P-07 Type-4 RAW 64-px pitch", 0x79407A6A)
    T(0x407EA7F8, 0x5282F409, "P-08a cls1 6K width -> 6048", 0x52840809)
    T(0x407EA808, 0x5281A94A, "P-08a cls1 6K 16:9 height -> 3402 (6K OG caught in cave_pb_class)", 0x5282448A)
    T(0x407EA81C, 0x5281F809, "P-08a cls1 FX RAW width -> 4032", 0x52820409)
    T(0x407EA82C, 0x7123711F, "P-08a cls1 FX RAW height -> 2268", 0x7124491F)
    T(0x407ADE10, 0x5282F409, "P-08b cls2 6K width -> 6048", 0x52840809)
    T(0x407ADE20, enc_b(0x407ADE20, rog_syms["og_cls2_6k"]), "P-08b cls2 6K height 3402|4032", 0x52824489)
    T(0x407ADE30, 0x5281F809, "P-08b cls2 FX RAW width -> 4032", 0x52820409)
    T(0x407ADE40, enc_b(0x407ADE40, rog_syms["og_cls2_4k"]), "P-08b cls2 4K height 2268|2688", 0x7124493F)
    T(0x407ADE4C, 0x7123013F, "P-08b cls2 DX RAW height -> 2240", 0x712F613F)
    T(0x407ADE50, 0x5281F209, "P-08b cls2 DX RAW width -> 3984", 0x5282A209)
    T(0x407ADD40, 0x71001D1F, "P-PB-03 PBAPM pb_res_classifier (w0|1)==7", 0x7100181F)

    T(0x40D21EC8, enc_b(0x40D21EC8, rog_syms["cave_nev_crop_margin"]), "P-10 .NEV crop margins", 0xD289C40A)
    T(0x406D14A4, enc_b(0x406D14A4, rog_syms["cave_nctg_w2"]), "NCTG W mode 2 (UHD 3840 vs N-RAW 6K OG 6048)", 0x32180FE8)
    T(0x406D14BC, 0x321A17E8, "NCTG W mode 3 -> 4032", 0x32170FE8)
    T(0x406D14C4, 0x321A17E8, "NCTG W mode 4 -> 4032", 0x52820408)
    T(0x406D14CC, 0x5281F208, "NCTG W mode 5 -> 3984", 0x5282A208)
    T(0x406D14D4, 0x5282F408, "NCTG W mode 6 -> 6048", 0x52840808)
    T(0x406D1524, enc_b(0x406D1524, rog_syms["cave_nctg_h2"]), "NCTG H mode 2 (UHD 2160 vs N-RAW 6K OG 4032)", 0x52810E08)
    T(0x406D153C, 0x52815088, "NCTG H mode 3 -> 2688", 0x52821C08)
    T(0x406D1544, 0x52811B88, "NCTG H mode 4 -> 2268", 0x52812248)
    T(0x406D154C, 0x52811808, "NCTG H mode 5 -> 2240", 0x52817B08)
    T(0x406D1554, 0x5281A948, "NCTG H mode 6 -> 3402", 0x52824488)
    T(0x406D19F4, 0x321A17E8, "NCTG proxy mode 4 W -> 4032", 0x52820408)
    T(0x406D19F8, 0x52811B89, "NCTG proxy mode 4 H -> 2268", 0x52812249)
    T(0x406D1A00, 0x5281F208, "NCTG proxy mode 5 W -> 3984", 0x5282A208)
    T(0x406D1A04, 0x52811809, "NCTG proxy mode 5 H -> 2240", 0x52817B09)
    T(0x406D1A0C, 0x5282F408, "NCTG proxy mode 6 W -> 6048", 0x52840808)
    T(0x406D1A10, 0x5281A949, "NCTG proxy mode 6 H -> 3402", 0x52824489)

    T_repoint_pair(0x406D17C8, 0x406D17CC, 9, 0x43E9E120, rog_syms["raw_og_nctg_desc21_jt"], "NCTG desc21 JT")
    T_repoint_pair(0x406D1840, 0x406D1844, 9, 0x43E9E160, rog_syms["raw_og_nctg_desc22_jt"], "NCTG desc22 JT")
    T_repoint_pair(0x406D19C8, 0x406D19CC, 10, 0x43E9E1A0, rog_syms["raw_og_nctg_proxy_jt"], "NCTG proxy JT")
    T_repoint_pair(0x406A9538, 0x406A953C, 10, 0x43E960E0, rog_syms["raw_og_233e_jt"], "0x233E deriver JT")

    T_repoint_pair(0x4106F30C, 0x4106F310, 8, 0x43EA7320, rog_syms["raw_og_nrmt_w_tbl"], "NRMT 0x01100100 W tbl")
    T_repoint_pair(0x4106F354, 0x4106F358, 8, 0x43EA7340, rog_syms["raw_og_nrmt_h_tbl"], "NRMT 0x01100101 H tbl")
    T_repoint_pair(0x4106FA24, 0x4106FA28, 9, 0x43EA7360, rog_syms["raw_og_nrmt_f_tbl"], "NRMT 0x01900008 float W tbl")
    T(0x4106FB70, enc_b(0x4106FB70, rog_syms["og_nrmt_crop"]), "NRMT 0x0190000b crop margins", 0x321F07E8)
    T(0x410707A8, enc_b(0x410707A8, rog_syms["og_0045"]), "MakerNote 0x0045 CropArea (XIP-free)", 0xD28EA009)
    T(0x4106FC00, enc_b(0x4106FC00, rog_syms["cave_nrmt_01900011"]), "NRMT 0x01900011 IMX410 white-clip", 0x3900003F)

    T(0x403510A4, enc_b(0x403510A4, rog_syms["og_proxy_sps"], True), "proxy SPS SAR 27:32 site A", 0x94267C72)
    T(0x403525B4, enc_b(0x403525B4, rog_syms["og_proxy_sps"], True), "proxy SPS SAR 27:32 site B", 0x9426772E)

    T_repoint_pair(0x408277B0, 0x408277B4, 21, 0x43ECBA90, rog_syms["raw_og_size_map1"], "movie size map #1")
    T(0x408277C8, enc_movz_w(1, 8), "movie size map #1 count -> 8", 0x32000BE1)
    T_repoint_pair(0x40850DE4, 0x40850DE8, 0, 0x43ECE9D8, rog_syms["raw_og_ptp_size_map2"], "PTP movie size map #2")
    T(0x40850DF4, enc_movz_w(1, 8), "PTP movie size map #2 count -> 8", 0x32000BE1)

    T(0x406CD470, 0x2A1F03E8, "P-PB-01 MovieMetadata::check_compat allow Zf .NEV #1", 0xB940A2A8)
    T(0x406CD474, enc_b(0x406CD474, 0x406CD4A0), "P-PB-01 MovieMetadata::check_compat allow Zf .NEV #2", 0x321C0108)
    T(0x406BE778, enc_b(0x406BE778, rog_syms["cave_movie_opt_proxy_guard"], True), "P-PB-02 companion .MP4 proxy guard", 0x94000163)
    T(0x40869C58, enc_b(0x40869C58, rog_syms["cave_partial_delete_fix"], True), "P-MFS-01 partial delete cache fix", 0x9100A281)

    b2_grp_map = {
        "class-tail": ("cave_pb_class", False),
        "carve":      ("cave_pb_carve", True),
        "cls":        ("cave_pb_cls",   True),
        "cls_t":      ("cave_pb_cls_t", True),
    }
    for va, exp_w, grp in SLICE_B2_SITES:
        sym_name, is_bl = b2_grp_map[grp]
        T(va, enc_b(va, rog_syms[sym_name], is_bl), f"Slice-B2 {grp} -> {sym_name}", exp_w)
    T(0x407ED368, 0x531F7B7B, "B2-DSLOT-a lsl w27,w27,#1", 0x5284001B)
    T(0x407ED370, 0xD503201F, "B2-DSLOT-b nop", 0x72A05D9B)

    for va in (0x407F2C70, 0x40824E84, 0x408254E0):
        T_bytes(va, "094096521f01096b", "09208b523f05486b", "MTP .NEV gate")
    T_bytes(0x40825788, "0a4096523f010a6b", "0a208b525f05496b", "MTP .NEV thumbnail gate")
    T_bytes(
        0x408260BC,
        "a80186520a3c0012493097525f01086b0b018652e8179f1a5f01096be9179f1a5f010b6b0801092ae9179f1a2001082ac0035fd6",
        "083c0012a90186521f01096b294096520411497a493097520411497a090186520411497ae0179f1ac0035fd61f2003d51f2003d5",
        "MTP .NEV duration/audio gate",
    )
    T_bytes(
        0x40826354,
        "a80186520a3c0012493097525f01086be8179f1a5f01096be9179f1a0001092ac0035fd6",
        "083c0012a90186521f01096b294096520411497a493097520411497ae0179f1ac0035fd6",
        "MTP .NEV codec/bitrate/fps gate",
    )
    T(0x405CF38C, 0x2A1F03E2, "unhide [Upload RAW video as] in FTP Options", 0x320003E2)
    T(0x405DBD44, 0x2A1F03E2, "unhide [Upload RAW video as] in PC Options", 0x320003E2)

    seen_vas: set[int] = set()
    for va, _, _, note in rog_text_patches:
        if va in seen_vas:
            raise RuntimeError(f"Duplicate .text patch VA {va:#x} ({note})!")
        seen_vas.add(va)

    def lma_to_vma(lma: int) -> int:
        vma = DATA_VMA_BASE + (lma - DATA_LMA_BASE)
        if not (DATA_VMA_BASE <= vma < DATA_RO_GUARD_LO):
            raise ValueError(f"LMA {lma:#x} -> VMA {vma:#x} out of RW .data!")
        return vma

    rog_data_u64_patches: list[tuple[int, int, int, str]] = [
        (lma_to_vma(0x44BBE2C8), 0, rog_syms["raw_backend_family3_484"], "BE_LV Family-3 timing table ptr"),
        (lma_to_vma(0x44A48C10), 0x406D2260, rog_syms["og_nctg_crop"], "NCTG crop descriptor fn -> og_nctg_crop"),
    ]
    for mode in (11, 13):
        rog_data_u64_patches += [
            (lma_to_vma(0x44C7CB18 + mode * 8), 0x4102FAE8, rog_syms["og_jt1"], f"JT1 mode {mode} -> og_jt1"),
            (lma_to_vma(0x44C7CBE0 + mode * 8), 0x4102FCB4, rog_syms["og_jt2"], f"JT2 mode {mode} -> og_jt2"),
            (lma_to_vma(0x44C7D230 + mode * 8), 0x41030DBC, rog_syms["p5_jt3"], f"JT3 mode {mode} -> p5_jt3"),
            (lma_to_vma(0x44C7D2F0 + mode * 8), 0x41030FCC, rog_syms["og_jt4"], f"JT4 mode {mode} -> og_jt4"),
        ]
    for vma, exp_q, _, note in rog_data_u64_patches:
        cur_q = eg_data_u64(eg, vma)
        if cur_q != exp_q:
            raise RuntimeError(f"RAW/OG .data u64 mismatch @ {vma:#x} ({note}): got {cur_q:#x}, expected {exp_q:#x}")

    rog_data_u32_patches: list[tuple[int, int, int, str]] = [
        (lma_to_vma(0x44BBE2F4), 0, 11, "BE_LV Family-3 timing record count (11)"),
        (lma_to_vma(0x44A5ACC4), 0, 0x00020C02, "movie file-type validation enum restore NEV 0x20C02"),
    ]
    for vma, exp_u, _, note in rog_data_u32_patches:
        cur_u = eg_data_u32(eg, vma)
        if cur_u != exp_u:
            raise RuntimeError(f"RAW/OG .data u32 mismatch @ {vma:#x} ({note}): got {cur_u:#x}, expected {exp_u:#x}")

    vh_hdr_lines = [
        "/* AUTO-GENERATED by zf_vidhub_raw_og.py — DO NOT EDIT BY HAND. */",
        "#ifndef ZF_VIDHUB_CODE_H",
        "#define ZF_VIDHUB_CODE_H",
        "",
        "#include <stdint.h>",
        "",
        f"#define ZF_VH_FN_CLONE_TABLES_VA  UINT64_C(0x{vh_syms['zf_vh_el1_clone_tables']:08x})",
        f"#define ZF_VH_FN_PB_FIT_VA        UINT64_C(0x{vh_syms['zf_vh_pb_fit_entry']:08x})",
        f"#define ZF_VH_FN_STOCK_PB_FIT_VA  UINT64_C(0x{vh_syms['zf_vh_stock_pb_fit']:08x})",
        f"#define ZF_VH_FN_PB_PREV_VA       UINT64_C(0x{vh_syms['zf_vh_pb_preview_entry']:08x})",
        f"#define ZF_VH_FN_STOCK_PB_PREV_VA UINT64_C(0x{vh_syms['zf_vh_stock_pb_preview']:08x})",
        "",
        format_u32_array("zf_vh_code_words", vh_blob),
        "",
        "typedef struct { uint32_t va; uint32_t orig_w; uint32_t new_w; } ZfVhTextPatch;",
        f"static const ZfVhTextPatch zf_vh_text_patches[{len(vh_text_patches)}] = {{",
    ]
    for va, orig_w, new_w, note in vh_text_patches:
        vh_hdr_lines.append(f"    {{ 0x{va:08x}u, 0x{orig_w:08x}u, 0x{new_w:08x}u }}, /* {note} */")
    vh_hdr_lines += [
        "};",
        "",
        "typedef struct { uint64_t vma; uint64_t orig_v; uint64_t new_v; } ZfVhDataPatch;",
        f"static const ZfVhDataPatch zf_vh_data_patches[{len(vh_data_u64_patches)}] = {{",
    ]
    for vma, orig_v, new_v, note in vh_data_u64_patches:
        vh_hdr_lines.append(f"    {{ UINT64_C(0x{vma:010x}), UINT64_C(0x{orig_v:08x}), UINT64_C(0x{new_v:08x}) }}, /* {note} */")
    vh_hdr_lines += [
        "};",
        "",
        f"static const uint32_t zf_vh_ptp_count_vas[{len(ptp_count_sites)}] = {{",
        "    " + ", ".join(f"0x{va:08x}u" for va in ptp_count_sites),
        "};",
        "#define ZF_VH_PTP_ENUM_COUNT_VA  0x4085203cu",
        "",
        "#endif /* ZF_VIDHUB_CODE_H */",
        "",
    ]
    (here / "zf_vidhub_code.h").write_text("\n".join(vh_hdr_lines), encoding="utf-8")

    rog_hdr_lines = [
        "/* AUTO-GENERATED by zf_vidhub_raw_og.py — DO NOT EDIT BY HAND. */",
        "#ifndef ZF_RAW_OG_PAYLOAD_H",
        "#define ZF_RAW_OG_PAYLOAD_H",
        "",
        "#include <stdint.h>",
        "",
        f"#define ZF_RAW_OG_FN_EL1_INIT_VA  UINT64_C(0x{rog_syms['zf_raw_og_el1_init']:08x})",
        f"#define ZF_RAW_OG_FN_OG_FILE_VA   UINT64_C(0x{rog_syms['og_file']:08x})",
        f"#define ZF_RAW_OG_STATIC_BYTES    {len(rog_static_bytes)}u",
        f"#define ZF_RAW_OG_TOTAL_BYTES     {len(rog_buf)}u",
        "",
        format_u32_array("zf_raw_og_words", rog_static_bytes),
        "",
        "typedef struct { uint32_t va; uint32_t orig_w; uint32_t new_w; } ZfRawOgTextPatch;",
        f"static const ZfRawOgTextPatch zf_raw_og_text_patches[{len(rog_text_patches)}] = {{",
    ]
    for va, orig_w, new_w, note in rog_text_patches:
        rog_hdr_lines.append(f"    {{ 0x{va:08x}u, 0x{orig_w:08x}u, 0x{new_w:08x}u }}, /* {note} */")
    rog_hdr_lines += [
        "};",
        "",
        "typedef struct { uint64_t vma; uint64_t orig_v; uint64_t new_v; } ZfRawOgDataU64Patch;",
        f"static const ZfRawOgDataU64Patch zf_raw_og_data_u64_patches[{len(rog_data_u64_patches)}] = {{",
    ]
    for vma, orig_v, new_v, note in rog_data_u64_patches:
        rog_hdr_lines.append(f"    {{ UINT64_C(0x{vma:010x}), UINT64_C(0x{orig_v:08x}), UINT64_C(0x{new_v:08x}) }}, /* {note} */")
    rog_hdr_lines += [
        "};",
        "",
        "typedef struct { uint64_t vma; uint32_t orig_v; uint32_t new_v; } ZfRawOgDataU32Patch;",
        f"static const ZfRawOgDataU32Patch zf_raw_og_data_u32_patches[{len(rog_data_u32_patches)}] = {{",
    ]
    for vma, orig_v, new_v, note in rog_data_u32_patches:
        rog_hdr_lines.append(f"    {{ UINT64_C(0x{vma:010x}), 0x{orig_v:08x}u, 0x{new_v:08x}u }}, /* {note} */")
    rog_hdr_lines += [
        "};",
        "",
        "#endif /* ZF_RAW_OG_PAYLOAD_H */",
        "",
    ]
    (here / "zf_raw_og_payload.h").write_text("\n".join(rog_hdr_lines), encoding="utf-8")

    print(json.dumps({
        "status": "OK",
        "zf_vidhub_el1": {
            "va": hex(ZF_VH_CODE_VA),
            "bytes": len(vh_blob),
            "cap_bytes": ZF_VH_CODE_CAP,
            "verified_insns": vh_insns,
            "text_patch_words": len(vh_text_patches),
            "data_u64_patches": len(vh_data_u64_patches),
        },
        "zf_raw_og_common": {
            "va": hex(ZF_RAW_OG_VA),
            "static_bytes": len(rog_static_bytes),
            "total_bytes": len(rog_buf),
            "cap_bytes": ZF_RAW_OG_CAP,
            "verified_insns": rog_insns,
            "text_patch_words": len(rog_text_patches),
            "data_u64_patches": len(rog_data_u64_patches),
            "data_u32_patches": len(rog_data_u32_patches),
        },
    }, indent=2))


if __name__ == "__main__":
    main()
