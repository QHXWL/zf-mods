"""Address-space reservation for the isolated R3D NE stage.

The R3D lane is still an isolated stage, so its code/data cave and its virtual
icon number are hardcoded (handoff trap 9).  Recording the reservation here -
and checking it against the stills and battery windows - keeps a later mega
merge from silently reusing the same bytes.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import model, preimage as P


@dataclass(frozen=True)
class Window:
    name: str
    start: int
    end: int

    def overlaps(self, other: "Window") -> bool:
        return self.start < other.end and other.start < self.end


#: This stage's cave: code, text stub, badge stubs, descriptor, artwork and
#: the stock-derived page/parent tables.  The donor build extends the
#: original lane cave (0x40197C00) into the proven-zero span capped at
#: EXT_CAVE_END (see build.check_extended_cave_proof / preimage.validate).
CAVE = Window("c301-r3d cave", P.CAVE_VA, P.EXT_CAVE_END)

#: Windows owned by other lanes.  Mega reserves the full 0x5000 stills span
#: (through 0x408E9000, including the capture twins at 0x408E8000) and gives
#: battery 0x408E9000..0x408EC000.
STILLS = Window("c301-stills", 0x408E4000, 0x408E9000)
BATTERY = Window("c301-battery", 0x408E9000, 0x408EC000)
OTHER_WINDOWS = (STILLS, BATTERY)

#: Virtual icon numbers already claimed by other lanes.  Stills uses
#: 0x7110..0x7115 (six numbers) and mega's icon dispatchers test exactly that
#: range.
STILLS_ICONS = (0x7110, 0x7115)
R3D_ICONS = (model.R3D_ICON_NUMBER, model.R3D_ICON_NUMBER)

#: Every stock site this stage rewrites.
PATCHED_SITES = (P.BPP.va, P.ALIGN.va, P.TEXT_HOOK, P.FT_WRITE_GATE,
                 P.FT_ICON_BOUND, P.FT_ICON_SLOT,
                 P.ICON_IDX_SITE, P.ICON_VAL_SITE,
                 P.FT16_PICKER_CMP6_SITE) + tuple(
    addr for site, _rd, count_site, _p in P.FT16_LOOKUP_SITES
    for addr in (site, site + 4, site + 8, site + 16, count_site))


def check() -> None:
    for window in OTHER_WINDOWS:
        if CAVE.overlaps(window):
            raise ValueError(f"{CAVE.name} overlaps {window.name}")
    if R3D_ICONS[0] <= STILLS_ICONS[1] and STILLS_ICONS[0] <= R3D_ICONS[1]:
        raise ValueError("R3D virtual icon number overlaps the stills range")
    if not model.R3D_ICON_NUMBER < 0x8000:
        raise ValueError("R3D virtual icon number is not a cave number")
    # The badge table stays stock data; only its spare slot value changes.
    for va in (P.FT_ICON_TABLE, P.FT_ICON_SLOT):
        if CAVE.start <= va < CAVE.end:
            raise ValueError("summary badge table moved into the cave")
    for site in PATCHED_SITES:
        if CAVE.start <= site < CAVE.end:
            raise ValueError(f"patched stock site {site:#x} is inside the cave")
    if len(set(PATCHED_SITES)) != len(PATCHED_SITES):
        raise ValueError("duplicate patched site")


check()
