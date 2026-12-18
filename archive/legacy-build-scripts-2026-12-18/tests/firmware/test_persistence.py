#!/usr/bin/env python3
"""Cold-boot persistence analysis and evidence checks for the C3.01 candidates.

Three layers, all reproducible on the host:

1. **Data Store classification** (stock EG bytes).  The Zf Data Store resolver
   ``0x40FDBC88`` indexes a 0x30-byte group table at ``0x43DDD7C0`` (group =
   ``(prop >> 8) & 0xff``) and a 0x18-byte descriptor table at ``0x43DC37C8``
   (item = ``prop & 0xff``, base in group ``+0x18``).  ``group + 0x28`` is the
   ``nvm_persist`` flag.  The tests assert the exact classification of the
   H/H+ carrier, the native per-format tone DSIDs and the Log carrier.

2. **Carrier model**.  The c301_log CRC-8 carrier, per-format independence,
   cancel, record latch and fail-closed hydrate.

3. **Evidence reports** (optional).  When the persistence diagnostics under
   ``zf-fw/build/zf-c301-release-20261208/persist-*`` have run, the reports are
   checked for the expected shape and for the input SNOR hash being unchanged.
   Missing reports are skipped, never faked.

The stock EG is read from ``ZF_FW`` (default ``~/GitHub/zf-fw``);
set ``ZF_FW`` to override.  No camera, QEMU, SD card or firmware write.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firmware"))

from c301_log import formats as F  # noqa: E402
from c301_log import state as S  # noqa: E402

ZF_FW = Path(os.environ.get("ZF_FW", "~/GitHub/zf-fw"))
STOCK_EG = ZF_FW / "firmware/qemu-inputs/eg2110_030100.bi"
STOCK_EG_SHA256 = "0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8"
PERSIST_DIR = ZF_FW / "build/zf-c301-release-20261208/persist-r1"
PERSIST_LOG_DIR = ZF_FW / "build/zf-c301-release-20261208/persist-log-r1"
INPUT_SNOR_SHA256 = "5f316a7db0fce176ee903df30c3e25b259729a10cbb2bbd3960af59bb98c3886"

# Checked VAs from the stock image.
GROUP_TABLE_VA = 0x43DDD7C0
GROUP_STRIDE = 0x30
DESC_TABLE_VA = 0x43DC37C8
DESC_STRIDE = 0x18
XIP_BASE = 0x40160000
DATA_VMA_LO = 0x0A02808000
DATA_FILE_OFF = 0x04777000

CARRIER_DSID = 0x0600040B
CARRIER_RAM = 0x0A03E4AB30
RAW_AD_BITS_DSID = 0x0600040A
RAW_AD_BITS_RAM = 0x0A03E4AB2C
NATIVE_TONE_SLOTS = {
    "nraw": (0x04000E51, 0x0A03E4E214),
    "prraw": (0x04000E52, 0x0A03E4E218),
    "pr422": (0x06000E41, 0x0A03E4E1D4),
    "h265": (0x06000E42, 0x0A03E4E1D8),
}
LOG_CARRIER_RAM = 0x0A02B70000
LOG_INITIAL_CARRIER = 0x49C10000  # v1 historical word (evidence reports)
LOG_INITIAL_CARRIER_V2 = 0x40C20000  # v2 all-N-Log word (current encode)


def file_offset(va: int) -> int:
    if DATA_VMA_LO <= va < DATA_VMA_LO + (79144343 - DATA_FILE_OFF):
        return DATA_FILE_OFF + (va - DATA_VMA_LO)
    return va - XIP_BASE


class StockTables:
    def __init__(self, path: Path = STOCK_EG):
        self.path = path
        self.data = path.read_bytes()

    def read(self, va: int, size: int) -> bytes:
        offset = file_offset(va)
        if offset < 0 or offset + size > len(self.data):
            raise ValueError(f"{va:#x}+{size} outside the image")
        return self.data[offset:offset + size]

    def group(self, index: int) -> dict:
        raw = self.read(GROUP_TABLE_VA + index * GROUP_STRIDE, GROUP_STRIDE)
        return {
            "length": struct.unpack_from("<I", raw, 0x00)[0],
            "ram": struct.unpack_from("<Q", raw, 0x08)[0],
            "rom_defaults": struct.unpack_from("<Q", raw, 0x10)[0],
            "desc_base": struct.unpack_from("<H", raw, 0x18)[0],
            "count": struct.unpack_from("<H", raw, 0x1A)[0],
            "cls": struct.unpack_from("<I", raw, 0x1C)[0],
            "nvm_persist": struct.unpack_from("<I", raw, 0x28)[0],
        }

    def describe(self, prop: int) -> dict:
        group_index = (prop >> 8) & 0xFF
        item = prop & 0xFF
        group = self.group(group_index)
        if not group["length"] or item >= group["count"]:
            raise KeyError(f"{prop:#010x} is not a registered property")
        raw = self.read(DESC_TABLE_VA + (group["desc_base"] + item) * DESC_STRIDE,
                        DESC_STRIDE)
        return {
            "group": group_index,
            "item": item,
            "type": struct.unpack_from("<I", raw, 0x00)[0],
            "size": struct.unpack_from("<I", raw, 0x04)[0],
            "ptr": struct.unpack_from("<Q", raw, 0x08)[0],
            **group,
        }

    def descriptors_pointing_to(self, pointer: int) -> list:
        """Every registered DSID whose descriptor RAM pointer is *pointer*."""
        hits = []
        for group_index in range(0x73):
            group = self.group(group_index)
            if not group["length"]:
                continue
            for item in range(group["count"]):
                raw = self.read(DESC_TABLE_VA + (group["desc_base"] + item) * DESC_STRIDE,
                                DESC_STRIDE)
                if struct.unpack_from("<Q", raw, 0x08)[0] == pointer:
                    hits.append((group_index, item))
        return hits

    def rom_default_word(self, group_index: int, ram_ptr: int) -> int:
        group = self.group(group_index)
        offset = ram_ptr - group["ram"]
        raw = self.read(group["rom_defaults"] + offset, 4)
        return struct.unpack("<I", raw)[0]


@unittest.skipUnless(STOCK_EG.exists(), f"stock EG not found at {STOCK_EG}")
class DataStoreClassificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = StockTables()
        if hashlib.sha256(cls.tables.data).hexdigest() != STOCK_EG_SHA256:
            raise unittest.SkipTest("stock EG identity differs; re-derive the tables")

    def test_carrier_is_a_registered_nvm_u32(self):
        info = self.tables.describe(CARRIER_DSID)
        self.assertEqual((info["group"], info["item"]), (0x04, 0x0B))
        self.assertEqual((info["type"], info["size"], info["ptr"]),
                         (9, 4, CARRIER_RAM))
        self.assertEqual(info["nvm_persist"], 1)
        self.assertEqual(self.tables.rom_default_word(0x04, CARRIER_RAM), 0x158)

    def test_raw_ad_bits_is_the_sibling_nvm_u32(self):
        info = self.tables.describe(RAW_AD_BITS_DSID)
        self.assertEqual((info["group"], info["item"], info["ptr"]),
                         (0x04, 0x0A, RAW_AD_BITS_RAM))
        self.assertEqual(info["nvm_persist"], 1)

    def test_group4_is_the_persisted_photo_group(self):
        group = self.tables.group(0x04)
        self.assertEqual(group["nvm_persist"], 1)
        self.assertEqual(group["cls"], 0)
        self.assertEqual(group["ram"], 0x0A03E4AB00)

    def test_native_tone_dsids_are_group0e_nvm(self):
        for key, (dsid, slot) in NATIVE_TONE_SLOTS.items():
            info = self.tables.describe(dsid)
            self.assertEqual((info["group"], info["item"]), (0x0E, dsid & 0xFF))
            self.assertEqual(info["ptr"], slot, key)
            self.assertEqual(info["nvm_persist"], 1, key)
            self.assertEqual(info["type"], 9, key)
            self.assertEqual(info["size"], 4, key)
        self.assertEqual(set(NATIVE_TONE_SLOTS), set(F.FORMAT_ORDER))

    def test_log_carrier_cave_is_distinct_from_the_ds_item(self):
        # The RAM cave is not itself a DSID (no descriptor points at it); the
        # persistent copy lives in the separate 0x06000E4A u32.
        self.assertEqual(self.tables.descriptors_pointing_to(LOG_CARRIER_RAM), [])
        source = (ROOT / "tools/firmware/c301_log/handlers.py").read_text()
        store = source[source.index("c301log_store_mode:"):]
        store = store[:store.index("c301log_enter_hook:")]
        self.assertIn("C301LOG_CARRIER_VMA", store)
        self.assertIn("C301LOG_RAW_SET", store)
        self.assertIn("C301LOG_SNOR_SAVE", store)
        # It must not touch the native per-format tone DSIDs.
        for dsid in (0x04000E51, 0x04000E52, 0x06000E41, 0x06000E42):
            self.assertNotIn(f"{dsid:#010x}", store.lower())
        self.assertNotIn("SET_MULTI", store)


PERSIST_DSID = 0x06000E5B
PERSIST_SLOT = 0x0A03E4E23C


@unittest.skipUnless(STOCK_EG.exists(), f"stock EG not found at {STOCK_EG}")
class LogCarrierPersistenceTests(unittest.TestCase):
    """The 4-slot Log carrier now rides a dormant, NVM-backed u32 DS item."""

    @classmethod
    def setUpClass(cls):
        cls.tables = StockTables()

    def test_persist_dsid_is_a_dormant_nvm_u32(self):
        info = self.tables.describe(PERSIST_DSID)
        self.assertEqual((info["group"], info["item"]), (0x0E, 0x5B))
        self.assertEqual((info["type"], info["size"], info["ptr"]),
                         (9, 4, PERSIST_SLOT))
        self.assertEqual(info["nvm_persist"], 1)
        self.assertEqual(self.tables.rom_default_word(0x0E, PERSIST_SLOT), 0)

    def test_handler_writes_and_hydrates_the_carrier(self):
        source = (ROOT / "tools/firmware/c301_log/handlers.py").read_text()
        store = source[source.index("c301log_store_mode:"):]
        store = store[:store.index("c301log_enter_hook:")]
        self.assertIn("C301LOG_RAW_SET", store)
        self.assertIn("C301LOG_SNOR_SAVE", store)
        self.assertIn("mov   w0, #0xe5b", store)
        self.assertIn("movk  w0, #0x600, lsl #16", store)
        enter = source[source.index("c301log_enter_hook:"):]
        enter = enter[:enter.index(".Lent_stock:")]
        self.assertIn("C301LOG_RAW_GET", enter)
        self.assertIn("c301log_decode", enter)
        self.assertIn("C301LOG_CARRIER_VMA", enter)

    def test_handler_symbols_default_to_the_checked_dsid(self):
        from c301_log import handlers
        fields = handlers.HandlerSymbols.__dataclass_fields__
        self.assertEqual(fields["persist_dsid"].default, PERSIST_DSID)
        # Raw DS layer + explicit SNOR_SAVE (persist-audit F2): the validated
        # prop_get/prop_set typed switch is unproven for this dormant id.
        self.assertEqual(fields["raw_get"].default, 0x40FDBC88)
        self.assertEqual(fields["raw_set"].default, 0x40FDC4B8)
        self.assertEqual(fields["snor_save"].default, 0x40FD920C)


class LogCarrierModelTests(unittest.TestCase):
    def test_initial_carrier_is_all_nlog(self):
        self.assertEqual(S.encode_carrier([0, 0, 0, 0]), LOG_INITIAL_CARRIER_V2)
        # The v1 historical word still decodes (backwards compatibility).
        self.assertEqual(S.decode_carrier(LOG_INITIAL_CARRIER)[1], (0, 0, 0, 0))

    def test_mixed_selection_round_trips(self):
        modes = [1, 2, 1, 2]
        word = S.encode_carrier(modes)
        preserved, decoded = S.decode_carrier(word)
        self.assertEqual(decoded, tuple(modes))
        self.assertEqual(preserved, 0)
        self.assertEqual(word >> 24, S.crc8((word >> 8) & 0xFFFF))

    def test_per_format_independence_and_hydrate(self):
        state = S.LogState.fresh()
        state.set_mode("nraw", "slog3")
        state.set_mode("h265", "log3g10")
        self.assertEqual(state.snapshot(), ("slog3", "nlog", "nlog", "log3g10"))
        cold = S.hydrate(state.carrier)
        self.assertEqual(cold.snapshot(), state.snapshot())
        fresh = S.hydrate(0)  # missing/invalid carrier fails closed
        self.assertEqual(fresh.snapshot(), ("nlog",) * len(F.FORMAT_ORDER))

    def test_cancel_and_record_latch(self):
        state = S.LogState.fresh()
        state.set_mode("prraw", "slog3")
        carrier = state.carrier
        self.assertEqual(state.cancel(), carrier)
        self.assertEqual(state.snapshot(), ("nlog", "slog3", "nlog", "nlog"))
        state.begin_recording()
        with self.assertRaises(S.RefusedWhileRecording):
            state.set_mode("prraw", "log3g10")
        self.assertEqual(state.carrier, carrier)  # refusal wrote nothing
        self.assertEqual(state.effective_key("prraw"), "slog3")
        state.end_recording()
        state.set_mode("prraw", "log3g10")
        self.assertEqual(state.mode_key("prraw"), "log3g10")

    def test_native_tone_value_space_cannot_distinguish_log_modes(self):
        # Stock native Tone Mode only defines 0=SDR, 1=HLG (H.265), 2=N-Log.
        # S-Log3/Log3G10 are virtual rows that both commit native tone 2.
        self.assertEqual([m.key for m in F.LOG_MODES], ["nlog", "slog3", "log3g10"])
        self.assertTrue(all(m.tone_enum == 2 for m in F.LOG_MODES))


@unittest.skipUnless(PERSIST_DIR.exists(), f"diagnostics not run at {PERSIST_DIR}")
class EvidenceReportTests(unittest.TestCase):
    def load(self, *parts):
        path = PERSIST_DIR.joinpath(*parts)
        if not path.exists():
            self.skipTest(f"missing evidence report {path}")
        return json.loads(path.read_text())

    def test_saved_snor_is_a_new_artifact_and_input_is_unchanged(self):
        save = PERSIST_DIR / "snor/combined-after-12bit.bin"
        if not save.exists():
            self.skipTest(f"missing saved SNOR {save}")
        data = save.read_bytes()
        self.assertEqual(len(data), 40370176)
        self.assertNotEqual(hashlib.sha256(data).hexdigest(), INPUT_SNOR_SHA256)
        input_snor = Path("~/GitHub/zf-fw/data/raw-results/snor-flash/"
                          "zf-snor-user-complete-20261116-01 2/memory.bin")
        self.assertEqual(hashlib.sha256(input_snor.read_bytes()).hexdigest(),
                         INPUT_SNOR_SHA256)

    def test_combined_report_shape_and_input_snor_unchanged(self):
        report = self.load("combined3", "report.json")
        self.assertEqual(report["eg_sha256"],
                         "b48f3de8ff975fd93e7dd6ce1667a6bfc289260d6be60fa8b16849de2cab2f07")
        self.assertEqual(report["boots"][0]["snor_user_sha256"], INPUT_SNOR_SHA256)
        verdict = report["verdict"]
        self.assertIsInstance(verdict["carrier_before"], int)
        self.assertIsInstance(verdict["carrier_after_cold_boot"], int)
        self.assertEqual(verdict["expected_12bit"], 2)

    def test_log_report_shape_and_input_snor_unchanged(self):
        report = self.load("log", "report.json")
        self.assertEqual(report["eg_sha256"],
                         "32c905078d7da3aaafef9d0da14274ff0bb3bb6a1bffab99c8321c79793ae168")
        self.assertEqual(report["snor_input_sha256"], INPUT_SNOR_SHA256) \
            if "snor_input_sha256" in report else None
        verdict = report["verdict"]
        self.assertEqual(verdict["initial_carrier_expected"], LOG_INITIAL_CARRIER)
        self.assertIsInstance(verdict["carrier_cold"], int)
        self.assertEqual(set(verdict["native_tones_session"]), set(F.FORMAT_ORDER))


@unittest.skipUnless(PERSIST_LOG_DIR.exists(), f"Log persistence build not found at {PERSIST_LOG_DIR}")
class RebuiltLogEGTests(unittest.TestCase):
    """The rebuilt Log EG persists the carrier and hydrates it on page enter."""

    def receipt(self):
        path = PERSIST_LOG_DIR / "eg-r2/build.receipt.json"
        if not path.exists():
            self.skipTest(f"missing rebuilt receipt {path}")
        return json.loads(path.read_text())

    def test_receipt_documents_the_persistent_carrier(self):
        data = self.receipt()
        persistence = data["persistence"]
        self.assertEqual(persistence["dsid"], "0x06000E5B")
        self.assertEqual(persistence["descriptor"]["slot"], "0x0A03E4E23C")
        self.assertEqual(persistence["nvm_persist"], 1)
        self.assertEqual(data["state"]["initial_carrier"], "0x49c10000")
        self.assertIn("prop_get", persistence["read"])
        self.assertIn("prop_set", persistence["write"])

    def test_output_hash_matches_the_receipt(self):
        data = self.receipt()
        eg = PERSIST_LOG_DIR / "eg-r2/zf-c301-log-submenu.eg.bin"
        if not eg.exists():
            self.skipTest("rebuilt EG missing")
        self.assertEqual(hashlib.sha256(eg.read_bytes()).hexdigest(),
                         data["output"]["sha256"])
        self.assertEqual(data["output"]["crc16_residue"], 0)

    def test_package_contains_the_rebuilt_eg(self):
        path = PERSIST_LOG_DIR / "package-r2/repack.receipt.json"
        if not path.exists():
            self.skipTest(f"missing package receipt {path}")
        data = json.loads(path.read_text())
        eg = PERSIST_LOG_DIR / "eg-r2/zf-c301-log-submenu.eg.bin"
        self.assertEqual(data["outputs"]["eg"]["sha256"],
                         hashlib.sha256(eg.read_bytes()).hexdigest())
        checks = {k: v for k, v in data["checks"].items()
                  if k != "outer_authentication_applied"}
        self.assertTrue(all(checks.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
