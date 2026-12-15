<p align="right"><b>English</b> | <a href="interval.zh-CN.md">简体中文</a></p>

# Sub-second interval timer

Status: 🟡 Static write checks and exhaustive 100–900 ms arithmetic checks only. Never run in the emulator or on a real Nikon Zf in v0.2.0.

## What it does

This adds sub-second intervals from **0.1 s to 0.9 s in 0.1 s steps** (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9 s) alongside Nikon's existing intervals of 1 second and longer. At 0.5 s with one shot per interval, for example, the camera asks for one exposure every half second.

## How you use it

Open Nikon's standard **Photo shooting menu → Interval timer shooting → Interval**. Below 1 second, the seconds dial steps in tenths (0.1 s to 0.9 s), and the summary shows the tenths digit. There is no separate menu page. A zero interval (0.0 s) is rejected.

Set the interval count and shots per interval as usual, then start the sequence.

## Design notes

The interval editor, the summary display, and the interval scheduler now accept multiples of 100 ms from 100 ms to 900 ms, while preserving Nikon's normal hour, minute, and second intervals. A zero interval is refused. If a beat is late or the camera is busy, the shot is taken as soon as possible, or retried as soon as the camera is ready, rather than being dropped silently.

## Tested so far

- Static checks of exactly what the firmware writes.
- Exhaustive arithmetic checks across every valid and invalid millisecond value from 100 ms to 900 ms, and across scheduler states.

## Still unknown

- No timed run has been made yet, in the emulator or on a real camera.
- The actual shot cadence below 1 second, and any catch-up behaviour when the buffer is under pressure.
- How short intervals interact with long exposures or card writes.

See also [known limits](../known-limits.md).
