<p align="right"><b>English</b> | <a href="overheat.zh-CN.md">简体中文</a></p>

# Overheat control: uniform 80 °C thermal limit

> [!NOTE]
> This is a **separate standalone Fenestra card module** (`FENESTRA/zf-overheat.wlm`), **not** included in the integrated `merge.py` firmware build. It is built separately from its source in [`modules/zf-overheat/`](../../modules/zf-overheat/) with WonderLantern/Fenestra (`v0.1.0-2-g67ca45f`, target `zf-c301`) and copied to `FENESTRA/zf-overheat.wlm` on the memory card.

Status: 📦 Separate Fenestra card module (not in the integrated firmware build). The threshold logic has passed host tests; it has not been run on a real body yet.

> [!WARNING]
> **This module lets the camera run hotter before it stops you.** Raising the thermal limits can give longer recordings, but heat can damage the sensor, the body and the battery, shorten the camera's life, and in the worst case leave you with a camera that no longer works. Nikon's stock limits exist for a reason. Only use this if you understand and accept that risk, watch the camera while it records, and stop and let it cool down when it gets hot. The battery's own thermal protection is **not** raised by this module and stays at its stock limit.

## What it does

On a long recording, the Zf stops when its temperature limits are reached. Different parts of the camera have different limits, and Nikon also has an **Auto temperature cutout** setting in the Setup menu that changes which limits apply.

This module raises the camera's thermal limits to a uniform **80 °C**. You choose how it behaves:

| Mode | What happens |
| --- | --- |
| **Off (Stock)** | Nikon stock limits, unchanged |
| **High: 80C Limit** | 80 °C limit applies only while Nikon's own **Auto temperature cutout** is set to High; with that setting on Standard, stock limits are restored |
| **All: 80C Limit** | 80 °C limit applies regardless of Nikon's **Auto temperature cutout** setting |

If no saved choice is found, the module starts in **High: 80C Limit**. Check the setting after installing it.

## How you use it

Copy `zf-overheat.wlm` to `FENESTRA/` on the memory card. On a Mac, copy without extended attributes and remove any AppleDouble files, because Fenestra can mistake a `._*` file for a module:

```sh
COPYFILE_DISABLE=1 cp -X zf-overheat.wlm "/Volumes/<card>/FENESTRA/"
find "/Volumes/<card>/FENESTRA" -name '._*' -delete
```

Then open **Setup → Fenestra → Overheat 80C → Mode** and choose a mode as described above. The **Status** and **Guard** rows on the same page show the temperatures the module is reading. Your choice is saved in `FENESTRA/zfoh.sel` and remembered across power-off.

Set **Mode** to **Off (Stock)** to go back to Nikon's limits. Removing the module also restores the stock limits.

## Design notes

The module waits until the camera's temperature service has loaded its factory values, saves a copy of them, and only then applies the 80 °C values in memory. It changes the temperature threshold values only — it does not modify the camera's firmware code, and it never touches the battery's own thermal protection, which keeps its stock limit.

Turning the mode off, or stopping the module, writes the saved factory values back. Before changing anything, the module checks that the camera firmware is the one it was built for; if the check fails, the stock limits stay in place.

## Tested so far

- **Host tests** (no camera needed): the mode logic, the saved-choice file, saving and restoring the factory values, and the checks that keep the stock limits when the firmware does not match.
- **Not yet on a camera**: no run on a real Zf is claimed for this module, and it has not been tested alongside the v0.4.0 integrated firmware on a real body. There is therefore no real-world evidence yet about how much longer recordings run, or how hot the camera actually gets.

## Still unknown

- Whether it works alongside the v0.4.0 integrated firmware on a real body. The integrated build includes the Fenestra runtime the module needs, but the combination has not been tested on hardware.
- How hot the camera really gets at the 80 °C limit during long recordings, and whether any part of the camera is damaged or degraded by sustained use at these temperatures.
- How the raised limits interact with the camera's own temperature warnings and shutdown behaviour over a full recording session.

See [Known limits](../known-limits.md) and [How the patch behaves](../how-it-works.md).

Take Nikon's heat warnings seriously with or without this module: stop recording and let the camera cool down before resuming.
