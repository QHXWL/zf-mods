<p align="right"><b>English</b> | <a href="anamorphic.zh-CN.md">简体中文</a></p>

# Anamorphic desqueeze

**Video recording menu → Anamorphic desqueeze** now shows the selected ratio on the main menu, beside the setting name. You can check lens squeeze and video quality without opening either picker.

1. Switch to video and stop recording.
2. Match the setting to the squeeze factor marked on your lens. Choose **Off**, **1.25x**, **1.30x**, **1.33x**, **1.50x**, **1.60x**, **1.80x** or **2.00x**. The 1.33x setting uses exactly 133/100.
3. Press **OK** and check the value on the Video recording menu. Return to **Off** for a spherical lens. Recheck this setting if you used an earlier seven-choice build.

## Preview and editing

The LCD and EVF preview adjusts the image height to restore proportions in 16:9 and [3:2 Open Gate](<opengate-dx.md>). The recorded pixel dimensions stay the same. For example, a 3:2 frame with a 1.60x lens displays at 2.40:1 after correction.

The same control sets the video track display width, ProRes pixel spacing and H.265 sample aspect ratio where applicable. Check a short clip in your editor before applying a manual stretch. If the editor already displays the correct proportions, applying the factor again will make the image too wide.

**Limits**

- Focus points, touch targets and the navigation overlay retain their original coordinates and may appear offset.
- HDMI and in-camera playback desqueeze are unverified. Check [N-RAW](<nraw.md>) originals and proxies separately because they have no dedicated anamorphic tags in this build.
- Host tests covered all eight choices alongside all four N-RAW grades. Actual screen alignment, settings after a power cycle and editor behavior still need camera tests. Keep any separate card-based desqueeze module disabled.
