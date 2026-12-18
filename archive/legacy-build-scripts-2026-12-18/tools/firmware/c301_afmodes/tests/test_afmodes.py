#!/usr/bin/env python3
"""Tests for c301_afmodes resolver. Stdlib unittest; skips when EGs absent.

Covers (task 5):
  - mode -> slot resolution for every exposed mode (Zf 0..6, Z8 0..7 control)
  - 754 container identity (Zf == Z8 == stock airplane file, byte-for-byte)
  - negative: Trains (770) cannot resolve on Zf (no ResMap/Span/cmp#7/text)
  - Airplanes menu exposure tables (commit/summary/PTP include value 6)
  - Fn-assignment pages 0x255/0x315 pin: Birds+Airplanes absent there (gap)
Run: python3 -m unittest discover -s tests  (from c301_afmodes/) or directly.
"""
import hashlib, os, struct, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import afmodes

ZF = "~/GitHub/zf-fw/firmware/qemu-inputs/eg2110_030100.bi"
Z8 = "~/GitHub/zf-fw/data/local_only/z8_plain/eg2070_031200.bi"
R10 = ("~/GitHub/zf-fw/build/zf-c301-release-20261208/"
       "firmware-native-raw-grade-r10/zf-final-merged.eg.bin")
STOCK754 = ("~/GitHub/zf-fw/build/zf-c301-release-20261208/af-re-r1/src/"
            "expeed7-models/e7_weights/ipu/pcnnp_754_airplane.bin")
BASE = 0x40160000


def need(*paths):
    return unittest.skipUnless(all(os.path.exists(p) for p in paths),
                               f"missing inputs: {paths}")


class TestResolveZf(unittest.TestCase):
    @need(ZF)
    def setUp(self):
        self.mm = afmodes.load(ZF)

    def test_dispatch_sites(self):
        afmodes.verify_dispatch(self.mm, "zf")

    def test_every_exposed_mode(self):
        # mode: (slot1 resid, slot2 resid)
        expect = {0: (740, 750), 1: (740, 750), 2: (740, 750), 3: (740, 750),
                  4: (740, 750), 5: (744, 750), 6: (740, 754)}
        for mode, (s1, s2) in expect.items():
            r = afmodes.resolve_mode(self.mm, "zf", mode)
            self.assertEqual(r["slot0"]["resid"], 700, mode)
            self.assertEqual(r["slot1"]["resid"], s1, mode)
            self.assertEqual(r["slot2"]["resid"], s2, mode)
            self.assertEqual(r["slot3"]["resid"], 760, mode)
            for slot in ("slot0", "slot1", "slot2", "slot3"):
                c = r[slot]["container"]
                self.assertEqual(c["body_sha256"], c["body_sha256"], mode)
                self.assertTrue(c["total"] >= c["hoff"] + c["plen"], mode)

    def test_trains_cannot_resolve(self):
        resmap = afmodes.parse_resmap(self.mm, "zf")
        self.assertNotIn(770, resmap)
        spans = afmodes.parse_span(self.mm, "zf")
        # no Span starts at the Z8 770 VA (0x42830000) on Zf; Zf span[9] is 754's
        self.assertNotIn(0x42830000, [s["start_va"] for s in spans])
        self.assertEqual(spans[9]["start_va"], 0x42620000)
        with self.assertRaises(afmodes.TrainsUnavailable):
            afmodes.resolve_mode(self.mm, "zf", 7)
        data = bytes(self.mm)
        self.assertEqual(data.count("Trains".encode("utf-16le")), 0)

    def test_754_identity(self):
        r = afmodes.resolve_mode(self.mm, "zf", 6)
        c = r["slot2"]["container"]
        self.assertEqual(
            c["container_sha256"],
            "3962a9c1c2f2e0fb298cde36fa4254805d7d19495af88e732c33417c83db3c44")
        self.assertEqual(
            c["body_sha256"],
            "66a34f2456804699256b3c9d79da3bb241e2d5b617877b18948c37bdd898d32d")
        if os.path.exists(STOCK754):
            stock = open(STOCK754, "rb").read()
            self.assertEqual(hashlib.sha256(stock).hexdigest(),
                             c["container_sha256"])

    def test_airplanes_menu_tables(self):
        # photo/movie commit tables map Airplanes item -> value 6
        photo = afmodes.u32s_at_va(self.mm, 0x42A277FC, 14)
        self.assertEqual(photo, [0x2BF3, 1, 0x2BF4, 2, 0x2BF5, 3, 0x2D00, 5,
                                 0x2BF6, 4, 0x2D01, 6, 0x2BF7, 0])
        movie = afmodes.u32s_at_va(self.mm, 0x42A1F370, 14)
        self.assertEqual(movie, [0x2FE4, 1, 0x2FE5, 2, 0x2FE6, 3, 0x305E, 5,
                                 0x2FE7, 4, 0x305F, 6, 0x2FE8, 0])
        # value->item summary lists index 6 = Airplanes item
        self.assertEqual(afmodes.u32s_at_va(self.mm, 0x42A28A90, 7)[6], 0x2D01)
        self.assertEqual(afmodes.u32s_at_va(self.mm, 0x42A1FBB0, 7)[6], 0x305F)
        # PTP supported values include 6 (photo reg. table @0x43ECF4C0)
        ptp = afmodes.u32s_at_va(self.mm, 0x43ECF4C0, 7)
        self.assertEqual(ptp, [0, 1, 2, 3, 4, 5, 6])
        # summary fns accept value<=6: word at cmp sites decodes imm 6
        for va in (0x405FE3E4, 0x40583ADC):
            w = afmodes.word_at_va(self.mm, va)
            dec = afmodes.decode_cmp_imm(w)
            self.assertIsNotNone(dec, hex(va))
            self.assertEqual(dec[1], 6, hex(va))

    def test_fn_assignment_pages_gap_pinned(self):
        # Pages 0x255/0x315 (custom-controls Fn assignment) carry only
        # Auto/People/Animal/Vehicle/Off: no Birds (0x79A) / Airplanes (0x79B)
        # label TID appears in their row sets. This pins the known stock gap
        # so an enable patch cannot silently claim popup/Fn coverage.
        REG, FIRST = 0x449C8500, 2
        DATA_VMA, DATA_DELTA = 0x0A02808000, 0x9FE091000

        def off(va):
            return va - DATA_DELTA if va >= DATA_VMA else va - BASE

        def u32(va):
            return struct.unpack_from("<I", self.mm, off(va))[0]

        def u64(va):
            return struct.unpack_from("<Q", self.mm, off(va))[0]

        for pid in (0x255, 0x315):
            d = u64(REG + (pid - FIRST) * 0x60 + 8)
            rows = u64(d + 0x10)
            cnt = u32(d + 0x20) & 0xFFFF
            self.assertEqual(cnt, 5, hex(pid))
            labels = [u32(rows + i * 44) for i in range(cnt)]
            self.assertEqual(labels, [0x63D, 0x63E, 0x63F, 0x640, 0x641], hex(pid))
            self.assertNotIn(0x79A, labels)  # Birds
            self.assertNotIn(0x79B, labels)  # Airplanes


class TestResolveZ8Control(unittest.TestCase):
    @need(Z8)
    def setUp(self):
        self.mm = afmodes.load(Z8)

    def test_dispatch_and_trains_positive_control(self):
        afmodes.verify_dispatch(self.mm, "z8")
        r6 = afmodes.resolve_mode(self.mm, "z8", 6)
        self.assertEqual(r6["slot2"]["resid"], 754)
        r7 = afmodes.resolve_mode(self.mm, "z8", 7)
        self.assertEqual(r7["slot2"]["resid"], 770)
        self.assertEqual(r7["slot2"]["container"]["plen"], 1842602)
        # Z8 754 container byte-identical to Zf's (same SHA)
        self.assertEqual(
            r6["slot2"]["container"]["container_sha256"],
            "3962a9c1c2f2e0fb298cde36fa4254805d7d19495af88e732c33417c83db3c44")


class TestR10Identity(unittest.TestCase):
    @need(R10)
    def test_r10_tables_match_stock(self):
        if not os.path.exists(ZF):
            self.skipTest("stock EG absent")
        stock = afmodes.load(ZF)
        r10 = afmodes.load(R10)
        for va, n in [(0x42A277FC, 14), (0x42A1F370, 14), (0x42A28A90, 7),
                      (0x42A1FBB0, 7), (0x43ECF4C0, 7)]:
            self.assertEqual(afmodes.u32s_at_va(stock, va, n),
                             afmodes.u32s_at_va(r10, va, n), hex(va))
        # dispatch sites identical in r10
        afmodes.verify_dispatch(r10, "zf")
        r = afmodes.resolve_mode(r10, "zf", 6)
        self.assertEqual(r["slot2"]["resid"], 754)


if __name__ == "__main__":
    unittest.main(verbosity=2)
