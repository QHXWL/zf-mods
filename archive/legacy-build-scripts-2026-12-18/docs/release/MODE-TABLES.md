# Mode and quality tables

These tables define the modes and bitrate budgets implemented in the
final and phase-1 candidates. They are **not** blanket recording support:
actual support requires the exact-artifact tests in
[Feature matrix](FEATURE-MATRIX.md). Rates are RAW-only at 29.97p unless
stated and exclude proxy, audio, and container overhead.

The tables apply to the fixed `fenestra-v2-compose-final` (default full
route) and `fenestra-v2-video-phase1` presets. The `fenestra-v2-language`
and language-only presets contain none of these video modes.

## N-RAW

Exposed rates are 24/25/29.97p. Encoded Fine is 2.0 bits per pixel;
planning-table values around it are not the encoded budget.

| Family | Coded / active geometry | High | Fine | Normal | Basic | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 4.0K FX | 4040×2276 / 4032×2268 | 3.0 bpp, 103.38 MB/s | 2.0, 68.93 | 1.5, 51.71 | 1.0, 34.48 | Older-artifact evidence; exact-artifact retest owed |
| 4.0K DX | 3996×2248 / 3984×2240 | 3.0, 101.00 | 2.0, 67.35 | 1.5, 50.51 | 1.0, 33.70 | Definitions only; row clips owed |
| 4K 3:2 Open Gate | 4040×2692 / 4032×2688 | 3.0, 122.27 | 2.0, 81.53 | 1.5, 61.15 | 1.0, 40.79 | Older-artifact evidence; exact-artifact retest owed |
| 6K 16:9 | 6048×3402 | 3.0, 232.29 | 2.0, 154.87 | 1.5, 116.16 | 1.0, 77.46 | **Not promoted** — no end-to-end clip |
| 6K 3:2 Open Gate | 6048×4032 | 2.5 cap, 229.33 | 2.0, 183.48 | 1.5, 137.61 | 1.0, 91.76 | **Not promoted** — Basic 24/25p bench first |

Ring checks:

- Usable N-RAW slot: 7,762,432 bytes.
- 6K 3:2 High at 3.0 bpp would need 9,181,952 bytes and overflows; the
  2.5 bpp cap needs 7,651,840 bytes and leaves 110,592 bytes.
- 6K 16:9 High needs 7,750,656 bytes and leaves 11,776 bytes. Fitting the
  ring is not recording qualification.
- V90 is a sustained-minimum card rating, not a guarantee for every card
  or mode. Ring depth is not a fixed clip-duration promise.

DX N-RAW at 50/60p, DX full-HD at 100/120p, and full-height 3:2 at 50/60p
are not exposed as supported.

## ProRes 422

| Quality | FourCC | Encoder type | UHD 29.97p planning rate | Native label | Badge |
| --- | --- | ---: | --- | --- | --- |
| HQ | `apch` | 0 | 128.45 MB/s | ProRes 422 HQ | Starred |
| 422 | `apcn` | 1 | 85.83 MB/s | ProRes 422 | Starred |
| LT | `apcs` | 2 | 59.55 MB/s | ProRes 422 LT | Plain |
| Proxy | `apco` | 3 | 26.27 MB/s | ProRes 422 Proxy | Plain |

The label order is HQ / 422 / LT / Proxy. Older pre-menu artifacts have
physical receipts for all four grades; the exact current artifact must
repeat them. UHD 50/60p is DX-only; full-HD 100/120p is FX-only.
ProRes 422 Open Gate is not exposed. Star pages PASS on predecessor EG `c3fd6908…57209` with the same byte-identical starfix stage (`r20-stars/66-q422stars.png`) (see [Known limits](KNOWN-LIMITS.md)).

## ProRes RAW

| Quality | FourCC | Encoder type | Measured behaviour on older artifacts | Native label | Badge |
| --- | --- | ---: | --- | --- | --- |
| Standard | `aprn` | 5 | About 43.5 MB/s in the cited FX clip | ProRes RAW Standard | Plain |
| HQ | `aprh` | 4 | Content/card-dependent, roughly 72–111+ MB/s; buffer-limited clips observed | ProRes RAW HQ | Starred |

Initial geometries are FX 4032×2268, DX 3984×2240, and 4032×2688 3:2 at
24/25/29.97p, but only specific older FX clips have passing fixed-path
evidence. DX, Open Gate, and other rates need actual clips on the exact
artifact. Do not turn observed clip lengths into duration promises.

Black-pedestal correction, bounded stop finalisation, and buffer-full
behaviour are part of the candidate's pinned source/static fixes;
exact-artifact recordings through both paths remain owed.
Standard/HQ selection must change the encoder type and container
together, persist across a cold boot, and refuse or latch changes while
recording.

Black level (pedestal), specifically:

- Shipped and depth-invariant: 252 at 12-bit = 1008 at 14-bit =
  4032 at 16-bit is one physical pedestal. The affine knots
  {3791, 4273, 4756, 5720, 7650, 11509, 19227, 34663} are the closed-form
  map `a = (65532-256)/(65532-4032)`, `K = round(P + D/a)` with
  `P = 4032 - 256/a` and `D = {0,512,1024,2048,4096,8192,16384,32768}`,
  moving 4032 to the declared black 256 at full white 65532. The
  release verifier pins the hook, cave stub, knots, and stop-parity
  postimages exactly, and pins the knot loader and black/white
  reference as stock (do not patch those, and do not revert to identity
  knots in a patched profile).
- Bench procedure, not a local proof: the non-HQ `aprn` black floor has
  never been measured (only HQ has a documented decode floor). The
  shared codec-1 arm means the same correction applies, but the floor
  must be measured from a lens-cap `aprn` clip on the exact artifact.
- Buffer-full stop parity is pinned as an exact postimage by the
  verifier; recording behaviour through a full buffer is still owed on
  the exact artifact.
- Stills areas are present in the final preset as a composed stage; their
  black level remains stock-handled and out of scope for the pedestal
  correction above (same full-frame readout, no per-crop black constant),
  and crop dark-frame checks are capture/bench work, not something a
  local byte check can prove.

## Composed-stage modes (final preset only)

These rows exist only in the default `fenestra-v2-compose-final`
candidate; their acceptance items are listed in
[Known limits](KNOWN-LIMITS.md).

| Stage | Modes / rows | Status |
| --- | --- | --- |
| Native burst | C15/C20/C25/C30 release rows, d3 pre-capture page | Implemented in candidate; **hardware-verification-only** (not reachable in harness; no screenshot on any image) — bench in Known limits gate 3 |
| Burst popups | C20/C25 nine-box popup coverage | Implemented in candidate; screenshot proof owed |
| H/H+ depth | 12-bit / 14-bit depth rows for H/H+, Sync on the depth page | Page/empty cells/Sync/reopen PASS on predecessor, transferred by byte identity (HH window unchanged; idx12); 12/14-bit legs r23-proven; My Menu enrolment not supported |
| Still areas | APS-H / 2.39:1 / 65:24 still image areas | Implemented in candidate; captured-file proof owed |
| Tone badges | Per-tone badge switching (badge logic in candidate; exposure reverted to stock) | Tone-page reachability **hardware-verification-only** (emulator cannot classify submenu state) — bench in Known limits gate 1; visual gates owed |

## H.265

The five research tiers are 100/60/45/30/20%. The merged firmware in the
buildable presets does not package a qualified scaled-tier recording
implementation. H.265 Open Gate and 6K H.265 are absent from this release.

## Dual-card RAW video

Proposed Off / Overflow / Backup / Proxy-to-slot-2 modes are not qualified
and are not exposed as supported recording modes in this release.
