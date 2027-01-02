<p align="right"><b>English</b> | <a href="menu-positions.zh-CN.md">简体中文</a></p>

# Menu positions

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

Find each setting on the camera by following its menu path. This page is for **`zf-mods v0.5.8-beta3` (Beta Prerelease)**. Rows appear only if the part that adds them is installed. **`—`** means there is nothing to choose, or the guides give no default. Names of Nikon's own menus follow the camera.

**Jump to:** [Photo shooting menu](#photo-shooting-menu) · [Video recording menu](#video-recording-menu) · [Custom settings](#custom-settings) · [Setup menu](#setup-menu) · [i menu](#i-menu) · [My Menu](#my-menu) · [Playback](#playback) · [In the app, not in the camera](#in-the-app-not-in-the-camera) · [Automatic, with no setting](#automatic-with-no-setting) · [Card modules](#card-modules)

## Photo shooting menu

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| **Choose image area** | Photo shooting menu → Image area → Choose image area | FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24 | FX | [Image areas](features/crop.md) |
| **Auto DX crop** | Photo shooting menu → Image area → Auto DX crop (third row; shared with video) | **On** / **Off** | Off | [Auto DX crop](features/auto-dx-crop.md) |
| **Retain full RAW in crop** | Photo shooting menu → Image area → Retain full RAW in crop (fourth row) | **On** / **Off** | On | [Image areas](features/crop.md) |
| **H+ fps** | Photo shooting menu → H+ fps (below RAW recording) | Standard (14-bit), 14 fps, 15 fps, 16 fps, 17 fps | Standard (14-bit) | [H+ speed](features/hplus-fps.md) |
| **C15/C30 speeds** | Photo shooting menu → C15/C30 speeds (below H+ fps) | 15/30, 15/25, 15/20, 20/30, 20/25, 25/30 fps | 15/30 fps | [C15/C30](features/burst.md) |
| **Date stamp** | Photo shooting menu → Date stamp (below C15/C30 speeds) | OFF, YY MM DD, YY MM DD HH:MM, MM DD YY, DD MM YY, DD HH:MM | OFF | [Date stamp](features/date-stamp.md) |
| **Stamp color** | Photo shooting menu → Date stamp → Stamp color (row 7) | Amber, Red, Yellow, White | Amber | [Date stamp](features/date-stamp.md) |
| **Film glow** | Photo shooting menu → Date stamp → Film glow (row 8) | ON / OFF | Off | [Date stamp](features/date-stamp.md) |
| **Save grain in RAW** | Photo shooting menu → Film grain options → Save grain in RAW (fourth row) | **On** / **Off** | On | [Grain in RAW](features/clean-nef-grain.md) |
| **Pixel shift merge** | Photo shooting menu → Pixel shift merge (below Pixel shift shooting) | Scan cards, Merge all groups, Cancel merge, status row | — | [Pixel shift](features/pixelshift.md) |
| **Interval** | Photo shooting menu → Interval timer shooting → Interval | Adds 0.1–0.4 and 0.6–0.9 s to Nikon's values | Unchanged | [Interval](features/interval.md) |
| **Hide Creative 1-20** | Photo shooting menu → Manage Picture Control → Hide Creative 1-20 (fifth row; shared with video) | ON / OFF | OFF | [Hide Creative](features/hide-creative20.md) |
| Cloud slots **1–9** (cloud icon) | Photo shooting menu → Manage Picture Control → Save/edit, Rename, Delete or Load/save → slot list, after C-9 | Slots 1–9 | — | [Cloud slots](features/cloud-slots.md) |
| **Set Picture Control** | Photo shooting menu → Set Picture Control | Now usable in AUTO | — | [AUTO unlock](features/auto-unlock.md) |

## Video recording menu

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| **N-RAW 12-bit (NEV)** | Video recording menu → Video file type | File type | — | [N-RAW](features/nraw.md) |
| **ProRes RAW 12-bit (MOV)** | Video recording menu → Video file type | File type | — | [ProRes RAW](features/prores-raw.md) |
| **ProRes 422 10-bit (MOV)** | Video recording menu → Video file type | File type | — | [ProRes 422](features/prores.md) |
| N-RAW frame sizes | Video recording menu → Frame size/frame rate | [FX] 4032x2268, [DX] 3984x2240, [FX 3:2] 4032x2688, [FX] 6048x3402, [FX 3:2] 6048x4032, [DX 3:2] 3984x2656 | [FX] 4032x2268; 30p | [N-RAW](features/nraw.md), [Open gate](features/opengate-dx.md) |
| ProRes RAW frame sizes | Video recording menu → Frame size/frame rate | [FX] 4032x2268, [DX] 3984x2240, [FX 3:2] 4032x2688, [DX 3:2] 3984x2656 | [FX] 4032x2268; 30p | [ProRes RAW](features/prores-raw.md), [Open gate](features/opengate-dx.md) |
| ProRes 422 frame sizes | Video recording menu → Frame size/frame rate | 3840×2160, 1920×1080, [FX 3:2] 3840x2560, [FX] 5376x3024, [FX 3:2] 4800x3200 | 3840×2160; 30p | [ProRes 422](features/prores.md), [5.4K and 4.8K](features/video-5k4.md) |
| Added H.265 frame sizes | Video recording menu → Frame size/frame rate | [FX 3:2] 3840x2560, [FX] 5376x3024, [FX 3:2] 4800x3200 | 3840×2160; 30p | [Open gate](features/opengate-dx.md), [5.4K and 4.8K](features/video-5k4.md) |
| **Video quality** (N-RAW) | Video recording menu → Video quality | High★, Fine★, Normal, Basic | High★ | [N-RAW](features/nraw.md) |
| **Video quality** (ProRes RAW) | Video recording menu → Video quality | ProRes RAW HQ, ProRes RAW Standard | ProRes RAW Standard | [ProRes RAW](features/prores-raw.md) |
| **Video quality** (ProRes 422) | Video recording menu → Video quality | ProRes 422 HQ, ProRes 422, ProRes 422 LT, ProRes 422 Proxy | ProRes 422 HQ | [ProRes 422](features/prores.md) |
| **Video bitrate (H.265)** | Video recording menu → Video bitrate (H.265) (in place of Video quality) | 100%, 80%, 60%, 40%, 20% | 100% | [H.265 bitrate](features/h265-quality.md) |
| **Tone mode** | Video recording menu → Video file type → highlight the file type, press ▶ (Tone mode) | Adds S-Log3 and Log3G10 after N-Log (N-RAW, ProRes RAW, ProRes 422, H.265 10-bit) | Log profile: N-Log | [Log](features/log.md) |
| **High ISO NR** | Video recording menu → High ISO NR (with Log in H.265 10-bit or ProRes 422) | High, Normal, Low, Off; kept separately for Log | Off | [Log](features/log.md) |
| **Anamorphic desqueeze** | Video recording menu → Anamorphic desqueeze (below Video quality) | Off, 1.25x, 1.30x, 1.33x, 1.50x, 1.60x, 1.80x, 2.00x | Off | [Anamorphic](features/anamorphic.md) |
| **Vertical video rotation** | Video recording menu → Vertical video rotation (below Anamorphic desqueeze) | Off, Auto (90°/270°), Auto (+180°), 90° (Grip down), 270° (Grip up), 180° | Off | [Vertical video](features/vertical-video.md) |
| **Auto DX crop** | Video recording menu → Image area → Auto DX crop (last row; shared with photo) | **On** / **Off** | Off | [Auto DX crop](features/auto-dx-crop.md) |
| **Hide Creative 1-20** | Video recording menu → Manage Picture Control → Hide Creative 1-20 | ON / OFF | OFF | [Hide Creative](features/hide-creative20.md) |
| Cloud slots **1–9** | Video recording menu → Manage Picture Control → slot lists, after C-9 | Slots 1–9 | — | [Cloud slots](features/cloud-slots.md) |
| **Set Picture Control**, **HLG quality** | Video recording menu → Set Picture Control / HLG quality | Now usable in AUTO | — | [AUTO unlock](features/auto-unlock.md) |

## Custom settings

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| **AI AF tuning** | Custom Settings menu → a Focus → AI AF tuning (below a3 Focus tracking with lock-on) | OFF / ON; Tracking style: Standard, Locked-on, Responsive, Balanced; Scene preset: Auto, Animal, Portrait, Sports, Vehicle; Occlusion hold, Part lock, Depth range: Level 1–5; Detection level: Normal, High, Strict | OFF; Standard, Auto, Level 1, Level 1, Level 1, Normal | [AI AF](features/ai-af.md) |
| **Single-point AF detection** | Custom Settings menu → a Focus → Single-point AF detection (below a8 Limit AF-area mode selection) | Off / On | Off | [Single-point AF detection](features/spaf-subject-detection.md) |
| **Face priority AF** | Custom Settings menu → a Focus → Face priority AF (below Single-point AF detection) | OFF, Leftmost face, Rightmost face, Largest face, Registered face | OFF | [Face priority](features/face-priority.md) |
| **Priority slot**, **Match sensitivity**, **Auto learn** | Custom Settings menu → a Focus → Face priority AF | Face 1–8; Standard, Loose, Strict; ON / OFF | Face 1; Standard; OFF | [Face priority](features/face-priority.md) |
| **Face registration**, **Clear current face**, **Clear all faces** | Custom Settings menu → a Focus → Face priority AF | Actions; needs model files on the card | — | [Face priority](features/face-priority.md) |
| **Focus point color** | Custom Settings menu → a Focus → a10 Focus point display → Focus point color (last row) | Red, White | Red | [Focus point color](features/focus-box-color.md) |
| **d3 Pre-Release Capture options** | Custom Settings menu → d Shooting/display → d3 Pre-Release Capture options | None, 0.3 s, 0.5 s, 1.0 s (Nikon's own; now with RAW in C15/C30) | Unchanged | [C15/C30](features/burst.md) |
| **d6 Shutter type** | Custom Settings menu → d Shooting/display → d6 Shutter type | Auto, Mechanical shutter, Electronic front-curtain shutter, Electronic shutter (added with shutter sound; also in the i menu and on a Shutter type button); usable in AUTO | Unchanged | [AUTO unlock](features/auto-unlock.md), [Shutter sound](features/shutter-sound.md) |
| **d8 Limit selectable image area** | Custom Settings menu → d Shooting/display → d8 Limit selectable image area | FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24 | All ticked; FX cannot be unticked | [Image areas](features/crop.md) |
| `f1` **Customize `i` menu**, page 2/2 | Custom Settings menu → f Controls → f1 Customize i menu → press Up or Down to change page | 12 more slots | Factory set | [Two-page i menu](features/imenu-page2.md) |
| **Delete button** | Custom Settings menu → f Controls → f2 Custom controls (shooting) → Delete button | The Fn button's list; None | Zoom on/off | [Delete button](features/delete-button.md) |
| **Recall shooting functions**, **Recall shooting functions (hold)** | Custom Settings menu → f Controls → f2 Custom controls (shooting) → Fn, AE-L/AF-L, Record or Delete button | Settings to recall on its own page | Not assigned; recalled shutter speed 1/8000 s | [Recall](features/recall-shooting.md) |
| `g1` **Customize `i` menu**, page 2/2 | Custom Settings menu → g Video → g1 Customize i menu → press Up or Down to change page | 12 more slots | Factory set | [Two-page i menu](features/imenu-page2.md) |
| **Delete button** | Custom Settings menu → g Video → g2 Custom controls → Delete button | The video Fn list; None | Zoom on/off | [Delete button](features/delete-button.md) |
| **View assist** | Custom Settings menu → g Video → View assist | Nikon's own switch; also works with S-Log3 and Log3G10 | Unchanged | [Log](features/log.md) |

## Setup menu

The six switches from **Focal length display** to **Close shutter on lens change** stand in this order, directly above **Battery info**.

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| **Fenestra** | Setup menu → Fenestra | Manage card modules (.wlm) | — | [Card modules](how-it-works.md) |
| **Language** | Setup menu → Language | 29 languages | Current language | [Languages](features/localization.md) |
| **Shutter sound source** | Setup menu → Camera sounds → Shutter sound source (sixth row) | Default, From card | Default | [Shutter sound](features/shutter-sound.md) |
| **Focal length display** | Setup menu → Focal length display | **On** / **Off** | On | [Focal length](features/focal-length.md) |
| **Focus assist for non-CPU lens** | Setup menu → Focus assist for non-CPU lens | **On** / **Off** | On | [Non-CPU assist](features/noncpu-mf-assist.md) |
| **Z8 lens body ID** | Setup menu → Z8 lens body ID | **On** / **Off** | Off | [60 Hz and Z8 ID](features/focus-spoof.md) |
| **Photo live view 60 Hz** | Setup menu → Photo live view 60 Hz | **On** / **Off** | Off | [60 Hz and Z8 ID](features/focus-spoof.md) |
| **Power-off shutter shield** | Setup menu → Power-off shutter shield | **On** / **Off** | Off | [Shutter Shield](features/shutter-shield.md) |
| **Close shutter on lens change** | Setup menu → Close shutter on lens change | **On** / **Off** | Off | [Shutter Shield](features/shutter-shield.md) |
| **Battery percentage** | Setup menu → Battery info → Battery percentage | **On** / **Off** | On | [Battery](features/battery.md) |

## i menu

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| Page **1/2** and **2/2** | Shooting i menu → Up at the top or Down at the bottom | 24 slots for photo, 24 for video | Page 1/2 | [Two-page i menu](features/imenu-page2.md) |
| **Image area** | Photo i menu → Image area | FX, HX, DX, 4:3, 1:1, 16:9, 2.39:1, 65:24 | FX | [Image areas](features/crop.md) |
| **Set Picture Control** | i menu → Set Picture Control | Now usable in AUTO; includes cloud slots | — | [AUTO unlock](features/auto-unlock.md), [Cloud slots](features/cloud-slots.md) |
| **HLG quality** | Video i menu → HLG quality | Now usable in AUTO | — | [AUTO unlock](features/auto-unlock.md) |
| **Frame size/frame rate** | Video i menu → Frame size/frame rate | Includes the new sizes | — | [5.4K and 4.8K](features/video-5k4.md) |

## My Menu

These cannot be added by themselves: **Battery percentage** (add **Battery info**), **Save grain in RAW** (add **Film grain options**), **Hide Creative 1-20** (add **Manage Picture Control**) and **Shutter sound source** (add **Camera sounds**). **Fenestra** cannot be added.

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| Photo items, e.g. **Date stamp**, **Auto DX crop**, **Retain full RAW in crop**, **Film grain options** | My Menu → Add items → Photo shooting menu | — | Not added | [Date stamp](features/date-stamp.md), [Image areas](features/crop.md), [Grain in RAW](features/clean-nef-grain.md) |
| Video items, e.g. **Anamorphic desqueeze**, **Vertical video rotation**, **Auto DX crop** | My Menu → Add items → Video recording menu | — | Not added | [Anamorphic](features/anamorphic.md), [Vertical video](features/vertical-video.md), [Auto DX crop](features/auto-dx-crop.md) |
| **AI AF tuning**, **Single-point AF detection**, **Face priority AF**, **Focus point color** | My Menu → Add items → Custom Settings menu | — | Not added | [AI AF](features/ai-af.md), [Single-point AF detection](features/spaf-subject-detection.md), [Face priority](features/face-priority.md), [Focus point color](features/focus-box-color.md) |
| The six Setup switches; **Battery info** | My Menu → Add items → Setup menu | — | Not added | [Focal length](features/focal-length.md), [Non-CPU assist](features/noncpu-mf-assist.md), [60 Hz and Z8 ID](features/focus-spoof.md), [Shutter Shield](features/shutter-shield.md), [Battery](features/battery.md) |

## Playback

There are no new rows in Nikon's Playback menu.

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| Zoom shows the crop | Playback → zoom in | — | Automatic | [Image areas](features/crop.md) |
| New video sizes and Log playback | Playback → play the clip | — | Automatic | [5.4K and 4.8K](features/video-5k4.md), [Open gate](features/opengate-dx.md), [Log](features/log.md) |

## In the app, not in the camera

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| **Custom Optimized AF Models** | App → AF Models | A model for each of 7 detectors, or Nikon's; Stock Nikon AF (Unmodified) | — | [Subject models](features/subject-models.md) |
| **Wi-Fi region** | App → Select Mods → Wi-Fi region | 4-6, 1-3, 20-22, 17-19, 25, 23-24, 8-10, 14-16, 7 | Off (the camera's own region; the list starts at 4-6) | [Wi-Fi region](features/wifi-region.md) |

## Automatic, with no setting

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| QWERTY keyboard | Any text entry, except file names, IP addresses and the ATOMOS AirGlu BT camera name | — | Automatic | [QWERTY](features/qwerty-keyboard.md) |
| Added items reset | Setup menu → Reset all settings; the Photo, Video and Custom Settings resets cover their own rows. Exceptions: **Hide Creative 1-20** resets only with Reset all settings, and **Auto DX crop** only with the Photo reset or Reset all settings | — | Automatic | [Features and menus](features-and-menus.md) |
| Base code shared by the other parts | No menu entry | — | Automatic | [How it works](how-it-works.md) |

## Card modules

These are separate `.wlm` files, not part of the firmware. Copy one to `FENESTRA` on the card. Load one at a time, and read the heat warning on the Overheat page.

| Setting | Menu path | Choices | Default | Feature page |
| --- | --- | --- | --- | --- |
| **Top display** | Setup menu → WonderLantern → zf-topscreen → Top display | Aperture (stock), Battery %, Burst speed, Shots left (K), RAW depth (12/14; not in the released file yet) | Battery % | [Top display](features/topscreen.md) |
| **Mode** | Setup menu → WonderLantern → zf-overheat → Mode | Off (Stock), High: 80C Limit, All: 80C Limit | High: 80C Limit | [Overheat](features/overheat.md) |
