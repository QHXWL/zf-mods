/* Fixed-layout bridge for the SHA-pinned phase-1 Fenestra core. Entry and
 * exit stay inside the checked RX region, including the private mappings.
 * x19 is the session/owner, and these hook sites have dead x8-x12. */
.text
.macro clock_ms
    mrs x8, cntpct_el0
    mrs x9, cntfrq_el0
    sub x10, x9, #1
    mov x11, #0xfffffffe
    cmp x10, x11
    b.hi clock_error\@
    mov x10, #1000
    udiv x11, x8, x9
    msub x8, x11, x9, x8
    mul x8, x8, x10
    udiv x8, x8, x9
    madd x8, x11, x10, x8
    b clock_ready\@
clock_error\@:
    mov x8, #-1
clock_ready\@:
.endm

.global session_pending, session_begin, session_end, session_invalid, owner_begin, owner_end
session_pending:
    str w22, [x19, #2652]       /* session.budget_ms (formerly reserved) */
    str w23, [x19, #2636]       /* replay session.operation = 1 */
    b session_enter_gate
session_begin:
    clock_ms
    ldr w9, [x19, #2652]
    adds x8, x8, x9
    b.cs session_invalid
    str x8, [x19, #2624]
    add x7, x19, #0x970         /* displaced argument setup */
    b session_begin_next
session_end:
    ldr x8, [x19, #2624]
    cmp x20, x8                 /* x20 is the clock read inside operation */
    b.hs session_timeout
    ldr x1, [x19, #2376]        /* displaced lease load */
    b session_end_next
session_invalid:
    mov w0, #3                  /* FX_CAPABILITY */
    b session_return

owner_begin:
    clock_ms
    cmn x8, #1
    b.eq owner_invalid_clock
    adds x8, x8, #100
    b.cs owner_overflow
    str x8, [x19, #17472]
    ldr x5, [x19, #728]         /* displaced image pointer load */
    b owner_begin_next
owner_end:
    clock_ms
    ldr x9, [x19, #17472]
    cmp x8, x9
    b.hs owner_timeout
    ldr x1, [x19, #17408]       /* displaced request source load */
    b owner_end_next
owner_invalid_clock:
    mov w0, #3
    b owner_return
owner_overflow:
    mov w0, #9
    b owner_return
owner_timeout:
    mov w0, #7
    b owner_return
