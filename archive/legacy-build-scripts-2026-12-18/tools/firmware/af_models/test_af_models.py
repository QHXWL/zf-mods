"""Host tests for the EXPEED 7 model container parser.

Synthetic tests always run.  Integration tests assert byte identities
against stock firmware images and a model-package checkout when those
fixtures are present (sibling layout or AF_MODELS_* environment
overrides); they skip cleanly when the fixtures are absent.

Run:  python3 -m unittest discover -s tools/firmware/af_models -v
  or: python3 tools/firmware/af_models/test_af_models.py
"""
import hashlib
import os
import struct
import sys
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from af_models import af_models as am  # noqa: E402

WORKSPACE = HERE.parents[3]


def _env_path(var, *candidates):
    if os.environ.get(var):
        return Path(os.environ[var])
    for cand in candidates:
        if cand.exists():
            return cand
    return candidates[0] if candidates else None


MODEL_ROOT = _env_path(
    "AF_MODELS_ROOT",
    WORKSPACE / "zf-fw" / "build" / "zf-c301-release-20261208" / "af-re-r1"
    / "src" / "expeed7-models")
EG_ZF = _env_path(
    "AF_EG_ZF",
    WORKSPACE / "zf-fw" / "firmware" / "qemu-inputs" / "eg2110_030100.bi")
EG_Z8 = _env_path(
    "AF_EG_Z8",
    WORKSPACE / "zf-fw" / "data" / "local_only" / "z8_plain" / "eg2070_031200.bi")
BIRDNET = _env_path(
    "AF_BIRDNET",
    WORKSPACE / "zf-fw" / "repos" / "re-and-models" / "e7-bird-network")

STOCK_PCANN = [
    ("pcnnp_700_people.bin", 700),
    ("pcnnp_740_animal.bin", 740),
    ("pcnnp_744_bird.bin", 744),
    ("pcnnp_750_vehicle.bin", 750),
    ("pcnnp_754_airplane.bin", 754),
]
OPT_PCANN = [
    ("PCNNP700.BIN", "pcnnp_700_people.bin"),
    ("PCNNP740.BIN", "pcnnp_740_animal.bin"),
    ("PCNNP744_V2.BIN", "pcnnp_744_bird.bin"),
    ("PCNNP744_V3.BIN", "pcnnp_744_bird.bin"),
    ("PCNNP744_V3_CAL.BIN", "pcnnp_744_bird.bin"),
    ("PCNNP750.BIN", "pcnnp_750_vehicle.bin"),
    ("PCNNP754.BIN", "pcnnp_754_airplane.bin"),
]


def make_pcnn_body():
    # control 0x40 (1 word), then terminator 0x0000
    return struct.pack("<HH", 0x4080, 0x0000)


def make_stock_pcnn(body=None):
    body = body if body is not None else make_pcnn_body()
    hoff, plen = 0xB0, len(body)
    total = am.align16(hoff + plen)
    hdr = bytearray(hoff)
    struct.pack_into("<8sIIIII", hdr, 0, b"PCNNP\x00\x00\x00", 0x48, 1, 0x201, 0x60000, 0)
    struct.pack_into("<QQQ", hdr, 0x18, hoff, plen, total)
    struct.pack_into("<I", hdr, 0x44, 1)
    struct.pack_into("<8I", hdr, 0x70, 24, 16, 22, 48, 768, 1, 32, 16896)
    out = bytes(hdr) + body
    return out + bytes(total - len(out))


def make_z8m1(payload, hoff=0xB0, field08=0, field20=744):
    hdr = bytearray(64)
    hdr[0:4] = b"Z8M1"
    struct.pack_into("<I", hdr, 0x04, 1)
    struct.pack_into("<I", hdr, 0x08, field08)
    struct.pack_into("<I", hdr, 0x10, len(payload))
    struct.pack_into("<I", hdr, 0x14, zlib.crc32(payload) & 0xFFFFFFFF)
    struct.pack_into("<I", hdr, 0x1C, hoff)
    struct.pack_into("<I", hdr, 0x20, field20)
    struct.pack_into("<I", hdr, 0x3C, zlib.crc32(bytes(hdr[:0x3C])) & 0xFFFFFFFF)
    return bytes(hdr) + payload


class TestSynthetic(unittest.TestCase):
    def test_detect_kinds(self):
        self.assertEqual(am.detect_kind(make_stock_pcnn()), "pcnn")
        self.assertEqual(am.detect_kind(make_z8m1(b"x")), "z8m1")
        self.assertEqual(am.detect_kind(b"Z8BN" + bytes(60)), "inner_neupro")
        self.assertEqual(am.detect_kind(b"\x09\x00\x00\x00XM6NeuPro\x00"), "qdata")
        self.assertEqual(am.detect_kind(b"Z8L5" + bytes(28)), "arm")
        self.assertEqual(am.detect_kind(b"nope"), "unknown")

    def test_pcnn_synthetic_valid(self):
        rep = am.parse_pcnn(make_stock_pcnn())
        self.assertTrue(rep.ok, rep.errors)
        self.assertEqual(rep.fields["hoff"], 0xB0)
        self.assertTrue(rep.fields["body"]["terminated"])
        self.assertEqual(rep.fields["body"]["consumed"], rep.fields["plen"])

    def test_pcnn_body_unknown_opcode(self):
        with self.assertRaises(ValueError):
            am.parse_pcnn_body(struct.pack("<H", 0x9900) + bytes(8))

    def test_z8m1_roundtrip_crcs(self):
        rep = am.parse_z8m1(make_z8m1(make_pcnn_body()))
        self.assertTrue(rep.ok, rep.errors)
        self.assertEqual(rep.fields["payload_kind"], "unknown")

    def test_z8m1_corrupt_payload_crc(self):
        blob = bytearray(make_z8m1(make_pcnn_body()))
        blob[-1] ^= 0xFF
        rep = am.parse_z8m1(bytes(blob))
        self.assertFalse(rep.ok)
        self.assertTrue(any("payload CRC" in e for e in rep.errors))

    def test_z8m1_detected_not_stock(self):
        # A wrapped body must never classify as a stock PCNNP container.
        blob = make_z8m1(make_pcnn_body())
        self.assertNotEqual(am.detect_kind(blob), "pcnn")
        rep = am.parse_bytes(blob)
        self.assertEqual(rep.kind, "z8m1")

    def test_transcode_synthetic(self):
        stock = make_stock_pcnn()
        wrapped = make_z8m1(make_pcnn_body())
        out = am.transcode_z8m1_pcnn(wrapped, stock)
        self.assertEqual(out[:0xB0], stock[:0xB0])
        self.assertEqual(len(out), len(stock))
        self.assertTrue(am.parse_pcnn(out).ok)

    def test_transcode_rejects_length_change(self):
        stock = make_stock_pcnn()
        bigger = make_pcnn_body() + struct.pack("<HH", 0x4080, 0x4080)
        with self.assertRaises(ValueError):
            am.transcode_z8m1_pcnn(make_z8m1(bigger), stock)

    def test_rank_tables_monotonic_check(self):
        blob = struct.pack("<24H", *range(24))
        blob += struct.pack("<24000f", *([0.0] * 1000 + [float(i % 1000) / 1000 for i in range(23000)]))
        # build truly monotonic curves instead
        vals = []
        for c in range(24):
            vals += [j / 999.0 for j in range(1000)]
        blob = struct.pack("<24H", *range(24)) + struct.pack("<24000f", *vals)
        rep = am.parse_rank_tables(blob)
        self.assertTrue(rep["monotonic"])

    def test_gate_anchor_744_shape(self):
        blob = struct.pack("<3f", 0.1, 0.1, 0.8)
        blob += struct.pack("<12H", *([300] * 6 + [941, 941, 801, 801, 941, 941]))
        blob += bytes([0, 1, 2, 3, 4, 0])
        blob += struct.pack("<10H", 7, 7, 60, 60, 80, 80, 160, 140, 200, 200)
        rep = am.parse_gate_anchor(blob)
        self.assertAlmostEqual(rep["objgate"], 0.1, places=6)
        self.assertAlmostEqual(rep["factor"], 0.8, places=6)
        self.assertEqual(rep["anchors"][0], [7, 7])
        self.assertEqual(rep["bytes_consumed"], 62)


def _need(path):
    return unittest.skipUnless(path is not None and Path(path).exists(),
                                "fixture absent: %s" % path)


@_need(MODEL_ROOT)
class TestModelPackage(unittest.TestCase):
    def _read(self, rel):
        return (MODEL_ROOT / rel).read_bytes()

    def test_stock_pcnn_parse_all(self):
        for name, _rid in STOCK_PCANN:
            rep = am.parse_pcnn(self._read("e7_weights/ipu/" + name))
            self.assertTrue(rep.ok, (name, rep.errors))
            self.assertEqual(rep.fields["body"]["consumed"], rep.fields["plen"])

    def test_optimized_ipu_are_z8m1_wrapped_bodies(self):
        for opt_name, stock_name in OPT_PCANN:
            wrapped = self._read("optimized_models/ipu/" + opt_name)
            stock = self._read("e7_weights/ipu/" + stock_name)
            self.assertEqual(am.detect_kind(wrapped), "z8m1", opt_name)
            wrep = am.parse_z8m1(wrapped)
            self.assertTrue(wrep.ok, (opt_name, wrep.errors))
            srep = am.parse_pcnn(stock)
            self.assertEqual(wrep.fields["plen"], srep.fields["plen"], opt_name)
            self.assertEqual(wrep.fields["field1c_u32"], srep.fields["hoff"], opt_name)
            # Same command-stream structure as stock (drop-in body).
            new_body = am.parse_pcnn_body(wrapped[64:])
            old_body = srep.fields["body"]
            for key in ("events", "batches_closed", "matrices", "op_counts"):
                self.assertEqual(new_body[key], old_body[key], (opt_name, key))

    def test_transcode_restores_stock_container_shape(self):
        for opt_name, stock_name in OPT_PCANN:
            wrapped = self._read("optimized_models/ipu/" + opt_name)
            stock = self._read("e7_weights/ipu/" + stock_name)
            out = am.transcode_z8m1_pcnn(wrapped, stock)
            self.assertEqual(len(out), len(stock), opt_name)
            self.assertEqual(out[:am.parse_pcnn(stock).fields["hoff"]],
                             stock[:am.parse_pcnn(stock).fields["hoff"]], opt_name)
            self.assertTrue(am.parse_pcnn(out).ok, opt_name)

    def test_qdata_optimized_keep_stock_graph(self):
        for stock_name, opt_name in [("qdata_animal.bin", "QDATA_ANI.BIN"),
                                     ("qdata_vehicle.bin", "QDATA_VEH.BIN")]:
            stock = self._read("e7_weights/neupro_s/" + stock_name)
            opt = self._read("optimized_models/neupro_s/" + opt_name)
            srep = am.parse_qdata(stock)
            orep = am.parse_qdata(opt)
            self.assertTrue(srep.ok, srep.errors)
            self.assertTrue(orep.ok, orep.errors)
            g = srep.fields["graph_size"]
            self.assertEqual(opt[:0x40 + g], stock[:0x40 + g], opt_name)
            self.assertNotEqual(opt, stock, opt_name)

    def test_new_neupro_and_arm_containers_detected(self):
        for name in ("BIRDNP.BIN", "FACENP.BIN", "FACENP_V2.BIN"):
            blob = self._read("optimized_models/neupro_s/" + name)
            self.assertEqual(am.detect_kind(blob), "z8m1", name)
            wrep = am.parse_z8m1(blob)
            self.assertTrue(wrep.ok, (name, wrep.errors))
            self.assertEqual(wrep.fields["payload_kind"], "inner_neupro", name)
            irep = am.parse_inner_neupro(blob[64:])
            self.assertTrue(irep.ok, (name, irep.errors))
        for name in ("LAND5MDL.BIN", "FACEMDL_A1A.BIN"):
            blob = self._read("optimized_models/arm64/" + name)
            self.assertEqual(am.detect_kind(blob), "arm", name)
            self.assertTrue(am.parse_arm_container(blob).ok, name)

    def test_manifest_and_sha256sums_integrity(self):
        import json
        man = json.loads(self._read("MANIFEST.json"))
        entries = man["e7_stock_weights"] + man["optimized_models"]
        self.assertEqual(len(entries), 23)
        for e in entries:
            blob = self._read(e["path"])
            self.assertEqual(len(blob), e["bytes"], e["path"])
            self.assertEqual(hashlib.sha256(blob).hexdigest(), e["sha256"], e["path"])
        lines = self._read("SHA256SUMS.txt").decode().strip().splitlines()
        self.assertEqual(len(lines), 43)
        for line in lines:
            digest, rel = line.split(None, 1)
            self.assertEqual(
                hashlib.sha256(self._read(rel.strip())).hexdigest(), digest, rel)


@_need(EG_ZF)
@_need(EG_Z8)
class TestStockImages(unittest.TestCase):
    def test_stock_models_byte_identical_in_both_images(self):
        images = {"zf": EG_ZF.read_bytes(), "z8": EG_Z8.read_bytes()}
        files = ["e7_weights/ipu/" + n for n, _ in STOCK_PCANN]
        files += ["e7_weights/neupro_s/qdata_animal.bin",
                  "e7_weights/neupro_s/qdata_vehicle.bin"]
        for rel in files:
            blob = (MODEL_ROOT / rel).read_bytes()
            for tag, img in images.items():
                at = img.find(blob)
                self.assertGreaterEqual(at, 0, (rel, tag))

    def test_eg_census_and_no_custom_magic(self):
        zf = am.scan_eg(EG_ZF.read_bytes())
        z8 = am.scan_eg(EG_Z8.read_bytes())
        self.assertEqual(len(zf["pcnn"]), 11)
        self.assertEqual(len(z8["pcnn"]), 9)
        self.assertEqual(len(zf["qdata"]), 2)
        self.assertEqual(len(z8["qdata"]), 2)
        for scan in (zf, z8):
            # Stock firmware contains no trace of the third-party wrappers:
            # it cannot load a Z8M1/Z8BN/Z8NP/Z8L5/Z8FA file as-is.
            self.assertTrue(all(v == 0 for v in scan["custom_magic_counts"].values()),
                            scan["custom_magic_counts"])
            self.assertIsNotNone(scan["span_table_file_off"])
            self.assertIsNotNone(scan["resmap_file_off"])
        zf_ids = [r[0] for r in zf["resmap_rows_first9"]]
        z8_ids = [r[0] for r in z8["resmap_rows_first9"]]
        self.assertIn(744, zf_ids)
        self.assertIn(770, z8_ids)
        self.assertNotIn(770, zf_ids)


@_need(BIRDNET)
class TestBirdReferenceTables(unittest.TestCase):
    def test_rank_and_gate_tables_in_stock_images(self):
        rank = (BIRDNET / "rank-tables.bin").read_bytes()
        rep = am.parse_rank_tables(rank)
        self.assertTrue(rep["monotonic"])
        self.assertEqual(rep["bytes_consumed"], 96048)
        gate = (BIRDNET / "gate-anchor-tables.bin").read_bytes()
        grep = am.parse_gate_anchor(gate)
        self.assertAlmostEqual(grep["objgate"], 0.1, places=6)
        self.assertAlmostEqual(grep["factor"], 0.8, places=6)
        self.assertEqual(grep["bytes_consumed"], 62)


if __name__ == "__main__":
    unittest.main(verbosity=2)
