# Proposed Fenestra v2 runtime fix (not applied here)

<p align="center"><img src="../../../docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk."></p>

> [!CAUTION]
> **High risk. Proceed at your own risk.** The author is not responsible for anything that happens. Read the [full disclaimer](../../../README.md) before you do anything.

This module's task scope owns only `modules/zf-topscreen/{src/module.c,tests/*,docs/*}`
and explicitly forbids editing firmware/builders or building a new EG/package, so
the patch below is **a recommendation for the Fenestra/firmware owner**, not an
edit made by this module work.

## Defect

`src/platform/zf_c301/module_session.c`, `fx_zf_session_invoke()`:

```c
    s->busy=1u;FxResult r=FX_OK;s->step=8u;
    if(!s->exec.continuation[34]) {
        r=fx_execution_resume(&s->stage.loader.runtime,clock);
        if(r==FX_OK)r=fx_acquire(&s->stage.loader.runtime,s->stage.loader.runtime.generation,clock,&s->lease);
        s->deadline=clock+budget;
    }
    s->operation=1u;
```

When an EL0 invocation is preempted by an IRQ, `continuation[34]` is set and the
worker returns `FX_INTERRUPTED`. The resume invocation keeps the **old**
`s->deadline`. If the owner task spends more than the (1000 ms) budget loading
the next module workers before the first worker runs again, `operation()` step 8
sees `clock >= s->deadline` and reports `CALL SETUP` / `FX_TIMEOUT` (error 0x7,
no CPU fault, no module return). This is the observed four-module failure: the
first/next module in discovery order panics depending on card order, including
the old `ad7767ba…` `zf-topscreen.wlm`, the official `demo-zf.wlm` and
`hello-zf.wlm`.

## Minimal patch

Renew the invocation budget for every call, including a resumed continuation:

```diff
--- a/src/platform/zf_c301/module_session.c
+++ b/src/platform/zf_c301/module_session.c
@@
     s->busy=1u;FxResult r=FX_OK;s->step=8u;
     if(!s->exec.continuation[34]) {
         r=fx_execution_resume(&s->stage.loader.runtime,clock);
         if(r==FX_OK)r=fx_acquire(&s->stage.loader.runtime,s->stage.loader.runtime.generation,clock,&s->lease);
-        s->deadline=clock+budget;
     }
+    /* A preempted EL0 call resumes on a later worker turn. Time the owner
+     * spends loading other module workers is not this invocation's CPU time
+     * and must not consume its budget. Start a fresh slice for every resume. */
+    s->deadline=clock+budget;
     s->operation=1u;
```

Expected effect: `operation()` step 8 (`CALL SETUP`) succeeds on resume; a module
that genuinely spins inside one 1 s slice still trips the existing
`fx_release`/watchdog path. The 33 ms worker period and the 2000 ms hard cap in
`fx_zf_session_invoke` are unchanged.

## Verification expected of the runtime owner

1. Build the Fenestra core/EG with the standard Zf host flow and apply it to the
   phase-1 base (`6ee5199f…`) and/or combined base (`b48f3de8…`).
2. Package it over the exact stock firmware inputs, re-check CRC/body/tail.
3. Boot the four-module card (`demo-zf`, `hello-zf`, `zf-battery`,
   `zf-topscreen` `3ffc94ad…`) in QEMU 10.2.4.
4. PASS = no `MODULE … CALL SETUP` panic for any module, top LCD
   `zf-toplcd-state` frames/writes grow, native MENU opens.
