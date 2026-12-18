#!/usr/bin/env python3
"""Executable models of the two custom CRC-8 carriers.

``qm_*`` mirrors merged/src/qmenu.S (``qm_decode`` @0x401E7F40,
``qm_store`` @0x408D603C, ``qm_hydrate`` @0x408D6228 in 55ad3598).
``log_*`` mirrors c301_log/handlers.py ``c301log_decode`` /
``c301log_store_mode``.  Both share the bit-level CRC-8 (poly 0x07,
MSB-first over rev16(payload16)).
"""
from __future__ import annotations


def crc8(payload16: int) -> int:
    if not 0 <= payload16 <= 0xFFFF:
        raise ValueError("payload16 out of range")
    value = ((payload16 & 0xFF) << 8) | (payload16 >> 8)
    crc = 0
    for _ in range(16):
        top = (value >> 15) & 1
        value = (value << 1) & 0xFFFF
        bit = top ^ ((crc >> 7) & 1)
        crc = ((crc << 1) ^ (0x07 if bit else 0)) & 0xFF
    return crc


# ------------------------------------------------------------ shared carrier
# word: byte0 preserved stock bool (must be <=1), payload16 @bits8..23,
# CRC-8 @bits24..31.  payload: bits0-1 grade, bits10-11 N-RAW tier,
# bit12 ProResRAW (synthetic shift 12, mask 1), bits13-15 marker
# (0xA000 or 0xC000 accepted by qm_decode; qm_store always writes 0xC000).

def qm_decode(word: int):
    """Return (payload16_or_0, status): 1 valid, 0 empty, -1 invalid."""
    if not 0 <= word <= 0xFFFFFFFF:
        return 0, -1
    payload = (word >> 8) & 0xFFFF
    if payload == 0:
        return 0, 0
    if (payload & 0xE000) not in (0xA000, 0xC000):
        return 0, -1
    if ((payload >> 2) & 0x7) >= 5:      # ubfx #2,#3
        return 0, -1
    if ((payload >> 8) & 0x3) >= 3:      # ubfx #8,#2 (tier-adjacent field)
        return 0, -1
    if crc8(payload) != (word >> 24) & 0xFF:
        return 0, -1
    return payload, 1


def qm_store(word: int, value: int, shift: int, recording: bool = False):
    """Mirror qm_store + its callers' movie-work latch.

    Returns (changed, new_word).  Refuses (changed=0, word untouched) when
    recording, when byte0 > 1, when the carrier is invalid, or when the
    field already holds *value* (the no-op case callers use to skip the
    synchronous SNOR save).
    """
    if recording:
        return 0, word
    if (word & 0xFF) > 1:
        return 0, word
    payload, status = qm_decode(word)
    if status < 0:
        return 0, word
    mask = 1 if shift == 12 else 3
    payload = (payload & 0x1FFF) | 0xC000
    cur = (payload >> shift) & mask
    val = value & mask
    if cur == val:  # qm_store: cmp/b.eq -> return 0, word untouched
        return 0, word
    payload = (payload & ~(mask << shift)) | (val << shift)
    new = (word & 0xFF) | (payload << 8) | (crc8(payload) << 24)
    return 1, new & 0xFFFFFFFF


def qm_hydrate(word: int) -> dict:
    """Mirror qm_hydrate register flow."""
    payload, status = qm_decode(word)
    tier = (payload >> 10) & 0x3
    grade = payload & 0x3
    raw = ((payload >> 12) & 0x1) if status == 1 else 1
    return {"tier_nraw": tier, "grade_pr422": grade, "raw_proraw": raw,
            "valid": status == 1, "empty": status == 0}


def qm_encode(grade: int = 0, tier: int = 0, raw: int = 0, byte0: int = 1) -> int:
    payload = 0xC000 | (grade & 3) | ((tier & 3) << 10) | ((raw & 1) << 12)
    return (byte0 & 0xFF) | (payload << 8) | (crc8(payload) << 24)


# --------------------------------------------------------------- log carrier
# payload16: bits0..7 = 4x2bit modes (slot = format order), bits8..11
# version=1, bits12..13 reserved 0, bits14..15 tag=0b11.

LOG_FORMATS = ("nraw", "prraw", "pr422", "h265")


def log_decode(word: int):
    """Return (preserved_byte0, modes) or None on any failure."""
    if not 0 <= word <= 0xFFFFFFFF:
        return None
    payload = (word >> 8) & 0xFFFF
    if ((payload >> 14) & 0x3) != 0b11:
        return None
    if ((payload >> 8) & 0xF) != 1:
        return None
    if (payload >> 12) & 0x3:
        return None
    if crc8(payload) != (word >> 24) & 0xFF:
        return None
    modes = tuple((payload >> (2 * i)) & 0x3 for i in range(4))
    if any(m >= 3 for m in modes):
        return None
    return word & 0xFF, modes


def log_encode(modes, preserved: int = 0) -> int:
    if len(modes) != 4 or any(not 0 <= m < 3 for m in modes):
        raise ValueError("need four modes in 0..2")
    payload = (0b11 << 14) | (1 << 8)
    for i, m in enumerate(modes):
        payload |= (m & 3) << (2 * i)
    return (preserved & 0xFF) | (payload << 8) | (crc8(payload) << 24)


def log_store(word: int, slot: int, mode: int, recording: bool = False):
    """Mirror c301log_store_mode.  Returns (committed, new_word)."""
    if recording or not 0 <= slot <= 3 or not 0 <= mode <= 2:
        return 0, word
    dec = log_decode(word)
    modes = list(dec[1]) if dec else [0, 0, 0, 0]
    modes[slot] = mode
    preserved = (word & 0xFF) if dec else (word & 0xFF)
    return 1, log_encode(modes, preserved)


def log_hydrate(word: int):
    """Fail closed: corrupt/missing carrier -> all N-Log (mode 0)."""
    dec = log_decode(word)
    return dec[1] if dec else (0, 0, 0, 0)
