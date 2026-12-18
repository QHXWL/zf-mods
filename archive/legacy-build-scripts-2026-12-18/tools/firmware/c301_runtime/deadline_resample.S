/* r5 deadline resample stub for the phase-1 Fenestra core (Nikon Zf C3.01).
 *
 * r4 armed s->deadline from the clock sampled at step 8 (0x401df6b4), before
 * fx_exec_live (0x401df6d8) and fx_heartbeat (0x401df6f4).  This stub samples
 * cntpct_el0/cntfrq_el0 again at step 11, converts with the exact same
 * sequence the core uses (count/freq*1000 + count%freq*1000/freq), adds the
 * caller budget from s->budget_ms (offset 2652) and joins the r4 store at
 * 0x401e7d28.  It occupies 0x401e7d70.. and must end before the video text at
 * 0x401e7ebc.
 *
 * Live at entry: x19 = session, x7 = &s->exec.unit[0], w0 = 11 (step).
 * Dead: x9..x17 (caller-saved; the displaced path reloads everything it
 * needs), so they are used as scratch.  x19/x20/x7/w0 are preserved.
 */
        .extern DEADLINE_STORE           /* 0x401e7d28: str x16,[x19,#0xa40] */
        .extern TIMEOUT                  /* 0x401df7b8: FX_TIMEOUT epilogue */
        .text
        .global deadline_resample
deadline_resample:
        mrs     x16, cntpct_el0          /* fresh count */
        mrs     x17, cntfrq_el0          /* frequency */
        sub     x9, x17, #1
        mov     x10, #0xfffffffe         /* same guard as 0x401df67c-688 */
        cmp     x9, x10
        b.hi    TIMEOUT                  /* freq 0 or > UINT32_MAX: FX_TIMEOUT */
        udiv    x9, x16, x17             /* q = count / freq */
        msub    x10, x9, x17, x16        /* r = count - q*freq */
        lsl     x11, x9, #5
        sub     x11, x11, x9             /* q*31 */
        lsl     x12, x10, #5
        add     x11, x9, x11, lsl #2     /* q*125 */
        sub     x12, x12, x10            /* r*31 */
        add     x12, x10, x12, lsl #2    /* r*125 */
        lsl     x12, x12, #3             /* r*1000 */
        udiv    x12, x12, x17            /* (r*1000)/freq */
        add     x16, x12, x11, lsl #3    /* ms = q*1000 + (r*1000)/freq */
        ldr     w17, [x19, #0xa5c]       /* s->budget_ms (offset 2652) */
        add     x16, x16, x17            /* deadline = fresh ms + budget */
        b       DEADLINE_STORE
