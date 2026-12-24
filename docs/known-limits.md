<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known limits

[Home](../README.md) &nbsp;·&nbsp; [Install](install-and-flash.md) &nbsp;·&nbsp; [Recovery](recovery.md) &nbsp;·&nbsp; [Features](features-and-menus.md) &nbsp;·&nbsp; **Known limits** &nbsp;·&nbsp; [All guides](README.md)

<p align="center"><img src="images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

What does not work, and what nobody has tested yet. Each [feature page](README.md#every-feature) has more details.

Faults and the progress of their fixes are on [Known issues](known-issues.md).

⚠️ &nbsp;known limit<br>
🟡 &nbsp;checked in simulation only, not on a camera<br>
🟢 &nbsp;tested on the owner's Zf

**On this page:** [Camera testing](#camera-testing) · [Wi-Fi region](#wi-fi-region) · [Card speed](#card-speed) · [Video](#video) · [Log](#log) · [Stills](#stills) · [Display, sound and settings](#display-sound-and-settings)

**This list can be incomplete or wrong.** A feature that is not listed here can still have a fault.

## Camera testing

- ⚠️ **This firmware is tested on the owner's Zf only.** Not all 33 features have completed tests on a camera. [Features & menus](features-and-menus.md) says which are confirmed.
- ⚠️ **Going back to stock through the update menu has not been tested** on a camera.
- ⚠️ **The emulator cannot judge pictures.** It stands in for the sensor and the encoders, so picture quality, colour accuracy, real bitrates and file closing must be checked on a camera.

## Wi-Fi region

- 🟡 **Not yet tested on a camera.** Choose only a number that is allowed where you are. See [Wi-Fi region](features/wifi-region.md).

## Card speed

The new formats write much more data than Nikon's own. A card that is too slow can end a recording early, and the end of the sound can be missing.

| Format | Average in the owner's clips | Limit in the rate table | Card to use |
| --- | ---: | ---: | --- |
| H.265 `3840×2560` | 13–24 MB/s | 33 MB/s | V60 |
| H.265 `4800×3200` | 25–40 MB/s | 50 MB/s | V60 |
| H.265 `5376×3024` | 33–42 MB/s | 50 MB/s | V60 |
| ProRes 422 Proxy `4800×3200` | 44 MB/s | – | V60 |
| ProRes 422 LT `3840×2560` | 64 MB/s | – | V90 |
| ProRes 422 LT `3840×2160` 50p | 89 MB/s | – | Fast V90 |
| ProRes 422 LT `4800×3200` | 98–99 MB/s | – | Fast V90 |
| ProRes 422 LT `5376×3024` | 84–104 MB/s | – | Fast V90 |
| ProRes 422 HQ `3840×2160` 30p | 114 MB/s | – | Fast V90 |
| ProRes 422 HQ `3840×2560` 30p | 136 MB/s | – | Fast V90 |
| ProRes RAW Standard 3:2 | 62–77 MB/s | 221 MB/s | Fast V90 |
| ProRes RAW HQ 3:2 | not measured | **331** MB/s | ⚠️ Can be too fast for any SD card |
| N-RAW 4K 3:2 | 62 MB/s | – | V90 |
| N-RAW 6K 16:9 | 116 MB/s | 237 MB/s | Fast V90 |
| N-RAW 6K 3:2 | 115–230 MB/s | 229 MB/s | ⚠️ Only the fastest V90 cards |

- **Use the SD slot.** It supports UHS-II, up to 312 MB/s on the connection. The microSD slot supports only UHS-I, up to 104 MB/s. Use it for H.265 at most.
- **V60 and V90** promise only 60 and 90 MB/s of steady writing. "Fast V90" means a card whose maker or a test shows steady writing well above the number in the table. The large number printed on a card is usually the **reading** speed.
- **ProRes RAW HQ** can ask for up to 331 MB/s. That is more than the SD connection can carry. Choose **Standard**.
- For **6K N-RAW**, choose **Normal** or **Basic** if a recording stops early. High 16:9 at 30p can ask for 237 MB/s.
- For **H.265**, a lower **Video bitrate (H.265)** helps. For **ProRes 422**, choose LT or Proxy.
- ProRes 422 HQ at `5376×3024` and `4800×3200` was not measured. From the LT clips, expect roughly 210 to 225 MB/s at 30p.
- 100 MB/s fills about 6 GB per minute. 230 MB/s fills about 14 GB per minute.
- Format the card first, in the camera or with another tool as exFAT, and make a test recording as long as you need before you rely on a format.

The averages come from short clips, 29 seconds at most, on the owner's Zf. RAW rates change with the picture, and the quality level of the N-RAW clips was not noted. Long recordings were not tested.

## Video

- 🟡 **Not yet recorded on a camera:** ProRes 422 HQ and 422 at 5376×3024 and 4800×3200, Proxy at 5376×3024, H.265 8-bit at 4800×3200, H.265 8-bit at 5376×3024 at 25p and 24p, and 4800×3200 at 25p and 24p. See [5.4K video and 4800×3200 open gate](features/video-5k4.md).
- ⚠️ **Not yet checked with 5.4K and 4800×3200:** settings after power-off and after Reset all settings, HDMI output, live view zoom, transfer over USB and Wi-Fi, recall shooting functions, recording to a backup card, and the zoom and info pages in playback.
- ⚠️ **Trim video and Save current frame** work only for 8-bit H.265 and H.264 clips, as on Nikon's ZR and Z8. They are greyed for open gate clips and RAW clips with an MP4 proxy, and for now for 5.4K clips. Save consecutive frames works for open gate and 5.4K clips at the clip's own size (🟡).
- ⚠️ **Open gate in H.265 and ProRes 422, and 5.4K, are FX only.** Electronic VR and the image area are greyed on those rows. With a DX lens and Auto DX crop on, the camera records Nikon's DX 4K instead. 🟡
- ⚠️ **Open gate and 5.4K are 30p, 25p and 24p only.** There is no 50p or 60p at these sizes and no H.264 version. DX 3:2 at 60p does not fit the sensor readout.
- ⚠️ **R3D NE is not included.** N-RAW records standard `.NEV` files.
- ⚠️ **N-RAW 6K 3:2 at High quality is limited to 2.5 bits per pixel** instead of 3.0, to fit Nikon's frame buffer.
- 🟡 **ProRes and N-RAW after a recording fault.** They no longer stay blocked until restart. This is checked in simulation only. Pulling the card during a ProRes recording has not been tried on a camera.
- ⚠️ **Anamorphic desqueeze.** Tap focus, the focus box and the zoom frame follow the desqueeze on the rear screen only (🟡). HDMI output and in-camera playback are not desqueezed. Clips recorded before v0.4.0 may still show artifacts in camera playback. Check how your editor reads the H.265 aspect tag.

## Log

- ⚠️ **Log types are chosen per video file type**, on its tone mode page. There is no single Log row.
- ⚠️ **High ISO NR in Log** is available in H.265 10-bit and ProRes 422 only.
- ⚠️ **N-RAW and ProRes RAW clips have no S-Log3 colour tag.** The Picture Control name in the file, `S-LOG3` or `RWGLOG3G10`, shows which Log you chose. Set the input profile in your editor yourself.
- 🟡 **The colours were not measured.** No colour chart was filmed, and it is not known how editors read the tags of Log3G10. Very bright highlights and the brightness of View assist for Log3G10 are not checked either. The technical details are on the [Log page](features/log.md).

## Stills

- ⚠️ **C15 and C30 offer only FX and DX.** The i menu and Fn bar grey out the other image areas (🟡). A greyed box may still be selectable by touch or OK, and the camera then records FX.
- ⚠️ **C15 and C30 cannot save Lossless RAW.** They save High Efficiency★ and keep your Lossless setting.
- ⚠️ **A DX burst RAW is the full 6064×4040 frame with a DX crop tag.** The file itself cannot be cut to DX.
- ⚠️ **Burst RAW lacks some of Nikon's lens data.** The NEF-only ShotInfo content with distortion and vignette values is missing in burst files. Burst JPEG files have no Flexible Color data. The Flexible Color data in burst RAW is tested on the owner's Zf (🟢).
- ⚠️ **H+ has a speed limit at 14-bit.** Only 12-bit RAW can reach 14 to 17 fps. At 14-bit the camera cannot go much faster than about 11 fps.
- ⚠️ **In-camera NEF processing of a cropped RAW gives the full frame.** This is a limit of Retain full RAW in crop.
- ⚠️ **Editors differ in how they read the crop of a full-size RAW.** Lightroom, NX Studio, LibRaw and darktable have not all been checked.
- ⚠️ **Pixel Shift merge needs an exFAT card.** A FAT32 card stops the merge before it starts, and your files stay as they were. Merging and the keep-awake rule are not yet tested on a camera (🟡).
- 🟡 **Sub-second intervals** are checked in simulation only. The real shot rate under load is not tested.

## Display, sound and settings

- ⚠️ **Battery percentage** shows bare digits with no `%` sign. Its switch inside Battery info cannot be added to My Menu alone.
- ⚠️ **Custom shutter sound** must be `SHUTTER.WAV` in the card's top folder: 48 kHz, 16-bit, stereo, at most about 0.34 seconds, with a plain 44-byte header. Sound from the real speaker is not verified (🟡).
- ⚠️ **Settings are saved at a normal power-off.** Sudden power loss can discard recent changes. Nikon's save and load menu settings does not include them. Reset all settings does reset them.
- ⚠️ **Older card modules that duplicate built-in features must be removed from the card.** See [Old card modules to delete](install-and-flash.md#old-card-modules-to-delete).
- ⚠️ **The optimized subject-detection models have no on/off switch.** To get Nikon's models back, install a build without them or Nikon's own file.
- 🟡 **[Cloud slots 1–9](features/cloud-slots.md)** are checked in simulation only. Saving on a real camera and working together with the Wi-Fi sync of Nikon Imaging Cloud are not tested.
- 🟡 **[Delete button](features/delete-button.md)** is checked in simulation only. Not tested: the real button, lenses with a control ring, and deleting in playback.
