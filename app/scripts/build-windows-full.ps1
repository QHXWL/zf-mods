#Requires -Version 5.1
<#
.SYNOPSIS
    Complete native Windows x64 build, test, packaging, and parity verification driver for Zf Firmware Studio.
.DESCRIPTION
    Runs end-to-end from any folder or working directory using only standard Windows PowerShell,
    Visual Studio Build Tools (MSVC), Rust (x86_64-pc-windows-msvc), Python 3.13+, and uv:
      1. Tooling & MSVC host check
      2. Static GUI ownership, release layout, and offline SAPP recovery tests
      3. Cargo Clippy (-D warnings) and Cargo workspace release tests (--locked)
      4. Portable Windows bundle build (remapped paths, embedded CPython 3.13.18 + pySerial + sapp.exe + SAPPLED.BIN),
         --check-bundle verification, zero-developer-path archive check, and ZIP + LF SHA-256 output
      5. Production GUI window launch & responsive close test (skip with -SkipWindowTest on headless hosts)
      6. Native 24-frame renderer test (4 languages x 6 views) and 25-entry desktop parity report
      7. Independent PowerShell Get-FileHash verification of the generated .zip.sha256 manifest
.EXAMPLE
    .\scripts\build-windows-full.ps1
.EXAMPLE
    .\scripts\build-windows-full.ps1 -SkipWindowTest
#>
[CmdletBinding()]
param(
    [switch]$SkipWindowTest,
    [switch]$SkipNativeFrames,
    [switch]$SkipParity,
    [string]$PythonExe = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:CARGO_TERM_COLOR = "never"

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$Arguments = @(),
        [string]$WorkingDir = $RootDir
    )
    Push-Location $WorkingDir
    try {
        & $FilePath @Arguments
        if ($LASTEXITCODE -ne 0) {
            throw "Command failed with exit code ${LASTEXITCODE}: $FilePath $($Arguments -join ' ')"
        }
    } finally {
        Pop-Location
    }
}

function Resolve-Python {
    param([string]$Explicit)
    if ($Explicit) {
        if (-not (Test-Path $Explicit -PathType Leaf)) {
            throw "Specified -PythonExe not found: $Explicit"
        }
        return (Resolve-Path $Explicit).Path
    }
    # "python" can be a placeholder of the Microsoft Store that only prints an error. Windows
    # PowerShell 5.1 would stop there with "Stop", so errors only skip to the next one here.
    $ErrorActionPreference = "SilentlyContinue"
    $Probe = "import sys; sys.exit(1) if sys.version_info < (3, 11) else print(sys.executable)"
    foreach ($cand in @("py", "python", "python3")) {
        if (-not (Get-Command $cand)) { continue }
        $global:LASTEXITCODE = 1
        $Found = if ($cand -eq "py") { & py -3 -c $Probe 2>$null } else { & $cand -c $Probe 2>$null }
        if ($LASTEXITCODE -eq 0 -and $Found) { return "$Found".Trim() }
    }
    throw "Python 3.11+ (recommended 3.13) not found on PATH. Install Python or pass -PythonExe."
}

Write-Host "==> [1/7] Checking native Windows x64 MSVC toolchain..."
$Python = Resolve-Python -Explicit $PythonExe
foreach ($tool in @("rustc", "cargo", "uv")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Required tool '$tool' not found on PATH."
    }
}
$RustHost = (& rustc -vV | Select-String "^host:").ToString()
Write-Host "    Root:   $RootDir"
Write-Host "    Python: $Python"
Write-Host "    Rust:   $RustHost"
if ($RustHost -notmatch "x86_64-pc-windows-msvc") {
    throw "Expected x86_64-pc-windows-msvc Rust host toolchain; got: $RustHost"
}

Write-Host "==> [2/7] Running GUI ownership, release layout & offline SAPP recovery tests..."
Invoke-Checked $Python @("-B", (Join-Path $RootDir "scripts\check-ui-ownership.py"))
Invoke-Checked $Python @("-B", (Join-Path $RootDir "scripts\test-release-layout.py"))
Invoke-Checked $Python @("-B", (Join-Path $RootDir "scripts\test-sapp-recovery.py"))

Write-Host "==> [3/7] Running Cargo Clippy (-D warnings) & release workspace tests..."
Invoke-Checked "cargo" @("clippy", "--release", "--locked", "--workspace", "--all-targets", "--", "-D", "warnings")
Invoke-Checked "cargo" @("test", "--release", "--locked", "--workspace")

Write-Host "==> [4/7] Building, verifying & archiving self-contained Windows x64 package..."
Invoke-Checked $Python @("-B", (Join-Path $RootDir "scripts\desktop.py"), "--target", "windows")

$AppExe = Join-Path $RootDir "dist\windows\ZfFirmwareRepacker\ZfFirmwareRepacker.exe"
if (-not (Test-Path $AppExe -PathType Leaf)) {
    throw "Expected packaged executable missing: $AppExe"
}

Write-Host "==> [5/7] Running packaged --check-bundle and production window launch check..."
$CheckProc = Start-Process -FilePath $AppExe -ArgumentList "--check-bundle" -WorkingDirectory (Split-Path $AppExe -Parent) -Wait -PassThru
if ($CheckProc.ExitCode -ne 0) {
    throw "Packaged --check-bundle failed with exit code $($CheckProc.ExitCode)"
}
if (-not $SkipWindowTest) {
    $TempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("zf-win-smoke-" + [System.Guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $TempRoot -Force | Out-Null
    $OldAppData = $env:APPDATA
    $ErrLog = Join-Path $TempRoot "studio.err"
    try {
        $env:APPDATA = Join-Path $TempRoot "Studio Settings"
        New-Item -ItemType Directory -Path $env:APPDATA -Force | Out-Null
        $Proc = Start-Process -FilePath $AppExe -PassThru -RedirectStandardError $ErrLog
        $null = $Proc.Handle  # without this, PowerShell 5.1 forgets the exit code
        try {
            $Ready = $false
            for ($i = 0; $i -lt 60; $i++) {
                Start-Sleep -Milliseconds 500
                $Proc.Refresh()
                if ($Proc.HasExited) { throw "GUI exited early with code $($Proc.ExitCode)" }
                if ($Proc.MainWindowHandle -ne 0 -and $Proc.MainWindowTitle -like "Zf Firmware Studio*" -and $Proc.Responding) {
                    $Ready = $true
                    break
                }
            }
            if (-not $Ready) { throw "No responsive Zf Firmware Studio window appeared within 30s" }
            Write-Host "    Window OK: $($Proc.MainWindowTitle)"
            Start-Sleep -Seconds 2
            $Proc.Refresh()
            if (-not $Proc.Responding -or -not $Proc.CloseMainWindow() -or -not $Proc.WaitForExit(15000) -or $Proc.ExitCode -ne 0) {
                throw "Window did not close cleanly (exit=$($Proc.ExitCode))"
            }
        } finally {
            if (-not $Proc.HasExited) { $Proc.Kill() }
            if (Test-Path $ErrLog) {
                $ErrText = Get-Content $ErrLog -Raw
                if ($ErrText) { Write-Host $ErrText }
            }
        }
    } finally {
        $env:APPDATA = $OldAppData
        Remove-Item -Path $TempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
} else {
    Write-Host "    Skipped interactive window launch (-SkipWindowTest)."
}

Write-Host "==> [6/7] Running native 24-frame renderer test & 25-entry desktop parity check..."
if (-not $SkipNativeFrames) {
    Invoke-Checked $Python @("-B", (Join-Path $RootDir "scripts\test-native-window.py"))
} else {
    Write-Host "    Skipped native frame capture (-SkipNativeFrames)."
}
if (-not $SkipParity) {
    Invoke-Checked $Python @("-B", (Join-Path $RootDir "scripts\test-desktop-parity.py"))
} else {
    Write-Host "    Skipped parity report (-SkipParity)."
}

Write-Host "==> [7/7] Verifying Windows release ZIP checksum..."
$CargoToml = Get-Content (Join-Path $RootDir "Cargo.toml") -Raw
if ($CargoToml -notmatch '(?ms)^\[workspace\.package\].*?^version\s*=\s*"([^"]+)"') {
    throw "No version found in Cargo.toml"
}
$Version = $Matches[1]
$ZipPath = Join-Path $RootDir "dist\desktop\ZfFirmwareRepacker-v$Version-Windows-x64.zip"
$ShaPath = "$ZipPath.sha256"
if (-not (Test-Path $ZipPath -PathType Leaf) -or -not (Test-Path $ShaPath -PathType Leaf)) {
    throw "Expected release artifact missing: $ZipPath or $ShaPath"
}
$ShaLine = (Get-Content $ShaPath -Raw).Trim()
$Parts = $ShaLine -split "\s+", 2
$ExpectedHash = $Parts[0].ToLowerInvariant()
$ActualHash = (Get-FileHash -Path $ZipPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($ActualHash -ne $ExpectedHash) {
    throw "SHA-256 mismatch for ${ZipPath}: got $ActualHash != expected $ExpectedHash"
}

Write-Host ""
Write-Host "==> WINDOWS FULL BUILD & VERIFICATION PASSED (v$Version)"
Write-Host "    BUNDLE:  $(Split-Path $AppExe -Parent)"
Write-Host "    ZIP:     $ZipPath"
Write-Host "    SHA-256: $ActualHash"
