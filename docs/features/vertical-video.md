<p align="right"><b>English</b> | <a href="vertical-video.zh-CN.md">简体中文</a></p>

# Vertical video rotation

**MENU → Video recording menu → Vertical video rotation**. Look directly below **Anamorphic desqueeze**, two rows below **Video quality** (or **Video bitrate (H.265)**). The default is **Off**. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Available in v0.5.8-beta3 (Beta Prerelease). Earlier checks covered static analysis and emulation only. Not yet tested on a camera.

## What it does

When recording starts, the camera writes a rotation matrix to the video track’s MOV `tkhd` header. Players and editors that honour the tag can display vertical, overhead and inverted clips upright without re-encoding.

It reuses the camera's own IMU posture sensor for automatic modes and also provides manual angle locks for gimbals, rigs, or overhead mounts where gravity sensing can be ambiguous.

## How you use it

Open **Vertical video rotation** and choose one of the six modes.

| Option | Summary | Behavior at recording start |
| --- | --- | --- |
| **Off** *(default)* | `Off` | Stock Nikon Zf behavior. |
| **Auto (90°/270°)** | `Auto` | Reads live IMU posture and writes 0°, 90°, or 270° (180° inverted is suppressed to 0°). |
| **Auto (+180°)** | `Auto+` | Reads live IMU posture and allows 0°, 90°, 270°, and upside-down 180°. |
| **90° (Grip down)** | `90°` | Manually locks the `tkhd` rotation matrix to 90° CW display orientation (bypasses IMU). |
| **270° (Grip up)** | `270°` | Manually locks the `tkhd` rotation matrix to 270° CW display orientation (bypasses IMU). |
| **180°** | `180°` | Manually locks the `tkhd` rotation matrix to 180° upside-down display orientation (bypasses IMU). |

- To add a shortcut, use **My Menu → Add items → Video recording menu → Vertical video rotation**.
- **Reset:** **Reset video recording menu** and **Setup → Reset all settings** restore **Vertical video rotation** to **Off**.

## Design notes

- Modes 1–5 write the Track-1 `tkhd` transformation matrix while keeping `tkhd` width and height at stock values, avoiding decode-buffer mismatches during in-camera playback.
- Changing the setting is guarded while video recording is active.
- Automatic modes query the live IMU posture at recording start, so the angle is latched for the clip once recording begins.
- Included in the `video-log` modular bank.

## Not yet tested on a camera

- Live IMU posture updates in movie standby across real-world hand-held, tripod, and inverted orientations.
- In-camera playback and external player/NLE rotation interpretation (e.g., QuickTime, DaVinci Resolve, Premiere Pro, Final Cut Pro) across **H.265**, **ProRes**, **N-RAW**, and **Anamorphic desqueeze** clips.
- Menu row layout, picker navigation, and **My Menu** pinning on the camera screen.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### Implementation summary

- **Bank:** `video-log`
- **Menu:** Adds **Vertical video rotation** row (event `0x5E90`, My Menu enrollment event `0x5E97`) in **Video Recording Menu**, opening native picker `PT[0x628]` (6 choices).
- **Storage:** Store B DSID `0x06001E26` (`0..5`, ROM default `0` = Off). Enrolled in **Reset video recording menu** and **Reset all settings**.
- **Cave:** `0x40999000..0x4099A000` (4 KiB: recording-start latch, menu handler, choice EVG, layout, and entry vector).
- **Hook:** `0x407210A8` (replaces call to stock orientation gate `0x407267B8` during movie recording start). When DSID is `0`, tail-calls stock unchanged.
- **Stock helpers reused:** IMU posture vector `0x40C8C9CC`, mount ID `0x40C8C678`, posture-to-orientation converter `0x40E943D0`.
- **Matrix enum mapping:** Mode `3` (`90° (Grip down)`) → enum `2` (90° CW display); mode `4` (`270° (Grip up)`) → enum `1` (270° CW display); mode `5` (`180°`) → enum `3` (180° display). Internal event state is clamped to `{0, 1, 2}` for stock compatibility.

### Tested so far

- **Static & Unicorn (`f46_verify`):** Verified Store B descriptor and zero ROM default, `PT[0x628]` menu tables and recording guard, Capstone disassembly, and 15-case end-to-end Unicorn testing across all 6 modes.
- **Not yet run:** Real-camera IMU posture readings, MOV/N-RAW file inspection, and NLE rotation tests.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
