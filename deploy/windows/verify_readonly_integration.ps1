#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Unified Gate B Windows Read-Only Qualification Entry Point.
.DESCRIPTION
  Executes preflight checks, the 15-check strict READ-ONLY MT5 verification
  harness, optional loopback API health/invariant check, and writes a single
  consolidated redacted JSON qualification report (no secrets, zero execution).
  Never logs into MT5, never changes account/terminal settings, never sends orders.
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
    [int]$ApiPort = 8000,
    [switch]$VerifyApi,
    [string]$OutputDir = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($ApiPort -lt 1 -or $ApiPort -gt 65535) {
    throw "INVALID_PORT: ApiPort must be between 1 and 65535."
}

if (-not $OutputDir) {
    $OutputDir = Join-Path $env:LOCALAPPDATA "AFTS\reports"
}
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

$stamp = [DateTime]::UtcNow.ToString("yyyyMMddTHHmmssZ")
$prereqOut = Join-Path $OutputDir "prereq_$stamp.json"
$verifyOut = Join-Path $OutputDir "mt5_readonly_verification_$stamp.json"
$healthOut = Join-Path $OutputDir "health_check_$stamp.json"
$qualOut = Join-Path $OutputDir "qualification_report_$stamp.json"

$prereqExit = 0
try {
    & (Join-Path $PSScriptRoot "check_prerequisites.ps1") `
        -TerminalPath $TerminalPath `
        -DataDir $DataDir `
        -ApiPort $ApiPort `
        -PythonExe $PythonExe `
        -ReportPath $prereqOut
    $prereqExit = $LASTEXITCODE
} catch {
    Write-Warning ("Preflight encountered error: {0}" -f $_.Exception.Message)
    $prereqExit = 1
}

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

$mt5Exit = 0
& $PythonExe @pyArgs
$mt5Exit = $LASTEXITCODE

$apiStatus = "NOT_VERIFIED"
$healthExit = 0
if ($VerifyApi) {
    $startedTempApi = $false
    try {
        & (Join-Path $PSScriptRoot "start_readonly_api.ps1") -BindHost "127.0.0.1" -Port $ApiPort -PythonExe $PythonExe
        $startedTempApi = $true
        Start-Sleep -Seconds 1
        & (Join-Path $PSScriptRoot "health_check.ps1") -Port $ApiPort -ReportPath $healthOut
        $healthExit = $LASTEXITCODE
        $apiStatus = if ($healthExit -eq 0) { "PASS" } else { "FAIL" }
    } catch {
        Write-Warning ("API verification failed: {0}" -f $_.Exception.Message)
        $apiStatus = "FAIL"
        $healthExit = 1
    } finally {
        if ($startedTempApi) {
            try {
                & (Join-Path $PSScriptRoot "stop_readonly_api.ps1")
            } catch {
                Write-Warning ("Temp API shutdown warning: {0}" -f $_.Exception.Message)
            }
        }
    }
}

$prereqStatus = if ($prereqExit -eq 0) { "PASS" } else { "FAIL" }
$mt5Status = if ($mt5Exit -eq 0) { "PASS" } else { "FAIL" }

$gateBStatus = "BLOCKED"
if ($prereqExit -ne 0 -or $mt5Exit -ne 0 -or ($VerifyApi -and $healthExit -ne 0)) {
    $gateBStatus = "FAIL"
} elseif ($BrokerId -ne "NOT_CONFIGURED" -and $ExpectedServer -and $ExpectedLogin -and $VerifyApi) {
    # External MetaEditor compile + MQL5 parity must still be attached by reviewer
    $gateBStatus = "READY_FOR_REVIEW"
}

$qualification = [ordered]@{
    schema_version = "1.0.0"
    timestamp_utc = [DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
    intended_broker = "Forexer"
    broker_id_supplied = $BrokerId
    expected_server_supplied = if ($ExpectedServer) { $ExpectedServer } else { "NOT_CONFIGURED" }
    expected_login_supplied = if ($ExpectedLogin) { "REDACTED_SUPPLIED" } else { "NOT_CONFIGURED" }
    terminal_id_supplied = $TerminalId
    symbol_checked = $Symbol
    trading_authorized = $false
    execution_enabled = $false
    phase_4_execution = "NOT_AUTHORIZED"
    demo_order_permission = $false
    live_order_permission = $false
    secrets_included = $false
    results = [ordered]@{
        preflight = $prereqStatus
        mt5_readonly_15_checks = $mt5Status
        api_loopback_health = $apiStatus
        metaeditor_mql5_compile = "NOT_VERIFIED"
        mql5_runtime_ifc07_parity = "NOT_VERIFIED"
    }
    artifacts = [ordered]@{
        preflight_report = $prereqOut
        mt5_verification_report = $verifyOut
        api_health_report = if ($VerifyApi) { $healthOut } else { $null }
    }
    gate_b_status = $gateBStatus
}

$qualification | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $qualOut -Encoding UTF8
Write-Host ("Consolidated Gate B qualification report saved: {0}" -f $qualOut)
Write-Host ("Gate B Status: {0} (TRADING_AUTHORIZED=false, EXECUTION_ENABLED=false)" -f $gateBStatus)

if ($gateBStatus -eq "FAIL") { exit 1 } else { exit 0 }
