# Windows Adaptation Guide for `ZfFirmwareRepacker` (`app/`)

<p align="center"><img src="../docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

This document records **every single point where the Windows build of `ZfFirmwareRepacker` must differ from macOS / Linux** to run reliably and self-contained on Windows 10/11 — covering:

1. **All modifications made and verified on Windows** (on top of `origin/main` `3c54648`) to fix crashes, High-DPI clipping, file-locking, paths, Explorer reveal, CJK font fallback, and SAPP USB serial handling.
2. **Remaining self-containment & CLI gaps** discovered during binary/runtime auditing.
3. **Baseline Windows-specific architecture** already required in `app/` (graphics, subsystem, packaging, SD card detection, SAPP USB stack, and CI).

> **Design constraint:** Zero UI/layout/view changes are required to adapt the Rust `eframe`/`egui` Porcelain Deck interface to Windows. All runtime fixes stay isolated to platform glue, startup setup, preferences persistence, SAPP guard/runner, and font fallback.

---

## 1. Modifications Made to Make the Windows App Work

Summary of the 7 modified files in `app/crates/zf-repacker-gui/src/`:

| File | Purpose of Windows Change |
|---|---|
| `src/main.rs` | Lock `wgpu` to DX12 + custom adapter selector with automatic Microsoft WARP (`DeviceType::Cpu`) fallback; clamp initial/min window size to work area on normal launches. |
| `src/platform.rs` | Add High-DPI work-area sizing (`SPI_GETWORKAREA` + `GetDpiForSystem`), Known Folder resolution (`FOLDERID_Documents`, `FOLDERID_RoamingAppData`), `normalize_tty()`, RAII `AwakeGuard`, fixed `explorer.exe /select` reveal, and SetupAPI `GUID_DEVINTERFACE_COMPORT` USB SAPP port detection. |
| `src/prefs.rs` | Normalize `~` expansion separators on Windows, add Known Folder / `LOCALAPPDATA` fallbacks for `prefs.json`, and implement atomic `MoveFileExW` writes with retry backoff. |
| `src/sapp_guard.rs` | Convert `Snapshot.file` from open `NamedTempFile` to `TempPath` (close write handle before child processes read it), normalize TTY comparison in `check_probe()`, and canonicalize `output_eg_path` comparison in `check_preflight()`. |
| `src/sapp_runner.rs` | Hold `platform::AwakeGuard` during all USB SAPP jobs and normalize `--tty` arguments. |
| `src/app.rs` | Default `sapp_backup_dir` to `platform::default_backup_dir()` instead of literal `"~/Documents/ZfSappBackups"`, and normalize TTY comparison in `probed()`. |
| `src/theme/locale.rs` | Add standard Windows CJK fallback fonts below the preferred fonts for English-only Windows installs. |

---

### 1.1 Graphics Backend: Prevent `0xC0000005` Crash in `atio6axx.dll` & Enable WARP Fallback

- **File:** `app/crates/zf-repacker-gui/src/main.rs`
- **Root cause on Windows:**
  - `Cargo.toml` enabled `wgpu` with `features = ["dx12"]` on Windows, **but Cargo features are additive**: `eframe` pulls in `egui-wgpu` / `wgpu` defaults, and `WgpuSetupCreateNew::default()` probes `Backends::PRIMARY | Backends::GL`.
  - On dual-GPU Windows laptops (tested on AMD Radeon 890M + NVIDIA RTX 5060), probing OpenGL/WGL loads AMD's OpenGL ICD (`atio6axx.dll`) and crashes immediately on startup with **`0xC0000005` (Access Violation)** before any window appears.
  - Conversely, on VMs / RDP sessions / headless CI runners with no hardware DX12 GPU, adapter selection must cleanly fall back to **Microsoft Basic Render Driver (WARP, `DeviceType::Cpu`)**.
- **Required Windows adaptation:**
  - Under `#[cfg(windows)]`, construct an explicit `eframe::egui_wgpu::WgpuSetupCreateNew`:
    - `instance_descriptor.backends = wgpu::Backends::from_env().unwrap_or(wgpu::Backends::DX12);`
    - `power_preference = wgpu::PowerPreference::from_env().unwrap_or(wgpu::PowerPreference::LowPower);` (prefers iGPU on hybrid laptops, avoiding unnecessary dGPU wake/switch bugs).
    - Provide `native_adapter_selector` filtering by `is_surface_supported(s)` and ranking:
      `IntegratedGpu -> DiscreteGpu -> VirtualGpu -> Cpu (WARP) -> Other`.
    - Support `ZF_FORCE_WARP=1` (ranks `Cpu` first) so software DX12 rendering can be tested deterministically on any machine.
- **Verified result:** Zero `atio6axx.dll`, `opengl32.dll`, `vulkan-1.dll`, or `nvoglv64.dll` loaded; only `d3d12.dll` + `dxgi.dll`; 24/24 native frames in `test-native-window.py` and `ZF_FORCE_WARP=1` both exit 0 with zero env vars required for normal users.

---

### 1.2 High-DPI Work-Area Window Sizing

- **Files:** `app/crates/zf-repacker-gui/src/main.rs`, `app/crates/zf-repacker-gui/src/platform.rs` (`initial_window_sizes`)
- **Root cause on Windows:**
  - Hardcoded logical inner size `[1280.0, 900.0]` with min `[1024.0, 720.0]` exceeds the usable desktop work area on common Windows High-DPI displays (e.g. `2880×1800 @ 200%` = `1440×900` minus taskbar + title bar; `1920×1080 @ 150%` = `1280×720` minus taskbar; `1366×768 @ 100%`), clipping the bottom primary CTA bar off-screen.
- **Required Windows adaptation:**
  - Query `user32::SystemParametersInfoW(SPI_GETWORKAREA, ...)` and `user32::GetDpiForSystem()`.
  - Convert work area from physical pixels to logical pixels (`dpi / 96.0`), reserve `~48` logical px for the Win32 title bar/frame, clamp `initial_size` to `<= 94%` width and `<= min(work_h - 48, work_h * 0.92)` height, and clamp `min_size` so `min <= initial`.
  - Keep exact `[1280.0, 900.0]` when `--check-window` is passed so CI screenshot checks remain deterministic.

---

### 1.3 Windows Known Folders, `~` Path Expansion & `prefs.json` Resilience

> **Replaced in the next version.** The app no longer writes to `%APPDATA%` or to any other profile folder. Settings are saved as `app-settings.json` in the folder the user chooses. `default_backup_dir` and `windows_roaming_appdata` were removed.

- **Files:** `app/crates/zf-repacker-gui/src/platform.rs` (`default_backup_dir`, `windows_known_folder`, `windows_roaming_appdata`), `app/crates/zf-repacker-gui/src/prefs.rs`, `app/crates/zf-repacker-gui/src/app.rs`
- **Root causes on Windows:**
  1. **Redirected Documents / OneDrive:** Defaulting `sapp_backup_dir` to literal `"~/Documents/ZfSappBackups"` breaks when Windows redirects `Documents` to OneDrive (`%USERPROFILE%\OneDrive\Documents`) or another drive.
  2. **Mixed path separators:** `home.join("Documents/ZfSappBackups")` produced mixed slashes (`C:\Users\...\Documents/ZfSappBackups`), which confuses `explorer.exe` and Win32 shell APIs.
  3. **Missing `%APPDATA%` env var:** Restricted launch environments can omit `APPDATA`, breaking `prefs_file_path()`.
  4. **Non-atomic `fs::write` file locks (`os error 5` / `os error 32`):** Direct truncation/overwrite of `prefs.json` fails intermittently when Windows Defender or Windows Search Indexer briefly holds a scan handle on the file.
- **Required Windows adaptations:**
  - Resolve `FOLDERID_Documents` (`{FDD39AD0-238F-46AF-ADB4-6C85480369C7}`) and `FOLDERID_RoamingAppData` (`{3EB685DB-65F9-4CF6-A03A-E3EF65729F3D}`) via `shell32::SHGetKnownFolderPath` + `ole32::CoTaskMemFree`.
  - In `expand_tilde_path()`, iterate `rest.components()` and `out.push(part)` on Windows so every separator is `\`.
  - In `prefs_file_path()`, fall back in order: `%APPDATA%` -> `SHGetKnownFolderPath(FOLDERID_RoamingAppData)` -> `%LOCALAPPDATA%` -> `home_dir()\AppData\Roaming`.
  - In `save_prefs()`, write to a sibling `tempfile_in(parent)`, call `sync_all()`, close the handle via `into_temp_path()`, and atomically replace via `kernel32::MoveFileExW(MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)` with retry delays `[0, 50, 120, 250] ms`.

---

### 1.4 File Explorer Reveal (`explorer.exe /select`)

- **File:** `app/crates/zf-repacker-gui/src/platform.rs` (`normalize_explorer_path`, `reveal`)
- **Root cause on Windows:**
  - `explorer.exe` fails silently or opens "My Documents" if given forward slashes (`/`), verbatim extended-length prefixes (`\\?\C:\...` or `\\?\UNC\...` from `fs::canonicalize`), or standard Rust `.arg("/select,...")` escaping that wraps the `/select,` switch in quotes.
- **Required Windows adaptation:**
  - Replace `/` with `\`, strip `\\?\` (and translate `\\?\UNC\` -> `\\`).
  - For files, launch `Command::new("explorer.exe").raw_arg(format!("/select,\"{norm}\""))` via `std::os::windows::process::CommandExt::raw_arg`.
  - For directories, pass `norm` directly to `explorer.exe`.

---

### 1.5 Windows File Locking on Temporary EG Snapshots & Canonical Path Checks

- **Files:** `app/crates/zf-repacker-gui/src/sapp_guard.rs`, `app/crates/zf-repacker-gui/src/sapp_runner.rs`
- **Root causes on Windows:**
  1. `Snapshot.file` held an open `tempfile::NamedTempFile` write handle while passing its path to child processes (`python.exe` -> `zf-repacker.exe` / `sapp.exe`). Unlike POSIX, open handles on Windows can trigger sharing violations or prevent deletion/replacement.
  2. `check_preflight()` compared `built["output_eg_path"]` with raw `Path::new` equality; on Windows, casing (`C:` vs `c:`), 8.3 short paths, slashes, or `\\?\` canonical prefixes can differ between Rust and Python even for the exact same file.
- **Required Windows adaptations:**
  - Flush/write the temp EG file, then immediately close the OS file handle via `temp.into_temp_path()` and store `tempfile::TempPath` (which still auto-deletes on `Drop`, without holding an open handle).
  - In `check_preflight()`, accept either raw `Path` equality or matching `canonicalize()` results.

---

### 1.6 Windows SAPP USB Serial Port Detection, COM Normalization & Keep-Awake

- **Files:** `app/crates/zf-repacker-gui/src/platform.rs` (`windows_detect_usb_sapp_ports`, `normalize_tty`, `AwakeGuard`), `app/crates/zf-repacker-gui/src/sapp_guard.rs`, `app/crates/zf-repacker-gui/src/sapp_runner.rs`, `app/crates/zf-repacker-gui/src/app.rs`
- **Root causes on Windows:**
  1. **Bluetooth / virtual COM pollution:** Raw `QueryDosDeviceW` lists *every* `COM*` port on the system, including Bluetooth SPP (`BTHENUM` / `BTHMODEM`) ports present on almost all Windows laptops. Because the GUI only auto-selects when `ports.len() == 1`, any Bluetooth COM port breaks auto-detection and leaves the user stuck on `Waiting for USB`.
  2. **COM port naming inconsistency:** Windows COM ports appear as `COM3`, `com3`, or `\\.\COM10` (mandatory `\\.\` prefix for `COM10+` in Win32 `CreateFileW`). Raw string equality breaks `probed()` and `check_probe()` whenever formats differ.
  3. **Modern Standby / Sleep mid-flash:** Although `zf_sapp_usb.py` calls `SetThreadExecutionState` inside Python, the GUI worker thread itself should also hold a system awake guard across the entire job lifecycle (including `sapp.exe` invocations and retries).
- **Required Windows adaptations:**
  - Enumerate active COM ports via Win32 SetupAPI (`setupapi.dll` + `advapi32.dll`) without ever opening the serial port:
    - `SetupDiGetClassDevsW(&GUID_DEVINTERFACE_COMPORT, ..., DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)` (`{86E0D1E0-8089-11D0-9CE4-08003E301F73}`).
    - Read `PortName` from `SetupDiOpenDevRegKey(..., DICS_FLAG_GLOBAL, 0, DIREG_DEV, KEY_READ)` + `RegQueryValueExW`.
    - Read `SPDRP_HARDWAREID` via `SetupDiGetDeviceRegistryPropertyW`:
      - **Exclude** any device whose hardware ID contains `BTHENUM` or `BTHMODEM`.
      - **Tier 1 (highest priority):** Nikon Zf SAPP / ZFlashCore (`VID_1209` and `PID_0001`).
      - **Tier 2:** Other `USB\` serial ports.
      - **Tier 3 (last resort):** Fallback to `QueryDosDeviceW` only if SetupAPI returns nothing.
    - Sort numerically (`COM3` before `COM10`) and deduplicate.
  - Normalize all Windows COM strings via `normalize_tty()` (`com3` / `\\.\COM10` -> `COM3` / `COM10`) in `sapp_runner.rs` (`--tty` arg), `sapp_guard.rs` (`check_probe()`), and `app.rs` (`probed()`).
  - Acquire RAII `AwakeGuard` (`SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_AWAYMODE_REQUIRED)`) on the SAPP background thread for all USB jobs (`kind != SappJobKind::StageSappLed`), resetting with `ES_CONTINUOUS` on `Drop`.

---

### 1.7 Windows CJK System Font Fallback

- **File:** `app/crates/zf-repacker-gui/src/theme/locale.rs`
- **Root cause on Windows:**
  - English-only Windows 10/11 installations without optional East Asian language packs may lack `YuGothR.ttc` or `msjh.ttc`, causing missing glyphs (`□□□`) when switching UI language to `zh-CN`, `zh-TW`, or `ja-JP`.
- **Required Windows adaptation:**
  - Register standard inbox fallback CJK fonts (`simsun.ttc`, `mingliub.ttc`, `msgothic.ttc`, `yugothm.ttc`, `meiryo.ttc`) below the preferred locale font (`msyh.ttc` / `msjh.ttc` / `YuGothR.ttc`).

---

## 2. Remaining Windows Gaps Found During Audit (Not Yet Patched)

These two gaps were verified during binary & script inspection and should be addressed before finalizing a universal public Windows release:

### 2.1 `VCRUNTIME140.dll` Dynamic Import in Rust EXEs (Self-Containment Gap)
- **Finding (`dumpbin /dependents`):**
  - `sapp\sapp.exe` (Go) imports **only `kernel32.dll`** (100% self-contained).
  - `sapp\runtime\python.exe` ships `vcruntime140.dll` and `vcruntime140_1.dll` inside `sapp\runtime\`.
  - **However, both `ZfFirmwareRepacker.exe` and `zf-repacker.exe` dynamically import `VCRUNTIME140.dll`**, and there is **no `vcruntime140.dll` in the root `ZfFirmwareRepacker\` directory**.
  - On a clean Windows 10/11 PC/VM without the Microsoft Visual C++ 2015–2022 Redistributable installed in `System32`, launching either EXE fails with `"VCRUNTIME140.dll was not found"`.
- **Fix (pick either one):**
  1. **Recommended (zero extra files):** Pass `RUSTFLAGS="-C target-feature=+crt-static"` for Windows release builds in `app/scripts/build-release.py` and `.github/workflows/desktop.yml` (verified: all other imports are inbox Windows 10/11 System32 DLLs + UCRT `api-ms-win-crt-*`).
  2. **Alternative:** Copy `vcruntime140.dll` and `vcruntime140_1.dll` alongside `ZfFirmwareRepacker.exe` and `zf-repacker.exe` in `app/scripts/desktop.py`.

### 2.2 Standalone CLI Auto-Detect in `zf_sapp_usb.py`
- **Finding:** `app/embedded/sapp/zf_sapp_usb.py` (`_windows_serial_ports()`, lines 87–106) reads `HKLM\HARDWARE\DEVICEMAP\SERIALCOMM` without filtering out `\Device\BthModem*` / Bluetooth COM ports.
- **Impact:** The Rust GUI is **unaffected** because it always passes `--tty COMx` explicitly from SetupAPI. Standalone CLI usage (`python zf_sapp_usb.py probe` without `--tty`) on a laptop with Bluetooth COM ports will still hit `"Multiple USB serial devices found"`.
- **Fix:** In `_windows_serial_ports()`, ignore `SERIALCOMM` entries whose device key starts with `\Device\BthModem` / contains `Bth`, or prioritize `\Device\USBSER*`.

---

## 3. Complete Map of All Windows-Specific Requirements Already in `app/`

To adapt and maintain the Rust desktop app on Windows, **every one** of these platform seams must stay intact:

| Subsystem | File(s) | Why Windows Must Differ from macOS / Linux |
|---|---|---|
| **Win32 GUI Subsystem** | `crates/zf-repacker-gui/src/main.rs:1` | `#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]` suppresses the black console window on release GUI launch. |
| **Executable Icon & Version Metadata** | `crates/zf-repacker-gui/build.rs`, `Cargo.toml` | `winresource::WindowsResource` embeds `assets/AppIcon.ico` + `ProductName`/`FileDescription`/`OriginalFilename` into the PE resource table (macOS uses `.icns` + `Info.plist`). |
| **No-Console Child Processes** | `crates/zf-repacker-gui/src/platform.rs:18-23`, `embedded/sapp/zf_sapp_usb.py:109-115` | Set `CREATE_NO_WINDOW` (`0x0800_0000`) on `std::process::Command` and Python `subprocess` so spawning `python.exe`, `zf-repacker.exe`, and `sapp.exe` never flashes console windows. |
| **Executable Suffixes & Bundled Runtime Layout** | `crates/zf-repacker-gui/src/platform.rs`, `scripts/desktop.py`, `scripts/build-release.py` | Binaries end in `.exe` (`ZfFirmwareRepacker.exe`, `zf-repacker.exe`, `sapp\sapp.exe`). Portable bundle lives in a flat folder (`ZfFirmwareRepacker\`) rather than `.app/Contents/MacOS/`. Embedded CPython lives at `sapp\runtime\python.exe` with `python313.dll`, `python3.dll`, stdlib, and `pyserial`. |
| **Bundle Self-Check (`--check-bundle`)** | `crates/zf-repacker-gui/src/main.rs:29-37` | Verifies bundled `python.exe` can `import serial.serialwin32, winreg` (macOS/Linux do not require `pyserial`, because they use POSIX `termios` directly). |
| **SD / CFexpress Card Discovery** | `crates/zf-repacker-core/src/sd/windows.rs`, `sd/mod.rs` | Uses `GetLogicalDrives` + `GetDriveTypeW` (`DRIVE_REMOVABLE` / `DRIVE_FIXED`) + `DeviceIoControl(IOCTL_STORAGE_QUERY_PROPERTY)` (`BusTypeSd` / `BusTypeUsb`) + `GetVolumeInformationW` + `GetDiskFreeSpaceExW` (opened with `access_mode(0)` so querying bus type requires no admin rights and triggers no file access). Excludes `%SystemDrive%` and read-only volumes. |
| **USB Serial Driver & `COM10+` Namespace** | `embedded/sapp/rev43_usb.py:300-335` | ZFlashCore (`VID_1209&PID_0001`) binds to Windows 10/11's inbox CDC-ACM `usbser.sys` driver (no Zadig required). `rev43_usb.py` opens serial ports via `pyserial` using `\\.\COMn` (mandatory for `COM10+`), sets `xonxoff=False, rtscts=False, dsrdtr=False`, and toggles `DTR` low -> flush -> `RTS=True, DTR=True` to reset CDC-ACM state cleanly. |
| **SAP1 Native Flasher** | `embedded/sapp/sapp.exe` | Windows PE64 build of `AnyZcam/ZFlashCli` (`sapp.exe`), looked up before bare `sapp` in `zf_sapp_usb.py:find_sapp_binary()`. |
| **Power / Sleep Prevention** | `crates/zf-repacker-gui/src/platform.rs` (`AwakeGuard`), `embedded/sapp/zf_sapp_usb.py:118-139` | Uses `kernel32::SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_AWAYMODE_REQUIRED)` (instead of macOS `caffeinate` / Linux `systemd-inhibit`). |
| **Preferences Directory** | `crates/zf-repacker-gui/src/prefs.rs` | Stores settings in `app-settings.json` in the folder the user chooses, on every system. |
| **Path Redaction / Build Reproducibility** | `scripts/desktop.py:220-230` | `check_archive_paths()` scans the ZIP for both UTF-8 **and UTF-16-LE** encodings of `Path.home()` and `ROOT` (with both `/` and `\`) so no build-machine paths leak into Windows PE binaries. |
| **Archive Smoke Test with Non-ASCII Paths** | `scripts/desktop.py:234` | Extracts and smoke-tests the Windows ZIP inside a temp directory containing spaces and Unicode (`"Verify 作品 "`) to catch ANSI/codepage bugs early. |
| **Windows Security / ACL Gotcha** | Local builds & sandboxes | Windows Defender / Controlled Folder Access / Low-Integrity ACLs can trigger `os error 5` on freshly built EXEs or `prefs.json`. If launching a locally compiled binary fails with access denied under a restricted sandbox, check `icacls <dir>` integrity level (`(OI)(CI)M`). |

---

## 4. Windows Verification Checklist

Run these checks on Windows after any change to `app/` (from `app/`):

```powershell
# 1. Ownership, layout, and recovery logic checks
python -B scripts\check-ui-ownership.py
python -B scripts\test-release-layout.py
python -B scripts\test-sapp-recovery.py

# 2. Rust lint & full workspace tests
cargo clippy --release --locked --workspace --all-targets -- -D warnings
cargo test --release --locked --workspace

# 3. Build portable Windows bundle
python -B scripts\build-release.py

# 4. Self-contained stripped-PATH check (System32 only, no host Python/Rust on PATH)
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
.\dist\windows\ZfFirmwareRepacker\ZfFirmwareRepacker.exe --check-bundle

# 5. Render all 24 native windows (4 locales x 6 views) with ZERO GPU env vars
python -B scripts\test-native-window.py

# 6. Verify Microsoft WARP DX12 software fallback
$env:ZF_FORCE_WARP = "1"
.\dist\windows\ZfFirmwareRepacker\ZfFirmwareRepacker.exe --check-window en-US usb
Remove-Item Env:ZF_FORCE_WARP

# 7. Verify desktop parity & zero OpenGL/Vulkan DLL loads at runtime
python -B scripts\test-desktop-parity.py
```

And on real Nikon Zf hardware (SAPP mode, `VID_1209&PID_0001`):
1. Launch `ZfFirmwareRepacker.exe` with no environment variables; verify only `d3d12.dll`/`dxgi.dll` load (zero `atio6axx.dll`/`opengl32.dll`/`vulkan-1.dll`).
2. Confirm window fits inside the display work area without clipping the bottom CTA bar.
3. Confirm `app-settings.json` in the chosen folder persists cleanly across theme/setting toggles with zero `os error 5`.
4. Confirm Step 3 auto-detects the camera's `COMx` port even when Bluetooth COM ports exist, **Probe Camera** succeeds (`sap1`), and **Backup Camera NOR + SNOR** writes cleanly into `Documents\ZfSappBackups` without flashing console windows.
