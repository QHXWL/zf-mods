<p align="right"><b>English</b> | <a href="topscreen.zh-CN.md">简体中文</a></p>

# Top display: battery, burst speed and shots left

> [!NOTE]
> This is a **separate standalone Fenestra card module** (`FENESTRA/zf-topscreen.wlm`), **not** included in the integrated `merge.py` firmware build. It is built separately from its source in [`modules/zf-topscreen/`](../../modules/zf-topscreen/) with WonderLantern/Fenestra (`v0.1.0-2-g67ca45f`, target `zf-c301`) and copied to `FENESTRA/zf-topscreen.wlm` on the memory card.

Status: 📦 Separate Fenestra card module (not in the integrated firmware build). Battery mode has been seen on a real Zf; whether it works alongside the v0.4.0 integrated firmware on a real body has not been tested yet.

## What it does

The Zf's small two-digit top display normally shows the aperture. This module lets you choose what those two digits show instead:

| Top display choice | What the top display shows | Examples |
| --- | --- | --- |
| **Battery %** (default) | Battery level | `84`; `FL` means 100% |
| **Burst speed** | Frames per second for the current release mode and settings; the self-timer delay flashes instead | `7.8`, `14`, `15`, `30` |
| **Shots left (K)** | Shots left on the card, in thousands; the buffer while the shutter button is half-pressed | `1.2`, `12`; `43` |
| **RAW depth (12/14)** | Effective RAW bit depth for H/H+ shooting, when the camera reports it | `12`, `14`, `--` |
| **Aperture (stock)** | The camera's own aperture readout, unchanged | `5.6` |

<img src="../images/zf-top-display-84.webp" width="420" alt="Nikon Zf top display showing 84, the battery level, with zf-topscreen">

<sub>A real Zf top display showing `84` — battery at 84% — with this module.</sub>

Only those two digits and the decimal point change. Nothing is added to the rear screen, the viewfinder or HDMI output. It works in the modes where the camera updates the top display: photo and movie, every exposure mode, menus open or closed. When Fenestra stops the module, the aperture readout comes back.

## How you use it

Copy `zf-topscreen.wlm` to `FENESTRA/` on the memory card. On a Mac, copy without extended attributes and remove any AppleDouble files, because Fenestra can mistake a `._*` file for a module:

```sh
COPYFILE_DISABLE=1 cp -X zf-topscreen.wlm "/Volumes/<card>/FENESTRA/"
find "/Volumes/<card>/FENESTRA" -name '._*' -delete
```

Then open **Setup → Fenestra → Top screen → Top display** and choose what the top display shows. A change takes effect within about half a second. The **Status** row on the same page shows the value currently on display.

Your choice is saved in `FENESTRA/zfts.sel` and remembered after power-off. To disable the module, remove the `.wlm` file from the card, rename it to `zf-topscreen.wlm.disabled`, or use Fenestra's module manager.

It can work alongside the integrated firmware because v0.4.0 includes the Fenestra `link81` runtime. That combination has not been tested on a real body yet, so treat it as unproven on your camera.

## Design notes

The module only reads values the camera already knows — battery level, release and shutter settings, shots-left and buffer counts — and turns them into two characters plus the decimal point. It does not change any camera setting.

- **Battery %**: 100% shows `FL`, 10–99% shows two digits, below 10% shows a blank and a digit, and no reading yet shows `--`.
- **Burst speed**: follows the rates in Nikon's manual for the current release mode, shutter type and file type — single frame shows `--`, CL shows your CL speed, and rates below 10 fps use the decimal point (`7.8`). Where the firmware reports a different live frame interval or RAW depth (for example 12-bit H/H+), the display follows that. With the self-timer selected, the display flashes the delay instead of a rate. These are maximum rates; the real rate can be lower at slow shutter speeds or when the buffer fills.
- **Shots left (K)**: the same count as the rear screen's counter, rounded down to thousands (`1,234` shows `1.2`, `12,345` shows `12`, and a full card flashes `0.0`). While the shutter button is half-pressed, it shows the buffer count instead, one digit per shot.
- **RAW depth (12/14)**: shows `12` or `14` when the camera reports an effective depth, and `--` when it does not.

If a value the module expects is missing or does not make sense, it falls back to `--` or the stock readout rather than guessing a number. Before changing anything, it checks that the camera firmware is the one it was built for; if the check fails, the Status row says the stock display is kept and the camera is left untouched.

## Tested so far

- **On a real Zf** (with Fenestra): battery mode, including the photo above. An earlier build showed the decimal point dark on a real camera (`7.0` read as `70`); that was fixed, and the point now lights correctly.
- **In the emulator**: battery, burst speed, shots left and buffer values, the decimal point, the remembered choice across power-off, and the return to the stock aperture when the module stops.
- **Host tests** (no camera needed): every burst-speed table row, the shots-left and buffer formats, and the fallback behaviour for missing or unrecognised values. The current source revision has passed these host tests and a clean build; it has not been re-run on a camera.

## Still unknown

- Whether it works alongside the v0.4.0 integrated firmware on a real body. The integrated build includes the Fenestra runtime the module needs, but the combination has not been tested on hardware.
- How the burst-speed display behaves together with the integrated build's faster H+ choices on a real body.
- Long-term behaviour over many power cycles and module restarts on a real camera; most of that evidence comes from the emulator and host tests.

See [Known limits](../known-limits.md) and [How the patch behaves](../how-it-works.md).
