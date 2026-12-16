<p align="right"><a href="building.md">English</a> | <b>简体中文</b></p>

# 构建固件更新包

> [!CAUTION]
> **v0.3.0 尚未在实体尼康 Zf 上完成固件识别、刷写或实测。**
> 若固件更新在启动早期失败，相机可能无法在无尼康售后的情况下自行恢复。本页说明如何离线构建与校验更新文件。请妥善备份你的原厂尼康固件下载文件及存储卡数据。

`merge.py` 是一个在本地运行的离线命令行工具。它读取你自备的未修改尼康官方 Zf C 3.01 更新文件（`Z_f_0301.bin`），应用 `tools/firmware/library/` 中的 22 组相对差异文件，核验结果后输出到全新目录。整个过程不会联网，也不会向任何地方上传数据。

## 准备工作

- **尼康官方 Zf C 3.01 固件文件** `Z_f_0301.bin`，保持原厂未修改（`107,820,261` 字节，SHA-256 为 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6`）。
- **Python 3.9 或更高版本。**`merge.py` 仅使用 Python 标准库，不需要 `venv`、`pip`、编译器或额外密钥文件。
- 每个构建目标约需 250 MB 可用磁盘空间。

## 构建更新文件

在仓库根目录（或解压后的发布目录）中，将未修改的 `Z_f_0301.bin` 放在 `merge.py` 旁并运行：

```sh
python3 merge.py Z_f_0301.bin
```

你也可以传入任意路径、指定另一个版本目标或自定义输出目录：

```sh
python3 merge.py /path/to/Z_f_0301.bin --version 03.01.01 --out build/03.01.01
```

- `stock`（位置参数，可选，默认为当前目录下的 `Z_f_0301.bin`）：你的未修改原厂文件，脚本不会改写它。
- `--version`（`03.01.01` 或 `03.01.00`，默认 `03.01.01`）：写入更新包的内部 EG 版本号。
- `--out`（可选，默认 `build/<version>`）：新的输出目录。如果目录已存在，`merge.py` 会直接拒绝写入。

构建成功后，`merge.py` 会打印四行状态信息，并在输出目录中生成两个文件：

```text
Nikon Zf C3.01 | v0.3.0 | 03.01.01 | 22 features
SHA-256 05fe1f7cbee1624e500227858253c88be419893f1266f3a2d1795baa7ffe5026
Verified build/03.01.01/Z_f_0301.bin
Experimental. Camera acceptance and installation are unverified.
```

| 文件 | 说明 |
| --- | --- |
| `Z_f_0301.bin` | 构建好的固件更新包（`107,820,261` 字节） |
| `receipt.json` | 构建回执：包含 `release`、`version`、`stock_sha256`、`package_sha256`、`bytes`、22 个 `features` 编号及 `"camera_tested": false` |

## 选择 `03.01.01` 还是 `03.01.00`

两个版本目标包含完全相同的 22 组功能。尼康更新菜单只接受版本号与当前机身不同的文件：

- **相机当前为原厂 C 3.01（`03.01.00`）：**构建默认的 **`03.01.01`**。
- **相机当前已运行 `03.01.01` 修改版：**构建 **`03.01.00`**：

```sh
python3 merge.py Z_f_0301.bin --version 03.01.00
```

请务必将原厂 `Z_f_0301.bin` 与 `build/03.01.01/Z_f_0301.bin`、`build/03.01.00/Z_f_0301.bin` 分开存放，三者文件名相同。

## `merge.py` 的校验与拒绝条件

以下任意检查未通过时，`merge.py` 会直接报错退出，不写入结果：

1. **输出目录已存在。**`--out` 路径不能已存在或是符号链接。
2. **输入大小与 SHA-256。**输入文件必须严格为 `107,820,261` 字节且与尼康原厂 Zf C 3.01 哈希一致；其他机型、版本或已改文件一律拒绝。
3. **固定差异库索引。**`tools/firmware/library/library.json` 必须匹配 `merge.py` 中固定的 SHA-256。
4. **全部 22 组功能文件。**`tools/firmware/library/features/*.json` 均需匹配固定 SHA-256、功能 ID、记录数与有效操作范围。
5. **写入区间无重叠。**全部功能记录与版本特定字段覆盖的字节范围必须互不重叠。
6. **预期输出 SHA-256。**在创建输出目录之前，内存中的合成结果就必须精确匹配所选目标（`03.01.01` 或 `03.01.00`）的字节数与 SHA-256。
7. **磁盘回读校验。**写入 `Z_f_0301.bin` 后，`merge.py` 会重新从磁盘读回并复核 SHA-256，通过后才写入 `receipt.json`。

说明：`merge.py` 负责校验原厂输入哈希、锁定差异库哈希与最终输出哈希；逐条原像校验与更深入的结构分析位于维护者工具（`build.py`、`verify.py`、`run_all_validations.py`）中，详见 [tools/firmware/library/README.md](../tools/firmware/library/README.md)。

## 核对构建结果

相同的原厂文件在任何电脑上都会生成逐字节一致的输出。基于尼康官方 Zf C 3.01 下载文件构建的 SHA-256 如下：

| 文件 | SHA-256 |
| --- | --- |
| 原厂 `Z_f_0301.bin` | `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| `build/03.01.01/Z_f_0301.bin` | `05fe1f7cbee1624e500227858253c88be419893f1266f3a2d1795baa7ffe5026` |
| `build/03.01.00/Z_f_0301.bin` | `93039afa485bad01de17f2032f8c94906335e6af893aee85ef150ce569886bcb` |

手动核对单个文件：

```sh
shasum -a 256 build/03.01.01/Z_f_0301.bin      # macOS
sha256sum build/03.01.01/Z_f_0301.bin          # Linux
```

如果你**同时构建了两个目标**（`03.01.01` 与 `03.01.00`），且原厂 `Z_f_0301.bin` 位于仓库根目录，可使用 [RELEASE-HASHES.txt](../RELEASE-HASHES.txt) 一次性核验全部三个文件：

```sh
shasum -a 256 -c RELEASE-HASHES.txt
```

运行合并脚本自带单元测试（覆盖坏输入、防篡改与双版本构建）：

```sh
ZF_STOCK_PACKAGE=/path/to/Z_f_0301.bin python3 -B tools/firmware/library/tests/test_merge.py -v
```

## 退回原厂固件

若相机运行 `03.01.01` 构建，尼康官方未修改的 `Z_f_0301.bin`（`03.01.00`）因版本号不同，设计上可通过**设定菜单 → 固件版本**直接装回。若相机运行修改版 `03.01.00`，请先交替更新至 `03.01.01`，再装回原厂 `03.01.00`。

v0.3.0 的退回原厂流程尚未在实体 Zf 上实测。

## 常见报错排查

| 报错信息 | 含义与处理 |
| --- | --- |
| `<out> already exists, use --out with a new directory` | `merge.py` 不会覆盖已有目录。请手动删除旧目录或用 `--out` 指定新目录。 |
| `expected the original 107,820,261-byte Nikon Zf C3.01 file at ...` | 路径错误、文件下载不完整，或不是尼康 Zf C 3.01 更新文件。 |
| `expected the original Nikon Zf C3.01 package, SHA-256 bfc1ef4e...` | 文件大小一致但内容不是未修改的原厂 C 3.01 包（例如误传入了已修改的包）。 |
| `release index changed, download a fresh copy` 或 `<feature> changed, download a fresh copy` | `tools/firmware/library/` 中有文件被修改或损坏，请重新解压干净的发布包。 |
| `file readback failed, discard this output` | 写盘后回读校验不一致（存储或 I/O 异常），请删除输出目录并检查磁盘。 |
| `overlapping patch ranges` 或 `update hash mismatch` | 内部完整性检查失败，请勿使用任何输出；重新获取干净副本，若仍复现请提交 issue。 |
