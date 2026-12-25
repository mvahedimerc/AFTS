#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Read-Only Windows Prerequisite Checker.
.DESCRIPTION
  Checks OS architecture, Python version/architecture, MT5 terminal discovery,
  MetaTrader5 Python package availability, MetaEditor discovery, required local
  folders/permissions, loopback port availability, and Windows DPAPI availability.
  Strictly READ-ONLY: never logs into MT5, never modifies terminal/account settings,
  never stores or displays secrets, and never submits trading orders.
#>
[CmdletBinding()]
param(
    [string]$TerminalPath = "",
    [string]$DataDir = "",
    [int]$ApiPort = 8000,
    [string]$PythonExe = "python",
    [string]$ReportPath = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$results = [System.Collections.Generic.List[object]]::new()

function Add-Check {
    param([string]$Name, [string]$Status, [string]$Detail)
    $results.Add([ordered]@{ check = $Name; status = $Status; detail = $Detail })
    Write-Host ("[{0}] {1}: {2}" -f $Status, $Name, $Detail)
}

# 1. OS & architecture
$isWin = [System.Environment]::OSVersion.Platform -eq [System.PlatformID]::Win32NT
$is64 = [System.Environment]::Is64BitOperatingSystem
if ($isWin -and $is64) {
    Add-Check "os_windows_x64" "PASS" ("Windows x64 detected ({0})" -f [System.Environment]::OSVersion.VersionString)
} else {
    Add-Check "os_windows_x64" "FAIL" ("Expected Windows x64; got Platform={0} Is64Bit={1}" -f [System.Environment]::OSVersion.Platform, $is64)
}

# 2. Python version & architecture
try {
    $pyInfo = & $PythonExe -c "import platform, struct, sys; print(f'{platform.python_version()}|{struct.calcsize(\"P\")*8}|{sys.executable}')" 2>&1
    if ($LASTEXITCODE -eq 0 -and $pyInfo) {
        $parts = "$pyInfo".Trim().Split("|")
        $ver = $parts[0]
        $bits = [int]$parts[1]
        $vObj = [version]$ver
        if ($vObj -ge [version]"3.11.0" -and $bits -eq 64) {
            Add-Check "python_x64_311_plus" "PASS" ("Python {0} ({1}-bit) at {2}" -f $ver, $bits, $parts[2])
        } else {
            Add-Check "python_x64_311_plus" "FAIL" ("Need Python >=3.11 64-bit; got {0} ({1}-bit)" -f $ver, $bits)
        }
    } else {
        Add-Check "python_x64_311_plus" "FAIL" "Unable to execute $PythonExe"
    }
} catch {
    Add-Check "python_x64_311_plus" "FAIL" ("Python check error: {0}" -f $_.Exception.Message)
}

# 3. MT5 terminal discovery (explicit path preferred; standard paths probed read-only)
$candidateTerms = @()
if ($TerminalPath) { $candidateTerms += $TerminalPath }
$candidateTerms += @(
    "C:\Program Files\MetaTrader 5\terminal64.exe",
    "C:\Program Files\MetaTrader 5 Terminal\terminal64.exe"
)
$foundTerm = $candidateTerms | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
if ($foundTerm) {
    Add-Check "mt5_terminal_binary" "PASS" ("Found: {0}" -f $foundTerm)
} else {
    Add-Check "mt5_terminal_binary" "WARN" "No terminal64.exe found at explicit/standard paths; pass -TerminalPath."
}

# 4. MetaEditor discovery
$candidateEditors = @()
if ($foundTerm) {
    $termDir = Split-Path -Parent $foundTerm
    $candidateEditors += (Join-Path $termDir "metaeditor64.exe")
}
$candidateEditors += @(
    "C:\Program Files\MetaTrader 5\metaeditor64.exe",
    "C:\Program Files\MetaTrader 5 Terminal\metaeditor64.exe"
)
$foundEditor = $candidateEditors | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
if ($foundEditor) {
    Add-Check "metaeditor_binary" "PASS" ("Found: {0}" -f $foundEditor)
} else {
    Add-Check "metaeditor_binary" "WARN" "metaeditor64.exe not found; required for MQL5 compilation."
}

# 5. MetaTrader5 Python package availability (import metadata only, no initialize)
try {
    $mt5Ver = & $PythonExe -c "import importlib.metadata as m; print(m.version('MetaTrader5'))" 2>&1
    if ($LASTEXITCODE -eq 0) {
        Add-Check "python_mt5_package" "PASS" ("MetaTrader5 package version: {0}" -f "$mt5Ver".Trim())
    } else {
        Add-Check "python_mt5_package" "WARN" "MetaTrader5 package not installed. Install via: pip install -e '.[mt5-windows]'"
    }
} catch {
    Add-Check "python_mt5_package" "WARN" "MetaTrader5 package probe failed."
}

# 6. Required folders & write permission (under %LOCALAPPDATA%\AFTS)
$aftsRoot = Join-Path $env:LOCALAPPDATA "AFTS"
$logDir = Join-Path $aftsRoot "logs"
$runDir = Join-Path $aftsRoot "run"
$repDir = Join-Path $aftsRoot "reports"
foreach ($dir in @($aftsRoot, $logDir, $runDir, $repDir)) {
    try {
        if (-not (Test-Path -LiteralPath $dir)) {
            New-Item -ItemType Directory -Path $dir -Force | Out-Null
        }
        $probeFile = Join-Path $dir ".write_probe"
        Set-Content -LiteralPath $probeFile -Value "ok" -NoNewline
        Remove-Item -LiteralPath $probeFile -Force
        Add-Check ("dir_writable_" + (Split-Path -Leaf $dir)) "PASS" $dir
    } catch {
        Add-Check ("dir_writable_" + (Split-Path -Leaf $dir)) "FAIL" ("Cannot write {0}: {1}" -f $dir, $_.Exception.Message)
    }
}

# 7. Optional DataDir existence
if ($DataDir) {
    if (Test-Path -LiteralPath $DataDir -PathType Container) {
        Add-Check "mt5_data_dir" "PASS" $DataDir
    } else {
        Add-Check "mt5_data_dir" "FAIL" ("DataDir does not exist: {0}" -f $DataDir)
    }
} else {
    Add-Check "mt5_data_dir" "WARN" "Not specified; pass -DataDir if using custom MT5 data folder."
}

# 8. Loopback port availability (127.0.0.1:$ApiPort)
try {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $ApiPort)
    $listener.Start()
    $listener.Stop()
    Add-Check "loopback_port_free" "PASS" ("127.0.0.1:{0} is available" -f $ApiPort)
} catch {
    Add-Check "loopback_port_free" "WARN" ("127.0.0.1:{0} is already in use or blocked" -f $ApiPort)
}

# 9. DPAPI availability (no secrets generated or stored)
try {
    $dpapiOk = & $PythonExe -c "from infrastructure.security.dpapi import is_dpapi_available; print(is_dpapi_available())" 2>&1
    if ($LASTEXITCODE -eq 0 -and "$dpapiOk".Trim() -eq "True") {
        Add-Check "windows_dpapi_available" "PASS" "crypt32 DPAPI available"
    } else {
        Add-Check "windows_dpapi_available" "FAIL" ("DPAPI check returned: {0}" -f "$dpapiOk".Trim())
    }
} catch {
    Add-Check "windows_dpapi_available" "FAIL" ("DPAPI check error: {0}" -f $_.Exception.Message)
}

$summary = [ordered]@{
    timestamp_utc = [DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
    mode = "READ_ONLY_PREREQUISITE_CHECK"
    trading_authorized = $false
    execution_enabled = $false
    phase_4_execution = "NOT_AUTHORIZED"
    checks = $results
}

if (-not $ReportPath) {
    $ReportPath = Join-Path $repDir "prereq_check_latest.json"
}
$summary | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $ReportPath -Encoding UTF8
Write-Host ("Report saved (no secrets): {0}" -f $ReportPath)

$hasFail = ($results | Where-Object { $_.status -eq "FAIL" }).Count -gt 0
if ($hasFail) { exit 1 } else { exit 0 }
