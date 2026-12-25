#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Graceful Shutdown of Local Read-Only FastAPI Service.
.DESCRIPTION
  Stops only the uvicorn process recorded in %LOCALAPPDATA%\AFTS\run\afts_readonly_api.pid.
  Never closes or modifies the MetaTrader 5 terminal or account settings.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$pidFile = Join-Path (Join-Path $env:LOCALAPPDATA "AFTS") "run\afts_readonly_api.pid"
if (-not (Test-Path -LiteralPath $pidFile)) {
    Write-Host "No AFTS READ-ONLY API PID file found; nothing to stop."
    exit 0
}

$rawPid = (Get-Content -LiteralPath $pidFile | Select-Object -First 1).Trim()
$targetPid = 0
if (-not [int]::TryParse($rawPid, [ref]$targetPid) -or $targetPid -le 0) {
    Remove-Item -LiteralPath $pidFile -Force
    Write-Host "Removed invalid PID file."
    exit 0
}

$proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
if ($null -eq $proc) {
    Remove-Item -LiteralPath $pidFile -Force
    Write-Host ("Process {0} is already stopped; cleaned stale PID file." -f $targetPid)
    exit 0
}

$cimProc = Get-CimInstance -ClassName Win32_Process `
    -Filter ("ProcessId = {0}" -f $targetPid) `
    -ErrorAction SilentlyContinue
if ($null -eq $cimProc) {
    throw ("PID_OWNERSHIP_UNVERIFIED: Unable to inspect Win32_Process for PID {0}. Refusing to terminate." -f $targetPid)
}

$procName = [string]$cimProc.Name
$cmdLine = [string]$cimProc.CommandLine
$isPython = $procName -match '^python(w)?\.exe$'
$isAftsUvicorn = ($cmdLine -match 'uvicorn') -and ($cmdLine -match 'apps\.api\.main:app')
if (-not ($isPython -and $isAftsUvicorn)) {
    throw ("PID_OWNERSHIP_MISMATCH: PID {0} ({1}) is not AFTS uvicorn apps.api.main:app. Refusing to terminate." -f $targetPid, $procName)
}

Stop-Process -Id $targetPid -ErrorAction Stop
Start-Sleep -Milliseconds 500
if (Get-Process -Id $targetPid -ErrorAction SilentlyContinue) {
    $recheck = Get-CimInstance -ClassName Win32_Process `
        -Filter ("ProcessId = {0}" -f $targetPid) `
        -ErrorAction SilentlyContinue
    if ($null -ne $recheck -and ([string]$recheck.CommandLine -match 'apps\.api\.main:app')) {
        Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
    }
}
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
Write-Host ("Stopped AFTS READ-ONLY API (PID={0}). MT5 terminal untouched." -f $targetPid)
