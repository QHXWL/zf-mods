#!/usr/bin/env python3
"""Tests for tools/firmware/af_models/zf_af_adapter.py (host-only, no camera)."""
import importlib.util
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "zf_af_adapter", ROOT / "tools/firmware/af_models/zf_af_adapter.py")
adapter = importlib.util.module_from_spec(SPEC)
sys.modules["zf_af_adapter"] = adapter
SPEC.loader.exec_module(adapter)

EG_BASE = adapter.EG_BASE
PLEN = 0x100
HOFF = 0xB0
TOTAL = adapter.align_up(HOFF + PLEN, 32)
RESIDS = [700, 710, 720, 740, 750, 760, 1100, 1104, 744, 754]
SPAN_VAS = [0x40200000 + i * 0x10000 for i in range(10)]


def movz(rd, imm16):
    return 0x52800000 | (imm16 << 5) | rd


def build_synthetic_eg(path: Path) -> None:
    size = max(adapter.DATA_FILE + 0x10000,
               (adapter.IPU_VA + adapter.IPU_GATE_OFF + 0x18) - EG_BASE)
    buf = bytearray(size)

    def put(va, data):
        off = va - EG_BASE
        buf[off:off + len(data)] = data

    def put_data(va, data):
        off = va - adapter.DATA_VMA + adapter.DATA_FILE
        buf[off:off + len(data)] = data

    for va, word in adapter.ANCHORS.items():
        put(va, struct.pack("<I", word))
    # QDATA size movz materialisations (rd=8)
    put(0x40C93248, struct.pack("<I", movz(8, 0x800)))
    put(0x40C932B8, struct.pack("<I", movz(8, 0x900)))
    # ResMap rows in span-index order matching RESIDS list order per row idx
    row_order = RESIDS[:]  # row i <-> span i for simplicity
    for i, rid in enumerate(row_order):
        put_data(adapter.RESMAP_VA + 20 * i,
                 struct.pack("<5I", rid, 0, 3, i, 0))
        start = SPAN_VAS[i]
        put_data(adapter.SPAN_VA + 24 * i,
                 struct.pack("<QQQ", start, start + 0x10000, 0))
        hdr = bytearray(HOFF)
        hdr[:8] = b"PCNNP\0\0\0"
        struct.pack_into("<I", hdr, 0x18, HOFF)
        struct.pack_into("<I", hdr, 0x20, PLEN)
        struct.pack_into("<I", hdr, 0x28, TOTAL)
        body = bytes([i + 1]) * PLEN
        put(start, bytes(hdr) + body + b"\xAA" * (TOTAL - HOFF - PLEN))
    # QDATA blobs: reuse span-region VAs from the real layout constants
    for nor, size, fill in ((adapter.QDATA_NOR_VA["qveh"], 0x800, 7),
                            (adapter.QDATA_NOR_VA["qani"], 0x900, 9)):
        blob = bytearray([fill]) * size
        blob[4:14] = b"XM6NeuPro\0"
        put(nor, bytes(blob))
    # ipu gates
    put(adapter.IPU_VA + adapter.IPU_GATE_OFF,
        struct.pack("<fff6H", 0.1, 0.1, 0.8, 300, 300, 300, 300, 300, 300))
    path.write_bytes(bytes(buf))


def make_z8m1(payload: bytes, hoff=HOFF, field20=700, bad_payload_crc=False):
    hdr = bytearray(64)
    hdr[:4] = b"Z8M1"
    struct.pack_into("<I", hdr, 4, 1)
    struct.pack_into("<I", hdr, 0x10, len(payload))
    struct.pack_into("<I", hdr, 0x14,
                     (zlib.crc32(payload) & 0xFFFFFFFF) ^ (1 if bad_payload_crc else 0))
    struct.pack_into("<I", hdr, 0x1C, hoff)
    struct.pack_into("<I", hdr, 0x20, field20)
    struct.pack_into("<I", hdr, 0x3C, zlib.crc32(bytes(hdr[:0x3C])) & 0xFFFFFFFF)
    return bytes(hdr) + payload


PAYLOAD = bytes([0x5A]) * PLEN


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.eg = self.dir / "synthetic.eg.bin"
        build_synthetic_eg(self.eg)
        self.models = self.dir / "models"
        self.models.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, pin=False):
        return adapter.build_plan(self.eg, self.models, pin=pin)

    def test_slots_derived_from_eg(self):
        derived = adapter.derive_slots(adapter.Eg(self.eg))
        s700 = derived["pcnn_slots"]["700"]
        self.assertEqual((s700["hoff"], s700["plen"], s700["total"]), (HOFF, PLEN, TOTAL))
        self.assertEqual(s700["work_off"], 0)
        self.assertEqual(derived["pcnn_slots"]["740"]["work_off"], 0x30000)  # spans 0,1,2 precede it
        self.assertEqual(derived["ipu"]["objgate"], 0.10000000149011612)
        self.assertEqual(derived["qdata_slots"]["qveh"]["size"], 0x800)
        self.assertTrue(derived["anchors_ok"])

    def test_accept_good_z8m1(self):
        (self.models / "PCNNP700.BIN").write_bytes(make_z8m1(PAYLOAD, field20=700))
        plan = self.plan()
        entry = plan["entries"][0]
        self.assertEqual(entry["decision"], "ACCEPT")
        self.assertEqual(entry["dst_payload_expr"], "work+0x0+0xb0")

    def test_refuse_bad_payload_crc(self):
        (self.models / "PCNNP700.BIN").write_bytes(
            make_z8m1(PAYLOAD, field20=700, bad_payload_crc=True))
        entry = self.plan()["entries"][0]
        self.assertEqual(entry["decision"], "REFUSE")
        self.assertIn("payload CRC", entry["reasons"][0])

    def test_refuse_trailing_bytes(self):
        (self.models / "PCNNP700.BIN").write_bytes(
            make_z8m1(PAYLOAD, field20=700) + b"X")
        self.assertEqual(self.plan()["entries"][0]["decision"], "REFUSE")

    def test_refuse_wrong_resid_field(self):
        (self.models / "PCNNP700.BIN").write_bytes(make_z8m1(PAYLOAD, field20=740))
        self.assertEqual(self.plan()["entries"][0]["decision"], "REFUSE")

    def test_refuse_multiple_variants_one_slot(self):
        (self.models / "PCNNP744_V2.BIN").write_bytes(make_z8m1(PAYLOAD, field20=2))
        (self.models / "PCNNP744_V3.BIN").write_bytes(make_z8m1(PAYLOAD, field20=3))
        decisions = [e["decision"] for e in self.plan()["entries"]]
        self.assertIn("REFUSE", decisions)

    def test_refuse_no_slot_model(self):
        (self.models / "BIRDNP.BIN").write_bytes(b"Z8M1" + b"\0" * 100)
        entry = self.plan()["entries"][0]
        self.assertEqual(entry["decision"], "REFUSE_NO_SLOT")

    def test_transcode_roundtrip_stock_header(self):
        (self.models / "PCNNP700.BIN").write_bytes(make_z8m1(PAYLOAD, field20=700))
        out = self.dir / "out"
        receipt = adapter.transcode(self.eg, self.models, out, pin=False)
        rebuilt = (out / "PCNNP700.stockfmt.bin").read_bytes()
        stock = adapter.Eg(self.eg).data
        fo = SPAN_VAS[0] - EG_BASE
        self.assertEqual(rebuilt[:HOFF], stock[fo:fo + HOFF])
        self.assertEqual(rebuilt[HOFF:HOFF + PLEN], PAYLOAD)
        self.assertEqual(rebuilt[HOFF + PLEN:], stock[fo + HOFF + PLEN:fo + TOTAL])
        self.assertEqual(receipt["written"][0]["bytes"], TOTAL)

    def test_transcode_refuses_nonempty_outdir(self):
        (self.models / "PCNNP700.BIN").write_bytes(make_z8m1(PAYLOAD, field20=700))
        out = self.dir / "out"
        out.mkdir()
        (out / "keep.txt").write_text("keep")
        with self.assertRaises(SystemExit):
            adapter.transcode(self.eg, self.models, out, pin=False)
        self.assertEqual((out / "keep.txt").read_text(), "keep")


ZF_STOCK = os.environ.get("ZF_STOCK_EG",
                          "~/GitHub/zf-fw/firmware/qemu-inputs/eg2110_030100.bi")
ZF_RELEASE = os.environ.get(
    "ZF_RELEASE_EG",
    "~/GitHub/zf-fw/projects/firmware-builds/zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin")
ZF_MODELS = os.environ.get(
    "ZF_MODELS_DIR",
    "~/GitHub/zf-fw/build/zf-c301-release-20261208/af-re-r1/src/expeed7-models/optimized_models")


@unittest.skipUnless(Path(ZF_STOCK).is_file() and Path(ZF_RELEASE).is_file()
                     and Path(ZF_MODELS).is_dir(),
                     "real EG/model inputs not present")
class RealLineageTest(unittest.TestCase):
    def test_stock_and_release_slot_tables_identical(self):
        a = adapter.derive_slots(adapter.Eg(Path(ZF_STOCK)))
        b = adapter.derive_slots(adapter.Eg(Path(ZF_RELEASE)))
        self.assertEqual(a["pcnn_slots"], b["pcnn_slots"])
        self.assertEqual(a["qdata_slots"], b["qdata_slots"])
        self.assertEqual(a["ipu"], b["ipu"])

    def test_real_published_models_accept_per_slot(self):
        plan = adapter.build_plan(Path(ZF_RELEASE), Path(ZF_MODELS), pin=True)
        accepted = {e["file"] for e in plan["entries"] if e["decision"] == "ACCEPT"}
        for name in ("PCNNP700.BIN", "PCNNP740.BIN", "PCNNP744_V3.BIN",
                     "PCNNP750.BIN", "PCNNP754.BIN", "QDATA_ANI.BIN", "QDATA_VEH.BIN"):
            self.assertIn(name, accepted)
        refused = {e["file"] for e in plan["entries"] if e["decision"] == "REFUSE_NO_SLOT"}
        self.assertIn("BIRDNP.BIN", refused)


if __name__ == "__main__":
    unittest.main()
