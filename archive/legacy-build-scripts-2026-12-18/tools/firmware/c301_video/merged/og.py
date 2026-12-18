"""merged/og.py: G4 of the merged build = OG FIX7 builder main() body (Layer 2) as apply_og(img, L, syms).

Lift of inputs/og-fix7/build_zf_nraw_opengate.py main() (Layer 2 branch; --layer1 is not carried). Same .S sources
(inputs/og-fix7, except og_fix5i_cave.S / og_sliceC_cave.S, which come from merged/src when L is the merged layout), same JSON
patch lists, same patch order. Every VA that moves comes from L (merged/layout.py).

  L = ORIG_OG : golden mode, all 260 patches, reproduces 75fd5d2a...80be on base c6f08a8e (after Image.crc_fix()).
  L = MERGED  : skips C3-HOOK, A-AUX, A-JT3-11/13, LOG3G10-B1a/b (shared / PR groups own those bytes), writes C3-TXT-IDX at
                L.text_idx_va and CAVE-FIX7PB at L.fixpb_va, turns AE-CPY0/1/2 + AE-BUD0/1 into veneer calls
                (L.hk_rate_rows_va / L.hk_budget_va), og_afe is the glue's (L.og_afe_va), cave C chains to L.cave_rtext_va.

apply_og returns the OG symbol table and also merges it into `syms` (in/out dict); names must not collide.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

ROOT = Path("~/GitHub/zf-fw/build/zf-final-merged-20261204")
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "merged"))
import fwlib  # noqa: E402
import layout as LY  # noqa: E402
import qmenu as QM  # noqa: E402

OG_DIR = ROOT / "inputs/og-fix7"
RES_DIR = OG_DIR / "research"
MERGED_SRC = ROOT / "merged/src"
GROUP = "OG"

# fixed OG addresses that do not move (OG builder constants not in layout.py)
PTP_MAP2_VA = 0x401E9CA0       # C5-M2T relocated PTP size map #2 (56 B)
FIX5R_VA = 0x401EABA8          # FIX5 record-abort discriminator cave
POOL3_END_OG = 0x401E9800      # OG text POOL-3 cap
POOL3_END_MERGED = 0x401E9780  # MERGE-PLAN §2.2 / R1 H14: PR NCTG27 starts at 0x401E9780
NOP4 = bytes.fromhex("1f2003d5")

# patch ids owned by the shared / PR groups in the merged build (MERGE-PLAN §5 G4)
MERGED_SKIP = {"C3-HOOK", "A-AUX", "A-JT3-11", "A-JT3-13", "LOG3G10-B1a", "LOG3G10-B1b"}


def apply_og(img: "fwlib.Image", L, syms: dict, workdir) -> dict:
    merged = L.glue_va is not None
    if merged and L.name != "merged":
        raise fwlib.PatchError(f"apply_og: unexpected layout {L.name}")
    workdir = Path(workdir)
    src_dir = lambda name: (MERGED_SRC if merged and name in ("og_fix5i_cave.S", "og_sliceC_cave.S", "og_persist_cave.S") else OG_DIR) / name

    SLICEC_VA, PERSIST_VA, SLICEA_VA, SLICED_VA = LY.OG_CAVE_C_VA, LY.OG_CAVE_P_VA, LY.OG_CAVE_A_VA, LY.OG_CAVE_D_VA
    SLICEB2_VA, SLICEDIAG_VA, FIX5I_VA, FIX6R_VA = LY.OG_B2_VA, LY.OG_DIAG_VA, LY.OG_FIX5I_VA, LY.OG_FIX6R_VA
    PB_VA, IDX_VA = L.fixpb_va, L.text_idx_va
    LOG3G10_TEXT = L.cave_rtext_va if merged else L.log3g10_text_va

    def asm(name, va, ld_defs, as_defs=None):
        bins, s = fwlib.link(src_dir(name), va, ld_defs, as_defs, workdir=workdir / "og")
        return bins["all"], s

    # ---- assemble caves (OG order) ----
    caveC_bin, symC = asm("og_sliceC_cave.S", SLICEC_VA, {
        "EXT_LOG3G10_TEXT": LOG3G10_TEXT,
        "EXT_HIDE_LIST": 0x403BAFF0, "EXT_PROP_GET": 0x403F6118, "EXT_FIND_ROW": 0x403B8358,
        "EXT_SET_ROW_HIDDEN": 0x403BAE00, "EXT_PERSIST_COMMIT": PERSIST_VA,
    }, {"TEXT_IDX_VA": IDX_VA} if merged else None)
    p_defs = {
        "EXT_PROP_SET": 0x403F611C, "EXT_SNOR_SAVE": 0x40FD920C, "EXT_BOOT_REFRESH": 0x40FDD178,
        "EXT_REINIT_APPLY": 0x40FDD268,
        "EXT_OG_NRAW_COPY": L.hk_rate_rows_va if merged else SLICEA_VA,
    }
    if merged:      # shared settings-word codec of the ProRes quality menu (FW-Q), merged/qmenu.py
        qs = QM.symbols(workdir)
        p_defs.update({"EXT_QM_STORE": qs["qm_store"], "EXT_QM_HYDRATE": qs["qm_hydrate"]})
    caveP_bin, symP = asm("og_persist_cave.S", PERSIST_VA, p_defs)
    if merged:      # the hole of og_persist_store/hydrate is qm_store's; everything after it keeps its OG address
        assert symP["og_persist_boot"] == QM.QP_END and symP["og_tier_realign"] == 0x401EA570, symP
    assert SLICEC_VA + len(caveC_bin) <= PTP_MAP2_VA, f"Cave C overflows PTP_MAP2_VA: {len(caveC_bin)} B"
    assert PERSIST_VA + len(caveP_bin) <= 0x401EA800, f"Cave P overflows Log3G10 trampoline: {len(caveP_bin)} B"
    assert symP["og_persist_commit"] == PERSIST_VA

    sliceA_spec = json.loads((OG_DIR / "layer2_sliceA_patches.json").read_text())
    sliceD_spec = json.loads((OG_DIR / "layer2_sliceD_patches.json").read_text())
    caveA_bin, symA = asm("og_sliceA_cave.S", SLICEA_VA, {k: int(v, 16) for k, v in sliceA_spec["defsyms"].items()})
    caveD_bin, symD = asm("og_sliceD_cave.S", SLICED_VA, {
        **{k: int(v, 16) for k, v in sliceD_spec["defsyms"].items()},
        "AFA_EXT": L.og_afe_va,    # og_afa area-4 exit -> og_afe (OG: in fix5i cave; merged: glue)
    })
    # B2 source lives in research/
    bins, symB2 = fwlib.link(RES_DIR / "slice-B2-playback-cave.S", SLICEB2_VA, {
        "STOCK_FIT": 0x40714EF4, "STOCK_ALLOC": 0x410173B8, "STOCK_LOOKUP": 0x407E3E24, "STOCK_RELEASE": 0x408696A0,
        "STOCK_CLASS": 0x407A4F80, "STOCK_CLASS_T": 0x407A500C, "STOCK_PREVIEW": 0x407E94B8,
        "PB_PROXY": PB_VA,
    }, workdir=workdir / "og")
    caveB2_bin = bins["all"]
    caveFPB_bin, symFPB = asm("og_fixpb_cave.S", PB_VA, {"OG_FILE": symB2["og_file"], "STOCK_FIT": 0x40714EF4})
    assert symFPB["cave_pb_fit_proxy"] == PB_VA and PB_VA + len(caveFPB_bin) <= L.fixpb_va + L.fixpb_size, symFPB
    caveDiag_bin, symDiag = asm("og_diag_cave.S", SLICEDIAG_VA,
                                {"HDRM_RET": 0x40D2621C, "EXT_SEL": 0x401E81E0, "CLS1_RET": 0x40EED604, "REC_RET": 0x40D221F0})
    caveF5i_bin, symF5i = asm("og_fix5i_cave.S", FIX5I_VA, {
        "ICLS_NE": 0x40F439C0, "ICLS_EQ": 0x40F43754, "AFA_OG": symD["og_afa_og"], "AFA_KEEP": symD["og_afa_keep"]})
    caveF5r_bin, symF5r = asm("og_fix5r_cave.S", FIX5R_VA, {})
    assert symF5i["og_stype5"] == FIX5I_VA, symF5i
    assert symF5i["og_e53s"] == 0x401EA75C and symF5i["og_e53f"] == 0x401EA780, symF5i
    if merged:
        assert "og_afe" not in symF5i and symF5i["og_fix6_end"] <= L.hdr_va, symF5i
        assert len(caveF5i_bin) == LY.OG_FIX5I_SIZE_MERGED, len(caveF5i_bin)
    else:
        assert symF5i["og_afe"] == L.og_afe_va and symF5i["og_fix6_end"] <= 0x401EA800, symF5i
    assert symD["og_afa_og"] == LY.AFA_OG and symD["og_afa_keep"] == LY.AFA_KEEP, symD
    caveF6r_bin, symF6r = asm("og_fix6r_cave.S", FIX6R_VA, {"UIREC_FAIL": 0x4071F9BC, "UIREC_OK": 0x4071F750})
    assert symF6r["og_r79"] == FIX6R_VA and symF6r["og_r79_end"] <= 0x401EF140, symF6r
    assert FIX5I_VA + len(caveF5i_bin) <= 0x401EA800, f"FIX5 i-menu cave too large: {len(caveF5i_bin)} B"
    assert symF5r["og_d22"] == FIX5R_VA and symF5r["og_d06"] == 0x401EABB4, symF5r
    assert FIX5R_VA + len(caveF5r_bin) <= 0x401EAC00, f"FIX5 rec cave too large: {len(caveF5r_bin)} B"
    assert PERSIST_VA + len(caveP_bin) <= FIX5I_VA, f"Cave P overlaps FIX5 i-menu cave: {len(caveP_bin)} B"
    assert SLICED_VA + len(caveD_bin) <= FIX5R_VA, f"Cave D overlaps FIX5 rec cave: {len(caveD_bin)} B"
    assert symDiag["og_stype"] == SLICEDIAG_VA and symDiag["og_hdrm"] == 0x401EDE44, symDiag
    assert SLICEDIAG_VA + len(caveDiag_bin) <= 0x401EE000, f"Cave DIAG too large: {len(caveDiag_bin)} B"
    assert SLICEB2_VA + len(caveB2_bin) <= 0x401E95E0, f"Cave B2 too large: {len(caveB2_bin)} B"
    assert SLICED_VA + len(caveD_bin) <= 0x401EAC00, f"Cave D too large: {len(caveD_bin)} B"
    assert SLICEA_VA + len(caveA_bin) <= FIX6R_VA, f"Cave A overlaps FIX6 R79 cave: {len(caveA_bin)} B"
    assert symA["og_nraw_copy"] == LY.OG_NRAW_COPY_VA == SLICEA_VA, "og_nraw_copy must be at +0x000"
    assert symA["og_nraw_budget"] == LY.OG_NRAW_BUDGET_VA, symA["og_nraw_budget"]

    txt_chunks = [
        ("C3-TXT-POOL-0", 0x401EF140, 0x401F0000),
        ("C3-TXT-POOL-1", 0x401E9D00, 0x401EA400),
        ("C3-TXT-POOL-2", 0x401EAC00, 0x401EB000),
        ("C3-TXT-POOL-3", 0x401E95E0, POOL3_END_MERGED if merged else POOL3_END_OG),
    ]

    def P(pid, va, data, note, before=None):
        img.patch(GROUP, pid, va, data, before, note)

    # 1. Place caves
    P("CAVE-C", SLICEC_VA, caveC_bin, "Slice C cave (text, quality subpage)", bytes(len(caveC_bin)))
    P("CAVE-P", PERSIST_VA, caveP_bin, "SNOR persistence cave (carrier 0x02000E25)", bytes(len(caveP_bin)))
    P("CAVE-A", SLICEA_VA, caveA_bin, "Quality / Slice A 4K Open Gate cave", bytes(len(caveA_bin)))

    # 2. Compact 29x11 UTF-16LE text index + split pool across XIP gaps
    strings_data = json.loads((RES_DIR / "slicec_strings.json").read_text())
    tids = [f"0x{t:04x}" for t in range(0x6009, 0x6014)]
    idx_buf = bytearray()
    chunk_bufs = [bytearray() for _ in txt_chunks]
    c_i = 0
    dedup: dict[bytes, tuple[int, int]] = {}
    for lang in range(29):
        for tid_hex in tids:
            if isinstance(strings_data, dict):
                s_map = strings_data.get(tid_hex) or strings_data.get(tid_hex.upper()) or strings_data.get(str(int(tid_hex, 16)))
                s = s_map[lang] if isinstance(s_map, list) else s_map[str(lang)]
            else:
                entry = strings_data[lang]
                s = entry[tid_hex] if isinstance(entry, dict) else entry[int(tid_hex, 16) - 0x6009]
            enc = (s + "\x00").encode("utf-16-le")
            if enc not in dedup:
                while True:
                    _, c_start, c_end = txt_chunks[c_i]
                    buf = chunk_bufs[c_i]
                    while len(buf) % 4 != 0:
                        buf.append(0)
                    if c_start + len(buf) + len(enc) <= c_end:
                        va_str = c_start + len(buf)
                        buf.extend(enc)
                        dedup[enc] = (va_str, len(s) * 2)
                        break
                    c_i += 1
                    assert c_i < len(txt_chunks), "TXT_POOL_CHUNKS overflow!"
            va_str, byte_len = dedup[enc]
            assert va_str < 0x42000000
            idx_buf.extend(struct.pack("<II", va_str, byte_len))
    assert len(idx_buf) == 29 * 11 * 8 == L.text_idx_size
    P("C3-TXT-IDX", IDX_VA, bytes(idx_buf), "Compact 29x11 UTF-16LE text index", bytes(len(idx_buf)))
    for (cid, c_start, c_end), buf in zip(txt_chunks, chunk_bufs):
        if buf:
            P(cid, c_start, bytes(buf), f"SPI-NOR XIP UTF-16LE text pool ({len(buf)} B)", bytes(len(buf)))

    # 3. C3-HOOK + C4 4-Tier Quality Subpage (0x4D)
    if not merged:
        P("C3-HOOK", 0x40338EE8, fwlib.enc_b(0x40338EE8, symC["cave_og_text_entry"], link=False),
          "Text resolver -> cave_og_text_entry", bytes.fromhex("46c2fa17"))

    slicec_rows = {r["id"]: r for r in json.loads((RES_DIR / "slicec_patches.json").read_text())}
    for pid in ("C4-HOOK", "C4-L3030", "C4-PGB", "C4-PGE", "C4-PGN", "C4-OPEN", "C4-COMMIT", "C4-TEXT"):
        r = slicec_rows[pid]
        va = int(r["va"], 16)
        before_b = bytes.fromhex(r["before"])
        if pid == "C4-HOOK":
            after_b = fwlib.enc_b(va, symC["cave_quality_vis"], link=False)
        elif pid == "C4-PGB":
            after_b = struct.pack("<Q", symC["cave_quality_rows"])
        elif pid == "C4-PGE":
            after_b = struct.pack("<Q", symC["cave_quality_events"])
        elif pid == "C4-OPEN":
            after_b = fwlib.enc_b(va, symC["cave_tier_cursor"], link=True) + NOP4 * 4
        elif pid == "C4-COMMIT":
            after_b = fwlib.enc_b(va, symC["cave_tier_commit"], link=False)
        elif pid == "C4-TEXT":
            after_b = fwlib.enc_b(va, symC["cave_tier_text"], link=True)
        else:
            after_b = bytes.fromhex(r["after"])
        P(pid, va, after_b, r["note"], before_b)

    P("C4-HDR-TITLE", 0x439E40FC, struct.pack("<H", 0x600F),
      "Subpage 0x4D header title text_id 0x0404 -> 0x600F", struct.pack("<H", 0x0404))

    # 4. SNOR Persistence hooks
    P("P-BOOT", 0x40FD8A68, fwlib.enc_b(0x40FD8A68, symP["og_persist_boot"], link=True),
      "Boot settings load -> hydrate 4-tier quality", bytes.fromhex("c4110094"))
    P("P-REINIT", 0x40FD8EA4, fwlib.enc_b(0x40FD8EA4, symP["og_persist_reinit"], link=True),
      "Full re-init -> re-hydrate 4-tier quality", bytes.fromhex("f1100094"))

    # 5. HW4-TATTR + LOG3G10-B1 (stock stsd colr; shared COLR group owns these two words in the merged build)
    for va, old_hex, new_hex in [
        (0x40338F6C, "0b0140b9", "cb768152"), (0x40339034, "080140b9", "c8768152"),
        (0x40339070, "0a0140b9", "ca768152"), (0x40339134, "0a0140b9", "ca768152"),
        (0x40339228, "080140b9", "c8768152"), (0x40339280, "080140b9", "c8768152"),
        (0x40339324, "0a0140b9", "ca768152"), (0x403393E8, "0a0140b9", "ca768152"),
    ]:
        P(f"HW4-TATTR-{va:08X}", va, bytes.fromhex(new_hex), "Text attr getter: clamp tid vs 0xBB6", bytes.fromhex(old_hex))
    if not merged:
        P("LOG3G10-B1a", 0x403539F0, bytes.fromhex("e83340b9"), "Restore stock stsd colr A", bytes.fromhex("d457fa17"))
        P("LOG3G10-B1b", 0x40353A34, bytes.fromhex("e93740b9"), "Restore stock stsd colr B", bytes.fromhex("cf57fa17"))

    # --- Layer 2: Slice A, Slice B2, Slice D, C1, C5 ---
    veneer = {}
    if merged:
        veneer = {**{i: L.hk_rate_rows_va for i in ("AE-CPY0", "AE-CPY1", "AE-CPY2")},
                  **{i: L.hk_budget_va for i in ("AE-BUD0", "AE-BUD1")}}
    for p in sliceA_spec["patches"]:
        if p["id"] == "CAVE-A":
            continue
        if merged and p["id"] in MERGED_SKIP:
            continue
        va = int(p["va"], 16)
        if p["id"] == "A-SEL":
            P(p["id"], va, fwlib.enc_b(va, symDiag["og_select4"], link=False),
              "FIX4 og_select4: og_kind from eff. props 0x04001F1E/0x2112; plan unchanged", bytes.fromhex(p["before"]))
            continue
        before_b = bytes.fromhex(p["before"])
        if p["id"] in veneer:
            assert p.get("link") and p["sym"] in ("og_nraw_copy", "og_nraw_budget")
            after_b = fwlib.enc_b(va, veneer[p["id"]], link=True)
        elif p.get("ptr64") and "sym" in p:
            after_b = struct.pack("<Q", symA[p["sym"]])
        elif "sym" in p:
            after_b = fwlib.enc_b(va, symA[p["sym"]], link=bool(p.get("link", False)))
        else:
            after_b = bytes.fromhex(p["after"])
        P(p["id"], va, after_b, p["note"] + (" (merged: veneer)" if p["id"] in veneer else ""), before_b)

    P("CAVE-DIAG", SLICEDIAG_VA, caveDiag_bin, "Layer 2 FIX cave (og_stype + og_hdrm + FIX4 og_kind writers + REC latch)",
      bytes(len(caveDiag_bin)))
    P("FIX-STYPE", 0x4113423C, fwlib.enc_b(0x4113423C, symF5i["og_stype5"], link=False),
      "sensor type class-5 default 9 -> og_stype5 (FIX5: N-RAW plan + props (6,3) -> 17; else og_kind==3 -> 17)",
      bytes.fromhex("20018052"))
    P("CAVE-FIX5I", FIX5I_VA, caveF5i_bin, "FIX5 i-menu cave (og_stype5, og_flip, og_icls) + FIX6 F6/F6-D (og_e53s, og_e53f"
      + ("" if merged else ", og_afe") + ")", bytes(len(caveF5i_bin)))
    P("FIX5-I2", 0x40F43750, fwlib.enc_b(0x40F43750, symF5i["og_icls"], link=False),
      "i-menu 16:9->OG: equal-class light path -> og_icls (force re-plan + sensor request when props OG, sensor 16:9)",
      bytes.fromhex("81130054"))
    P("CAVE-FIX5R", FIX5R_VA, caveF5r_bin, "FIX5 record-abort discriminator cave (og_d22, og_d06)", bytes(len(caveF5r_bin)))
    P("FIX5-R1b", 0x40D1F744, fwlib.enc_b(0x40D1F744, symF5r["og_d06"], link=True),
      "OG only: pre-check 0x3B/6 posts 0x1000 (reason 1) instead of 0x4000 (reason 3)", bytes.fromhex("e1031232"))
    P("CAVE-FIX6R", FIX6R_VA, caveF6r_bin, "FIX6 UI record size-arm cave (og_r79: N-RAW OG LV size 3 accepted)",
      bytes(len(caveF6r_bin)))
    P("FIX6-R79", 0x4071F6E8, fwlib.enc_b(0x4071F6E8, symF6r["og_r79"], link=False),
      "UI record task size arm 0: OG (LV size 3, S.type 6, og_kind 3) passes instead of refusal (0x12,4)",
      bytes.fromhex("881740b9"))
    P("FIX2-F2a", 0x40D2130C, bytes.fromhex("1f140071"),
      "ring count (settings path): cmp w0,#4 -> #5 so group 4 gets 0xAD", bytes.fromhex("1f100071"))
    P("FIX2-F2b", 0x40D21398, bytes.fromhex("1f140071"),
      "ring count (headroom path): cmp w0,#4 -> #5 so group 4 gets 0xAD", bytes.fromhex("1f100071"))
    P("FIX2-F3", 0x40D26218, fwlib.enc_b(0x40D26218, symDiag["og_hdrm"], link=False),
      "N-RAW headroom guard: group 4 (OG) -> group 1 row (og_hdrm)", bytes.fromhex("aa6240b9"))
    P("FIX4-REC2", 0x40D221EC, fwlib.enc_b(0x40D221EC, symDiag["og_rec_latch"], link=False),
      "record start: re-latch og_kind=3 before MOVIE_WORK freeze (OG only)", bytes.fromhex("d30200b9"))
    P("FIX3-G4a", 0x43E9E138, struct.pack("<Q", 0x406D17B4),
      "NCTG desc21 jt[3] (OG) -> mode-4 target 0x406D17B4", struct.pack("<Q", 0x406D17E0))
    P("FIX3-G4b", 0x43E9E178, struct.pack("<Q", 0x406D188C),
      "NCTG desc22 jt[3] (OG) -> mode-4 target 0x406D188C", struct.pack("<Q", 0x406D1858))

    for ip in json.loads((OG_DIR / "fix3_imenu_patches.json").read_text()):
        P(ip["id"], int(ip["va"], 16), bytes.fromhex(ip["after"]), "FIX3 i-menu OG: " + ip["note"], bytes.fromhex(ip["before"]))

    # Slice B2 playback cave + 44 hook sites + B2-DSLOT-a/b
    P("CAVE-B2", SLICEB2_VA, caveB2_bin, "Layer 2 Slice B2 playback cave (FIX7: cave_pb_fit non-3:2 exit -> PB proxy check)",
      bytes(len(caveB2_bin)))
    P("CAVE-FIX7PB", PB_VA, caveFPB_bin, "FIX7 PB: OG clip 1920x1080 MP4-proxy play -> 3:2 fit (og_file of the playback record)",
      bytes(len(caveFPB_bin)))
    grp_to_sym = {
        "fit": ("cave_pb_fit", True), "class-tail": ("cave_pb_class", False), "carve": ("cave_pb_carve", True),
        "cls": ("cave_pb_cls", True), "cls_t": ("cave_pb_cls_t", True), "preview": ("cave_pb_preview", True),
    }
    for idx_b, row in enumerate(json.loads((RES_DIR / "slice-B2-playback-sites.json").read_text())):
        va = int(row["site"], 16)
        sym_name, is_bl = grp_to_sym[row["group"]]
        P(f"B2-{row['group']}-{idx_b:02d}", va, fwlib.enc_b(va, symB2[sym_name], link=is_bl),
          f"Slice B2 {sym_name}", bytes.fromhex(row["before"]))
    P("B2-DSLOT-a", 0x407ED368, bytes.fromhex("7b7b1f53"),
      "Double decode slot = 2*w27 (lsl w27,w27,#1)", bytes.fromhex("1b008452"))
    P("B2-DSLOT-b", 0x407ED370, NOP4, "Double decode slot nop (was movk w27,#0x2ec,lsl#16)", bytes.fromhex("9b5da072"))

    # Slice D LV/AF/Zoom cave + 29 hook sites
    P("CAVE-D", SLICED_VA, caveD_bin, "Layer 2 Slice D LV/AF/Zoom cave", bytes(len(caveD_bin)))
    for p in sliceD_spec["patches"]:
        va = int(p["va"], 16)
        if p["id"] == "D-H10a":
            P(p["id"], va, fwlib.enc_b(va, symDiag["og_cls1_4"], link=False),
              "FIX4 og_cls1_4: AF class + og_kind from eff. props, keep in plan 0x13/0/0x14", bytes.fromhex(p["before"]))
            continue
        P(p["id"], va, fwlib.enc_b(va, symD[p["sym"]], link=bool(p["link"])), p["note"], bytes.fromhex(p["before"]))

    # C1: 4K 3:2 rows ONLY
    for pid in ("C1-H3011", "C1-H3012", "C1-H3013", "C1-T3011", "C1-T3012", "C1-T3013",
                "C1-L57", "C1-L58", "C1-L59", "C1-I3012", "C1-I3013"):
        r = slicec_rows[pid]
        P(pid, int(r["va"], 16), bytes.fromhex(r["after"]), r["note"], bytes.fromhex(r["before"]))

    # C5: Sanitizer, size map #1, relocated size map #2, PTP MovScreenSize
    for pid in ("C5-S1", "C5-S2", "C5-M1", "C5-M1N", "C5-M2T", "C5-M2a", "C5-M2b", "C5-M2N", "C5-PTP", "C5-PTPN"):
        r = slicec_rows[pid]
        va = int(r["va"], 16)
        before_b = bytes.fromhex(r["before"])
        after_b = bytes.fromhex(r["after"])
        if pid == "C5-M2T":
            va = PTP_MAP2_VA
            before_b = bytes(len(after_b))
        elif pid == "C5-M2a":
            after_b = struct.pack("<I", 0xD2800000 | ((PTP_MAP2_VA & 0xFFFF) << 5) | 0)
        elif pid == "C5-M2b":
            after_b = struct.pack("<I", 0xF2A00000 | (((PTP_MAP2_VA >> 16) & 0xFFFF) << 5) | 0)
        P(pid, va, after_b, r["note"], before_b)

    # export symbols (shared glue / PR need og_aux, og_jt3, cave_og_text_entry, ...)
    allsyms = {**symC, **symA, **symD}
    out = {k: allsyms[k] for k in ("og_aux", "og_jt3", "og_nraw_copy", "og_nraw_budget", "cave_og_text_entry",
                                   "og_afa_og", "og_afa_keep", "cave_tier_cursor", "cave_tier_commit", "cave_tier_text")}
    out["og_file"] = symB2["og_file"]
    for k, v in out.items():
        if k in syms and syms[k] != v:
            raise fwlib.PatchError(f"apply_og: symbol {k} already {syms[k]:#x}, OG has {v:#x}")
    syms.update(out)
    return out
