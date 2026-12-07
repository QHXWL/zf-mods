#!/usr/bin/env python3
"""Verify Zf C 3.01 pins, 26-instruction AArch64 stub encoding, and camera font glyphs for zf-battery."""
import argparse
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS_H = ROOT / "src" / "zf_battery_pins.h"
MODULE_C = ROOT / "src" / "module.c"

VA_BASE = 0x40160000
DATA_VBASE = 0x0A028369C0 - 0x47A59C0
FONT_TABLE_VA = 0x437EECD0
ALIGN_TABLE_VA = 0x437F52C0
H_ALIGN_MAP_VA = 0x429AD050
V_ALIGN_MAP_VA = 0x43EB210C
STYLE_TABLE_ADDR = 0x0A028332B8
SURFACE_TABLE_VA = 0x429E7840

# Expected 26-instruction AArch64 synchronous pre-render re-dirty stub (104 B + 3 x u64 literals = 128 B).
EXPECTED_STUB_INSNS = (
    0x58000349,  # ldr  x9,  [pc, #0x68]    ; mailbox_va = el1_buf_addr + 224
    0xB40002E9,  # cbz  x9,  tail (+0x60)
    0xF940012A,  # ldr  x10, [x9]           ; owned_obj (0 = disarmed)
    0xB40002AA,  # cbz  x10, tail (+0x60)
    0x5800034C,  # ldr  x12, [pc, #0x68]    ; &applv_page (literal +0x78)
    0xF940018C,  # ldr  x12, [x12]          ; applv_page
    0xB400024C,  # cbz  x12, tail (+0x60)
    0xF940258C,  # ldr  x12, [x12, #0x48]   ; FxGuiPool *
    0xB400020C,  # cbz  x12, tail (+0x60)
    0xF940058C,  # ldr  x12, [x12, #0x08]   ; pool->ptrs
    0xB40001CC,  # cbz  x12, tail (+0x60)
    0xF952BD8C,  # ldr  x12, [x12, #0x2578] ; ptrs[1199]
    0xEB0A019F,  # cmp  x12, x10            ; live slot 1199 == owned_obj?
    0x54000161,  # b.ne tail (+0x60)
    0xF940214B,  # ldr  x11, [x10, #0x40]   ; owned_obj->parent
    0xEB00017F,  # cmp  x11, x0             ; rendering our parent surface?
    0x54000101,  # b.ne tail (+0x60)
    0x3940A14B,  # ldrb w11, [x10, #0x28]   ; owned_obj->visible
    0x340000CB,  # cbz  w11, tail (+0x60)
    0xF940052D,  # ldr  x13, [x9, #0x08]    ; anchor_obj (el1_buf_addr + 232)
    0xB400008D,  # cbz  x13, tail (+0x60)
    0x3940F1AD,  # ldrb w13, [x13, #0x3c]   ; anchor_obj->dirty
    0x3400004D,  # cbz  w13, tail (+0x60)
    0x3900F14B,  # strb w11, [x10, #0x3c]   ; owned_obj->dirty = visible
    0x58000090,  # ldr  x16, [pc, #0x10]    ; stock 0x40330628 (literal +0x70)
    0xD61F0200,  # br   x16
)

# Characters absent from at least one Nikon Zf C 3.01 CJK menu font (zh-TW / zh-CN / ja / ko).
UNDRAWABLE = set("$&'<=?@\\^_`jq{|}~")
NONVISIBLE_RE = re.compile(r"^(?:(?:zf|core|camera|card|rtos)\.[a-z0-9_.]+|zf-battery on=)$")


def parse_hex_token(tok: str) -> int:
    t = tok.strip().lower().rstrip("u")
    return int(t, 16)


def check_stub_and_glyphs() -> None:
    src = MODULE_C.read_text(encoding="utf-8")

    m_first = re.search(r"#define\s+STUB_FIRST_INSN\s+UINT32_C\((0x[0-9a-fA-F]+)\)", src)
    if not m_first or int(m_first.group(1), 16) != EXPECTED_STUB_INSNS[0]:
        raise AssertionError("STUB_FIRST_INSN macro mismatch in src/module.c")

    m_stub = re.search(r"static const uint32_t stub_insns\[26\]\s*=\s*\{([^}]+)\}", src, re.S)
    if not m_stub:
        raise AssertionError("Missing stub_insns[26] in src/module.c")
    actual_insns = tuple(parse_hex_token(tok) for tok in m_stub.group(1).split(",") if tok.strip())
    if actual_insns != EXPECTED_STUB_INSNS:
        raise AssertionError(f"stub_insns mismatch: {len(actual_insns)} words")

    # Verify visible string literals contain only characters drawable in all 29 Zf UI languages.
    stripped = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), src, flags=re.S)
    stripped = re.sub(r"//[^\n]*", "", stripped)
    stripped = re.sub(r"'(\\.|[^'\\])'", "' '", stripped)
    bad = []
    for lineno, line in enumerate(stripped.splitlines(), 1):
        if line.lstrip().startswith("#include"):
            continue
        for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', line):
            if NONVISIBLE_RE.match(lit) or lit in {"zfbt", "on", "original.ui"}:
                continue
            text = re.sub(r"\\[nt0]", "", lit)
            miss = "".join(sorted({c for c in text if not (0x20 <= ord(c) < 0x7F and c not in UNDRAWABLE)}))
            if miss:
                bad.append(f"src/module.c:{lineno} {lit!r} ({miss})")
    if bad:
        raise AssertionError("Undrawable characters in visible strings: " + "; ".join(bad))

    print(f"OK: verified 26-instruction AArch64 stub ({len(actual_insns) * 4} B + 24 B literals = 128 B) and CJK-safe camera UI strings")


def verify_eg(eg_path: Path) -> None:
    header = PINS_H.read_text(encoding="utf-8")
    data = eg_path.read_bytes()

    fns = {
        "POOL_SLOT": 0x403A1060,
        "INIT_TEXT_OBJ": 0x403FB9A4,
        "SURFACE_INSERT": 0x40400714,
        "SET_BOUNDS": 0x40400208,
        "LOAD_ASCII_SLOT": 0x403FC878,
        "BIND_LABEL_SLOT": 0x404001F0,
        "MEASURE_TEXT": 0x40329284,
        "SET_FG_COLOR": 0x404005B0,
        "SET_PARENT": 0x404007F8,
        "SET_VISIBLE": 0x40400220,
        "SET_DIRTY": 0x403FB980,
        "APPLV_REDRAW": 0x4042CF30,
        "SURFACE_RENDER": 0x40400384,
        "COMMIT_SUBMIT": 0x403F9D98,
    }
    for name, addr in fns.items():
        m_addr = re.search(rf"#define ZF_FN_{name}_ADDR\s+UINT64_C\((0x[0-9a-fA-F]+)\)", header)
        if not m_addr or int(m_addr.group(1), 16) != addr:
            raise AssertionError(f"Address macro mismatch for {name}")
        m = re.search(rf"#define ZF_PREIMAGE_{name}\s*\\\s*\{{([^}}]+)\}}", header)
        if not m:
            raise AssertionError(f"Missing preimage macro for {name}")
        expected = bytes(parse_hex_token(tok) for tok in m.group(1).split(",") if tok.strip())
        actual = data[addr - VA_BASE : addr - VA_BASE + 16]
        if actual != expected:
            raise AssertionError(f"Preimage mismatch at {name} (0x{addr:08x}): {actual.hex()} != {expected.hex()}")

    surfs = struct.unpack_from("<3Q", data, SURFACE_TABLE_VA - VA_BASE)
    if surfs != (0x0A0341D808, 0x0A0341D920, 0x0A0341DA38):
        raise AssertionError(f"Unexpected APPLV surface table @ 0x429E7840: {[hex(s) for s in surfs]}")

    for macro, exp_val in (
        ("ZF_EVF_ACTIVE_ADDR", 0x0A033768A8),
        ("ZF_APPLV_LCD_SURFACE_ADDR", 0x0A0341D808),
        ("ZF_APPLV_HDMI_SURFACE_ADDR", 0x0A0341D920),
        ("ZF_APPLV_EVF_SURFACE_ADDR", 0x0A0341DA38),
        ("ZF_APPLV_LAYOUT_MODE_ADDR", 0x0A02834AF8),
        ("ZF_APPLV_STATE_ADDR", 0x0A034593F0),
        ("ZF_PAGE_STACK_VEC_ADDR", 0x0A03401C20),
        ("ZF_APPLV_LETTERBOX_SHADOW_ADDR", 0x0A0341C8E4),
        ("ZF_APPLV_LIVE_STATE_ADDR", 0x0A0341C9B0),
        ("ZF_APPLV_STATE3_REC_FLAG_ADDR", 0x0A0341CF4E),
        ("ZF_APPLV_SHADOW_STATE_ADDR", 0x0A0341D068),
        ("ZF_NEIGHBOR_WID14_ADDR", 0x0A02836900),
        ("ZF_NEIGHBOR_WID2B_ADDR", 0x0A0283C350),
        ("ZF_NEIGHBOR_WID30_ADDR", 0x0A0283CF80),
        ("ZF_NEIGHBOR_WID33_ADDR", 0x0A0283D200),
        ("ZF_NEIGHBOR_WID44_ADDR", 0x0A0283E880),
        ("ZF_COMMIT_CB_ADDR", 0x403F9D34),
        ("ZF_GUI_PRERENDER_PORT_ADDR", 0x0A0304EFE8),
        ("ZF_GUI_PRERENDER_STOCK_FN", 0x40330628),
        ("ZF_BATTERY_CAVE_ADDR", 0x4127C000),
    ):
        m_val = re.search(rf"#define {macro}\s+UINT64_C\((0x[0-9a-fA-F]+)\)", header)
        if not m_val or int(m_val.group(1), 16) != exp_val:
            raise AssertionError(f"Macro mismatch for {macro}")

    for port_va in (0x40329110, 0x40329164):
        port_ins = struct.unpack_from("<4I", data, port_va - VA_BASE)
        if port_ins != (0xD29DFD08, 0xF2A06088, 0xF2C00148, 0xF2E00008):
            raise AssertionError(f"Unexpected pre-render port instructions at 0x{port_va:08x}: {[hex(x) for x in port_ins]}")
    if data[0x4127C000 - VA_BASE : 0x4127C000 - VA_BASE + 128] != b"\x00" * 128:
        raise AssertionError("DRAM cave 0x4127C000..0x4127C080 is not all-zero")

    cb_ins = struct.unpack_from("<4I", data, 0x403F9D34 - VA_BASE)
    if cb_ins != (0xA9BF7BF3, 0x97FFAA1B, 0x52800233, 0x72A01013):
        raise AssertionError(f"Unexpected callback prologue at 0x403F9D34: {[hex(x) for x in cb_ins]}")
    p2_ins = struct.unpack_from("<4I", data, 0x403FF640 - VA_BASE)
    if p2_ins != (0x321F03E1, 0x321F03E2, 0xF84107FE, 0x17FFE9D3):
        raise AssertionError(f"Unexpected Plane-2 wrapper at 0x403FF640: {[hex(x) for x in p2_ins]}")

    for wid, exp_sub, exp_cnt in (
        (0x14, 0x0A02836900, 2),
        (0x2B, 0x0A0283C350, 4),
        (0x30, 0x0A0283CF80, 4),
        (0x33, 0x0A0283D200, 4),
        (0x44, 0x0A0283E880, 2),
    ):
        desc_va = struct.unpack_from("<Q", data, (0x429E86C8 - VA_BASE) + wid * 8)[0]
        cnt = data[(desc_va - DATA_VBASE) + 2]
        sub_va = struct.unpack_from("<Q", data, (desc_va - DATA_VBASE) + 8)[0]
        if (sub_va, cnt) != (exp_sub, exp_cnt):
            raise AssertionError(f"Neighbor wid 0x{wid:02x} mismatch: {(hex(sub_va), cnt)}")

    applv_state_ins = struct.unpack_from("<6I", data, 0x4046ECCC - VA_BASE)
    if applv_state_ins != (0xD2927E08, 0xF2A068A8, 0xF2C00148, 0xF2E00008, 0xB9400100, 0xD65F03C0):
        raise AssertionError(f"Unexpected instructions at 0x4046ECCC: {[hex(x) for x in applv_state_ins]}")
    exp_mode_ins = struct.unpack_from("<4I", data, 0x40431ED8 - VA_BASE)
    if exp_mode_ins != (0xB9403668, 0x321D07E0, 0x12001D01, 0x390002C8):
        raise AssertionError(f"Unexpected prop 0x230B instructions at 0x40431ED8: {[hex(x) for x in exp_mode_ins]}")
    evf_fn_ins = struct.unpack_from("<2I", data, 0x4039F1F0 - VA_BASE)
    if evf_fn_ins != (0xD28D1508, 0xF2A066E8):
        raise AssertionError(f"Unexpected instructions at 0x4039F1F0: {[hex(x) for x in evf_fn_ins]}")
    layout_mode_ins = struct.unpack_from("<4I", data, 0x4042DE90 - VA_BASE)
    if layout_mode_ins != (0xD2895F08, 0xF2A05068, 0xF2C00148, 0xF2E00008):
        raise AssertionError(f"Unexpected instructions at 0x4042DE90: {[hex(x) for x in layout_mode_ins]}")
    page_stack_ins = struct.unpack_from("<4I", data, 0x403E49D8 - VA_BASE)
    if page_stack_ins != (0xD2838408, 0xF2A06808, 0xF2C00148, 0xF2E00008):
        raise AssertionError(f"Unexpected instructions at 0x403E49D8: {[hex(x) for x in page_stack_ins]}")
    lv_page_ins = struct.unpack_from("<3I", data, 0x4046F104 - VA_BASE)
    if lv_page_ins != (0x528000A0, 0x5280C3A1, 0x97FDD46A):
        raise AssertionError(f"Unexpected instructions at 0x4046F104: {[hex(x) for x in lv_page_ins]}")
    rec_mode_ins = struct.unpack_from("<2I", data, 0x404708B4 - VA_BASE)
    if rec_mode_ins != (0x52800140, 0x97FEF5A0):
        raise AssertionError(f"Unexpected Movie Rec layout_mode instructions @ 0x404708B4: {[hex(x) for x in rec_mode_ins]}")
    zoom_mode_ins = struct.unpack_from("<5I", data, 0x40475DC0 - VA_BASE)
    if zoom_mode_ins != (0x52800134, 0x2A1403E0, 0x97FEE05C, 0x2A1303E0, 0x97FEDC58):
        raise AssertionError(f"Unexpected LV Zoom layout_mode instructions @ 0x40475DC0: {[hex(x) for x in zoom_mode_ins]}")
    for idx, exp_mode, exp_cnt in ((0, 0, 83), (9, 9, 14), (10, 10, 8)):
        m_id, _, _, cnt, _ = struct.unpack_from("<IIQII", data, 0x429E8E30 - VA_BASE + idx * 0x18)
        if (m_id, cnt) != (exp_mode, exp_cnt):
            raise AssertionError(f"Unexpected 0x429E8E30[{idx}]: mode={m_id}, cnt={cnt}")
    sync_ins = struct.unpack_from("<7I", data, 0x4042EA04 - VA_BASE)
    if sync_ins != (0xD29A0D09, 0xF2A06829, 0x39460D08, 0xF2C00149, 0xF2E00009, 0x2A2803E8, 0x39060D28):
        raise AssertionError(f"Unexpected 0x0A0341D068+0x183 sync instructions @ 0x4042EA04: {[hex(x) for x in sync_ins]}")
    lbox_ins = struct.unpack_from("<6I", data, 0x40421558 - VA_BASE)
    if lbox_ins != (0xD2991C94, 0xF2E0000A, 0xF2A06834, 0x9B092913, 0xF2C00154, 0xF2E00014):
        raise AssertionError(f"Unexpected 0x0A0341C8E4 letterbox instructions @ 0x40421558: {[hex(x) for x in lbox_ins]}")

    rem_lcd, rem_evf = struct.unpack_from("<2I", data, (STYLE_TABLE_ADDR - DATA_VBASE) + 0x0C * 8)
    if (rem_lcd, rem_evf) != (0x4AF, 0x4A6):
        raise AssertionError(f"Unexpected style 0x0C fonts: {(hex(rem_lcd), hex(rem_evf))}")

    expected_fonts = (
        (0x4AD, 28, 1),
        (0x4A4, 36, 1),
        (0x4B6, 22, 1),
        (0x4B9, 20, 1),
        (0x4BC, 18, 1),
        (0x4BF, 16, 1),
    )
    for fid, exp_h, exp_align in expected_fonts:
        rec = data[(FONT_TABLE_VA - VA_BASE) + fid * 16 : (FONT_TABLE_VA - VA_BASE) + fid * 16 + 16]
        family, height, style_flags, w_pct, out_px = rec[0], rec[1], rec[2], rec[3], rec[4]
        align = struct.unpack_from("<I", data, (ALIGN_TABLE_VA - VA_BASE) + fid * 4)[0]
        if (family, height, style_flags, w_pct, out_px) != (21, exp_h, 0, 80, 2):
            raise AssertionError(f"Font 0x{fid:x} unexpected descriptor: {list(rec[:8])}")
        if align != exp_align:
            raise AssertionError(f"Font 0x{fid:x} align mismatch: {align} != {exp_align}")

    h_map_1 = struct.unpack_from("<I", data, (H_ALIGN_MAP_VA - VA_BASE) + 1 * 4)[0]
    v_map_2 = struct.unpack_from("<I", data, (V_ALIGN_MAP_VA - VA_BASE) + 2 * 4)[0]
    if h_map_1 != 0 or v_map_2 != 0:
        raise AssertionError(f"Alignment map mismatch: h_map[1]={h_map_1}, v_map[2]={v_map_2}")

    icons = struct.unpack_from("<7H", data, 0x429E8004 - VA_BASE)
    if icons != (0x0973, 0x0969, 0x096B, 0x096D, 0x096F, 0x0971, 0x0974):
        raise AssertionError(f"Unexpected battery icon table @ 0x429E8004: {icons}")

    expected_sub0_lcd = (0x1CA8, 0x1CAB, 0x1CAE, 0x1CB7, 0x1CB1, 0x1CB4)
    expected_sub0_evf = (0x1F3A, 0x1F3D, 0x1F3D, 0x1F46, 0x1F40, 0x1F43)
    expected_sub0_evf_crop = (0x2566, 0x2569, 0x2569, 0x2572, 0x256C, 0x256F)
    for idx in range(6):
        w_addr = 0x0A028369A0 + idx * (5 * 0x50)
        ids = struct.unpack_from("<4I", data, w_addr - DATA_VBASE + 0x20)
        if ids[0] != expected_sub0_lcd[idx] or ids[2] != expected_sub0_evf[idx] or ids[3] != expected_sub0_evf_crop[idx]:
            raise AssertionError(f"Widget 0x{0x15 + idx:02x} sub0 IDs mismatch: {[hex(x) for x in ids]}")

    print(
        f"OK: verified {len(fns)} function preimages, EVF/LCD/HDMI surfaces, EVF flag 0x0A033768A8, "
        f"Remaining-Photos style 0x0C + {len(expected_fonts)} fonts, alignment maps, icon table, "
        f"cave 0x4127C000, and 6 battery widgets against {eg_path.name}"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify zf-battery C 3.01 pins, stub encoding, and UI glyphs.")
    ap.add_argument("--eg", type=Path, help="Path to a decrypted Nikon Zf C 3.01 EG payload (.eg.bin)")
    args = ap.parse_args()

    check_stub_and_glyphs()
    if args.eg is not None:
        verify_eg(args.eg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
