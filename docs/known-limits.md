<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known limits and issues

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; **Known limits** &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

What does not work by design, what nobody has tested yet, and known faults with their fix progress. Each [feature page](README.md#every-feature) has more details.

The faults below were found in **v0.5.5** (v0.5.6 builds the same firmware, so it has them too; many are older). Most faults were found, and their causes worked out, by reading the firmware and running it in simulation or an emulator. Few were seen on a camera. No date is promised for the open ones, and a fix may fail on a camera.

**This list can be incomplete or wrong.** A feature that is not listed here can still have a fault.

⚠️ &nbsp;known limit or open fault<br>
🔧 &nbsp;fixed in v0.5.7: checked on a computer, in simulation or an emulator. **Not tested on a camera.**<br>
🟠 &nbsp;not proven: the cause, or whether it happens at all<br>
🟡 &nbsp;checked in simulation only, not on a camera<br>
🟢 &nbsp;tested on the owner's Zf with v0.5.5 or earlier

For a fault fixed in v0.5.7, "Until then" is for v0.5.5 and v0.5.6.

Status of **27 December 2026**.

**Limits & testing:** [Camera testing](#camera-testing) · [Wi-Fi region](#wi-fi-region) · [Card speed](#card-speed) · [Video](#video) · [Log](#log) · [Stills](#stills) · [Display, sound and settings](#display-sound-and-settings)

**Known faults:** [Reported by users](#reported-by-users) · [Photo and RAW](#photo-and-raw) · [C15, C30, H+ and intervals](#c15-c30-h-and-intervals) · [Video faults](#video-faults) · [Lenses and focus](#lenses-and-focus) · [Controls and Picture Control](#controls-and-picture-control) · [Shutter Shield](#shutter-shield) · [Display, sound, card modules](#display-sound-card-modules) · [USB](#usb)

## Camera testing

- ⚠️ **v0.5.7 has not run on a camera yet.** All tests on a camera used v0.5.5 or earlier.
- ⚠️ **This firmware is tested on the owner's Zf only.** Not all 33 features have completed tests on a camera. [Features & menus](features-and-menus.md) says which are confirmed.
- ⚠️ **Going back to stock through the update menu has not been tested** on a camera.
- 🟡 **Menu languages.** From v0.5.7, all 29 languages can be chosen on every Zf. This is not yet tested on a camera from another market. See [Languages](features/localization.md).
- ⚠️ **The emulator cannot judge pictures.** It stands in for the sensor and the encoders, so picture quality, colour accuracy, real bitrates and file closing must be checked on a camera.

## Wi-Fi region

- 🟡 **Not yet tested on a camera.** Choose only a number that is allowed where you are. See [Wi-Fi region](features/wifi-region.md).

## Card speed

The card must keep up with the data rate of the format. If it cannot, the camera stops the recording, as on Nikon's firmware, and the end of the sound can be missing. This table is for 30p unless a row says otherwise. All numbers are MB/s.

| Format | Calculated | Measured on the owner's Zf | Card to use |
| --- | ---: | ---: | --- |
| H.265 `3840×2560` | 28 | 13–24 | V60 |
| H.265 `4800×3200` | 50 | 25–40 | V60 |
| H.265 `5376×3024` | 50 | 33–42 | V60 |
| ProRes 422 Proxy `4800×3200` | 49 | 44 | V60 |
| ProRes 422 LT `3840×2560` | 71 | 64 | V90 |
| ProRes 422 LT `3840×2160` 50p | 100 | 89 | Fast V90 |
| ProRes 422 LT `4800×3200` | 110 | 98–99 | Fast V90 |
| ProRes 422 LT `5376×3024` | 117 | 84–104 | Fast V90 |
| ProRes 422 HQ `3840×2160` | 128 | 114 | Fast V90 |
| ProRes 422 HQ `3840×2560` | 152 | 136 | Fast V90 |
| ProRes 422 HQ `3840×2160` 50p / 60p | 215 / 257 | not measured | ⚠️ Only the fastest V90 cards |
| ProRes 422 HQ `4800×3200` / `5376×3024` | 237 / 252 | not measured | ⚠️ Only the fastest V90 cards |
| ProRes RAW Standard 16:9 | 187 | not measured | Fast V90 |
| ProRes RAW Standard 3:2 | 221 | 62–77 | Fast V90 |
| ProRes RAW HQ 16:9 | 280 | not measured | ⚠️ Can be too fast for any SD card |
| ProRes RAW HQ 3:2 | **331** | not measured | ⚠️ Can be too fast for any SD card |
| N-RAW 4K 3:2, High★ / Normal | 122 / 61 | 62 | High★: fast V90. Normal: V90 |
| N-RAW DX 4K 16:9 60p, High★ / Normal | 210 / 110 | not measured | High★: ⚠️ only the fastest V90 cards. Normal: fast V90 |
| N-RAW 6K 16:9, High★ / Normal | 237 / 121 | 116 | High★: ⚠️ only the fastest V90 cards. Normal: fast V90 |
| N-RAW 6K 3:2, High★ / Normal | 229 / 138 | 115–230 | High★: ⚠️ only the fastest V90 cards. Normal: fast V90 |

**Calculated** is the target in the firmware's rate tables. The measured ProRes 422 clips reached about 90% of it. **Measured** is the average of short clips, 29 seconds at most, and some ranges include 25p and 24p. RAW rates change with the picture, and the quality level of the N-RAW clips was not noted. H.265 is given for 10-bit at 100% bitrate; 8-bit asks for less.

- **Use the SD slot.** It supports UHS-II, up to 312 MB/s on the connection. The microSD slot supports only UHS-I, up to 104 MB/s. Use it for H.265 at most.
- **V60 and V90** promise only 60 and 90 MB/s of steady writing. "Fast V90" means a card whose maker or a test shows steady writing well above the number in the table. The large number printed on a card is its top speed, usually for **reading**. It is not a guaranteed speed. The largest formats can stop even with a fast card.
- **Not in the table:** ProRes 422 (the grade above LT) needs up to about 172 MB/s. The lower N-RAW quality levels go down to about 40 MB/s.
- **If the card falls behind,** the camera keeps only a few seconds of video in its memory: about 2 to 6 seconds in ProRes 422 at 4K and larger, and about 2 to 3 seconds in ProRes RAW (calculated). Then the recording ends.
- **If a recording stops early,** choose a lower quality: Standard for ProRes RAW, Normal or Basic for N-RAW, LT or Proxy for ProRes 422, a lower **Video bitrate (H.265)** for H.265.
- 100 MB/s fills about 6 GB per minute. 230 MB/s fills about 14 GB per minute.
- Format the card first, in the camera or with another tool as exFAT, and make a test recording as long as you need before you rely on a format. The camera formats cards of 32 GB or less as FAT32, where a single file cannot be larger than 4 GB.

## Video

- **One recording can be at most 125 minutes long**, slow motion about 3 minutes. This is Nikon's own limit, and the mods do not change it. A full or slow card, heat or an empty battery can end it earlier.
- 🟡 **Not yet recorded on a camera:** ProRes 422 HQ and 422 at 5376×3024 and 4800×3200, Proxy at 5376×3024, H.265 8-bit at 4800×3200, H.265 8-bit at 5376×3024 at 25p and 24p, and 4800×3200 at 25p and 24p. This list is for 5.4K and 4800×3200 only. For the other formats, a `†` in the [size table](features-and-menus.md) marks what was not recorded yet.
- ⚠️ **Trim video and Save current frame** work only for 8-bit H.265 and H.264 clips, as on Nikon's ZR and Z8. They are greyed for open gate clips and RAW clips with an MP4 proxy, and for now for 5.4K clips. Save consecutive frames works for open gate and 5.4K clips at the clip's own size (🟡).
- ⚠️ **Open gate in H.265 and ProRes 422, and 5.4K, are FX only.** Electronic VR and the image area are greyed on those rows, and the rows are grey with a DX lens and Auto DX crop on (🟡). [More about DX lenses](features/opengate-dx.md#what-it-does).
- ⚠️ **Electronic VR and Choose image area are always grey in N-RAW and ProRes RAW.** This is Nikon's rule.
- ⚠️ **There is one 3:2 or 5.4K choice for all file types.** Choosing it in one file type removes it from another.
- ⚠️ **Open gate and 5.4K are 30p, 25p and 24p only.** There is no 50p or 60p at these sizes and no H.264 version. DX 3:2 at 60p does not fit the sensor readout.
- ⚠️ **8K H.265 clips from other cameras do not play.** They do not play on Nikon's firmware either.
- ⚠️ **R3D NE is not included.** N-RAW records standard `.NEV` files.
- ⚠️ **N-RAW 6K 3:2 at High★ quality is limited to 2.5 bits per pixel** instead of 3.0, to fit Nikon's frame buffer.
- 🟡 **ProRes and N-RAW after a recording fault.** They no longer stay blocked until restart. This is checked in simulation only. Pulling the card during a ProRes recording has not been tried on a camera.
- ⚠️ **Anamorphic desqueeze.** Tap focus works on the rear screen. The focus box and the zoom frame follow the desqueeze on the rear screen and in the viewfinder (🟡). HDMI output and in-camera playback are not desqueezed. Clips recorded before v0.4.0 may still show artifacts in camera playback. H.264 and N-RAW clips get no aspect tag; set the ratio in your editor.

### Clips made before v0.5.7

v0.5.7 does not repair clips that already exist.

- ⚠️ **H.265 `3840×2560` clips** repeat a line in the bottom 16 rows. Crop at least 16 rows from the bottom in your editor.
- ⚠️ **1080p H.264 clips trimmed in the camera** can look squeezed. Set the pixel aspect ratio to square (1.0) in your editor. From v0.5.7, trimming keeps the picture shape (🟡).

### Video: not tested

- **Editing programs.** It is not known which programs open the N-RAW and ProRes RAW files, or how they read the Log and aspect tags. Record a short clip and open it in your program before you rely on a format.
- **HDMI and external recorders** with N-RAW, ProRes, 3:2, 5.4K, S-Log3 and Log3G10.
- **Long recordings and heat.** The longest clip measured for the table above was 29 seconds.
- **FAT32 cards.** In simulation, H.265 continues in a new file at 4 GB (up to 8 files). ProRes and RAW do not: the recording stops near 4 GB. Use exFAT.
- **Two cards.** Recording the new formats to a backup card.
- **Other cameras.** Playing the clips on another Nikon.
- **5.4K and 4800×3200 also with:** settings after power-off, live view zoom, transfer over USB and Wi-Fi, recall shooting functions, and the zoom and info pages in playback.

## Log

- ⚠️ **Log types are chosen per video file type**, on its tone mode page. There is no single Log row.
- ⚠️ **High ISO NR in Log** is available in H.265 10-bit and ProRes 422 only. Log has its own level, which is Off until you choose one (🟡).
- ⚠️ **N-RAW and ProRes RAW clips have no S-Log3 colour tag.** The Picture Control name in the file, `S-LOG3` or `RWGLOG3G10`, shows which Log you chose. Set the input profile in your editor yourself.
- 🟡 **The colours were not measured.** No colour chart was filmed. The corrected S-Log3 and Log3G10 colours of v0.5.7 are calculated, not measured. Very bright highlights and the brightness of View assist for Log3G10 are not checked either. The technical details are on the [Log page](features/log.md).

## Stills

- ⚠️ **C15 and C30 offer only FX and DX.** The i menu and Fn bar grey out the other image areas (🟡). A greyed box may still be selectable by touch or OK, and the camera then records FX.
- ⚠️ **On v0.5.5 and v0.5.6, Image quality and Image size are grey in C15 and C30 while Hi-Res Zoom is ON,** and only Normal JPEGs are saved. Set Hi-Res Zoom to OFF. v0.5.7 no longer depends on it. [More](features/burst.md#how-you-use-it).
- 🟡 **Continuous H+ at 14 to 17 fps:** from v0.5.7 on, the RAW holds 12-bit data in a 14-bit file, so that Adobe programs should read it. This is not yet proven with a file from a camera. ⚠️ Files from v0.5.6 and older stay unreadable for Adobe programs: Lossless ones look almost black, and High Efficiency files marked 12-bit are refused. [More](features/hplus-fps.md#how-you-use-it).
- ⚠️ **C15 and C30 do not save Lossless RAW.** With Lossless set, they save High Efficiency★ and keep your setting.
- ⚠️ **A DX RAW from C15 or C30 is the full 6064×4040 frame with a DX crop tag.** The file itself cannot be cut to DX. Apple programs show files from v0.5.6 and older as FX. From v0.5.7 on they should show DX (🟡).
- ⚠️ **C15 and C30 RAW files from v0.5.6 and older have no lens correction data.** From v0.5.7 on they have it (🟡). How editing programs use it is not tested yet. Burst JPEG files have no Flexible Color data. The Flexible Color data in burst RAW is tested on the owner's Zf (🟢).
- ⚠️ **H+ has a speed limit at 14-bit.** Only the 12-bit read-out can reach 14 to 17 fps. With the 14-bit read-out the camera cannot go much faster than about 11 fps.
- ⚠️ **RAW processing in the camera gives the full frame for a RAW taken with Retain full RAW in crop on.** With the switch off it gives the area you chose (🟡). Nikon's firmware and v0.5.6 or older also give the full frame for the new RAW files of HX, 4:3, 2.39:1 and 65:24.
- ⚠️ **Editors differ in how they read the crop of a full-size RAW.** Lightroom Classic 15.2.1 and Adobe DNG Converter 18.5 on a Mac show the right crop for the files of the owner's Zf taken with Retain on. NX Studio and darktable have not been checked.
- ⚠️ **Resize in the camera is not available** for pictures in 4:3, 2.39:1 and 65:24.
- ⚠️ **Multiple exposure from a cropped RAW, Retain full RAW off.** From v0.5.7, if you choose a new RAW of 2.39:1, 65:24, HX or 4:3 as the first picture, you get an FX series, because the file holds the full frame (🟡). Crop the result on a computer.
- ⚠️ **Zoom on Nikon's firmware or v0.5.6 and older:** new HLG RAW files of HX, 4:3, 2.39:1 and 65:24 zoom to the whole 3:2 frame. The file itself is right.
- ⚠️ **Pixel Shift merge needs Image area FX and Lossless compression.** Sets in another image area or in High Efficiency are refused.
- ⚠️ **Pixel Shift merge needs an exFAT card.** Cards of 32 GB or less formatted in the camera are FAT32. A FAT32 card stops the merge before it starts, and your files stay as they were. An early version merged two sets on the owner's Zf. The current version and the keep-awake rule are not yet tested on a camera (🟡).
- 🟡 **Sub-second intervals** are checked in simulation only. The real shot rate under load is not tested.

## Display, sound and settings

- ⚠️ **Battery drain while the camera is off:** some of Nikon's own functions can work while the camera is off: **Upload while off**, **Connect to Cloud while off** and the firmware **Auto update**. If the battery drains while the camera is off, switch them off, or turn on **Airplane mode**, and compare.
- ⚠️ **Battery percentage** shows bare digits with no `%` sign. Its switch inside Battery info cannot be added to My Menu alone.
- ⚠️ **Custom shutter sound** must be `SHUTTER.WAV` in the card's top folder: 48 kHz, 16-bit, stereo, at most about 0.34 seconds, with a plain 44-byte header. Sound from the real speaker is not verified (🟡).
- ⚠️ **Shutter sound at 20 or 25 fps.** With 20 or 25 fps in C15 or C30, Nikon's shutter sound keeps the rhythm of C15 or C30. It does not follow the 20 or 25 fps. The pictures are not affected.
- ⚠️ **Settings are saved at a normal power-off.** Sudden power loss can discard recent changes. Nikon's save and load menu settings does not include them. Reset all settings resets them. From v0.5.7, the resets of the photo, video and custom settings menus reset the added settings of their own menu (🟡).
- ⚠️ **Use one card module at a time.** Loading several at once can stop the camera with an error screen or cause modules to stop working; if this happens, take the card out and restart. In v0.5.7 the module time limit counts only each module's own run (🔧 checked in the emulator, not tested on a camera), so using one module at a time is still recommended.
- ⚠️ **Card modules after a quick restart.** If you switch the camera off and on again before it has shut down, card modules stay off until you switch it off and on once more.
- ⚠️ **Older card modules that duplicate built-in features must be removed from the card.** See [Old card modules to delete](install-and-flash.md#old-card-modules-to-delete).
- ⚠️ **The optimized subject-detection models have no on/off switch.** To get Nikon's models back, install a build without them or Nikon's own file.
- 🟡 **[Cloud slots 1–9](features/cloud-slots.md)** are checked in simulation only. Saving on a real camera and working together with the Wi-Fi sync of Nikon Imaging Cloud are not tested.
- 🟡 **[Delete button](features/delete-button.md)** is checked in simulation only. Not tested: the real button, lenses with a control ring, and deleting in playback.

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

The separate [zf-burst](https://github.com/QHXWL/zf-burst-precapture) card module (v0.4.2) has the same fault. Its source is fixed, but the download is not.

### H+ at 14 to 17 fps: RAW files look black or do not open in Adobe (issue 15)

- **What happens:** In Lightroom and other Adobe programs, Lossless RAW files look almost black. High Efficiency and High Efficiency★ files are refused. H+ Standard, C15 and C30 are not affected.
- **Possible cause:** These speeds make 12-bit files. The files are valid Nikon files, but Adobe expects 14-bit values from every Z f file.
- **Progress:** 🔧 The new form is still lossless: 12-bit data in a 14-bit file. Correct brightness is not proven until a real photo confirms it. Files you already took are not changed.
- **Until then:** Use **H+ Standard** (14-bit). For files you already have, NX Studio can open them; one user exported TIFF from it.

### Video stops with "Recording interrupted" (issue 13, closed)

- **What happens:** A long H.265 recording stopped early and left two files. The camera still showed recording time left. [Issue 13](https://github.com/QHXWL/zf-mods/issues/13).
- **Possible cause:** Likely a card that is too slow. This mode writes about 28 MB/s, the same bit rate and limits as in Nikon's firmware. Two files can come from the 4 GB file limit on FAT32 cards. Why time was still shown is not known.
- **Progress:** 🟠 No change to the code.
- **Until then:** Use a V60 card formatted as exFAT (should help, not tried). See [Card speed](#card-speed).

### Changing from video to photo with Open Gate can freeze the camera (issue 17)

- **What happens:** Changing from video to photo with an Open Gate video size can freeze the camera so that only taking the battery out helps. The report also names the new photo areas, and that part is not explained. [Issue 17](https://github.com/QHXWL/zf-mods/issues/17).
- **Possible cause:** The Open Gate code set up the live view again while the camera was closing it.
- **Progress:** 🔧 It now leaves the live view alone, as Nikon's firmware does. Tested in the emulator, not on a camera.
- **Until then:** Choose a non-Open Gate video size before switching to photo (should help, not tried).

### d8 Limit selectable image area hides the added image areas (issue 17)

- **What happens:** Unticking 1:1 or 16:9 in **d8 Limit selectable image area** also hid the four added image areas (HX, 4:3, 2.39:1 and 65:24). [Issue 17](https://github.com/QHXWL/zf-mods/issues/17).
- **Possible cause:** d8 only listed Nikon's four original image areas, and the added areas shared their visibility rules with 1:1 and 16:9.
- **Progress:** 🔧 Fixed in v0.5.7: **d8 Limit selectable image area** now lists all 8 image areas individually. Checked in the emulator, not tested on a camera.
- **Until then:** Keep 1:1 and 16:9 ticked in d8.

## Photo and RAW

### Adobe refuses some cropped RAW files

- **What happens:** With **Retain full RAW in crop** off, Adobe programs refuse 2.39:1, 65:24 and HX RAW files. 4:3 files open as a square. Apple programs open them correctly.
- **Possible cause:** Adobe recognises Nikon RAW files by their width. These new sizes are not on its list.
- **Progress:** 🔧 All computer tests passed. With the fix, these four areas always save the full-size RAW (about 31 MB) with the crop stored as information. DX, 1:1 and 16:9 stay smaller. Files you already took stay as they are.
- **Until then:** Turn **Retain full RAW in crop** on before you shoot.

### Multiple exposure and HDR overlay: single RAW files are cropped despite Retain full RAW

- **What happens:** With Retain full RAW in crop on, the separately saved RAW files are cropped anyway. In 4:3, HX, 2.39:1 and 65:24, Adobe programs then have [the same problem](#adobe-refuses-some-cropped-raw-files).
- **Possible cause:** These files are copied without checking the Retain full RAW in crop setting.
- **Progress:** 🔧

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
| Pixel Shift merge: after a cancel or a failed set, Merge saves a finished set a second time | Sets were marked as merged only when the whole job ended well | 🔧 | Scan again before you merge (should help, not tried) |
| Switching the camera off during a Pixel Shift merge: power could be cut while the card is still being written. Possible result: an incomplete merged file or a damaged card folder | The merge did not tell the camera that it was using the card. In the emulator, with the merge page open, the merge still stopped in time | 🔧 Read in the code, checked in the emulator, not measured on a camera | Do not switch off during a merge |
| Automatic power-off can stay blocked after a merge that ends while another screen covers its page. The battery can then drain | Only the merge page gave the block back | 🔧 Read in the code, checked in simulation, not measured on a camera | Go back to the merge page after the merge (should help, not tried) |
| Trim of a RAW-only picture taken with Retain full RAW on cuts too far up and left (not FX, not HLG) | The frame was measured in the crop but cut from the full picture | 🔧 | Crop on a computer |
| Zoom into an HLG RAW taken with Retain full RAW on shows the whole 3:2 frame (HX, 4:3, 2.39:1, 65:24) | The camera read the file as FX | 🔧 | – |
| Copies edited in the camera in 2.39:1 and 65:24 look stretched in the list | Nikon's shape value has no room for such wide pictures | 🔧 The copy itself is right | – |
| HLG RAW without JPEG/HEIF in DX, Retain full RAW on, Trim from the Retouch menu: at `3840×2560` and `3360×2240` the frame on the screen is larger than the part that is saved (also in v0.5.5) | The screen shows the FX picture, but the frame is counted for DX | ⚠️ | Choose a smaller trim size, or crop on a computer |
| Blend of old, cut 2.39:1 or 65:24 files or JPEGs on an almost full card: up to about 195 KB too little room is reserved. Matters only if the files are close to their largest size | The room is counted before the copy gets its final size type | ⚠️ | Keep some free space on the card |
| Retain full RAW switched off exactly during a release in DX, 16:9 or 1:1: the RAW is whole, but the camera may show it as 3:2. Very unlikely: the time window is far shorter than a key press | The setting is read twice during one release | 🟠 Only read in the code | Do not change the switch while you shoot |
| Right after a shot, the preview may show the uncropped picture | Not known yet | 🟠 Needs a camera | – |
| The image area badge in photo live view can stay on DX or 4:3 after changing between these two areas | Nikon redraws the badge only when the shape class changes, and 4:3 shares the class of DX | 🔧 Checked in simulation, not tested on a camera | – |

## C15, C30, H+ and intervals

See also above: [grey image quality](#c15-and-c30-image-quality-is-grey-only-jpeg-normal-issue-15) and [12-bit files at H+](#h-at-14-to-17-fps-raw-files-look-black-or-do-not-open-in-adobe-issue-15).

### C15 and C30: changing settings while saving affects waiting JPEGs

- **What happens:** Change to RAW while JPEGs are still saving, and **those JPEGs are lost**. Change JPEG quality, size or star, and the waiting pictures take the new setting. This was found in simulation. It is not proven that the camera opens the menu while it is saving.
- **Possible cause:** Settings were read when a picture was saved, not when it was shot.
- **Progress:** 🔧
- **Until then:** Do not change settings until saving has finished.

### Interval shooting with time-lapse video: wrong framing in DX

- **What happens:** With the DX area, the time-lapse video has the wrong framing. With Retain full RAW on and RAW, the video shows the FX view, also in 16:9. No photo is lost.
- **Possible cause:** The mod's image area rules were also applied to the video frame.
- **Progress:** 🔧
- **Until then:** Do not use DX for this. In 16:9, turn Retain full RAW in crop off or shoot JPEG only (should help, not tried).

### Quality or size dial is locked right after switching to C15 or C30

- **What happens:** For a moment the dials can stay locked, and pictures can be L although M or S is set. The *i* menu quality tile can show the old state.
- **Possible cause:** The buttons still saw the settings from before the switch.
- **Progress:** 🔧
- **Until then:** Wait a moment before shooting (should help, not tried).

### Smaller faults

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| C15/C30 RAW files have no lens correction data ([also in Stills](#stills)) | The mod's file template left it out | 🔧 | Correct in your editor |
| Apple programs and LibRaw show a DX C15/C30 RAW as FX ([Stills](#stills)) | The crop tag says FX | 🔧 | – |
| C15/C30 shots left shows an old number. If the camera was switched on in H+, this lasts 5 to 7 s at the first change | A value was read before it was ready | 🔧 | Wait a few seconds |
| Shots left is late after changing RAW compression inside C15/C30 | No new count is started | ⚠️ Display only, not planned | – |
| Interval shooting with time-lapse video, DX or 16:9 RAW with Retain full RAW on: shots left can be too low | The count uses the full-size RAW, but the saved RAW is cut | ⚠️ Display only, not planned | – |
| Wrong shots left after a RAW setting change while bursts still save | Counted with the old compression | 🔧 | Wait until saved (should help, not tried) |
| H+ 14 to 17 fps with focus shift: 12-bit, flicker reduction off | Focus shift was not detected | 🔧 | H+ Standard |
| New in v0.5.7, rare: one H+ RAW can look about two stops dark in Adobe if H+ speed is switched to Standard right at the moment of a shot | When switching H+ speed to Standard, the timing row is updated just before the bit depth, leaving a tiny window where the shot is still marked as 12-bit | 🟠 Only read in the code, not planned | H+ Standard (14-bit) |
| Intervals of 0.1 to 0.4 s or 0.6 to 0.9 s with focus before each shot: a late shot does not refocus | It fired without a half-press | 🔧 | Use 0.5 s, or 1 s or longer |
| Intervals of 0.1 to 0.4 s or 0.6 to 0.9 s: a display or standby change can fire a late shot at once | The mod's added intervals skip Nikon's wait when late | ⚠️ Not seen on a camera | – |

## Video faults

See also above: [bottom 16 lines](#h265-38k-open-gate-bottom-16-lines-repeat-issue-8), ["Recording interrupted"](#video-stops-with-recording-interrupted-issue-13-closed) and [freeze when changing from video to photo](#changing-from-video-to-photo-with-open-gate-can-freeze-the-camera-issue-17).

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
| Video bitrate cannot be added to My Menu | Nikon hides this row in **My Menu → Add items**. The mod uses the row, but showed it again only in the video menu | 🔧 | – |
| After an Open Gate recording, photo live view can still use the video layout while the clip is being saved | The display read the frozen Open Gate state while the clip was saving | 🔧 Checked in simulation, not tested on a camera | – |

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
| With the shutter closed, a press is sometimes refused | Too many error states blocked it | 🔧 Less often, not in every case ([details](features/shutter-shield.md#how-you-use-it)) | Switch off and on (should help, not tried) |
| After a failed close, the camera may record the shutter as open | The shutter position was read too early | 🔧 | – |
| With **Power-off shutter shield** on, the camera can start a second time after you switch it off. This can use battery | The shutter closes late, and a message from the lens then counts as a reason to wake up | 🔧 Checked in the emulator, not measured on a camera | Keep **Power-off shutter shield** off |

## Display, sound, card modules

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| Several card modules together can stop working | The time limit also counted time when the camera was busy with other work. From v0.5.7 it counts only the module's own run; not tested on a camera | 🔧 | Use one module at a time |
| A macOS `._*` file or a file with a very long name in `FENESTRA/` stops card modules from loading | The module loader stopped scanning on the first invalid entry instead of skipping it | 🔧 Checked in the emulator, not tested on a camera | Delete `._*` and badly named files from `FENESTRA/` |
| A damaged abnormal-boot flag file (`FENESTRA/boot-zf.flag`) cannot be cleared from the menu | **Clear abnormal flag** failed when the flag file could not be read normally | 🔧 Checked in the emulator, not tested on a camera | Delete `FENESTRA/boot-zf.flag` on a computer |
| On USB power, the battery percentage can cover the shot count or power zoom display | These items were not avoided | 🔧 | Battery percentage off |
| Battery digits jump while the flash icon blinks | The blinking icon counted as absent | 🔧 | – |
| Custom shutter sound still plays after choosing Default | A burst sound was not released | 🔧 | Restart (should help, not tried) |
| Custom sound plays on only some shots of a fast burst | A playing sound was not restarted | 🔧 | Shorter WAV |
| Slow card: Nikon's sound stays until you restart | The late sound file was thrown away | 🔧 | Restart |
| Custom click goes silent after another sound | The player still seemed busy | 🔧 | Restart |
| Custom sound: one shot during a menu or touch sound makes the whole following burst silent | The mod took "nothing plays" for "still waiting" | 🔧 | Choose Default (should help, not tried) |
| Custom sound: a shot while the C15/C30 sound is still ending can make the sound hang. Rare. Nikon's own sound can do this too; the mod's time window is up to 0.016 s longer | The sound system waits for an end that does not come | 🟠 Seen only in simulation | Wait a moment after a burst (should help, not tried) |
| First C15/C30 burst waits for the sound file | The card was read at that moment | 🔧 | Take one single shot first (should help, not tried) |
| At 20 or 25 fps, the shutter sound keeps the 15 or 30 rhythm | Sound does not follow the new speed | ⚠️ Sound only | – |
| [Top display](features/topscreen.md) module: wrong burst speed in C15/C30 after you change **C15/C30 speeds** | It read an old form of the setting | ⚠️ The source is corrected, but the download is not | – |
| Top display may keep the last value after the module is removed | Not known yet | 🟠 Needs a camera | – |

## USB

See also above: [results that follow the photo/video switch](#editing-gives-a-different-result-with-the-photovideo-switch).

| What happens | Possible cause | Progress | Until then |
| --- | --- | --- | --- |
| A computer program is offered N-RAW sizes that do not exist | Old sizes left in the USB list | 🔧 | Set the size on the camera |
| Choosing `3840×2160` over USB keeps recording 3:2 or 5.4K | USB did not reset the mod's size setting | 🔧 | Set the size on the camera |
| A program that writes the image area back sets FX | The USB list lacked the new areas | 🔧 | Do not set the area from software |
