#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Comprehensive Windows Read-Only Preflight Checker.
.DESCRIPTION
  Checks OS/architecture, Python runtime/architecture/dependencies, MT5 terminal
  and MetaEditor discovery, DataDir, IPC/loopback port availability, DPAPI
  availability, read-only safety invariants, broker binding config (redacted),
  directory permissions/ACLs, clock synchronization, and existing API PID ownership.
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

# Validate port argument early
if ($ApiPort -lt 1 -or $ApiPort -gt 65535) {
    throw "INVALID_PORT: ApiPort must be between 1 and 65535. Refusing '$ApiPort'."
}

# 1. OS & architecture
$isWin = [System.Environment]::OSVersion.Platform -eq [System.PlatformID]::Win32NT
$is64 = [System.Environment]::Is64BitOperatingSystem
if ($isWin -and $is64) {
    Add-Check "os_windows_x64" "PASS" ("Windows x64 detected ({0})" -f [System.Environment]::OSVersion.VersionString)
} else {
    Add-Check "os_windows_x64" "FAIL" ("Expected Windows x64; got Platform={0} Is64Bit={1}" -f [System.Environment]::OSVersion.Platform, $is64)
}

# 2. Python version & architecture (use single quotes inside -c for PS 5.1 safety)
try {
    $pyProbe = "import platform, struct, sys; print(platform.python_version() + '|' + str(struct.calcsize('P') * 8) + '|' + sys.executable)"
    $pyInfo = & $PythonExe -c $pyProbe 2>&1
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

# 3. Core Python dependency metadata check (no imports executing side effects)
try {
    $depCheck = "import importlib.util as u; pkgs=['fastapi','uvicorn','pydantic','pydantic-settings','sqlalchemy','httpx']; miss=[p for p in pkgs if not u.find_spec(p.replace('-','_'))]; print(','.join(miss) if miss else 'OK')"
    $depOut = & $PythonExe -c $depCheck 2>&1
    if ($LASTEXITCODE -eq 0 -and "$depOut".Trim() -eq "OK") {
        Add-Check "python_core_dependencies" "PASS" "All required Python packages installed."
    } elseif ($LASTEXITCODE -eq 0) {
        Add-Check "python_core_dependencies" "WARN" ("Missing Python packages: {0}. Run: pip install -e '.[dev,mt5-windows]'" -f "$depOut".Trim())
    } else {
        Add-Check "python_core_dependencies" "WARN" "Could not inspect Python dependency metadata."
    }
} catch {
    Add-Check "python_core_dependencies" "WARN" ("Dependency probe error: {0}" -f $_.Exception.Message)
}

# 4. Read-only safety invariants in inherited environment
$loopbackHosts = @("127.0.0.1", "localhost", "::1")
$safetyErrors = [System.Collections.Generic.List[string]]::new()
$tradingEnv = [System.Environment]::GetEnvironmentVariable("AFTS_TRADING_ENABLED", "Process")
if (-not [string]::IsNullOrWhiteSpace($tradingEnv) -and $tradingEnv.Trim().ToLowerInvariant() -ne "false") {
    $safetyErrors.Add("AFTS_TRADING_ENABLED must be 'false'")
}
$liveEnv = [System.Environment]::GetEnvironmentVariable("AFTS_ALLOW_LIVE_MODE", "Process")
if (-not [string]::IsNullOrWhiteSpace($liveEnv) -and $liveEnv.Trim().ToLowerInvariant() -ne "false") {
    $safetyErrors.Add("AFTS_ALLOW_LIVE_MODE must be 'false'")
}
$execEnv = [System.Environment]::GetEnvironmentVariable("AFTS_EXECUTION_MODE", "Process")
if (-not [string]::IsNullOrWhiteSpace($execEnv) -and ($execEnv.Trim().ToUpperInvariant() -notin @("READ_ONLY", "DISABLED"))) {
    $safetyErrors.Add("AFTS_EXECUTION_MODE must be READ_ONLY or DISABLED")
}
$workersEnv = [System.Environment]::GetEnvironmentVariable("AFTS_RISK_AUTHORITY_WORKERS", "Process")
if (-not [string]::IsNullOrWhiteSpace($workersEnv) -and $workersEnv.Trim() -ne "1") {
    $safetyErrors.Add("AFTS_RISK_AUTHORITY_WORKERS must be '1'")
}
$hostEnv = [System.Environment]::GetEnvironmentVariable("AFTS_API_HOST", "Process")
if (-not [string]::IsNullOrWhiteSpace($hostEnv) -and ($hostEnv.Trim() -notin $loopbackHosts)) {
    $safetyErrors.Add("AFTS_API_HOST must be loopback-only")
}
if ($safetyErrors.Count -eq 0) {
    Add-Check "readonly_safety_invariants" "PASS" "Inherited env satisfies strict READ_ONLY and loopback-only invariants."
} else {
    Add-Check "readonly_safety_invariants" "FAIL" ($safetyErrors -join "; ")
}

# 5. Broker / server binding configuration status (never reads, requires, or prints account login)
$brokerId = [System.Environment]::GetEnvironmentVariable("AFTS_BROKER_ID", "Process")
$brokerServer = [System.Environment]::GetEnvironmentVariable("AFTS_BROKER_SERVER", "Process")
$brokerIdTrim = if ($null -ne $brokerId) { $brokerId.Trim() } else { "" }
$brokerServerTrim = if ($null -ne $brokerServer) { $brokerServer.Trim() } else { "" }
$brokerIdValid = (-not [string]::IsNullOrWhiteSpace($brokerIdTrim)) -and ($brokerIdTrim -ne "NOT_CONFIGURED")
$brokerServerValid = (-not [string]::IsNullOrWhiteSpace($brokerServerTrim)) -and ($brokerServerTrim -ne "NOT_CONFIGURED")
if ($brokerIdValid -and $brokerServerValid) {
    Add-Check "broker_binding_config" "PASS" ("Configured broker={0}, server={1} (account login not required or stored)" -f $brokerIdTrim, $brokerServerTrim)
} else {
    Add-Check "broker_binding_config" "WARN" "NOT_CONFIGURED (authoritative target: IFC Markets / broker_id=ifc_markets / IFCMarkets-Demo; set AFTS_BROKER_ID and AFTS_BROKER_SERVER; account login is NOT required in env or CLI)."
}

# 6. MT5 terminal discovery (explicit path preferred; broker-branded & standard folders probed read-only)
$probeRoots = @(
    $env:ProgramFiles,
    ${env:ProgramFiles(x86)},
    (Join-Path $env:LOCALAPPDATA "Programs")
) | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Container) }

$discoveredDirs = [System.Collections.Generic.List[string]]::new()
foreach ($root in $probeRoots) {
    $dirs = Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match '(MT5|MetaTrader|IFC Markets)' }
    foreach ($d in $dirs) {
        $discoveredDirs.Add($d.FullName)
    }
}

$candidateTerms = [System.Collections.Generic.List[string]]::new()
if ($TerminalPath) { $candidateTerms.Add($TerminalPath) }
$candidateTerms.Add("C:\Program Files\IFC Markets MT5\terminal64.exe")
$candidateTerms.Add("C:\Program Files\MetaTrader 5\terminal64.exe")
$candidateTerms.Add("C:\Program Files\MetaTrader 5 Terminal\terminal64.exe")
foreach ($dir in $discoveredDirs) {
    $candidateTerms.Add((Join-Path $dir "terminal64.exe"))
}
$foundTerm = @($candidateTerms | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) }) | Select-Object -First 1
if ($foundTerm) {
    Add-Check "mt5_terminal_binary" "PASS" ("Found: {0}" -f $foundTerm)
} else {
    Add-Check "mt5_terminal_binary" "WARN" "No terminal64.exe found at explicit/standard/broker-branded paths; pass -TerminalPath."
}

# 7. MetaEditor discovery (sibling of resolved terminal first, then standard/broker-branded layouts)
$candidateEditors = [System.Collections.Generic.List[string]]::new()
if ($foundTerm) {
    $termDir = Split-Path -Parent $foundTerm
    $candidateEditors.Add((Join-Path $termDir "metaeditor64.exe"))
}
$candidateEditors.Add("C:\Program Files\IFC Markets MT5\metaeditor64.exe")
$candidateEditors.Add("C:\Program Files\MetaTrader 5\metaeditor64.exe")
$candidateEditors.Add("C:\Program Files\MetaTrader 5 Terminal\metaeditor64.exe")
foreach ($dir in $discoveredDirs) {
    $candidateEditors.Add((Join-Path $dir "metaeditor64.exe"))
}
$foundEditor = @($candidateEditors | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) }) | Select-Object -First 1
if ($foundEditor) {
    Add-Check "metaeditor_binary" "PASS" ("Found: {0}" -f $foundEditor)
} else {
    Add-Check "metaeditor_binary" "WARN" "metaeditor64.exe NOT_VERIFIED: install/enable MetaEditor alongside MT5 or verify path via Get-ChildItem; MQL5 compile remains NOT_VERIFIED."
}

# 8. MetaTrader5 Python package availability (metadata only, no initialize)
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

# 9. Required folders, write permission & ACL summary (%LOCALAPPDATA%\AFTS)
$aftsRoot = Join-Path $env:LOCALAPPDATA "AFTS"
$logDir = Join-Path $aftsRoot "logs"
$runDir = Join-Path $aftsRoot "run"
$repDir = Join-Path $aftsRoot "reports"
$evDir = Join-Path $aftsRoot "evidence"
foreach ($dir in @($aftsRoot, $logDir, $runDir, $repDir, $evDir)) {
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

try {
    $broadDirs = [System.Collections.Generic.List[string]]::new()
    foreach ($aclTarget in @($logDir, $runDir, $repDir, $evDir)) {
        $acl = Get-Acl -LiteralPath $aclTarget
        $broadRules = @($acl.Access | Where-Object { $_.IdentityReference.Value -match '^(Everyone|BUILTIN\\Users|NT AUTHORITY\\Authenticated Users)$' })
        if ($broadRules.Count -gt 0) {
            $broadDirs.Add((Split-Path -Leaf $aclTarget))
        }
    }
    if ($broadDirs.Count -eq 0) {
        Add-Check "dir_acl_restricted" "PASS" "No broad group ACEs on logs, run, reports, evidence."
    } else {
        Add-Check "dir_acl_restricted" "WARN" ("Broad ACEs present on: {0}; start_readonly_api.ps1 applies current-user icacls hardening." -f ($broadDirs -join ", "))
    }
} catch {
    Add-Check "dir_acl_restricted" "WARN" ("Could not read ACLs on sensitive AFTS folders: {0}" -f $_.Exception.Message)
}

# 10. Optional DataDir existence
if ($DataDir) {
    if (Test-Path -LiteralPath $DataDir -PathType Container) {
        Add-Check "mt5_data_dir" "PASS" $DataDir
    } else {
        Add-Check "mt5_data_dir" "FAIL" ("DataDir does not exist: {0}" -f $DataDir)
    }
} else {
    Add-Check "mt5_data_dir" "WARN" "Not specified; pass -DataDir if using custom MT5 data folder."
}

# 11. Loopback port availability & existing PID ownership check
$pidFile = Join-Path $runDir "afts_readonly_api.pid"
if (Test-Path -LiteralPath $pidFile) {
    $rawPid = [string](Get-Content -LiteralPath $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    $parsedPid = 0
    if ([int]::TryParse($rawPid.Trim(), [ref]$parsedPid) -and $parsedPid -gt 0) {
        $cimProc = Get-CimInstance -ClassName Win32_Process -Filter ("ProcessId = {0}" -f $parsedPid) -ErrorAction SilentlyContinue
        if ($null -eq $cimProc) {
            Add-Check "existing_api_pid" "WARN" ("Stale PID file detected (PID={0} not running)." -f $parsedPid)
        } elseif (([string]$cimProc.Name -match '^python(w)?\.exe$') -and ([string]$cimProc.CommandLine -match 'apps\.api\.main:app')) {
            Add-Check "existing_api_pid" "PASS" ("Verified AFTS uvicorn process running (PID={0})." -f $parsedPid)
        } else {
            Add-Check "existing_api_pid" "WARN" ("PID file points to non-AFTS process PID={0} ({1}); stop_readonly_api.ps1 will refuse to kill it." -f $parsedPid, $cimProc.Name)
        }
    } else {
        Add-Check "existing_api_pid" "WARN" "Invalid PID file contents."
    }
} else {
    Add-Check "existing_api_pid" "PASS" "No existing AFTS API PID file."
}

try {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $ApiPort)
    $listener.Start()
    $listener.Stop()
    Add-Check "loopback_port_free" "PASS" ("127.0.0.1:{0} is available" -f $ApiPort)
} catch {
    Add-Check "loopback_port_free" "WARN" ("127.0.0.1:{0} is already in use or blocked" -f $ApiPort)
}

# 12. Windows clock synchronization (read-only w32tm query — verifies actual sync source, stratum & timestamp)
if ($isWin) {
    try {
        $w32 = Get-Command "w32tm.exe" -ErrorAction SilentlyContinue
        if ($null -ne $w32) {
            $rawLines = @(& $w32.Source /query /status 2>&1)
            $syncOut = $rawLines -join " "
            $srcLine = ($rawLines | Where-Object { $_ -match '^\s*Source\s*:' } | Select-Object -First 1)
            $stratumLine = ($rawLines | Where-Object { $_ -match '^\s*Stratum\s*:' } | Select-Object -First 1)
            $lastSyncLine = ($rawLines | Where-Object { $_ -match '^\s*Last Successful Sync Time\s*:' } | Select-Object -First 1)
            $srcVal = if ($srcLine) { ($srcLine -replace '^\s*Source\s*:\s*', '').Trim() } else { "" }
            $stratumVal = 0
            if ($stratumLine -and ($stratumLine -match '(\d+)')) {
                $stratumVal = [int]$Matches[1]
            }
            $lastSyncVal = if ($lastSyncLine) { ($lastSyncLine -replace '^\s*Last Successful Sync Time\s*:\s*', '').Trim() } else { "" }
            $badSource = (-not $srcVal) -or ($srcVal -match '(Local CMOS Clock|Free-running System Clock)')
            $badSync = (-not $lastSyncVal) -or ($lastSyncVal -match '^(unspecified|never|n/a)$')
            $badStratum = ($stratumVal -lt 1 -or $stratumVal -gt 15)
            if ($LASTEXITCODE -eq 0 -and -not $badSource -and -not $badSync -and -not $badStratum) {
                Add-Check "windows_clock_sync" "PASS" ("Synced source='{0}' stratum={1} last_sync='{2}'" -f $srcVal, $stratumVal, $lastSyncVal)
            } else {
                Add-Check "windows_clock_sync" "WARN" ("Clock sync NOT_VERIFIED (source='{0}', stratum={1}, last_sync='{2}'); IFC-07 requires skew <= 30s." -f $srcVal, $stratumVal, $lastSyncVal)
            }
        } else {
            Add-Check "windows_clock_sync" "WARN" "w32tm.exe not available; verify Windows Time service manually."
        }
    } catch {
        Add-Check "windows_clock_sync" "WARN" ("Clock sync check error: {0}" -f $_.Exception.Message)
    }
} else {
    Add-Check "windows_clock_sync" "WARN" "Skipped on non-Windows host."
}

# 13. DPAPI availability (no secrets generated or stored)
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

$failCount = @($results | Where-Object { $_.status -eq "FAIL" }).Count
$warnCount = @($results | Where-Object { $_.status -eq "WARN" }).Count

$summary = [ordered]@{
    schema_version = "1.0.0"
    timestamp_utc = [DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
    mode = "READ_ONLY_PREREQUISITE_CHECK"
    overall_status = if ($failCount -gt 0) { "FAIL" } elseif ($warnCount -gt 0) { "WARN" } else { "PASS" }
    trading_authorized = $false
    execution_enabled = $false
    phase_4_execution = "NOT_AUTHORIZED"
    demo_order_permission = $false
    live_order_permission = $false
    fail_count = $failCount
    warn_count = $warnCount
    checks = $results
}

if (-not $ReportPath) {
    $ReportPath = Join-Path $repDir "prereq_check_latest.json"
}
$summary | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $ReportPath -Encoding UTF8
Write-Host ("Report saved (no secrets): {0}" -f $ReportPath)

if ($failCount -gt 0) { exit 1 } else { exit 0 }
