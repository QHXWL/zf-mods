<p align="right"><a href="building.md"><b>English</b></a> | 简体中文</p>

# 构建与主机测试

当前版本：固件 **03.01.06**（B-HWFIX2-r1），由 zf-mods library 从你自己的 stock 文件构建。Library 构建（`tools/firmware/library/build.py`）是当前唯一构建路线。构建/验证/测试仅需 Python 3 标准库。

## 1. 输入（自备；仓库不含任何密钥材料）

| 输入 | 标识 |
| --- | --- |
| Stock package `Z_f_0301.bin` | 107,820,261 B，SHA-256 `bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6` |
| Stock EG `eg2110_030100.bi`（仅 EG 路线） | SHA-256 `0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8` |
| XOR stream（`--stream`）/ digest suffix（`--k8`，8 B） | 你的私有密钥材料，仅以 CLI 路径传入 |

本仓库不包含 stock 固件、stream、digest suffix 或任何其他密钥材料。package/EG 哈希不符时构建器会拒绝。

## 2. 构建 mod package（03.01.06）

在 `tools/firmware/library/` 下运行：

```sh
python3 build.py --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out out
```

输出 `out/Z_f_0301.bin`、`out/zf-c301-mod-03.01.06.eg.bin`、`out/receipt.json`（`camera_tested: false`）；`--out` 目录必须不存在。参考标识：EG `69aa2e7132954d1f1fe57ba67238026a49c545f9a38e4be916ddb82af4556c16`，package `94e8e2fb660d840c988bdc2eb64903cde59e6a8248e86c64cc0e272929cf4851`。仅构建 EG：`python3 build.py --stock-eg eg2110_030100.bi --out out-eg`。

## 3. 版本规则与回退路径

相机只安装**高于**当前安装版本的固件。默认版本为 `03.01.06`；`--version 03.01.06` 可逐字节复现参考 EG。装入 mod 构建后相机拒绝任何更低版本——包括 Nikon 原厂 3.01——因此**在刷入任何 mod 构建之前**先构建回退包：

```sh
python3 build.py --restore-stock --version 03.01.07 --stock-package Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin --out restore
```

这会生成 03.01.07 的 stock 固件，相机可接受它覆盖 03.01.06（参考 package `b2dae73f03fe4a98f7abc15afdd5fe6138ef90f73b34c4734554c159a4492bf4`）。该回退包未在相机上试过。任何刷机决定前都应先留好此文件。

## 4. 验证与测试

```sh
python3 verify.py --stock-eg eg2110_030100.bi --image out/zf-c301-mod-03.01.06.eg.bin --package out/Z_f_0301.bin --stream zf-body-stream.bin --k8 zf-digest-suffix.bin
ZF_STOCK_EG=eg2110_030100.bi ZF_STOCK_PACKAGE=Z_f_0301.bin ZF_STREAM=zf-body-stream.bin ZF_K8=zf-digest-suffix.bin python3 tests/test_library.py
```

`verify.py` 是独立检查器（不使用 `build.py` 的 applier）：每个变更字节恰被声明一次、无声明字节缺失、CRC 残差为 0、package digest 与所携带 image 均校验。可选的 `ZF_V2_EG` 用已知 Fenestra v2 image 验证打包步骤。当前状态：`verify.py` PASS，unit tests OK。

## 5. Maintainer 路线：重新生成 features（numpy）

`build.py`/`verify.py` 从不需要 numpy；只有 `maint/extract.py` 需要。用 venv：`python3 -m venv .venv && .venv/bin/pip install numpy`，然后 `.venv/bin/python maint/extract.py --zf-fw <tree> --reference <new merge8 EG>` 根据 reference image 与开发历史重新生成 `features/*.json` + `library.json`。见[工作原理](how-it-works.zh-CN.md)。

## 6. 卡 staging 安全

Staging 独立于安装，且 staging **不是**安装证据：(1) 私下备份卡上已有的 `FENESTRA`，保留无关目录；(2) 用 `COPYFILE_DISABLE=1 cp -X` 拷贝，删除 AppleDouble（`._*`）文件；(3) 源与卡上 SHA-256 双向核对，`sync` 后 eject。`out/Z_f_0301.bin` 放在卡根目录，与 `FENESTRA/` 中的 `.wlm` modules 分开。刷机需要单独的明确决定与恢复计划——先读[恢复](RECOVERY.md)与[已知限制](known-limits.zh-CN.md)。

## 7. 历史 toolkit 路线（已取代）

`toolkit/patch.py` presets（例如 `fenestra-v2-compose-final`，EG `03.01.02`）仍保留在仓库中作为历史研究路线。它们不是当前默认路线，也不能构建 03.01.06。
