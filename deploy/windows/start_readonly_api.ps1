#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Start Strict READ-ONLY FastAPI Service on 127.0.0.1 (workers=1).
.DESCRIPTION
  Binds strictly to loopback 127.0.0.1 with a single worker process.
  Refuses non-loopback hosts, refuses trading/live flags, never touches MT5
  account settings, and never executes trades.
#>
[CmdletBinding()]
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [string]$PythonExe = "python",
    [string]$EnvFile = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Strict loopback & port guards
$loopbackHosts = @("127.0.0.1", "localhost", "::1")
if ($BindHost -notin $loopbackHosts) {
    throw "LOOPBACK_ONLY_VIOLATION: BindHost must be 127.0.0.1, localhost, or ::1. Refusing '$BindHost'."
}
if ($Port -lt 1 -or $Port -gt 65535) {
    throw "INVALID_PORT: Port must be between 1 and 65535. Refusing '$Port'."
}

function Assert-Phase2SafetyEnv {
    param([string]$SourceLabel)

    $tradingFlag = [System.Environment]::GetEnvironmentVariable("AFTS_TRADING_ENABLED", "Process")
    if (-not [string]::IsNullOrWhiteSpace($tradingFlag) -and $tradingFlag.Trim().ToLowerInvariant() -ne "false") {
        throw "SAFETY_VIOLATION ($SourceLabel): AFTS_TRADING_ENABLED must be 'false'. Refusing startup."
    }

    $liveFlag = [System.Environment]::GetEnvironmentVariable("AFTS_ALLOW_LIVE_MODE", "Process")
    if (-not [string]::IsNullOrWhiteSpace($liveFlag) -and $liveFlag.Trim().ToLowerInvariant() -ne "false") {
        throw "SAFETY_VIOLATION ($SourceLabel): AFTS_ALLOW_LIVE_MODE must be 'false'. Refusing startup."
    }

    $execMode = [System.Environment]::GetEnvironmentVariable("AFTS_EXECUTION_MODE", "Process")
    if (-not [string]::IsNullOrWhiteSpace($execMode)) {
        $normMode = $execMode.Trim().ToUpperInvariant()
        if ($normMode -notin @("READ_ONLY", "DISABLED")) {
            throw "SAFETY_VIOLATION ($SourceLabel): AFTS_EXECUTION_MODE must be READ_ONLY or DISABLED. Refusing startup."
        }
    }

    $workers = [System.Environment]::GetEnvironmentVariable("AFTS_RISK_AUTHORITY_WORKERS", "Process")
    if (-not [string]::IsNullOrWhiteSpace($workers) -and $workers.Trim() -ne "1") {
        throw "SAFETY_VIOLATION ($SourceLabel): AFTS_RISK_AUTHORITY_WORKERS must be '1'. Refusing startup."
    }

    $envHost = [System.Environment]::GetEnvironmentVariable("AFTS_API_HOST", "Process")
    if (-not [string]::IsNullOrWhiteSpace($envHost) -and ($envHost.Trim() -notin $loopbackHosts)) {
        throw "LOOPBACK_ONLY_VIOLATION ($SourceLabel): AFTS_API_HOST must be loopback-only. Refusing '$envHost'."
    }
}

# Fail closed if inherited process environment attempts to weaken Phase 2 safety invariants
Assert-Phase2SafetyEnv -SourceLabel "inherited environment"

# Load non-secret env overrides if provided (never print values)
if ($EnvFile) {
    if (-not (Test-Path -LiteralPath $EnvFile -PathType Leaf)) {
        throw "EnvFile not found: $EnvFile"
    }
    Get-Content -LiteralPath $EnvFile | ForEach-Object {
        $line = $_.Trim()
        if (-not $line -or $line.StartsWith("#")) { return }
        $idx = $line.IndexOf("=")
        if ($idx -lt 1) { return }
        $k = $line.Substring(0, $idx).Trim()
        $v = $line.Substring($idx + 1).Trim()
        [System.Environment]::SetEnvironmentVariable($k, $v, "Process")
    }
    Assert-Phase2SafetyEnv -SourceLabel "EnvFile"
}

# Lock validated Phase 2 read-only invariants explicitly for the child process
$env:AFTS_TRADING_ENABLED = "false"
$env:AFTS_ALLOW_LIVE_MODE = "false"
$env:AFTS_EXECUTION_MODE = "READ_ONLY"
$env:AFTS_RISK_AUTHORITY_WORKERS = "1"
$env:AFTS_API_HOST = $BindHost
$env:AFTS_API_PORT = "$Port"

$aftsRoot = Join-Path $env:LOCALAPPDATA "AFTS"
$logDir = Join-Path $aftsRoot "logs"
$runDir = Join-Path $aftsRoot "run"
$repDir = Join-Path $aftsRoot "reports"
$evDir = Join-Path $aftsRoot "evidence"
foreach ($dir in @($logDir, $runDir, $repDir, $evDir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
}

# Restrict sensitive AFTS directories to the current Windows user only
$icaclsExe = Get-Command "icacls.exe" -ErrorAction SilentlyContinue
if ($null -ne $icaclsExe) {
    $currentIdentity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    foreach ($dir in @($logDir, $runDir, $repDir, $evDir)) {
        & $icaclsExe.Source $dir /inheritance:r /grant:r ("{0}:(OI)(CI)F" -f $currentIdentity) | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Warning ("ACL hardening via icacls failed for {0} (exit={1}). Verify folder permissions manually." -f $dir, $LASTEXITCODE)
        }
    }
}

$pidFile = Join-Path $runDir "afts_readonly_api.pid"
if (Test-Path -LiteralPath $pidFile) {
    $rawExisting = [string](Get-Content -LiteralPath $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    $existingPid = 0
    if ([int]::TryParse($rawExisting.Trim(), [ref]$existingPid) -and $existingPid -gt 0) {
        if (Get-Process -Id $existingPid -ErrorAction SilentlyContinue) {
            throw "AFTS API already running with PID $existingPid. Run stop_readonly_api.ps1 first."
        }
    }
    Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
}

$stdoutLog = Join-Path $logDir "afts_api_stdout.log"
$stderrLog = Join-Path $logDir "afts_api_stderr.log"

$uvicornArgs = @(
    "-m", "uvicorn",
    "apps.api.main:app",
    "--host", $BindHost,
    "--port", "$Port",
    "--workers", "1",
    "--no-proxy-headers"
)

$proc = Start-Process -FilePath $PythonExe `
    -ArgumentList $uvicornArgs `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog `
    -PassThru `
    -WindowStyle Hidden

Start-Sleep -Milliseconds 700
if ($proc.HasExited) {
    Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
    throw ("AFTS READ-ONLY API exited immediately (exit={0}). Inspect stderr log: {1}" -f $proc.ExitCode, $stderrLog)
}

Set-Content -LiteralPath $pidFile -Value $proc.Id -Encoding ASCII
Write-Host ("Started AFTS READ-ONLY API (PID={0}) on http://{1}:{2} (workers=1, TRADING_AUTHORIZED=false)" -f $proc.Id, $BindHost, $Port)
Write-Host ("Logs: {0} | {1}" -f $stdoutLog, $stderrLog)
