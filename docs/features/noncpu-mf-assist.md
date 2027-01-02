<p align="right"><b>English</b> | <a href="noncpu-mf-assist.zh-CN.md">简体中文</a></p>

# Non-CPU lens manual-focus assist

**Setup menu → Focus assist for non-CPU lens**. In the full build, look between **Focal length display** and **Z8 lens body ID** above **Battery info**. Choose **On** (default) or **Off**. The selected **Non-CPU lens data** slot needs a nonzero focal length.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

Helps you focus with manual lenses that have **no electronic contacts**. The camera shows Nikon's focus arrows and dot, and the focus point turns green when the subject is sharp.

Z-mount and F-mount lenses with contacts keep Nikon's behavior.

## How you use it

1. Open **Setup menu → Non-CPU lens data** and set the **focal length** of your lens. Without it, the assist stays off.
2. Set the **aperture** for this lens in the camera to the same value as on the lens ring.
3. Leave **Focus assist for non-CPU lens** switched on. You can add the switch to **My Menu**.
4. Set **Custom Settings → a10 Focus point display → Manual focus mode** to **On**, so that the focus point is shown while you focus by hand.

**The in-focus range follows the aperture set in the camera.** For photos in P, S, A and M, with **Choose aperture to record** on and a maximum aperture entered, this is the aperture you dial. Otherwise it is the maximum aperture you entered, or a range of 20 µm (0.02 mm) in the image center if you entered none. If the camera has a larger f-number than the lens really uses, the dot also appears slightly out of focus. This also applies to a lens without contacts on the FTZ.

At f/11 the in-focus range now equals the range of a lens with contacts. Before, it was slightly different.

The eye box turns green only when the subject detection area for manual focus is on.

## Not yet tested on a camera

The assist with a real manual lens.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### What it does

Enables Nikon's native PDAF-backed manual-focus electronic rangefinder (triangle/circle focus indicator) and in-focus green Focus Box / MF Subject Box confirmation for unchipped non-CPU manual lenses.

- **Reset all settings** restores **Focus assist for non-CPU lens** to **On**.
- Activates automatically for unchipped non-CPU lenses (`proto ∈ {0, 2}`) whenever:
  1. **Focus assist for non-CPU lens** is **ON**, and
  2. The currently selected **Non-CPU lens data** slot (`1..20`) has a non-zero focal length configured.
- When the selected Non-CPU lens slot has no focal length configured (`0 mm`), or when the toggle is **OFF**, stock Nikon behavior applies unchanged (preventing spurious focus confirmation with no lens attached).
- With the FTZ and a lens without contacts, the in-focus range is as wide as Nikon's for an F-mount lens with contacts at the same aperture.
- **Aperture-aware PDAF tolerance & lens-reset cleanup (v0.5.7 / v0.5.8):** the in-focus dot tolerance follows the aperture instead of staying fixed at zero: the dialled one (`DS 0x0400211C`) in photo P/S/A/M with **Choose aperture to record** on and a maximum aperture entered, otherwise the entered maximum aperture, or 20 µm if none is entered. Also, attaching an unchipped lens clears both the stale teleconverter factor (`[lens+0x34]`) and the stale "do not confirm focus" inhibit flag (`[lens+0xcc]`) left over from a previous chipped lens so a prior 1.4×/2× TC cannot widen the tolerance or suppress focus confirmation.

### Where to find it

- **Setup menu → Focus assist for non-CPU lens** sits directly below **Focal length display**.
- **Setup menu → Non-CPU lens data**: set a focal length for the lens slot you are using.

### Technical summary

- Feature ID: `38-noncpu-mf-assist`
- Store B DSID: `0x06000E1D` (default `0 = ON`, enrolled in `Reset all settings`)
- Setup item / My Menu proxy: `0x5B04` / `0x5B05`
- Hooks: Gate 1 (`0x40DB2120` in `0x40DB2080`, rangefinder `EE 0x4000010D`) and Gate 2 (`0x40DB1DB4` in `0x40DB0B18`, green focus/subject box confirmation `EE 0x4000010C/0x4000010D`) routed into `0x409FD000`, plus the aperture-aware in-focus tolerance hook (`0x40E10C8C`) and non-CPU lens-reset hook (`0x40E1938C`) clearing stale teleconverter factor and inhibit flag.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
