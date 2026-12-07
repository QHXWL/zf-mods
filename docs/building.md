<p align="right"><b>English</b> | <a href="building.zh-CN.md">简体中文</a></p>

# Building & Host Tests

Every module in `zf-mods` is built from source against the public [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra) SDK (`v0.1.0-2-g67ca45f`, commit `67ca45f`, target `zf-c301`). No Nikon firmware and no Fenestra SDK headers are included in this repository.

---

## 1. Prerequisites

- **AArch64 bare-metal / Linux-GNU cross toolchain:** `aarch64-linux-gnu-gcc` (GCC 13+) and GNU `binutils` 2.42 (`aarch64-linux-gnu-ld`, `objcopy`, `nm`, `readelf`).
- **Python 3.10+** with `capstone` installed (for zero-FP/SIMD instruction verification).
- **Host C compiler (`cc`)** with ASan/UBSan support for standalone host unit tests.
- **Fenestra SDK checkout:** Clone [WonderLantern/Fenestra](https://github.com/WonderLantern/Fenestra) at commit `67ca45f` (`v0.1.0-2-g67ca45f`).
- **Decrypted Zf C 3.01 EG payload:** Required when regenerating EL1 cave payloads or verifying stock preimages via `--eg /path/to/zf-c301.eg.bin`.

> `--eg` takes a decrypted Zf C 3.01 EG payload that you extracted from your own firmware; no Nikon firmware is included here.

---

## 2. Building the 5 Video / Log / Anamorphic Modules

Each of the 5 modules under `modules/` (`zf-prores`, `zf-prores-raw`, `zf-nraw`, `zf-log`, `zf-anamorphic`) shares `modules/common/` and builds through `suite_build.py`:

```sh
# 1. (Optional) Regenerate a module's EL1 cave payload header against your decrypted EG
python3 modules/<id>/generate_payload.py --eg /path/to/zf-c301.eg.bin

# 2. Build and run all 6 safety gates (relocations=0, entry_abi=1, zero FP/SIMD, cave zero-ness, preimages, ZF_FONT)
python3 modules/common/suite_build.py \
  modules/<id>/module.c \
  --id <id> \
  --fenestra /path/to/Fenestra \
  --eg /path/to/zf-c301.eg.bin \
  --output-dir build/<id>
```

*(For `zf-anamorphic`, pass `modules/zf-anamorphic/zf_anamorphic.c` as the primary source.)*

### Running the Video Suite Unit Tests
```sh
python3 -m unittest discover -s modules/<id> -p "test_*.py" -v
```

---

## 3. Building the 6 Standalone Photo / Body Modules

Each standalone module (`zf-topscreen`, `zf-burst`, `zf-crop`, `zf-battery`, `zf-overheat`, `zf-focus-spoof`) is completely self-contained under `modules/<id>/`:

```sh
# 1. Verify stock pins / generate payload (where applicable)
python3 modules/<id>/tools/verify_pins.py --eg /path/to/zf-c301.eg.bin

# 2. Copy into your Fenestra SDK checkout and compile to <id>.wlm
mkdir -p /path/to/Fenestra/modules/<id>
cp -R modules/<id>/src/* /path/to/Fenestra/modules/<id>/
python3 /path/to/Fenestra/host/build_sdk_module.py \
  /path/to/Fenestra/modules/<id>/module.c \
  --id <id> \
  --target zf-c301 \
  --optimize s \
  --output-dir build/<id>
```

### Running Host Unit Tests (No Camera or Emulator Required)
```sh
cc -std=c11 -Wall -Wextra -Werror -fsanitize=address,undefined \
  -Imodules/<id>/src modules/<id>/tests/test_*.c -o /tmp/test_<id> && /tmp/test_<id>
```

---

## 4. Mandatory Build Verification Gates

Every `.wlm` release asset in `zf-mods` must pass all 6 checks before staging:

1. **Module ID & filename:** `1 <= len(id) <= 15`, `[a-z0-9-]` only, zero banned Zf UI font glyphs.
2. **ABI & Relocations:** `entry_abi == 1`, `preflight.relocations == 0`.
3. **Zero FP/SIMD:** Capstone disassembly of every instruction in both EL0 `module.elf` and EL1 cave binaries confirms zero floating-point/NEON instructions.
4. **Disjoint Zero Cave:** Declared DRAM cave slice is page-aligned, non-overlapping with all other modules, and 100% zero in stock Zf C 3.01.
5. **Preimage & Segment Safety:** Every `.text` (`0x40200000..0x41646FFF`) and `.data` (`0x0A02808000..0x0A02BC5FFF`) patch matches stock Zf C 3.01 with zero writes to XIP `.rodata` or the RTOS RO-guard (`0x0A02BC6000..0x0A02BC9000`).
6. **UI Glyph & Wire Contract:** Zero banned glyphs in UI strings; every `FX_UI_PUT` sets `abi = FX_PLATFORM_ABI` and `bytes = sizeof(FxUiControl)`.
