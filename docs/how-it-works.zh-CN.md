<p align="right"><a href="how-it-works.md"><b>English</b></a> | 简体中文</p>

# `zf-mods` 工作原理

当前发布（`03.01.01` / `03.01.00` 交替版本，`B-HWFIX5-r1`）是一个直接应用到你 stock 固件上的
feature library：`tools/firmware/library/build.py` 从你的
`eg2110_030100.bi` 写出一个 modded EG，然后打包。`22` 个 feature 文件（已移除 `20-dual-slot`、`24-black-level` 与冗余的 `25-video-orientation`；新增 `29-focal-length`）、
一次构建、全部 feature——features 共享菜单/表格，不能单独挑选。

## 1. Feature records 与 ops 模型（`zflib`）

每个 `features/NN-*.json` 文件包含若干 records
`[address, length, stock-hash, operations]`。Operations（`zflib.apply_ops`）：

| Op | 含义 |
| --- | --- |
| `c` | 从用户 stock 固件某 stock offset 拷贝 `n` 字节 |
| `l` | literal 字节（本项目代码/表格，以 hex 存储） |
| `z` | `n` 个零字节 |
| `k` | keep stock（`n` 字节保持不变） |

**One writer per byte（每字节单写者）。** `apply_feature` 拒绝 stock
preimage hash 不符的 record，也拒绝任何已被其他 record 声明过的字节
（`written[]` bitmap）。因此文件顺序不改变结果，`verify.py` 独立复查：
与 stock 不同的每个字节恰被声明一次、无声明字节缺失。

**Stock-copy-only。** 在 stock 中已存在的字节存为 `c`（拷贝）或 `k`
（保留），从不存储 stock 字节本身。Library 不含任何 stock Zf 固件数据；
构建时从用户文件拷贝。（Literal 字节多为本项目代码；少数与 Z6III/ZR
donor 代码/表格及 Nikon 字形美术一致——见 library README。）

## 2. EG 地址映射

Records 以虚拟地址寻址 EG（`zflib.off`/`va`）：

- Code/XIP：VA < `0xA0000000` 时 `offset = VA - 0x40160000`。
- Data/DRAM：`offset = VA - 0x9FE091000`（例如 VA `0x0A02808000` ↔ offset `0x4777000`）。

新增代码位于 `0x40A00000` 以下的 Window-2 caves。`B-HWFIX5-r1`（`1,530` 处 patch）静态审计与 `tools/firmware/library/validation/` 检查的不变式：0 跨 lane 重叠；0 同 lane 重复写入；cave 代码对只读范围（XIP code range 与 RO-guard window `0x0A02BC6000..0x0A02BC9000`）0 次 store；`.wlm` range 0 字节变化；code patches 中 0 个 unsane `adrp` words；二进制中 `0` 个废弃字符串，且全部孤立 base caves 已清理。`22-battery` 与 `29-focal-length` 均为原生固件代码，不再是卡模块。

`00-platform` 还将两处 EG 更新版本检查门（`0x40FE9224` 与 `0x40FE9324`）从 `strcmp(file, installed) > 0` 修补为 `strcmp(file, installed) != 0`，从而支持 `03.01.01` <-> `03.01.00` 交替刷写以及从 `03.01.01` 直接刷回官方 `03.01.00`。

## 3. 构建、版本与 CRC sealing

`build_eg` 校验 stock EG SHA-256（`0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8`）、按 `library.json` 校验全部 `22` 个 feature 文件的 hash、应用全部 features，然后 sealing：

- Version：`build.py` 默认使用 `--version auto`，通过 git 忽略的 `local/.last_version` 在 `03.01.01` 与 `03.01.00` 之间交替（首次为 `03.01.01`；`--no-record-version` 跳过更新）。`Ver.03.01.01`（或 `Ver.03.01.00`）写入三个 file offsets（`0x14EAA8C`、`0x4A9A5B2`、`0x4B7A588`）；任何 feature 不得写入它们。
- CRC：CRC-16/XMODEM 写入 image 最后 2 字节；残差必须为 0。

## 4. 打包（`package.py`）

Update file 从用户 package 重新构建，从不使用存储的字节：

1. 校验 package 大小（`107,820,261 B`）与 SHA-256（`bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`）；用用户 XOR stream 解码 body（`--stream` 仅路径传入），校验 `0x240` 处 `SHA1(body + k8) == digest`（`--k8` 为 8 字节 digest suffix）。
2. 在 body offset `0x8E0D4` 换入 EG；`0x70` 处重标 `eg2110_030101.bi`（或 `eg2110_030100.bi`）；写入 body CRC 并清零 tail。
3. 重新计算 digest `SHA1(body + k8)`（`0x240` 处 20 字节）及其后 12 字节的 LCG-derived tail，用 stream 重新 XOR，并前置原 header。全过程不打印、不存储密钥材料。

## 5. Maintainer 流程：提取 features

代码在上游开发与测试（merge8 lanes、emulator），随后由
`maint/extract.py` 冻结进 library（numpy；maintainer-only，用 venv——见
[构建](building.zh-CN.md)）：

1. 读取 reference EG 与构建历史（`patches.json`）。
2. 把每个不同字节分配给恰好一个 feature——历史中的 last writer
   （range-based，按 log order）。
3. 用 `find_copies`/`encode` 编码每个 record：stock 中存在的 runs 存为
   `c` copies，相同 runs 存 `k`，zero runs 存 `z`，其余存 `l`。
4. 重新生成 `features/*.json` + `library.json`；然后跑 `verify.py` + tests。

已知偏差：`979` 个 `.text` records 仍为 split-word（padding 被邻近
feature 字节阻挡）。构建输出逐字节一致，不受影响；留作将来 minimality
pass 处理。

## 6. 验证不能证明什么

`verify.py` 只证明字节记账。Static audits 证明字节与不变式确在 patches 声称的
位置。多状态 QEMU gates 证明 emulator 上的 boot/shutter/menu 行为。这些都不能证明录制、
sensor timing、card bandwidth、camera update admission 或安装——那需要
exact artifact 在真实物理硬件上验证。
