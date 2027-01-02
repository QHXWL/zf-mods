<p align="right"><b>English</b> | <a href="qwerty-keyboard.zh-CN.md">简体中文</a></p>

# QWERTY keyboard

**Automatic during text entry.** There is no menu row or layout switch. Open a text field such as an image comment to see QWERTY on both letter pages. Storage folder names use QWERTY too. Symbols, file names and IP addresses keep Nikon’s layouts.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. Not yet tested on a camera.

## What it does

The on-screen keyboard uses the normal computer layout instead of A, B, C order, for capital and small letters:

```text
1 2 3 4 5 6 7 8 9 0
Q W E R T Y U I O P
A S D F G H J K L _
Z X C V B N M  space
```

## How you use it

QWERTY applies to the four standard text-entry modes (1–4), including the storage folder name. The short alphanumeric keyboard (mode 0, used for file names) and the IPv6 and IPv4 keyboards (modes 5 and 6) keep Nikon’s layouts.

## Design notes

- The symbol page, the `Aa&` key and the keyboards for file names and IP addresses stay as Nikon made them.
- This replaces the old card module. Delete `zf-keyboard.wlm` from the `FENESTRA` folder.

## Tested so far

- In simulation: both letter pages, and typing text in the emulated camera.

## Still unknown

- Typing by touch on a camera.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
