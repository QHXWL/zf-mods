"""merged/pr.py: the three ProRes (PR) builders as functions on tools/fwlib.py Image (MERGE-PLAN §5 G1-G3).

  apply_pr422(img, L)        G1  PR1 ProRes 422 HQ        <- tools/u4/build_zf_prores422.py        main() steps 1-5
  apply_tiers(img, L)        G2  PR2 baked tier cave+i-Menu <- tools/u4/build_zf_prores422_tiers.py  main() + sync
  apply_raw(img, L, syms)    G3  PR3 variant M            <- tools/u4/build_zf_prores_raw.py (variant M only)

Apply in that order on the base EG (sha c6f08a8e...). CRC and the final receipt belong to the orchestrator.
Layout: `L` is merged/layout.py's Layout. L = ORIG_PR (`standalone_pr`) is golden mode and reproduces PR M
(sha 4d43b809...0cd1) byte for byte: it also writes the sites the merge hands to G5 (text hook, aux hook, JT3 slots),
the S1-A text cave and the HQ tid 0x6015 pool, links PR's own P45 source and builds R as stubs + tables in XIP.
L = MERGED skips those (MERGE-PLAN §5 G1-G3), links merged/src/prores_raw_p45_cave.S at L.p45_va without hook/slot writes,
puts the R tables at L.r_tab_file_va (RO tail pad, getters live in the glue), and chains RAWQ text to L.txt_chain_va.
Module globals (HDR_CAVE_VA, P45_CAVE_VA, TXT_CHAIN, ...) are set from L at the start of every apply_*.
Work files go to tools/u4/_work. Donor images (Z6III 2.01, ZR 2.00) are read from build/analysis as in the originals.
"""
from __future__ import annotations

import binascii
import hashlib
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
U4 = ROOT / "tools" / "u4"
WORK = U4 / "_work"
PRM = ROOT / "inputs" / "prores-m"
for _p in (str(ROOT / "tools"), str(ROOT / "merged"), str(PRM), str(U4)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import fwlib  # noqa: E402
import generate_payload as gp  # noqa: E402  (frozen copy of Fenestra zf-prores generate_payload.py)
import layout as LAY  # noqa: E402
import s1_ops  # noqa: E402
from fwlib import PatchError, bl_target, enc_b, link, movz_movk  # noqa: E402

BASE = 0x40160000
Z63_PATH = Path("~/GitHub/zf-fw/build/analysis/z63_201/eg2010_0201i0.bi")
Z63_SHA_PREFIX = "236bbd874e0942fd"
ZR200_PATH = Path("~/GitHub/zf-fw/build/analysis/zr200/eg2210_0200i0.b")
ZR200_SHA_PREFIX = "3816aedfb282d43a"

# --- PR1 (ProRes 422 HQ) fixed addresses, never move ---
CAVE_CODE_VA, CAVE_CODE_CAP = 0x401FF400, 0x40200000
RO_ENUM_VA, RO_MAP_VA, RO_TXT_VA, RO_TXT_CAP = 0x42966600, 0x42966620, 0x42966680, 0x42968000
TXT_HOOK_VA = 0x40338EE8

# --- PR3 fixed addresses (PR M, pinned) ---
TXT_POOL_VA, TXT_POOL_CAP = 0x42966EA0, 0x42968000        # HQ tid 0x6015 pool (dead in the merged build)
UI_CAVE_VA = 0x401FFB00                                   # S1-A (64 B, dead when merged) + S1-C (316 B) at +0x40
NCTG27_CAVE_VA, NCTG27_CAVE_END = 0x401E9780, 0x401E9800
NCTG26_SER_SLOT, NCTG_SER_GENERIC = 0x44A48318, 0x406D3D88
TAG26_RAW_CAVE_VA, TAG26_HOOK_VA = 0x401E97E0, 0x406D164C
RAWQ_CAVE_VA, RAWQ_CAVE_END = 0x401FFE00, 0x40200000
RAWQ_RATE_VA, RAWQ_RATE_ROWS, RAWQ_RATE_K = 0x42968000, 20, (2, 3)
RAWQ_DATA_VA, RAWQ_TXT_TBL_VA, RAWQ_TXT_CAP = 0x42968200, 0x42968280, 0x42969000
RAWQ_HOOKS = (
    (0x40D21FCC, "e9031e32", "cave_rtype", "TYPE: encoder type 4 (RAW HQ) / 5 (RAW) from grade bit 2"),
    (0x40CF102C, "414385d2", "cave_rtpl", "TPL: stsd template aprh / aprn from grade bit 2"),
    (0x40503010, "a952368b", "cave_rshoot", "SHOOT: codec name key 5 -> 'ProRes RAW' when grade bit 2"),
    (0x40D21A90, "0a4089d2", "cave_rrate", "RATE: RAW rate row copy -> table scaled 2/3 when grade bit 2"),
    (0x40CEC398, "084d8e52", "cave_rparse", "PARSE: playback accepts aprn like aprh, stash bit 6 = aprn"),
    (0x4065A048, "4a1595d2", "cave_rplay", "PLAY: playback label 'ProRes RAW' for aprn files"),
)
RAWQ_RET = {"RET_TYPE": 0x40D21FD8, "RET_TPL": 0x40CF103C, "RET_SHOOT": 0x40503014, "RET_RATE": 0x40D21AA4,
            "RET_PARSE_OTHER": 0x40CEC3A8, "RET_PARSE_RAW": 0x40CEC418, "RET_PLAY": 0x4065A064}
R_GETTERS = ((0x4102EA08, 0x41030B8C), (0xA029754B0, 0xA02975DB0), (9, 8))   # hook sites, .data VMAs, filled rows
R_TABLES_SHA = "de226093f890d62c3e0f19d427d3bb5f39df82a0f7fcfb8b7728b6e86a140a92"                                       # sha256 of the two cloned tables (2 x 0x580), PR M 0x401EE560
R_BLOB_SHA = "411918aa35598508ede0256925e1e0200cba15292233d878aa66d563692d72ad"   # PR M stubs + tables (audit U5)

# module globals set from the layout (see _set_layout)
HDR_CAVE_VA = P45_CAVE_VA = TXT_CHAIN = 0
STANDALONE = False


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _set_layout(L) -> None:
    global HDR_CAVE_VA, P45_CAVE_VA, TXT_CHAIN, STANDALONE
    HDR_CAVE_VA, P45_CAVE_VA, TXT_CHAIN, STANDALONE = L.hdr_va, L.p45_va, L.txt_chain_va, L.standalone_pr


def _link(src, tag, va, ld_defs=None, sections=(".text",)):
    return link(src, va, ld_defs, None, list(sections), WORK, tag)


def _mov_w(rd: int, imm: int) -> bytes:
    return struct.pack("<I", 0x52800000 | (imm << 5) | rd)


def _patcher(img, group: str, amendable: bool = True):
    """patch(va, expected, new, desc, sub): plain patch, or amend when every byte already belongs to another group
    (the L group and the PTP counts re-write PR1 words; golden mode re-points the text hook)."""
    def patch(va: int, expected, new: bytes, desc: str, sub: str = "") -> None:
        off, n = va - img.base_va, len(new)
        pid = f"{sub}:{va:#x}" if sub else f"{va:#x}"
        if amendable and n and all(i in img.owner for i in range(off, off + n)):
            img.amend(group, pid, va, new, expected, desc)
        else:
            img.patch(group, pid, va, new, expected, desc)
    return patch


def _check_unchanged(img, pre: bytes, lo: int, hi: int, why: str, ok_pids=(), skip=frozenset()) -> None:
    """Bytes of [lo,hi) must equal `pre` (image at function entry), except bytes of patches whose VA is in ok_pids."""
    a, b = lo - BASE, hi - BASE
    if img.buf[a:b] == pre[a:b]:
        return
    for i in range(a, b):
        if img.buf[i] != pre[i] and BASE + i not in skip:
            owners = [p for g, p in img.owner.get(i, [])]
            if not any(p.split(":")[-1] in ok_pids for p in owners):
                raise PatchError(f"protected byte changed at {BASE + i:#x} ({why}) owners={owners}")


# ======================================================================================================== text pool
def get_lang_str(buf: bytes, offs_va: int, strs_va: int, lang: int, tid: int) -> bytes:
    op = struct.unpack_from("<Q", buf, offs_va - BASE + lang * 8)[0]
    sp = struct.unpack_from("<Q", buf, strs_va - BASE + lang * 8)[0]
    o0, o1 = struct.unpack_from("<II", buf, op - BASE + tid * 4)
    if o1 < o0:
        raise ValueError(f"invalid string bounds lang={lang} tid={tid:#x}")
    return buf[sp - BASE + o0: sp - BASE + o1]


def build_text_pool(z63: bytes, base_va: int, z63_tid: int) -> tuple[bytes, dict]:
    """29 x {u64 ptr, u32 len, u32 0} + UTF-16LE strings from Z6III tid `z63_tid` (0x0711 -> tid 0x6014, 0x07ED -> 0x6015)."""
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
    if base_va + len(pool) > RO_TXT_CAP:
        raise ValueError(f"text pool {base_va:#x} exceeds cap: {len(pool)}")
    return pool, {"bytes": len(pool), "samples": samples}


def _z63() -> bytes:
    z63 = Z63_PATH.read_bytes()
    if not sha256(z63).startswith(Z63_SHA_PREFIX):
        raise ValueError("Z6III EG mismatch")
    return z63


# ======================================================================================================== G1: PR1
def apply_pr422(img, L) -> dict:
    """G1: ProRes 422 HQ (file_type 4): text cave + pool, unhidden rows, labels, PTP 0xD0A0 enum, IMBS ring sizes."""
    _set_layout(L)
    pre = bytes(img.buf)
    P = _patcher(img, "PR1")
    z63 = _z63()

    bins, syms = _link(U4 / "prores422_cave.S", "prores422_cave", CAVE_CODE_VA, {"ext_log3g10_text": L.log3g10_text_va})
    cave_code = bins[".text"]
    if CAVE_CODE_VA + len(cave_code) > CAVE_CODE_CAP:
        raise ValueError(f"cave code exceeds CAVE_CODE_CAP: {len(cave_code)} bytes")
    P(CAVE_CODE_VA, bytes(len(cave_code)), cave_code, f"ProRes 422 HQ 29-lang text resolver cave ({len(cave_code)} B @ {CAVE_CODE_VA:#x})", "cave")
    txt_pool, _ = build_text_pool(z63, RO_TXT_VA, 0x0711)
    P(RO_TXT_VA, bytes(len(txt_pool)), txt_pool, f"ProRes 422 HQ 29-lang tid 0x6014 string pool ({len(txt_pool)} B @ {RO_TXT_VA:#x})", "pool")
    if L.standalone_pr:      # merged: the shared text resolver hook is G5's
        P(TXT_HOOK_VA, enc_b(TXT_HOOK_VA, L.log3g10_text_va), enc_b(TXT_HOOK_VA, syms["cave_prores_text"]),
          "29-lang UI text resolver hook (0x40338EE8): chain ProRes 0x6014 -> Log3G10 0x401E9800", "hook")

    # unhide Video file type row 0x3034 + safe SD frame-size/rate rows (UHD 30/25/24p, FHD 60/50p)
    mov_w2_1, mov_w2_wzr = bytes.fromhex("e2030032"), bytes.fromhex("e2031f2a")
    P(0x40576AA0, mov_w2_1, mov_w2_wzr, "Unhide Video file type row 0x3034 (ProRes 422 HQ 10-bit MOV)", "rows")
    for va, desc in ((0x405761F0, "Unhide ProRes 422 HQ UHD 30p (row 0x2F7D)"), (0x4057620C, "Unhide ProRes 422 HQ UHD 25p (row 0x2F7E)"),
                     (0x40576228, "Unhide ProRes 422 HQ UHD 24p (row 0x2F7F)"), (0x4057627C, "Unhide ProRes 422 HQ FHD 60p (row 0x2F82)"),
                     (0x40576298, "Unhide ProRes 422 HQ FHD 50p (row 0x2F83)")):
        P(va, mov_w2_1, mov_w2_wzr, desc, "rows")
    U = lambda v: struct.pack("<I", v)
    P(0x42A1F998, U(0x2F7B), U(0x2F7D), "ProRes frame-size page default row (0x42A1F998): 0x2F7B (UHD 60p) -> 0x2F7D (UHD 30p)", "rows")
    P(0x42A1FA1C, U(0x2F7B), U(0x2F7D), "ProRes file-type switch reset row (0x42A1FA1C): 0x2F7B (UHD 60p) -> 0x2F7D (UHD 30p)", "rows")
    # label & help ids
    for va, old, new, desc in (
        (0x439E29EC, 0x0404, 0x6014, "Row 0x3034 label tid (0x439E29EC): 0x0404 (Disable) -> 0x6014 (ProRes 422 HQ 10-bit MOV)"),
        (0x439E29F0, 0x0404, 0x6007, "Row 0x3034 help tid (0x439E29F0): 0x0404 -> 0x6007"),
        (0x42A1D6D4, 0x0404, 0x6014, "Frame-size page ft=4 subtitle tid (0x42A1D6D4): 0x0404 -> 0x6014"),
        (0x439E2E00, 0x0404, 0x6008, "Row 0x2F76 (ProRes SDR) help tid (0x439E2E00): 0x0404 -> 0x6008"),
        (0x439E2E2C, 0x0404, 0x6008, "Row 0x2F77 (ProRes N-Log/Log3G10) help tid (0x439E2E2C): 0x0404 -> 0x6008")):
        P(va, U(old), U(new), desc, "label")

    # PTP 0xD0A0: relocate binding map + validation enum (4 -> 5 entries)
    new_enum = struct.pack("<5I", 0x801, 0x10800, 0x10A00, 0x20C02, 0x100A00)
    P(RO_ENUM_VA, bytes(len(new_enum)), new_enum, f"PTP 0xD0A0 relocated 5-entry enum @ {RO_ENUM_VA:#x} (adds 0x00100A00)", "ptp")
    new_map = struct.pack("<10I", 0x801, 1, 0x10800, 2, 0x10A00, 3, 0x20C02, 6, 0x100A00, 4)
    P(RO_MAP_VA, bytes(len(new_map)), new_map, f"PTP 0xD0A0 relocated 5-entry binding map @ {RO_MAP_VA:#x} (adds 0x00100A00 -> 4)", "ptp")
    for va in (0x40851F14, 0x40851F68, 0x408520F0, 0x40852164):
        P(va, movz_movk(0, 0x43ECE9C0), movz_movk(0, RO_MAP_VA), f"Repoint PTP map loader x0 ({va:#x} -> {RO_MAP_VA:#x})", "ptp")
    P(0x40852020, movz_movk(22, 0x43ECE9C0), movz_movk(22, RO_MAP_VA), f"Repoint PTP map loader x22 (0x40852020 -> {RO_MAP_VA:#x})", "ptp")
    P(0x40852064, movz_movk(8, 0xBCB8)[:4], movz_movk(8, RO_ENUM_VA)[:4], f"Repoint PTP enum x8 lo16 (0x40852064 -> {RO_ENUM_VA:#x})", "ptp")
    P(0x4085206C, movz_movk(8, 0xA0298BCB8, 3)[4:], movz_movk(8, RO_ENUM_VA, 3)[4:], f"Repoint PTP enum x8 hi (0x4085206C -> {RO_ENUM_VA:#x})", "ptp")
    for va in (0x40851F24, 0x40851F78, 0x40852034, 0x40852058, 0x40852100, 0x40852154):
        P(va, bytes.fromhex("e1031e32"), _mov_w(1, 5), f"PTP 0xD0A0 binding count 4 -> 5 ({va:#x})", "ptp")
    P(0x4085203C, bytes.fromhex("f7031e32"), _mov_w(23, 5), "PTP 0xD0A0 GetDevicePropDesc enum count 4 -> 5 (0x4085203C)", "ptp")

    # IMBS Mode 2 UHD ring resize (180 -> 140 frames)
    P(0x40728EAC, _mov_w(9, 0x61), _mov_w(9, 0x3D), "UHD IMBS Plan 0x4C (254 MiB) ring frames: 97 -> 61 (260.9 MB <= 254 MiB)", "ring")
    P(0x40728EDC, _mov_w(9, 0x13), _mov_w(9, 0x0F), "UHD IMBS Plan 0x4E (68 MiB) ring frames: 19 -> 15 (64.2 MB <= 68 MiB)", "ring")
    P(0x40D21588, _mov_w(9, 0xB4), _mov_w(9, 0x8C), "ProResRecordService UHD ring count: 180 -> 140 (64 + 61 + 15)", "ring")

    for name, lo, hi in (("link81", 0x401A0000, 0x401E7798), ("nraw_code", 0x401E8000, 0x401E91B0),
                         ("log3g10_code", 0x401E9800, 0x401EA828), ("nraw_png", 0x401EB000, 0x401EDE14),
                         ("log3g10_png", 0x401EE000, 0x401EE536), ("nraw_txt", 0x401F0000, 0x401FA32D),
                         ("log3g10_txt", 0x401FA340, 0x401FF3FA), ("wlm_dram_caves", 0x41267000, 0x4127E000)):
        _check_unchanged(img, pre, lo, hi, name)
    return syms


# ======================================================================================================== G2: PR2
PRORES_KEEP_SLOTS = (2, 3, 4, 7, 8)     # stock ft=4 slots of the 5 SD-safe modes (UHD 30/25/24p, FHD 60/50p)
PRORES_STOCK_SLOTS = 9


def _u32s(*vals: int) -> bytes:
    return struct.pack(f"<{len(vals)}I", *vals)


def _load_header_constants(txt: str) -> dict:
    import re
    cave_va = int(re.search(r"ZF_PRORES_BAKED_CAVE_VA\s+UINT64_C\((0x[0-9a-fA-F]+)\)", txt).group(1), 16)
    vas_t = txt.split("zf_prores_hook_vas[")[1].split("};")[0]
    vas = [int(x, 16) for x in re.findall(r"UINT64_C\((0x[0-9a-fA-F]+)\)", vas_t)]
    origs = [int(x, 16) for x in re.findall(r"UINT32_C\((0x[0-9a-fA-F]+)\)", txt.split("zf_prores_hook_orig[")[1].split("};")[0])]
    baked = [int(x, 16) for x in re.findall(r"UINT32_C\((0x[0-9a-fA-F]+)\)", txt.split("zf_prores_hook_baked[")[1].split("};")[0])]
    names = re.findall(r"/\*\s*(PRORES_[A-Z]+)\s*\*/", vas_t)
    return {"cave_va": cave_va, "vas": vas, "origs": origs, "baked": baked, "names": names}


def apply_prores_imenu_sync(img, P) -> None:
    """ft=4 frame size/rate: align i-Menu tile + popup, command-dial cycler and DISP Info Display with the 5 rows of the
    Video Recording Menu. N-RAW (ft=6) tables are not touched."""
    keep, n9, n5 = PRORES_KEEP_SLOTS, PRORES_STOCK_SLOTS, len(PRORES_KEEP_SLOTS)
    for va, rd, role in ((0x404EEFB4, 1, "command-dial cycler 0x404EEE7C"), (0x404EF238, 8, "dial sync 0x404EF1A0"),
                         (0x404E77F8, 8, "value lookup 0x404E7750"), (0x404EB898, 8, "value lookup 0x404EB7EC"),
                         (0x404E4C54, 1, "i-Menu tile badge map 0x404E4C00"), (0x40465934, 9, "Info Display (DISP) 0x40465884")):
        P(va, _mov_w(rd, n9), _mov_w(rd, n5), f"ft=4 {role}: mov w{rd}, #9 -> #5", "A")
    P(0x42A0478C, _u32s(n9), _u32s(n5), "ft=4 cycler modulus 9 -> 5", "B1")
    P(0x43802070, _u32s(n9), _u32s(n5), "ft=4 widget 0xAD step count 9 -> 5", "B1")
    stock_modes = [(2, 4, 0x1C), (2, 5, 0x1E), (2, 6, 0x20), (2, 7, 0x22), (2, 8, 0x24), (1, 2, 0x2A), (1, 3, 0x2C), (1, 4, 0x2E), (1, 5, 0x30)]
    before = b"".join(_u32s(s, r, 0, 0, i, ic) for i, (s, r, ic) in enumerate(stock_modes))
    after = b"".join(_u32s(stock_modes[k][0], stock_modes[k][1], 0, 0, i, stock_modes[k][2]) for i, k in enumerate(keep)) + bytes(24 * (n9 - n5))
    P(0x42A0796C, before, after, "ft=4 mode table: keep UHD 30/25/24p + FHD 60/50p, sequential idx", "B2")
    before = b"".join(_u32s(i, stock_modes[i][2]) for i in range(n9))
    after = b"".join(_u32s(i, stock_modes[k][2]) for i, k in enumerate(keep)) + bytes(8 * (n9 - n5))
    P(0x42A07F04, before, after, "ft=4 tile badge map -> 5 entries", "B3")
    P(0x4495BBC8, _u32s(n9), _u32s(n5), "ft=4 Monitor popup banner count 9 -> 5", "B4")
    P(0x44977DC0, _u32s(n9), _u32s(n5), "ft=4 EVF popup banner count 9 -> 5", "B4")
    stock_tids = [0x632, 0x633, 0x536, 0x537, 0x538, 0x539, 0x53A, 0x53B, 0x53C]
    before = b"".join(_u32s(i, 2, t, 0, 0, 0) for i, t in enumerate(stock_tids))
    after = b"".join(_u32s(i, 2, stock_tids[k], 0, 0, 0) for i, k in enumerate(keep)) + bytes(24 * (n9 - n5))
    P(0x4495BC00, before, after, "ft=4 popup banner rows -> 0x536/537/538/53B/53C", "B4")
    stock_icons = [0xAC6, 0xAC4, 0x769, 0x765, 0x761, 0x806, 0x80A, 0x587, 0x583]
    before = b"".join(_u32s(i, 1, t, 0, 0, 0) for i, t in enumerate(stock_icons))
    after = b"".join(_u32s(i, 1, stock_icons[k], 0, 0, 0) for i, k in enumerate(keep)) + bytes(24 * (n9 - n5))
    P(0x449248E8, before, after, "ft=4 popup tile icon list -> 5 icons", "B5")
    for base, wid0, scr in ((0x4495BCD8, 0x46C4, "Monitor"), (0x44977DF8, 0x47B9, "EVF")):
        for i in range(n5):
            P(base + i * 56 + 0x10, _u32s(n9), _u32s(n5), f"ft=4 {scr} tile wid {wid0 + i:#06x} state count 9 -> 5", "B6")
    for lo, scr in ((0x44931740, "Monitor"), (0x4493E870, "EVF")):
        va = lo + 16 * n5
        cur = img.cur(va, 16 * (n9 - n5))
        if any(cur[k * 16 + 8: k * 16 + 16] != _u32s(1, 0) for k in range(n9 - n5)):
            raise ValueError(f"{scr} group slot preimage unexpected at {va:#x}")
        P(va, cur, bytes(len(cur)), f"ft=4 {scr} group slots [5..8] zeroed", "B7")
    P(0x44982970, _u32s(n9), _u32s(n5), "ft=4 Monitor popup screen 0x0628 tile count 9 -> 5", "B8")
    P(0x44983F50, _u32s(0x01180000 | n9), _u32s(0x01180000 | n5), "ft=4 EVF popup screen 0x066E tile count 9 -> 5", "B8")
    for lo, wid0, scr in ((0x4380EA78, 0x46C4, "Monitor"), (0x4383D1D4, 0x47B9, "EVF")):
        va = lo + 44 * n5
        cur = img.cur(va, 44 * (n9 - n5))
        for k in range(n9 - n5):
            if struct.unpack_from("<I", cur, k * 44 + 24)[0] != wid0 + n5 + k:
                raise ValueError(f"{scr} tile record {n5 + k} wid mismatch")
        P(va, cur, bytes(len(cur)), f"ft=4 {scr} popup tile records [5..8] zeroed", "B8")
    P(0x449876E4, struct.pack("<9H", *stock_icons), struct.pack("<5H", *[stock_icons[k] for k in keep]) + bytes(2 * (n9 - n5)),
      "ft=4 DISP icons -> 5", "B9")
    P(0x449876F8, _u32s(*stock_tids), _u32s(*[stock_tids[k] for k in keep]) + bytes(4 * (n9 - n5)), "ft=4 DISP labels -> 5", "B9")


def apply_tiers(img, L) -> None:
    """G2: baked 1,616-B tier cave @ 0x401FF480 (built by gp on the image after G1), 6 single-word hooks, ft=4 i-Menu sync.
    All addresses pinned (zf-prores.wlm reads them)."""
    _set_layout(L)
    pre = bytes(img.buf)
    P = _patcher(img, "PR2")
    cave_bytes, _offs = gp.build_cave(pre, gp.BAKED_CAVE_VA)
    hooks = gp.build_hooks(_offs, gp.BAKED_CAVE_VA)
    hdr = _load_header_constants((U4 / "zf_prores_payload.h").read_text(encoding="utf-8"))
    if hdr["cave_va"] != gp.BAKED_CAVE_VA:
        raise ValueError("Baked cave VA mismatch")
    if [w for _, _, _, w in hooks] != hdr["baked"]:
        raise ValueError("Baked hook encodings differ from zf_prores_payload.h")
    cave_off, avail = gp.BAKED_CAVE_VA - BASE, 0x40200000 - gp.BAKED_CAVE_VA
    if len(cave_bytes) > avail or any(pre[cave_off: cave_off + avail]):
        raise ValueError(f"RX cave 0x{gp.BAKED_CAVE_VA:08X}..0x40200000 unavailable!")
    P(gp.BAKED_CAVE_VA, bytes(len(cave_bytes)), cave_bytes, f"Bake ProRes 422/LT/Proxy RX cave ({len(cave_bytes)} B @ 0x{gp.BAKED_CAVE_VA:08x})", "cave")
    for name, va, orig_w, baked_w in zip(hdr["names"], hdr["vas"], hdr["origs"], hdr["baked"]):
        P(va, struct.pack("<I", orig_w), struct.pack("<I", baked_w), f"Bake {name} hook -> 0x{gp.BAKED_CAVE_VA:08x}", "hook")
    apply_prores_imenu_sync(img, P)
    for name, lo, hi in (("link81", 0x401A0000, 0x401E7798), ("nraw_code", 0x401E8000, 0x401E91B0),
                         ("log3g10_code", 0x401E9800, 0x401EA828), ("nraw_png", 0x401EB000, 0x401EDE14),
                         ("log3g10_png", 0x401EE000, 0x401EE536), ("nraw_txt", 0x401F0000, 0x401FA32D),
                         ("log3g10_txt", 0x401FA340, 0x401FF3FA), ("prores422_cave", 0x401FF400, 0x401FF480),
                         ("prores422_rodata", 0x42966600, 0x42968000), ("wlm_dram_caves", 0x41267000, 0x4127E000)):
        _check_unchanged(img, pre, lo, hi, name)


# ======================================================================================================== G3: PR3 (M)
def dvma(vma: int) -> int:
    """.data VMA -> EG VA (file_off = 0x4777000 + VMA - 0xA02808000)."""
    return BASE + 0x4777000 + (vma - 0xA02808000)


def log3g10(x: float) -> float:
    a, b, c = 0.224282, 155.975327, 0.01
    x += c
    return x * 15.1927 if x < 0 else a * math.log10(x * b + 1.0)


def log_colour_patches(cur, patch) -> None:
    """Group LOG: N-Log-slot colour tables replaced by Log3G10 computed for the Zf (audit build/zf-log3g10-audit-20261204)."""
    zr = ZR200_PATH.read_bytes()
    if not sha256(zr).startswith(ZR200_SHA_PREFIX):
        raise ValueError("ZR 2.00 EG mismatch")
    knot = struct.unpack_from("<229H", zr, 0x0517C9BC)
    if knot[:9] != tuple(range(9)) or knot[-1] != 65535:
        raise ValueError("ZR 2.00 knot grid mismatch")
    s_knot = 0.00045
    x_clip = math.exp((1023 - 619) / 150)
    cap = math.floor(32 * 1023 * log3g10(x_clip) + 0.5)
    lane = [min(cap, math.floor(32 * 1023 * log3g10(s_knot * k) + 0.5)) for k in knot]
    lane_b = struct.pack("<229H", *lane)
    nlg_b = struct.pack("<229H", *[(u + 4) // 8 for u in lane])
    if (cap, binascii.crc32(lane_b), binascii.crc32(nlg_b)) != (24693, 0xC9009D75, 0x17DB5F31):
        raise ValueError("computed Log3G10 lane/NLG differ from the audited values")
    # Dual-base (video-logfix-r1): on the corrected dc312aff Log base the
    # calibrated slots are already live (byte-identical to the targets
    # below), so those sub-patches are skipped instead of failing their
    # stock/ZR preimage checks.  On the legacy 328cf259 base every patch
    # here fires exactly as before.
    rgb_va = dvma(0xA029BFCC4)
    zr_lane = cur(rgb_va, 458)
    if cur(rgb_va, 1374) == lane_b * 3:
        pass
    elif binascii.crc32(zr_lane) != 0x9DAB9911 or cur(rgb_va, 1374) != zr_lane * 3:
        raise ValueError("RGB_LUT1 preimage is not the ZR 2.00 Log3G10 table")
    else:
        patch(rgb_va, zr_lane * 3, lane_b * 3,
          "LOG RGB_LUT1 (VMA 0xA029BFCC4, 3x229 u16): ZR table (grey knot 282.84) -> Log3G10 anchored on the Zf "
          "N-Log lane: min(24693, floor(32*1023*Log3G10(0.00045*knot)+0.5)); grey 0.18 -> code 341", "LOG")
    nlg_va = dvma(0xA029C1100)
    if cur(nlg_va, 458) == nlg_b:
        pass
    elif binascii.crc32(cur(nlg_va, 458)) != 0xEEC1DD82:
        raise ValueError("NLG preimage is not the stock N-Log row")
    else:
        patch(nlg_va, cur(nlg_va, 458), nlg_b,
              "LOG NLG row 1 (VMA 0xA029C1100, 229 u16): N-Log companion -> (Log3G10 lane+4)//8 (stock pairing rule)", "LOG")
    m1_va = dvma(0xA029BF722)
    m1_new = struct.pack("<9h", 811, 399, -186, -7, 1168, -137, 48, 165, 811)
    if cur(m1_va, 18) != m1_new:
        patch(m1_va, struct.pack("<9h", 831, 398, -187, -15, 1196, -139, 43, 185, 814), m1_new,
              "LOG M1 row 2 (VMA 0xA029BF722, Q10): Z8-fit (rows 1042) -> RWG<-XYZ * Nikon IMX410-class cam->XYZ "
              "(ProRes RAW table 0x429B4DF0 = Z5II), rows 1024", "LOG")
    va_old = (b"\x01\x01" + struct.pack("<9h", 1679, -627, -28, -122, 1481, -335, -41, -352, 1417) + b"\x01\0\0\0"
              + b"\x01\x01" + struct.pack("<9h", 1757, -664, -70, -151, 1545, -369, -104, -583, 1711) + b"\x01\0\0\0")
    zr_m3 = zr[0x04F6BC98: 0x04F6BC98 + 24]
    if zr_m3 != zr[0x04F6BCB0: 0x04F6BCB0 + 24] or struct.unpack_from("<9h", zr_m3, 2) != (1637, -486, -127, -109, 1455, -322, -73, -404, 1501):
        raise ValueError("ZR 2.00 View Assist mode-3 matrix mismatch")
    if cur(dvma(0xA02810BE0), len(va_old)) != zr_m3 * 2:
        patch(dvma(0xA02810BE0), va_old, zr_m3 * 2,
              "LOG View Assist N-Log-slot matrix sub0+sub1 (VMA 0xA02810BE0): computed -> ZR 2.00 mode-3 verbatim", "LOG")


def prores_raw_z8_parity(cur, patch) -> None:
    """Group Z8: encoder knot table (decoded black 4032 -> 0x100) and GainFactor parity word."""
    B, D = 4032, (0, 512, 1024, 2048, 4096, 8192, 16384, 32768)
    P = 65536 * (B - 256) / (65536 - 256)
    a = 65536 / (65536 - P)
    knots = tuple(round(P + d / a) for d in D)
    if knots != (3791, 4273, 4756, 5720, 7650, 11509, 19227, 34663):
        raise ValueError("knot computation changed")
    if cur(0x40CB5A04, 8) != bytes.fromhex("08748bd24853a8f2"):
        raise ValueError("knot table reference moved")
    patch(0x429A5BA0, struct.pack("<8H", *D), struct.pack("<8H", *knots),
          "Z8 ProRes RAW encoder knots (regs 0x478..0x494): default ptwos -> affine map, decoded black 4032 -> 0x100", "Z8")
    patch(0x40D23E30, bytes.fromhex("e1000054"), bytes.fromhex("81000054"),
          "Z8 GainFactor: tone not 0/2 -> 1.62 (b.ne 0x40D23E4C -> 0x40D23E40), as Z8 0x411874B8 row 0", "Z8")


def prores_raw_tail_and_header(cur, patch) -> None:
    """Groups HDR (H1: default prrf curve per frame header, cave at HDR_CAVE_VA) and TAIL (H3: Z8 stop parity)."""
    hook = 0x40D24E50
    if cur(hook, 4) != bytes.fromhex("0a3c4139"):
        raise ValueError("H1 hook site moved")
    body = bytes.fromhex(
        "4900a0d2" "8900c0f2" "0901e0f2" "0a0280d2" "0a04a0f2" "0a08c0f2" "0a10e0f2"
        "092805a9" "09000191" "297e0bd5" "9f3f03d5" "0a3c4139")
    cave = body + enc_b(HDR_CAVE_VA + len(body), hook + 4)
    asm = [f"{m} {o}" for _, m, o in fwlib.disasm(HDR_CAVE_VA, cave)]
    want = ["mov x9, #0x20000", "movk x9, #4, lsl #32", "movk x9, #8, lsl #48", "mov x10, #0x10",
            "movk x10, #0x20, lsl #16", "movk x10, #0x40, lsl #32", "movk x10, #0x80, lsl #48",
            "stp x9, x10, [x0, #0x50]", "add x9, x0, #0x40", "dc civac, x9", "dsb sy",
            "ldrb w10, [x0, #0x4f]", "b #0x40d24e54"]
    if asm != want:
        raise ValueError(f"H1 cave disasm mismatch: {asm}")
    patch(HDR_CAVE_VA, bytes(len(cave)), cave,
          "H1 cave: restore default prrf curve in each ProRes RAW frame header (frame+0x50..0x5F), dc civac, return", "HDR")
    patch(hook, bytes.fromhex("0a3c4139"), enc_b(hook, HDR_CAVE_VA),
          "H1 hook: PRRS per-frame builder (codec 1 only) -> header-curve cave", "HDR")
    old = bytes.fromhex("086293d2" "0866a0f2" "4801c0f2" "0800e0f2" "090140b9" "69000035" "e9031f32" "090100b9")
    new = bytes.fromhex("28030691" "090140b9" "69000035" "49008052" "090100b9" "298f40b9" "3f090071" "61000054")
    if cur(0x40D2588C, 8) != bytes.fromhex("e0031f2ab9fafd97"):
        raise ValueError("H3 handler tail moved")
    asm = [f"{m} {o}" for _, m, o in fwlib.disasm(0x40D2586C, new)]
    if asm != ["add x8, x25, #0x180", "ldr w9, [x8]", "cbnz w9, #0x40d25880", "mov w9, #2", "str w9, [x8]",
               "ldr w9, [x25, #0x8c]", "cmp w9, #2", "b.ne #0x40d25894"]:
        raise ValueError(f"H3 disasm mismatch: {asm}")
    patch(0x40D2586C, old, new,
          "H3 Z8 stop parity: PRRS bit-11 (buffer full/write error) marks stream failed only for N-RAW (Z8 0x40D22388)", "TAIL")


def colr_restore_stock(cur, patch) -> None:
    """Group COLR: the five Log3G10 drop-in colr hooks back to stock (Log3G10 labelled as stock N-Log)."""
    for va, cur_b, stock_b, what in (
        (0x40D0BD80, "e476d317", "0acf40b9", "colour index (ldr w10,[x24,#0xcc])"),
        (0x403539F0, "d457fa17", "e83340b9", "stsd colr selector A (ldr w8,[sp,#0x30])"),
        (0x40353A34, "cf57fa17", "e93740b9", "stsd colr selector B (ldr w9,[sp,#0x34])"),
        (0x4034ED08, "266bfa17", "00010034", "nclc builder (cbz w0,0x4034ED28)"),
        (0x4034ED54, "1f6bfa17", "00010034", "nclx builder (cbz w0,0x4034ED74)"),
    ):
        if cur(va, 4) == bytes.fromhex(stock_b):
            continue  # dc312aff base: already stock (no old-log colr hooks)
        patch(va, bytes.fromhex(cur_b), bytes.fromhex(stock_b), f"COLR restore stock {what}: Log3G10 labelled as stock N-Log", "COLR")


def nctg_tag27(cur, patch) -> None:
    """Group NCTG27: tag 0x27 (ZR 2.00 parity) right after tag 0x26 via a serializer cave."""
    out, syms = _link(PRM / "nctg27_cave.S", "nctg27", NCTG27_CAVE_VA, {"ext_nctg_ser_generic": NCTG_SER_GENERIC})
    blob = out[".text"]
    if syms["cave_nctg27_ser"] != NCTG27_CAVE_VA or NCTG27_CAVE_VA + len(blob) > NCTG27_CAVE_END:
        raise ValueError("NCTG 0x27 cave placement")
    for off in range(0, len(blob), 4):
        t = bl_target(struct.unpack_from("<I", blob, off)[0], NCTG27_CAVE_VA + off)
        if t is not None and t != NCTG_SER_GENERIC:
            raise ValueError("NCTG 0x27 cave bl target")
    patch(NCTG27_CAVE_VA, bytes(len(blob)), blob,
          f"NCTG 0x27 cave ({len(blob)} B): emit 0x26 (stock), then 0x27 = 2/3/1 for 0x26 = 3/4/else", "NCTG27")
    patch(NCTG26_SER_SLOT, struct.pack("<Q", NCTG_SER_GENERIC), struct.pack("<Q", NCTG27_CAVE_VA),
          "NCTG desc 0x26 +0x20 serializer -> cave_nctg27_ser (0x27 follows 0x26, ZR order)", "NCTG27")


def nctg_tag26_raw(cur, patch) -> None:
    """Group TAG26RAW (v2): tag 0x26 = 2 for 12-bit RAW files (0x25 == 12); 4 kept for H.265 / 422 / proxy."""
    out, _ = _link(PRM / "nctg26_raw_cave_v2.S", "tag26raw2", TAG26_RAW_CAVE_VA, {"RET_TAG26": TAG26_HOOK_VA + 4})
    blob = out[".text"]
    if TAG26_RAW_CAVE_VA + len(blob) > NCTG27_CAVE_END:
        raise ValueError("tag 0x26 RAW cave too large")
    if cur(TAG26_HOOK_VA - 0x28, 4) != bytes.fromhex("083080b9") or cur(TAG26_HOOK_VA + 4, 8) != bytes.fromhex("28b000b9c0035fd6"):
        raise ValueError("0x26 writer not as expected")
    patch(TAG26_RAW_CAVE_VA, bytes(len(blob)), blob,
          f"NCTG 0x26 RAW cave ({len(blob)} B): 0x25 == 12 (12-bit RAW: ProRes RAW, N-RAW; not the 8-bit proxy) and 4 -> 2 (stock N-Log class)",
          "TAG26RAW")
    patch(TAG26_HOOK_VA, bytes.fromhex("e0030032"), enc_b(TAG26_HOOK_VA, TAG26_RAW_CAVE_VA),
          "0x26 writer: b cave_tag26_raw (displaced mov w0,#1)", "TAG26RAW")


def link_rawq(L):
    """Keep the pinned Variant M cave as a compatibility reference."""
    rets = dict(RAWQ_RET)
    rets["TXT_CHAIN"] = L.txt_chain_va
    defs = dict(rets)
    defs["RAW_TXT_TBL"] = RAWQ_TXT_TBL_VA
    out, syms = _link(PRM / "prores_raw_quality_cave_v3.S", "rawq3", {".text": RAWQ_CAVE_VA, ".rq_data": RAWQ_DATA_VA}, defs,
                      (".text", ".rq_data"))
    return out, syms, rets


def link_native_rawq(L):
    rets = dict(RAWQ_RET)
    rets["TXT_CHAIN"] = L.txt_chain_va
    defs = dict(rets)
    defs["RAW_TXT_TBL"] = RAWQ_TXT_TBL_VA
    src = ROOT / "merged" / "src" / "prores_raw_quality_native.S"
    out, syms = _link(src, "rawq_native", {".text": 0x408D5000, ".rq_data": RAWQ_DATA_VA}, defs,
                      (".text", ".rq_data"))
    return out, syms, rets


def raw_quality_switch(L, linked, cur, patch, pool_read) -> dict:
    """Group RAWQ: cave, data, 29-lang menu text (derived from the HQ pool, which `pool_read` serves), rate table, 6 hooks."""
    out, syms, rets = linked
    cave, data = out[".text"], out[".rq_data"]
    if RAWQ_CAVE_VA + len(cave) > RAWQ_CAVE_END:
        raise ValueError("RAW quality cave too large")
    tpl_off = syms["aprn_tpl"] - RAWQ_DATA_VA
    tpl, stock_tpl = data[tpl_off: tpl_off + 0x56], cur(0x429B2A1A, 0x56)
    diff = [i for i in range(0x56) if tpl[i] != stock_tpl[i]]
    if syms["aprn_end"] - syms["aprn_tpl"] != 0x56 or diff != [7, 0x32, 0x43, 0x44, 0x45] or \
            stock_tpl[4:8] != b"aprh" or stock_tpl[0x33:0x46] != b"Apple ProRes RAW HQ":
        raise ValueError(f"aprn template diff unexpected: {diff}")
    code_end = syms["code_end"] - RAWQ_CAVE_VA
    targets = set()
    for va, m, o in fwlib.disasm(RAWQ_CAVE_VA, cave[:code_end]):
        if m in ("b", "bl", "b.eq", "b.ne", "tbz", "tbnz", "cbz", "cbnz"):
            t = int(o.split("#")[-1], 16)
            if not RAWQ_CAVE_VA <= t < RAWQ_CAVE_VA + code_end:
                targets.add(t)
        if m == "bl":
            raise ValueError("unexpected call in RAW quality cave")
    if targets != set(rets.values()):
        raise ValueError(f"RAW quality cave exits {sorted(map(hex, targets))}")
    if syms["cave_rtext"] != L.cave_rtext_va:
        raise ValueError(f"cave_rtext {syms['cave_rtext']:#x} != layout {L.cave_rtext_va:#x}")
    site = LAY.RAWQ_TXT_CHAIN_SITE
    if cave[site - RAWQ_CAVE_VA: site - RAWQ_CAVE_VA + 4] != enc_b(site, L.txt_chain_va):
        raise ValueError(f"RAWQ text chain word at {site:#x} is not b {L.txt_chain_va:#x}")

    native_out, native_syms, native_rets = link_native_rawq(L)
    native_cave = native_out[".text"]
    if native_out[".rq_data"] != data or len(native_cave) > 0x200:
        raise ValueError("native RAW quality cave/data layout mismatch")
    if native_syms["cave_rtext"] != 0x408D5150:
        raise ValueError("native RAW text entry moved from the slot-36 default")
    native_targets = set()
    for va, m, o in fwlib.disasm(0x408D5000, native_cave):
        if m in ("b", "bl", "b.eq", "b.ne", "tbz", "tbnz", "cbz", "cbnz"):
            t = int(o.split("#")[-1], 16)
            if not 0x408D5000 <= t < 0x408D5000 + len(native_cave):
                native_targets.add(t)
        if m == "bl":
            raise ValueError("unexpected call in native RAW quality cave")
    if native_targets != set(native_rets.values()):
        raise ValueError(f"native RAW quality cave exits {sorted(map(hex, native_targets))}")

    patch(RAWQ_CAVE_VA, bytes(len(cave)), cave,
          f"pinned Variant M compatibility cave ({len(cave)} B)", "RAWQ")
    patch(0x408D5000, bytes(len(native_cave)), native_cave,
          f"native switchable RAW quality cave ({len(native_cave)} B): HQ/Standard type, template, name, rate, playback and text",
          "RAWQ-NATIVE")
    patch(RAWQ_DATA_VA, bytes(len(data)), data, "RAWQ data: codec record {5,'ProRes RAW'} + aprn template", "RAWQ")
    recs, strs = bytearray(), bytearray()
    old_u, new_u = "ProRes RAW HQ".encode("utf-16le"), "ProRes RAW".encode("utf-16le")
    for lang in range(29):
        ptr, ln, z = struct.unpack("<QII", pool_read(TXT_POOL_VA + 16 * lang, 16))
        s16 = pool_read(ptr, ln)
        if not s16.startswith(old_u) or z != 0:
            raise ValueError(f"tid 0x6015 lang {lang} does not start with 'ProRes RAW HQ'")
        r16 = new_u + s16[len(old_u):]
        recs += struct.pack("<QII", RAWQ_TXT_TBL_VA + 29 * 16 + len(strs), len(r16), 0)
        strs += r16 + b"\0\0"
    txt = bytes(recs + strs)
    if RAWQ_TXT_TBL_VA + len(txt) > RAWQ_TXT_CAP or RAWQ_DATA_VA + len(data) > RAWQ_TXT_TBL_VA:
        raise ValueError("RAWQ text/data overflow")
    patch(RAWQ_TXT_TBL_VA, bytes(len(txt)), txt, f"RAWQ menu text: tid 0x6015 'ProRes RAW 12-bit (MOV)' 29-lang table ({len(txt)} B)", "RAWQ")
    tbl = bytearray(cur(0x429B4A00, 24 * RAWQ_RATE_ROWS))
    for r in range(RAWQ_RATE_ROWS):
        bps = struct.unpack_from("<Q", tbl, 24 * r + 0x10)[0]
        if bps:
            struct.pack_into("<Q", tbl, 24 * r + 0x10, round(bps * RAWQ_RATE_K[0] / RAWQ_RATE_K[1] / 1e6) * 1000000)
    patch(RAWQ_RATE_VA, bytes(len(tbl)), bytes(tbl), "RAWQ rate table: copy of 0x429B4A00 rows 0..19, bps x 2/3 (ProRes RAW estimate/metadata)", "RAWQ")
    for va, word, sym, why in RAWQ_HOOKS:
        patch(va, bytes.fromhex(word), enc_b(va, native_syms[sym]), "native RAWQ hook " + why, "RAWQ-NATIVE")
    return native_syms


def apply_raw(img, L, syms: dict | None = None) -> dict:
    """G3: ProRes RAW HQ (ft=5) + fixed Log3G10 set, variant M. `syms` (optional) may override the externs OG_AUX, EXT_AUX_Z52,
    EXT_JT3_NEXT of the merged P45 cave (default: layout); it receives the linked symbols (aux_dispatch, p4_aux_wrap, p5_jt3,
    cave_rtext, ft5_*, ...) and is returned."""
    _set_layout(L)
    syms = {} if syms is None else syms
    pre = bytes(img.buf)
    cur = img.cur
    patch = _patcher(img, "PR3")
    z63 = _z63()
    # ---- link the sources ------------------------------------------------------------------------------------------
    ui, ui_syms = _link(PRM / "prores_raw_ui_cave.S", "ui", UI_CAVE_VA,
                        {"GET": 0x403F6118, "SET": 0x403F611C, "NRAW_PROP": 0x401E85A0, "NRAW_SM": 0x401E8660, "PRORES_TX": 0x401FF400})
    ui_cave = ui[".text"]
    s1_cave = next(n for g, va, n, w, e in s1_ops.P if va == UI_CAVE_VA) + next(n for g, va, n, w, e in s1_ops.P if va == UI_CAVE_VA + 0x40)
    san_lo, san_hi = 0x40, ui_syms["ft5_prop_entry"] - UI_CAVE_VA
    if (len(ui_cave) != len(s1_cave) or ui_cave[:san_lo] != s1_cave[:san_lo] or ui_cave[san_hi:] != s1_cave[san_hi:]
            or ui_syms["ft5_prop_entry"] != 0x401FFBB0 or ui_syms["ft5_sm_entry"] != 0x401FFC00 or ui_syms["ft5_sanitize"] != 0x401FFB40):
        raise ValueError("prores_raw_ui_cave.S differs from the S1 cave outside ft5_sanitize")
    ip, _ = _link(PRM / "prores_raw_inplace.S", "ip",
                  {".p1": 0x401E81E0, ".p2": 0x401E83C0, ".s3p1": 0x40D21F60, ".s3p2": 0x40D21EFC}, None, (".p1", ".p2", ".s3p1", ".s3p2"))
    rawq_pool, _ = build_text_pool(z63, TXT_POOL_VA, 0x07ED)      # HQ tid 0x6015 pool: RAWQ text source

    def pool_read(va: int, n: int) -> bytes:
        o = va - TXT_POOL_VA
        if o < 0 or o + n > len(rawq_pool):
            raise PatchError(f"pool_read {va:#x}+{n} outside the HQ pool")
        return rawq_pool[o: o + n]

    rawq = link_rawq(L)                       # its cave_rtext is the S1 text hook target (standalone)
    rawq_syms = rawq[1]

    # ---- Group S1: menu, labels, settings sanitizer, i-Menu 10->6, PTP -----------------------------------------------
    for g, va, new, why, exp in s1_ops.P:
        if va == UI_CAVE_VA and not L.standalone_pr:
            continue                                  # S1-A text cave: dead behind cave_rtext -> TXT_CHAIN
        if va == UI_CAVE_VA + 0x40:
            new = ui_cave[0x40:]
            why += " [ft5_sanitize: size and rate fixed independently, audit U1 #7]"
        if va == TXT_HOOK_VA:
            if not L.standalone_pr:
                continue                              # shared text resolver hook is G5's
            if new != enc_b(va, UI_CAVE_VA):
                raise ValueError("S1 text hook changed")
            new = enc_b(va, rawq_syms["cave_rtext"])
            why += " [via cave_rtext (ProRes RAW menu text), then b 0x401FFB00]"
        patch(va, exp, new, why, "S1-" + g)
    if L.standalone_pr:
        patch(TXT_POOL_VA, bytes(len(rawq_pool)), rawq_pool,
              f"tid 0x6015 'ProRes RAW HQ 12-bit (MOV)' 29-lang pool from Z6III tid 0x07ED ({len(rawq_pool)} B)", "S1-A")

    # ---- Group S2: sensor path ---------------------------------------------------------------------------------------
    if cur(0x401E8A50, 8) != struct.pack("<Q", 0x4102FDB0) or cur(0x401E8AA0, 8) != struct.pack("<Q", 0x4102FF84):
        raise ValueError("N-RAW cave literal pool words differ")
    patch(0x401E81E0, bytes.fromhex(
        "616243b9687243b91f190071c101005428781f121f11007101010054683240391f010071a00180526801805200"
        "00881af37bc1a8c0035fd660008052f37bc1a8c0035fd66841005800011fd61f2003d5"), ip[".p1"],
          "S2-P1 cave_sensor_select_entry: ft in {5,6} -> sensor modes 13/11 (was ft==6), as Z6III 0x4105E708", "S2")
    patch(0x401E83C0, bytes.fromhex(
        "681e40b9692a40b93f110071a10000541f110071a00000541f150071c000005409360058"
        "20011fd640008052f37bc1a8c0035fd660008052f37bc1a8c0035fd6"), ip[".p2"],
          "S2-P2 cave_geom_idx_entry: raw codec in {3,4} -> geom 2/3 (was codec==4), as Z6III 0x4105E9F4", "S2")

    # ---- Group S3: ProRes RAW start block + ring ---------------------------------------------------------------------
    patch(0x40D21F60, bytes.fromhex("0bc489d26b53a8f20b00c0f20b00e0f24d7d0011ea7240b9ec0308aa6b0140f9"), ip[".s3p1"],
          "S3-P1 codec-1 crop margins: FX 4040x2276 -> {4,4,4,4}, else {6,4,6,4} (Z6III 0x41189690)", "S3")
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

    # ---- Group L: ProRes 422 frame-size rows must not leak into every file type ---------------------------------------
    for va_w2, row in ((0x405761F0, 0x2F7D), (0x4057620C, 0x2F7E), (0x40576228, 0x2F7F), (0x4057627C, 0x2F82), (0x40576298, 0x2F83)):
        blva = va_w2 + 8
        w = struct.unpack("<I", cur(blva, 4))[0]
        if bl_target(w, blva) != 0x403BAE00:
            raise ValueError(f"{blva:#x} is not bl 0x403BAE00")
        patch(va_w2, bytes.fromhex("e2031f2a"), bytes.fromhex("e2030032"), f"ProRes 422 frame-size row {row:#06x}: restore stock mov w2,#1", "L")
        patch(blva, struct.pack("<I", w), bytes.fromhex("1f2003d5"),
              f"ProRes 422 frame-size row {row:#06x}: nop explicit set_row_hidden (ft loop shows it for ft=4 only)", "L")

    # ---- Group B: Z6III-parity sensor records (P4 aux wrap, P5 JT3 records) ---------------------------------------------
    if L.standalone_pr:
        p45, p45_syms = _link(PRM / "prores_raw_p45_cave.S", "p45", P45_CAVE_VA)
    else:
        defs = {"OG_AUX": syms.get("OG_AUX", LAY.OG_AUX_VA), "EXT_AUX_Z52": syms.get("EXT_AUX_Z52", LAY.Z52_AUX_VA),
                "EXT_JT3_NEXT": syms.get("EXT_JT3_NEXT", LAY.OG_JT3_VA)}
        p45, p45_syms = _link(ROOT / "merged" / "src" / "prores_raw_p45_cave.S", "p45", P45_CAVE_VA, defs)
    blob = bytearray(p45[".text"])
    fx_src = cur(0x44A45D78, 376)             # .data FX JT3 record (VMA 0x0A02976D78)
    dx_src = cur(0x401E8DA0, 376)             # z52_jt3_dx_376
    for sym, src in (("p5_fx_pr_376", fx_src), ("p5_dx_pr_376", dx_src)):
        if struct.unpack_from("<H", src, 0x22)[0] != 508:
            raise ValueError("JT3 record +0x22 != 508")
        off = p45_syms[sym] - P45_CAVE_VA
        rec = bytearray(src)
        struct.pack_into("<H", rec, 0x22, 272)
        blob[off: off + 376] = rec
    if L.standalone_pr:
        if P45_CAVE_VA + len(blob) > NCTG27_CAVE_VA:
            raise ValueError("P4/P5 cave too large")
    elif len(blob) != L.p45_size or P45_CAVE_VA + len(blob) > L.icon_va:
        raise ValueError(f"P45 blob {len(blob)} B at {P45_CAVE_VA:#x} does not fit the layout")
    patch(P45_CAVE_VA, bytes(len(blob)), bytes(blob), f"S2-P4/P5 cave ({len(blob)} B): aux +8/+0x1F6=64 and JT3 +0x22=272 when ft=5", "B")
    if L.standalone_pr:                        # merged: hook 0x4102EA2C and the JT3 slots are G5's
        patch(0x4102EA2C, enc_b(0x4102EA2C, 0x401E8230), enc_b(0x4102EA2C, p45_syms["p4_aux_wrap"]),
              "S2-P4 hook: b cave_sensor_aux_entry -> b p4_aux_wrap", "B")
        for va in LAY.JT3_SLOTS:
            patch(va, struct.pack("<Q", 0x401E8360), struct.pack("<Q", p45_syms["p5_jt3"]), "S2-P5 JT3 slot (mode 11/13) -> p5_jt3", "B")

    # ---- Group R: ProRes RAW record-table getters (audit U5), Z6III-parity cloned tables (+2 = 16) -------------------------
    tables = []
    for vma, nrows in zip(R_GETTERS[1], R_GETTERS[2]):
        tbl = bytearray(cur(0x448D7000 + (vma - 0xA02808000), 0x580))
        for r in range(nrows):
            if struct.unpack_from("<H", tbl, r * 0x58 + 2)[0] != 252:
                raise ValueError(f"record table {vma:#x} row {r} +2 != 252")
            struct.pack_into("<H", tbl, r * 0x58 + 2, 16)
        tables.append(bytes(tbl))
    if L.standalone_pr:
        R_CAVE = L.r_stub_va
        rblob = bytearray(32 + 2 * 0x580)
        for k, tbl in enumerate(tables):
            rblob[32 + k * 0x580: 32 + (k + 1) * 0x580] = tbl
            tva, stub_va = R_CAVE + 32 + k * 0x580, R_CAVE + 16 * k
            adr = 0x10000008 | (((tva - stub_va) & 3) << 29) | ((((tva - stub_va) >> 2) & 0x7FFFF) << 5)
            rblob[16 * k: 16 * k + 16] = struct.pack("<I", adr) + bytes.fromhex("e0031c32280000f9c0035fd6")
        if sha256(bytes(rblob)) != R_BLOB_SHA:
            raise ValueError("R Fix-2 blob hash differs from audit U5")
        patch(R_CAVE, bytes(len(rblob)), bytes(rblob), "R Fix-2: 2 getter tails + Z6III-parity ProRes RAW record tables (+2 = 16)", "R")
        targets = [R_CAVE + 16 * k for k in range(2)]
    else:
        if sha256(b"".join(tables)) != R_TABLES_SHA:
            raise ValueError("R tables differ from PR M")
        for k, tbl in enumerate(tables):
            patch(L.r_tab_file_va[k], bytes(0x580), tbl, f"R Fix-2: Z6III-parity ProRes RAW record table {k} (+2 = 16) in the RO tail pad", "R")
        targets = [L.r_get0_va, L.r_get1_va]
    for k, va in enumerate(R_GETTERS[0]):
        patch(va, bytes.fromhex("e0031f2a"), enc_b(va, targets[k]), "R Fix-2: ProRes RAW flag -> cloned Z6III-parity record table", "R")

    # ---- Groups LOG, Z8, HDR/TAIL, COLR, RAWQ, NCTG27, TAG26RAW --------------------------------------------------------
    log_colour_patches(cur, patch)
    prores_raw_z8_parity(cur, patch)
    prores_raw_tail_and_header(cur, patch)
    colr_restore_stock(cur, patch)
    rq_syms = raw_quality_switch(L, rawq, cur, patch, pool_read)
    nctg_tag27(cur, patch)
    nctg_tag26_raw(cur, patch)

    # ---- Invariants (checked against the image at entry) -----------------------------------------------------------------
    p1, p2 = "0x401e81e0", "0x401e83c0"
    ok_hdr = hex(HDR_CAVE_VA)
    for name, lo, hi, ok in (
        ("link81", 0x401A0000, 0x401E7798, ()), ("nraw_code", 0x401E8000, 0x401E91B0, (p1, p2)),
        ("log3g10_code", 0x401E9800, 0x401EA828, (ok_hdr,)), ("nraw_png", 0x401EB000, 0x401EDE14, ()),
        ("log3g10_png", 0x401EE000, 0x401EE536, ()), ("nraw_txt", 0x401F0000, 0x401FA32D, ()),
        ("log3g10_txt", 0x401FA340, 0x401FF3FA, ()), ("prores422_cave", 0x401FF400, 0x401FF480, ()),
        ("prores_tier_cave", 0x401FF480, 0x401FFAD0, ()), ("prores422_rodata", 0x42966600, 0x42966EA0, ("0x42966614", "0x42966648")),
        ("wlm_dram_caves", 0x41267000, 0x4127E000, ()),
    ):
        _check_unchanged(img, pre, lo, hi, name, ok)
    rawq_words = {va + k for va, *_ in RAWQ_HOOKS for k in range(4)}
    for lo, hi, why in (
        (0x40D21DD4, 0x40D21E54, "start-block dispatcher codec split"), (0x40D21F80, 0x40D21FDC, "codec-1 RAW arm after margins (type 4/5 from [req+0x68])"),
        (0x40D203F0, 0x40D20400, "rate-copy switch caller 1"), (0x40D21774, 0x40D21788, "rate-copy switch caller 2"),
        (0x40D24624, 0x40D24644, "rate-copy switch caller 4"), (0x40CEC388, 0x40CEC3F4, "aprg/aprh/NRAW parser chain"),
        (0x40D1ACBC, 0x40D1ACDC, "stsd builder by codec"), (0x40D1E67C, 0x40D1E6B8, "stsd builder by codec mode"),
        (0x40351070, 0x40351094, "stsd builder jump"), (0x40659F74, 0x40659F9C, "playback label case index"),
        (0x429B2BE0, 0x429B2C08, "template-case jump table"), (0x42A32AA8, 0x42A32AD0, "playback-label case table"),
        (0x43D6A630, 0x43D6A648, "codec name table keys 4/5"), (0x429B4A00, 0x429B4BE8, "ProRes RAW HQ rate table (Z6III rows already in base)"),
        (0x401FF480, 0x401FFAD0, "baked tier cave"),
    ):
        _check_unchanged(img, pre, lo, hi, why, skip=rawq_words)
    for va in (0x40D21F24, 0x40D219D0, 0x40CF0E2C, 0x40CEC3F4, 0x4050301C, 0x4065A028):
        if cur(va, 4) != pre[va - BASE: va - BASE + 4]:
            raise ValueError(f"tier hook word changed {va:#x}")

    syms.update({k: v for k, v in {**p45_syms, **rq_syms, **ui_syms}.items() if not k.startswith(("_", "."))})
    return syms
