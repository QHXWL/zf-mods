<p align="right"><b>English</b> | <a href="focus-spoof.zh-CN.md">简体中文</a></p>

# Photo live view stays at 60 Hz while idle

> [!NOTE]
> This is a **separate standalone Fenestra card module** (`FENESTRA/zf-focus-spoof.wlm`), **not** included in the integrated `merge.py` firmware build. It is built separately from its source in [`modules/zf-focus-spoof/`](../../modules/zf-focus-spoof/) with WonderLantern/Fenestra (`v0.1.0-2-g67ca45f`, target `zf-c301`) and copied to `FENESTRA/zf-focus-spoof.wlm` on the memory card.

Status: 📦 Separate Fenestra card module (not in the integrated firmware build). The display logic has passed host tests; it has not been run on a real body yet.

## What it does

In photo live view, the Zf runs the screen at about 60 Hz while you are framing. Leave the camera hands-off for a while and it drops to about 30 Hz to save power, which makes the preview feel heavier and slower to respond when you pick the camera up again.

This module locks that first idle stage at 60 Hz. Framing resumes with the same smooth preview you had while actively shooting, instead of waiting for the slower idle rate to ramp back up.

Only that first idle stage in photo live view changes. Everything else stays stock: the deeper idle stage that eventually drops the preview further, the standby timer, movie live view, menus, playback and thermal protection.

Keeping the preview at 60 Hz while idle uses more power. Expect the battery to drain somewhat faster when you leave the camera sitting in live view.

## How you use it

Copy `zf-focus-spoof.wlm` to `FENESTRA/` on the memory card. On a Mac, copy without extended attributes and remove any AppleDouble files, because Fenestra can mistake a `._*` file for a module:

```sh
COPYFILE_DISABLE=1 cp -X zf-focus-spoof.wlm "/Volumes/<card>/FENESTRA/"
find "/Volumes/<card>/FENESTRA" -name '._*' -delete
```

Then open **Setup → Fenestra → Focus Spoof → Photo LV standby** and choose:

- **Off (30Hz Idle)** — stock behaviour (the default).
- **On (60Hz Idle)** — keep photo live view at 60 Hz during the first idle stage.

The same page also has read-only **Mounted lens** and **Status** rows showing what the camera currently reports. Your choice is saved in `FENESTRA/zffs.sel` and remembered across power-off. To disable the module, remove the `.wlm` file from the card, rename it to `zf-focus-spoof.wlm.disabled`, or use Fenestra's module manager.

## Design notes

The module makes a small, targeted change: in photo live view only, it keeps the camera on its normal framing refresh rate during the first hands-off stage, instead of dropping to the half rate. It does not touch the deeper power-saving stage, so a camera left idle for a long time still settles down as usual. Movie live view, menus and playback are untouched.

Before changing anything, the module checks that the camera firmware is the one it was built for. If the check fails, the setting stays stock and the menu says so.

## Tested so far

- **Host tests** (no camera needed): the menu choices, the saved-choice file, and the checks that keep the stock behaviour when the firmware does not match.
- **Not yet on a camera**: no run on a real Zf is claimed for this module, and it has not been tested alongside the v0.2.0 integrated firmware on a real body.

## Still unknown

- How it feels and behaves on a real Zf: how much smoother the transition back to framing is, and how much extra battery the 60 Hz idle lock uses in real shooting.
- Whether it works alongside the v0.2.0 integrated firmware on a real body. The integrated build includes the Fenestra runtime the module needs, but the combination has not been tested on hardware.
- Any interaction with the camera's own power-saving settings over long idle periods.

See [Known limits](../known-limits.md) and [How the patch behaves](../how-it-works.md).
