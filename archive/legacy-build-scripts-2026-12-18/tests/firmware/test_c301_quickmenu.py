"""Preimage + spec tests for c301_quickmenu (no EG is written)."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.firmware.c301_quickmenu import preimage as P  # noqa: E402
from tools.firmware.c301_quickmenu import spec  # noqa: E402

STOCK = Path("~/GitHub/zf-fw/firmware/qemu-inputs/eg2110_030100.bi")
E4C9 = Path("~/GitHub/zf-fw/projects/firmware-builds/"
            "zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin")
IMG55 = Path("~/GitHub/zf-fw/build/zf-c301-release-20261208/"
             "stock-cli-video-r1/package/candidate.eg.bin")


def load(p: Path):
    return P.Image(p.read_bytes(), str(p)) if p.exists() else None


class StockPreimageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.img = load(STOCK)
        if cls.img is None:
            raise unittest.SkipTest("stock EG not present")

    def test_all_checked_sites_match(self):
        bad = [f for f in P.check(self.img) if not f["ok"]]
        self.assertEqual(bad, [], str(bad))

    def test_role_table_entries(self):
        for row, item, code, label, icon in (P.ROLE_AREA_ROW, P.ROLE_RELEASE_ROW,
                                             P.ROLE_MYMENU_ROW):
            got = struct.unpack_from("<4I", self.img.raw(P.ROLE_TABLE + row * 16, 16))
            self.assertEqual(got, (item, code, label, icon))

    def test_no_page_6c7(self):
        with self.assertRaises(P.PreimageError):
            self.img.page_descriptor(0x6C7)


class ReleaseBasesTests(unittest.TestCase):
    """The release bases must keep the stock popup sites (video lane does
    not own them); frame-size cycler sites are owned elsewhere and are
    deliberately not asserted here."""

    def _check_relevant(self, path):
        img = load(path)
        if img is None:
            self.skipTest(f"{path} not present")
        by_name = {f["site"]: f["ok"] for f in P.check(img)}
        relevant = [k for k in by_name if k.startswith(("role-", "bank-",
                                                        "rel-", "area-"))]
        self.assertTrue(all(by_name[k] for k in relevant),
                        {k: v for k, v in by_name.items() if not v})

    def test_e4c9(self):
        self._check_relevant(E4C9)

    def test_55ad(self):
        self._check_relevant(IMG55)


class SpecTests(unittest.TestCase):
    def test_plan_shape(self):
        plan = spec.build_plan(0x408E3000)
        self.assertEqual(plan["tables"]["icons9"], "0x408e3000")
        self.assertTrue(plan["blocked_by"])
        kinds = [p["kind"] for p in plan["patches"]]
        self.assertIn("cave-icons9", kinds)
        self.assertIn("code", kinds)

    def test_icons9_order(self):
        # C20/C25 inserted before C30; stock order otherwise preserved.
        self.assertEqual(spec.ICONS9[5:8], [spec.C20_ICON, spec.C25_ICON, 0x0A52])
        self.assertEqual(spec.TEXTS9[5:8], [spec.C20_TID, spec.C25_TID, 0x0656])

    def test_count_word_encoding(self):
        self.assertEqual(spec._mov_w1_imm(7), P.WORD_MOV_W1_7)
        self.assertEqual(spec._cmp_w_imm(20, 6), P.WORD_CMP_W20_6)
        self.assertEqual(spec._cmp_w_imm(0, 6), P.WORD_CMP_W0_6)

    def test_resolver9_mapping(self):
        # submode -> popup idx: C30(3)->7, C20(7)->5, C25(8)->6, C15(6)->4
        self.assertEqual(spec.RESOLVER9, [1, 2, 3, 7, 0, 0, 4, 5, 6])
        self.assertEqual(spec.RESOLVER9[3], 7)
        self.assertEqual(spec.RESOLVER9[7], 5)
        self.assertEqual(spec.RESOLVER9[8], 6)

    def test_jump9_placeholders(self):
        self.assertEqual(len(spec.JUMP9_STOCK), 9)
        self.assertIsNone(spec.JUMP9_STOCK[5])   # C20 cave stub owed
        self.assertIsNone(spec.JUMP9_STOCK[6])   # C25 cave stub owed
        self.assertEqual(spec.JUMP9_STOCK[7], 0x404EDB70)  # stock C30 handler
        self.assertEqual(spec.JUMP9_STOCK[8], 0x404EDC0C)  # stock ST handler

    def test_commit_bound_sites(self):
        plan = spec.build_plan(0x408E3000)
        kinds = [p["kind"] for p in plan["patches"]]
        self.assertIn("cave-resolver9", kinds)
        self.assertIn("commit-bound", kinds)
        for item in ("0x404edc30", "0x404eda64", "0x404ed998"):
            self.assertIn(item, [p["va"] for p in plan["patches"]])


class ReleaseTraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.img = load(STOCK)
        if cls.img is None:
            raise unittest.SkipTest("stock EG not present")

    def test_resolver_and_commit_preimages(self):
        bad = [f for f in P.check(self.img)
               if not f["ok"] and f["site"].startswith(
                   ("rel-resolver", "rel-jump", "rel-commit",
                    "rel-lookup-count"))]
        self.assertEqual(bad, [], str(bad))

    def test_resolver_inverts_commit(self):
        # For every popup idx, resolver(commit_triple) == idx (stock 7).
        triples = {0: (0, 0, 0), 1: (1, 0, 0), 2: (1, 1, 0), 3: (1, 2, 0),
                   4: (1, 6, 0), 5: (1, 3, 0), 6: (4, 0, 1)}  # (0203,0205,0204)
        def resolver(w0204, w0203, w0205):
            if w0204 == 1:
                return 6
            if w0204 != 0 or w0203 != 1 or w0205 >= 7:
                return 0
            return P.REL_RESOLVER_STOCK[w0205]
        for idx, (a, b, c) in triples.items():
            # handler sets (0203=a, 0205=b, 0204=c); resolver order is
            # (0204, 0203, 0205) = (c, a, b)
            self.assertEqual(resolver(c, a, b), idx)


class AfFnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.img = load(STOCK)
        if cls.img is None:
            raise unittest.SkipTest("stock EG not present")

    def test_af_fn_preimages(self):
        bad = [f for f in P.check(self.img)
               if not f["ok"] and f["site"].startswith("af-")]
        self.assertEqual(bad, [], str(bad))

    def test_af_plan_tables(self):
        plan = spec.build_af_plan(0x408E3000)
        self.assertEqual(plan["commit_table7"], [2, 3, 5, 4, 6, 0])
        self.assertEqual(plan["summary_table7"], [6, 0, 1, 2, 4, 3, 5])
        self.assertEqual(len(plan["pages"]), 2)
        self.assertTrue(plan["blocked_by"])
        # handler index = row-1; rows are Auto,People,Animal,Birds,Vehicle,
        # Airplanes,Off; commit values must be subject modes per row.
        rows = ["Auto", "People", "Animal", "Birds", "Vehicle",
                "Airplanes", "Off"]
        values = [1] + plan["commit_table7"]  # row0 fallback = 1 (Auto)
        self.assertEqual(dict(zip(rows, values)),
                         {"Auto": 1, "People": 2, "Animal": 3, "Birds": 5,
                          "Vehicle": 4, "Airplanes": 6, "Off": 0})
        # summary value->row must invert commit
        for row_idx, _name in enumerate(rows):
            v = values[row_idx]
            self.assertEqual(plan["summary_table7"][v], row_idx)

    def test_af_contiguous_items_in_use(self):
        # Contiguous next IDs are occupied in the descriptor region of the
        # r10 base; allocation must scan, not assume.
        img55 = load(IMG55)
        if img55 is None:
            self.skipTest("55ad base not present")
        used = set()
        base = 0x40160000
        for off in range(0x43800000 - base, 0x43C00000 - base, 4):
            used.add(struct.unpack_from("<I", img55.data, off)[0])
        for item in (0x3396, 0x3397, 0x395E, 0x395F):
            self.assertIn(item, used)


class BuilderTests(unittest.TestCase):
    """build.py on the 55ad base: semantics + fail-closed behaviour."""

    @classmethod
    def setUpClass(cls):
        from tools.firmware.c301_quickmenu import build as B
        cls.B = B
        if not IMG55.exists():
            raise unittest.SkipTest("55ad base not present")
        cls.base = IMG55.read_bytes()
        cls.result, cls.meta = B.build(cls.base)

    def test_candidate_hash_and_crc(self):
        import hashlib
        self.assertEqual(hashlib.sha256(self.result).hexdigest(),
                         self.meta["eg"]["sha256"])
        import binascii
        self.assertEqual(binascii.crc_hqx(self.result, 0), 0)

    def test_deterministic(self):
        again, _ = self.B.build(self.base)
        self.assertEqual(again, self.result)

    def test_double_apply_fails_closed(self):
        with self.assertRaises(self.B.BuildError):
            self.B.build(self.result)

    def test_resolver_and_jump(self):
        img = P.Image(self.result, "cand")
        res_va = int(self.meta["layout"]["resolver9"], 16)
        self.assertEqual([img.u32(res_va + 4 * i) for i in range(9)],
                         spec.RESOLVER9)
        jump_va = int(self.meta["layout"]["jump9"], 16)
        jump = [img.u64(jump_va + 8 * i) for i in range(9)]
        self.assertEqual(jump[0], 0x404EDB80)
        self.assertEqual(jump[7], 0x404EDB70)   # C30 stock handler
        self.assertEqual(jump[8], 0x404EDC0C)   # ST stock handler
        stub5 = [img.u32(jump[5] + 4 * i) for i in range(4)]
        stub6 = [img.u32(jump[6] + 4 * i) for i in range(4)]
        # stubs: mov w9,wzr; mov w8,#1; mov w10,#7/#8; b common
        self.assertEqual((stub5[2] >> 5) & 0xFFFF, 7)
        self.assertEqual((stub6[2] >> 5) & 0xFFFF, 8)
        self.assertEqual(stub5[0], stub6[0])
        self.assertEqual(stub5[1], stub6[1])

    def test_af_pages(self):
        img = P.Image(self.result, "cand")
        rows = img.u64(0x0A028BE6D0 + 0x10)
        self.assertEqual(img.u32(0x0A028BE6D0 + 0x20) & 0xFFFF, 7)
        labels = [img.u32(rows + i * 44) for i in range(7)]
        self.assertEqual(labels, [0x63D, 0x63E, 0x63F, 0x79A, 0x640, 0x79B, 0x641])
        items = [img.u32(rows + i * 44 + 0x18) for i in range(7)]
        self.assertEqual(items[3], int(self.meta["af_items"]["photo"][0], 16))
        self.assertEqual(items[5], int(self.meta["af_items"]["photo"][1], 16))
        # handler/summary bounds patched
        self.assertEqual(img.u32(P.AF_FN_HANDLER_CMP3), spec._cmp_w_imm(9, 5))
        self.assertEqual(img.u32(P.AF_FN_SUMMARY_CMP4), spec._cmp_w_imm(0, 6))

    def test_qa_screens_9box(self):
        img = P.Image(self.result, "cand")
        for va, want in zip(P.QA_SCREEN_SITES, P.QA_SCREEN_9BOX):
            self.assertEqual(img.u32(va), want)
        # screen definitions themselves untouched (still stock counts)
        bad = [f for f in P.check(P.Image(self.base, "base"))
               if not f["ok"] and f["site"].startswith("qa-screen-0x")]
        self.assertEqual(bad, [], str(bad))

    def test_cave_window_and_copy_end(self):
        # Cave relocated above the composite H/H+ window; copy-end
        # extended to the cave end (both movz and movk words patched).
        self.assertEqual(self.B.CAVE_VA, 0x408EE000)
        self.assertEqual(self.B.COPY_END_VA, 0x408F0000)
        for name, lo, hi in (("burst", 0x408D8000, 0x408E04E4),
                             ("stills", 0x408E4000, 0x408E9000),
                             ("battery", 0x408E9000, 0x408EC000),
                             ("hh", 0x408EC000, 0x408EE000)):
            self.assertFalse(self.B.CAVE_VA < hi
                             and lo < self.B.CAVE_VA + self.B.CAVE_BYTES,
                             f"cave overlaps {name}")
        img = P.Image(self.result, "cand")
        self.assertEqual(img.u32(self.B.COPY_END_SITE),
                         self.B._movz_x(8, 0x0000))
        self.assertEqual(img.u32(self.B.COPY_END_SITE + 4),
                         self.B._movk_x(8, 0x408F, 1))
        ids = {r["id"] for r in self.meta["patches"]}
        self.assertIn("copy-end-lo", ids)
        self.assertIn("copy-end-hi", ids)

    def test_diff_contained(self):
        owned = []
        for r in self.meta["patches"]:
            va = int(r["va"], 16)
            o = P.file_offset(va)
            owned.append((o, o + r["bytes"]))
        outs = [i for i in range(len(self.base) - 2)
                if self.base[i] != self.result[i]
                and not any(a <= i < b for a, b in owned)]
        self.assertEqual(outs, [])


class ReachabilityTests(unittest.TestCase):
    """Release-surface reachability chains (stock bytes; composite verified
    in REPORT.md §8 — same rows/params, relocated rows only)."""

    @classmethod
    def setUpClass(cls):
        cls.img = load(STOCK)
        if cls.img is None:
            raise unittest.SkipTest("stock EG not present")

    def _child_params(self):
        """(page, row, item) -> evtab param at +0xB8 (child page = param+1)."""
        out = {}
        for base in (0x449C8500, 0x449D2400):
            for idx in range(0x400):
                rec = base + idx * 0x60
                try:
                    tag = self.img.u64(rec + 0x18) >> 16
                    desc = self.img.u64(rec + 0x08)
                    if not desc:
                        continue
                    rows = self.img.u64(desc + 0x10)
                    ev = self.img.u64(desc + 0x18)
                    cnt = self.img.u32(desc + 0x20) & 0xFFFF
                except Exception:
                    continue
                if cnt == 0 or cnt > 400:
                    continue
                for i in range(cnt):
                    et = self.img.u64(ev + 8 * i)
                    if et:
                        out[(tag, i, self.img.u32(rows + i * 44 + 0x18))] = \
                            self.img.u64(et + 0xB8)
        return out

    def test_photo_menu_release_row_chain(self):
        params = self._child_params()
        # Photo menu (0x1B) Release row item 0x2C9E -> param 0x85 -> page 0x86
        vals = [v for (pg, _i, item), v in params.items()
                if pg == 0x1B and item == 0x2C9E]
        self.assertEqual(vals, [0x85])
        # Subject parent row -> 0x8A (+1 = 0x8B subject page, control case)
        vals = [v for (pg, _i, item), v in params.items()
                if pg == 0x1B and item == 0x2BF8]
        self.assertEqual(vals, [0x8A])

    def test_quick_page_parent(self):
        params = self._child_params()
        # Custom Settings page 0x184 row30 item 0x32C2 -> param 0x1AF -> 0x1B0
        vals = [v for (pg, row, item), v in params.items()
                if pg == 0x184 and item == 0x32C2]
        self.assertEqual(vals, [0x1AF])
        # d3 parent row31 item 0x3516 -> param 0x1B0 -> page 0x1B1 (control)
        vals = [v for (pg, row, item), v in params.items()
                if pg == 0x184 and item == 0x3516]
        self.assertEqual(vals, [0x1B0])

    def test_imenu_catalog_release_tile(self):
        img = self.img
        d = img.page_descriptor(0x1D5)
        rows = img.u64(d + 0x10)
        items = [img.u32(rows + i * 44 + 0x18) for i in range(54)]
        self.assertIn(0x314E, items)  # Release mode tile, catalog idx 40


if __name__ == "__main__":
    unittest.main()
