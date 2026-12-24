<p align="right"><a href="overheat.md">English</a> | <b>简体中文</b></p>

# 过热控制：统一 80 °C 温度上限

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> [!NOTE]
> 这是一个**独立的 Fenestra 存储卡模块**（`FENESTRA/zf-overheat.wlm`），**不包含**在集成固件构建 `merge.py` 中。它由 [`modules/zf-overheat/`](../../modules/zf-overheat/) 中的源码用 WonderLantern/Fenestra（`v0.1.0-2-g67ca45f`，目标 `zf-c301`）单独构建，然后复制到存储卡的 `FENESTRA/zf-overheat.wlm`。

> **状态** &nbsp;📦 独立 Fenestra 存储卡模块（不在集成固件构建中）。温度阈值逻辑已通过主机测试；尚未在真实机身上运行验证。

**[下载 zf-overheat.wlm](https://github.com/QHXWL/zf-overheat/releases)**（v0.1.0，15,428 字节，SHA-256 `b996eea03d35a42157cb374e8131af988ca77e76e5d5f3b14c4b63d424d214a0`）。

> [!WARNING]
> **这个模块会让相机在更热之后才停下。** 提高温度上限可以让录制时间更长，但高温可能损坏传感器、机身和电池，缩短相机寿命，最坏情况下还可能让相机无法再工作。尼康的原厂上限有其道理。只有在你理解并接受这个风险的情况下才使用它；录制时要看着相机，一旦发烫就停下来让它冷却。这个模块**不会**提高电池自身的温度保护，电池仍是原厂上限。

## 功能说明

长时间录制时，Zf 达到温度上限就会停止。相机不同部位的温度上限各不相同，而且尼康在设置菜单里还有一个 **Auto temperature cutout**（自动温度切断）设置，会改变适用哪一组上限。

这个模块把相机的温度上限统一提高到 **80 °C**。工作方式由你选择：

| 模式 | 效果 |
| --- | --- |
| **Off (Stock)** | 尼康原厂上限，不变 |
| **High: 80C Limit** | 仅当尼康自己的 **Auto temperature cutout** 设为 High 时，80 °C 上限才生效；该设置为 Standard 时，恢复原厂上限 |
| **All: 80C Limit** | 无论尼康的 **Auto temperature cutout** 如何设置，80 °C 上限都生效 |

如果找不到已保存的选择，模块会以 **High: 80C Limit** 模式启动。安装后请检查一遍这个设置。

## 如何使用

把 `zf-overheat.wlm` 复制到存储卡的 `FENESTRA/` 目录。在 Mac 上复制时请去掉扩展属性，并删掉所有 AppleDouble 文件，因为 Fenestra 可能把 `._*` 文件误认为模块：

```sh
COPYFILE_DISABLE=1 cp -X zf-overheat.wlm "/Volumes/<card>/FENESTRA/"
find "/Volumes/<card>/FENESTRA" -name '._*' -delete
```

然后打开 **设置 → Fenestra → Overheat 80C → Mode**，按上表选择模式。同一页面的 **Status** 和 **Guard** 两行会显示模块正在读取的温度。你的选择保存在 `FENESTRA/zfoh.sel` 中，关机后仍会记住。

把 **Mode** 设为 **Off (Stock)** 即可回到尼康的上限。移除这个模块同样会恢复原厂上限。

## 设计说明

模块会等到相机的温度服务加载完出厂数值后，先保存一份这些数值的副本，然后才在内存中写入 80 °C 的数值。它只改变温度阈值数值，不修改相机固件代码，也从不触碰电池自身的温度保护，电池仍保持原厂上限。

关掉这个模式，或停用模块时，会把保存的出厂数值写回。在改动任何东西之前，模块会先核对相机固件是否为它构建时针对的版本；核对不通过时，原厂上限保持不变。

## 目前的测试情况

- **主机测试**（不需要相机）：模式逻辑、保存选择的设置文件、出厂数值的保存与恢复，以及固件不匹配时保持原厂上限的各项检查。
- **尚未在相机上**：这个模块没有在真实 Zf 上运行的记录，也没有在真实机身上与集成固件一起测试过。因此目前还没有真实环境证据说明录制时间能延长多少，相机实际会热到什么程度。

## 仍未确定

- 它与集成固件在真实机身上能否共存。集成构建包含该模块需要的 Fenestra 运行时，但这个组合没有在硬件上测试过。
- 长录制时在 80 °C 上限下相机实际会热到什么程度，以及持续在这些温度下使用会不会损坏或加速老化相机的某个部分。
- 提高上限后，在一整次录制过程中与相机自身的温度警告和停机行为之间如何相互作用。

无论是否使用这个模块，都请认真对待尼康的过热警告：停下录制，让相机冷却后再继续。

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
