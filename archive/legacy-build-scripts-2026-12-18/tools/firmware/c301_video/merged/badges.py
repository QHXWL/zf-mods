"""Quality-aware native badge lookup using only existing checked artwork."""
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import fwlib

GROUP = "BADGE"
BLOCK_VA, BLOCK_END = 0x408D5200, 0x408D6000
SRC = HERE / "src" / "video_badges.S"
PNG_TABLE = 0x4311B9B0
DEFS = {"ICON_IDX_RESUME": 0x40338A60, "ICON_VAL_RESUME": 0x40338B20,
        "ICON_INDIRECT_RESUME": 0x40338ACC, "MENU_SET_RESUME": 0x4040045C,
        "PRAW_IMENU_RESUME": 0x404E4FB0, "FS_NRAW": 0x405767A8, "FS_DONE": 0x40576808,
        "FIND_WIDGET": 0x40514C00, "MENU_SET_ICON": 0x40400458}


def _check_png(img, icon_id):
    desc = PNG_TABLE + 24 * icon_id
    kind, length, z1, z2, ptr = struct.unpack("<IIIIQ", img.cur(desc, 24))
    if kind not in (0, 0x100) or z1 or z2 or length < 24:
        raise fwlib.PatchError(f"badge {icon_id:#x}: invalid native descriptor")
    png = img.cur(ptr, length)
    if png[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" or png[-8:] != b"IEND\xaeB`\x82":
        raise fwlib.PatchError(f"badge {icon_id:#x}: donor artwork is not a complete PNG")


def _check_pairs(img, blob, syms, name):
    va = syms[name]
    off = va - BLOCK_VA
    count = 0
    while True:
        pair = struct.unpack_from("<I", blob, off)[0]
        if not pair:
            break
        plain, starred = pair & 0xFFFF, pair >> 16
        if not plain or not starred or plain == starred:
            raise fwlib.PatchError(f"{name}: invalid pair {plain:#x}/{starred:#x}")
        _check_png(img, plain)
        _check_png(img, starred)
        off += 4
        count += 1
    return count


def _check_nraw(img):
    star = (0x15E3, 0x15DF, 0x15DB, 0x15FB, 0x15F7, 0x15F3)
    plain = (0x15E5, 0x15E1, 0x15DD, 0x15FD, 0x15F9, 0x15F5)
    for base, expected in ((0x4495CF48, star), (0x4495D110, plain)):
        got = tuple(struct.unpack_from("<I", img.cur(base + 24 * i + 8, 4))[0] for i in range(6))
        if got != expected:
            raise fwlib.PatchError(f"N-RAW badge list {base:#x}: {got} != {expected}")
    for icon_id in star + plain:
        _check_png(img, icon_id)


def apply_badges(img, layout, workdir):
    if layout.hk_va != 0x408D4480:
        raise fwlib.PatchError("native badge block requires the checked relocated layout")
    bins, syms = fwlib.link(SRC, BLOCK_VA, DEFS, workdir=Path(workdir).resolve() / "badges", tag="video_badges")
    blob = bins["all"]
    if BLOCK_VA + len(blob) > BLOCK_END:
        raise fwlib.PatchError(f"badge block {len(blob)} B exceeds its allocation")
    raw_count = _check_pairs(img, blob, syms, "praw_quality_pairs")
    pr422_count = _check_pairs(img, blob, syms, "pr422_quality_pairs")
    if (raw_count, pr422_count) != (27, 30):
        raise fwlib.PatchError(f"badge pair census {(raw_count, pr422_count)} != (27, 30)")
    _check_nraw(img)
    active_hq = struct.unpack("<12I", img.cur(0x42A07F4C, 48))
    if active_hq != (0, 0x55, 1, 0x57, 2, 0x59, 3, 0x63, 4, 0x65, 5, 0x67):
        raise fwlib.PatchError("native ProRes RAW HQ i-menu map preimage changed")

    img.patch(GROUP, "BADGE-BLOCK", BLOCK_VA, blob, bytes(len(blob)),
              f"quality-aware catalog remap + native refresh, {raw_count + pr422_count} checked artwork pairs")
    hooks = (
        ("ICON-IDX", 0x40338A5C, "08252a9b", "badge_icon_idx"),
        ("ICON-VAL", 0x40338B1C, "0bc09f1a", "badge_icon_val"),
        ("ICON-INDIRECT", 0x40338AC8, "1f01096b", "badge_icon_indirect"),
        ("MENU-SET", 0x40400458, "f40f1ef8", "badge_menu_set_icon"),
        ("PRAW-IMENU", 0x404E4F60, "80e98fd2", "badge_praw_imenu"),
        ("FS-REFRESH", 0x405767A0, "1f180071", "badge_fs_menu_icons"),
    )
    for pid, va, before, symbol in hooks:
        img.patch(GROUP, pid, va, fwlib.enc_b(va, syms[symbol]), bytes.fromhex(before),
                  f"native quality badge hook -> {symbol}")
    return {k: v for k, v in syms.items() if k.startswith(("badge_", "praw_", "pr422_"))}
