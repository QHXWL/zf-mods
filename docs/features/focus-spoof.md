# Archive · Photo live view at 60 Hz while idle

[Feature index](<../../README.md>) · [简体中文](<focus-spoof.zh-CN.md>)

**Excluded from the one-command firmware build.** The optional Fenestra card module `zf-focus-spoof` experimented with keeping photo live view near 60 Hz during the first idle stage. Its aim was to reduce the delay when resuming active framing. Higher idle refresh can increase power consumption.

The current build leaves Nikon’s idle refresh and standby behavior in place. It adds no **Focus Spoof** switch. The older experiment addressed the display refresh rate. For still capture rates, see [H+ fps](<hplus-fps.md>) and [C15/C30 speeds](<burst.md>).

Compatibility of the archived module with this build has not been verified.
