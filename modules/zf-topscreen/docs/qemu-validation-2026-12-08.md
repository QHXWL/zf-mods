# zf-topscreen CALL SETUP fix and QEMU validation (2026-12-08)

<p align="center"><img src="../../../docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk."></p>

> [!CAUTION]
> **High risk. Proceed at your own risk.** The author is not responsible for anything that happens. Read the [full disclaimer](../../../README.md) before you do anything.

This record covers the Fenestra v2 C3.01 `MODULE: ZF-TOPSCREEN.WLM:CALL SETUP /
MODULE DEADLINE EXCEEDED / ERROR 0x7 / NO RETURN` panic. Read-only QEMU
diagnostics; no firmware/source outside this module was edited, and no physical
SD card was written (only disposable QEMU card images in `/tmp`), no
NVRAM/NOR/serial/key data was read, and no shutter-shield module was used.

## Defect and source fix

The 20,460-byte build (`6e872f68…`) inlined the whole setup state machine into
`fenestra_module_entry` under GCC `-O2`/`-Oz`. On the Fenestra v2 Zf runtime the
resulting entry can overrun the runtime's 1000 ms invocation deadline before the
first service reply, which the runtime reports as `CALL SETUP` with `ESR/ELR/FAR
= 0` and `RETURN = NO RETURN` (no CPU fault, no module return).

`src/module.c` now pins the setup helpers out of line:

```c
#pragma GCC optimize ("no-inline-functions-called-once")
```

The entry then submits at most one copied request per invocation and returns
well inside the deadline. No feature was removed: burst speed, C20/C25, H/H+
12-bit/14-bit, RAW depth, shots-left, flicker capping and persistence are
unchanged.

## Reproducible artifact

Built with the Fenestra v2 C3.01 host builder from `modules/zf-topscreen/src/module.c`:

```sh
python -B host/build_sdk_module.py modules/zf-topscreen/src/module.c \
  --id zf-topscreen --target zf-c301 --optimize z \
  --output-dir build/zf-topscreen-pragma
```

| Field | Value |
|---|---|
| File | `zf-topscreen.wlm` |
| Bytes | 13,116 |
| SHA-256 | `3ffc94ad3a3c7173c31e0b44e459f68ea0e1adb02c2a769dc1019df843ca9da9` |
| Target / ABI | `zf-c301` / 1 |
| Package preflight | PASS (2 segments, entry offset 6028, image 17,416) |
| Second clean build | byte-identical (`cmp` clean, same SHA-256) |

## Host tests

```sh
cc -std=c11 -w -I src -I /path/to/Fenestra/include -o test_display tests/test_display.c
./test_display
```

**182 checks, 0 failures**, including the burst/depth tables, translation gate,
address bounds and all shots-left formats. `tests/wlm-artifact.txt` records the
expected package identity for this source revision.

## QEMU top-only card — PASS

Inputs: QEMU 10.2.4 `-machine nikon-zf`, C5=0, combined EG
`b48f3de8ff975fd93e7dd6ce1667a6bfc289260d6be60fa8b16849de2cab2f07`
(`combined-hh-burst-r2/zf-c301-combined-hh-burst.eg.bin`), persistent
`build/zf-c301-release-20261208/diag-nav-r1/session.py` with the top-only card
image (base SHA-256 `3c81eb4461a4b73eb97508f24e042beddaa82b401955c9fc701b5cfe1feba2bb`;
`FENESTRA/` contains only `STARTUP-ZF.0` and `zf-topscreen.wlm`).

| Check | Result |
|---|---|
| Boot / activation | **PASS** — no panic screen; live view HUD renders (`qemu-top-only-boot.png`, `04d989fd943f21a3f8c9721629a1a0766ae0b33e8c2307c9f6f8e140d8e199e7`) |
| Top LCD | **PASS** — `zf-toplcd-state` reports increasing `frames`/`writes` and text ` 0` (battery stand-in reports 0, so blank + `0`); it alternates with blank as the stock serializer re-sends the aperture before hook B re-sends the mailbox. `disp: true`, `cs_high: true` after activation, `dropped: 0`, `errors: 0` |
| Menu | **PASS** — MENU opens the native SETUP MENU (`qemu-top-only-menu.png`, `17eab9f3a603ebf3baf4f36a30ca57cadad8004a89b6d690226c2cd1320d779f`) |
| Render defect | none found; the blank/` 0` alternation is the documented two-serializer mailbox cycle |

At 8 s the panel may still report `disp: false`; it is driven only after the
module finishes preflight/arming. Frames/writes continuing to grow is the
relevant signal.

## QEMU four-module card — blocked outside zf-topscreen

Card: same four modules as the project card (`demo-zf.wlm`, `hello-zf.wlm`,
`zf-battery.wlm`, `zf-topscreen.wlm`; `zf-topscreen.wlm` replaced with
`3ffc94ad…`), combined EG as above.

The boot panics at `CALL SETUP` on a **different module in each discovery order**:
`DEMO-ZF.WLM` with the normal filename order (`qemu-four-module-demo-panic.png`,
`3fc1ec419b23fff855b5702a312766bbbeea357ca92872d087040c73283d21ea`), `HELLO-ZF.WLM`
when `demo-zf` is renamed to sort last (`qemu-four-module-hello-panic.png`,
`2d01cdb06d0e6a6b86038b05df8fde7f6de916cc382ba91d8659f28e50a3bc19`), and
`ZF-BATTERY.WLM` on the phase-1 EG (`6ee5199f…`) and also when `zf-topscreen.wlm`
is renamed to sort first (`qemu-four-module-battery-panic.png`,
`ea1a6967351da8ce6ec8eea7c8752e891fbe1b3decbe0c48a15535fda661e7ae`). In the
reordered run the fixed topscreen WLM completed as the first worker and the top
LCD showed the battery module's `1 `; the battery worker then hit the same
deadline.

Controls:

- The **old 11,244-byte WLM** (`ad7767ba…`) produces the identical `DEMO-ZF.WLM:CALL SETUP`
  panic on the same four-module card, so this is not caused by this module.
- The official Linux-built `demo-zf.wlm` (`c15a4ab5…`, 7,647 bytes) panics even
  though the top-only card with only `zf-topscreen.wlm` boots.
- Top LCD still reaches `1 ` (the battery module's value) before the panic,
  proving some workers run.

The failure is the runtime's first-worker race: the first module's EL0 entry is
preempted by an IRQ while the owner task is still loading the next module. The
saved continuation resumes with the original 1000 ms session deadline (the
`fx_zf_session_invoke` deadline is not renewed on a continuation), so the
`operation()` step-8 check reports `CALL SETUP` for that module. This matches
the already-recorded link81 `invocation_deadline` non-reset issue. It is a
Fenestra v2 runtime/EG defect, not a `zf-topscreen` render or setup defect, and
cannot be fixed from a `.wlm` for the other modules. A four-module acceptance
therefore needs a runtime build with the deadline renewed across IRQ
continuations (or workers started only after all packages are loaded).

## Scope

No NVRAM, NOR, serial number, key or private card data was read or written. No
firmware/builders were changed; only `src/module.c`, `tests/test_display.c`
(unchanged in this round; 182 checks pass) and this module's `docs/` were
touched. No commit, tag, push, physical SD write or flash was performed.
