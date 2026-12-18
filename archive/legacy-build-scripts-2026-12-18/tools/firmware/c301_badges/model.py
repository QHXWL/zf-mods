"""Badge mapping contract for the Zf C3.01 release chain.

Sources (all read-only, hashes pinned in :mod:`preimage`):
  * ZR 2.00 donor EG ``eg2210_0200i0.b`` -- Log3G10 PNG ids 0x1B69/0x1B6A.
  * Merged video lane ``merged/src/video_badges.S`` -- quality pair tables.
  * Merged video lane ``merged/icons.py`` -- 4K-OG / 6K slot plans.
  * Z52 N-RAW lane ``nraw/build_zf_nraw_z52.py`` -- 36 Z5II 4.0K records.
"""
from __future__ import annotations

EG_BASE = 0x40160000
EG_SIZE = 79_144_343

# Verified chain bespoke bases (see preimage.BASES).
E4C9_SHA256 = "e4c9f54d4561bce572bd11a93d07aa90f02b1911c5db9731e88571e0752b11b9"
R10_SHA256 = "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a"
ZR_SHA256 = "3816aedfb282d43a789621a7ace741ef3c2696ea318c35a29f2fdac214682978"
ZR_SIZE = 89_067_221
ZR_PNG_TABLE = 0x43423BD0

# --- Log3G10 tone badge: stock-id reuse, no virtual number -----------------
# Stock Zf descriptors 0x0A7C (64x32 fill) / 0x0A7D (68x36 outline) are the
# [N-LOG] badges.  Repointing them at the ZR [Log3G10] PNGs makes every
# consumer that asks for those ids (LV/OSD, playback, HDMI, i-Menu/Info,
# tone-mode strip) draw Log3G10, in place of N-Log.  Neighbours 0x0A7A/0x0A7B
# are a different tone family and must not be touched.
LOG_FILL_ID = 0x0A7C
LOG_OUTLINE_ID = 0x0A7D
LOG_FILL_SHA256 = "9e2408674e16f4dadac4aaafdf135f8aae5c57a7c754a7e3acc0d8e78ae64899"
LOG_OUTLINE_SHA256 = "e91bc3ab57f106095754719601c2acaec5ea3924733e6277339222585fe7e7e1"
LOG_ZR_FILL_ID = 0x1B69
LOG_ZR_OUTLINE_ID = 0x1B6A
LOG_DESC_VA = {LOG_FILL_ID: 0x4312B550, LOG_OUTLINE_ID: 0x4312B568}  # 0x4311B9B0 + id*24
LOG_CAVE_VA = 0x401EE000
LOG_CAVE_END = 0x401F0000
LOG_STOCK = {  # id: (len, ptr, sha256 prefix-full)
    LOG_FILL_ID: (581, 0x42E68F0F,
                  "40916584500fcd061bbfc9f25d5f34df6be394a63ac26584d27f34576fc55335"),
    LOG_OUTLINE_ID: (809, 0x42E69154,
                     "44c6b91d2f3741f70843f25f951a1b452451af5438453a739484fbc826d9b2ba"),
}

PNG_TABLE = 0x4311B9B0

# --- File-type parent-summary badge (ft-indexed) ----------------------------
# Consumer 0x4057CFA4..0x4057CFD4: w0 = prop_get(0x06000E07); w8 = w0-1;
# cmp w8,#5 / b.hi -> fallback mov w1,#0x128D at 0x4057CFCC; else
# w1 = u32[0x42A1FA50 + 4*w8]; bl menu-set-icon 0x40400458.
FT_ICON_TABLE = 0x42A1FA50
FT_ICON_ENTRIES = (0x128C, 0x128D, 0x128E, 0x128F, 0x1644, 0x1645)
FT_NAMES = ("H.264 8-bit", "H.265 8-bit", "H.265 10-bit",
            "ProRes 422", "ProRes RAW", "N-RAW")
FT_BOUND_VA = 0x4057CFAC       # cmp w8,#5  (0x7100151F) -- unchanged by this lane
FT_SUB_VA = 0x4057CFA8         # sub w8,w0,#1 (0x51000408)
FT_FALLBACK_VA = 0x4057CFCC    # mov w1,#0x128D (0x528251A1)
FT7_SLOT_VA = FT_ICON_TABLE + 24
# The isolated R3D lane widens the bound to #6 and writes 0x7120 here.
# This lane asserts the slot stays 0 in both supported bases.
R3D_VIRTUAL_ID = 0x7120        # never installed by this lane

# --- Quality badges ----------------------------------------------------------
# Pair encoding is the merged lane's: (plain, starred).  Selection logic
# mirrors video_badges.S QUALITY_REMAP and test_native_raw_quality:
#   ft5 ProRes RAW : RAW carrier bit 0 -> starred (HQ), 1 -> plain (Standard)
#   ft4 ProRes 422 : grade 0 (HQ) / 1 (422) -> starred, 2 (LT) / 3 (Proxy) -> plain
#   ft6 N-RAW      : tier 0 (High) / 1 (Fine) -> starred, 2 (Normal) / 3 (Basic) -> plain
PRAW_PAIRS = (
    (0x1630, 0x162F), (0x162E, 0x162D), (0x162C, 0x162B),
    (0x163C, 0x163B), (0x163A, 0x1639), (0x1638, 0x1637),
    (0x15E5, 0x15E3), (0x15E6, 0x15E4), (0x15E1, 0x15DF), (0x15E2, 0x15E0),
    (0x15DD, 0x15DB), (0x15DE, 0x15DC), (0x15FD, 0x15FB), (0x15FE, 0x15FC),
    (0x15F9, 0x15F7), (0x15FA, 0x15F8), (0x15F5, 0x15F3), (0x15F6, 0x15F4),
    (0x1669, 0x1642), (0x16D8, 0x162A), (0x16D7, 0x1629),
    (0x1619, 0x1609), (0x161A, 0x160A), (0x16D3, 0x1601), (0x16D4, 0x1602),
    (0x16D1, 0x15FF), (0x16D2, 0x1600),
)
PR422_PAIRS = (
    (0x10F0, 0x10EF), (0x10F2, 0x10F1), (0x10F4, 0x10F3),
    (0x1346, 0x1263), (0x1347, 0x1264),
    (0x114C, 0x114B), (0x114E, 0x114D),
    (0x0761, 0x075F), (0x0762, 0x0760), (0x0765, 0x0763), (0x0766, 0x0764),
    (0x0769, 0x0767), (0x076A, 0x0768),
    (0x0AC4, 0x09FD), (0x0AC5, 0x09FF), (0x0AC6, 0x09FE), (0x0AC7, 0x0A00),
    (0x0583, 0x0585), (0x0584, 0x0586), (0x0587, 0x0589), (0x0588, 0x058A),
    (0x0806, 0x0804), (0x0807, 0x0805), (0x080A, 0x0808), (0x080B, 0x0809),
    (0x0CE3, 0x0CE4), (0x0CE5, 0x0CE6), (0x0CE7, 0x0CE8), (0x0CE9, 0x0CEA),
    (0x0CEB, 0x0CEC),
)
# N-RAW popup/DISP lists (6 entries: 30/25/24p x FX/DX order per icons.py).
NRAW_STARRED = (0x15E3, 0x15DF, 0x15DB, 0x15FB, 0x15F7, 0x15F3)
NRAW_PLAIN = (0x15E5, 0x15E1, 0x15DD, 0x15FD, 0x15F9, 0x15F5)
NRAW_STAR_LIST_VA = 0x4495CF48
NRAW_PLAIN_LIST_VA = 0x4495D110
NRAW_NAMES = ("High", "Fine", "Normal", "Basic")

# r10 badge block (merged lane, Window-2 0x408D5200..0x408D6000).
BADGE_BLOCK_VA = 0x408D5200
BADGE_HOOKS = {  # site VA -> stub VA in r10
    0x40338A5C: 0x408D5200,   # badge_icon_idx
    0x40338B1C: 0x408D5294,   # badge_icon_val
    0x40338AC8: 0x408D5324,   # badge_icon_indirect
    0x40400458: 0x408D53B0,   # badge_menu_set_icon
    0x404E4F60: 0x408D543C,   # badge_praw_imenu
    0x405767A0: 0x408D546C,   # badge_fs_menu_icons
}
PAIR_TABLE_VA = {"praw_quality_pairs": 0x408D54D0, "pr422_quality_pairs": 0x408D5540}
PRAW_IMENU_PLAIN_VA = 0x408D55BC
FS_MENU_TABLE_VA = {"praw_fs_menu_pairs": 0x408D55F0, "pr422_fs_menu_pairs": 0x408D5620}
COPY_END_VA = 0x41147D80      # mov x8,#imm16 ; stock 0x3EF0, r10 0x7000

# Carriers read by the r10 remapper (RAM, written by the qmenu lane; absent
# as writers in the standalone e4c9 base -- see REPORT).
FT_SLOT_RAM = 0x0A03E4DFE4    # prop 0x06000E07 backing byte
GRADE_RAM = 0x0A02BC5FE5      # ProRes 422 grade
TIER_RAM = 0x0A02BC5FE4       # N-RAW tier
RAW_RAM = 0x0A02BC5FE7        # ProRes RAW HQ/Standard bit

# --- 4.0K Z52/Z5II records (36) ---------------------------------------------
# Zf lid -> Z5II lid, per nraw/build_zf_nraw_z52.py icon_mapping.
Z52_4K_MAP = (
    (0x162F, 0x1836), (0x1630, 0x1837), (0x162D, 0x1838), (0x162E, 0x1839),
    (0x162B, 0x183A), (0x162C, 0x183B), (0x163B, 0x1836), (0x163C, 0x1837),
    (0x1639, 0x1838), (0x163A, 0x1839), (0x1637, 0x183A), (0x1638, 0x183B),
    (0x15E3, 0x1870), (0x15E4, 0x1871), (0x15E5, 0x1872), (0x15E6, 0x1873),
    (0x15DF, 0x186C), (0x15E0, 0x186D), (0x15E1, 0x186E), (0x15E2, 0x186F),
    (0x15DB, 0x1868), (0x15DC, 0x1869), (0x15DD, 0x186A), (0x15DE, 0x186B),
    (0x15FB, 0x1870), (0x15FC, 0x1871), (0x15FD, 0x1872), (0x15FE, 0x1873),
    (0x15F7, 0x186C), (0x15F8, 0x186D), (0x15F9, 0x186E), (0x15FA, 0x186F),
    (0x15F3, 0x1868), (0x15F4, 0x1869), (0x15F5, 0x186A), (0x15F6, 0x186B),
)

# --- Open-Gate in-place slots (icons.py PLAN / PLAN6 / SLOTS6K_MENU) -------
# (slot, kind) -- PNG data lives in the stock slot allocation in r10;
# descriptor length is shortened in place.  6K 16:9 OSD/i-Menu did not pass
# Gate G-ICON and deliberately reuses the 6K OG art (icons.py header).
OG_4K_SLOTS = (0x1642, 0x1609, 0x160A, 0x1669, 0x1619, 0x161A,
               0x162A, 0x1601, 0x1602, 0x16D8, 0x16D3, 0x16D4,
               0x1629, 0x15FF, 0x1600, 0x16D7, 0x16D1, 0x16D2)
OG_6K32_SLOTS = (0x1607, 0x1608, 0x1617, 0x1618, 0x1605, 0x1606,
                 0x1615, 0x1616, 0x1603, 0x1604, 0x1613, 0x1614)
MENU_6K169_SLOTS = (0x1641, 0x1640, 0x163F, 0x1668, 0x1667, 0x1666)


def starred_for(feature: str, grade: int) -> bool:
    """Quality selection, mirroring QUALITY_REMAP (video_badges.S)."""
    if feature == "praw":
        return (grade & 1) == 0            # 0=HQ starred, 1=Standard plain
    if feature == "pr422":
        return grade < 2                   # 0=HQ,1=422 starred; 2=LT,3=Proxy plain
    if feature == "nraw":
        return grade < 2                   # 0=High,1=Fine starred; 2=Normal,3=Basic plain
    raise ValueError(feature)


def icon_for(pairs, feature: str, grade: int, any_id: int) -> int:
    """Return the remapped catalog id for either twin (plain or starred)."""
    want_star = starred_for(feature, grade)
    for plain, starred in pairs:
        if any_id in (plain, starred):
            return starred if want_star else plain
    return any_id
