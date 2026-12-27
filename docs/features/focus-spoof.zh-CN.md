<p align="right"><a href="focus-spoof.md">English</a> | <b>简体中文</b></p>

# 照片取景 60 Hz 与 Z8 镜头机身 ID

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> **状态** &nbsp;🟡 仅通过模拟检查。尚未在相机上测试。

## 功能

两个独立开关，默认均为**关闭**。

- **照片即时取景 60 Hz：** Zf 在空闲时通常会降低照片取景的刷新率。打开后，相机空闲或使用显示屏时，取景保持约 60 Hz。
- **Z8 镜头机身 ID：** 相机向 Z 卡口镜头表明自己是 Z8。

## 使用方法

打开**设定菜单**，两个开关都在**电池信息**上方，可以添加到**我的菜单**。

在 v0.5.6 及更早版本中，它们位于自定义设定 a12。从 v0.5.5 或 v0.5.6 升级后，您的选择会保留。

更改 **Z8 镜头机身 ID** 后，请取下镜头再装上，或重新启动相机。使用 FTZ 时，只更换 F 卡口镜头不够。请取下 FTZ 再装上，或重新启动相机。

## 设计说明

- 视频不受影响。深度省电与星光取景保持尼康原样。
- 照片中的相机名称仍为“Z f”，USB 与闪光灯也仍识别为 Zf。
- 更快的取景会消耗更多电量。
- 此功能取代旧的存储卡模块。请从卡上删除 `FENESTRA/zf-focus-spoof.wlm`。

## 已测试

- 模拟测试：两个开关、取景刷新率规则，以及从装上镜头到取下镜头的 ID 处理。

## 仍待确认

- 两个开关在相机上的实际表现，以及哪些镜头会对 Z8 ID 有反应。
- 60 Hz 会多消耗多少电量。

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
