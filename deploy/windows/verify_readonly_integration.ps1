#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Unified Gate B Windows Read-Only Qualification Entry Point.
.DESCRIPTION
  Executes preflight checks, the 15-check strict READ-ONLY MT5 verification
  harness (never accepts raw account login on the CLI), optional loopback API
  lifecycle/GET-only checks, optional DPAPI/MetaEditor/MQL5 parity evidence
  generation, and aggregates strictly validated evidence into a consolidated
  redacted JSON qualification report (no secrets, zero execution).
#>
[CmdletBinding()]
param(
    [string]$TerminalPath = "",
    [string]$DataDir = "",
    [string]$BrokerId = "NOT_CONFIGURED",
    [string]$ExpectedServer = "",
    [string]$ExpectedLoginSha256 = "",
    [string]$BindingFile = "",
    [string]$TerminalId = "NOT_CONFIGURED",
    [string]$Symbol = "EURUSD",
    [string]$PythonExe = "python",
    [int]$ApiPort = 8000,
    [switch]$VerifyApi,
    [switch]$RunDpapiCheck,
    [switch]$RunCompileCheck,
    [string]$MetaEditorPath = "",
    [string]$DpapiEvidencePath = "",
    [string]$CompileEvidencePath = "",
    [string]$ParityEvidencePath = "",
    [string]$ParityLogPath = "",
    [string]$OutputDir = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($ApiPort -lt 1 -or $ApiPort -gt 65535) {
    throw "INVALID_PORT: ApiPort must be between 1 and 65535."
}

$aftsRoot = Join-Path $env:LOCALAPPDATA "AFTS"
if (-not $OutputDir) {
    $OutputDir = Join-Path $aftsRoot "reports"
}
$evidenceDir = Join-Path $aftsRoot "evidence"
$logDir = Join-Path $aftsRoot "logs"
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
New-Item -ItemType Directory -Path $evidenceDir -Force | Out-Null
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

$stamp = [DateTime]::UtcNow.ToString("yyyyMMddTHHmmssZ")
$prereqOut = Join-Path $OutputDir "prereq_$stamp.json"
$verifyOut = Join-Path $OutputDir "mt5_readonly_verification_$stamp.json"
$healthOut = Join-Path $OutputDir "health_check_$stamp.json"
$qualOut = Join-Path $OutputDir "qualification_report_$stamp.json"

# 1. Preflight (OS, Python, ACLs across logs/run/reports/evidence, w32tm sync, DPAPI availability)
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

# 2. MT5 15-check read-only verification (NO raw login passed on CLI!)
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
if ($ExpectedLoginSha256) { $pyArgs += @("--expected-login-sha256", $ExpectedLoginSha256) }
if ($BindingFile) { $pyArgs += @("--binding-file", $BindingFile) }

$mt5Exit = 0
& $PythonExe @pyArgs
$mt5Exit = $LASTEXITCODE

# 3. Optional DPAPI round-trip evidence generation (ephemeral random bytes only)
if ($RunDpapiCheck) {
    $DpapiEvidencePath = Join-Path $evidenceDir "dpapi_roundtrip_$stamp.json"
    & $PythonExe -m deploy.windows.qualification_evidence dpapi-check --output $DpapiEvidencePath
}

# 4. Optional MetaEditor compile evidence generation (EA + Parity script separately)
if ($RunCompileCheck) {
    if (-not $MetaEditorPath) {
        $MetaEditorPath = "C:\Program Files\IFC Markets MT5\metaeditor64.exe"
    }
    if (-not $DataDir) {
        Write-Warning "RunCompileCheck skipped: pass -DataDir pointing to MT5 Data Folder."
    } elseif (-not (Test-Path -LiteralPath $MetaEditorPath -PathType Leaf)) {
        Write-Warning ("RunCompileCheck skipped: metaeditor64.exe not found at {0}" -f $MetaEditorPath)
    } else {
        $eaSrc = Join-Path $DataDir "MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.mq5"
        $eaEx5 = Join-Path $DataDir "MQL5\Experts\AFTS_ReadOnly_Telemetry_EA.ex5"
        $eaLog = Join-Path $logDir "metaeditor_ea_compile_$stamp.log"
        $paSrc = Join-Path $DataDir "MQL5\Scripts\AFTS_IFC07_Parity_Test.mq5"
        $paEx5 = Join-Path $DataDir "MQL5\Scripts\AFTS_IFC07_Parity_Test.ex5"
        $paLog = Join-Path $logDir "metaeditor_parity_compile_$stamp.log"
        Start-Process -FilePath $MetaEditorPath -ArgumentList @("/compile:$eaSrc", "/log:$eaLog") -Wait -NoNewWindow
        Start-Process -FilePath $MetaEditorPath -ArgumentList @("/compile:$paSrc", "/log:$paLog") -Wait -NoNewWindow
        $CompileEvidencePath = Join-Path $evidenceDir "metaeditor_compile_$stamp.json"
        & $PythonExe -m deploy.windows.qualification_evidence compile-check `
            --ea-source $eaSrc --ea-log $eaLog --ea-ex5 $eaEx5 `
            --parity-source $paSrc --parity-log $paLog --parity-ex5 $paEx5 `
            --output $CompileEvidencePath
    }
}

# 5. Optional MQL5 runtime parity evidence ingestion from MT5 Experts/Journal log
if ($ParityLogPath -and (Test-Path -LiteralPath $ParityLogPath -PathType Leaf)) {
    $ParityEvidencePath = Join-Path $evidenceDir "mql5_parity_$stamp.json"
    $paritySrc = if ($DataDir) { Join-Path $DataDir "MQL5\Scripts\AFTS_IFC07_Parity_Test.mq5" } else { "" }
    $parArgs = @("-m", "deploy.windows.qualification_evidence", "parity-check", "--log", $ParityLogPath, "--output", $ParityEvidencePath)
    if ($paritySrc -and (Test-Path -LiteralPath $paritySrc -PathType Leaf)) {
        $parArgs += @("--source", $paritySrc)
    }
    & $PythonExe @parArgs
}

# 6. Optional loopback API lifecycle & GET-only check (starts/stops only temp verifier process)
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

# 7. Aggregate strictly validated evidence artifacts (no hardcoded NOT_VERIFIED overrides)
$aggArgs = @(
    "-m", "deploy.windows.qualification_evidence", "aggregate",
    "--broker-id", $BrokerId,
    "--expected-server", $(if ($ExpectedServer) { $ExpectedServer } else { "NOT_CONFIGURED" }),
    "--terminal-id", $TerminalId,
    "--symbol", $Symbol,
    "--preflight", $prereqOut,
    "--mt5-report", $verifyOut,
    "--output", $qualOut
)
if ($VerifyApi -and (Test-Path -LiteralPath $healthOut -PathType Leaf)) {
    $aggArgs += @("--api-health", $healthOut)
}
if ($DpapiEvidencePath -and (Test-Path -LiteralPath $DpapiEvidencePath -PathType Leaf)) {
    $aggArgs += @("--dpapi-evidence", $DpapiEvidencePath)
}
if ($CompileEvidencePath -and (Test-Path -LiteralPath $CompileEvidencePath -PathType Leaf)) {
    $aggArgs += @("--compile-evidence", $CompileEvidencePath)
}
if ($ParityEvidencePath -and (Test-Path -LiteralPath $ParityEvidencePath -PathType Leaf)) {
    $aggArgs += @("--parity-evidence", $ParityEvidencePath)
}
& $PythonExe @aggArgs
$aggExit = $LASTEXITCODE

# Read back aggregated verdict & verify read-only invariants strictly
$gateBStatus = "BLOCKED"
$intended_broker = "IFC Markets"
$trading_authorized = $false
$execution_enabled = $false
if (Test-Path -LiteralPath $qualOut -PathType Leaf) {
    $qualJson = Get-Content -LiteralPath $qualOut -Raw | ConvertFrom-Json
    if ($qualJson.trading_authorized -ne $false -or $qualJson.execution_enabled -ne $false) {
        throw "SAFETY_VIOLATION: aggregated report failed read-only invariant verification."
    }
    $trading_authorized = [bool]$qualJson.trading_authorized
    $execution_enabled = [bool]$qualJson.execution_enabled
    $gateBStatus = [string]$qualJson.gate_b_status
    $allStatuses = @(
        [string]$qualJson.results.preflight,
        [string]$qualJson.results.mt5_readonly_15_checks,
        [string]$qualJson.results.api_loopback_health,
        [string]$qualJson.results.metaeditor_mql5_compile,
        [string]$qualJson.results.mql5_runtime_ifc07_parity,
        [string]$qualJson.results.dpapi_roundtrip,
        [string]$qualJson.results.windows_acl_validation,
        [string]$qualJson.results.time_sync,
        [string]$qualJson.results.quote_freshness_open_market
    )
    if ($gateBStatus -eq "READY_FOR_REVIEW" -and ($allStatuses -notcontains "NOT_VERIFIED")) {
        $gateBStatus = "READY_FOR_REVIEW"
    }
}

Write-Host ("Consolidated Gate B qualification report saved: {0}" -f $qualOut)
Write-Host ("Broker Target: {0} | API: {1} | PreflightExit: {2} | MT5Exit: {3}" -f $intended_broker, $apiStatus, $prereqExit, $mt5Exit)
Write-Host ("Gate B Status: {0} (TRADING_AUTHORIZED={1}, EXECUTION_ENABLED={2})" -f $gateBStatus, $trading_authorized.ToString().ToLowerInvariant(), $execution_enabled.ToString().ToLowerInvariant())

if ($gateBStatus -eq "FAIL" -or $aggExit -ne 0) { exit 1 } else { exit 0 }
