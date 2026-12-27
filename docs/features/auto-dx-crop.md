<p align="right"><b>English</b> | <a href="auto-dx-crop.zh-CN.md">简体中文</a></p>

# Auto DX crop

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Built and checked in simulation. Not yet tested on a camera.

## What it does

When you mount a DX lens, Nikon's own behaviour is to switch to the DX image area. This project adds one setting, **Auto DX crop**, that lets you turn that off.

- **Off (the default in this project):** a DX lens keeps the full frame, in photo and in video. The corners are dark, because a DX lens does not cover the full frame. This holds after a power cycle and after you change lenses.
- **On:** Nikon's normal behaviour. A DX lens selects DX.

**After installing, the setting is Off.** To get Nikon's behaviour back, switch it on once.

**Reset photo shooting menu** and **Reset all settings** put it back to Off. **Reset video recording menu** leaves it alone.

With a DX lens and Auto DX crop on, the 3:2 and 5.4K rows of H.265 and ProRes 422 are grey. If you chose one of them before, the camera records Nikon's own DX 4K. A RAW FX 3:2 row records DX 3:2. See [3:2 open gate](opengate-dx.md).

## How you use it

Open **Photo shooting menu → Image area** or **Video recording menu → Image area**, and switch **Auto DX crop**. Both menus show the same setting. The change takes effect at once, through Nikon's normal lens-change handling, and it does not overwrite your saved image area. The OK, Right and Center buttons all switch it.

You can add Auto DX crop to **My Menu**. Photo and video share this setting, so adding it from either menu gives one entry. This is new in v0.5.7 and checked in simulation, not yet on a camera.

## Design notes

Before v0.4.0 the project had two separate Auto DX settings, one for photo and one for video, and the default was On. They are now one setting, so the two menus can never disagree.

The setting is stored with your other settings when you switch the camera off in the usual way. It is not included in Nikon's save and load menu settings.

## Tested so far

- Simulation: the shared setting, the default after a reset, the redraw when you switch it and the lens-swap handling.

## Still unknown

- How a DX lens behaves on a camera with the setting Off, in photo and in video, including dark corners after a lens swap in live view.
- The DX lens fallback in open gate on a camera.

See also [Image areas](crop.md) and [known limits](../known-limits.md).

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
