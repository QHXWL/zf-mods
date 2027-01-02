<p align="right"><b>English</b> | <a href="wifi-region.zh-CN.md">简体中文</a></p>

# Wi-Fi region

**App → Select Mods → Wi-Fi region**. Look below the optional mod banks. There is no camera menu row. The override is **Off** by default, so the camera keeps its own region. The picker starts at **4-6** when first enabled. Check local restrictions before choosing a group.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. Not yet tested on a camera. New in v0.5.6 of the app.

## What it does

Nikon stores a Wi-Fi region number in every Zf. It decides which Wi-Fi channels the camera uses. This is why a Zf from one country may not find a 5 GHz network in another: the Wi-Fi chip can use it, but the region does not allow it.

> [!IMPORTANT]
> **Choose a number that is allowed where you are.** Channels and power limits are set by law and differ by country. A wrong region can be illegal and can disturb other radio users such as weather radar.

## What the numbers mean

They are Nikon's own internal numbers, not official country codes. Numbers in one group, such as 4-6, have the same channels.

The order is the same as in the app: most channels first.

| Number | 2.4 GHz channels | 5 GHz channels | Total | Where Nikon uses these channels |
| :---: | --- | --- | :---: | --- |
| **4-6** | 1-13 | 36-64, 100-140, 149-165 | 37 | South Korea. On newer models also most of Europe, India, Israel and Turkey |
| **1-3** | 1-13 | 36-64, 100-140 | 32 | Japan |
| **20-22** | 1-11 | 36-64, 100-116, 132-140, 149-165 | 32 | U.S.A., Canada, Mexico. On newer models also Australia, New Zealand and Fiji |
| **17-19** | 1-11 | 36-64, 100-132, 149-161 | 32 | Unknown |
| **25** | 1-13 | 36-64, 149-165 | 26 | Mainland China. On the Z8 also India |
| **23-24** | 1-11 | 36-64, 149-161 | 23 | Other countries in the Americas |
| **8-10** | 1-11 | 36-64 | 19 | Europe, except Georgia |
| **14-16** | 1-11 | 149-161 | 15 | Georgia. On newer models also most of Asia, Africa and the Middle East |
| **7** | 1-11 | none | 11 | Africa, Asia and Oceania |

- **4-6** has every channel that any other group has. The app starts on it, but it is not allowed everywhere. Japan, for example, does not allow 149-165.
- **17-19** matches no Nikon manual and no country that we checked.
- No group has channel 14 (2.4 GHz) or channel 144 (5 GHz).

The firmware contains no country names. We compared its channel lists with Nikon's manuals. Nikon does not give a country the same list on every model, so read the last column as a guide and the channels as the fact.

## Which number to choose

The app cannot show your camera's own number. This table shows which numbers have the channels that Nikon's manuals list for a **Zf** sold there:

| Zf sold in | Number |
| --- | :---: |
| Japan | 1-3 |
| South Korea | 4-6 |
| Mainland China | 25 |
| U.S.A., Canada, Mexico | 20-22 |
| Other countries in the Americas | 23-24 |
| Europe, except Georgia | 8-10 |
| Georgia | 14-16 |
| Other countries in Africa, Asia and Oceania | 7 |

To use a network, follow these steps:

1. Look in your router's settings for the channel it uses.
2. Find out which channels are allowed where you are.
3. Choose a number that contains the router's channel **and** only channels that are allowed where you are.

If you are not sure, leave the option off. You can also set your router to a channel that your camera already finds.

A router on 2.4 GHz channel 12 or 13 is found only with 4-6, 1-3 or 25.

## How you use it

1. In the app, turn on **Wi-Fi region** and choose a number.
2. Build and install the firmware as usual.

There is no menu item in the camera. To change the number, build and install again. To go back to your camera's own region, turn the option off, then build and install again.

## Design notes

- Only the main firmware changes. The number that Nikon stored in your camera is never overwritten.
- It changes two instructions in one 12-byte block. The camera then sends the number you chose to its Wi-Fi part instead of its own.
- New in v0.5.7: it also works if the stored number is 0, 11-13 or 26-33. Nikon does not use these numbers, and up to v0.5.6 the option had no effect with them.
- It works with any selection of mods and does not depend on them. **All banks** does not turn it on.
- It has nothing to do with the camera's [language](localization.md). The two are separate numbers.
- When the camera makes its own network for a phone, it always uses Nikon's region 7, so only 2.4 GHz.
- The transmit power is the same for all choices.

## Tested so far

- In simulation: all nine choices with every number in Nikon's table (0 to 33), a failed read of the stored number, and the second way Wi-Fi starts. Only the region number changed.
- All nine choices were built from Nikon's firmware. Nikon's original came back exactly from each of them.

## Still unknown

- Finding and joining networks on a camera with each number.
- Which country 17-19 is for.
- Whether the numbers inside one group differ in any other way. The app uses the highest one.

## Sources

Read on December 23, 2026.

- Zf manuals: [English](https://onlinemanual.nikonimglib.com/zf/en/specifications_354.html) · [Japanese](https://onlinemanual.nikonimglib.com/zf/ja/specifications_353.html) · [Korean](https://onlinemanual.nikonimglib.com/zf/ko/specifications_354.html) · [Chinese (mainland China)](https://onlinemanual.nikonimglib.com/zf/zh-cn-prc/specifications_354.html)
- Newer models: [Z6III](https://onlinemanual.nikonimglib.com/z6III/en/specifications_396.html) · [Z8](https://onlinemanual.nikonimglib.com/z8/en/bluetooth_and_wi-fi_392.html) · [ZR](https://onlinemanual.nikonimglib.com/zr/en/15-08.html)
- Rules by country: [wireless-regdb](https://raw.githubusercontent.com/sforshee/wireless-regdb/master/db.txt), used by Linux

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
