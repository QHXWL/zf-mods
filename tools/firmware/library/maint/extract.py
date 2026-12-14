#!/usr/bin/env python3
"""Maintainer tool: regenerate features/*.json from a reference image and the development history.

Every byte in which the reference differs from stock is given to exactly ONE feature (its last writer in
the history), so the library writes each byte once and no file depends on another's output.  Runs found
in stock are stored as "copy from the user's firmware", never as bytes.

usage: extract.py --zf-fw <tree> --reference <merge8 EG> [--out <library dir>]
needs numpy.  The history is only read here; build.py never touches it.
"""
import argparse, hashlib, json, re, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import zflib

MERGE8 = HERE.parents[1] / "merge8"

# feature id -> (title, summary, group-name patterns); first match wins, order = file order
FEATURES = [
    ("00-platform", "Fenestra v2 core",
     "Module loader, link81 corrections, startup retry, and .01/.00 version alternation.",
     [r"^platform$", r"hw3-00-platform"]),
    ("01-language", "All menu languages", "Settings accept any language; full language page.", [r"^language$", r"hw3-01-language"]),
    ("10-video-core", "Open gate and ProRes video core", "Merged open gate and ProRes video lineage.", [r"^video$", r"hw3-10-video-core"]),
    ("11-nraw", "N-RAW 6K and 4K", "N-RAW sizes, donor tables and their rows.", [r"^nraw$", r"E4", r"N-?RAW6K", r"hw3-11-nraw"]),
    ("12-open-gate", "Open gate rows, preview, playback and badges", "3:2 rows for every file type.",
     [r"^OG", r"-OG", r"J-OG", r"E1-H265", r"E2-PRORES", r"Q-OG", r"^E1$", r"^E2$", r"^J$", r"HISTPIN", r"G09", r"OGBADGE", r"OGFX",
      r"hw3-12-open-gate"]),
    ("13-prores", "ProRes grades and RAW stop", "ProRes 422 HQ / RAW paths.", [r"prores", r"PRORES", r"hw3-13-prores"]),
    ("14-video-quality", "Video quality and H.265 bitrate", "Quality menus and tiers per file type.",
     [r"^starfix$", r"^K($|-)", r"QUALITY", r"H265-BITRATE", r"^N$", r"OKQUAL", r"HBRPAGE", r"SEMI", r"FTYPE",
      r"FTSCROLL", r"hw3-14-video-quality"]),
    ("15-log", "Log3G10 and S-Log3", "Log types, tone modes, view assist and clip metadata.",
     [r"LOG", r"^log", r"tone", r"NLOG", r"RECSTAMP", r"R3D", r"^L$", r"^M$", r"hw3-15-log"]),
    ("16-image-area", "Image areas, crops and DX", "APS-H, 4:3, 2.39:1, 65:24, Auto DX crop.",
     [r"stills", r"CROP", r"DXTOGGLE", r"AREA", r"APSH", r"I-CROP", r"^I$", r"hw3-16-image-area"]),
    ("17-burst", "Burst speeds and release modes", "C15/C20/C25/C30, CH speed list, RSF, release icons.",
     [r"burst", r"BURST", r"^G($|-)", r"REL", r"release", r"SPEED", r"RSF", r"OKCOMMIT", r"MYMENU-SPEEDS", r"hw3-17-burst"]),
    ("18-hplus-fps", "H+ fps and RAW depth", "H+ fps rows/icons/pacing and 12-bit H+/C15+ RAW depth.",
     [r"hh-depth", r"^HH", r"H-BURST-DEPTH", r"^H$", r"hw3-18-hplus-fps"]),
    ("19-pixel-shift", "Pixel shift merge", "In-camera merge of pixel shift sets.", [r"E6", r"PIXEL", r"^PS", r"hw3-19-pixel-shift"]),
    ("21-desqueeze", "Anamorphic desqueeze", "Desqueeze ratios and aspect tag.", [r"DESQ", r"hw3-21-desqueeze"]),
    ("22-battery", "Battery display",
     "Native battery percentage HUD reactivated (APPLV tick ported from zf-battery module).",
     [r"battery", r"BATT", r"^P($|-)", r"hw3-22-battery"]),
    ("30-menus", "Menus, My Menu, text and icons", "Added rows and pages, labels, icon handler.",
     [r"MENU", r"^MM", r"TEXT", r"^TXT", r"ICON", r"UIART", r"LABELS", r"popup", r"POPUP", r"^C$", r"^P09$", r"^P17$",
      r"hw3-30-menus"]),
    ("31-settings", "Settings storage and reset", "Saving, reset-all and latching of added settings.",
     [r"PERSIST", r"SAVE", r"COLDRESEED", r"FLUSH", r"hw3-31-settings"]),
    # B-HWFIX3/4 features (20-dual-slot, 24-black-level, and 25-video-orientation removed completely):
    ("23-log-nr", "High ISO NR in Log", "Off/Low/Normal/High NR in N-Log, S-Log3, Log3G10 (G12 tables+hooks).",
     [r"hw3-23-log-nr"]),
    ("26-shutter-sound", "Shutter sound from card", "WAV from SD via AudioApplicationService + Camera sounds menu.",
     [r"hw3-26-shutter-sound"]),
    ("27-sub1s-interval", "Interval timer below 1s", "0.1-0.9s interval UI + ms scheduler hooks.",
     [r"hw3-27-sub1s-interval"]),
    ("28-localization", "Trilingual + 29-language mod texts", "EN/zh-CN/zh-TW dispatcher at 0x40338EE8 + Z8 RSF donor strings.",
     [r"hw3-28-localization"]),
    ("29-focal-length", "Focal length display",
     "Setup menu ON/OFF toggle (default ON) for live focal length in Live View across all reporting lenses.",
     [r"hw3-29-focal-length"]),
    ("32-runtime", "Shared runtime fixes", "Deadlines, fault guards, read-only fixes, debug transport.",
     [r".*"]),
]

FEATURE_INDEX = {f[0]: k for k, f in enumerate(FEATURES)}


def map_patch_to_feature(patch):
    """B-HWFIX3/4 patch -> feature id (None for version, '__unmapped__' for an unknown/discarded group)."""
    group = patch.get("group", "")
    why = patch.get("why", "") or ""
    w = why.lower()
    va_s = str(patch.get("va", "")).lower()
    if group == "version":
        return None
    if group in FEATURE_INDEX:
        return group
    if group == "00-platform":
        return "00-platform"
    if group == "31-settings":
        return "31-settings"
    if group == "lane1_zfcore":
        # HW5-A Open Gate core module (zfcore synthesis): N-RAW 6K pieces stay
        # with 11-nraw, the ProRes ring with 13-prores, everything else is the
        # shared Open Gate pipeline (12-open-gate).
        if any(t in w for t in ("nraw", "n6k", "bayer", "jt3_og", "e54slot", "e53s", "e53f", "afe")):
            return "11-nraw"
        if any(t in w for t in ("prores", "ring")):
            return "13-prores"
        return "12-open-gate"
    if group == "lane2":
        return "16-image-area"
    if group == "lane4":
        return "22-battery"
    if group == "lane7":
        if any(t in w for t in ("62b", "10f", "bitrate", "video quality")) or "91e478" in va_s or "8c38" in va_s:
            return "14-video-quality"
        return "28-localization"
    if group == "lane8":
        if any(t in w for t in ("version", "admission", "strcmp")) or "40fe9224" in va_s or "40fe9324" in va_s:
            return "00-platform"
        if any(t in w for t in ("focal", "0x41042a24", "0x408f5000", "0x4044342c")) \
                or any(v in va_s for v in ("41042a24", "408f5000", "4044342c")):
            return "29-focal-length"
        return "29-focal-length"
    if group == "lane1":
        if any(t in why for t in ("ICON", "DISP", "popup", "ft7 clamp", "clamp67")) or "icon" in w or "imenu" in w or "i-menu" in w or "quick menu" in w or "t2d" in w:
            return "30-menus"
        if any(t in w for t in ("nraw", "n-raw", "n6k", "e54slot", "jt3_og", "bayer")):
            return "11-nraw"
        if any(t in w for t in ("prores raw og", "prores.ring", "prores ring", "size_code", "praw")):
            return "13-prores"
        if any(t in w for t in ("dx32", "mode_tab", "mode-tab", "desc3074", "carrier", "jt5", "hw196", "dx2", "dx mode")):
            return "12-open-gate"
        return "12-open-gate"
    if group == "lane3":
        if "purge dead battery-hud" in w:
            return "22-battery"
        if "purge dead h/h+" in w:
            return "18-hplus-fps"
        if any(t in w for t in ("pixelshift", "pixel", "pt61f", "pt3ff")) or why.startswith("PS "):
            return "19-pixel-shift"
        if any(t in w for t in ("h+fps", "h+ fps", "h+ pacing", "pacing", "735b", "735c", "734f", "deflicker", "flicker", "rawadbits", "4019c")):
            return "18-hplus-fps"
        if "d01" in w:
            return "30-menus"
        if "rsf" in w or re.search(r"\bd0[2-9]\b", w) or "d11" in w:
            return "17-burst"
        if any(t in w for t in ("mymenu", "cat", "d6fc", "tombstone")):
            return "30-menus"
        if any(t in w for t in ("c15", "c20", "c25", "c30", "burst", "hlg", "33b1", "speed", "raw recording", "image quality", "image size")):
            return "17-burst"
        if "q0" in w or "simd" in w:
            return "32-runtime"
        return "30-menus"
    if group == "lane6":
        if any(t in w for t in ("g12", "tdnr", "nr_", "4296c")) or "4296c" in va_s:
            return "23-log-nr"
        if any(t in w for t in ("shutter", "snd", "wav", "pid2d1", "pt0x629", "pt0x62a", "0x629", "0x62a", "2d1", "fcbd", "fcb8", "40f64620")):
            return "26-shutter-sound"
        if any(t in w for t in ("black level", "pkt", "spi", "pt633", "0x633", "32c2", "blinit", "blset")):
            return "__unmapped__"
        if ("orientation" in w or "pid100 rows reloc" in w or "pid100 events reloc" in w
                or "pid100 desc" in w or "3738" in w):
            return "__unmapped__"
        if any(t in w for t in ("shutter", "snd", "wav", "pid2d1", "pt0x629", "pt0x62a", "0x629", "0x62a", "2d1")):
            return "26-shutter-sound"
        if any(t in w for t in ("interval", "iv_late", "iv_ready", "iv_next")):
            return "27-sub1s-interval"
        if any(t in w for t in ("sar", "desqueeze", "desq", "21-a", "21-b", "21-c", "21-f")) or " dq" in w or "dq_" in w:
            return "21-desqueeze"
        if any(t in w for t in ("62b", "10f", "bitrate", "video quality", "h.265", "h265")) \
                or "91e478" in va_s or "8c38" in va_s:
            return "14-video-quality"
        if any(t in w for t in ("log3g10", "s-log3", "n-log", "7358", "7359", "735a", "tone", "subbadge", "log",
                                  "hud", "g9label", "g9 pb", "icon_a", "icon_b", "helper icon", "ft45", "udta accept",
                                  "icon bound", "icon_new", "40655594")):
            return "15-log"
        return "14-video-quality"
    return "__unmapped__"


def feature_of(group):
    for k, f in enumerate(FEATURES):
        if any(re.search(p, group) for p in f[3]):
            return k
    raise AssertionError(group)


def load(p):
    return np.frombuffer(Path(p).read_bytes(), np.uint8)


def patch_list(path):
    """[(offset, postimage)] from any of the patch list schemas used in the history."""
    j = json.loads(Path(path).read_text())
    rows = j.get("patches", j.get("ranges")) if isinstance(j, dict) else j
    out = []
    for p in rows or []:
        post = next((p[k] for k in ("post", "postimage", "new", "new_hex", "postimage_hex") if p.get(k)), None)
        va = p.get("va") or p.get("addr") or p.get("address")
        if not post or va is None or not re.fullmatch(r"(?:[0-9a-fA-F]{2})+", post):
            continue
        if isinstance(va, str):
            va = int(va.split()[0], 16)      # some lists annotate the address
        out.append((zflib.off(va), bytes.fromhex(post)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zf-fw", type=Path, required=True)
    ap.add_argument("--reference", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=HERE.parent)
    a = ap.parse_args()
    fw = a.zf_fw
    rel = fw / "build/zf-c301-release-20261208"
    S = load(fw / "firmware/qemu-inputs/eg2110_030100.bi")
    R = load(a.reference)
    assert len(S) == len(R) == zflib.EG_SIZE and hashlib.sha256(S).hexdigest() == zflib.STOCK_EG_SHA

    names = []
    owner = np.full(len(S), -1, np.int32)

    def gid(n):
        if n not in names:
            names.append(n)
        return names.index(n)

    # 1. Fenestra v2 base (platform + language)
    B = load(fw / "projects/firmware-builds/zf-fenestra-v2-20261207/out-final/zf-v2-lang-030102.eg.bin")
    owner[S != B] = gid("platform")
    for va, n in ((0x410ABF20, 8), (0x42A21A80, 8)):
        owner[zflib.off(va):zflib.off(va) + n] = gid("language")

    # 2. video lineage, split by its intermediate images
    N = load(rel / "direct-v2-nraw-r2/zf-nraw-z52.eg.bin")
    Lg = load(rel / "direct-v2-log-r2/zf-nraw-z52-log3g10.eg.bin")
    V = load(rel / "log-fix-r1/merged-v2c/zf-final-merged.eg.bin")
    changed = B != V
    owner[changed] = gid("video")
    owner[changed & (N != B) & (N == V)] = gid("nraw")
    owner[changed & (Lg != N) & (Lg == V)] = gid("log")

    # 3. composed stages, by the extents each one recorded
    for s in json.loads((rel / "compose-v2-r33/compose-v2.receipt.json").read_text())["stages"][1:]:
        for e in s.get("extents", []):
            o, n = e["offset"], e["bytes"]
            owner[o:o + n] = gid(s["id"])

    # 4. later stages: the delta says which bytes, the group patch lists say who
    lanes = rel / "merge8-lanes"
    c_lanes = json.loads((MERGE8 / "patches/merge8C-lanes.json").read_text())["ranges"]
    c_names = {r["lane"] for r in c_lanes}

    def manifest(p):
        return [(m["group"], rel / m["path"]) for m in json.loads((MERGE8 / "sources" / p).read_text())]

    merge7 = [("E4-6K-NRAW", "feature-impl-r1/E4-6K-NRAW-r4"), ("E3-DUAL-SLOT", "feature-impl-r1/E3-DUAL-SLOT-VIDEO-r4"),
              ("FLUSH-REMOVE", "audit-fixes-r1/FLUSH-REMOVE-r1")]
    plists = lambda d: sorted(p for p in d.rglob("*patches*.json") if "node_modules" not in p.parts)
    p_lists = [(re.sub(r"_.*", "", p.name), p) for p in sorted(rel.rglob("P[0-9][0-9]_patches.json"))]
    b_lanes = [(d.name[2:], p) for d in sorted(lanes.glob("B-*")) if d.name[2:] not in c_names for p in plists(d)]
    stages = [
        ("compose-v2-to-merge5", manifest("merge5/manifest5.json")),
        ("merge5-to-merge6-r3", manifest("merge6-r3/manifest6-r3.json")),
        ("merge6-r3-to-merge7", [(g, p) for g, d in merge7 for p in plists(rel / d)]),
        ("merge7-to-merge8-A", p_lists),
        ("merge8-A-to-merge8-B", p_lists + b_lanes),
        ("merge8-B-to-r2b", b_lanes),
    ]
    for stage, groups in stages:
        post = {}
        for r in json.loads((MERGE8 / f"patches/{stage}.json").read_text())["ranges"]:
            pre, new = bytes.fromhex(r["pre"]), bytes.fromhex(r["post"])
            for i, (x, y) in enumerate(zip(pre, new)):
                if x != y:
                    post[r["off"] + i] = y
        for o in post:
            owner[o] = gid("stage-" + stage)
        for group, path in groups:
            if not path.is_file():
                print("missing", path, file=sys.stderr)
                continue
            for o, data in patch_list(path):
                for i, y in enumerate(data):
                    if post.get(o + i) == y:
                        owner[o + i] = gid(group)
    for r in c_lanes:
        pre, new = bytes.fromhex(r["pre"]), bytes.fromhex(r["post"])
        for i, (x, y) in enumerate(zip(pre, new)):
            if x != y:
                owner[r["off"] + i] = gid(r["lane"])

    # 5. fixes made after the first camera test, each credited to the feature it repairs
    for p in json.loads((lanes / "B-HWFIX1-r1/patches.json").read_text())["patches"]:
        why = p["why"]
        group = ("OG-HWFIX" if why.startswith("open gate") else "E4-HWFIX" if why.startswith("metadata")
                 else "HWFIX-LOG" if "tone word" in why else "HWFIX-DXTOGGLE" if why.startswith("Auto DX")
                 else "HWFIX-MENU")
        o = zflib.off(int(p["va"], 16))
        owner[o:o + p["len"]] = gid(group)

    # 6. B-HWFIX3-r1 / B-HWFIX4-r1 (03.01.01 / 03.01.00): range-based ownership from patch logs, in log order
    #    (last-writer-wins matches the candidate build composition; pre/post hex in the log is
    #    truncated for large patches, so ranges only).  Synthetic hw3-<feature> group names must
    #    classify to exactly that feature via feature_of() - verified before use.
    # 6. B-HWFIX3-r1 / B-HWFIX4-r1 (each builds directly on B-HWFIX1-r1): range-based ownership
    #    from the reference build's own patches.json in log order (never mix superseded B-HWFIX3-r1
    #    patches into B-HWFIX4-r1, which would pollute reverted descriptors like DESC_100).
    ref_pj = a.reference.resolve().parent / "patches.json"
    hw_patch_files = [ref_pj] if ref_pj.is_file() else [lanes / "B-HWFIX3-r1/patches.json"]
    hw3_patches = []
    for pj_path in hw_patch_files:
        hw3_patches.extend(json.loads(pj_path.read_text())["patches"])
    hw3_counts, hw3_unmapped = {}, []
    for p in hw3_patches:
        fid = map_patch_to_feature(p)
        if fid is None:                      # version patches; build.py owns the version string
            continue
        if fid == "__unmapped__":
            hw3_unmapped.append(p)
            continue
        hw3_counts[fid] = hw3_counts.get(fid, 0) + 1
        va_hw3 = int(str(p["va"]).split()[0], 16) if isinstance(p["va"], str) else int(p["va"])
        o = zflib.off(va_hw3)
        owner[o:o + p["len"]] = gid(f"hw3-{fid}")
    for fid in sorted(hw3_counts):
        k = feature_of(f"hw3-{fid}")
        assert FEATURES[k][0] == fid, f"hw3-{fid} classifies as {FEATURES[k][0]}, expected {fid}"
    print(f"hw3 ownership: {sum(hw3_counts.values())} patches mapped, unmapped {len(hw3_unmapped)}; "
          + ", ".join(f"{fid} {n}" for fid, n in sorted(hw3_counts.items())))
    assert not hw3_unmapped, f"unmapped hw3 patches: {hw3_unmapped[:5]}"

    diff = S != R
    diff[-2:] = False                        # CRC trailer, sealed by build.py
    for at in zflib.VERSION_OFFSETS:         # the version is a build.py argument, not a feature
        diff[at:at + 12] = False
    orphan = int((diff & (owner < 0)).sum())
    owner[diff & (owner < 0)] = gid("unattributed")
    feat_of_gid = np.array([feature_of(n) for n in names])
    feat = np.where(diff, feat_of_gid[np.clip(owner, 0, None)], -1)
    for k, n in enumerate(names):
        if n.startswith("stage-"):
            print(f"  no group recorded: {n[6:]:28s} {int((diff & (owner == k)).sum())} bytes")

    copies = zflib.find_copies(S, R, diff)

    # Raw record extents per feature, then word-align .text records: pad lo down / hi up to a
    # 4-byte boundary only over bytes owned by the same feature or stock-equal (feat == -1), and
    # never over the previous record's padded extent, a version string or the CRC trailer (both
    # neighbours padding into one stock gap would otherwise overlap).  A record still split across
    # a word after that is blocked by a neighbouring feature's byte; those are counted and printed.
    def version_or_crc(p):
        return p >= len(S) - 2 or any(at <= p < at + 12 for at in zflib.VERSION_OFFSETS)

    raw_by_feat = {}
    for k in range(len(FEATURES)):
        pos_k = np.flatnonzero(feat == k)
        if not len(pos_k):
            continue
        lst, start = [], 0
        for i in range(1, len(pos_k) + 1):
            if i == len(pos_k) or pos_k[i] - pos_k[i - 1] > 8 or diff[pos_k[i - 1] + 1:pos_k[i]].any() \
                    or (pos_k[start] < zflib.DATA_OFFSET <= pos_k[i]):
                lst.append((int(pos_k[start]), int(pos_k[i - 1]) + 1))
                start = i
        raw_by_feat[k] = lst
    padded, split_word, prev_hi = {}, 0, 0
    for lo, hi, k, idx in sorted((lo, hi, k, i) for k, lst in raw_by_feat.items() for i, (lo, hi) in enumerate(lst)):
        plo, phi = lo, hi
        if lo < zflib.DATA_OFFSET:
            while plo > 0 and plo % 4 and plo - 1 >= prev_hi and not version_or_crc(plo - 1) \
                    and (feat[plo - 1] == k or feat[plo - 1] == -1):
                plo -= 1
            while phi < zflib.DATA_OFFSET and phi % 4 and not version_or_crc(phi) \
                    and (feat[phi] == k or feat[phi] == -1):
                phi += 1
            if plo % 4 or phi % 4:
                split_word += 1
        padded[(k, idx)] = (plo, phi)
        prev_hi = max(prev_hi, phi)
    print("split-word records (word alignment blocked by a neighbouring feature):", split_word)

    out = a.out / "features"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    index = []
    total = dict(copied=0, literal=0, zero=0)
    for k, (fid, title, summary, _) in enumerate(FEATURES):
        pos = np.flatnonzero(feat == k)
        if not len(pos):
            continue
        records = []
        for idx in range(len(raw_by_feat[k])):
            lo, hi = padded[(k, idx)]
            ops, stats = zflib.encode(S, R, lo, hi, copies)
            for key in total:
                total[key] += stats[key]
            records.append([hex(zflib.va(lo)), hi - lo, hashlib.sha256(S[lo:hi]).hexdigest()[:16], ops])
        groups = sorted({names[g] for g in np.unique(owner[pos])})
        doc = dict(id=fid, title=title, summary=summary, history_groups=groups, records=records)
        path = out / f"{fid}.json"
        path.write_text('{\n' + ",\n".join(f' {json.dumps(key)}: {json.dumps(doc[key])}'
                                           for key in ("id", "title", "summary", "history_groups"))
                        + ',\n "records": [\n  ' + ",\n  ".join(json.dumps(r, separators=(",", ":")) for r in records)
                        + "\n ]\n}\n")
        index.append(dict(id=fid, title=title, records=len(records), bytes=len(pos),
                          sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        print(f"{fid:20s} records {len(records):5d} bytes {len(pos):7d}  from {len(groups)} groups")
    ref_version = bytes(R[zflib.VERSION_OFFSETS[0]:zflib.VERSION_OFFSETS[0] + 12]).decode()
    assert ref_version.startswith("Ver."), ref_version
    ref_version = ref_version[4:]
    assert all(bytes(R[at:at + 12]).decode() == "Ver." + ref_version for at in zflib.VERSION_OFFSETS)
    (a.out / "library.json").write_text(json.dumps(dict(
        schema="zf-mod-library/v1", stock_eg_sha256=zflib.STOCK_EG_SHA,
        reference_sha256=hashlib.sha256(R).hexdigest(), reference_version=ref_version, features=index), indent=1) + "\n")
    print("copied from stock", total["copied"], "literal", total["literal"], "zero", total["zero"],
          "| unattributed", orphan)


if __name__ == "__main__":
    main()
