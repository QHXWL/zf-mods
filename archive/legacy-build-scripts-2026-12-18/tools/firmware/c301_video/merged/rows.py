"""rows.py: Video-menu rows (HOOKS-PLAN §4.5) and PTP size list (§4.7). Pure data words, group "rows".

apply_rows(img): 6K 16:9 N-RAW labels (rows 0x300D/E/F), ProRes RAW 4K OG rows 0x301E/0x301F/0x3026 re-fielded
(mode-table rate/size/icon72, descriptor label/icon), PTP size map #1 + N-RAW MovScreenSize entries 0..2 (4032 -> 3402).
Words already owned by another group (PR's C5-M1 / C5-PTPN at the PTP sites) are amend()ed, all others patch()ed;
every word is checked against its before-value. The rows stay hidden by default (stock hide calls; slot 25 shows them).
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools")]
from fwlib import PatchError   # noqa: E402

GROUP = "rows"
MODE_TAB, DESC_TAB = 0x42A1D700, 0x439E3074       # 24 B / 44 B records; table index = iid - 0x3008
ICON6K = {0x300D: 0x1641, 0x300E: 0x1640, 0x300F: 0x163F}

# (row iid, table index, [(offset in mode rec, before, after)], [(offset in desc rec, before, after)])
ROWS = [
    # N-RAW 6K 16:9 30/25/24p: mode table unchanged ((6,6) (7,6) (8,6), icons 0x1641/40/3F); label 0x0404 -> 0x6016/17/18
    (0x300D, 53, [], [(0x00, 0x0404, 0x6016)]),
    (0x300E, 54, [], [(0x00, 0x0404, 0x6017)]),
    (0x300F, 55, [], [(0x00, 0x0404, 0x6018)]),
    # ProRes RAW 4K 3:2 OG 30p / 25p / 24p (hidden 4.1K 60/50p and UHD 60p rows): rate, size 3, OG label, OG icon72
    (0x301E, 70, [(0x08, 4, 6), (0x0C, 4, 3), (0x14, 0x1634, 0x1642)], [(0x00, 0x0404, 0x600C), (0x14, 0x1634, 0x1642)]),
    (0x301F, 71, [(0x08, 5, 7), (0x0C, 4, 3), (0x14, 0x1632, 0x162A)], [(0x00, 0x0404, 0x600D), (0x14, 0x1632, 0x162A)]),
    (0x3026, 78, [(0x08, 4, 8), (0x0C, 2, 3), (0x14, 0x1628, 0x1629)], [(0x00, 0x0404, 0x600E), (0x14, 0x1628, 0x1629)]),
]
# PTP: (va, before 4 bytes, after 4 bytes): the u32 height/width word 0x17a00fc0 (6048x4032) -> 0x17a00d4a (6048x3402)
PTP_OLD, PTP_NEW = bytes.fromhex("c00fa017"), bytes.fromhex("4a0da017")
PTP_WORDS = [0x43ECBA90, 0x44A5ADB8 + 4, 0x44A5ADB8 + 12, 0x44A5ADB8 + 20]


def _put(img, pid, va, new: bytes, before: bytes, desc: str):
    owned = all((va - img.base_va + i) in img.owner for i in range(len(new)))
    (img.amend if owned else img.patch)(GROUP, pid, va, new, before=before, desc=desc)


def _u32(n):
    return struct.pack("<I", n)


def apply_rows(img, L=None) -> dict:
    n = 0
    for iid, idx, mode, desc in ROWS:
        # the table index must hold this iid (+0 of the mode record)
        got = struct.unpack("<I", img.cur(MODE_TAB + 24 * idx, 4))[0]
        if got != iid:
            raise PatchError(f"rows: mode table index {idx} has iid {got:#x}, expected {iid:#x}")
        for off, b, a in mode:
            _put(img, f"ROW-MODE-{iid:04X}+{off:02X}", MODE_TAB + 24 * idx + off, _u32(a), _u32(b), f"mode table row {iid:#x} +{off:#x}")
            n += 1
        for off, b, a in desc:
            _put(img, f"ROW-DESC-{iid:04X}+{off:02X}", DESC_TAB + 44 * idx + off, _u32(a), _u32(b), f"row descriptor {iid:#x} +{off:#x}")
            n += 1
    for iid, icon in ICON6K.items():       # rows 0x300D..F must already name the 6K 16:9 menu72 slots in the icon table (icons.py writes the art)
        got = struct.unpack("<I", img.cur(0x42A1DF70 + 12 * (iid - 0x300B) + 4, 4))[0]
        if got != icon:
            raise PatchError(f"rows: row {iid:#x} High icon (table 0x42A1DF70) {got:#x} != {icon:#x}")
    for i, va in enumerate(PTP_WORDS):
        _put(img, f"PTP-SIZE-{i}", va, PTP_NEW, PTP_OLD, "PTP size 6048x4032 -> 6048x3402")
        n += 1
    return {"words": n}
