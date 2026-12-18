<p align="right"><b>English</b> | <a href="recall-shooting.zh-CN.md">简体中文</a></p>

# Recall shooting functions

Status: 🟡 Built and checked in simulation. Not yet tested on a camera.

## What it does

The Zf firmware contains a button function called **Recall shooting functions**, but the stock Zf does not offer it. This project turns it on, fits it to the Zf and gives it menu text from Nikon's own Z8 firmware, in all 29 languages.

You can assign it to the Fn button, to AE-L/AF-L and to the record button, in a normal and a hold version. When you press the button, the camera switches to a set of shooting settings that you saved on its settings page: the release mode, the shutter speed, the ISO and more.

The release mode choices are Single, CL, CH, H+, C15 and C30. C15 and C30 follow your active speed pair from [C15 and C30 bursts](burst.md), and H+ uses the speed you set in [Continuous H+ speed](hplus-fps.md).

## How you use it

1. Open **Custom Settings f2, Custom controls**, and pick a button.
2. Choose **Recall shooting functions** (or the hold entry).
3. Open its settings page and choose the values to recall.

The bar above the rows on that page now reads **Recall shooting functions**, or the same with (hold). Before v0.4.0 it read **Disable**. Recall also works with manual lenses.

## Design notes

Before v0.4.0, the saved release mode had no effect when you recalled it. It is now saved as the plain row number, and saves from v0.3.x are still read correctly.

During [Pixel Shift](pixelshift.md), Nikon's recall works as in stock, and this project's own photo features stay off.

## Tested so far

- Simulation: saving and reading the release mode rows, the recall of H+ and the page title.

## Still unknown

- Everything on a camera: the added shutter speeds, ISO values and release modes, recall with a manual lens, with a Z lens and with an FTZ adapter, and how the new bar text fits in English and in other languages.
- Recall of C15 or C30 with RAW selected was not followed all the way through.

See also [known limits](../known-limits.md).
