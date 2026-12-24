<p align="right"><b>English</b> | <a href="known-issues.zh-CN.md">简体中文</a></p>

# Known issues

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; [Known limits](known-limits.md) &nbsp;·&nbsp; **Known issues** &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

These faults were found in **v0.5.5**. v0.5.6 builds the same firmware, so it has them too. Many are older.

This page lists faults. Things that do not work by design, or that nobody has tested, are in [Known limits](known-limits.md). **This list can be incomplete or wrong.**

Most faults were found, and their causes worked out, by reading the firmware and running it in simulation or an emulator. Few were seen on a camera. No date is promised for any fix, and a fix may change or fail on a camera.

🔧 &nbsp;fixed in the development version: checked on a computer, in simulation or an emulator. **Not tested on a camera. Not released.**<br>
🔍 &nbsp;being worked on<br>
⚠️ &nbsp;open<br>
🟠 &nbsp;not proven: the cause, or whether it happens at all

Status of **24 December 2026**.

**On this page:** [Reported by users](#reported-by-users) · [Photo and RAW](#photo-and-raw) · [C15, C30, H+ and intervals](#c15-c30-h-and-intervals) · [Video](#video) · [Lenses and focus](#lenses-and-focus) · [Controls and Picture Control](#controls-and-picture-control) · [Shutter Shield](#shutter-shield) · [Display, sound, card modules](#display-sound-card-modules) · [USB](#usb)

## Reported by users

### H.265 3.8K open gate: bottom 16 lines repeat (issue 8)

- **What happens:** In H.265 `3840×2560`, the bottom 16 lines are stretched: one line repeats. [Issue 8](https://github.com/QHXWL/zf-mods/issues/8).
- **Possible cause:** A setting for Nikon's smaller 4K frame was left on. The encoder treats the last 16 real lines as filler and writes over them.
- **Progress:** 🔧
- **Until then:** Crop the bottom 16 lines in editing (should help, not tried). The reporter saw no fault in `4800×3200`.

### Lens without contacts: no focus confirmation (issue 9)

- **What happens:** With **Focus assist for non-CPU lens**, the focus dot never stays on and nothing turns green. Both arrows may flicker. [Issue 9](https://github.com/QHXWL/zf-mods/issues/9).
- **Possible cause:** The mod turned on Nikon's focus display but allowed no tolerance. "In focus" needed an error of exactly zero.
- **Progress:** 🔧

### Not all menu languages appear (issue 15)

- **What happens:** Some cameras still show only a few languages, for example only the two Chinese ones. [Issue 15](https://github.com/QHXWL/zf-mods/issues/15).
- **Possible cause:** The mod unlocked the full list for one sales region only.
- **Progress:** 🔧

### "Choose image area" on a button skips areas (issue 15)

- **What happens:** With Choose image area on the Delete or Fn button, the dial skips 4:3, HX, 2.39:1 and 65:24.
- **Possible cause:** The button has its own list of areas, and it did not include the new ones.
- **Progress:** 🔧
- **Until then:** Choose the area in the menu or the *i* menu.

### Hidden Creative Picture Controls come back, or the list freezes (issue 15)

- **What happens:** With **Hide Creative 1-20** on, loading menu settings can bring a hidden control back into use. The Set Picture Control menu can also freeze, or the cursor can land on a heading.
- **Possible cause:** Likely two faults. The heading of the hidden rows stayed, and hidden controls were not checked again after loading menu settings. It is not proven that this is what the user saw.
- **Progress:** 🔧
- **Until then:** Turn Hide off, or choose the Picture Control in the *i* menu. After loading menu settings, restart the camera (should help, not tried).

### C15 and C30: image quality is grey, only JPEG Normal (issue 15)

- **What happens:** Image quality and size are grey in C15 and C30. Only JPEG Normal L can be shot, also with pre-capture.
- **Possible cause:** The mod mistook the video setting **Hi-Res Zoom** for another setting. The fault appears while Hi-Res Zoom is ON. It may not explain every report.
- **Progress:** 🔧
- **Until then:** Turn **Hi-Res Zoom OFF** in the video recording menu. If it is grey, first choose `1920×1080` 30p. One user reported that **Reset all settings** also helped.

The separate [zf-burst](https://github.com/QHXWL/zf-burst) card module (v0.4.2) has the same fault. Its source is fixed, but the download is not.

### H+ at 14 to 17 fps: RAW files look black or do not open in Adobe (issue 15)

- **What happens:** In Lightroom and other Adobe programs, Lossless RAW files look almost black. High Efficiency and High Efficiency★ files are refused. H+ Standard, C15 and C30 are not affected.
- **Possible cause:** These speeds make 12-bit files. The files are valid Nikon files, but Adobe expects 14-bit values from every Z f file.
- **Progress:** 🔧 The new form is still lossless: 12-bit data in a 14-bit file. Correct brightness is not proven until a real photo confirms it. Files you already took are not changed.
- **Until then:** Use **H+ Standard** (14-bit). For files you already have, NX Studio can open them; one user exported TIFF from it.

### Video stops with "Recording interrupted" (issue 13, closed)

- **What happens:** A long H.265 recording stopped early and left two files. The camera still showed recording time left. [Issue 13](https://github.com/QHXWL/zf-mods/issues/13).
- **Possible cause:** Likely a card that is too slow. This mode writes about 28 MB/s, the same bit rate and limits as in Nikon's firmware. Two files can come from the 4 GB file limit on FAT32 cards. Why time was still shown is not known.
- **Progress:** 🟠 No change to the code.
- **Until then:** Use a V60 card formatted as exFAT (should help, not tried). See [Card speed](known-limits.md#card-speed).

## Photo and RAW

### Adobe refuses some cropped RAW files

- **What happens:** With **Retain full RAW in crop** off, Adobe programs refuse 2.39:1, 65:24 and HX RAW files. 4:3 files open as a square. Apple programs open them correctly.
- **Possible cause:** Adobe recognises Nikon RAW files by their width. These new sizes are not on its list.
- **Progress:** 🔧 An independent review passed. The full test run is not finished. With the fix, these four areas always save the full-size RAW (about 31 MB) with the crop stored as information. DX, 1:1 and 16:9 stay smaller. Files you already took stay as they are.
- **Until then:** Turn **Retain full RAW in crop** on before you shoot.

### Multiple exposure and HDR overlay: single RAW files are still cropped

- **What happens:** With Retain full RAW in crop on, the separately saved RAW files are cropped anyway. In 4:3, HX, 2.39:1 and 65:24, Adobe programs then have [the same problem](#adobe-refuses-some-cropped-raw-files).
- **Possible cause:** These files are copied without checking the Retain full RAW in crop setting.
- **Progress:** 🔍

### Multiple exposure and HDR overlay: a single RAW gets an old crop

- **What happens:** A separately saved RAW can carry the crop of an older shot.
- **Possible cause:** A stored crop was not cleared when the camera reused its place in memory.
- **Progress:** 🔧

### Editing gives a different result with the photo/video switch

- **What happens:** For 4:3, DX 16:9, 2.39:1 and 65:24, some results depend on where the switch is now. This affects editing, in-camera RAW processing, file data and the size reported over USB.
- **Possible cause:** The mod looked at the switch instead of the saved picture.
- **Progress:** 🔧
- **Until then:** Before you edit a 4:3, 2.39:1 or 65:24 picture, set the switch to photo (should help, not tried).

### Smaller photo faults

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| DX lens, Retain full RAW on: JPEG distortion is corrected less, framing differs | Correction used FX values | 🔧 May remain with strongly distorting lenses | Retain full RAW off |
| With **Enable DX image sizes** on, 4:3 pictures can get the DX size right after switching from video | The mode was read too early | 🔧 | – |
| Zoom overview frame has the wrong shape (4:3, 2.39:1, 65:24) | No frame for the new areas | 🔧 Looks only | – |
| Framing guides extend outside 2.39:1 and 65:24 | No rule for the new areas | 🔧 Looks only | Guides off |
| Focus area corner marks are outside the crop, or ignore desqueeze | Marks used the full frame | 🔧 | – |
| *i* menu shows the wrong image area in C15/C30 | It showed the stored area | 🔧 | – |
| Pixel Shift scan reports "Corrupt NEF" or "Incomplete grp" for a good set in another area, or after a failed card read | No message for these cases | 🔧 Tested on a Mac only | **Do not delete the files.** Shoot Pixel Shift in FX |
| Right after a shot, the preview may show the uncropped picture | Not known yet | 🟠 Needs a camera | – |
| The image area badge may not change between DX and 4:3 | Not known yet | 🟠 Needs a camera | – |

## C15, C30, H+ and intervals

See also above: [grey image quality](#c15-and-c30-image-quality-is-grey-only-jpeg-normal-issue-15) and [12-bit files at H+](#h-at-14-to-17-fps-raw-files-look-black-or-do-not-open-in-adobe-issue-15).

### C15 and C30: changing settings while saving affects waiting JPEGs

- **What happens:** Change to RAW while JPEGs are still saving, and **those JPEGs are lost**. Change JPEG quality, size or star, and the waiting pictures take the new setting. This was found in simulation. It is not proven that the camera opens the menu while it is saving.
- **Possible cause:** Settings were read when a picture was saved, not when it was shot.
- **Progress:** 🔧
- **Until then:** Do not change settings until saving has finished.

### Interval shooting with time-lapse video: wrong framing in DX

- **What happens:** With the DX area, the time-lapse video has the wrong framing. With Retain full RAW on and RAW, the video shows the FX view, also in 16:9. No photo is lost. It is not proven that the camera allows RAW here.
- **Possible cause:** The mod's image area rules were also applied to the video frame.
- **Progress:** 🔍
- **Until then:** Do not use DX for this. In 16:9, turn Retain full RAW in crop off or shoot JPEG only (should help, not tried).

### Quality or size dial is locked right after switching to C15 or C30

- **What happens:** For a moment the dials can stay locked, and pictures can be L although M or S is set. The *i* menu quality tile can show the old state.
- **Possible cause:** The buttons still saw the settings from before the switch.
- **Progress:** 🔧
- **Until then:** Wait a moment before shooting (should help, not tried).

### Smaller faults

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| C15/C30 RAW files have no lens correction data ([also in Known limits](known-limits.md#stills)) | The mod's file template left it out | 🔧 | Correct in your editor |
| Apple programs and LibRaw show a DX C15/C30 RAW as FX ([Known limits](known-limits.md#stills)) | The crop tag says FX | ⚠️ | – |
| C15/C30 shots left shows an old number. If the camera was switched on in H+, this lasts 5 to 7 s at the first change | A value was read before it was ready | 🔧 | Wait a few seconds |
| Shots left is late after changing RAW compression inside C15/C30 | No new count is started | ⚠️ Display only, not planned | – |
| Wrong shots left after a RAW setting change while bursts still save | Counted with the old compression | 🔧 | Wait until saved (should help, not tried) |
| H+ 14 to 17 fps with focus shift: 12-bit, flicker reduction off | Focus shift was not detected | 🔧 | H+ Standard |
| Intervals of 0.1 to 0.4 s or 0.6 to 0.9 s with focus before each shot: a late shot does not refocus | It fired without a half-press | 🔧 | Use 0.5 s, or 1 s or longer |
| Intervals of 0.1 to 0.4 s or 0.6 to 0.9 s: a display or standby change can fire a late shot at once | The mod's added intervals skip Nikon's wait when late | ⚠️ Not seen on a camera | – |

## Video

See also above: [bottom 16 lines](#h265-38k-open-gate-bottom-16-lines-repeat-issue-8) and ["Recording interrupted"](#video-stops-with-recording-interrupted-issue-13-closed).

### S-Log3 and Log3G10 do not get their own colour table

- **What happens:** One of the colour tables made for these Log types is never used. The effect on colour was not measured.
- **Possible cause:** The mod looked in the wrong place, so the table was never swapped in.
- **Progress:** 🔧 Colours are calculated, not measured on a camera.

### The image area button can switch to DX without showing it

- **What happens:** In `3840×2560`, `5376×3024` and `4800×3200`, a button set to Choose image area can store DX without showing it. Clips in these sizes stay FX, but **later clips in `3840×2160` or `1920×1080` record in DX.**
- **Possible cause:** The button was not locked for these sizes.
- **Progress:** 🔧 Checked in simulation only.
- **Until then:** Do not use that button in these sizes. If you did, check the video image area before you record in another size.

### Smaller video faults

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| A trimmed 1080p H.264 clip can look squeezed | It took the shape from the current video size | 🔧 | Choose a non-3:2 size first (should help, not tried) |
| View Assist in playback follows the camera setting, not the clip | The clip's Log type was not recorded in playback | 🔧 | Set the clip's Log type (should help, not tried) |
| An SDR clip with a Picture Control named S-LOG3 can be treated as Log | Only the name was checked | 🔧 | Rename the control (should help, not tried) |
| N-Log gets High ISO NR Normal by itself | One setting served SDR, HLG and Log | 🔧 | Set it Off (SDR changes too) |
| In AUTO, HLG quality is grey in the *i* menu | One AUTO lock was left there | 🔧 | Use the main menu |
| Desqueeze: a subject box stays unmoved, HDMI boxes are moved wrongly | The code mixed up box number and screen | 🔧 | – |
| DX lens: the badge shows the FX size | It read the stored size | 🔧 | – |
| DX lens: 3:2 and some 5.4K sizes are not grey | These rows had incomplete rules | 🔧 | Do not choose them (should help, not tried) |
| Video bitrate cannot be added to My Menu | Not known yet | ⚠️ | – |
| Photo live view might get a 3:2 shape while a recording is finishing | Not known yet | 🟠 Needs a camera | – |

## Lenses and focus

See also above: [no focus confirmation](#lens-without-contacts-no-focus-confirmation-issue-9).

### Live view freezes with very long focal lengths

- **What happens:** If a lens reports 1000 mm or more with a decimal (for example 1200.3 mm), live view hangs. It is not proven that any real lens does this.
- **Possible cause:** The focal length text is one character too long for its space.
- **Progress:** 🔧
- **Until then:** Turn **Focal length display** off (should help, not tried).

### Empty FTZ with a lens without contacts: focus is very hard to confirm

- **What happens:** From about f/2.8, the focus confirmation is very hard to get.
- **Possible cause:** With the FTZ, the tolerance stayed very small whatever the aperture.
- **Progress:** 🔧

### Smaller fault

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| The white focus box is one pixel off | The outline was only partly shifted | 🔧 Looks only | – |

## Controls and Picture Control

See also above: [image area on a button](#choose-image-area-on-a-button-skips-areas-issue-15) and [hidden Creative controls](#hidden-creative-picture-controls-come-back-or-the-list-freezes-issue-15).

### Set Picture Control freezes with a Cloud Picture Control stored

- **What happens:** The menu freezes if you have a Cloud Picture Control stored but no custom control of your own.
- **Possible cause:** An empty "Custom" heading is shown, and the cursor gets stuck on it.
- **Progress:** 🔧
- **Until then:** Choose the Picture Control in the *i* menu (should help, not tried).

### Smaller faults

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| Playback or Record videos on the Delete button does nothing | The rules tested buttons the Z f does not have | 🔧 | Use Fn (should help, not tried) |
| A Zoom or AF-area choice for Delete is saved to Fn. Delete does not change | A row number was off by one | 🔧 | Do not choose these options for Delete. If you did, set Fn again (should help, not tried) |
| My Menu or filtered playback on Delete can also act inside menus | No check for shooting mode | 🔧 | Avoid these roles |
| Zoom on Delete works where zoom on Fn is refused | Delete skipped the zoom check | 🔧 | – |
| In AUTO, a Set Picture Control button does nothing | One AUTO lock was missed | 🔧 | Use the menu or *i* menu |
| With the switch on B&W, a colour Cloud control is accepted | Cloud slots were not checked | 🔧 | Do not choose one there |
| Changing a Cloud slot also changes the other mode, with no warning | All modes share the slots | 🔧 | Check the other mode |
| d6 shows Auto while the mechanical shutter is used | An old value stayed after unlocking d6 | 🔧 | Choose the type again |
| Reset photo, video or custom menu keeps added settings | They were not on Nikon's reset lists | 🔧 | **Reset all settings** (resets everything) |
| An open Setup menu does not refresh after an outside change | Added rows did not listen for changes | 🔧 | Leave and reopen |
| The camera could offer Nikon's firmware as an update. Never seen on a camera | The check was changed from "newer" to "different" | 🔧 | Do not accept it |
| The v0.5.6 **Wi-Fi region** option is ignored with some stored region numbers | Only part of the setting was changed | 🔧 | – |
| Cloud slots may be missing from saved menu settings (Nikon does the same) | Not known yet | 🟠 Needs a camera | – |

## Shutter Shield

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| Only **Close shutter on lens change** is on (not Power-off shutter shield): a closed shutter stays closed at power-on | Only the other switch was checked | 🔧 | Press the shutter button once |
| Camera switched on again during power-off: the shutter stays closed | Re-opening was dropped | 🔧 | Press the shutter button |
| With the shutter closed, a press is sometimes refused | Too many error states blocked it | 🔧 | Switch off and on (should help, not tried) |
| After a failed close, the camera may record the shutter as open | The shutter position was read too early | 🔧 | – |

## Display, sound, card modules

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| Several card modules together can stop working | Likely a time limit at their first start | ⚠️ | **Use one module at a time** |
| On USB power, the battery percentage can cover the shot count or power zoom display | These items were not avoided | 🔧 | Battery percentage off |
| Battery digits jump while the flash icon blinks | The blinking icon counted as absent | 🔧 | – |
| Custom shutter sound still plays after choosing Default | A burst sound was not released | 🔧 | Restart (should help, not tried) |
| Custom sound plays on only some shots of a fast burst | A playing sound was not restarted | 🔧 | Shorter WAV |
| Slow card: Nikon's sound stays until you restart | The late sound file was thrown away | 🔧 | Restart |
| Custom click goes silent after another sound | The player still seemed busy | 🔧 | Restart |
| First C15/C30 burst waits for the sound file | The card was read at that moment | 🔧 | Take one single shot first (should help, not tried) |
| At 20 or 25 fps, the shutter sound keeps the 15 or 30 rhythm | Sound does not follow the new speed | ⚠️ Sound only | – |
| [Top display](features/topscreen.md) module: wrong C15/C30 speed, or 12-bit RAW shown as no RAW | It read old or wrong settings | 🔧 The corrected module is not released | – |
| Top display may keep the last value after the module is removed | Not known yet | 🟠 Needs a camera | – |

## USB

See also above: [results that follow the photo/video switch](#editing-gives-a-different-result-with-the-photovideo-switch).

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| A computer program is offered N-RAW sizes that do not exist | Old sizes left in the USB list | 🔧 | Set the size on the camera |
| Choosing `3840×2160` over USB keeps recording 3:2 or 5.4K | USB did not reset the mod's size setting | 🔧 | Set the size on the camera |
| A program that writes the image area back sets FX | The USB list lacked the new areas | 🔧 | Do not set the area from software |
