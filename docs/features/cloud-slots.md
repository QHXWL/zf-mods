<p align="right"><b>English</b> | <a href="cloud-slots.zh-CN.md">简体中文</a></p>

# Manage Picture Control: Imaging Cloud slots 1–9

Open **Photo shooting menu → Manage Picture Control** or **Video recording menu → Manage Picture Control**. Choose **Save/edit → Save as**, **Rename**, **Delete** or **Load/save → Copy to card**.

In each slot list, scroll past **C-9** to find the cloud icon and slots **1–9**. These entries extend the existing lists. There is no switch to enable them. [Menu positions](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Checked in simulation only. An earlier release with this feature started on the owner's Zf. Nothing of v0.5.8-beta3 has run on a camera, and the feature itself has not been tested on one.

## What it does

Picture Controls from Nikon Imaging Cloud sit in slots 1 to 9. With this mod you can manage them in the camera, next to your own C-1 to C-9: **save or edit, rename, delete** and **copy to a card**.

- The cloud symbol marks a cloud slot. Cloud `1` and custom `C-1` are two different slots.
- Photo, video and retouch share the cloud slots. If you delete or overwrite a slot that the other mode uses (photo, the B&W position, or video's own choice), the camera says that it is in use. If video is set to **Same as photo settings**, only the photo choice counts.
- If you delete a slot that is in use, the camera also resets that choice in your saved shooting settings.
- If you replace a cloud Picture Control used by the B&W position with a colour one, the B&W position changes to **Monochrome**.
- A deleted cloud recipe may come back when Nikon Imaging Cloud sends its recipes to the camera again. Whether the set there must change first is untested.
- Nikon's 20 Creative Picture Controls stay as they are.

## How you use it

To save a recipe, choose **Save/edit**, select a Picture Control and finish editing. On **Save as**, choose a numbered slot with the cloud icon. Check the icon before overwriting a slot.

## Not yet tested on a camera

Saving after power-off, working together with the Wi-Fi sync of Nikon Imaging Cloud, overwriting a used slot, renaming in video, HLG and black and white.

## Technical details

<details>
<summary><b>Show the technical details, tests and open points</b></summary>

### What it does

The four destination and management lists in each mode expand from nine to 18 slots. **Save/edit** shows the extra destinations at the **Save as** step.

- Look for the stock cloud symbol beside the slot number (`1`–`9`). Custom `C-1` and Cloud `1` are distinct storage slots.
- Cloud slots are shared across Photo, Video, and Retouch (`0x710B`–`0x7113`), using Nikon's stock Cloud icons and names.
- All 20 stock Creative Picture Controls stay untouched.

### Backend fixes included

- Preserves Retouch `C-1` on Cloud create/edit/rename/delete (avoids Nikon's stock fallback that pointed unmapped IDs to Retouch `C-1`).
- Fixes Video Create and Video Delete on non-banked group `0x71` and refreshes Photo, Retouch, and Video RAM caches plus live dropdowns immediately after save/rename/delete.
- On Cloud slot deletion, resets matching active selections in current state **and** saved banks 1 and 2 (matching Nikon's stock Cloud deletion rules for Photo, Movie + Same as photo, and B&W selectors). It also sets an active Retouch choice of that slot to 0; the saved banks reset only Photo, Video and B&W. It applies cross-mode in-use protection before both **Delete** and **Overwrite**.
- **B&W lever validation (v0.5.7 / v0.5.8):** validates Cloud slots on both the B&W lever check (`0x410A6B68`) and post-mode-change B&W re-application (`0x410A699C`), reverting the B&W position to **Monochrome** if a colour recipe replaces a Cloud slot in use there.
- **Empty `"Custom Picture Control"` heading freeze fix (v0.5.7 / v0.5.8):** **Set Picture Control** counts only your own Custom controls (`0x4060B300`) when deciding whether to show the `"Custom Picture Control"` heading, preventing a freeze when a Cloud control is stored without any Custom `C-1..C-9` control.

### Tested so far

- **Static & Unicorn:** all 8 expanded 18-slot pages, 12 lookup tables, 10 getters, CRUD NVRAM/RAM sync, and 9 slots × 2 saved banks × 3 selectors deletion reset.
- **QEMU:** Save As to Cloud 9 and Cloud 1, cold-restart persistence of Cloud 1 across all 3 caches, selection from Photo menu / i menu / SDR Video menu, Photo Rename, Movie Delete with in-use warning and live fallback, and card Copy to card / Copy to camera import.

### Still unknown

- Physical camera persistence, Nikon Imaging Cloud Wi-Fi sync coexistence and conflict handling, saved-bank recall after Cloud deletion on hardware, occupied-slot overwrite, movie rename/import/export, HLG, and B&W recall.

</details>

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
