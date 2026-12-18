"""Checked Window-2 copy extension for relocated executable blocks."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import fwlib

COPY_END_VA = 0x408D7000
COPY_END_INSTRUCTION_VA = 0x41147D80
COPY_END_BEFORE = bytes.fromhex("08de87d2a811a8f2")
COPY_END_AFTER = bytes.fromhex("08008ed2a811a8f2")


def apply_reloc(img, layout):
    blocks = ((layout.p45_va, layout.p45_size), (layout.icon_va, layout.icon_size),
              (layout.hk_va, layout.hk_size), (0x408D4900, 0x700),
              (0x408D5000, 0x200), (0x408D5200, 0x1000), (0x408D6000, 0x1000))
    for va, size in blocks:
        if va is not None and va >= 0x408D3EF0 and va + size > COPY_END_VA:
            raise fwlib.PatchError(f"relocated block {va:#x}+{size:#x} exceeds Window-2 copy end")
    after = fwlib.movz_movk(8, COPY_END_VA)
    if after != COPY_END_AFTER:
        raise fwlib.PatchError("unexpected Window-2 endpoint encoding")
    img.patch("RELOC", "WINDOW2-COPY-END", COPY_END_INSTRUCTION_VA, after, COPY_END_BEFORE,
              f"extend NOR-to-DRAM Window 2 copy through {COPY_END_VA:#x}")
