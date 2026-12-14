<p align="right"><a href="building.md"><b>English</b></a> | 简体中文</p>

# 构建与主机测试

当前版本：固件 **`03.01.01` / `03.01.00` 交替版本**（`B-HWFIX5-r1`），由 `zf-mods` library（`tools/firmware/library/build.py`）从你自己的 stock 文件构建。Library 构建是当前唯一构建路线。构建/验证/校验套件/测试仅需 Python 3 标准库。

## 1. 输入（自备；仓库不含任何密钥材料）

| 输入 | 标识 |
| --- | --- |
| Stock package `Z_f_0301.bin` | `107,820,261 B`，SHA-256 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| Stock EG `eg2110_030100.bi`（仅 EG 路线） | `79,144,343 B`，SHA-256 `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8` |
| XOR stream（`--stream`）/ digest suffix（`--k8`，8 B） | 你的私有密钥材料，仅以 CLI 路径传入 |

本仓库不包含 stock 固件、stream、digest suffix 或任何其他密钥材料。package/EG 哈希不符时构建器会拒绝。

## 2. 构建 mod package（`03.01.01` / `03.01.00`）

在 `tools/firmware/library/` 下运行：

```sh
python3 build.py --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
```

`build.py` 默认使用 `--version auto`，首次运行输出 `03.01.01`，此后通过 git 忽略的 `local/.last_version` 在 `03.01.01` 与 `03.01.00` 之间自动交替（传入 `--no-record-version` 可跳过更新 `local/.last_version`）。`--out` 目录必须不存在。

- **首次构建（`03.01.01`）：** 输出 `out/Z_f_0301.bin`、`out/zf-c301-mod-03.01.01.eg.bin`、`out/receipt.json`（`camera_tested: false`）。参考 `B-HWFIX5-r1`（`1,530` 处 patch，`22` 项功能）：EG `5a0c778a4ab20bd51248271f9d94cb1b4f21cfca35e65d641e4db63e3dd64f26`，package `2acdca846124f12d0219219568175e70c5c63800931ff37d85a6f63999e2771b`。
- **交替构建（`03.01.00`）：** 下一次 `auto` 运行（或 `--version 03.01.00`）输出 `out/zf-c301-mod-03.01.00.eg.bin` 与 `out/Z_f_0301.bin`。参考 `03.01.00` EG：`9bef738b7bf34b0b728260648f7163abe9435db53b7d122956d641d95bf38770`，package `be4bd100d3141380a525d1b83b7dc0bbad03f75e304c530a188b11f4066ede2f`。
- **仅构建 EG：** `python3 build.py --stock-eg eg2110_030100.bi --out out-eg`。

## 3. 版本规则与回退路径

`00-platform` 将两处 EG 更新版本检查门（`0x40FE9224` 与 `0x40FE9324`）从 `strcmp(file, installed) > 0` 修补为 `strcmp(file, installed) != 0`。

- Stock `03.01.00` 相机只接受高于 `03.01.00` 的版本，因此 `build.py --version auto` 首次使用 `03.01.01`。
- 装入 modded `03.01.01` 后，已修补的版本门接受任何 `!= 03.01.01` 的版本——因此后续 mod 构建会通过 `local/.last_version` 在 `03.01.00` <-> `03.01.01` 之间自动交替（`--no-record-version` 可跳过更新）。
- **恢复到原厂固件：**
  - 当相机安装的是 **`03.01.01`** 时，它可直接接受未修改的 Nikon 官方 `Z_f_0301.bin`（`03.01.00`），无需额外提升版本的 stock-restore 包。
  - 当相机安装的是 modded **`03.01.00`** 时，构建一个 `03.01.01` 的 stock-restore 包（或先刷入一个 `03.01.01` mod 构建，再刷官方 `03.01.00`）：

```sh
python3 build.py --restore-stock --version 03.01.01 --no-record-version --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out restore
```

## 4. 验证与测试

```sh
python3 verify.py --stock-eg eg2110_030100.bi --image out/zf-c301-mod-03.01.01.eg.bin --package out/Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin
python3 validation/run_all_validations.py --stock-eg eg2110_030100.bi --candidate-eg out/zf-c301-mod-03.01.01.eg.bin
ZF_STOCK_EG=eg2110_030100.bi ZF_STOCK_PACKAGE=Z_f_0301.bin ZF_STREAM=zf-body-stream.bin ZF_K8=zf-digest-suffix.bin python3 tests/test_library.py
```

`verify.py` 是独立检查器（不使用 `build.py` 的 applier）：每个变更字节恰被声明一次、无声明字节缺失、CRC 残差为 0、package digest 与所携带 image 均校验。可选的 `ZF_V2_EG` 用已知 Fenestra v2 image 验证打包步骤。当前状态：`verify.py` PASS，`validation/run_all_validations.py` 在含 library + package-seal 输入时 `89/89`（`53` 独立检查，仅 package seal 时 `61`），unit tests OK。

## 5. Maintainer 路线：重新生成 features（numpy）

`build.py`/`verify.py` 从不需要 numpy；只有 `maint/extract.py` 需要。用 venv：`python3 -m venv .venv && .venv/bin/pip install numpy`，然后 `.venv/bin/python maint/extract.py --zf-fw <tree> --reference <new merge8 EG>` 根据 reference image 与开发历史重新生成 `features/*.json` + `library.json`。见[工作原理](how-it-works.zh-CN.md)。

## 6. 卡 staging 安全

Staging 独立于安装，且 staging **不是**安装证据：(1) 私下备份卡上已有的 `FENESTRA`，保留无关目录，且任何经单独授权的固件更新前请使用不含 `/FENESTRA/*.wlm` 的干净卡（并断电重启）；(2) 用 `COPYFILE_DISABLE=1 cp -X` 拷贝，删除 AppleDouble（`._*`）文件；(3) 源与卡上 SHA-256 双向核对，`sync` 后 eject。`out/Z_f_0301.bin` 放在卡根目录，与 `FENESTRA/` 中的 `.wlm` modules 分开。刷机需要单独的明确决定与恢复计划——先读上文第 3 节与[已知限制](known-limits.zh-CN.md)。

## 7. 历史 toolkit 路线（已取代）

`toolkit/patch.py` presets（例如 `fenestra-v2-compose-final`，EG `03.01.02`）仍保留在仓库中作为历史研究路线。它们不是当前默认路线，也不能构建 `03.01.01` / `03.01.00`（`B-HWFIX5-r1`）。
