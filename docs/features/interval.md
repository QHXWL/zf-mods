<p align="right"><b>English</b> | <a href="interval.zh-CN.md">简体中文</a></p>

# Sub-second interval timer

**Photo shooting menu → Interval timer shooting → Interval** uses Nikon's existing seconds field. Set hours and minutes to zero, then turn the dial to select **0.1–0.9 s** in **0.1 s** steps.

Nikon's **0.5 s** choice remains available. The mod adds no menu row or new default interval. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. No timed run has been made on a camera.

## What it does

Nikon's shortest interval is 0.5 seconds. This adds **0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8 and 0.9 seconds**. The interval is only what the camera aims for: focusing, long exposures and card writing can make the real pace slower.

## How you use it

Open Nikon's standard **Photo shooting menu → Interval timer shooting → Interval**. Below 1 second, the seconds dial steps in tenths (0.1 s to 0.9 s), and the summary shows the tenths digit. Changing the hours or minutes clears the tenths, so an interval of 1 second or more never has tenths. There is no separate menu page. A zero interval (0.0 s) is rejected.

Set the interval count and shots per interval as usual, then start the sequence.

## Focus and late shots

This applies only to the added intervals, 0.1 to 0.4 and 0.6 to 0.9 seconds. At 0.5 seconds and from 1 second on, the camera works as on Nikon's firmware.

- **Focus before each shot on (v0.5.7 / v0.5.8):** on a sub-1 s interval, a late beat is routed through half-press AF (code `4`) before the full press (code `5`), once per beat, so the camera actually refocuses before a late shot. The sequence can then run slower than the interval you set.
- **Focus priority and focus fails:** the camera waits up to 8 seconds, skips that shot and continues. If every focus fails, no picture is taken.
- **Interval priority on:** late shots are taken without refocusing.
- **Shots take longer than the interval:** the sequence runs longer than the total time shown.
- **The camera cannot take a picture,** for example because the buffer is full: waiting shots can be dropped.
- **The camera changes state while a shot is overdue** (for example display or standby): that shot may be taken at once (from the code, not seen on a camera).

### With time-lapse video

- A RAW in DX or 16:9 is saved cropped, also with **Retain full RAW in crop** on, as on Nikon's firmware. This keeps the framing of the video right (new in v0.5.7). You can choose RAW here (seen in the emulated camera).
- Use FX, DX or 16:9. The camera does not start the series in the other image areas.

This is checked in simulation, not yet on a camera.

## Design notes

The interval editor, the summary display, and the interval scheduler now accept multiples of 100 ms from 100 ms to 900 ms (500 ms is Nikon's own), while preserving Nikon's normal hour, minute, and second intervals. The summary uses Nikon's own sub-second branch (edited in place): below 1 second it prints `%02d:%02d'00.%d"`, with a fixed `00` for the seconds and only the tenths digit filled in, otherwise Nikon's whole-second format. It uses the same values the save path writes to the seconds and milliseconds settings. A zero interval is refused. For added sub-1 s intervals with **Focus before each shot** enabled, a new late beat sends code `4` (half-press AF) once before code `5` (full press) because code `5` alone never triggers AF; with **Interval priority** enabled, the release skips waiting for focus.

## Tested so far

- Static checks of exactly what the firmware writes.
- Exhaustive arithmetic checks across every valid and invalid millisecond value from 100 ms to 900 ms, and across scheduler states.
- Summary text checks for every value the editor can produce (below 1 second with tenths, and whole seconds with hours/minutes), matching the previous build.
- Nikon's own interval code in simulation: late shots that focus, shots with failed focus, interval priority and a full buffer. At 0.5 seconds and from 1 second on, the result is the same as on Nikon's firmware.

## Still unknown

- The actual shot cadence below 1 second, and the behaviour when the buffer is under pressure.
- How short intervals interact with long exposures or card writes.
- What happens if you go back to Nikon's firmware while an interval with tenths is saved.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
