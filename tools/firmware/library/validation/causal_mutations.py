"""In-memory, CRC-valid EG fault injection. The input must have zero residue."""
from binascii import crc_hqx
from contextlib import contextmanager
from functools import cache

from .verify_stock_trace import filepos, require


def _apply(columns, value):
    result = 0
    while value:
        bit = value & -value
        result ^= columns[bit.bit_length() - 1]
        value ^= bit
    return result


@cache
def _zeros(power):
    """Linear CRC transform for 2**power zero bytes, by repeated squaring."""
    if not power:
        return tuple(crc_hqx(b'\0', 1 << i) for i in range(16))
    half = _zeros(power - 1)
    return tuple(_apply(half, column) for column in half)


@contextmanager
def mutate(buf, va, replacement):
    """Change bytes at one VA, recompute XMODEM, then undo even on failure."""
    start = filepos(va, len(replacement))
    end = start + len(replacement)
    require(end <= len(buf)-2, 'truncated EG at mutation site')
    before = buf[start:end]
    saved = buf[-2:]
    require(before != replacement, f'empty mutation at {va:#x}')
    # XMODEM starts at zero. In the XOR difference the unchanged prefix and
    # suffix vanish. Advance the changed block through the suffix's length.
    delta = crc_hqx(before, 0) ^ crc_hqx(replacement, 0)
    remaining = len(buf) - 2 - end
    while remaining:
        bit = remaining & -remaining
        delta = _apply(_zeros(bit.bit_length() - 1), delta)
        remaining ^= bit
    buf[start:end] = replacement
    buf[-2:] = (int.from_bytes(saved, 'big') ^ delta).to_bytes(2, 'big')
    try:
        yield buf
    finally:
        buf[start:end] = before
        buf[-2:] = saved
