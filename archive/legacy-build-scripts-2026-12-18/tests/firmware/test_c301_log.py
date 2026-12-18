"""Host/static tests for the c301_log per-format Tone Mode / Log menu stage.

Run with::

    python3 -m unittest discover -s tests/firmware -p 'test_c301_log*.py' -v

No camera, QEMU or SD card is touched.  The fixture is a sparse image holding
the exact checked stock preimage windows plus zero caves, so the builder runs
its real byte checks and the tests can assert on every emitted structure.
"""
from __future__ import annotations

import shutil
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2] / "tools" / "firmware"))

from c301_log import build, curve, curves, donors, eg, handlers, menu, metadata, preimage as P, qt_meta, state, text, vui  # noqa: E402
from c301_log import state as state_module  # noqa: E402
from c301_log.formats import (  # noqa: E402
    EXPECTED_ROW_COUNTS,
    FORMAT_ORDER,
    FORMATS,
    LOG_MODES,
    SUBMENU_ROW_COUNTS,
    VIRTUAL_LABEL_TIDS,
    VIRTUAL_LOG_ROW_IDS,
    row_count_signature,
    submenu_row_signature,
)

CODE_CAVE = 0x40198000
DATA_CAVE = 0xA02B70000


def synthetic_labels():
    rows = []
    for lang in range(P.LANG_COUNT):
        rows.append({"nlog": "N-Log", "sdr": "SDR", "hlg": "HLG"})
    # Arabic row: the stock string carries a right-to-left marker.
    rows[28]["nlog"] = "\u200fN-Log"
    return rows


def fixture(labels=None):
    image = eg.BaseEG.sparse(eg.stock_regions(code_cave_va=CODE_CAVE, data_cave_vma=DATA_CAVE))
    return image, (labels if labels is not None else synthetic_labels())


def built(install=False, labels=None):
    image, labels = fixture(labels)
    return build.build_image(image, CODE_CAVE, DATA_CAVE, stock_labels=labels,
                             mode_curves=curves.synthetic_mode_curves(),
                             initial_mode="none", install=install)


class PreimageTests(unittest.TestCase):
    def test_checked_preimages_parse(self):
        self.assertEqual(len(P.TONE_PAGE_DESC), 0x50)
        self.assertEqual(len(P.TONE_ROWS), 9 * 44)
        self.assertEqual(len(P.TONE_EVENTS), 9 * 8)
        self.assertEqual(P.layout_row_count(), 9)
        records = P.row_records()
        self.assertEqual([P.row_iid(r) for r in records],
                         [0x3001, 0x3002, 0x3003, 0x3004, 0x2F76, 0x2F77, 0x2F78, 0x2F79, 0x2F7A])
        self.assertEqual(P.handler_words()[0], P.TONE_ENTER_VA)
        self.assertEqual(P.TEXT_HOOK_WORD, struct.pack("<I", 0xD29ED509))

    def test_runtime_symbols(self):
        self.assertEqual(P.FT_VMA, 0x0A03E4DFE4)
        self.assertEqual(P.MOVIE_FLAG_VMA, 0x0A03308BF0)
        self.assertEqual((P.FT_MIN, P.FT_MAX), (3, 6))

    def test_formats_and_dsids(self):
        self.assertEqual(FORMATS["nraw"].dsid, 0x04000E51)
        self.assertEqual(FORMATS["prraw"].dsid, 0x04000E52)
        self.assertEqual(FORMATS["pr422"].dsid, 0x06000E41)
        self.assertEqual(FORMATS["h265"].dsid, 0x06000E42)
        self.assertEqual(FORMATS["nraw"].rows, (0x3001, 0x3002))
        self.assertEqual(FORMATS["prraw"].rows, (0x3003, 0x3004))
        self.assertEqual(FORMATS["pr422"].rows, (0x2F76, 0x2F77))
        self.assertEqual(FORMATS["h265"].rows, (0x2F78, 0x2F79, 0x2F7A))

    def test_tampered_preimage_is_rejected(self):
        image, labels = fixture()
        image.write(P.TONE_ROWS_VA, b"\x00", "tamper")
        with self.assertRaises(eg.EgError):
            build.build_image(image, CODE_CAVE, DATA_CAVE, stock_labels=labels,
                             mode_curves=curves.synthetic_mode_curves(), initial_mode="none")


class MenuTests(unittest.TestCase):
    def test_row_counts_are_3_2_2_2_stock_plus_two_log_rows(self):
        result = built()
        self.assertEqual(
            {k: result.pages[k].stock_row_count for k in FORMAT_ORDER},
            {"nraw": 2, "prraw": 2, "pr422": 2, "h265": 3},
        )
        self.assertEqual(
            {k: result.pages[k].row_count for k in FORMAT_ORDER},
            {"nraw": 4, "prraw": 4, "pr422": 4, "h265": 5},
        )
        self.assertEqual(EXPECTED_ROW_COUNTS, {"nraw": 2, "prraw": 2, "pr422": 2, "h265": 3})
        self.assertEqual(SUBMENU_ROW_COUNTS, {"nraw": 4, "prraw": 4, "pr422": 4, "h265": 5})
        self.assertEqual(row_count_signature(), (3, 2, 2, 2))
        self.assertEqual(submenu_row_signature(), (5, 4, 4, 4))
        self.assertEqual(result.receipt["row_count_signature"], [3, 2, 2, 2])
        self.assertEqual(result.receipt["submenu_row_signature"], [5, 4, 4, 4])

    def test_stock_prefix_is_the_nine_stock_rows_and_two_virtual_rows_follow(self):
        result = built()
        stock_union = []
        for key in FORMAT_ORDER:
            page = result.pages[key]
            stock_union += list(page.row_iids[:page.stock_row_count])
            self.assertEqual(tuple(page.row_iids[page.stock_row_count:]), VIRTUAL_LOG_ROW_IDS)
        self.assertEqual(len(stock_union), 9)
        self.assertEqual(sorted(stock_union), sorted(P.rows_by_iid()))
        self.assertEqual(VIRTUAL_LOG_ROW_IDS, (0x30A1, 0x30A2))
        self.assertEqual(VIRTUAL_LABEL_TIDS, (0x7A01, 0x7A02))

    def test_page_descriptor_fields(self):
        result = built()
        for key in FORMAT_ORDER:
            page = result.pages[key]
            self.assertEqual(len(page.desc), 0x50)
            self.assertEqual(struct.unpack_from("<Q", page.desc, 0x20)[0], page.rows_va)
            self.assertEqual(struct.unpack_from("<Q", page.desc, 0x28)[0], page.events_va)
            self.assertEqual(struct.unpack_from("<H", page.desc, 0x30)[0], page.row_count)
            # only rows_ptr / events_ptr / layout0-low16 may differ
            expected = bytearray(P.TONE_PAGE_DESC)
            expected[0x20:0x30] = page.desc[0x20:0x30]
            expected[0x30:0x32] = page.desc[0x30:0x32]
            self.assertEqual(page.desc, bytes(expected))

    def test_events_follow_the_same_rows(self):
        result = built()
        stock_events = P.events()
        index = {P.row_iid(r): i for i, r in enumerate(P.row_records())}
        log_index = {key: index[FORMATS[key].log_row] for key in FORMAT_ORDER}
        for key in FORMAT_ORDER:
            page = result.pages[key]
            got = P.events(page.events)
            self.assertEqual(len(got), page.row_count)
            for rec, iid in zip(got[:page.stock_row_count], page.row_iids):
                self.assertEqual(rec, stock_events[index[iid]])
            for rec in got[page.stock_row_count:]:
                self.assertEqual(rec, stock_events[log_index[key]])

    def test_virtual_rows_match_the_checked_n_log_template(self):
        result = built()
        stock_rows = P.rows_by_iid()
        for key in FORMAT_ORDER:
            page = result.pages[key]
            base = stock_rows[FORMATS[key].log_row]
            virtual = P.row_records(page.rows)[page.stock_row_count:]
            self.assertEqual(len(virtual), 2)
            for rec, tid, iid in zip(virtual, VIRTUAL_LABEL_TIDS, VIRTUAL_LOG_ROW_IDS):
                self.assertEqual(P.row_iid(rec), iid)
                self.assertEqual(P.row_label_tid(rec), tid)
                self.assertEqual(P.row_help_tid(rec), P.row_help_tid(base))
                # only +0x00 and +0x18 may differ from the stock N-Log row
                expected = bytearray(base)
                expected[0:4] = rec[0:4]
                expected[0x18:0x1C] = rec[0x18:0x1C]
                self.assertEqual(rec, bytes(expected))

    def test_runtime_page_table_matches_pages(self):
        result = built()
        self.assertEqual(len(result.page_table), 4 * 24)
        for slot, key in enumerate(FORMAT_ORDER):
            entry = struct.unpack_from("<QQII", result.page_table, slot * 24)
            page = result.pages[key]
            self.assertEqual(entry, (page.rows_va, page.events_va, page.row_count, 0))
            self.assertEqual(menu.runtime_writes(result.pages), (
                (P.TONE_DESC_ROWS_VMA, 8, "rows_va"),
                (P.TONE_DESC_EVENTS_VMA, 8, "events_va"),
                (P.TONE_DESC_COUNT_VMA, 8, "row_count"),
            ))

    def test_no_global_row_and_no_global_table_patch(self):
        result = built()
        image = result.image
        self.assertEqual(image.read(P.TONE_ROWS_VA, len(P.TONE_ROWS)), P.TONE_ROWS)
        self.assertEqual(image.read(P.TONE_EVENTS_VA, len(P.TONE_EVENTS)), P.TONE_EVENTS)
        self.assertEqual(image.read(P.TONE_PAGE_DESC_VA, len(P.TONE_PAGE_DESC)), P.TONE_PAGE_DESC)
        self.assertEqual(struct.unpack("<H", image.read(P.TONE_DESC_COUNT_VMA, 2))[0], 9)
        self.assertEqual(image.touches(P.TONE_ROWS_VA, P.TONE_ROWS_VA + len(P.TONE_ROWS)), [])
        self.assertEqual(image.touches(P.TONE_PAGE_DESC_VA, P.TONE_PAGE_DESC_VA + len(P.TONE_PAGE_DESC)), [])
        self.assertTrue(result.receipt["invariants"]["no_global_log_row"])

    def test_nonzero_cave_is_refused(self):
        image, labels = fixture()
        image.write(CODE_CAVE, b"\x01", "poison")
        with self.assertRaises(eg.EgError):
            build.build_image(image, CODE_CAVE, DATA_CAVE, stock_labels=labels,
                             mode_curves=curves.synthetic_mode_curves(), initial_mode="none")


class StateTests(unittest.TestCase):
    def reference_crc8(self, payload):
        """Table-free MSB-first CRC-8 over rev16(payload), independent code path."""

        value = ((payload & 0xFF) << 8) | (payload >> 8)
        crc = 0
        for byte in (value >> 8, value & 0xFF):
            crc ^= byte
            for _ in range(8):
                crc = (((crc << 1) ^ 0x07) & 0xFF) if (crc & 0x80) else ((crc << 1) & 0xFF)
        return crc

    def test_crc8_matches_independent_reference(self):
        for payload in (0xC000, 0xC100, 0xC182, 0xC186, 0xC3FF, 0x0000, 0xFFFF):
            self.assertEqual(state.crc8(payload), self.reference_crc8(payload), hex(payload))

    def test_known_answer_carriers(self):
        # v1 (legacy) known answers still decode; encoding is now v2.
        self.assertEqual(state.crc8(0xC100), 0x49)
        preserved, modes = state.decode_carrier(0x49C10000)
        self.assertEqual(preserved, 0)
        self.assertEqual(modes, (0, 0, 0, 0))
        # v2: payload 0xC200 (all N-Log), crc8 0x40 -> 0x40C20000.
        self.assertEqual(state.crc8(0xC200), 0x40)
        self.assertEqual(state.encode_carrier([0, 0, 0, 0]), 0x40C20000)
        # v2 all Log3G10: payload 0xC2AA, crc8 0xDA -> 0xDAC2AA00 (F1 default).
        self.assertEqual(state.crc8(0xC2AA), 0xDA)
        self.assertEqual(state.encode_carrier([2, 2, 2, 2]), 0xDAC2AA00)
        _, modes = state.decode_carrier(0xDAC2AA00)
        self.assertEqual(modes, (2, 2, 2, 2))

    def test_stock_slot_v2_roundtrip_and_v1_reject(self):
        st = state.LogState.fresh()
        st.set_mode("h265", "stock")
        self.assertEqual(st.mode_key("h265"), "stock")
        _, modes = state.decode_carrier(st.carrier)
        self.assertEqual(modes[3], 3)
        # A v1 word carrying slot 3 is corrupt (historical invalid marker).
        payload = 0xC000 | 0x100 | 0xC0
        word = ((payload << 8) | (state.crc8(payload) << 24)) & 0xFFFFFFFF
        with self.assertRaises(state.CorruptState):
            state.decode_carrier(word)

    def test_roundtrip_and_independence(self):
        st = state.LogState.fresh()
        st.set_mode("h265", "log3g10")
        st.set_mode("prraw", "slog3")
        self.assertEqual(st.mode_key("h265"), "log3g10")
        self.assertEqual(st.mode_key("prraw"), "slog3")
        self.assertEqual(st.mode_key("nraw"), "nlog")
        self.assertEqual(st.mode_key("pr422"), "nlog")
        again = state.LogState.from_carrier(st.carrier)
        self.assertEqual(again.snapshot(), st.snapshot())

    def test_corruption_fails_closed(self):
        st = state.LogState.fresh()
        st.set_mode("pr422", "slog3")
        word = st.carrier
        for bad in (word ^ 0x00000100, word ^ 0x01000000, word ^ 0x00400000, word ^ 0x00010000):
            with self.assertRaises(state.CorruptState):
                state.decode_carrier(bad)
            self.assertEqual(state.hydrate(bad).mode_key("pr422"), "nlog")

    def test_slot_value_three_is_rejected(self):
        payload = 0xC000 | 0x100 | 0x03
        word = ((payload << 8) | (state.crc8(payload) << 24)) & 0xFFFFFFFF
        with self.assertRaises(state.CorruptState):
            state.decode_carrier(word)

    def test_cancel_changes_nothing(self):
        st = state.LogState.fresh()
        st.set_mode("nraw", "log3g10")
        before = st.carrier
        self.assertEqual(st.cancel(), before)
        self.assertEqual(st.mode_key("nraw"), "log3g10")

    def test_record_latch_refuses_and_freezes(self):
        st = state.LogState.fresh()
        st.set_mode("nraw", "slog3")
        snap = st.begin_recording()
        self.assertTrue(st.latch_active)
        self.assertEqual(st.effective_key("nraw"), "slog3")
        with self.assertRaises(state.RefusedWhileRecording):
            st.set_mode("nraw", "log3g10")
        with self.assertRaises(state.RefusedWhileRecording):
            st.commit_during_recording("nraw", "nlog")
        self.assertEqual(st.mode_key("nraw"), "slog3")
        self.assertEqual(snap, st.snapshot())
        st.end_recording()
        st.set_mode("nraw", "log3g10")
        self.assertEqual(st.mode_key("nraw"), "log3g10")

    def test_unknown_choice_is_refused(self):
        st = state.LogState.fresh()
        with self.assertRaises(KeyError):
            st.set_mode("r3d", "nlog")
        with self.assertRaises(state.RefusedInvalidChoice):
            st.set_mode("nraw", "hlg")


class TextTests(unittest.TestCase):
    def test_all_languages_virtual_only_after_f8_prune(self):
        table = text.build_label_table(synthetic_labels(), 0x4019C000)
        # F8: the 348-entry 0x0648 main table is pruned; 0x0648 chains to stock.
        self.assertEqual(table.entries, 0)
        self.assertEqual(table.virtual_entries, P.LANG_COUNT * 2)
        self.assertEqual(table.unique_strings, 2)
        for lang in range(P.LANG_COUNT):
            self.assertEqual(text.read_virtual_entry(table, lang, 0), "S-Log3")
            self.assertEqual(text.read_virtual_entry(table, lang, 1), "Log3G10")
        with self.assertRaises(text.TextError):
            text.read_entry(table, 0, "h265", "nlog")

    def test_virtual_log_labels(self):
        table = text.build_label_table(synthetic_labels(), 0x4019C000)
        self.assertEqual(table.virtual_entries, P.LANG_COUNT * 2)
        for lang in range(P.LANG_COUNT):
            self.assertEqual(text.read_virtual_entry(table, lang, 0), "S-Log3")
            self.assertEqual(text.read_virtual_entry(table, lang, 1), "Log3G10")

    def test_rtl_marker_preserved_in_stock_labels(self):
        # Stock N-Log labels (incl. RTL marker) are still validated on read;
        # they simply are no longer copied into this lane's table (F8).
        labels = synthetic_labels()
        self.assertTrue(labels[28]["nlog"].startswith("\u200f"))
        table = text.build_label_table(labels, 0x4019C000)
        self.assertEqual(table.entries, 0)

    def test_missing_stock_language_is_refused(self):
        labels = synthetic_labels()
        del labels[0]["nlog"]
        with self.assertRaises(text.TextError):
            text.build_label_table(labels, 0x4019C000)


class HandlerTests(unittest.TestCase):
    def test_assembly(self):
        try:
            for tool in ("aarch64-elf-as", "aarch64-elf-ld",
                         "aarch64-elf-objcopy", "aarch64-elf-nm"):
                handlers._find_tool(tool)
        except handlers.ToolchainUnavailable as exc:
            self.skipTest(f"AArch64 binutils unavailable: {exc}")
        symbols = handlers.HandlerSymbols(
            label_table=0x4019D000, vlabel_table=0x4019D4F0,
            page_table=0x4019E000, iid_table=0x4019E100,
            curve_table=0x4019E200,
            carrier_vma=DATA_CAVE, current_fmt_vma=DATA_CAVE + 4,
        )
        asm = handlers.generate_asm(symbols)
        blob, syms = handlers.assemble(asm, CODE_CAVE, symbols)
        self.assertGreater(len(blob), 0x100)
        for name in ("c301log_enter_hook", "c301log_text_hook", "c301log_ok_hook",
                     "c301log_store_mode", "c301log_decode", "c301log_crc8"):
            self.assertIn(name, syms)
        self.assertEqual(syms["c301log_crc8"], CODE_CAVE)
        # Fail-closed static check: no colour/metadata address appears in the blob.
        for site in P.COLOR_SITES:
            self.assertNotIn(struct.pack("<Q", site.va), blob, site.name)
        # Record latch is enforced inside the store function.
        self.assertIn("MOVIE_FLAG", asm)
        self.assertIn("c301log_apply_curve", asm)
        self.assertIn("bl    c301log_apply_current", asm)
        self.assertEqual(syms["C301LOG_TEXT_RESUME"], P.TEXT_RESUME_VA)

    def test_enter_hook_prefers_file_type_then_row(self):
        symbols = handlers.HandlerSymbols(
            label_table=0x4019D000, vlabel_table=0x4019D4F0,
            page_table=0x4019E000, iid_table=0x4019E100,
            curve_table=0x4019E200,
            carrier_vma=DATA_CAVE, current_fmt_vma=DATA_CAVE + 4,
        )
        asm = handlers.generate_asm(symbols)
        self.assertIn("C301LOG_FT_VMA", asm)
        self.assertIn("sub   w15, w16, w15", asm)
        self.assertIn(".Lent_have_fmt:", asm)
        self.assertIn(".Lent_iid:", asm)
        # Composite hardening: Tone-row signature (label tids) gates all
        # descriptor/cursor writes; ft is only the virtual-focus fallback.
        self.assertIn(".Lent_sig:", asm)
        self.assertIn("cmp   w13, #0x647", asm)
        self.assertIn("cmp   w13, #0x648", asm)
        self.assertIn("cmp   w13, #0x649", asm)
        self.assertLess(asm.index(".Lent_sig:"), asm.index(".Lent_have_fmt:"))

    def test_ok_hook_maps_virtual_rows_and_chains_stock(self):
        symbols = handlers.HandlerSymbols(
            label_table=0x4019D000, vlabel_table=0x4019D4F0,
            page_table=0x4019E000, iid_table=0x4019E100,
            curve_table=0x4019E200,
            carrier_vma=DATA_CAVE, current_fmt_vma=DATA_CAVE + 4,
        )
        asm = handlers.generate_asm(symbols)
        self.assertIn("c301log_ok_hook:", asm)
        self.assertIn("C301LOG_STOCK_LOOKUP", asm)
        self.assertIn("mov   w0, #8", asm)
        self.assertIn("#0x30a1", asm)
        self.assertIn("#0x30a2", asm)

    def test_runtime_crc_guard_and_algorithm(self):
        symbols = handlers.HandlerSymbols(
            label_table=0x4019D000, vlabel_table=0x4019D4F0,
            page_table=0x4019E000, iid_table=0x4019E100,
            curve_table=0x4019E200,
            carrier_vma=DATA_CAVE, current_fmt_vma=DATA_CAVE + 4,
        )
        asm = handlers.generate_asm(symbols)
        self.assertIn("c301log_crc32:", asm)
        self.assertIn("0xedb88320", asm)
        # model table carries three known-state CRCs per element
        modes = curves.synthetic_mode_curves()
        table, _ = curves.table_blob(modes, 0x4019E200)
        self.assertEqual(len(table), 3 * len(curves.TARGETS) * curves.TABLE_ENTRY_BYTES)
        import struct, zlib
        for i in range(3 * len(curves.TARGETS)):
            src, dst, ln, pad, c0, c1, c2, pad2 = struct.unpack_from("<QQIIIIII", table, i * 40)
            self.assertEqual((pad, pad2), (0, 0))
        self.assertEqual(c0, c1)  # synthetic mode blobs are identical zeros
        self.assertEqual(c1, c2)
        # bitwise reflected CRC-32 matches zlib
        def bit_crc(data):
            crc = 0xFFFFFFFF
            for byte in data:
                crc ^= byte
                for _ in range(8):
                    crc = (crc >> 1) ^ (0xEDB88320 if crc & 1 else 0)
            return crc ^ 0xFFFFFFFF
        for blob in (b"", b"a", b"123456789", bytes(range(64))):
            self.assertEqual(bit_crc(blob), zlib.crc32(blob) & 0xFFFFFFFF, blob[:8])

    def test_metadata_wrappers_are_mode_driven(self):
        symbols = handlers.HandlerSymbols(
            label_table=0x4019D000, vlabel_table=0x4019D4F0,
            page_table=0x4019E000, iid_table=0x4019E100,
            curve_table=0x4019E200,
            carrier_vma=DATA_CAVE, current_fmt_vma=DATA_CAVE + 4,
        )
        asm = handlers.generate_asm(symbols)
        for name in ("c301log_meta_tag26", "c301log_meta_gamut", "c301log_meta_pc",
                     "c301log_current_mode"):
            self.assertIn(name + ":", asm)
        self.assertIn("0x47334f474c475752", asm)  # "RWGLOG3G10"
        self.assertIn("0x000033474f4c2d53", asm)  # "S-LOG3"
        self.assertIn("0x00000000474f4c2d4e", asm)  # "N-LOG"
        # per-mode values: N-Log 2, S-Log3 1, Log3G10 4; 12-bit keeps 2
        self.assertIn("mov   w3, #2", asm)
        self.assertIn("mov   w3, #4", asm)
        self.assertIn("mov   w4, #1", asm)
        self.assertIn("csel  w3, w3, w4, eq", asm)

    def test_asm_has_no_isp_addresses(self):
        symbols = handlers.HandlerSymbols(
            label_table=0x4019D000, vlabel_table=0x4019D4F0,
            page_table=0x4019E000, iid_table=0x4019E100,
            curve_table=0x4019E200,
            carrier_vma=DATA_CAVE, current_fmt_vma=DATA_CAVE + 4,
        )
        asm = handlers.generate_asm(symbols)
        for name, va, _ in P.GLOBAL_ISP_RANGES:
            self.assertNotIn(hex(va)[2:], asm.lower(), name)


class DonorTests(unittest.TestCase):
    def setUp(self):
        if not donors.ZF_LOG_CURVES.is_file():
            self.skipTest("zf-log curve source not available in this workspace")

    def test_derived_sets_are_hash_checked(self):
        sets = donors.load_derived()
        self.assertEqual(set(sets), {"slog3", "log3g10"})
        for mode, donor in sets.items():
            self.assertEqual(donor.source_sha256, donors.ISP_TABLES_SHA256)
            self.assertEqual(donor.missing(), ())
            self.assertEqual(donor.elements["RGB_LUT1"].length, 1374)
            self.assertEqual(donor.elements["NLG_GAMMA"].length, 458)
            self.assertEqual(donor.elements["CPXS"].length, 384)
            self.assertEqual(donor.elements["M1"].length, 18)
            self.assertEqual(donor.elements["M2"].length, 18)
        import zlib
        blob = donors.extract_isp_tables()
        self.assertEqual(zlib.crc32(blob[0x0000:0x01CA]) & 0xFFFFFFFF, 0x78D9D6D8)
        self.assertEqual(zlib.crc32(blob[0x0600:0x07CA]) & 0xFFFFFFFF, 0xC9009D75)
        self.assertEqual(sets["slog3"].elements["RGB_LUT1"].data[:458] * 3,
                         sets["slog3"].elements["RGB_LUT1"].data)

    def test_modified_source_is_rejected(self):
        import tempfile
        source = donors.ZF_LOG_CURVES.read_text()
        # flip one hex digit inside the ISP blob only
        marker = 'ISP_TABLES_5376 = bytes.fromhex('
        idx = source.index(marker) + len(marker)
        hex_start = source.index('"', idx) + 1
        mutated = source[:hex_start] + ("0" if source[hex_start] != "0" else "1") + source[hex_start + 1:]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "log_curves.py"
            path.write_text(mutated)
            with self.assertRaises(donors.DonorError):
                donors.load_derived(path)

    def test_zr200_log3g10_blobs(self):
        if not donors.ZF_ZR200_DIR.is_dir():
            self.skipTest("ZR 2.00 donor directory not available")
        blobs = donors.load_zr200()
        self.assertEqual(set(blobs), {"RGB_LUT1", "VA_CB_SOURCE"})
        self.assertEqual(blobs["RGB_LUT1"].length, 1374)
        self.assertEqual(blobs["VA_CB_SOURCE"].length, 128)
        self.assertEqual(blobs["VA_CB_SOURCE"].crc32, 0xDD782D9D)

    def test_verified_donors_do_not_apply_curves(self):
        sets = donors.load_derived()
        for mode in ("slog3", "log3g10"):
            plan = curve.plan(mode, donors=sets)
            self.assertIn(plan.status, ("donor-verified", "donor-partial"))
            self.assertFalse(plan.applied)
            self.assertTrue(any("metadata" in dep.lower() or "runtime" in dep.lower()
                                for dep in plan.dependencies))
            with self.assertRaises(curve.CurveBlocked):
                curve.plan(mode, donors=sets, apply=True)

    def test_build_receipt_reports_donor_status_but_stays_blocked(self):
        result = built()
        report = result.receipt["curve"]
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["modes"]["slog3"]["status"], "donor-verified")
        self.assertFalse(report["modes"]["slog3"]["applied"])
        self.assertFalse(report["modes"]["log3g10"]["applied"])


class CurveApplyTests(unittest.TestCase):
    EG_PATH = Path("~/GitHub/zf-fw/firmware/qemu-inputs/eg2110_030100.bi")

    @classmethod
    def setUpClass(cls):
        if not cls.EG_PATH.is_file():
            raise unittest.SkipTest("stock EG not available for curve tests")
        cls.real = eg.BaseEG.from_file(cls.EG_PATH)
        cls.stock = curves.stock_curves(cls.real)
        cls.modes = curves.build_mode_curves(cls.stock)

    def image(self):
        return eg.BaseEG.sparse({t.vma: self.stock.elements[t.key] for t in curves.TARGETS})

    def test_stock_targets_match_pinned_crc(self):
        for target in curves.TARGETS:
            blob = self.real.read(target.vma, target.length)
            self.assertEqual(curves.crc32(blob), target.stock_crc32, target.key)
        self.assertEqual(self.modes["nlog"].elements["RGB_LUT1"], self.stock.elements["RGB_LUT1"])
        for mode in ("slog3", "log3g10"):
            self.assertNotEqual(self.modes[mode].elements["RGB_LUT1"],
                                self.stock.elements["RGB_LUT1"])
            self.assertNotEqual(self.modes[mode].elements["NLG_GAMMA"],
                                self.stock.elements["NLG_GAMMA"])
            self.modes[mode].check_lengths()

    def test_per_format_selection_and_no_bleed(self):
        image = self.image()
        state = state_module.LogState.fresh()
        state.set_mode("nraw", "slog3")
        state.set_mode("h265", "log3g10")
        self.assertEqual(state.mode_key("nraw"), "slog3")
        self.assertEqual(state.mode_key("h265"), "log3g10")

        curves.apply(image, self.modes, state.mode_key("nraw"))
        self.assertEqual(curves.active_mode(image, self.modes), "slog3")
        curves.apply(image, self.modes, state.mode_key("h265"))
        self.assertEqual(curves.active_mode(image, self.modes), "log3g10")
        curves.apply(image, self.modes, state.mode_key("nraw"))
        self.assertEqual(curves.active_mode(image, self.modes), "slog3")
        curves.apply(image, self.modes, state.mode_key("pr422"))
        self.assertEqual(curves.active_mode(image, self.modes), "nlog")

    def test_restore_nlog(self):
        image = self.image()
        curves.apply(image, self.modes, "log3g10")
        self.assertEqual(curves.active_mode(image, self.modes), "log3g10")
        curves.apply(image, self.modes, "nlog")
        self.assertEqual(curves.active_mode(image, self.modes), "nlog")
        for target in curves.TARGETS:
            self.assertEqual(image.read(target.vma, target.length), self.stock.elements[target.key])

    def test_fail_closed_on_unknown_target_bytes(self):
        image = self.image()
        target = curves.TARGETS[0]
        tampered = bytearray(self.stock.elements[target.key])
        tampered[7] ^= 0xFF
        image.write(target.vma, bytes(tampered), "tamper")
        before_ops = len(image.ledger())
        with self.assertRaises(curves.CurveError):
            curves.apply(image, self.modes, "slog3")
        self.assertEqual(len(image.ledger()), before_ops)
        self.assertEqual(image.read(target.vma, target.length), bytes(tampered))

    def test_apply_then_crc_fix(self):
        image = eg.BaseEG.from_file(self.EG_PATH)
        curves.apply(image, self.modes, "log3g10")
        image.crc_fix()
        self.assertEqual(image.crc_residue(), 0)
        # only the five curve windows and the CRC tail differ
        allowed = [(P.file_offset(t.vma), P.file_offset(t.vma) + t.length) for t in curves.TARGETS]
        allowed.append((P.EG_SIZE - 2, P.EG_SIZE))
        base = self.EG_PATH.read_bytes()
        out = image.to_bytes()
        bad = [i for i, (a, b) in enumerate(zip(base, out))
               if a != b and not any(lo <= i < hi for lo, hi in allowed)]
        self.assertEqual(bad, [])
        self.assertEqual(curves.active_mode(image, self.modes), "log3g10")

    def test_build_embeds_curve_table_and_blobs(self):
        result = built()
        app = result.receipt["curve_application"]
        self.assertIn("ISP dispatcher boot gate", app["applied_at"])
        self.assertEqual(set(app["modes"]), {"nlog", "slog3", "log3g10"})
        self.assertEqual(app["modes"]["nlog"]["sha256"],
                         curves.sha256(curves.synthetic_mode_curves()["nlog"].blob()))
        table = result.image.read(result.layout.curve_table_va,
                                  3 * len(curves.TARGETS) * curves.TABLE_ENTRY_BYTES)
        self.assertEqual(len(table), 3 * len(curves.TARGETS) * curves.TABLE_ENTRY_BYTES)
        blobs = result.image.read(result.layout.curve_blobs_va, 3 * curves.ELEMENT_BYTES)
        self.assertEqual(len(blobs), 3 * curves.ELEMENT_BYTES)
        self.assertIn("c301log_apply_curve", result.symbols)
        self.assertIn("c301log_apply_current", result.symbols)


class MetadataPipelineTests(unittest.TestCase):
    def test_nctg27_derives_from_0x26(self):
        self.assertEqual(metadata.nctg27_for_tone(2), 1)   # N-Log
        self.assertEqual(metadata.nctg27_for_tone(1), 1)   # S-Log3
        self.assertEqual(metadata.nctg27_for_tone(4), 3)   # Log3G10
        self.assertEqual(metadata.nctg27_for_tone(3), 2)   # ZR HLG class
        self.assertEqual(metadata.nctg27_for_mode("nlog"), 1)
        self.assertEqual(metadata.nctg27_for_mode("slog3"), 1)
        self.assertEqual(metadata.nctg27_for_mode("log3g10"), 3)

    def test_metadata_model_is_distinct_per_mode(self):
        rows = metadata.all_modes()
        self.assertEqual({m: r["nctg_0x26"] for m, r in rows.items()},
                         {"nlog": 2, "slog3": 1, "log3g10": 4})
        self.assertEqual({m: r["pc_name"] for m, r in rows.items()},
                         {"nlog": "N-LOG", "slog3": "S-LOG3", "log3g10": "RWGLOG3G10"})
        self.assertEqual(rows["log3g10"]["nctg_0x31"], 3)
        self.assertEqual(rows["nlog"]["nctg_0x31"], 1)

    def test_vui_selection_is_checked_and_fail_closed(self):
        report = built().receipt["metadata_pipeline"]
        modes = report["vui_report"]["modes"]
        # F4: every Log mode emits the stock-consistent 1/1/1/full profile.
        self.assertEqual(modes["nlog"]["profile"], "1/1/1/1")
        self.assertEqual(modes["log3g10"]["profile"], "1/1/1/1")
        self.assertEqual(modes["slog3"]["profile"], "1/1/1/1")
        self.assertTrue(modes["nlog"]["writable"])
        self.assertTrue(modes["slog3"]["writable"])
        self.assertIn("unrepresentable", report["vui"]["slog3"])
        self.assertFalse(report["vui_report"]["hook"]["enabled"])
        self.assertEqual(report["vui_report"]["donor_unrepresentable"], "2/2/1/1")

    def test_stock_build_reports_no_0x27_emission(self):
        result = built()
        report = result.receipt["metadata_pipeline"]
        self.assertEqual(report["serializer_pointer"], hex(metadata.STOCK_SERIALIZER_VA))
        self.assertIn("not emitted", report["nctg_0x27"])
        self.assertIn("+0x48", report["vui"]["slog3"])


class VuiTests(unittest.TestCase):
    def test_checked_profiles_and_fields(self):
        self.assertEqual(
            vui.select("nlog").fields,
            {"colour_primaries": 1, "transfer_characteristics": 1,
             "matrix_coefficients": 1, "video_full_range_flag": 1},
        )
        self.assertEqual(vui.select("log3g10").fields, vui.select("nlog").fields)
        # F4: emitted S-Log3 profile is the stock Log profile, not 2/2/1.
        self.assertEqual(vui.select("slog3").fields, vui.select("nlog").fields)
        self.assertEqual(
            (vui.SLOG3_DONOR.primaries, vui.SLOG3_DONOR.transfer, vui.SLOG3_DONOR.matrix),
            (2, 2, 1),
        )
        self.assertEqual(vui.SLOG3_DONOR.status, "checked-donor-unrepresentable")
        self.assertIn("df83b36c", vui.SLOG3_DONOR.source)

    def test_slog3_override_is_writable_and_guarded(self):
        # Emitted (stock-consistent) fields are writable; the donor is not.
        self.assertEqual(vui.writable_fields("slog3")["colour_primaries"], 1)
        self.assertEqual(vui.writable_fields("slog3")["transfer_characteristics"], 1)
        self.assertEqual(vui.writable_fields("slog3")["matrix_coefficients"], 1)
        self.assertEqual(vui.require_writable("slog3").full_range, 1)
        self.assertEqual(vui.writable_fields("nlog")["colour_primaries"], 1)
        self.assertEqual(vui.require_writable("nlog").primaries, 1)
        self.assertEqual(vui.require_writable("log3g10").matrix, 1)
        self.assertFalse(vui.SLOG3_DONOR.representable)

    def test_candidate_table_rejects_hlg_and_bt709_for_slog3(self):
        by_value = {c["value"]: c for c in vui.CANDIDATES}
        self.assertIn("2/2/1/full", by_value)
        self.assertIn("NOT emitted", by_value["2/2/1/full"]["verdict"])
        self.assertIn("HLG", by_value["9/18/9/full"]["reason"])
        self.assertIn("full-range", by_value["2/2/1/limited"]["reason"])

    def test_hook_removed_and_site_word_stays_stock(self):
        self.assertFalse(vui.VUI_HOOK["enabled"])
        self.assertEqual(vui.VUI_HOOK["site_va"], 0x40D0BDD8)
        self.assertEqual(vui.VUI_HOOK["preimage"], "ef6770b2")
        self.assertIsNone(vui.VUI_HOOK["value"])
        result = built(install=True)
        self.assertEqual(result.image.read(0x40D0BD80, 4).hex(), "0acf40b9")
        self.assertNotIn(vui.VUI_OVERRIDE_VA, [item["va"] for item in result.install_plan])
        self.assertEqual(result.image.read(vui.VUI_OVERRIDE_VA, 4), vui.VUI_OVERRIDE_WORD)
        self.assertNotIn("c301log_vui_slog3", result.symbols)


class QtMetaTests(unittest.TestCase):
    def test_payload_is_the_zf_log_box_layout(self):
        payload = qt_meta.build_qt_meta_payload(qt_meta.META_KEYS_SLOG3)
        self.assertEqual(struct.unpack(">I", payload[:4])[0], 0x21)
        self.assertEqual(payload[4:8], b"hdlr")
        keys_at = 33
        keys_size = struct.unpack(">I", payload[keys_at:keys_at + 4])[0]
        self.assertEqual(payload[keys_at + 4:keys_at + 8], b"keys")
        self.assertEqual(struct.unpack(">I", payload[keys_at + 12:keys_at + 16])[0], 3)
        ilst_at = keys_at + keys_size
        self.assertEqual(payload[ilst_at + 4:ilst_at + 8], b"ilst")
        self.assertIn(b"com.sony.s-log3-cine", payload)
        self.assertNotIn(b"com.sony.s-log3-cine",
                         qt_meta.build_qt_meta_payload(qt_meta.META_KEYS_LOG3G10))

    def test_descriptor_selection_is_per_mode(self):
        # M8: N-Log now has its own bt2020 descriptor (index 2, H.265 only).
        self.assertEqual(qt_meta.descriptor_for_mode("nlog"), 2)
        self.assertEqual(qt_meta.descriptor_for_mode("slog3"), 0)
        self.assertEqual(qt_meta.descriptor_for_mode("log3g10"), 1)
        self.assertIsNone(qt_meta.descriptor_for_mode("stock"))

    def test_meta_block_descriptors_point_at_payloads(self):
        block, placement = qt_meta.build_meta_block(0x40199000)
        self.assertEqual(len(block), qt_meta.META_BLOCK_BYTES)
        for key in ("slog3", "log3g10"):
            ptr, length = struct.unpack("<QQ", block[placement[key]["index"] * 16:][:16])
            self.assertEqual(ptr, placement[key]["payload_va"])
            self.assertEqual(length, placement[key]["bytes"])
            start = ptr - 0x40199000
            expected = (qt_meta.build_qt_meta_payload(qt_meta.META_KEYS_SLOG3)
                        if key == "slog3" else
                        qt_meta.build_qt_meta_payload(qt_meta.META_KEYS_LOG3G10))
            self.assertEqual(block[start:start + len(expected)], expected)

    def test_mov_close_and_vui_hooks_are_install_sites(self):
        result = built(install=True)
        word = struct.unpack("<I", result.image.read(qt_meta.MOV_CLOSE_CALL_VA, 4))[0]
        self.assertEqual((word >> 26) & 0x3F, 0x25)
        imm = word & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        self.assertEqual(qt_meta.MOV_CLOSE_CALL_VA + imm * 4,
                         result.symbols["c301log_mov_close"])
        # F4: no VUI hook; the tail word stays stock.
        self.assertEqual(result.image.read(vui.VUI_OVERRIDE_VA, 4), vui.VUI_OVERRIDE_WORD)
        self.assertIn("c301log_mov_close", result.symbols)
        self.assertNotIn("c301log_vui_slog3", result.symbols)
        # F7: ProRes 422 site installed.
        pword = struct.unpack("<I", result.image.read(qt_meta.PRORES_CLOSE_CALL_VA, 4))[0]
        self.assertEqual((pword >> 26) & 0x3F, 0x25)
        pimm = pword & 0x03FFFFFF
        if pimm & 0x02000000:
            pimm -= 0x04000000
        self.assertEqual(qt_meta.PRORES_CLOSE_CALL_VA + pimm * 4,
                         result.symbols["c301log_prores_close"])


class Phase1IntegrationTests(unittest.TestCase):
    PHASE1 = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208/phase1-video-r2/merged/zf-final-merged.eg.bin")
    STOCK = Path("~/GitHub/zf-fw/firmware/qemu-inputs/eg2110_030100.bi")
    PHASE1_SHA = "6ee5199f4316e0342c010f158664871bd9ac72987b94c03503930d185b60d77e"

    @classmethod
    def setUpClass(cls):
        if not cls.PHASE1.is_file() or not cls.STOCK.is_file():
            raise unittest.SkipTest("phase-1 or stock EG not available")
        cls.phase1 = eg.BaseEG.from_file(cls.PHASE1)
        if cls.phase1.sha256_hex() != cls.PHASE1_SHA:
            raise unittest.SkipTest("phase-1 base hash differs from the pinned candidate")
        cls.stock = eg.BaseEG.from_file(cls.STOCK)

    def build(self, install=False):
        return build.build_image(
            eg.BaseEG.from_file(self.PHASE1), nlog_eg=eg.BaseEG.from_file(self.STOCK),
            initial_mode="nlog", install=install)

    def test_phase1_base_badges_and_globals_restored(self):
        # The phase-1 base carries baked ZR globals (Log3G10 badge
        # descriptors, PC preset, tone table, label builders, cave parser).
        # The builder restores the stock N-Log artefacts (badge decision:
        # no global relabel; per-mode wrappers rename at runtime) and then
        # builds successfully.
        result = self.build()
        pre = result.receipt["badge_rule"]["preimage"]
        self.assertTrue(pre["0xa7c"]["restored_stock_nlog_asset"])
        self.assertTrue(pre["0xa7d"]["restored_stock_nlog_asset"])
        self.assertEqual(len(result.receipt["zr_globals"]), 8)
        self.assertEqual(result.receipt["text_chain"], {"mode": "branch", "target": "0x401e7ebc"})
        by_va = {item["va"]: item for item in result.receipt["install_plan"]}
        self.assertEqual(by_va[P.TEXT_HOOK_VA]["before"], "f5bbfa17")  # B qmenu
        self.assertEqual(by_va[P.TONE_HANDLER_VECTOR_VMA]["before"], "0473574000000000")
        self.assertEqual(by_va[P.TONE_LOOKUP_CALL_VA]["before"], "67f6f997")
        self.assertTrue(all(result.receipt["invariants"].values()))

    def test_phase1_serializer_derives_0x27(self):
        # Serializer trace without a full build (the build now fails closed
        # on this base — see above); the 0x26->0x27 map is unchanged.
        report = build._metadata_report(self.phase1)
        self.assertEqual(report["serializer_pointer"], hex(metadata.PHASE1_SERIALIZER_VA))
        self.assertIn("derived by phase-1 serializer", report["nctg_0x27"])
        self.assertEqual(report["modes"]["nlog"]["nctg_0x27"], 1)
        self.assertEqual(report["modes"]["slog3"]["nctg_0x27"], 1)
        self.assertEqual(report["modes"]["log3g10"]["nctg_0x27"], 3)


class LayoutTests(unittest.TestCase):
    def test_all_cave_ranges_are_disjoint_and_readback_exact(self):
        result = built()
        ranges = result.layout.ranges(len(result.code))
        items = sorted(ranges.items(), key=lambda kv: kv[1][0])
        for (name_a, (a0, a1)), (name_b, (b0, b1)) in zip(items, items[1:]):
            self.assertLessEqual(a1, b0, f"{name_a} overlaps {name_b}")
        total = result.receipt["layout"]["total_bytes"]
        self.assertLessEqual(max(v[1] for v in ranges.values()) - min(v[0] for v in ranges.values()), 0x8000)
        for key in FORMAT_ORDER:
            page = result.pages[key]
            self.assertEqual(result.image.read(page.rows_va, len(page.rows)), page.rows)
            self.assertEqual(result.image.read(page.events_va, len(page.events)), page.events)
            self.assertEqual(result.image.read(page.desc_va, len(page.desc)), page.desc)
        self.assertEqual(result.image.read(result.layout.page_table_va, len(result.page_table)),
                         result.page_table)
        self.assertEqual(result.image.read(result.layout.iid_table_va, len(result.iid_table)),
                         result.iid_table)
        # 17 rows / 17 events total after the fix
        self.assertEqual(sum(p.row_count for p in result.pages.values()), 17)
        self.assertEqual(sum(1 for p in result.pages.values() for _ in p.row_iids), 17)


class BuildTests(unittest.TestCase):
    def test_receipt_and_install_plan(self):
        result = built()
        receipt = result.receipt
        self.assertEqual(receipt["schema"], "zf-c301-log/v1")
        self.assertIn("runtime per-format ISP write", receipt["stage"]["curve_application"])
        self.assertIn("switched per applied mode", receipt["curve_application"]["metadata"])
        self.assertEqual(receipt["curve_application"]["view_assist"],
                         "applied per mode (VA_MAT + VA_CB) (no cache trigger in the stall-fix default; natural reload)")
        self.assertFalse(receipt["install_applied"])
        by_va = {item["va"]: item for item in result.install_plan}
        self.assertEqual(len(result.install_plan), 11)  # dispatcher-only gates (stall-fix default)
        self.assertEqual(by_va[P.TONE_HANDLER_VECTOR_VMA]["before"], "0473574000000000")
        self.assertEqual(by_va[P.TEXT_HOOK_VA]["before"], P.TEXT_HOOK_WORD.hex())
        self.assertEqual(by_va[P.TONE_LOOKUP_CALL_VA]["before"], P.TONE_LOOKUP_CALL_WORD.hex())
        self.assertEqual(by_va[P.META_TAG26_PTR_VMA]["before"], struct.pack("<Q", 0x406D1624).hex())
        self.assertEqual(by_va[P.META_GAMUT_PTR_VMA]["before"], struct.pack("<Q", 0x406D1658).hex())
        self.assertEqual(by_va[P.META_PC_PTR_VMA]["before"], struct.pack("<Q", 0x406D23D0).hex())
        self.assertEqual(by_va[qt_meta.MOV_CLOSE_CALL_VA]["before"],
                         struct.pack("<I", qt_meta.MOV_CLOSE_CALL_WORD).hex())
        self.assertEqual(by_va[qt_meta.PRORES_CLOSE_CALL_VA]["before"],
                         struct.pack("<I", qt_meta.PRORES_CLOSE_CALL_WORD).hex())
        self.assertEqual(by_va[P.META_PARSE_PTR_VMA]["before"],
                         struct.pack("<Q", P.META_PARSE_STOCK_VA).hex())
        self.assertEqual(by_va[P.ISP_DISPATCH_CALL_VA]["before"],
                         struct.pack("<I", P.ISP_DISPATCH_CALL_WORD).hex())
        self.assertEqual(by_va[P.TONE_LEAVE_VECTOR_VMA]["before"],
                         struct.pack("<Q", P.TONE_LEAVE_STOCK_VA).hex())
        self.assertNotIn(vui.VUI_OVERRIDE_VA, by_va)
        self.assertTrue(receipt["invariants"]["checked_preimages"])
        self.assertTrue(receipt["invariants"]["no_vui_or_colr_builder_writes"])

    def test_install_applies_only_the_checked_sites(self):
        result = built(install=True)
        image = result.image
        self.assertTrue(result.receipt["install_applied"])
        self.assertEqual(struct.unpack("<Q", image.read(P.TONE_HANDLER_VECTOR_VMA, 8))[0],
                         result.enter_hook_va)
        word = struct.unpack("<I", image.read(P.TEXT_HOOK_VA, 4))[0]
        self.assertEqual((word >> 26) & 0x3F, 0x05)
        self.assertEqual(image.u64(P.META_TAG26_PTR_VMA), result.symbols["c301log_meta_tag26"])
        self.assertEqual(image.u64(P.META_GAMUT_PTR_VMA), result.symbols["c301log_meta_gamut"])
        self.assertEqual(image.u64(P.META_PC_PTR_VMA), result.symbols["c301log_meta_pc"])
        bl = struct.unpack("<I", image.read(P.TONE_LOOKUP_CALL_VA, 4))[0]
        self.assertEqual((bl >> 26) & 0x3F, 0x25)  # BL
        imm = bl & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        self.assertEqual(P.TONE_LOOKUP_CALL_VA + imm * 4, result.symbols["c301log_ok_hook"])
        mov = struct.unpack("<I", image.read(qt_meta.MOV_CLOSE_CALL_VA, 4))[0]
        self.assertEqual((mov >> 26) & 0x3F, 0x25)  # BL
        imm = mov & 0x03FFFFFF
        if imm & 0x02000000:
            imm -= 0x04000000
        self.assertEqual(qt_meta.MOV_CLOSE_CALL_VA + imm * 4,
                         result.symbols["c301log_mov_close"])
        # F4: VUI tail word untouched (no hook installed).
        self.assertEqual(image.read(vui.VUI_OVERRIDE_VA, 4), vui.VUI_OVERRIDE_WORD)
        # F6/F7/F2/F10 new sites.
        self.assertEqual(image.u64(P.META_PARSE_PTR_VMA), result.symbols["c301log_nctg26_parse"])
        self.assertEqual(image.u64(P.TONE_LEAVE_VECTOR_VMA), result.symbols["c301log_leave_hook"])
        # Producer words stay stock in the stall-fix default (dispatcher-only
        # gates); B_zf final stays stock.  The all-gates variant is covered by
        # test_matrix_producer_words_gated_bzf_stock.
        self.assertEqual(struct.unpack("<I", image.read(P.PRODUCER_FINAL_BZF_VA, 4))[0],
                         P.PRODUCER_FINAL_BZF_WORD)
        for site_va, _w, _t, _sym in P.PRODUCER_SITES:
            self.assertEqual(struct.unpack("<I", image.read(site_va, 4))[0], _w, hex(site_va))
        for site_va, sym in ((qt_meta.PRORES_CLOSE_CALL_VA, "c301log_prores_close"),
                             (P.ISP_DISPATCH_CALL_VA, "c301log_isp_boot_gate")):
            w = struct.unpack("<I", image.read(site_va, 4))[0]
            self.assertEqual((w >> 26) & 0x3F, 0x25, hex(site_va))
            i2 = w & 0x03FFFFFF
            if i2 & 0x02000000:
                i2 -= 0x04000000
            self.assertEqual(site_va + i2 * 4, result.symbols[sym])
        for site in P.COLOR_SITES:
            self.assertEqual(image.read(site.va, len(site.before)), site.before, site.name)
        for name, va, length in P.GLOBAL_ISP_RANGES:
            self.assertFalse(image.touches(va, va + length), name)

    def test_colour_and_metadata_are_never_written(self):
        image, labels = fixture()
        result = build.build_image(image, CODE_CAVE, DATA_CAVE, stock_labels=labels,
                                   mode_curves=curves.synthetic_mode_curves(),
                                   initial_mode="none")
        for site in P.COLOR_SITES:
            self.assertEqual(image.touches(site.va, site.va + len(site.before)), [], site.name)
            self.assertEqual(image.read(site.va, len(site.before)), site.before, site.name)
        for name, va, length in P.GLOBAL_ISP_RANGES:
            self.assertEqual(image.touches(va, va + length), [], name)
        self.assertTrue(result.receipt["invariants"]["isp_writes_limited_to_curve_targets"])

    def test_curve_plan_is_fail_closed(self):
        self.assertEqual(curve.plan("nlog").status, "stock")
        with self.assertRaises(curve.CurveBlocked) as ctx:
            curve.plan("slog3")
        self.assertTrue(any("donor curve" in dep for dep in ctx.exception.dependencies))
        with self.assertRaises(curve.CurveBlocked) as ctx:
            curve.plan("log3g10")
        self.assertTrue(any("colr" in dep for dep in ctx.exception.dependencies))

    def test_partial_donor_evidence_lists_gaps(self):
        evidence = curve.DonorEvidence(
            mode="slog3", blobs={}, receipt_sha256="00" * 32,
            physical_formats=(), colr_policy_resolved=False,
        )
        with self.assertRaises(curve.CurveBlocked) as ctx:
            curve.plan("slog3", evidence)
        deps = " | ".join(ctx.exception.dependencies)
        self.assertIn("RGB_LUT1", deps)
        self.assertIn("VA_CB", deps)
        self.assertIn("physical recording", deps)
        self.assertIn("colr", deps)

    def test_complete_evidence_still_cannot_apply_in_this_stage(self):
        blobs = {e.key: bytes(e.length) for e in curve.CURVE_ELEMENTS}
        evidence = curve.DonorEvidence(
            mode="log3g10", blobs=blobs, receipt_sha256="ab" * 32,
            physical_formats=tuple(FORMAT_ORDER), colr_policy_resolved=True,
        )
        ready = curve.plan("log3g10", evidence)
        self.assertEqual(ready.status, "ready")
        self.assertFalse(ready.applied)
        with self.assertRaises(curve.CurveBlocked):
            curve.plan("log3g10", evidence, apply=True)

    def test_build_is_deterministic(self):
        a = built()
        b = built()
        self.assertEqual(a.code, b.code)
        self.assertEqual(a.page_table, b.page_table)
        self.assertEqual(a.labels.blob, b.labels.blob)
        self.assertEqual(a.receipt["layout"], b.receipt["layout"])

    def test_no_duplicate_or_unknown_rows(self):
        result = built()
        known = set(P.rows_by_iid())
        for key in FORMAT_ORDER:
            page = result.pages[key]
            self.assertTrue(set(page.row_iids[:page.stock_row_count]) <= known)
            self.assertEqual(tuple(page.row_iids[page.stock_row_count:]), VIRTUAL_LOG_ROW_IDS)
            self.assertEqual(len(set(page.row_iids)), page.row_count)


STOCK_EG = Path("~/GitHub/zf-fw/firmware/qemu-inputs/eg2110_030100.bi")


class FixLaneTests(unittest.TestCase):
    """F1-F12 + metadata-audit M2/M3/M8 + persistence + badge-rule tests."""

    @classmethod
    def symbols(cls):
        return handlers.HandlerSymbols(
            label_table=0x4019D000, vlabel_table=0x4019D000,
            page_table=0x4019E000, iid_table=0x4019E100,
            curve_table=0x4019E200,
            carrier_vma=DATA_CAVE, current_fmt_vma=DATA_CAVE + 4,
            applied_vma=DATA_CAVE + 8, page_active_vma=DATA_CAVE + 12,
        )

    def asm(self):
        return handlers.generate_asm(self.symbols())

    # F1 ---------------------------------------------------------------
    def test_f1_default_initial_mode_and_carrier(self):
        import inspect
        self.assertEqual(
            inspect.signature(build.build_image).parameters["initial_mode"].default,
            "log3g10",
        )
        modes_by_image, labels = fixture()
        modes = curves.synthetic_mode_curves()
        self.assertEqual(build._initial_modes("log3g10", modes_by_image, modes), [2, 2, 2, 2])
        self.assertEqual(build._initial_modes("nlog", modes_by_image, modes), [0, 0, 0, 0])

    def test_f1_live_bytes_are_calibrated_log3g10(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        result = build.build_image(
            eg.BaseEG.from_file(STOCK_EG), nlog_eg=None,
            initial_mode="log3g10", install=False)
        self.assertTrue(result.receipt["live_matches_initial_mode"])
        self.assertEqual(result.receipt["initial_modes"], [2, 2, 2, 2])
        live = result.receipt["initial_live"]
        # Variant D calibrated CRCs (not stock N-Log).
        self.assertEqual(live["RGB_LUT1"]["crc32"], "0xbdc89b5b")
        self.assertEqual(live["NLG_GAMMA"]["crc32"], "0x17db5f31")
        for target in curves.TARGETS:
            self.assertNotEqual(live[target.key]["crc32"], hex(target.stock_crc32), target.key)
            self.assertTrue(live[target.key]["matches_initial"], target.key)
        word = struct.unpack("<I", result.image.read(DATA_CAVE, 4))[0]
        self.assertEqual(word, 0xDAC2AA00)

    # F2 ---------------------------------------------------------------
    def test_f2_boot_gate_ordering(self):
        asm = self.asm()
        gate = asm[asm.index("c301log_isp_boot_gate:"):]
        self.assertLess(gate.index("bl    c301log_boot_apply"),
                        gate.index("b     C301LOG_ISP_CONT"))
        boot = asm[asm.index("c301log_boot_apply:"):asm.index("c301log_current_mode:")]
        self.assertIn("C301LOG_RAW_GET", boot)
        self.assertLess(boot.index("C301LOG_RAW_GET"), boot.index("c301log_apply_current"))
        cur = asm[asm.index("c301log_current_mode:"):]
        self.assertIn("bl    c301log_boot_apply", cur)
        result = built(install=True)
        self.assertIn(P.ISP_DISPATCH_CALL_VA, [i["va"] for i in result.install_plan])

    def test_f2_cold_boot_hydrate_model_order(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        stock = curves.stock_curves(real)
        modes = curves.build_mode_curves(stock)
        image = eg.BaseEG.sparse({t.vma: stock.elements[t.key] for t in curves.TARGETS})
        # Persisted carrier: h265 = S-Log3 only (as a prior commit saved).
        st = state.LogState.fresh()
        st.set_mode("h265", "slog3")
        hydrated = state.hydrate(st.carrier)
        # Boot path order: hydrate -> apply -> (first) record/render.
        curves.apply(image, modes, hydrated.mode_key("h265"))
        self.assertEqual(curves.active_mode(image, modes), "slog3")

    # F3 + M2/M3 ---------------------------------------------------------
    def test_f3_sdr_hlg_restore_seven_and_windows(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        stock = curves.stock_curves(real)
        modes = curves.build_mode_curves(stock)
        regions = {t.vma: stock.elements[t.key] for t in curves.TARGETS}
        for _, va, ln in curves.SDR_HLG_WINDOWS:
            regions[va] = real.read(va, ln)
        image = eg.BaseEG.sparse(regions)
        before_sdrhlg = {va: image.read(va, ln) for _, va, ln in curves.SDR_HLG_WINDOWS}
        curves.apply(image, modes, "log3g10")
        self.assertEqual(curves.active_mode(image, modes), "log3g10")
        curves.apply_stock_restore(image, modes)
        for target in curves.TARGETS:
            self.assertEqual(curves.crc32(image.read(target.vma, target.length)),
                             target.stock_crc32, target.key)
        for _, va, ln in curves.SDR_HLG_WINDOWS:
            self.assertEqual(image.read(va, ln), before_sdrhlg[va], hex(va))

    def test_f3_no_partial_commit_on_abort(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        stock = curves.stock_curves(real)
        modes = curves.build_mode_curves(stock)
        image = eg.BaseEG.sparse({t.vma: stock.elements[t.key] for t in curves.TARGETS})
        tampered = bytearray(image.read(curves.TARGETS[0].vma, curves.TARGETS[0].length))
        tampered[3] ^= 0xFF
        image.write(curves.TARGETS[0].vma, bytes(tampered), "tamper")
        n_ops = len(image.ledger())
        with self.assertRaises(curves.CurveError):
            curves.apply_stock_restore(image, modes)
        self.assertEqual(len(image.ledger()), n_ops)

    def test_m2_tag26_and_m3_gamut_guards_model(self):
        # M2: SDR (stock 1) / HLG (stock 3) survive every carrier mode.
        for mode in ("nlog", "slog3", "log3g10", "stock"):
            self.assertEqual(metadata.tag26_for_mode(mode, stock_tone_value=1), 1, mode)
            self.assertEqual(metadata.tag26_for_mode(mode, stock_tone_value=3), 3, mode)
            self.assertEqual(metadata.gamut_for_mode(mode, stock_tone_class=0, stock_gamut=0), 0, mode)
            self.assertEqual(metadata.gamut_for_mode(mode, stock_tone_class=1, stock_gamut=2), 2, mode)
        # Log class, 10-bit: per-mode tones.
        self.assertEqual(metadata.tag26_for_mode("log3g10", 2, depth=10), 4)
        self.assertEqual(metadata.tag26_for_mode("slog3", 2, depth=10), 1)
        self.assertEqual(metadata.gamut_for_mode("log3g10", 2, depth=10), 3)
        # M3: depth-12 RAW defers both (consistent 2 / stock gamut).
        self.assertEqual(metadata.tag26_for_mode("log3g10", 2, depth=12), 2)
        self.assertEqual(metadata.gamut_for_mode("log3g10", 2, depth=12, stock_gamut=7), 7)
        asm = self.asm()
        tag = asm[asm.index("c301log_meta_tag26:"):asm.index("c301log_meta_gamut:")]
        self.assertLess(tag.index("cmp   w2, #2"), tag.index("mov   w3, #4"))
        gam = asm[asm.index("c301log_meta_gamut:"):asm.index("c301log_meta_pc:")]
        self.assertIn("cmp   w2, #12", gam)

    # F4 ---------------------------------------------------------------
    def test_f4_emitted_triples_per_tone(self):
        for mode, row in metadata.all_modes().items():
            self.assertEqual(row["vui_triple"], (1, 1, 1), mode)
            self.assertEqual(row["colr_triple"], (1, 1, 1), mode)
        self.assertEqual(metadata.colr_triple_for_tone("sdr"), (1, 1, 1))
        self.assertEqual(metadata.colr_triple_for_tone("hlg"), (9, 18, 9))
        self.assertEqual(metadata.colr_triple_for_tone("log"), (1, 1, 1))
        result = built(install=True)
        for site in P.COLOR_SITES:
            self.assertEqual(result.image.read(site.va, len(site.before)), site.before, site.name)

    # F5/F6/F7/F8/F10/F11/F12 -------------------------------------------
    def test_f5_va_cache_trigger(self):
        # Stall-fix default: no poke (natural reload).  The poke exists only
        # in the va_poke variant handed to QEMU for discrimination.
        asm = self.asm()
        seg = asm[asm.index("c301log_apply_curve:"):asm.index("c301log_crc32:")]
        self.assertNotIn("strb  w9, [x8]", seg)
        poke_syms = handlers.HandlerSymbols(
            label_table=0x4019D000, vlabel_table=0x4019D000,
            page_table=0x4019E000, iid_table=0x4019E100,
            curve_table=0x4019E200,
            carrier_vma=DATA_CAVE, current_fmt_vma=DATA_CAVE + 4,
            applied_vma=DATA_CAVE + 8, page_active_vma=DATA_CAVE + 12,
            va_poke=True,
        )
        pasm = handlers.generate_asm(poke_syms)
        self.assertIn("#0x4be5", pasm)
        pseg = pasm[pasm.index("c301log_apply_curve:"):pasm.index("c301log_crc32:")]
        self.assertLess(pseg.index("Pass 2"), pseg.index("strb  w9, [x8]"))

    def test_apply_current_cache_key_preserved_across_call(self):
        # Regression (video-stall-r1): the applied-cache key was computed
        # in w9, then bl c301log_apply_curve clobbered w9 (its VA-poke
        # setup leaves w9=0x80), so str w9 stored 0x80 instead of
        # fmt*4+mode+1.  The boot-apply fast path could therefore never
        # match and every ISP/M1/M2 gate re-applied all curves + VA poke.
        asm = self.asm()
        seg = asm[asm.index("c301log_apply_current:"):asm.index("c301log_boot_apply:")]
        bl = seg.index("bl    c301log_apply_curve")
        self.assertLess(seg.index("str   w9, [sp, #24]"), bl)
        self.assertLess(bl, seg.index("ldr   w9, [sp, #24]"))
        self.assertLess(seg.index("ldr   w9, [sp, #24]"),
                        seg.index("str   w9, [x8]"))

    def test_f6_parser_installed(self):
        asm = self.asm()
        seg = asm[asm.index("c301log_nctg26_parse:"):asm.index("c301log_isp_boot_gate:")]
        self.assertIn("C301LOG_ORIG_PARSE", seg)
        self.assertIn("0x4f4c2d53", seg)
        self.assertIn(".Lparse_orig", seg)
        result = built(install=True)
        self.assertIn(P.META_PARSE_PTR_VMA, [i["va"] for i in result.install_plan])

    def test_f7_prores_and_nlog_udta(self):
        self.assertEqual(qt_meta.udta_for("h265", "slog3"), 0)
        self.assertEqual(qt_meta.udta_for("h265", "log3g10"), 1)
        self.assertEqual(qt_meta.udta_for("h265", "nlog"), 2)
        self.assertIsNone(qt_meta.udta_for("h265", "stock"))
        self.assertEqual(qt_meta.udta_for("pr422", "slog3"), 0)
        self.assertIsNone(qt_meta.udta_for("pr422", "log3g10"))
        self.assertIsNone(qt_meta.udta_for("pr422", "nlog"))
        self.assertIsNone(qt_meta.udta_for("prraw", "slog3"))
        nlog_payload = qt_meta.build_qt_meta_payload(qt_meta.META_KEYS_NLOG)
        self.assertIn(b"com.nikon.bt2020.n-log", nlog_payload)
        self.assertEqual(metadata.metadata_for_mode("nlog")["customcolor"],
                         "com.nikon.bt2020.n-log (H.265 close, M8)")
        self.assertIsNone(metadata.metadata_for_mode("log3g10")["customcolor"])
        result = built()
        block = result.image.read(result.layout.meta_va, qt_meta.META_BLOCK_BYTES)
        self.assertIn(b"com.nikon.bt2020.n-log", block)
        self.assertIn(b"com.sony.s-log3-cine", block)

    def test_f8_no_dead_0648_route(self):
        asm = self.asm()
        self.assertNotIn("mov   w8, #0x648", asm)
        self.assertNotIn("C301LOG_LABEL_TABLE", asm)
        result = built()
        self.assertEqual(result.labels.entries, 0)
        self.assertEqual(result.labels.virtual_entries, 58)

    def test_f9_help_tid_restored(self):
        regions = eg.stock_regions(code_cave_va=CODE_CAVE, data_cave_vma=DATA_CAVE)
        rows = bytearray(regions[P.TONE_ROWS_VA])
        struct.pack_into("<I", rows, P.ROW_HELP_TID, 0x6008)
        struct.pack_into("<I", rows, P.TONE_ROW_BYTES + P.ROW_HELP_TID, 0x6008)
        regions[P.TONE_ROWS_VA] = bytes(rows)
        image = eg.BaseEG.sparse(regions)
        labels = synthetic_labels()
        result = build.build_image(image, CODE_CAVE, DATA_CAVE, stock_labels=labels,
                                   mode_curves=curves.synthetic_mode_curves(),
                                   initial_mode="none")
        for key in FORMAT_ORDER:
            for rec in P.row_records(result.pages[key].rows):
                self.assertNotEqual(P.row_help_tid(rec), 0x6008, key)
        self.assertEqual(struct.unpack_from("<I", image.read(P.TONE_ROWS_VA, 8), 4)[0], 0x0404)
        self.assertEqual(len(result.receipt["help_restores"]), 2)

    def test_f10_leave_hook_restores_descriptor(self):
        asm = self.asm()
        seg = asm[asm.index("c301log_leave_hook:"):asm.index("%TEXT_CHAIN%")
                  if "%TEXT_CHAIN%" in asm else len(asm)]
        self.assertIn("0x439e2d4c", seg)
        self.assertIn("0x439e2ed8", seg)
        result = built(install=True)
        self.assertIn(P.TONE_LEAVE_VECTOR_VMA, [i["va"] for i in result.install_plan])

    def test_f11_refusal_surfaces_via_stock_lookup(self):
        asm = self.asm()
        seg = asm[asm.index("c301log_ok_hook:"):asm.index("c301log_apply_curve:")]
        self.assertIn("#0x3001", seg)   # SDR in the commit map
        self.assertIn("#0x2f79", seg)   # HLG in the commit map
        i_store = seg.index("bl    c301log_store_mode")
        i_refuse = seg.index("cbz   w0, .Lok_lookup")
        i_apply = seg.index("bl    c301log_apply_current")
        self.assertLess(i_store, i_refuse)
        self.assertLess(i_refuse, i_apply)

    def test_f12_no_unstaved_clobber(self):
        asm = self.asm()
        self.assertNotIn("c301log_vui_slog3", asm)
        gate = asm[asm.index("c301log_isp_boot_gate:"):]
        self.assertIn("stp   x12, x13", gate)
        self.assertIn("stp   x14, x15", gate)

    # Persistence (audit F2) ---------------------------------------------
    def test_persistence_raw_set_and_snor_save(self):
        asm = self.asm()
        seg = asm[asm.index("c301log_store_mode:"):asm.index("c301log_enter_hook:")]
        self.assertIn("C301LOG_RAW_SET", seg)
        self.assertLess(seg.index("C301LOG_RAW_SET"), seg.index("C301LOG_SNOR_SAVE"))
        self.assertLess(seg.index("ldrb  w9, [sp, #44]"), seg.index("C301LOG_SNOR_SAVE"))
        self.assertNotIn("C301LOG_PROP_SET", asm)
        self.assertNotIn("C301LOG_PROP_GET", asm)
        boot = asm[asm.index("c301log_boot_apply:"):asm.index("c301log_current_mode:")]
        self.assertIn("C301LOG_RAW_GET", boot)
        result = built()
        pers = result.receipt["persistence"]
        self.assertEqual(pers["descriptor_table"], "0x43DC37C8")
        self.assertEqual(pers["descriptor_va"], "0x43DC7CB0 (index 735)")
        self.assertIn("SNOR_SAVE", pers["save_gate"])
        # Hydration round-trip through the raw slot model (carrier codec).
        st = state.LogState.fresh()
        st.set_mode("pr422", "slog3")
        self.assertEqual(state.hydrate(st.carrier).mode_key("pr422"), "slog3")

    def test_persistence_descriptor_bytes_on_stock(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        desc = real.read(0x43DC7CB0, 24)
        typ, size, ptr, aux = struct.unpack("<IIQQ", desc)
        self.assertEqual((typ, size), (9, 4))
        self.assertEqual(ptr, 0x0A03E4E23C)

    # Badge rule ----------------------------------------------------------
    # Colour matrices (research-matrices-r1) -------------------------------
    def test_matrix_m1_canonical_and_slog3_exact(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        modes = curves.build_mode_curves(curves.stock_curves(real))
        l3 = struct.unpack("<9h", modes["log3g10"].elements["M1"])
        self.assertEqual(l3, curves.LOG3G10_M1_CANONICAL)
        sl = struct.unpack("<9h", modes["slog3"].elements["M1"])
        self.assertEqual(sl, curves.SLOG3_M1_EXACT)
        for name, m in (("log3g10", l3), ("slog3", sl)):
            self.assertEqual([sum(m[i:i + 3]) for i in (0, 3, 6)], [1024, 1024, 1024], name)
        m2 = struct.unpack("<9h", modes["log3g10"].elements["M2"])
        self.assertEqual(m2, (109, 366, 37, -59, -197, 256, 256, -233, -23))
        self.assertEqual([sum(m2[i:i + 3]) for i in (0, 3, 6)], [512, 0, 0])

    def test_matrix_va_slot_distinctness(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        modes = curves.build_mode_curves(curves.stock_curves(real))
        sl_mat = modes["slog3"].elements["VA_MAT"]
        self.assertNotEqual(sl_mat[:24], sl_mat[24:], "S-Log3 VA slots must differ")
        sl_cb = modes["slog3"].elements["VA_CB"]
        self.assertNotEqual(sl_cb[:128], sl_cb[128:], "S-Log3 VA curves must differ")
        l3_mat = modes["log3g10"].elements["VA_MAT"]
        # Intentional (Variant D): identical ZR mode-3 matrix in both slots.
        self.assertEqual(l3_mat[:24], l3_mat[24:])
        self.assertEqual(struct.unpack_from("<9h", l3_mat, 2),
                         (1637, -486, -127, -109, 1455, -322, -73, -404, 1501))

    def test_matrix_producer_words_gated_bzf_stock(self):
        # All-gates variant (QEMU discriminator): producer words gated to the
        # boot-gate wrappers; B_zf final multiply stays stock in every variant.
        image, labels = fixture()
        result = build.build_image(image, CODE_CAVE, DATA_CAVE, stock_labels=labels,
                                   mode_curves=curves.synthetic_mode_curves(),
                                   initial_mode="none", install=True, boot_gates="all")
        for site_va, word, _t, sym in P.PRODUCER_SITES:
            w = struct.unpack("<I", result.image.read(site_va, 4))[0]
            self.assertNotEqual(w, word, hex(site_va))
            self.assertIn(sym, result.symbols)
        self.assertEqual(struct.unpack("<I", result.image.read(P.PRODUCER_FINAL_BZF_VA, 4))[0],
                         P.PRODUCER_FINAL_BZF_WORD)
        # Diagnostic variant: no gates at all, producer words stock.
        image2, labels2 = fixture()
        diag = build.build_image(image2, CODE_CAVE, DATA_CAVE, stock_labels=labels2,
                                 mode_curves=curves.synthetic_mode_curves(),
                                 initial_mode="none", install=True,
                                 boot_gates="none", lazy_boot=False)
        for site_va, word, _t, _sym in P.PRODUCER_SITES:
            self.assertEqual(struct.unpack("<I", diag.image.read(site_va, 4))[0], word, hex(site_va))
        self.assertNotIn(P.ISP_DISPATCH_CALL_VA, [i["va"] for i in diag.install_plan])
        cur_seg = diag.code_asm[diag.code_asm.index("c301log_current_mode:"):
                                diag.code_asm.index("c301log_meta_tag26:")]
        self.assertNotIn("bl    c301log_boot_apply", cur_seg)

    # Release-blocking CRC32 fault (merged root 892e01af) ------------------
    def test_crc32_pointer_not_destroyed_by_accumulator(self):
        asm = self.asm()
        seg = asm[asm.index("c301log_crc32:"):asm.index("c301log_apply_current:")]
        # The fault: `mov w0,#-1` before any pointer preservation, then a
        # loop reading [x0] (== 0xFFFFFFFF).  The fix preserves x0 in x6
        # first and reads through x6; a null pointer returns 0 (never a
        # known mode CRC, so the apply pre-pass still fails closed).
        self.assertLess(seg.index("mov   x6, x0"), seg.index("mov   w0, #-1"))
        self.assertIn("ldrb  w2, [x6], #1", seg)
        self.assertNotIn("ldrb  w2, [x0], #1", seg)
        self.assertIn("cbz   x0, .Lcrc_null", seg)
        self.assertIn(".Lcrc_null:", seg)

    def test_crc32_real_entry_execution(self):
        """Execute the assembled c301log_crc32 through its real entry point.

        A minimal stepper for exactly the instruction forms in this leaf
        function (mov/cbz/ldr-literal/ldrb/eor/and/lsr/neg/subs/b.ne/mvn/ret)
        runs the bytes from the built fixture image with a register file
        and flat buffer memory.  Asserts the first load uses the caller's
        pointer (not the -1 seed), the CRC matches zlib, len=0 performs no
        load, and a null pointer fails closed without loading.
        """
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
        result = built()
        crc_va = result.symbols["c301log_crc32"]
        code = result.image.read(crc_va, 0x900)  # includes the literal pool
        md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
        md.detail = True
        insns = {i.address: i for i in md.disasm(code, crc_va)}
        self.assertIn(crc_va, insns)

        def run(buf_addr, data, length):
            regs = {r: 0 for r in range(31)}
            regs[0] = buf_addr
            regs[1] = length
            mem = {buf_addr + i: b for i, b in enumerate(data)}
            loads = []
            flags_z = False
            pc = crc_va
            steps = 0
            while steps < 100000:
                steps += 1
                ins = insns[pc]
                m, ops = ins.mnemonic, ins.op_str
                def reg(tok):
                    tok = tok.strip()
                    return int(tok[1:]) if tok[0] in "wx" else None
                def val(tok):
                    tok = tok.strip()
                    if tok.startswith("#"):
                        return int(tok[1:], 0) & 0xFFFFFFFF
                    r = reg(tok)
                    return regs[r] & (0xFFFFFFFF if tok.startswith("w") else 0xFFFFFFFFFFFFFFFF)
                def setreg(tok, v):
                    tok = tok.strip()
                    r = reg(tok)
                    regs[r] = v & (0xFFFFFFFF if tok.startswith("w") else 0xFFFFFFFFFFFFFFFF)
                nxt = pc + 4
                if m == "ret":
                    return regs[0] & 0xFFFFFFFF, loads, regs
                elif m == "mov":
                    d, s = ops.split(",")
                    setreg(d, val(s))
                elif m == "mvn":
                    d, s = ops.split(",")
                    setreg(d, (~val(s)) & 0xFFFFFFFF)
                elif m == "cbz":
                    d, t = ops.split(",")
                    if val(d) == 0:
                        nxt = int(t.strip().lstrip("#"), 16)
                elif m == "ldr" and "#0x" in ops.split(",", 1)[1]:
                    d, t = ops.split(",")
                    target = int(t.strip().lstrip("#"), 16)
                    off = target - crc_va
                    setreg(d, struct.unpack_from("<I", code, off)[0])
                elif m == "ldrb":
                    # ldrb w2, [x6], #1  (post-indexed)
                    d = ops.split(",")[0]
                    base = int(ops.split("[")[1].split("]")[0].strip()[1:])
                    loads.append(regs[base])
                    setreg(d, mem[regs[base]])
                    regs[base] += 1
                elif m == "eor":
                    d, s, t = ops.split(",")
                    setreg(d, val(s) ^ val(t))
                elif m == "and":
                    d, s, t = ops.split(",")
                    setreg(d, val(s) & val(t))
                elif m == "lsr":
                    d, s, t = ops.split(",")
                    setreg(d, val(s) >> val(t))
                elif m == "neg":
                    d, s = ops.split(",")
                    setreg(d, (-val(s)) & 0xFFFFFFFF)
                elif m == "subs":
                    d, s, t = ops.split(",")
                    r = (val(s) - val(t)) & 0xFFFFFFFF
                    setreg(d, r)
                    flags_z = (r == 0)
                elif m == "b.ne":
                    if not flags_z:
                        nxt = int(ops.strip().lstrip("#"), 16)
                else:  # pragma: no cover - stencil must cover the whole leaf
                    self.fail(f"stepper: unhandled insn {m} {ops} at {pc:#x}")
                pc = nxt
            self.fail("stepper: step budget exceeded")

        import zlib
        buf_addr = 0x20000000
        data = b"123456789"
        crc, loads, regs = run(buf_addr, data, len(data))
        self.assertEqual(loads[0], buf_addr)          # pointer NOT clobbered by seed
        self.assertEqual(len(loads), len(data))
        self.assertEqual(regs[6], buf_addr + len(data))
        self.assertEqual(crc, zlib.crc32(data) & 0xFFFFFFFF)
        self.assertEqual(crc, 0xCBF43926)
        # len=0 with a valid pointer: no load at all, CRC of empty = 0.
        crc0, loads0, _ = run(buf_addr, data, 0)
        self.assertEqual((crc0, loads0), (0, []))
        # Null pointer with len>0: fail-closed 0, no load (guard).
        crcn, loadsn, _ = run(0, data, len(data))
        self.assertEqual((crcn, loadsn), (0, []))

    def test_boot_path_crc_inputs_are_build_checked(self):
        # Every dst/len the CRC pre-pass can consume comes from the
        # build-checked apply table: nonzero VMAs, pinned lengths.
        modes = curves.synthetic_mode_curves()
        table, _ = curves.table_blob(modes, 0x40199580)
        for i in range(3 * len(curves.TARGETS)):
            _src, dst, ln = struct.unpack_from("<QQI", table, i * 40)
            self.assertNotEqual(dst, 0)
            self.assertGreater(ln, 0)
        # boot_apply only reaches apply_current after a successful decode
        # (carrier validated) — invalid carrier never reaches the CRC.
        asm = self.asm()
        boot = asm[asm.index("c301log_boot_apply:"):asm.index("c301log_current_mode:")]
        self.assertIn("bl    c301log_decode", boot)
        self.assertLess(boot.index("bl    c301log_decode"),
                        boot.index("bl    c301log_apply_current"))

    # Transfer-curve anchors (research-curves-r1) -------------------------
    def test_curve_anchors_and_nlg_pairing(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        modes = curves.build_mode_curves(curves.stock_curves(real))
        # Knot-400 interpolation: grid indices 40/41 are knots 384/416.
        expected = {"nlog": 371.98, "slog3": 419.92, "log3g10": 340.94}
        for mode, want in expected.items():
            lane = modes[mode].elements["RGB_LUT1"][:458]
            vals = struct.unpack("<229H", lane)
            interp = (vals[40] + vals[41]) / 2 / 32
            self.assertAlmostEqual(interp, want, delta=0.15, msg=mode)
            nlg = struct.unpack("<229H", modes[mode].elements["NLG_GAMMA"])
            for i, (rgb, n) in enumerate(zip(vals, nlg)):
                self.assertEqual(n, (rgb + 4) // 8, f"{mode} node {i}")
        # Log3G10 lane CRC (single 458-node lane) is the canonical 0xC9009D75.
        import zlib
        self.assertEqual(zlib.crc32(modes["log3g10"].elements["RGB_LUT1"][:458]) & 0xFFFFFFFF,
                         0xC9009D75)

    def test_post_write_bytes_per_mode(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        stock = curves.stock_curves(real)
        modes = curves.build_mode_curves(stock)
        want_crc = {
            "nlog": {"RGB_LUT1": 0xF4B99215, "NLG_GAMMA": 0xEEC1DD82, "M1": 0x4E927D97,
                     "M2": 0x6753F6F4, "CPXS": 0xA43F7CF4, "VA_MAT": 0x3DDD843F,
                     "VA_CB": 0x19C04CE4},
            "slog3": {"RGB_LUT1": 0x3A366A3D, "NLG_GAMMA": 0x9938C5AE,
                      "M2": 0xDB1BE94E, "CPXS": 0xA649B8AC},
            "log3g10": {"RGB_LUT1": 0xBDC89B5B, "NLG_GAMMA": 0x17DB5F31, "M1": 0x8124306A,
                        "M2": 0xDB1BE94E, "CPXS": 0xA649B8AC, "VA_MAT": 0xDB8A4132,
                        "VA_CB": 0x62D3C13F},
        }
        for mode, crcs in want_crc.items():
            image = eg.BaseEG.sparse({t.vma: stock.elements[t.key] for t in curves.TARGETS})
            curves.apply(image, modes, mode)
            for key, crc in crcs.items():
                t = curves.TARGET_BY_KEY[key]
                self.assertEqual(curves.crc32(image.read(t.vma, t.length)), crc, f"{mode}/{key}")

    def test_badge_mapping_distinct_per_tone(self):
        from c301_log.formats import BADGE_BY_MODE
        seen = {}
        for mode in ("nlog", "slog3", "log3g10"):
            for kind in ("fill", "outline"):
                asset = BADGE_BY_MODE[mode][kind]
                self.assertNotIn(asset, seen, f"{mode}/{kind} reuses {seen.get(asset)}")
                seen[asset] = f"{mode}/{kind}"
        self.assertIn("0x0A7C", BADGE_BY_MODE["nlog"]["fill"])
        self.assertIn("0x1B69", BADGE_BY_MODE["log3g10"]["fill"])

    def test_badge_preimage_guard(self):
        if not STOCK_EG.is_file():
            self.skipTest("stock EG not available")
        real = eg.BaseEG.from_file(STOCK_EG)
        pre = build._badge_preimage(real)
        self.assertTrue(pre["0xa7c"]["stock_nlog_asset"])
        self.assertTrue(pre["0xa7d"]["stock_nlog_asset"])
        tampered = eg.BaseEG.from_file(STOCK_EG)
        va = 0x4311B9B0 + 0x0A7C * 24
        tampered.write(va, struct.pack("<I", 0x999), "tamper badge")
        with self.assertRaises(build.BuildError):
            build._badge_preimage(tampered)


if __name__ == "__main__":
    unittest.main()
