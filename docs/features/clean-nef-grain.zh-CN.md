<p align="right"><a href="clean-nef-grain.md">English</a> | <b>简体中文</b></p>

# 在RAW中保存胶片颗粒（纯净 NEF）

**照片拍摄菜单 → 胶片颗粒设定 → 在RAW中保存胶片颗粒** 位于尼康原有的三项胶片颗粒设定下方，是第四行，也是最后一行。

**开启**（默认）时，RAW 会记录胶片颗粒设定。选择 **关闭** 可获得纯净的 NEF，同时保留 JPEG 和 HEIF 的颗粒效果。[菜单位置](../menu-positions.zh-CN.md) · v0.5.8-beta3 (Beta Prerelease)

[主页](../../README.zh-CN.md) &nbsp;·&nbsp; [安装](../install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](../recovery.zh-CN.md) &nbsp;·&nbsp; [功能](../features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](../known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](../README.md)

<p align="center"><img src="../images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../../README.zh-CN.md#开始前必读)**

> **状态** &nbsp;🟡 v0.5.8 新增。此前已修复第二条 NEF `MakerNote 0x006B` 写入路径遗漏颗粒处理的问题。迄今只做过静态分析和模拟验证，尚未在相机上测试。

## 它能做什么

在相机的**胶片颗粒设定**菜单中新增**在RAW中保存胶片颗粒**开关，让你在为 JPEG 和 HEIF 保留机内胶片颗粒的同时，让 RAW（NEF）文件保持纯净、不携带胶片颗粒元数据。

- **开启（默认）：** 与尼康 Zf 原厂行为完全一致，胶片颗粒设定会同时写入 NEF 元数据和 JPEG/HEIF 成片。
- **关闭：** 仅从 NEF 文件中清除胶片颗粒元数据（XMP `crd:Grain*` 标签、`MakerNote 0x006B` 以及 `ShotInfo 0x0091` slot-4 颗粒字节），同时在 JPEG 和 HEIF 上保留完整的机内胶片颗粒效果与 `ShotInfo 0x0091` 颗粒信息。

目的是让尼康 NX Studio 或第三方 RAW 后期软件打开干净、无颗粒的 NEF，无需逐张手动关闭胶片颗粒。在 NX Studio、其他转换软件或机内 RAW 处理中打开这种 NEF，尚未测试。

## 如何使用

打开**照片拍摄菜单 → 胶片颗粒设定 → 在RAW中保存胶片颗粒**，切换**开启**（默认）或**关闭**。

- **重设：** **重设照片拍摄菜单**和**设定 → 重设所有设定**都会恢复为**开启**。
- **我的菜单：** 原厂**胶片颗粒设定**仍可添加到**我的菜单**；**在RAW中保存胶片颗粒**位于其内部的第四行。

## 设计说明

- 设为**关闭**时，XMP 门控仅跳过 NEF 输出中的 `GrainAmount`、`GrainSize` 与 `GrainFrequency` 标签，不会清零 JPEG/HEIF 编码所需的共享颗粒字段。
- `MakerNote 0x006B` 和 `ShotInfo 0x0091` slot-4 清零门控均检查写入模式，仅对 NEF 生效，不影响 JPEG 和 HEIF。
- 这些 NEF 元数据门控只覆盖普通静态照片。C15/C30 连拍 NEF 使用自己的写入程序，它读取同一设置并自行去掉颗粒数据。
- 所属模块组：`controls-picctrl`。

## 尚未在相机上测试

- 实机屏幕/取景器中**胶片颗粒设定**第四行的显示与交互。
- 使用尼康 NX Studio、Lightroom、Capture One 等软件检查**关闭**状态下普通拍摄和 C15/C30 连拍生成的 NEF 与 JPEG/HEIF 配对文件，确认 NEF 中无颗粒元数据残留。

## 技术细节

<details>
<summary><b>显示技术细节、测试与待确认内容</b></summary>

### 实现概要

- **模块组：** `controls-picctrl`
- **菜单：** 将**照片拍摄菜单 → 胶片颗粒设定**（`PT[0x079]`）从 3 行扩展为 4 行，追加行内开关**在RAW中保存胶片颗粒**（事件 `0x5E80`）。
- **存储：** Store B DSID `0x06001E21`（bit 0：`0` = 开启/原厂默认，`1` = 关闭/纯净 NEF；读取、切换与摘要过程均保留 `[31:1]`）。已接入**重设照片拍摄菜单**与**重设所有设定**。
- `W2_LO` 内的 `0x40998000..0x40998450` 共 `0x450` 字节，存放 4 行表、4 个事件指针、含 16 条记录的行内开关 EVG 与 AArch64 处理函数。
- **钩子：**
  - `0x410DB3FC` — NEF XMP `crd:Grain*` 输出门控（保留供 JPEG/HEIF `ShotInfo 0x0091` 使用的暂存颗粒字段）。
  - `0x406EA5E4` — 仅 NEF 生效的 `ShotInfo 0x0091` slot-4 拷贝后清零门控。
  - `0x406E9BAC` 和 `0x406ED68C` 在两条 NEF 写入路径中清零 `MakerNote 0x006B` 颗粒字段。

### 目前的测试情况

- **静态与 Unicorn（`f45_verify`）：** 已验证 Store B 描述符与零 ROM 默认值、`PT[0x079]` 4 行结构与回调链、行内开关交互，以及覆盖 NEF / JPEG / HEIF 写入状态的 32 组 Unicorn ARM64 测试。
- **尚未执行：** 实机普通拍摄与 C15/C30 RAW/JPEG/HEIF 实拍文件校验。

</details>

---

<p align="center"><a href="../features-and-menus.zh-CN.md">全部功能</a> &nbsp;·&nbsp; <a href="../known-limits.zh-CN.md">已知限制</a></p>
