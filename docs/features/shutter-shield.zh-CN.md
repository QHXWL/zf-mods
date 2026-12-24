<p align="right"><a href="shutter-shield.md">English</a> | <b>简体中文</b></p>

# 快门保护

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> **状态** &nbsp;🟢 已在机主的 Zf 上测试。

## 功能

关闭传感器前方的快门。两个独立开关，默认均为**关闭**：

- **关机时关闭快门：** 关闭相机时，快门随之关闭。
- **更换镜头时关闭快门：** 相机开启时取下镜头，快门随之关闭。

开机时（包括未装镜头或使用手动镜头时）以及装上镜头后，快门会重新打开。

## 使用方法

<p align="center"><img src="../images/menu-shutter-shield.png" width="420" alt="设定菜单，清洁影像传感器下方有两个快门保护开关"></p>

<p align="center"><sub>当前固件的模拟器截图。</sub></p>

打开**设定菜单**，两个开关紧邻**清洁影像传感器**下方，也可以加入**我的菜单**。

如果快门一直没有打开，请按一次快门按钮。

## 设计说明

- 仅在使用电源开关关机时生效。待机、自动关机、电池耗尽和过热不会关闭快门；关机状态下插入电池或存储卡也不会。
- 关机后立即开机会取消关闭动作。
- 更换镜头功能需要带电子触点的镜头。它会等待 FTZ 或 ETZ 等转接环稳定，每次间隔一秒，十秒内触发三次后停止。
- 快门叶片很薄。**请勿触碰**，也不要对它吹气。
- 此功能取代旧的存储卡模块。请从 `FENESTRA` 文件夹删除 `zf-shutter-shield.wlm` 和 `zf-shield.wlm`。

## 仍待确认

- 长期使用情况，以及所有镜头与转接环的组合。

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
