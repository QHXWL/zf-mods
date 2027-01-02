<p align="right"><a href="topscreen.md">English</a> | <b>简体中文</b></p>

# 顶部显示屏：电量、连拍速度与剩余张数

**设定菜单 → WonderLantern → zf-topscreen → Top display**。**WonderLantern** 紧接在 **Fenestra** 下方。只有加载存储卡模块后才会出现 **Top screen** 页面。**Top display** 位于 **Status** 上方，默认为 **Battery %**。

[v0.5.8-beta3 (Beta Prerelease) 菜单位置](../menu-positions.zh-CN.md)

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> [!NOTE]
> 这是一个**独立的 Fenestra 存储卡模块**（`FENESTRA/zf-topscreen.wlm`），**不包含**在集成固件构建 `merge.py` 中。它由 [`modules/zf-topscreen/`](../../modules/zf-topscreen/) 中的源码用 WonderLantern/Fenestra（`v0.1.0-2-g67ca45f`，目标 `zf-c301`）单独构建，然后复制到存储卡的 `FENESTRA/zf-topscreen.wlm`。

> **状态** &nbsp;📦 独立 Fenestra 存储卡模块（不在集成固件构建中）。电量模式已在机主的 Zf 上测试；它与集成固件在真实机身上能否共存，尚未测试。

**[下载 zf-topscreen.wlm](https://github.com/QHXWL/zf-topscreen/releases)**（v0.5.2，17,444 字节，SHA-256 `a17ca3bc0ab6ca934196695de800ff60176712ea0a80ed8cff62f18136a38362`）。此下载文件早于本项目中的源代码，尚无 RAW 位深显示。如果您在相机中更改了 **C15/C30连拍速度**，它在 C15 和 C30 下可能显示错误的连拍速度。

## 功能说明

Zf 的小型两位数顶部显示屏通常显示光圈。这个模块可以让你改选这两位数字显示的内容：

| Top display 选项 | 顶部显示屏显示的内容 | 示例 |
| --- | --- | --- |
| **Aperture (stock)** | 原样显示相机自身的光圈读数 | `5.6` |
| **Battery %**（默认） | 电池电量 | `84`；`FL` 表示 100% |
| **Burst speed** | 当前释放模式和设置对应的连拍速度（帧/秒）；选中自拍模式时改为闪烁显示延时 | `7.8`、`14`、`15`、`30` |
| **Shots left (K)** | 存储卡上剩余可拍张数（以千计）；半按快门时显示缓冲张数 | `1.2`、`12`；`43` |
| **RAW depth (12/14)** | 下一张 RAW 文件的位深。在 C15 和 C30 下始终为 `--`。已发布的文件尚无此功能 | `12`、`14`、`--` |

<p align="center"><img src="../images/zf-top-display-84.webp" width="420" alt="尼康 Zf 顶部显示屏显示 84，即电量 84%，使用 zf-topscreen 模块"></p>

<p align="center"><sub>机主的 Zf 顶部显示屏显示 `84`——电量 84%——，图片来自本模块在该相机上的运行。</sub></p>

只有这两位数字和小数点会改变，后屏、取景器和 HDMI 输出都不受影响。在相机更新顶部显示屏的模式下都有效：照片和视频、所有曝光模式、菜单打开或关闭时。当 Fenestra 停用该模块时，光圈读数会恢复。

## 如何使用

把 `zf-topscreen.wlm` 复制到存储卡的 `FENESTRA/` 目录。在 Mac 上复制时请去掉扩展属性，并删掉所有 AppleDouble 文件，因为 Fenestra 可能把 `._*` 文件误认为模块：

```sh
COPYFILE_DISABLE=1 cp -X zf-topscreen.wlm "/Volumes/<card>/FENESTRA/"
find "/Volumes/<card>/FENESTRA" -name '._*' -delete
```

模块加载后，打开 **设定菜单 → WonderLantern → zf-topscreen**。在 **Top screen** 页面中选择 **Top display**，设定顶部显示屏要显示的内容。更改约在半秒内生效。同一页面的 **Status** 一行会显示当前正在显示的数值。

你的选择保存在 `FENESTRA/zfts.sel` 中，关机后仍会记住。要停用这个模块，把存储卡上的 `.wlm` 文件删除、改名为 `zf-topscreen.wlm.disabled`，或使用 Fenestra 的模块管理器。

它可以与集成固件一起工作，因为集成固件包含 Fenestra 的 `link81` 运行时。但这个组合尚未在真实机身上测试，请把它当作在你的相机上未经验证的功能。一次只加载一个存储卡模块，见[存储卡模块](../how-it-works.zh-CN.md#存储卡模块)。

## 设计说明

<details>
<summary><b>显示技术细节</b></summary>

这个模块只读取相机本身已有的数值——电量、释放模式和快门设置、剩余可拍张数和缓冲张数——然后把它们转换成两位字符加小数点。它不会改变任何相机设置。

- **Battery %**：100% 显示 `FL`，10–99% 显示两位数，低于 10% 时前面留空只显示一位数字，还没有读数时显示 `--`。
- **Burst speed**：按尼康说明书中当前释放模式、快门类型和文件类型对应的速度显示——单张显示 `--`，CL 显示你在自定义设置里设定的 CL 速度，低于 10 fps 时带小数点（如 `7.8`）。如果固件报告了不同的实际帧间隔或 RAW 位深（例如 12 位的 H/H+），显示会跟随这个实际值。选中自拍模式时，显示屏改为闪烁延时秒数，而不是速度。这些都是最高速度；慢快门或缓冲写满时，实际速度可能更低。
- **Shots left (K)**：和后屏计数器显示的是同一个数，向下取整到千位（`1,234` 显示 `1.2`，`12,345` 显示 `12`）。剩余 1 至 199 张时显示 `0.1`。`0.0` 闪烁表示存储卡已满。半按快门按钮时改为显示缓冲张数，一位数字代表一张。
- **RAW depth (12/14)**（已发布的文件尚无此功能）：显示下一张 RAW 的位深 `12` 或 `14`。在 H+ 的 14 至 17 fps 下显示 `12`，即读出位深；从 v0.5.7 起文件本身保存为 14 位。不记录 RAW 时显示 `--`；在 C15 和 C30 下始终显示 `--`。

如果模块期望读取的某个数值缺失或不合理，它会退回显示 `--` 或原厂读数，而不会猜一个数字。在改动任何东西之前，它会先核对相机固件是否为它构建时针对的版本；核对不通过时，Status 一行会提示保留原厂显示，相机不会被改动。

</details>

## 目前的测试情况

- **在机主的 Zf 上**（配合 Fenestra）：电量模式，包括上面的照片。早期版本在该相机上出现过小数点不亮的问题（`7.0` 看起来像 `70`），后来已修复，现在小数点能正确点亮。
- **在模拟器中**：电量、连拍速度、剩余张数和缓冲数值、小数点、关机后记住的选择，以及模块停用时恢复原厂光圈显示。
- **主机测试**（不需要相机）：连拍速度表的每一行、剩余张数和缓冲的显示格式，以及数值缺失或无法识别时的退回行为。当前源码版本已通过这些主机测试和一次干净构建，但尚未在相机上重新运行验证。

## 仍未确定

- 它与集成固件在真实机身上能否共存。集成构建包含该模块需要的 Fenestra 运行时，但这个组合没有在硬件上测试过。
- 连拍速度显示与集成构建里更快的 H+ 选项在真实机身上一起工作时表现如何。
- 在真实相机上经历多次开关机和模块重启后的长期表现；目前大部分证据来自模拟器和主机测试。

参见[已知限制](../known-limits.zh-CN.md)和[工作原理](../how-it-works.zh-CN.md)。

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
