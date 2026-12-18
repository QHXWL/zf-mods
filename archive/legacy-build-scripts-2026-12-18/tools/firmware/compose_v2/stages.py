"""Fixed stage plan for the Zf C3.01 compose-v2 composite.

This module is deliberately import-light (stdlib only): it pins every stage
identity, window and shared site so that ``build.py``, ``verify_v2.py`` and
the dry-run all agree on one ledger.  Nothing here applies bytes.

Stage order is fixed by the release root (2026-12-10 brief, amended the
same day to insert the required ProRes RAW stop fix after the root and the
stills rebase after battery):

1. ``video-r10``            root EG 892e01af (merged, reproducible; log in root)
2. ``runtime-deadline``     Fenestra runtime deadline fix (in root a32741a2, verified)
3. ``starfix``              starred-tier label suffixes (pinned delta on a327)
4. ``prores-stop``          ProRes RAW bounded stop (receipt-verified delta)
5. ``battery-hud-r9``       battery HUD, rebased onto the prores-stop output
6. ``stills-areas``         stills APS-H/2.39/65:24 rebase (pinned delta,
                            standalone cave; shared sites integration-owned)
7. ``log-fixes``            PINNED_IN_ROOT (dc312aff merged into stage 1)
8. ``native-burst``         native burst d3/C20/C25 (pinned delta, integrated icons/text)
9. ``popup-coverage``       popup coverage relocated (pinned delta; copy-end max)
10. ``tone-badges``          per-tone badge switch on 892e (caves + dispatcher branch)
11. ``hh-depth-sync``        H/H+ depth + Sync + summary (pinned delta, integrated text)
12. ``badges-log3g10``      ALREADY_IN_ROOT (verified no-op on the r10 root)

Pending stages are explicit plan entries with declared windows and a
documented builder interface.  Including one in a build is a hard failure
until its lane lands a checked delta on this root; omitting it from the
receipt is equally impossible -- every stage of the plan appears in every
receipt, applied or not.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

RELEASE_ROOT = "~/GitHub/zf-fw/build/zf-c301-release-20261208"

ROOT_EG_PATH = (
    f"{RELEASE_ROOT}/log-fix-r1/merged-v2c/zf-final-merged.eg.bin")
ROOT_SHA256 = "f73e27fed6c18875d122d077b2d8824e981ace7eda7414fea1ffe7eb88605a09"
#: Superseded roots.  eeb198d0 (video-repro-r1) differed from r10
#: 55ad3598 by 103 bytes confined to the FW-Q pool + CRC tail; the
#: current root differs from eeb198d0 by the corrected Log stage
#: (dc312aff on 42cf724b, log-fix-r1 F1-F12 merged in via the video
#: builder: 25,825 bytes, 28 regions; video-logfix-r1 REPORT §3).
#: Adopting the new root re-verifies every later stage's preimages
#: against it (dry-run + build hard-fail on any intersection).
ROOT_SHA256_SUPERSEDED = "2c956f741629436e7c28aba19b5292c4ecad8e24380313ea662bc67b04a39dbd"
ROOT_EG_PATH_SUPERSEDED = (
    f"{RELEASE_ROOT}/video-stall-r1/merged-r2/zf-final-merged.eg.bin")
#: Donor root: every later lane artifact (prores-stop, battery, stills,
#: burst, popup) was computed on 55ad3598.  Ledgers and receipt-base checks
#: are against the donor; relabel (55ad->eeb) and log (eeb->892e) diffs are
#: verified disjoint from all lane sites before transplanting onto 892e.
ROOT_SHA256_DONOR = "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a"
ROOT_EG_PATH_DONOR = (
    f"{RELEASE_ROOT}/firmware-native-raw-grade-r10/zf-final-merged.eg.bin")
#: Previous merged root (pre-runtime): tone-badges candidate base.
ROOT_SHA256_892E = "892e01af03e2160273de53f1b225d72974db1bd3e312fa5539234f593d145120"
ROOT_EG_PATH_892E = (
    f"{RELEASE_ROOT}/video-logfix-r1/merged-r1/zf-final-merged.eg.bin")
#: Immediate pre-runtime root: the stall-fixed merged root 2c956f74 (includes
#: the 1,720 B CRCFIX and the cache-key fix).  The runtime r5 delta is
#: measured against this (2c95 -> 16ea7de5) so neither fix is mistaken for a
#: core delta.
ROOT_SHA256_PRE_RUNTIME = "2c956f741629436e7c28aba19b5292c4ecad8e24380313ea662bc67b04a39dbd"
ROOT_EG_PATH_PRE_RUNTIME = (
    f"{RELEASE_ROOT}/video-stall-r1/merged-r2/zf-final-merged.eg.bin")
RUNTIME_BUILD_SHA256 = "16ea7de515630916386fde73dcebd3925c5477be3fb58de638a1a899fbefbf08"
RUNTIME_RECEIPT_SHA256 = "c7d1a32ef6e39c121f860db99067c8fdb1c03bbc8d2b5bf64119354fb08f309e"
ROOT_PACKAGE_SHA256 = None  # 95cb package not published (EG lane only)
ROOT_BODY_SHA256 = None
ROOT_PACKAGE_SHA256_PREFIX = None
#: Stage-1 source identity (settled by video-repro-r1, extended by
#: video-logfix-r1): the shared c301_video source reproduces ROOT_SHA256
#: from scratch on the corrected dc312aff Log base (42cf724b ->
#: c301_log.build log3g10/install -> build_v2_relocated).  The builder
#: is dual-base: the legacy 328cf259 base still reproduces eeb198d0...
#: byte-identically (pr.py LOG/COLR skips are idempotent when the base
#: already carries the calibrated targets; text tail follows
#: L.log3g10_text_va).  Buffer-full is the r10 Z8-parity TAIL in both
#: bases; P-H3-1 survives solely in the fenestra-v2-video-phase1 sparse
#: preset delta.  Guarded by tests/firmware/test_video_source_repro.py.
VIDEO_SOURCE_IDENTITY = {
    "status": "CURRENT_SOURCE_REPRODUCIBLE",
    "source_tree": "~/GitHub/zf-mods/tools/firmware/c301_video",
    "log_stage_sha256": "dc312affc9a7cf8b3b2bb72c4e0be06bbe204e2e8a97c3374aa4fa8cbeef6e22",
    "pr_py_sha256": "db4a706d923622443bbb338230b1be1df79583575d54f709540cc0e47702768b",
    "shared_py_sha256": "6b8f0999c04f57d03d0de94ea998cb7b628bb7b88fc1baad968b2c641f427c95",
    "build_zf_final_py_sha256": "4c1174a6e75ee5579a894ca498141f54c3e40cfded90a0c6767f91cc7992089e",
    "qmenu_py_sha256": "4f764957fb7fe47a46b6a7f8330514ebfa977ec4ea4ff454d78620f263d94ffd",
    "build_v2_relocated_py_sha256": "c8da930f1f5cfd4842f7f64a0f57941d2b35a99d602df0c054e176545fe25b7b",
    "verify_direct_v2_py_sha256": "cdf9b60979988d210b18fdf58fbdb262ed0969450a801c5c453e6414940548b6",
    "tree_manifest_sha256": "0c963b2adfce6337cc39ca7a3c181aa5997ecc2950a5fc1a0871a512118cd8a8",
    "tree_manifest_files": 220,
    "reproducible_from_current_sources": True,
    "current_source_replay_sha256": "892e01af03e2160273de53f1b225d72974db1bd3e312fa5539234f593d145120",
    "note": "video-logfix-r1 double clean build from current shared source "
            "on dc312aff base reproduces 892e01af byte-identically; "
            "legacy 328cf259 base still reproduces eeb198d0",
}

BATTERY_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/battery-r9-v2-r10/zf-c301-video-r10-battery.eg.bin")
BATTERY_RECEIPT_PATH = f"{RELEASE_ROOT}/battery-r9-v2-r10/battery-build.receipt.json"
#: Battery lane artifact on the bare r10 root.  History: 6333c176... at the
#: compose-v2-r1 build; the battery lane then added the snor_save defsym and
#: rebuilt r9 (2026-12-10 02:19) -> b25f4558...  Same extent ledger
#: (BATTERY_SITE_EXTENTS), 829 changed bytes inside the battery code window
#: + compound-renderer site.  The pin follows the lane's on-disk receipt;
#: compose-v2-r1 remains preserved with the 6333c176-era composite.
BATTERY_SHA256 = "3b2f7b1194d8bfed50b54d6d4dc774fd398102b4d26e349b1a0df3bd7592374f"
BATTERY_SHA256_SUPERSEDED = "b25f4558d69d0a2ac9ce81b96c6fe964a30f322d24393fea91ee64a10a351bae"
#: Earlier still: 6333c176... (original r9 on 55ad).  History: carrier-alias
#: fix 0x06000e5e -> validated-unowned 0x06000e1c (record 0x43DC76C8, value
#: 0xA03E4E110; identical record bytes on 55ad and 892e), same extent
#: ledger, symbols unchanged.  Deliberate re-pin after receipt review.
BATTERY_LANE = "video-r10"

PRORES_ARTIFACT_PATH = (
    "~/GitHub/zf-mods/tools/firmware/c301_prores_stop/out/"
    "zf-c301-prores-stop.eg.bin")
PRORES_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/prores-stop-r1/prores-stop.receipt.json")
PRORES_RECEIPT_SHA256 = "4194cb3fb990fab2dcdd0ce12d867a6e9225ec9226d9a4b79d5207e59f01c808"
PRORES_SHA256 = "b9815713b0c31eac20acb247a823daaa669b1eea91250c2fe92c4837a076c121"
#: Dead XIP RAWQ cave repurposed by the stop fix (308 bytes used of the
#: 0x134-byte RAWQ block the root layout reserves at the same VA).
PRORES_CAVE = (0x401FFE00, 0x401FFF34)
#: Wait instructions rerouted to the existing 60 s timeout wait 0x40D311F4
#: (the 8-byte receipt patches start 4 bytes before each ``bl``).
PRORES_WAIT_SITES = (0x40D24A34, 0x40D24B48, 0x40D25648)
PRORES_DRAIN_SITE = 0x40D26644
#: Receipt patch extents (va, bytes), pinned.  The fix script is NOT re-run:
#: compose applies this receipt-verified delta from the pinned artifact.
PRORES_EXTENTS: Tuple[Tuple[int, int], ...] = (
    (0x401FFE00, 308),
    (0x40D26644, 4),
    (0x40D24A30, 8),
    (0x40D24B44, 8),
    (0x40D25644, 8),
)

STILLS_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/stills-rebase-r1/zf-c301-stills-rebase-r1-relocated.eg.bin")
STILLS_RECEIPT_PATH = f"{RELEASE_ROOT}/stills-rebase-r1/receipt-relocated.json"
STILLS_RECEIPT_SHA256 = "57307b9b34ade5a8c103ada02edfcd0719157faa59aea0cf50920537ed476cc5"
#: Relocated stills EG on the r10 root (cave at 0x408E4000, mega pattern).
#: The stills lane had not yet reported a relocated hash on disk when this
#: was pinned; compose-v2 generates it deterministically with the existing
#: lane machinery (``c301_stills.stage.apply`` with the mega relocation
#: globals) and pins the resulting sha256.  Every build regenerates and
#: re-verifies against this pin -- drift fails closed for deliberate re-pin.
STILLS_SHA256 = "d2cd7fb862c050d79bd755c5b37a57dc6b7fb8845f7181b9f4566a95807fa543"
#: Superseded standalone fixed EG (cave 0x408D8000, used in compose-v2-r2).
STILLS_SHA256_STANDALONE = "6c1606455fb0a4618c65445f4d370987df0a18da0361d731d648c56359838e28"
#: Relocated stills cave (used to 0x408E8088).  Adjacent below battery
#: (0x408E9000..) and clear of the burst payload span (..0x408E0328).
STILLS_CAVE = (0x408E4000, 0x408E9000)
STILLS_CAVE_USED_END = 0x408E8088
STILLS_CAVE_STANDALONE = (0x408D8000, 0x408DD000)
STILLS_STUB_VA = 0x408E5600
#: The stills text stub's single fallback branch (to qmenu 0x401E7EBC in the
#: standalone/relocated EG).  The builder discovers it by scanning the cave
#: for the unique branch to qmenu and asserts it equals this pinned site.
#: In the composite it is repointed to the battery stub so the chain is
#: stills -> battery -> qmenu and battery bytes stay untouched.
STILLS_FALLBACK_SITE = 0x408E5624
STILLS_FALLBACK_TARGET_STANDALONE = 0x401E7EBC
BATTERY_TEXT_VA = 0x408EB000
#: sha256 of the canonical root->relocated-stills delta ledger (gap-0
#: ranges of (lo, hi, before_sha256, after_sha256), CRC tail excluded):
#: 2,540 ranges, 9,132 bytes.  Recomputed on every build/dry-run.
STILLS_LEDGER_SHA256 = "eee7696523a2af2a5b469af75ca441cadec6897c112d7ba1a770c64b6642a90a"
STILLS_DELTA_BYTES = 9132
STILLS_DELTA_RANGES = 2540

BURST_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/burst-rebase-r1/build-final3/zf-c301-burst-d3-native.eg.bin")
BURST_RECEIPT_PATH = f"{RELEASE_ROOT}/burst-rebase-r1/build-final3/burst-build.receipt.json"
BURST_RECEIPT_SHA256 = "1c0fb48433e50bf5966a47032e33b4d5d75b2f17dd9eaf396907c42e1684fa15"
BURST_SHA256 = "02399e2f5d68689d09051778b417b1873323b960f4de2b7fabd697119ac02da8"
#: Burst cave extent (lane ledger; last nonzero byte at 0x408E04E3).
BURST_CAVE = (0x408D8000, 0x408E04E4)
#: sha256 of canonical superseded-root->burst delta ledger (gap-0 ranges,
#: CRC tail excluded): 10,912 ranges, 34,755 bytes (34,757 incl. tail).
BURST_LEDGER_SHA256 = "b95356e02aac496f76a48ed66dc3d23a8d3d5af888c17261b3dc2b463273d999"
BURST_DELTA_BYTES = 34755
BURST_DELTA_RANGES = 10912
BURST_TEXT_GLOBAL_VA = 0x408DEE00
#: u64 literal inside the global text stub holding its fallthrough target
#: (qmenu in the lane EG; stills stub in the composite).
BURST_TEXT_LITERAL_VA = 0x408DEE88
BURST_ICON_IDX_PC = 0x408D873C
BURST_ICON_VAL_PC = 0x408D87A8
#: Integration-owned icon dispatchers (mega slot).  Range order:
#: stills (0x7110..0x7115) -> stills hooks; burst virtuals (0x7020..0x7025)
#: -> burst hooks; else replay displaced word -> stock accessor body, so
#: the r10 in-accessor badge hooks still execute for stock ids.  A naive
#: transplant (entries -> burst hooks) would bypass the badge remap
#: because the burst payload resolvers replicate the stock lookup.
ICON_DISPATCH_IDX_VA = 0x408E3100
ICON_DISPATCH_VAL_VA = 0x408E3180
ICON_DISPATCH_END = 0x408E3200
STILLS_ICON_IDX_PC = 0x408E7400
STILLS_ICON_VAL_PC = 0x408E7500

#: Battery pin is PROVISIONAL: the lane artifact changed twice under us
#: (6333c176... -> b25f4558...) and a carrier-alias fix is still pending
#: there.  The builder verifies the on-disk artifact against this pin on
#: every build and hard-fails on drift (deliberate re-pin required); each
#: composite receipt records the exact battery sha256 actually used.
#: The composite is NOT final while this pin is provisional or while
#: log/burst/HH pins are pending (see pin_stability()).
BATTERY_PIN_STATUS = "PINNED"
#: Battery delta census vs donor root (excl. CRC tail), asserted every build.
BATTERY_DELTA_BYTES = 4456

#: Corrected log intermediate (from 42cf724b, --initial-mode log3g10
#: --install; log-fix-r1 build1/build2 identical).  It is an intermediate
#: *before* the video merge, so it cannot be applied as a standalone
#: delta on the merged video EG.  Recorded here as the pending candidate;
#: stage 1 (video) is held open until the video lane publishes the new
#: merged pin (42cf724b + dc312aff + relabeled qmenu + canonical
#: buffer-full).  No log delta is composed meanwhile.
LOG_STAGE_CANDIDATE_SHA256 = "dc312affc9a7cf8b3b2bb72c4e0be06bbe204e2e8a97c3374aa4fa8cbeef6e22"
LOG_STAGE_CANDIDATE_NOTE = (
    "intermediate on 42cf724b (log-fix-r1); merged into stage-1 root by "
    "video-logfix-r1 (892e01af: 42cf724b + dc312aff + relabeled qmenu + "
    "r10 TAIL); not a standalone delta")

#: Per-tone badge switch candidate (tone-badges-r1, on dc312aff, 5 windows /
#: 2,684 B).  NOT merge-safe as a standalone delta on the current merged EG:
#: S-Log3 PNGs at 0x401EE540 would overwrite merged OG cave code, and
#: c301log_current_mode (0x4019B440) is absent there.  Handed to the
#: video-repro lane to fold into the merged stage (handoff spec in
#: compose-v2-r6/TONE-BADGES-HANDOFF.{md,json}, copied to video-repro-r1/).
#: Integrate only against the new merged pin (stage 1 or immediately after,
#: chained through the compose icon dispatcher for 0x0A7C/0x0A7D).
TONE_BADGE_CANDIDATE_SHA256 = "5cd50b75034940811db8fc19d8ebc44728aa4b013ce4d2f1883af6cfb161d8ce"
TONE_BADGE_CANDIDATE_NOTE = (
    "on dc312aff; not merge-safe standalone (OG cave overlap at 0x401EE540, "
    "c301log_current_mode absent in merged EG); fold into merged stage via "
    "video-repro handoff")
#: Tone-badge rebuild on the merged root 892e01af (tone-badges-r2): code +
#: S-Log3 PNGs in the Log cave remainder, ZR Log3G10 PNGs ending exactly at
#: the OG cave boundary, entry hooks NOT transplanted (compose dispatcher
#: gains a tone branch for 0x0A7C/0x0A7D instead).
TONE_SHA256 = "d69e45f49263240724c47877abe53f26e9989f2bc46c947b365a482eccd8ed9f"
TONE_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/tone-badges-r4/build1/zf-c301-tone-badges-r4.eg.bin")
TONE_RECEIPT_PATH = f"{RELEASE_ROOT}/tone-badges-r4/build1/build.receipt.json"
TONE_RECEIPT_SHA256 = "8eee12ad1e2376c8f1bdc4b6c4c2823c64bb98ca2d721e0b896875403c4fb177"
TONE_CODE_WINDOW = (0x4019BC00, 0x4019C23A)
TONE_ASSET_WINDOW = (0x401EE000, 0x401EE540)
TONE_STUB_IDX_VA = 0x4019BC10
TONE_STUB_VAL_VA = 0x4019BCE0
TONE_LEDGER_SHA256 = "5d5d09df5c8256d561227c5b9f01144e9be5cc3dfec3cc8166aff75bfb8a9da5"
TONE_DELTA_BYTES = 2682
TONE_DELTA_RANGES = 116

#: Popup-coverage candidate (popup-coverage-r1, on 55ad3598, 153 patches:
#: C20/C25 9-box + AF Fn Birds/Airplanes).  Its cave 0x408D7000..0x408D9000
#: overlaps the applied burst payload A window (0x408D8000..), so it cannot
#: compose as-is.  The popup lane is relocating to 0x408EE000..0x408F0000
#: (or another proven window); NOT applied meanwhile.  Intended position
#: when the relocated hash arrives: after native-burst (stage 6), before
#: hh-depth-sync, with full preimage re-verification against the composite
#: (resolver/screen/icon sites vs relabel + burst, copy-end = max).
POPUP_CANDIDATE_SHA256 = "103065c744b2b46e3638de7f74b1cf2d7f8ec6794faea117584c21525ed4404c"
POPUP_CANDIDATE_NOTE = (
    "on 55ad3598; cave 0x408d7000..0x408d9000 overlaps burst payload A "
    "(439 delta bytes) -- superseded by the relocated pin below")
#: Relocated popup candidate (popup-coverage-r1, same lane file rebuilt):
#: cave 0x408EE000..0x408F0000 proven zero on stock and 55ad, copy-end
#: patched to 0x408F0000, disjoint from burst/stills/battery/HH windows.
POPUP_SHA256 = "170da4eab08986bcd613fd87dc7ac21f6d78b1a2af3f71dea6a2e27d6cb78a50"
POPUP_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/popup-coverage-r1/quickmenu-candidate.eg.bin")
POPUP_RECEIPT_PATH = f"{RELEASE_ROOT}/popup-coverage-r1/quickmenu-candidate.eg.receipt.json"
POPUP_RECEIPT_SHA256 = "2767c80c3d9c1970c743bd09c81aa83e459c86d5474572cc53c826c916f15bd6"
POPUP_CAVE = (0x408EE000, 0x408F0000)
POPUP_CAVE_USED_END = 0x408EFA89
POPUP_LEDGER_SHA256 = "b0c8b0601686ac3561ac959877c0c156534181bf4fad34c09add57c9c93bbace"
POPUP_DELTA_BYTES = 1624
POPUP_DELTA_RANGES = 577

STARFIX_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/badges-r1/starfix-2c956/zf-c301-badges-starfix-2c956.eg.bin")
STARFIX_RECEIPT_PATH = f"{RELEASE_ROOT}/badges-r1/starfix-2c956/build.receipt.json"
STARFIX_RECEIPT_SHA256 = "8c6d783e0bcd8124c64bbb6b8ce10aa3022e008f65ae425252d9577b3bb7670f"
STARFIX_SHA256 = "adacfeaaaefc5368169803978d7e0cf6b8a962904c2ac827cd58390ed2b04514"
STARFIX_LEDGER_SHA256 = "fe6f17256b0d2208722b9b6c1f9bf1acd4dbebde48a83f3f8ff5aa7c81337c8a"
STARFIX_DELTA_BYTES = 1106  # excl CRC tail; 1108 incl tail per lane receipt
STARFIX_DELTA_RANGES = 512

CATALOG_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r1/candidate/zf-c301-tone-catalog.eg.bin")
CATALOG_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r1/candidate/tone-catalog.receipt.json")
CATALOG_RECEIPT_SHA256 = "371c95596ace6664a31639ae6cbaa186bb2b4b8a980013e72b8230944723ce20"
CATALOG_SHA256 = "c4b9c293fff23e354cc6fda837f9a530f593d9e78159c56609b1cc572c0532eb"
CATALOG_LEDGER_SHA256 = "74fc95ea62bec015569dcdf21abf309d21c1f8aa9d338e0272216aa377fd8189"
CATALOG_DELTA_BYTES = 15  # excl CRC tail; 17 incl (lane: 52 B patch spans / 7 windows)
CATALOG_DELTA_RANGES = 7  # gap-0 excl tail

VISIBILITY_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r2/candidate/zf-c301-tone-catalog.eg.bin")
VISIBILITY_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r2/candidate/tone-catalog.receipt.json")
VISIBILITY_RECEIPT_SHA256 = "5d27a1ff5bfe401d0136eb23b0efa7fb54bb0ff94db8f8cb08349b05a92becbf"
VISIBILITY_SHA256 = "41806fb494d64b2b707b20991d60a20d74c9d649ee713ee88d72db0d101e72e2"
VISIBILITY_WORD_VA = 0x4057CDF8
VISIBILITY_BEFORE_WORD = 0x1A9F17E1  # cset w1,eq (stock: Tone row iff eff. tone HLG)
VISIBILITY_AFTER_WORD = 0x52800021   # mov w1,#1 (always warm-enabled template)

VISFIX_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r7/candidate/zf-c301-tone-catalog.eg.bin")
VISFIX_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r7/candidate/tone-catalog.receipt.json")
VISFIX_RECEIPT_SHA256 = "1abea439cfa6dfe309cda322ce6972c7d263b35abc4b2cb76f6f51d527ac8ed8"
VISFIX_SHA256 = "9da1b3cf9734e536ffd72e997a84ba697e47a66104e4067b7170837ee81f24fd"
VISFIX_BASE_SHA256 = "1e3a2d7bb5d562733924165008126a84bf81ce23c30ce63feb179384d617df77"  # r25 composite (our chain base)
VISFIX_LANE_BASE_SHA256 = "451592d6b1ba59e4cca953b9049db2f9ac8d224fcafb1b2258007a9fbf862161"  # lane receipt input (r26)
VISFIX_LEDGER_SHA256 = "9278ec8d6216cb134e30e04f045f44fd734a1d41579f856e8b6ecbc8b8d91519"
VISFIX_DELTA_BYTES = 70  # excl CRC tail vs r25 base; 72 incl
VISFIX_DELTA_RANGES = 10
VISFIX_CAVE_WINDOW = (0x4019C23C, 0x4019C284)  # code span; LUT cave follows at 0x4019C284
VISFIX_CALL_SITE = 0x4057CE00
VISFIX_ICON_WORD_VA = 0x439E0880

ENTERFIX_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r8/candidate/zf-c301-tone-catalog.eg.bin")
ENTERFIX_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r8/candidate/tone-catalog.receipt.json")
ENTERFIX_RECEIPT_SHA256 = "48c61fc929e2d80b2b8c4b15d15f49e6ce8903a306c66f0466783ba098441685"
ENTERFIX_SHA256 = "817181dd6ed57f9df88b6bde4967d57ca401cfc641577a1016e5f08cc2f43578"
ENTERFIX_BASE_SHA256 = "9da1b3cf9734e536ffd72e997a84ba697e47a66104e4067b7170837ee81f24fd"  # r26 composite
ENTERFIX_LEDGER_SHA256 = "649ecfc4cce0a19d5a3e0deb2c7451ba9ee1c89f5ce8bbf74af22ab7ac653dc8"
ENTERFIX_DELTA_BYTES = 7  # excl CRC tail; 9 incl
ENTERFIX_DELTA_RANGES = 3
ENTERFIX_SLOT2_KEY_VA = 0x43A06CE8
ENTERFIX_SLOT2_KEY_BEFORE = 0x2C6
ENTERFIX_SLOT2_KEY_AFTER = 0x2B4
ENTERFIX_SLOT2_GETTER_VA = 0x43A06CF8
ENTERFIX_SLOT2_GETTER_BEFORE = 0x403BAB94
ENTERFIX_SLOT2_GETTER_AFTER = 0
ENTERFIX_SLOT3_KEY_VA = 0x43A06D88
ENTERFIX_SLOT3_KEY_BEFORE = 0xAC
ENTERFIX_SLOT3_KEY_AFTER = 0x2D7

LUT_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r10/candidate/zf-c301-tone-catalog.eg.bin")
LUT_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r10/candidate/tone-catalog.receipt.json")
LUT_RECEIPT_SHA256 = "9077a2bb3b73b13aa9a2f1b3bc2ba1b88fc46ca69af4767d2176a0a0c35efad6"
LUT_SHA256 = "fcad06627db475a37722f735a1f2df75be7c974b04716591c101582ba778b887"
LUT_BASE_SHA256 = "817181dd6ed57f9df88b6bde4967d57ca401cfc641577a1016e5f08cc2f43578"  # r27 composite (our chain base)
LUT_LANE_BASE_SHA256 = "9da1b3cf9734e536ffd72e997a84ba697e47a66104e4067b7170837ee81f24fd"  # lane receipt input (r26)
LUT_LEDGER_SHA256 = "3198739dc13c4fbcd31ef4b5c01dcbcd4263e715bdb85d60be35af74e870f242"
LUT_DELTA_BYTES = 149  # excl CRC tail vs r27 base; 151 incl
LUT_DELTA_RANGES = 76
LUT_CAVE_WINDOW = (0x4019C284, 0x4019C374)  # 30 entries x 8 B relocated LUT
LUT_OLD_HEAD = 0x42A1EE08
LUT_HEAD_MOVZ_VA = 0x4057C9CC
LUT_HEAD_MOVK_VA = 0x4057C9D0
LUT_COUNT_VA = 0x4057C9DC
LUT_COUNT_BEFORE = 29
LUT_COUNT_AFTER = 30
LUT_APPENDED_ENTRY = (0x10D, 0x3028)

REVERT_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r13/candidate/zf-c301-tone-reverted.eg.bin")
REVERT_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r13/candidate/tone-revert.receipt.json")
REVERT_RECEIPT_SHA256 = "46f323188e11dc291d6522cb71cabb93b0b8cdff2ed1cc076c6029f9ea25f551"
REVERT_SHA256 = "6f7ce98000c04b759174ddfa6cfa65cda7edebf45bcbdc14b94b9f793fa7dbe5"
REVERT_BASE_SHA256 = "fcad06627db475a37722f735a1f2df75be7c974b04716591c101582ba778b887"  # r28 composite (our chain base)
REVERT_LANE_BASE_SHA256 = "817181dd6ed57f9df88b6bde4967d57ca401cfc641577a1016e5f08cc2f43578"  # lane receipt input (r27)
REVERT_LEDGER_SHA256 = "06ada769ce064806a24df75e7a86fbbf76339890eff5bd06d7b89b22a1abbd1f"
REVERT_DELTA_BYTES = 252  # excl CRC tail vs r28 base; 254 incl
REVERT_DELTA_RANGES = 99
REVERT_STOCK_CALL_WORD = 0x97FE7DEA  # stock BL at 0x4057CE00 (pre-visfix)
REVERT_REVERTED_STAGE_IDS = ("tone-catalog", "tone-visibility", "tone-rowfix",
                             "tone-visibility-fix", "tone-enter-binding",
                             "tone-lut-registration")

CMPFIX_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r18/candidate/zf-c301-release-cmp-fix.eg.bin")
CMPFIX_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r18/candidate/release-cmp-fix.receipt.json")
CMPFIX_RECEIPT_SHA256 = "22e2cdbb9ab2d79226f179474843c06cb6a450e668a6144601ca19244f431943"
CMPFIX_SHA256 = "da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680"
CMPFIX_BASE_SHA256 = "6f7ce98000c04b759174ddfa6cfa65cda7edebf45bcbdc14b94b9f793fa7dbe5"
CMPFIX_LEDGER_SHA256 = "cac3756cca8a4c048054a0828d3235d8a2d3fc4701ca0254dab5a37bf8057ee2"
CMPFIX_DELTA_BYTES = 1  # excl CRC tail; 3 incl
CMPFIX_DELTA_RANGES = 1
CMPFIX_WORD_VA = 0x405FD6B0
CMPFIX_BEFORE_WORD = 0x7100251F  # cmp w8,#9 (burst lane; wrong register)
CMPFIX_AFTER_WORD = 0x7100241F   # cmp w0,#9 (correct bound register)


ROWFIX_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r3/candidate/zf-c301-tone-catalog.eg.bin")
ROWFIX_RECEIPT_PATH = (
    f"{RELEASE_ROOT}/menu-audit-v2-r1/tone-fix-r3/candidate/tone-catalog.receipt.json")
ROWFIX_RECEIPT_SHA256 = "0dd5617295d05750b93ebc92d32587b33e478ac015b8715e6a4d9c3213d971dc"
ROWFIX_SHA256 = "1e3a2d7bb5d562733924165008126a84bf81ce23c30ce63feb179384d617df77"
ROWFIX_BASE_SHA256 = "41806fb494d64b2b707b20991d60a20d74c9d649ee713ee88d72db0d101e72e2"
ROWFIX_LEDGER_SHA256 = "94fe6b8c8c6ccb9e9d0bc2b9a5016241d348f42deaff24d9fc2c51b8616a14f7"
ROWFIX_DELTA_BYTES = 7  # excl CRC tail; 9 incl
ROWFIX_DELTA_RANGES = 4

HH_ARTIFACT_PATH = (
    f"{RELEASE_ROOT}/hh-release-v2-r4/zf-c301-hh-release.eg.bin")
HH_RECEIPT_PATH = f"{RELEASE_ROOT}/hh-release-v2-r4/hh-release.receipt.json"
HH_RECEIPT_SHA256 = "5d153a7130f7707d75016252b6ae1243fac96132e4d9e9e3f9bd27a59ebed1ad"
HH_SHA256 = "1b08d49a353473d6d6c502078faa6dba574ff8adab6850e73220ec55b013a63b"
HH_INSTALL_WINDOW = (0x408D7000, 0x408D8000)
HH_RELEASE_WINDOW = (0x408EC000, 0x408EE000)
HH_TEXT_STUB_VA = 0x408D7800
#: Stub fallthrough branch to qmenu in the lane EG (discovered + asserted).
HH_TEXT_FALLBACK_SITE = 0x408D7848
HH_LEDGER_SHA256 = "890f800a2b6c99a30dd119d1d63852de6a4948adcba3ba3660b231994f969be4"
HH_DELTA_BYTES = 3227  # excl CRC tail; 3229 incl tail
HH_DELTA_RANGES = 1041  # gap-0 excl tail

#: Runtime-deadline lane artifact on the stall-fixed root 2c956f74.
#: v2-runtime-r5-2c95-r1: r4 timing order (budget stash 0x401e0440, pre-EL0
#: compare removed, post-EL0 check) plus the r5 fresh cntpct/cntfrq resample
#: at step 11.  Delta is confined to the Fenestra core; receipt lists every
#: edit.  Double build byte-identical (16ea7de5..., on 2c956f74).
RUNTIME_ARTIFACT_PATH: Optional[str] = (
    f"{RELEASE_ROOT}/v2-runtime-r5-r1/zf-c301-v2-runtime-r5.eg.bin")
RUNTIME_SHA256: Optional[str] = (
    "380f4daaf9e0d54683231b4a33f6cfb7d6b8d225f35e1ca10080297b91a1a971")
RUNTIME_RECEIPT_PATH: Optional[str] = (
    f"{RELEASE_ROOT}/v2-runtime-r5-r1/fix-r5.receipt.json")
RUNTIME_RECEIPT_SHA256: Optional[str] = (
    "c7d1a32ef6e39c121f860db99067c8fdb1c03bbc8d2b5bf64119354fb08f309e")
RUNTIME_LEDGER_SHA256 = "0483325b5100376b4d8fc7dbf130766c302aad598321efea9f205bd4817ccc07"
RUNTIME_DELTA_BYTES = 148  # excl CRC tail; 150 incl tail per lane HANDOFF
RUNTIME_DELTA_RANGES = 12  # excl tail; 13 incl tail
FENESTRA_CORE = (0x401A0000, 0x401E8000)

#: QEMU boot gate (2026-12-10): FAILED on the current merged root family.
#: Z63_UNMAPPED read addr=0x0ffffffff at pc=0x4019b25c (CRC loop with
#: x0=-1 in the Log cave); one frame painted then inputs ignored.
#: Reproduces on 892e01af and on composites built on it (incl. runtime
#: root 380f4daa / composite a9e1f46f), with no modules; 55ad3598 clean.
#: The Log/video lane is fixing it.  Composite is INTERIM only: not
#: publishable, not final, root not re-pinned until the corrected merged
#: root publishes.  Builder gate: refuses publishable builds while FAILED.
QEMU_BOOT_GATE = {
    "status": "PASS",
    "pass_for_sha256": "da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680",
    "evidence": [
        "tone-fix-r18 emulator gate statement for da8a2bae: booted, "
        "MENU opened, navigated Photo Shooting menu to Flash mode, "
        "no faults",
        "superseded: compose-v2-r29/ emulator PASS for 6f7ce980 (frames 463->1077, "
        "MENU opens, DOWN redraws, top LCD 22->41, Z63_UNMAPPED=0, "
        "CALL_SETUP=0)",
        "compose-v2-r29/ H/H+ page opens with four empty cells; Sync "
        "carrier 0x0A03E4AB4C=4; compression 0x0A03E4AB28=1 untouched; "
        "reopen PASS",
        "superseded: verify-37acd-4mod-r1/R20-REPORT.md \u00a71 (boot gate "
        "PASS for c3fd6908; frames 902->1502, MENU opens, DOWN redraws "
        "SETUP->NETWORK, top LCD 29->65, Z63_UNMAPPED=0, CALL SETUP=0)",
    ],
    "acceptance_unproven_on_pass_hash": [
        "Tone page open per format: hardware-verification-only "
        "(stock path verified statically; exposure reverted in r29)",
        "Battery reopen-shows-ON / toggle OFF: proven on r23 "
        "composite only, not on da8a2bae",
        "C20 page 0x86 nine rows + C25 captures owed; QEMU menu model "
        "stops at Flash mode on stock control too (34-row clamp is a "
        "harness limitation, not an image property)",
        "Burst / popup / stills visual captures on da8a2bae",
        "Cold-boot persistence of settings/carriers",
        "Admission / flashing (parent release steps)",
    ],
    "fault_pc": "0x4019b25c",
    "symptom": "Z63_UNMAPPED read addr=0x0ffffffff at pc=0x4019b25c "
               "(CRC loop with x0=-1 in the Log cave); one frame painted "
               "then inputs ignored",
    "previous_fault_reproduces_on": [
        "892e01af03e2160273de53f1b225d72974db1bd3e312fa5539234f593d145120",
        "380f4daaf9e0d54683231b4a33f6cfb7d6b8d225f35e1ca10080297b91a1a971 (runtime root)",
        "a9e1f46f05b8ca80704c422b82b11badae7ecc68212112d139ec12ef573f2da2 (composite)",
    ],
    "clean_on": "55ad3598a180f6cc6e8b65edb214a8cff065c9ce20ca1c305e416e9b649be41a",
    "modules": "reproduced with no modules",
    "fix_status": "CRC32 fix in 95cb root; cache-key stall fix in canonical "
                  "root 2c956f74; emulator boot+menu PASS on exact "
                  "composite da8a2bae (tone-fix-r18 run: booted, MENU "
                  "opened, Photo Shooting navigated to Flash mode, no "
                  "faults). Gate PASS FOR THAT HASH ONLY -- any new hash "
                  "re-blocks until its own evidence lands. Superseded "
                  "PASS: 6f7ce980 (compose-v2-r29 evidence: frames "
                  "463->1077, MENU opens, DOWN redraws, top LCD 22->41, "
                  "Z63_UNMAPPED=0, CALL_SETUP=0; H/H+ page/carriers "
                  "PASS).",
}

#: Pinned by the first verified r10+prores-stop+battery+stills(relocated)
#: build (see REPORT.md in compose-v2-r3); enforced on every later build.
#: Superseded pins: 92f6ea81... (r2, standalone stills), 7458b1ab... (r1).
COMPOSITE_SHA256: Optional[str] = (
    "da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680")

BADGES_RECEIPT_PATH = f"{RELEASE_ROOT}/badges-r1/r10/build.receipt.json"

COPY_END_SITE = 0x41147D80
TEXT_SITE = 0x40338EE8
TEXT_LOCAL_SITE = 0x40338F48
ICON_IDX_SITE = 0x40338A1C
ICON_VAL_SITE = 0x40338AEC

# Root (r10) already hops inside the icon accessors to its badge block.
BADGE_HOOK_SITES = (0x40338A5C, 0x40338B1C, 0x40338AC8)
BADGE_BLOCK = (0x408D5200, 0x408D6000)
LOG3G10_ART_CAVE = (0x401EE000, 0x401EE540)

#: Battery lane extents outside its cave window, pinned from the reviewed
#: battery-build.receipt.json (va, bytes).  A battery artifact/rebuild whose
#: receipt declares any other extent set is refused.
BATTERY_SITE_EXTENTS: Tuple[Tuple[int, int], ...] = (
    (0x0A028CD3C0, 18),   # Setup descriptor
    (0x0A028F0878, 8),    # Setup summary callback
    (0x0A028C6110, 18),   # My Menu Add items > Setup descriptor
    (0x42A20D30, 4),      # My Menu Setup bucket count
    (0x42A20D60, 8),      # My Menu forward Setup mapping
    (0x4058D89C, 12),     # My Menu reverse Setup mapping
    (COPY_END_SITE, 8),   # Copy Window 2 endpoint
    (TEXT_SITE, 4),       # Battery text before the existing resolver
    (0x40331AA8, 4),      # Battery compound renderer
)
BATTERY_WINDOW = (0x408E9000, 0x408EC000)


@dataclass(frozen=True)
class Window:
    name: str
    lo: int
    hi: int
    owner: str

    def overlaps(self, other: "Window") -> bool:
        return self.lo < other.hi and other.lo < self.hi

    def as_dict(self) -> dict:
        return {"name": self.name, "owner": self.owner,
                "va_lo": hex(self.lo), "va_hi": hex(self.hi),
                "bytes": self.hi - self.lo}


@dataclass(frozen=True)
class StageSpec:
    index: int
    stage_id: str
    title: str
    status: str  # root | implemented | pending | already_in_root
    windows: Tuple[Window, ...] = ()
    evidence_windows: Tuple[Window, ...] = ()
    shared_sites: Tuple[Tuple[str, int, int], ...] = ()
    required_copy_end: Optional[int] = None
    legacy_copy_end: Optional[int] = None
    builder_ref: str = ""
    interface: str = ""
    notes: str = ""
    alternatives: Tuple[Window, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict:
        return {
            "index": self.index, "id": self.stage_id, "title": self.title,
            "status": self.status,
            "windows": [w.as_dict() for w in self.windows],
            "evidence_windows": [w.as_dict() for w in self.evidence_windows],
            "shared_sites": [{"name": n, "va": hex(v), "bytes": b}
                             for n, v, b in self.shared_sites],
            "required_copy_end": (hex(self.required_copy_end)
                                  if self.required_copy_end is not None else None),
            "legacy_copy_end": (hex(self.legacy_copy_end)
                                if self.legacy_copy_end is not None else None),
            "builder_ref": self.builder_ref, "interface": self.interface,
            "notes": self.notes,
            "alternatives": [w.as_dict() for w in self.alternatives],
        }


def _w(name: str, lo: int, hi: int, owner: str) -> Window:
    return Window(name, lo, hi, owner)


STAGES: Tuple[StageSpec, ...] = (
    StageSpec(
        index=1, stage_id="video-r10", title="Video root merged (892e01af)",
        status="root",
        windows=(
            _w("video-r10-window2-core", 0x408D4000, 0x408D7000, "video-r10"),
            _w("video-r10-badge-block", BADGE_BLOCK[0], BADGE_BLOCK[1], "video-r10"),
            # Log3G10 art cave (0x401EE000..0x401EE540) is intentionally not a
            # root primary window on 892e: it is empty there and owned by the
            # tone-badges stage (evidence window retained on badges stage).
        ),
        shared_sites=(
            ("text_resolver", TEXT_SITE, 4),
            ("window2_copy_end", COPY_END_SITE, 8),
        ),
        required_copy_end=0x408D7000, legacy_copy_end=0x408D7000,
        builder_ref="c301_video/build_zf_final.py (already built; receipt pinned)",
        interface="none (root input, verified by sha256 + CRC residue)",
        notes="Release root. Its build_final.receipt.json is complete=true; "
              "compose-v2 never rebuilds or alters it. The dead RAWQ cave "
              "0x401ffe00..0x401fff34 inside the root image is unowned here and "
              "is claimed by stage 2 (prores-stop)."),
    StageSpec(
        index=2, stage_id="runtime-deadline", title="Fenestra runtime deadline fix (delta)",
        status="implemented",
        windows=(),
        evidence_windows=(
            _w("fenestra-core", 0x401A0000, 0x401E8000, "video-r10"),
        ),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="v2-runtime-r5 lane EG 380f4daa... on 892e01af (delta "
                    "transplanted onto f73e root, ledger-pinned vs 892e; "
                    "lane re-application on f73e pending -- transplant proven "
                    "byte-equal to adopt-as-root construction on 95cb/a327)",
        interface="transplant lane delta vs 892e (148 B excl CRC tail, "
                  "core-confined, receipt-declared sites); copy-end "
                  "unchanged; core otherwise unchanged",
        notes="CRITICAL: without it the four-module card can hit CALL SETUP. "
              "Deadline resample step 11 (budget stash 0x401E7D00, pre-EL0 "
              "NOPs 0x401DF6C0, arm/stub 0x401E7D20/70, store 0x401E7D28)."),
    StageSpec(
        index=3, stage_id="tone-catalog", title="Tone Mode row catalog fix",
        status="implemented",
        windows=(),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="menu-audit-v2-r1 tone-fix-r1 candidate c4b9c293... on "
                    "f73e27fe (pinned delta transplant, builder not re-run)",
        interface="transplant catalog delta vs root (ledger-pinned); Tone row "
                  "label 0x0404->0x0646 @0x439E086C, event tab 0x43A06C28 -> "
                  "(0x403BAAD8, 0x10D), soft-key records; no code/entry changes",
        notes="Restores the Tone Mode row on Video page 0x101 (item 0x3028) "
              "routing to page 0x10E. Disjoint from every later delta "
              "(measured 0 overlap vs runtime/starfix/prores/battery/stills/"
              "burst/popup/HH/tone)."),
    StageSpec(
        index=4, stage_id="starfix", title="Starred-tier label fix (U+2605 suffixes)",
        status="implemented",
        windows=(),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="badges-r1 starfix-a327 (pinned EG 82b5dbee... on "
                    "a32741a2; text-pool delta transplant, builder not re-run)",
        interface="transplant FW-Q pool label delta vs root (ledger-pinned); "
                  "5-byte QM-pool word inside the root Window-2 core is "
                  "integration-shared with the root window (preimage-checked)",
        notes="U+2605 suffix in starred-tier label strings only (no row-flag/"
              "icon-cell change; subpage 0x4D bit0=0 rows draw no icon cell). "
              "Disjoint from tone/HH/burst text+icon sites (measured 0 "
              "overlap vs every later delta)."),
    StageSpec(
        index=5, stage_id="prores-stop", title="ProRes RAW bounded stop",
        status="implemented",
        windows=(_w("prores-stop-rawq-cave", PRORES_CAVE[0], PRORES_CAVE[1],
                    "prores-stop"),),
        shared_sites=(),
        required_copy_end=0x408D7000, legacy_copy_end=0x408D7000,
        builder_ref="c301_prores_stop/apply_prores_stop_fix.py (NOT re-run; "
                    "pinned artifact + receipt delta applied)",
        interface="receipt-verified delta transplant (apply_checked_delta)",
        notes="Trampolines in the dead XIP RAWQ cave; waits "
              "0x40D24A34/0x40D24B48/0x40D25648 rerouted to the synchronized "
              "60 s timeout wait 0x40D311F4; bounded drain at 0x40D26644. "
              "No Window-2 or copy-end change. Extents are disjoint from every "
              "battery extent, so battery preimages match unchanged on this base."),
    StageSpec(
        index=6, stage_id="battery-hud-r9", title="Battery HUD r9 on r10+prores-stop",
        status="implemented",
        windows=(_w("battery-hud-r9", BATTERY_WINDOW[0], BATTERY_WINDOW[1],
                    "battery-hud-r9"),),
        shared_sites=(
            ("text_resolver", TEXT_SITE, 4),
            ("window2_copy_end", COPY_END_SITE, 8),
        ),
        required_copy_end=0x408EC000, legacy_copy_end=0x408EC000,
        builder_ref="c301_battery/build.py lane 'video-r10' (reused verbatim)",
        interface="apply(image, lane, code, symbols, ...) via the existing builder; "
                  "compose-v2 checks its receipt extents, then adopts the image",
        notes="Site extents outside the cave window are pinned in "
              "BATTERY_SITE_EXTENTS; any other extent set is refused. On the "
              "composite root its base is the prores-stop output "
              "(b9815713...), not the bare r10 root; the pinned 6333c176... "
              "artifact is the same delta on the bare root."),
    StageSpec(
        index=7, stage_id="stills-areas", title="Stills APS-H / 2.39:1 / 65:24 (relocated)",
        status="implemented",
        windows=(_w("stills-relocated-cave", STILLS_CAVE[0], STILLS_CAVE[1],
                    "stills-areas"),),
        shared_sites=(
            ("text_resolver", TEXT_SITE, 4),
            ("icon_index", ICON_IDX_SITE, 4),
            ("icon_value", ICON_VAL_SITE, 4),
            ("window2_copy_end", COPY_END_SITE, 8),
        ),
        required_copy_end=0x408E9000, legacy_copy_end=0x408E9000,
        builder_ref="c301_stills/stage.py apply() on the r10 root with CAVE_VA "
                    "relocated to 0x408e4000 (mega pattern; generated + pinned "
                    "d2cd7fb8..., regenerated and re-verified every build)",
        interface="pinned delta transplant with integration-owned shared sites: "
                  "text site -> stills stub, stills stub fallback -> battery stub, "
                  "copy-end = max(previous, 0x408e9000); stub VA, fallback site "
                  "and icon hook VAs are discovered from the artifact and "
                  "asserted against the pinned ledger",
        notes="Relocated cave 0x408e4000..0x408e9000 (used to 0x408e8088), "
              "adjacent below battery and clear of the burst payload span "
              "(ends 0x408e0328). The standalone 0x408d8000 placement is a "
              "rejected alternative: it overlaps burst payload A/B.",
        alternatives=(
            _w("stills-standalone-cave", STILLS_CAVE_STANDALONE[0],
               STILLS_CAVE_STANDALONE[1], "stills-standalone"),
            _w("battery-r6-alias", 0x408E8000, 0x408EC000, "battery-hud-r6"),
        )),
    StageSpec(
        index=8, stage_id="log-fixes", title="Log fixes (in merged root)",
        status="already_in_root",
        windows=(),
        evidence_windows=(_w("log-code-cave", 0x40198000, 0x401A0000, "video-r10"),),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="log-fix-r1 dc312aff merged into stage 1 (video-logfix-r1 "
                    "42cf724b->dc312aff->892e01af); NOT a separate delta",
        interface="verified no-op: stage checks the corrected log stage is "
                  "present in the root (c301log_current_mode at 0x4019b440) "
                  "and writes nothing",
        notes="PINNED_IN_ROOT at 892e01af (chain bfc1ef4e -> e4c9f54d -> "
              "42cf724b -> dc312aff -> 892e01af). Per-tone badges are a "
              "separate pending item (tone_badges pin), not part of this stage."),
    StageSpec(
        index=9, stage_id="native-burst", title="Native burst d3/C20/C25",
        status="implemented",
        windows=(
            _w("burst-payload-a", 0x408D8000, 0x408DA128, "native-burst"),
            _w("burst-payload-b", 0x408DA800, 0x408DCC90, "native-burst"),
            _w("burst-d3-data", 0x408DD000, 0x408DE3C8, "native-burst"),
            _w("burst-local-stub", 0x408DE800, 0x408DE878, "native-burst"),
            _w("burst-global-stub", 0x408DEE00, 0x408DEE98, "native-burst"),
            _w("burst-release-assets", 0x408DF000, 0x408DFD68, "native-burst"),
            _w("burst-release-rows", 0x408DFD68, 0x408E0328, "native-burst"),
            _w("burst-bridges", 0x408E0340, 0x408E04E4, "native-burst"),
            _w("burst-icon-dispatch", ICON_DISPATCH_IDX_VA, ICON_DISPATCH_END,
               "native-burst"),
        ),
        shared_sites=(
            ("text_resolver", TEXT_SITE, 4),
            ("text_resolver_local", TEXT_LOCAL_SITE, 4),
            ("icon_index", ICON_IDX_SITE, 4),
            ("icon_value", ICON_VAL_SITE, 4),
            ("window2_copy_end", COPY_END_SITE, 8),
        ),
        required_copy_end=0x408E3000, legacy_copy_end=0x408E3000,
        builder_ref="c301_burst/build_native.py --quick-release on 55ad3598 "
                    "(pinned EG 02399e2f...; delta transplant, builder not re-run)",
        interface="pinned delta transplant with integration-owned shared sites: "
                  "text -> burst global stub, stub literal -> stills stub; icon "
                  "entries -> compose dispatcher (stills -> burst -> stock body); "
                  "copy-end = max(previous, 0x408e3000)",
        notes="Cave 0x408d8000..0x408e04e4 is clear of relocated stills "
              "(0x408e4000..), battery and HH. Burst icon resolvers replicate "
              "the stock lookup, so entries must go through the dispatcher or "
              "the r10 badge remap is bypassed (see ICON_DISPATCH_*)."),
    StageSpec(
        index=10, stage_id="popup-coverage", title="Popup coverage (C20/C25 9-box + AF Fn)",
        status="implemented",
        windows=(_w("popup-cave", POPUP_CAVE[0], POPUP_CAVE[1], "popup-coverage"),),
        shared_sites=(("window2_copy_end", COPY_END_SITE, 8),),
        required_copy_end=0x408F0000, legacy_copy_end=0x408F0000,
        builder_ref="popup-coverage-r1 quickmenu candidate (relocated EG "
                    "170da4ea...; pinned delta transplant, builder not re-run)",
        interface="pinned delta transplant; copy-end = max(previous, 0x408f0000); "
                  "all resolver/screen/commit/AF sites preimage-verified",
        notes="Relocated cave 0x408ee000..0x408f0000 (used to 0x408efa89), "
              "adjacent above HH window, clear of burst/stills/battery. "
              "Supersedes the 103065c7 candidate whose cave overlapped burst."),
    StageSpec(
        index=11, stage_id="tone-badges", title="Per-tone badge switch (on 2c956)",
        status="implemented",
        windows=(
            _w("tone-code-cave", TONE_CODE_WINDOW[0], TONE_CODE_WINDOW[1], "tone-badges"),
            _w("tone-asset-cave", TONE_ASSET_WINDOW[0], TONE_ASSET_WINDOW[1], "tone-badges"),
        ),
        shared_sites=(
            ("icon_index", ICON_IDX_SITE, 4),
            ("icon_value", ICON_VAL_SITE, 4),
        ),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="tone-badges-r4 build on 2c956f74 (d69e45f4...; cave windows transplanted)",
        interface="transplant code/asset cave windows (entry hooks NOT "
                  "transplanted); dispatcher tone branch "
                  "(built at burst stage) routes 0x0A7C/0x0A7D to tone stubs; "
                  "modes 0/3 miss to stock body via stub replay",
        notes="Entry words stay owned by the compose dispatcher: stills "
              "virtuals -> stills, burst virtuals -> burst, tone ids -> tone "
              "stubs, else stock body (badge hooks preserved). FWQ-verified "
              "per mode/format; visual gates remain with the badge lane."),
    StageSpec(
        index=12, stage_id="hh-depth-sync", title="H/H+ depth + Sync + summary",
        status="implemented",
        windows=(
            _w("hh-native-install", HH_INSTALL_WINDOW[0], HH_INSTALL_WINDOW[1],
               "hh-depth-sync"),
            _w("hh-photo-sibling", HH_RELEASE_WINDOW[0], HH_RELEASE_WINDOW[1],
               "hh-depth-sync"),
        ),
        shared_sites=(
            ("text_resolver", TEXT_SITE, 4),
            ("window2_copy_end", COPY_END_SITE, 8),
        ),
        required_copy_end=0x408EE000, legacy_copy_end=0x408EE000,
        builder_ref="hh-release-v2 (hh_native install + hh_photo sibling on "
                    "55ad3598; pinned EG 09212f89..., delta transplant)",
        interface="pinned delta transplant; text -> HH stub, stub fallthrough "
                  "-> burst global stub; copy-end = max(previous, 0x408ee000). "
                  "Preimages re-verified vs 892e01af (zero delta offsets differ)",
        notes="Commit writes stock compression 0x06000409 (14-bit->1, "
              "12-bit/Auto->4, Sync->no write); carrier 0x06000412 with "
              "SNOR_SAVE; Sync gate carrier 4 == carrier 1 for H/H+. Parent "
              "summary stub 0x408EDA00 via vtable[-1] slot 0x0A028EA338: it "
              "calls the stock summary first and sets row value/icon fields "
              "directly (no icon-entry hook), so it composes with the icon "
              "dispatcher. LIMITATION (documented): My Menu non-enrollable "
              "-- items 0x46A0..0x46A4 are absent from the My Menu catalog "
              "and pages 0x1B/0x1E3 are not in the My Menu bucket, so H/H+ "
              "depth rows cannot be enrolled in My Menu (menu-page path only).",
        alternatives=()),
    StageSpec(
        index=13, stage_id="badges-log3g10", title="Badges / Log3G10 artwork",
        status="already_in_root",
        windows=(),
        evidence_windows=(
            _w("video-r10-badge-block", BADGE_BLOCK[0], BADGE_BLOCK[1], "video-r10"),
            _w("video-r10-log3g10-art", LOG3G10_ART_CAVE[0], LOG3G10_ART_CAVE[1], "video-r10"),
        ),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="c301_badges/build.py + c301_video/merged/badges.py",
        interface="verified no-op: stage checks the quality badge block/hooks "
                  "are present and writes nothing; Log3G10 art cave state is "
                  "recorded (empty on 892e pending tone-badge stage)",
        notes="Quality remapper already in root (diff_bytes_vs_base=0 on the "
              "badges-lane receipt; block byte-identical on 892e). Log3G10 "
              "artwork: baked PNGs on 55ad/eeb roots, intentionally absent "
              "on 892e (stock N-LOG badge) pending tone-badge rebuild."),
    StageSpec(
        index=14, stage_id="tone-visibility", title="Tone row visibility override",
        status="implemented",
        windows=(),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="menu-audit-v2-r1 tone-fix-r2 candidate 41806fb4... on "
                    "r23 composite (pinned word transplant, builder not re-run)",
        interface="transplant the single word at 0x4057CDF8 "
                  "(cset w1,eq -> mov w1,#1) + CRC reseal; forces the warm "
                  "enabled Tone template (icon 0x125C) for every ft with a "
                  "Tone page; page binding 0x10E intact",
        notes="Built on r23 composite 99a6b12d (already carries tone-catalog "
              "c4b9c293); diff vs r23 is exactly this word + CRC tail. "
              "Disjoint from every lane cave/delta (measured)."),
    StageSpec(
        index=15, stage_id="tone-rowfix", title="Tone row list-build fix",
        status="implemented",
        windows=(),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="menu-audit-v2-r1 tone-fix-r3 candidate 1e3a2d7b... on "
                    "r24 composite (pinned 7-byte transplant, builder not re-run)",
        interface="transplant row-record delta vs r24 (help/long-label -> "
                  "0xFFFF, class -> 0x10104D; icon kept 0x133B) + CRC reseal; "
                  "reproduces candidate byte-for-byte (asserted)",
        notes="Root cause: r24 Tone row carried toggle-class fields, so the "
              "list builder dropped it; fields now clone the stock photo "
              "Tone parent donor. Emulator discriminator: find_row(0x3028) "
              "null on r24 vs non-null here proves build-time exclusion "
              "fixed; if non-null but invisible, next suspects are icon "
              "0x133B->0 and setter cell fields +0xD0/+0xD8/+0xE0."),
    StageSpec(
        index=16, stage_id="tone-visibility-fix", title="Tone visibility setter fix",
        status="implemented",
        windows=(
            _w("tone-visibility-cave", VISFIX_CAVE_WINDOW[0], VISFIX_CAVE_WINDOW[1],
               "tone-visibility-fix"),
        ),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="menu-audit-v2-r1 tone-fix-r7 candidate 9da1b3cf... on "
                    "r26 composite (corrected cave sequence; pinned transplant)",
        interface="transplant cave+call-site+icon delta vs r24 composite "
                  "(ledger-pinned); reproduces candidate byte-for-byte; "
                  "cave calls real visibility setter 0x403BA948 + visible "
                  "thunk 0x403FB8C0 for item 0x3028",
        notes="Expected readback [widget+0x28]=1, [widget+0x29]=1, RAM byte 0 "
              "(emulator lane verifies on exact composite). Icon word at "
              "row+0x14 cleared to 0 by lane candidate (measured in diff)."),
    StageSpec(
        index=17, stage_id="tone-enter-binding", title="Tone enter binding fix",
        status="implemented",
        windows=(),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="menu-audit-v2-r1 tone-fix-r8 candidate 817181dd... on "
                    "r26 composite (pinned 7-byte transplant, builder not re-run)",
        interface="transplant 7-byte delta vs r26 (slot2 key 0x2C6->0x2B4, "
                  "slot2 getter 0x403BAB94->0, slot3 key 0xAC->0x2D7) + CRC "
                  "reseal; reproduces candidate byte-for-byte (asserted)",
        notes="Handler 0x403BAAD8 is a bare ret; navigation dispatches by "
              "slot-key match and our tab retained toggle keys/getter, so "
              "OK/RIGHT could not open page 0x10E. Emulator verifies OK/"
              "RIGHT opens Tone page 0x10E + tone rows/commit/reopen."),
    StageSpec(
        index=18, stage_id="tone-lut-registration", title="Tone LUT registration fix",
        status="implemented",
        windows=(
            _w("tone-lut-cave", LUT_CAVE_WINDOW[0], LUT_CAVE_WINDOW[1],
               "tone-lut-registration"),
        ),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="menu-audit-v2-r1 tone-fix-r10 candidate fcad0662... on "
                    "r26 composite (pinned delta transplant, builder not re-run)",
        interface="transplant LUT+head+count+slots7-10 donor delta vs r27 "
                  "composite (ledger-pinned); reproduces candidate "
                  "byte-for-byte; head MOVZ/MOVK decodes x1=0x4019C284, "
                  "count 29->30",
        notes="Relocates the 29-entry {pagefield,item} LUT 0x42A1EE08 to "
              "cave 0x4019C284 (240 B, zero-run preimage verified) and "
              "appends {0x10D,0x3028} (Tone page registration). Carries "
              "r8 slots 7-10 donor words missing on r27. Emulator "
              "verifies page opens on exact composite."),
    StageSpec(
        index=19, stage_id="tone-exposure-revert", title="Tone exposure revert to stock",
        status="implemented",
        windows=(),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="menu-audit-v2-r1 tone-fix-r13 candidate 6f7ce980... on "
                    "r27 composite (pinned inverse delta, builder not re-run)",
        interface="transplant inverse delta vs r28 composite (ledger-pinned); "
                  "reproduces candidate byte-for-byte; restores stock hidden "
                  "Tone template (gate cset, stock call, caves zeroed, LUT "
                  "head/count restored, row/tab stock)",
        notes="NET REVERT of stages tone-catalog, tone-visibility, "
              "tone-rowfix, tone-visibility-fix, tone-enter-binding, "
              "tone-lut-registration: every extent restored to its "
              "pre-exposure (stock) bytes (measured). Tone badges, HH, "
              "starfix, Log and all other lanes kept. Video menu has no "
              "Tone row (stock); file-type slot5 RIGHT path (pf 0x10D -> "
              "page 0x10E) stock-intact, emulator-verified per format."),
    StageSpec(
        index=20, stage_id="release-cmp-fix", title="Release mode resolver bound fix (C20)",
        status="implemented",
        windows=(),
        shared_sites=(),
        required_copy_end=None, legacy_copy_end=None,
        builder_ref="menu-audit-v2-r1 tone-fix-r18 candidate da8a2bae... on "
                    "6f7ce980 (pinned 1-byte transplant, builder not re-run)",
        interface="transplant resolver-bound word at 0x405FD6B0 "
                  "(cmp w8,#9 -> cmp w0,#9; 1 differing byte) + CRC reseal; "
                  "reproduces candidate byte-for-byte (asserted)",
        notes="Burst page-0x86 current-value resolver bound: the wrong "
              "register (w8) caused an unbounded scan and the UI hang at "
              "Photo menu Release mode idx34. Word sits inside a "
              "native-burst extent by design (corrects the burst bound), "
              "in no cave window (measured). Emulator re-tests Photo "
              "menu -> Release mode idx34 -> page 0x86 nine rows."),
)


STAGE_BY_ID: Dict[str, StageSpec] = {s.stage_id: s for s in STAGES}
STAGE_ORDER: List[str] = [s.stage_id for s in STAGES]
PENDING_IDS: List[str] = [s.stage_id for s in STAGES if s.status == "pending"]
IMPLEMENTED_IDS: List[str] = [s.stage_id for s in STAGES
                              if s.status in ("root", "implemented", "already_in_root")]


def active_windows() -> List[Window]:
    """Primary windows of applied stages (root/implemented) only.

    Pending-stage windows are declared intentions, not occupied bytes; an
    overlap between a pending window and an applied one is a reported
    conflict (see ``pending_overlaps_vs_applied``), not a plan failure,
    until the pending stage is actually applied.
    """
    out: List[Window] = []
    for stage in STAGES:
        if stage.status in ("root", "implemented"):
            out.extend(stage.windows)
    return out


def all_windows() -> List[Window]:
    out: List[Window] = []
    for stage in STAGES:
        out.extend(stage.windows)
    return out


def pending_overlaps_vs_applied() -> List[dict]:
    applied = active_windows()
    found = []
    for stage in STAGES:
        if stage.status != "pending":
            continue
        for w in stage.windows:
            for a in applied:
                if a.owner != w.owner and a.overlaps(w):
                    found.append({
                        "id": f"pending-overlap:{a.name}/{w.name}",
                        "stages": [a.owner, w.owner],
                        "applied": a.as_dict(), "pending": w.as_dict(),
                        "overlap_lo": hex(max(a.lo, w.lo)),
                        "overlap_hi": hex(min(a.hi, w.hi)),
                    })
    return found


def cross_owner_overlaps(windows: List[Window]) -> List[dict]:
    """Overlaps between windows of different owners (nesting by one owner OK)."""
    found = []
    for i, a in enumerate(windows):
        for b in windows[i + 1:]:
            if a.owner != b.owner and a.overlaps(b):
                found.append({
                    "a": a.as_dict(), "b": b.as_dict(),
                    "overlap_lo": hex(max(a.lo, b.lo)),
                    "overlap_hi": hex(min(a.hi, b.hi)),
                })
    return found


def shared_site_claims() -> Dict[str, List[str]]:
    claims: Dict[str, List[str]] = {}
    for stage in STAGES:
        for name, va, size in stage.shared_sites:
            claims.setdefault(f"{name}@{va:#x}+{size}", []).append(stage.stage_id)
    return claims


def detect_conflicts() -> List[dict]:
    """Programmatically detected ledger conflicts (evidence, not prose)."""
    conflicts: List[dict] = []

    for name, owners in sorted(shared_site_claims().items()):
        if len(owners) > 1:
            conflicts.append({
                "id": f"shared-site:{name}", "kind": "shared_site_multi_claim",
                "stages": owners, "detail": name,
                "resolution": "integration-owned site: the later stage must chain "
                              "to the earlier owner (battery already accepts the "
                              "mega dispatcher 0x408e3000 as text fallback); a raw "
                              "byte transplant would silently revert the earlier lane"})

    # Legacy builders write an absolute copy-end; sequential compose is monotonic.
    running = 0
    for stage in STAGES:
        if stage.status in ("root", "implemented") and stage.required_copy_end:
            running = max(running, stage.required_copy_end)
        if stage.legacy_copy_end is not None and stage.legacy_copy_end < running:
            conflicts.append({
                "id": f"copy-end-shrink:{stage.stage_id}",
                "kind": "boot_copy_endpoint_shortfall",
                "stages": [stage.stage_id],
                "detail": f"legacy builder ends Window-2 at {stage.legacy_copy_end:#x} "
                          f"< current endpoint {running:#x}",
                "resolution": "never shrink 0x41147d80: each stage takes "
                              "max(previous_endpoint, required_copy_end); final "
                              "endpoint is the max over all stages"})

    # Pending windows that collide with already-applied windows: the pending
    # stage cannot land at its declared placement until this is resolved.
    for po in pending_overlaps_vs_applied():
        conflicts.append({
            "id": po["id"], "kind": "pending_vs_applied_window_overlap",
            "stages": po["stages"],
            "detail": f"{po['pending']['name']} {po['pending']['va_lo']}"
                      f"..{po['pending']['va_hi']} (pending) overlaps "
                      f"{po['applied']['name']} {po['applied']['va_lo']}"
                      f"..{po['applied']['va_hi']} (applied) at "
                      f"{po['overlap_lo']}..{po['overlap_hi']}",
            "resolution": "relocate one side before applying the pending stage "
                          "(for stills-vs-burst: relocate stills to "
                          "0x408e4000 per the mega pattern, or move the burst "
                          "payloads); the builder hard-fails if both are applied"})

    # Declared alternatives that overlap a primary window of another owner.
    primaries = all_windows()
    seen_alts: List[Window] = []
    for stage in STAGES:
        for alt in stage.alternatives:
            seen_alts.append(alt)
    for i, alt in enumerate(seen_alts):
        for other in primaries + seen_alts[i + 1:]:
            if alt.owner != other.owner and alt.overlaps(other):
                conflicts.append({
                    "id": f"alternative-overlap:{alt.name}/{other.name}",
                    "kind": "alternative_placement_overlap",
                    "stages": [alt.owner, other.owner],
                    "detail": f"{alt.name} {alt.lo:#x}..{alt.hi:#x} overlaps "
                              f"{other.name} {other.lo:#x}..{other.hi:#x} "
                              f"at {max(alt.lo, other.lo):#x}..{min(alt.hi, other.hi):#x}",
                    "resolution": "alternative placement rejected for the composite; "
                                  "only the primary (relocated/sibling/r9) window is used"})

    # The two H/H+ implementations: same UI, disjoint bytes, never both.
    conflicts.append({
        "id": "hh-dual-implementation", "kind": "duplicate_implementation",
        "stages": ["hh-depth-sync", "hh-native-alt"],
        "detail": "superseded concern: the published HH lane integrates the "
                  "hh_native install window (0x408d7000..0x408d8000) with the "
                  "hh_photo sibling release window (0x408ec000..0x408ee000) "
                  "as one design; the old in-place block at 0x408e0800 remains "
                  "unapplied and must not be added as a second HH stage",
        "resolution": "integrated design accepted as-is (lane tests 16 OK); "
                      "ledger keeps the 0x408e0800 block reserved/unapplied"})

    conflicts.append({
        "id": "prores-stop-dead-rawq-cave", "kind": "cave_reuse",
        "stages": ["video-r10", "prores-stop", "log-fixes"],
        "detail": "stage 2 repurposes the root's dead RAWQ cave "
                  "0x401ffe00..0x401fff34 (308 bytes used; no b/bl targets it "
                  "in the root). It is disjoint from the log cave "
                  "0x40198000..0x401a0000 and from every Window-2 window; "
                  "the root's own RAWQ hooks use Window-2 native copies",
        "resolution": "ownership of 0x401ffe00..0x401fff34 transfers to "
                      "prores-stop in the ledger; any future lane that "
                      "re-enables the RAWQ block must relocate it"})

    conflicts.append({
        "id": "badge-hooks-inside-icon-accessors", "kind": "shared_site_nesting",
        "stages": ["video-r10", "native-burst", "stills-areas"],
        "detail": "r10 hooks the inside of the icon accessors "
                  "(0x40338a5c/0x40338b1c/0x40338ac8 -> badge block 0x408d5200); "
                  "mega/burst/stills hook the accessor entries "
                  "(0x40338a1c/0x40338aec). Entry stubs must fall through to the "
                  "stock accessor body so the r10 badge words still execute",
        "resolution": "preserve the three r10 badge words verbatim; the burst "
                      "stage's icon dispatcher (0x408e3100) routes stock ids "
                      "back into the stock accessor body so the badge hooks "
                      "still execute; stage 8 re-checks the words"})

    return conflicts


def pin_stability() -> dict:
    """Per-stage pin stability.  The composite is final only when every
    stage pin is stable; battery is provisional (lane still moving) and
    log/burst/HH have no pins yet (pending)."""
    return {
        "video_r10": {"status": "PINNED_CURRENT_SOURCE_REPRODUCIBLE",
                      "sha256": ROOT_SHA256,
                      "sha256_superseded": ROOT_SHA256_SUPERSEDED,
                      "source_identity": VIDEO_SOURCE_IDENTITY},
        "runtime_deadline": {"status": "PINNED_DELTA", "sha256": RUNTIME_SHA256,
                             "applied_onto_root": ROOT_SHA256},
        "starfix": {"status": "PINNED_ON_2C956", "sha256": STARFIX_SHA256},        "tone_catalog": {"status": "PINNED_ON_F73E", "sha256": CATALOG_SHA256},

        "prores_stop": {"status": "PINNED", "sha256": PRORES_SHA256},
        "battery_hud_r9": {
            "status": BATTERY_PIN_STATUS, "sha256_pinned": BATTERY_SHA256,
            "sha256_superseded": BATTERY_SHA256_SUPERSEDED,
            "note": "lane artifact has moved twice (6333c176 -> b25f4558) and a "
                    "carrier-alias fix is pending; builder verifies this pin "
                    "on every build and records the hash actually used here "
                    "per receipt; deliberate re-pin required on drift"},
        "stills_areas": {"status": "PINNED_RELOCATED", "sha256": STILLS_SHA256,
                         "cave": [hex(STILLS_CAVE[0]), hex(STILLS_CAVE[1])]},
        "log_fixes": {"status": "PINNED_IN_ROOT", "sha256": ROOT_SHA256,
                      "log_stage_sha256": LOG_STAGE_CANDIDATE_SHA256,
                      "candidate_note": LOG_STAGE_CANDIDATE_NOTE},
        "native_burst": {"status": "PINNED", "sha256": BURST_SHA256},
        "hh_depth_sync": {"status": "PINNED", "sha256": HH_SHA256},
        "badges_log3g10": {"status": "PINNED_ALREADY_IN_ROOT", "sha256": ROOT_SHA256},
        "tone_badges": {"status": "PENDING_BADGE_REBUILD_ON_F73E", "sha256": None,
        "tone_visibility": {"status": "PINNED_ON_R23", "sha256": VISIBILITY_SHA256},        "tone_rowfix": {"status": "PINNED_ON_R24", "sha256": ROWFIX_SHA256},        "tone_visibility_fix": {"status": "PINNED_ON_R24", "sha256": VISFIX_SHA256},
        "tone_enter_binding": {"status": "PINNED_ON_R26", "sha256": ENTERFIX_SHA256},
        "tone_lut_registration": {"status": "PINNED_ON_R27", "sha256": LUT_SHA256},
        "tone_exposure_revert": {"status": "PINNED_ON_R28", "sha256": REVERT_SHA256},
        "release_cmp_fix": {"status": "PINNED_ON_6F7CE980", "sha256": CMPFIX_SHA256},


                        "candidate_sha256_recorded": TONE_SHA256,
                        "candidate_note": "on a327/2c956; current_mode shifted on f73e, rebuild owed"},

        "popup_coverage": {"status": "PINNED_RELOCATED", "sha256": POPUP_SHA256,
                           "candidate_sha256_superseded": POPUP_CANDIDATE_SHA256,
                           "cave": [hex(POPUP_CAVE[0]), hex(POPUP_CAVE[1])]},
        "qemu_boot_gate": QEMU_BOOT_GATE,
        "composite_final": False,
        "composite_unfinal_reasons": [
            "QEMU boot gate PASS bound to da8a2bae (tone-fix-r18 emulator "
            "emulator evidence); acceptance items below remain "
            "unproven on this hash (tone page hardware-only, battery "
            "reopen/OFF on r23 only, C20/C25 screenshots, burst/popup/"
            "stills captures, persistence, admission/flashing)",
            "runtime deadline delta applied+verified (148 B excl tail, "
            "core-confined); runtime-root re-adoption pending lane publish",
            "battery pin final (3b2f7b11, carrier-alias fix landed; "
            "census-asserted); composite_final stays False pending "
            "parent release/QEMU gates, not pin instability",
            "tone badges integrated on 2c956 (d69e45f4); visual/QEMU gates "
            "still owed by badge lane (not a pin instability)",
            "hh-depth-sync integrated; QEMU/hardware gates remain with lane "
            "(not a pin instability)",
        ],
    }


def plan_dict() -> dict:
    overlaps = cross_owner_overlaps(active_windows())
    return {
        "stage_order": list(STAGE_ORDER),
        "stages": [s.as_dict() for s in STAGES],
        "active_windows_disjoint_cross_owner": not overlaps,
        "active_window_overlaps": overlaps,
        "pending_window_overlaps_vs_applied": pending_overlaps_vs_applied(),
        "pin_stability": pin_stability(),
        "composite_final": False,
        "shared_site_claims": {k: v for k, v in sorted(shared_site_claims().items())},
        "conflicts_detected": detect_conflicts(),
        "pending_stages": list(PENDING_IDS),
        "implemented_stages": [s.stage_id for s in STAGES
                               if s.status != "pending"],
        "copy_end_progression_required": [
            {"stage": s.stage_id, "required_copy_end": hex(s.required_copy_end)}
            for s in STAGES if s.required_copy_end is not None],
        "final_required_copy_end": hex(max(
            s.required_copy_end for s in STAGES if s.required_copy_end is not None)),
    }
