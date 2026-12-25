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
if (-not [int]::TryParse($rawPid, [ref]$targetPid)) {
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

Stop-Process -Id $targetPid -ErrorAction Stop
Start-Sleep -Milliseconds 500
if (Get-Process -Id $targetPid -ErrorAction SilentlyContinue) {
    Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
}
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
Write-Host ("Stopped AFTS READ-ONLY API (PID={0}). MT5 terminal untouched." -f $targetPid)
