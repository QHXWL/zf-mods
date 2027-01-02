<p align="right"><b>English</b> | <a href="ai-af.zh-CN.md">简体中文</a></p>

# AI AF tuning

**Custom Settings Menu → a Focus → AI AF tuning** · [Menu positions](../menu-positions.md)

The order is **a3 Focus tracking with lock-on → AI AF tuning → a4**. AI AF tuning is a separate entry directly below a3.

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

**`v0.5.8-beta3` · Beta Prerelease** · Phase 2 adapts subject selection and phase-detection autofocus (PDAF) refinements from [YCX81/z8-extended](https://github.com/YCX81/z8-extended). This guide describes the candidate source and menu trace. The first v0.5.8 build froze when you opened this page; beta2 fixed that, but the current build has not been retested on a camera. Camera behavior remains unverified.

## Set up AI AF

Select **ON** to apply the tuning options. Start with **Tracking style** if the camera changes subjects too readily or takes too long to switch. Use **Occlusion hold** for a subject that briefly disappears and **Part lock** for a subject whose eye or head drops out of detection.

The eight rows in `PT[0x622]` are numbered from 0 here. **AI AF** uses two radio rows. Select any of the six remaining rows repeatedly to cycle its value.

| Row | Menu item | Choices | Default |
| --- | --- | --- | --- |
| 0 | **OFF** | Use Nikon's AF behavior and retain the six tuning values. | **Selected** |
| 1 | **ON** | Apply the saved tuning values. | Unselected |
| 2 | **Tracking style** | Standard / Locked-on / Responsive / Balanced | **Standard** |
| 3 | **Scene preset** | Auto / Animal / Portrait / Sports / Vehicle | **Auto** |
| 4 | **Occlusion hold** | Level 1 through Level 5 | **Level 1** |
| 5 | **Part lock** | Level 1 through Level 5 | **Level 1** |
| 6 | **Depth range** | Level 1 through Level 5 | **Level 1** |
| 7 | **Detection level** | Normal / High / Strict | **Normal** |

Add **AI AF tuning** to **My Menu** under Custom Settings. **Reset custom settings** and **Setup → Reset all settings** restore OFF and all six defaults.

## Focus point and AF areas

- The focus point you choose is now read at the right place, also away from the center.
- In Dynamic-area AF the area follows your focus point, not the last subject.
- Pinpoint AF is not touched, as Nikon has no subject detection there.
- If the camera has no valid focus grid, Nikon's choice stays.

## Tracking style and subject changes

Hook A1 runs SubjectPolicy v2 (`ZSP1`) before Nikon commits the subject list. It compares the current target with a challenger on the Zf's 29 × 17 focus-point grid. **Locked-on** waits longest to switch. **Responsive** has the shortest baseline. **Balanced** combines depth and motion checks. **Standard** uses the baseline rules without either extra adjustment.

The confirmation matrix gives **base frame counts** for an ordinary switch, a likely distraction and a deliberate pan. The margin is the score advantage normally needed to switch. Pan shift is the internal Q12 threshold. B1 entry counts consecutive depth threats before ordinary region shrink can start. A strong threat can trigger it sooner.

| Tracking style | Bits | `depth_style` | `motion_style` | Margin | Normal | Decoy | Pan | Pan shift | B1 entry |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard | `00` | Off | Off | 25% | 4 | 12 | 2 | 56 | 2 |
| Locked-on | `01` | On | Off | 38% | 7 | 18 | 3 | 72 | 3 |
| Responsive | `10` | Off | On | 14% | 2 | 8 | 1 | 42 | 1 |
| Balanced | `11` | On | On | 20% | 3 | 10 | 2 | 50 | 2 |

- **Depth adjustment.** With depth shrink enabled, `depth_style` adds two confirmation frames, up to 18, for an eligible same-family challenger at least two depth bins farther away. This requires three consecutive valid depth readings and a current target away from the frame edge.
- **Motion adjustment.** `motion_style` can subtract one frame when the current requirement exceeds two. The challenger must have at least four consecutive detections, cover at least as much area and be closer to the selection center by more than 240 Q12 units. Background distractions, depth jumps and occluders are excluded. With both adjustments active, **Balanced** also needs valid depths within one bin of each other.
- **Priority rules.** A bounded user AF area, or a face held by any [Face priority AF](face-priority.md) mode, suppresses these extra adjustments. Explicit reframing, scene-priority changes, foreground reacquisition and crossing or head-retention safeguards have their own rules. AI AF yields to active **Single-point AF detection** in Single-point AF and reads the `FP50` lock and manual-switch state from [Face priority AF](face-priority.md).

## Scene, hold and depth controls

**Scene preset** selects the subject scoring profile. **Auto** uses the stock profile, **Animal** favors birds and other animals, **Portrait** favors people, **Sports** favors foreground subjects and **Vehicle** favors vehicles.

The three level controls are independent. Raising **Occlusion hold** allows a longer prediction interval and a wider search for the returning subject. Raising **Part lock** delays a switch to a less specific part. **Depth range** starts at its strongest setting. Level 5 disables the subject depth penalty and PDAF region shrink, including the `depth_style` adjustment.

| Level | Occlusion hold, policy limit / B1 time cap | Reacquisition base (Q12) | Part lock, base frames | Depth range |
| --- | --- | ---: | ---: | --- |
| Level 1 | 16 frames / 350 ms | 360 | 2 | 2 bins, strong foreground preference |
| Level 2 | 22 frames / 500 ms | 400 | 3 | 2 bins |
| Level 3 | 28 frames / 650 ms | 440 | 4 | 3 bins |
| Level 4 | 36 frames / 825 ms | 480 | 5 | 4 bins |
| Level 5 | 44 frames / 1,000 ms | 520 | 6 | Depth penalty and shrink off |

**Detection level** changes the `CVT1` thresholds for stage 1 pre-filtering and stage 2 track admission. **Normal** leaves them unchanged, **High** lowers eligible thresholds by 35 and **Strict** raises them by 35. **Birds** subject detection and **Auto** bird slots `30..35` keep Nikon's thresholds at both stages by default. This exemption concerns detection thresholds only. Auto here refers to the camera's subject-detection mode, independent of **Scene preset**.

## How Hook B1 adjusts the focus area

B1 (`AFB1`) uses the 37 × 25 PDAF grid to find the part of the focus region (ROI) that agrees with the subject's depth. The following Phase 2 decisions run automatically.

| Helper | What it does |
| --- | --- |
| `b1_rescue_occluded_prec_roi` | For an obscured eye, animal eye, rider's helmet or cockpit, tries to trim the box to an unobstructed region, use the other visible eye where applicable, or find nearby cells at the subject's depth. |
| `b1_stabilize_subbox_aperture` | Uses a larger parent box to stabilize the PDAF sampling area. It can isolate one head in a flock, expand a tiny non-eye, non-helmet part toward 24 × 20 pixels within its parent, or trim one-bin phase noise. |
| `b1_pdaf_zero_lag_refine` | Estimates movement from the foreground silhouette on a consistent depth grid. Requires a reference bin of 1–22. Skips overlapping human reference boxes and ordinary vehicle bodies. Rider helmets can qualify. |
| `b1_pdaf_ab_step` | Applies a fixed-point Q4 alpha-beta filter to position and velocity, damping frame-to-frame jitter and discarding stale motion after large jumps. |

**Parent velocity and recoil.** Eye motion is checked against the face or head, helmet motion against the vehicle sub-box. A stationary parent suppresses predictive lead. Opposing motion is rejected and the parent speed limits lead on each axis. B1 tests shorter steps against PDAF before allowing a half-step backward into confirmed subject cells. Vehicle targets cannot use this recoil. An inconsistent grid cancels the adjustment.

**Overlap and background checks.** `b1_analyze_box_ex` compares the center and full-box depth distributions. To discard an earlier estimate contaminated by the background, it requires strong nearer support at the center, no overlapping subject and no farther plane more than two bins behind the estimate. This protects the reference when another subject crosses in front.

**PDAF-confirmed KLT keep-alive.** A tracked part must still be current, visible and supported by the live grid. At confidence ≥ 550 a matching cell can refresh the tracked box. The fallback for a non-eye part requires a current-frame track, database confidence ≥ 650, at least two matching cells and at least as many matches as far-background cells. Expired, stale, occluded and prediction-only parts are excluded.

**Sensor geometry.** B1 passes the final part and box changes to L4 (`B1L4`) even when the active part changes. L4 preserves the native crop origin and bounds for FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24, 5.4K and Open Gate. For tiny animal or bird eyes it targets a minimum of 192 sensor pixels per dimension when the head box permits.

<details>
<summary><b>Menu implementation and verification limits</b></summary>

The `focus-lens` bank adds `0x5C20` to `PT[0x183]` with My Menu proxy `0x5C3E`. `PT[0x622]` uses events `0x5C21..0x5C22` for OFF/ON and `0x5C23..0x5C28` for the six value rows. Store B `0x06001E73` defaults to zero. The 28 strings `0x6270..0x628B` have English, Simplified Chinese and Traditional Chinese versions.

Source and trace establish the menu structure and implementation. AF-C switching, recovery from occlusion, sensitivity, crop and video alignment, and interaction with the other AF features still need camera verification.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
