<p align="right"><b>English</b> | <a href="face-priority.zh-CN.md">简体中文</a></p>

# Face priority AF & registered face recognition

**Custom Settings Menu → a Focus → Face priority AF** · [Menu positions](../menu-positions.md)

The order is **a8 Limit AF-area mode selection → Single-point AF detection → Face priority AF → a9**. Both added entries are on the same level as a8.

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

**`v0.5.8-beta3` · Beta Prerelease** · Phase 2 adapts the P0 face re-identification (Re-ID) system from [YCX81/z8-extended](https://github.com/YCX81/z8-extended), building on [BCLWC/Z502-Patch](https://github.com/BCLWC/Z502-Patch). This guide describes the candidate source and menu trace. Camera behavior remains unverified. The first v0.5.8 build froze when you opened this page; beta2 fixed that, but the current build has not been retested on a camera.

## Choose which face gets priority

Enable **People** or **Auto** subject detection and use **Wide-area AF (S)** or a supported larger area. The override yields in Pinpoint, Single-point and Dynamic-area AF. Switching subjects manually with Left/Right suspends automatic selection for 90 frames.

The 11 rows in `PT[0x621]` are numbered from 0 here. Pick one mode in rows 0–4. The other rows change a value in place or perform an action.

| Row | Menu item | Choices, default or action |
| --- | --- | --- |
| 0 | **OFF** | **Default**. Keep Nikon's subject selection. |
| 1 | **Leftmost face** | Prefer the face farthest left. |
| 2 | **Rightmost face** | Prefer the face farthest right. |
| 3 | **Largest face** | Prefer the largest box by area. |
| 4 | **Registered face** | Compare faces with the gallery and give the selected slot first priority. |
| 5 | **Priority slot** | **Face 1** (default) through **Face 8**. An asterisk marks a populated slot, e.g. `Face 1 *`. |
| 6 | **Face registration** | Arm one burst for the selected slot. Starts at `Idle` and shows the result here. |
| 7 | **Clear current face** | Clear all poses in the selected slot. Shows its face number or `Idle` when empty. |
| 8 | **Clear all faces** | Clear all eight slots. Shows `Active` if any slot is populated, otherwise `OFF`. |
| 9 | **Match sensitivity** | **Standard** (default) → **Loose** → **Strict**. |
| 10 | **Auto learn** | **OFF** (default) / **ON**. Allow guarded updates to the extra pose. |

In **a Focus**, the Face priority AF row shows only Nikon's OFF or ON icon, not the chosen mode.

The three position and size modes need no SD files or Re-ID worker. To limit switching between similar faces, a challenger must move beyond a 5% frame-width margin or exceed the previous box area by more than 20%, respectively.

**My Menu** can add this entry under Custom Settings. **Reset custom settings** and **Setup → Reset all settings** restore OFF, Face 1, Standard and Auto learn OFF. The gallery stays on the card. Use the clear actions to remove registrations.

## Register a face

1. Supply the INT8 models on the card under `A:\NIKON\FACEID\`. The firmware contains no model weights. **`ARCINT8.BIN`** (`Z8FA` v2, 106,592 bytes) is required. With no valid embedder the worker releases its temporary memory and disables matching. **`L5NET.BIN`** (`Z8L5`, 29,984 bytes) enables five-point alignment and pose checks. Basic recognition can fall back to an unaligned crop. Auto learn requires successful alignment.
2. Choose **Priority slot** and pick an empty slot for a new person. Frame just that person, facing the camera. Choose **Face registration**, return to live view and hold steady. Check the registration row for the result.
3. After `Saved`, select **Registered face** for priority AF. To add a view of the same person, register again in that slot with a slight head turn. To replace the person, clear that slot first.

### Registration messages

| English | 简体中文 | What to do |
| --- | --- | --- |
| `Idle` / `Ready` | `待机` / `准备` | No burst pending / registration armed for fresh live-view frames. |
| `Registering` | `注册中` | Keep the same face in view while samples accumulate. |
| `Saved` / `Pose saved` | `已保存` / `已添加` | The first frontal reference or an additional pose was saved. |
| `No face` / `Single face` | `未检测到` / `仅限单人` | Put the intended face on the primary target and exclude other faces. |
| `Too small` / `Blurry` | `人脸过小` / `不够清晰` | Fill more of the frame or improve focus and light. |
| `Face front` / `Hold still` | `请正对镜头` / `请保持静止` | Face the camera more directly or reduce movement. |
| `Retry` | `请重试` | Extraction failed or too few samples agreed. Start a new burst if needed. |
| `No card` | `无存储卡` | Check the card, model files and gallery. A read or save failure can also produce this message. |
| `Cleared` | `已清除` | The requested clear was saved. After a refused clear (`Retry`) the page can still show this until you move to another row. |

### How the five-frame burst is accepted

- The worker takes at most one sample per fresh frame after arming. It tries to collect **five passing frames** in a 180-frame window. A change of tracking group or generation ID discards the accumulated samples while keeping the original deadline.
- Exactly one face must be present and match the primary group if one is set. The source box must be at least **20 × 20 pixels**. Movement on each axis must stay within 10% of the box width between observations. The sharpness score must be at least **90**, and extraction must return a nonzero face vector. The worker rechecks the live group and generation after inference.
- With `L5NET.BIN`, all five landmarks must fit the crop and the face box expanded by about 15%. Checks cover eye order, spacing and midpoint, nose position, mouth proportions and roll. The absolute yaw limit is **36** for the first pose and **80** for later poses in Q8 units, not degrees.
- At five accepted samples or timeout, the worker picks the sample with the most close neighbors (the medoid). At least **three** samples including the medoid must have cosine similarity **≥ 0.72** to it. Only their normalized mean is saved. Three or four consistent samples can therefore succeed at timeout.

### Gallery and Safe Auto Learn

`FPG3` is a **4 KiB (4,096-byte) gallery with 8 slots × 4 poses**. The first registration sets the immutable frontal anchor, pose 0. Repeat bursts use mean yaw in Q8 units to update pose 1 (left, below −20), pose 2 (right, above +20) or pose 3 (extra, between those limits inclusive). Without landmark data, repeat bursts use the extra pose.

**Auto learn** defaults to **OFF**. When enabled, it requires a confirmed lock with at least five fresh probes, no crossing, a matching current probe, working gallery I/O, an aligned crop of at least 24 × 24 pixels and sharpness ≥ 90. Similarity to pose 0 must be **≥ 0.65** and beat every other populated slot by **≥ 0.13**. A similarity of 0.85 or higher to the same slot skips the update as redundant. Each slot has a cooldown of 1,800 frames, **about 30 seconds at 60 Hz**. Only pose 3 and the centroid change. An existing extra pose blends old and new vectors 3:1 before normalization. Poses 0–2 remain intact.

The atomic save sequence writes and reads back `GALLERY.BAK` first, then writes and verifies `GALLERY.BIN` in `A:\NIKON\FACEID\`. If one of the two files could not be read, that one is written first. Only a successful primary save commits the staged gallery in memory. The worker then attempts a mirror at `A:\FACE_VIP\VIP_GAL.BIN`. Mirror failure does not invalidate the primary save. Loading tries **BIN → BAK → mirror**. An unreadable existing gallery blocks registration and partial clearing to avoid overwriting other slots.

The loader migrates **FPG2** (8 slots, 2,048 bytes), **FPG1** (4 slots, 1,040 or 272 bytes) and **Z5VG** (8 slots, 2,048 bytes) in memory. The next save writes FPG3. Legacy model names under `A:\FACE_VIP\` are `FACEMDL_A1A_V2.BIN` / `FACEMDL_A1A.BIN` and `LAND5MDL_V2.BIN` / `LAND5MDL.BIN`.

## Saved faces and card changes

- A power cut during saving no longer destroys the only good copy of your saved faces.
- After you change the card, the camera reads the faces of the new card first. If you register or clear a single face right after the change, it can refuse once with **Retry**, because the same slot can hold another person there. Look at the list and do it again.
- If the faces on the card cannot be read when the camera starts, registering stays blocked until you switch the camera off and on. **Clear all** still works.
- A card without a face gallery takes over the faces that the camera still holds in memory.

## How registered faces are tracked

The P0 pure-face Re-ID state machine uses four states. Only an authorized **LOCKED** result can override the primary subject. **UNLOCKED**, **CONFLICT_PAUSE** and **COASTING** yield selection to Nikon. [AI AF tuning](ai-af.md) reads the shared `FP50` lock information.

| Match sensitivity | Initial lock | Track | Reacquire | Lead over second match |
| --- | ---: | ---: | ---: | ---: |
| Standard | 0.46 | 0.36 | 0.42 | 0.08 |
| Loose | 0.40 | 0.32 | 0.36 | 0.06 |
| Strict | 0.54 | 0.42 | 0.48 | 0.10 |

These are approximate cosine thresholds. Loose accepts weaker similarities. Strict requires a stronger match and wider margin. All three use a 0.10 swap margin.

- **Crop and score.** H3 prefers `sub3` (384 × 256), with `sub0` as fallback. It takes the Face box or the inner 80% of a Head box and rejects Body-only groups. Up to four 80 × 80 patches favor the crossing pair and current primary, then rotate through the other groups. The worker uses a 1.20× region for alignment or fallback cropping and evaluates up to two faces per pass. It compares all enabled slots and ranks the selected slot first.
- **Smooth and lock.** Up to six live candidates each retain **1–3** valid probes no older than 48 frames. P0 averages scores and votes on identity. A shorter side below 12 pixels excludes a crop. Small faces (12–23 pixels) normally require two probes. Strong matches at 24 pixels or larger can lock early.
- **Crossing.** Close faces open a correction window lasting up to 60 frames after the last close approach. Ambiguous matches pause the override and prioritize **two probes** per pass for the competing faces. Normal swaps need two confirmations. A conflict can last up to 90 frames. Large score changes across the tracking band clear stale samples.
- **Loss and recovery.** `shadow_coast` predicts motion for **up to 32 frames**, damping velocity by 15/16 per step. Ordinary reacquisition searches within 2.5 reference widths and quarantines bystanders by group and generation. A strong identity match can override those limits. A recycled generation ID drops the old lock. The teleport guard rejects an abrupt one-frame jump unless a fresh match confirms the same person.

<details>
<summary><b>Menu implementation and verification limits</b></summary>

The `focus-lens` bank adds `0x5C00` to `PT[0x183]` with My Menu proxy `0x5C1E`. `PT[0x621]` has 11 events `0x5C01..0x5C0B`, including row 9 (`0x5C0A`) and row 10 (`0x5C0B`). Store B `0x06001E1F` defaults to zero and stores mode `[2:0]`, slot `[5:3]`, sensitivity `[7:6]` and Auto learn `[8]`. The 53 string IDs `0x6200..0x6234` each have English, Simplified Chinese and Traditional Chinese text (`EN`, `zh-CN`, `zh-TW`).

Source and trace establish the menu structure and implementation. Live-view channel order, card reliability, worker latency, recognition accuracy and tracking through crossings still need camera verification.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
