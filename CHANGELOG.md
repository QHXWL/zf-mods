# Changelog

<p align="center"><img src="docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](README.md#read-before-you-start)**

## v0.5.8-beta3 (Beta Prerelease)

### English

**Nothing new or fixed in this release was tested on a camera.** All 168 check groups of the final firmware passed, in simulation and code only.

#### New

- **Electronic shutter with sound** as its own choice in **d6 Shutter type** ([shutter sound](docs/features/shutter-sound.md), `26`). Before you go back to Nikon's firmware or an older release, choose another shutter type.
- **N-RAW and ProRes RAW to the microSD card** (exFAT). See [Card speed](docs/known-limits.md#card-speed).

This release adapts Phase 2 of [YCX81/z8-extended](https://github.com/YCX81/z8-extended) for two features in the `focus-lens` bank. See [Menu positions](docs/menu-positions.md) for the camera controls. **Real-camera testing is pending** for both upgrades. The test results under beta2 apply to that release.

#### [Face priority AF](docs/features/face-priority.md) · `50-face-priority`

- **Two new controls** appear under **Custom Settings → a Focus → Face priority AF** below `a8`. The 11 rows of `PT[0x621]` are numbered from zero. Row 9 cycles **Match sensitivity** through **Standard**, **Loose** and **Strict**. Row 10 toggles **Auto learn**, which defaults to **OFF**. All 53 strings have English, Simplified Chinese and Traditional Chinese versions (`EN`, `zh-CN`, `zh-TW`).
- **Registered face tracking** uses the P0 pure-face Re-ID state machine (FSM). It smooths scores over 1–3 frames, pauses on ambiguous crossings and requires two fresh probes to confirm a crossing swap. When the face disappears, it predicts motion with damping for up to 32 frames and quarantines bystanders. Checks for sudden position jumps (teleports) and recycled track generation IDs prevent stale matches. The H3 live-view cropper prioritizes requested tracks and the primary subject, then rotates through other candidates. It uses face crops or a tight head fallback and excludes body-only detections.
- **Face registration** collects up to five distinct frames within 180 frames. Keep one face in view, selected as the primary subject if one is set. The face must measure at least 20 × 20 pixels, score at least 90 for sharpness and move at most 10% of its box width per axis between samples. With the L5 model loaded, five landmarks must fit the facial geometry checks, with absolute yaw (Q8) ≤36 for the first frontal pose and ≤80 for later poses. The worker checks the track generation again after extraction and restarts sampling if the subject changes. At five samples or timeout, it averages at least three samples with cosine similarity ≥0.72 to the medoid. Otherwise it requests a retry.
- **Registration feedback** includes **Ready**, **Registering**, **Saved**, **Pose saved**, **No card**, **Too small**, **Blurry**, **Face front**, **Hold still**, **Single face**, **No face** and **Retry**.
- **The FPG3 gallery** stores eight people with four poses each (front, left, right and extra) in 4 KiB (4,096 bytes). It imports FPG2, FPG1 and Z5VG galleries. An atomic save writes and reads back `GALLERY.BAK` before writing and verifying `GALLERY.BIN`, then attempts a mirror to `FACE_VIP/VIP_GAL.BIN` on the card. If one of the two gallery files could not be read, that one is written first.
- **Safe Auto Learn** updates only extra pose 3 and the centroid. Pose 0 remains the immutable frontal reference. Learning requires five fresh locked probes outside a crossing, an aligned face of at least 24 × 24 pixels and sharpness ≥90. Similarity to pose 0 must reach 0.65 and beat every other identity by at least 0.13. A match ≥0.85 to the same slot is too similar to learn. Each slot has a cooldown of 1,800 frames (about 30 seconds at 60 Hz).

#### [AI AF tuning](docs/features/ai-af.md) · `51-ai-af`

- **Tracking style** below `a3` combines `depth_style` and `motion_style`. **Standard** uses neither, **Locked-on** uses depth, **Responsive** uses motion and **Balanced** combines both. Registered faces and user-defined AF areas retain priority.
- **Hook B1** recovers an occluded precision AF region (`b1_rescue_occluded_prec_roi`), stabilizes the sub-box PDAF sampling area (`b1_stabilize_subbox_aperture`) and refines motion prediction with `b1_pdaf_zero_lag_refine` and the alpha-beta filter `b1_pdaf_ab_step`. Parent-box velocity limits lead, and recoil correction is disabled for vehicles. The depth analyzer checks overlapping subjects and guards against background samples corrupting its depth estimate.
- **KLT keep-alive** requires confirmation from the live 37 × 25 phase-detection AF (PDAF) grid. **CVT1** extends the Birds exemption to Auto Bird slots `30..35`, preserving stock detection thresholds there.

#### Fixes

- Your shutter sound now also plays at slow shutter speeds and in Bulb, once, at the start.
- Single-point AF detection now works in AF-S: it finds the subject and shows its box. The lens still focuses on your focus point, not on the face or the eye.
- Single-point AF detection: with manual focus the box could be drawn in the wrong place.
- AI AF reads your focus point at the right place, follows it in Dynamic-area AF and leaves Pinpoint AF alone.
- Face priority: a power cut during saving no longer destroys the only good copy of your saved faces. After a card change, the camera reads the faces of the new card first.
- Lenses without contacts: at f/11 the in-focus range now equals that of a lens with contacts.
- 3.8K 3:2 clips no longer play with the height of another clip after you step between clips.
- Date stamp, Face priority and AI AF pages: the highlight stays on the row you changed.
- Held upright, Film glow and the Single-point AF detection rows are no longer blank.
- A hidden image area that is still in use is now grey in the live view list too.

### 简体中文

**本版本的任何新增功能和修复都未在相机上测试。** 最终固件的全部 168 组检查均通过，仅限模拟和代码检查。

#### 新功能

- **d6 快门类型**中新增独立的**带快门音的电子快门**选项（[快门声](docs/features/shutter-sound.zh-CN.md)，`26`）。恢复尼康固件或旧版本之前，请先选择其他快门类型。
- **N-RAW 和 ProRes RAW 可录到 microSD 卡**（exFAT）。见[存储卡速度](docs/known-limits.zh-CN.md#存储卡速度)。

本次 Beta 预发布版将 [YCX81/z8-extended](https://github.com/YCX81/z8-extended) 第二阶段（Phase 2）的改进移植到 `focus-lens` 功能组中的两项功能。操作入口见[菜单位置](docs/menu-positions.zh-CN.md)。**两项升级均待真机测试。** 下方 beta2 的测试结果仅适用于该版本。

#### [人脸优先 AF](docs/features/face-priority.zh-CN.md) · `50-face-priority`

- **新增两个选项**。在**自定义设定 → a 对焦**中，打开 `a8` 下方的**人脸优先AF**。`PT[0x621]` 共 11 行，从 0 开始计数。第 9 行**识别灵敏度**可在**标准、宽容、精确**之间切换。第 10 行**自动更新**默认**关闭**。全部 53 条文本均提供英语、简体中文和繁体中文版本（`EN`、`zh-CN`、`zh-TW`）。
- **注册人脸跟踪**采用 P0 纯人脸重识别（Re-ID）状态机（FSM），对 1–3 帧的评分取滑动平均。多人交叉且身份难以区分时暂停判定，切换跟踪目标前需两次新的探测确认。人脸消失后按衰减速度预测位置，最长 32 帧，同时隔离旁人。系统检查位置突跳和跟踪代次 ID，防止误用旧结果。H3 即时取景裁切器优先处理状态机指定的目标与主要对象，再轮流处理其他候选。优先裁取人脸，必要时使用紧贴头部的裁切框，排除仅检测到身体的对象。
- **注册当前人脸**在 180 帧内采集最多 5 个不同帧的样本。画面中只能有一张脸，如已指定主要对象，人脸须与其一致。人脸至少为 20 × 20 像素，清晰度评分 ≥90，相邻采样中心在每个方向的位移均不得超过框宽的 10%。加载 L5 模型后，还会检查五个关键点的面部几何关系。首次正脸的偏航绝对值（Q8）须 ≤36，后续姿态须 ≤80。提取特征后再次核对跟踪代次，换人时重新采样。收满 5 帧或超时后，至少要有 3 个样本与中心样本的余弦相似度 ≥0.72，才会取平均值保存，否则提示重试。
- **注册提示**包括**准备、注册中、已保存、已添加、无存储卡、人脸过小、不够清晰、请正对镜头、请保持静止、仅限单人、未检测到、请重试**。
- **FPG3 人脸库**占 4 KiB（4,096 字节），可存 8 人，每人 4 种姿态（正脸、左侧、右侧、补充），支持从 FPG2、FPG1 和 Z5VG 迁移。原子保存时先写入并回读校验 `GALLERY.BAK`，再写入并校验 `GALLERY.BIN`，最后尝试在存储卡的 `FACE_VIP/VIP_GAL.BIN` 创建镜像。如果两个人脸库文件中有一个无法读取，则先写入该文件。
- **安全自动学习（自动更新）**仅更新补充姿态 3 和特征中心，正脸基准姿态 0 保持不变。须在非交叉期间锁定并取得 5 次新的探测结果，人脸对齐后至少为 24 × 24 像素，清晰度 ≥90。与姿态 0 的相似度须 ≥0.65，且比其他任何人的匹配分数至少高 0.13。与本槽已有样本的匹配分数 ≥0.85 时跳过更新。每个槽位的更新间隔至少为 1,800 帧（60 Hz 下约 30 秒）。

#### [智能对焦微调](docs/features/ai-af.zh-CN.md) · `51-ai-af`

- `a3` 下方的**跟踪风格**组合使用 `depth_style` 和 `motion_style`。**标准**均不启用，**锁定优先**使用深度，**灵敏响应**使用运动，**均衡**同时使用两者。已注册人脸和用户指定的 AF 区域优先。
- **Hook B1** 恢复被遮挡的精细对焦区域（`b1_rescue_occluded_prec_roi`），稳定子框的 PDAF 采样范围（`b1_stabilize_subbox_aperture`），并用 `b1_pdaf_zero_lag_refine` 和 α-β 滤波器 `b1_pdaf_ab_step` 修正运动预测。系统根据父框速度限制预测提前量，对车辆禁用反向回调。深度分析器检查主体重叠情况，防止背景样本干扰深度估计。
- **KLT 跟踪续期**须经实时 37 × 25 相位检测自动对焦（PDAF）网格确认。**CVT1** 将鸟类豁免范围扩展到自动模式下的鸟类槽位 `30..35`，这些槽位沿用原厂侦测阈值。

#### 修复

- 慢速快门和 B 门时，现在也会播放您的快门音，仅在开始时播放一次。
- 单点 AF 侦测现在在 AF-S 下起作用：寻找主体并显示其对焦框。镜头仍对焦于您的对焦点，而不是人脸或眼睛。
- 单点 AF 侦测：手动对焦时，对焦框可能画在错误位置，现已修复。
- AI AF 现在在正确位置读取对焦点，动态区域 AF 中跟随对焦点，微点 AF 不受影响。
- 人脸优先：保存过程中断电不再会损坏唯一完好的人脸数据。更换存储卡后，相机会先读取新卡上的人脸。
- 无触点镜头：在 f/11 时，合焦范围现在与带触点的镜头相同。
- 在短片之间切换后，3.8K 3:2 短片不再以另一短片的高度播放。
- 日期戳、人脸优先和 AI AF 页面：高亮保持在您更改的行上。
- 竖握相机时，胶片光晕和单点 AF 侦测的行不再空白。
- 仍在使用的隐藏影像区域，现在在实时取景列表中也显示为灰色。

## v0.5.8-beta2 (Beta)

**40 integrated features across 9 cohesive banks (256 zero-conflict combinations)**, plus 7-slot AF models (16 selectable variants) and opt-in `44-wifi-region`. Passed **318/318** automated static, host ASan/UBSan, and Unicorn checks plus live `zf-qemu` menu interaction verification. **Real-camera testing is still pending for all 7 new features and the v0.5.7/v0.5.8/v0.5.8-beta2 fixes.** See [Features and menus](docs/features-and-menus.md), [Mod banks](docs/modular-banks.md), and [Known limits](docs/known-limits.md).

**Bug fixes in `v0.5.8-beta2`**
- **`48-date-stamp`, `50-face-priority`, `51-ai-af` (Menu crash fix, live `zf-qemu` verified):** Fixed modal menu click freeze and ~10 s watchdog reboot caused by `0x00901005` action dispatch triggering a `libpng` Data Abort; corrected to `0x0010100D` (`0x00040004`).
- **`17-burst` (Pre-Capture RAW-only playback zoom):** Fixed playback zoom on RAW-only Pre-Capture frames by publishing playback metadata via `0x406c09bc` and restoring active-plane dimensions & `thumb_bytes`.
- **`47-spaf-subject-detection` (Single-Point AF subject detection):** Fixed AF-area enum check (`AF_CFG+0x14 == 0 && +0xC0 == 0`), added immediate `0x40E8A8A8` Arbitrator refresh on menu toggle, and fixed dual-box `0x0A0337418C` sync.
- **`45-clean-nef-grain`:** Fixed the previously unhooked NEF `MakerNote 0x006B` path.
- **`48-date-stamp`:** Fixed row-7 touch guard and BT.601 color palettes.
- **`50-face-priority`:** Fixed 6-block residual ReLU, `sh>0`, `SS+0x159C=0` coexistence, Wide-S enable, `1.20×` ROI, and verified `0-diff` parity vs upstream `YCX81/z8-extended`.
- **`51-ai-af`:** Fixed `0..9` AF-area enum mapping, Sports & Vehicle scene presets, B1→L4 slot-switch sync, and zero-depth lead guard.

## v0.5.8 (Beta, superseded by v0.5.8-beta2)

**40 integrated features across 9 cohesive banks (256 zero-conflict combinations)**, plus 7-slot AF models (16 selectable variants) and opt-in `44-wifi-region`. Verified with static checks, host ASan/UBSan suites, Unicorn emulation, and `zf-qemu`. **Real-camera testing is pending for all 7 new features and the v0.5.7/v0.5.8 fixes.** See [Features and menus](docs/features-and-menus.md), [Mod banks](docs/modular-banks.md), and [Known limits](docs/known-limits.md).

**7 new features**
- **`45-clean-nef-grain` (`controls-picctrl`):** [Save grain in RAW](docs/features/clean-nef-grain.md) under **Photo shooting → Film grain options → Save grain in RAW**.
- **`46-vertical-video` (`video-log`):** [Vertical video](docs/features/vertical-video.md) — 6-mode `.MOV` rotation metadata under **Video recording → Video rotation**.
- **`47-spaf-subject-detection` (`focus-lens`):** [Single-point AF detection](docs/features/spaf-subject-detection.md) under **Custom Settings → `a Focus`**, directly under **`a8 Limit AF-area mode selection`**.
- **`48-date-stamp` (`photo-shooting`):** [Date stamp](docs/features/date-stamp.md) — JPEG-only 7-segment film date stamp under **Photo shooting → Date stamp**.
- **`49-imenu-page2` (`controls-picctrl`):** [2-page `i` menu](docs/features/imenu-page2.md) — 24-slot 2-page Photo/Video `i` menu under **Custom Settings → `f1` / `g1` Customize `i` menu** (Page 1/2 & Page 2/2).
- **`50-face-priority` (`focus-lens`):** [Face priority AF](docs/features/face-priority.md) under **Custom Settings → `a Focus`**, directly under **`a8 Limit AF-area mode selection`** (optional SD model weights required for Registered VIP mode).
- **`51-ai-af` (`focus-lens`):** [AI AF tuning](docs/features/ai-af.md) under **Custom Settings → `a Focus`**, directly under **`a3 Focus tracking with lock-on`**.

**Menu layout & My Menu**
- **Custom Settings `a10 Focus point display`:** now contains **`Focus point color` (`40`) ONLY**.
- **Setup Menu:** **6 contiguous custom toggles directly above `Battery info`** (`Focal length display`, `Focus assist for non-CPU lens`, `Z8 lens body ID`, `Photo live view 60 Hz`, `Power-off shutter shield`, `Close shutter on lens change`), with Fenestra loader at top. `41-focus-spoof` relocated from `CSM a12` to Setup Menu + My Menu.
- **My Menu:** all 4 categories (**Photo**, **Video**, **Custom Settings**, **Setup**) enroll all new features cleanly.
- **Settings resets (`31-settings`):** 45 Reset All keys + per-menu Photo, Video and Custom resets.

**Consolidated fixes across the 9 banks**
- **`base-essentials` (10):** `01-language` unlocks all 13 sales regions (all 29 menu languages); `22-battery` flash-blink stability & overlap hide; `29-focal-length` `>=1000 mm` whole-mm safety; `19-pixel-shift` per-group mark, I/O error reporting, 1 s idle standby release & power-off cancel; `26-shutter-sound` clean CH/H+ restart, C15 nonblocking & timeout retention; `31-settings` 45 Reset All keys + per-menu resets.
- **`photo-shooting` (5):** `16-image-area` 8 photo crops, Retain-Off standard FX NEF compatibility, in-camera RAW Processing/Trim/Overlay, 8-row `d8 Limit selectable image area`, DX-lens distortion solver, playback zoom fix & true-aspect PiP navigator; `17-burst` 6-SubIFD aligned NEF, stock C7D5 lens/tail records, `MN 0x0045` crop rect & dual-card remaining shots; `18-hplus-fps` 14-bit Lossless RAW development on accelerated H+ & Focus Shift exclusion; `27-sub1s-interval` late-beat half-press AF fix; new `48-date-stamp`.
- **`video-log` (10):** `23-log-nr` independent High ISO Log NR; `21-desqueeze` HDMI exclude, EVF offset & corner brackets; new `46-vertical-video`.
- **`focus-lens` (5):** `38-noncpu-mf-assist` aperture-aware PDAF dot tolerance; `40-focus-box-color` (`CSM a10`); new `47-spaf-subject-detection`, `50-face-priority`, `51-ai-af`.
- **`controls-picctrl` (6):** `35-picctrl` cross-mode Cloud protection, B&W validation & empty Custom heading fix; `36-delete-button` secondary picker off-by-one fix, Playback `0x1E` fix & Movie Record bit-14 fix; `37-auto-unlock` PicCtrl button+dial, HLG `i` menu & `d6` `(0,2)` fix; `39-hide-creative20` heading hide + Load-settings clamp; new `45-clean-nef-grain`, `49-imenu-page2`.
- **`shutter-shield` (1):** `42-shutter-shield` Lens-change single-toggle cold-boot reopen, `S2` manual recovery fix & Phase-3 wake-bounce fix.
- **`focus-spoof` (1):** `41-focus-spoof` Setup Menu relocation + My Menu enrollment.
- **`qwerty-keyboard` (1):** `43-qwerty-keyboard`.
- **`af-models` (1):** `33-afmodels` (7 NOR slots, 16 selectable variants).

**Credits**
- Added attribution to **`BCLWC/Z502-Patch`** (Face Priority AF reference) and **`YCX81/z8-extended`** (Single-Point AF subject detection & AI AF tuning reference) in [Credits](docs/credits.md).

**Documentation**
- Rebuilt all hub, overview, menu-map, bank, known-limits, credits, app, and script docs in English and Simplified Chinese for **`v0.5.8 (Beta)`**.

## v0.5.7

**This version changes the firmware.** It corrects more than 60 faults in the mods, found by checking every mod against the others. The fixes were checked with tests on a computer and partly in an emulator. **They were not tested on a camera.** It adds no new mod, but some files and colours change. You can install it over any earlier version, see [Update from an earlier version](docs/install-and-flash.md#update-from-an-earlier-version).

**What you may notice after updating**
- **RAW files of HX, 4:3, 2.39:1 and 65:24 are now always full size**, about 31 MB, also with **Retain full RAW in crop** off. The crop is noted in the file. Before, Adobe programs refused these files or showed 4:3 as a square. Fewer fit on the card, and bursts are shorter. Pixel Shift pictures stay cropped.
- **H+ at 14 to 17 fps saves 14-bit RAW files.** They hold the 12-bit data, and Lossless stays lossless. Adobe programs should be able to read them; this is not yet proven with a file from a camera. Lossless files are about 27% larger, and the longest burst is a little shorter. Take a test picture first.
- **High ISO NR in Log has its own setting now.** It is Off until you choose a level.
- **The two switches Photo live view 60 Hz and Z8 lens ID are now in the Setup menu**, directly above Battery info, no longer under a12.
- **Reset photo shooting menu, Reset video recording menu and Reset custom settings also reset the added settings** of these menus. Before, only Reset all settings did.
- Photos and clips that you made before are not changed. How to correct the faults below in an editor is in [Known limits](docs/known-limits.md).

**Language and Wi-Fi**
- **All 29 menu languages can be chosen on every Zf.** Before, many cameras, for example from mainland China, still showed Nikon's short list.
- The optional **Wi-Fi region** also works on cameras with a stored region number that the option ignored before.

**Video**
- **H.265 at 3840x2560:** the bottom 16 lines no longer repeat.
- **1080p H.264 clips trimmed in the camera** keep their picture shape.
- **With a DX lens and Auto DX crop,** the 3:2 and 5.4K rows of H.265 and ProRes 422 are grey, and the badge shows the size that is really recorded.
- **S-Log3 and Log3G10 colours are corrected** in H.265 10-bit and ProRes 422. A colour table that was meant for them was never used. Greys stay the same. Skin and orange get a little more saturated, purple and magenta less, blue lighter. New clips do not match older ones exactly, so check your grade. This is calculated, not measured on a camera.
- **View Assist in playback** follows the clip, not the current Log setting. An SDR clip is no longer named S-Log3.
- **Anamorphic desqueeze:** all subject and focus boxes match the picture on the rear screen and in the viewfinder. HDMI gets them without desqueeze.
- Over USB, the camera no longer offers N-RAW sizes that it cannot record. Choosing 3840x2160 selects exactly that size.
- **HLG quality** can be set in the i menu in AUTO.
- **Changing from video to photo** with an Open Gate video size could freeze the camera so that only taking the battery out helped (Issue 17). The Open Gate code set up the live view again while the camera was closing it. It now leaves the live view alone, as Nikon's firmware does. Tested in the emulator, not on a camera.

**Photo**
- **Choose image area on the Delete or Fn button** steps through all eight areas. Before, it skipped 4:3, HX, 2.39:1 and 65:24.
- **d8 Limit selectable image area** now lists all 8 image areas (`FX`, `HX`, `DX`, `4:3`, `1:1`, `16:9`, `2.39:1`, `65:24`), with **Reset custom settings** and changed-setting asterisk support (untested on camera).
- **Retain full RAW in crop** with a DX lens and **Auto DX crop** on now greys out in the same camera states as with an FX lens.
- **4:3, 2.39:1 and 65:24 no longer depend on the photo/video lever** when you edit pictures, process RAW files in the camera or save lens correction data.
- **Multiple exposure and HDR overlay:** the single RAW files now follow **Retain full RAW in crop** and no longer take the crop of an earlier shot. Before, they were always cropped.
- **C15/C30 RAW files carry Nikon's lens correction data.** DX files should now show as DX in Apple programs.
- **Zoom in playback shows the crop** of HLG RAW files in HX, 4:3, 2.39:1 and 65:24. Before, with Retain on, it showed the whole 3:2 frame.
- **Interval timer with time-lapse video:** the video has the right framing in DX and 16:9. A RAW in these areas is saved cropped, also with Retain on, as on Nikon's firmware.
- **Trim** of a RAW-only picture taken with Retain on cuts the part you framed. Copies edited in the camera in 2.39:1 and 65:24 no longer look stretched in the list.
- Framing guides, focus area marks and the zoom overview follow the added areas.
- With a DX lens and Retain full RAW, the JPEG gets the right lens correction.
- **C15/C30:** JPEGs still being saved are no longer lost and keep their own quality and size, the first burst no longer waits for the card sound, and the quality or size dial is no longer locked right after switching.
- **C15/C30:** Image quality and Image size are no longer grey while Hi-Res Zoom is ON. Before, only Normal JPEGs were saved.
- Focus shift with a custom H+ speed is planned in the right bit depth.
- **Intervals of 0.1 to 0.4 and 0.6 to 0.9 seconds:** with Focus before each shot, the camera also refocuses before a late shot.
- The number of shots left is right at once after switching to C15 or C30. After a change of RAW recording inside C15 or C30 it is still updated late.
- **Pixel Shift:** a set shot in another image area is now called **Unsupported crop**. Before, it was called Corrupt NEF, although the files are fine.
- Pixel Shift merge: after a cancel, pressing Merge again no longer saves a finished set a second time.
- **Switching off during a Pixel Shift merge** cancels the merge, and the camera waits until the card is no longer used. Read in the code and checked in the emulator, not on a camera.
- **The image area badge** in photo live view no longer stays on DX or 4:3 after you change between these two areas.
- **After an Open Gate recording,** photo live view no longer uses the video layout while the clip is still being saved.

**Lenses**
- **Lenses without contacts:** the focus point turns green and stays green while the picture is in focus. With such a lens on the FTZ, the in-focus range now follows the aperture.
- Focal lengths of 1000 mm and more with a decimal place no longer stop live view.
- The white focus box sits exactly on the focus point.

**Controls**
- **Delete button:** Playback and Record videos work, it no longer does its shooting job inside menus, and its settings no longer end up on the Fn button.
- **Set Picture Control on a button** works in AUTO.
- **Set Picture Control no longer freezes** when a Cloud Picture Control is stored but no own control, or with Hide Creative on.
- **Hide Creative Picture Control** also hides the title of the group, and loaded settings no longer bring back a hidden one.
- **Imaging Cloud slots** and the B&W lever position are no longer mixed up. The camera warns when the other mode uses a slot.
- d6 Shutter type shows the type that is really used.
- **My Menu** accepts Auto DX crop, Retain full RAW in crop, Focus point color and Video bitrate (H.265) / Video quality. With an H.264 file type that last row is grey there.

**Shutter Shield**
- The shutter opens at power-on in two rare cases in which it stayed closed.
- If the shutter stays closed after an error, pressing the shutter button opens it in more cases than before. It can still refuse during a battery or temperature lock, while the camera switches off, and after certain shutter faults. Up to v0.5.6 the camera could ignore that press until it was restarted.
- If the shutter fails to close, the camera waits before it uses the sensor again.
- With **Power-off shutter shield** on, switching the camera off no longer starts it a second time. Checked in the emulator, not on a camera.

**Display, sound and system**
- Battery digits no longer cover the shots counter or the zoom display.
- An open Setup menu shows changes at once.
- Automatic power-off is no longer left blocked after a Pixel Shift merge that ends while another screen covers its page. Read in the code and checked in simulation, not on a camera.
- **Sounds from the card** play on every shot of a fast burst (C30 always uses Nikon's sound), stop when you choose Default, and are no longer lost after a slow card read or after something else used the speaker.
- Shutter sound from the card: a shot during a menu or touch sound no longer makes the following burst silent.
- The camera's own check of the version number for online updates is Nikon's again.
- **Card modules (Fenestra):** badly named or macOS `._*` files in `FENESTRA/` are skipped instead of stopping module loading, **Clear abnormal flag** can clear a damaged `boot-zf.flag`, and the first-start time limit counts the module's own run instead of wall time (untested on camera).

**App**
- **After a recovery with settings that stopped, the app remembers that the settings are not finished.** Before, a later check of the firmware alone could say that everything is fine. It also refuses settings from a backup that was clearly made after that write began, because they can be half-written, and asks you to confirm a backup whose date is unclear. A wrong computer clock is not noticed.
- **The same file can be chosen again after a write that stopped at the final comparison.** Before, the app only compared it again and offered no write.
- **A camera backup without its 2 checksum bytes is no longer refused in Recovery** when it holds your own choice of mods. The camera's update menu can leave them empty. The app restores Nikon's original, rebuilt from it. An unknown AF model from such a backup is not kept, because nobody can say whether it is complete.
- The app recognises v0.5.7 in a backup, like all earlier versions.

**Guides**
- All guides were read again and corrected in English and Chinese: installing, updating, going back to Nikon's firmware, card speeds, limits and menu names.

## v0.5.6 · December 23, 2026

**This is an update of the app and the guides only.** The mods are the same as in v0.5.5, and the finished firmware is identical, byte for byte. If v0.5.5 is already installed in your camera, you do not need to install it again.

**Repository**
- **Old versions and downloads were removed** because they contained small pieces of Nikon's data. The history starts again with this cleaned version. The firmware it builds is exactly that of v0.5.5.

**Guides**
- **Clearer warnings:** one red picture on every page, and the details on the front page and in the install and recovery guides: AI-generated code, no support, rules for issues, no Nikon code or keys.

**App**
- **Recovery now asks whether the chosen backup really works**, before the last warning. A checksum only shows that a file is complete.
- **Safer USB, after a comparison with ZFlashKit's source code:**
  - The app takes only a camera in SAPP for the camera, never another USB serial device.
  - The bootloader is also checked after a write that stopped. If it ever changed, the app says: do not switch off.
  - If the cable comes loose during an install or a recovery, plug it back in within 25 seconds, in any USB socket. The app checks that it is the same camera and continues. After that time it stops: restart SAPP and run the job again; written blocks are skipped. A different or unidentified camera gets no more writes. It tries this a few times. A backup or a comparison continues in the same USB socket.
  - If the drive with the backup folder disappears during a write, the app finishes the write and the final check without it.
  - A recovery that restores settings checks right before the first write that it is still the camera it has read.
- **The app now explains the lamp codes of SAPP** and when it is safe to unplug and restart: after a confirmed fault, never while the lamp shows 5 blinks.
- **Backups made by v0.5.5 work in the new app**, for recovery and as a starting file. Tested with a simulated camera that v0.5.5 had written only halfway.
- **Wi-Fi region:** choose which of Nikon's nine Wi-Fi channel lists the camera uses. Off by default. Only the main firmware changes. Not yet tested on a camera.
- **A backup of an already modded camera is now enough to install**, for every published version since v0.2.0. The app rebuilds Nikon's original C 3.01 from it, including the original AF models, and continues only if its SHA-256 is exactly Nikon's.
- **Backups with mods from other authors work too**, as long as they changed only a small part of Nikon's own code and data.
- **An AF model from someone else no longer stops anything.** The app warns, and you choose: overwrite it with the AF models of the app, or do not touch it. This needs no internet. If Nikon's AF model cannot be restored, the app says so and offers the ways that still work.
- **The SD card way asks you to make a backup first, in step 4**, at least of SNOR (settings and factory calibration). It does not force one. The SD card way is now only in step 3, no longer in the Tools menu.
- **Format card… on a Mac now always makes FAT32 with an MBR partition table**, whatever the size of the card. Before, cards over 32 GB got exFAT. The app then reads the card back and reports an error if the format is wrong.
- **Format card… now also works for cards in USB readers and for cards the Mac cannot read.** The system disk is always refused. On a Mac, hard drives and SSDs are refused too. On Windows, the format window opens for memory cards and all USB drives, also external hard drives, never for built-in drives. A card in a built-in reader that Windows reports as a built-in drive needs Windows Disk Management. Right before formatting, the app checks again that it is the same card. A drive that does not answer no longer blocks the app on a Mac.
- **New: Tools → Format a card back to GPT…** gives a card GPT and exFAT again, with the same two warnings.
- **If formatting fails, the app now says how to finish:** with Disk Utility on a Mac or Disk Management on Windows, and with which settings.
- **Writing over USB is faster and survives short USB dropouts.** Before, every block opened three new connections. Now 64 blocks share one. If USB breaks off, the app reads the last blocks again and continues where it stopped. Backups and checks repeat by themselves.
- **The screen now says that only the changed blocks are written.** The comparison before it still reads the whole camera.
- **Over USB, no firmware file is copied to the memory card any more.** The app always writes only the blocks that differ, directly over USB, and checks every block. The option **Full EG (All 1,208 units)** and `--flash-mode` of the command line are gone: the result was the same, only much slower.
- **The app needs much less memory.** It holds one copy of the firmware or the flash at a time and frees it right after use. Measured on a Mac: 1.2 GB before and 0.3 GB now for an SD card build, 840 MB before and 330 MB now for a write over USB.
- **Windows: more reliable on any PC.** The command line finds the camera by its USB identity, an empty card reader no longer opens a "no disk" message, and if the window cannot open, the app says why. A weak PC with one processor core and no graphics card is enough. According to the program files it needs Windows 10 version 1607 or newer; this oldest version was not tested.
- **The Mac app gives memory back right after use.** After several large jobs the window kept up to 670 MB, now about 10 MB plus what the window itself needs. The backup and the new firmware are in memory before the first block is written.
- **The window can be as small as 640 × 450** on Windows and Mac. Everything scales down to fit, and nothing is cut off.
- If the camera is unplugged on Windows, the message now shows the real reason.
- **On a very busy computer, reads go on in smaller pieces** instead of giving up.
- A write no longer stops halfway if the backup folder disappears and the app is in a write-protected Windows folder. A removed drive and a damaged receipt now give a plain message.
- The USB tool also runs from a fresh copy of the source code. Before, it did not find its SAPP file there.
- A backup that the app itself read from a camera is no longer called damaged when only the 2 checksum bytes at the end are old. Some other tools leave them like that.
- The app refuses to copy a SAPP other than its own to the card, and **Check connection** reports a SAPP that cannot write single blocks.
- **New: Check again.** If all blocks were written but the last comparison broke off, the app reads the camera once more instead of asking for a recovery.
- A write that is refused before the first block now says **Nothing was written to the camera**. It no longer looks like a write that stopped halfway.
- Only one job can use the camera at a time, also with two copies of the app or the command line.
- **Recovery writes a modded file back only if the app itself read it from a camera.** From any other modded file it restores only Nikon's original.
- Error messages for a stopped SAPP, a flash error, a changed backup or camera and a damaged block are now plain sentences in all four languages.
- **The app and the guides now say how to format the card: on the computer as exFAT with Master Boot Record, or with Format card… in the app, but not in the camera.** After formatting in the camera, the app may not see the card correctly, and no files can be copied to it.
- **Open Backup Folder** is now also in the **Tools** menu, on the Build / Flash page, in Recovery and on the last page.
- In Recovery, the list of saved firmware begins with Nikon's original.
- The SHA-256 field keeps the cursor while you type. Before, only the first character arrived.
- A key file shows **KEY FOUND, NOT CHECKED** until it was really checked.
- While a dialog is open, nothing behind it can be pressed, also not by screen readers or automation.
- An empty folder that macOS left behind after a drive was pulled out is no longer listed as a drive.
- An unmodified starting file must have Nikon's exact SHA-256. A modded one is compared with the published releases, or its checksum must be correct. Damaged files are refused.
- **If a file cannot be used, the app says what to do:** reinstall Nikon's C 3.01, or choose a file with the original EG, which is checked by its SHA-256.
- **New check before every build:** every changed place, the code around it, and that each hook leads to real code.
- **Recovery can go back to Nikon's original without a stock backup.** Pick a backup with mods and choose **Nikon's original, rebuilt from it**.
- **The mod files no longer contain copied pieces of Nikon's menu, video and photo tables.** They only say where to copy them from in your own firmware. The finished firmware is exactly the same as before.
- The app contains neither Nikon's firmware nor Nikon's AF models. It holds a repair code, a kind of checksum that cannot be turned into firmware on its own, and one published AF model per subject, locked with a key that only a real C 3.01 firmware gives.

**Building the SD card file**
- **`merge.py` now needs your own keys** (`--key-json`, or `--stream` with `--k8`). The app's SD card build already did. This project does not provide keys. The USB way still needs none.
- `merge.py` and the app's SD card build accept only Nikon's original C 3.01 file, checked by SHA-256. Backups and modded files work only over USB.

**Tested**
- On the owner's Zf: complete backups and comparisons, and eleven selections of the v0.5.5 mods and Nikon's original written over each other. Only the blocks that differ were written, and the whole camera was then read back and was identical to the built file.
- Not tested yet: starting the camera with each of these selections, the SNOR recovery on a real camera, and a write through the app's window on Windows.
- **From Windows, on the owner's Zf:** the way back to Nikon's original and a full installation of all mods, 341 blocks each, with the app's own USB tool. A new backup after each write was identical to the expected content, byte for byte. After the installation the camera started normally, with version 03.01.02 and the mod menus. It was not started with Nikon's original in between.

### The new app and guides

A new, guided app and new guides. **The firmware is the same as in v0.5.5:** if your camera already runs v0.5.5, you do not need to install it again.

**App**
- The top bar and the buttons follow the order of the work: Select Mods, AF Models, Prepare, Back up, Build / Flash. **The last step appears only after the backup was compared with the camera.**
- One folder for everything: you choose it at every start. Backups, builds, settings and temporary files stay in it. The app saves nothing anywhere else on the computer. Settings of earlier versions are not read.
- All drives are detected, except the system disk, floppy disks, CD/DVD, network drives and disk images. Drives that are not SD cards are in a submenu. Nothing is preselected, and every choice needs a second confirmation.
- The app asks whether the camera is fully working before it makes a backup. A backup works with any valid firmware version. It only reads, so these steps show no warnings. Installing the mods still needs C 3.01.
- Verify backup: a second full read of the camera, compared with the saved file byte by byte. Writing is locked until both are identical.
- The backup holds the bootloader (BL), the firmware (EG), settings and calibration (SNOR) and a complete copy. `SHA256.json` beside the files says what each one is, and the app uses it to check them. The bootloader can never be written.
- **Tools → Recovery** writes a chosen firmware (EG) back. **Tools → Advanced recovery** also restores SNOR of the same camera, behind its own caution. Both need no new backup and never install mods. A brown bar marks recovery mode on every page and holds the button **← Back to normal mode**.
- Prompt and button for formatting the card, a check of the card's format, and two confirmations before every erase, copy and write.
- The live log and the progress bar are always visible while the app reads or writes. Every written block has its own line. The bars move in small, real steps: several times per second while reading, and three steps per block (check, write, verify) while writing.
- During a transfer all other buttons are locked. Closing the app asks twice, also with Command+Q or Alt+F4. After a force quit during a write, the next start explains what to do.
- Optional SHA-256 check for any file. A wrong file is refused at once, with a hint which one to choose.
- Agreement to the disclaimer at every start.
- Same fonts and layout on Mac and Windows.
- Recovery says on its first page that it needs an earlier backup or an EG dump.
- The licences of all fonts, tools and subject-detection data in the app are included. They are open source or free for non-commercial use. [NOTICE](NOTICE.md) also names the few items that come from Nikon.

**Fixes**
- A write continues if the app is closed. Before, the camera could be left with a mix of old and new firmware.
- The Mac no longer goes to sleep during a transfer.
- A damaged SAPP history no longer blocks backup and recovery.
- A failed backup folder is renamed to `INCOMPLETE-do-not-use-…`. A damaged stock backup no longer hides an older good one.

**Guides**
- **New: [SAPP lamp codes and errors](docs/sapp-error-codes.md)**, with when it is safe to unplug, and [recovery with the ZFlashKit app](docs/recovery.md#recover-with-zflashkit) for the case that this app fails. The guides of the parent project are linked at the top of each section.
- Every guide says that support is not available.
- New section on [updating from an earlier version](docs/install-and-flash.md#update-from-an-earlier-version). A camera that already runs zf-mods can be used directly.
- New install and recovery guides with pictures, new README and feature list, and new pages for Shutter Shield and the QWERTY keyboard.
- New pages for the app on [Mac](docs/macos-app.md) and [Windows](docs/windows-app.md).
- New [card speed](docs/known-limits.md#card-speed) table for the added video formats.
- All menu pictures were taken again with the current firmware.

## v0.5.5 · December 21, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

Upgrades **Shutter Shield (`42-shutter-shield`)** to camera-verified **Rev-6.1** (eliminating Viltrox ETZ / FTZ open-close oscillation & stuck-shutter glitches, fixing bare-mount cold-boot auto-open, and enforcing decoupled state-aware single-shot motion invariants), reorganizes the repository into clean `scripts/` / `docs/` / `app/` / `modules/` trees with regrouped 9-bank maintainer build scripts and structured bilingual docs, ships native **Windows x64 portable** & **macOS arm64** desktop apps (`ZfFirmwareRepacker`) alongside the portable build-scripts archive, adds zero-secret key validation + GUI key input boxes, hardens backup integrity & fail-closed recovery, and verifies cross-OS / relocated-folder build execution. Same two update targets, `03.01.00` and `03.01.02` (**33 features, 3,228 records, 6,362,216 changed bytes**, `library.json` `7f49ecb8…ff2`; `03.01.00` pkg `d4fc09e6…c37` / EG `c80bed94…ceb2`, `03.01.02` pkg `d8eafa5c…fee` / EG `26c2351b…10f`).

- 🟢 **Shutter Shield Rev-6.1 (`42-shutter-shield`, 17 hooks, `8,192` B, camera-verified on Nikon Zf):**
  - **Decoupled Power-ON & Lens-Change State Machine:** Power-ON unconditionally auto-reopens the Rear curtain (including bare-mount / unchipped manual lenses) while keeping the Switch-OFF battery/card boot guard intact; Toggle #2 (`Close shutter on lens change`) only triggers on hot lens detach/attach while powered ON.
  - **Viltrox ETZ / FTZ Bounce & Stuck-Shutter Fixes:** adds monotonic Nikon RTOS clock (`0x40D3288C`) debounce (`250 ms` Z-mount / `400 ms` FTZ detach, `350 ms` post-open settle, `1 s` inter-cycle cooldown, `10 s / 3-cycle` oscillation breaker), atomic worker request swap & compare-clear (so detach never erases `STARTUP_COLD`/`WARM_CANCEL`), fixes `H6` ABI register preservation and CAPCOM `TX` vs `PG8`/`Arm2` suppression symmetry, enforces strict 1-shot-per-state (`OPEN` → never open; `CLOSED` → never close) with physical PI verification under lock, and passes **32/32** Unicorn suites (`f42_verify`), `check_flow`, `check_hook_frames`, `6/6` release gates (`34/34` causal regressions), `120/120` feature validators, and live Nikon Zf hardware testing (🟢).
- **Clean Repository Reorganization, Structured Bilingual Docs & Regrouped Mod Build Scripts:** Separated the repository cleanly into `scripts/` (`merge.py`, `build-windows.ps1`, `build-windows.bat`, `library/`, `sapp/`), `docs/` (monolithic `README.md` / `README.zh-CN.md` split into structured bilingual guides linked from concise landing pages), `app/` (desktop app docs), and `modules/` (only the 2 compatible optional `.wlm` modules `zf-overheat` and `zf-topscreen`); removed `archive/` (221 legacy files), 9 built-in-duplicate modules, legacy wrappers, and scratch clutter; regrouped all 33 maintainer firmware features into 9 structured, heavily commented bank scripts (`firmware/mods/*.py`, gitignored in public `zf-mods`) with exact EG & `trace.json` verification across all 64 glue masks and adapted `zf-fw-repacker` natively with zero GUI regressions.
- **Native Windows x64 & macOS arm64 Desktop Apps (`ZfFirmwareRepacker-v0.5.5-Windows-x64.zip`, `ZfFirmwareRepacker-v0.5.5-macOS-arm64.zip`):** Windows switched to `eframe` `wgpu` (Direct3D 12) renderer with Windows symbol font support, self-contained CPython 3.13.18 + pySerial + `sapp.exe`, macOS signed Python native stdlib extensions, unified SD bus/volume-identity checks, LF-normalized checksums across OSes, and full native GitHub Actions window-rendering (24 frames × 2 OSes) + 25/25 cross-platform parity verification.
- **Windows USB/Serial & Script Completeness (`ZFlashCli` / `ZFlashKit` audit):** `scripts/sapp/rev43_usb.py` normalizes `\\.\COMn` (`COM10+`) with explicit flow control disabled; `scripts/sapp/zf_sapp_usb.py` uses `CREATE_NO_WINDOW` for child `sapp.exe` calls and `SetThreadExecutionState` keep-awake during active USB NOR transfers; `platform.rs` grows `QueryDosDeviceW` buffers dynamically and sorts `COM*` numerically; adds full native Windows scripts (`scripts/build-windows.ps1`, `scripts/build-windows.bat`, and `zf-fw-repacker/scripts/build-windows-full.ps1`).
- **Zero-Secret Key Validation & GUI Key Input Boxes:** Adds zero-secret cryptographic key validation (`zf-repacker validate-key` and `scripts/library/package.py`, outputting `KEY FAIL` if any single key fails) and adds editable `Key JSON`, `Stream + K8`, and masked in-memory-only `Manual Hex` (`AES-256 KEY`, `CTR IV`, `K8 SUFFIX`) input boxes + inline `Validate Key` button in the GUI. Zero keys exist anywhere in the repo, history, or preferences (`.gitignore` fortified).
- **Backup Integrity & Fail-Closed Recovery Hardening:** Independently reports capture integrity, HW anchors, payload SHA-256, and standalone CRC trailer status (`valid` / `erased_ffff` / `stale` / `mismatch`); adds 6-unit SAP1 `nor-hash` HW anchors and per-chunk CRC-32/SHA-256 receipts; fixes GUI Round 1 anchor messaging when no HW anchors ran; refuses blind CRC recomputation over unverified payloads; admits verified/reference-matched (`scripts/sapp/eg-references.json`) backups safely onto temporary copies without modifying raw backups.
- **Location-Independent Build Scripts:** Tested on macOS and Ubuntu Linux VM with all folders and CWDs separated; fixes `._*` AppleDouble handling, Apple `/usr/bin/python3` OpenSSL loading, `--check-hashes` with external stock paths, and public/relocated `sync-and-build-release.py` operation.

## v0.5.4 · December 21, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

Built cleanly on `v0.5.3`, `v0.5.4` upgrades **Shutter Shield (`42-shutter-shield`)** to **Rev-6.0 (17 hooks)** after an 8-agent cross-validated deep RE audit (4 Gemini Pro + 4 DeepSeek) — eliminating the cold-boot no-open / ignored-S2 / auto-off black-screen bug, removing the `H8a` shutdown-inhibitor hold, restoring native `0x40F26C8C` timing-generator completion on suppressed PG8/Arm2 paths, enforcing positive power-off eligibility (blocking Standby Timer `App=3/SysC=2`), fixing physical body S2 (`0x40`) + deferred (`0x10`) isolated recovery, and hardening all 5 lens-event/FTZ edge cases — upgrades **Photo LV 60 Hz & Z8 Lens Body ID (`41-focus-spoof`)** to ARM64 atomic `ldar`/`stlr` session-latch ordering, fixes the **SAPP SAP1 `probe` hex-opcode crash and `--upload` invocation** alongside bundled **`AnyZcam/ZFlashCore v0.2.1` `SAPPLED.BIN`**, redesigns **`ZfFirmwareRepacker-v0.5.4-macOS.zip`** into a **Full Studio Shell** with a unified 7-stage release pipeline, and adds top-of-README **Recovery to Stock `C 3.01`** instructions and public upstream credits. Same two update targets, `03.01.00` and `03.01.02` (**33 features, 3,228 records, 6,361,887 changed bytes**). Status marks: 🟢 confirmed on a camera, 🟡 built and checked in simulation/QEMU with full camera testing pending, ⚠️ known limit.

### Shutter Shield (`42-shutter-shield`, Rev-6.0)

- 🟡 **17-hook Cross-Validated Shutter Shield (`42-shutter-shield`, independent `shutter-shield` bank, `22` records, `7,433` changed B / `7,820` B code, `372` B free):**
  - **Boot & Cold-Open Architecture (`H8a` removed, `H6` relocated to `0x40F0BFA0`):** removes `H8a` (`0x40F0D23C` restored to stock `bl 0x40CACD80`) and its deferred shutdown-inhibitor watchdog completely; simplifies `H8b` (`0x40F0C010`) to a pure `boot_400_done` observer; relocates `H6` from `0x40F0CFC0` (restored stock) to `0x40F0BFA0` (post-`4902`/`4901` priority checks, guarding `w24 != 0 && w22 == 0 && [0x0A03CC4670] == 6`, clearing `DSID 0x242B = 0` on `OPEN_OK`); validates `cre_notify_thr` (`tskid >= 1 && flgid >= 1`) with repeated-init protection; guards bypassed PI reads (`[0x0A03CC544C] == 2`).
  - **Positive Power-Off & Non-Blocking Cancel (`H_P3`, `H2`, `H4a`, `H10`):** replaces negative shutdown-reason exclusion with a positive allowlist (`APP_REASON ∈ {0, 1}`, deferred `S+0x38 ∈ {0, 1}`, effective SysC `== 1` — explicitly rejecting Standby Timer `App=3/SysC=2`), requires confirmed Power-ON wake (`wakeup_seen && wakeup_is_pwron`) in `H_P3`, converts `H2` cancel (`0x40D6B250`) into a non-blocking observer queuing `WARM_CANCEL` to `SHSHLD` (preventing App-thread stalls before `0x40D5A5B0` and preserving stock double-reread), and makes `H4a` (checking `FN_CLEAN_ENABLED` first) and `H10` strictly read-only drains (`sh_wait_motion_idle_ro`).
  - **CAPCOM / Timing-Generator Integrity & Mechanical Safety (`PG8`, `Arm2`, `H5`, `sh_close_auto`):** calls Nikon's native `0x40F26C8C` on suppressed PG8 (`0x0A02ADAB28`) and Arm2 (`0x0A02ADAB30`) paths so `TG_EXEC (0x0A02931F50)` is restored to `0x13` and `0x0A03CC4DD0` completion bits never stall; removes premature `H5` `440C` clearing; rejects unverified `0x800000` wait timeouts before `FN_COIL_CTRL(0)`; adopts Nikon's native `0x40F13430` reopen wrapper and `0x4051C5B0` Setup toggle helper; fixes `sh_clear_closed_ui` to verify vtable slot `+8` (`0x40F9C5F8`) and skip clearing `0x2420` while fatal `0x1031` is active.
  - **Physical Body S2 (`0x40`) + Deferred (`0x10`) Recovery (`H11`), Generation-Bound `H7`, & 5 Lens/FTZ Fixes:** isolates `H11` (`0x40D5BD2C`) manual S2 presses (`0x40` physical body S2, `0x10` deferred, and all nonzero `0x0408001B` sources) into dedicated `pending_s2_req` (never clobbered by lens/power work), verifies worker `flgid >= 1` before consuming, and preserves Nikon's `0x0A0336F519` press/release pairing; binds `H7` (`0x40F135AC`) to `cmd0_tx_gen != open_tx_gen_snap` + valid PI settle; qualifies all SysC lens events (`03`/`04`/`05`/`06`) against live `LDET` & `LENS_PROTO`, clears stale FTZ latch on `H9(1/3)`, and enforces `lens_gen` + `sh_is_lens_ready` under lock.
  - **Verification:** passes **25/25** Unicorn ARM64 suites (`f42_verify`), `check_flow.py`, `check_hook_frames.py`, `6/6` gate checks (`34/34` causal regressions), `126/126` release checks on both `03.01.00` and `03.01.02`, and live 4-core `zf-qemu` Run 1 (native `0x4051C5B0` UI toggles + Phase 3 PoNR close with `TG_EXEC=0x13`) & Run 2 (Switch-OFF `C5=1` boot: 22 stock `ZF_ACCESS_LED` pulses, 0 shutter movements). Real-camera field verification of Rev-6.0 pending (🟡).

### Focus & Lens Compatibility (`41-focus-spoof`)

- 🟡 **ARM64 acquire/release atomic session latch (`41-focus-spoof`, `21` records, `1,283` B):** upgrades all `SESSION_Z8ID_RAM` (`0x0A04D83840`) accesses across all 4 `MlLens` lifecycle hooks and 7 SPI1 TX/RX sites to `ldar`/`stlr` for cross-core visibility; passes `f41_verify`, `check_flow.py`, `check_hook_frames.py`, and `126/126` release checks.

### Battery Percentage HUD (`22-battery`)

- 🟡 **Dynamic Photo LCD/HDMI font-fit & Video HDMI layout (`22-battery`, `19` records, `9,640` B code, `600` B free):** replaces static Photo LCD shrink thresholds with live `FN_MEASURE_TEXT` (`0x40329284`) descending font-fit (`28 px 0x4AD → 26 px 0x4B0 → 24 px 0x4B3 → 22 px 0x4B6 → 18 px 0x4BC`) against `budget = gap - 3` (guarantees zero overlap and zero left-jump), exempts 1-digit (`0–9%`) at full `28 px`, caches `applied_fit_budget` in `STATE+0x28` for zero-redraw steady-state ticks, enables `L_ABOVE` on Video HDMI (`w28 == 1`) matching Video LCD, fixes `from_cont` `bx0 == 657` in `SYNTH_620`, updates `is_our_font` for `0x4B0`/`0x4B3`, and leaves **EVF (`w28 == 2`) 100% untouched** (`14/14` Unicorn ARM64 scenarios in `f22_verify`, `126/126` release suite).

### SAPP USB Tools, Full Studio Shell GUI & Unified Build Pipeline

- **SAPP SAP1 USB fixes (`tools/sapp/zf_sapp_usb.py`, `tools/sapp/rev43_usb.py`, `SUITE_VERSION = "v0.5.4"`):** fixes `_bitmap_supports()` crash (`invalid literal for int() with base 10: '0x01'`) when `sapp hello` (`ZFlashCore v0.2.1`) returns hex opcode strings, adds `--flash-mode {diff,full}` (unit-diff `nor-push` + boot-hash check + 8-chunk `nor-pull` backup/verify when supported, automatic safe fallback to SAP1 `flash eg --upload --in <path>`), parses live `sapp` NDJSON byte/unit progress (`host_bytes`/`announced` and `done`/`total`), expands `~` on CLI paths, strips macOS `._*` sidecars in `stage-sappled`, and bundles clean upstream `AnyZcam/ZFlashCore v0.2.1` (`a4e9eb9`) `--dev-extract` (`PAYLOAD_DEV_EXTRACT=1`) `SAPPLED.BIN` (SHA-256 `f5e90f13…d2f5`, `324,028` B — enabling `0x33 nor-hash`, `0x34 nor-pull`, and `0x3a nor-push`).
- **Full Studio Shell macOS App (`ZfFirmwareRepacker-v0.5.4-macOS.zip`):** redesigned top 3-step interactive stepper (`1. Select Mods → 2. AF Models → 3. Install`), persistent right-side Live Build Summary Inspector Rail with dynamic W2 code-cave capacity meter, `Tools ▾` dropdown & Light/Dark toggle, unified Step 3 `SAPP Flash` / `Build FW` segmented switcher & Action Dock, persisted `Diff only (Fast)` / `Full EG` flash mode toggle, **3-stage real-time `0% → 100%` progress bars** (`1/3 First Read & Build`, `2/3 Writing Camera NOR`, `3/3 Post-Write Verification`), enlarged vertical transfer log viewer (`320–460 px`), and complete README feature/menu & recovery guides.
- **Mandatory Camera NOR + `SNOR_USER` Backup-First SAPP Flow (`tools/sapp/{constants,rev43_usb,zf_sapp_usb}.py`, `ZfFirmwareRepacker.app`):** removes the external Stock EG file picker from SAPP Flash and enforces backing up **both** the full 128 MiB NOR (`nor-full-128m.bin`, `nor-bootloader-0x00000000.bin`, `eg-live-before.bin`) and the camera's unique `SNOR_USER` calibration partition (`snor-user-0x05980000.bin`, `0x05980000..0x08000000`, `40,370,176` B) directly from the camera first; uses the camera's own backed-up Stock `C 3.01` EG automatically as build & stock-restore input, never deletes any user backup folders, and provides an always-available **`Open Backup Folder`** button.
- **Cross-OS build & SAPP scripts (`merge.py`, `tools/sapp/rev43_usb.py`, `tools/sapp/zf_sapp_usb.py`, `sync-and-build-release.py`):** adds pure-Python `merge.py --check-hashes` (works identically on macOS, Linux, and Windows without `shasum`/`sha256sum`), guards POSIX-only `fcntl`/`termios`/`tty` imports in `rev43_usb.py` so `zf_sapp_usb.py` runs cleanly on Windows (`COM*` via `winreg`, `sapp.exe`) and Linux (`/dev/serial/by-id/*` + `/dev/ttyACM*`), removes all hardcoded workstation paths from `sync-zf-mods.py`, and replaces the macOS-only bash release driver with a pure-Python 3 cross-platform `sync-and-build-release.py` orchestrator.
- **Unified 7-stage release pipeline & checksums (`RELEASE-HASHES.txt`):** single-source SAPP sync + SHA-256 parity check, 10-corner `check_flow` across 64 glue masks, `cargo clippy --workspace --all-targets -- -D warnings` (0 warnings), `40/40` Rust release tests (incl. 4-language × 9-resolution responsive layout & rendered meter animations), `91/91` `zf-repacker mods verify`, `33` features, `3,228` records, `6,361,887` changed bytes (`library.json` SHA-256 `85d40245…a666`). Package SHA-256: `03.01.00` `cbc1d175…9abe` (EG `df6a5f9d…6090`, flashed live via SAPP GUI `exit 0`), `03.01.02` `402376ab…b769` (EG `11555543…3789`).

## v0.5.3 · December 21, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

Built strictly on official `v0.5.2` (`87cd01a`), `v0.5.3` hardens **Photo Live View 60 Hz & Z8 Lens Body ID (`41-focus-spoof`)** with a **13-hook `MlLens` mount-session lifecycle latch** and an **unconditional Movie-mode guard** (promoted into its own independent selectable bank `focus-spoof`), upgrades **Shutter Shield (`42-shutter-shield`)** to **Rev-5.1** (late Phase-3 Point-of-No-Return power-off close, 12-flag hardware motion interlock, fail-closed Switch-OFF battery/card boot passthrough preserving stock status LED behavior, fast electronic lens/cold-boot auto-reopen, and untouched stock S2 Shutter-Closed recovery — verified on real Nikon Zf hardware + live 4-core `zf-qemu` + 21 Unicorn suites), and ships synchronized **`ZfFirmwareRepacker-v0.5.3-macOS.zip`** (`base-essentials` + **8 cohesive zero-conflict selectable banks** / **256 combinations** / **16 AF model variants**, unified Keyless USB SAPP Flash + SD Card Build FW). All 31 other `v0.5.2` features remain bit-for-bit identical to official `v0.5.2` (`87cd01a`). Same two update targets, `03.01.00` and `03.01.02` (**33 features, 3,228 records, 6,361,776 changed bytes**). Status marks: 🟢 confirmed on a camera, 🟡 built and checked in simulation/QEMU with full camera testing pending, ⚠️ known limit.

### Shutter Shield (`42-shutter-shield`, Rev-5.1)

- 🟢 **Hardened 17-hook Rear-curtain Shutter Shield (`42-shutter-shield`, independent `shutter-shield` bank, `22` records, `7,661` B):**
  - **Late Phase-3 Point-of-No-Return power-off close (`H_P3` @ `0x40D65F80`) & Phase-4 power-cut drain (`H10` @ `0x40D664A4`):** closes the Rear curtain only after Nikon's native Phases 0/1/2 finish (~1.1 s: LVStop, Touch off, Lens off, Clean-at-shutdown, SNOR/Card/LED flush), so rapid `OFF → ON` flips cancel cleanly with zero shutter clicks. Matches Nikon's stock shutdown-reason table `0x43D6DBA0` (`APP_REASON != 2`, primary/deferred SysC reason `!= 4`, `DSID 0x2401/0x2402 == 0`) to skip Dead Battery/Overtemp, and leaves SysC Phase 1/2 polls (`0x40D65ED8`, `0x40D65F4C`) 100% stock.
  - **12-flag hardware motion serialization & post-`Mg2=0` settle (`C1`–`C5`):** sends `CAPCOM_SEND(cmd=2)` before `TG_PREP(0x0F)`, requires both `[4E44] == 1` and live `Mg2` coil `[0x0A02932039] == 1` for Fast Path, holds `closing_lock` across Rear-curtain fall/PI/settle, refcounts in-flight CAPCOM TX (`cmd 0, 2, 3, 4, 7, 8`), verifies physical PI + `[45AC] & 0x187F == 0` in `H7`, guards `H2(0x05020103)` against post-PoNR (`SYSC_PHASE_FLAGS` bit 3) and non-resuming aborts (`[x1] == 1`), and preserves stock S2 Shutter-Closed popup recovery (`0x0A0282D800 → 0x40D58114` untouched).
  - **Fail-closed Switch-OFF boot guard & fast lens/cold-boot reopen (`C6`–`C8`):** captures Nikon's exact `0x40D65448` wakeup discriminator (`([x1+0] | 2) == 3`) at `H2(0x05020101)` so Switch-OFF battery/card/USB wakeups never actuate the shutter or stall startup barriers (preserving stock access/status LED behavior). Tracks authoritative `MlLens` protocol via `H9` (`0x41042EA4`) for instant electronic Z-mount & FTZ CPU F-lens detach close and attach/cold-boot reopen while ignoring empty FTZ and non-CPU manual lenses.
  - **Verification:** audited across all hooks by 8 independent analyses (4 Gemini Pro + 4 DeepSeek), passed **21/21** Unicorn ARM64 suites (`f42_verify`), **126/126** release checks on both `03.01.00` and `03.01.02`, live 4-core `zf-qemu` Run 1 (UI toggles + Phase 3 PoNR close) & Run 2 (Switch-OFF `C5=1` boot: 22 stock `ZF_ACCESS_LED` pulses, 0 shutter movements), and flashed + confirmed on physical Nikon Zf hardware via SAPP Round-2 128 MiB NOR readback (🟢).

### Focus & Lens Compatibility (`41-focus-spoof`)

- 🟡 **Hardened 13-hook mount-session lifecycle & unconditional Movie-mode guard (`41-focus-spoof`, independent `focus-spoof` bank, `21` records, `1,272` B):**
  - **Unconditional Movie-mode guard on Photo LV 60 Hz (`0x40EEE570`, `0x40EEF7D0`):** checks `ldr w8, [x19, #0x1c]; cbnz w8, stock_30hz` before reading the Store-B carrier (`0x06000E21`) so Movie mode — including the `0x0A03CC1390 = 1, 0x0A03CC138C = 0` transition window — always stays stock (`29.97 Hz` code `6`), while active Rear LCD and Stage-1 idle in Photo mode lock cleanly to `59.94 Hz` (code `4`) when enabled. Stage-2 Deep Eco (`7.493 Hz`), Starlight min-FPS floor, HSFC pre-capture override, and sensor readout clamps remain untouched.
  - **13-hook `MlLens` mount-session lifecycle + 3-state BSS latch (`0x0A04D83840`):** adds 4 explicit lifecycle hooks (`0x4104E388` connect entry, `0x41038058` terminal failure, `0x4104F2DC` primary disconnect, `0x410626FC` emergency `V33-OFF`) alongside all 7 SPI1 Body-ID TX/RX sites (`0x41054BA0`, `0x41057BAC`, `0x4105B740`, `0x410507D8`, `0x41057C68`, `0x4105B5F4`, `0x41063530`) using a 3-state latch (`0 = invalid`, `2 = Zf 0x6F`, `3 = Z8 0x6C`) and a 24-byte literal pool (`0x409F8FE8..0x409F8FFF`). Primary attach/remount resamples the configured identity; secondary FTZ reconnects and standby/resume preserve the active session; primary disconnect, terminal failure, and emergency rail-off invalidate the latch; USB/PTP/EXIF (`0x4113DDD0`) and hotshoe Speedlight (`0x41091DB8`) remain strictly stock `"Z f"` (`0x6F`).
  - **Independent selectable mod bank (`focus-spoof`):** split out of `focus-lens` into its own standalone bank (`glue_bit = 5`, 64 glue masks `00..63`, 256 zero-conflict combinations) in `ZfFirmwareRepacker.app`, leaving `focus-lens` focused cleanly on Non-CPU MF Assist (`38-noncpu-mf-assist`) and `a10` Focus Box Color (`40-focus-box-color`).
  - **Verification:** passes `f41_verify`, `126/126` feature checks on both `03.01.00` and `03.01.02`, `6/6` gate checks (`34/34` causal regressions), and an independent zero-trust Capstone + Unicorn audit (`2,710/2,710` lifecycle/LV/NZCV/menu-callback cases + `192/192` runtime validator echo cases + stock planner Movie-transition regression). Real-camera field testing (physical 3rd-party Z lenses, FTZ/F-mount reconnects, battery/thermal soak) remains pending (🟡).

### Tooling, Merger & GUI App

- **Offline stock-only merger (`merge.py`) & release checksums (`RELEASE-HASHES.txt`):** 33 feature files, `3,228` records, `6,361,776` changed bytes before version strings and CRCs (`library.json` SHA-256 `1aecdb62…3e35`). Package SHA-256: `03.01.00` `68d75ef6…5123` (EG `bbdcb207…3294`), `03.01.02` `eeabd962…fdb3` (EG `2520a01c…f642`). Passes `6/6` gate checks (`34/34` causal regressions), `126/126` feature-tier checks on both versions, and clean `/usr/bin/python3 -I -S -B merge.py --all` reproduction.
- **Unified macOS Studio (`ZfFirmwareRepacker-v0.5.3-macOS.zip`):** rebuilt and signed with embedded `ZFMLIB02` `v0.5.3` library (`256/256` zero-overlap bank combinations including independent `shutter-shield` Rev-5.1 and `focus-spoof`, `64` glue masks `00..63`, `16` EXPEED 7 AF model variants), and `SUITE_VERSION = "v0.5.3"` SAPP tools.

## v0.5.2 · December 21, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

Built strictly on official `v0.5.1` (`6134486`), `v0.5.2` hardens **S-Log3 and Log3G10 color science & Nikon ZR parity** (`15-log`, `LOG-R10` with `C8` enabled), adds an independent **QWERTY on-screen keyboard** (`43-qwerty-keyboard`, exposed as its own standalone selectable `qwerty-keyboard` mod bank), upgrades default Bird 744 AF weights using **Hayes's [`NNIIYYYX/e7.5-preview`](https://github.com/NNIIYYYX/e7.5-preview)** (CC BY-NC-SA 4.0) alongside all 15 **YCX81 [`YCX81/expeed7-models`](https://github.com/YCX81/expeed7-models)** variants inside `33-afmodels`, and ships synchronized **`ZfFirmwareRepacker-v0.5.2-macOS.zip`** (`base-essentials` + 7 cohesive zero-conflict selectable banks / 128 combinations / 16 AF model variants with upstream repository links & credits, unified Keyless USB SAPP Flash + SD Card Build FW). All 30 other `v0.5.1` features remain bit-for-bit identical to official `v0.5.1` (`6134486`). Same two update targets, `03.01.00` and `03.01.02` (**33 features, 3,220 records, 6,356,966 changed bytes**). Status marks: 🟢 confirmed on a camera, 🟡 built and checked in simulation/QEMU with full camera testing pending, ⚠️ known limit.

### Log Color Science & Nikon ZR Parity (`15-log`)

- 🟢/🟡 **Hardened S-Log3 & Log3G10 pipeline (`15-log`, `85` records, `13,686` B — `LOG-R10` with `C8=1, C5=1`):**
  - **`A1` — `CPXS` 32-sector chroma-cache & Movie-lever isolation:** fixes warm `PC35` profile transitions (`N-Log ↔ S-Log3 / Log3G10` at `0x410E5300`), prevents Nikon's `+0x40` fixed-sector branch (`0x410E57FC` → `0xA029C7EE0`) from overriding custom flat `CPXS`, forces a dirty sector rebuild when returning from `+0x40` fixed mode (`0x410E57F0`), and gates all live ISP table overrides strictly to Movie mode. *Correction, December 24, 2026: N-Log is row 0, not row 35, so the flat `CPXS` table was not applied before v0.5.7. See [Log](docs/features/log.md).*
  - **`B` — Analytical Zf `S-Gamut3.Cine` linear matrix (`M1`):** upgrades Sony `S-Log3` `M1` to the analytical Zf `D65` camera-to-XYZ fit (`996, 207, -179 / 12, 1152, -140 / 37, -130, 1117`, exact `1024/1024/1024` neutral row sums, reducing peak Q10 reference residual by `97.7%` from `19.75` to `0.46`).
  - **`C1` — Unclamped 229-knot RED `Log3G10` highlight curve:** removes the 24-knot `24693` (`~771.66` 10-bit code) upper plateau so all `229/229` recording (`2997..26894`, `~93.66..840.44` codes) and preview NLG (`375..3362`) knots follow the official RED Log3G10 Rev C formula, matching Nikon ZR `C 2.00`'s dynamic ceiling convention while preserving the Zf knot-400 middle-grey anchor (`~340.94` codes).
  - **`C8` — Nikon ZR `C 2.00` tone-3 RED calibration adapted to Zf IMX410:** transfers Nikon ZR `C 2.00`'s dedicated tone-3 RED camera-to-XYZ reference (`0x412A08C0`) across the Zf IMX410 standard reference (`791, 244, -11 / -34, 1085, -27 / 7, 18, 999`, exact `1024/1024/1024` neutral row sums) while leaving Nikon's runtime per-unit `SNOR_USER` factory trim (`0x1170B2` / `0x1170C4` @ `0x41133B38`) completely intact across individual Zf bodies.
  - **`C5.1` — Native ZR `2/2/1` full-range BT.709 `H.265 10-bit Log3G10` signaling:** emits ZR-style `2/2/1` (`Unspecified / Unspecified / BT.709`) full-range (`video_full_range_flag = 1`) container `colr` (`nclc`) and HEVC/AVC SPS VUI signaling when incoming color index is `0`, leaving `S-Log3` (`1/1/1`), `N-Log`, `SDR`, `HLG`, and RAW proxy streams untouched.
  - **`A2.1`, `D1`, `D2.1` — View Assist concurrency & clip metadata lifecycle:** tracks actually uploaded hardware tables on the shared `0xA02F84A88` display cache with 4-slot CAS concurrency and overflow recovery (`A2.1`), excludes `ProRes RAW` from Sony rendered-video `com.sony.s-log3-cine` customcolor metadata (`D1`), and synchronizes muxer, NCTG, and encoder tags via a monotonic-generation clip-open snapshot and ISP producer anchor (`D2.1`).
  - **Verification:** flashed to physical Nikon Zf NOR with Round-2 full 128 MiB byte-for-byte readback pass (🟢), full-system `zf-qemu` live HUD / *i*-Menu / `A2.1` closed-loop UI verification, and 354-case Unicorn + fault-injection suites (`f15_verify` + `test_f15_extended`); physical colour-chart accuracy and external NLE auto-detection checks remain pending (🟡).

### Keyboard & Subject Detection

- 🟡 **QWERTY on-screen keyboard (`43-qwerty-keyboard`, independent `qwerty-keyboard` bank, `6` records, `218` B):** converts Nikon's ABCD uppercase and lowercase on-screen keyboards (modes 1–4: Image Comment, Copyright, Picture Control, Wi-Fi/FTP & IPTC) into standard 4×10 QWERTY (`Row 0: 1 2 3 4 5 6 7 8 9 0`, `Row 1: QWERTYUIOP`, `Row 2: ASDFGHJKL_`, `Row 3: ZXCVBNM + Space + Aa&`) via 4 mode-gated hooks in a 4 KiB W2 cave (`0x409CB000..0x409CBFFF`). Symbols, `Aa&`, and Modes 0/5/6 (3/10-char folder codes, IPv6 hex, IPv4 digits) stay completely stock. Exposed as one standalone selectable mod bank in `ZfFirmwareRepacker.app` and published standalone as [`QHXWL/zf-keyboard`](https://github.com/QHXWL/zf-keyboard); remove `zf-keyboard.wlm` from `FENESTRA/` when using the built-in bank. Verified across static + trace + Unicorn (`7` modes, `4` hooks, `Aa&` D-pad/touch) and live `zf-qemu` typing tests.
- 🟡 **Bird AF upgraded to `E7.5-preview` (`33-afmodels`, `39` records, `5,762,933` changed bytes / `8,588,977` B payload):** updates the default Bird (`PCNNP 744`) slot in-place from `PCNNP744_V4.BIN` to [`NNIIYYYX/e7.5-preview`](https://github.com/NNIIYYYX/e7.5-preview) (`PCNNP744_E75_PREVIEW.BIN`, `1,543,726`-byte body, `0 ms` latency delta) by **Hayes** (CC BY-NC-SA 4.0) while keeping all 15 [`YCX81/expeed7-models`](https://github.com/YCX81/expeed7-models) variants by **YCX81** (`V4`, `V3_CAL`, `V3`, `V2`, People, Animal, Vehicle, Airplane, Auto Animal, Auto Vehicle) selectable per slot in `ZfFirmwareRepacker.app` (`16` total embedded variants + Stock). Verified with `f33_verify`, `126/126` feature checks, and `34/34` causal regressions.

### Credits

- Retrained Bird 744 weights (`E7.5-preview`) are by **Hayes** — [`NNIIYYYX/e7.5-preview`](https://github.com/NNIIYYYX/e7.5-preview) (`CC BY-NC-SA 4.0`).
- Optimized EXPEED 7 subject-detection weights (`People`, `Animal`, `Bird V4/V3_CAL/V3/V2`, `Vehicle`, `Airplane`, `Auto Animal`, `Auto Vehicle`) and benchmarks are by **YCX81** — [`YCX81/expeed7-models`](https://github.com/YCX81/expeed7-models).

### Tooling, Merger & GUI App

- **Offline stock-only merger (`merge.py`) & release checksums (`RELEASE-HASHES.txt`):** 33 feature files, `3,220` records, `6,356,966` changed bytes before version strings and CRCs (`library.json` SHA-256 `e6b0bd79…91f7`). Package SHA-256: `03.01.00` `7928e1ca…f6e8` (EG `64f3e4b6…7c2b`), `03.01.02` `52c136db…c75d` (EG `0d0c7e87…7471`). Passes `6/6` gate checks (`34/34` causal regressions), `126/126` feature-tier checks on both versions, and clean `/usr/bin/python3 -I -S -B merge.py --all` reproduction.
- **Unified macOS Studio (`ZfFirmwareRepacker-v0.5.2-macOS.zip`):** rebuilt and signed with embedded `ZFMLIB02` `v0.5.2` library (`128/128` zero-overlap bank combinations including independent `qwerty-keyboard`, `16` EXPEED 7 AF model variants with clickable upstream repository links & credits for `NNIIYYYX/e7.5-preview` and `YCX81/expeed7-models`), and `SUITE_VERSION = "v0.5.2"` SAPP tools.

## v0.5.1 · December 20, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.5.0 plus Manage Picture Control Imaging Cloud slots 1–9, an independent Delete custom button in `f2` and `g2`, AUTO-mode Picture Control & Shutter type (`d6`) unlock, Non-CPU manual-focus assist, Manage Picture Control runtime Hide Creative 1–20 toggle, and `a10` Focus point color (`Red` / `White` with black borders) — **30 features total** — plus companion macOS GUI builder (`ZfFirmwareRepacker-v0.5.1-macOS.zip`, 9 zero-conflict selectable banks / 512 combinations / 15 AF model variants) and v0.5.0 audit/tooling/documentation fixes. Same two update targets, `03.01.00` and `03.01.02`. Status marks: 🟢 confirmed on a camera, 🟡 built and checked in simulation/QEMU with full camera testing pending, ⚠️ known limit.

### Picture Control, Focus & Custom Controls

- 🟢 **Hardware cold-boot & full QEMU `M2M3` verification:** The published 30-feature `03.01.02` build (`a8beb16a…`) boots and runs cleanly on a real Nikon Zf and passes `123/123` release checks plus full interactive QEMU `M2M3` menu verification (`0` `ZF_RAMDMP` faults).
- 🟡 **[Manage Picture Control: Imaging Cloud slots 1–9](docs/features/cloud-slots.md) (`35-picctrl`):** expands all eight Photo and Video Manage Picture Control slot pages (Save/edit, Rename, Delete, Copy to card) from 9 to 18 rows (Custom C-1..C-9 + Cloud 1..9) using Nikon's stock Cloud icons and names. Includes private stack-copy const-safety in `f35_overwrite_write_nvram`, backend fixes for Retouch C-1 preservation, Video Create/Delete on non-banked group `0x71`, immediate Photo/Retouch/Video RAM cache and dropdown refresh, and saved-bank (banks 1 & 2) selection reset on Cloud deletion.
- 🟡 **[Independent Delete button (`f2` / `g2`)](docs/features/delete-button.md) (`36-delete-button`):** adds the rear Delete button as an independent customizable shooting control in Photo `f2` (`0x02001725`) and Video `g2` (`0x02001763`) with full Fn role parity (including Recall shooting functions in Photo), independent sub-settings, dedicated rear-camera diagram (`0x7490`) + stock trash-can cap (`0x0090`), hidden/variant-A/variant-B lens control-ring layouts, and independent custom-controls reset via shooting reset slot 2. Playback deletion, review, menus, keyboard, and chords stay stock.
- 🟡 **[AUTO mode: Picture Controls & Shutter type (`d6`)](docs/features/auto-unlock.md) (`37-auto-unlock`):** 22 in-place patches (67 bytes, zero code cave) unlocking Photo/Video/HLG Set Picture Control, Video HLG quality (`0x0B3`), i-menu/Fn Picture Control, runtime activator & `*` modified indicator (`0x41072834`/`0x410726C0`/`0x410730F0`/`0x41073144`), and `d6` Shutter type (`Cap 0x199`, `0x40E9BCE0`, and global shared `0x06001501` across all 6 `CapModeBank` count sites) in AUTO while keeping all stock HLG/Log/RAW, Silent, HSFC, and lens restrictions intact.
- 🟡 **[Non-CPU lens manual-focus assist](docs/features/noncpu-mf-assist.md) (`38-noncpu-mf-assist`):** enables Nikon's native PDAF electronic rangefinder (`EE 0x4000010D`) and green Focus Box / MF Subject Box confirmation (`EE 0x4000010C`/`0x4000010D`) for unchipped non-CPU lenses (`proto ∈ {0, 2}`) whenever the new Setup toggle (`0x06000E1D`, default ON, item `0x5B04` / proxy `0x5B05` directly above Non-CPU lens data) is ON and the active Non-CPU lens slot (`0x06001B33`) has a non-zero focal length (`0x06001B34..0x06001B47`).
- 🟡 **[Manage Picture Control: Hide Creative 1–20](docs/features/hide-creative20.md) (`39-hide-creative20`):** adds a persistent inline **Hide Creative 1-20** toggle (`OFF` default, Store B DSID `0x06000E1E`, enrolled in `Reset all settings`) as row 4 of Photo (`PT[0x64]`, item `0x5E48`) and Video (`PT[0x13E]`, item `0x5E49`) Manage Picture Control using a 4 KiB W2 cave (`0x409FE000..0x409FF000`). Live-hides/restores all 20 Creative Picture Controls across service DSID lists, UI presence wrapper, static menus (`PT[0x53]`/`0x12D`/`0x65`/`0x13F`), Retouch (`PT[0x32B]`), UI-1..UI-5 quick-select/command-dial panels (with full `.data` SDR restoration on `ON → OFF`), and UI-6 i-Menu strip (`0x404B8084`) with active-Creative & saved-bank (`1 & 2`) clamping to Standard on `OFF → ON` and cold boot.
- 🟡 **[Focus point color (`a10`)](docs/features/focus-box-color.md) (`40-focus-box-color`):** adds a persistent **Focus point color** picker (`Red` default / `White` with inner & outer black borders, Store B DSID `0x06000E1F`, enrolled in `Reset all settings`) to Custom Settings **`a10 Focus point display`** (`PT[0x18E]` → `PT[0x199]`, W2 cave `0x409FF000..0x40A00000`, `W2 = 0x40A00000`).

### Fixes & Documentation

- **Documentation accuracy (English & Simplified Chinese):** corrected cross-mode slot-5 playback (`> 3000` stored crop-height threshold), Retain full RAW metadata (`0x001B` code 11 vs companion code 13; 480 + 140 frame-tracking tables), EVF/overlay anamorphic notes, 5.4K/4800 playback triage instructions, and Log colour-space audit notes (RED M1 matches D65 reference within 0.62 Q10 steps; Sony S-Gamut3.Cine M1 green-to-blue term kept unchanged pending real colour-chart measurement; stock N-Log and playback mismatch guard preserved).
- **Build & validation tooling:** declared `29-focal-length` → `22-battery` in `CODE_LINKS`, seeded `check_flow` from modified callback pointers, derived baseline fixture versions from `trace.json` instead of directory basenames, and pinned `zfbuild.series` cache keys against drift.

## v0.5.0 · December 19, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.5 plus 5.4K video and a 4800×3200 open gate. Same two update targets, `03.01.00` and `03.01.02`. Status marks: 🟢 confirmed on a camera, 🟡 built and checked in simulation with a camera test pending, ⚠️ known limit.

### Video

- 🟢 **5.4K video:** new `[FX] 5376×3024` rows at 30p, 25p and 24p in H.265 8-bit, H.265 10-bit and ProRes 422 (HQ, 422, LT and Proxy), next to the 4K rows. 5.4K uses Nikon's FX 4K sensor readout with a 5376×3024 output, and both encoder cores, as on the ZR. H.265 10-bit (30p, 25p, 24p), H.265 8-bit (30p) and ProRes LT (30p, 25p, 24p) clips recorded and played back on a camera. ProRes HQ, 422 and Proxy, and H.265 8-bit at 25p and 24p, are not yet recorded (🟡).
- 🟢 **4800×3200 open gate:** new `[FX 3:2] 4800×3200` rows at 30p, 25p and 24p in H.265 8-bit, H.265 10-bit and ProRes 422 (all four grades). They use the open gate front end of the 3840×2560 rows with the 5.4K back end, and follow the open gate lens, focus and metering rules (🟡). H.265 10-bit and ProRes LT clips record and play back on a camera. ProRes 4800×3200 records with 14 frame buffers, as 5.4K does, so both halves of a frame come from the same moment, and plays back at Nikon's own line padding. H.265 8-bit, ProRes HQ, 422 and Proxy, and 25p and 24p are not yet recorded (🟡).
- 🟡 **Badges:** the 5.4K rows show Nikon's own ZR 5.4K badges, copied pixel for pixel. The 4800×3200 rows show new 4.8K badges in the OG and O★ forms. Both come at 30p, 25p and 24p in the menu, live view and tile sizes.
- 🟡 **i menu:** with the new rows, the H.265 frame size list has 21 entries. It uses Nikon's 22-tile grid with 21 tiles.
- 🟡 **Electronic VR and image area** are greyed on the new rows, which record FX with electronic VR off. With a DX lens and Auto DX crop on, the camera records Nikon's DX 4K instead.
- 🟡 **Playback by the clip's own size:** 5.4K and 4800×3200 clips are recognised from their own size. 4800×3200 clips get the open gate 3:2 playback and preview picture. Playback of older clips is unchanged from v0.4.5 in simulation, and 4K, 3840×2560 and 5.4K clips played normally on a camera with this firmware.
- 🟡 **In-camera editing:** Trim video and Save current frame are greyed for 4800×3200 clips, as for every open gate clip, and for now for 5.4K clips. Save consecutive frames saves 5.4K and 4800×3200 frames at the clip's own size.
- 🟡 **H.265 bitrate tiers** cover the 5.4K and 4800×3200 rows too. Their 100% rate is the ZR's 5.4K bitrate. ProRes at 5.4K uses Nikon's own 5.4K ProRes rate rows with the ZR's data rates, scaled by grade.
- ⚠️ **Not yet checked with the new rows:** settings after power-off and after Reset all settings, HDMI output, live view zoom, USB and Wi-Fi transfer, recall shooting functions, recording to a backup card, and the zoom and info pages in playback.

### Photo

- 🟢 **Lock-up after a shot in 2.39:1, 4:3 and 65:24:** since the v0.4.0 correction it has not come back in hundreds of shots in those areas on `03.01.02` (RAW, RAW+JPEG, HEIF and bursts). It is no longer listed as a known limit.

### Offline stock-only merger

- `python3 merge.py Z_f_0301.bin` still builds both targets byte for byte from Nikon's unmodified file. After building both, `shasum -a 256 -c RELEASE-HASHES.txt` is the only check needed. The package SHA-256 values are in [RELEASE-HASHES.txt](RELEASE-HASHES.txt), and the build details are in [Building the update](docs/building.md).

### Documentation

- README, known limits, How it works and the feature pages are rewritten for this release, in English and Simplified Chinese. New page: [5.4K video and 4800×3200 open gate](docs/features/video-5k4.md).
- The README vehicle list no longer names trains.

## v0.4.5 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.4 with open gate live view, preview and in-camera editing fixes. Same two update targets, `03.01.00` and `03.01.02`.

### Video

- 🟡 **Open gate live view after the photo/video lever:** choosing a `[FX 3:2] 3840×2560` row after a lever round trip squeezed the 3:2 picture into a 16:9 area, and going from open gate straight back to a 16:9 row stretched a 16:9 picture into a 3:2 area (both seen on a camera). Nikon redraws the screen layout only when the image area changes, and open gate and 4K share the FX area. The mod now raises Nikon's own layout-redraw request when the open gate choice changes. Checked in simulation; not yet tested on a camera.
- 🟡 **Open gate preview picture:** the picture shown before pressing play, and the paused page, now use Nikon's full-screen 3:2 still layout for open gate clips on the rear screen, viewfinder and HDMI. Playing a clip was already 3:2 and is unchanged. Open gate thumbnails in the index grid now show their whole 3:2 picture, like photos. 4K, Full HD and 5.4K clips and stills are unchanged. Checked in simulation; not yet tested on a camera.
- 🟡 **In-camera editing, matching Nikon's ZR and Z8:** Trim video and Save current frame stay available only for 8-bit H.265 and H.264 clips, which Nikon's own rule already enforces. RAW clips with an MP4 proxy slipped past that rule and are now greyed too, using Nikon's own RAW refusal. Open gate clips are greyed for Trim video and Save current frame, because their full editing size could not be proven safe. Save consecutive frames now saves open gate frames at the clip's own size instead of 1280×720. Trimming a 4K clip while an open gate row is selected now keeps Nikon's 2160 height in the edited clip's metadata. 4K, Full HD and 720p editing is unchanged. Checked in simulation; not yet tested on a camera.
- Correction to the v0.4.4 notes: playing open gate clips was already 3:2; only the preview before playing was shown in a 16:9 box.

### Offline stock-only merger

- 23 feature files, `2,431` records, `6,138,295` changed bytes before version strings and CRCs (`03.01.02`: `2,434` and `6,138,298`).
- Package SHA-256: `03.01.00` `828b8bac…ec17`, `03.01.02` `f4714feb…4b93`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets.

## v0.4.4 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.3 with an open gate playback fix. Same two update targets, `03.01.00` and `03.01.02`.

### Video

- 🟡 **Open gate clips play back sharp again:** open gate clips looked very blurry in in-camera playback, with bars at the top and bottom. The mod told Nikon's playback a 3:2 picture size (1620×1080 / 640×424) that the clips do not store (they store 1920×1080 and 640×360, like every Nikon movie), so the camera fell back to the small thumbnail. Nikon's own sizes are back. Open gate clips now play in a 16:9 box, as Nikon plays every movie; a full-screen 3:2 view is planned separately. Checked in simulation; not yet tested on a camera.

### Offline stock-only merger

- 23 feature files, `2,397` records, `6,137,391` changed bytes before version strings and CRCs (`03.01.02`: `2,400` and `6,137,394`).
- Package SHA-256: `03.01.00` `335a7225…5175`, `03.01.02` `24880e8d…528e`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets.

### Known issue

- Choosing a `[FX 3:2] 3840×2560` row after a photo/video lever round trip can show the 3:2 live view squeezed into the 16:9 area; live view zoom restores it. Being traced.

## v0.4.3 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.2 with one open gate fix. Same two update targets, `03.01.00` and `03.01.02`.

### Video

- 🟡 **In-camera editing with an open gate row selected:** while a `[FX 3:2] 3840×2560` H.265 or ProRes 422 row was selected, saving a frame from a normal 4K clip, or trimming it, used the 3840×2560 size instead of the clip's own. Those two editing size lookups now return the clip's real size. Recording, live view and RAW open gate rows are unchanged. Checked in simulation (a new test fails on v0.4.2 and passes now; 1,296 other cases unchanged); not yet tested on a camera. The size written into the edited clip's metadata is not changed yet.

### Offline stock-only merger

- 23 feature files, `2,402` records, `6,137,495` changed bytes before version strings and CRCs (`03.01.02`: `2,405` and `6,137,498`).
- Package SHA-256: `03.01.00` `6479db39…ab82`, `03.01.02` `45a3a025…94a1`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets.

## v0.4.2 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.1 with new badges for the 3840×2560 open gate rows. Same two update targets, `03.01.00` and `03.01.02`.

### Video

- 🟡 **3.8K open gate badges:** the 18 badges of the `[FX 3:2] 3840×2560` rows (30p, 25p and 24p; OG and O★; menu, live view and tile sizes) now read **3.8K** instead of 2560. The "3.8K" lettering is copied pixel for pixel from Nikon's own Zf 3.8K badges, on Nikon's 4.0K OG / O★ badge, so the frame-rate digits now match Nikon's too. Same icon IDs (`0x7454` to `0x7465`); no other change.

### Offline stock-only merger

- 23 feature files, `2,402` records, `6,137,465` changed bytes before version strings and CRCs (`03.01.02`: `2,405` and `6,137,468`).
- Package SHA-256: `03.01.00` `f12cbb90…0de1`, `03.01.02` `e0fe3da0…3873`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets. Against v0.4.1 the firmware differs only in the 18 badge images, their size records and the checksums.

## v0.4.1 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

v0.4.0 plus YCX81's optimized subject-detection models built into the firmware. Same two update targets, `03.01.00` and `03.01.02`.

### Photo and video

- 🟡 **Optimized subject detection:** the People, Animal, Bird (V4), Vehicle and Airplane detectors and the two Auto-mode detectors (V2) are replaced by the optimized models from [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models), the same set as the camera-tested card module [zf-afmodels](https://github.com/QHXWL/zf-afmodels). Trains are covered by Vehicle detection and Auto. Each model is written over Nikon's at the same place and size; in the Auto-mode detectors only the weight areas change. No on/off switch: to return to Nikon's models, install a build without this feature or Nikon's own file. Built into the firmware, this is checked in simulation only.
- ⚠️ **Remove duplicate card modules:** older card modules that do the same job as built-in features must not be loaded with this firmware: `zf-afmodels.wlm`, `zf-battery.wlm`, `zf-anamorphic.wlm`, `zf-crop.wlm`, `zf-burst.wlm`, `zf-nraw.wlm`, `zf-prores.wlm`, `zf-prores-raw.wlm`, `zf-log.wlm`.

### Offline stock-only merger

- 23 feature files, `2,402` records, `6,137,841` changed bytes before version strings and CRCs (`03.01.02`: `2,405` and `6,137,844`), `474` direct hook targets, `131` icons.
- Package SHA-256: `03.01.00` `3a2c5dce…7e92`, `03.01.02` `d13840d7…22e9`. `merge.py` rebuilds both byte for byte from Nikon's file.

### Validation

- 34 firmware regression checks and 40 release validations pass on both targets. The models differ from a build without them only inside the 39 model areas.

### Credits

- The optimized weights and their benchmarks are by **YCX81**.

## v0.4.0 · December 18, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

One build with all features, for two update targets, `03.01.00` and `03.01.02` (`03.01.01` is dropped). The author installs and uses these builds on their own Zf. Status marks: 🟢 confirmed on a camera, 🟡 built and checked in simulation with a camera test pending, ⚠️ known limit. 5.4K video (H.265 and ProRes, 5376×3024) is in development and not in this release.

### Offline stock-only merger

- Regenerated all 22 stock-relative feature files from fresh builds (`2,361` records, `532,387` changed bytes before version strings and CRCs, `474` direct hook targets, `131` icons, `library.json` SHA-256 `70c64d37…0bd8`). The `03.01.02` target has `2,364` records and `532,390` bytes, because three records hold version strings.
- `python3 merge.py Z_f_0301.bin` builds `03.01.02` by default. `--version 03.01.00` builds the other target. Both packages are rebuilt byte for byte from Nikon's unmodified file.
- Package SHA-256: `03.01.00` `8fdeb7d7…5490`, `03.01.02` `09adbdab…a4fd`.

### Photo

- 🟢 **Burst RAW carries Flexible Color:** C15/C30 burst RAW files now carry Nikon's Flexible Color / Lightroom profile data. Lightroom opens them with the profile "Camera Flexible Color", and noise reduction follows each frame's ISO. Confirmed on a camera in 305 files (174 and 131), including DX bursts and pre-capture.
- 🟡 **C15/C30 i menu and Fn bar:** only FX and DX stay active, and the other image areas are greyed. A greyed box may still be selected by touch or OK, and the camera records FX.
- 🟢 **Image areas with full RAW:** files from a camera check out: with Retain on, the RAW is 6064×4040 with the crop in the tags and XMP, and JPEG, HEIF and their previews are cropped. With Retain off the RAW is the crop size.
- 🟢 **Exact RAW vignette for 2.39:1, 4:3 and 65:24:** with Retain off, vignette and lateral lens correction use the exact circle for each crop. Confirmed in files from a camera.
- 🟡 **Retain row renamed:** the row is now "Retain full RAW in crop", in English and in Chinese. HX is written in capitals, and the area names follow Nikon's spacing and text in each language.
- 🟡 **4:3 image sizes:** 4:3 uses the FX L, M and S rows, and its icon no longer blinks.
- 🟡 **Auto DX crop:** one shared setting for photo and video, off by default. Reset all settings puts it back to off. With Auto DX on and a DX lens, RAW open gate rows record DX 3:2.
- 🟡 **Recall shooting functions:** the bar above the rows reads "Recall shooting functions" (or the hold version), with Nikon's Z8 text, instead of "Disable". It works with manual lenses and recalls the H+ speed. Saved release modes are read correctly again.
- 🟡 **Photo flicker reduction** is greyed while H+ at 14–17 fps applies.
- 🟡 **Pixel Shift merge keeps the camera awake:** the camera no longer powers off during a merge when the menu power off delay runs out.
- ⚠️ **Focus-line crash:** corrected the likely cause of the lock-up after a shot in 2.39:1, 4:3 and 65:24. The old build passed the same simulation, so only more camera use can confirm it.
- 🟢 **Shutter click:** the click no longer runs on after a Pixel Shift set at 1/50 s and faster, C15/C30 bursts sound even instead of loud and quiet in turn, and sleep and power-off work after a set. Confirmed on a camera with the identical sound-list fix.

### Video

- 🟡 **3:2 open gate rows:** the H.265 and ProRes 422 rows are named `[FX 3:2] 3840×2560`, and electronic VR and the image area are greyed on them. A 3:2 row records with electronic VR off, and a stored DX area records FX. With a DX lens and Auto DX on, these rows record Nikon's DX 4K. Open gate recording itself is confirmed on a camera (🟢).
- 🟡 **RAW open gate DX fallback:** with a DX lens, RAW open gate rows record DX 3:2. RAW DX 3:2 live view and recording work on a camera (🟢).
- 🟡 **Open gate lens, focus and metering:** lens correction follows the recorded size, the focus area allows the largest FX custom area (21×13), and metering covers the full frame.
- 🟡 **Open gate playback:** RAW open gate clips show their 3:2 picture in the playback box and on the paused page.
- 🟡 **Live view fixes:** the 3:2 live view no longer squeezes to 16:9 when the lever switches between photo and video, and switching between the UHD and 3:2 rows with electronic VR on takes the settings along at once.
- 🟡 **Anamorphic:** tap focus, the focus box and the zoom frame follow the desqueeze on the rear screen. New clips play back in the camera without artifacts. Clips recorded before v0.4.0 may still show artifacts.
- 🟡 **Focal length in video standby:** shown, and hidden while recording.
- 🟢 **S-Log3 colour tag:** ProRes 422, ProRes RAW and H.265 clips recorded in S-Log3 carry the S-Log3 colour tag, and Nikon's own ISO and white balance entries are kept. Confirmed in ProRes 422 and H.265 files from a camera. ProRes RAW is not yet checked, and N-RAW has no tag. View Assist for the new Log types looks right on a camera.
- 🟡 **S-Log3 badge, tone and file type pages:** S-Log3 has a dot badge like N-Log and a text row on the tone page. The tone and file type pages have no help text and show their full list. Log playback badges follow each clip.
- 🟡 **ProRes and N-RAW recording stops:** after a recording fault they no longer stay blocked until restart. Tested in simulation only.
- 🟡 **18 new 2560p open gate icons:** 30p, 25p and 24p, in the OG and O★ forms, in the menu, live view and tile sizes. Nikon's own icons are not replaced.
- 🟡 **Playback Back button:** the Back button in movie playback has a larger touch area.

### Build and release tooling

- One developer-side build entry point, `zf-build`, runs the whole build from Nikon's file. It is not part of this public repository.
- The release targets are `03.01.00` and `03.01.02`. `03.01.01` is dropped.
- `merge.py` reports v0.4.0 and the targets above.
- Parts of the build moved to simplify it. This includes moving the video encoder tables out of the area Nikon's encoder microcode overlaps, and smaller shared hooks.

### Validation

- 34 firmware regression checks and 39 release validations pass on both targets. `merge.py` output for both targets equals the freshly built packages.
- Camera status is as marked above. Everything marked 🟡 has been checked in simulation only.

## v0.3.1 · December 16, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

### Offline stock-only merger

- Refreshed [merge.py](scripts/merge.py) and the 22 stock-relative feature files (`2,200` records, `503,267` changed bytes, `392` direct hook targets, `library.json` SHA-256 `bd2518ed…1a6f`) from fresh `03.01.01` and `03.01.00` source builds. Single command remains `python3 merge.py Z_f_0301.bin` (`--version 03.01.00` to alternate).

### Major bug fixes & re-architecture

- **Retain full RAW image when cropped (re-architected, default On):** Replaced v0.3.0's descriptor-only overrides (which caused RAW stride corruption on cropped captures) with a clean 4-hook snapshot architecture. When the Photo → Image area toggle (`DSID 0x06001E7A`, `0 = On`, `1 = Off`, default On & Reset All = On) is On and RAW is enabled (`RAW-only` or `RAW+JPEG`/`RAW+HEIF`), normal still capture forces `[M+0x26C] = 0` (FX) at the per-shot snapshot (`0x40E8E648`) so the entire still pipeline (DMA, ISP `K0/S0`, `RAWOUT`/`T1` pools, RAW encoder, develop, companion JPEG/HEIF, embedded preview, SubIFD1, `0x001B`, `0x0045`, Playback) runs 100% factory-stock FX `6064×4040`, while Live View, framing bars, blackout, AF, AE, Auto DX and HUD stay cropped. A 16-entry M-keyed RAM table carries the per-shot crop area race-free into the XMP serializer (`0x4101E690`/`0x4101E75C`/`0x410DB464`) to append Policy-B `crs:` + `zfraw:SelectedArea`/`zfraw:CropRect` metadata. **JPEG/HEIF-only** (`ft == 3`) stays stock-style cropped with no `crs:` XMP.
- **Pixel Shift shutter audio loop & shutdown hang fixes (`f26`, `f17a`, `f19`):** Removed the three re-entrant `STOP_HOOKS` (`0x40F73648`/`0x40F87308`/`0x40F96F08`) and queue-corrupting `QUEUE` hook (`0x40E29D60`); added a `[cache+16]` request-owner latch in `f26` enforcing 100% stock pass-through whenever shutter sound source is Default or any of the four canonical Pixel Shift cells (`CD0C50`/`CD0A84`/`CD0C70`/`CA5B0C`) is active; gated `f17a` (`raw_mod_on()` plus `size_pub`/`size_eval`/`hsfc_lv_lookup`) off during Pixel Shift even when the release dial is on C15/C20/C25/C30; restored conditional `power_held` release in `f19` `drop_stale_heap`.
- **Log playback View Assist fix (`f15`):** Fixed all three playback mappers (`0x40D8BD98`, `0x40D8A99C`, `0x40D8C290`), populated View Assist donor pointers in indices `2..3`, and hooked View Assist getter join/bypass sites so all Log formats and modes receive proper View Assist in playback.
- **Menu OK-button (`0x2D7`) & custom crop fixes (`f16`):** Fixed physical OK button presses on Auto DX (Photo & Movie) and Retain full RAW toggles, removed the non-stock `0x2A8` enter guard, restored stock `CropHiSpeed` jump-table codes (`3/4/7/13`) for cropped capture, and fixed slot-2/6 LCD helper miss-path stores.
- **Outer Photo menu icons & C25/C30 icon cache fixes (`f18`, `f17a`, `f17b`):** Restored dual-bind (`[[widget+0x118]]` + `bind_value 0x40400458`) so H+ and C15/C30 outer menu icons render properly; added `*id_io` writeback in `f17a` `.Llookup` to eliminate blitter cache poisoning on C25/C30; added boot-time `preset()` migration; restored legacy plain Recall rows `3..5` in `f17b`.

### Validation

- Both `03.01.00` and `03.01.01` builds passed `run_all_validations.py` (**47/47**), `verify.py`, `test_merge.py` (**4/4**), `test_library.py` (**6/6**), `check_all_causal_regressions.py` (**33/33**), and individual feature Unicorn/host suites (including **626 Unicorn checks** in `f16_test.py` and **96 stock-matched Pixel Shift audio schedules** in `test_pixel_audio.py`).
- **Not yet QEMU-booted or tested on physical Nikon Zf hardware.**

## v0.3.0 · December 15, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

### Offline stock-only merger

- Refreshed [merge.py](scripts/merge.py) and the 22 stock-relative feature files from a fresh source rebuild of both targets. The same single command still builds from Nikon's unmodified Zf C 3.01 package with only Python 3.9+ and the standard library: `python3 merge.py Z_f_0301.bin`.
- Both targets carry the same 22 feature groups (2,204 stock-relative records, 502,128 changed bytes before version strings and CRCs). Default target `03.01.01`; `--version 03.01.00` alternates for a camera already on `03.01.01`.
- Verifies exact input size/SHA-256, pinned index/feature hashes, non-overlapping extents, exact output SHA-256 and disk readback, and refuses an existing output directory.

### Stills, crops and burst fixes

- **Retain full RAW image when cropped** (Photo-only toggle, default Off): keeps the full FX RAW plane (6064×4040), writes standard full-FX Nikon tags plus XMP `crs:`/`zfraw:SelectedArea`/`zfraw:CropRect` selected-crop metadata, and leaves JPEG/HEIF, Live View, AF, previews and thumbnails cropped.
- **Image area/Auto DX fixes:** private 4:3 single/multi AF grids and photo-gated class mapping, Auto DX redraw-only guard, readout-8 sizing, custom CropHiSpeed code 11 policy, and width/origin/RAWOUT handling. Cross-mode playback/EXIF/PTP remains live-mode-keyed and is documented as an open limit.
- **C15/C30 fixes:** versioned Recall release rows, refreshed C25 artwork/captions, submit-time L/M/S class snapshots, DCF cleanup, corrected Nikon MakerNote TIFF+8 placement, Policy B NEF/XMP metadata for all eight crop areas, SDR crop selection with f16 present, guarded single-queue RAW decoder ownership, honest HE★ fallback without overwriting saved Lossless, and **stock d3 pre-release times only** (Off / 0.3 / 0.5 / 1.0 s).
- **Continuous H+ hardening:** tagged setting `0x06001E36` (Standard `0`, custom `0x00100000+0..3`), legacy untagged values treated as Standard, recalled custom H+ blocked, interrupt-masked atomic pacing updates, temporary photo flicker suspension, dirty saved `RawAdBits=0` normalized to safe 14-bit effective depth (including Pixel Shift), and the 14-bit physical floor (~85.6 ms + Tv) documented.
- **Pixel Shift fixes:** guarded shutter-sound stop hooks at Pixel Shift set end/cancel/mode-off and one-shot re-arm, zero-shift lattice synthesis from real Zf NEF evidence with constant-nonzero-base refusal (`PSM_BAD_LATTICE`), repeated-merge refusal, merge-owned inactivity keep-alive, and capture-time feature deferral.
- **Settings and intervals:** new full-RAW DSID registration reaches the exact 26-key reset frame limit (16 bytes before saved LR); sub-second interval summary/persistence fixes; battery/focal/shutter-sound/localization behavior carried forward.

### Video and modules

- Retained the six-format movie catalogue (82 frame-size/frame-rate rows), N-RAW four quality tiers, 3:2 Open Gate and DX framing, four ProRes 422 grades, ProRes RAW Standard/HQ, five H.265 bitrate tiers, S-Log3/Log3G10 per-format Tone mode selection with Log High ISO NR, and panel/display-aspect anamorphic desqueeze.
- Separate Fenestra card modules (`zf-topscreen`, `zf-focus-spoof`, `zf-overheat`) remain outside the integrated firmware build; the integrated firmware includes the Fenestra `link81` runtime.

### Documentation and validation

- Rewrote the bilingual user guides, feature pages, known limits, build guide and feature overview for v0.3.0, including exact screen paths, persisted settings, evidence boundaries and physical test checklists.
- Fresh `03.01.00` and `03.01.01` source builds passed stock-trace replay, static/host A64 and Unicorn suites, and byte-exact package verification. Targeted feature verifiers and causal regression checks passed on the fresh full build.
- **No v0.3.0 build has been QEMU-booted or tested on a physical Nikon Zf.** QEMU screenshots and menu results in the guides are historical v0.2.0-lineage evidence; physical camera and external-editor validation remain open. See [Known limits](docs/known-limits.md).

## v0.2.0 · December 15, 2026

[English guide](README.md) · [简体中文](README.zh-CN.md) · [Checksums](RELEASE-HASHES.txt)

### Offline stock-only builder

- Added [merge.py](scripts/merge.py), an offline single-command builder (`python3 merge.py Z_f_0301.bin`) that needs only Python 3.9+ and Nikon's unmodified Zf C 3.01 update file—no separate keys, decrypted images or third-party packages.
- Defaults to target `03.01.01`, with `--version 03.01.00` available for cameras already running `03.01.01`. Both targets carry the same 22 feature groups (2,177 stock-relative records, 490,892 changed bytes before version strings and CRCs).
- Verifies input size and SHA-256, pinned index and feature hashes, non-overlapping extents, output SHA-256 and disk readback, and refuses to write into an existing directory.

### Video

- Rebuilt the six-format movie catalogue with 82 frame-size and frame-rate rows: N-RAW 12-bit (`.NEV`, 20 rows), ProRes RAW 12-bit (12 rows), ProRes 422 10-bit (12 rows), H.265 10-bit (15 rows), H.265 8-bit (15 rows) and H.264 8-bit (8 stock rows). R3D NE is excluded.
- Restored all four **N-RAW quality tiers** (`High★`, `Fine★`, `Normal`, `Basic`) with matching encoder budgets, remaining-time estimates and the 2.5 bpp buffer cap for 6K 3:2 High.
- Added **Anamorphic desqueeze** (`Off` plus seven ratios from `1.25×` to `2.00×`) immediately below **Video quality** in the Video recording menu, showing both current values side by side on adjacent rows.
- Updated **S-Log3** and **Log3G10** selection inside Nikon's per-format Tone mode page, added the adjacent Video menu profile badge, preserved stock N-Log badge IDs and kept stock High ISO NR unlocked for Log in H.265 10-bit and ProRes 422.
- Updated **ProRes RAW** sensor pairing and shared **ProRes 422 / ProRes RAW** sealed-drain stop logic, and verified all 12 ProRes RAW choices and DX `3840×2560` Open Gate cold restore in QEMU.
- Verified **H.265 bitrate tiers** at 100%, 80%, 60%, 40% and 20% of stock for both 8-bit and 10-bit H.265.

### Stills and shared controls

- Isolated **Pixel Shift shooting** from custom shutter sound, H+ timing/12-bit depth/flicker overrides and HSFC RAW buffers, and kept time-lapse handling separate. Kept in-camera **Pixel shift merge** to `.NEFX` on exFAT cards (with FAT32 fast-fail) and added inactivity keep-alive during active merges.
- Updated **C15/C30 speeds** (`15/30`, `15/25`, `15/20`, `20/30`, `20/25`, `25/30` fps), Recall shooting functions pairs, dedicated C25 artwork, shooting-screen quality badges matching Single, MakerNote TIFF+8 header placement and honest Lossless → HE★ fallback without overwriting your saved Lossless setting.
- Updated **Continuous H+ frame rate** (`Standard (14-bit)` vs 14–17 fps 12-bit) so RAM pacing words update directly and leaving H+ restores 14-bit depth and stock timing.
- Updated **Image area** artwork (APS-H, 4:3, 2.39:1, 65:24), Auto DX crop framing updates on toggle, **Battery info** footer and 100% edge clearance, **Focal length display**, **Custom shutter sound** (`SHUTTER.WAV`), **Sub-second intervals** (0.1–0.9 s), **29-language unlock** and **My Menu / Reset all settings** integration.

### Documentation and validation

- Rewrote all English and Simplified Chinese documentation from source and verification records, with fresh `zf-qemu` screenshots from the `03.01.01` build.
- Both build targets remain **experimental and unverified on a physical Nikon Zf**. See [Known limits](docs/known-limits.md).

## Earlier work

Earlier development history and the transition from standalone card modules to the integrated stock-relative build are preserved in git history (`9b45800` and earlier). Use [RELEASE-HASHES.txt](RELEASE-HASHES.txt) for v0.2.0 verification.
