<p align="right"><b>English</b> | <a href="recall-shooting.zh-CN.md">简体中文</a></p>

# Recall shooting functions

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

**Custom Settings Menu → f Controls → f2 Custom controls (shooting) → Fn, AE-L/AF-L, Record or Delete button → Recall shooting functions / Recall shooting functions (hold)**

These two photo assignments appear at the end of each button’s function list, in that order. Choose one to assign it. [Menu positions](../menu-positions.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Built and checked in simulation. Not yet tested on a camera.

## What it does

The Zf firmware contains a button function called **Recall shooting functions**, but the stock Zf does not offer it. This project turns it on, fits it to the Zf and gives it menu text from Nikon's own Z8 firmware, in all 29 languages.

You can recall saved settings such as release mode, shutter speed and ISO. The two options differ in how long the settings stay active.

- **Recall shooting functions** applies the saved settings while you press the button. Release it to restore the previous settings.
- **Recall shooting functions (hold)** applies the saved settings after one press. Press again or let the standby timer expire to restore the previous settings.

The release mode choices are Single, CL, H, H+, C15 and C30. Only CL opens a speed list. C15 and C30 follow your active speed pair from [C15 and C30 bursts](burst.md), and H+ uses the speed you set in [Continuous H+ speed](hplus-fps.md). The camera reads those speeds from the current menus each time you recall the settings. The AF subject list on the settings page has seven choices, with **Birds** and **Airplanes** added. The page also has **Save current settings**. The recall settings are included in **Save/load menu settings**.

## How you use it

1. Open **f2** and select a button. The [Delete button](delete-button.md) is the last control and defaults to **Zoom on/off**.
2. Choose **Recall shooting functions** or **Recall shooting functions (hold)**.
3. Open its settings page and choose the values to recall. The default shutter speed on this page is **1/8000 s**.

The bar above the rows on that page now reads **Recall shooting functions**, or the same with (hold). Before v0.4.0 it read **Disable**. Recall also works with manual lenses.

## Design notes

Before v0.4.0, the saved release mode had no effect when you recalled it. It is now saved as the plain row number, and saves from v0.3.x are still read correctly.

During [Pixel Shift](pixelshift.md), Nikon's recall works as in stock, and this project's own photo features stay off.

## Tested so far

- Simulation: saving and reading the release mode rows, the recall of H+ and the page title.

## Still unknown

- Everything on a camera: the added shutter speeds, ISO values and release modes, recall with a manual lens, with a Z lens and with an FTZ adapter, and how the new bar text fits in English and in other languages.
- Recall of C15 or C30 with RAW selected was not followed all the way through.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
