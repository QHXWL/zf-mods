<p align="right"><a href="building.md">English</a> | <b>简体中文</b></p>

# 构建更新文件

[主页](../README.zh-CN.md) &nbsp;·&nbsp; [安装](install-and-flash.zh-CN.md) &nbsp;·&nbsp; [恢复](recovery.zh-CN.md) &nbsp;·&nbsp; [功能](features-and-menus.zh-CN.md) &nbsp;·&nbsp; [已知限制](known-limits.zh-CN.md) &nbsp;·&nbsp; [全部指南](README.md)

<p align="center"><img src="images/disclaimer.zh-CN.svg" width="900" alt="高风险，后果自负。此模组可能使您的相机变砖。作者不对任何后果负责。本仓库不提供任何支持。代码和指南 100% 由 AI 生成，可能有错误。对于变砖或损坏的相机，作者不以任何方式或形式提供任何支持。凡涉及相机损坏、但未被证明由具体错误造成的 Issue，都会被移除。作者不会提供任何解密后的尼康代码或任何密钥。下载、构建、安装或使用即表示您同意以上内容。"></p>

> [!CAUTION]
> **重要：[开始前必读](../README.zh-CN.md#开始前必读)**

`scripts/merge.py` 在你的电脑上运行。它用你自己的密钥读取你未修改的尼康官方 Zf C 3.01 更新文件，应用 `scripts/library/` 中的改动，检查结果，并把新的更新文件写入一个新文件夹。它不下载任何内容，也不发送任何内容。

如需免密钥 USB NOR 直刷或桌面端图形工具，请参阅[刷写与安装指南](install-and-flash.zh-CN.md)和[紧急恢复教程](recovery.zh-CN.md)。

## 准备工作

- **尼康官方 Zf C 3.01 更新文件** `Z_f_0301.bin`，保持尼康发布时的原样，未经修改。大小为 `107,820,261` 字节，SHA-256 为 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`。
- **你自己的 Zf C 3.01 更新文件密钥。** 可以是一个包含 `aes_key`、`ctr_iv` 和 `digest_suffix` 的 JSON 文件，也可以是密钥流文件加 K8 文件。**本项目不提供密钥**，也不协助获取。没有密钥？请用不需要密钥的 [USB 方式](install-and-flash.zh-CN.md)。
- **Python 3.9 或更新版本。** 不需要虚拟环境或编译器。Windows、macOS 和 Linux 都无需安装其他组件。使用密钥 JSON 时，`merge.py` 会使用系统或 Python 自带的加密库；如果没有，则用纯 Python 计算，需要几分钟而不是几秒钟。
- **普通电脑即可。** 构建约需 550 MB 可用内存，只使用一个处理器核心，在现在的电脑上只需几秒钟。
- 每个要构建的目标约需 250 MB 可用磁盘空间。

## 构建更新文件

> [!WARNING]
> **即使构建时没有报错，其中的模组仍可能有问题。**校验和只说明您的文件与我们的相同，不代表没有错误。

在仓库根目录运行（把未修改的 `Z_f_0301.bin` 放在仓库根目录，或直接传入文件路径）：

```sh
python3 scripts/merge.py Z_f_0301.bin --all --key-json /path/to/your-key.json
python3 scripts/merge.py --check-hashes
# 或在 macOS / Linux 上：
shasum -a 256 -c RELEASE-HASHES.txt
```

在 Windows PowerShell 中（或通过 `scripts\build-windows.bat`）：

```powershell
.\scripts\build-windows.ps1 -Stock Z_f_0301.bin -All -KeyJson C:\keys\your-key.json
```

第一条命令把两个目标分别构建到 `build/03.01.00` 和 `build/03.01.02`。`python3 scripts/merge.py --check-hashes`（全平台通用）或 `shasum -a 256 -c RELEASE-HASHES.txt`（Linux 用 `sha256sum -c`）用 [RELEASE-HASHES.txt](../RELEASE-HASHES.txt) 核对尼康原始文件和两个结果。每一行都必须显示 `OK`，这就是对构建结果的全部检查，但不能说明模组本身没有问题。只构建一个目标时，使用 `--version`：

```sh
python3 scripts/merge.py Z_f_0301.bin --version 03.01.02 --key-json /path/to/your-key.json
```

你也可以指定路径、选择目标或为输出命名文件夹：

```sh
python3 scripts/merge.py /path/to/Z_f_0301.bin --version 03.01.02 --key-json /path/to/your-key.json --out build/03.01.02
```

- `stock`（可选）：你未修改的尼康文件，默认是当前文件夹中的 `Z_f_0301.bin`。它永远不会被改动。
- `--key-json`：你的密钥文件。也可以改用 `--stream 文件 --k8 文件`。密钥只会被读取，绝不保存、显示或发送。
- `--version`：更新目标，`03.01.00` 或 `03.01.02`，默认是 `03.01.02`。
- `--out`（可选）：输出用的新文件夹，默认是 `build/<版本>`。`merge.py` 拒绝写入已存在的文件夹。

构建成功时，`merge.py` 会打印简短摘要并写出两个文件。以下是 macOS 上的输出，在 Windows 和 Linux 上最后一行不同。

<!-- zf:output -->
```text
Nikon Zf C3.01 | v0.5.8-beta3 | 03.01.02 | 40 features
SHA-256 600169a8bdbf4f722474d56c2aa9eabfaf72c495736746015fc46483d26b9a69
Verified build/03.01.02/Z_f_0301.bin
Experimental. Camera acceptance and installation are unverified.
Check the result: shasum -a 256 -c RELEASE-HASHES.txt
```
<!-- /zf:output -->

| 文件 | 说明 |
| --- | --- |
| `Z_f_0301.bin` | 更新文件，`107,820,261` 字节 |
| `receipt.json` | 构建详情：发布版本、版本号、输入与输出的 SHA-256、大小和功能列表 |

## 选择目标

两个目标的功能完全相同，只有版本号不同。`03.01.02` 是常规选择；`03.01.00` 与尼康原厂的版本号相同。从固件代码看，存储卡更新不比较版本号；但在 v0.5.7 上安装相同或更低编号的版本尚未在相机上测试。

- **相机运行尼康原厂 `03.01.00`：** 构建 `03.01.02`。
- **相机已运行 `03.01.02` 构建：** 通过 USB 安装，或在应用中构建更高的编号，例如 `03.01.03`。安装 v0.5.5 或更早版本时，机主的 Zf 也接受过存储卡上的 `03.01.00`；v0.5.7 尚未测试。

```sh
python3 scripts/merge.py Z_f_0301.bin --version 03.01.00 --key-json /path/to/your-key.json
```

所有构建的文件名都是 `Z_f_0301.bin`。请把尼康原始文件、`03.01.00` 构建和 `03.01.02` 构建放在不同的文件夹里。

## `merge.py` 的检查内容

只要下列任一检查失败，`merge.py` 就会报错退出，不写入任何内容：

1. **输出文件夹。** `--out` 路径不得已存在，也不得是链接。
2. **输入。** 文件必须恰好是 `107,820,261` 字节，并与尼康的 SHA-256 一致。其他机型、其他版本或被改动的文件都会被拒绝。**备份或已改的 3.01 文件在这里不能使用。**
3. **密钥。** 解码后的文件必须与尼康的 SHA-256 一致，且每个密钥都必须正确。任何一个密钥错误都会停止构建。
4. **改动库。** `scripts/library/library.json` 必须与 `scripts/merge.py` 中保存的哈希一致。
5. **每个功能文件。** `scripts/library/features/` 中的每个文件都必须与保存的哈希、功能名称、记录数量和范围限制一致。
6. **互不重叠。** 所有改动与版本字段必须落在互不相交的字节范围内。
7. **结果。** 内存中完成的文件必须具有该目标预期的确切大小与 SHA-256。这项检查在创建输出文件夹之前进行。
8. **读回。** 写入后，`merge.py` 会从磁盘读回文件并再次核对哈希，然后才写出 `receipt.json`。

<!-- zf:counts -->
本版本包含 3,683 条改动记录、共 6,513,933 字节，分布在 40 个功能文件中。
<!-- /zf:counts -->

## 核对结果

<!-- zf:hashes -->
| 文件 | SHA-256 |
| --- | --- |
| 尼康的 `Z_f_0301.bin` | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| `build/03.01.00/Z_f_0301.bin` | `5765076f35028f4263949daac3bcc1ba321844baeddb8d2601e3912fe5e7ac26` |
| `build/03.01.02/Z_f_0301.bin` | `600169a8bdbf4f722474d56c2aa9eabfaf72c495736746015fc46483d26b9a69` |
<!-- /zf:hashes -->

核对单个文件：

```sh
shasum -a 256 build/03.01.02/Z_f_0301.bin      # macOS
sha256sum build/03.01.02/Z_f_0301.bin          # Linux
```

如果两个目标都已构建，且尼康原始文件在仓库文件夹中，可用 [RELEASE-HASHES.txt](../RELEASE-HASHES.txt) 一条命令核对全部三个文件：

```sh
python3 scripts/merge.py --check-hashes          # macOS / Linux / Windows
shasum -a 256 -c RELEASE-HASHES.txt             # macOS
```

## 零密钥内置的密钥验证（`scripts/library/package.py`）

构建前可以离线检查你的密钥（不存储、不打印任何密钥内容，仅输出 `KEY PASS` 或 `KEY FAIL`）：

```sh
python3 scripts/library/package.py --stock Z_f_0301.bin --key-json /path/to/zf-c301-key.json
# 或使用 stream + K8：
python3 scripts/library/package.py --stock Z_f_0301.bin --stream /path/to/stream.bin --k8 /path/to/k8.bin
```

在 Windows PowerShell 中：

```powershell
.\scripts\build-windows.ps1 -Stock Z_f_0301.bin -ValidateKey -KeyJson C:\keys\zf-c301-key.json
```

## 把文件放到存储卡上

`merge.py` 从不向存储卡写入。请自己复制文件，然后按尼康官方更新的方式，通过相机自己的菜单更新。

在 macOS 上，请不带额外元数据地复制，再删除所有 `._` 文件。这些文件属于 macOS，可能让相机出错。

```sh
cp -X build/03.01.02/Z_f_0301.bin /Volumes/YOURCARD/
find /Volumes/YOURCARD -name '._*' -delete
```

请把 `YOURCARD` 换成你的存储卡名称。在 Windows 和 Linux 上，直接复制即可。文件必须命名为 `Z_f_0301.bin`，放在存储卡的根目录。

开始更新前，请从存储卡的 `FENESTRA/` 文件夹删除与内置功能重复的旧存储卡模块（`zf-afmodels.wlm`、`zf-battery.wlm`、`zf-anamorphic.wlm`、`zf-crop.wlm`、`zf-burst.wlm`、`zf-nraw.wlm`、`zf-prores.wlm`、`zf-prores-raw.wlm`、`zf-log.wlm`、`zf-focus-spoof.wlm`、`zf-shutter-shield.wlm`、`zf-shield.wlm`、`zf-keyboard.wlm`）。详见[需要删除的旧存储卡模块](install-and-flash.zh-CN.md#需要删除的旧存储卡模块)。

在相机中打开 **设定、固件版本**，从那里开始更新。请使用充满电的电池并拔下 USB。在相机提示完成之前，请勿关闭相机，也不要打开电池仓盖或存储卡仓盖。

## 退回原厂

请先完成[恢复尼康固件](recovery.zh-CN.md#恢复尼康固件)中的步骤。然后用同样的方法，从存储卡安装尼康未修改的 `Z_f_0301.bin`（`03.01.00`）。

如果相机拒绝尼康的文件，请使用 [USB 恢复](recovery.zh-CN.md#恢复尼康固件)。

这种退回方式尚未在相机上测试。

## 常见问题

| 提示 | 含义 |
| --- | --- |
| `<out> already exists, use --out with a new directory` | `merge.py` 从不覆盖。请删除旧文件夹，或给 `--out` 一个新路径。 |
| `expected the original 107,820,261-byte Nikon Zf C3.01 file at ...` | 路径有误、文件不完整，或它不是尼康的 Zf C 3.01 文件。 |
| `expected the original Nikon Zf C3.01 package, SHA-256 bfc1ef4e...` | 大小正确，但内容不是尼康未修改的下载文件。请重新下载。 |
| `release index changed, download a fresh copy` 或 `<feature> changed, download a fresh copy` | `scripts/library/` 中的文件被改动或损坏。请重新解压一份干净的发布包。 |
| `your own keys are required: ...` | 请加上 `--key-json 文件`，或 `--stream 文件` 和 `--k8 文件`。 |
| `KEY FAIL: ...` | 密钥错误，或密钥文件不完整。没有写入任何内容。 |
| `No AES library found ...` | 这不是错误。构建会用纯 Python 继续，需要几分钟。如需加快，请安装 `cryptography`：`python3 -m pip install cryptography`。 |
| Windows：`running scripts is disabled on this system` | 请改用 `scripts\build-windows.bat`（选项相同），或直接运行 `py -3 scripts\merge.py`。 |
| `file readback failed, discard this output` | 写出的文件读回后不一致。请删除输出文件夹并检查磁盘。 |
| `overlapping patch ranges` 或 `update hash mismatch` | 内部检查失败。请勿使用输出，重新解压干净的发布包后再试。 |
