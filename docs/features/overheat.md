<p align="right"><b>English</b> | <a href="overheat.zh-CN.md">简体中文</a></p>

# Overheat control: 80 °C heat limits

**Setup menu → WonderLantern → zf-overheat → Mode**. **WonderLantern** is directly below **Fenestra**. Only the loaded card module adds the **Overheat 80C** page. **Mode** is above **Status** and **Guard**. With no saved choice, it starts at **High: 80C Limit**. Read the heat warning below before use.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> [!NOTE]
> This is a **separate standalone Fenestra card module** (`FENESTRA/zf-overheat.wlm`), **not** included in the integrated `merge.py` firmware build. It is built separately from its source in [`modules/zf-overheat/`](../../modules/zf-overheat/) with WonderLantern/Fenestra (`v0.1.0-2-g67ca45f`, target `zf-c301`) and copied to `FENESTRA/zf-overheat.wlm` on the memory card.

> **Status** &nbsp;📦 Separate Fenestra card module (not in the integrated firmware build). The threshold logic has passed host tests; it has not been run on a real body yet.

**[Download zf-overheat.wlm](https://github.com/QHXWL/zf-overheat/releases)** (v0.1.0, 15,428 bytes, SHA-256 `b996eea03d35a42157cb374e8131af988ca77e76e5d5f3b14c4b63d424d214a0`).

> [!WARNING]
> **This module lets the camera run hotter before it stops you.** Raising the thermal limits can give longer recordings, but heat can damage the sensor, the body and the battery, shorten the camera's life, and in the worst case leave you with a camera that no longer works. Nikon's stock limits exist for a reason. Only use this if you understand and accept that risk, watch the camera while it records, and stop and let it cool down when it gets hot. The battery's own thermal protection is **not** raised by this module and stays at its stock limit.

## What it does

On a long recording, the Zf stops when its temperature limits are reached. Different parts of the camera have different limits, and Nikon also has an **Auto temperature cutout** setting in the Setup menu that changes which limits apply.

This module sets several of these limits to about **80 °C**. Some go up and three go **down**:

| Part of the camera | Nikon's limit | With this module |
| --- | --- | --- |
| Image sensor, **Auto temperature cutout** on High | 73 °C | **80 °C** (higher) |
| Image sensor, **Auto temperature cutout** on Standard | 68 °C | **80 °C** (higher), only in the mode **All** |
| Wi-Fi | about 74 °C | about **80 °C** (higher) |
| Main board, in use | about 84 °C | about **80 °C** (lower) |
| Main board, in standby | about 84 °C | about **80 °C** (lower) |
| Main board, when you switch on | about 78 °C | **75 °C** (lower) |

So a recording can run longer when the image sensor is the hottest part, but it can stop **earlier** when the main board is the hottest part.

You choose how it behaves:

| Mode | What happens |
| --- | --- |
| **Off (Stock)** | Nikon stock limits, unchanged |
| **High: 80C Limit** | The module's limits apply only while Nikon's own **Auto temperature cutout** is set to High; with that setting on Standard, stock limits are restored |
| **All: 80C Limit** | The module's limits apply regardless of Nikon's **Auto temperature cutout** setting |

If no saved choice is found, the module starts in **High: 80C Limit**. Check the setting after installing it.

## How you use it

Copy `zf-overheat.wlm` to `FENESTRA/` on the memory card. On a Mac, copy without extended attributes and remove any AppleDouble files, because Fenestra can mistake a `._*` file for a module:

```sh
COPYFILE_DISABLE=1 cp -X zf-overheat.wlm "/Volumes/<card>/FENESTRA/"
find "/Volumes/<card>/FENESTRA" -name '._*' -delete
```

Once the module loads, open **Setup menu → WonderLantern → zf-overheat**. On the **Overheat 80C** page, select **Mode** and choose a setting from the table above. **Status** shows the temperature of the image sensor (`SZ`) and the main board (`M`). **Guard** shows the battery. Its `70C` is Nikon's own battery limit and never changes. Your choice is saved in `FENESTRA/zfoh.sel` and remembered across power-off.

To go back to Nikon's limits, set **Mode** to **Off (Stock)**, or remove the module and restart the camera. If you only pull the card out, the module's limits stay until a restart.

Load only one card module at a time. See [Card modules](../how-it-works.md#card-modules).

## Design notes

The module waits until the camera's temperature service has loaded its factory values, saves a copy of them, and only then writes its own values in memory. It changes the temperature threshold values only — it does not modify the camera's firmware code, and it never touches the battery's own thermal protection, which keeps its stock limit.

Turning the mode off, or stopping the module, writes the saved factory values back. Before changing anything, the module checks that the camera firmware is the one it was built for; if the check fails, the stock limits stay in place.

## Tested so far

- **Host tests** (no camera needed): the mode logic, the saved-choice file, saving and restoring the factory values, and the checks that keep the stock limits when the firmware does not match.
- **Not yet on a camera**: no run on a real Zf is claimed for this module, and it has not been tested alongside the integrated firmware on a real body. There is therefore no real-world evidence yet about how much longer or shorter recordings run, or how hot the camera actually gets.

## Still unknown

- Whether it works alongside the integrated firmware on a real body. The integrated build includes the Fenestra runtime the module needs, but the combination has not been tested on hardware.
- How hot the camera really gets at the 80 °C limit during long recordings, and whether any part of the camera is damaged or degraded by sustained use at these temperatures.
- How the changed limits interact with the camera's own temperature warnings and shutdown behaviour over a full recording session.

See [Known limits](../known-limits.md) and [How the patch behaves](../how-it-works.md).

Take Nikon's heat warnings seriously with or without this module: stop recording and let the camera cool down before resuming.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
