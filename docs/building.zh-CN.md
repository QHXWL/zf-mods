<p align="right"><a href="building.md">English</a> | <b>简体中文</b></p>

# 从源码构建与主机测试

`zf-mods` 中的每个模块均基于公开的 [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra) SDK（`v0.1.0-2-g67ca45f`，commit `67ca45f`，目标 `zf-c301`）从源码构建。本仓库不包含任何尼康固件，也不包含 Fenestra SDK 头文件。

---

## 1. 环境要求

- **AArch64 交叉编译工具链：** `aarch64-linux-gnu-gcc`（GCC 13+）与 GNU `binutils` 2.42（`aarch64-linux-gnu-ld`、`objcopy`、`nm`、`readelf`）。
- **Python 3.10+** 及 `capstone`（用于零浮点/SIMD 指令审计）。
- **主机 C 编译器（`cc`）：** 支持 ASan/UBSan，用于运行独立主机单元测试。
- **Fenestra SDK 源码：** 检出 [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra) 的 `67ca45f`（`v0.1.0-2-g67ca45f`）。
- **已解密的 Zf C 3.01 EG 载荷：** 重新生成 EL1 空洞载荷或通过 `--eg /path/to/zf-c301.eg.bin` 校验原厂特征码时需要提供。

> `--eg` 接收你自己从官方固件中提取并解密的 Zf C 3.01 EG 载荷；本仓库不包含任何尼康固件。

---

## 2. 构建 5 个视频 / Log / 变形宽银幕模块

`modules/` 下的 5 个视频/色彩/变形模块（`zf-prores`、`zf-prores-raw`、`zf-nraw`、`zf-log`、`zf-anamorphic`）共用 `modules/common/` 并通过 `suite_build.py` 构建：

```sh
# 1.（可选）使用你自己的已解密 EG 重新生成模块 EL1 空洞载荷头文件
python3 modules/<id>/generate_payload.py --eg /path/to/zf-c301.eg.bin

# 2. 构建并执行全部 6 项安全审计（零重定位、entry_abi=1、零 FP/SIMD、空洞全零、原厂特征码、字体字形）
python3 modules/common/suite_build.py \
  modules/<id>/module.c \
  --id <id> \
  --fenestra /path/to/Fenestra \
  --eg /path/to/zf-c301.eg.bin \
  --output-dir build/<id>
```

*（构建 `zf-anamorphic` 时，主源文件请传 `modules/zf-anamorphic/zf_anamorphic.c`。）*

### 运行视频套件单元测试
```sh
python3 -m unittest discover -s modules/<id> -p "test_*.py" -v
```

---

## 3. 构建 6 个独立照片 / 机身模块

每个独立模块（`zf-topscreen`、`zf-burst`、`zf-crop`、`zf-battery`、`zf-overheat`、`zf-focus-spoof`）在 `modules/<id>/` 下完全自包含：

```sh
# 1. 校验原厂绑定特征码（视模块而定）
python3 modules/<id>/tools/verify_pins.py --eg /path/to/zf-c301.eg.bin

# 2. 复制到 Fenestra SDK 目录并编译生成 <id>.wlm
mkdir -p /path/to/Fenestra/modules/<id>
cp -R modules/<id>/src/* /path/to/Fenestra/modules/<id>/
python3 /path/to/Fenestra/host/build_sdk_module.py \
  /path/to/Fenestra/modules/<id>/module.c \
  --id <id> \
  --target zf-c301 \
  --optimize s \
  --output-dir build/<id>
```

### 运行主机单元测试（无需相机或模拟器）
```sh
cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined \
  -Imodules/<id>/src modules/<id>/tests/test_*.c -o /tmp/test_<id> && /tmp/test_<id>
```

---

## 4. 强制构建安全审计（6 项门禁）

`zf-mods` 发布的每个 `.wlm` 资产都必须通过以下全部 6 项检查：

1. **模块 ID 与文件名：** 长度 `1..15`，仅限 `[a-z0-9-]`，不含任何 Zf 字体禁用字符。
2. **ABI 与重定位：** `entry_abi == 1` 且 `preflight.relocations == 0`。
3. **零 FP/SIMD：** 使用 Capstone 对 EL0 `module.elf` 与 EL1 空洞二进制逐条反汇编，确认零浮点/NEON 指令。
4. **独立全零空洞：** 声明的 DRAM 空洞按 4 KiB 页对齐，与所有其他模块无重叠，且在原厂 Zf C 3.01 中全零。
5. **原厂特征码与段边界安全：** 每条 `.text`（`0x40200000..0x41646FFF`）与 `.data`（`0x0A02808000..0x0A02BC5FFF`）补丁均匹配原厂固件，绝不写入 XIP `.rodata` 或 RTOS RO 保护页（`0x0A02BC6000..0x0A02BC9000`）。
6. **UI 字体与协议校验：** UI 字符串不含禁用字形；每条 `FX_UI_PUT` 均设置 `abi = FX_PLATFORM_ABI` 与 `bytes = sizeof(FxUiControl)`。
