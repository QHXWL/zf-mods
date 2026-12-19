<p align="right"><b>English</b> | <a href="known-limits.zh-CN.md">简体中文</a></p>

# Known limits

These are the known limits for v0.5.0. Each [feature page](features/) also lists what is tested and what is still unknown.

🟢 confirmed on a camera · 🟡 built and checked in simulation, camera test pending · ⚠️ known limit

## Camera testing

- ⚠️ **Only the author's own Zf has run this firmware.** Most new features are not yet tested on a camera. The [README](../README.md#features) says which are.
- ⚠️ **Going back to stock through the update menu has not been tested** on a camera.
- ⚠️ **The emulator cannot judge pictures.** It stands in for the sensor and the encoders, so picture quality, colour accuracy, real bitrates and file closing must be checked on a camera.

## Video

- 🟡 **Not yet recorded on a camera:** ProRes 422 HQ, 422 and Proxy at 5376×3024 and 4800×3200, H.265 8-bit at 4800×3200, H.265 8-bit at 5376×3024 at 25p and 24p, and 4800×3200 at 25p and 24p. See [5.4K video and 4800×3200 open gate](features/video-5k4.md).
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
- ⚠️ **N-RAW clips carry no S-Log3 colour tag.** The tag in ProRes RAW is not yet checked on a camera.
- ⚠️ **Colour accuracy and editor handling of the Log tags are not yet measured.**

## Stills

- ⚠️ **C15 and C30 offer only FX and DX.** The i menu and Fn bar grey out the other image areas (🟡). A greyed box may still be selectable by touch or OK, and the camera then records FX.
- ⚠️ **C15 and C30 cannot save Lossless RAW.** They save High Efficiency★ and keep your Lossless setting.
- ⚠️ **A DX burst RAW is the full 6064×4040 frame with a DX crop tag.** The file itself cannot be cut to DX.
- ⚠️ **Burst RAW lacks some of Nikon's lens data.** The NEF-only ShotInfo content with distortion and vignette values is missing in burst files. Burst JPEG files have no Flexible Color data. The Flexible Color data in burst RAW is confirmed on a camera (🟢).
- ⚠️ **H+ has a speed limit at 14-bit.** Only 12-bit RAW can reach 14 to 17 fps. At 14-bit the camera cannot go much faster than about 11 fps.
- ⚠️ **In-camera NEF processing of a cropped RAW gives the full frame.** This is a limit of Retain full RAW in crop.
- ⚠️ **Editors differ in how they read the crop of a full-size RAW.** Lightroom, NX Studio, LibRaw and darktable have not all been checked.
- ⚠️ **Pixel Shift merge needs an exFAT card.** A FAT32 card stops the merge before it starts, and your files stay as they were. Merging and the keep-awake rule are not yet tested on a camera (🟡).
- 🟡 **Sub-second intervals** are checked in simulation only. The real shot rate under load is not tested.

## Display, sound and settings

- ⚠️ **Battery percentage** shows bare digits with no `%` sign. Its switch inside Battery info cannot be added to My Menu alone.
- ⚠️ **Custom shutter sound** must be `SHUTTER.WAV` in the card's top folder: 48 kHz, 16-bit, stereo, at most about 0.34 seconds, with a plain 44-byte header. Sound from the real speaker is not verified (🟡).
- ⚠️ **Settings are saved at a normal power-off.** Sudden power loss can discard recent changes. Nikon's save and load menu settings does not include them. Reset all settings does reset them.
- ⚠️ **Older card modules that duplicate built-in features must be removed from the card.** See [Card modules not to use with this firmware](../README.md#card-modules-not-to-use-with-this-firmware).
- ⚠️ **The optimized subject-detection models have no on/off switch.** To get Nikon's models back, install a build without them or Nikon's own file.
