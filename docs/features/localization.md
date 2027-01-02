<p align="right"><b>English</b> | <a href="localization.zh-CN.md">简体中文</a></p>

# Languages & localization

**Setup menu → Language**. Nikon’s existing row now offers all 29 languages in every sales region. Your current language stays selected. There is no separate unlock switch.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

Up to v0.5.6, many cameras, for example from mainland China, still showed Nikon's shorter list. From v0.5.7 / v0.5.8 onward, all **13** sales regions unlock the full **29**-language list. It is checked in simulation, not yet on a camera from another market.

Most rows that this firmware adds, and their help, have Simplified and Traditional Chinese text. In the other languages they are in English. [Card modules](../how-it-works.md#card-modules) are always in English. The **Recall shooting functions** rows use Nikon's own Z8 text in all 29 languages, and the image area names use Nikon's own text for each language. English text is checked against the characters the camera can show.

Image area names (HX, 4:3, 2.39:1 and 65:24) are shown in each language with Nikon's spacing. Not yet tested on a camera.

## How you use it

After installing, the camera keeps its language. To change it, open **Setup menu → Language**. In Chinese the row is called **语言(Language)**.

Only the menu language changes. The [Wi-Fi region](wifi-region.md) is a separate number: neither one changes the other.

### If you go back to Nikon's firmware

Nikon's firmware accepts only the languages of your camera's market. If you have set another one, it should change to English at the next start, and on cameras for mainland China to Simplified Chinese. This was read in Nikon's code and not tried on a camera.

<p align="center"><img src="../images/menu-languages.png" width="420" alt="The unlocked list of 29 languages"></p>

## Design notes

Nikon already has the page that shows all languages. This firmware always uses that view, and leaves Nikon's own language and region tables unchanged.

Every added label and message is checked character by character against the characters available in each language, so boxes for missing characters do not appear. Japanese and Korean use wording that fits their characters on a couple of rows, such as `Video Quality` and `Anamorphic view`. Status messages added by this firmware, such as Pixel Shift progress, are in English, Simplified Chinese and Traditional Chinese, with checked English in other languages.

## Tested so far

- In the emulator (QEMU), the unlocked list of 29 languages showed under **Setup menu → Language**.
- In simulation, the page showed all 29 languages across all 13 sales regions that Nikon's code defines.
- Static checks compared every added label and message with the characters available in all 29 languages.

## Still unknown

- Switching languages on a real Zf in all 29 languages.
- How the translated text wraps or is cut off on the rear screen and in the viewfinder.
- Whether the language choice stays after power cycles on real hardware.

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
