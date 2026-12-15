<p align="right"><b>English</b> | <a href="focal-length.zh-CN.md">简体中文</a></p>

# Live focal length

Status: 🟡 Static checks only, including checks that the three small changes are in the build. Never tested on a real camera in v0.2.0.

## What it does

In **Photo Live View**, the camera shows the current focal length for CPU and Z-mount lenses. Turn a zoom lens and the reading changes as you zoom. With a prime it shows that lens's fixed focal length. If you have registered a non-CPU lens in Nikon's own menu, its registered focal length keeps showing as before.

The setting is **On** by default.

## How you use it

Turn it on or off under **Setup menu → Focal length display**. It sits just above **Battery info** and can be added to **My Menu**.

It applies to **Photo Live View** only. On genuine Power Zoom (PZ) lenses, Nikon's native power-zoom indicator always takes precedence.

For a manual lens that has not been registered, no focal length is made up. Register the lens in Nikon's **Non-CPU lens data** menu as usual if you want its focal length shown.

## Design notes

Only the focal-length display in Photo Live View is changed. It reads the focal length to a tenth of a millimetre, up to 9999.0 mm, and redraws the display when the value changes. Nikon's shared lens information and the power-zoom (W/T) timer are left unchanged.

Your choice is saved with your other settings when you turn the camera off normally. **Reset all settings** puts it back to **On**. Saving or loading menu settings (NCSET) does not include it.

## Tested so far

- Static verification passed.
- Checks confirmed that the three small changes for this display are present in the build and limited to that display.

## Still unknown

- How real zoom, prime, FTZ, Power Zoom and non-CPU lenses behave on a real Zf.
- How the reading renders in Photo Live View on the rear screen and in the viewfinder.
- Whether it stays out of Movie mode, and whether the choice is still there after a cold start on real hardware.

See [known limits](../known-limits.md) for the full v0.2.0 list.
