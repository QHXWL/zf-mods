<p align="right"><b>English</b> | <a href="README.zh-CN.md">简体中文</a></p>

# The desktop app

[Home](../README.md) &nbsp;·&nbsp; [Install](../docs/install-and-flash.md) &nbsp;·&nbsp; [Recovery](../docs/recovery.md) &nbsp;·&nbsp; [Mac app](../docs/macos-app.md) &nbsp;·&nbsp; [Windows app](../docs/windows-app.md) &nbsp;·&nbsp; [All guides](../docs/README.md)

<p align="center"><img src="../docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

> 📘 **Parent project for SAPP and USB, by AnyZcam:** [ZFlashKit app](https://github.com/AnyZcam/ZFlashKit#readme) · [ZFlashCore](https://github.com/AnyZcam/ZFlashCore#readme) · [ZFlashCli](https://github.com/AnyZcam/ZFlashCli#readme) · [anyz.cam](https://anyz.cam)

**Do you just want to install zf-mods?** Download the app from [Releases](https://github.com/QHXWL/zf-mods/releases) and follow the [install guide](../docs/install-and-flash.md). You do not need this folder.

This folder holds the source code of the app, named `ZfFirmwareRepacker`. It targets **`zf-mods v0.5.8 (Beta)`** (**40 integrated features, 9 cohesive banks, 256 zero-conflict combinations**, 7-slot AF models / 16 selectable variants, and opt-in Wi-Fi region selection).

## How it works

1. **Select Mods:** toggle the 8 optional banks on or off (`base-essentials` is always included, giving 256 zero-conflict combinations). Opt-in **Wi-Fi region** (`44-wifi-region`) sits below the banks and stays Off by default. See [Mod banks and AF models](../docs/modular-banks.md).
2. **AF Models:** keep the suggested subject detection data, or choose per subject.
3. **Prepare**, then one of two ways:
   - **USB SAPP Flash (no key):** the top bar leads through **Prepare → Back up → Build / Flash**. The last step appears only after a second read of the camera matched the backup byte by byte. The backup holds BL, EG and SNOR. The bootloader is never written. Every erase and every write asks twice.
   - **SD Card FW Build (your own key):** builds `Z_f_0301.bin` for the camera's update menu. Keys are never saved.

**Tools → Recovery** writes a saved firmware (EG) back. **Tools → Advanced recovery** also restores the settings and calibration (SNOR) of the same camera, behind its own caution. Neither makes a backup or installs mods. **Tools → Check a file (SHA-256)…** compares any file with a published value.

**One folder:** backups, `builds`, `temp` and `app-settings.json` are saved in the folder you choose at every start, and nowhere else on the computer.

**Drives:** all drives except the system disk, floppy disks, CD/DVD, network drives and disk images are listed. Drives that are not SD cards are in a submenu. Nothing is preselected, and every choice needs a second confirmation.

The app looks the same on Mac and Windows. Only these parts differ:

| | Mac | Windows |
| --- | --- | --- |
| Chinese and Japanese font | PingFang, Hiragino | Microsoft YaHei, JhengHei, Yu Gothic |
| **Format card…** | Formats SD cards, also in a USB reader | Opens the Windows format window |
| USB port | `/dev/cu.usbmodem…` | `COM…` |
| USB helper | Bundled Python and `sapp` | Bundled Python and `sapp.exe` |

Latin text and numbers use the bundled fonts Inter (SIL Open Font License) and Hack (MIT). The licences are in `embedded/licenses/`.

## In this folder

| | |
| --- | --- |
| `crates/` | The app, written in Rust: the shared core, the window and the command line |
| `embedded/zf-mods-library.zfm` | The mods, as differences to Nikon's firmware |
| `embedded/stock-repair.zlib` | Data that rebuilds Nikon's original from a modded backup |
| `embedded/sapp/` | The USB tools |
| `scripts/` | Building, packaging and tests |

To build the app yourself, see [Build and distribute](DESKTOP-RELEASES.md).
