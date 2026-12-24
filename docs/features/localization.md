<p align="right"><b>English</b> | <a href="localization.zh-CN.md">简体中文</a></p>

# Languages & localization

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. The firmware with this feature starts on the owner's Zf, but the feature itself has not been tested on a camera.

## What it does

Under **Setup menu → Language**, the camera now offers all **29** of its interface languages, on every body. The regional restrictions on which language a body may offer are removed.

Some cameras still show only a few languages. See [Known issues](../known-issues.md#not-all-menu-languages-appear-issue-15).

Menu rows added by this firmware are in English in every language, except a few that also have Simplified and Traditional Chinese text: Auto DX crop, Shutter sound source, Anamorphic desqueeze, H+ fps, the Pixel shift merge page and its status messages, and the Retain full RAW row. The **Recall shooting functions** rows use Nikon's own Z8 text in all 29 languages, and the image area names use Nikon's own text for each language. English text is checked against the characters the camera can show.

Image area names (HX, 4:3, 2.39:1 and 65:24) are shown in each language with Nikon's spacing. Not yet tested on a camera.

## How you use it

Open **Setup menu → Language** and pick any of the 29 camera languages.

<p align="center"><img src="../images/menu-languages.png" width="420" alt="The unlocked list of 29 languages"></p>

## Design notes

Nikon already has the page that shows all languages. This turns that page on for every body, and leaves Nikon's own language tables unchanged.

Every added label and message is checked character by character against the characters available in each language, so boxes for missing characters do not appear. Japanese and Korean use wording that fits their characters on a couple of rows, such as `Video Quality` and `Anamorphic view`. Status messages added by this firmware, such as Pixel Shift progress, are in English, Simplified Chinese and Traditional Chinese, with checked English in other languages.

## Tested so far

- In the emulator (QEMU), the unlocked list of 29 languages showed under **Setup menu → Language**.
- Static checks compared every added label and message with the characters available in all 29 languages.

## Still unknown

- Switching languages on a real Zf in all 29 languages.
- How the translated text wraps or is cut off on the rear screen and in the viewfinder.
- Whether the language choice stays after power cycles on real hardware.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
