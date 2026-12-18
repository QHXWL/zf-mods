# Feature matrix

Status applies to the artifacts named in [Building](BUILDING.md), not to
older experiments. **Buildable** means a reviewed preset recipe exists.
**Blocked** means the catalog refuses the selection. **Test owed** means an
implementation exists in the candidate but the named evidence has not been
produced for the exact artifact.

Evidence levels are kept separate: source, host/static, emulator,
physical camera on a named artifact, normal update admission, and actual
installation. An emulator result is not recording evidence.

Final candidate (default full route): preset `fenestra-v2-compose-final`,
package
`88fe53ee01af769f62cdf77d7eceaeb241662da2a64e19c6d07c508c7abbd1fa`, EG
`da8a2bae15c237537a8a228fb12fc6640eb2fce1dd80ba03e81e7b31ba897680`
(79,144,343 bytes), body
`21bb9aff6f8cb5dcbe2203fc6e2c34d679cabe3537b1b15e520ed2175bef587a`,
recipe
`0bc22c5174bab91a4677e1e0e2d6f21b71bb88512cda4f5ef9c09f75b258a8e5`
(723 extents). Offline verification PASS including the operator-supplied
package-digest check. Emulator boot gate PASS bound to this exact EG (r33 receipt gate
statement; no bypass). This EG differs from predecessor
`6f7ce980…7dbe5` by exactly 3 bytes (stage-20 `cmp w0,#9` fix + CRC
tail), so the H/H+ and battery window proofs transfer by byte
identity.
Star pages PASS on predecessor `c3fd6908…57209` with the same
byte-identical starfix stage. The remaining gates in
[Known limits](KNOWN-LIMITS.md) remain open on this artifact.

## Presets

| Preset | Status | Contents |
| --- | --- | --- |
| `fenestra-v2-compose-final` | Buildable (**default**) | Fenestra v2 runtime + 29-language unlock + video root and all composed stages (see stage table) |
| `language-29-only` | Buildable | 29-language unlock only |
| `fenestra-v2-language` | Buildable | Fenestra v2 runtime fixes + 29-language unlock |
| `fenestra-v2-video-phase1` | Buildable | Default-runtime contents plus baked N-RAW/Open Gate, ProRes 422, ProRes RAW and calibrated Log3G10 paths |
| `nraw-open-gate` | **Blocked** as a standalone selection | Included only inside fixed presets |
| `prores-422` | **Blocked** as a standalone selection | Included only inside fixed presets |
| `prores-raw` | **Blocked** as a standalone selection | Included only inside fixed presets |
| `log3g10` | **Blocked** as a standalone selection | Baked global Log3G10 only, inside fixed presets |
| `nloader` | **Blocked** | No reviewed stock-to-package recipe |
| `fenestra-nloader` | **Blocked** | Runtime coexistence not implemented |
| `hplus-12bit` | **Blocked** as a standalone selection | Depth stage composed into the final preset only |
| `native-burst` | **Blocked** as a standalone selection | Burst stage composed into the final preset only |
| `per-format-log` | **Blocked** | Per-format log submenus not a buildable selection; tone-page reachability is hardware-verification-only |
| `still-crops` | **Blocked** as a standalone selection | Still-area stage composed into the final preset only |

No reviewed multi-preset combination exists in the catalog, so arbitrary
feature selection refuses to build.

## Composed stages in the final preset (20 stages)

| # | Stage | Result | Evidence level and remaining work |
| --- | --- | --- | --- |
| 1 | Video root (merged r10 lineage) | In candidate root | Source/static: N-RAW/Open Gate, ProRes 422/RAW and Log paths; exact-artifact recording owed |
| 2 | Runtime deadline fix | Implemented (delta) | Source/static + emulator boot gate on exact EG |
| 3 | Tone catalog | Implemented, net-reverted by stage 19 | Source/static; stock bytes restored |
| 4 | Star labels | Implemented | Emulator PASS on predecessor `c3fd6908…57209` (`r20-stars/66,83,97` screenshots); stage byte-identical here; not re-captured on this EG |
| 5 | ProRes RAW bounded stop | Implemented | Source/static; exact-artifact buffer-full recording owed |
| 6 | Battery HUD stage | Implemented | ON **emulator PASS** on predecessor `6f7ce980…` (carrier 0→1 OCR+readback), carried by byte identity (battery window unchanged by the 3-byte diff); reopen/OFF **hardware-verification-only**. Bench in [Known limits](KNOWN-LIMITS.md) gate 2 |
| 7 | Still areas | Implemented | Source/static; visual captures on this EG owed |
| 8 | Log fixes | In candidate root | Source/static + emulator lineage |
| 9 | Native burst | Implemented | Row presence **proven** on predecessor (descriptor dump, unchanged here): Release mode idx34 after Flash mode idx33; QEMU clamp at idx33 reproduced on stock control (harness limitation, row/page bytes correct); picker/commit **hardware-verification-only**. Bench in [Known limits](KNOWN-LIMITS.md) gate 3 |
| 10 | Burst popups | Implemented | Source/static; screenshot proof owed |
| 11 | Tone badges | Implemented (dispatcher branch) | Source/static; tone-page reachability **hardware-verification-only** (classifier state synthesis insufficient; stock slot5/9 pf=0x10D → 0x10E, hook 0x4019AEC0 intact). Bench in [Known limits](KNOWN-LIMITS.md) gate 1 |
| 12 | H/H+ depth + Sync | Implemented | Emulator PASS on predecessor, transferred by byte identity (H/H+ window unchanged): four empty cells, Sync 4, compression untouched, reopen; row at descriptor idx12; 12/14-bit legs r23-proven; My Menu enrolment unsupported |
| 13 | Badge / Log3G10 artwork | Already in root (no-op stage) | Host/static byte identity verified |
| 14–18 | Tone visibility / rowfix / enter-binding / LUT registration | Implemented, net-reverted by stage 19 | Source/static; stock bytes restored |
| 19 | Tone exposure revert | Implemented | Source/static asserts: Tone row absent (stock), tone spans byte-equal to stock root |
| 20 | Release cmp fix | Implemented | Real `cmp w0,#9` fix (1 byte @0x405FD6B1 + CRC tail; whole-EG diff vs predecessor is exactly these 3 bytes). Bound-fix for the burst page-0x86 resolver (wrong-register unbounded scan) |

## Video features inside the final and phase-1 presets

| Feature | Result | Evidence and remaining work |
| --- | --- | --- |
| 4.0K FX/DX N-RAW 24/25/30p | Implemented in preset; exact-artifact test owed | Physical clips exist for an older artifact only; repeat all rates and tiers on the final artifact. Star page PASS on predecessor (same starfix stage) |
| 4K 3:2 Open Gate N-RAW | Implemented in preset; exact-artifact test owed | Older-artifact physical clips only; repeat on the final artifact |
| N-RAW High/Fine/Normal/Basic | Implemented in preset | Fine is 2.0 bpp. Persistence and encoder agreement on the exact artifact still owed |
| 6K 16:9 and 6K 3:2 N-RAW | **Not promoted** | Menu/static definitions only; no end-to-end recording evidence |
| High-rate DX N-RAW 50/60p; DX FHD 100/120p | **Blocked / not exposed** | No validated sensor/encoder/clip path |
| ProRes 422 HQ/422/LT/Proxy | Implemented in preset; exact-artifact test owed | Label order corrected to HQ / 422 / LT / Proxy. Star page PASS on predecessor `c3fd6908…57209` (`r20-stars/66-q422stars.png`, same stage); encoder clips on the exact artifact still owed |
| ProRes 422 Open Gate | **Blocked / not exposed** | No qualified encode path |
| ProRes RAW Standard/HQ | Implemented in preset; exact-artifact test owed | Older-artifact camera clips only; repeat the full FX/DX/3:2 matrix on the final artifact. Star page PASS on predecessor (same stage) |
| ProRes RAW black pedestal | Source/static fix in preset; test owed | Exact-artifact lens-cap and scene clips still owed |
| ProRes RAW buffer-full finalisation | Source/static fix in preset; test owed | Exact-artifact buffer-full recording still owed |
| Calibrated Log3G10 (baked) | Implemented in preset | Global replacement in the log position, with Log3G10 badge. Tone exposure is reverted to stock in the final candidate; per-format submenus are a separate, blocked selection and tone-page reachability is hardware-verification-only |
| H.265 scaled tiers; H.265 Open Gate; 6K H.265 | **Not in buildable presets** | No qualified recording implementation packaged |
| Dual-slot RAW video | **Blocked / not exposed** | No qualified pairing, overflow, or backup evidence |

## Stills, display and utilities

| Feature | Result | Evidence and remaining work |
| --- | --- | --- |
| 29-language menu | In all buildable presets | Local integrity and emulator lineage; camera admission and installation are separate, unproven steps |
| Native burst / d3 pre-capture / C20 / C25 | Composed into final preset; row present, picker **hardware-only** | Descriptor dump on exact EG proves Release mode row idx34 wired (scroll stalled idx33 on input loss, not missing row); no picker screenshot on any image. Bench (Known limits gate 3): Photo menu → Release mode → C20/C25 picker + 9-box i-menu screenshots, persistence on reopen, burst capture frame count |
| H/H+ RAW depth selector | Composed into final preset; page/Sync **PASS** (transferred) | Emulator PASS on predecessor `6f7ce980…` (screenshots + carrier readbacks), carried by byte identity (HH window unchanged by 3-byte diff); idx12; 12/14-bit legs r23-proven; standalone selection blocked |
| Still image areas (APS-H, 2.39:1, 65:24, others) | Composed into final preset; acceptance owed | Source/static in candidate; standalone selection blocked; captured-file evidence owed |
| SDR HEIF format choice | **Blocked** | Stock path unchanged |
| Pixel-shift merge | **Blocked** | No Zf implementation in this release |
| Firmware battery-percentage toggle | Composed HUD stage in final preset; ON proven (transferred), reopen/OFF **hardware-only** | ON emulator PASS on predecessor (carrier 0→1 OCR+readback), carried by byte identity; reopen/OFF hardware-verification-only (MENU contact). Bench (Known limits gate 2): reopen shows ON/carrier 1, toggle back OFF/carrier 0. The card's battery feature is the `zf-battery` module |
| Battery percentage HUD module | In four-module card | Module page and pinned hash in [Using](USING.md); exact-card combined testing still owed |
| Top display module | In four-module card | Module page and pinned hash in [Using](USING.md); exact-card combined testing still owed |
| Loader applications | **Blocked / not in card** | No reviewed package |
| Black level (stills) | Stock-handled; no control | Stills black handling stays stock; crop black remains out of scope |
| R3D file type | **Not exposed** | Research candidate only; no recorder path in this release |

## Release gates still open

For the final artifact: tone-page reachability, battery reopen/OFF
(battery ON itself is emulator PASS on this EG),
and C20/C25 picker/i-menu are **hardware-verification-only** (emulator
input model cannot hold menu contact / classify submenu state; exact
bench procedures in [Known limits](KNOWN-LIMITS.md) gates 1–3),
burst/popup/stills visual captures on this EG, cold-boot
persistence (including battery persistence on hardware), encoder/file
agreement for every exposed row, buffer-full recordings,
playback/proxy/transfer checks, normal update admission, and actual
installation. None of these is claimed by this release. Physical testing
requires separate authorisation and must name the exact artifact hash it
tested.
