"""w4c.py: FW-W4c group of the merged Zf C3.01 build (briefs/I1-6k-og-icons.md; report tools/fw4c/REPORT.md).

apply_w4c(img, L)   GW4c (after G5b, last group): 6K frame-size icons in impossible-format slots, data + one 36-B cave.
  A  6K 16:9 osd64/imenu68 (FW-C art merged/assets/icons6k, Z6III 6K P*/P, sha-checked): 12 PNGs written in place into the
     6 largest free impossible pairs - 8.3K/6K 60p (0x160B/0C, 0x161B/0x15AA; masters 0/1 = rows 0x300B/0x300C, forced
     hidden, never unhidden by zf-core menu.row_hide) and 3.8K 120/100p (0x15D9/DA, 0x16CB/CC, 0x15D7/D8, 0x16C9/CA;
     masters 0x25..0x28 = rows 0x301C/1D, forced hidden) - + 12 descriptor lengths.  The 6K 16:9 index rows 0x0A..0x0F
     (the indices zf-core's nraw6k ui.icon_idx handler returns for fmt 1, idx 4..9 + 6; formerly 4.1K art 0x15F1.. which
     the Z6III art does not fit) are repointed: LV pair table 0x42A072A4[10..15] (12 u16, XIP), i-menu tile state list
     0x0A02878198[10..15] (6 u32, .data LMA), i-menu pop-up rows 9..11 High/Normal (6 u32) and DISP [9..11] (6 u16)
     (both amend G6c "imenu", which put the 4.1K ids there).
  B  6K 3:2 OG menu72 (the custom O*/OG art inputs/og-icons/opengate_icons/00..05, re-encoded pixel-identically by
     tools/fw4c/make_og6k_menu72.py so that 00 fits): 6 PNGs in place into impossible menu72 slots - 0x1643 / 0x166A
     (6K 60p H/N, row 0x300B hidden), 0x1288 (2160 P* 120p, H.265 rows 0x2F87/0x2F98 forced hidden), 0x1628 (3.8K P 60,
     no consumer-table reference), 0x163E / 0x163D (5.4K P* 60/50, rows 0x3017/18 forced hidden) - + 6 lengths.
  C  Video-menu icon hook (the only code; 6K 3:2 OG has no menu row of its own - N-RAW 6K OG rides on the 16:9 rows
     0x300D..F, so the row icon must follow the zf-nraw6k selection, which only zf-core knows; Gate S: firmware never
     reads the cell block): cave_menu_icon (36 B at 0x401E8C94, free XIP scrap) calls slot 35 ui.icon_idx with
     (w0 = icon id, x1 = 0x42A1DF70, w2 = 2 "Video-menu row/summary") and tail-calls the icon setter 0x40400458.  Sites:
     ft6 list refresh 0x405767F8 and the menu summary 0x4057CF84 (`bl 0x40400458` -> `bl cave_menu_icon`).  The slot
     default hk_id returns w0 unchanged, and every current zf-core handler passes where 2 through, so the menu is
     byte-for-byte the fw4b behaviour until zf-core maps 0x1641/40/3F/68/67/66 -> MENU_OG for nraw6k == ROWS|OG.
Every before-value is asserted against the image being built.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "tools"), str(HERE)]
import fwlib                                           # noqa: E402
from fwlib import PatchError                           # noqa: E402
import slots as SL                                     # noqa: E402

GROUP = "W4C"
DD = 0x9BDF31000                                       # .data VMA - LMA
TABLE = 0x4311B9B0                                     # PNG descriptors {u32 kind, u32 len, 0, 0, u64 data_va}
Z52_BLOB = (0x401EB000, 0x401EE530)                    # descriptors repointed here by z52: never written in place
ARTWORK_ROOT = Path(os.environ.get("ZF_C301_ARTWORK_ROOT", ROOT))
ICONS6K = ROOT / "merged/assets/icons6k"
OG6K_MENU = ROOT / "tools/fw4c/assets/og6k_menu72"
OG_SRC = ROOT / "inputs/og-icons/opengate_icons"

PAIR6 = 0x42A072A4                                     # LV pair table, file type 6: {u16 osd64, u16 imenu68} x 82
TILE = 0xA02878198                                     # i-menu tile state list {u32 idx, u32 1, u32 osd64, ..} x 72 (.data)
POPUP = {"H": 0xA0288DF48, "N": 0xA0288E110}           # i-menu pop-up tile icons ft6, 24-B rows {pos, 1, icon}
DISP = {"H": 0xA028B8758, "N": 0xA028B877E}            # DISP icon lists ft6, u16

# 6K 16:9: (quality, fps, pair/tile idx, i-menu pos, icons6k osd file, icons6k imenu file,
#           osd slot spec, imenu slot spec), spec = (id, old_len, data_va, old_sha256 = stock art)
PLAN169 = [
    ("H", 30, 0x0A, 9, "osd64_0x15f1_High_30.png", "imenu68_0x15f2_High_30.png",
     (0x160B, 764, 0x43065C51, "bbfdb8c404427b66a766a8b4da082024241b98ad6f3e35e86a40f0c04b5b173d"),
     (0x160C, 938, 0x43065F4D, "2042813cd2c7416f40c30304820c64548b46d17d8491c296bdc907143eec9f78")),
    ("N", 30, 0x0B, 9, "osd64_0x16cf_Normal_30.png", "imenu68_0x16d0_Normal_30.png",
     (0x161B, 719, 0x430685B1, "d9006db63b1946192ecc38fdad216e715648e8738687a070a888f839929becf4"),
     (0x15AA, 872, 0x43057C4D, "cc15dbd2ba7fe37247b1871a7816809944e683489e8f44b05a9df34d1d2642f7")),
    ("H", 25, 0x0C, 10, "osd64_0x15ef_High_25.png", "imenu68_0x15f0_High_25.png",
     (0x15D9, 723, 0x4305D93A, "b81093a5c67a8bc8a3f07c2d28efd4f3bca62fb01d0c1a277230dc6572e29229"),
     (0x15DA, 930, 0x4305DC0D, "86b91701dc16fa7f6b2a167d2de09c3af576df0d079e0842cbb2d481f73b0517")),
    ("N", 25, 0x0D, 10, "osd64_0x16cd_Normal_25.png", "imenu68_0x16ce_Normal_25.png",
     (0x16CB, 695, 0x4308D7D2, "76794fbb53bf67d54eb203567388c774874393aeed0710dee35d95bb18224933"),
     (0x16CC, 864, 0x4308DA89, "399a1198018118c5bafd6321829208f2a5ff520a8d5924b401c4c9e07191c904")),
    ("H", 24, 0x0E, 11, "osd64_0x15eb_High_24.png", "imenu68_0x15ec_High_24.png",
     (0x15D7, 667, 0x4305D33C, "f23c0f440220a1226893d83e312b514db7cfc3491fe2b21dae1b60ac58e6ae97"),
     (0x15D8, 867, 0x4305D5D7, "b2c6d6519aa8b47a19095783b776aa1b08c80bc08f0a99d216e58ddd3934f331")),
    ("N", 24, 0x0F, 11, "osd64_0x15ed_Normal_24.png", "imenu68_0x15ee_Normal_24.png",
     (0x16C9, 631, 0x4308D245, "9f437e86e07c9f800620f4e7df36ac8ffb6250dfb4f7407724ea93188b3cdf9c"),
     (0x16CA, 790, 0x4308D4BC, "3d20c24378b44840253216261aafb002a352bc326734ea6054f68d334b254db5")),
]
# the 4.1K ids at index 0x0A..0x0F before this group (pair table, tile list; pop-up/DISP rows 9..11 from G6c)
OLD169 = {0x0A: (0x15F1, 0x15F2), 0x0B: (0x16CF, 0x16D0), 0x0C: (0x15EF, 0x15F0),
          0x0D: (0x16CD, 0x16CE), 0x0E: (0x15EB, 0x15EC), 0x0F: (0x15ED, 0x15EE)}

# 6K 3:2 OG menu72: (quality, fps, 16:9 menu id it stands for on rows 0x300D..F, asset file, slot spec)
PLANOG = [
    ("H", 30, 0x1641, "og6k_menu72_High_30.png",
     (0x1643, 816, 0x4306EB64, "ef0d9bf811a5dd71eab6c6103a0c6d40cf97b285b7148f87cb1951f3f3fb9e4b")),
    ("H", 25, 0x1640, "og6k_menu72_High_25.png",
     (0x1288, 784, 0x42FB4B2B, "d51b09565fe3635d308b261e75b19deb0559721a42d156e567544cdcbcd2686a")),
    ("H", 24, 0x163F, "og6k_menu72_High_24.png",
     (0x166A, 740, 0x430847E7, "c378cc13e895cb9672ca7a7c6744eb1bb67852c7330cfe1b2537c380c3f05aaf")),
    ("N", 30, 0x1668, "og6k_menu72_Normal_30.png",
     (0x1628, 739, 0x4306A528, "dc81f9552effa5f2d734504481be1f5faa2126fb6e0ce9bf1a59457be1a7e9c1")),
    ("N", 25, 0x1667, "og6k_menu72_Normal_25.png",
     (0x163E, 707, 0x4306DC35, "cc97593e4cad792e8606387651301db4e9f3c3c329f365205e7de7bb7262daae")),
    ("N", 24, 0x1666, "og6k_menu72_Normal_24.png",
     (0x163D, 691, 0x4306D982, "bb4cb0f6cac79ffe14b33bac65f4bf6fa9dadea38f20b8b61321c095d19c5067")),
]
MENU_OG = {m169: spec[0] for _, _, m169, _, spec in PLANOG}     # zf-core where-2 map (module change, not built here)
# zf-nraw6k module change (not built here): while m = 2 (3:2 OG) the i-menu pop-up rows 9..11 and DISP [9..11] carry the 6K OG
# osd64 ids (the stock size-6 pair entries 0x1607/05/03, 0x1617/15/13 that already hold the custom 6K OG art); m = 1 / Off /
# STOP write the fw4c defaults back.  {.data VMA, value for m = 2, fw4c default, bytes}; DISP u16 pairs as aligned u32 words
# ([8] = 4K OG 24p and [12] = 0 are carried unchanged).
NRAW6K_OG_WORDS = [
    (0xA0288E028, 0x1607, 0x160B, 4), (0xA0288E040, 0x1605, 0x15D9, 4), (0xA0288E058, 0x1603, 0x15D7, 4),   # pop-up High 9..11
    (0xA0288E1F0, 0x1617, 0x161B, 4), (0xA0288E208, 0x1615, 0x16CB, 4), (0xA0288E220, 0x1613, 0x16C9, 4),   # pop-up Normal
    (0xA028B8768, 0x1607 << 16 | 0x15FF, 0x160B << 16 | 0x15FF, 4), (0xA028B876C, 0x1603 << 16 | 0x1605, 0x15D7 << 16 | 0x15D9, 4),
    (0xA028B8790, 0x1615 << 16 | 0x1617, 0x16CB << 16 | 0x161B, 4), (0xA028B8794, 0x1613, 0x16C9, 4),          # DISP H / N
]

# C: menu icon hook
CAVE_VA, CAVE_RUN_END = 0x401E8C94, 0x401E8CC4         # free XIP scrap (48 B, zero, unowned, 0 incoming refs)
SET_ICON = 0x40400458                                  # (x0 child, w1 png id) -> sets a menu item's icon
MENU_TAB = 0x42A1DF70                                  # ft6 Video-menu {iid, iconH, iconN} table = slot-35 table tag
WHERE_MENU = 2
SITES = {0x405767F8: "ft6 Video-menu list refresh (19 rows, w1 = iconH/N from 0x42A1DF70)",
         0x4057CF84: "Video-menu summary (w1 = ft6 table / mode-table icon72 / 0xCEC fallback)"}
HK_ICON_IDX = SL.veneer_va("ui.icon_idx")             # 0x401E7D78


def _u16(v):
    return struct.pack("<H", v)


def _u32(v):
    return struct.pack("<I", v)


def lma(va):
    return va - DD if va >= 0xA00000000 else va


def cave_words(va: int = CAVE_VA) -> list[int]:
    return [0xA9BF7BE0,                                       # stp  x0, x30, [sp, #-16]!
            0x2A0103E0,                                       # mov  w0, w1             icon id
            0xD2800001 | ((MENU_TAB & 0xFFFF) << 5),          # movz x1, #0xdf70
            0xF2A00001 | ((MENU_TAB >> 16) << 5),             # movk x1, #0x42a1, lsl #16   table tag 0x42A1DF70
            0x52800002 | (WHERE_MENU << 5),                   # mov  w2, #2             where = Video menu
            struct.unpack("<I", fwlib.enc_bl(va + 20, HK_ICON_IDX))[0],   # bl ui.icon_idx veneer
            0x2A0003E1,                                       # mov  w1, w0
            0xA8C17BE0,                                       # ldp  x0, x30, [sp], #16
            struct.unpack("<I", fwlib.enc_b(va + 32, SET_ICON))[0]]       # b    0x40400458


CAVE_MNEMONICS = ["stp", "mov", "mov", "movk", "mov", "bl", "mov", "ldp", "b"]


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def load_169() -> dict:
    man = json.loads((ICONS6K / "manifest.json").read_text())
    out = {}
    for i in man["icons"]:
        if i["kind"] == "menu72":
            continue
        b = (ARTWORK_ROOT / ICONS6K.relative_to(ROOT) / i["file"]).read_bytes()
        if _sha(b) != i["sha256"] or len(b) != i["png_len"]:
            raise PatchError(f"{i['file']}: sha256/length differs from icons6k manifest")
        out[i["file"]] = b
    return out


def load_og_menu() -> dict:
    """re-encoded OG menu72 PNGs: manifest sha + pixel identity with the sha-checked R4 generator output (00..05)."""
    import numpy as np
    from PIL import Image
    dec = lambda b: np.array(Image.open(io.BytesIO(b)))
    src_man = {i["file"]: i for i in json.loads((OG_SRC / "manifest.json").read_text())["icons"]}
    man = json.loads((OG6K_MENU / "manifest.json").read_text())
    out = {}
    for i in man["icons"]:
        b = (ARTWORK_ROOT / OG6K_MENU.relative_to(ROOT) / i["file"]).read_bytes()
        src = ARTWORK_ROOT / i["source"]
        s = src.read_bytes()
        sm = src_man[src.name]
        if _sha(b) != i["sha256"] or len(b) != i["bytes"]:
            raise PatchError(f"{i['file']}: sha256/length differs from og6k_menu72 manifest")
        if _sha(s) != sm["sha256"] or _sha(s) != i["source_sha256"] or sm["res"] != "6K" or sm["kind"] != "menu72":
            raise PatchError(f"{src.name}: R4 generator output sha differs")
        if not (dec(b) == dec(s)).all() or dec(b).shape != (36, 72):
            raise PatchError(f"{i['file']}: pixels differ from {src.name}")
        out[i["file"]] = b
    return out


def _png_in_place(img, tag, spec, png):
    slot, old_len, data_va, old_sha = spec
    d = TABLE + 24 * slot
    kind, ln, z1, z2, ptr = struct.unpack("<IIIIQ", img.cur(d, 24))
    if (kind, ln, z1, z2, ptr) != (0x100, old_len, 0, 0, data_va):
        raise PatchError(f"slot {slot:#x}: descriptor {kind:#x},{ln},{ptr:#x} != expected {old_len},{data_va:#x}")
    if Z52_BLOB[0] <= ptr < Z52_BLOB[1]:
        raise PatchError(f"slot {slot:#x}: data in the z52 XIP blob")
    old = img.cur(ptr, ln)
    if _sha(old) != old_sha:
        raise PatchError(f"slot {slot:#x}: old PNG sha256 mismatch (stock art expected)")
    if len(png) > ln:
        raise PatchError(f"slot {slot:#x}: {tag} ({len(png)} B) does not fit {ln} B")
    img.patch(GROUP, f"W4C-PNG-{slot:04X}", ptr, png + bytes(ln - len(png)), before=old,
              desc=f"{tag} in place at slot {slot:#x} ({len(png)} B, +{ln - len(png)} zero bytes)")
    img.patch(GROUP, f"W4C-LEN-{slot:04X}", d + 4, _u32(len(png)), before=_u32(ln), desc=f"slot {slot:#x} descriptor len {ln} -> {len(png)}")


def _shared_data(img, specs):
    """no other descriptor's data overlaps a target slot's data (table walked over all 0x18FC records)."""
    tab = img.cur(TABLE, 24 * 0x18FC)
    spans = [struct.unpack_from("<IIIIQ", tab, 24 * i) for i in range(0x18FC)]
    bad = []
    for slot, ln, va, _ in specs:
        for j, (_, l2, _, _, p2) in enumerate(spans):
            if j != slot and p2 < va + ln and va < p2 + l2:
                bad.append((hex(slot), hex(j)))
    if bad:
        raise PatchError(f"target slot data shared: {bad}")


def apply_w4c(img, L) -> dict:
    assert L.name == "merged"
    p169, pog = load_169(), load_og_menu()
    _shared_data(img, [s for r in PLAN169 for s in r[6:8]] + [r[4] for r in PLANOG])
    # ---- A: 6K 16:9 osd64 / imenu68
    for q, fps, idx, pos, f_osd, f_im, s_osd, s_im in PLAN169:
        _png_in_place(img, f"icons6k {f_osd}", s_osd, p169[f_osd])
        _png_in_place(img, f"icons6k {f_im}", s_im, p169[f_im])
        o_old, i_old = OLD169[idx]
        img.patch(GROUP, f"W4C-PAIR-{idx:02X}", PAIR6 + 4 * idx, _u16(s_osd[0]) + _u16(s_im[0]),
                  before=_u16(o_old) + _u16(i_old), desc=f"LV pair[{idx:#x}] 6K 16:9 {q}{fps}: {o_old:#x}/{i_old:#x} -> {s_osd[0]:#x}/{s_im[0]:#x}")
        t = lma(TILE) + 24 * idx
        if img.cur(t, 8) != _u32(idx) + _u32(1):
            raise PatchError(f"tile list row {idx:#x} is not {{idx, 1}}")
        img.patch(GROUP, f"W4C-TILE-{idx:02X}", t + 8, _u32(s_osd[0]), before=_u32(o_old),
                  desc=f"i-menu tile state[{idx:#x}] 6K 16:9 {q}{fps}: {o_old:#x} -> {s_osd[0]:#x}")
        pr = lma(POPUP[q]) + 24 * pos
        if img.cur(pr, 8) != _u32(pos) + _u32(1):
            raise PatchError(f"pop-up {q} row {pos} is not {{pos, 1}}")
        img.amend(GROUP, f"W4C-POPUP-{q}{pos}", pr + 8, _u32(s_osd[0]), before=_u32(o_old),
                  desc=f"i-menu pop-up {q} row {pos} (6K 16:9 {fps}p): {o_old:#x} -> {s_osd[0]:#x}")
        img.amend(GROUP, f"W4C-DISP-{q}{pos}", lma(DISP[q]) + 2 * pos, _u16(s_osd[0]), before=_u16(o_old),
                  desc=f"DISP {q} [{pos}] (6K 16:9 {fps}p): {o_old:#x} -> {s_osd[0]:#x}")
    # ---- B: 6K 3:2 OG menu72
    for q, fps, m169, f, spec in PLANOG:
        _png_in_place(img, f"6K OG menu72 {f}", spec, pog[f])
    # ---- C: cave + 2 hook words
    words = cave_words()
    code = struct.pack(f"<{len(words)}I", *words)
    assert CAVE_VA + len(code) <= CAVE_RUN_END
    got = [m for _, m, _ in fwlib.disasm_check(CAVE_VA, code)]
    if got != CAVE_MNEMONICS:
        raise PatchError(f"cave disasm {got}")
    img.patch(GROUP, "W4C-CAVE", CAVE_VA, code, before=bytes(len(code)),
              desc=f"cave_menu_icon: ui.icon_idx(w0 icon, x1 {MENU_TAB:#x}, w2 {WHERE_MENU}) then b {SET_ICON:#x}")
    for va, role in SITES.items():
        img.patch(GROUP, f"W4C-SITE-{va:08X}", va, fwlib.enc_bl(va, CAVE_VA), before=fwlib.enc_bl(va, SET_ICON),
                  desc=f"{role}: bl {SET_ICON:#x} -> bl cave_menu_icon {CAVE_VA:#x}")
    return {"w4c_cave_menu_icon": CAVE_VA, "w4c_png": 18, "w4c_words": 32}


def allow(img) -> list:
    """G7 allow-list: every byte the W4c group writes."""
    return [(int(r["va"], 16), int(r["va"], 16) + r["bytes"]) for r in img.receipt if r["group"] == GROUP]
