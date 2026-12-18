"""icons.py: Open Gate frame-size icons (MERGE-PLAN §8, HOOKS-PLAN §4.4/§4.6, research/R4-og-icons.md, R4-icon-map.json).

v2 (FW-B): + 12 6K 3:2 OG osd64/imenu68 PNGs (pair index 4..9, in place) + the 6 6K 16:9 menu72 PNGs of
merged/assets/icons6k (rows 0x300D..F; the 12 osd64/imenu68 6K 16:9 PNGs failed Gate G-ICON and are NOT written: 6K 16:9
LV / i-menu reuse the 6K OG art) + icon cave v2 (calls slot 35 `ui.icon_idx` at both hooks).
apply_icons(img, L, syms): 18 PNG writes (in place into impossible-format slots, zero-filled to the old length) + 18
descriptor lengths, 12 Video-menu words, 12 pop-up/DISP words (6 pop-up u32 + 6 DISP u16; amend() over OG's C1-I3012/13
and FIX3 T-TICON-H/N, T-STRIP-IH/IN), the icon cave (linked at L.icon_va) and its two hook words.
Requires group "og" to have been applied first (the amended words belong to it). `syms` receives the cave symbols.
"""
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "merged")]
import layout as LC                                    # noqa: E402
from fwlib import PatchError, disasm_check, enc_b, link, sha256   # noqa: E402

GROUP = "icons"
ARTWORK_ROOT = Path(os.environ.get("ZF_C301_ARTWORK_ROOT", ROOT))
ICON_DIR = ROOT / "inputs/og-icons/opengate_icons"
ICON_INPUT = ARTWORK_ROOT / ICON_DIR.relative_to(ROOT)
SRC = ROOT / "merged/src/og_icon_cave.S"
TABLE = 0x4311B9B0                                     # PNG descriptor table, 24 B records {kind, len, 0, 0, u64 data_va}
MENU_ROWS = 0x42A1DF70                                 # 12 B rows {iid, iconH, iconN}, first iid 0x300B
MODE_ICON = {0x3011: 0x42A1DC6C, 0x3012: 0x42A1DC84, 0x3013: 0x42A1DC9C}   # mode table icon72 (High)
ROW_DESC = {0x3011: 0x439E3A54, 0x3012: 0x439E3A80, 0x3013: 0x439E3AAC}    # row descriptor +0x14 (High)
POPUP = {"H": 0x4495CF48, "N": 0x4495D110}             # 24 B {pos, 1, icon}
DISP = {"H": 0x44987758, "N": 0x4498777E}              # u16 lists
ICONS6K_DIR = ROOT / "merged/assets/icons6k"
from slots import HK_BASE as HK_VENEER_BASE, veneer_va    # noqa: E402  (merged/slots.py, FW-A)
SLOT_ICON_IDX = 35
HK_ICON_IDX = veneer_va("ui.icon_idx")                 # 0x401E7D78
ICON_CAVE_SIZE = 212                                  # HOOKS-PLAN §4.4: 0x401E7B80..0x401E7C54
HOOK_LV_BEFORE = bytes.fromhex("0849208b")             # add x8,x8,w0,uxtw #2
HOOK_TILE_BEFORE = bytes.fromhex("35fdff17")           # b 0x404E6C20

# (quality, fps, menu row, pos, new index, [(slot, file, old_len, old_sha256, data_va) menu72, osd64, imenu68],
#  menu before, popup/DISP before (FIX7 twin icon))
PLAN = [
    ("H", 30, 0x3011, 6, 0x02, 0x1635, 0x15E3, [
        (0x1642, "06_menu72_0x1635.png", 798, "8783284c8478eb96d2c08c0d59dd61733417540b4c78c5b11cf11056fb8241c9", 0x4306E846),
        (0x1609, "24_osd64_0x15f1.png", 730, "47a4f2ce7701f08551de238c60bfa638f304050669236f32bc2c9eede8bad671", 0x430655E5),
        (0x160A, "25_imenu68_0x15f2.png", 914, "a978f3c60f30d5a00ac68aa77e5a0a024920917bc3cdb5feb52bc1944e76ec64", 0x430658BF)]),
    ("N", 30, 0x3011, 6, 0x03, 0x16D9, 0x15E5, [
        (0x1669, "09_menu72_0x16d9.png", 727, "680baf9af05fddb4cab25a793afd9c4b39399bdbc0acf9827da1f80794c75383", 0x43084510),
        (0x1619, "26_osd64_0x16cf.png", 692, "0baab2289551c79e357abc08886c2d5cc8a9455a4c4fa56a406a8921c6065fc2", 0x43067FB7),
        (0x161A, "27_imenu68_0x16d0.png", 838, "2aa3275f13c8ccdc9ecddd492bc55e2fac4ee3543ad92bc8bdba064d7df59399", 0x4306826B)]),
    ("H", 25, 0x3012, 7, 0x18, 0x1633, 0x15DF, [
        (0x162A, "07_menu72_0x1633.png", 789, "97f2aac29202cb57a0637cdca22d07cc32dc474b32232c22a652f9249aa672b8", 0x4306AAD0),
        (0x1601, "28_osd64_0x15ef.png", 643, "6d4adcd73bb3431a238e67d0ff61b9219152c4bb8a10495b06d552c93b049455", 0x43063CC9),
        (0x1602, "29_imenu68_0x15f0.png", 812, "69c504b79ec6078375c253ddc04a1877bf7969a54311729b05b2337e7a7db610", 0x43063F4C)]),
    ("N", 25, 0x3012, 7, 0x19, 0x16DA, 0x15E1, [
        (0x16D8, "10_menu72_0x16da.png", 716, "703c208c0ee59a1be81be2f858ecde03448388bf2bfaa63829b11746a04c35a1", 0x4308F494),
        (0x16D3, "30_osd64_0x16cd.png", 607, "fca61059db5443eb82fa1b353c99a822e6cba4d3c64e0f52eb4f65196e1647e4", 0x4308EB49),
        (0x16D4, "31_imenu68_0x16ce.png", 736, "8fe19d57f8b9ae4e2b7bfedf36e49c72b5ad331320c71c3631e3372cdbf7b270", 0x4308EDA8)]),
    ("H", 24, 0x3013, 8, 0x1A, 0x1631, 0x15DB, [
        (0x1629, "08_menu72_0x1631.png", 709, "56483a67199ea3729e2607b3218de5619d116f5bbe967f4a96fc7a480753c3aa", 0x4306A80B),
        (0x15FF, "32_osd64_0x15eb.png", 612, "a449c6ca80c1086d3ff6f6c0aa931212dedb74dff3c35dd3f148807fe4a812fa", 0x43063752),
        (0x1600, "33_imenu68_0x15ec.png", 787, "f834ca32fe70775b90f060248b76be509739b576172d4d7c7aff7321314b8729", 0x430639B6)]),
    ("N", 24, 0x3013, 8, 0x1B, 0x1636, 0x15DD, [
        (0x16D7, "11_menu72_0x1636.png", 642, "480386c6378f7487fb0389b7069d63e9a619018147e0e4c4e05cc5a7656a6cfa", 0x4308F212),
        (0x16D1, "34_osd64_0x15ed.png", 579, "d6ecf4d40b80b09fbb136c9cc571be76d82cdd8fcfdac4d3dadeafd3c3ada599", 0x4308E641),
        (0x16D2, "35_imenu68_0x15ee.png", 709, "b8d90cc3bc5c2def30f65beaec09f2f79c7eed260bb55f235123b433d6c3a9d2", 0x4308E884)]),
]
# 6K 3:2 OG (HOOKS-PLAN §4.6): (quality, fps, pair idx, osd64 slot-spec, imenu68 slot-spec), spec = (slot, file, old_len, old_sha, data_va).
# Slots are the stock 6K 3:2 pair/tile entries (masters 4..9), so no code is needed; no menu row (6K OG has none).
PLAN6 = [
    ("H", 30, 4, (0x1607, "12_osd64_0x1607.png", 768, "e05fbc2e82ac7fd8ffa81f2434c75801ae9bba14be50d9fee3e70d23f49ca418", 0x43064F3F),
                 (0x1608, "13_imenu68_0x1608.png", 934, "bd36b2523919c3bb8166f1c7e359e99da1c400517528f0c815c697c8fa3f7fbf", 0x4306523F)),
    ("N", 30, 5, (0x1617, "14_osd64_0x1617.png", 724, "e8b69f3688a280b1a401fa1c8bc81f90af4fe4d376055cf27d3f022d70a5334f", 0x43067974),
                 (0x1618, "15_imenu68_0x1618.png", 879, "0896c5b683e41e6761e58d42cafd03acef66688431398c41634dbe8cc778a44a", 0x43067C48)),
    ("H", 25, 6, (0x1605, "16_osd64_0x1605.png", 729, "8f678b39c99c3e608edef160939fd805e99c52f571f2d89450fc6ff1514b2713", 0x430648D0),
                 (0x1606, "17_imenu68_0x1606.png", 918, "a868fe7e5c207c1afd4485eb1c57a022256b3bb969047501e8a4ffff5f52b672", 0x43064BA9)),
    ("N", 25, 7, (0x1615, "18_osd64_0x1615.png", 694, "9308a84653d1768f72dd00aabb181d4f3ed86c10ea6fea1920e612fbfc9dbe00", 0x43067368),
                 (0x1616, "19_imenu68_0x1616.png", 854, "47420de5062911ae2fd1052d6cb0741889f33cadc54799d74ea2f0a3cb7a7e54", 0x4306761E)),
    ("H", 24, 8, (0x1603, "20_osd64_0x1603.png", 716, "9fac35eb5a21ee0bc42dd4cafa000df6f5a548fbed8ae52366f1ee8af29a2bb4", 0x43064278),
                 (0x1604, "21_imenu68_0x1604.png", 908, "747a09f148a1cf104470c692cb70ce17e44ce27cc5098f31fad3e9bdf6ca9be6", 0x43064544)),
    ("N", 24, 9, (0x1613, "22_osd64_0x1613.png", 678, "d47f34a6d1432192d0853c205e87e2805874d6bad78032b44283112a88d24b01", 0x43066D87),
                 (0x1614, "23_imenu68_0x1614.png", 827, "10285683d4ffc4835d3325b35be1b17b8f11646d9c64e49d7c6bbd20c0f0988a", 0x4306702D)),
]
# 6K 16:9 menu72 (rows 0x300D..F; menu words already point at these slots): slot -> (old_len, old_sha, data_va)
SLOTS6K_MENU = {
    0x1641: (833, "3ed41847456852177344c579f04104684580474bfb35dcb5c6e0111f6b624b87", 0x4306E505),
    0x1640: (788, "31b7787ed055907b314a679f27c32ffb13906a9564cbef0039255820720460a6", 0x4306E1F1),
    0x163F: (761, "9818731bfabd5eef0873ba0c053407944a4146a2d649e78dd60827862211dbd6", 0x4306DEF8),
    0x1668: (763, "0ddb56fa49107a22d32652abdc809f31ee88dcf5c8c64e9195fac9761acdc697", 0x43084215),
    0x1667: (720, "2cd55abf2c1fe9df55194aab38bc5ebf6e56d8be995dca38cb1863d3942f8ac5", 0x43083F45),
    0x1666: (691, "27efdb81c2293a11b4b6b591fecfbe7158019f5a39709bb7c5554a9718ae2d2b", 0x43083C92),
}
# Menu words already patched by OG (C1-I3012 = 0x42A1DFCC, C1-I3013 = 0x42A1DFD8): amend. All other menu words: patch.
OG_OWNED_MENU = {0x42A1DFCC, 0x42A1DFD8}


def _u32(n):
    return struct.pack("<I", n)


def _u16(n):
    return struct.pack("<H", n)


def load_pngs() -> dict:
    """The 18 PNGs, each sha256-checked against the manifest (determinism of the generator output)."""
    man = {i["file"]: i for i in json.loads((ICON_DIR / "manifest.json").read_text())["icons"]}
    out = {}
    for plan in PLAN:
        for _, f, *_ in plan[7]:
            b = (ICON_INPUT / f).read_bytes()
            if sha256(b) != man[f]["sha256"] or len(b) != man[f]["bytes"]:
                raise PatchError(f"{f}: sha256/length differs from manifest.json")
            out[f] = b
    return out


def load_pngs6() -> dict:
    """6K 3:2 OG PNGs (same manifest.json as the 4K set), sha256-checked."""
    man = {i["file"]: i for i in json.loads((ICON_DIR / "manifest.json").read_text())["icons"]}
    out = {}
    for _, _, _, *specs in PLAN6:
        for _, f, *_ in specs:
            b = (ICON_INPUT / f).read_bytes()
            if sha256(b) != man[f]["sha256"] or len(b) != man[f]["bytes"]:
                raise PatchError(f"{f}: sha256/length differs from manifest.json")
            out[f] = b
    return out


def load_pngs6k_menu() -> dict:
    """Return the six checked 6K 16:9 menu72 icons; missing input is fatal.
    Only menu72 is used: osd64/imenu68 did not pass Gate G-ICON."""
    mf = ICONS6K_DIR / "manifest.json"
    if not mf.exists():
        raise PatchError(f"required 6K icon manifest is absent: {mf}")
    man = json.loads(mf.read_text())
    if not man["gate_G_ICON"]["menu72_fit"]:
        raise PatchError("icons6k manifest: menu72 does not fit")
    out = {}
    for i in man["icons"]:
        if i["kind"] != "menu72":
            continue
        b = (ARTWORK_ROOT / ICONS6K_DIR.relative_to(ROOT) / i["file"]).read_bytes()
        if sha256(b) != i["sha256"] or len(b) != i["png_len"]:
            raise PatchError(f"{i['file']}: sha256/length differs from icons6k manifest")
        out[int(i["slot"], 16)] = b
    if set(out) != set(SLOTS6K_MENU):
        raise PatchError(f"icons6k manifest menu72 slots {sorted(map(hex, out))} != expected")
    return out


def _png_in_place(img, slot, f, png, old_len, old_sha, data_va):
    d = TABLE + 24 * slot
    kind, ln, z1, z2, ptr = struct.unpack("<IIIIQ", img.cur(d, 24))
    if (kind, ln, z1, z2, ptr) != (0x100, old_len, 0, 0, data_va):
        raise PatchError(f"slot {slot:#x}: descriptor {kind:#x},{ln},{ptr:#x} != expected {old_len},{data_va:#x}")
    old = img.cur(ptr, ln)
    if sha256(old) != old_sha:
        raise PatchError(f"slot {slot:#x}: old PNG sha256 mismatch (stock art expected)")
    if len(png) > ln:
        raise PatchError(f"slot {slot:#x}: {f} ({len(png)} B) does not fit {ln} B")
    img.patch(GROUP, f"ICON-PNG-{slot:04X}", ptr, png + bytes(ln - len(png)), before=old,
              desc=f"{f} in place at slot {slot:#x} (+{ln - len(png)} zero bytes)")
    img.patch(GROUP, f"ICON-LEN-{slot:04X}", d + 4, _u32(len(png)), before=_u32(ln), desc=f"descriptor len {ln} -> {len(png)}")


def apply_icons(img, L, syms: dict, workdir=None, report=None) -> dict:
    if L.icon_va is None:
        raise PatchError(f"layout {L.name} has no icon cave")
    pngs = load_pngs()
    new_idx = {}
    for q, fps, row, pos, idx, menu_old, twin, slots in PLAN:
        (m_slot, m_f, *_), (o_slot, *_), (i_slot, *_) = slots
        new_idx[(q, fps)] = (idx, m_slot, o_slot, i_slot)
        # --- 3 PNGs + descriptor lengths
        for slot, f, old_len, old_sha, data_va in slots:
            _png_in_place(img, slot, f, pngs[f], old_len, old_sha, data_va)
        # --- Video menu word (High at +4, Normal at +8 of the 12 B row)
        w = MENU_ROWS + 12 * (row - 0x300B) + (4 if q == "H" else 8)
        (img.amend if w in OG_OWNED_MENU else img.patch)(
            GROUP, f"ICON-MENU-{row:04X}{q}", w, _u32(m_slot), before=_u32(menu_old), desc=f"menu icon table row {row:#x} {q}")
        if q == "H":
            for tag, va in (("MODE", MODE_ICON[row]), ("DESC", ROW_DESC[row])):
                img.patch(GROUP, f"ICON-{tag}-{row:04X}", va, _u32(m_slot), before=_u32(menu_old), desc=f"{tag} icon72 row {row:#x}")
        # --- pop-up tile + DISP strip (replace FIX3 twin words)
        img.amend(GROUP, f"ICON-POPUP-{q}{pos}", POPUP[q] + 24 * pos + 8, _u32(o_slot), before=_u32(twin), desc=f"pop-up {q} pos {pos}")
        img.amend(GROUP, f"ICON-DISP-{q}{pos}", DISP[q] + 2 * pos, _u16(o_slot), before=_u16(twin), desc=f"DISP strip {q} [{pos}]")
    # --- 6K 3:2 OG osd64/imenu68 (pair index 4..9, in place)
    pngs6 = load_pngs6()
    for q, fps, pidx, *specs in PLAN6:
        for slot, f, old_len, old_sha, data_va in specs:
            _png_in_place(img, slot, f, pngs6[f], old_len, old_sha, data_va)
    # --- 6K 16:9 menu72 (FW-C art)
    m6k = load_pngs6k_menu()
    for slot, png in sorted(m6k.items()):
        old_len, old_sha, data_va = SLOTS6K_MENU[slot]
        _png_in_place(img, slot, f"icons6k menu72 {slot:#x}", png, old_len, old_sha, data_va)
    if report is not None:
        report.update(png_6k_og=len(PLAN6) * 2, png_6k169_menu72=len(m6k), png_6k169_osd_imenu=0)
    # --- cave + hooks
    wd = Path(workdir) if workdir else ROOT / "out" / "u6-link"
    bins, s = link(SRC, L.icon_va, {"LV_RESUME": LC.ICON_LV_RESUME, "TILE_LOOKUP": LC.ICON_TILE_LOOKUP, "HK_ICON_IDX": HK_ICON_IDX}, workdir=wd, tag="og_icon_cave")
    cave = bins["all"]
    if len(cave) > ICON_CAVE_SIZE:
        raise PatchError(f"icon cave {len(cave)} B exceeds {ICON_CAVE_SIZE} B")
    cave += bytes(ICON_CAVE_SIZE - len(cave))
    if len(cave) != L.icon_size:
        raise PatchError(f"icon cave {len(cave)} B != layout {L.icon_size}")
    disasm_check(L.icon_va, cave[:s["og_icon_idx_map"] - L.icon_va])   # code part only (map bytes follow)
    img.patch(GROUP, "ICON-CAVE", L.icon_va, cave, before=bytes(len(cave)), desc="og_icon_cave (cave_og_icon_lv/tile + og_icon_idx_map)")
    img.patch(GROUP, "ICON-HOOK-LV", LC.HOOK_ICON_LV, enc_b(LC.HOOK_ICON_LV, s["cave_og_icon_lv"]), before=HOOK_LV_BEFORE, desc="LV OSD pair-index hook")
    img.patch(GROUP, "ICON-HOOK-TILE", LC.HOOK_ICON_TILE, enc_b(LC.HOOK_ICON_TILE, s["cave_og_icon_tile"]), before=HOOK_TILE_BEFORE, desc="i-menu tile getter hook")
    syms.update({k: v for k, v in s.items() if k.startswith(("cave_og_icon", "og_icon"))})
    return new_idx
