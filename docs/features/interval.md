# Interval shooting below one second

[Feature index](<../../README.md>) · [简体中文](<interval.zh-CN.md>)

**Photo shooting menu → Interval timer shooting → Interval** adds **0.1 to 0.9 seconds** in tenths. Use the existing seconds field. No separate subsecond mode needs to be enabled.

1. Set hours and minutes to zero.
2. Highlight seconds and step down from one second. The choices continue through 0.9, 0.8 and so on down to 0.1 seconds. Zero is invalid.
3. Press **OK**, check the interval summary, choose the interval count and shots per interval, then start the sequence.

To request one exposure every half second, choose **0.5 s** and **one shot per interval**. At one second and above the editor retains whole-second steps. This change applies to interval timer photos. Time-lapse video, Pixel Shift and [pre-release capture](<burst.md>) keep their own timing controls.

A short interval sets a target start time. At 0.1 s the camera has only 100 ms for each cycle. Exposure, focus, buffering and card writes can delay the next shot. Try a short sequence and compare the number of exposures with the elapsed time. Sustained timing on camera has not been measured.
