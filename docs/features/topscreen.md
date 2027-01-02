<p align="right"><b>English</b> | <a href="topscreen.zh-CN.md">简体中文</a></p>

# Top display: battery, burst speed and shots left

**Setup menu → WonderLantern → zf-topscreen → Top display**. **WonderLantern** is directly below **Fenestra**. Only the loaded card module adds the **Top screen** page. **Top display** sits above **Status** and defaults to **Battery %**.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> [!NOTE]
> This is a **separate standalone Fenestra card module** (`FENESTRA/zf-topscreen.wlm`), **not** included in the integrated `merge.py` firmware build. It is built separately from its source in [`modules/zf-topscreen/`](../../modules/zf-topscreen/) with WonderLantern/Fenestra (`v0.1.0-2-g67ca45f`, target `zf-c301`) and copied to `FENESTRA/zf-topscreen.wlm` on the memory card.

> **Status** &nbsp;📦 Separate Fenestra card module (not in the integrated firmware build). Battery mode is tested on the owner's Zf; whether it works alongside the integrated firmware on a real body has not been tested yet.

**[Download zf-topscreen.wlm](https://github.com/QHXWL/zf-topscreen/releases)** (v0.5.2, 17,444 bytes, SHA-256 `a17ca3bc0ab6ca934196695de800ff60176712ea0a80ed8cff62f18136a38362`). This download is older than the source code in this project and does not have the RAW depth display yet. If you change **C15/C30 speeds** in the camera, it can show a wrong burst speed in C15 and C30.

## What it does

The Zf's small two-digit top display normally shows the aperture. This module lets you choose what those two digits show instead:

| Top display choice | What the top display shows | Examples |
| --- | --- | --- |
| **Aperture (stock)** | The camera's own aperture readout, unchanged | `5.6` |
| **Battery %** (default) | Battery level | `84`; `FL` means 100% |
| **Burst speed** | Frames per second for the current release mode and settings; the self-timer delay flashes instead | `7.8`, `14`, `15`, `30` |
| **Shots left (K)** | Shots left on the card, in thousands; the buffer while the shutter button is half-pressed | `1.2`, `12`; `43` |
| **RAW depth (12/14)** | Bit depth of the next RAW file. Always `--` in C15 and C30. Not in the released file yet | `12`, `14`, `--` |

<p align="center"><img src="../images/zf-top-display-84.webp" width="420" alt="Nikon Zf top display showing 84, the battery level, with zf-topscreen"></p>

<p align="center"><sub>The top display of the owner's Zf showing `84` — battery at 84% — with this module.</sub></p>

Only those two digits and the decimal point change. Nothing is added to the rear screen, the viewfinder or HDMI output. It works in the modes where the camera updates the top display: photo and movie, every exposure mode, menus open or closed. When Fenestra stops the module, the aperture readout comes back.

## How you use it

Copy `zf-topscreen.wlm` to `FENESTRA/` on the memory card. On a Mac, copy without extended attributes and remove any AppleDouble files, because Fenestra can mistake a `._*` file for a module:

```sh
COPYFILE_DISABLE=1 cp -X zf-topscreen.wlm "/Volumes/<card>/FENESTRA/"
find "/Volumes/<card>/FENESTRA" -name '._*' -delete
```

Once the module loads, open **Setup menu → WonderLantern → zf-topscreen**. On the **Top screen** page, select **Top display** and choose what to show. A change takes effect within about half a second. The **Status** row on the same page shows the value currently on display.

Your choice is saved in `FENESTRA/zfts.sel` and remembered after power-off. To disable the module, remove the `.wlm` file from the card, rename it to `zf-topscreen.wlm.disabled`, or use Fenestra's module manager.

It can work alongside the integrated firmware because it includes the Fenestra `link81` runtime. That combination has not been tested on a real body yet, so treat it as unproven on your camera. Load only one card module at a time. See [Card modules](../how-it-works.md#card-modules).

## Design notes

<details>
<summary><b>Show the technical details</b></summary>

The module only reads values the camera already knows — battery level, release and shutter settings, shots-left and buffer counts — and turns them into two characters plus the decimal point. It does not change any camera setting.

- **Battery %**: 100% shows `FL`, 10–99% shows two digits, below 10% shows a blank and a digit, and no reading yet shows `--`.
- **Burst speed**: follows the rates in Nikon's manual for the current release mode, shutter type and file type — single frame shows `--`, CL shows your CL speed, and rates below 10 fps use the decimal point (`7.8`). Where the firmware reports a different live frame interval or RAW depth (for example 12-bit H/H+), the display follows that. With the self-timer selected, the display flashes the delay instead of a rate. These are maximum rates; the real rate can be lower at slow shutter speeds or when the buffer fills.
- **Shots left (K)**: the same count as the rear screen's counter, rounded down to thousands (`1,234` shows `1.2`, `12,345` shows `12`). From 1 to 199 shots it shows `0.1`. A flashing `0.0` means that the card is full. While the shutter button is half-pressed, it shows the buffer count instead, one digit per shot.
- **RAW depth (12/14)** (not in the released file yet): shows `12` or `14` for the next RAW picture. At the 14 to 17 fps speeds of H+ it shows `12`, the read-out, although the file is saved as 14-bit from v0.5.7 on. It shows `--` when no RAW is recorded, and always in C15 and C30.

If a value the module expects is missing or does not make sense, it falls back to `--` or the stock readout rather than guessing a number. Before changing anything, it checks that the camera firmware is the one it was built for; if the check fails, the Status row says the stock display is kept and the camera is left untouched.

</details>

## Tested so far

- **On the owner's Zf** (with Fenestra): battery mode, including the photo above. An earlier build showed the decimal point dark on that camera (`7.0` read as `70`); that was fixed, and the point now lights correctly.
- **In the emulator**: battery, burst speed, shots left and buffer values, the decimal point, the remembered choice across power-off, and the return to the stock aperture when the module stops.
- **Host tests** (no camera needed): every burst-speed table row, the shots-left and buffer formats, and the fallback behaviour for missing or unrecognised values. The current source revision has passed these host tests and a clean build; it has not been re-run on a camera.

## Still unknown

- Whether it works alongside the integrated firmware on a real body. The integrated build includes the Fenestra runtime the module needs, but the combination has not been tested on hardware.
- How the burst-speed display behaves together with the integrated build's faster H+ choices on a real body.
- Long-term behaviour over many power cycles and module restarts on a real camera; most of that evidence comes from the emulator and host tests.

See [Known limits](../known-limits.md) and [How the patch behaves](../how-it-works.md).

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
