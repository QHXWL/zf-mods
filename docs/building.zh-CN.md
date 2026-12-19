<p align="right"><a href="building.md">English</a> | <b>简体中文</b></p>

# 构建更新文件

> [!CAUTION]
> **这是实验性固件，目前只有作者自己的 Zf 运行过它。**
> 固件更新如果在启动早期失败，可能使相机失效，目前没有已知的办法在不联系尼康售后的情况下恢复。请保留尼康原始下载文件，并备份存储卡上的全部内容。

`merge.py` 在你的电脑上运行。它读取你自己未修改的尼康官方 Zf C 3.01 更新文件，应用 `tools/firmware/library/` 中的改动，检查结果，并把新的更新文件写入一个新文件夹。它不下载任何内容，也不发送任何内容。

## 准备工作

- **尼康官方 Zf C 3.01 更新文件** `Z_f_0301.bin`，保持尼康发布时的原样，未经修改。大小为 `107,820,261` 字节，SHA-256 为 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`。
- **Python 3.9 或更新版本。** `merge.py` 只使用 Python 标准库，不需要虚拟环境、编译器或密钥文件。
- 每个要构建的目标约需 250 MB 可用磁盘空间。

## 构建更新文件

把未修改的 `Z_f_0301.bin` 放在 `merge.py` 旁边，运行：

```sh
python3 merge.py Z_f_0301.bin --all
shasum -a 256 -c RELEASE-HASHES.txt
```

第一条命令把两个目标分别构建到 `build/03.01.00` 和 `build/03.01.02`。第二条命令用 [RELEASE-HASHES.txt](../RELEASE-HASHES.txt) 核对尼康原始文件和两个结果（Linux 上用 `sha256sum -c`）。每一行都必须显示 `OK`，这就是全部检查，无需其他测试。只构建一个目标时，使用 `--version`：

```sh
python3 merge.py Z_f_0301.bin --version 03.01.02
```

你也可以指定路径、选择目标或为输出命名文件夹：

```sh
python3 merge.py /path/to/Z_f_0301.bin --version 03.01.02 --out build/03.01.02
```

- `stock`（可选）：你未修改的尼康文件，默认是当前文件夹中的 `Z_f_0301.bin`。它永远不会被改动。
- `--version`：更新目标，`03.01.00` 或 `03.01.02`，默认是 `03.01.02`。
- `--out`（可选）：输出用的新文件夹，默认是 `build/<版本>`。`merge.py` 拒绝写入已存在的文件夹。

构建成功时，`merge.py` 会打印简短摘要并写出两个文件：

<!-- zf:output -->
```text
Nikon Zf C3.01 | v0.5.0 | 03.01.02 | 24 features
SHA-256 c279ca8ae15ffed25d6c9af35c5d049dc3ce0fa8113f7b99cdf7e2b4bb762984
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

两个目标的功能完全相同，只有版本号不同。`03.01.02` 是常规选择；`03.01.00` 用于覆盖安装到已经运行 `03.01.02` 的相机上（作者的相机接受了较低的版本号）。尼康更新菜单如何对待与相机当前版本号相同的文件，目前未经证实，这里不作任何断言。

- **相机运行尼康原厂 `03.01.00`：** 构建 `03.01.02`。
- **相机已运行 `03.01.02` 构建：** 构建 `03.01.00`，用于覆盖安装。

```sh
python3 merge.py Z_f_0301.bin --version 03.01.00
```

所有构建的文件名都是 `Z_f_0301.bin`。请把尼康原始文件、`03.01.00` 构建和 `03.01.02` 构建放在不同的文件夹里。

## `merge.py` 的检查内容

只要下列任一检查失败，`merge.py` 就会报错退出，不写入任何内容：

1. **输出文件夹。** `--out` 路径不得已存在，也不得是链接。
2. **输入。** 文件必须恰好是 `107,820,261` 字节，并与尼康的 SHA-256 一致。其他机型、其他版本或被改动的文件都会被拒绝。
3. **改动库。** `tools/firmware/library/library.json` 必须与 `merge.py` 中保存的哈希一致。
4. **每个功能文件。** `tools/firmware/library/features/` 中的每个文件都必须与保存的哈希、功能名称、记录数量和范围限制一致。
5. **互不重叠。** 所有改动与版本字段必须落在互不相交的字节范围内。
6. **结果。** 内存中完成的文件必须具有该目标预期的确切大小与 SHA-256。这项检查在创建输出文件夹之前进行。
7. **读回。** 写入后，`merge.py` 会从磁盘读回文件并再次核对哈希，然后才写出 `receipt.json`。

<!-- zf:counts -->
本版本包含 2,649 条改动记录、共 6,170,342 字节，分布在 24 个功能文件中。
<!-- /zf:counts -->

## 核对结果

相同的输入在任何电脑上都得到相同的输出。以尼康原始文件为输入，SHA-256 如下：

<!-- zf:hashes -->
| 文件 | SHA-256 |
| --- | --- |
| 尼康的 `Z_f_0301.bin` | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| `build/03.01.00/Z_f_0301.bin` | `5b6ee78c24c8b49fa0fe5e547945281324be5372892c053e5efb93647f81dff8` |
| `build/03.01.02/Z_f_0301.bin` | `c279ca8ae15ffed25d6c9af35c5d049dc3ce0fa8113f7b99cdf7e2b4bb762984` |
<!-- /zf:hashes -->

核对单个文件：

```sh
shasum -a 256 build/03.01.02/Z_f_0301.bin      # macOS
sha256sum build/03.01.02/Z_f_0301.bin          # Linux
```

如果两个目标都已构建，且尼康原始文件在仓库文件夹中，可用 [RELEASE-HASHES.txt](../RELEASE-HASHES.txt) 一条命令核对全部三个文件：

```sh
shasum -a 256 -c RELEASE-HASHES.txt
```

## 把文件放到存储卡上

`merge.py` 从不向存储卡写入。请自己复制文件，然后按尼康官方更新的方式，通过相机自己的菜单更新。

在 macOS 上，请不带额外元数据地复制，再删除所有 `._` 文件。这些文件属于 macOS，可能让相机出错。

```sh
cp -X build/03.01.02/Z_f_0301.bin /Volumes/YOURCARD/
find /Volumes/YOURCARD -name '._*' -delete
```

请把 `YOURCARD` 换成你的存储卡名称。在 Windows 和 Linux 上，直接复制即可。文件必须命名为 `Z_f_0301.bin`，放在存储卡的根目录。

在相机中打开 **设定、固件版本**，从那里开始更新。

安装前，请从存储卡的 `FENESTRA/` 文件夹删除与内置功能重复的旧存储卡模块（`zf-afmodels.wlm`、`zf-battery.wlm`、`zf-anamorphic.wlm`、`zf-crop.wlm`、`zf-burst.wlm`、`zf-nraw.wlm`、`zf-prores.wlm`、`zf-prores-raw.wlm`、`zf-log.wlm`）。完整列表见 [README](../README.zh-CN.md#不要与本固件同用的存储卡模块)。

## 退回原厂

用同样的方法，从存储卡安装尼康未修改的 `Z_f_0301.bin`（`03.01.00`）。

先尝试安装尼康原厂文件。如果相机不接受，请先安装本固件的另一个目标，再安装尼康原厂文件。

这种退回方式尚未在相机上测试。

## 常见问题

| 提示 | 含义 |
| --- | --- |
| `<out> already exists, use --out with a new directory` | `merge.py` 从不覆盖。请删除旧文件夹，或给 `--out` 一个新路径。 |
| `expected the original 107,820,261-byte Nikon Zf C3.01 file at ...` | 路径有误、文件不完整，或它不是尼康的 Zf C 3.01 文件。 |
| `expected the original Nikon Zf C3.01 package, SHA-256 bfc1ef4e...` | 大小正确，但内容不是尼康未修改的下载文件。请重新下载。 |
| `release index changed, download a fresh copy` 或 `<feature> changed, download a fresh copy` | `tools/firmware/library/` 中的文件被改动或损坏。请重新解压一份干净的发布包。 |
| `file readback failed, discard this output` | 写出的文件读回后不一致。请删除输出文件夹并检查磁盘。 |
| `overlapping patch ranges` 或 `update hash mismatch` | 内部检查失败。请勿使用输出，重新解压干净的发布包；若再次出现，请提交 issue。 |
