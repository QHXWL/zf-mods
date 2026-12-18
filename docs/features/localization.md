<p align="right"><b>English</b> | <a href="localization.zh-CN.md">简体中文</a></p>

# Languages & localization

Status: 🟡 All 29 languages were shown in the earlier emulator, and glyph coverage was checked for all 29 languages. Not yet tested on a camera.

## What it does

Under **Setup menu → Language**, the camera now offers all **29** of its interface languages, on every body. The regional restrictions on which language a body may offer are removed.

Menu rows added by this firmware are in English in every language, except a few that also have Simplified and Traditional Chinese text: Auto DX crop, Shutter sound source, Anamorphic desqueeze, H+ fps, the Pixel shift merge page and its status messages, and the Retain full RAW row. The **Recall shooting functions** rows use Nikon's own Z8 text in all 29 languages, and the image area names use Nikon's own text for each language. English text is checked against the characters the camera can show.

Image area names (HX, 4:3, 2.39:1 and 65:24) are shown in each language with Nikon's spacing. Not yet tested on a camera.

## How you use it

Open **Setup menu → Language** and pick any of the 29 camera languages.

![The unlocked list of 29 languages](../images/v020-languages.png)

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

See [known limits](../known-limits.md) for the full list.
