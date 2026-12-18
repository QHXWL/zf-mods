#!/usr/bin/env python3
"""Checked preimages for the Zf C3.01 custom-button (Fn hold+dial) popup.

Scope (read-only): the surfaces a user reaches by pressing/holding a
customisable button in Live View, traced in
``zf-fw/build/zf-c301-release-20261208/quickmenu-re-r1/REPORT.md``:

* role catalogs photo page ``0x22A`` (133 rows) / movie page ``0x23E``
  (96 rows) and the role-code table ``0x42A0FC98``;
* per-button assignment bank tables ``0x42A106E0`` (photo) /
  ``0x42A107B0`` (movie) -- entry ``{button_item, label_tid, icon, prop}``;
* the commit handler ``0x40541C94`` (photo) -- not a patch site here, only
  its role-table/bank-table loads are checked;
* Release-mode LV dial popup: LCD builder ``0x40463E64`` / EVF builder
  ``0x4049CE90``, shared icon strip ``0x0A028B7480`` (7 x u16), shared text
  table ``0x0A028B74AC`` (7 x u32, CL subtexts at ``0x0A028B74C8``,
  self-timer subtexts at ``0x0A028B74E4``), identity lookup
  ``0x437FC108`` (7 x {u32,u32}), grey table ``0x437FD90C`` (7 x u32);
* Release i-menu sub-strip: text table ``0x0A02885240`` (7 x 24 B),
  icon table ``0x0A02885470`` (7 x 24 B), banner/widget descriptors;
* image-area Fn/Info builder entry ``0x404F425C`` and dial loop
  ``0x404F499C`` (code sites only; the relocated-table patch itself is
  owned by ``tools/firmware/c301_stills/quick.py``);
* d3 i-menu tile handler ``0x40537398`` (stock prop-table write).

``0x6C6``/``0x6C7`` are *not* pages: they are event-tab sentinel/class
values (see ``menu_audit/integrity_v2.py``: "0x6C6 sentinel = in-place
action", "0x6C7 is outside the live registry").  No page ``0x6C7``
exists in either registry model (stock catalog scan max page
``0x5A9``; integrity_v2 v2-layout max ``0x599``).

This module never writes an EG.  ``spec.py`` emits the exact patch plan
for the one unowned extension (Release popup 7 -> 9) once the untraced
widget-commit handler is proven; see the report's blocker list.
"""
from __future__ import annotations

import struct
from pathlib import Path

EG_BASE = 0x40160000
EG_SIZE = 79_144_343
DATA_DELTA = 0x9FE091000  # .data VMA 0x0A02808000 at file offset 0x04777000

# --- role catalogs -------------------------------------------------------
PAGE_REGISTRY = 0x449D2400
PAGE_STRIDE = 0x60
ROLE_PAGE_PHOTO = 0x22A
ROLE_PAGE_MOVIE = 0x23E
ROLE_PHOTO_DESC = 0x0A028BD960
ROLE_PHOTO_ROWS = 0x4389B120
ROLE_PHOTO_EVENTS = 0x4389C800
ROLE_PHOTO_COUNT = 133
ROLE_MOVIE_DESC = 0x0A028BDFA0
ROLE_MOVIE_ROWS = 0x438A0E98
ROLE_MOVIE_EVENTS = 0x438A1F18
ROLE_MOVIE_COUNT = 96
ROW_STRIDE = 44

ROLE_TABLE = 0x42A0FC98            # 133 x {item_id, role_code, label_tid, icon}
ROLE_TABLE_COUNT = 0x85
# (row, item_id, role_code, label_tid, icon) -- press+command-dials bank
ROLE_AREA_ROW = (105, 0x31BD, 0x1C, 0x02CA, 0x0FDD)     # Choose image area
ROLE_RELEASE_ROW = (120, 0x3529, 0x35, 0x03A3, 0x1202)  # Release mode
ROLE_MYMENU_ROW = (83, 0x31B6, 0x14, 0x02B8, 0x0D69)    # MY MENU (press bank)

BANK_PHOTO = 0x42A106E0             # {button_item, label_tid, icon, prop}
BANK_MOVIE = 0x42A107B0
BANK_FN1_PROP = 0x02001446          # group 0x14 item 0x46 (FuncFn1Button)
BANK_ENTRY12_PHOTO = 0x0200146B     # lens control ring, photo bank
BANK_ENTRY12_MOVIE = 0x0200146A     # lens control ring, movie bank

COMMIT_HANDLER_PHOTO = 0x40541C94   # role_code -> bank prop, prop_set at 0x40541DE4

# --- Release-mode LV dial popup ------------------------------------------
REL_ICONS = 0x0A028B7480            # 7 x u16, next table at +0x0E
REL_ICONS_STOCK = [0x09B7, 0x0575, 0x0574, 0x0943, 0x0A59, 0x0A52, 0x056D]
REL_TEXTS = 0x0A028B74AC            # 7 x u32 then CL/ST subtexts
REL_TEXTS_STOCK = [0x03A4, 0x03A6, 0x03A5, 0x0575, 0x0837, 0x0656, 0x0205]
REL_CL_TEXTS = 0x0A028B74C8         # mode==1 subtexts (7 x u32 to 0x74E4)
REL_ST_TEXTS = 0x0A028B74E4         # mode==6 subtexts
REL_LOOKUP = 0x437FC108             # 7 x {value, index} identity pairs
REL_GREY = 0x437FD90C               # 7 x u32 restriction words
REL_GREY_STOCK = [0x211, 0x211, 0x211, 0x211, 0x1D6, 0x1D6, 0x211]

REL_LCD_BUILDER = 0x40463E64
REL_EVF_BUILDER = 0x4049CE90
# count immediates: `mov w1, #7` (0x32000BE1) feeding bl 0x403F53F0
REL_LCD_COUNT7 = 0x404640D0
REL_EVF_COUNT7 = 0x4049D104
WORD_MOV_W1_7 = 0x32000BE1
# text-table loads: `mov x0/x20, #0x74AC` (movz low half)
REL_LCD_TEXTLOAD = 0x404641BC       # mov x0, #0x74AC ; bl 0x4045E268
REL_EVF_TEXTLOAD = 0x4049D1F8       # mov x20, #0x74AC
REL_LCD_ICONLOAD = 0x40463F8C       # mov x26, #0x7480
REL_EVF_ICONLOAD = 0x4049CFBC       # mov x26, #0x7480
# bounds: `cmp w20, #6` in subtext callbacks, `cmp w0, #6` in grey helpers
REL_LCD_CMP6 = 0x40464238
REL_EVF_CMP6 = 0x4049D290
REL_LCD_GREYCMP6 = 0x40464288
REL_EVF_GREYCMP6 = 0x4049D2E0
WORD_CMP_W20_6 = 0x71001A9F         # cmp w20, #6 (bytes 9f1a0071 LE)
WORD_CMP_W0_6 = 0x7100181F          # cmp w0, #6

# --- Release i-menu sub-strip ---------------------------------------------
REL_SUB_TEXTS = 0x0A02885240        # 7 x {val, kind=2, tid, 0, 0, 0}
REL_SUB_ICONS = 0x0A02885470        # 7 x {val, kind=1, icon, 0, 0, 0}
REL_BANNER_LCD = 0x0A028851F8       # {widget 0x2120, ptr, count=7, ...}
REL_BANNER_EVF = 0x0A028A4398       # {widget 0x2192, ptr, count=7, ...}
REL_SUB_WIDGET_LCD = 0x0A028852E8   # first box desc {0x46C4, icons, 7, ...}
REL_SUB_WIDGET_EVF = 0x0A028A43E0   # first box desc {0x47B9, icons, 7, ...}
REL_TILE_TABLE = 0x0A02877460       # collapsed 12-tile icons, 16 x 24 B

# --- image-area Fn/Info (owned by c301_stills/quick.py; code sites only) --
AREA_FN_BUILDER = 0x404F425C
AREA_FN_BUILDER_WORD = 0xD10143FF   # sub sp, sp, #0x50 (quick.py hook preimage)
AREA_FN_DIAL_LOOP = 0x404F499C
AREA_FN_MAP = 0x0A028477C0          # 4 x {ds_val, ui_idx} (runtime-filled in file image)

# --- d3 i-menu tile --------------------------------------------------------
D3_TILE_HANDLER = 0x40537398
D3_TILE_TABLE = 0x42A0C990          # 2 x 12 entries; entry+8 = prop id

# --- frame-size popup/dial cycler (owned by c301_video; informational) ----
FS_POPUP_SITES = (0x404E782C, 0x404EB8CC, 0x404EF26C, 0x404EF024,
                  0x404E4FAC, 0x404659C8)

# --- Release resolver + dial commit handler (traced popup-coverage-r1) -----
# Resolver 0x404EDC1C(w0=prop 0x06000204, w1=0x06000203, w2=0x06000205):
#   0204==1 -> 6 (ST); 0204!=0 -> 0; else 0203!=1 -> 0;
#   else 0205>=7 -> 0; else table_0x42A04740[0205].
REL_RESOLVER = 0x404EDC1C
REL_RESOLVER_CMP7 = 0x404EDC30          # cmp w2, #7
WORD_CMP_W2_7 = 0x71001C5F
REL_RESOLVER_TABLE = 0x42A04740         # submode -> popup idx, 7 entries
REL_RESOLVER_STOCK = [1, 2, 3, 5, 0, 0, 4]
# Dial/commit handler 0x404ED844 (widget record fn1 at 0x437FEF90, no direct
# BL callers): events 0x47/0x48 step via resolver+grey skip, 0x49/0x4A step
# the secondary props; commit dispatch is jump table 0x42A01910[new_idx]
# setting (0203,0205,0204) triples then SET_MULTI 0x403F6148.
REL_COMMIT = 0x404ED844
REL_JUMP_TABLE = 0x42A01910
REL_JUMP_STOCK = [0x404EDB80, 0x404EDA94, 0x404EDB40, 0x404EDB50,
                  0x404EDB60, 0x404EDB70, 0x404EDC0C]
REL_COMMIT_BOUNDS = (
    # (va, stock_word, meaning)
    (0x404ED90C, 0x71001D1F, "next wrap cmp w8,#7"),
    (0x404ED930, 0x71001F1F, "next grey-skip retry cmp w24,#7"),
    (0x404EDA14, 0x321F07F9, "prev wrap mov w25,#6"),
    (0x404EDA48, 0x71001F1F, "prev grey-skip retry cmp w24,#7"),
    (0x404EDA64, 0x71001ADF, "commit dispatch cmp w22,#6"),
    (0x404ED998, 0x7100191F, "0x49/0x4A clamp cmp w8,#6"),
    (0x404EDAF0, 0x32000BF7, "step-count mov w23,#7 (C108 path)"),
    (0x404EDBA0, 0x32000BF7, "step-count mov w23,#7 (SET_MULTI path)"),
)
REL_LOOKUP_COUNT_SITES = (0x404ED964, 0x404E6434, 0x404E7454, 0x404EDD68)
REL_ICONS_CACHE_OFF = 0x0C  # builders/functions store a sub-icon at icons+0xC

# --- AF subject-detection Fn-assignment pages (af-modes-r1 section 5) -----
# Pages 0x255 (photo) / 0x315 (movie) offer only Auto/People/Animal/Vehicle/
# Off for the Fn-recall prop 0x06001737.  The value stored is the subject
# mode itself (0=Off,1=Auto,2=People,3=Animal,4=Vehicle); Birds=5 and
# Airplanes=6 exist in the main menus (pages 0x8B/0x162) but have no Fn row.
# Commit handler 0x40521534 is scroll-index based: idx = (cursor-1) signed,
# cmp #3, table 0x42A2EF7C = [2,3,4,0], fallback 1 (Auto, cursor row 0).
# Summary fn 0x4051FA34: prop_get 0x06001737, cmp #4, table 0x42A0BA60 =
# value -> row offset in units of one row: [4,0,1,2,3].
AF_FN_PROP = 0x06001737
AF_FN_HANDLER = 0x40521534
AF_FN_HANDLER_CMP3 = 0x40521550         # cmp w9, #3
WORD_CMP_W9_3 = 0x71000D3F
AF_FN_TABLE = 0x42A2EF7C
AF_FN_TABLE_STOCK = [2, 3, 4, 0]
AF_FN_SUMMARY = 0x4051FA34
AF_FN_SUMMARY_CMP4 = 0x4051FA4C         # cmp w0, #4
WORD_CMP_W0_4 = 0x7100101F
AF_FN_SUMMARY_TABLE = 0x42A0BA60
AF_FN_SUMMARY_STOCK = [4, 0, 1, 2, 3]
AF_FN_PAGES = (
    # (page, desc, rows, events, items, labels, icons)
    (0x255, 0x0A028BE6D0, 0x438A8C38, 0x438A8D18,
     [0x3391, 0x3392, 0x3393, 0x3394, 0x3395],
     [0x63D, 0x63E, 0x63F, 0x640, 0x641],
     [0x0, 0x1304, 0x1305, 0x1303, 0x0]),
    (0x315, 0x0A028CF7F0, 0x43B53DBC, 0x43B53E98,
     [0x3959, 0x395A, 0x395B, 0x395C, 0x395D],
     [0x63D, 0x63E, 0x63F, 0x640, 0x641],
     [0x0, 0x1304, 0x1305, 0x1303, 0x0]),
)
AF_MAIN_PHOTO_PAGE = 0x8B
AF_BIRDS_TID = 0x79A
AF_BIRDS_ICON = 0x1697
AF_AIRPLANES_TID = 0x79B
AF_AIRPLANES_ICON = 0x1696

# --- QA screen definitions (popup-coverage-r2 trace) -------------------------
# Screen record table at 0x0A028B36D0 (61 x 0x50-byte records; descriptor
# table stride 0x60 at 0x0A0291E018 maps screen_id -> record, tag
# screen_id<<8|bank at +0x40).  Record +0x20 low32 = layout (box) count;
# +0x10 = layout array (count x 44 B entries, widget id at +0x18).
# Release family: A screens 0x625..0x628 (counts 6..9, widgets
# 0x46BE.. / 0x46C4..), B screens 0x66B..0x66E (widgets 0x47B3.. / 0x47B9..).
SCREEN_RECORDS = {
    0x625: (0x0A028B3860, 6), 0x626: (0x0A028B38B0, 7),
    0x627: (0x0A028B3900, 8), 0x628: (0x0A028B3950, 9),
    0x66B: (0x0A028B4E40, 6), 0x66C: (0x0A028B4E90, 7),
    0x66D: (0x0A028B4EE0, 8), 0x66E: (0x0A028B4F30, 9),
}
SCREEN_LAYOUT_WIDGETS = {  # first layout widget id per screen
    0x625: 0x46BE, 0x626: 0x46C4, 0x627: 0x46C4, 0x628: 0x46C4,
    0x66B: 0x47B3, 0x66C: 0x47B9, 0x66D: 0x47B9, 0x66E: 0x47B9,
}
# Release QA screen-table entries (key -> screen), idx34 in each table.
QA_SCREEN_SITES = (0x42A0376C, 0x42A03B1C, 0x42A03ECC)  # A, B, Info
QA_SCREEN_STOCK = (0x625, 0x66B, 0x625)
QA_SCREEN_9BOX = (0x628, 0x66E, 0x628)


class PreimageError(RuntimeError):
    pass


def file_offset(va: int) -> int:
    if va >= 0x0A00000000:
        return va - DATA_DELTA
    return va - EG_BASE


class Image:
    def __init__(self, data: bytes, name: str = "<memory>"):
        if len(data) != EG_SIZE:
            raise PreimageError(f"{name}: size {len(data)} != {EG_SIZE}")
        self.data = data
        self.name = name

    @classmethod
    def load(cls, path) -> "Image":
        p = Path(path)
        return cls(p.read_bytes(), str(p))

    def raw(self, va: int, size: int) -> bytes:
        off = file_offset(va)
        if off < 0 or off + size > len(self.data):
            raise PreimageError(f"{va:#x}+{size:#x} outside {self.name}")
        return self.data[off:off + size]

    def u16(self, va: int) -> int:
        return struct.unpack("<H", self.raw(va, 2))[0]

    def u32(self, va: int) -> int:
        return struct.unpack("<I", self.raw(va, 4))[0]

    def u64(self, va: int) -> int:
        return struct.unpack("<Q", self.raw(va, 8))[0]

    def page_descriptor(self, page_id: int) -> int:
        rec = PAGE_REGISTRY
        for _ in range(0x400):
            w = self.u64(rec + 0x18)
            if (w >> 16) == page_id:
                return self.u64(rec + 0x08)
            rec += PAGE_STRIDE
        raise PreimageError(f"page {page_id:#x} not in registry")


def _check(findings, name, ok, detail):
    findings.append({"site": name, "ok": bool(ok), "detail": detail})
    return ok


def check(img: Image) -> list:
    f: list = []
    # role catalogs
    for pid, desc_want, rows_want, ev_want, count_want in (
            (ROLE_PAGE_PHOTO, ROLE_PHOTO_DESC, ROLE_PHOTO_ROWS,
             ROLE_PHOTO_EVENTS, ROLE_PHOTO_COUNT),
            (ROLE_PAGE_MOVIE, ROLE_MOVIE_DESC, ROLE_MOVIE_ROWS,
             ROLE_MOVIE_EVENTS, ROLE_MOVIE_COUNT)):
        try:
            desc = img.page_descriptor(pid)
            rows = img.u64(desc + 0x10)
            ev = img.u64(desc + 0x18)
            cnt = img.u32(desc + 0x20) & 0xFFFF
            _check(f, f"role-page-{pid:#x}",
                   (desc, rows, ev, cnt) == (desc_want, rows_want, ev_want, count_want),
                   f"desc={desc:#x} rows={rows:#x} ev={ev:#x} count={cnt}")
        except Exception as exc:  # noqa: BLE001
            _check(f, f"role-page-{pid:#x}", False, str(exc))
    # role table rows
    for row, item, code, label, icon in (ROLE_AREA_ROW, ROLE_RELEASE_ROW,
                                         ROLE_MYMENU_ROW):
        got = struct.unpack_from("<4I", img.raw(ROLE_TABLE + row * 16, 16))
        _check(f, f"role-table-row{row}",
               got == (item, code, label, icon),
               f"got={[hex(x) for x in got]} want item={item:#x} code={code:#x}")
    # bank tables
    for bank, entry12_want in ((BANK_PHOTO, BANK_ENTRY12_PHOTO),
                               (BANK_MOVIE, BANK_ENTRY12_MOVIE)):
        e0 = struct.unpack_from("<4I", img.raw(bank, 16))
        e12 = struct.unpack_from("<4I", img.raw(bank + 12 * 16, 16))
        _check(f, f"bank-{bank:#x}",
               e0[0] == 0x3181 and e0[3] == BANK_FN1_PROP and e12[3] == entry12_want,
               f"fn1_entry={[hex(x) for x in e0]} entry12_prop={e12[3]:#x}")
    # release popup tables
    icons = [img.u16(REL_ICONS + 2 * i) for i in range(7)]
    _check(f, "rel-icons", icons == REL_ICONS_STOCK,
           f"got={[hex(x) for x in icons]}")
    texts = [img.u32(REL_TEXTS + 4 * i) for i in range(7)]
    _check(f, "rel-texts", texts == REL_TEXTS_STOCK,
           f"got={[hex(x) for x in texts]}")
    lookup = [img.u32(REL_LOOKUP + 4 * i) for i in range(14)]
    _check(f, "rel-lookup", lookup == [x for v in range(7) for x in (v, v)],
           f"got={[hex(x) for x in lookup]}")
    grey = [img.u32(REL_GREY + 4 * i) for i in range(7)]
    _check(f, "rel-grey", grey == REL_GREY_STOCK, f"got={[hex(x) for x in grey]}")
    # release popup code sites (exact words read from the traced disassembly)
    for name, va, want in (
            ("rel-lcd-count7", REL_LCD_COUNT7, WORD_MOV_W1_7),
            ("rel-evf-count7", REL_EVF_COUNT7, WORD_MOV_W1_7),
            ("rel-lcd-cmp6", REL_LCD_CMP6, WORD_CMP_W20_6),
            ("rel-evf-cmp6", REL_EVF_CMP6, WORD_CMP_W20_6),
            ("rel-lcd-grey6", REL_LCD_GREYCMP6, WORD_CMP_W0_6),
            ("rel-evf-grey6", REL_EVF_GREYCMP6, WORD_CMP_W0_6)):
        got = img.u32(va)
        _check(f, name, got == want, f"{va:#x} word={got:#010x}")
    # sub-strip descriptors
    for name, va, widget in (("rel-banner-lcd", REL_BANNER_LCD, 0x2120),
                             ("rel-banner-evf", REL_BANNER_EVF, 0x2192),
                             ("rel-subwidget-lcd", REL_SUB_WIDGET_LCD, 0x46C4),
                             ("rel-subwidget-evf", REL_SUB_WIDGET_EVF, 0x47B9)):
        wid, ptr, cnt = struct.unpack_from("<3Q", img.raw(va, 24))
        want_ptr = REL_SUB_TEXTS if "banner" in name else REL_SUB_ICONS
        _check(f, name, (wid, ptr, cnt) == (widget, want_ptr, 7),
               f"widget={wid:#x} ptr={ptr:#x} count={cnt}")
    # area Fn builder preimage (owned lane's hook site)
    _check(f, "area-fn-builder", img.u32(AREA_FN_BUILDER) == AREA_FN_BUILDER_WORD,
           f"{AREA_FN_BUILDER:#x} word={img.u32(AREA_FN_BUILDER):#010x}")
    # Release resolver + commit handler (popup-coverage-r1 trace)
    res = [img.u32(REL_RESOLVER_TABLE + 4 * i) for i in range(7)]
    _check(f, "rel-resolver-table", res == REL_RESOLVER_STOCK,
           f"got={[hex(x) for x in res]}")
    _check(f, "rel-resolver-cmp7", img.u32(REL_RESOLVER_CMP7) == WORD_CMP_W2_7,
           f"{REL_RESOLVER_CMP7:#x} word={img.u32(REL_RESOLVER_CMP7):#010x}")
    jump = [img.u64(REL_JUMP_TABLE + 8 * i) for i in range(7)]
    _check(f, "rel-jump-table", jump == REL_JUMP_STOCK,
           f"got={[hex(x) for x in jump]}")
    for va, want, meaning in REL_COMMIT_BOUNDS:
        _check(f, f"rel-commit-{va:#x}", img.u32(va) == want,
               f"{meaning}: word={img.u32(va):#010x}")
    for va in REL_LOOKUP_COUNT_SITES:
        _check(f, f"rel-lookup-count-{va:#x}", img.u32(va) == WORD_MOV_W1_7,
               f"mov w1,#7 word={img.u32(va):#010x}")
    # AF subject Fn-assignment pages + handler/summary tables
    for pid, desc_want, rows_want, ev_want, items, labels, icons in AF_FN_PAGES:
        try:
            desc = img.page_descriptor(pid)
            rows = img.u64(desc + 0x10)
            ev = img.u64(desc + 0x18)
            cnt = img.u32(desc + 0x20) & 0xFFFF
            got_items = [img.u32(rows + i * ROW_STRIDE + 0x18) for i in range(5)]
            got_labels = [img.u32(rows + i * ROW_STRIDE) for i in range(5)]
            got_icons = [img.u32(rows + i * ROW_STRIDE + 0x14) for i in range(5)]
            slack = ev - (rows + 5 * ROW_STRIDE)
            _check(f, f"af-fn-page-{pid:#x}",
                   (desc, rows, ev, cnt, got_items, got_labels, got_icons)
                   == (desc_want, rows_want, ev_want, 5, items, labels, icons),
                   f"desc={desc:#x} rows={rows:#x} ev={ev:#x} cnt={cnt} "
                   f"items={[hex(x) for x in got_items]} slack={slack}")
        except Exception as exc:  # noqa: BLE001
            _check(f, f"af-fn-page-{pid:#x}", False, str(exc))
    _check(f, "af-fn-handler-cmp3", img.u32(AF_FN_HANDLER_CMP3) == WORD_CMP_W9_3,
           f"{AF_FN_HANDLER_CMP3:#x} word={img.u32(AF_FN_HANDLER_CMP3):#010x}")
    tbl = [img.u32(AF_FN_TABLE + 4 * i) for i in range(4)]
    _check(f, "af-fn-table", tbl == AF_FN_TABLE_STOCK, f"got={[hex(x) for x in tbl]}")
    _check(f, "af-fn-summary-cmp4", img.u32(AF_FN_SUMMARY_CMP4) == WORD_CMP_W0_4,
           f"{AF_FN_SUMMARY_CMP4:#x} word={img.u32(AF_FN_SUMMARY_CMP4):#010x}")
    summ = [img.u64(AF_FN_SUMMARY_TABLE + 8 * i) for i in range(5)]
    _check(f, "af-fn-summary-table", summ == AF_FN_SUMMARY_STOCK,
           f"got={[hex(x) for x in summ]}")
    # main photo subject page: Birds (row3) and Airplanes (row5) present.
    # Page 0x8B lives in the menu_audit registry (0x449C8500), not the
    # role-page registry above, so read its descriptor VA directly.
    try:
        desc = 0x0A028D1E10
        rows = img.u64(desc + 0x10)
        cnt = img.u32(desc + 0x20) & 0xFFFF
        labels = [img.u32(rows + i * ROW_STRIDE) for i in range(cnt)]
        _check(f, "af-main-birds-airplanes",
               (rows, cnt) == (0x43BCD6E0, 7)
               and labels[3] == AF_BIRDS_TID and labels[5] == AF_AIRPLANES_TID,
               f"rows={rows:#x} cnt={cnt} labels={[hex(x) for x in labels]}")
    except Exception as exc:  # noqa: BLE001
        _check(f, "af-main-birds-airplanes", False, str(exc))
    # QA screen definitions: layout counts + first widget id per screen
    for sid, (rec, cnt) in SCREEN_RECORDS.items():
        # count is the low halfword at +0x20 (B records pack more fields
        # above it: qword 0x3e802f201180006 for count 6)
        got_cnt = img.u16(rec + 0x20)
        layout = img.u64(rec + 0x10)
        first_wid = img.u32(layout + 0x18)
        last_wid = img.u32(layout + (cnt - 1) * 44 + 0x18)
        want_first = SCREEN_LAYOUT_WIDGETS[sid]
        _check(f, f"qa-screen-{sid:#x}",
               got_cnt == cnt and first_wid == want_first
               and last_wid == want_first + cnt - 1,
               f"cnt={got_cnt} first={first_wid:#x} last={last_wid:#x}")
    for va, want in zip(QA_SCREEN_SITES, QA_SCREEN_STOCK):
        _check(f, f"qa-screen-site-{va:#x}", img.u32(va) == want,
               f"word={img.u32(va):#x} (9-box target in spec.QA_SCREEN_9BOX)")
    return f


def words_at(img: Image, va: int, n: int) -> list:
    return [img.u32(va + 4 * i) for i in range(n)]
