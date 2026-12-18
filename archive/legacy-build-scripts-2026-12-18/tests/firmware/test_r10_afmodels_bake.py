#!/usr/bin/env python3
"""Tests for build_r10_afmodels.py (Lane B bake prototype). Host-only."""
import binascii
import hashlib
import importlib.util
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AF_DIR = ROOT / "tools/firmware/af_models"
sys.path.insert(0, str(AF_DIR))


def _load(name, fname):
    spec = importlib.util.spec_from_file_location(name, AF_DIR / fname)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


am = _load("af_models", "af_models.py")
za = _load("zf_af_adapter", "zf_af_adapter.py")
bake = _load("build_r10_afmodels", "build_r10_afmodels.py")

EG_BASE = am.EG_BASE
PLEN = 0x100
HOFF = 0xB0
TOTAL = am.align16(HOFF + PLEN)
RESIDS = [700, 710, 720, 740, 750, 760, 1100, 1104, 744, 754]
SPAN_VAS = [0x40200000 + i * 0x10000 for i in range(10)]
QSIZE = 0x840  # 0x40 + graph 0x400 + data 0x400


def pcnn_body(word):
    # (PLEN/2 - 1) one-word ops + 0x0000 terminator == consumed PLEN
    return struct.pack("<%dH" % (PLEN // 2 - 1), *([word] * (PLEN // 2 - 1))) + b"\x00\x00"


def qdata_blob(fill):
    blob = bytearray([fill]) * QSIZE
    struct.pack_into("<I", blob, 0, 9)
    blob[4:14] = b"XM6NeuPro\0"
    struct.pack_into("<II", blob, 0x40, 0x400, 0x400)
    return bytes(blob)


def build_synthetic_eg(path: Path) -> bytes:
    size = max(za.DATA_FILE + 0x10000,
               (za.IPU_VA + za.IPU_GATE_OFF + 0x18) - EG_BASE)
    buf = bytearray(size)

    def put(va, data):
        off = va - EG_BASE
        buf[off:off + len(data)] = data

    def put_data(va, data):
        off = va - za.DATA_VMA + za.DATA_FILE
        buf[off:off + len(data)] = data

    def movz(rd, imm16):
        return 0x52800000 | (imm16 << 5) | rd

    for va, word in za.ANCHORS.items():
        put(va, struct.pack("<I", word))
    put(0x40C93248, struct.pack("<I", movz(8, QSIZE)))
    put(0x40C932B8, struct.pack("<I", movz(8, QSIZE)))
    for i, rid in enumerate(RESIDS):
        put_data(za.RESMAP_VA + 20 * i, struct.pack("<5I", rid, 0, 3, i, 0))
        start = SPAN_VAS[i]
        put_data(za.SPAN_VA + 24 * i, struct.pack("<QQQ", start, start + 0x10000, 0))
        hdr = bytearray(HOFF)
        hdr[:8] = b"PCNNP\0\0\0"
        struct.pack_into("<I", hdr, 0x18, HOFF)
        struct.pack_into("<I", hdr, 0x20, PLEN)
        struct.pack_into("<I", hdr, 0x28, TOTAL)
        put(start, bytes(hdr) + pcnn_body(0x4000) + bytes(TOTAL - HOFF - PLEN))
    for nor, fill in ((za.QDATA_NOR_VA["qveh"], 7), (za.QDATA_NOR_VA["qani"], 9)):
        put(nor, qdata_blob(fill))
    put(za.IPU_VA + za.IPU_GATE_OFF,
        struct.pack("<fff6H", 0.1, 0.1, 0.8, 300, 300, 300, 300, 300, 300))
    crc = binascii.crc_hqx(bytes(buf[:-2]), 0)
    buf[-2:] = crc.to_bytes(2, "big")
    data = bytes(buf)
    path.write_bytes(data)
    return data


def make_z8m1(payload, hoff=HOFF, field20=700, bad_crc=False, bad_size=False):
    hdr = bytearray(64)
    hdr[:4] = b"Z8M1"
    struct.pack_into("<I", hdr, 4, 1)
    struct.pack_into("<I", hdr, 0x10, len(payload) + (8 if bad_size else 0))
    pcrc = zlib.crc32(payload) & 0xFFFFFFFF
    struct.pack_into("<I", hdr, 0x14, pcrc ^ (1 if bad_crc else 0))
    struct.pack_into("<I", hdr, 0x1C, hoff)
    struct.pack_into("<I", hdr, 0x20, field20)
    struct.pack_into("<I", hdr, 0x3C, zlib.crc32(bytes(hdr[:0x3C])) & 0xFFFFFFFF)
    return bytes(hdr) + payload


PAYLOAD = pcnn_body(0x7000)


class BakeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.eg_path = self.dir / "synthetic-r10.eg.bin"
        self.base = build_synthetic_eg(self.eg_path)
        self.base_sha = hashlib.sha256(self.base).hexdigest()
        self.models = self.dir / "models"
        self.models.mkdir()
        files = {
            "PCNNP700.BIN": make_z8m1(PAYLOAD, field20=700),
            "PCNNP740.BIN": make_z8m1(PAYLOAD, field20=740),
            "PCNNP744_V3.BIN": make_z8m1(PAYLOAD, field20=3),
            "PCNNP750.BIN": make_z8m1(PAYLOAD, field20=750),
            "PCNNP754.BIN": make_z8m1(PAYLOAD, field20=754),
            "QDATA_ANI.BIN": qdata_blob(9)[:0x48] + bytes([0xA9]) * (QSIZE - 0x48),
            "QDATA_VEH.BIN": qdata_blob(7)[:0x48] + bytes([0xA7]) * (QSIZE - 0x48),
        }
        for name, data in files.items():
            (self.models / name).write_bytes(data)
        self.candidates = bake.resolve_candidates(self.models, "v3", "opt")

    def tearDown(self):
        self.tmp.cleanup()

    def build(self):
        return bake.double_build(self.base, self.candidates, self.base_sha)

    def test_double_build_identical_and_residue0(self):
        out, core = self.build()
        self.assertEqual(core["double_build"]["build1_sha256"],
                         core["double_build"]["build2_sha256"])
        self.assertEqual(binascii.crc_hqx(out, 0), 0)
        self.assertEqual(len(out), len(self.base))
        self.assertNotEqual(hashlib.sha256(out).hexdigest(), self.base_sha)

    def test_every_baked_container_parses_and_only_payloads_change(self):
        out, core = self.build()
        vf = bake.verify_baked(self.base, out, core["entries"])
        self.assertEqual(vf["crc_residue"], 0)
        self.assertEqual(vf["census"]["stray_changed_bytes"], 0)
        self.assertEqual(vf["census"]["total_changed_bytes"],
                         vf["census"]["changed_in_owned_ranges"]
                         + vf["census"]["changed_in_crc_trailer"])
        for c in vf["containers"]:
            self.assertTrue(c["parser_ok"], c)
            self.assertTrue(c["header_unchanged"], c)
        # headers of PCNN containers byte-identical, payloads replaced
        for e in core["entries"]:
            if e["slot"].startswith("PCNN"):
                off = int(e["file_off"], 16)
                self.assertEqual(out[off:off + HOFF], self.base[off:off + HOFF])

    def test_refuse_bad_payload_crc(self):
        (self.models / "PCNNP700.BIN").write_bytes(
            make_z8m1(PAYLOAD, field20=700, bad_crc=True))
        cand = bake.resolve_candidates(self.models, "v3", "opt")
        with self.assertRaises(bake.Refusal):
            bake.double_build(self.base, cand, self.base_sha)

    def test_refuse_bad_size(self):
        (self.models / "PCNNP700.BIN").write_bytes(
            make_z8m1(PAYLOAD, field20=700, bad_size=True))
        cand = bake.resolve_candidates(self.models, "v3", "opt")
        with self.assertRaises(bake.Refusal):
            bake.double_build(self.base, cand, self.base_sha)

    def test_refuse_unwrapped_stock_container(self):
        # a stock-format PCNNP container presented as a candidate (no Z8M1)
        off = SPAN_VAS[0] - EG_BASE
        stock_container = self.base[off:off + TOTAL]
        (self.models / "PCNNP700.BIN").write_bytes(stock_container)
        cand = bake.resolve_candidates(self.models, "v3", "opt")
        with self.assertRaises(bake.Refusal):
            bake.double_build(self.base, cand, self.base_sha)

    def test_refuse_no_slot_model(self):
        with self.assertRaises(bake.Refusal):
            bake.slot_for_filename("BIRDNP.BIN")
        with self.assertRaises(bake.Refusal):
            bake.slot_for_filename("FACENP_V2.BIN")
        with self.assertRaises(bake.Refusal):
            bake.slot_for_filename("PCNNP770.BIN")

    def test_refuse_wrong_base_sha(self):
        with self.assertRaises(bake.Refusal):
            bake.double_build(self.base, self.candidates, "0" * 64)

    def test_refuse_qdata_head_mismatch(self):
        blob = bytearray(qdata_blob(9)[:0x48] + bytes([0xA9]) * (QSIZE - 0x48))
        blob[0x20] ^= 0xFF  # inside head-64
        (self.models / "QDATA_ANI.BIN").write_bytes(bytes(blob))
        cand = bake.resolve_candidates(self.models, "v3", "opt")
        with self.assertRaises(bake.Refusal):
            bake.double_build(self.base, cand, self.base_sha)


R10 = os.environ.get(
    "ZF_R10_EG",
    "~/GitHub/zf-fw/build/zf-c301-release-20261208/badges-r1/rebuild-r10/zf-c301-badges-r10.eg.bin")
MODELS = os.environ.get(
    "ZF_MODELS_DIR",
    "~/GitHub/zf-fw/build/zf-c301-release-20261208/af-re-r1/src/expeed7-models/optimized_models")


@unittest.skipUnless(Path(R10).is_file() and Path(MODELS).is_dir(),
                     "r10/models inputs not present")
class RealR10Test(unittest.TestCase):
    def test_r10_double_build(self):
        base = Path(R10).read_bytes()
        self.assertEqual(hashlib.sha256(base).hexdigest(), bake.R10_SHA256)
        cand = bake.resolve_candidates(Path(MODELS), "v3", "opt")
        out, core = bake.double_build(base, cand)  # default pins r10 sha
        self.assertEqual(binascii.crc_hqx(out, 0), 0)
        vf = bake.verify_baked(base, out, core["entries"])
        self.assertEqual(vf["census"]["stray_changed_bytes"], 0)
        self.assertEqual(len(core["entries"]), 7)


if __name__ == "__main__":
    unittest.main()
