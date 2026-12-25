#requires -Version 5.1
<#
.SYNOPSIS
  AFTS Phase 2 — Loopback Health & Safety Invariant Verification.
.DESCRIPTION
  Queries read-only endpoints strictly on 127.0.0.1, validates JSON structure
  and enforces that all trading/execution safety invariants remain false.
  HTTP 503 on readiness/MT5 endpoints is accepted as expected fail-closed state
  when DB or MT5 is NOT_CONFIGURED, provided all safety invariants hold.
#>
[CmdletBinding()]
param(
    [int]$Port = 8000,
    [int]$TimeoutSec = 5,
    [string]$ReportPath = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if ($Port -lt 1 -or $Port -gt 65535) {
    throw "INVALID_PORT: Port must be between 1 and 65535. Refusing '$Port'."
}
if ($TimeoutSec -lt 1 -or $TimeoutSec -gt 60) {
    throw "INVALID_TIMEOUT: TimeoutSec must be between 1 and 60."
}

$baseUrl = "http://127.0.0.1:$Port"
$checks = [System.Collections.Generic.List[object]]::new()
$endpoints = @(
    @{ path = "/health"; kind = "liveness"; allowed = @(200) },
    @{ path = "/ready"; kind = "batch1_readiness"; allowed = @(200, 503) },
    @{ path = "/v1/status"; kind = "batch1_status"; allowed = @(200) },
    @{ path = "/v1/mt5/status"; kind = "phase2"; allowed = @(200, 503) },
    @{ path = "/v1/broker/profile"; kind = "phase2"; allowed = @(200, 503) }
)

$hasFailure = $false

foreach ($ep in $endpoints) {
    $path = [string]$ep.path
    $kind = [string]$ep.kind
    $allowed = $ep.allowed
    $uri = "$baseUrl$path"
    $httpCode = 0
    $body = ""
    try {
        $resp = Invoke-WebRequest -Uri $uri -Method GET -TimeoutSec $TimeoutSec -UseBasicParsing
        $httpCode = [int]$resp.StatusCode
        $body = [string]$resp.Content
    } catch {
        $webResp = $_.Exception.Response
        if ($null -ne $webResp) {
            $httpCode = [int]$webResp.StatusCode
            $reader = [System.IO.StreamReader]::new($webResp.GetResponseStream())
            $body = $reader.ReadToEnd()
            $reader.Close()
        } else {
            $checks.Add([ordered]@{ path = $path; http_status = 0; status = "FAIL"; detail = ("UNREACHABLE: {0}" -f $_.Exception.Message) })
            Write-Host ("[FAIL] {0}: UNREACHABLE ({1})" -f $path, $_.Exception.Message)
            $hasFailure = $true
            continue
        }
    }

    if ($allowed -notcontains $httpCode) {
        $checks.Add([ordered]@{ path = $path; http_status = $httpCode; status = "FAIL"; detail = "Unexpected HTTP status code." })
        Write-Host ("[FAIL] {0}: HTTP {1} unexpected" -f $path, $httpCode)
        $hasFailure = $true
        continue
    }

    $invariantsOk = $true
    $detail = ("HTTP {0}" -f $httpCode)
    try {
        $parsed = $body | ConvertFrom-Json
        if ($kind -eq "batch1_readiness" -or $kind -eq "batch1_status") {
            if ($parsed.trading_enabled -ne $false) {
                $invariantsOk = $false
                $detail = "SAFETY_INVARIANT_VIOLATION: trading_enabled is not false"
            }
            if ($kind -eq "batch1_status" -and $parsed.live_mode_allowed -ne $false) {
                $invariantsOk = $false
                $detail = "SAFETY_INVARIANT_VIOLATION: live_mode_allowed is not false"
            }
        } elseif ($kind -eq "phase2") {
            if (
                $parsed.trading_authorized -ne $false -or
                $parsed.execution_enabled -ne $false -or
                $parsed.phase_4_execution -ne "NOT_AUTHORIZED" -or
                $parsed.demo_order_permission -ne $false -or
                $parsed.live_order_permission -ne $false
            ) {
                $invariantsOk = $false
                $detail = "SAFETY_INVARIANT_VIOLATION: Phase 2 read-only safety flags invalid"
            } else {
                $detail = ("HTTP {0} readiness_state={1}" -f $httpCode, $parsed.readiness_state)
            }
        }
    } catch {
        $invariantsOk = $false
        $detail = ("INVALID_JSON: {0}" -f $_.Exception.Message)
    }

    $st = if ($invariantsOk) { "PASS" } else { "FAIL" }
    if (-not $invariantsOk) { $hasFailure = $true }
    $checks.Add([ordered]@{ path = $path; http_status = $httpCode; status = $st; detail = $detail })
    Write-Host ("[{0}] {1}: {2}" -f $st, $path, $detail)
}

$report = [ordered]@{
    schema_version = "1.0.0"
    timestamp_utc = [DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
    base_url = $baseUrl
    overall_status = if ($hasFailure) { "FAIL" } else { "PASS" }
    trading_authorized = $false
    execution_enabled = $false
    phase_4_execution = "NOT_AUTHORIZED"
    demo_order_permission = $false
    live_order_permission = $false
    checks = $checks
}

if ($ReportPath) {
    $parent = Split-Path -Parent $ReportPath
    if ($parent -and -not (Test-Path -LiteralPath $parent)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }
    $report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    Write-Host ("Health report saved: {0}" -f $ReportPath)
}

if ($hasFailure) { exit 1 } else { exit 0 }
