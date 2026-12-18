"""layout.py: single source of truth for every address of the merged Zf C3.01 firmware (MERGE-PLAN §2, §3, §4, §6, §8).

VA = file offset + EG_BASE. `MERGED` is the final layout; `ORIG_OG` / `ORIG_PR` hold the parent lineages' addresses of the
blocks that move, for golden mode (a builder run with a parent layout must reproduce that parent image byte for byte).
Attributes that do not exist in a lineage are None. Sizes are the plan's sizes (checked by tools/u2/check_u2.py).
"""
from dataclasses import dataclass, field, replace
from typing import Optional

EG_BASE = 0x40160000
SRC_DIR_NAME = "src"          # merged/src


@dataclass(frozen=True)
class Layout:
    name: str
    # --- relocated / new XIP blocks (§2.1) ---
    p45_va: Optional[int]          # aux_dispatch + p4_aux_wrap + p5_jt3 + 2 records (PR: p4_aux_wrap first)
    p45_size: Optional[int]
    icon_va: Optional[int]         # og_icon_cave
    icon_size: Optional[int]
    hdr_va: int                    # PR H1 (HDR) cave
    hdr_size: int
    fixpb_va: int                  # OG FIX7 PB cave
    fixpb_size: int
    glue_va: Optional[int]         # og_afe + r_get0/1 + hk_*
    glue_size: Optional[int]
    # --- OG text index (blob byte-identical, 2,552 B) ---
    text_idx_va: int
    text_idx_size: int
    # --- PR R record tables (2 x 0x580); *_va is where the runtime reads them (VMA for the merged pad) ---
    r_tab_va: tuple                # (table0, table1) addresses used by the getters
    r_tab_file_va: tuple           # where the builder writes them: XIP VA (PR) or LMA (merged)
    r_stub_va: Optional[int]       # PR: R_CAVE stubs (16 B each) at the head of the blob; merged: r_get0 in glue
    # --- hook table / state block (§6) ---
    hooktab_vma: Optional[int]
    hooktab_lma: Optional[int]
    state_vma: Optional[int]
    state_lma: Optional[int]
    # --- symbols inside glue (derived from the source, asserted by check_u2.py) ---
    og_afe_va: int
    r_get0_va: Optional[int] = None
    r_get1_va: Optional[int] = None
    hk_rate_rows_va: Optional[int] = None
    hk_budget_va: Optional[int] = None
    # HK block (HOOKS-PLAN §4.1) and slot table / cell block (§2.1); merged only
    hk_va: Optional[int] = None
    hk_size: int = 0
    hooktab_size: int = 0
    cells_vma: Optional[int] = None
    cells_lma: Optional[int] = None
    # --- PR M blocks that stay but whose chaining changes ---
    s1a_handler_va: Optional[int] = None    # PR S1-A text handler 0x401FFB00 (dropped when merged)
    txt_chain_va: int = 0x401FF400          # cave_rtext chains here (PR 422 text cave)
    cave_rtext_va: int = 0x401FFEF0         # EXT_LOG3G10_TEXT of the OG text cave (merged only)
    log3g10_text_va: int = 0x401E9800       # OG's own EXT_LOG3G10_TEXT (parent)
    # True only for the PR M parent layout: U4 then also writes the sites the merge hands to G5 (text hook, aux hook, JT3
    # slots), the S1-A text cave and the HQ tid 0x6015 pool, and uses PR's own P45 source / R stubs (golden mode).
    standalone_pr: bool = False


# addresses that do not depend on the lineage -------------------------------------------------------------------------
GUARD_VA, GUARD_SIZE = 0x401E7798, 104               # stays zero; zf-prores.wlm variant-N probe word 0x401E77A0
TIER_CAVE_VA, TIER_CAVE_SIZE = 0x401FF480, 1616      # PR, pinned
RAWQ_VA, RAWQ_SIZE = 0x401FFE00, 308                 # PR, pinned
OG_B2_VA = 0x401E91C0                                # OG CAVE-B2
OG_CAVE_C_VA = 0x401E9A40                            # OG CAVE-C
OG_CAVE_P_VA = 0x401EA400
OG_FIX5I_VA, OG_FIX5I_SIZE_MERGED, OG_FIX5I_SIZE_OG = 0x401EA648, 340, 436
OG_CAVE_D_VA = 0x401EA840
OG_CAVE_A_VA = 0x401EE540                            # og_nraw_copy (hook slot 1 default)
OG_DIAG_VA = 0x401EDE20
OG_FIX6R_VA = 0x401EF0FC
AFA_OG, AFA_KEEP = 0x401EA9A8, 0x401EA9AC            # CAVE-D og_afa_og / og_afa_keep
OG_AUX_VA = 0x401EE790                               # og_aux (tbz target of aux_dispatch)
OG_JT3_VA = 0x401EEBD0                               # og_jt3 (EXT_JT3_NEXT)
Z52_AUX_VA = 0x401E8230                              # z52 cave_sensor_aux_entry (EXT_AUX_Z52)
Z52_JT3_VA = 0x401E8360
OG_NRAW_COPY_VA, OG_NRAW_BUDGET_VA = 0x401EE540, 0x401EE650   # slot defaults

# data pads (§2.4) ---------------------------------------------------------------------------------------------------
RODATA_PAD_VA, RODATA_PAD_END = 0x448D62E0, 0x448D7000
RO_TAIL_LMA_BASE, RO_TAIL_VMA_BASE = 0x44C97420, 0xA02BC8420     # pad start (LMA / VMA), runs to LMA 0x44C98000
R_TAB_SIZE = 0x580
# VPU pad (PR M data stays byte-identical; allow-list, §2.2)
VPU_PR_DATA = ((0x42966600, 24), (0x42966620, 48), (0x42966680, 2078), (0x42968000, 480), (0x42968200, 118),
               (0x42968280, 1902))
VPU_ZERO_KEEP = (0x42966EA0, 0x429676BC)              # stays zero (HQ pool no longer written)
RO_ALLOW = (0x44C97440, 0x44C97F40)                   # byte-exact allow-list for the OG "RO guard" (§0.3b)

# hook / patch sites changed by the merge (§2.2, §3, §4, §6) ---------------------------------------------------------
HOOK_TEXT_RESOLVER = 0x40338EE8       # -> cave_og_text_entry 0x401E9A40 (word d6c2fa17, preimage 46c2fa17)
HOOK_AUX = 0x4102EA2C                 # -> aux_dispatch (75e3c617)
JT3_SLOTS = (0x44C7D288, 0x44C7D298)  # -> p5_jt3 (8-B slots, modes 11/13)
HOOK_R_GET0, HOOK_R_GET1 = 0x4102EA08, 0x41030B8C
HOOK_HDR = 0x40D24E50
HOOK_ICON_LV, HOOK_ICON_TILE = 0x40425E3C, 0x404E774C
ICON_LV_RESUME, ICON_TILE_LOOKUP = 0x40425E40, 0x404E6C20
B2_PB_PROXY_SITE = 0x401E91DC         # b.hi -> FIX7PB
CAVE_C_IDX_WORDS = (0x401E9A64, 0x401E9A68)           # movz/movk x10 of the index base
CAVE_C_RTEXT_SITE = 0x401E9A8C
CAVE_P_RATE_SITE = 0x401EA5D0         # bl hk_rate_rows
CAVE_D_AFE_SITE = 0x401EA994          # b og_afe
RAWQ_TXT_CHAIN_SITE = 0x401FFF30      # b 0x401FF400
AE_CPY = (0x40D20418, 0x40D21798, 0x40D24674)         # bl hk_rate_rows
AE_BUD = (0x40E4D770, 0x40E4D8E4)                     # bl hk_budget
STOCK_COPY, STOCK_BUDGET = 0x40D21834, 0x40E4DBD8

# ------------------------------------------------------------------------------------------------------------------
_GLUE = 0x401FFCE0
MERGED = Layout(
    name="merged",
    p45_va=0x401E7800, p45_size=880,
    icon_va=0x401E7B80, icon_size=212,
    hdr_va=0x401EA7A0, hdr_size=52,
    fixpb_va=0x401FFC80, fixpb_size=96,
    glue_va=_GLUE, glue_size=168,
    text_idx_va=0x448D62E0, text_idx_size=2552,
    r_tab_va=(0xA02BC8440, 0xA02BC89C0), r_tab_file_va=(0x44C97440, 0x44C979C0), r_stub_va=None,
    hooktab_vma=0xA02BC5E60, hooktab_lma=0x44C94E60, state_vma=0xA02BC5FC0, state_lma=0x44C94FC0,
    og_afe_va=_GLUE, r_get0_va=_GLUE + 0x78, r_get1_va=_GLUE + 0x90,
    hk_rate_rows_va=0x401E7C68, hk_budget_va=0x401E7C70,      # veneers 1 and 2 of the HK block
    hk_va=0x401E7C60, hk_size=604, hooktab_size=352, cells_vma=0xA02BC5E20, cells_lma=0x44C94E20,
    s1a_handler_va=None,
)
ORIG_OG = Layout(
    name="orig_og",
    p45_va=None, p45_size=None, icon_va=None, icon_size=None,
    hdr_va=0x401EA780, hdr_size=52,            # PR-only block; unused in the OG golden build
    fixpb_va=0x401FFDF8, fixpb_size=96,
    glue_va=None, glue_size=None,
    text_idx_va=0x401FF400, text_idx_size=2552,
    r_tab_va=(0xA029754B0, 0xA02975DB0), r_tab_file_va=(0x44A444B0, 0x44A44DB0), r_stub_va=None,
    hooktab_vma=None, hooktab_lma=None, state_vma=None, state_lma=None,
    og_afe_va=0x401EA79C,
    s1a_handler_va=None,
)
ORIG_PR = Layout(
    name="orig_pr",
    p45_va=0x401E91B0, p45_size=880,           # PR: p4_aux_wrap first (+nop pad), p5_jt3 at +0x30
    icon_va=None, icon_size=None,
    hdr_va=0x401EA780, hdr_size=52,
    fixpb_va=0x401FFDF8, fixpb_size=96,        # OG-only block
    glue_va=None, glue_size=None,
    text_idx_va=0x401FF400, text_idx_size=2552,  # OG-only block (PR's 422 text cave sits at 0x401FF400 in the PR image)
    r_tab_va=(0x401EE560, 0x401EEAE0), r_tab_file_va=(0x401EE560, 0x401EEAE0), r_stub_va=0x401EE540,
    hooktab_vma=None, hooktab_lma=None, state_vma=None, state_lma=None,
    og_afe_va=0x401EA79C,
    s1a_handler_va=0x401FFB00, txt_chain_va=0x401FFB00, standalone_pr=True,
)
