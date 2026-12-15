<p align="right"><b>English</b> | <a href="log.zh-CN.md">简体中文</a></p>

# Log curves and High ISO NR

The firmware adds **S-Log3** and **Log3G10** alongside Nikon’s **N-Log**. Each supported file type has its own curve selection. For example, you can use N-Log for H.265 10-bit and S-Log3 for ProRes 422.

## Choose a curve

1. In **Video recording menu → Video file type**, highlight a supported format and open its **Tone mode** options.
2. Select **N-Log**, **S-Log3** or **Log3G10** and confirm with **OK**. Repeat for any other format you use. The original SDR and HLG choices remain available where the camera offers them.
3. Check the active profile beside **Video file type** or on the live view display. In Log, the disabled Picture Control tile in the video *i* menu also shows the profile. Change the curve through **Tone mode**.

| File type | Log choices | High ISO NR in Log |
|---|---|---|
| H.265 10-bit | All three | Available |
| [ProRes 422](<prores.md>) | All three | Available |
| [ProRes RAW](<prores-raw.md>) | All three | Disabled |
| [N-RAW](<nraw.md>) | All three | Disabled |

H.264 and H.265 8-bit retain their original tone options.

## Noise reduction and editing

With H.265 10-bit or ProRes 422 selected, open **Video recording menu → High ISO NR** and choose **High**, **Normal**, **Low** or **Off**. Compare short clips of the same scene at the same ISO to judge the trade-off between noise and fine detail.

The selected profile affects preview processing, View assist and clip metadata. For 12-bit RAW, the curve name is stored alongside Nikon’s native Log tone and gamut information. Check the input profile in your editor before applying a transform. Color rendering, automatic profile recognition and the effect of noise reduction on recorded footage still need camera tests.
