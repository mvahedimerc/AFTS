#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Run Read-Only Prerequisite Check + 15-Check MT5 Verification Harness.
.DESCRIPTION
  Runs strictly in READ-ONLY mode. Never logs into MT5, never changes account or
  terminal settings, never stores passwords, and never submits trades.
#>
[CmdletBinding()]
param(
    [string]$TerminalPath = "",
    [string]$DataDir = "",
    [string]$BrokerId = "NOT_CONFIGURED",
    [string]$ExpectedServer = "",
    [string]$ExpectedLogin = "",
    [string]$TerminalId = "NOT_CONFIGURED",
    [string]$Symbol = "EURUSD",
    [string]$PythonExe = "python",
    [string]$OutputDir = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not $OutputDir) {
    $OutputDir = Join-Path $env:LOCALAPPDATA "AFTS\reports"
}
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

$stamp = [DateTime]::UtcNow.ToString("yyyyMMddTHHmmssZ")
$prereqOut = Join-Path $OutputDir "prereq_$stamp.json"
$verifyOut = Join-Path $OutputDir "mt5_readonly_verification_$stamp.json"

& (Join-Path $PSScriptRoot "check_prerequisites.ps1") `
    -TerminalPath $TerminalPath `
    -DataDir $DataDir `
    -PythonExe $PythonExe `
    -ReportPath $prereqOut

$pyArgs = @(
    "-m", "deploy.windows.verify_mt5_readonly",
    "--broker-id", $BrokerId,
    "--terminal-id", $TerminalId,
    "--symbol", $Symbol,
    "--output", $verifyOut
)
if ($TerminalPath) { $pyArgs += @("--terminal-path", $TerminalPath) }
if ($DataDir) { $pyArgs += @("--data-dir", $DataDir) }
if ($ExpectedServer) { $pyArgs += @("--expected-server", $ExpectedServer) }
if ($ExpectedLogin) { $pyArgs += @("--expected-login", $ExpectedLogin) }

& $PythonExe @pyArgs
exit $LASTEXITCODE
