# Build and distribute ZfFirmwareRepacker

<p align="center"><img src="../docs/images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../README.md#read-before-you-start)**

One Rust workspace produces the desktop app and CLI (`zf-mods v0.5.8 (Beta)` target: 40 features, 9 banks, 256 combinations). Use the same checkout and Cargo.lock on both hosts. The checked-in library, helper scripts and native transports are sufficient to build the desktop releases. The sibling firmware repositories are only needed to refresh or independently compare those inputs.

## Run a build

| Target | Tools on the build machine | Command from this directory | Local result |
| --- | --- | --- | --- |
| macOS on Apple Silicon | Xcode Command Line Tools, native stable Rust, Python 3.13 and uv | `python3 -B scripts/desktop.py` | `dist/macOS/ZfFirmwareRepacker.app` |
| Windows x64 | Visual Studio Build Tools with Desktop development with C++, Windows SDK, stable x64 MSVC Rust, Python 3.13 and uv | `python -B scripts/desktop.py` | `dist/windows/ZfFirmwareRepacker/` |

Put Cargo, Python and uv on PATH. The first build needs network access for Cargo dependencies and the pinned CPython 3.13.18 runtime. The runtime cache lives under `target/desktop-python`. The script checks the library version, synchronized file hashes and CPU architecture, stages the app, tests it, then extracts and checks the ZIP. It writes a versioned ZIP and a matching SHA-256 file in `dist/desktop/`. Repeating a build replaces the local output for that target and version. Keep previous releases elsewhere.

On macOS, extract the ZIP and move the entire app to Applications. On Windows, extract the whole folder into a writable local directory, then launch `ZfFirmwareRepacker.exe`. Keep the CLI and sapp directory together with the GUI. No user-installed Python, Go, Rust or checkout is required at runtime. Stock input files, camera backups, keys and preferences stay outside the application.

The Mac app is ad hoc signed. Windows builds are unsigned. These builds are for testing. For public distribution, sign Windows executables with the publisher identity before archiving. On macOS, sign nested code and the app with Developer ID, notarize and staple before rebuilding the final ZIP. Recheck both archives and regenerate checksums after signing. No publishing credentials are needed for local builds.

## Where changes belong

| Change | Owner |
| --- | --- |
| Screens, workflow, input validation, review, progress and recovery | Shared [app](crates/zf-repacker-gui/src/app.rs), [views](crates/zf-repacker-gui/src/views), [widgets](crates/zf-repacker-gui/src/widgets.rs) and [SAPP guard](crates/zf-repacker-gui/src/sapp_guard.rs) |
| Build, verification and staging | Shared [core](crates/zf-repacker-core/src) called by both GUI and CLI. Keep one implementation for each operation. |
| Mounted drives | [SD discovery](crates/zf-repacker-core/src/sd) returns the common DetectedVolume type. Only the OS query and protected system paths vary. |
| Port list, subprocess flags, bundled interpreter, shortcuts and reveal in file manager | [platform.rs](crates/zf-repacker-gui/src/platform.rs). [sapp_runner.rs](crates/zf-repacker-gui/src/sapp_runner.rs) resolves the bundle and parses the same events on both systems. |
| System fonts and settings | [locale.rs](crates/zf-repacker-gui/src/theme/locale.rs) and [prefs.rs](crates/zf-repacker-gui/src/prefs.rs). All four languages use the same translation table. |
| Device I/O | The synchronized [rev43 helper](embedded/sapp/rev43_usb.py) opens a Windows COM port through bundled pySerial or a POSIX terminal. Protocol and readback checks are shared. Both SAP1 executables come from the same Go checkout. See [provenance](embedded/licenses/NOTICE.txt). |
| Package layout | [desktop.py](scripts/desktop.py) owns platform paths, packaging and tests. [icons.py](scripts/icons.py) renders the ICNS source sizes and Windows assets. Run it after an artwork change and keep the generated ICO and PNG with the change. |

When adding a feature, implement its decisions in the shared code first. Pass a normalized path, volume or port back from OS-specific code. Keep OS branches out of layout, build policy and recovery checks.

## Windows parts

The app is the same on Windows and Mac. Only these parts differ, and they must stay.

| Part | File | What Windows needs |
| --- | --- | --- |
| Graphics | `crates/zf-repacker-gui/src/main.rs` | Only Direct3D 12. OpenGL is not probed, because the AMD driver `atio6axx.dll` crashed the app at the start. Without a graphics card, the software renderer (WARP) is used. `ZF_FORCE_WARP=1` forces it for a test |
| Window size | `crates/zf-repacker-gui/src/platform.rs` | The first window fits the free part of the screen at any scaling |
| USB port | `crates/zf-repacker-gui/src/platform.rs` | Only connected devices with the USB identity of SAPP (1209:0001) count. Names such as `com3` and `\\.\COM10` are brought into one form |
| Staying awake | `crates/zf-repacker-gui/src/platform.rs` | `AwakeGuard` keeps the PC awake during a transfer |
| Explorer | `crates/zf-repacker-gui/src/platform.rs` | The path is passed as raw arguments |
| Child programs | `crates/zf-repacker-gui/src/platform.rs` | Started without a console window |
| Temporary firmware copies | `crates/zf-repacker-gui/src/sapp_guard.rs` | Closed before another program reads them, because Windows locks open files |
| Settings | `crates/zf-repacker-gui/src/prefs.rs` | `app-settings.json` in the chosen folder, written to a new file and then renamed |
| Fonts | `crates/zf-repacker-gui/src/theme/locale.rs` | Fallback fonts for Chinese and Japanese on an English Windows |
| Memory cards | `crates/zf-repacker-core/src/sd/windows.rs` | Finds memory cards and other drives |
| Programs | `scripts/build-release.py` | The C runtime is linked in, so no Visual C++ package is needed |
| Package | `scripts/desktop.py` | The ZIP is checked for paths of the build computer and tested in a folder with spaces and Chinese characters |

## Verify a release

Run on the intended host using `python3` on macOS and `python` on Windows.

```sh
python -B scripts/check-ui-ownership.py
python -B scripts/test-release-layout.py
python -B scripts/test-sapp-recovery.py
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace --release
python -B scripts/desktop.py
python -B scripts/test-desktop-parity.py
python -B scripts/test-native-window.py
```

The window test needs an interactive desktop. It opens and closes a real window for each combination of six views and four languages. The parity script runs an additional offline test with the shipped runtime. Nothing here publishes a release. Tests that need a real backup or Nikon's file run only if you have these files on your computer.

On Windows, [build-windows-full.ps1](scripts/build-windows-full.ps1) runs all of these steps in one go.

To check an extracted application without opening preferences or devices, run the GUI with `--check-bundle`. This launches the local CLI verifier, the Python helper help command, the native transport version command and, on Windows, the serial import check. In PowerShell use the process exit code because the GUI has no console.

```powershell
$p = Start-Process -Wait -PassThru .\ZfFirmwareRepacker\ZfFirmwareRepacker.exe -ArgumentList '--check-bundle'
if ($p.ExitCode -ne 0) { throw "Bundle check failed" }
```

```sh
./ZfFirmwareRepacker.app/Contents/MacOS/ZfFirmwareRepacker --check-bundle
codesign --verify --deep --strict ZfFirmwareRepacker.app
```

Before distributing, test the extracted bundle from a path with spaces and non-Latin characters. Check native icons, all four locales, minimum window dimensions, scaling, file dialogs, folder reveal, drive removal and port discovery. Exercise SD and USB hardware separately on each target before claiming hardware support. A successful bundle check establishes no camera behavior (and `v0.5.8 (Beta)` real-camera testing is pending).

## Maintainer options

- To package existing binaries, add `--target windows --binaries target/x86_64-pc-windows-gnu/release` or `--target macos --binaries target/release`. Mac packaging needs Apple tools. A cross-build checks files and architecture only. Run the native test before release.
- To update the embedded snapshot from a matching zf-mods checkout, use `app/scripts/sync-and-build-release.py`. Make changes to synchronized helpers at their source, then refresh the snapshot. The release script rejects mismatched resource digests.
- When refreshing SAP1, build both native executables from the same Go source with `CGO_ENABLED=0`, `go build -trimpath` and the matching GOOS/GOARCH pairs darwin/arm64 and windows/amd64. Keep the helper notices current.
- Intel Mac and native Windows ARM64 packages require matching native helpers, interpreter distributions and package architecture checks. Neither is built now.
