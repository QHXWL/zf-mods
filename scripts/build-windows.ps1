#Requires -Version 5.1
<#
.SYNOPSIS
    Native Windows full script for QHXWL/zf-mods (build, hash verification, zero-secret key check, and USB SAPP).
.DESCRIPTION
    Works from any folder or working directory using only Python 3 standard library + Windows PowerShell:
      - Default (-All): builds both 03.01.02 and 03.01.00 from Nikon's Z_f_0301.bin and your own keys
        (-KeyJson FILE, or -Stream FILE -K8 FILE), then verifies RELEASE-HASHES.txt
      - -Version 03.01.02|03.01.00 [-OutDir DIR]: builds a single target version
      - -RunTests: runs scripts\library\tests\test_merge.py -v
      - -ValidateKey -KeyJson FILE (or -Stream FILE -K8 FILE): zero-secret key check (outputs KEY PASS / KEY FAIL)
      - -StageSappled E:\ : stages SAPPLED.BIN onto SD Slot 1 root with SHA-256 readback check
      - -ProbeCamera / -BackupCamera DIR [-ComPort COM3] [-SappExe PATH]: Windows USB SAPP probe or 128 MiB NOR backup
.EXAMPLE
    .\scripts\build-windows.ps1 -Stock C:\fw\Z_f_0301.bin -KeyJson C:\keys\zf-c301-key.json -All
.EXAMPLE
    .\scripts\build-windows.ps1 -Stock C:\fw\Z_f_0301.bin -ValidateKey -KeyJson C:\keys\zf-c301-key.json
.EXAMPLE
    .\scripts\build-windows.ps1 -BackupCamera C:\Backups\Zf -ComPort COM3
#>
[CmdletBinding()]
param(
    [string]$Stock = "Z_f_0301.bin",
    [switch]$All,
    [ValidateSet("03.01.02", "03.01.00")]
    [string]$Version = "03.01.02",
    [string]$OutDir = "",
    [switch]$RunTests,
    [switch]$ValidateKey,
    [string[]]$KeyJson = @(),
    [string]$Stream = "",
    [string]$K8 = "",
    [string]$StageSappled = "",
    [string]$SappledBin = "",
    [switch]$ProbeCamera,
    [string]$BackupCamera = "",
    [string]$ComPort = "",
    [string]$SappExe = "",
    [string]$PythonExe = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ScriptsDir = $PSScriptRoot
$env:PYTHONUTF8 = "1"
$env:PYTHONDONTWRITEBYTECODE = "1"

function Resolve-ExistingFile {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [string]$Label = "File"
    )
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "$Label not found: $Path"
    }
    return (Resolve-Path -LiteralPath $Path).ProviderPath
}

function Trim-DirPath {
    param([string]$Path)
    if (-not $Path) { return $Path }
    $trimmed = $Path.TrimEnd('\', '/')
    if ($trimmed -match '^[A-Za-z]:$') { return "$trimmed\" }
    if (-not $trimmed) { return $Path }
    return $trimmed
}

# Runs a candidate and returns the full path of its Python, or nothing if it is missing or older than 3.9.
# Windows PowerShell 5.1 turns a program's error output into a terminating error while $ErrorActionPreference is
# "Stop". The Microsoft Store placeholder "python.exe" writes such output, so the test runs with "SilentlyContinue".
function Test-Python {
    param([string]$Command, [string[]]$Before = @())
    $ErrorActionPreference = "SilentlyContinue"
    $code = "import sys; print(sys.executable if sys.version_info >= (3, 9) else '')"
    $global:LASTEXITCODE = 1
    try { $found = & $Command @Before -I -B -X utf8 -c $code 2>$null } catch { return "" }
    if ($LASTEXITCODE -ne 0 -or -not $found) { return "" }
    return ([string]($found | Select-Object -Last 1)).Trim()
}

function Resolve-Python {
    param([string]$Explicit)
    if ($Explicit) {
        if (-not (Test-Path -LiteralPath $Explicit -PathType Leaf)) { throw "Python not found: $Explicit" }
        $exe = Test-Python -Command (Resolve-Path -LiteralPath $Explicit).ProviderPath
        if (-not $exe) { throw "Python 3.9 or newer is needed: $Explicit" }
        return $exe
    }
    if (Get-Command "py" -ErrorAction SilentlyContinue) {
        $exe = Test-Python -Command "py" -Before @("-3")
        if ($exe) { return $exe }
    }
    foreach ($name in @("python", "python3")) {
        foreach ($cmd in @(Get-Command $name -CommandType Application -All -ErrorAction SilentlyContinue)) {
            $exe = Test-Python -Command $cmd.Path
            if ($exe) { return $exe }
        }
    }
    throw "Python 3.9 or newer not found. Install it from python.org, or pass -PythonExe PATH."
}

$Python = Resolve-Python -Explicit $PythonExe
$MergePy = Join-Path $ScriptsDir "merge.py"
$PackagePy = Join-Path $ScriptsDir "library\package.py"
$TestMergePy = Join-Path $ScriptsDir "library\tests\test_merge.py"
$SappPy = Join-Path $ScriptsDir "sapp\zf_sapp_usb.py"

if ($RunTests) {
    Write-Host "==> Running zf-mods public test suite (test_merge.py)..."
    $OldStockEnv = $env:ZF_STOCK_PACKAGE
    $OldKeyEnv = $env:ZF_KEY_JSON
    try {
        if (Test-Path -LiteralPath $Stock -PathType Leaf) {
            $env:ZF_STOCK_PACKAGE = Resolve-ExistingFile -Path $Stock -Label "Stock Nikon Z_f_0301.bin"
            if ($KeyJson.Count -gt 0) {
                $env:ZF_KEY_JSON = Resolve-ExistingFile -Path $KeyJson[0] -Label "Key JSON file"
            }
        }
        & $Python -I -B -X utf8 $TestMergePy -v
        exit $LASTEXITCODE
    } finally {
        if ($null -eq $OldStockEnv) {
            Remove-Item Env:ZF_STOCK_PACKAGE -ErrorAction SilentlyContinue
        } else {
            $env:ZF_STOCK_PACKAGE = $OldStockEnv
        }
        if ($null -eq $OldKeyEnv) {
            Remove-Item Env:ZF_KEY_JSON -ErrorAction SilentlyContinue
        } else {
            $env:ZF_KEY_JSON = $OldKeyEnv
        }
    }
}

if ($ValidateKey) {
    Write-Host "==> Running zero-secret key validation..."
    $StockFull = Resolve-ExistingFile -Path $Stock -Label "KEY FAIL: stock Nikon Z_f_0301.bin"
    $valArgs = @("-I", "-B", "-X", "utf8", $PackagePy, "--stock", $StockFull)
    foreach ($kj in $KeyJson) {
        $valArgs += @("--key-json", (Resolve-ExistingFile -Path $kj -Label "KEY FAIL: key JSON file"))
    }
    if ($Stream -or $K8) {
        if (-not $Stream -or -not $K8) {
            throw "KEY FAIL: both -Stream and -K8 are required together."
        }
        $valArgs += @(
            "--stream", (Resolve-ExistingFile -Path $Stream -Label "KEY FAIL: XOR stream file"),
            "--k8", (Resolve-ExistingFile -Path $K8 -Label "KEY FAIL: K8 digest suffix file")
        )
    }
    & $Python @valArgs
    exit $LASTEXITCODE
}

if ($StageSappled) {
    $stageArgs = @("-I", "-B", "-X", "utf8", $SappPy, "stage-sappled", (Trim-DirPath $StageSappled))
    if ($SappledBin) { $stageArgs += @("--sappled", (Resolve-ExistingFile -Path $SappledBin -Label "SAPPLED.BIN")) }
    & $Python @stageArgs
    exit $LASTEXITCODE
}

if ($ProbeCamera) {
    $probeArgs = @("-I", "-B", "-X", "utf8", $SappPy, "probe")
    if ($ComPort) { $probeArgs += @("--tty", $ComPort) }
    if ($SappExe) { $probeArgs += @("--sapp", (Resolve-ExistingFile -Path $SappExe -Label "sapp executable")) }
    & $Python @probeArgs
    exit $LASTEXITCODE
}

if ($BackupCamera) {
    $bkArgs = @("-I", "-B", "-X", "utf8", $SappPy, "backup", "--backup-dir", (Trim-DirPath $BackupCamera))
    if ($ComPort) { $bkArgs += @("--tty", $ComPort) }
    if ($SappExe) { $bkArgs += @("--sapp", (Resolve-ExistingFile -Path $SappExe -Label "sapp executable")) }
    & $Python @bkArgs
    exit $LASTEXITCODE
}

# Default action: build firmware update package(s) from official stock Z_f_0301.bin
if ($All -and $OutDir) {
    throw "-All writes build/<version>; do not combine it with -OutDir."
}
$StockFull = Resolve-ExistingFile -Path $Stock -Label "Original Nikon Z_f_0301.bin"
if ($KeyJson.Count -gt 0 -and ($Stream -or $K8)) {
    throw "Use either -KeyJson or -Stream with -K8, not both."
}
if ($KeyJson.Count -gt 0) {
    $KeyArgs = @("--key-json", (Resolve-ExistingFile -Path $KeyJson[0] -Label "Key JSON file"))
} elseif ($Stream -and $K8) {
    $KeyArgs = @(
        "--stream", (Resolve-ExistingFile -Path $Stream -Label "XOR stream file"),
        "--k8", (Resolve-ExistingFile -Path $K8 -Label "K8 digest suffix file")
    )
} else {
    throw "Your own keys are required to build an update file: -KeyJson FILE, or -Stream FILE -K8 FILE."
}

if ($All -or (-not $OutDir -and -not $PSBoundParameters.ContainsKey("Version"))) {
    Write-Host "==> Building both 03.01.02 and 03.01.00 from $StockFull..."
    & $Python -I -B -X utf8 $MergePy $StockFull --all @KeyArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "==> Verifying outputs against RELEASE-HASHES.txt..."
    & $Python -I -B -X utf8 $MergePy $StockFull --check-hashes
    exit $LASTEXITCODE
} else {
    $buildArgs = @("-I", "-B", "-X", "utf8", $MergePy, $StockFull, "--version", $Version) + $KeyArgs
    if ($OutDir) { $buildArgs += @("--out", (Trim-DirPath $OutDir)) }
    & $Python @buildArgs
    exit $LASTEXITCODE
}
