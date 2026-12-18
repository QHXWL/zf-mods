#!/usr/bin/env python3
"""fwlib: shared patch/link helpers for the Zf C3.01 merged builder (MERGE-PLAN §7).

Lineage of each helper (the four copies this replaces):
  enc_b / enc_bl                OG builder `enc_b` (build_zf_nraw_opengate.py:63); PR `b_insn` (build_zf_prores_raw.py:88)
  enc_bcond                     new (OG/PR hand-encode b.cond words; test vector = MERGE-PLAN §2.2 `28550b54`)
  bl_target                     PR `bl_target` (build_zf_prores_raw.py:94)
  movz_movk                     OG C5-M2a/M2b words (build_zf_nraw_opengate.py ~L470): D2800000|lo<<5, F2A00000|hi<<5
  link (two-pass)               OG `assemble_cave` (:71; --defsym ld defs, nm symbols) + PR `link` (:70; sections, -j objcopy)
  Image.patch / FORBIDDEN       OG `add_patch` (:217, forbidden overlap + byte collision + before check, ledger)
                                + PR `patch` (build_zf_prores_raw.py:500, before/after hex, sha256 when > 64 B)
  Image.amend                   new (ownership: a byte belongs to one group unless amend() records both)
  ALLOW                         new (byte-exact exceptions to FORBIDDEN, MERGE-PLAN §0.3 / §2.2; reconciles OG C7)
  crc_fix                       OG main() tail (:486) = PR (:741): XMODEM CRC-16 over [:-2], stored big-endian
  diff_outside                  OG final FORBIDDEN byte check (:483) generalised; PR `protected` loop (:698)
"""
from __future__ import annotations

import binascii
import hashlib
import struct
import subprocess
from pathlib import Path

EG_BASE = 0x40160000
TC = "/opt/homebrew/bin/aarch64-elf-"
AS, LD, OBJCOPY, NM = TC + "as", TC + "ld", TC + "objcopy", TC + "nm"

# OG FORBIDDEN (build_zf_nraw_opengate.py:205-215), kept verbatim.
FORBIDDEN = [
    ("EG boot/header first 256 KiB", 0x40160000, 0x401A0000),
    ("VPU firmware bulk copy", 0x42901398, 0x429A5218),
    ("link81", 0x401A0000, 0x401E7798),
    ("Log3G10 cave", 0x401E9800, 0x401E9A28),
    ("Log3G10 trampoline", 0x401EA800, 0x401EA828),
    ("Log3G10 PNGs", 0x401EE000, 0x401EE540),
    ("Log3G10 strings", 0x401FA340, 0x401FF400),
    ("Uncopied DRAM .text tail 0x412667A4+", 0x412667A4, 0x41601000),
    ("RO guard LMA", 0x44C95000, 0x44C98000),
]

# Byte-exact ALLOW list (MERGE-PLAN §2.2 + §0.3b). A patch touching a FORBIDDEN range must lie wholly inside one entry.
ALLOW = [
    # PR M live VPU-pad data (4,650 B, byte-identical to PR M addresses)
    ("PR VPU pad 0x42966600", 0x42966600, 0x42966600 + 24),
    ("PR VPU pad 0x42966620", 0x42966620, 0x42966620 + 48),
    ("PR VPU pad 0x42966680", 0x42966680, 0x42966680 + 2078),
    ("PR VPU pad 0x42968000", 0x42968000, 0x42968000 + 480),
    ("PR VPU pad 0x42968200", 0x42968200, 0x42968200 + 118),
    ("PR VPU pad 0x42968280", 0x42968280, 0x42968280 + 1902),
    # R-record tables in the RO .data tail pad (zero padding after the last RAM function)
    ("RO tail pad (R tables)", 0x44C97440, 0x44C97F40),
    # FW-Q ProRes quality menu tables + text pool (zero in base / PR M / OG; merged/qmenu.py POOL_VA..POOL_END)
    ("FW-Q menu pool", 0x42968A00, 0x4296C000),
]


class PatchError(AssertionError):
    pass


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ---------------------------------------------------------------- encoders
def enc_b(from_va: int, to_va: int, link: bool = False) -> bytes:
    """B / BL word (OG enc_b)."""
    delta = to_va - from_va
    if delta % 4 or not -(1 << 27) <= delta < (1 << 27):
        raise PatchError(f"branch out of range: {from_va:#x} -> {to_va:#x}")
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | ((delta >> 2) & 0x03FFFFFF))


def enc_bl(from_va: int, to_va: int) -> bytes:
    return enc_b(from_va, to_va, link=True)


COND = {"eq": 0, "ne": 1, "cs": 2, "hs": 2, "cc": 3, "lo": 3, "mi": 4, "pl": 5, "vs": 6, "vc": 7,
        "hi": 8, "ls": 9, "ge": 10, "lt": 11, "gt": 12, "le": 13}


def enc_bcond(from_va: int, to_va: int, cond: str) -> bytes:
    delta = to_va - from_va
    if delta % 4 or not -(1 << 20) <= delta < (1 << 20):
        raise PatchError(f"b.{cond} out of range: {from_va:#x} -> {to_va:#x}")
    return struct.pack("<I", 0x54000000 | (((delta >> 2) & 0x7FFFF) << 5) | COND[cond])


def bl_target(word: int, va: int) -> int | None:
    """Target of a BL word at va, else None (PR bl_target)."""
    if (word & 0xFC000000) != 0x94000000:
        return None
    imm = word & 0x3FFFFFF
    if imm & 0x2000000:
        imm -= 0x4000000
    return va + imm * 4


def movz_movk(reg: int, va: int, nwords: int | None = None) -> bytes:
    """64-bit `movz xN,#lo16 ; movk xN,#hh,lsl16 [; lsl32 ; lsl48]` (OG C5-M2a/M2b words).
    nwords None -> minimal (>=2, so the pair always matches OG's fixed 2-word sites); higher half-words need more."""
    if not 0 <= reg <= 30 or not 0 <= va < (1 << 64):
        raise PatchError(f"movz_movk bad args reg={reg} va={va:#x}")
    halves = [(va >> (16 * i)) & 0xFFFF for i in range(4)]
    need = max(2, max((i + 1 for i, h in enumerate(halves) if h), default=1))
    n = need if nwords is None else nwords
    if n < need or n > 4:
        raise PatchError(f"{va:#x} needs {need} words, asked {n}")
    out = [0xD2800000 | (halves[0] << 5) | reg]
    out += [0xF2800000 | (i << 21) | (halves[i] << 5) | reg for i in range(1, n)]
    return struct.pack(f"<{n}I", *out)


# ---------------------------------------------------------------- disasm self-check
def disasm(va: int, data: bytes) -> list[tuple[int, str, str]]:
    from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    return [(i.address, i.mnemonic, i.op_str) for i in md.disasm(data, va)]


def disasm_check(va: int, data: bytes, expect: list[str] | None = None) -> list[tuple[int, str, str]]:
    """All words of `data` must decode as AArch64; optionally the leading mnemonics must equal `expect`."""
    if len(data) % 4:
        raise PatchError(f"disasm_check {va:#x}: length {len(data)} not word-aligned")
    ins = disasm(va, data)
    if len(ins) != len(data) // 4:
        raise PatchError(f"disasm_check {va:#x}: only {len(ins)}/{len(data) // 4} words decode")
    if expect is not None and [m for _, m, _ in ins[:len(expect)]] != expect:
        raise PatchError(f"disasm_check {va:#x}: {[m for _, m, _ in ins[:len(expect)]]} != {expect}")
    return ins


# ---------------------------------------------------------------- link (two-pass)
def _nm(args: list[str], elf: Path) -> list[list[str]]:
    return [l.split() for l in subprocess.check_output([NM, *args, str(elf)], text=True).splitlines()]


def _link_once(src: Path, tag: str, base: int | dict, ld_defs: dict, as_defs: dict, sections, workdir: Path):
    o, elf = workdir / f"{tag}.o", workdir / f"{tag}.elf"
    as_cmd = [AS, "-march=armv8-a"]
    for k, v in as_defs.items():
        as_cmd.append(f"--defsym={k}={v:#x}")
    subprocess.run([*as_cmd, "-o", str(o), str(src)], check=True)
    ld_cmd = [LD]
    if isinstance(base, dict):
        ld_cmd += [f"--section-start={s}={v:#x}" for s, v in base.items()]
    else:
        ld_cmd += ["-Ttext", hex(base)]
    for k, v in ld_defs.items():
        ld_cmd += ["--defsym", f"{k}={v:#x}"]
    ld_cmd += ["-e", "0"]
    subprocess.run([*ld_cmd, "-o", str(elf), str(o)], check=True)
    out: dict[str, bytes] = {}
    for s in sections or [None]:
        b = workdir / f"{tag}{s or ''}.bin"
        cmd = [OBJCOPY, "-O", "binary"] + (["-j", s] if s else []) + [str(elf), str(b)]
        subprocess.run(cmd, check=True)
        out[s or "all"] = b.read_bytes()
    syms = {p[2]: int(p[0], 16) for p in _nm([], elf) if len(p) >= 3}
    return out, syms, o


def link(src, va, ld_defs: dict[str, int | object] | None = None, as_defs: dict[str, int] | None = None,
         sections: list[str] | None = None, workdir=".", tag: str | None = None):
    """Two-pass link. va: int (-Ttext) or {section: start}. sections None -> one flat binary under key "all".
    ld_defs values: ints, or callables f(pass1_syms)->int for symbols that live in this very cave or are only known
    after pass 1 (e.g. own entry points). Pass 1 gives every undefined extern a dummy (= first base) so layout is
    fixed; pass 2 resolves for real. Pass-2 symbol table and section sizes must equal pass 1 (else PatchError).
    Returns (bins {section: bytes}, syms {name: va}). Lift: OG assemble_cave + PR link."""
    src, workdir = Path(src), Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    tag = tag or src.stem
    ld_defs, as_defs = dict(ld_defs or {}), dict(as_defs or {})
    first = next(iter(va.values())) if isinstance(va, dict) else va
    real = {k: v for k, v in ld_defs.items() if not callable(v)}
    probe = _nm(["-u"], _compile_obj(src, tag + "_p0", as_defs, workdir))
    undef = [p[-1] for p in probe if p]
    dummy1 = {k: (real[k] if k in real else first) for k in undef}
    dummy1.update(real)
    for k, v in ld_defs.items():
        if callable(v):
            dummy1[k] = first
    bins1, syms1, _ = _link_once(src, tag + "_p1", va, dummy1, as_defs, sections, workdir)
    final = dict(real)
    for k, v in ld_defs.items():
        if callable(v):
            final[k] = v(syms1)
    missing = [k for k in undef if k not in final]
    if missing:
        raise PatchError(f"{src.name}: undefined externs with no value: {missing}")
    bins2, syms2, _ = _link_once(src, tag + "_p2", va, final, as_defs, sections, workdir)
    own1 = {k: v for k, v in syms1.items() if k not in dummy1}
    own2 = {k: v for k, v in syms2.items() if k not in final}
    if own1 != own2 or {k: len(v) for k, v in bins1.items()} != {k: len(v) for k, v in bins2.items()}:
        raise PatchError(f"{src.name}: two-pass link mismatch (symbols or sizes differ between pass 1 and 2)")
    return bins2, syms2


def _compile_obj(src: Path, tag: str, as_defs: dict, workdir: Path) -> Path:
    o = workdir / f"{tag}.o"
    cmd = [AS, "-march=armv8-a"] + [f"--defsym={k}={v:#x}" for k, v in as_defs.items()]
    subprocess.run([*cmd, "-o", str(o), str(src)], check=True)
    return o


# ---------------------------------------------------------------- CRC
def crc_fix(buf: bytearray) -> int:
    """Set the trailing XMODEM CRC-16 (big-endian) so the whole-image residue is 0; returns the CRC."""
    crc = binascii.crc_hqx(bytes(buf[:-2]), 0)
    buf[-2:] = crc.to_bytes(2, "big")
    if binascii.crc_hqx(bytes(buf), 0) != 0:
        raise PatchError("CRC residue != 0 after crc_fix")
    return crc


# ---------------------------------------------------------------- Image
class Image:
    def __init__(self, base: bytes, base_va: int = EG_BASE, forbidden=None, allow=None):
        self.base_va = base_va
        self.orig = bytes(base)
        self.buf = bytearray(base)
        self.forbidden = list(FORBIDDEN if forbidden is None else forbidden)
        self.allow = list(ALLOW if allow is None else allow)
        self.owner: dict[int, list[tuple[str, str]]] = {}   # file offset -> [(group, id)]
        self.receipt: list[dict] = []

    def _off(self, va: int, n: int) -> int:
        off = va - self.base_va
        if off < 0 or off + n > len(self.buf):
            raise PatchError(f"{va:#x}+{n} outside image")
        return off

    def cur(self, va: int, n: int) -> bytes:
        off = self._off(va, n)
        return bytes(self.buf[off:off + n])

    def _check_forbidden(self, pid: str, va: int, n: int) -> None:
        end = va + n
        for name, lo, hi in self.forbidden:
            if end <= lo or va >= hi:
                continue
            if any(a_lo <= va and end <= a_hi for _, a_lo, a_hi in self.allow):
                continue
            raise PatchError(f"FORBIDDEN OVERLAP [{pid}] {va:#x}..{end:#x} hits {name} {lo:#x}..{hi:#x}")

    def _write(self, group: str, pid: str, va: int, new: bytes, before: bytes | None, desc: str, amend: bool) -> None:
        n = len(new)
        if n == 0:
            raise PatchError(f"[{group}/{pid}] empty patch")
        self._check_forbidden(pid, va, n)
        off = self._off(va, n)
        old = bytes(self.buf[off:off + n])
        if before is not None and old != before:
            raise PatchError(f"[{group}/{pid}] before-bytes mismatch at {va:#x}: got {old[:16].hex()}, expected {before[:16].hex()}")
        owned = [i for i in range(off, off + n) if i in self.owner]
        if amend:
            if len(owned) != n:
                raise PatchError(f"[{group}/{pid}] amend at {va:#x}: {n - len(owned)} byte(s) not previously patched")
            if all(any(g == group for g, _ in self.owner[i]) for i in owned):
                raise PatchError(f"[{group}/{pid}] amend at {va:#x}: bytes belong to the same group only (use patch ordering)")
        elif owned:
            g, i0 = self.owner[owned[0]][0]
            raise PatchError(f"[{group}/{pid}] patch byte collision at VA {self.base_va + owned[0]:#x} (owned by {g}/{i0})")
        for i in range(off, off + n):
            self.owner.setdefault(i, []).append((group, pid))
        self.buf[off:off + n] = new
        was = sorted({f"{g}/{p}" for i in range(off, off + n) for g, p in self.owner[i][:-1]})
        self.receipt.append({
            "group": group, "id": pid, "va": hex(va), "file_off": hex(off), "bytes": n,
            "before": old.hex() if amend or n <= 64 else "sha256:" + sha256(old),
            "after": new.hex() if n <= 64 else "sha256:" + sha256(new),
            "desc": desc, **({"amends": was} if amend else {}),
        })

    def patch(self, group: str, pid: str, va: int, new: bytes, before: bytes | None = None, desc: str = "") -> None:
        self._write(group, pid, va, bytes(new), before, desc, amend=False)

    def amend(self, group: str, pid: str, va: int, new: bytes, before: bytes, desc: str = "") -> None:
        """Re-write bytes already patched by another group; `before` is mandatory (the earlier group's result)."""
        if before is None:
            raise PatchError(f"[{group}/{pid}] amend requires before=")
        self._write(group, pid, va, bytes(new), before, desc, amend=True)

    def crc_fix(self) -> int:
        return crc_fix(self.buf)

    def diff_outside(self, allow: list[tuple[int, int]] | None = None) -> list[tuple[int, int]]:
        """Changed byte ranges [lo,hi) (VAs) vs the base that lie outside `allow` ([lo,hi) VA pairs).
        The trailing 2-byte CRC is always tolerated. Empty list = invariant holds."""
        allow = allow or []
        bad: list[tuple[int, int]] = []
        crc_lo = len(self.buf) - 2
        blk = 1 << 16
        diffs = []                       # changed offsets, found block-wise (fast when few bytes differ)
        for b0 in range(0, crc_lo, blk):
            b1 = min(b0 + blk, crc_lo)
            if self.buf[b0:b1] != self.orig[b0:b1]:
                diffs += [i for i in range(b0, b1) if self.buf[i] != self.orig[i]]
        start = prev = None
        for i in diffs:
            va = self.base_va + i
            if any(lo <= va < hi for lo, hi in allow):
                continue
            if start is not None and i == prev + 1:
                prev = i
                continue
            if start is not None:
                bad.append((self.base_va + start, self.base_va + prev + 1))
            start = prev = i
        if start is not None:
            bad.append((self.base_va + start, self.base_va + prev + 1))
        return bad

    def forbidden_untouched(self) -> list[str]:
        """Forbidden ranges whose bytes differ from base, except inside ALLOW entries."""
        allow = [(lo, hi) for _, lo, hi in self.allow]
        out = []
        for name, lo, hi in self.forbidden:
            hi = min(hi, self.base_va + len(self.buf))
            if self.diff_outside_range(lo, hi, allow):
                out.append(name)
        return out

    def diff_outside_range(self, lo: int, hi: int, allow: list[tuple[int, int]]) -> bool:
        a, b = lo - self.base_va, hi - self.base_va
        if self.buf[a:b] == self.orig[a:b]:
            return False
        for va in range(lo, hi):
            i = va - self.base_va
            if self.buf[i] != self.orig[i] and not any(a <= va < b for a, b in allow):
                return True
        return False
