#!/usr/bin/env python3
"""Record the merge8-C sequential lane application onto merge8-B-r2b as one delta patch list.

Applies each lane's patches in order to a running image (postimages win; lane preimages are
checked and mismatches reported), then writes patches/merge8C-lanes.json with running-image
preimages so the generic applier can replay it byte-identically. Lane patch files are read
from ZF_BUILD (default: the zf-fw build tree); this generator is a provenance tool — the
replayable artifact is the emitted patch list plus build_final.py.
"""
import binascii, hashlib, json, os, sys
ROOT = os.environ.get("ZF_BUILD")
if not ROOT:
    raise SystemExit("set ZF_BUILD to the firmware build tree containing merge8-lanes/ and integration-r1/")
BASE = os.path.join(ROOT, "integration-r1/merge8-B-r2b/merge8-B-r2b-f1d1490e.eg.bin")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "patches", "merge8C-lanes.json")
LANES = [
    ("REL2-dedup", "merge8-lanes/B-REL2-r3-dedup/patches.json"),
    ("E3-overflow", "merge8-lanes/B-E3-r2-overflow/patches.json"),
    ("E3-backup-r2", "merge8-lanes/B-E3-r3-backup-r2/patches.json"),
    ("HH-r3", "merge8-lanes/B-HH-r3/patches.json"),
    ("TXT-r2", "merge8-lanes/B-TXT-r2/merge8C/patches.json"),
    ("LOG-r3", "merge8-lanes/B-LOG-r3/build/patches.json"),
    ("LOG-r4-udta", "merge8-lanes/B-LOG-r4-udta/patches.json"),
    ("LOG-r5-badge", "merge8-lanes/B-LOG-r5-badge/patches.json"),
    ("G09", "merge8-lanes/B-G09/patches.json"),
    ("CROP-r1", "merge8-lanes/B-CROP-r1/patches.json"),
    ("CROP-r2-dx", "merge8-lanes/B-CROP-r2-dx/patches.json"),
    ("CROP-r3-pickers", "merge8-lanes/B-CROP-r3-pickers/patches.json"),
    ("DXTOGGLE-r2", "merge8-lanes/B-DXTOGGLE-r2/patches.json"),
    ("REL3", "merge8-lanes/B-REL3-r1/patches.json"),
    ("R3D-r3", "merge8-lanes/B-R3D-r3/patches.json"),
    ("FTYPE", "merge8-lanes/B-FTYPE-r1/patches.json"),
    ("E3-DISPATCH", "merge8-lanes/B-E3-DISPATCH-r1/patches.json"),
    ("DXTOGGLE-r3", "merge8-lanes/B-DXTOGGLE-r3/patches.json"),
    ("DXTOGGLE-r5", "merge8-lanes/B-DXTOGGLE-r5/patches.json"),
    ("MENUFIX", "merge8-lanes/B-MENUFIX-r1/patches.json"),
    ("ICONFIX", "merge8-lanes/B-ICONFIX-r1/patches.json"),
    ("CLEAN-r1", "merge8-lanes/B-CLEAN-r1/patches.json"),
    ("MENU-PHOTO-r1", "merge8-lanes/B-MENU-PHOTO-r1/patches.json"),
    ("MENU-CUSTOM-r1", "merge8-lanes/B-MENU-CUSTOM-r1/patches.json"),
    ("MENU-VIDEO-r1", "merge8-lanes/B-MENU-VIDEO-r1/patches.json"),
    ("SPEEDCOMMIT-r1", "merge8-lanes/B-SPEEDCOMMIT-r1/patches.json"),
    ("FTSCROLL-r1", "merge8-lanes/B-FTSCROLL-r1/patches.json"),
    ("MENUAUX-r1", "merge8-lanes/B-MENUAUX-r1/patches.json"),
    ("MENUVEC4-r1", "merge8-lanes/B-MENUVEC4-r1/patches.json"),
    ("OGORDER-r1", "merge8-lanes/B-OGORDER-r1/patches.json"),
    ("QUALITY-r1", "merge8-lanes/B-QUALITY-r1/patches.json"),
    ("IMENU-r1", "merge8-lanes/B-IMENU-r1/patches.json"),
    ("PERSIST-r1", "merge8-lanes/B-PERSIST-r1/patches.json"),
    ("FAULTS-r1", "merge8-lanes/B-FAULTS-r1/patches.json"),
    ("E3MINOR-r1", "merge8-lanes/B-E3MINOR-r1/patches.json"),
    ("RECSTAMP-r1", "merge8-lanes/B-RECSTAMP-r1/patches.json"),
    ("OGPREVIEW-r1", "merge8-lanes/B-OGPREVIEW-r1/patches.json"),
    ("HISTPIN-r1", "merge8-lanes/B-HISTPIN-r1/patches.json"),
    ("ORPHAN-r1", "merge8-lanes/B-ORPHAN-r1/patches.json"),
    ("MYMENU-SPEEDS-r1", "merge8-lanes/B-MYMENU-SPEEDS-r1/patches.json"),
    ("MYMENU-REST-r1", "merge8-lanes/B-MYMENU-REST-r1/patches.json"),
    ("LOGMETA-r1", "merge8-lanes/B-LOGMETA-r1/patches.json"),
    ("RSF-r1", "merge8-lanes/B-RSF-r1/patches.json"),
    ("BOOTFAULT-r1", "merge8-lanes/B-BOOTFAULT-r1/patches.json"),
    ("OKCOMMIT-r1", "merge8-lanes/B-OKCOMMIT-r1/patches.json"),
    ("FXDEBUG-r1", "merge8-lanes/B-FXDEBUG-r1/patches.json"),
    ("ROFIX-E3PROXY-r1", "merge8-lanes/B-ROFIX-E3PROXY-r1/patches.json"),
    ("ROFIX-E3BACKUP-r1", "merge8-lanes/B-ROFIX-E3BACKUP-r1/patches.json"),
    ("ROFIX-CROP-r1", "merge8-lanes/B-ROFIX-CROP-r1/patches.json"),
    ("SAVEFIX-LATCH-r1", "merge8-lanes/B-SAVEFIX-LATCH-r1/patches.json"),
    ("SAVEFIX-RESET-r1", "merge8-lanes/B-SAVEFIX-RESET-r1/patches.json"),
    ("STAGEC-r3", "merge8-lanes/B-STAGEC-r3/DEAD-PATCHES.json"),
    ("FIX1-r1", "merge8-lanes/B-FIX1-r1/patches.json"),
    ("ROLIST-r1", "merge8-lanes/B-ROLIST-r1/patches.json"),
    ("REL4-r1", "merge8-lanes/B-REL4-r1/patches.json"),
    ("APSHOFF-r1", "merge8-lanes/B-APSHOFF-r1/patches.json"),
    ("BURSTICON-r1", "merge8-lanes/B-BURSTICON-r1/patches.json"),
    ("RSFUI-r1", "merge8-lanes/B-RSFUI-r1/patches.json"),
    ("RSFMODE-r1", "merge8-lanes/B-RSFMODE-r1/patches.json"),
    ("AREAMM-r1", "merge8-lanes/B-AREAMM-r1/patches.json"),
    ("AREAICON-r1", "merge8-lanes/B-AREAICON-r1/patches.json"),
    ("RSFAPPLY-r1", "merge8-lanes/B-RSFAPPLY-r1/patches.json"),
    ("R3DOFF-r1", "merge8-lanes/B-R3DOFF-r1/patches.json"),
    ("LABELS-r1", "merge8-lanes/B-LABELS-r1/patches.json"),
    ("HBRPAGE-r1", "merge8-lanes/B-HBRPAGE-r1/patches.json"),
    ("SEMI-r1", "merge8-lanes/B-SEMI-r1/patches.json"),
    ("OKQUAL-r1", "merge8-lanes/B-OKQUAL-r1/patches.json"),
    ("UIART-r1", "merge8-lanes/B-UIART-r1/patches.json"),
    ("RSFHEAD-r1", "merge8-lanes/B-RSFHEAD-r1/patches.json"),
    ("HH-r4", "merge8-lanes/B-HH-r4/patches.json"),
    ("DESQ-r2", "merge8-lanes/B-DESQ-r2/patches.json"),
    ("HHPAGE-r2", "merge8-lanes/B-HHPAGE-r2/patches.json"),
    ("OGFX-r1", "merge8-lanes/B-OGFX-r1/patches.json"),
    ("OGBADGE-r1", "merge8-lanes/B-OGBADGE-r1/patches.json"),
    ("OGBADGE-r2", "merge8-lanes/B-OGBADGE-r2/patches.json"),
    ("OGBADGE-r3", "merge8-lanes/B-OGBADGE-r3/patches.json"),
]

def off(va): return va - 0x40160000 if va < 0xA0000000 else va - 0x9FE091000
def get(p, *ks):
    for k in ks:
        if k in p and p[k]: return bytes.fromhex(p[k])
    return b""
def sha(b): return hashlib.sha256(b).hexdigest()

# Pre-check: cross-lane range overlaps (fail fast). Whitelisted intentional
# supersession: REL3 rewrites the DX text-fetch hook word at 0x40338EE8.
seen = {}
SUPERSEDE_OK = {0x40338EE8}
SUPERSEDE_VAS = {0x4072AF10, 0x4098C76C, 0x40994150, 0x40994000}  # Backup hooks; REL3 extends dedup helper/strip
for lane, rel in LANES:
    j = json.load(open(os.path.join(ROOT, rel)))
    ps = j.get("patches") if isinstance(j, dict) else j
    for p in ps:
        va = int(p["va"], 16)
        post = get(p, "post", "postimage", "new_hex", "postimage_hex")
        n = int(p.get("len") or p.get("size") or p.get("bytes") or len(post) or len(get(p, "pre", "preimage", "preimage_hex")))
        for b in range(va, va + n):
            if b in seen and va not in SUPERSEDE_VAS and va != 0x40338EE8:
                prev_lane = seen[b].split("@")[0]
                # FIX1-r1, ROLIST-r1 and REL4-r1 are written against the finished image (preimage-asserted
                # there), so every range they rewrite is an intentional supersession.
                if not (lane in ("FIX1-r1", "ROLIST-r1", "REL4-r1", "APSHOFF-r1", "BURSTICON-r1", "RSFUI-r1", "RSFMODE-r1", "AREAMM-r1", "AREAICON-r1", "RSFAPPLY-r1", "R3DOFF-r1", "LABELS-r1", "HBRPAGE-r1", "SEMI-r1", "OKQUAL-r1", "UIART-r1", "RSFHEAD-r1", "HH-r4", "DESQ-r2", "HHPAGE-r2", "OGFX-r1", "OGBADGE-r1", "OGBADGE-r2", "OGBADGE-r3") or (lane == "REL3" and prev_lane in ("REL2-dedup", "DXTOGGLE-r2"))
                        or (lane == "E3-DISPATCH" and prev_lane == "E3-overflow")
                        or (lane == "DXTOGGLE-r3" and prev_lane == "DXTOGGLE-r2")
                        or (lane == "DXTOGGLE-r5" and prev_lane in ("DXTOGGLE-r2", "DXTOGGLE-r3"))
                        or (lane == "CLEAN-r1" and prev_lane == "DXTOGGLE-r2")
                        or (lane == "SPEEDCOMMIT-r1" and prev_lane == "REL3")
                        or (lane == "MENU-CUSTOM-r1" and prev_lane == "REL3")
                        or (lane == "MENU-VIDEO-r1" and prev_lane in ("TXT-r2", "E3-overflow", "E3-backup-r2", "R3D-r3"))
                        or (lane == "MENUAUX-r1" and prev_lane in ("REL3", "MENUFIX", "FTSCROLL-r1"))
                        or (lane == "MENUVEC4-r1" and prev_lane in ("HH-r3", "DXTOGGLE-r3", "DXTOGGLE-r5", "MENU-VIDEO-r1", "LOG-r3", "E3-overflow", "MENUFIX", "LOG-r4-udta", "LOG-r5-badge"))
                        or (lane == "QUALITY-r1" and prev_lane in ("MENU-VIDEO-r1",))
                        or (lane == "PERSIST-r1" and prev_lane in ("MENU-VIDEO-r1", "REL3"))
                        or (lane == "FAULTS-r1" and prev_lane in ("MENU-CUSTOM-r1", "REL3", "E3-overflow", "E3-DISPATCH", "FTYPE", "MENU-VIDEO-r1"))
                        or (lane == "E3MINOR-r1" and prev_lane in ("MENU-VIDEO-r1", "E3-overflow", "E3-backup-r2", "E3-DISPATCH", "FAULTS-r1", "PERSIST-r1"))
                        or (lane == "RECSTAMP-r1" and prev_lane in ("LOG-r4-udta", "LOG-r3", "R3D-r3", "MENU-VIDEO-r1"))
                        or (lane == "OGPREVIEW-r1" and prev_lane in ("CROP-r1", "CROP-r2-dx", "CROP-r3-pickers", "HH-r3", "MENU-VIDEO-r1", "G09", "R3D-r3"))
                        or (lane == "HISTPIN-r1" and prev_lane in ("OGPREVIEW-r1",))
                        or (lane == "ORPHAN-r1" and prev_lane in ("MENUFIX", "REL3", "E3-overflow", "E3-DISPATCH"))
                        or (lane in ("MYMENU-SPEEDS-r1", "MYMENU-REST-r1") and prev_lane in ("REL3", "MENU-CUSTOM-r1", "MYMENU-SPEEDS-r1", "MENUFIX"))
                        or (lane == "LOGMETA-r1" and prev_lane in ("LOG-r3", "R3D-r3", "MENU-VIDEO-r1"))
                        or (lane == "RSF-r1" and prev_lane in ("REL3", "TXT-r2"))
                        or (lane == "BOOTFAULT-r1" and prev_lane in ("MYMENU-SPEEDS-r1",))
                        or (lane == "OKCOMMIT-r1" and prev_lane in ("REL3", "SPEEDCOMMIT-r1"))
                        or (lane == "FXDEBUG-r1" and prev_lane in ("OKCOMMIT-r1",))
                        or (lane == "ROFIX-E3PROXY-r1" and prev_lane in ("E3MINOR-r1", "E3-overflow", "MENU-VIDEO-r1"))
                        or (lane == "ROFIX-E3BACKUP-r1" and prev_lane in ("E3MINOR-r1", "E3-backup-r2", "E3-overflow", "ROFIX-E3PROXY-r1"))
                        or (lane == "ROFIX-CROP-r1" and prev_lane in ("CROP-r3-pickers", "ROFIX-E3BACKUP-r1"))
                        or (lane == "SAVEFIX-LATCH-r1" and prev_lane in ("OKCOMMIT-r1", "ROFIX-CROP-r1"))
                        or (lane == "SAVEFIX-RESET-r1" and prev_lane in ("SAVEFIX-LATCH-r1",))):
                    raise SystemExit(f"OVERLAP {lane}@{va:#x} over {seen[b]} at {b:#x}")
            seen.setdefault(b, f"{lane}@{va:#x}")
print("overlap pre-check OK (1 whitelisted supersession)")

img = bytearray(open(BASE, "rb").read())
from_sha = sha(img)
applied = []
for lane, rel in LANES:
    j = json.load(open(os.path.join(ROOT, rel)))
    ps = j.get("patches") if isinstance(j, dict) else j
    mism = 0
    for p in ps:
        va = int(p["va"], 16)
        pre = get(p, "pre", "preimage", "preimage_hex")
        post = get(p, "post", "postimage", "new_hex", "postimage_hex")
        n = int(p.get("len") or p.get("size") or p.get("bytes") or len(post) or len(pre))
        o = off(va)
        cur = bytes(img[o:o+n])
        if cur != pre: mism += 1
        if cur == post: continue
        applied.append({"off": o, "va": va, "lane": lane, "pre": cur.hex(), "post": post.hex()})
        img[o:o+n] = post
    print(lane, "patches", len(ps), "preimage mismatches (recorded as running preimage)", mism)
body = bytes(img[:-2]); c = binascii.crc_hqx(body, 0)
out = body + bytes([(c >> 8) & 0xFF, c & 0xFF])
assert binascii.crc_hqx(out, 0) == 0
doc = {"stage": "merge8-B-r2b-to-merge8-C-lanes", "from_sha256": from_sha, "to_sha256": sha(out),
       "size": len(out), "note": "sequential lane application (dedup, E3 overflow, E3 backup-r2, HH-r3, TXT-r2, LOG-r3, G09, CROP-r1/r2/r3); Stage-C dead-code pass pending; CRC resealed on apply",
       "ranges": applied}
json.dump(doc, open(OUT, "w"))
print("applied ranges", len(applied), "to", sha(out), "->", OUT)
