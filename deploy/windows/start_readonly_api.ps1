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

# Strict loopback guard
if ($BindHost -notin @("127.0.0.1", "localhost", "::1")) {
    throw "LOOPBACK_ONLY_VIOLATION: BindHost must be 127.0.0.1, localhost, or ::1. Refusing '$BindHost'."
}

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
}

# Hard fail-closed Phase 2 safety enforcement
$env:AFTS_TRADING_ENABLED = "false"
$env:AFTS_ALLOW_LIVE_MODE = "false"
$env:AFTS_EXECUTION_MODE = "READ_ONLY"
$env:AFTS_RISK_AUTHORITY_WORKERS = "1"
$env:AFTS_API_HOST = $BindHost
$env:AFTS_API_PORT = "$Port"

$aftsRoot = Join-Path $env:LOCALAPPDATA "AFTS"
$logDir = Join-Path $aftsRoot "logs"
$runDir = Join-Path $aftsRoot "run"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
New-Item -ItemType Directory -Path $runDir -Force | Out-Null

$pidFile = Join-Path $runDir "afts_readonly_api.pid"
if (Test-Path -LiteralPath $pidFile) {
    $existingPid = (Get-Content -LiteralPath $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($existingPid -and (Get-Process -Id ([int]$existingPid) -ErrorAction SilentlyContinue)) {
        throw "AFTS API already running with PID $existingPid. Run stop_readonly_api.ps1 first."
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

Set-Content -LiteralPath $pidFile -Value $proc.Id -Encoding ASCII
Write-Host ("Started AFTS READ-ONLY API (PID={0}) on http://{1}:{2} (workers=1, TRADING_AUTHORIZED=false)" -f $proc.Id, $BindHost, $Port)
Write-Host ("Logs: {0} | {1}" -f $stdoutLog, $stderrLog)
