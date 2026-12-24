<p align="right"><b>English</b> | <a href="interval.zh-CN.md">简体中文</a></p>

# Sub-second interval timer

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Static write checks and exhaustive 100–900 ms arithmetic checks only. Never run in the emulator on a timed run or on a real Nikon Zf.

## What it does

This adds sub-second intervals from **0.1 s to 0.9 s in 0.1 s steps** (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9 s) alongside Nikon's existing intervals of 1 second and longer. At 0.5 s with one shot per interval, for example, the camera asks for one exposure every half second.

## How you use it

Open Nikon's standard **Photo shooting menu → Interval timer shooting → Interval**. Below 1 second, the seconds dial steps in tenths (0.1 s to 0.9 s), and the summary shows the tenths digit. Nikon's own summary code prints the tenths below 1 second; stepping hours or minutes clears them, so a value of 1 second or more never carries tenths. There is no separate menu page. A zero interval (0.0 s) is rejected.

Set the interval count and shots per interval as usual, then start the sequence.

## Design notes

The interval editor, the summary display, and the interval scheduler now accept multiples of 100 ms from 100 ms to 900 ms, while preserving Nikon's normal hour, minute, and second intervals. The summary uses Nikon's own sub-second branch (edited in place): below 1 second it prints `%02d:%02d'%02d.%d"`, otherwise Nikon's whole-second format, from the same values the save path writes to the seconds and milliseconds settings. A zero interval is refused. If a beat is late or the camera is busy, the shot is taken as soon as possible, or retried as soon as the camera is ready, rather than being dropped silently.

## Tested so far

- Static checks of exactly what the firmware writes.
- Exhaustive arithmetic checks across every valid and invalid millisecond value from 100 ms to 900 ms, and across scheduler states.
- Summary text checks for every value the editor can produce (below 1 second with tenths, and whole seconds with hours/minutes), matching the previous build.

## Still unknown

- No timed run has been made yet, in the emulator or on a real camera.
- The actual shot cadence below 1 second, and any catch-up behaviour when the buffer is under pressure.
- How short intervals interact with long exposures or card writes.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
